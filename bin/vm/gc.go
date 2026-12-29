package main

import (
	"encoding/binary"
	"fmt"
	"math"
	"math/bits"
	"slices"
	"sync"
	"unsafe"
)

// The memory of a program with a GC (lib/sk/kernel.sk). There is no malloc in
// it. From low on it is one thing after another, each with a head of its map and
// its size: a piece for the frames of its functions, what there was at the last
// collection, and what was made since, from young on. The program makes a thing
// itself while there is room till end, and asks the kernel past it.
//
// Most of what is made is soon needed by nobody, so mostly only the young is
// collected: what lives of it is put after the old, and is old too. What the old
// has of the young is known by the notes that the program makes: a byte for each
// page a ref was put in, at the very start of its memory.
//
// When there is as much of the old as there was twice, all of it is collected,
// and that is a move of the process: what is below low goes to the new place as
// it is, and after it only what lives. The place it was in is free whole, and the
// process has no more after it than it is to need soon: its code is compiled to
// hold with that (--shrinks of aot). It costs as much as what lives. When there is
// no place for it to go to, what lives goes down where it is.
//
// A map is of what is one after another in a thing: how far from one to the next,
// how many pointers are in one, and where each is. A pointer is to where a thing
// begins, or, when it is said a byte past, to anywhere: in a thing or right after
// it, in a frame, or below low, where nothing moves.
//
// The frames are one under another from the end of their piece: a map of each,
// where that of who called is, and what is in it. When they are more than the
// piece has room for, the next are in another.

// Where in what the library says of its heap (Heap in lib/sk/kernel.sk).
const (
	heapTop   = 0
	heapEnd   = 4
	heapStack = 8
	heapLimit = 12
	heapRoots = 16
	heapItems = 20
	heapCount = 24
	heapErrno = 28
	heapSaid  = 32
)

const (
	keptHead = 8 // the map of a thing and its size, before it

	// How much is made between two collections of it: as much as there is of the
	// old, within these.
	keptYoung     = 2 << 20
	keptYoungMost = 8 << 20
	// The least that gets old between two collections of all, and the growth
	// factor over live data before collecting all.
	keptLeast  = 8 << 20
	keptGrowth = 3

	// The first piece for frames, and what is under them always: a function that
	// calls nobody asks for no more (FRAME_SPARE in bin/shiton/wasm.sk).
	keptStack = 32 << 10
	keptSpare = 4 << 10

	// The pages of what is noted, and how many of these there are: another is as
	// one so many before it. Starts are tracked per 512-byte block (keptBlock).
	keptPage  = 12
	keptBlock = 9
	keptMarks = 64 << 10

	// How many things are known at once to live and are not looked into yet.
	keptTodo = 64 << 10

	// Bit 31 of a map's count says tagged-union descriptors follow the flat
	// offsets; bit 30 says the map is a 4-word FAM descriptor
	// [tailOff, keptFam, headMap, tailMap]; bit 31 of a descriptor's tag
	// offset says the tag is u16 (else u8).
	// A header map of keptDynamic (2) means each 4-byte word in the object is
	// tagged by 1 bit in the dynamic pointer bitmap (tagsAt / tagsCap).
	keptTagged  = uint32(1 << 31)
	keptFam     = uint32(1 << 30)
	keptWide    = uint32(1 << 31)
	keptDynamic = uint32(2)
)

type Kept struct {
	at    uint32 // where the library says how full its heap is
	low   uint32
	young uint32
	limit uint32 // where young is when all is collected
	whole bool   // all is collected next
	times uint32 // the collections there were
	// The pieces for frames, the first of them with the oldest.
	stacks []KeptStack
	// Of each page before young, the thing that is where it starts.
	starts []uint32
	// A handler of a signal is running: who it came upon may have pointers
	// that are in no frame, so nothing moves.
	shut int

	manual  bool
	realEnd uint32
	debug   *MemDebug

	// Optional 1-bit-per-4-byte-word dynamic pointer bitmap for C objects.
	// tagsState (< low) holds [base: u32, cap: u32]; tagsAt is an of==0 object
	// in the GC heap holding the bitmap bytes.
	tagsState uint32
	tagsAt    uint32
	tagsCap   uint32
}

// KeptStack is a piece for frames, from its first byte till where the first is.
type KeptStack struct {
	low, high uint32
}

func keptSize(size uint32) uint64 {
	return keptHead + (uint64(size)+7)&^7
}

// begin starts the heap of a program with a GC, which says how full it is at at.
func (p *Process) begin(at, size uint32) {
	base, ok := p.inst.globalExport("__heap_base")

	if !ok || p.kept != nil || p.heap != nil || p.shadow() != nil || base < keptMarks {
		p.crash("gc: not a program with a GC", SIGABRT)
	}

	// What the kernel itself makes in a program is in the heap of malloc, which
	// is of so much here, and what main is given is after it: all that stays.
	p.span(at, heapSaid)
	p.heapInit()
	p.errnoAt = at + heapErrno

	argv := p.image.argv
	envp := p.image.envp
	items := base + fitSize
	envAt := (uint64(items) + stringsSize(argv) + 7) &^ 7
	low := (envAt + stringsSize(envp) + 7) &^ 7

	if !p.ensure(low) {
		p.exitWith(SIGABRT)
	}

	p.putStrings(items, argv)
	p.putStrings(uint32(envAt), envp)
	p.environAt = uint32(envAt)

	if argv.count > 0 {
		p.nameAt = p.nameOf(items)
	}

	k := &Kept{at: at, low: uint32(low), young: uint32(low)}

	if memDebugOn {
		k.debug = newMemDebug(p, "gc")
	}

	p.kept = k
	p.put32(at+heapItems, items)
	p.put32(at+heapCount, uint32(argv.count))
	p.moreStack(uint64(size))
	p.nursery(k.young)

	k.limit = k.young + keptLeast
}

func (p *Process) keeper() *Kept {
	if p.kept == nil {
		p.crash("gc: not a program with a GC", SIGABRT)
	}

	return p.kept
}

func (k *Kept) clone(p *Process) *Kept {
	if k == nil {
		return nil
	}

	c := *k
	c.stacks = slices.Clone(k.stacks)
	c.starts = slices.Clone(k.starts)
	c.debug = nil

	if memDebugOn {
		c.debug = newMemDebug(p, "gc")
	}

	return &c
}

func (p *Process) keptBroken() {
	p.crash("gc: the heap is broken", SIGABRT)
}

// keptTop is where the next thing is, as the program says.
func (p *Process) keptTop() uint32 {
	k := p.keeper()
	top := p.u32(k.at + heapTop)

	if top < k.young || top&7 != 0 || uint64(top) > uint64(len(p.mem())) {
		p.keptBroken()
	}

	return top
}

// libc__kernel_gc_new makes a thing when there is no room for it.
func (p *Process) libc__kernel_gc_new(size, of uint32) uint32 {
	k := p.keeper()

	if size > 1<<30 {
		p.crash("out of memory", SIGABRT)
	}

	need := keptSize(size)

	if k.debug != nil {
		at := p.keptTop()
		end := uint64(at) + need

		if end <= uint64(k.realEnd) {
			b := p.span(at, uint32(need))

			binary.LittleEndian.PutUint32(b, of)
			binary.LittleEndian.PutUint32(b[4:], size)
			clear(b[keptHead:])
			p.put32(k.at+heapTop, uint32(end))
			p.put32(k.at+heapEnd, uint32(end))
			k.debug.allocGC(at, uint32(need), of, p.inst.memory.pages)

			return at + keptHead
		}
	}

	if !k.manual {
		p.collect(need, false)
	}

	at := p.keptTop()
	end := uint64(at) + need

	if end > math.MaxUint32 || !p.ensure(end) {
		// There may be room when nothing is kept that is needed by nobody.
		p.collect(need, true)

		at = p.keptTop()
		end = uint64(at) + need

		if end > math.MaxUint32 || !p.ensure(end) {
			p.crash("out of memory", SIGABRT)
		}
	}

	b := p.span(at, uint32(need))

	binary.LittleEndian.PutUint32(b, of)
	binary.LittleEndian.PutUint32(b[4:], size)
	clear(b[keptHead:])

	if !k.manual && at == k.young && need > keptYoung/4 {
		// It is not moved soon.
		k.holds(at, uint32(end))
	}

	p.nursery(uint32(end))

	if k.debug != nil {
		k.debug.allocGC(at, uint32(need), of, p.inst.memory.pages)
	}

	return at + keptHead
}

func (p *Process) libc__kernel_gc_collect(whole uint32) {
	k := p.keeper()
	p.collect(0, whole != 0)

	if k.manual {
		want := (uint64(k.young) + uint64(keptMost(k.young-k.low)) + pageSize - 1) / pageSize
		if p.inst.memory.pages > want+256 {
			p.inst.cut(want)
			p.inst.pool.less(p.inst.extent, uint64(len(p.inst.region)))
		}
	}

	p.nursery(k.young)
}

func (p *Process) libc__kernel_gc_manual(on uint32) {
	k := p.keeper()
	k.manual = on != 0
}

func (p *Process) libc__kernel_gc_tags(state uint32) {
	k := p.keeper()

	if state&3 != 0 || uint64(state)+8 > uint64(k.low) {
		p.keptBroken()
	}

	if k.tagsState != 0 {
		if k.tagsState != state {
			p.keptBroken()
		}

		return
	}

	k.tagsState = state
	top := p.keptTop()
	p.nursery(top)
}

func tagsNeeded(bytes uint64) uint32 {
	// Include 8 trailing guard bytes so unaligned 8-byte u64 tag reads at
	// (addr >> 5) stay strictly in bounds up to the end of linear memory.
	return uint32((((bytes + 31) >> 5) + 15) &^ 7)
}

func tagBit(tags []byte, addr, base uint32) bool {
	if addr < base {
		return false
	}

	d := addr - base
	i := d >> 5

	return i < uint32(len(tags)) && tags[i]&(1<<((d>>2)&7)) != 0
}

func setTagBit(tags []byte, addr, base uint32) {
	d := addr - base
	i := d >> 5

	if i < uint32(len(tags)) {
		tags[i] |= 1 << ((d >> 2) & 7)
	}
}

func clearTagBit(tags []byte, addr, base uint32) {
	d := addr - base
	i := d >> 5

	if i < uint32(len(tags)) {
		tags[i] &^= 1 << ((d >> 2) & 7)
	}
}

// copyTagBits copies 1-bit-per-4-byte-word tags for [srcAddr..srcAddr+size)
// into [dstAddr..dstAddr+size). Caller must ensure dst is pre-cleared if
// clearZero is false; when clearZero is true, 0 bits are also written.
func copyTagBits(dst []byte, dstBase, dstAddr uint32, src []byte, srcBase, srcAddr, size uint32, clearZero bool) {
	n := size &^ 3
	if n == 0 || srcAddr < srcBase || dstAddr < dstBase {
		return
	}

	off := uint32(0)

	if (dstAddr-dstBase)&31 == (srcAddr-srcBase)&31 {
		for off < n && (srcAddr+off-srcBase)&31 != 0 {
			if tagBit(src, srcAddr+off, srcBase) {
				setTagBit(dst, dstAddr+off, dstBase)
			} else if clearZero {
				clearTagBit(dst, dstAddr+off, dstBase)
			}
			off += 4
		}

		if rem := (n - off) >> 5; rem > 0 {
			si := (srcAddr + off - srcBase) >> 5
			di := (dstAddr + off - dstBase) >> 5
			if si < uint32(len(src)) && di < uint32(len(dst)) {
				count := min(rem, uint32(len(src))-si, uint32(len(dst))-di)
				if clearZero {
					copy(dst[di:di+count], src[si:si+count])
				} else {
					i := uint32(0)
					for ; i+8 <= count; i += 8 {
						if w := binary.LittleEndian.Uint64(src[si+i:]); w != 0 {
							cur := binary.LittleEndian.Uint64(dst[di+i:])
							binary.LittleEndian.PutUint64(dst[di+i:], cur|w)
						}
					}
					for ; i < count; i++ {
						if b := src[si+i]; b != 0 {
							dst[di+i] |= b
						}
					}
				}
			}
			off += rem << 5
		}

		for ; off < n; off += 4 {
			if tagBit(src, srcAddr+off, srcBase) {
				setTagBit(dst, dstAddr+off, dstBase)
			} else if clearZero {
				clearTagBit(dst, dstAddr+off, dstBase)
			}
		}

		return
	}

	if !clearZero {
		for off < n && (srcAddr+off-srcBase)&31 != 0 {
			if tagBit(src, srcAddr+off, srcBase) {
				setTagBit(dst, dstAddr+off, dstBase)
			}
			off += 4
		}

		for off+256 <= n {
			si := (srcAddr + off - srcBase) >> 5
			if si+8 > uint32(len(src)) {
				break
			}
			w := binary.LittleEndian.Uint64(src[si:])
			for w != 0 {
				b := uint32(bits.TrailingZeros64(w))
				w &= w - 1
				setTagBit(dst, dstAddr+off+b*4, dstBase)
			}
			off += 256
		}

		for off+32 <= n {
			si := (srcAddr + off - srcBase) >> 5
			if si >= uint32(len(src)) {
				break
			}
			tb := src[si]
			for tb != 0 {
				b := uint32(bits.TrailingZeros8(tb))
				tb &= tb - 1
				setTagBit(dst, dstAddr+off+b*4, dstBase)
			}
			off += 32
		}

		for ; off < n; off += 4 {
			if tagBit(src, srcAddr+off, srcBase) {
				setTagBit(dst, dstAddr+off, dstBase)
			}
		}

		return
	}

	for ; off < n; off += 4 {
		if tagBit(src, srcAddr+off, srcBase) {
			setTagBit(dst, dstAddr+off, dstBase)
		} else {
			clearTagBit(dst, dstAddr+off, dstBase)
		}
	}
}

func clearTagBits(tags []byte, base, addr, size uint32) {
	n := size &^ 3
	if n == 0 || addr < base {
		return
	}

	off := uint32(0)

	for off < n && (addr+off-base)&31 != 0 {
		clearTagBit(tags, addr+off, base)
		off += 4
	}

	if rem := (n - off) >> 5; rem > 0 {
		i := (addr + off - base) >> 5
		if i < uint32(len(tags)) {
			count := min(rem, uint32(len(tags))-i)
			clear(tags[i : i+count])
		}
		off += rem << 5
	}

	for ; off < n; off += 4 {
		clearTagBit(tags, addr+off, base)
	}
}

// syncTags ensures the dynamic tag bitmap covers all of current linear memory.
func (p *Process) syncTags(top *uint32) {
	k := p.kept

	if k.tagsState == 0 {
		return
	}

	memLen := uint64(len(p.mem()))

	if k.tagsAt != 0 && uint64(k.tagsCap)*32 >= memLen {
		return
	}

	wantCap := max(tagsNeeded(memLen), k.tagsCap*2)

	for {
		need := keptSize(wantCap)
		end := uint64(*top) + need

		if end > math.MaxUint32 || !p.ensure(end) {
			p.crash("out of memory", SIGABRT)
		}

		memLen = uint64(len(p.mem()))

		if uint64(wantCap)*32 >= memLen {
			break
		}

		wantCap = tagsNeeded(memLen)
	}

	at := *top
	need := keptSize(wantCap)
	mem := p.mem()

	put32(mem, at, 0)
	put32(mem, at+4, wantCap)
	clear(mem[at+keptHead : at+uint32(need)])

	if k.tagsAt != 0 && k.tagsCap > 0 {
		copy(mem[at+keptHead:], mem[k.tagsAt+keptHead:k.tagsAt+keptHead+k.tagsCap])
	}

	oldTop := at
	*top = at + uint32(need)

	if oldTop == k.young {
		k.holds(oldTop, *top)
	}

	k.tagsAt = at
	k.tagsCap = wantCap
	put32(mem, k.tagsState, at+keptHead)
	put32(mem, k.tagsState+4, wantCap)
}

// keptMost is how much is made between two collections, when there is so much of
// the old.
func keptMost(old uint32) uint32 {
	return min(max(old, keptYoung), keptYoungMost)
}

// nursery is room for what is made next, from top on.
func (p *Process) nursery(top uint32) {
	k := p.keeper()
	most := keptMost(k.young - k.low)
	end := uint64(k.young) + uint64(most)

	if end < uint64(top)+keptYoung/4 {
		if k.manual {
			step := min(max(uint64(top-k.young), uint64(512<<10)), 4<<20)
			end = uint64(top) + step
		} else {
			end = uint64(top) + keptYoung/4
		}
	}

	if each, often := p.chaosCollects(); often {
		end = uint64(top) + uint64(min(each, most))
	}

	// With no room for so much it is for less, or for what there is.
	for size := p.inst.memory.pages * pageSize; !p.ensure(end); {
		if end = uint64(top) + (end-uint64(top))/2; end < size+pageSize {
			end = size
		}
	}

	if k.tagsState != 0 {
		p.syncTags(&top)

		if end < uint64(top) {
			end = uint64(top)
		}

		if !p.ensure(end) {
			end = p.inst.memory.pages * pageSize
		}

		p.syncTags(&top)

		if end < uint64(top) {
			end = uint64(top)
		}
	}

	end32 := uint32(min(end, math.MaxUint32) &^ 7)
	k.realEnd = end32
	p.put32(k.at+heapTop, top)

	if k.debug != nil {
		p.put32(k.at+heapEnd, top)
	} else {
		p.put32(k.at+heapEnd, end32)
	}
}

// holds notes a thing that is old from now on, and is the last of these.
func (k *Kept) holds(at, end uint32) {
	k.starts = covers(k.starts, at, end)
	k.young = end
}

// covers notes on which 128-byte blocks' starts a thing is.
func covers(starts []uint32, at, end uint32) []uint32 {
	first, last := (uint64(at)+1<<keptBlock-1)>>keptBlock, (uint64(end)+1<<keptBlock-1)>>keptBlock
	if last <= first {
		return starts
	}
	if uint64(len(starts)) < last {
		starts = append(starts, make([]uint32, last-uint64(len(starts)))...)
	}
	for block := first; block < last; block++ {
		starts[block] = at
	}

	return starts
}

// ---- the frames -------------------------------------------------------------

// libc__kernel_gc_room makes room for a frame. Nothing is moved: who calls has
// not put its pointers there yet. The first who calls is the start of the program,
// and the heap starts with it.
func (p *Process) libc__kernel_gc_room(at, size uint32) {
	k := p.kept

	if k == nil {
		p.begin(at, size)

		return
	}

	n := k.stackOf(p.u32(k.at + heapStack))

	if n < 0 {
		p.keptBroken()
	}

	// It may be back in one that has room.
	if s := k.stacks[n]; uint64(p.u32(k.at+heapStack)) >= uint64(s.low)+keptSpare+uint64(size) {
		p.put32(k.at+heapLimit, s.low+keptSpare)

		return
	}

	if n+1 < len(k.stacks) {
		if s := k.stacks[n+1]; uint64(s.high-s.low) >= uint64(size)+keptSpare {
			p.useStack(s)

			return
		}
	}

	k.stacks = k.stacks[:n+1]
	p.moreStack(uint64(size))

	// They are in one again when all is collected.
	k.whole = true
	p.put32(k.at+heapTop, k.young)
	p.put32(k.at+heapEnd, k.young)
}

// stackOf is in which piece the last frame is, when it is there.
func (k *Kept) stackOf(at uint32) int {
	for n := len(k.stacks) - 1; n >= 0; n-- {
		if s := k.stacks[n]; at >= s.low && at <= s.high && at&7 == 0 {
			return n
		}
	}

	return -1
}

func (p *Process) useStack(s KeptStack) {
	p.put32(p.kept.at+heapStack, s.high)
	p.put32(p.kept.at+heapLimit, s.low+keptSpare)
}

// moreStack makes a piece for frames, with room for one of a size, after all
// there is.
func (p *Process) moreStack(size uint64) {
	k := p.kept
	room := uint64(keptStack)

	for _, s := range k.stacks {
		room += 2 * uint64(s.high-s.low)
	}

	room = (max(room, size+2*keptSpare) + 7) &^ 7

	at := k.young

	if len(k.stacks) > 0 {
		// What was made since the last collection stays where it is.
		at = p.keptTop()
		m := Collection{p: p, k: k, from: p.mem(), top: at}

		for x := k.young; x < at; {
			end := x + m.sizeAt(x)
			k.holds(x, end)
			x = end
		}
	}

	end := uint64(at) + keptHead + room

	if end > math.MaxUint32 || !p.ensure(end) {
		p.crash("out of memory", SIGABRT)
	}

	p.put32(at, 0)
	p.put32(at+4, uint32(room))
	k.holds(at, uint32(end))

	s := KeptStack{at + keptHead, uint32(end)}

	k.stacks = append(k.stacks, s)
	p.useStack(s)
}

// ---- a collection -----------------------------------------------------------

// Collection is a collection of what is from least on: what lives is put in to,
// where next is the next, as it is in memory from base on.
type Collection struct {
	p        *Process
	k        *Kept
	from, to []byte
	own      []byte // where what is below low is
	least    uint32
	top      uint32 // where what was made ends
	base     uint32
	next     uint32
	frames   []uint32 // the last first
	starts   []uint32 // as those of the heap, of what lives
	fresh    []uint32 // as those of the heap, of the young, once asked for
	// All is collected: the pieces for frames there were, and how far each went.
	// The pieces hold frames from the lasts on.
	stacks []KeptStack
	lasts  []uint32
	went   []uint32

	// All is collected where it is: what lives is marked, and then each pointer
	// is told where that is to be.
	marks, tells bool
	todo         []uint32
	missed       uint32 // the first of those there was no room for in todo
	lines        []KeptLine
	nextObj      map[uint32]MemObj

	// Dynamic 1-bit-per-4-byte-word tag bitmaps when k.tagsState != 0.
	oldTags     []byte
	newTags     []byte
	newTagsBase uint32
}

// KeptLine is of 64 times 8 bytes: which of them live, and how many bytes do that
// are before them.
type KeptLine struct {
	lives  uint64
	before uint32
}

// keptSpares are where what lives of the young is put before it is put back.
var keptSpares = sync.Pool{New: func() any { return new([]byte) }}
var keptTagSpares = sync.Pool{New: func() any { return new([]byte) }}
var keptFreshSpares = sync.Pool{New: func() any { return new([]uint32) }}

// collect makes room for need: of the young, or of all when it is time.
func (p *Process) collect(need uint64, whole bool) {
	k := p.keeper()
	top := p.keptTop()

	if k.shut > 0 {
		return
	}

	k.times++
	whole = whole || k.whole || uint64(k.young)+need > uint64(k.limit)

	if _, often := p.chaosCollects(); often {
		whole = whole || k.times%4 == 0
	}

	if whole {
		p.collectAll(top, need)
	} else if top > k.young {
		p.collectYoung(top)
	}
}

func (p *Process) collectYoung(top uint32) {
	k := p.kept
	spare := keptSpares.Get().(*[]byte)

	if len(*spare) < keptYoung {
		*spare = make([]byte, keptYoung)
	}

	mem := p.mem()
	oldYoung := k.young
	m := Collection{p: p, k: k, from: mem, to: *spare, own: mem, least: k.young, top: top, base: k.young, next: k.young, starts: k.starts}

	var tagSpare *[]byte

	if k.tagsState != 0 && k.tagsAt != 0 {
		m.oldTags = mem[k.tagsAt+keptHead : k.tagsAt+keptHead+k.tagsCap]
		m.newTagsBase = k.young &^ 31
		need := int(tagsNeeded(uint64(top - m.newTagsBase)))
		tagSpare = keptTagSpares.Get().(*[]byte)
		if len(*tagSpare) < need {
			*tagSpare = make([]byte, max(need, int(tagsNeeded(keptYoung))))
		}
		m.newTags = (*tagSpare)[:need]
	}

	if k.debug != nil && !k.debug.skip {
		m.nextObj = make(map[uint32]MemObj, 256)
	}

	m.chain()
	m.roots()

	newTagsObj := k.tagsAt

	if k.tagsState != 0 && k.tagsAt >= k.young {
		newTagsObj = m.moved(k.tagsAt)
	}

	for _, f := range m.frames {
		m.points(&m.from, get32(mem, f), f, get32(mem, get32(mem, f)))
	}

	m.noted()
	m.lives()

	if m.next > k.young {
		copy(mem[k.young:], m.to[:m.next-k.young])
	}

	if k.tagsState != 0 && k.tagsAt != 0 {
		if k.tagsAt >= k.young {
			k.tagsAt = newTagsObj
			put32(mem, k.tagsState, k.tagsAt+keptHead)
		}

		dstTags := mem[k.tagsAt+keptHead : k.tagsAt+keptHead+k.tagsCap]

		if m.next > k.young {
			copyTagBits(dstTags, 0, k.young, m.newTags, m.newTagsBase, k.young, m.next-k.young, true)
		}

		if top > m.next {
			clearTagBits(dstTags, 0, m.next, top-m.next)
		}

		if tagSpare != nil {
			used := min(len(m.newTags), int(tagsNeeded(uint64(m.next-m.newTagsBase))))
			clear(m.newTags[:used])
			if cap(m.newTags) > cap(*tagSpare) {
				*tagSpare = m.newTags
			}
			if len(*tagSpare) <= int(tagsNeeded(keptYoungMost)) {
				keptTagSpares.Put(tagSpare)
			}
		}
	}

	marks := min((uint64(len(mem))+1<<keptPage-1)>>keptPage, keptMarks)
	clear(mem[:marks])

	*spare = m.to

	if len(*spare) <= keptYoungMost {
		keptSpares.Put(spare)
	}

	if m.fresh != nil && cap(m.fresh) <= (keptYoungMost>>keptBlock)+2 {
		fp := new([]uint32)
		*fp = m.fresh[:cap(m.fresh)]
		keptFreshSpares.Put(fp)
	}

	p.keptTrace("the young", m.next-k.young, top-k.young, len(m.frames))

	if k.debug != nil {
		k.debug.afterYoung(oldYoung, m.nextObj, m.next-k.low, top-k.low, p.inst.memory.pages)
	}

	k.starts, k.young = m.starts, m.next
	p.put32(k.at+heapTop, k.young)
}

// collectAll leaves only what lives, with room for need after it: the process
// moves where there is no more than that, or, with no place for it, it slides.
func (p *Process) collectAll(top uint32, need uint64) {
	k, i := p.kept, p.inst
	m := Collection{p: p, k: k, from: i.mem, own: i.mem, least: k.low, top: top}

	if k.debug != nil && !k.debug.skip {
		m.nextObj = make(map[uint32]MemObj, len(k.debug.objs))
	}

	m.chain()

	// The new piece for frames may be more than there were, and all may live.
	stack, more := m.stack()
	ok := p.ensure(uint64(top) + more)
	used := uint64(len(i.region))
	base := i.below + distanceOf(i.obj.meta.instanceSize)
	at := uint64(0)

	if ok && !p.chaosSlides() {
		at, ok = i.pool.elsewhere(i.extent, used)
	} else {
		ok = false
	}

	m.from = i.mem
	how := "in place"

	if k.tagsState != 0 && k.tagsAt != 0 {
		m.oldTags = slices.Clone(m.from[k.tagsAt+keptHead : k.tagsAt+keptHead+k.tagsCap])
		m.newTags = make([]byte, tagsNeeded(uint64(top)+more))
		copyTagBits(m.newTags, 0, keptMarks, m.oldTags, 0, keptMarks, k.low-keptMarks, false)
	}

	if ok {
		i.shift(at, base+uint64(k.low), used)

		m.to, m.own = i.mem, i.mem
		how = "moved"

		m.settle(stack)
		m.roots()
		m.lives()

		// Clear stale bytes from the moved region and settle the pool extent
		// before p.ensure() below can grow memory.
		clear(i.region[base+uint64(m.next):])
		i.pool.settle(i.extent, uint64(len(i.region)))
	} else {
		m.to, m.own = i.mem, i.mem

		m.slide(stack)
	}

	had := i.memory.pages
	wantPages := (uint64(m.next) + need + uint64(keptMost(m.next-k.low)) + pageSize - 1) / pageSize

	if k.tagsState != 0 {
		wantPages = max(wantPages, i.obj.meta.memory.min)
		tagCap := tagsNeeded(wantPages * pageSize)

		for {
			endWithTags := uint64(m.next) + keptSize(tagCap)
			np := max((endWithTags+need+uint64(keptMost(uint32(endWithTags)-k.low))+pageSize-1)/pageSize, i.obj.meta.memory.min)
			nc := tagsNeeded(np * pageSize)

			if nc <= tagCap {
				wantPages = np

				break
			}

			tagCap = nc
		}

		needTags := keptSize(tagCap)

		if uint64(m.next)+needTags > math.MaxUint32 || !p.ensure(uint64(m.next)+needTags) {
			p.crash("out of memory", SIGABRT)
		}

		tagObj := m.next
		put32(i.mem, tagObj, 0)
		put32(i.mem, tagObj+4, tagCap)
		clear(i.mem[tagObj+keptHead : tagObj+uint32(needTags)])
		copy(i.mem[tagObj+keptHead:], m.newTags[:min(len(m.newTags), int(tagCap))])
		m.starts = covers(m.starts, tagObj, tagObj+uint32(needTags))
		k.tagsAt = tagObj
		k.tagsCap = tagCap
		m.next = tagObj + uint32(needTags)
		put32(i.mem, k.tagsState, tagObj+keptHead)
		put32(i.mem, k.tagsState+4, tagCap)
	}

	i.cut(wantPages)
	clear(i.mem[:keptMarks])
	i.pool.less(i.extent, uint64(len(i.region)))

	p.keptTrace(fmt.Sprintf("all, %s, in %d pages of %d,", how, i.memory.pages, had), m.next-k.low, top-k.low, len(m.frames))

	if k.debug != nil {
		k.debug.afterAll(m.nextObj, m.next-k.low, top-k.low, i.memory.pages)
	}

	k.starts, k.young, k.whole = m.starts, m.next, false
	k.limit = uint32(min(uint64(m.next)+max(keptGrowth*uint64(m.next-k.low), keptLeast), math.MaxUint32))
	p.put32(k.at+heapTop, k.young)
}

func (p *Process) keptTrace(what string, lives, of uint32, frames int) {
	if p.traces(TRACE_PROCESS) {
		p.trace(TRACE_PROCESS, fmt.Sprintf("gc: of %s %d bytes of %d live, %d frames", what, lives, of, frames))
	}
}

func get32(b []byte, at uint32) uint32 {
	return binary.LittleEndian.Uint32(b[at:])
}

func put32(b []byte, at, v uint32) {
	binary.LittleEndian.PutUint32(b[at:], v)
}

// sizeAt is how much of a thing there is, with its head, where it was.
func (m *Collection) sizeAt(at uint32) uint32 {
	if uint64(at)+keptHead > uint64(m.top) {
		m.p.keptBroken()
	}

	size := keptSize(get32(m.from, at+4))

	if uint64(at)+size > uint64(m.top) {
		m.p.keptBroken()
	}

	return uint32(size)
}

// chain finds the frames, the last first. In a piece each is right under who
// called it, and the first in one is of who is in a piece before it.
func (m *Collection) chain() {
	f := get32(m.from, m.k.at+heapStack)
	n := m.k.stackOf(f)

	if n < 0 {
		m.p.keptBroken()
	}

	for {
		s := m.k.stacks[n]

		for f < s.high {
			of := get32(m.from, f)

			if s.high-f < keptHead || uint64(of)+8 > uint64(m.k.low) {
				m.p.keptBroken()
			}

			size := get32(m.own, of)

			if size < keptHead || size&7 != 0 || size > s.high-f {
				m.p.keptBroken()
			}

			m.frames = append(m.frames, f)
			f += size
		}

		if n == 0 {
			return
		}

		if len(m.frames) == 0 {
			m.p.keptBroken()
		}

		// Who called is the last in one before.
		f = get32(m.from, m.frames[len(m.frames)-1]+4)

		was := m.k.stackOf(f)

		if was < 0 || was >= n {
			m.p.keptBroken()
		}

		n = was
	}
}

// stack is how large the one piece for all the frames is to be, and by how much
// that is more than all there are.
func (m *Collection) stack() (room, more uint64) {
	used, had := uint64(0), uint64(0)

	m.stacks, m.lasts = m.k.stacks, make([]uint32, len(m.k.stacks))

	for n, s := range m.stacks {
		had += keptHead + uint64(s.high-s.low)
		m.lasts[n] = s.high
	}

	for _, f := range m.frames {
		n := m.k.stackOf(f)
		m.lasts[n] = min(m.lasts[n], f)
	}

	for n, s := range m.stacks {
		used += uint64(s.high - m.lasts[n])
	}

	room = max(keptStack, 2*used+2*keptSpare)

	return room, max(keptHead+room, had) - had
}

// settle puts all the frames in one new piece, and says to each where they are.
func (m *Collection) settle(room uint64) {
	k := m.k
	end := uint64(k.low) + keptHead + room
	at := uint32(end)

	m.went = make([]uint32, len(m.stacks))

	for n, s := range m.stacks {
		m.went[n] = at - s.high
		at -= s.high - m.lasts[n]
		copy(m.to[at:], m.from[m.lasts[n]:s.high])
	}

	put32(m.to, k.low, 0)
	put32(m.to, k.low+4, uint32(room))
	m.starts = covers(nil, k.low, uint32(end))
	m.next = uint32(end)

	for _, f := range m.frames {
		now := f + m.went[k.stackOf(f)]
		size := get32(m.own, get32(m.to, now))

		put32(m.to, now+4, now+size)
		m.points(&m.to, get32(m.to, now), now, size)
	}

	k.stacks = []KeptStack{{k.low + keptHead, uint32(end)}}
	put32(m.to, k.at+heapStack, at)
	put32(m.to, k.at+heapLimit, k.stacks[0].low+keptSpare)
}

// roots are the pointers in what the program has of its own.
func (m *Collection) roots() {
	if at := get32(m.own, m.k.at+heapRoots); at != 0 {
		low := uint64(m.k.low)

		if uint64(at)+4 > low {
			m.p.keptBroken()
		}

		raw := get32(m.own, at)
		count := raw &^ keptTagged

		if uint64(at)+4+4*uint64(count) > low {
			m.p.keptBroken()
		}

		for n := range count {
			x := get32(m.own, at+4+4*n)

			if uint64(x&^1)+4 > low {
				m.p.keptBroken()
			}

			m.point(&m.own, x&^1, x&1 != 0)
		}

		if raw&keptTagged != 0 {
			pos := uint64(at) + 4 + 4*uint64(count)

			if pos+4 > low {
				m.p.keptBroken()
			}

			tagCount := get32(m.own, uint32(pos))
			pos += 4

			if pos+16*uint64(tagCount) > low {
				m.p.keptBroken()
			}

			tags := unsafe.Slice((*uint32)(unsafe.Pointer(&m.own[pos])), 4*tagCount)

			for i := 0; i < len(tags); i += 4 {
				if sub, subAt := m.tagged(m.own, 0, m.k.low, tags[i:i+4]); sub != 0 {
					m.points(&m.own, sub, subAt, get32(m.own, sub))
				}
			}
		}
	}

	if m.oldTags != nil && m.k.low > keptMarks {
		if m.least == m.k.low {
			m.scanDynamic(&m.own, 0, keptMarks, m.k.low-keptMarks, m.oldTags, 0)
		} else {
			marks := m.own[:keptMarks]
			end := (uint64(m.k.low) + 1<<keptPage - 1) >> keptPage

			for page := uint64(keptMarks) >> keptPage; page < end; {
				if page&7 == 0 && page+8 <= end && binary.LittleEndian.Uint64(marks[page%keptMarks:]) == 0 {
					page += 8

					continue
				}

				if marks[page%keptMarks] != 0 {
					from := max(uint32(page<<keptPage), keptMarks)
					to := min(uint32((page+1)<<keptPage), m.k.low)
					m.scanDynamic(&m.own, 0, from, to-from, m.oldTags, 0)
				}

				page++
			}
		}
	}
}

func (m *Collection) scanDynamic(in *[]byte, baseAddr, at, size uint32, tags []byte, tagsBase uint32) {
	n := size &^ 3
	if n == 0 {
		return
	}

	guestAt := baseAddr + at
	if guestAt < tagsBase {
		return
	}

	off := uint32(0)

	for off < n && (guestAt+off-tagsBase)&31 != 0 {
		if tagBit(tags, guestAt+off, tagsBase) {
			if to := get32(*in, at+off); to-m.least <= m.top-m.least {
				m.point(in, at+off, true)
			}
		}
		off += 4
	}

	for off+256 <= n {
		bi := (guestAt + off - tagsBase) >> 5
		if bi+8 > uint32(len(tags)) {
			break
		}
		w := binary.LittleEndian.Uint64(tags[bi:])
		for w != 0 {
			b := uint32(bits.TrailingZeros64(w))
			w &= w - 1
			o := off + b*4
			if to := get32(*in, at+o); to-m.least <= m.top-m.least {
				m.point(in, at+o, true)
			}
		}
		off += 256
	}

	for off+32 <= n {
		bi := (guestAt + off - tagsBase) >> 5
		if bi >= uint32(len(tags)) {
			break
		}
		tb := tags[bi]
		for tb != 0 {
			b := uint32(bits.TrailingZeros8(tb))
			tb &= tb - 1
			o := off + b*4
			if to := get32(*in, at+o); to-m.least <= m.top-m.least {
				m.point(in, at+o, true)
			}
		}
		off += 32
	}

	for ; off < n; off += 4 {
		if tagBit(tags, guestAt+off, tagsBase) {
			if to := get32(*in, at+off); to-m.least <= m.top-m.least {
				m.point(in, at+off, true)
			}
		}
	}
}

// noted moves what is young of what the old has in the pages the program noted.
func (m *Collection) noted() {
	marks := m.own[:keptMarks]
	end := (uint64(m.least) + 1<<keptPage - 1) >> keptPage

	for page := uint64(m.k.low) >> keptPage; page < end; {
		if page&7 == 0 && page+8 <= end && binary.LittleEndian.Uint64(marks[page%keptMarks:]) == 0 {
			page += 8

			continue
		}

		if marks[page%keptMarks] != 0 {
			m.page(uint32(page))
		}

		page++
	}
}

func (m *Collection) page(page uint32) {
	from := max(page<<keptPage, m.k.low)
	end := uint32(min(uint64(page+1)<<keptPage, uint64(m.least)))
	at := m.k.low

	if from > at {
		at = m.k.starts[from>>keptBlock]
	}

	for at < end {
		size := m.sizeAt(at)

		if of := get32(m.from, at); of != 0 {
			if of == keptDynamic {
				if m.oldTags != nil {
					objFrom := (max(at+keptHead, from) + 3) &^ 3
					objEnd := min(at+keptHead+(get32(m.from, at+4)&^3), end)

					if objFrom < objEnd {
						m.scanDynamic(&m.from, 0, objFrom, objEnd-objFrom, m.oldTags, 0)
					}
				}
			} else {
				m.part(of, at+keptHead, get32(m.from, at+4), from, end)
			}
		}

		at += size
	}
}

// part moves what is pointed to from a thing, but only from where it is within a
// page: each pointer is seen once, for then it is to where nothing was yet.
func (m *Collection) part(of, at, size, from, end uint32) {
	if tailOff, headMap, tailMap, ok := m.fam(of); ok {
		if headMap != 0 {
			headSize := m.famHeadSize(headMap, tailOff, size)

			if at < end && at+headSize > from {
				m.part(headMap, at, headSize, from, end)
			}
		}

		if tailMap != 0 && size > tailOff {
			if at+tailOff < end && at+size > from {
				m.part(tailMap, at+tailOff, size-tailOff, from, end)
			}
		}

		return
	}

	each, leaves, tags := m.leaves(of)

	if at < from {
		n := (from - at) / each * each

		if n >= size {
			return
		}

		at, size = at+n, size-n
	}

	for ; size >= each && at < end; size -= each {
		for _, x := range leaves {
			off := x &^ 1

			if off >= each {
				m.p.keptBroken()
			}

			if at+off >= from && at+off < end {
				m.point(&m.from, at+off, x&1 != 0)
			}
		}

		for i := 0; i < len(tags); i += 4 {
			if sub, subAt := m.tagged(m.from, at, each, tags[i:i+4]); sub != 0 {
				m.part(sub, subAt, get32(m.own, sub), from, end)
			}
		}

		at += each
	}
}

// lives moves what those that were moved have, one after another.
func (m *Collection) lives() {
	at := m.base

	if m.went != nil {
		at = m.k.stacks[0].high
	}

	for at < m.next {
		size := get32(m.to, at-m.base+4)

		if of := get32(m.to, at-m.base); of != 0 {
			if of == keptDynamic {
				if m.newTags != nil {
					m.scanDynamic(&m.to, m.base, at-m.base+keptHead, size, m.newTags, m.newTagsBase)
				}
			} else {
				m.points(&m.to, of, at-m.base+keptHead, size)
			}
		}

		at += uint32(keptSize(size))
	}
}

// fam checks whether map of is a 4-word FAM descriptor:
// [tailOff, keptFam, headMap, tailMap].
func (m *Collection) fam(of uint32) (uint32, uint32, uint32, bool) {
	low := uint64(m.k.low)

	if of&3 != 0 || uint64(of)+8 > low {
		m.p.keptBroken()
	}

	raw := get32(m.own, of+4)

	if raw&keptFam == 0 {
		return 0, 0, 0, false
	}

	if raw != keptFam || uint64(of)+16 > low {
		m.p.keptBroken()
	}

	return get32(m.own, of), get32(m.own, of+8), get32(m.own, of+12), true
}

func (m *Collection) famHeadSize(headMap, tailOff, size uint32) uint32 {
	low := uint64(m.k.low)

	if headMap&3 != 0 || uint64(headMap)+8 > low || get32(m.own, headMap+4)&keptFam != 0 {
		m.p.keptBroken()
	}

	headSize := get32(m.own, headMap)

	if headSize > tailOff || headSize > size {
		m.p.keptBroken()
	}

	return headSize
}

// leaves are what a map says: flat pointer offsets, and any tagged-union
// descriptors (four words each: tagAt, payAt, variants, table).
func (m *Collection) leaves(of uint32) (uint32, []uint32, []uint32) {
	low := uint64(m.k.low)

	if of&3 != 0 || uint64(of)+8 > low {
		m.p.keptBroken()
	}

	each, raw := get32(m.own, of), get32(m.own, of+4)

	if raw&keptFam != 0 {
		m.p.keptBroken()
	}

	count := raw &^ keptTagged

	if each < 4 || count > each/4 || uint64(of)+8+4*uint64(count) > low {
		m.p.keptBroken()
	}

	flat := unsafe.Slice((*uint32)(unsafe.Pointer(&m.own[of])), 2+count)[2:]

	if raw&keptTagged == 0 {
		return each, flat, nil
	}

	pos := uint64(of) + 8 + 4*uint64(count)

	if pos+4 > low {
		m.p.keptBroken()
	}

	tagCount := get32(m.own, uint32(pos))
	pos += 4

	if pos+16*uint64(tagCount) > low {
		m.p.keptBroken()
	}

	return each, flat, unsafe.Slice((*uint32)(unsafe.Pointer(&m.own[pos])), 4*tagCount)
}

// tagged reads a union's tag in in[at:at+each] and returns the active variant's
// map and payload offset, or 0 when that variant holds no pointers.
func (m *Collection) tagged(in []byte, at, each uint32, d []uint32) (uint32, uint32) {
	tagOff := d[0] &^ keptWide
	wide := d[0]&keptWide != 0
	payOff, variants, table := d[1], d[2], d[3]
	tagSize := uint32(1)

	if wide {
		tagSize = 2
	}

	if uint64(tagOff)+uint64(tagSize) > uint64(each) || payOff > each || variants == 0 {
		m.p.keptBroken()
	}

	if table&3 != 0 || uint64(table)+4*uint64(variants) > uint64(m.k.low) {
		m.p.keptBroken()
	}

	var tag uint32

	if wide {
		tag = uint32(binary.LittleEndian.Uint16(in[at+tagOff:]))
	} else {
		tag = uint32(in[at+tagOff])
	}

	if tag >= variants {
		m.p.keptBroken()
	}

	sub := get32(m.own, table+4*tag)

	if sub == 0 {
		return 0, 0
	}

	if sub&3 != 0 || uint64(sub)+8 > uint64(m.k.low) {
		m.p.keptBroken()
	}

	if uint64(payOff)+uint64(get32(m.own, sub)) > uint64(each) {
		m.p.keptBroken()
	}

	return sub, at + payOff
}

// points moves what is pointed to from so many bytes, by a map.
func (m *Collection) points(in *[]byte, of, at, size uint32) {
	if tailOff, headMap, tailMap, ok := m.fam(of); ok {
		if headMap != 0 {
			headSize := m.famHeadSize(headMap, tailOff, size)
			m.points(in, headMap, at, headSize)
		}

		if tailMap != 0 && size > tailOff {
			m.points(in, tailMap, at+tailOff, size-tailOff)
		}

		return
	}

	each, leaves, tags := m.leaves(of)

	for ; size >= each; size -= each {
		for _, x := range leaves {
			off := x &^ 1

			if off >= each {
				m.p.keptBroken()
			}

			// Mostly it is to nothing here.
			if to := get32(*in, at+off); to-m.least <= m.top-m.least {
				m.point(in, at+off, x&1 != 0)
			}
		}

		for i := 0; i < len(tags); i += 4 {
			if sub, subAt := m.tagged(*in, at, each, tags[i:i+4]); sub != 0 {
				m.points(in, sub, subAt, get32(m.own, sub))
			}
		}

		at += each
	}
}

func (m *Collection) point(in *[]byte, at uint32, anywhere bool) {
	to := get32(*in, at)

	if to < m.least+keptHead || to > m.top {
		return
	}

	if m.tells {
		put32(*in, at, m.now(to))

		return
	}

	thing := to - keptHead

	if !anywhere {
		if to&7 != 0 {
			m.p.keptBroken()
		}
	} else {
		if m.went != nil {
			if n := m.framed(to); n >= 0 {
				put32(*in, at, to+m.went[n])

				return
			}
		}

		thing = m.thingOf(to)
	}

	if m.marks {
		m.mark(thing)

		return
	}

	dst := m.moved(thing) + to - thing
	put32(*in, at, dst)
}

// framed is in which of the pieces for frames a pointer is to.
func (m *Collection) framed(to uint32) int {
	for n, s := range m.stacks {
		if to >= s.low && to <= s.high {
			return n
		}
	}

	return -1
}

// thingOf is where the thing starts that a pointer is to: the last there is
// before it.
func (m *Collection) thingOf(to uint32) uint32 {
	at, block := m.k.low, (to-keptHead)>>keptBlock

	if to-keptHead < m.k.young {
		if block > m.k.low>>keptBlock {
			at = m.k.starts[block]
		}
	} else {
		if at = m.k.young; block > at>>keptBlock {
			if m.fresh == nil {
				m.parse()
			}

			at = m.fresh[block-m.k.young>>keptBlock]
		}
	}

	from := m.from
	top := uint64(m.top)

	for {
		if uint64(at)+keptHead > top {
			m.p.keptBroken()
		}
		size := keptHead + (uint64(binary.LittleEndian.Uint32(from[at+4:]))+7)&^7
		if uint64(at)+size > top {
			m.p.keptBroken()
		}
		next := at + uint32(size)

		if uint64(next)+keptHead > uint64(to) {
			return at
		}

		at = next
	}
}

// parse finds on which blocks' starts each of the young is.
func (m *Collection) parse() {
	first := m.k.young >> keptBlock
	need := int(m.top>>keptBlock - first + 1)
	fp := keptFreshSpares.Get().(*[]uint32)
	if cap(*fp) < need {
		*fp = make([]uint32, need)
	}
	fresh := (*fp)[:need]
	m.fresh = fresh

	from := m.from
	top := uint64(m.top)

	for at := m.k.young; at < m.top; {
		if uint64(at)+keptHead > top {
			m.p.keptBroken()
		}
		size := keptHead + (uint64(binary.LittleEndian.Uint32(from[at+4:]))+7)&^7
		if uint64(at)+size > top {
			m.p.keptBroken()
		}
		end := at + uint32(size)

		for block := (at-1)>>keptBlock + 1; block <= (end-1)>>keptBlock; block++ {
			fresh[block-first] = at
		}

		at = end
	}
}

// moved is where a thing is now: where it was says so once it is moved.
func (m *Collection) moved(at uint32) uint32 {
	of := get32(m.from, at)

	if of&1 != 0 {
		return of &^ 1
	}

	size, to := m.sizeAt(at), m.next

	if uint64(to-m.base)+uint64(size) > uint64(len(m.to)) {
		if m.base == 0 {
			m.p.keptBroken()
		}

		grow := max(uint64(to-m.base)+uint64(size), uint64(len(m.to))*2, keptYoung)
		buf := make([]byte, grow)
		copy(buf, m.to[:to-m.base])
		m.to = buf
	}

	copy(m.to[to-m.base:], m.from[at:at+size])
	put32(m.from, at, to|1)

	if of == keptDynamic && m.oldTags != nil && m.newTags != nil {
		rawSize := get32(m.to, to-m.base+4)
		need := tagsNeeded(uint64(to-m.newTagsBase) + uint64(size))

		if uint64(need) > uint64(len(m.newTags)) {
			grow := max(uint64(need), uint64(len(m.newTags))*2)
			buf := make([]byte, grow)
			copy(buf, m.newTags)
			m.newTags = buf
		}

		copyTagBits(m.newTags, m.newTagsBase, to+keptHead, m.oldTags, 0, at+keptHead, rawSize, false)
	}

	// It is on the start of a block.
	if (to-1)>>keptBlock != (to+size-1)>>keptBlock {
		m.starts = covers(m.starts, to, to+size)
	}

	if m.nextObj != nil {
		if obj, ok := m.k.debug.objs[at]; ok {
			m.nextObj[to] = obj
		}
	}

	m.next += size

	return to
}

// ---- a collection in place --------------------------------------------------

// slide leaves only what lives where it is. That is marked, each in its head.
// Where one is to be is then known by how much lives before it, so all pointers
// are told, and each goes down there, the first first. It takes a table of 1/32
// of what there is, and no other memory.
func (m *Collection) slide(room uint64) {
	k := m.k

	m.next, m.missed, m.marks = k.low, math.MaxUint32, true

	stacks := m.pieces(room)

	m.roots()

	for _, f := range m.frames {
		of := get32(m.own, f)
		m.points(&m.own, of, f, get32(m.own, of))
	}

	m.look()

	for m.missed != math.MaxUint32 {
		at := m.missed
		m.missed = math.MaxUint32

		for ; at < m.top; at += m.sizeAt(at) {
			if of := get32(m.from, at); of&1 != 0 && of != 1 {
				m.looks(at)
				m.look()
			}
		}
	}

	m.lay()

	m.marks, m.tells = false, true

	m.roots()

	for n, f := range m.frames {
		of := get32(m.own, f)
		size := get32(m.own, of)
		last := f + size

		if n+1 < len(m.frames) {
			last = m.frames[n+1]
		}

		m.points(&m.own, of, f, size)
		put32(m.own, f+4, m.now(last))
	}

	for n, s := range stacks {
		stacks[n] = KeptStack{m.now(s.low), m.now(s.high)}
	}

	k.stacks = stacks

	put32(m.own, k.at+heapStack, m.now(get32(m.own, k.at+heapStack)))
	put32(m.own, k.at+heapLimit, stacks[len(stacks)-1].low+keptSpare)
	m.down()
}

// pieces marks the pieces that have frames. The last, where the next are to be,
// has no more room than there would be in one piece for all.
func (m *Collection) pieces(room uint64) []KeptStack {
	var stacks []KeptStack

	for n, s := range m.stacks {
		if n == 0 || m.lasts[n] != s.high {
			put32(m.own, s.low-keptHead, 1)

			stacks = append(stacks, s)
		}
	}

	if s := &stacks[len(stacks)-1]; uint64(s.high-s.low) > room {
		// What is before it is a thing nobody needs.
		low := s.high - uint32(room)

		put32(m.own, s.low-keptHead, 0)
		put32(m.own, s.low-4, low-keptHead-s.low)
		put32(m.own, low-keptHead, 1)
		put32(m.own, low-4, uint32(room))

		s.low = low
	}

	return stacks
}

// mark notes that a thing lives, and that it is to be looked into.
func (m *Collection) mark(at uint32) {
	of := get32(m.from, at)

	if of&1 != 0 {
		return
	}

	put32(m.from, at, of|1)

	if of == 0 {
		return
	}

	if len(m.todo) < keptTodo {
		m.todo = append(m.todo, at)
	} else {
		m.missed = min(m.missed, at)
	}
}

func (m *Collection) looks(at uint32) {
	m.sizeAt(at)
	of := get32(m.from, at) &^ 1

	if of == keptDynamic {
		if m.oldTags != nil {
			m.scanDynamic(&m.from, 0, at+keptHead, get32(m.from, at+4), m.oldTags, 0)
		}

		return
	}

	m.points(&m.from, of, at+keptHead, get32(m.from, at+4))
}

func (m *Collection) look() {
	for len(m.todo) > 0 {
		at := m.todo[len(m.todo)-1]
		m.todo = m.todo[:len(m.todo)-1]
		m.looks(at)
	}
}

// lay finds where each of what lives is to be. All that does not between two that
// do is one thing from now on.
func (m *Collection) lay() {
	low := m.k.low
	m.lines = make([]KeptLine, (m.top-low)>>9+1)

	for at := low; at < m.top; {
		end := at

		for end < m.top && get32(m.from, end)&1 == 0 {
			end += m.sizeAt(end)
		}

		if end > at {
			put32(m.from, at, 0)
			put32(m.from, at+4, end-at-keptHead)

			at = end

			continue
		}

		size := m.sizeAt(at)

		for x, end := (at-low)>>3, (at+size-low)>>3; x < end; {
			n := min(64-x&63, end-x)
			m.lines[x>>6].lives |= (uint64(1)<<n - 1) << (x & 63)
			x += n
		}

		m.starts = covers(m.starts, m.next, m.next+size)
		m.next += size
		at += size
	}

	before := low

	for n := range m.lines {
		m.lines[n].before = before
		before += 8 * uint32(bits.OnesCount64(m.lines[n].lives))
	}
}

// now is where a pointer to is to be: as far after the 8 bytes before it as it is,
// for these are of what it is to.
func (m *Collection) now(to uint32) uint32 {
	x := to - keptHead - m.k.low
	line := &m.lines[x>>9]

	return line.before + 8*uint32(bits.OnesCount64(line.lives&(1<<(x>>3&63)-1))) + x&7 + keptHead
}

// down puts each of what lives where it is to be.
func (m *Collection) down() {
	next := m.k.low

	for at := next; at < m.top; {
		size := m.sizeAt(at)

		if of := get32(m.from, at); of&1 != 0 {
			put32(m.from, at, of-1)

			if of-1 == keptDynamic {
				if m.oldTags != nil {
					rawSize := get32(m.from, at+4)
					m.scanDynamic(&m.from, 0, at+keptHead, rawSize, m.oldTags, 0)
					copyTagBits(m.newTags, 0, next+keptHead, m.oldTags, 0, at+keptHead, rawSize, false)
				}
			} else if of != 1 {
				m.points(&m.from, of-1, at+keptHead, get32(m.from, at+4))
			}

			if next != at {
				copy(m.from[next:], m.from[at:at+size])
			}

			if m.nextObj != nil {
				if obj, ok := m.k.debug.objs[at]; ok {
					m.nextObj[next] = obj
				}
			}

			next += size
		}

		at += size
	}
}
