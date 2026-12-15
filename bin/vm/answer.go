package main

import (
	"encoding/binary"
	"sync"
	"sync/atomic"
)

const (
	answerCancel = 1 << iota
	answerLeft
)

type Answer struct {
	ObjectIdent

	asker     *Process
	of        *Description
	on        *RemoteFD
	done      atomic.Bool
	reclaimed bool

	mu sync.Mutex

	// pk is the answer: the packet of its first write, a packet of the
	// server's, with the bytes and the descriptors of every write.
	pk       *Packet
	said     uint32
	uid, gid uint32
	watchers Subscribers

	// by is the description the server answers by, and self the answer
	// as the object of it: they are made with the answer, as one.
	by   Description
	self Object
}

func newAnswer(p *Process, d *Description, f *RemoteFD) *Answer {
	a := &Answer{ObjectIdent: newObjectIdent(), asker: p, of: d, on: f}

	a.self = a
	a.by.obj.Store(&a.self)
	a.by.flags.Store(O_RDWR)

	return a
}

func (a *Answer) closed(d *Description) {
	a.done.Store(true)
	a.asker.ring()
}

func (a *Answer) cancel(p *Process) {
	a.mu.Lock()

	if a.said&answerLeft == 0 {
		a.said |= answerCancel
		a.uid, a.gid = p.cred.euid(), p.cred.egid()
		a.watchers.tell()
	}

	a.mu.Unlock()
}

func (a *Answer) leave() {
	a.mu.Lock()
	a.said = answerLeft

	pk := a.pk

	a.pk = nil
	a.watchers.tell()
	a.mu.Unlock()

	if pk != nil {
		dropFiles(pk.files)
	}
}

func (a *Answer) leaveIfOpen() {
	if !a.reclaimed {
		a.leave()
	}
}

// taken is the answer as it was written, the asker's from then on: nil
// of none.
func (a *Answer) taken() *Packet {
	a.mu.Lock()

	pk := a.pk

	a.pk = nil
	a.mu.Unlock()

	return pk
}

func (a *Answer) heard(b []byte) (int, error) {
	a.mu.Lock()

	switch {
	case a.said&answerCancel != 0:
		var h [remoteHeader]byte

		a.said &^= answerCancel
		binary.LittleEndian.PutUint32(h[:], rCancel)
		binary.LittleEndian.PutUint32(h[8:], a.uid)
		binary.LittleEndian.PutUint32(h[12:], a.gid)
		a.mu.Unlock()

		return copy(b, h[:]), nil
	case a.said&answerLeft != 0:
		a.mu.Unlock()

		return 0, nil
	}

	a.mu.Unlock()

	return 0, EAGAIN
}

// put adds a write, the bytes of pk and files, to the answer: the first
// write's packet is the answer's from then on, kept says, and a later
// one's bytes go after it.
func (a *Answer) put(pk *Packet, files []*Description) (n int, kept bool, err error) {
	a.mu.Lock()

	if a.said&answerLeft != 0 {
		a.mu.Unlock()

		return 0, false, EPIPE
	}

	data, have := pk.data, 0

	if a.pk != nil {
		have = len(a.pk.data)
	}

	if have+len(data) > packetMax {
		a.mu.Unlock()

		return 0, false, EMSGSIZE
	}

	if have == 0 && len(data) >= remoteHeader && binary.LittleEndian.Uint32(data) == rMove {
		if a.on == nil || len(files) != 1 {
			a.mu.Unlock()

			return 0, false, EINVAL
		}

		if err := a.on.move(a.of, files[0]); err != nil {
			a.mu.Unlock()

			return 0, false, err
		}
	}

	if len(files) > 0 {
		holdFiles(files)
	}

	if a.pk == nil {
		if len(files) > 0 {
			pk.files = append(pk.files[:0], files...)
		} else {
			pk.files = pk.files[:0]
		}

		a.pk = pk
		a.mu.Unlock()

		return len(data), true, nil
	}

	a.pk.data = append(a.pk.data, data...)

	if len(files) > 0 {
		a.pk.files = append(a.pk.files, files...)
	}

	a.mu.Unlock()

	return len(data), false, nil
}

func (a *Answer) poll(d *Description, events int16, through []*Epoll) int16 {
	a.mu.Lock()

	said := a.said

	a.mu.Unlock()

	mask := int16(POLLOUT | POLLWRNORM)

	if said != 0 {
		mask |= POLLIN | POLLRDNORM
	}

	if said&answerLeft != 0 {
		mask |= POLLHUP
	}

	return mask & (events | POLLERR | POLLHUP)
}

func (a *Answer) subscribe(d *Description, s *Subscription, events int16) {
	a.mu.Lock()
	a.watchers.add(&s.in)
	a.mu.Unlock()
}

func (a *Answer) unsubscribe(d *Description, s *Subscription) {
	a.mu.Lock()
	a.watchers.remove(&s.in)
	a.mu.Unlock()
}

func (a *Answer) write(p *Process, r *FileWrite) error {
	if len(r.control) > 0 {
		return EINVAL
	}

	if len(r.to) > 0 {
		return EISCONN
	}

	// The write's bytes are in a packet, the write's own or one of the
	// process's: the answer keeps it, or the process does.
	pk := r.pk

	if pk == nil {
		pk = p.packet()

		buf := pk.data[:cap(pk.data)]

		if r.n > len(buf) {
			buf = make([]byte, r.n)
		}

		pk.data = buf[:r.from.memory().take(0, buf[:r.n])]
	}

	r.pk = nil

	n, kept, err := a.put(pk, r.files)

	if !kept {
		p.packetDone(pk)
	}

	r.count = n

	return err
}

func (a *Answer) call(p *Process, d *Description, r Request, group uint32, waits bool) (bool, error) {
	switch r := r.(type) {
	case *FileRead:
		if r.explicit {
			return false, errUnserved
		}

		var err error

		r.count, err = r.into.memory().with(0, r.n, true, a.heard)

		return false, err
	case *FileWrite:
		if r.explicit {
			return false, errUnserved
		}

		return false, a.write(p, r)
	}

	return false, errUnserved
}
