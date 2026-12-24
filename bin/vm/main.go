package main

import (
	"bufio"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"runtime/pprof"
	"strconv"
	"strings"
	"time"
)

func usage() {
	throwFmt("usage: vm [-v] [--asan] -o output.o input.wasm\n       vm link -o output.wasm input.wasm\n       vm run [-a argv0] [--asan] [--strace[=class,...]] [--user uid[:gid]] [--memory size] [--disk name=file]... [--net] -- module.wasm [arg...]\n       vm spec test.json\n       vm stand [--repeat N] im|pdf|djvu|svg|magic object.o file...")
}

func main() {
	code := 0

	if e := try(func() {
		setupVmChaos()

		args := os.Args[1:]

		if len(args) > 0 && args[0] == "run" {
			code = runCommand(args[1:])

			return
		}

		if len(args) > 0 && args[0] == "spec" {
			code = specCommand(args[1:])

			return
		}

		if len(args) > 0 && args[0] == "stand" {
			code = standCommand(args[1:])

			return
		}

		if len(args) > 0 && args[0] == "link" {
			linkCommand(args[1:])

			return
		}

		compileCommand(args)
	}); e != nil {
		restoreHostTerminal()
		fmt.Fprintln(os.Stderr, "vm:", e)
		os.Exit(1)
	}

	restoreHostTerminal()
	os.Exit(code)
}

func linkCommand(args []string) {
	if len(args) != 3 || args[0] != "-o" {
		usage()
	}

	module := throw2(os.ReadFile(args[2]))

	throw(os.WriteFile(args[1], throw2(newKernel(Cred{}, defaultMemory).aotLink(module)), 0o644))
}

func compileCommand(args []string) {
	var input, output string

	verbose, asan := false, false

	for len(args) > 0 {
		arg := args[0]

		args = args[1:]

		switch arg {
		case "-o":
			if len(args) == 0 {
				usage()
			}

			output = args[0]
			args = args[1:]
		case "-v":
			verbose = true
		case "--asan":
			asan = true
		default:
			if input != "" {
				usage()
			}

			input = arg
		}
	}

	if input == "" || output == "" {
		usage()
	}

	source := throw2(os.Open(input))

	defer source.Close()

	dir := filepath.Dir(output)
	destination := throw2(os.CreateTemp(dir, ".vm-*"))

	defer destination.Close()

	defer os.Remove(destination.Name())

	prep1 := throw2(os.CreateTemp(dir, ".vm-p1-*"))

	defer prep1.Close()

	defer os.Remove(prep1.Name())

	bodies := throw2(os.CreateTemp(dir, ".vm-bd-*"))

	defer bodies.Close()

	defer os.Remove(bodies.Name())

	prep2 := throw2(os.CreateTemp(dir, ".vm-p2-*"))

	defer prep2.Close()

	defer os.Remove(prep2.Name())

	defer profiled()()

	info := throw2(source.Stat())

	var saved *os.File
	var r1 io.Reader = source

	if !info.Mode().IsRegular() {
		saved = throw2(os.CreateTemp(dir, ".vm-in-*"))

		defer saved.Close()

		defer os.Remove(saved.Name())

		r1 = io.TeeReader(source, saved)
	}

	options := programOptions(asan)
	passArgs := append(options.arguments(), "--libc")
	k := newKernel(Cred{}, defaultMemory)
	start := time.Now()

	p1Writer := bufio.NewWriterSize(prep1, 64<<10)
	in1 := newCompilerStream(r1, nil)
	out1 := newCompilerStream(nil, p1Writer)
	err := k.runAotPass(
		[]Object{in1, out1, nil, newMemfd(&LinearMemory{data: libcBlob}, 0, int64(len(libcBlob)))},
		append([]string{"1"}, passArgs...)...,
	)
	read := throw2(in1.result())
	throw2(out1.result())
	throw(err)
	throw(p1Writer.Flush())

	var r2 io.Reader

	if saved != nil {
		throw2(saved.Seek(0, io.SeekStart))
		r2 = saved
	} else {
		throw2(source.Seek(0, io.SeekStart))
		r2 = source
	}

	throw2(prep1.Seek(0, io.SeekStart))

	bdWriter := bufio.NewWriterSize(bodies, 64<<10)
	p2Writer := bufio.NewWriterSize(prep2, 64<<10)
	in2 := newCompilerStream(r2, nil)
	p1In2 := newCompilerStream(bufio.NewReaderSize(prep1, 64<<10), nil)
	bdOut := newCompilerStream(nil, bdWriter)
	p2Out := newCompilerStream(nil, p2Writer)
	err = k.runAotPass(
		[]Object{in2, bdOut, nil, p1In2, p2Out},
		append([]string{"2"}, passArgs...)...,
	)
	throw2(in2.result())
	throw2(p1In2.result())
	throw2(bdOut.result())
	throw2(p2Out.result())
	throw(err)
	throw(bdWriter.Flush())
	throw(p2Writer.Flush())

	throw2(bodies.Seek(0, io.SeekStart))
	throw2(prep1.Seek(0, io.SeekStart))
	throw2(prep2.Seek(0, io.SeekStart))

	writer := bufio.NewWriterSize(destination, 64<<10)
	bdIn := newCompilerStream(bufio.NewReaderSize(bodies, 64<<10), nil)
	p1In3 := newCompilerStream(bufio.NewReaderSize(prep1, 64<<10), nil)
	p2In := newCompilerStream(bufio.NewReaderSize(prep2, 64<<10), nil)
	out := newCompilerStream(nil, writer)
	err = k.runAotPass(
		[]Object{bdIn, out, nil, p1In3, p2In},
		append([]string{"3"}, passArgs...)...,
	)
	throw2(bdIn.result())
	throw2(p1In3.result())
	throw2(p2In.result())
	written := throw2(out.result())

	throw(err)
	throw(writer.Flush())

	elapsed := time.Since(start)

	throw(destination.Chmod(0o644))
	throw(destination.Close())
	throw(os.Rename(destination.Name(), output))

	if verbose {
		fmt.Fprintf(os.Stderr, "vm: %d bytes -> %d bytes in %s\n", read, written, elapsed)
	}
}

// profiled takes a profile of the processor's time, where VM_PROFILE says, till
// what it gives is called. The guests' functions are in it by their names.
func profiled() func() {
	path := os.Getenv("VM_PROFILE")

	if path == "" {
		return func() {}
	}

	throw(pprof.StartCPUProfile(throw2(os.Create(path))))

	return pprof.StopCPUProfile
}

func runCommand(args []string) int {
	argv0, asan, network, memory, traced := "", false, false, uint64(defaultMemory), uint32(0)

	var disks []Disk
	var user Cred

	for len(args) > 0 && args[0] != "--" {
		switch {
		case args[0] == "--asan":
			asan = true
			args = args[1:]
		case args[0] == "--net":
			network = true
			args = args[1:]
		case args[0] == "--strace":
			traced = TRACE_SYSTEM | TRACE_PROCESS | TRACE_SIGNALS | TRACE_FAULTS
			args = args[1:]
		case strings.HasPrefix(args[0], "--strace="):
			traced = traceClasses(strings.TrimPrefix(args[0], "--strace="))

			if traced == 0 {
				usage()
			}

			args = args[1:]
		case len(args) > 1 && args[0] == "--user":
			uid, gid, ok := parseUser(args[1])

			if !ok {
				usage()
			}

			user = Cred{uids: [3]uint32{uid, uid, uid}, gids: [3]uint32{gid, gid, gid}}
			args = args[2:]
		case len(args) > 1 && args[0] == "-a":
			argv0 = args[1]
			args = args[2:]
		case len(args) > 1 && args[0] == "--memory":
			size, ok := parseSize(args[1])

			if !ok {
				usage()
			}

			memory = size
			args = args[2:]
		case len(args) > 1 && args[0] == "--disk":
			name, path, ok := strings.Cut(args[1], "=")

			if !ok || name == "" || path == "" || strings.ContainsAny(name, "/ ") {
				usage()
			}

			disks = append(disks, Disk{name: name, path: path})
			args = args[2:]
		default:
			usage()
		}
	}

	if len(args) < 2 {
		usage()
	}

	args = args[1:]

	if argv0 == "" {
		argv0 = args[0]
	}

	argv := append([]string{argv0}, args[1:]...)

	defer profiled()()

	return runModule(args[0], argv, asan, network, disks, user, memory, traced)
}

func traceClasses(text string) uint32 {
	names := map[string]uint32{"system": TRACE_SYSTEM, "library": TRACE_LIBRARY, "process": TRACE_PROCESS, "signals": TRACE_SIGNALS, "faults": TRACE_FAULTS}
	classes := uint32(0)

	for _, name := range strings.Split(text, ",") {
		if names[name] == 0 {
			return 0
		}

		classes |= names[name]
	}

	return classes
}

func parseSize(text string) (uint64, bool) {
	units := map[byte]uint64{'K': 1 << 10, 'M': 1 << 20, 'G': 1 << 30}
	unit := uint64(1)

	if n := len(text); n > 0 && units[text[n-1]] != 0 {
		unit, text = units[text[n-1]], text[:n-1]
	}

	n, err := strconv.ParseUint(text, 10, 64)

	if err != nil || n == 0 || n > (1<<46)/unit {
		return 0, false
	}

	return n * unit, true
}

func parseUser(text string) (uid, gid uint32, ok bool) {
	u, g, both := strings.Cut(text, ":")

	if !both {
		g = u
	}

	a, errA := strconv.ParseUint(u, 10, 32)
	b, errB := strconv.ParseUint(g, 10, 32)

	if errA != nil || errB != nil || a == uint64(keep) || b == uint64(keep) {
		return 0, 0, false
	}

	return uint32(a), uint32(b), true
}
