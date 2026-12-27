package main

import (
	"bufio"
	"bytes"
	_ "embed"
	"encoding/binary"
	"errors"
	"fmt"
	"io"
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

func prep1AfterCode(p1 []byte) uint64 {
	if len(p1) < 29 {
		return 0
	}

	return binary.LittleEndian.Uint64(p1[21:29])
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

type BatchReader struct {
	jobs <-chan []byte
	cur  []byte
}

func (r *BatchReader) Read(p []byte) (int, error) {
	return r.read(p)
}

func (r *BatchReader) read(p []byte) (int, error) {
	for len(r.cur) == 0 {
		b, ok := <-r.jobs

		if !ok {
			return 0, io.EOF
		}

		r.cur = b
	}

	n := copy(p, r.cur)
	r.cur = r.cur[n:]

	return n, nil
}

func readU32Leb(r *bufio.Reader) (uint32, int, error) {
	var v uint32

	for shift := uint(0); ; shift += 7 {
		b, err := r.ReadByte()

		if err != nil {
			return 0, 0, err
		}

		if shift > 28 || (shift == 28 && b > 15) {
			return 0, 0, errors.New("malformed module: a number too long")
		}

		v |= uint32(b&0x7f) << shift

		if b < 0x80 {
			return v, int(shift/7) + 1, nil
		}
	}
}

func streamWasmBatches(r *bufio.Reader, totalBodies uint32, shards int, jobs chan<- []byte, stop <-chan struct{}) error {
	var hdr [8]byte

	if _, err := io.ReadFull(r, hdr[:]); err != nil {
		return err
	}

	send := func(b []byte) bool {
		if len(b) == 0 {
			return true
		}

		select {
		case jobs <- b:
			return true
		case <-stop:
			return false
		}
	}

	var progBodies uint32

	for {
		id, err := r.ReadByte()

		if err == io.EOF {
			break
		}

		if err != nil {
			return err
		}

		size, _, err := readU32Leb(r)

		if err != nil {
			return err
		}

		if id != 10 {
			if _, err := io.CopyN(io.Discard, r, int64(size)); err != nil {
				return err
			}

			continue
		}

		cnt, n, err := readU32Leb(r)

		if err != nil {
			return err
		}

		progBodies = cnt
		bodyRelOff := uint32(n)
		targetBytes := min(32<<10, max(4<<10, int(size)/(shards*32)))
		maxFuncs := 64

		if targetBytes <= 8<<10 {
			maxFuncs = 32
		}

		var batch []byte

		batchFuncs := 0

		for i := uint32(0); i < progBodies; i++ {
			bodyLen, ln, err := readU32Leb(r)

			if err != nil {
				return err
			}

			bodyRelOff += uint32(ln)
			bodyOff := bodyRelOff
			bodyRelOff += bodyLen
			itemLen := 12 + int(bodyLen)

			if batchFuncs > 0 && (len(batch)+itemLen > targetBytes || batchFuncs >= maxFuncs) {
				if !send(batch) {
					return nil
				}

				batch = nil
				batchFuncs = 0
			}

			if batch == nil {
				batch = make([]byte, 0, max(targetBytes, itemLen))
			}

			at := len(batch)
			batch = batch[:at+itemLen]
			binary.LittleEndian.PutUint32(batch[at:], i)
			binary.LittleEndian.PutUint32(batch[at+4:], bodyOff)
			binary.LittleEndian.PutUint32(batch[at+8:], bodyLen)

			if _, err := io.ReadFull(r, batch[at+12:]); err != nil {
				return err
			}

			batchFuncs++

			if len(batch) >= targetBytes || batchFuncs >= maxFuncs {
				if !send(batch) {
					return nil
				}

				batch = nil
				batchFuncs = 0
			}
		}

		if !send(batch) {
			return nil
		}

		break
	}

	if progBodies < totalBodies {
		var batch []byte

		batchFuncs := 0

		for fnBody := progBodies; fnBody < totalBodies; fnBody++ {
			if batch == nil {
				batch = make([]byte, 0, 8*12)
			}

			batch = binary.LittleEndian.AppendUint32(batch, fnBody)
			batch = binary.LittleEndian.AppendUint32(batch, 0)
			batch = binary.LittleEndian.AppendUint32(batch, 0)
			batchFuncs++

			if batchFuncs >= 8 {
				if !send(batch) {
					return nil
				}

				batch = nil
				batchFuncs = 0
			}
		}

		send(batch)
	}

	return nil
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
	totalBodies := prep1Bodies(p1Bytes)
	shards := aotShardCount(totalBodies, len(k.pool.mem))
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
		// Initialize the compiler object once before spawning parallel workers.
		_ = k.compiler()
		jobs := make(chan []byte, 2*shards)
		stop := make(chan struct{})

		var stopOnce sync.Once

		cancel := func() {
			stopOnce.Do(func() { close(stop) })
		}

		var prodErr error
		var prodWg sync.WaitGroup

		prodWg.Add(1)

		go func() {
			defer prodWg.Done()
			defer close(jobs)

			prodErr = streamWasmBatches(bufio.NewReaderSize(bytes.NewReader(module), 64<<10), totalBodies, shards, jobs, stop)
		}()

		errs := make([]error, shards)

		var wg sync.WaitGroup

		wg.Add(shards)

		for s := 0; s < shards; s++ {
			bodiesCaps[s] = newCapture(nil)
			prep2Caps[s] = newCapture(nil)

			go func(idx int) {
				defer wg.Done()

				pipeArgs := make([]string, 0, 2+len(args))
				pipeArgs = append(pipeArgs, "2", "--pipe")
				pipeArgs = append(pipeArgs, args...)
				perr := k.runAotPass(
					[]Object{
						newCompilerStream(&BatchReader{jobs: jobs}, nil),
						bodiesCaps[idx],
						nil,
						newMemfd(&LinearMemory{data: p1Bytes}, 0, int64(len(p1Bytes))),
						prep2Caps[idx],
					},
					pipeArgs...,
				)
				errs[idx] = perr

				if perr != nil {
					cancel()
				}
			}(s)
		}

		wg.Wait()
		cancel()
		prodWg.Wait()

		for _, err := range errs {
			if err != nil {
				return nil, err
			}
		}

		if prodErr != nil {
			return nil, prodErr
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
	afterCode := prep1AfterCode(p1Bytes)
	wasmTail := module

	if afterCode > 0 && afterCode <= uint64(len(module)) {
		wasmTail = module[afterCode:]
	} else {
		afterCode = 0
	}

	fds[5] = newMemfd(&LinearMemory{data: wasmTail}, 0, int64(len(wasmTail)))

	for s := 1; s < shards; s++ {
		bds := bodiesCaps[s].bytes()
		p2s := prep2Caps[s].bytes()
		fds[6+2*(s-1)] = newMemfd(&LinearMemory{data: bds}, 0, int64(len(bds)))
		fds[6+2*(s-1)+1] = newMemfd(&LinearMemory{data: p2s}, 0, int64(len(p2s)))
	}

	p3Args := make([]string, 0, 4+len(args))
	p3Args = append(p3Args, "3")

	if shards > 1 {
		p3Args = append(p3Args, "--shards", strconv.Itoa(shards))
	}

	if afterCode > 0 {
		p3Args = append(p3Args, "--after-code")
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
	size := head + ((max(text, 1) + objectPage - 1) &^ (objectPage - 1)) + rodata + (64 << 10)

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
