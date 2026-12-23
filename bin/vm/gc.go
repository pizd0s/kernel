package main

import (
	"encoding/binary"
	"fmt"
	"math"
	"slices"
)

// The memory of a program with a GC (lib/sk/kernel.sk). There is no malloc in
// it: what it makes is one after another from low, each with a head of its map
// and its size, and so are the frames of its functions, in a chain. The program
// makes a thing itself while there is room till end, and asks the kernel past it.
//
// A collection is a move of the process: what is below low goes to the new place
// as it is, and after it only what lives, first what new made and then the
// frames, the oldest first. The place it was in is free whole. It costs as much
// as what lives.
//
// A map is of what is one after another in a thing: how far from one to the next,
// how many pointers are in one, and where each is. A pointer is to where a thing
// begins, or, when it is said a byte past, to anywhere: in a thing or right after
// it, in a frame, or below low, where nothing moves.

// Where in what the library says of its heap (Heap in lib/sk/kernel.sk).
const (
	heapTop   = 0
	heapEnd   = 4
	heapFrame = 8
	heapRoots = 12
	heapItems = 16
	heapCount = 20
	heapErrno = 24
	heapSaid  = 28
)

const (
	keptHead  = 8 // the map of a thing and its size, before it
	frameLast = 8 // where in a frame that of who called is

	// How much a program has till it asks again. Where it asks is noted, so what
	// a pointer is to is found from the last note before it.
	keptPiece = 32 << 10
	// The least that is made between two collections.
	keptLeast = 4 << 20
)

type Kept struct {
	at    uint32 // where the library says how full its heap is
	low   uint32
	limit uint32 // how full it is when it is next collected
	// Where a thing starts, in order.
	notes []uint32
	// A handler of a signal is running: who it came upon may have pointers
	// that are in no frame, so nothing moves.
	shut int
}

func keptSize(size uint32) uint64 {
	return keptHead + (uint64(size)+7)&^7
}

// begin starts the heap of a program with a GC, which says how full it is at at.
func (p *Process) begin(at uint32) {
	base, ok := p.inst.globalExport("__heap_base")

	if !ok || p.kept != nil || p.heap != nil || p.shadow() != nil {
		p.crash("gc: not a program with a GC", SIGABRT)
	}

	// What the kernel itself makes in a program is in the heap of malloc, which
	// is of so much here, and what main is given is after it: all that stays.
	p.span(at, heapSaid)
	p.heapInit()
	p.errnoAt = at + heapErrno

	argv := p.image.argv
	items := base + fitSize
	low := (uint64(items) + stringsSize(argv) + 7) &^ 7

	if !p.ensure(low) {
		p.exitWith(SIGABRT)
	}

	p.putStrings(items, argv)

	if argv.count > 0 {
		p.nameAt = p.nameOf(items)
	}

	p.kept = &Kept{at: at, low: uint32(low), limit: uint32(low) + keptLeast}
	p.put32(at+heapItems, items)
	p.put32(at+heapCount, uint32(argv.count))
	p.put32(at+heapTop, uint32(low))
}

func (p *Process) keeper() *Kept {
	if p.kept == nil {
		p.crash("gc: not a program with a GC", SIGABRT)
	}

	return p.kept
}

func (p *Process) keptBroken() {
	p.crash("gc: the heap is broken", SIGABRT)
}

// libc__kernel_gc_new makes a thing when there is no room for it.
func (p *Process) libc__kernel_gc_new(size, of uint32) uint32 {
	k := p.keeper()

	if size > 1<<30 {
		p.crash("out of memory", SIGABRT)
	}

	need := keptSize(size)

	if _, often := p.chaosCollects(); often || uint64(p.u32(k.at+heapTop))+need > uint64(k.limit) {
		p.collect(need)
	}

	at := p.room(need)
	b := p.span(at, uint32(need))

	binary.LittleEndian.PutUint32(b, of)
	binary.LittleEndian.PutUint32(b[4:], size)
	clear(b[keptHead:])
	p.put32(k.at+heapTop, at+uint32(need))

	return at + keptHead
}

// libc__kernel_gc_room makes room for a frame. Nothing is moved: who calls has
// not put its pointers there yet. The first who calls is the start of the program,
// and the heap starts with it.
func (p *Process) libc__kernel_gc_room(at, size uint32) {
	if p.kept == nil {
		p.begin(at)
	}

	p.room(uint64(size))
}

// room is where the next thing is, with so much after it, and what there is till
// the program asks again.
func (p *Process) room(need uint64) uint32 {
	k := p.keeper()
	top := uint64(p.u32(k.at + heapTop))

	if top < uint64(k.low) || top&7 != 0 || top > uint64(len(p.mem())) {
		p.keptBroken()
	}

	from := top + keptHead
	end := from + need + keptPiece

	if each, often := p.chaosCollects(); often {
		end = from + need + uint64(min(each, keptPiece))
	}

	if end > math.MaxUint32 || !p.ensure(end) {
		if end = from + need; end > math.MaxUint32 || !p.ensure(end) {
			p.crash("out of memory", SIGABRT)
		}
	}

	// A thing of nothing is here, so what is before it stays where it is: a frame
	// is off the heap only when it is the last there.
	p.put64(uint32(top), 0)
	k.notes = append(k.notes, uint32(top))
	p.put32(k.at+heapTop, uint32(from))
	p.put32(k.at+heapEnd, uint32(end&^7))

	return uint32(from)
}

// Collection is a collection: what is moved from where it was to a new place, at the
// same addresses to begin with.
type Collection struct {
	p        *Process
	k        *Kept
	from, to []byte
	top      uint32 // where what was made ends
	next     uint32 // where the next that lives is
	noted    uint32 // the last of the new notes
	notes    []uint32
	frames   []uint32 // of the old place, the oldest first
	later    []uint32 // the pointers to frames, by where they are in it
}

func get32(b []byte, at uint32) uint32 {
	return binary.LittleEndian.Uint32(b[at:])
}

func put32(b []byte, at, v uint32) {
	binary.LittleEndian.PutUint32(b[at:], v)
}

// collect moves the process where only what lives of it is, when there is a place
// for it; need is what is to be made after.
func (p *Process) collect(need uint64) {
	k, i := p.keeper(), p.inst

	if k.shut > 0 {
		return
	}

	used := uint64(len(i.region))
	base := i.below + distanceOf(i.obj.meta.instanceSize)
	top := p.u32(k.at + heapTop)

	if at, ok := i.pool.elsewhere(i.extent, used); ok {
		m := Collection{p: p, k: k, from: i.mem, top: top, next: k.low}

		i.shift(at, base+uint64(k.low), used)
		m.to = i.mem
		m.run()
		clear(i.region[base+uint64(m.next):])
		i.pool.settle(i.extent, used)

		if p.traces(TRACE_PROCESS) {
			p.trace(TRACE_PROCESS, fmt.Sprintf("gc: %d bytes of %d live, %d frames", m.next-k.low, top-k.low, len(m.frames)))
		}

		k.notes = m.notes
		top = m.next
		p.put32(k.at+heapTop, top)
	}

	k.limit = uint32(min(uint64(top)+need+max(uint64(top-k.low), keptLeast), math.MaxUint32))
}

func (m *Collection) run() {
	m.chain()
	m.roots()

	for _, f := range m.frames {
		m.points(m.from, f, true)
	}

	for at := m.k.low; at < m.next; {
		m.points(m.to, at, false)
		at += uint32(keptSize(get32(m.to, at+4)))
	}

	m.settle()
}

// chain finds the frames: each is before the one it called.
func (m *Collection) chain() {
	for f, over := get32(m.from, m.k.at+heapFrame), m.top; f != 0; {
		if f < m.k.low || f >= over || f&7 != 0 || uint64(f)+keptSize(get32(m.from, f+4)) > uint64(over) || get32(m.from, f+4) < 4 {
			m.p.keptBroken()
		}

		m.frames = append(m.frames, f)
		f, over = get32(m.from, f+frameLast), f
	}

	slices.Reverse(m.frames)
}

// roots are the pointers in what the program has of its own: they are in the new
// place already.
func (m *Collection) roots() {
	at := get32(m.to, m.k.at+heapRoots)

	if at == 0 {
		return
	}

	low := uint64(m.k.low)

	if uint64(at)+4 > low || uint64(at)+4+4*uint64(get32(m.to, at)) > low {
		m.p.keptBroken()
	}

	for n := range get32(m.to, at) {
		x := get32(m.to, at+4+4*n)

		if uint64(x)+4 > low {
			m.p.keptBroken()
		}

		m.point(m.to, x&^1, x&1 != 0, false)
	}
}

// points moves what the pointers of a thing are to.
func (m *Collection) points(in []byte, thing uint32, isFrame bool) {
	of := get32(in, thing)

	if of == 0 {
		return
	}

	low, size := uint64(m.k.low), get32(in, thing+4)

	if uint64(of)+8 > low {
		m.p.keptBroken()
	}

	each, count := get32(m.to, of), get32(m.to, of+4)

	if each == 0 || uint64(of)+8+4*uint64(count) > low {
		m.p.keptBroken()
	}

	leaves := m.to[of+8:][:4*count]

	for at := uint32(0); at < size && each <= size-at; at += each {
		reached := uint32(0)

		for n := 0; n < len(leaves); n += 4 {
			x := binary.LittleEndian.Uint32(leaves[n:])
			off := x &^ 1

			if off < reached || off > each || each-off < 4 {
				m.p.keptBroken()
			}

			m.point(in, thing+keptHead+at+off, x&1 != 0, isFrame)
			reached = off + 4
		}
	}
}

func (m *Collection) point(in []byte, at uint32, anywhere, isFrame bool) {
	to := get32(in, at)

	if to < m.k.low || to > m.top {
		return
	}

	if anywhere {
		if _, ok := m.frameOf(to); ok {
			if isFrame {
				m.later = append(m.later, at)
			}

			return
		}

		thing := m.thingOf(to)

		put32(in, at, m.moved(thing)+to-thing)

		return
	}

	if to < m.k.low+keptHead {
		m.p.keptBroken()
	}

	put32(in, at, m.moved(to-keptHead)+keptHead)
}

// frameOf is which of the frames a pointer is to.
func (m *Collection) frameOf(to uint32) (int, bool) {
	n, _ := slices.BinarySearchFunc(m.frames, to, func(f, to uint32) int {
		if f+keptHead <= to {
			return -1
		}

		return 1
	})

	if n == 0 {
		return 0, false
	}

	f := m.frames[n-1]

	return n - 1, to-f-keptHead <= get32(m.from, f+4)
}

// thingOf is where the thing starts that a pointer is to: the last there is
// before it, from the last note.
func (m *Collection) thingOf(to uint32) uint32 {
	n, _ := slices.BinarySearch(m.k.notes, to-keptHead+1)

	at := m.k.low

	if n > 0 {
		at = m.k.notes[n-1]
	}

	for {
		if uint64(at)+keptHead > uint64(m.top) || at+keptHead > to {
			m.p.keptBroken()
		}

		next := uint64(at) + keptSize(get32(m.from, at+4))

		if next+keptHead > uint64(to) {
			return at
		}

		at = uint32(next)
	}
}

// moved is where a thing is now: where it was says so once it is moved.
func (m *Collection) moved(at uint32) uint32 {
	if at&7 != 0 || uint64(at)+keptHead > uint64(m.top) {
		m.p.keptBroken()
	}

	of := get32(m.from, at)

	if of&1 != 0 {
		return of &^ 1
	}

	to := m.put(at)

	put32(m.from, at, to|1)

	return to
}

func (m *Collection) put(at uint32) uint32 {
	size := keptSize(get32(m.from, at+4))
	to := m.next

	if uint64(at)+size > uint64(m.top) || uint64(to)+size > uint64(m.top) {
		m.p.keptBroken()
	}

	if len(m.notes) == 0 || to-m.noted >= keptPiece {
		m.notes = append(m.notes, to)
		m.noted = to
	}

	copy(m.to[to:], m.from[at:uint64(at)+size])
	m.next += uint32(size)

	return to
}

// settle puts the frames after all that lives, and says where they are to those
// that point there.
func (m *Collection) settle() {
	places := make([]uint32, len(m.frames))
	next := m.next

	for n, f := range m.frames {
		places[n] = next
		next += uint32(keptSize(get32(m.from, f+4)))
	}

	for _, at := range m.later {
		to := get32(m.from, at)
		n, _ := m.frameOf(to)

		put32(m.from, at, places[n]+to-m.frames[n])
	}

	last := uint32(0)

	for _, f := range m.frames {
		put32(m.from, f+frameLast, last)
		last = m.put(f)
	}

	put32(m.to, m.k.at+heapFrame, last)
}
