//go:build go1.23

// What a program of Shiton stands on, as Go: it is the first part of each file
// bin/shiton/go.sk writes. What ends in __ or has c__ before it is ours: no name
// of a program is so.
//
// A *T is a pointer of Go's, nil where a ?*T is none; what else may be none is
// a maybe__. A []T is a slice, and so is an Array, whose room is all its own. An
// error is a panic, for the first who has an else.
package main

import (
	"bytes"
	"fmt"
	"os"
	"runtime/debug"
	"strings"
	"syscall"
	"unsafe"
)

type signed__ interface {
	~int8 | ~int16 | ~int32 | ~int64
}

type unsigned__ interface {
	~uint8 | ~uint16 | ~uint32 | ~uint64
}

type int__ interface{ signed__ | unsigned__ }

type maybe__[T any] struct {
	v  T
	ok bool
}

func some__[T any](x T) maybe__[T] { return maybe__[T]{x, true} }

// ---- the end of a program ---------------------------------------------------

// Of what the language does not let be, as a wasm has it: status 134 is an
// abort's.
func stop__(text string) {
	os.Stderr.WriteString("sk: " + text + "\n")
	os.Exit(134)
}

func over__() { stop__("a number does not fit") }

func outside__(at, count int) { stop__(fmt.Sprintf("%d of %d", at, count)) }

// ---- numbers ----------------------------------------------------------------

func add__[T signed__](a, b T) T {
	c := a + b
	if (c < a) != (b < 0) {
		over__()
	}
	return c
}

func addU__[T unsigned__](a, b T) T {
	c := a + b
	if c < a {
		over__()
	}
	return c
}

func sub__[T signed__](a, b T) T {
	c := a - b
	if (c > a) != (b < 0) {
		over__()
	}
	return c
}

func subU__[T unsigned__](a, b T) T {
	if b > a {
		over__()
	}
	return a - b
}

func mul__[T signed__](a, b T) T {
	c := a * b
	if b != 0 && (c/b != a || b == -1 && a < 0 && c < 0) {
		over__()
	}
	return c
}

func mulU__[T unsigned__](a, b T) T {
	c := a * b
	if b != 0 && c/b != a {
		over__()
	}
	return c
}

func quotient__[T signed__](a, b T) T {
	if b == 0 {
		stop__("a division by 0")
	}
	if b == -1 && a < 0 && -a < 0 {
		over__()
	}
	return a / b
}

func quotientU__[T unsigned__](a, b T) T {
	if b == 0 {
		stop__("a division by 0")
	}
	return a / b
}

func rest__[T signed__](a, b T) T { return a - quotient__(a, b)*b }

func restU__[T unsigned__](a, b T) T { return a - quotientU__(a, b)*b }

func by__[T int__](x T, width uint64) uint64 {
	if x < 0 || uint64(x) >= width {
		stop__("a shift by more than there is")
	}
	return uint64(x)
}

func to__[T, S int__](x S) T {
	y := T(x)
	if S(y) != x || (y < 0) != (x < 0) {
		over__()
	}
	return y
}

func bit__[T int__](x bool) T {
	if x {
		return 1
	}
	return 0
}

func and__(a, b bool) bool { return a && b }
func or__(a, b bool) bool  { return a || b }

// ---- places -----------------------------------------------------------------

func in__(at, count uint32) uint32 {
	if at >= count {
		outside__(int(at), int(count))
	}
	return at
}

func at__[T any](s []T, at uint32) *T {
	if uint64(at) >= uint64(len(s)) {
		outside__(int(at), len(s))
	}
	return &s[at]
}

// Where the first is, or would be: of none of what there is room for, too.
func items__[T any](s []T) *T { return unsafe.SliceData(s) }

func part__[T any](s []T, off, count uint32) []T {
	if uint64(off) > uint64(len(s)) || uint64(count) > uint64(len(s))-uint64(off) {
		outside__(int(uint64(off)+uint64(count)), len(s))
	}
	return s[off : off+count]
}

func pushBack__[T any](v *[]T, item T) struct{} {
	*v = append(*v, item)
	return struct{}{}
}

func append__[T any](v *[]T, items []T) struct{} {
	*v = append(*v, items...)
	return struct{}{}
}

func popNil__[T any](v *[]T) T {
	var zero T
	s := *v
	n := len(s)
	if n == 0 {
		return zero
	}
	x := s[n-1]
	s[n-1] = zero
	*v = s[:n-1]
	return x
}

func popMaybe__[T any](v *[]T) maybe__[T] {
	s := *v
	n := len(s)
	if n == 0 {
		return maybe__[T]{}
	}
	var zero T
	x := s[n-1]
	s[n-1] = zero
	*v = s[:n-1]
	return some__(x)
}

func cut__[T any](v *[]T, count uint32) struct{} {
	s := *v
	if uint64(count) > uint64(len(s)) {
		outside__(int(count), len(s))
	}
	clear(s[count:])
	*v = s[:count]
	return struct{}{}
}

func clear__[T any](v *[]T) struct{} {
	clear(*v)
	*v = nil
	return struct{}{}
}

func hasMap__[K comparable, V any](m *map[K]V, k K) bool {
	_, ok := (*m)[k]
	return ok
}

func hasMapBytes__[V any](m *map[string]V, k []byte) bool {
	_, ok := (*m)[string(k)]
	return ok
}

func getMapNil__[K comparable, V any](m *map[K]V, k K) V {
	return (*m)[k]
}

func getMapBytesNil__[V any](m *map[string]V, k []byte) V {
	return (*m)[string(k)]
}

func getMapMaybe__[K comparable, V any](m *map[K]V, k K) maybe__[V] {
	v, ok := (*m)[k]
	if !ok {
		return maybe__[V]{}
	}
	return some__(v)
}

func getMapBytesMaybe__[V any](m *map[string]V, k []byte) maybe__[V] {
	v, ok := (*m)[string(k)]
	if !ok {
		return maybe__[V]{}
	}
	return some__(v)
}

func putMap__[K comparable, V any](m *map[K]V, k K, v V) struct{} {
	if *m == nil {
		*m = make(map[K]V)
	}
	(*m)[k] = v
	return struct{}{}
}

func removeMap__[K comparable, V any](m *map[K]V, k K) bool {
	if *m == nil {
		return false
	}
	_, ok := (*m)[k]
	if ok {
		delete(*m, k)
	}
	return ok
}

func removeMapBytes__[V any](m *map[string]V, k []byte) bool {
	if *m == nil {
		return false
	}
	_, ok := (*m)[string(k)]
	if ok {
		delete(*m, string(k))
	}
	return ok
}

func clearMap__[K comparable, V any](m *map[K]V) struct{} {
	clear(*m)
	return struct{}{}
}

func added__[T any](v *[]T) *T {
	var zero T
	*v = append(*v, zero)
	return &(*v)[len(*v)-1]
}

func copy__[T any](to, of []T) struct{} {
	if len(of) > len(to) {
		outside__(len(of), len(to))
	}
	copy(to, of)
	return struct{}{}
}

func resizeVec__[T any](v *[]T, count uint32) struct{} {
	s := *v
	n := int(count)
	if n <= len(s) {
		clear(s[n:])
		*v = s[:n]
		return struct{}{}
	}
	if n <= cap(s) {
		old := len(s)
		*v = s[:n]
		clear((*v)[old:])
		return struct{}{}
	}
	more := make([]T, n, max(cap(s)*2, n))
	copy(more, s)
	*v = more
	return struct{}{}
}

func swap__[T any](a, b *T) struct{} { *a, *b = *b, *a; return struct{}{} }

func bytesOf__(text string) []byte { return unsafe.Slice(unsafe.StringData(text), len(text)) }

// A string of C's from where its first byte is, and where that of one is.
func text__(p *uint8) string {
	if p == nil {
		return ""
	}
	count := 0
	for *(*uint8)(unsafe.Add(unsafe.Pointer(p), count)) != 0 {
		count++
	}
	return string(unsafe.Slice(p, count))
}

func ofText__(text string) *uint8 { return &append([]byte(text), 0)[0] }

func as__[T any](x any) *T {
	p, _ := x.(*T)
	return p
}

// ---- what is made, and what ends --------------------------------------------

func made__[T any](construct func(x *T)) T {
	var x T
	construct(&x)
	return x
}

func madeNew__[T any](construct func(x *T)) *T {
	x := new(T)
	construct(x)
	return x
}

func ptr__[T any](x T) *T { return &x }

// A for of one turn, whose steps are those of a block: whatever leaves it, the
// end is come to.
func ending__(end func()) func(func() bool) {
	return func(steps func() bool) {
		defer end()
		steps()
	}
}

// ---- what is C's: as much as there is here ----------------------------------

var c__errno int32

func c____errno_location() *int32 { return &c__errno }

// What a call of the system's gives: -1 and why, when it does not.
func tried__(call func() (int, error)) int32 {
	for {
		got, err := call()
		if err == syscall.EINTR {
			continue
		}
		if err != nil {
			c__errno = int32(err.(syscall.Errno))
			return -1
		}
		return int32(got)
	}
}

// What printf makes of a form: of numbers, strings and characters.
func form__(form string, args []any) []byte {
	var made []byte
	for i := 0; i < len(form); i++ {
		if form[i] != '%' {
			made = append(made, form[i])
			continue
		}
		for i++; strings.IndexByte("lzh*", form[i]) >= 0; i++ {
		}
		if form[i] == '%' {
			made = append(made, '%')
			continue
		}
		x := args[0]
		args = args[1:]
		if p, is := x.(*uint8); is {
			if p == nil {
				x = "(null)"
			} else {
				x = text__(p)
			}
		}
		switch form[i] {
		case 'x':
			made = fmt.Appendf(made, "%x", x)
		case 'c':
			made = append(made, fmt.Sprintf("%c", x)...)
		default:
			made = fmt.Append(made, x)
		}
	}
	return made
}

func c__dprintf(fd int32, form *uint8, args ...any) int32 {
	return tried__(func() (int, error) { return syscall.Write(int(fd), form__(text__(form), args)) })
}

func c__snprintf(to *uint8, count uint32, form *uint8, args ...any) int32 {
	text := form__(text__(form), args)
	if count != 0 {
		kept := text[:min(len(text), int(count)-1)]
		copy(unsafe.Slice(to, count), kept)
		unsafe.Slice(to, count)[len(kept)] = 0
	}
	return int32(len(text))
}

func c__exit(status int32) { os.Exit(int(status & 0xff)) }
func c__abort()            { os.Exit(134) }

func c__strlen(text *uint8) uint32 { return uint32(len(text__(text))) }

func c__atoi(text *uint8) int32 {
	var n int32
	fmt.Sscanf(text__(text), "%d", &n)
	return n
}

func c__abs(x int32) int32 { return max(x, -x) }

func c__strerror(error int32) *uint8 {
	text := syscall.Errno(error).Error()
	return ofText__(strings.ToUpper(text[:1]) + text[1:])
}

func c__memchr(of *uint8, b int32, count uint32) *uint8 {
	at := bytes.IndexByte(unsafe.Slice(of, count), byte(b))
	if at < 0 {
		return nil
	}
	return (*uint8)(unsafe.Add(unsafe.Pointer(of), at))
}

func c__open(path *uint8, flags int32, mode ...any) int32 {
	bits := uint32(0)
	if len(mode) != 0 {
		fmt.Sscan(fmt.Sprint(mode[0]), &bits)
	}
	return tried__(func() (int, error) { return syscall.Open(text__(path), int(flags), bits) })
}

func c__close(fd int32) int32 {
	return tried__(func() (int, error) { return 0, syscall.Close(int(fd)) })
}

func c__read(fd int32, to *uint8, count uint32) int32 {
	return tried__(func() (int, error) { return syscall.Read(int(fd), unsafe.Slice(to, count)) })
}

func c__write(fd int32, of *uint8, count uint32) int32 {
	return tried__(func() (int, error) { return syscall.Write(int(fd), unsafe.Slice(of, count)) })
}

// ---- the program ------------------------------------------------------------

// A program is a compiler, mostly, which is done before it has filled the memory:
// the collector may come later than Go has it, unless GOGC says when.
func run__(main func(args []string) int32) {
	if os.Getenv("GOGC") == "" {
		debug.SetGCPercent(400)
	}
	c__exit(main(os.Args))
}
