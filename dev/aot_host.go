package main

import (
	"bufio"
	"encoding/binary"
	"errors"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strconv"
	"sync"
	"syscall"
)

func init() {
	if len(os.Args) >= 2 {
		switch os.Args[1] {
		case "1", "2", "3", "--link":
			return
		}
	}

	os.Exit(runThreePass(os.Args[1:]))
}

func runThreePass(args []string) int {
	hasLibc := false

	for _, a := range args {
		if a == "--libc" {
			hasLibc = true
		}
	}

	var st syscall.Stat_t

	if err := syscall.Fstat(1, &st); err != nil {
		fmt.Fprintf(os.Stderr, "aot: stdout failed: %v\n", err)
		return 1
	}

	var first [1]byte
	var firstN int

	for {
		n, err := syscall.Read(0, first[:])

		if err == syscall.EINTR {
			continue
		}

		if err != nil {
			fmt.Fprintf(os.Stderr, "aot: stdin read failed: %v\n", err)
			return 1
		}

		firstN = n
		break
	}

	dir, err := os.MkdirTemp("", "aot3p-")

	if err != nil {
		fmt.Fprintf(os.Stderr, "aot: %v\n", err)
		return 1
	}

	defer os.RemoveAll(dir)

	inPath := filepath.Join(dir, "in.wasm")

	if err := copyStdinToFile(first[:firstN], os.Stdin, inPath); err != nil {
		fmt.Fprintf(os.Stderr, "aot: stdin read failed: %v\n", err)
		return 1
	}

	libcPath := ""

	if hasLibc {
		libcPath = filepath.Join(dir, "libc.wasm")
		fd3 := os.NewFile(3, "libc")

		if err := copyToFile(fd3, libcPath); err != nil {
			fmt.Fprintf(os.Stderr, "aot: %v\n", err)
			return 1
		}
	}

	exe, err := os.Executable()

	if err != nil {
		fmt.Fprintf(os.Stderr, "aot: %v\n", err)
		return 1
	}

	p1Path := filepath.Join(dir, "p1")

	var extra1 []extraSpec

	if hasLibc {
		extra1 = append(extra1, extraSpec{path: libcPath})
	}

	if rc := runPass(exe, "1", args, inPath, p1Path, extra1); rc != 0 {
		return rc
	}

	shards, totalBodies := hostShardCount(p1Path)
	bdPaths := make([]string, shards)
	p2Paths := make([]string, shards)

	for s := 0; s < shards; s++ {
		bdPaths[s] = filepath.Join(dir, fmt.Sprintf("bd-%d", s))
		p2Paths[s] = filepath.Join(dir, fmt.Sprintf("p2-%d", s))
	}

	if shards == 1 {
		if rc := runPass(exe, "2", args, inPath, bdPaths[0], []extraSpec{{path: p1Path}, {path: p2Paths[0], write: true}}); rc != 0 {
			return rc
		}
	} else {
		jobs := make(chan []byte, 2*shards)
		stop := make(chan struct{})
		var stopOnce sync.Once
		cancel := func() { stopOnce.Do(func() { close(stop) }) }

		var prodErr error
		var prodWg sync.WaitGroup
		prodWg.Add(1)

		go func() {
			defer prodWg.Done()
			defer close(jobs)

			inF, oerr := os.Open(inPath)

			if oerr != nil {
				prodErr = oerr
				return
			}

			defer inF.Close()

			prodErr = hostStreamBatches(bufio.NewReaderSize(inF, 256<<10), totalBodies, shards, jobs, stop)
		}()

		rcs := make([]int, shards)
		var wg sync.WaitGroup
		wg.Add(shards)

		for s := 0; s < shards; s++ {
			go func(idx int) {
				defer wg.Done()

				pipeArgs := make([]string, 0, 1+len(args))
				pipeArgs = append(pipeArgs, "--pipe")
				pipeArgs = append(pipeArgs, args...)
				rc := runPassPipe(exe, "2", pipeArgs, jobs, bdPaths[idx], []extraSpec{{path: p1Path}, {path: p2Paths[idx], write: true}})
				rcs[idx] = rc

				if rc != 0 {
					cancel()
				}
			}(s)
		}

		wg.Wait()
		cancel()
		prodWg.Wait()

		for _, rc := range rcs {
			if rc != 0 {
				return rc
			}
		}

		if prodErr != nil {
			fmt.Fprintf(os.Stderr, "aot: %v\n", prodErr)
			return 1
		}
	}

	extra3 := make([]extraSpec, 0, 3+2*(shards-1))
	extra3 = append(extra3, extraSpec{path: p1Path}, extraSpec{path: p2Paths[0]}, extraSpec{path: inPath})

	for s := 1; s < shards; s++ {
		extra3 = append(extra3, extraSpec{path: bdPaths[s]}, extraSpec{path: p2Paths[s]})
	}

	p3Args := args

	if shards > 1 {
		p3Args = append([]string{"--shards", strconv.Itoa(shards)}, args...)
	}

	return runPass(exe, "3", p3Args, bdPaths[0], "", extra3)
}

func hostShardCount(p1Path string) (int, uint32) {
	var bodies uint32

	if f, err := os.Open(p1Path); err == nil {
		var hdr [21]byte

		if n, rerr := io.ReadFull(f, hdr[:]); rerr == nil && n == len(hdr) {
			bodies = binary.LittleEndian.Uint32(hdr[17:21])
		}

		f.Close()
	}

	shards := 1

	if v := os.Getenv("VM_AOT_SHARDS"); v != "" {
		if n, err := strconv.Atoi(v); err == nil && n >= 1 {
			if n > 64 {
				n = 64
			}

			if bodies > 0 && n > int(bodies) {
				n = int(bodies)
			}

			shards = max(1, n)
		}
	} else if procs := runtime.GOMAXPROCS(0); procs > 1 && bodies >= 64 {
		shards = min(procs, 16, int(bodies/32))
	}

	if shards > 1 {
		var rlim syscall.Rlimit

		if syscall.Getrlimit(syscall.RLIMIT_NOFILE, &rlim) == nil && rlim.Cur < 256 {
			if capShards := int(rlim.Cur) - 16; capShards < 6 {
				shards = 1
			} else if maxS := capShards / 3; shards > maxS {
				shards = max(1, maxS)
			}
		}
	}

	return max(1, shards), bodies
}

func hostReadU32Leb(r *bufio.Reader) (uint32, int, error) {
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

func hostStreamBatches(r *bufio.Reader, totalBodies uint32, shards int, jobs chan<- []byte, stop <-chan struct{}) error {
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

		size, _, err := hostReadU32Leb(r)

		if err != nil {
			return err
		}

		if id != 10 {
			if _, err := io.CopyN(io.Discard, r, int64(size)); err != nil {
				return err
			}

			continue
		}

		cnt, n, err := hostReadU32Leb(r)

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
			bodyLen, ln, err := hostReadU32Leb(r)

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

type extraSpec struct {
	path  string
	write bool
}

func copyStdinToFile(head []byte, r io.Reader, path string) error {
	f, err := os.Create(path)

	if err != nil {
		return err
	}

	if len(head) > 0 {
		if _, err = f.Write(head); err != nil {
			f.Close()
			return err
		}
	}

	_, err = io.Copy(f, r)
	cerr := f.Close()

	if err != nil {
		return err
	}

	return cerr
}

func copyToFile(r io.Reader, path string) error {
	f, err := os.Create(path)

	if err != nil {
		return err
	}

	_, err = io.Copy(f, r)
	cerr := f.Close()

	if err != nil {
		return err
	}

	return cerr
}

func runPass(exe, pass string, args []string, stdinPath, stdoutPath string, extra []extraSpec) int {
	inFile, err := os.Open(stdinPath)

	if err != nil {
		fmt.Fprintf(os.Stderr, "aot: %v\n", err)
		return 1
	}

	defer inFile.Close()

	outFile := os.Stdout

	if stdoutPath != "" {
		f, err := os.Create(stdoutPath)

		if err != nil {
			fmt.Fprintf(os.Stderr, "aot: %v\n", err)
			return 1
		}

		defer f.Close()
		outFile = f
	}

	var files []*os.File

	for _, spec := range extra {
		var f *os.File

		if spec.write {
			f, err = os.Create(spec.path)
		} else {
			f, err = os.Open(spec.path)
		}

		if err != nil {
			for _, o := range files {
				o.Close()
			}

			fmt.Fprintf(os.Stderr, "aot: %v\n", err)
			return 1
		}

		files = append(files, f)
	}

	defer func() {
		for _, o := range files {
			o.Close()
		}
	}()

	cmdArgs := make([]string, 0, 1+len(args))
	cmdArgs = append(cmdArgs, pass)
	cmdArgs = append(cmdArgs, args...)
	cmd := exec.Command(exe, cmdArgs...)
	cmd.Stdin = inFile
	cmd.Stdout = outFile
	cmd.Stderr = os.Stderr
	cmd.ExtraFiles = files

	if err := cmd.Run(); err != nil {
		if ee, ok := err.(*exec.ExitError); ok {
			if ws, ok := ee.Sys().(syscall.WaitStatus); ok && ws.Signaled() {
				return 128 + int(ws.Signal())
			}

			return ee.ExitCode()
		}

		fmt.Fprintf(os.Stderr, "aot: %v\n", err)
		return 1
	}

	return 0
}

func runPassPipe(exe, pass string, args []string, jobs <-chan []byte, stdoutPath string, extra []extraSpec) int {
	outFile := os.Stdout

	if stdoutPath != "" {
		f, err := os.Create(stdoutPath)

		if err != nil {
			fmt.Fprintf(os.Stderr, "aot: %v\n", err)
			return 1
		}

		defer f.Close()
		outFile = f
	}

	var files []*os.File

	for _, spec := range extra {
		var f *os.File
		var err error

		if spec.write {
			f, err = os.Create(spec.path)
		} else {
			f, err = os.Open(spec.path)
		}

		if err != nil {
			for _, o := range files {
				o.Close()
			}

			fmt.Fprintf(os.Stderr, "aot: %v\n", err)
			return 1
		}

		files = append(files, f)
	}

	defer func() {
		for _, o := range files {
			o.Close()
		}
	}()

	cmdArgs := make([]string, 0, 1+len(args))
	cmdArgs = append(cmdArgs, pass)
	cmdArgs = append(cmdArgs, args...)
	cmd := exec.Command(exe, cmdArgs...)
	stdin, err := cmd.StdinPipe()

	if err != nil {
		fmt.Fprintf(os.Stderr, "aot: %v\n", err)
		return 1
	}

	cmd.Stdout = outFile
	cmd.Stderr = os.Stderr
	cmd.ExtraFiles = files

	if err := cmd.Start(); err != nil {
		fmt.Fprintf(os.Stderr, "aot: %v\n", err)
		return 1
	}

	for batch := range jobs {
		if _, werr := stdin.Write(batch); werr != nil {
			break
		}
	}

	stdin.Close()

	if err := cmd.Wait(); err != nil {
		if ee, ok := err.(*exec.ExitError); ok {
			if ws, ok := ee.Sys().(syscall.WaitStatus); ok && ws.Signaled() {
				return 128 + int(ws.Signal())
			}

			return ee.ExitCode()
		}

		fmt.Fprintf(os.Stderr, "aot: %v\n", err)
		return 1
	}

	return 0
}
