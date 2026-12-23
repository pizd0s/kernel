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

func choose__[T any](test bool, a, b T) T {
	if test {
		return a
	}
	return b
}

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

func part__[T any](s []T, off, count uint32) []T {
	end := uint64(off) + uint64(count)
	if end > uint64(len(s)) {
		outside__(int(end), len(s))
	}
	return s[off:end]
}

// Where the first is, or would be: of none of what there is room for, too.
func items__[T any](s []T) *T { return unsafe.SliceData(s) }

func copy__[T any](to, of []T) {
	if len(of) > len(to) {
		outside__(len(of), len(to))
	}
	copy(to, of)
}

// A slice of what there was stays of that.
func resize__[T any](a *[]T, count uint32) {
	made := make([]T, count)
	copy(made, *a)
	*a = made
}

func take__[T any](from *T) T {
	var zero T
	x := *from
	*from = zero
	return x
}

func swap__[T any](a, b *T) { *a, *b = *b, *a }

func bytesOf__(text string) []byte { return unsafe.Slice(unsafe.StringData(text), len(text)) }

// A string of C's from where its first byte is, and where that of one is.
func text__(p *uint8) string {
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

func madeOrEnded__[T any](construct func(x *T), end func(x *T)) T {
	var x T
	right := false
	defer func() {
		if !right {
			end(&x)
		}
	}()
	construct(&x)
	right = true
	return x
}

// A for of one turn, whose steps are those of a block: whatever leaves it, the
// end is come to.
func ending__(end func()) func(func() bool) {
	return func(steps func() bool) {
		defer end()
		steps()
	}
}

// ---- errors -----------------------------------------------------------------

// One that a function throws, to who calls it.
type thrown__ struct{ error int32 }

// One of what a function made and gave to another, which is thrown where it was
// made: no else on the way is of it.
type flown__ struct {
	error int32
	of    *frame__
}

// A call of a function that makes others: where it is, is which.
type frame__ struct{ _ int8 }

func try__[T any](call func() T) (got T, error int32, failed bool) {
	defer func() {
		switch x := recover().(type) {
		case nil:
		case thrown__:
			error, failed = x.error, true
		default:
			panic(x)
		}
	}()
	return call(), 0, false
}

func tryNothing__(call func()) (error int32, failed bool) {
	_, error, failed = try__(func() bool { call(); return true })
	return
}

// What is done with an error that goes out of a function made in another, or of
// one that makes others: x is what it is, mine is this call, when it made some,
// and around is who has this one, when nobody who calls it knows that it throws.
// raises says that this one is so. One that comes while away is of who goes
// through what this yields.
func lands__(x any, mine, around *frame__, raises bool, away *bool) {
	if x == nil {
		return
	}
	if away == nil || !*away {
		error, right := int32(0), false
		switch x := x.(type) {
		case thrown__:
			error, right = x.error, raises
		case flown__:
			error, right = x.error, x.of == mine
		}
		if right && around != nil {
			panic(flown__{error, around})
		}
		if right {
			panic(thrown__{error})
		}
	}
	panic(x)
}

func away__[T any](away *bool, yield func(x T) bool) func(x T) bool {
	return func(x T) bool {
		*away = true
		on := yield(x)
		*away = false
		return on
	}
}

// What a function that throws yields, for one who does not know of it.
func later__[T any](mine *frame__, each func(func(x T) bool)) func(func(x T) bool) {
	return func(yield func(x T) bool) {
		away := false
		defer func() { lands__(recover(), nil, mine, true, &away) }()
		each(away__(&away, yield))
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
		if m, is := x.(maybe__[string]); is {
			x = m.v
			if !m.ok {
				x = "(null)"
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

func c__dprintf(fd int32, form maybe__[string], args ...any) int32 {
	return tried__(func() (int, error) { return syscall.Write(int(fd), form__(form.v, args)) })
}

func c__snprintf(to *uint8, count uint32, form maybe__[string], args ...any) int32 {
	text := form__(form.v, args)
	if count != 0 {
		kept := text[:min(len(text), int(count)-1)]
		copy(unsafe.Slice(to, count), kept)
		unsafe.Slice(to, count)[len(kept)] = 0
	}
	return int32(len(text))
}

func c__exit(status int32) { os.Exit(int(status & 0xff)) }
func c__abort()            { os.Exit(134) }

func c__strlen(text maybe__[string]) uint32 { return uint32(len(text.v)) }

func c__atoi(text maybe__[string]) int32 {
	var n int32
	fmt.Sscanf(text.v, "%d", &n)
	return n
}

func c__abs(x int32) int32 { return max(x, -x) }

func c__strerror(error int32) *uint8 {
	text := syscall.Errno(error).Error()
	return ofText__(strings.ToUpper(text[:1]) + text[1:])
}

func c__memchr(of unsafe.Pointer, b int32, count uint32) unsafe.Pointer {
	at := bytes.IndexByte(unsafe.Slice((*byte)(of), count), byte(b))
	if at < 0 {
		return nil
	}
	return unsafe.Add(of, at)
}

func c__open(path maybe__[string], flags int32, mode ...any) int32 {
	bits := uint32(0)
	if len(mode) != 0 {
		fmt.Sscan(fmt.Sprint(mode[0]), &bits)
	}
	return tried__(func() (int, error) { return syscall.Open(path.v, int(flags), bits) })
}

func c__close(fd int32) int32 {
	return tried__(func() (int, error) { return 0, syscall.Close(int(fd)) })
}

func c__read(fd int32, to unsafe.Pointer, count uint32) int32 {
	return tried__(func() (int, error) { return syscall.Read(int(fd), unsafe.Slice((*byte)(to), count)) })
}

func c__write(fd int32, of unsafe.Pointer, count uint32) int32 {
	return tried__(func() (int, error) { return syscall.Write(int(fd), unsafe.Slice((*byte)(of), count)) })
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
