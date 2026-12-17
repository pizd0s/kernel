package main

import (
	"io"
	"sync"
)

// The compiler sees only sequential reads or writes. The command owns
// the host files until it has checked the result and published the object.
// In-memory compilations and diagnostics capture their output here.
type CompilerStream struct {
	ObjectIdent

	ino    uint64
	reader io.Reader
	writer io.Writer
	size   func(first []byte) int

	mu    sync.Mutex
	out   []byte
	count int64
	err   error
}

func newCompilerStream(reader io.Reader, writer io.Writer) *CompilerStream {
	return &CompilerStream{ObjectIdent: newObjectIdent(), ino: pipeInodes.Add(1), reader: reader, writer: writer}
}

func newCapture(size func(first []byte) int) *CompilerStream {
	s := newCompilerStream(nil, nil)
	s.size = size

	return s
}

func (s *CompilerStream) closed(d *Description) {
}

func (s *CompilerStream) bytes() []byte {
	s.mu.Lock()

	defer s.mu.Unlock()

	return s.out
}

func (s *CompilerStream) result() (int64, error) {
	s.mu.Lock()

	defer s.mu.Unlock()

	return s.count, s.err
}

func (s *CompilerStream) stat(p *Process, st *Stat) error {
	mode := uint32(0o200)

	if s.reader != nil {
		mode = 0o400
	}

	*st = Stat{Ino: s.ino, Mode: S_IFIFO | mode, Nlink: 1, Uid: p.cred.euid(), Gid: p.cred.egid(), Blksize: 4096}

	return nil
}

func (s *CompilerStream) poll(d *Description, events int16, through []*Epoll) int16 {
	if s.reader != nil {
		return events & (POLLIN | POLLRDNORM)
	}

	return events & (POLLOUT | POLLWRNORM)
}

func (s *CompilerStream) subscribe(d *Description, sub *Subscription, events int16) {
}

func (s *CompilerStream) unsubscribe(d *Description, sub *Subscription) {
}

func (s *CompilerStream) transfer(b []byte) (int, error) {
	s.mu.Lock()

	defer s.mu.Unlock()

	if s.err != nil {
		return 0, EIO
	}

	var n int

	switch {
	case s.reader != nil:
		n, s.err = s.reader.Read(b)

		if s.err == io.EOF {
			s.err = nil
		}
	case s.writer != nil:
		n, s.err = s.writer.Write(b)

		if n != len(b) && s.err == nil {
			s.err = io.ErrShortWrite
		}
	default:
		if s.out == nil && s.size != nil {
			s.out = make([]byte, 0, max(s.size(b), len(b)))
		}

		s.out = append(s.out, b...)
		n = len(b)
	}

	s.count += int64(n)

	if s.err != nil {
		return 0, EIO
	}

	return n, nil
}

func (s *CompilerStream) call(p *Process, d *Description, r Request, group uint32, waits bool) (bool, error) {
	var err error

	switch r := r.(type) {
	case *FileStat:
		return false, s.stat(p, r.st)
	case *FileRead:
		if r.explicit || r.sock || s.reader == nil {
			return false, errUnserved
		}

		r.count, err = r.into.memory().with(0, r.n, true, s.transfer)
	case *FileWrite:
		if r.explicit || r.sock || s.reader != nil {
			return false, errUnserved
		}

		r.count, err = r.from.memory().with(0, r.n, false, s.transfer)
	default:
		return false, errUnserved
	}

	return false, err
}
