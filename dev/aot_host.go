package main

import (
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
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
	bdPath := filepath.Join(dir, "bd")
	p2Path := filepath.Join(dir, "p2")

	var extra1 []extraSpec

	if hasLibc {
		extra1 = append(extra1, extraSpec{path: libcPath})
	}

	if rc := runPass(exe, "1", args, inPath, p1Path, extra1); rc != 0 {
		return rc
	}

	if rc := runPass(exe, "2", args, inPath, bdPath, []extraSpec{{path: p1Path}, {path: p2Path, write: true}}); rc != 0 {
		return rc
	}

	return runPass(exe, "3", args, bdPath, "", []extraSpec{{path: p1Path}, {path: p2Path}})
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
