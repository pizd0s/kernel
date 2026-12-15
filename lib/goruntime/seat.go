// Seats, where a goroutine of vm's kernel (bin/vm) sleeps until another
// calls it: one word, 0 when nobody sits and nobody called, seatCalled
// when a call came before the sitter, else the sitter's g. A sitter parks
// and a call readies it as a channel's would (the next to run on the
// caller's P), without a channel's lock, sudog or copy. A sitter that
// parks runs its P's next goroutine, the one it readied last, at once
// on its M, without the search of schedule, when nothing schedule does
// first is due.
//
// Pass combines ringing a target seat and parking on the caller's own
// seat: when the target is already parked and nothing schedule does first
// is due, control hands off directly to the target on the same M/P,
// inheriting the current time slice (forcePreemptNS) and waking an idle P
// only when other runnable goroutines are queued on this P or globally.
// When the time slice expires (preempt), target is queued at the tail of
// pp.runq and schedule runs so waiting goroutines are never starved.

package runtime

import (
	"internal/runtime/atomic"
	"unsafe"
)

const seatCalled = 1

// A Seat is where one goroutine at a time sleeps.
type Seat struct {
	v atomic.Uintptr
}

type seatPassReq struct {
	my, to *Seat
}

// Sit parks the calling goroutine until a Ring of s, or returns at once,
// taking the call, when one came before.
func (s *Seat) Sit() {
	if s.v.CompareAndSwap(seatCalled, 0) {
		return
	}

	gp := getg()

	if gp.lockedm != 0 || gp.bubble != nil {
		gopark(seatPark, unsafe.Pointer(s), waitReasonSeat, traceBlockSync, 1)

		return
	}

	mp := acquirem()
	mp.waitlock = unsafe.Pointer(s)
	gp.waitreason = waitReasonSeat
	mp.waitTraceBlockReason = traceBlockSync
	mp.waitTraceSkip = 1
	releasem(mp)
	mcall(seatSit)
}

// Pass rings to and parks the calling goroutine on s. When to has a
// parked goroutine and nothing schedule does first is due, execution
// switches straight to it on the same M/P, inheriting the caller's time
// slice and calling wakep only if other runnable goroutines are queued.
func (s *Seat) Pass(to *Seat) {
	if to == nil || to == s {
		if to != nil {
			to.Ring()
		}

		s.Sit()

		return
	}

	if s.v.CompareAndSwap(seatCalled, 0) {
		to.Ring()

		return
	}

	gp := getg()

	if gp.lockedm != 0 || gp.bubble != nil {
		to.Ring()
		gopark(seatPark, unsafe.Pointer(s), waitReasonSeat, traceBlockSync, 1)

		return
	}

	req := seatPassReq{my: s, to: to}
	mp := acquirem()
	mp.waitlock = noescape(unsafe.Pointer(&req))
	gp.waitreason = waitReasonSeat
	mp.waitTraceBlockReason = traceBlockSync
	mp.waitTraceSkip = 1
	releasem(mp)
	mcall(seatPass)
}

// seatSit is park_m with seatPark that goes on with seatNext.
func seatSit(gp *g) {
	mp := getg().m
	seat := mp.waitlock
	mp.waitlock = nil
	gpPreempt := gp.preempt
	trace := traceAcquire()

	if trace.ok() {
		trace.GoPark(mp.waitTraceBlockReason, mp.waitTraceSkip)
	}

	casgstatus(gp, _Grunning, _Gwaiting)

	if trace.ok() {
		traceRelease(trace)
	}

	dropg()

	if !seatPark(gp, seat) {
		trace := traceAcquire()
		casgstatus(gp, _Gwaiting, _Grunnable)

		if trace.ok() {
			trace.GoUnpark(gp, 2)
			traceRelease(trace)
		}

		execute(gp, true)
	}

	pp := mp.p.ptr()

	if next := seatNext(pp, gpPreempt); next != nil {
		execute(next, true)
	}

	if gpPreempt {
		seatDemoteNext(pp)
	}

	schedule()
}

// seatPass parks gp on req.my and hands execution directly to the sitter
// on req.to when nothing schedule does first is due, waking an idle P
// only if other goroutines are queued on pp or globally.
func seatPass(gp *g) {
	mp := getg().m
	req := (*seatPassReq)(mp.waitlock)
	my, to := req.my, req.to
	mp.waitlock = nil
	gpPreempt := gp.preempt
	trace := traceAcquire()

	if trace.ok() {
		trace.GoPark(mp.waitTraceBlockReason, mp.waitTraceSkip)
	}

	casgstatus(gp, _Grunning, _Gwaiting)

	if trace.ok() {
		traceRelease(trace)
	}

	dropg()

	if !seatPark(gp, unsafe.Pointer(my)) {
		if target := seatClaim(to); target != nil {
			ready(target, 1, false)
		}

		trace := traceAcquire()
		casgstatus(gp, _Gwaiting, _Grunnable)

		if trace.ok() {
			trace.GoUnpark(gp, 2)
			traceRelease(trace)
		}

		execute(gp, true)
	}

	pp := mp.p.ptr()
	target := seatClaim(to)

	if target != nil {
		if target.lockedm == 0 && target.bubble == nil && seatCanDirect(pp, gpPreempt) {
			if !runqempty(pp) || !sched.runq.empty() {
				wakep()
			}

			casgstatus(target, _Gwaiting, _Grunnable)
			execute(target, true)
		}

		ready(target, 1, !gpPreempt && !pp.preempt)

		if gpPreempt {
			seatDemoteNext(pp)
		}

		schedule()
	}

	if next := seatNext(pp, gpPreempt); next != nil {
		execute(next, true)
	}

	if gpPreempt {
		seatDemoteNext(pp)
	}

	schedule()
}

// seatCanDirect reports whether nothing schedule does first is due:
// no preemption (including gp.preempt under asyncpreemptoff=1), no stop
// of the world, safe point, GC workers, tracer, global run queue turn,
// finalizers, cleanups or due timers on pp.
func seatCanDirect(pp *p, gpPreempt bool) bool {
	if gpPreempt || pp.preempt || sched.gcwaiting.Load() || pp.runSafePointFn != 0 || gcBlackenEnabled != 0 ||
		traceEnabled() || traceShuttingDown() || pp.schedtick%61 == 0 && !sched.runq.empty() ||
		fingStatus.Load()&(fingWait|fingWake) == fingWait|fingWake || gcCleanups.needsWake() {
		return false
	}

	if when := pp.timers.wakeTime(); when != 0 && when <= nanotime() {
		return false
	}

	return true
}

// seatDemoteNext moves pp.runnext to the tail of pp.runq when a
// preempted goroutine parks so queued goroutines cannot be starved by
// runnext handoffs under GODEBUG=asyncpreemptoff=1.
func seatDemoteNext(pp *p) {
	if next := pp.runnext; next != 0 && pp.runnext.cas(next, 0) {
		runqput(pp, next.ptr(), false)
	}
}

// seatNext takes pp's next goroutine when schedule would run it at once
// and it is not locked to a thread.
func seatNext(pp *p, gpPreempt bool) *g {
	if !seatCanDirect(pp, gpPreempt) {
		return nil
	}

	next := pp.runnext

	if next == 0 || next.ptr().lockedm != 0 || !pp.runnext.cas(next, 0) {
		return nil
	}

	return next.ptr()
}

// seatPark puts the parking gp on its seat, or takes the call that came
// first and resumes it.
func seatPark(gp *g, seat unsafe.Pointer) bool {
	s := (*Seat)(seat)

	for {
		if s.v.CompareAndSwap(0, uintptr(unsafe.Pointer(gp))) {
			return true
		}

		if s.v.CompareAndSwap(seatCalled, 0) {
			return false
		}
	}
}

// seatClaim takes the parked goroutine off s, or marks seatCalled when
// nobody is sitting yet.
func seatClaim(s *Seat) *g {
	for {
		switch v := s.v.Load(); v {
		case seatCalled:
			return nil
		case 0:
			if s.v.CompareAndSwap(0, seatCalled) {
				return nil
			}
		default:
			if s.v.CompareAndSwap(v, 0) {
				return (*g)(unsafe.Pointer(v))
			}
		}
	}
}

// Ring readies the goroutine sitting on s, or leaves the call for the next
// Sit.
func (s *Seat) Ring() {
	if gp := seatClaim(s); gp != nil {
		goready(gp, 1)
	}
}
