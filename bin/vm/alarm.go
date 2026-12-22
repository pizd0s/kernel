package main

import (
	"sync"
	"time"
)

// Alarm rings a process that waits until a time. It is one timer of the
// process's, not one of each wait: a wait that ends in time leaves it set,
// and the next, whose own time is no sooner, sets none. An alarm that
// rings sooner than the wait of then wants is set again by it.
type Alarm struct {
	mu    sync.Mutex
	timer *time.Timer
	set   bool
	at    time.Time
	event Event
}

// passed tells whether end came, else sees to it that p is rung by then.
func (a *Alarm) passed(p *Process, end time.Time) bool {
	a.mu.Lock()

	defer a.mu.Unlock()

	if a.set && !a.at.After(end) {
		return false
	}

	left := time.Until(end)

	if left <= 0 {
		return true
	}

	a.set, a.at = true, end

	if a.timer == nil {
		a.event.kind = eventDeadline
		a.timer = time.AfterFunc(left, func() { a.ring(p) })
	} else {
		a.timer.Reset(left)
	}

	return false
}

func (a *Alarm) ring(p *Process) {
	a.mu.Lock()
	a.set = false
	a.mu.Unlock()
	p.post(&a.event)
}

func (a *Alarm) stop() {
	a.mu.Lock()

	defer a.mu.Unlock()

	if a.timer != nil {
		a.timer.Stop()
	}

	a.set = false
}
