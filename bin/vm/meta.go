package main

import (
	"encoding/binary"
	"reflect"
	"sync/atomic"
)

var siteKinds = [...]string{"check", "guard", "fallback", "omitted", "loop", "entry", "fast_loop", "fast_entry"}

const (
	siteCheck = iota
	siteGuard
	siteFallback
	siteOmitted
)

type MemoryMeta struct {
	min, max uint64
	tail     uint64
	tailEnd  uint32

	profile uint32
	sites   []ProfileSite

	shadow uint32

	// shrinks is of code that holds when the memory gets less during a call,
	// never below min.
	shrinks bool

	data [][2]uint32
}

type ProfileSite struct {
	function, kind, offset uint32
}

func (m *Meta) asan() bool {
	return m.memory != nil && m.memory.shadow != 0
}

type TableMeta struct {
	offset uint32
	min    uint64
}

// ElementMeta is an element segment, which start copies into the table:
// its offset and its functions' indices.
type ElementMeta struct {
	offset uint32
	funcs  []uint32
}

// GlobalMeta is a global: its slot in the instance, its type, and the bits
// of its initial value, which start writes there.
type GlobalMeta struct {
	offset  uint32
	typ     ValType
	mutable bool
	init    uint64
}

type ImportMeta struct {
	kind   byte
	module string
	name   string

	index   uint32
	sym     string
	params  []ValType
	results []ValType
}

type ExportMeta struct {
	kind  byte
	name  string
	index uint32

	sym     string
	params  []ValType
	results []ValType

	// typ is the Go type of an exported function, made when it is first
	// called (goType).
	typ atomic.Pointer[reflect.Type]
}

// goType is the Go type the kernel calls an exported function by.
func (e *ExportMeta) goType() reflect.Type {
	if t := e.typ.Load(); t != nil {
		return *t
	}

	t := exportType(e.params, e.results)

	e.typ.Store(&t)

	return t
}

type Region struct {
	name       string
	start, end uint32
	sp         []SpEntry
}

type LineEntry struct {
	pc, file, line uint32
}

type Meta struct {
	instanceSize uint32
	memory       *MemoryMeta
	table        *TableMeta
	globals      []GlobalMeta
	imports      []ImportMeta
	exports      []ExportMeta

	symbols []string
	defined map[string][2]uint32

	files []string
	lines []LineEntry

	functions, functionCount uint32

	elements []ElementMeta
}

type MetaReader struct {
	data []byte
}

func (r *MetaReader) u() uint64 {
	x, n := binary.Uvarint(r.data)

	if n <= 0 {
		throwFmt("malformed object metadata")
	}

	r.data = r.data[n:]

	return x
}

func (r *MetaReader) u32() uint32 {
	x := r.u()

	if x > 1<<32-1 {
		throwFmt("malformed object metadata")
	}

	return uint32(x)
}

func (r *MetaReader) flag() bool {
	return r.u() != 0
}

func (r *MetaReader) count() int {
	n := r.u()

	if n > uint64(len(r.data)) {
		throwFmt("malformed object metadata")
	}

	return int(n)
}

func (r *MetaReader) str() string {
	n := r.count()
	s := string(r.data[:n])

	r.data = r.data[n:]

	return s
}

func decodeNote(data []byte) *Meta {
	r := &MetaReader{data: data}
	m := &Meta{instanceSize: r.u32()}

	if m.instanceSize > 1<<30 {
		throwFmt("instance of %d bytes", m.instanceSize)
	}

	if r.flag() {
		m.memory = &MemoryMeta{min: r.u(), max: r.u()}
	}

	switch r.count() {
	case 0:
	case 1:
		m.table = &TableMeta{offset: r.u32(), min: r.u()}
	default:
		throwFmt("more tables than one")
	}

	m.globals = make([]GlobalMeta, r.count())

	for i := range m.globals {
		g := GlobalMeta{offset: r.u32(), typ: ValType(r.u()), mutable: r.flag(), init: r.u()}
		narrow := g.typ == I32 || g.typ == F32

		if g.typ != I32 && g.typ != I64 && g.typ != F32 && g.typ != F64 || narrow && g.init>>32 != 0 || uint64(g.offset)+8 > uint64(m.instanceSize) {
			throwFmt("invalid global %d", i)
		}

		m.globals[i] = g
	}

	m.imports = make([]ImportMeta, r.count())

	for i := range m.imports {
		m.imports[i] = ImportMeta{kind: byte(r.u()), module: r.str(), name: r.str(), index: r.u32()}
	}

	m.exports = make([]ExportMeta, r.count())

	for i := range m.exports {
		m.exports[i] = ExportMeta{kind: byte(r.u()), name: r.str(), index: r.u32()}
	}

	flags := r.u()

	if flags&167 != 0 && m.memory == nil {
		throwFmt("memory metadata without a memory")
	}

	if flags&1 != 0 {
		m.memory.tail = r.u()
		m.memory.tailEnd = r.u32()

		if m.memory.tail != boundSlack || m.memory.tailEnd&7 != 0 || uint64(m.memory.tailEnd)+8 > uint64(m.instanceSize) {
			throwFmt("unsupported memory tail %d", m.memory.tail)
		}
	}

	if flags&2 != 0 {
		m.memory.profile = r.u32()
		m.memory.sites = make([]ProfileSite, r.count())

		for k := range m.memory.sites {
			m.memory.sites[k] = ProfileSite{function: r.u32(), kind: r.u32(), offset: r.u32()}

			if m.memory.sites[k].kind >= uint32(len(siteKinds)) {
				throwFmt("invalid memory tail profile")
			}
		}

		if m.memory.tail == 0 || m.memory.profile != 1 {
			throwFmt("invalid memory tail profile")
		}
	}

	if flags&4 != 0 {
		m.memory.shadow = r.u32()

		if m.memory.tail != 0 || m.memory.shadow < headerSize || m.memory.shadow&7 != 0 || uint64(m.memory.shadow)+8 > uint64(m.instanceSize) {
			throwFmt("invalid shadow slot %d", m.memory.shadow)
		}
	}

	if flags&8 != 0 {
		m.files = make([]string, r.count())

		for i := range m.files {
			m.files[i] = r.str()
		}

		m.lines = make([]LineEntry, r.count())

		pc := uint32(0)

		for i := range m.lines {
			pc += r.u32()
			m.lines[i] = LineEntry{pc: pc, file: r.u32(), line: r.u32()}

			if uint64(m.lines[i].file) >= uint64(len(m.files)) || i > 0 && pc == m.lines[i-1].pc {
				throwFmt("invalid line table")
			}
		}
	}

	if flags&16 != 0 {
		m.functions, m.functionCount = r.u32(), r.u32()
	}

	if flags&32 != 0 {
		m.memory.data = make([][2]uint32, r.count())
		end := uint64(0)

		for k := range m.memory.data {
			start := r.u()
			n := r.u()

			if start < end || n == 0 || start+n > m.memory.min*pageSize {
				throwFmt("invalid places of data")
			}

			end = start + n
			m.memory.data[k] = [2]uint32{uint32(start), uint32(end)}
		}
	}

	if flags&128 != 0 {
		m.memory.shrinks = true
	}

	if flags&64 != 0 {
		m.elements = make([]ElementMeta, r.count())

		for k := range m.elements {
			e := ElementMeta{offset: r.u32()}

			e.funcs = make([]uint32, r.count())

			for j := range e.funcs {
				if e.funcs[j] = r.u32(); e.funcs[j] >= m.functionCount {
					throwFmt("invalid elements")
				}
			}

			if m.table == nil || uint64(e.offset)+uint64(len(e.funcs)) > m.table.min {
				throwFmt("invalid elements")
			}

			m.elements[k] = e
		}
	}

	m.symbols = make([]string, r.count())
	m.defined = make(map[string][2]uint32, len(m.symbols))

	for i := range m.symbols {
		m.symbols[i] = r.str()
		m.defined[m.symbols[i]] = [2]uint32{r.u32(), r.u32()}
	}

	if len(r.data) != 0 {
		throwFmt("trailing object metadata")
	}

	return m
}
