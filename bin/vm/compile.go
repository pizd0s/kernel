package main

import (
	"bytes"
	_ "embed"
	"encoding/binary"
	"errors"
	"fmt"
	"os"
	"strings"
	"sync"

	"github.com/klauspost/compress/zstd"
)

var (
	//go:embed aot.aot
	compilerBlob []byte
	//go:embed libc.wasm
	libcBlob   []byte
	wasmHeader = []byte("\x00asm\x01\x00\x00\x00")
	exeMagic   = []byte("PZD1")
)

var unpacker = sync.OnceValue(func() *zstd.Decoder {
	return throw2(zstd.NewReader(nil, zstd.WithDecoderMaxMemory(unpackLimit)))
})

const (
	maxObjectHint = 16 << 30
	exeHeader     = 8
	unpackLimit   = 1 << 30
)

type CompileOptions struct {
	memoryTail  bool
	tailRanges  bool
	tailProfile bool

	asan bool

	// shrinks is of a program whose memory may get less during a call.
	shrinks bool
}

func compileOptions() CompileOptions {
	options := CompileOptions{memoryTail: true, tailRanges: true}

	switch mode := os.Getenv("VM_MEMORY_TAIL"); mode {
	case "", "1", "optimized":
	case "plain":
		options.tailRanges = false
	case "strict":
		options.memoryTail, options.tailRanges = false, false
	default:
		throwFmt("unknown memory tail mode %q", mode)
	}

	options.tailProfile = options.tailRanges && os.Getenv("VM_TAIL_PROFILE") != ""

	return options
}

func (o CompileOptions) arguments() []string {
	if o.shrinks {
		o.shrinks = false

		return append(o.arguments(), "--shrinks")
	}

	switch o {
	case CompileOptions{memoryTail: true, tailRanges: true}:
		return nil
	case CompileOptions{memoryTail: true}:
		return []string{"--plain"}
	case CompileOptions{memoryTail: true, tailRanges: true, tailProfile: true}:
		return []string{"--tail-profile"}
	case CompileOptions{}:
		return []string{"--strict"}
	case CompileOptions{asan: true}:
		return []string{"--asan"}
	}

	throwFmt("compile options %+v are no arguments of the compiler", o)

	return nil
}

func (k *Kernel) compileObject(module []byte, options CompileOptions) ([]byte, error) {
	return k.aot(module, objectSize, append(options.arguments(), "--libc")...)
}

func (k *Kernel) aot(module []byte, size func(first []byte) int, arguments ...string) ([]byte, error) {
	input := newMemfd(&LinearMemory{data: module}, 0, int64(len(module)))
	out := newCapture(size)

	if err := k.runAot(input, out, arguments...); err != nil {
		return nil, err
	}

	b := out.bytes()

	if len(b) != cap(b) {
		b = bytes.Clone(b)
	}

	return b, nil
}

func (k *Kernel) runAot(input, out Object, arguments ...string) error {
	code := k.compiler()
	p := k.process(0, nil)
	diagnostic := newCapture(nil)

	p.files.put(0, opened(input, O_RDONLY), false)
	p.files.put(1, opened(out, O_WRONLY), false)
	p.files.put(2, opened(diagnostic, O_WRONLY), false)
	p.files.put(3, opened(newMemfd(&LinearMemory{data: libcBlob}, 0, int64(len(libcBlob))), O_RDONLY), false)

	status := p.run(&ExecImage{code: code, argv: stringsOf(append([]string{"aot"}, arguments...)), envp: stringsOf(compilerEnv())})
	text := strings.TrimSpace(string(diagnostic.bytes()))
	failed := ""

	switch {
	case status&0x7f != 0:
		failed = fmt.Sprintf("aot killed by %s: %s", signalName(status&0x7f), text)
	case status != 0:
		failed = fmt.Sprintf("aot exited with code %d: %s", status>>8&0xff, text)
	}

	if failed != "" && p.starved {
		return fmt.Errorf("%s: %w", failed, ENOMEM)
	}

	if failed != "" {
		return errors.New(failed)
	}

	return nil
}

func objectSize(header []byte) int {
	if len(header) < 16 || !bytes.HasPrefix(header, []byte(objectMagic)) {
		return 0
	}

	size := binary.LittleEndian.Uint64(header[8:])

	if size > maxObjectHint {
		return 0
	}

	return int(size)
}

func programOptions(asan bool) CompileOptions {
	if asan {
		return CompileOptions{asan: true}
	}

	return compileOptions()
}

func exeLength(header []byte, size int64) (int, error) {
	if len(header) < exeHeader || !bytes.HasPrefix(header, exeMagic) {
		return 0, nil
	}

	length := int64(binary.LittleEndian.Uint32(header[len(exeMagic):]))

	if length <= exeHeader || length > size {
		return 0, fmt.Errorf("PZD1: a length of %d in a file of %d bytes: %w", length, size, ENOEXEC)
	}

	return int(length), nil
}

func unpack(exe []byte) ([]byte, error) {
	module, err := unpacker().DecodeAll(exe[exeHeader:], nil)

	if err != nil {
		return nil, fmt.Errorf("zstd: %v: %w", err, ENOEXEC)
	}

	return module, nil
}

func (k *Kernel) compileExecutable(exe []byte, options CompileOptions) (*CodeObject, error) {
	module, err := unpack(exe)

	if err != nil {
		return nil, err
	}

	return k.compileModule(module, options)
}

// collected tells whether a program is one with a GC, by what it is given of the
// kernel: its import section has __kernel_gc_new.
func collected(module []byte) bool {
	const importSection = 2

	for at := len(wasmHeader); at < len(module); {
		id := module[at]
		size, n := binary.Uvarint(module[at+1:])
		from := at + 1 + n

		if n <= 0 || size > uint64(len(module)-from) {
			return false
		}

		at = from + int(size)

		if id == importSection {
			return bytes.Contains(module[from:at], []byte("\x06kernel\x0f__kernel_gc_new\x00"))
		}
	}

	return false
}

func (k *Kernel) compileModule(data []byte, options CompileOptions) (obj *CodeObject, err error) {
	if !bytes.HasPrefix(data, wasmHeader) {
		return nil, ENOEXEC
	}

	if options.shrinks = collected(data); options.shrinks {
		// It has nothing of malloc, which is what asan looks after.
		options.asan = false
	}

	if e := try(func() {
		b, failed := k.compileObject(data, options)

		if failed != nil && !errors.Is(failed, ENOMEM) {
			failed = fmt.Errorf("%s: %w", failed, ENOEXEC)
		}

		if failed != nil {
			err = failed

			return
		}

		obj = readObject(b)
	}); e != nil {
		return nil, fmt.Errorf("%s: %w", e, ENOEXEC)
	}

	return obj, err
}
