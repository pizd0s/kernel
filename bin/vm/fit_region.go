package main

import "slices"

const (
	fitGrain  = 16
	fitSize   = 1 << 16
	fitGrains = fitSize / fitGrain

	// A chunk of the granules' marks is those of fitChunk granules.
	fitChunk = 256

	// The free pieces a region has room for in itself.
	fitRoom = 16

	// A granule's mark is a size in granules, with fitFirst at the first
	// granule of a free piece and fitLast at its last: with neither it is
	// the size of the block that starts there.
	fitFirst = 0x8000
	fitLast  = 0x4000
	fitCount = 0x1fff
)

// FitRegion is the first fitSize bytes of a heap, where a block takes the
// least free piece it fits in, the lowest of those. The free pieces are a
// list in the order of their sizes and then of their places, each
// size<<16|start. The granules have marks, in chunks made when a granule
// of one is first marked: of a block its size at the granule it starts
// at, and of a free piece its size at its first granule and at its last,
// where the blocks beside it find it. The piece that reaches the region's
// end has no marks: top is where it starts, fitGrains when there is none.
type FitRegion struct {
	free   []uint32
	marks  [fitGrains / fitChunk]*[fitChunk]uint16
	top    uint32
	frozen bool

	// room is where the free pieces are while they are few, the region's
	// own.
	room [fitRoom]uint32
}

func newFitRegion() *FitRegion {
	r := &FitRegion{top: fitGrains}

	r.free = r.room[:0]
	r.add(0, fitGrains)

	return r
}

func (r *FitRegion) mark(at uint32) uint16 {
	if c := r.marks[at/fitChunk]; c != nil {
		return c[at%fitChunk]
	}

	return 0
}

func (r *FitRegion) marked(at uint32, mark uint16) {
	c := r.marks[at/fitChunk]

	if c == nil {
		if mark == 0 {
			return
		}

		c = new([fitChunk]uint16)
		r.marks[at/fitChunk] = c
	}

	c[at%fitChunk] = mark
}

// sizeOf is the size in granules of the block that starts at a granule,
// 0 when none does.
func (r *FitRegion) sizeOf(start uint32) uint32 {
	if m := r.mark(start); m&(fitFirst|fitLast) == 0 {
		return uint32(m)
	}

	return 0
}

// sized says the block that starts at a granule is of size granules, 0
// that none starts there.
func (r *FitRegion) sized(start, size uint32) {
	r.marked(start, uint16(size))
}

func fitGrainsOf(n uint32) uint32 {
	return max((n+fitGrain-1)/fitGrain, 1)
}

func (r *FitRegion) clone() *FitRegion {
	c := &FitRegion{top: r.top, frozen: r.frozen}

	c.free = append(c.room[:0], r.free...)

	for k, marks := range r.marks {
		if marks != nil {
			copied := *marks

			c.marks[k] = &copied
		}
	}

	return c
}

// bound marks a free piece at its ends, and the one that reaches the
// region's end is the top.
func (r *FitRegion) bound(start, size uint32) {
	switch end := start + size; {
	case end == fitGrains:
		r.top = start
	case size == 1:
		r.marked(start, fitFirst|fitLast|1)
	default:
		r.marked(start, fitFirst|uint16(size))
		r.marked(end-1, fitLast|uint16(size))
	}
}

func (r *FitRegion) unbound(start, size uint32) {
	end := start + size

	if end == fitGrains {
		r.top = fitGrains

		return
	}

	r.marked(start, 0)

	if size > 1 {
		r.marked(end-1, 0)
	}
}

func (r *FitRegion) add(start, size uint32) {
	key := size<<16 | start
	k, _ := slices.BinarySearch(r.free, key)

	r.free = slices.Insert(r.free, k, key)
	r.bound(start, size)
}

func (r *FitRegion) drop(start, size uint32) {
	k, _ := slices.BinarySearch(r.free, size<<16|start)

	r.free = slices.Delete(r.free, k, k+1)
	r.unbound(start, size)
}

func (r *FitRegion) alloc(grains uint32) (uint32, bool) {
	k, _ := slices.BinarySearch(r.free, grains<<16)

	if k == len(r.free) {
		return 0, false
	}

	size, start := r.free[k]>>16, r.free[k]&0xffff

	r.unbound(start, size)

	if size > grains {
		// What is left of the piece is a lesser one: it goes down the
		// list to its place, and those between go up by one.
		rest := (size-grains)<<16 | (start + grains)
		j, _ := slices.BinarySearch(r.free[:k], rest)

		copy(r.free[j+1:k+1], r.free[j:k])
		r.free[j] = rest
		r.bound(start+grains, size-grains)
	} else {
		r.free = slices.Delete(r.free, k, k+1)
	}

	r.sized(start, grains)

	return start, true
}

// after is the size of the free piece that starts at a granule, 0 when
// none does.
func (r *FitRegion) after(end uint32) uint32 {
	switch {
	case end >= fitGrains:
		return 0
	case end == r.top:
		return fitGrains - end
	}

	if m := r.mark(end); m&fitFirst != 0 {
		return uint32(m & fitCount)
	}

	return 0
}

// before is the size of the free piece that ends where a granule starts,
// 0 when none does.
func (r *FitRegion) before(start uint32) uint32 {
	if start == 0 {
		return 0
	}

	if m := r.mark(start - 1); m&fitLast != 0 {
		return uint32(m & fitCount)
	}

	return 0
}

// coalesce makes a free piece of granules no block has any more, one
// with the free pieces beside them: no two free pieces touch.
func (r *FitRegion) coalesce(start, size uint32) {
	if n := r.after(start + size); n != 0 {
		r.drop(start+size, n)
		size += n
	}

	if n := r.before(start); n != 0 {
		r.drop(start-n, n)
		start, size = start-n, size+n
	}

	r.add(start, size)
}

func (r *FitRegion) release(start uint32) {
	size := r.sizeOf(start)

	r.sized(start, 0)

	if !r.frozen {
		r.coalesce(start, size)
	}
}

func (r *FitRegion) resize(start, grains uint32) bool {
	size := r.sizeOf(start)

	if grains <= size {
		if grains < size && !r.frozen {
			r.sized(start, grains)
			r.coalesce(start+grains, size-grains)
		}

		return true
	}

	next := r.after(start + size)

	if r.frozen || next == 0 || size+next < grains {
		return false
	}

	r.drop(start+size, next)

	if size+next > grains {
		r.add(start+grains, size+next-grains)
	}

	r.sized(start, grains)

	return true
}

// usedEnd is where the free piece that reaches the region's end starts,
// the region's end when none does.
func (r *FitRegion) usedEnd() uint32 {
	return r.top
}
