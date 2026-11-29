package main

import (
	"maps"
	"math"
)

const (
	fitGrain  = 16
	fitSize   = 1 << 16
	fitGrains = fitSize / fitGrain
)

type FitRegion struct {
	byStart FitTree
	bySize  FitTree
	used    map[uint32]uint32
	frozen  bool
}

func newFitRegion() *FitRegion {
	r := &FitRegion{byStart: newFitTree(), bySize: newFitTree(), used: map[uint32]uint32{}}

	r.add(0, fitGrains)

	return r
}

func fitGrainsOf(n uint32) uint32 {
	return max((n+fitGrain-1)/fitGrain, 1)
}

func (r *FitRegion) clone() *FitRegion {
	return &FitRegion{byStart: r.byStart.clone(), bySize: r.bySize.clone(), used: maps.Clone(r.used), frozen: r.frozen}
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

	r.used[start] = grains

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
	size := r.used[start]

	delete(r.used, start)

	if !r.frozen {
		r.coalesce(start, size)
	}
}

func (r *FitRegion) resize(start, grains uint32) bool {
	size := r.used[start]

	if grains <= size {
		if grains < size && !r.frozen {
			r.used[start] = grains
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

	r.used[start] = grains

	return true
}

func (r *FitRegion) usedEnd() uint32 {
	if last, ok := r.byStart.floor(math.MaxUint32); ok && last.key+last.value == fitGrains {
		return last.key
	}

	return fitGrains
}
