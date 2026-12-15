package main

import (
	"encoding/binary"
	"slices"
	"sync"
	"sync/atomic"
	"time"
)

var (
	_           Waker = (*EpollMember)(nil)
	epollInodes atomic.Uint64
)

const epollMaxEvents = 1 << 20

type Epoll struct {
	ObjectIdent

	mu      sync.Mutex
	members map[EpollKey]*EpollMember
	ready   MsgChannel[*EpollMember]

	subs    Subscribers
	told    bool
	self    []*Epoll
	waiting Waiters[Turn]
	ino     uint64
	made    time.Time
}

type EpollKey struct {
	fd   uint32
	desc *Description
}

type EpollMember struct {
	key      EpollKey
	sub      Subscription
	ep       *Epoll
	events   uint32
	data     uint64
	queued   bool
	disabled bool

	// removed tells a member taken out of its epoll, of the epoll's lock:
	// one still queued or rung is then no member.
	removed bool
}

func (m *EpollMember) again(events uint32) {
	if m.sub.dropped.Load() && m.sub.dropped.Swap(false) {
		m.key.desc.subscribe(&m.sub, int16(events))
	}
}

func newEpoll() *Epoll {
	ep := &Epoll{ObjectIdent: newObjectIdent(), members: map[EpollKey]*EpollMember{}, ino: epollInodes.Add(1), made: time.Now()}

	ep.self = []*Epoll{ep}

	return ep
}

func (ep *Epoll) closed(d *Description) {
	ep.mu.Lock()

	members := ep.members

	for _, m := range members {
		m.removed = true
	}

	ep.members, ep.ready = map[EpollKey]*EpollMember{}, MsgChannel[*EpollMember]{}
	ep.mu.Unlock()

	for _, m := range members {
		m.key.desc.unsubscribe(&m.sub)
		m.key.desc.release()
	}
}

func (ep *Epoll) stat(p *Process, st *Stat) error {
	*st = Stat{Ino: ep.ino, Mode: 0o600, Nlink: 1, Uid: p.cred.euid(), Gid: p.cred.egid(), Blksize: 4096}
	st.Atim = nsecToTimespec(ep.made.UnixNano())
	st.Mtim, st.Ctim = st.Atim, st.Atim

	return nil
}

func (ep *Epoll) poll(d *Description, events int16, through []*Epoll) int16 {
	if slices.Contains(through, ep) {
		return 0
	}

	inner := ep.self

	if len(through) > 0 {
		inner = append(slices.Clip(through), ep)
	}

	type asked struct {
		m      *EpollMember
		events uint32
	}

	ep.mu.Lock()

	ep.told = false

	marked := make([]asked, 0, ep.ready.len())

	for left := ep.ready.len(); left > 0; left-- {
		m, _ := ep.ready.take()

		ep.ready.put(m)

		if !m.disabled && !m.removed {
			marked = append(marked, asked{m, m.events})
		}
	}

	ep.mu.Unlock()

	for _, a := range marked {
		a.m.again(a.events)

		if a.m.key.desc.poll(int16(a.events), inner) != 0 {
			return (POLLIN | POLLRDNORM) & events
		}
	}

	return 0
}

func (ep *Epoll) subscribe(d *Description, s *Subscription, events int16) {
	ep.mu.Lock()
	ep.subs.add(&s.in)
	ep.mu.Unlock()
}

func (ep *Epoll) unsubscribe(d *Description, s *Subscription) {
	ep.mu.Lock()
	ep.subs.remove(&s.in)
	ep.mu.Unlock()
}

func (m *EpollMember) wake(l *Hook) {
	m.ep.ringHandoff(m, nil)
}

func (m *EpollMember) wakeHandoff(l *Hook, handoff **Process) {
	m.ep.ringHandoff(m, handoff)
}

func (ep *Epoll) ring(m *EpollMember) {
	ep.ringHandoff(m, nil)
}

func (ep *Epoll) ringHandoff(m *EpollMember, handoff **Process) {
	var buf [4]*Hook

	hooks := buf[:0]

	ep.mu.Lock()

	if !m.disabled && !m.removed {
		ep.markHandoff(m, handoff)

		if !ep.told {
			ep.told = true
			hooks = ep.subs.hooks(hooks)
		}
	}

	ep.mu.Unlock()

	for _, h := range hooks {
		if handoff != nil {
			h.sub.to.wakeHandoff(h, handoff)
		} else {
			h.sub.to.wake(h)
		}
	}
}

func (ep *Epoll) mark(m *EpollMember) {
	ep.markHandoff(m, nil)
}

func (ep *Epoll) markHandoff(m *EpollMember, handoff **Process) {
	if m.queued || m.disabled {
		return
	}

	m.queued = true
	ep.ready.put(m)
	ep.waiting.wakeHandoff(Turn{}, handoff)
}

func (ep *Epoll) epollCtl(op uint32, key EpollKey, events uint32, data uint64) error {
	switch op {
	case EPOLL_CTL_ADD:
		return ep.add(key, events, data)
	case EPOLL_CTL_MOD:
		ep.mu.Lock()

		m := ep.members[key]

		if m == nil {
			ep.mu.Unlock()

			return ENOENT
		}

		m.events, m.data, m.disabled = events, data, false
		ep.mu.Unlock()
		key.desc.unsubscribe(&m.sub)
		key.desc.subscribe(&m.sub, int16(events))
		ep.ring(m)

		return nil
	case EPOLL_CTL_DEL:
		ep.mu.Lock()

		m := ep.members[key]

		if m == nil {
			ep.mu.Unlock()

			return ENOENT
		}

		delete(ep.members, key)
		m.removed = true
		ep.mu.Unlock()
		key.desc.unsubscribe(&m.sub)
		key.desc.release()

		return nil
	}

	return EINVAL
}

func (ep *Epoll) add(key EpollKey, events uint32, data uint64) error {
	ep.mu.Lock()

	if _, dup := ep.members[key]; dup {
		ep.mu.Unlock()

		return EEXIST
	}

	m := &EpollMember{key: key, ep: ep, events: events, data: data}

	m.sub.init(m, 0)
	ep.members[key] = m
	ep.mu.Unlock()

	key.desc.subscribe(&m.sub, int16(events))
	key.desc.hold()
	ep.ring(m)

	return nil
}

func (ep *Epoll) collectLocked(buf []byte, max int) int {
	n := 0

	for left := ep.ready.len(); left > 0 && n < max; left-- {
		m, _ := ep.ready.take()
		events := m.events

		m.queued = false

		if m.disabled || m.removed {
			continue
		}

		var revents int16

		if !m.sub.dropped.Load() {
			if pe, ok := m.key.desc.object().(*PairEnd); ok {
				revents = pe.pollMask(int16(events))
			} else {
				ep.mu.Unlock()
				revents = m.key.desc.poll(int16(events), ep.self)
				ep.mu.Lock()
			}
		} else {
			ep.mu.Unlock()
			m.again(events)
			revents = m.key.desc.poll(int16(events), ep.self)
			ep.mu.Lock()
		}

		if revents == 0 || m.removed {
			continue
		}

		binary.LittleEndian.PutUint32(buf[sizeofEpollEvent*n:], uint32(uint16(revents)))
		binary.LittleEndian.PutUint64(buf[sizeofEpollEvent*n+8:], m.data)
		n++

		m.disabled = events&EPOLLONESHOT != 0

		if events&EPOLLET == 0 {
			ep.mark(m)
		}
	}

	return n
}

func (ep *Epoll) collect(buf []byte, max int) int {
	ep.mu.Lock()

	n := ep.collectLocked(buf, max)

	ep.mu.Unlock()

	return n
}

func (ep *Epoll) finishWaiter(p *Process, w *Waiter[Turn]) {
	if !w.done.Load() {
		ep.mu.Lock()
		ep.waiting.remove(w)
		ep.mu.Unlock()
	}

	p.turns.put(w)
}

func (ep *Epoll) waitOnce(p *Process, w *Waiter[Turn], handoff *Process, end time.Time) (taken bool, err error) {
	defer ep.finishWaiter(p, w)

	if timedOut, err := p.awaitPassSignalled(&w.done, handoff, end, interrupts); timedOut || err != nil {
		ep.mu.Lock()

		taken := ep.waiting.remove(w)

		ep.mu.Unlock()

		if taken {
			return true, err
		}
	}

	return false, nil
}

func (ep *Epoll) epollWaitAt(p *Process, handoff *Process, at uint32, max int, end time.Time) (int, error) {
	for {
		buf := p.span(at, uint32(max)*sizeofEpollEvent)

		ep.mu.Lock()

		if n := ep.collectLocked(buf, max); n > 0 {
			ep.mu.Unlock()

			if handoff != nil {
				handoff.ring()
			}

			return n, nil
		}

		if ep.ready.len() > 0 {
			ep.mu.Unlock()

			continue
		}

		if !end.IsZero() && !time.Now().Before(end) {
			ep.mu.Unlock()

			if handoff != nil {
				handoff.ring()
			}

			return 0, nil
		}

		w := p.turns.get(p)

		ep.waiting.push(w)
		ep.mu.Unlock()

		h := handoff
		handoff = nil

		if stopped, err := ep.waitOnce(p, w, h, end); stopped {
			return 0, err
		}
	}
}

func (ep *Epoll) epollWait(p *Process, handoff *Process, buf func() []byte, max int, end time.Time) (int, error) {
	for {
		if n := ep.collect(buf(), max); n > 0 {
			if handoff != nil {
				handoff.ring()
			}

			return n, nil
		}

		timedOut, err := ep.marked(p, handoff, end)
		handoff = nil

		if timedOut || err != nil {
			return 0, err
		}
	}
}

func (ep *Epoll) marked(p *Process, handoff *Process, end time.Time) (timedOut bool, err error) {
	if !end.IsZero() && !time.Now().Before(end) {
		if handoff != nil {
			handoff.ring()
		}

		return true, nil
	}

	_, _, timedOut, err = attendPass(p, handoff, &p.turns, &ep.mu, &ep.waiting, func() bool { return ep.ready.len() > 0 }, end, interrupts)

	return timedOut, err
}

func (ep *Epoll) call(p *Process, d *Description, r Request, group uint32, waits bool) (bool, error) {
	switch r := r.(type) {
	case *FileStat:
		return false, ep.stat(p, r.st)
	case *EpollCtl:
		return false, ep.epollCtl(r.ctl, r.key, r.events, r.data)
	case *EpollWait:
		var err error

		handoff := r.handoff
		r.handoff = nil
		r.count, err = ep.epollWait(p, handoff, r.buf, r.max, r.end)

		return false, err
	case *FileRead:
		return false, EINVAL
	case *FileWrite:
		return false, EINVAL
	}

	return false, errUnserved
}
