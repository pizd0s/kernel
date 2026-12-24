package main

import (
	"bytes"
	_ "embed"
	"encoding/binary"
	"errors"
	"fmt"
	"os"
	"runtime"
	"strconv"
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

func prep1Bodies(p1 []byte) uint32 {
	if len(p1) < 21 {
		return 0
	}

	return binary.LittleEndian.Uint32(p1[17:21])
}

func aotShardCount(bodies uint32, poolBytes int) int {
	if v := os.Getenv("VM_AOT_SHARDS"); v != "" {
		if n, err := strconv.Atoi(v); err == nil && n >= 1 {
			if n > 64 {
				n = 64
			}

			if bodies > 0 && n > int(bodies) {
				n = int(bodies)
			}

			return max(1, n)
		}
	}

	procs := runtime.GOMAXPROCS(0)

	if procs <= 1 || bodies < 64 {
		return 1
	}

	n := min(procs, 16, int(bodies/32))

	if poolBytes > 0 {
		n = min(n, max(1, poolBytes/(128<<20)))
	}

	return max(1, n)
}

func (k *Kernel) compileObject(module []byte, options CompileOptions) ([]byte, error) {
	args := append(options.arguments(), "--libc")
	prep1 := newCapture(nil)

	if err := k.runAotPass(
		[]Object{
			newMemfd(&LinearMemory{data: module}, 0, int64(len(module))),
			prep1,
			nil,
			newMemfd(&LinearMemory{data: libcBlob}, 0, int64(len(libcBlob))),
		},
		append([]string{"1"}, args...)...,
	); err != nil {
		return nil, err
	}

	p1Bytes := prep1.bytes()
	shards := aotShardCount(prep1Bodies(p1Bytes), len(k.pool.mem))
	bodiesCaps := make([]*CompilerStream, shards)
	prep2Caps := make([]*CompilerStream, shards)

	if shards == 1 {
		bodiesCaps[0] = newCapture(nil)
		prep2Caps[0] = newCapture(nil)

		if err := k.runAotPass(
			[]Object{
				newMemfd(&LinearMemory{data: module}, 0, int64(len(module))),
				bodiesCaps[0],
				nil,
				newMemfd(&LinearMemory{data: p1Bytes}, 0, int64(len(p1Bytes))),
				prep2Caps[0],
			},
			append([]string{"2"}, args...)...,
		); err != nil {
			return nil, err
		}
	} else {
		// Initialize the compiler object once before spawning parallel shards.
		_ = k.compiler()
		errs := make([]error, shards)
		var wg sync.WaitGroup
		wg.Add(shards)

		for s := 0; s < shards; s++ {
			bodiesCaps[s] = newCapture(nil)
			prep2Caps[s] = newCapture(nil)

			go func(idx int) {
				defer wg.Done()

				shardArgs := make([]string, 0, 3+len(args))
				shardArgs = append(shardArgs, "2", "--shard", fmt.Sprintf("%d/%d", idx, shards))
				shardArgs = append(shardArgs, args...)
				errs[idx] = k.runAotPass(
					[]Object{
						newMemfd(&LinearMemory{data: module}, 0, int64(len(module))),
						bodiesCaps[idx],
						nil,
						newMemfd(&LinearMemory{data: p1Bytes}, 0, int64(len(p1Bytes))),
						prep2Caps[idx],
					},
					shardArgs...,
				)
			}(s)
		}

		wg.Wait()

		for _, err := range errs {
			if err != nil {
				return nil, err
			}
		}
	}

	out := newCapture(objectSize)
	bd0 := bodiesCaps[0].bytes()
	p20 := prep2Caps[0].bytes()
	fds := make([]Object, 6+2*(shards-1))
	fds[0] = newMemfd(&LinearMemory{data: bd0}, 0, int64(len(bd0)))
	fds[1] = out
	fds[3] = newMemfd(&LinearMemory{data: p1Bytes}, 0, int64(len(p1Bytes)))
	fds[4] = newMemfd(&LinearMemory{data: p20}, 0, int64(len(p20)))
	fds[5] = newMemfd(&LinearMemory{data: module}, 0, int64(len(module)))

	for s := 1; s < shards; s++ {
		bds := bodiesCaps[s].bytes()
		p2s := prep2Caps[s].bytes()
		fds[6+2*(s-1)] = newMemfd(&LinearMemory{data: bds}, 0, int64(len(bds)))
		fds[6+2*(s-1)+1] = newMemfd(&LinearMemory{data: p2s}, 0, int64(len(p2s)))
	}

	p3Args := make([]string, 0, 3+len(args))
	p3Args = append(p3Args, "3")

	if shards > 1 {
		p3Args = append(p3Args, "--shards", strconv.Itoa(shards))
	}

	p3Args = append(p3Args, args...)

	if err := k.runAotPass(fds, p3Args...); err != nil {
		return nil, err
	}

	b := out.bytes()

	if len(b) != cap(b) {
		b = bytes.Clone(b)
	}

	return b, nil
}

func (k *Kernel) aotLink(module []byte) ([]byte, error) {
	out := newCapture(nil)

	if err := k.runAotPass(
		[]Object{
			newMemfd(&LinearMemory{data: module}, 0, int64(len(module))),
			out,
			nil,
			newMemfd(&LinearMemory{data: libcBlob}, 0, int64(len(libcBlob))),
		},
		"--link",
	); err != nil {
		return nil, err
	}

	b := out.bytes()

	if len(b) != cap(b) {
		b = bytes.Clone(b)
	}

	return b, nil
}

func (k *Kernel) runAotPass(fds []Object, arguments ...string) error {
	code := k.compiler()
	p := k.process(0, nil)
	diagnostic := newCapture(nil)

	for fd, obj := range fds {
		if obj == nil {
			continue
		}

		mode := O_RDONLY

		if fd == 1 || fd == 4 {
			mode = O_WRONLY

			if fd == 4 && len(arguments) > 0 && arguments[0] == "3" {
				mode = O_RDONLY
			}
		}

		p.files.put(fd, opened(obj, mode), false)
	}

	p.files.put(2, opened(diagnostic, O_WRONLY), false)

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
	if len(header) < objectHeader || !bytes.HasPrefix(header, []byte(objectMagic)) {
		return 0
	}

	head := binary.LittleEndian.Uint64(header[8:])
	text := binary.LittleEndian.Uint64(header[16:])
	rodata := binary.LittleEndian.Uint64(header[24:])
	size := head + ((max(text, 1)+objectPage-1)&^(objectPage-1)) + rodata + (64 << 10)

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
