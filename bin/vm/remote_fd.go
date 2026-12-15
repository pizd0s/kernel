package main

import (
	"encoding/binary"
	"sync"
)

type RemoteFD struct {
	end *Description

	mu       sync.Mutex
	watchers Subscribers
	key      FileKey
	ready    int16
}

func (f *RemoteFD) closed(d *Description) {
	f.end.release()
}

func (f *RemoteFD) subscribe(d *Description, s *Subscription, events int16) {
	in, out := ioSides(events)

	f.mu.Lock()

	if in {
		f.watchers.add(&s.in)
	}

	if out {
		f.watchers.add(&s.out)
	}

	f.mu.Unlock()
}

func (f *RemoteFD) unsubscribe(d *Description, s *Subscription) {
	f.mu.Lock()
	f.watchers.remove(&s.in)
	f.watchers.remove(&s.out)
	f.mu.Unlock()
}

func (f *RemoteFD) move(d, to *Description) error {
	if d == nil || !d.grab() {
		return EPIPE
	}

	defer d.release()

	if d.object() != Object(f) {
		return EINVAL
	}

	d.swap(to)
	f.mu.Lock()
	f.watchers.drop()
	f.mu.Unlock()

	return nil
}

func (f *RemoteFD) poll(d *Description, events int16, through []*Epoll) int16 {
	f.mu.Lock()

	ready := f.ready

	f.mu.Unlock()

	return ready & (events | POLLERR | POLLHUP)
}

func (f *RemoteFD) deliver(pk *Packet) {
	if pk.kind == packetEnd {
		f.mu.Lock()
		f.ready = POLLHUP | POLLERR
		f.watchers.tell()
		f.mu.Unlock()

		return
	}

	if len(pk.data) >= remoteHeader && binary.LittleEndian.Uint32(pk.data) == rReady {
		f.mu.Lock()
		f.ready = readiness(binary.LittleEndian.Uint32(pk.data[4:]))
		f.watchers.tell()
		f.mu.Unlock()
	}

	dropFiles(pk.files)
}

// exchange sends a request, a packet of the process's with its bytes and
// its descriptors, to the server, the answer's description after them,
// and waits for the answer. The request's packet is the server's from
// then on, and the answer's, an empty one of no answer, the process's.
func (f *RemoteFD) exchange(p *Process, d *Description, out *Packet, interruptible bool) (back *Packet, cancelled bool, err error) {
	if interruptible && p.interrupts(true) {
		p.packetDone(out)

		return nil, false, EINTR
	}

	a := p.answer(d, f)

	defer a.leaveIfOpen()

	end, _ := f.end.object().(*PairEnd)

	out.files = append(out.files, &a.by)

	var target *Process

	if end == nil || end.deliverHandoff(p, out, IoMode{quiet: true, kernel: true}, &target) != nil {
		if target != nil {
			target.ring()
		}

		p.packetDone(out)

		return nil, false, EIO
	}

	outer, was := p.ask(a)

	p.awaitPass(&a.done, target)
	cancelled = p.cancelled
	p.unask(outer, was)

	if a.done.Load() {
		back = a.pk
		a.pk = nil
		a.reclaimed = true
		p.answerDone(a)
	} else {
		back = a.taken()
	}

	if back == nil {
		back = p.packet()
	}

	return back, cancelled, nil
}

func (f *RemoteFD) call(p *Process, d *Description, r Request, group uint32, waits bool) (bool, error) {
	switch r := r.(type) {
	case *FileIdentity:
		r.id, r.key = f.objectID(), f.key

		return false, nil
	case *FileRead:
		switch {
		case !r.explicit && p.chaosFail("read"):
			return false, EIO
		case r.n < 0 || r.explicit && r.at < 0:
			return false, EINVAL
		case r.n == 0 && !r.sock:
			return false, nil
		}
	case *FileWrite:
		switch {
		case !r.explicit && p.chaosFail("write"):
			return false, EIO
		case r.n < 0 || r.explicit && r.at < 0:
			return false, EINVAL
		case r.n == 0 && !r.sock:
			return false, nil
		}
	case *FileCopyTo:
		var err error

		r.count, err = p.fileCopyFrom(r.out, d, r.from, r.to, r.n)

		return false, err
	case *FileCopyFrom:
		var err error

		r.count, err = copyThrough(p, r.in, d, r.from, r.to, r.n)

		return false, err
	}

	op := r.op()

	if op == 0 {
		return false, errUnserved
	}

	if waits && p.interrupts(true) {
		return false, EINTR
	}

	// The request is a packet of the process's, with room for the most
	// of them, and what it carries is its own: no slice of the request's.
	out := p.packet()
	room := out.data[:0]

	if cap(room) < remoteHeader+64 {
		room = make([]byte, 0, remoteHeader+64)
	}

	arg, data, files := r.ser(p, room[:remoteHeader])

	// A new packet takes room for the request's descriptors and for the
	// answer's description at once.
	if cap(out.files) <= len(files) {
		out.files = make([]*Description, 0, len(files)+1)
	}

	p.head(data, op, arg, group)
	out.data, out.files = data, append(out.files[:0], files...)

	back, cancelled, err := f.exchange(p, d, out, waits)

	if (err == EIO || err == nil && len(back.data) < remoteHeader) && d != nil && d.object() != Object(f) {
		if back != nil {
			dropFiles(back.files)
			p.packetDone(back)
		}

		return d.object().call(p, d, r, group, waits)
	}

	if err != nil {
		return false, err
	}

	// A request keeps none of its answer's packet: what it takes of the
	// bytes it copies, and the descriptors it keeps it takes out of it.
	whole := back.data
	err = replyOf(back, false)

	if err == nil {
		err = r.des(p, back)
	}

	back.data = whole
	p.packetDone(back)

	return cancelled, err
}

func (f *RemoteFD) objectID() uint64 {
	return f.end.object().objectID()
}
