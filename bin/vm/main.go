package main

import (
	"bufio"
	"fmt"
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

	throw(os.WriteFile(args[1], throw2(newKernel(Cred{}, defaultMemory).aot(module, nil, "--link")), 0o644))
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

	destination := throw2(os.CreateTemp(filepath.Dir(output), ".vm-*"))

	defer destination.Close()

	defer os.Remove(destination.Name())

	defer profiled()()

	writer := bufio.NewWriterSize(destination, 64<<10)
	in := newCompilerStream(source, nil)
	out := newCompilerStream(nil, writer)
	options := programOptions(asan)
	start := time.Now()
	err := newKernel(Cred{}, defaultMemory).runAot(in, out, append(options.arguments(), "--libc")...)
	read := throw2(in.result())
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
