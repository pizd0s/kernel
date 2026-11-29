package main

import (
	"math/bits"
	"slices"
)

var classSizes, classSlots, classPages, classInverses = func() (sizes [smallClasses]uint32, slots [smallClasses]uint16,
	pages [smallClasses]uint8, inverses [smallClasses]uint64,
) {
	for i := range sizes {
		if i < 16 {
			sizes[i] = uint32(i+1) * 16
		} else {
			base := uint32(1) << (8 + (i-16)/4)

			sizes[i] = base + base/4*uint32((i-16)%4+1)
		}

		n := uint32(1)

		for n*heapPageSize < sizes[i] || n*heapPageSize%sizes[i] > n*heapPageSize/8 {
			n++
		}

		pages[i], slots[i] = uint8(n), uint16(n*heapPageSize/sizes[i])
		inverses[i] = (1<<32 + uint64(sizes[i]) - 1) / uint64(sizes[i])
	}

	return
}()

const (
	heapPageShift = 12
	heapPageSize  = 1 << heapPageShift
	segmentPages  = 32
	segmentSize   = segmentPages * heapPageSize
	smallLimit    = 16384
	smallClasses  = 40
	heapMax       = 1 << 31
	pageFree      = 0xff
	pageRun       = 0xfe
	pageTail      = 0xfd
	pageSlab      = 0xfc
	pagePacked    = 0xfb
	noPage        = -1
	packGrain     = 16
	packLargest   = 1024
	packLimit     = 1 << 16
)

type Heap struct {
	base     uint32
	top      uint32
	pages    []HeapPage
	segments []HeapSegment

	packing  bool
	packed   uint32
	packPage int32

	runs    [segmentPages + 1]int32
	classes [smallClasses]HeapClass
}

type HeapPage struct {
	kind uint8

	listed bool
	live   uint16
	bump   uint16
	run    uint32
	prev   int32
	next   int32
	freed  []uint16
	used   []uint64
}

type HeapSegment struct {
	mask    uint32
	longest uint8
	prev    int32
	next    int32
}

type HeapClass struct {
	current int32
	partial int32
}

func classOf(n uint32) int {
	if n <= 256 {
		return max(int(n+15)/16-1, 0)
	}

	e := bits.Len32(n-1) - 1

	return 16 + (e-8)*4 + int((n-1)>>(e-2)&3)
}

func pagesFor(n uint64) uint32 {
	return uint32((n + heapPageSize - 1) >> heapPageShift)
}

func newHeap(base uint32) *Heap {
	first := (uint64(base) + heapPageSize - 1) &^ (heapPageSize - 1)
	h := &Heap{base: uint32(first), top: uint32(first), packPage: noPage}

	for i := range h.runs {
		h.runs[i] = noPage
	}

	for i := range h.classes {
		h.classes[i] = HeapClass{noPage, noPage}
	}

	return h
}

func (h *Heap) address(page int32) uint32 {
	return h.base + uint32(page)<<heapPageShift
}

func (h *Heap) pageOf(ptr uint32) int32 {
	if ptr < h.base || uint64(ptr-h.base)>>heapPageShift >= uint64(len(h.pages)) {
		return noPage
	}

	page := int32((ptr - h.base) >> heapPageShift)

	if h.pages[page].kind == pageSlab {
		page = int32(h.pages[page].run)
	}

	return page
}

func (h *Heap) slotOf(page int32, ptr uint32) (uint32, bool) {
	pg := &h.pages[page]

	if pg.kind >= smallClasses {
		return 0, false
	}

	off := ptr - h.address(page)
	slot := uint32(uint64(off) * classInverses[pg.kind] >> 32)

	return slot, slot*classSizes[pg.kind] == off && slot < uint32(pg.bump) && pg.used[slot/64]&(1<<(slot%64)) != 0
}

func longestRun(mask uint32) uint8 {
	n := uint8(0)

	for ; mask != 0; n++ {
		mask &= mask >> 1
	}

	return n
}

func (h *Heap) file(s int32) {
	seg := &h.segments[s]
	longest := longestRun(seg.mask)

	if longest == seg.longest {
		return
	}

	if seg.longest != 0 {
		if seg.prev != noPage {
			h.segments[seg.prev].next = seg.next
		} else {
			h.runs[seg.longest] = seg.next
		}

		if seg.next != noPage {
			h.segments[seg.next].prev = seg.prev
		}
	}

	seg.longest = longest

	if longest != 0 {
		seg.prev, seg.next = noPage, h.runs[longest]

		if seg.next != noPage {
			h.segments[seg.next].prev = s
		}

		h.runs[longest] = s
	}
}

func (h *Heap) releasePages(first int32, count uint32) {
	for q := first; q < first+int32(count); q++ {
		h.pages[q].kind = pageFree
		h.segments[q/segmentPages].mask |= 1 << (q % segmentPages)
	}

	for s := first / segmentPages; s <= (first+int32(count)-1)/segmentPages; s++ {
		h.file(s)
	}
}

func (h *Heap) markRun(first int32, count uint32) {
	h.pages[first].kind, h.pages[first].run = pageRun, count

	for q := first + 1; q < first+int32(count); q++ {
		h.pages[q].kind = pageTail
	}
}

func (h *Heap) list(cls int, page int32) {
	pg, c := &h.pages[page], &h.classes[cls]

	pg.listed, pg.prev, pg.next = true, noPage, c.partial

	if c.partial != noPage {
		h.pages[c.partial].prev = page
	}

	c.partial = page
}

func (h *Heap) unlist(cls int, page int32) {
	pg, c := &h.pages[page], &h.classes[cls]

	pg.listed = false

	if pg.prev != noPage {
		h.pages[pg.prev].next = pg.next
	} else {
		c.partial = pg.next
	}

	if pg.next != noPage {
		h.pages[pg.next].prev = pg.prev
	}
}

func (h *Heap) grainOf(page int32, ptr uint32) (uint32, bool) {
	pg := &h.pages[page]
	off := ptr - h.address(page)
	g := off / packGrain

	return g, off%packGrain == 0 && g < uint32(pg.bump) && pg.used[g/64]&(1<<(g%64)) != 0
}

func packedEnd(pg *HeapPage, g uint32) uint32 {
	from := g + 1

	for w := from / 64; w < uint32(len(pg.used)); w++ {
		word := pg.used[w]

		if w == from/64 {
			word &= ^uint64(0) << (from % 64)
		}

		if word != 0 {
			return min(w*64+uint32(bits.TrailingZeros64(word)), uint32(pg.bump))
		}
	}

	return uint32(pg.bump)
}

func (h *Heap) freeze() {
	h.packing = false

	if page := h.packPage; page != noPage {
		h.packPage = noPage

		if h.pages[page].live == 0 {
			h.releasePages(page, 1)
		}
	}
}

func pageRound(n uint32) uint64 {
	return (uint64(n) + 4095) &^ 4095
}

func (h *Heap) clone() *Heap {
	if h == nil {
		return nil
	}

	c := *h

	c.pages = slices.Clone(h.pages)

	for i := range c.pages {
		c.pages[i].freed = slices.Clone(c.pages[i].freed)
		c.pages[i].used = slices.Clone(c.pages[i].used)
	}

	c.segments = slices.Clone(h.segments)

	return &c
}

func alignment(align uint32, pointer bool) bool {
	return align != 0 && align&(align-1) == 0 && (!pointer || align%4 == 0)
}
