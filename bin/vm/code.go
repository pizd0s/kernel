package main

import (
	"encoding/binary"
	"math"
	"reflect"
	"strings"
	"syscall"
	"unsafe"
)

const thunkSize = 16

type Code struct {
	name  string
	obj   *CodeObject
	image []byte
	base  uintptr

	keep    []any
	thunks  []byte
	thunkOf map[string]uintptr

	// table is the table of functions, the addresses of their descriptors
	// in the image where the element segments put them and 0 elsewhere,
	// with an entry past its size: no code changes it, and every instance
	// of the code calls through it.
	table []uintptr
}

func helperTrap(code uint32) {
	panic(newTrap(code, 1))
}

func helperTrapAt(code uint32, addr uint64, info uint32) {
	t := newTrap(code, 1)

	t.addr, t.width, t.kind = addr, uint8(info), uint8(info>>8)
	panic(t)
}

func helperMemoryGrow(delta uint32) uint32 {
	i := current()

	if i.proc.chaosFail("memory-grow") {
		return math.MaxUint32
	}

	return i.memory.grow(delta, i.proc)
}

type Interruptible interface {
	interrupt()
}

func helperInterrupt() {
	if h, ok := current().host.(Interruptible); ok {
		h.interrupt()
	}
}

func helperStackGrow(sp uint32, n uint64) uint32 {
	p, ok := current().host.(*Process)

	if !ok {
		panic(newTrap(trapStack, 1))
	}

	return p.stackGrow(sp, n)
}

func funcval(f any) uintptr {
	return (*[2]uintptr)(unsafe.Pointer(&f))[1]
}

func goType(t ValType) reflect.Type {
	switch t {
	case I32:
		return reflect.TypeFor[uint32]()
	case I64:
		return reflect.TypeFor[uint64]()
	case F32:
		return reflect.TypeFor[float32]()
	case F64:
		return reflect.TypeFor[float64]()
	}

	throwFmt("unsupported value type %#x", t)

	return nil
}

func goFuncType(params, results []ValType) reflect.Type {
	return funcType(nil, params, results)
}

func exportType(params, results []ValType) reflect.Type {
	return funcType([]reflect.Type{reflect.TypeFor[uintptr]()}, params, results)
}

func funcType(in []reflect.Type, params, results []ValType) reflect.Type {
	for _, t := range params {
		in = append(in, goType(t))
	}

	var out []reflect.Type

	for _, t := range results {
		out = append(out, goType(t))
	}

	return reflect.FuncOf(in, out, false)
}

func (c *Code) keepClosure(sym string, f any) uintptr {
	if c.thunks == nil {
		c.thunks = mmap((thunkSize*len(c.obj.meta.imports)+4095)&^4095, syscall.PROT_READ|syscall.PROT_WRITE)[:0]
		c.thunkOf = map[string]uintptr{}
	}

	c.keep = append(c.keep, f)

	at := uintptr(unsafe.Pointer(unsafe.SliceData(c.thunks))) + uintptr(len(c.thunks))

	c.thunks = append(c.thunks, 0x48, 0xba)
	c.thunks = binary.LittleEndian.AppendUint64(c.thunks, uint64(funcval(f)))
	c.thunks = append(c.thunks, 0xff, 0x22, 0xcc, 0xcc, 0xcc, 0xcc)
	c.thunkOf[sym] = at

	return at
}

func (c *Code) keepFunc(f any) uintptr {
	c.keep = append(c.keep, f)

	return *(*uintptr)(unsafe.Pointer(funcval(f)))
}

func (c *Code) resolve(sym string, imports Imports) uintptr {
	switch sym {
	case symMorestackStub:
		return morestackStub()
	case symInterruptCall:
		return interruptStub()
	case symStackGrow:
		return stackGrowStub()
	case symThrow:
		return throwStub()
	case symTrap:
		return c.keepFunc(helperTrap)
	case symTrapAt:
		return c.keepFunc(helperTrapAt)
	case symAsanRange:
		return asanRangeStub()
	case symMemoryGrow:
		return c.keepFunc(helperMemoryGrow)
	}

	if strings.HasPrefix(sym, symStr) {
		return strFunction(sym)
	}

	if at, ok := c.thunkOf[sym]; ok {
		return at
	}

	for k := range c.obj.meta.imports {
		imp := &c.obj.meta.imports[k]

		if imp.kind != externFunc || imp.sym != sym {
			continue
		}

		f := imports.function(imp)

		if f == nil {
			throwFmt("unresolved import %s.%s", imp.module, imp.name)
		}

		if code, ok := f.(uintptr); ok {
			return code
		}

		wrapped, closure := f.(Closure)

		if closure {
			f = wrapped.f
		}

		if want := goFuncType(imp.params, imp.results); reflect.TypeOf(f) != want {
			throwFmt("import %s.%s is %T, not %s", imp.module, imp.name, f, want)
		}

		if closure {
			return c.keepClosure(sym, f)
		}

		return c.keepFunc(f)
	}

	throwFmt("unresolved symbol %s", sym)

	return 0
}

func link(name string, obj *CodeObject, imports Imports) *Code {
	c := &Code{name: name, obj: obj}

	page := func(n int) int {
		return (n + 4095) &^ 4095
	}

	head, textSize := obj.head, page(max(len(obj.text), 1))
	got := head - 8*len(obj.got)

	c.image = mmap(head+textSize+page(len(obj.rodata)), syscall.PROT_READ|syscall.PROT_WRITE)
	copy(c.image, obj.image)
	c.base = uintptr(unsafe.Pointer(unsafe.SliceData(c.image))) + uintptr(head)

	// A function's descriptor has its code's place from itself, and its
	// code's address from here on: an indirect call calls the descriptor's
	// first word. An import with no code has none.
	for k := range int(obj.meta.functionCount) {
		at := head + textSize + int(obj.meta.functions) + k*descBytes

		if place := int64(binary.LittleEndian.Uint64(c.image[at:])); place != 0 {
			binary.LittleEndian.PutUint64(c.image[at:], uint64(int64(c.base)+int64(at-head)+place))
		}
	}

	if t := obj.meta.table; t != nil {
		if t.min > 1<<24 {
			throwFmt("table of %d elements", t.min)
		}

		descs := c.base + uintptr(textSize) + uintptr(obj.meta.functions)

		c.table = make([]uintptr, t.min+1)

		for _, e := range obj.meta.elements {
			for k, f := range e.funcs {
				c.table[int(e.offset)+k] = descs + uintptr(f)*descBytes
			}
		}
	}

	for k, sym := range obj.got {
		binary.LittleEndian.PutUint64(c.image[got+8*k:], uint64(c.resolve(sym, imports)))
	}

	throw(syscall.Mprotect(c.image[:head], syscall.PROT_READ))
	throw(syscall.Mprotect(c.image[head:head+textSize], syscall.PROT_READ|syscall.PROT_EXEC))

	if len(obj.rodata) > 0 {
		throw(syscall.Mprotect(c.image[head+textSize:], syscall.PROT_READ))
	}

	if c.thunks != nil {
		throw(syscall.Mprotect(c.thunks[:cap(c.thunks)], syscall.PROT_READ|syscall.PROT_EXEC))
	}

	// Code of no functions has nothing the runtime finds by pc.
	if obj.tables.nfunc > 0 {
		registerTables(name, c.base, uintptr(len(obj.text)), obj)
	}

	return c
}

func put32rel(at []byte, v int64) {
	if v != int64(int32(v)) {
		throwFmt("relocation out of range")
	}

	binary.LittleEndian.PutUint32(at, uint32(v))
}
