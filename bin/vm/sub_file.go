package main

import "sync/atomic"

type SubFile struct {
	ObjectIdent

	base  *Description
	at, n int64
	pos   atomic.Int64
	st    Stat
	id    []byte
	sfs   Statfs
}

func newSubFile(base *Description, at, n int64, st Stat, id []byte, sfs Statfs) *SubFile {
	base.hold()

	return &SubFile{ObjectIdent: newObjectIdent(), base: base, at: at, n: n, st: st, id: id, sfs: sfs}
}

func (f *SubFile) closed(d *Description) {
	f.base.release()
}

func (f *SubFile) poll(d *Description, events int16, through []*Epoll) int16 {
	return events & (POLLIN | POLLRDNORM | POLLOUT | POLLWRNORM)
}

func (f *SubFile) subscribe(d *Description, s *Subscription, events int16) {
}

func (f *SubFile) unsubscribe(d *Description, s *Subscription) {
}

func (f *SubFile) pread(p *Process, into *Description, n int, off int64) (int, error) {
	switch {
	case off < 0:
		return 0, EINVAL
	case n <= 0 || off >= f.n:
		return 0, nil
	}

	return p.filePread(f.base, into, int(min(int64(n), f.n-off)), f.at+off)
}

func (f *SubFile) seek(off int64, whence int) (int64, error) {
	base := int64(0)

	switch whence {
	case 0:
	case 1:
		base = f.pos.Load()
	case 2:
		base = f.n
	default:
		return 0, EINVAL
	}

	if base+off < 0 {
		return 0, EINVAL
	}

	f.pos.Store(base + off)

	return base + off, nil
}

func (f *SubFile) call(p *Process, d *Description, r Request, group uint32, waits bool) (bool, error) {
	switch r := r.(type) {
	case *FileIdentity:
		r.id, r.key = f.objectID(), FileKey{f.st.Dev, f.st.Ino}

		return false, nil
	case *FileStat:
		// The id is the file's for as long as it is: who asks reads it.
		*r.st, r.id = f.st, f.id

		return false, nil
	case *FileStatfs:
		*r.st = f.sfs

		return false, nil
	case *FileRead:
		var err error

		if r.explicit {
			r.count, err = f.pread(p, r.into, r.n, r.at)
		} else {
			r.count, err = f.pread(p, r.into, r.n, f.pos.Load())
			f.pos.Add(int64(r.count))
		}

		return false, err
	case *FileSeek:
		var err error

		r.pos, err = f.seek(r.off, r.whence)

		return false, err
	case *FileCopyTo:
		var err error

		r.count, err = p.fileCopyFrom(r.out, d, r.from, r.to, r.n)

		return false, err
	case *FileSync:
		return false, nil
	case *FileWrite, *FileCopyFrom:
		return false, EBADF
	case *FileChmod, *FileChown, *FileUtimes, *FileTruncate:
		return false, EROFS
	}

	return false, errUnserved
}
