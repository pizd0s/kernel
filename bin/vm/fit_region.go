package main

import "math"

const (
	fitGrain  = 16
	fitSize   = 1 << 16
	fitGrains = fitSize / fitGrain

	// A chunk of the blocks' sizes is those of fitChunk granules.
	fitChunk = 256

	// The nodes a region has room for in itself, of each of its trees.
	fitRoom = 8
)

// FitRegion is the first fitSize bytes of a heap: the free pieces by
// their starts and by their sizes, and of each block its size in granules
// at the granule it starts at, 0 where none does, in chunks made when a
// block first starts in one.
type FitRegion struct {
	byStart FitTree
	bySize  FitTree
	used    [fitGrains / fitChunk]*[fitChunk]uint16
	frozen  bool

	// room is where the trees keep their first nodes, the region's own:
	// a tree that outgrows its part takes room of its own.
	room [2][fitRoom]FitNode
}

func newFitRegion() *FitRegion {
	r := &FitRegion{byStart: newFitTree(), bySize: newFitTree()}

	r.byStart.nodes, r.bySize.nodes = r.room[0][:0], r.room[1][:0]
	r.add(0, fitGrains)

	return r
}

// sizeOf is the size in granules of the block that starts at a granule,
// 0 when none does.
func (r *FitRegion) sizeOf(start uint32) uint32 {
	if c := r.used[start/fitChunk]; c != nil {
		return uint32(c[start%fitChunk])
	}

	return 0
}

// sized says the block that starts at a granule is of size granules, 0
// that none starts there.
func (r *FitRegion) sized(start, size uint32) {
	c := r.used[start/fitChunk]

	if c == nil {
		if size == 0 {
			return
		}

		c = new([fitChunk]uint16)
		r.used[start/fitChunk] = c
	}

	c[start%fitChunk] = uint16(size)
}

func fitGrainsOf(n uint32) uint32 {
	return max((n+fitGrain-1)/fitGrain, 1)
}

func (r *FitRegion) clone() *FitRegion {
	c := &FitRegion{byStart: r.byStart.clone(), bySize: r.bySize.clone(), frozen: r.frozen}

	for k, sizes := range r.used {
		if sizes != nil {
			copied := *sizes

			c.used[k] = &copied
		}
	}

	return c
}

func (r *FitRegion) add(start, size uint32) {
	r.byStart.insert(start, size)
	r.bySize.insert(size<<16|start, 0)
}

func (r *FitRegion) drop(start, size uint32) {
	r.byStart.remove(start)
	r.bySize.remove(size<<16 | start)
}

func (r *FitRegion) alloc(grains uint32) (uint32, bool) {
	best, ok := r.bySize.ceil(grains << 16)

	if !ok {
		return 0, false
	}

	size, start := best.key>>16, best.key&0xffff

	r.drop(start, size)

	if size > grains {
		r.add(start+grains, size-grains)
	}

	r.sized(start, grains)

	return start, true
}

func (r *FitRegion) coalesce(start, size uint32) {
	r.add(start, size)

	for {
		if next, ok := r.byStart.ceil(start + 1); ok && start+size == next.key {
			r.drop(start, size)
			r.drop(next.key, next.value)
			size += next.value
			r.add(start, size)

			continue
		}

		if start > 0 {
			if prev, ok := r.byStart.floor(start - 1); ok && prev.key+prev.value == start {
				r.drop(prev.key, prev.value)
				r.drop(start, size)
				start, size = prev.key, prev.value+size
				r.add(start, size)

				continue
			}
		}

		return
	}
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

	next, ok := r.byStart.ceil(start + size)

	if r.frozen || !ok || next.key != start+size || size+next.value < grains {
		return false
	}

	r.drop(next.key, next.value)

	if size+next.value > grains {
		r.add(start+grains, size+next.value-grains)
	}

	r.sized(start, grains)

	return true
}

func (r *FitRegion) usedEnd() uint32 {
	if last, ok := r.byStart.floor(math.MaxUint32); ok && last.key+last.value == fitGrains {
		return last.key
	}

	return fitGrains
}
