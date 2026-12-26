package main

import (
	"bytes"
	"crypto/rand"
	"encoding/binary"
	"errors"
	"fmt"
	"math"
	"math/bits"
	"os"
	"path"
	"reflect"
	"runtime"
	"slices"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"syscall"
	"time"
	"unsafe"

	"golang.org/x/sys/unix"
)

var (
	itimerSignals  = [3]int{SIGALRM, SIGVTALRM, SIGPROF}
	pathconfValues = []int32{8, 255, 255, 255, 4096, 4096, 1, 1, 0, 1, -1, -1, -1, 64, 4096, 4096, 4096, 4096, 4096, -1, 1}
)

var hostRlimits = [RLIM_NLIMITS]int{
	RLIMIT_CPU:        unix.RLIMIT_CPU,
	RLIMIT_FSIZE:      unix.RLIMIT_FSIZE,
	RLIMIT_DATA:       unix.RLIMIT_DATA,
	RLIMIT_STACK:      unix.RLIMIT_STACK,
	RLIMIT_CORE:       unix.RLIMIT_CORE,
	RLIMIT_RSS:        unix.RLIMIT_RSS,
	RLIMIT_NPROC:      unix.RLIMIT_NPROC,
	RLIMIT_NOFILE:     unix.RLIMIT_NOFILE,
	RLIMIT_MEMLOCK:    unix.RLIMIT_MEMLOCK,
	RLIMIT_AS:         unix.RLIMIT_AS,
	RLIMIT_LOCKS:      unix.RLIMIT_LOCKS,
	RLIMIT_SIGPENDING: unix.RLIMIT_SIGPENDING,
	RLIMIT_MSGQUEUE:   unix.RLIMIT_MSGQUEUE,
	RLIMIT_NICE:       unix.RLIMIT_NICE,
	RLIMIT_RTPRIO:     unix.RLIMIT_RTPRIO,
	RLIMIT_RTTIME:     unix.RLIMIT_RTTIME,
}

const (
	staticStrtok     = 0
	staticSize       = 4
	niceMin          = -20
	niceMax          = 19
	ngroupsMax       = 65536
	stopSignals      = 1<<(SIGSTOP-1) | 1<<(SIGTSTP-1) | 1<<(SIGTTIN-1) | 1<<(SIGTTOU-1)
	unblockable      = 1<<(SIGKILL-1) | 1<<(SIGSTOP-1)
	redZone          = 128
	shadowFree       = 0x00
	shadowRedzone    = 0xfa
	shadowFreed      = 0xfd
	shadowOK         = 0xff
	sysSyncfs        = 306
	sysCopyFileRange = 326
	pollInSet        = POLLIN | POLLHUP | POLLERR
	pollOutSet       = POLLOUT | POLLERR
	utsSysname       = "pizdos"
	utsRelease       = "1"
	utsVersion       = "#1"
	utsMachine       = "wasm32"
	windowsKept      = 8
	packetsKept      = 8
	packetRoomKept   = 4096
	traceStringMax   = 64
)

const (
	actTerminate = iota
	actIgnore
	actStop
	actContinue
)

const (
	signalNone = iota
	signalTaken
	signalFinal
)

type Process struct {
	packets     []*Packet
	spareAnswer *Answer

	stats  Slots[FileStat]
	ctls   Slots[Ctl]
	reads  Slots[FileRead]
	writes Slots[FileWrite]
	epolls Slots[EpollWait]
	k      *Kernel
	pid    int32
	ppid   int32
	// children are the processes whose parent this one is, of the
	// kernel's lock.
	children []*Process
	pgid     atomic.Int32
	sid      atomic.Int32

	nice      int32
	policy    int32
	pdeathsig int

	comm       *string
	undumpable bool
	noNewPrivs bool
	inst       *Instance
	fastMem    []byte

	image *ExecImage
	files FdTable

	root  *Description
	cwd   *Description
	umask uint32

	errnoAt   uint32
	environAt uint32
	nameAt    uint32

	heap     *Heap
	kept     *Kept // of a program with a GC
	memDebug *MemDebug
	stack    *Stack
	static   uint32
	seed     uint64
	limits   [RLIM_NLIMITS]Rlimit
	cred     Cred

	chaos     *ChaosRulesOf
	modes     uint32
	classes   uint32
	sink      *Description
	failure   Errno
	iconvs    map[uint32]*Iconv
	nextIconv uint32

	aios map[uint32]*AioOp

	posixTimers  map[int32]*PosixTimer
	syncs        map[int32]Object
	nextSync     int32
	keys         *Keys
	thread       Thread
	semOpens     map[string]*SemOpen
	defaultStack uint32
	defaultGuard uint32

	constants map[string]uint32
	siginfo   uint32

	mappings map[uint32]Mapping

	timers [3]Itimer

	jumps   *Jumps
	stackAt uint32
	sig     SignalState

	vfork *VforkFrame

	zombie bool
	status int

	halted bool
	report int

	childEvents atomic.Uint64

	token   atomic.Uintptr
	chasing atomic.Bool

	events   EventQueue
	alarm    Alarm
	own      OwnEvents
	spare    *Subscription
	receives SpareWaiters[Received]
	turns    SpareWaiters[Turn]

	unwound bool
	starved bool

	asking    *Answer
	cancelled bool

	interruption uint64
}

type ExecImage struct {
	code *Code
	argv Strings
	envp Strings

	path string
}

type ProcExit struct {
	status int
}

func proc() *Process {
	p := current().proc

	p.interruption = signalNone

	return p
}

func (p *Process) libcExecmode(modes, classes, sink uint32) uint32 {
	if modes&^(EXEC_ASAN|EXEC_TRACE) != 0 || classes&^(TRACE_SYSTEM|TRACE_LIBRARY|TRACE_PROCESS|TRACE_SIGNALS|TRACE_FAULTS) != 0 {
		return p.result(0, EINVAL)
	}

	var to *Description

	if int32(sink) != -1 {
		t, err := p.description(sink)

		if err != nil {
			return p.result(0, err)
		}

		to = t
	}

	if modes&EXEC_TRACE != 0 && (to == nil || classes == 0) || modes&EXEC_TRACE == 0 && (to != nil || classes != 0) {
		return p.result(0, EINVAL)
	}

	if to != nil {
		to.hold()
	}

	p.setSink(to)
	p.modes, p.classes = modes, classes

	return p.result(0, nil)
}

func (p *Process) setSink(to *Description) {
	if p.sink != nil {
		p.sink.release()
	}

	p.sink = to
}

func (p *Process) tracedCalls() uint32 {
	if p.modes&EXEC_TRACE == 0 {
		return 0
	}

	return p.classes & (TRACE_SYSTEM | TRACE_LIBRARY)
}

func (p *Process) traces(class uint32) bool {
	return p.sink != nil && p.modes&EXEC_TRACE != 0 && p.classes&class != 0
}

func (p *Process) sinkWrite(b []byte) {
	for p.sink != nil {
		_, err := p.fileWrite(p.sink, bytesFile(b), len(b), IoMode{quiet: true, nonblock: p.sink.nonblock()})

		if err == nil || err == EAGAIN {
			return
		}

		if err != EINTR {
			p.setSink(nil)
			p.modes, p.classes = p.modes&^EXEC_TRACE, 0
		}
	}
}

func (p *Process) trace(class uint32, text string) {
	if p.traces(class) {
		p.sinkWrite(fmt.Appendf(nil, "[%d] %s\n", p.pid, text))
	}
}

func (p *Process) traceString(at uint32) string {
	if at == 0 {
		return "0"
	}

	if p.inst == nil {
		return fmt.Sprintf("%#x", at)
	}

	m := p.mem()

	if uint64(at) >= uint64(len(m)) {
		return fmt.Sprintf("%#x", at)
	}

	s := m[at:min(uint64(len(m)), uint64(at)+traceStringMax)]

	if n := bytes.IndexByte(s, 0); n >= 0 {
		return strconv.Quote(string(s[:n]))
	}

	return strconv.Quote(string(s)) + "..."
}

func (p *Process) traceCtl(at uint32) string {
	m := p.mem()

	if p.inst == nil || uint64(at)+sizeofCtl > uint64(len(m)) {
		return fmt.Sprintf("%#x", at)
	}

	in, size, fds, n := p.u32(at), p.u32(at+4), p.u32(at+8), p.u32(at+12)
	data, more := "", ""

	if uint64(in)+uint64(size) <= uint64(len(m)) {
		data = string(m[in : in+min(size, traceStringMax)])
	}

	if size > traceStringMax {
		more = "..."
	}

	list := make([]string, 0, min(n, ctlFdsMax))

	for i := range min(n, ctlFdsMax) {
		if uint64(fds)+4*uint64(i+1) <= uint64(len(m)) {
			list = append(list, strconv.Itoa(int(int32(p.u32(fds+4*i)))))
		}
	}

	return fmt.Sprintf("{%s%s, [%s]}", strconv.Quote(data), more, strings.Join(list, ", "))
}

func (p *Process) traceValue(kind byte, v reflect.Value) string {
	if v.Kind() == reflect.Float32 || v.Kind() == reflect.Float64 {
		return strconv.FormatFloat(v.Float(), 'g', -1, 64)
	}

	u := v.Uint()
	n := int64(u)

	if v.Kind() == reflect.Uint32 {
		n = int64(int32(u))
	}

	switch {
	case kind == 's' && v.Kind() == reflect.Uint32:
		return p.traceString(uint32(u))
	case kind == 'c' && v.Kind() == reflect.Uint32 && u != 0:
		return p.traceCtl(uint32(u))
	case kind == 'o':
		return fmt.Sprintf("%#o", u)
	case kind != 'p' && kind != 's' && n >= -4096 && n < 65536, u == 0:
		return strconv.FormatInt(n, 10)
	}

	return fmt.Sprintf("%#x", u)
}

func (p *Process) traceCall(class uint32, name string, args, out []reflect.Value, failure Errno) {
	if !p.traces(class) {
		return
	}

	var b strings.Builder

	format := callFormats[name]

	fmt.Fprintf(&b, "[%d] %s(", p.pid, name)

	for i, a := range args {
		if i > 0 {
			b.WriteString(", ")
		}

		kind := byte('d')

		if i+1 < len(format) {
			kind = format[i+1]
		}

		b.WriteString(p.traceValue(kind, a))
	}

	b.WriteString(")")

	for _, r := range out {
		kind := byte('d')

		if len(format) > 0 {
			kind = format[0]
		}

		b.WriteString(" = ")

		if failed := r.Kind() == reflect.Uint32 && int32(r.Uint()) == -1 || r.Kind() == reflect.Uint64 && int64(r.Uint()) == -1; failed && failure != 0 {
			fmt.Fprintf(&b, "-1 %s (%s)", errnoNames[failure], failure.error())
		} else {
			b.WriteString(p.traceValue(kind, r))
		}
	}

	b.WriteString("\n")
	p.sinkWrite([]byte(b.String()))
}

func (p *Process) chaosStart(env Strings) {
	if p.chaos == nil {
		p.chaos = chaosRulesIn(env)
	}
}

func (p *Process) chaosFail(point string) bool {
	return p != nil && p.chaos.fail(point)
}

func (p *Process) chaosMoves() bool {
	return p != nil && p.chaos.holds("memory-move")
}

func (p *Process) chaosCompacts() bool {
	return p != nil && p.chaos.holds("memory-compact")
}

// chaosSlides tells that there is no place for a program with a GC to move to.
func (p *Process) chaosSlides() bool {
	return p.chaos.holds("slide")
}

// chaosCollects is how much a program with a GC makes from one collection to the
// next, where that is given: with 0 it is collected at each new.
func (p *Process) chaosCollects() (uint32, bool) {
	return p.chaos.given("collect")
}

func (p *Process) firstCwd() (*Description, string) {
	p.root.hold()

	return p.root, "/"
}

func (p *Process) run(img *ExecImage) int {
	return p.runFrom(img, nil, nil)
}

func (p *Process) runFrom(img *ExecImage, i *Instance, enter func()) int {
	status := 0

	if err := try(func() {
		for img != nil {
			p.image = img
			img, status = p.runImage(img, i, enter)
			i, enter = nil, nil

			if img != nil {
				p.execReset()
			}
		}
	}); err != nil {
		p.trace(TRACE_FAULTS, err.error())
		status = 1 << 8
	}

	p.terminate(status)

	return status
}

func (p *Process) runImage(img *ExecImage, i *Instance, enter func()) (next *ExecImage, status int) {
	if i == nil {
		var err error

		if i, err = newInstance(p.k.pool, p, img.code, runStack, true); err != nil {
			p.starved = true

			throw(err)
		}

		i.attach(p)
		p.heap, p.stack, p.static, p.errnoAt, p.environAt, p.siginfo = nil, nil, 0, 0, 0, 0
		p.kept, p.memDebug, p.nameAt = nil, nil, 0
		// The maps of what a program makes, which its first of each makes.
		p.constants, p.iconvs = nil, nil
		p.syncs, p.nextSync, p.semOpens, p.keys, p.thread = nil, 0, nil, nil, Thread{}
		p.defaultStack, p.defaultGuard = 0, 0

		for _, t := range p.posixTimers {
			p.disarmPosix(t)
		}

		p.posixTimers = nil
		p.aioDrop()
		p.mappings = nil
		p.jumps, p.stackAt = nil, 0
		enter = func() {
			p.chaosStart(img.envp)
			p.asanStart()
			i.start()
			p.stackStart()
			p.asanInit()
			i.startCommand()
		}
	}

	p.setInstance(i)
	p.image, p.unwound = img, false

	funcs, ok := i.functionCode()

	if ok {
		p.token.Store(runtime.SetInterrupt(uintptr(funcs[0]), uintptr(funcs[1]), interruptStub()))
	}

	defer func() {
		runtime.SetInterrupt(0, 0, 0)
		p.token.Store(0)
		p.unwound = true

		e := recover()
		who := i.host.(*Process)

		if t, ok := e.(*Trap); ok {
			msg := t.Error()

			if t.code == trapAsan {
				msg = who.asanReport(t)
				who.stderrReport(msg, t.stack)
			}

			who.traceStack(TRACE_FAULTS, msg, t.stack)
		}

		p.endBorrowers(i, e)

		switch e := e.(type) {
		case nil:
		case *ProcExit:
			status = e.status
		case *ExecImage:
			next = e
		case *Trap:
			status = trapSignal(e.code)
		default:
			panic(e)
		}

		runtime.KeepAlive(i)
		p.flushMemDebug()
		p.unmapAll()
		p.setInstance(nil)
		i.release()
	}()

	p.raiseInterrupt()

	if p.interruptDue() {
		p.chase()
	}

	enter()

	return nil, 0
}

func trapSignal(code uint32) int {
	switch code {
	case trapMemoryOOB, trapTableOOB, trapNullRef, trapUndefinedElem, trapUninitElem, trapAsan:
		return SIGSEGV
	case trapIntOverflow, trapDivByZero, trapConversion:
		return SIGFPE
	case trapException:
		return SIGABRT
	}

	return SIGILL
}

func (p *Process) terminate(status int) {
	p.unwound = true

	if p.traces(TRACE_PROCESS) {
		if sig := status & 0x7f; sig != 0 {
			p.trace(TRACE_PROCESS, "killed "+signalName(sig))
		} else {
			p.trace(TRACE_PROCESS, fmt.Sprintf("exit %d", status>>8&0xff))
		}
	}

	p.aioDrop()
	p.stopTimers()
	p.leaveSession(true)

	for fd := range p.files.size() {
		p.closeFd(fd)
	}

	p.root.release()
	p.cwd.release()
	p.alarm.stop()
	p.setSink(nil)
	p.sig.mu.Lock()
	p.sig.dead = true
	p.sig.mu.Unlock()

	if p.pid == 0 {
		return
	}

	k := p.k

	k.mu.Lock()

	parent := k.procs[p.ppid]
	adopted := false

	var bereaved []*Process
	var joined []int32

	if parent != nil && parent.pgid.Load() != p.pgid.Load() && parent.sid.Load() == p.sid.Load() {
		joined = append(joined, p.pgid.Load())
	}

	for _, q := range p.children {
		q.ppid = k.first.pid
		adopted = adopted || q.zombie

		if q.pdeathsig != 0 && !q.zombie {
			bereaved = append(bereaved, q)
		}

		if !q.zombie && q.pgid.Load() != p.pgid.Load() && q.sid.Load() == p.sid.Load() {
			joined = append(joined, q.pgid.Load())
		}
	}

	if p != k.first {
		k.first.children = append(k.first.children, p.children...)
		p.children = nil
	}

	notify := parent != nil && !parent.discardsChildren()

	if notify {
		p.zombie, p.status = true, status
	} else {
		delete(k.procs, p.pid)

		if parent != nil {
			parent.unchild(p)
		}
	}

	k.mu.Unlock()
	k.orphans(joined)

	if adopted && p != k.first {
		k.first.childChanged(SIGCHLD)
	}

	for _, q := range bereaved {
		q.send(q.pdeathsig)
	}

	if notify {
		parent.childChanged(SIGCHLD)
	}

	if p == k.first {
		k.exit <- hostCode(status)
	}
}

func (p *Process) discardsChildren() bool {
	p.sig.mu.Lock()

	defer p.sig.mu.Unlock()

	act := p.sig.actions[SIGCHLD]

	return act.handler == SIG_IGN || act.flags&SA_NOCLDWAIT != 0
}

func (p *Process) childChanged(sig int) {
	p.childEvents.Add(1)

	if sig != 0 {
		p.send(sig)
	}

	p.post(&p.own.child)
}

func hostCode(status int) int {
	if status&0x7f != 0 {
		return 128 + status&0x7f
	}

	return status >> 8 & 0xff
}

func (p *Process) exitWith(status int) {
	if v := p.vfork; v != nil {
		p.vfork = nil
		p.terminate(status)
		v.resume(p.pid)
	}

	panic(&ProcExit{status})
}

func (p *Process) libc__errno_location() uint32 {
	return p.errnoAt
}

func (p *Process) libc__kernel_environ() uint32 {
	if p.kept != nil {
		return p.environAt
	}

	return p.u32(p.environAt)
}

func (p *Process) libc__kernel_begin(errnoAt, environAt, argcAt, argvAt uint32) {
	p.errnoAt, p.environAt = errnoAt, environAt

	argv := p.stringArray(p.image.argv)
	env := p.stringArray(p.image.envp)

	if argv == 0 || env == 0 {
		p.exitWith(SIGABRT)
	}

	if p.image.argv.count > 0 {
		p.nameAt = p.nameOf(argv)
	}

	p.put32(argcAt, uint32(p.image.argv.count))
	p.put32(argvAt, argv)
	p.put32(environAt, env)
}

// nameOf is where the program's name is in its first argument, after the path.
func (p *Process) nameOf(argv uint32) uint32 {
	return p.u32(argv) + uint32(bytes.LastIndexByte(p.image.argv.first(), '/')+1)
}

func (p *Process) libc__kernel_name() uint32 {
	return p.nameAt
}

// libc__kernel_strerror is the words of an error, for a program with no
// libc.wasm: as many as there is room for, and a 0.
func (p *Process) libc__kernel_strerror(e, to, room uint32) {
	b := p.span(to, room)

	if len(b) == 0 {
		return
	}

	words := Errno(e).error()
	n := copy(b[:len(b)-1], words)

	b[n] = 0

	if n > 0 && 'a' <= b[0] && b[0] <= 'z' {
		b[0] -= 'a' - 'A'
	}
}

func (p *Process) libc__kernel_program(buf, size uint32) uint32 {
	path := p.image.path

	if path == "" {
		return p.pointer(0, ENOENT)
	}

	if uint32(len(path)) >= size {
		return p.pointer(0, ERANGE)
	}

	p.putString(buf, path)

	return p.pointer(buf, nil)
}

// stringArray places a vector of strings in the heap, as the program's
// start takes its arguments and its environment: one block, of the
// pointers, a null after them, and then the strings, each after the one
// before it. 0 when there is no room for it.
func (p *Process) stringArray(list Strings) uint32 {
	size := stringsSize(list)

	if size > math.MaxUint32 {
		return 0
	}

	arr := p.malloc(uint32(size))

	if arr != 0 {
		p.putStrings(arr, list)
	}

	return arr
}

func stringsSize(list Strings) uint64 {
	return 4*(uint64(list.count)+1) + uint64(len(list.bytes))
}

func (p *Process) putStrings(arr uint32, list Strings) {
	head := 4 * (list.count + 1)
	b := p.span(arr, uint32(stringsSize(list)))
	at := head

	copy(b[head:], list.bytes)

	for i := range list.count {
		binary.LittleEndian.PutUint32(b[4*i:], arr+uint32(at))
		at += bytes.IndexByte(b[at:], 0) + 1
	}

	binary.LittleEndian.PutUint32(b[4*list.count:], 0)
}

func (p *Process) newString(s string) uint32 {
	at := p.malloc(uint32(len(s) + 1))

	if at != 0 {
		b := p.span(at, uint32(len(s)+1))

		copy(b, s)
		b[len(s)] = 0
	}

	return at
}

func (p *Process) mem() []byte {
	return p.inst.mem
}

func oob() {
	panic(newTrap(trapMemoryOOB, 1))
}

func (p *Process) memory(at, n uint32, mode int) *Description {
	p.span(at, n)

	return p.inst.window(int64(at), int64(n), mode)
}

func (p *Process) memoryDone(w *Description) {
	p.inst.windowDone(w)
}

func (p *Process) span(at, n uint32) []byte {
	if int(n) <= len(p.fastMem)-int(at) {
		return p.fastMem[at:][:n]
	}

	return spanSlow(p, at, n)
}

func spanSlow(p *Process, at, n uint32) []byte {
	m := p.inst.mem

	if uint64(at)+uint64(n) > uint64(len(m)) {
		oob()
	}

	if p.inst.hasShadow {
		p.asanCheck(at, n)
	}

	return m[at : at+n]
}

func (p *Process) u8(at uint32) byte {
	return p.span(at, 1)[0]
}

func (p *Process) u16(at uint32) uint16 {
	return binary.LittleEndian.Uint16(p.span(at, 2))
}

func (p *Process) u32(at uint32) uint32 {
	return binary.LittleEndian.Uint32(p.span(at, 4))
}

func (p *Process) u64(at uint32) uint64 {
	return binary.LittleEndian.Uint64(p.span(at, 8))
}

func (p *Process) put16(at uint32, v uint16) {
	binary.LittleEndian.PutUint16(p.span(at, 2), v)
}

func (p *Process) put32(at, v uint32) {
	binary.LittleEndian.PutUint32(p.span(at, 4), v)
}

func (p *Process) put64(at uint32, v uint64) {
	binary.LittleEndian.PutUint64(p.span(at, 8), v)
}

func (p *Process) cstr(at uint32) []byte {
	m := p.mem()

	if uint64(at) >= uint64(len(m)) {
		oob()
	}

	n := bytes.IndexByte(m[at:], 0)

	if n < 0 {
		oob()
	}

	if p.inst.memory.shadow != nil {
		p.asanCheck(at, uint32(n)+1)
	}

	return m[at : at+uint32(n)]
}

func (p *Process) str(at uint32) string {
	return string(p.cstr(at))
}

// strings are the strings of a vector of the program's memory, a null
// after the last, as exec is given its arguments and its environment.
func (p *Process) strings(at uint32) Strings {
	out := Strings{}
	size := 0

	for ; ; out.count++ {
		s := p.u32(at + 4*uint32(out.count))

		if s == 0 {
			break
		}

		size += len(p.cstr(s)) + 1
	}

	out.bytes = make([]byte, 0, size)

	for k := range out.count {
		out.bytes = append(append(out.bytes, p.cstr(p.u32(at+4*uint32(k)))...), 0)
	}

	return out
}

func (p *Process) putString(at uint32, s string) {
	b := p.span(at, uint32(len(s)+1))

	copy(b, s)
	b[len(s)] = 0
}

func (p *Process) constant(s string) uint32 {
	if at, ok := p.constants[s]; ok {
		return at
	}

	at := p.newString(s)

	if at == 0 {
		p.exitWith(SIGABRT)
	}

	if p.constants == nil {
		p.constants = map[string]uint32{}
	}

	p.constants[s] = at

	return at
}

func errnoOf(err error) Errno {
	if e, ok := err.(Errno); ok {
		return e
	}

	var e Errno
	errors.As(err, &e)

	return e
}

func (p *Process) setErrno(e Errno) {
	p.failure = e
	p.put32(p.errnoAt, uint32(e))
}

func (p *Process) errno() Errno {
	return Errno(p.u32(p.errnoAt))
}

func (p *Process) result(r int, err error) uint32 {
	if err != nil {
		p.setErrno(errnoOf(err))
		r = -1
	}

	return uint32(r)
}

func (p *Process) result64(r int64, err error) uint64 {
	if err != nil {
		p.setErrno(errnoOf(err))
		r = -1
	}

	return uint64(r)
}

func (p *Process) pointer(at uint32, err error) uint32 {
	if err != nil {
		p.setErrno(errnoOf(err))
		at = 0
	}

	return at
}

func (p *Process) staticAt(off uint32) uint32 {
	if p.static == 0 {
		p.static = p.malloc(staticSize)

		if p.static == 0 {
			p.exitWith(SIGABRT)
		}

		clear(p.span(p.static, staticSize))
	}

	return p.static + off
}

type Rlimit struct {
	cur, max uint64
}

func hostLimits() [RLIM_NLIMITS]Rlimit {
	var out [RLIM_NLIMITS]Rlimit

	for i := range out {
		var l syscall.Rlimit

		if syscall.Getrlimit(hostRlimits[i], &l) == nil {
			out[i] = Rlimit{l.Cur, l.Max}
		} else {
			out[i] = Rlimit{^uint64(0), ^uint64(0)}
		}
	}

	return out
}

func (p *Process) execFrom(path, program string, f *Description, argv, envp Strings) error {
	img, err := p.loadFrom(path, program, f, argv)

	for err == EINTR {
		p.interrupts(false)
		img, err = p.loadFrom(path, program, f, argv)
	}

	if err != nil {
		return err
	}

	img.envp = envp

	if p.traces(TRACE_PROCESS) {
		p.trace(TRACE_PROCESS, "exec "+strconv.Quote(path))
	}

	p.execImage(img)

	return ELOOP
}

func (p *Process) loadFrom(path, program string, f *Description, argv Strings) (*ExecImage, error) {
	var st Stat

	id, err := p.fileUniqid(f, &st)

	if err != nil {
		return nil, err
	}

	if f.status()&O_PATH != 0 || st.Mode&S_IFMT != S_IFREG || !p.permits(&st, 1) {
		return nil, EACCES
	}

	code, err := p.k.code(p, f, path, &st, id)

	if err != nil {
		return nil, err
	}

	return &ExecImage{code: code, argv: argv, path: program}, nil
}

func (p *Process) execReset() {
	for fd, d := range p.files.slots {
		if d.desc != nil && d.cloexec {
			p.closeFd(fd)
		}
	}

	p.sig.mu.Lock()

	for i, a := range p.sig.actions {
		if a.handler != SIG_DFL && a.handler != SIG_IGN {
			p.sig.actions[i] = SigAction{}
		}
	}

	p.sig.altstack.sp, p.sig.altstack.size = 0, 0
	p.sig.mu.Unlock()
	p.comm = nil
}

func (p *Process) libcGetpid() uint32 {
	return uint32(p.pid)
}

func (p *Process) libcGetppid() uint32 {
	p.k.mu.Lock()

	defer p.k.mu.Unlock()

	return uint32(p.ppid)
}

func (p *Process) libcGetpgrp() uint32 {
	p.k.mu.Lock()

	defer p.k.mu.Unlock()

	return uint32(p.pgid.Load())
}

func (p *Process) libcGetuid() uint32 {
	return p.cred.uid()
}

func (p *Process) libcGeteuid() uint32 {
	return p.cred.euid()
}

func (p *Process) libcGetgid() uint32 {
	return p.cred.gid()
}

func (p *Process) libcGetegid() uint32 {
	return p.cred.egid()
}

func (p *Process) libcGetgroups(n, list uint32) uint32 {
	groups := p.cred.groups

	if n == 0 {
		return p.result(len(groups), nil)
	}

	if int(int32(n)) < len(groups) {
		return p.result(0, EINVAL)
	}

	for i, g := range groups {
		p.put32(list+uint32(4*i), g)
	}

	return p.result(len(groups), nil)
}

func (p *Process) libcSysconf(name uint32) uint32 {
	switch name {
	case 85:
		return uint32(pages(false))
	case 86:
		return uint32(pages(true))
	}

	values := map[uint32]int64{
		0: 131072, 1: int64(min64(p.limits[RLIMIT_NPROC].cur, 1<<30)), 2: 100, 3: 65536,
		4: int64(min64(p.limits[RLIMIT_NOFILE].cur, 1<<30)), 5: int64(min64(p.limits[RLIMIT_NOFILE].cur, 1<<30)), 6: -1,
		7: 1, 8: 1, 29: 200809, 30: 4096, 43: 2048, 60: 1024,
		69: -1, 70: -1, 71: 256, 72: 32, 83: int64(runtime.NumCPU()), 84: int64(runtime.NumCPU()), 149: 200809, 173: 40, 180: 64,
	}

	if v, ok := values[name]; ok {
		return uint32(v)
	}

	return p.result(0, EINVAL)
}

func (p *Process) libcGetumask() uint32 {
	return p.umask
}

func (p *Process) libcUmask(mask uint32) uint32 {
	old := p.umask

	p.umask = mask & 0o777

	return old
}

func (p *Process) libc__kernel_exec(fd, path, program, argv, envp uint32) uint32 {
	obj, err := p.description(fd)

	if err != nil {
		return p.result(0, err)
	}

	return p.result(0, p.execFrom(p.str(path), p.str(program), obj, p.strings(argv), p.strings(envp)))
}

func waitClock(clock uint32) bool {
	return clock == CLOCK_REALTIME || clock == CLOCK_MONOTONIC
}

func (p *Process) libcPthread_mutex_clocklock(mutex, clock, at uint32) uint32 {
	if !waitClock(clock) {
		return uint32(EINVAL)
	}

	return codeOf(p.timedLock(mutex, defaultMutex, false, at, clock))
}

func (p *Process) libcPthread_cond_clockwait(cond, mutex, clock, at uint32) uint32 {
	if !waitClock(clock) {
		return uint32(EINVAL)
	}

	return codeOf(p.condTimedwait(cond, mutex, at, &clock))
}

func (p *Process) libcPthread_rwlock_clockrdlock(lock, clock, at uint32) uint32 {
	if !waitClock(clock) {
		return uint32(EINVAL)
	}

	return codeOf(p.timedLock(lock, defaultRWLock, true, at, clock))
}

func (p *Process) libcPthread_rwlock_clockwrlock(lock, clock, at uint32) uint32 {
	if !waitClock(clock) {
		return uint32(EINVAL)
	}

	return codeOf(p.timedLock(lock, defaultRWLock, false, at, clock))
}

func (p *Process) libcSem_clockwait(sem, clock, at uint32) uint32 {
	if !waitClock(clock) {
		return p.result(0, EINVAL)
	}

	err := p.syncCall(sem, nil, &SyncLock{thread: p.pid, try: true})

	if err != EAGAIN {
		return p.result(0, err)
	}

	end, err := p.deadlineOf(at, clock)

	if err != nil {
		return p.result(0, err)
	}

	return p.result(0, p.syncCall(sem, nil, &SyncLock{thread: p.pid, end: end}))
}

func (p *Process) libcPosix_getdents(fd, buf, n, flags uint32) uint32 {
	if flags != 0 {
		return p.result(0, EINVAL)
	}

	o, err := p.description(fd)

	if err != nil {
		return p.result(0, err)
	}

	if fl := o.status(); fl&O_PATH != 0 || fl&O_ACCMODE == O_WRONLY {
		return p.result(0, EBADF)
	}

	w := p.memory(buf, n, O_WRONLY)
	count, err := p.fileReaddir(o, w, int(n))

	p.memoryDone(w)

	if err != nil || count != 0 || n >= direntRoom(NAME_MAX) {
		return p.result(count, err)
	}

	at, err := p.fileSeek(o, 0, SEEK_CUR)

	if err != nil {
		return p.result(0, err)
	}

	if next, err := p.fileReaddir(o, bytesFile(make([]byte, direntRoom(NAME_MAX))), int(direntRoom(NAME_MAX))); err != nil || next == 0 {
		return p.result(0, err)
	}

	if _, err := p.fileSeek(o, at, SEEK_SET); err != nil {
		return p.result(0, err)
	}

	return p.result(0, EINVAL)
}

func direntRoom(length uint32) uint32 {
	return (19 + length + 1 + 7) &^ 7
}

func (p *Process) ended() bool {
	p.sig.mu.Lock()

	defer p.sig.mu.Unlock()

	return p.sig.dead
}

func (p *Process) sigEvent(at uint32) (SigEvent, error) {
	e := SigEvent{value: p.u32(at), signal: int(p.u32(at + 4)), kind: p.u32(at + 8)}

	switch e.kind {
	case SIGEV_NONE:
	case SIGEV_SIGNAL:
		if !validSignal(uint32(e.signal)) {
			return e, EINVAL
		}
	case SIGEV_THREAD:
		return e, EAGAIN
	default:
		return e, EINVAL
	}

	return e, nil
}

func (p *Process) aioSubmit(cb uint32, kind int, list *AioList) error {
	fd, buf, n, off := p.u32(cb), p.u32(cb+12), p.u32(cb+16), int64(p.u64(cb+40))
	event, err := p.sigEvent(cb + 20)

	if err != nil {
		return err
	}

	d, err := p.description(fd)

	if err != nil {
		return err
	}

	fl := d.status()

	if fl&O_PATH != 0 {
		return EBADF
	}

	switch {
	case kind == aioRead && fl&O_ACCMODE == O_WRONLY, kind == aioWrite && fl&O_ACCMODE == O_RDONLY:
		return EBADF
	case (kind == aioRead || kind == aioWrite) && (off < 0 || int32(n) < 0):
		return EINVAL
	case len(p.aios) >= AIO_MAX:
		return EAGAIN
	}

	op := &AioOp{cb: cb, fd: fd, kind: kind, file: d, stream: kind == aioWrite && fl&O_APPEND != 0, offset: off, n: int(n), buf: buf, event: event,
		list: list, stop: make(chan struct{}), over: make(chan struct{})}

	switch kind {
	case aioRead:
		p.span(buf, n)
	case aioWrite:
		op.data = bytes.Clone(p.span(buf, n))
	default:
		for _, b := range p.aios {
			if b.file == d && !b.finished.Load() {
				op.before = append(op.before, b)
			}
		}
	}

	op.done = Event{kind: eventAio, run: func(q *Process) { q.aioTake(op) }}
	op.halt = Event{kind: eventAio, run: (*Process).aioHalt}

	if p.aios == nil {
		p.aios = map[uint32]*AioOp{}
	}

	if list != nil {
		list.left++
	}

	d.hold()
	p.aios[cb] = op
	op.agent = p.k.process(p.pid, p)

	go op.run(p)

	return nil
}

func (p *Process) aioHalt() {
	p.interruption = signalFinal

	if r := p.asking; r != nil && !p.cancelled {
		p.cancelled = true
		r.cancel(p)
	}
}

func (p *Process) aioFailed(cb uint32, err error) {
	op := &AioOp{cb: cb, result: -1, err: errnoOf(err), taken: true}

	op.finished.Store(true)

	if p.aios == nil {
		p.aios = map[uint32]*AioOp{}
	}

	p.aios[cb] = op
}

func (p *Process) aioNotify(e SigEvent) {
	if e.kind == SIGEV_SIGNAL {
		p.sendSelfInfo(e.signal, SigInfo{code: SI_ASYNCIO, pid: p.pid, uid: p.cred.uid(), value: e.value})
	}
}

func (p *Process) aioTake(op *AioOp) {
	if op.taken || !op.finished.Load() || p.aios[op.cb] != op {
		return
	}

	op.taken = true

	if op.kind == aioRead && len(op.data) > 0 {
		copy(p.span(op.buf, uint32(len(op.data))), op.data)
	}

	op.data = nil
	p.aioNotify(op.event)

	if l := op.list; l != nil {
		if l.left--; l.left == 0 {
			p.aioNotify(l.event)
		}
	}
}

func (p *Process) aioDrop() {
	for _, op := range p.aios {
		if !op.finished.Load() {
			op.abandon()
		}
	}

	p.aios = nil
}

func (p *Process) libcAio_read(cb uint32) uint32 {
	return p.result(0, p.aioSubmit(cb, aioRead, nil))
}

func (p *Process) libcAio_write(cb uint32) uint32 {
	return p.result(0, p.aioSubmit(cb, aioWrite, nil))
}

func (p *Process) libcAio_fsync(op, cb uint32) uint32 {
	switch op {
	case O_SYNC:
		return p.result(0, p.aioSubmit(cb, aioSync, nil))
	case O_DSYNC:
		return p.result(0, p.aioSubmit(cb, aioDataSync, nil))
	}

	return p.result(0, EINVAL)
}

func (p *Process) libcAio_error(cb uint32) uint32 {
	op := p.aios[cb]

	if op == nil {
		return p.result(0, EINVAL)
	}

	p.aioTake(op)

	if !op.taken {
		return uint32(EINPROGRESS)
	}

	return uint32(op.err)
}

func (p *Process) libcAio_return(cb uint32) uint32 {
	op := p.aios[cb]

	if op == nil {
		return p.result(0, EINVAL)
	}

	p.aioTake(op)

	if !op.taken {
		return p.result(0, EINVAL)
	}

	delete(p.aios, cb)

	return uint32(op.result)
}

func (p *Process) aioListed(list, n uint32) []*AioOp {
	var ops []*AioOp

	for i := uint32(0); int32(n) > 0 && i < n; i++ {
		if op := p.aios[p.u32(list+4*i)]; op != nil {
			ops = append(ops, op)
		}
	}

	return ops
}

func (p *Process) libcAio_suspend(list, n, timeout uint32) uint32 {
	ops := p.aioListed(list, n)
	end := time.Time{}

	if timeout != 0 {
		d, err := p.timespec(timeout)

		if err != nil {
			return p.result(0, err)
		}

		end = time.Now().Add(d)
	}

	timedOut, err := p.wait(end, func(*Event) (bool, error) {
		for _, op := range ops {
			if p.aioTake(op); op.taken {
				return true, nil
			}
		}

		return p.interrupts(false), EINTR
	})

	switch {
	case err != nil:
		return p.result(0, err)
	case timedOut:
		return p.result(0, EAGAIN)
	}

	return 0
}

func (p *Process) libcLio_listio(mode, list, n, sig uint32) uint32 {
	if mode != LIO_WAIT && mode != LIO_NOWAIT || int32(n) < 0 || n > AIO_LISTIO_MAX {
		return p.result(0, EINVAL)
	}

	l := &AioList{event: SigEvent{kind: SIGEV_NONE}}

	if mode == LIO_NOWAIT && sig != 0 {
		e, err := p.sigEvent(sig)

		if err != nil {
			return p.result(0, err)
		}

		l.event = e
	}

	var ops []*AioOp

	failed := false

	for i := range n {
		cb := p.u32(list + 4*i)

		if cb == 0 {
			continue
		}

		kind := aioRead

		switch p.u32(cb + 4) {
		case LIO_NOP:
			continue
		case LIO_READ:
		case LIO_WRITE:
			kind = aioWrite
		default:
			p.aioFailed(cb, EINVAL)
			failed = true

			continue
		}

		if err := p.aioSubmit(cb, kind, l); err != nil {
			p.aioFailed(cb, err)
			failed = true

			continue
		}

		ops = append(ops, p.aios[cb])
	}

	if mode == LIO_NOWAIT {
		if l.left == 0 {
			p.aioNotify(l.event)
		}

		if failed {
			return p.result(0, EIO)
		}

		return 0
	}

	_, err := p.wait(time.Time{}, func(*Event) (bool, error) {
		all := true

		for _, op := range ops {
			p.aioTake(op)
			all = all && op.taken
		}

		if all {
			return true, nil
		}

		return p.interrupts(false), EINTR
	})

	if err != nil {
		return p.result(0, err)
	}

	for _, op := range ops {
		failed = failed || op.err != 0
	}

	if failed {
		return p.result(0, EIO)
	}

	return 0
}

func (p *Process) libcAio_cancel(fd, cb uint32) uint32 {
	if _, err := p.description(fd); err != nil {
		return p.result(0, err)
	}

	var pending []*AioOp

	for key, op := range p.aios {
		if cb != 0 && key != cb || op.fd != fd {
			continue
		}

		if p.aioTake(op); !op.taken {
			pending = append(pending, op)
		}
	}

	if len(pending) == 0 {
		return AIO_ALLDONE
	}

	for _, op := range pending {
		op.abandon()
	}

	p.wait(time.Time{}, func(*Event) (bool, error) {
		for _, op := range pending {
			if p.aioTake(op); !op.taken {
				return false, nil
			}
		}

		return true, nil
	})

	for _, op := range pending {
		if op.err != ECANCELED {
			return AIO_NOTCANCELED
		}
	}

	return AIO_CANCELED
}

func (p *Process) libcGetrandom(buf, n, flags uint32) uint32 {
	if flags&^(GRND_NONBLOCK|GRND_RANDOM|GRND_INSECURE) != 0 || flags&(GRND_RANDOM|GRND_INSECURE) == GRND_RANDOM|GRND_INSECURE {
		return p.result(0, EINVAL)
	}

	rand.Read(p.span(buf, n))

	return n
}

func (p *Process) libcPosix_madvise(addr, n, advice uint32) uint32 {
	switch {
	case advice > POSIX_MADV_DONTNEED:
		return uint32(EINVAL)
	case uint64(addr)+uint64(n) > p.inst.memory.pages*pageSize:
		return uint32(ENOMEM)
	}

	return 0
}

func (p *Process) libc_exit(code uint32) {
	p.exitWith(int(code&0xff) << 8)
}

func (p *Process) libc_Exit(code uint32) {
	p.exitWith(int(code&0xff) << 8)
}

func (p *Process) groupExists(pgid int32) bool {
	p.k.mu.Lock()

	defer p.k.mu.Unlock()

	for _, q := range p.k.procs {
		if q.pgid.Load() == pgid && q.sid.Load() == p.sid.Load() {
			return true
		}
	}

	return false
}

func (p *Process) libcSetpgid(pid, pgid uint32) uint32 {
	target := p

	if pid != 0 && int32(pid) != p.pid {
		p.k.mu.Lock()

		q, ok := p.k.procs[int32(pid)]

		ok = ok && q.ppid == p.pid
		p.k.mu.Unlock()

		if !ok {
			return p.result(0, ESRCH)
		}

		target = q
	}

	group := int32(pgid)

	if group == 0 {
		group = target.pid
	}

	if group < 0 || group != target.pid && !p.groupExists(group) {
		return p.result(0, EPERM)
	}

	p.k.mu.Lock()
	target.pgid.Store(group)
	p.k.mu.Unlock()

	return p.result(0, nil)
}

func (p *Process) setIds(ids *[3]uint32, r, e, s uint32) error {
	p.k.mu.Lock()

	defer p.k.mu.Unlock()

	if !p.cred.privileged() && !(may(r, ids[0], ids[1], ids[2]) && may(e, ids[0], ids[1], ids[2]) && may(s, ids[0], ids[1], ids[2])) {
		return EPERM
	}

	for i, id := range [3]uint32{r, e, s} {
		if id != keep {
			ids[i] = id
		}
	}

	return nil
}

func (p *Process) setId(ids *[3]uint32, id uint32) error {
	if p.cred.privileged() {
		return p.setIds(ids, id, id, id)
	}

	if id != ids[0] && id != ids[2] {
		return EPERM
	}

	return p.setIds(ids, keep, id, keep)
}

func (p *Process) setReIds(ids *[3]uint32, r, e uint32) error {
	if !p.cred.privileged() && (r != keep && r != ids[0] && r != ids[1] || !may(e, ids[0], ids[1], ids[2])) {
		return EPERM
	}

	saved := keep

	if r != keep || e != keep && e != ids[0] {
		saved = e

		if e == keep {
			saved = ids[1]
		}
	}

	return p.setIds(ids, r, e, saved)
}

func (p *Process) process(pid int32) (*Process, error) {
	if pid == 0 || pid == p.pid {
		return p, nil
	}

	p.k.mu.Lock()

	q, ok := p.k.procs[pid]

	p.k.mu.Unlock()

	if !ok || q.zombie {
		return nil, ESRCH
	}

	return q, nil
}

func (p *Process) prioTargets(which, who uint32) ([]*Process, error) {
	switch which {
	case PRIO_PROCESS:
		q, err := p.process(int32(who))

		if err != nil {
			return nil, err
		}

		return []*Process{q}, nil
	case PRIO_PGRP:
		pgid := int32(who)

		if pgid == 0 {
			pgid = p.pgid.Load()
		}

		return p.k.processes(func(q *Process) bool { return q.pgid.Load() == pgid && !q.zombie }), nil
	case PRIO_USER:
		if who == 0 {
			who = p.cred.uid()
		}

		return p.k.processes(func(q *Process) bool { return !q.zombie && q.cred.uid() == who }), nil
	}

	return nil, EINVAL
}

func (p *Process) libcSetuid(uid uint32) uint32 {
	return p.result(0, p.setId(&p.cred.uids, uid))
}

func (p *Process) libcSeteuid(uid uint32) uint32 {
	return p.result(0, p.setIds(&p.cred.uids, keep, uid, keep))
}

func (p *Process) libcSetreuid(r, e uint32) uint32 {
	return p.result(0, p.setReIds(&p.cred.uids, r, e))
}

func (p *Process) libcSetresuid(r, e, s uint32) uint32 {
	return p.result(0, p.setIds(&p.cred.uids, r, e, s))
}

func (p *Process) libcSetgid(gid uint32) uint32 {
	return p.result(0, p.setId(&p.cred.gids, gid))
}

func (p *Process) libcSetegid(gid uint32) uint32 {
	return p.result(0, p.setIds(&p.cred.gids, keep, gid, keep))
}

func (p *Process) libcSetregid(r, e uint32) uint32 {
	return p.result(0, p.setReIds(&p.cred.gids, r, e))
}

func (p *Process) libcSetresgid(r, e, s uint32) uint32 {
	return p.result(0, p.setIds(&p.cred.gids, r, e, s))
}

func (p *Process) libcGetresuid(r, e, s uint32) uint32 {
	for i, at := range []uint32{r, e, s} {
		p.put32(at, p.cred.uids[i])
	}

	return p.result(0, nil)
}

func (p *Process) libcGetresgid(r, e, s uint32) uint32 {
	for i, at := range []uint32{r, e, s} {
		p.put32(at, p.cred.gids[i])
	}

	return p.result(0, nil)
}

func (p *Process) libcSetsid() uint32 {
	p.k.mu.Lock()

	defer p.k.mu.Unlock()

	for _, q := range p.k.procs {
		if q.pgid.Load() == p.pid {
			return p.result(0, EPERM)
		}
	}

	p.sid.Store(p.pid)
	p.pgid.Store(p.pid)

	return p.result(int(p.pid), nil)
}

func (p *Process) libcGetsid(pid uint32) uint32 {
	q, err := p.process(int32(pid))

	if err != nil {
		return p.result(0, err)
	}

	p.k.mu.Lock()

	defer p.k.mu.Unlock()

	return p.result(int(q.sid.Load()), nil)
}

func (p *Process) libcGetpgid(pid uint32) uint32 {
	q, err := p.process(int32(pid))

	if err != nil {
		return p.result(0, err)
	}

	p.k.mu.Lock()

	defer p.k.mu.Unlock()

	return p.result(int(q.pgid.Load()), nil)
}

func (p *Process) libcGetpriority(which, who uint32) uint32 {
	targets, err := p.prioTargets(which, who)

	if err == nil && len(targets) == 0 {
		err = ESRCH
	}

	if err != nil {
		return p.result(0, err)
	}

	p.k.mu.Lock()

	n := int32(niceMax)

	for _, q := range targets {
		n = min(n, q.nice)
	}

	p.k.mu.Unlock()

	return p.result(int(n), nil)
}

func (p *Process) libcSetpriority(which, who, prio uint32) uint32 {
	targets, err := p.prioTargets(which, who)

	if err == nil && len(targets) == 0 {
		err = ESRCH
	}

	if err != nil {
		return p.result(0, err)
	}

	n := min(max(int32(prio), niceMin), niceMax)

	p.k.mu.Lock()

	defer p.k.mu.Unlock()

	for _, q := range targets {
		if n < q.nice && !p.cred.privileged() {
			return p.result(0, EACCES)
		}
	}

	for _, q := range targets {
		q.nice = n
	}

	return p.result(0, nil)
}

func (p *Process) libcSched_yield() uint32 {
	runtime.Gosched()

	return 0
}

func (p *Process) libcSched_get_priority_max(policy uint32) uint32 {
	switch policy {
	case SCHED_FIFO, SCHED_RR:
		return p.result(99, nil)
	case SCHED_OTHER, SCHED_BATCH, SCHED_IDLE:
		return p.result(0, nil)
	}

	return p.result(0, EINVAL)
}

func (p *Process) libcSched_get_priority_min(policy uint32) uint32 {
	switch policy {
	case SCHED_FIFO, SCHED_RR:
		return p.result(1, nil)
	case SCHED_OTHER, SCHED_BATCH, SCHED_IDLE:
		return p.result(0, nil)
	}

	return p.result(0, EINVAL)
}

func (p *Process) libcSched_getscheduler(pid uint32) uint32 {
	q, err := p.process(int32(pid))

	if err != nil {
		return p.result(0, err)
	}

	p.k.mu.Lock()

	defer p.k.mu.Unlock()

	return p.result(int(q.policy), nil)
}

func (p *Process) libcSched_getparam(pid, param uint32) uint32 {
	if _, err := p.process(int32(pid)); err != nil {
		return p.result(0, err)
	}

	p.put32(param, 0)

	return p.result(0, nil)
}

func (p *Process) libcSched_setparam(pid, param uint32) uint32 {
	if _, err := p.process(int32(pid)); err != nil {
		return p.result(0, err)
	}

	if p.u32(param) != 0 {
		return p.result(0, EINVAL)
	}

	return p.result(0, nil)
}

func (p *Process) libcSched_setscheduler(pid, policy, param uint32) uint32 {
	q, err := p.process(int32(pid))

	if err != nil {
		return p.result(0, err)
	}

	return p.result(0, p.scheduler(q, policy, param))
}

func (p *Process) scheduler(q *Process, policy, param uint32) error {
	switch policy {
	case SCHED_OTHER, SCHED_BATCH, SCHED_IDLE:
		if p.u32(param) != 0 {
			return EINVAL
		}

		p.k.mu.Lock()
		q.policy = int32(policy)
		p.k.mu.Unlock()

		return nil
	case SCHED_FIFO, SCHED_RR:
		return EPERM
	}

	return EINVAL
}

func (p *Process) libcSched_rr_get_interval(pid, ts uint32) uint32 {
	if _, err := p.process(int32(pid)); err != nil {
		return p.result(0, err)
	}

	p.putTimespec(ts, 100*time.Millisecond)

	return p.result(0, nil)
}

func (p *Process) libcSetgroups(n, list uint32) uint32 {
	if n > ngroupsMax {
		return p.result(0, EINVAL)
	}

	groups := make([]uint32, n)

	for i := range groups {
		groups[i] = p.u32(list + uint32(4*i))
	}

	return p.result(0, p.setGroups(groups))
}

func (p *Process) setGroups(groups []uint32) error {
	p.k.mu.Lock()

	defer p.k.mu.Unlock()

	if !p.cred.privileged() {
		return EPERM
	}

	p.cred.groups = groups

	return nil
}

type VforkFrame struct {
	parent *Process
	jump   Jump
	stack  uint32
}

func (v *VforkFrame) resume(pid int32) {
	p := v.parent

	p.inst.attach(p)
	p.raiseInterrupt()
	binary.LittleEndian.PutUint32(p.inst.block[p.stackPointer():], v.stack)
	p.inst.longjmp(&v.jump, uint32(pid))
	p.crash("vfork: the function that called vfork has returned", SIGABRT)
}

func (p *Process) startVfork() uint32 {
	v := &VforkFrame{parent: p}

	if !p.inst.setjmp(&v.jump) {
		p.crash("vfork: called through a pointer", SIGABRT)
	}

	v.stack = binary.LittleEndian.Uint32(p.inst.block[p.stackPointer():])

	c, err := p.k.newProcess(p)

	if err != nil {
		return p.result(0, err)
	}

	c.setInstance(p.inst)
	c.image, c.vfork = p.image, v
	c.heap, c.stack, c.static, c.errnoAt, c.environAt, c.siginfo = p.heap, p.stack, p.static, p.errnoAt, p.environAt, p.siginfo
	c.constants, c.jumps, c.stackAt = p.constants, p.jumps, p.stackAt
	c.iconvs, c.nextIconv = p.iconvs, p.nextIconv
	c.syncs, c.nextSync, c.semOpens, c.keys, c.thread = p.syncs, p.nextSync, p.semOpens, p.keys.clone(), p.thread
	c.defaultStack, c.defaultGuard = p.defaultStack, p.defaultGuard
	c.mappings = p.mappings
	c.nameAt = p.nameAt
	c.token.Store(p.token.Load())
	c.inherit(p)
	p.inst.attach(c)

	if c.traces(TRACE_PROCESS) {
		c.trace(TRACE_PROCESS, fmt.Sprintf("child of %d", p.pid))
	}

	return c.result(0, nil)
}

func (p *Process) fork() (int32, error) {
	if p.chaosFail("fork") {
		return 0, EAGAIN
	}

	j := new(Jump)

	if !p.inst.setjmp(j) {
		p.crash("fork: called through a pointer", SIGABRT)
	}

	frames, ok := p.inst.frames(j, "_start")

	if !ok {
		return 0, ENOSYS
	}

	from := uint64(0)

	if p.stack != nil {
		from = p.stack.live(binary.LittleEndian.Uint32(p.inst.block[p.stackPointer():]))
	}

	to := p.inst.memory.pages * pageSize

	if p.heap != nil && p.kept == nil {
		to = uint64(p.heap.top)
	}

	inst, err := p.inst.clone(p, runStack, from, to)

	if err != nil {
		return 0, err
	}

	c, err := p.k.newProcess(p)

	if err != nil {
		inst.release()

		return 0, err
	}

	inst.attach(c)
	c.image = p.image
	c.heap, c.stack, c.static, c.errnoAt, c.environAt, c.siginfo = p.heap.clone(), p.stack.clone(), p.static, p.errnoAt, p.environAt, p.siginfo
	c.kept = p.kept.clone(c)
	c.stackAt = p.stackAt
	c.nameAt = p.nameAt
	c.constants, c.jumps = map[string]uint32{}, p.jumps.above(j.sp())
	c.iconvs, c.nextIconv = map[uint32]*Iconv{}, p.nextIconv

	for id, cd := range p.iconvs {
		c.iconvs[id] = cd.copy()
	}

	for s, at := range p.constants {
		c.constants[s] = at
	}

	c.syncs, c.nextSync, c.semOpens, c.keys, c.thread = map[int32]Object{}, p.nextSync, map[string]*SemOpen{}, p.keys.clone(), p.thread
	c.defaultStack, c.defaultGuard = p.defaultStack, p.defaultGuard

	for h, o := range p.syncs {
		r := SyncCopy{}

		if p.requestOn(o, &r) == nil && r.copy != nil {
			c.syncs[h] = r.copy
		}
	}

	for name, o := range p.semOpens {
		copied := *o

		c.semOpens[name] = &copied
	}

	c.mappings = map[uint32]Mapping{}

	for at, m := range p.mappings {
		if m.file != nil {
			m.file.hold()
			m.read = bytes.Clone(m.read)
		}

		c.mappings[at] = m
	}

	c.inherit(p)

	parent := p.pid

	go c.runFrom(p.image, inst, func() {
		c.trace(TRACE_PROCESS, fmt.Sprintf("child of %d", parent))
		inst.resume(frames)
	})

	return c.pid, nil
}

func (c *Process) inherit(p *Process) {
	c.files = FdTable{slots: slices.Clone(p.files.slots), used: p.files.used.clone()}

	for _, d := range c.files.slots {
		if d.desc != nil {
			d.desc.hold()
		}
	}

	p.sig.mu.Lock()
	c.sig.actions, c.sig.blocked, c.sig.altstack = p.sig.actions, p.sig.blocked, p.sig.altstack
	p.sig.mu.Unlock()
}

func (p *Process) execImage(img *ExecImage) {
	v := p.vfork

	if v == nil {
		panic(img)
	}

	p.vfork = nil
	p.unwound = true
	p.execReset()
	p.setInstance(nil)
	go p.run(img)
	v.resume(p.pid)
}

func (p *Process) endBorrowers(i *Instance, e any) {
	for q := i.host.(*Process); q != p; {
		v := q.vfork

		q.vfork = nil

		status := SIGKILL

		if t, ok := e.(*Trap); ok {
			status = trapSignal(t.code)
		}

		q.terminate(status)
		q = v.parent
	}

	i.attach(p)
}

func (p *Process) pidSelector(pid int32) func(q *Process) bool {
	switch {
	case pid > 0:
		return func(q *Process) bool { return q.pid == pid }
	case pid == 0:
		pgid := p.pgid.Load()

		return func(q *Process) bool { return q.pgid.Load() == pgid }
	case pid == -1:
		return func(*Process) bool { return true }
	}

	return func(q *Process) bool { return q.pgid.Load() == -pid }
}

func (p *Process) reap(selects func(*Process) bool, options uint32) (int32, int, bool) {
	k := p.k

	k.mu.Lock()

	defer k.mu.Unlock()

	found := false

	for _, q := range p.children {
		if !selects(q) {
			continue
		}

		found = true

		if q.zombie && options&WEXITED != 0 {
			if options&WNOWAIT == 0 {
				delete(k.procs, q.pid)
				p.unchild(q)
			}

			return q.pid, q.status, true
		}

		if r := q.report; r&0xff == stoppedBy && options&WUNTRACED != 0 || r == continued && options&WCONTINUED != 0 {
			if options&WNOWAIT == 0 {
				q.report = 0
			}

			return q.pid, r, true
		}
	}

	return 0, 0, found
}

// unchild takes q off p's children, of the kernel's lock.
func (p *Process) unchild(q *Process) {
	for k, c := range p.children {
		if c == q {
			last := len(p.children) - 1

			p.children[k], p.children[last] = p.children[last], nil
			p.children = p.children[:last]

			return
		}
	}
}

func (p *Process) waitChild(selects func(*Process) bool, options uint32) (int32, int, error) {
	for {
		seen := p.childEvents.Load()
		q, status, found := p.reap(selects, options)

		if q != 0 {
			return q, status, nil
		}

		if !found {
			return 0, 0, ECHILD
		}

		if options&WNOHANG != 0 {
			return 0, 0, nil
		}

		if err := p.waitEvent(func() bool { return p.childEvents.Load() != seen }); err != nil {
			return 0, 0, err
		}
	}
}

func (p *Process) waitpid(pid int32, at, options uint32) (int, error) {
	const (
		clone     = uint32(1 << 31)
		all       = uint32(1 << 30)
		notThread = uint32(1 << 29)
		basic     = WNOHANG | WUNTRACED | WCONTINUED
	)

	if options&^(basic|clone|all|notThread) != 0 {
		return 0, EINVAL
	}

	if options&clone != 0 && options&all == 0 {
		return 0, ECHILD
	}

	q, status, err := p.waitChild(p.pidSelector(pid), options&basic|WEXITED)

	if err == nil && q != 0 && at != 0 {
		p.put32(at, uint32(status))
	}

	return int(q), err
}

func (p *Process) wait4(pid int32, at, options, usage uint32) uint32 {
	q, err := p.waitpid(pid, at, options)

	if err == nil && q != 0 && usage != 0 {
		p.putRusage(usage, nil)
	}

	return p.result(q, err)
}

func (p *Process) waitid(idtype, id, info, options uint32) uint32 {
	var selects func(*Process) bool

	switch {
	case idtype == P_ALL:
		selects = func(*Process) bool { return true }
	case idtype == P_PID && int32(id) > 0:
		selects = p.pidSelector(int32(id))
	case idtype == P_PGID && int32(id) >= 0:
		pgid := int32(id)

		if pgid == 0 {
			pgid = p.pgid.Load()
		}

		selects = func(q *Process) bool { return q.pgid.Load() == pgid }
	default:
		return p.result(0, EINVAL)
	}

	if options&(WEXITED|WUNTRACED|WCONTINUED) == 0 || options&^(WNOHANG|WEXITED|WUNTRACED|WCONTINUED|WNOWAIT) != 0 {
		return p.result(0, EINVAL)
	}

	q, status, err := p.waitChild(selects, options)

	if err != nil {
		return p.result(0, err)
	}

	if info != 0 {
		clear(p.span(info, sizeofSiginfo))

		if q != 0 {
			code, value := CLD_EXITED, status>>8&0xff

			switch {
			case status&0xff == stoppedBy:
				code = CLD_STOPPED
			case status == continued:
				code, value = CLD_CONTINUED, SIGCONT
			case status&0x7f != 0:
				code, value = CLD_KILLED, status&0x7f
			}

			p.put32(info, uint32(SIGCHLD))
			p.put32(info+8, uint32(code))
			p.put32(info+12, uint32(q))

			p.put32(info+16, p.cred.uid())
			p.put32(info+20, uint32(value))
		}
	}

	return p.result(0, nil)
}

func (p *Process) stopped(sig int) {
	p.k.mu.Lock()
	p.halted, p.report = true, sig<<8|stoppedBy
	p.k.mu.Unlock()
	p.tellParent(SA_NOCLDSTOP)

	p.wait(time.Time{}, func(*Event) (bool, error) {
		p.k.mu.Lock()

		halted := p.halted

		p.k.mu.Unlock()
		p.sig.mu.Lock()

		killed := p.sig.pending&sigBit(SIGKILL) != 0

		p.sig.mu.Unlock()

		return !halted || killed, nil
	})
}

func (p *Process) cont() {
	p.k.mu.Lock()

	was := p.halted

	if was {
		p.halted, p.report = false, continued
	}

	p.k.mu.Unlock()

	if was {
		p.post(&p.own.continued)
		p.tellParent(SA_NOCLDSTOP)
	}
}

func (p *Process) tellParent(flag uint32) {
	p.k.mu.Lock()

	parent := p.k.procs[p.ppid]

	p.k.mu.Unlock()

	if parent == nil {
		return
	}

	parent.sig.mu.Lock()

	quiet := parent.sig.actions[SIGCHLD].flags&flag != 0

	parent.sig.mu.Unlock()

	if quiet {
		parent.childChanged(0)
	} else {
		parent.childChanged(SIGCHLD)
	}
}

func (p *Process) waitEvent(ready func() bool) error {
	_, err := p.wait(time.Time{}, func(*Event) (bool, error) {
		if ready() {
			return true, nil
		}

		return p.interrupts(true), EINTR
	})

	return err
}

func (p *Process) libc_Fork() uint32 {
	pid, err := p.fork()

	return p.result(int(pid), err)
}

func (p *Process) libcWait4(pid, status, options, usage uint32) uint32 {
	return p.wait4(int32(pid), status, options, usage)
}

func (p *Process) libcVfork() uint32 {
	return p.startVfork()
}

func (p *Process) libcWaitid(idtype, id, info, options uint32) uint32 {
	return p.waitid(idtype, id, info, options)
}

func defaultAction(sig int) int {
	switch sig {
	case SIGCHLD, SIGURG, SIGWINCH:
		return actIgnore
	case SIGCONT:
		return actContinue
	case SIGSTOP, SIGTSTP, SIGTTIN, SIGTTOU:
		return actStop
	}

	return actTerminate
}

func sigBit(sig int) uint64 {
	return 1 << (sig - 1)
}

func (s *SignalState) sent(sig int) {
	switch {
	case sig == SIGCONT:
		s.drop(stopSignals)
	case sigBit(sig)&stopSignals != 0:
		s.drop(sigBit(SIGCONT))
	}
}

// queued are the infos of a signal's posts not taken yet.
func (s *SignalState) queued(sig int) []SigInfo {
	if s.infos == nil {
		return nil
	}

	return s.infos[sig]
}

func (s *SignalState) post(sig int, info SigInfo) bool {
	switch {
	case sig >= SIGRTMIN && len(s.queued(sig)) >= sigQueueMax:
		return false
	case sig >= SIGRTMIN || s.pending&sigBit(sig) == 0:
		if s.infos == nil {
			s.infos = new([NSIG][]SigInfo)
		}

		s.infos[sig] = append(s.infos[sig], info)
	}

	s.pending |= sigBit(sig)

	return true
}

func (s *SignalState) taken(sig int) SigInfo {
	var info SigInfo

	if q := s.queued(sig); len(q) > 0 {
		info, s.infos[sig] = q[0], q[1:]
	}

	if len(s.queued(sig)) == 0 {
		s.pending &^= sigBit(sig)

		if s.infos != nil {
			s.infos[sig] = nil
		}
	}

	return info
}

func (s *SignalState) drop(mask uint64) {
	for sig := 1; s.infos != nil && sig < NSIG; sig++ {
		if mask&sigBit(sig) != 0 {
			s.infos[sig] = nil
		}
	}

	s.pending &^= mask
}

type SigAction struct {
	handler uint32
	flags   uint32
	mask    uint64
}

type SignalState struct {
	mu      sync.Mutex
	actions [NSIG]SigAction
	blocked uint64
	pending uint64

	// infos are the infos of the signals posted and not taken, by signal,
	// from the first post on.
	infos *[NSIG][]SigInfo

	dead bool

	altstack struct{ sp, size uint32 }
}

func (s *SignalState) deliverable() uint64 {
	s.mu.Lock()

	defer s.mu.Unlock()

	return s.pending &^ s.blocked
}

func (a SigAction) ignored(sig int) bool {
	return a.handler == SIG_IGN || a.handler == SIG_DFL && defaultAction(sig) == actIgnore
}

func (p *Process) send(sig int) {
	p.sendInfo(sig, SigInfo{})
}

func (p *Process) sendInfo(sig int, info SigInfo) bool {
	if sig == SIGCONT {
		p.cont()
	}

	p.sig.mu.Lock()
	p.sig.sent(sig)

	act := p.sig.actions[sig]
	blocked := p.sig.blocked&sigBit(sig) != 0

	if act.ignored(sig) && !blocked {
		p.sig.mu.Unlock()

		return true
	}

	if p == p.k.first && !blocked && act.handler == SIG_DFL && defaultAction(sig) == actTerminate {
		restoreHostTerminal()
		os.Exit(128 + sig)
	}

	if !p.sig.post(sig, info) {
		p.sig.mu.Unlock()

		return false
	}

	token := p.token.Load()

	if p.sig.dead || blocked {
		token = 0
	} else {
		p.setInterrupt(1)
	}

	p.sig.mu.Unlock()
	p.post(&p.own.signal)

	if token != 0 {
		runtime.Interrupt(token)
		p.chase()
	}

	return true
}

func (p *Process) chase() {
	if !p.chasing.CompareAndSwap(false, true) {
		return
	}

	go func() {
		for k := 0; ; k++ {
			wait := time.Millisecond

			if k >= 32 {
				wait = 10 * time.Millisecond
			}

			time.Sleep(wait)

			token := p.token.Load()

			p.k.mu.Lock()

			halted := p.halted

			p.k.mu.Unlock()

			if token != 0 && !halted && p.interruptDue() {
				runtime.Interrupt(token)

				continue
			}

			p.chasing.Store(false)

			if token == 0 || halted || !p.interruptDue() || !p.chasing.CompareAndSwap(false, true) {
				return
			}
		}
	}()
}

func (p *Process) interruptDue() bool {
	return p.events.count.Load() != 0 || p.sig.deliverable() != 0
}

func (p *Process) nudge() {
	p.sig.mu.Lock()

	token := p.token.Load()

	if p.sig.dead {
		token = 0
	} else {
		p.setInterrupt(1)
	}

	p.sig.mu.Unlock()

	if token != 0 {
		runtime.Interrupt(token)
		p.chase()
	}
}

func (p *Process) setInstance(i *Instance) {
	p.sig.mu.Lock()
	p.inst = i

	if i != nil {
		p.fastMem = i.fastMem
	} else {
		p.fastMem = nil
	}

	p.sig.mu.Unlock()
}

func (p *Process) setInterrupt(v uint32) {
	i := p.inst

	if i == nil || p.sig.dead {
		return
	}

	if m := i.memory; m != nil {
		m.enter()

		defer m.leave()
	}

	atomic.StoreUint32((*uint32)(unsafe.Pointer(&i.block[offInterrupt])), v)
}

func (p *Process) raiseInterrupt() {
	if p.sig.deliverable() != 0 {
		p.post(&p.own.signal)
	}

	p.sig.mu.Lock()

	if p.events.count.Load() != 0 {
		p.setInterrupt(1)
	}

	p.sig.mu.Unlock()
}

func (p *Process) interrupt() {
	at, shadow := p.inst.globalAt("__stack_pointer")

	var sp uint32

	if shadow {
		sp = binary.LittleEndian.Uint32(p.inst.block[at:])
		binary.LittleEndian.PutUint32(p.inst.block[at:], sp-redZone)
	}

	for e := p.events.next(); e != nil; e = p.events.next() {
		if e.run != nil {
			e.run(p)
		}
	}

	if shadow {
		binary.LittleEndian.PutUint32(p.inst.block[at:], sp)
	}

	p.sig.mu.Lock()

	if p.sig.pending&^p.sig.blocked == 0 && p.events.count.Load() == 0 {
		p.setInterrupt(0)
	}

	p.sig.mu.Unlock()
}

func (p *Process) sendSelf(sig int) {
	p.sendSelfInfo(sig, SigInfo{pid: int32(p.pid), uid: uint32(p.cred.uid())})
}

func (p *Process) sendSelfInfo(sig int, info SigInfo) bool {
	p.sig.mu.Lock()
	p.sig.sent(sig)

	act := p.sig.actions[sig]
	posted := true

	if !act.ignored(sig) || p.sig.blocked&sigBit(sig) != 0 {
		posted = p.sig.post(sig, info)
	}

	p.sig.mu.Unlock()
	p.signalled()

	return posted
}

func (p *Process) signalled() {
	p.sig.mu.Lock()

	ready := p.sig.pending&^p.sig.blocked != 0

	if ready {
		p.setInterrupt(1)
	}

	p.sig.mu.Unlock()

	if ready {
		p.post(&p.own.signal)
	}
}

func (p *Process) interrupts(restart bool) bool {
	if p.interruption == signalFinal || p.interruption == signalTaken && !restart {
		p.interruption = signalNone

		return true
	}

	return false
}

func (p *Process) takeSignals() {
	if p.unwound || p.inst == nil {
		return
	}

	p.k.mu.Lock()

	halted := p.halted

	p.k.mu.Unlock()

	if halted {
		return
	}

	if r := p.asking; r != nil && !p.cancelled && p.sig.deliverable() != 0 {
		p.cancelled = true
		r.cancel(p)
	}

	before := p.interruption
	taken, restart := p.handleSignals()

	switch {
	case !taken:
		p.interruption = before
	case restart:
		p.interruption = max(before, signalTaken)
	default:
		p.interruption = signalFinal
	}
}

func (p *Process) answer(d *Description, f *RemoteFD) *Answer {
	if a := p.spareAnswer; a != nil {
		p.spareAnswer = nil
		a.of, a.on = d, f
		a.done.Store(false)
		a.reclaimed = false
		a.said = 0
		a.by.offset = 0

		if a.by.flags.Load() != O_RDWR {
			a.by.flags.Store(O_RDWR)
		}

		return a
	}

	return newAnswer(p, d, f)
}

func (p *Process) answerDone(a *Answer) {
	a.of, a.on = nil, nil

	if p.spareAnswer == nil && a.by.holders.Load() == 0 && a.by.locks.Load() == nil && a.watchers.first == nil {
		p.spareAnswer = a
	}
}

func (p *Process) ask(r *Answer) (*Answer, bool) {
	outer, was := p.asking, p.cancelled

	p.asking, p.cancelled = r, false

	return outer, was
}

func (p *Process) unask(outer *Answer, was bool) {
	p.asking, p.cancelled = outer, was
}

func (p *Process) take() (int, SigAction, SigInfo) {
	p.sig.mu.Lock()

	defer p.sig.mu.Unlock()

	ready := p.sig.pending &^ p.sig.blocked

	if ready == 0 {
		return 0, SigAction{}, SigInfo{}
	}

	sig := bits.TrailingZeros64(ready) + 1
	info := p.delivered(p.sig.taken(sig))
	act := p.sig.actions[sig]

	if act.handler != SIG_DFL && act.handler != SIG_IGN && act.flags&SA_RESETHAND != 0 {
		p.sig.actions[sig] = SigAction{}
	}

	return sig, act, info
}

func (p *Process) delivered(info SigInfo) SigInfo {
	if info.code != SI_TIMER {
		return info
	}

	if t := p.posixTimers[info.timer]; t != nil {
		info.overrun, t.last, t.overrun = t.overrun, t.overrun, 0
	}

	return info
}

func (p *Process) deliver() {
	p.handleSignals()
}

func (p *Process) interrupted() bool {
	_, restart := p.handleSignals()

	return restart
}

func (p *Process) handleSignals() (taken, restart bool) {
	restart = true

	for {
		sig, act, info := p.take()

		if sig == 0 {
			return taken, restart
		}

		taken = true

		if p.traces(TRACE_SIGNALS) {
			p.trace(TRACE_SIGNALS, "signal "+signalName(sig))
		}

		switch act.handler {
		case SIG_IGN:
		case SIG_DFL:
			switch defaultAction(sig) {
			case actTerminate:
				p.exitWith(sig)
			case actStop:
				p.stop(sig)
			}
		default:
			if act.flags&SA_RESTART == 0 {
				restart = false
			}

			p.runHandler(sig, act, info)
		}
	}
}

func (p *Process) stop(sig int) {
	if p == p.k.first {
		if p.k.console != nil {
			p.k.console.settle()
		}

		runtime.LockOSThread()

		defer runtime.UnlockOSThread()

		throw(syscall.Tgkill(os.Getpid(), syscall.Gettid(), syscall.SIGSTOP))

		return
	}

	p.stopped(sig)
}

func (p *Process) runHandler(sig int, act SigAction, info SigInfo) {
	if p.chaosMoves() && p.inst.memory != nil {
		p.inst.move()
	}

	p.sig.mu.Lock()

	saved := p.sig.blocked

	p.sig.blocked |= act.mask &^ unblockable

	if act.flags&SA_NODEFER == 0 {
		p.sig.blocked |= sigBit(sig)
	}

	alt := p.sig.altstack

	p.sig.mu.Unlock()

	errno := p.errno()
	sp := binary.LittleEndian.Uint32(p.inst.block[p.stackPointer():])
	moved := act.flags&SA_ONSTACK != 0 && alt.size != 0 && sp-alt.sp > alt.size

	if p.kept != nil {
		p.kept.shut++

		defer func() { p.kept.shut-- }()
	}

	if moved {
		binary.LittleEndian.PutUint32(p.inst.block[p.stackPointer():], (alt.sp+alt.size)&^15)
	}

	if act.flags&SA_SIGINFO != 0 {
		if p.siginfo == 0 {
			p.siginfo = p.malloc(sizeofSiginfo)
		}

		p.putSiginfo(p.siginfo, sig, info)

		f, _ := p.inst.export("__call_signal_action")

		f.Interface().(func(uintptr, uint32, uint32, uint32, uint32))(p.inst.handle(), act.handler, uint32(sig), p.siginfo, 0)
	} else {
		f, _ := p.inst.export("__call_signal_handler")

		f.Interface().(func(uintptr, uint32, uint32))(p.inst.handle(), act.handler, uint32(sig))
	}

	if moved {
		binary.LittleEndian.PutUint32(p.inst.block[p.stackPointer():], sp)
	}

	p.setErrno(errno)
	p.sig.mu.Lock()
	p.sig.blocked = saved
	p.sig.mu.Unlock()
}

func (p *Process) sigprocmask(how, set, old uint32) error {
	mask := p.mask()

	if old != 0 {
		p.put64(old, mask)
	}

	if set != 0 {
		s := p.u64(set)

		switch how {
		case SIG_BLOCK:
			mask |= s
		case SIG_UNBLOCK:
			mask &^= s
		case SIG_SETMASK:
			mask = s
		default:
			return EINVAL
		}

		p.setMask(mask)
	}

	return nil
}

func (p *Process) sigwait(set uint64, timeout time.Duration) (int, SigInfo, error) {
	set &^= unblockable
	var end time.Time

	if timeout >= 0 {
		end = time.Now().Add(timeout)
	}

	old := p.setMask(p.mask() | set)

	defer p.setMask(old)

	sig := 0

	var info SigInfo

	timedOut, err := p.wait(end, func(*Event) (bool, error) {
		p.sig.mu.Lock()

		if ready := p.sig.pending & set; ready != 0 {
			sig = bits.TrailingZeros64(ready) + 1
			info = p.delivered(p.sig.taken(sig))
		}

		p.sig.mu.Unlock()

		if sig != 0 {
			return true, nil
		}

		return p.interrupts(false), EINTR
	})

	if timedOut {
		return 0, info, EAGAIN
	}

	return sig, info, err
}

func (p *Process) putSiginfo(at uint32, sig int, info SigInfo) {
	if at == 0 {
		return
	}

	clear(p.span(at, sizeofSiginfo))
	p.put32(at, uint32(sig))
	p.put32(at+8, uint32(info.code))
	p.put32(at+12, uint32(info.pid))
	p.put32(at+16, info.uid)
	p.put32(at+20, uint32(info.status))
	p.put32(at+32, info.value)
	p.put32(at+36, uint32(info.timer))
	p.put32(at+40, uint32(info.overrun))
}

func (p *Process) setAction(sig int, act SigAction) SigAction {
	p.sig.mu.Lock()

	defer p.sig.mu.Unlock()

	old := p.sig.actions[sig]

	p.sig.actions[sig] = act

	if act.ignored(sig) {
		p.sig.drop(sigBit(sig))
	}

	return old
}

func (p *Process) setMask(mask uint64) uint64 {
	p.sig.mu.Lock()

	old := p.sig.blocked

	p.sig.blocked = mask &^ unblockable

	ready := p.sig.pending&^p.sig.blocked != 0

	if ready {
		p.setInterrupt(1)
	}

	p.sig.mu.Unlock()

	if ready {
		p.post(&p.own.signal)
	}

	return old
}

func (p *Process) mask() uint64 {
	p.sig.mu.Lock()

	defer p.sig.mu.Unlock()

	return p.sig.blocked
}

func validSignal(sig uint32) bool {
	return sig >= 1 && sig < NSIG
}

func (p *Process) kill(pid int32, sig uint32) error {
	return p.killInfo(pid, sig, SigInfo{code: SI_USER})
}

func (p *Process) killInfo(pid int32, sig uint32, info SigInfo) error {
	info.pid, info.uid = int32(p.pid), uint32(p.cred.uid())

	return p.signalAs(pid, sig, info)
}

func (p *Process) signalAs(pid int32, sig uint32, info SigInfo) error {
	if sig != 0 && !validSignal(sig) {
		return EINVAL
	}

	targets := p.k.signalTargets(p, pid)

	if len(targets) == 0 {
		return ESRCH
	}

	if sig != 0 {
		for _, q := range targets {
			posted := q == p && q.sendSelfInfo(int(sig), info) || q != p && q.sendInfo(int(sig), info)

			if !posted {
				return EAGAIN
			}
		}
	}

	return nil
}

func (p *Process) libcSigaction(sig, act, old uint32) uint32 {
	if !validSignal(sig) || act != 0 && (sig == uint32(SIGKILL) || sig == uint32(SIGSTOP)) {
		return p.result(0, EINVAL)
	}

	p.sig.mu.Lock()

	prev := p.sig.actions[sig]

	p.sig.mu.Unlock()

	if act != 0 {
		p.setAction(int(sig), SigAction{handler: p.u32(act), mask: p.u64(act + 8), flags: p.u32(act + 16)})
	}

	if old != 0 {
		clear(p.span(old, 24))
		p.put32(old, prev.handler)
		p.put64(old+8, prev.mask)
		p.put32(old+16, prev.flags)
	}

	return p.result(0, nil)
}

// libc__kernel_sigdefault gives its default action to every signal of set
// and to every one a handler catches, as signal(sig, SIG_DFL) does to one:
// a child of posix_spawn's, before it runs its program, at once.
func (p *Process) libc__kernel_sigdefault(set uint64) {
	reset := uint64(0)

	p.sig.mu.Lock()

	for sig := 1; sig < NSIG; sig++ {
		handler := p.sig.actions[sig].handler

		if sig != SIGKILL && sig != SIGSTOP && (set&sigBit(sig) != 0 || handler != SIG_DFL && handler != SIG_IGN) {
			reset |= sigBit(sig)
		}
	}

	p.sig.mu.Unlock()

	for sig := 1; sig < NSIG; sig++ {
		if reset&sigBit(sig) != 0 {
			p.setAction(sig, SigAction{handler: SIG_DFL, flags: SA_RESTART})
		}
	}
}

func (p *Process) libcSigprocmask(how, set, old uint32) uint32 {
	return p.result(0, p.sigprocmask(how, set, old))
}

func (p *Process) libcPthread_sigmask(how, set, old uint32) uint32 {
	err := p.sigprocmask(how, set, old)

	if err != nil {
		return uint32(errnoOf(err))
	}

	return 0
}

func (p *Process) libcSigpending(set uint32) uint32 {
	p.sig.mu.Lock()

	pending := p.sig.pending

	p.sig.mu.Unlock()
	p.put64(set, pending)

	return p.result(0, nil)
}

func (p *Process) libcSigwait(set, at uint32) uint32 {
	for {
		sig, _, err := p.sigwait(p.u64(set), -1)

		if err == nil {
			p.put32(at, uint32(sig))

			return 0
		}
	}
}

func (p *Process) libcSigwaitinfo(set, info uint32) uint32 {
	sig, si, err := p.sigwait(p.u64(set), -1)

	if err == nil {
		p.putSiginfo(info, sig, si)
	}

	return p.result(sig, err)
}

func (p *Process) libcSigtimedwait(set, info, timeout uint32) uint32 {
	d := time.Duration(-1)

	if timeout != 0 {
		var err error

		if d, err = p.timespec(timeout); err != nil {
			return p.result(0, err)
		}
	}

	sig, si, err := p.sigwait(p.u64(set), d)

	if err == nil {
		p.putSiginfo(info, sig, si)
	}

	return p.result(sig, err)
}

func (p *Process) libcSigaltstack(ss, old uint32) uint32 {
	sp := binary.LittleEndian.Uint32(p.inst.block[p.stackPointer():])

	p.sig.mu.Lock()

	alt := p.sig.altstack

	p.sig.mu.Unlock()

	on := alt.size != 0 && sp-alt.sp <= alt.size

	if old != 0 {
		flags := uint32(0)

		switch {
		case alt.size == 0:
			flags = SS_DISABLE
		case on:
			flags = SS_ONSTACK
		}

		p.put32(old, alt.sp)
		p.put32(old+4, flags)
		p.put32(old+8, alt.size)
	}

	if ss == 0 {
		return p.result(0, nil)
	}

	flags := p.u32(ss + 4)

	switch {
	case on:
		return p.result(0, EPERM)
	case flags&^(SS_ONSTACK|SS_DISABLE|1<<31) != 0:
		return p.result(0, EINVAL)
	case flags&SS_DISABLE != 0:
		alt.sp, alt.size = 0, 0
	case p.u32(ss+8) < MINSIGSTKSZ:
		return p.result(0, ENOMEM)
	default:
		alt.sp, alt.size = p.u32(ss), p.u32(ss+8)
		p.span(alt.sp, alt.size)
	}

	p.sig.mu.Lock()
	p.sig.altstack = alt
	p.sig.mu.Unlock()

	return p.result(0, nil)
}

func (p *Process) libcPause() uint32 {
	for {
		if p.idle(-1, false) != nil {
			break
		}
	}

	return p.result(0, EINTR)
}

func (p *Process) suspendWith(mask uint64) uint32 {
	old := p.setMask(mask)

	for {
		if p.idle(-1, false) != nil {
			break
		}
	}

	p.handleSignals()
	p.setMask(old)

	return p.result(0, EINTR)
}

func (p *Process) libcSigsuspend(set uint32) uint32 {
	return p.suspendWith(p.u64(set))
}

func (p *Process) libcKill(pid, sig uint32) uint32 {
	return p.result(0, p.kill(int32(pid), sig))
}

func (p *Process) libcSigqueueinfo(pid, sig, at uint32) uint32 {
	code := int32(p.u32(at + 8))

	switch {
	case int32(pid) <= 0:
		return p.result(0, EINVAL)
	case !p.cred.privileged() || code >= 0:
		return p.result(0, EPERM)
	}

	return p.result(0, p.signalAs(int32(pid), sig, SigInfo{code: code, pid: int32(p.u32(at + 12)), uid: p.u32(at + 16), value: p.u32(at + 32)}))
}

func (p *Process) libcSigqueue(pid, sig, value uint32) uint32 {
	if int32(pid) <= 0 {
		return p.result(0, EINVAL)
	}

	return p.result(0, p.killInfo(int32(pid), sig, SigInfo{code: SI_QUEUE, value: p.u32(value)}))
}

func (p *Process) abort() {
	abrt := SIGABRT

	p.setMask(p.mask() &^ sigBit(abrt))
	p.sendSelf(abrt)
	p.deliver()
	p.setAction(abrt, SigAction{})
	p.exitWith(abrt)
}

func (p *Process) libcAbort() {
	p.abort()
}

type JmpBuf struct {
	Jump
	stack uint32
	mask  uint64
	saved bool
	buf   uint32
	id    uint32
}

// Jumps are the states setjmp saved, which longjmp may return to, by the
// depth of their frames, the deepest last; a process and the child of its
// vfork share them until the child executes. spare are those dropped, for
// setjmp to fill again; next is the number the last saved got, what the
// jmp_buf holds.
type Jumps struct {
	list  []*JmpBuf
	spare []*JmpBuf
	next  uint32
}

// find is the saved state of number id, or nil.
func (s *Jumps) find(id uint32) *JmpBuf {
	if s != nil {
		for k := len(s.list) - 1; k >= 0; k-- {
			if s.list[k].id == id {
				return s.list[k]
			}
		}
	}

	return nil
}

// cut drops the states past the first keep.
func (s *Jumps) cut(keep int) {
	s.spare = append(s.spare, s.list[keep:]...)
	clear(s.list[keep:])
	s.list = s.list[:keep]
}

// above is a copy of the states of frames at depth sp or above it: a
// child of fork's, of the frames it keeps.
func (s *Jumps) above(sp uint64) *Jumps {
	if s == nil {
		return nil
	}

	c := &Jumps{next: s.next}

	for _, o := range s.list {
		if o.sp() <= sp {
			copied := *o

			c.list = append(c.list, &copied)
		}
	}

	return c
}

func (p *Process) stackPointer() uint32 {
	if p.stackAt == 0 {
		at, ok := p.inst.globalAt("__stack_pointer")

		if !ok {
			p.crash("setjmp: no __stack_pointer", SIGABRT)
		}

		p.stackAt = at
	}

	return p.stackAt
}

func (p *Process) setjmp(buf uint32, saveMask bool) uint32 {
	if p.jumps == nil {
		p.jumps = &Jumps{}
	}

	s := p.jumps

	var j *JmpBuf

	if k := len(s.spare); k > 0 {
		j, s.spare = s.spare[k-1], s.spare[:k-1]
	} else {
		j = new(JmpBuf)
	}

	if !p.inst.setjmp(&j.Jump) {
		p.crash("setjmp: called through a pointer", SIGABRT)
	}

	j.stack = binary.LittleEndian.Uint32(p.inst.block[p.stackPointer():])
	j.mask, j.saved, j.buf = p.mask(), saveMask, buf

	// The states of frames deeper than this one are gone, and an earlier
	// one of this jmp_buf in this frame is this one's; those of the frame
	// are last.
	keep := len(s.list)

	for keep > 0 && s.list[keep-1].sp() > j.sp() {
		keep--
	}

	at := keep

	for k := keep - 1; k >= 0 && s.list[k].sp() == j.sp(); k-- {
		at = k
	}

	kept := at

	for _, o := range s.list[at:keep] {
		if o.buf != buf {
			s.list[kept] = o
			kept++
		} else {
			s.spare = append(s.spare, o)
		}
	}

	s.spare = append(s.spare, s.list[keep:]...)
	clear(s.list[kept:])
	s.list = s.list[:kept]

	s.next++

	for s.next == 0 || s.find(s.next) != nil {
		s.next++
	}

	j.id = s.next
	s.list = append(s.list, j)
	p.put32(buf, j.id)

	return 0
}

func (p *Process) longjmp(buf, val uint32) {
	j := p.jumps.find(p.u32(buf))

	if j == nil {
		p.crash("longjmp: the jmp_buf was not set", SIGABRT)
	}

	if val == 0 {
		val = 1
	}

	s := p.jumps
	keep := len(s.list)

	for keep > 0 && s.list[keep-1].sp() > j.sp() {
		keep--
	}

	s.cut(keep)

	binary.LittleEndian.PutUint32(p.inst.block[p.stackPointer():], j.stack)

	if j.saved {
		p.setMask(j.mask)
		p.deliver()
	}

	p.inst.longjmp(&j.Jump, val)
	p.crash("longjmp: the function that set the jmp_buf has returned", SIGABRT)
}

func (p *Process) libcSetjmp(buf uint32) uint32 {
	return p.setjmp(buf, false)
}

func (p *Process) libcSigsetjmp(buf, saveMask uint32) uint32 {
	return p.setjmp(buf, saveMask != 0)
}

func (p *Process) libcLongjmp(buf, val uint32) {
	p.longjmp(buf, val)
}

func (p *Process) post(e *Event) {
	p.postHandoff(e, nil)
}

func (p *Process) postHandoff(e *Event, handoff **Process) {
	q := &p.events

	q.mu.Lock()

	if !e.queued {
		e.queued, e.prev, e.next = true, q.last, nil

		if q.last != nil {
			q.last.next = e
		} else {
			q.first = e
		}

		q.last = e
		q.count.Add(1)
	}

	q.mu.Unlock()

	if handoff != nil && *handoff == nil {
		*handoff = p
	} else {
		p.ring()
	}
}

func (p *Process) ring() {
	p.events.seat.Ring()
}

func (p *Process) wake(l *Hook) {
	p.post(&l.sub.event)
}

func (p *Process) wakeHandoff(l *Hook, handoff **Process) {
	p.postHandoff(&l.sub.event, handoff)
}

func (p *Process) subscription(id uint64) *Subscription {
	s := p.spare

	if s == nil {
		s = &Subscription{}
	} else {
		p.spare, s.spare = s.spare, nil
	}

	s.init(p, id)

	return s
}

func (p *Process) release(s *Subscription) {
	p.events.drop(&s.event)
	s.spare, p.spare = p.spare, s
}

func (p *Process) watch(mu *sync.Mutex, l *Subscribers, out bool, end time.Time, how Signalled) (timedOut bool, err error) {
	s := p.subscription(0)
	h := &s.in

	if out {
		h = &s.out
	}

	l.add(h)
	mu.Unlock()

	back := false

	defer func() {
		if !back {
			mu.Lock()
			l.remove(h)
			mu.Unlock()
		}
	}()

	timedOut, err = p.wait(end, func(e *Event) (bool, error) {
		if e == &s.event {
			return true, nil
		}

		if how != waitsOn && p.interrupts(how == restarts) {
			return true, EINTR
		}

		return e != nil && e.kind == eventSignal, nil
	})

	mu.Lock()
	l.remove(h)
	p.release(s)

	back = true

	return timedOut, err
}

func (p *Process) wait(end time.Time, done func(e *Event) (bool, error)) (timedOut bool, err error) {
	if over, err := done(nil); over {
		return false, err
	}

	rung := false

	for {
		e := p.events.next()

		switch {
		case e == nil:
			if rung {
				rung = false

				if over, err := done(nil); over {
					return false, err
				}
			}

			if !end.IsZero() && p.alarm.passed(p, end) {
				return true, nil
			}

			p.events.seat.Sit()
			rung = true

			continue
		case e.kind == eventDeadline:
			continue
		case e.run != nil:
			e.run(p)
		}

		if over, err := done(e); over {
			return false, err
		}
	}
}

func (p *Process) await(done *atomic.Bool, end time.Time, how Signalled) (timedOut bool, err error) {
	return p.wait(end, func(*Event) (bool, error) {
		if done.Load() {
			return true, nil
		}

		if how == waitsOn {
			return false, nil
		}

		return p.interrupts(how == restarts), EINTR
	})
}

func (p *Process) awaitPass(done *atomic.Bool, target *Process) {
	_, _ = p.awaitPassSignalled(done, target, time.Time{}, waitsOn)
}

func (p *Process) awaitPassSignalled(done *atomic.Bool, target *Process, end time.Time, how Signalled) (timedOut bool, err error) {
	if done.Load() {
		if target != nil {
			target.ring()
		}

		return false, nil
	}

	if how != waitsOn && p.interrupts(how == restarts) {
		if target != nil {
			target.ring()
		}

		return false, EINTR
	}

	rung := false

	for {
		e := p.events.next()

		switch {
		case e == nil:
			if rung {
				rung = false

				if done.Load() {
					return false, nil
				}

				if how != waitsOn && p.interrupts(how == restarts) {
					return false, EINTR
				}
			}

			if !end.IsZero() && p.alarm.passed(p, end) {
				if target != nil {
					target.ring()
				}

				return true, nil
			}

			if target != nil {
				to := target
				target = nil
				p.events.seat.Pass(&to.events.seat)
			} else {
				p.events.seat.Sit()
			}

			rung = true

			continue
		case e.kind == eventDeadline:
			continue
		case e.run != nil:
			if target != nil {
				target.ring()
				target = nil
			}

			e.run(p)
		}

		if done.Load() {
			if target != nil {
				target.ring()
			}

			return false, nil
		}

		if how != waitsOn && p.interrupts(how == restarts) {
			if target != nil {
				target.ring()
			}

			return false, EINTR
		}
	}
}

func (p *Process) ensure(end uint64) bool {
	m := p.inst.memory
	size := m.pages * pageSize

	if end <= size {
		return true
	}

	need := (end - size + pageSize - 1) / pageSize
	more := max(need, min(m.pages/8, 256))

	if m.grow(uint32(more), p) != math.MaxUint32 {
		return true
	}

	return m.grow(uint32(need), p) != math.MaxUint32
}

func (p *Process) heapInit() *Heap {
	base, ok := p.inst.globalExport("__heap_base")

	if !ok {
		p.crash("no __heap_base", SIGABRT)
	}

	p.heap = newHeap(base)

	if p.shadow() == nil {
		p.heap.fit, p.heap.fitEnd = newFitRegion(), fitSize
	}

	return p.heap
}

func (p *Process) freezeFit(h *Heap) {
	h.fit.frozen = true
	used := pagesFor(uint64(h.fit.usedEnd()) * fitGrain)
	h.fitEnd = used << heapPageShift

	for uint32(len(h.pages)) < used {
		if !p.heapGrow(h) {
			p.crash("malloc: no segment for the first region", SIGABRT)
		}
	}

	for q := int32(0); q < int32(used); q++ {
		h.pages[q].kind = pageRegion
		h.segments[q/segmentPages].mask &^= 1 << (q % segmentPages)
	}

	if used > 0 {
		h.file(0)
	}
}

func (p *Process) fitMalloc(h *Heap, n uint32) (uint32, bool) {
	if n > fitSize {
		return 0, false
	}

	grains := fitGrainsOf(n)
	g, ok := h.fit.alloc(grains)

	if !ok {
		return 0, false
	}

	at := h.base + g*fitGrain

	if !p.heapReach(h, at+grains*fitGrain) {
		h.fit.release(g)

		return 0, true
	}

	return at, true
}

func (p *Process) fitBlock(h *Heap, ptr uint32) (uint32, bool) {
	off := ptr - h.base

	return off / fitGrain, off%fitGrain == 0 && h.fit.sizeOf(off/fitGrain) != 0
}

func (p *Process) heapGrow(h *Heap) bool {
	if uint64(h.base)+uint64(len(h.segments)+1)*segmentSize > math.MaxUint32 {
		return false
	}

	h.segments = append(h.segments, HeapSegment{mask: math.MaxUint32, prev: noPage, next: noPage})

	for range segmentPages {
		h.pages = append(h.pages, HeapPage{kind: pageFree})
	}

	h.file(int32(len(h.segments) - 1))

	return true
}

func (p *Process) heapReach(h *Heap, end uint32) bool {
	if end <= h.top {
		return true
	}

	if !p.ensure(uint64(end)) {
		return false
	}

	h.top = end

	return true
}

func (p *Process) takePages(h *Heap, count uint32) (int32, bool) {
	if count > segmentPages {
		return p.takeSegments(h, count)
	}

	need := uint32(math.MaxUint32)

	if count < segmentPages {
		need = 1<<count - 1
	}

	for {
		for k := count; k <= segmentPages; k++ {
			s := h.runs[k]

			if s == noPage {
				continue
			}

			seg := &h.segments[s]
			runs := seg.mask

			for i := uint32(1); i < count; i++ {
				runs &= runs >> 1
			}

			start := bits.TrailingZeros32(runs)
			first := s*segmentPages + int32(start)

			if !p.heapReach(h, h.address(first+int32(count))) {
				return 0, false
			}

			seg.mask &^= need << start
			h.file(s)

			return first, true
		}

		if !p.heapGrow(h) {
			return 0, false
		}
	}
}

func (p *Process) takeSegments(h *Heap, count uint32) (int32, bool) {
	k := int((count + segmentPages - 1) / segmentPages)
	at, row := -1, 0

	for i := range h.segments {
		if h.segments[i].mask != math.MaxUint32 {
			row = 0

			continue
		}

		if row++; row == k {
			at = i - k + 1

			break
		}
	}

	if at < 0 {
		for range k - row {
			if !p.heapGrow(h) {
				return 0, false
			}
		}

		at = len(h.segments) - k
	}

	first := int32(at * segmentPages)

	if !p.heapReach(h, h.address(first+int32(count))) {
		return 0, false
	}

	left := count

	for s := at; s < at+k; s++ {
		n := min(left, segmentPages)
		seg := &h.segments[s]

		if n == segmentPages {
			seg.mask = 0
		} else {
			seg.mask &^= 1<<n - 1
		}

		h.file(int32(s))

		left -= n
	}

	return first, true
}

func (p *Process) refill(h *Heap, cls int) bool {
	c := &h.classes[cls]

	if page := c.partial; page != noPage {
		h.unlist(cls, page)
		c.current = page

		return true
	}

	page, ok := p.takePages(h, uint32(classPages[cls]))

	if !ok {
		return false
	}

	for q := page + 1; q < page+int32(classPages[cls]); q++ {
		h.pages[q].kind, h.pages[q].run = pageSlab, uint32(page)
	}

	pg := &h.pages[page]
	words := (int(classSlots[cls]) + 63) / 64

	pg.kind, pg.live, pg.bump, pg.freed = uint8(cls), 0, 0, pg.freed[:0]

	if cap(pg.used) >= words {
		pg.used = pg.used[:words]
		clear(pg.used)
	} else {
		pg.used = make([]uint64, words)
	}

	c.current = page

	return true
}

func (p *Process) mallocRun(h *Heap, n uint64) uint32 {
	count := pagesFor(n)
	first, ok := p.takePages(h, count)

	if !ok {
		return 0
	}

	h.markRun(first, count)

	return h.address(first)
}

func (p *Process) malloc(n uint32) uint32 {
	at := p.mallocRaw(n)

	if memDebugOn && p.kept == nil && at != 0 {
		p.memDebugMalloc(at, n)
	}

	return at
}

func (p *Process) mallocRaw(n uint32) uint32 {
	h := p.heap

	if h == nil {
		h = p.heapInit()
	}

	if h.fit != nil && !h.fit.frozen {
		if at, ok := p.fitMalloc(h, n); ok {
			return at
		}

		// What a program with a GC makes is right after.
		if p.kept != nil {
			return 0
		}

		p.freezeFit(h)
	}

	return p.mallocClass(h, n)
}

func (p *Process) mallocClass(h *Heap, n uint32) uint32 {
	if n > smallLimit {
		if n > heapMax {
			return 0
		}

		at := p.mallocRun(h, uint64(n))

		if at != 0 && p.shadow() != nil {
			p.shadowBlock(at, n, pagesFor(uint64(n))<<heapPageShift)
		}

		return at
	}

	cls := classOf(n)
	c := &h.classes[cls]

	for {
		if page := c.current; page != noPage {
			pg := &h.pages[page]
			slot := uint16(math.MaxUint16)

			if k := len(pg.freed); k > 0 {
				slot, pg.freed = pg.freed[k-1], pg.freed[:k-1]
			} else if pg.bump < classSlots[cls] {
				slot = pg.bump
				pg.bump++
			}

			if slot != math.MaxUint16 {
				pg.used[slot/64] |= 1 << (slot % 64)
				pg.live++

				at := h.address(page) + uint32(slot)*classSizes[cls]

				if p.shadow() != nil {
					p.shadowBlock(at, n, classSizes[cls])
				}

				return at
			}
		}

		if !p.refill(h, cls) {
			return 0
		}
	}
}

func (p *Process) usedBlock(ptr uint32) (page int32, slot, size uint32, ok bool) {
	h := p.heap

	if h == nil {
		return 0, 0, 0, false
	}

	if h.fitted(ptr) {
		g, ok := p.fitBlock(h, ptr)

		if !ok {
			return 0, 0, 0, false
		}

		return int32((ptr - h.base) >> heapPageShift), g, h.fit.sizeOf(g) * fitGrain, true
	}

	if page = h.pageOf(ptr); page == noPage {
		return 0, 0, 0, false
	}

	pg := &h.pages[page]

	if pg.kind == pageRun {
		if ptr != h.address(page) {
			return 0, 0, 0, false
		}

		return page, 0, pg.run << heapPageShift, true
	}

	if slot, ok = h.slotOf(page, ptr); !ok {
		return 0, 0, 0, false
	}

	return page, slot, classSizes[pg.kind], true
}

func (p *Process) block(ptr uint32, what string) (int32, uint32, uint32) {
	page, slot, size, ok := p.usedBlock(ptr)

	if !ok {
		p.invalidPointer(what, ptr)
	}

	return page, slot, size
}

func (p *Process) invalidPointer(what string, ptr uint32) {
	p.crash(fmt.Sprintf("%s(): invalid pointer %#x", what, ptr), SIGABRT)
}

func (p *Process) free(ptr uint32) {
	p.freeRaw(ptr)

	if memDebugOn && p.kept == nil && ptr != 0 && p.memDebug != nil {
		p.memDebug.freeMalloc(ptr)
	}
}

func (p *Process) freeRaw(ptr uint32) {
	if ptr == 0 {
		return
	}

	h := p.heap
	page := int32(noPage)

	if h != nil && h.fitted(ptr) {
		g, ok := p.fitBlock(h, ptr)

		if !ok {
			p.invalidPointer("free", ptr)

			return
		}

		h.fit.release(g)

		return
	}

	if h != nil {
		page = h.pageOf(ptr)
	}

	if page == noPage {
		p.invalidPointer("free", ptr)

		return
	}

	pg := &h.pages[page]

	if pg.kind == pageRun {
		if ptr != h.address(page) {
			p.invalidPointer("free", ptr)

			return
		}

		if p.shadow() != nil {
			p.shadowFree(ptr, pg.run<<heapPageShift)
		}

		h.releasePages(page, pg.run)

		return
	}

	slot, ok := h.slotOf(page, ptr)

	if !ok {
		p.invalidPointer("free", ptr)

		return
	}

	cls := int(pg.kind)

	if p.shadow() != nil {
		p.shadowFree(ptr, classSizes[cls])
	}

	pg.used[slot/64] &^= 1 << (slot % 64)
	pg.live--
	pg.freed = append(pg.freed, uint16(slot))

	if page == h.classes[cls].current {
		return
	}

	if pg.live == 0 {
		if pg.listed {
			h.unlist(cls, page)
		}

		h.releasePages(page, uint32(classPages[cls]))
	} else if !pg.listed {
		h.list(cls, page)
	}
}

func (p *Process) resizeRun(page int32, n uint64) bool {
	h := p.heap
	run := h.pages[page].run
	count := pagesFor(n)

	if count <= run {
		p.shadowFree(h.address(page+int32(count)), (run-count)<<heapPageShift)
		h.releasePages(page+int32(count), run-count)
		h.pages[page].run = count

		return true
	}

	end := page + int32(count)

	for q := page + int32(run); q < end; q++ {
		if int(q) >= len(h.pages) {
			break
		}

		if h.pages[q].kind != pageFree {
			return false
		}
	}

	for int(end) > len(h.pages) {
		if !p.heapGrow(h) {
			return false
		}
	}

	if !p.heapReach(h, h.address(end)) {
		return false
	}

	for q := page + int32(run); q < end; q++ {
		h.segments[q/segmentPages].mask &^= 1 << (q % segmentPages)
	}

	for s := (page + int32(run)) / segmentPages; s <= (end-1)/segmentPages; s++ {
		h.file(s)
	}

	h.markRun(page, count)

	return true
}

func (p *Process) realloc(ptr, n uint32) uint32 {
	if ptr == 0 {
		return p.malloc(n)
	}

	if n == 0 {
		p.free(ptr)

		return 0
	}

	page, slot, size := p.block(ptr, "realloc")
	h := p.heap

	if h.fitted(ptr) {
		if n <= fitSize {
			grains := fitGrainsOf(n)

			if h.fit.resize(slot, grains) {
				if p.heapReach(h, ptr+grains*fitGrain) {
					if memDebugOn && p.kept == nil && p.memDebug != nil {
						p.memDebug.resizeMalloc(ptr, n, p.inst.memory.pages)
					}

					return ptr
				}

				h.fit.resize(slot, size/fitGrain)

				return 0
			}
		}

		moved := p.malloc(n)

		if moved != 0 {
			keep := min(size, n)

			copy(p.span(moved, keep), p.span(ptr, keep))
			p.free(ptr)
		}

		return moved
	}

	run := h.pages[page].kind == pageRun
	asked := p.blockAsked(ptr, size)

	if n <= size && !run {
		p.shadowBlock(ptr, n, size)

		if memDebugOn && p.kept == nil && p.memDebug != nil {
			p.memDebug.resizeMalloc(ptr, n, p.inst.memory.pages)
		}

		return ptr
	}

	if run && n > smallLimit && n <= heapMax && p.resizeRun(page, uint64(n)) {
		p.shadowBlock(ptr, n, pagesFor(uint64(n))<<heapPageShift)

		if memDebugOn && p.kept == nil && p.memDebug != nil {
			p.memDebug.resizeMalloc(ptr, n, p.inst.memory.pages)
		}

		return ptr
	}

	moved := p.malloc(n)

	if moved != 0 {
		keep := min(asked, n)

		copy(p.span(moved, keep), p.span(ptr, keep))
		p.free(ptr)
	}

	return moved
}

func (p *Process) crash(msg string, status int) {
	stack := callers(1)

	p.stderrReport(msg, stack)
	p.traceStack(TRACE_FAULTS, msg, stack)
	p.exitWith(status)
}

func (p *Process) stderrReport(msg string, stack []uintptr) {
	name := "?"

	if p.image != nil && p.image.argv.count > 0 {
		name = string(p.image.argv.first())
	}

	var b strings.Builder
	fmt.Fprintf(&b, "%s[%d]: %s\n", name, p.pid, msg)

	for _, line := range traceLines(stack) {
		fmt.Fprintf(&b, "%s[%d]:     %s\n", name, p.pid, line)
	}

	if d, err := p.description(2); err == nil {
		p.fileWrite(d, bytesFile([]byte(b.String())), b.Len(), IoMode{quiet: true, nonblock: d.nonblock()})
	}
}

func (p *Process) traceStack(class uint32, msg string, stack []uintptr) {
	if !p.traces(class) {
		return
	}

	p.trace(class, msg)

	for _, line := range traceLines(stack) {
		p.trace(class, "    "+line)
	}
}

func (p *Process) memalign(align, n uint32) uint32 {
	if align <= 16 {
		return p.malloc(n)
	}

	h := p.heap

	if h == nil {
		h = p.heapInit()
	}

	if h.fit != nil && !h.fit.frozen {
		p.freezeFit(h)
	}

	if n > heapMax {
		return 0
	}

	if size := max(n, align); size <= smallLimit && align <= heapPageSize {
		cls := classOf(1 << bits.Len32(size-1))
		at := p.mallocClass(h, classSizes[cls])

		if at != 0 {
			p.shadowBlock(at, n, classSizes[cls])
		}

		return at
	}

	count := pagesFor(uint64(max(n, 1)))

	if align <= heapPageSize {
		at := p.mallocRun(h, uint64(n))

		if at != 0 {
			p.shadowBlock(at, n, count<<heapPageShift)
		}

		return at
	}

	slack := align/heapPageSize - 1
	first, ok := p.takePages(h, count+slack)

	if !ok {
		return 0
	}

	at := uint64(h.address(first))
	aligned := (at + uint64(align) - 1) &^ (uint64(align) - 1)
	lead := uint32((aligned - at) >> heapPageShift)

	h.releasePages(first, lead)
	h.releasePages(first+int32(lead+count), slack-lead)
	h.markRun(first+int32(lead), count)
	p.shadowBlock(uint32(aligned), n, count<<heapPageShift)

	return uint32(aligned)
}

func (p *Process) stackStart() {
	if at, ok := p.inst.globalAt("__stack_pointer"); ok {
		p.stack = newStack(binary.LittleEndian.Uint32(p.inst.block[at:]))
	}
}

func (p *Process) stackGrow(sp uint32, n uint64) uint32 {
	s := p.stack

	if s == nil {
		panic(newTrap(trapStack, 2))
	}

	// A frame the block below sp holds over its lowest boundSlack bytes
	// takes sp: the compiled frame compares the offset of sp in its block,
	// which is 0 at the block's start, and leaves that case to here.
	if uint64((sp-1)&(stackBlock-1)) >= n+boundSlack-1 {
		return sp
	}

	block := (sp - 1) &^ (stackBlock - 1)
	need := n + boundSlack

	if at, ok := s.next[block]; ok {
		if uint64(s.sizes[at]) >= need {
			return at + s.sizes[at]
		}

		delete(s.next, block)
		p.stackRelease(at)
	}

	size := (need + stackBlock - 1) &^ (stackBlock - 1)

	if s.total+size > stackLimit {
		panic(newTrap(trapStack, 2))
	}

	at := p.memalign(stackBlock, uint32(size))

	if at == 0 {
		panic(newTrap(trapStack, 2))
	}

	s.next[block], s.sizes[at], s.total = at, uint32(size), s.total+size

	return at + uint32(size)
}

func (p *Process) stackRelease(at uint32) {
	s := p.stack
	size := s.sizes[at]

	for block := at; block < at+size; block += stackBlock {
		if next, ok := s.next[block]; ok {
			delete(s.next, block)
			p.stackRelease(next)
		}
	}

	delete(s.sizes, at)
	s.total -= uint64(size)
	p.free(at)
}

type Mapping struct {
	length uint32
	file   *Description
	offset int64
	read   []byte
}

func (p *Process) writeBack(at uint32, m Mapping, from, n uint32) error {
	if m.read == nil {
		return nil
	}

	var st Stat

	if err := statFile(p, m.file, &st); err != nil {
		return err
	}

	n = uint32(max(min(int64(n), st.Size-m.offset-int64(from)), 0))

	was := m.read[from : from+n]

	for i := 0; i < len(was); {
		now := p.span(at+from, n)

		if now[i] == was[i] {
			i++

			continue
		}

		j := i

		for j < len(now) && now[j] != was[j] {
			j++
		}

		w := p.memory(at+from+uint32(i), uint32(j-i), O_RDONLY)
		_, err := p.filePwrite(m.file, w, j-i, m.offset+int64(from)+int64(i))

		p.memoryDone(w)

		if err != nil {
			return err
		}

		copy(was[i:j], p.span(at+from+uint32(i), uint32(j-i)))
		i = j
	}

	return nil
}

func (p *Process) unmap(at uint32) {
	m := p.mappings[at]

	p.writeBack(at, m, 0, m.length)
	delete(p.mappings, at)

	if m.file != nil {
		m.file.release()
	}

	p.free(at)
}

func (p *Process) unmapAll() {
	for at, m := range p.mappings {
		p.writeBack(at, m, 0, m.length)

		if m.file != nil {
			m.file.release()
		}
	}

	clear(p.mappings)
}

func (p *Process) mappingOf(addr uint32) (uint32, Mapping, bool) {
	for at, m := range p.mappings {
		if addr-at < m.length {
			return at, m, true
		}
	}

	return 0, Mapping{}, false
}

func (p *Process) libcMalloc(n uint32) uint32 {
	at := p.malloc(n)

	if at == 0 {
		p.setErrno(ENOMEM)
	}

	return at
}

func (p *Process) libcCalloc(n, size uint32) uint32 {
	total := uint64(n) * uint64(size)

	if total > math.MaxUint32 {
		p.setErrno(ENOMEM)

		return 0
	}

	at := p.malloc(uint32(total))

	if at == 0 {
		p.setErrno(ENOMEM)

		return 0
	}

	clear(p.span(at, uint32(total)))

	return at
}

func (p *Process) libcRealloc(ptr, n uint32) uint32 {
	at := p.realloc(ptr, n)

	if at == 0 && n != 0 {
		p.setErrno(ENOMEM)
	}

	return at
}

func (p *Process) libcMallopt(param, value uint32) uint32 {
	return 1
}

func (p *Process) libcGetpagesize() uint32 {
	return 4096
}

func (p *Process) libcMmap(addr, n, prot, flags, fd uint32, off uint64) uint32 {
	const failed = math.MaxUint32

	if n == 0 || off&4095 != 0 || flags&15 < 1 || flags&15 > 3 {
		p.setErrno(EINVAL)

		return failed
	}

	rounded := pageRound(n)

	if rounded > math.MaxUint32 {
		p.setErrno(ENOMEM)

		return failed
	}

	n = uint32(rounded)

	at := p.memalign(4096, n)

	if at == 0 {
		p.setErrno(ENOMEM)

		return failed
	}

	clear(p.span(at, n))

	m := Mapping{length: n}

	if flags&MAP_ANONYMOUS == 0 {
		d, err := p.description(fd)

		if err == nil {
			if _, failed := p.fileSeek(d, 0, 1); failed != nil {
				err = ENODEV
			} else {
				w := p.memory(at, n, O_WRONLY)

				_, err = p.filePread(d, w, int(n), int64(off))

				p.memoryDone(w)

				if err == ESPIPE {
					err = ENODEV
				}
			}
		}

		if err != nil {
			p.free(at)
			p.setErrno(errnoOf(err))

			return failed
		}

		d.hold()
		m.file, m.offset = d, int64(off)

		if flags&MAP_SHARED != 0 && prot&PROT_WRITE != 0 {
			m.read = bytes.Clone(p.span(at, n))
		}
	}

	if p.mappings == nil {
		p.mappings = map[uint32]Mapping{}
	}

	p.mappings[at] = m

	return at
}

func (p *Process) libcMunmap(addr, n uint32) uint32 {
	if n == 0 {
		return p.result(0, EINVAL)
	}

	if m, ok := p.mappings[addr]; ok && pageRound(n) >= pageRound(m.length) {
		p.unmap(addr)
	}

	return p.result(0, nil)
}

func (p *Process) libcMsync(addr, n, flags uint32) uint32 {
	const (
		async      = 1
		invalidate = 2
		sync       = 4
	)

	if addr&4095 != 0 || flags&^(async|invalidate|sync) != 0 || flags&(async|sync) == async|sync {
		return p.result(0, EINVAL)
	}

	at, m, ok := p.mappingOf(addr)

	if !ok {
		return p.result(0, ENOMEM)
	}

	n = min(n, m.length-(addr-at))

	return p.result(0, p.writeBack(at, m, addr-at, n))
}

func (p *Process) libcMadvise(addr, n, advice uint32) uint32 {
	b := p.span(addr, n)

	if advice != MADV_DONTNEED {
		return p.result(0, nil)
	}

	at, m, ok := p.mappingOf(addr)

	switch {
	case !ok || m.file == nil:
		clear(b)
	case m.read == nil:
		in := b[:min(n, m.length-(addr-at))]

		clear(in)

		w := p.memory(addr, uint32(len(in)), O_WRONLY)

		p.filePread(m.file, w, len(in), m.offset+int64(addr-at))
		p.memoryDone(w)
	}

	return p.result(0, nil)
}

func (p *Process) libcMprotect(addr, n, prot uint32) uint32 {
	p.span(addr, n)

	return p.result(0, nil)
}

func (p *Process) libcMemalign(align, n uint32) uint32 {
	if !alignment(align, false) {
		p.setErrno(EINVAL)

		return 0
	}

	at := p.memalign(align, n)

	if at == 0 {
		p.setErrno(ENOMEM)
	}

	return at
}

func (p *Process) libcAligned_alloc(align, n uint32) uint32 {
	if !alignment(align, false) {
		p.setErrno(EINVAL)

		return 0
	}

	at := p.memalign(align, n)

	if at == 0 {
		p.setErrno(ENOMEM)
	}

	return at
}

func (p *Process) libcPosix_memalign(out, align, n uint32) uint32 {
	if !alignment(align, true) {
		return uint32(EINVAL)
	}

	at := p.memalign(align, n)

	if at == 0 {
		return uint32(ENOMEM)
	}

	p.put32(out, at)

	return 0
}

func (p *Process) libcMalloc_usable_size(ptr uint32) uint32 {
	if ptr == 0 {
		return 0
	}

	_, _, size := p.block(ptr, "malloc_usable_size")

	return p.blockAsked(ptr, size)
}

func (p *Process) libcReallocarray(ptr, n, size uint32) uint32 {
	total := uint64(n) * uint64(size)

	if total > math.MaxUint32 {
		p.setErrno(ENOMEM)

		return 0
	}

	at := p.realloc(ptr, uint32(total))

	if at == 0 && total != 0 {
		p.setErrno(ENOMEM)
	}

	return at
}

func (p *Process) libcFree(ptr uint32) {
	p.free(ptr)
}

func (p *Process) libcMlock(addr, n uint32) uint32 {
	return p.result(0, nil)
}

func (p *Process) libcMunlock(addr, n uint32) uint32 {
	return p.result(0, nil)
}

func (p *Process) libcMlockall(flags uint32) uint32 {
	return p.result(0, nil)
}

func (p *Process) libcMunlockall() uint32 {
	return p.result(0, nil)
}

func (p *Process) shadow() []byte {
	if p.inst == nil || p.inst.memory == nil {
		return nil
	}

	return p.inst.memory.shadow
}

func fill(s []byte, v byte) {
	if len(s) == 0 {
		return
	}

	s[0] = v

	for n := 1; n < len(s); n *= 2 {
		copy(s[n:], s[:n])
	}
}

func (p *Process) asanStart() {
	if sh := p.shadow(); sh != nil {
		fill(sh[boundSlack:p.inst.memory.pages*pageSize], shadowOK)
	}
}

func (p *Process) asanInit() {
	sh := p.shadow()

	if sh == nil {
		return
	}

	size := p.inst.memory.pages * pageSize
	base, ok := p.inst.globalExport("__heap_base")

	if ok && uint64(base) < size {
		clear(sh[base:size])
	}
}

func (p *Process) shadowBlock(at, n, size uint32) {
	if sh := p.shadow(); sh != nil {
		fill(sh[uint64(at):uint64(at)+uint64(n)], shadowOK)
		fill(sh[uint64(at)+uint64(n):uint64(at)+uint64(size)], shadowRedzone)
	}
}

func (p *Process) shadowFree(at, size uint32) {
	if sh := p.shadow(); sh != nil {
		fill(sh[uint64(at):uint64(at)+uint64(size)], shadowFreed)
	}
}

func (p *Process) blockAsked(at, size uint32) uint32 {
	sh := p.shadow()

	if sh == nil {
		return size
	}

	return uint32(okBytes(sh[uint64(at) : uint64(at)+uint64(size)]))
}

func okBytes(s []byte) int {
	n := len(s)

	for len(s) >= 8 && binary.LittleEndian.Uint64(s) == math.MaxUint64 {
		s = s[8:]
	}

	for len(s) > 0 && s[0] == shadowOK {
		s = s[1:]
	}

	return n - len(s)
}

func (p *Process) asanCheck(at, n uint32) {
	sh := p.shadow()

	if sh == nil || n == 0 {
		return
	}

	ok := okBytes(sh[uint64(at) : uint64(at)+uint64(n)])

	if ok != int(n) {
		p.crash(p.asanReport(&Trap{code: trapAsan, addr: uint64(at) + uint64(ok), kind: asanRange}), SIGABRT)
	}
}

func (p *Process) asanReport(t *Trap) string {
	bad := t.addr

	if sh := p.shadow(); sh != nil && t.width > 1 && bad < uint64(len(sh)) {
		bad += uint64(okBytes(sh[bad:min(bad+uint64(t.width), uint64(len(sh)))]))
	}

	where := ": "

	if bad != t.addr {
		where = fmt.Sprintf(", whose byte %#x is ", bad)
	}

	return "asan: " + t.access() + where + p.asanDescribe(bad)
}

func (p *Process) asanDescribe(addr uint64) string {
	sh := p.shadow()
	size := p.inst.memory.pages * pageSize

	switch {
	case sh == nil:
		return "no shadow map"
	case addr >= size:
		return fmt.Sprintf("past the memory's end %#x", size)
	case addr < boundSlack:
		return "in the first KiB, where nothing is"
	}

	start, asked, blockSize, ok := p.blockAround(uint32(addr))

	switch sh[addr] {
	case shadowOK:
		return "accessible"
	case shadowRedzone:

		return fmt.Sprintf("past the end of the %d-byte block at %#x", asked, start)
	case shadowFreed:
		if ok {
			return fmt.Sprintf("in the freed %d-byte block at %#x", blockSize, start)
		}

		return "in freed memory"
	}

	if h := p.heap; h != nil && addr >= uint64(h.base) {
		return "in free memory of the heap"
	}

	return "in memory never allocated"
}

func (p *Process) blockAround(addr uint32) (start, asked, size uint32, ok bool) {
	h := p.heap

	if h == nil || addr < h.base || uint64(addr-h.base)>>heapPageShift >= uint64(len(h.pages)) {
		return 0, 0, 0, false
	}

	page := int32((addr - h.base) >> heapPageShift)

	if h.pages[page].kind == pageSlab {
		page = int32(h.pages[page].run)
	}

	for h.pages[page].kind == pageTail && page > 0 {
		page--
	}

	pg := &h.pages[page]

	switch {
	case pg.kind < smallClasses:
		size = classSizes[pg.kind]
		start = h.address(page) + (addr-h.address(page))/size*size
	case pg.kind == pageRun:
		size = pg.run << heapPageShift
		start = h.address(page)
	default:
		return 0, 0, 0, false
	}

	return start, p.blockAsked(start, size), size, true
}

func (p *Process) description(fd uint32) (*Description, error) {
	d, ok := p.files.at(int(fd))

	if !ok {
		return nil, EBADF
	}

	return d.desc, nil
}

func (p *Process) install(obj Object, min int, cloexec bool) (int, error) {
	return p.installDesc(held(obj), min, cloexec)
}

func (p *Process) installDesc(d *Description, min int, cloexec bool) (int, error) {
	if fd := p.files.lowest(min); fd < p.fdLimit() {
		p.files.put(fd, d, cloexec)

		return fd, nil
	}

	d.release()

	return -1, EMFILE
}

func (p *Process) fdLimit() int {
	return int(min64(p.limits[RLIMIT_NOFILE].cur, 1<<20))
}

func (p *Process) descriptorFree() error {
	if p.files.lowest(0) >= p.fdLimit() {
		return EMFILE
	}

	return nil
}

func min64(a, b uint64) uint64 {
	return min(a, b)
}

func (p *Process) closeFd(fd int) bool {
	return p.closeFdHandoff(fd, nil)
}

func (p *Process) closeFdHandoff(fd int, handoff **Process) bool {
	d := p.files.take(fd)

	if d == nil {
		return false
	}

	d.releaseHandoff(handoff)

	return true
}

func (p *Process) dupTo(old, new uint32, cloexec bool) (int, error) {
	d, err := p.description(old)

	if err != nil {
		return 0, err
	}

	if uint64(new) >= p.limits[RLIMIT_NOFILE].cur {
		return 0, EBADF
	}

	p.placeAt(d, new, cloexec)

	return int(new), nil
}

func (p *Process) placeAt(d *Description, fd uint32, cloexec bool) {
	d.hold()
	p.closeFd(int(fd))
	p.files.put(int(fd), d, cloexec)
}

func (p *Process) idle(timeout int, restart bool) error {
	_, err := p.waitObjects(nil, timeout, restart)

	return err
}

type PollEntry struct {
	desc    *Description
	events  int16
	revents int16
	sub     *Subscription
}

func (p *Process) waitObjects(entries []PollEntry, timeout int, restart bool) (int, error) {
	for i := range entries {
		entries[i].sub = p.subscription(uint64(i))
		entries[i].desc.subscribe(entries[i].sub, entries[i].events)
	}

	defer func() {
		for i := range entries {
			entries[i].desc.unsubscribe(entries[i].sub)
			p.release(entries[i].sub)
		}
	}()

	ready := 0

	_, err := p.wait(deadline(timeout), func(e *Event) (bool, error) {
		switch {
		case e == nil || e.kind == eventSignal:

		case e.kind != eventChanged || e.id >= uint64(len(entries)) || e != &entries[e.id].sub.event:
			return false, nil
		case entries[e.id].again() == 0:
			return false, nil
		}

		if ready = pollEntries(entries); ready > 0 {
			return true, nil
		}

		return p.interrupts(restart), EINTR
	})

	return ready, err
}

func (e *PollEntry) again() int16 {
	if e.sub.dropped.Load() && e.sub.dropped.Swap(false) {
		e.desc.subscribe(e.sub, e.events)
	}

	return e.desc.poll(e.events, nil)
}

func pollEntries(entries []PollEntry) int {
	ready := 0

	for i := range entries {
		entries[i].revents = entries[i].desc.poll(entries[i].events, nil)

		if entries[i].revents != 0 {
			ready++
		}
	}

	return ready
}

func (p *Process) ioSpans(iovs uint32, count uint32) ([][]byte, error) {
	return p.ioSpansIn(nil, iovs, count)
}

func (p *Process) ioSpansIn(out [][]byte, iovs uint32, count uint32) ([][]byte, error) {
	if count > 1024 {
		return nil, EINVAL
	}

	table := p.span(iovs, 8*count)

	if int(count) > cap(out) {
		out = make([][]byte, 0, count)
	}

	for i := range count {
		base, n := binary.LittleEndian.Uint32(table[8*i:]), binary.LittleEndian.Uint32(table[8*i+4:])
		b := p.span(base, n)

		if n > 0 {
			out = append(out, b)
		}
	}

	return out, nil
}

func (p *Process) gatherIn(small []byte, iovs, count uint32, max int) ([]byte, error) {
	if count > 1024 {
		return nil, EINVAL
	}

	var few [4][]byte

	table := p.span(iovs, 8*count)
	total := 0

	for i := range count {
		b := p.span(binary.LittleEndian.Uint32(table[8*i:]), binary.LittleEndian.Uint32(table[8*i+4:]))

		if i < uint32(len(few)) {
			few[i] = b
		}

		total += len(b)
	}

	if total > max {
		return nil, EMSGSIZE
	}

	data := small

	if total <= len(small) {
		data = small[:total]
	} else {
		data = make([]byte, total)
	}

	at := 0

	for i := range count {
		b := few[min(i, uint32(len(few)-1))]

		if i >= uint32(len(few)) {
			b = p.span(binary.LittleEndian.Uint32(table[8*i:]), binary.LittleEndian.Uint32(table[8*i+4:]))
		}

		at += copy(data[at:], b)
	}

	return data, nil
}

func (p *Process) vectored(fd, iovs, count uint32, events int16, positioned bool, off uint64) uint32 {
	d, err := p.description(fd)

	if err != nil {
		return p.result(0, err)
	}

	spans, err := p.ioSpans(iovs, count)

	if err != nil || len(spans) == 0 {
		return p.result(0, err)
	}

	total := 0

	for _, b := range spans {
		total += len(b)
	}

	buf := make([]byte, 0, total)

	if events == POLLOUT {
		for _, b := range spans {
			buf = append(buf, b...)
		}

		if positioned {
			return p.result(p.filePwrite(d, bytesFile(buf), len(buf), int64(off)))
		}

		return p.result(p.fileWrite(d, bytesFile(buf), len(buf), d.mode()))
	}

	buf = buf[:total]
	var n int

	if positioned {
		n, err = p.filePread(d, bytesFile(buf), total, int64(off))
	} else {
		n, err = p.fileRead(d, bytesFile(buf), total, d.mode())
	}

	spans, _ = p.ioSpans(iovs, count)

	at := 0

	for _, b := range spans {
		if at >= n {
			break
		}

		at += copy(b, buf[at:n])
	}

	return p.result(n, err)
}

func (p *Process) recordLock(l *Description, cmd, at uint32) error {
	lk := Flock{Type: int16(p.u16(at)), Whence: int16(p.u16(at + 2)), Start: int64(p.u64(at + 8)), Len: int64(p.u64(at + 16))}

	if cmd == F_GETLK {
		if err := p.fileLock(l, fOfdGetlk, &lk); err != nil {
			return err
		}

		p.put16(at, uint16(lk.Type))
		p.put16(at+2, uint16(lk.Whence))
		p.put64(at+8, uint64(lk.Start))
		p.put64(at+16, uint64(lk.Len))
		p.put32(at+24, uint32(lk.Pid))

		return nil
	}

	if cmd == F_SETLKW {
		return p.fileLock(l, fOfdSetlkw, &lk)
	}

	return p.fileLock(l, fOfdSetlk, &lk)
}

type FdSet struct {
	at uint32
}

func (s FdSet) has(p *Process, fd int) bool {
	return s.at != 0 && p.u32(s.at+uint32(fd/32*4))&(1<<(fd%32)) != 0
}

func (s FdSet) set(p *Process, fd int) {
	p.put32(s.at+uint32(fd/32*4), p.u32(s.at+uint32(fd/32*4))|1<<(fd%32))
}

func (p *Process) selectFds(n uint32, sets [3]FdSet, timeout int) (int, error) {
	if n > FD_SETSIZE {
		return 0, EINVAL
	}

	var entries []PollEntry
	var fds []int

	for fd := range int(n) {
		events := int16(0)

		for i, ev := range []int16{POLLIN, POLLOUT, POLLPRI} {
			if sets[i].has(p, fd) {
				events |= ev
			}
		}

		if events == 0 {
			continue
		}

		d, err := p.description(uint32(fd))

		if err != nil {
			return 0, err
		}

		entries = append(entries, PollEntry{desc: d, events: events})
		fds = append(fds, fd)
	}

	ready, err := p.waitObjects(entries, timeout, false)

	if err != nil {
		return 0, err
	}

	for _, s := range sets {
		if s.at != 0 {
			clear(p.span(s.at, (n+31)/32*4))
		}
	}

	count := 0

	for i, e := range entries {
		if ready == 0 {
			break
		}

		for k, mask := range []int16{pollInSet, pollOutSet, POLLPRI} {
			if e.events&[]int16{POLLIN, POLLOUT, POLLPRI}[k] != 0 && e.revents&mask != 0 {
				sets[k].set(p, fds[i])
				count++
			}
		}
	}

	return count, nil
}

func (p *Process) withMask(mask uint32, wait func() (int, error)) (int, error) {
	if mask == 0 {
		return wait()
	}

	old := p.setMask(p.u64(mask))
	n, err := wait()

	if err == EINTR {
		p.handleSignals()
	}

	p.setMask(old)

	return n, err
}

func (p *Process) libcRead(fd, buf, n uint32) uint32 {
	d, err := p.description(fd)

	if err != nil {
		return p.result(0, err)
	}

	w := p.memory(buf, n, O_WRONLY)
	count, err := p.fileRead(d, w, int(n), d.mode())

	p.memoryDone(w)

	return p.result(count, err)
}

func (p *Process) libcWrite(fd, buf, n uint32) uint32 {
	d, err := p.description(fd)

	if err != nil {
		return p.result(0, err)
	}

	w := p.memory(buf, n, O_RDONLY)
	count, err := p.fileWrite(d, w, int(n), d.mode())

	p.memoryDone(w)

	return p.result(count, err)
}

func (p *Process) libcPread(fd, buf, n uint32, off uint64) uint32 {
	t, err := p.description(fd)

	if err != nil {
		return p.result(0, err)
	}

	if f, ok := t.object().(*MemfdFile); ok {
		if !t.reads() {
			p.span(buf, n)

			return p.result(0, EBADF)
		}

		count, err := f.preadSpan(p, buf, n, int64(off))

		return p.result(count, err)
	}

	w := p.memory(buf, n, O_WRONLY)
	count, err := p.filePread(t, w, int(n), int64(off))

	p.memoryDone(w)

	return p.result(count, err)
}

func (p *Process) libcPwrite(fd, buf, n uint32, off uint64) uint32 {
	t, err := p.description(fd)

	if err != nil {
		return p.result(0, err)
	}

	if f, ok := t.object().(*MemfdFile); ok {
		if !t.writes() {
			p.span(buf, n)

			return p.result(0, EBADF)
		}

		count, err := f.pwriteSpan(p, buf, n, int64(off))

		return p.result(count, err)
	}

	w := p.memory(buf, n, O_RDONLY)
	count, err := p.filePwrite(t, w, int(n), int64(off))

	p.memoryDone(w)

	return p.result(count, err)
}

func (p *Process) libcCopy_file_range(in, offIn, out, offOut, n, flags uint32) uint32 {
	src, err := p.description(in)

	if err != nil {
		return p.result(0, err)
	}

	dst, err := p.description(out)

	if err != nil {
		return p.result(0, err)
	}

	if flags != 0 {
		return p.result(0, EINVAL)
	}

	inFlags, _ := p.fileFlags(src)
	outFlags, _ := p.fileFlags(dst)
	r, w := src, dst

	if inFlags&O_ACCMODE == O_WRONLY || outFlags&O_ACCMODE == O_RDONLY || outFlags&O_APPEND != 0 {
		return p.result(0, EBADF)
	}

	from, err := p.copyOffset(src, offIn)

	if err != nil {
		return p.result(0, err)
	}

	to, err := p.copyOffset(dst, offOut)

	if err != nil {
		return p.result(0, err)
	}

	count, err := p.fileCopyTo(r, w, from, to, int(n))

	if count == 0 && err != nil {
		return p.result(0, err)
	}

	p.copied(src, offIn, from+int64(count))
	p.copied(dst, offOut, to+int64(count))

	return p.result(count, nil)
}

func (p *Process) copyOffset(d *Description, at uint32) (int64, error) {
	off := int64(0)

	if at != 0 {
		off = int64(p.u64(at))
	} else if pos, err := p.fileSeek(d, 0, 1); err != nil {
		return 0, EINVAL
	} else {
		off = pos
	}

	if off < 0 {
		return 0, EINVAL
	}

	return off, nil
}

func (p *Process) copied(d *Description, at uint32, off int64) {
	if at != 0 {
		p.put64(at, uint64(off))

		return
	}

	p.fileSeek(d, off, 0)
}

// sendfileMax is the most a sendfile moves, Linux's MAX_RW_COUNT: INT_MAX
// rounded down to a page.
const sendfileMax = 0x7ffff000

// sendfile, Linux's: n bytes of in, a regular file, from *offset or its
// position, written to out as write writes them, 64 KB at a time, what
// Linux's splice carries in its pipe of 16 pages; *offset or in's
// position is then after them, and out's is its writes'. An out of
// O_APPEND is EINVAL, as Linux's. Of an out that waits, a write that
// takes part of what it was given, as inet's of a socket take what its
// buffer has room for, is followed by the rest, as Linux's sendfile into
// a socket that waits ends with all of it; an out that does not wait, a
// write that fails, or a signal to take ends it, and the bytes that went
// are its result: an error is a call's that sent none.
func (p *Process) libcSendfile(out, in, offset, n uint32) uint32 {
	src, err := p.description(in)

	if err != nil {
		return p.result(0, err)
	}

	dst, err := p.description(out)

	if err != nil {
		return p.result(0, err)
	}

	inFlags, _ := p.fileFlags(src)
	outFlags, _ := p.fileFlags(dst)

	switch {
	case inFlags&O_ACCMODE == O_WRONLY || outFlags&O_ACCMODE == O_RDONLY:
		return p.result(0, EBADF)
	case outFlags&O_APPEND != 0:
		return p.result(0, EINVAL)
	}

	var st Stat

	if err := p.fileStat(src, &st); err != nil {
		return p.result(0, err)
	}

	if st.Mode&S_IFMT != S_IFREG {
		return p.result(0, EINVAL)
	}

	from, err := p.copyOffset(src, offset)

	if err != nil {
		return p.result(0, err)
	}

	count := int(min(n, sendfileMax))
	buf := make([]byte, min(count, packetMax))
	file := bytesFile(buf)
	done := 0

	for done < count && (done == 0 || p.sig.deliverable() == 0) {
		got, err := p.filePread(src, file, min(len(buf), count-done), from+int64(done))

		if err == nil && got > 0 {
			put, rest := 0, file

			for err == nil && put < got && (put == 0 || !dst.nonblock() && p.sig.deliverable() == 0) {
				if put > 0 {
					rest = bytesFile(buf[put:got])
				}

				var w int

				if w, err = p.fileWrite(dst, rest, got-put, dst.mode()); w == 0 {
					break
				}

				put += w
			}

			done += put

			if err == nil && put == got {
				continue
			}
		}

		if done == 0 && err != nil {
			return p.result(0, err)
		}

		break
	}

	if done > 0 {
		p.copied(src, offset, from+int64(done))
	}

	return p.result(done, nil)
}

func copyThrough(p *Process, in, out *Description, from, to int64, n int) (int, error) {
	for _, t := range []*Description{in, out} {
		var st Stat

		if err := p.fileStat(t, &st); err == EBADF {
			return 0, EINVAL
		} else if err != nil {
			return 0, err
		}

		if st.Mode&S_IFMT == S_IFDIR {
			return 0, EISDIR
		}

		if st.Mode&S_IFMT != S_IFREG {
			return 0, EINVAL
		}
	}

	buf := make([]byte, min(n, packetMax))
	file := bytesFile(buf)
	done := 0

	for done < n {
		chunk := buf[:min(len(buf), n-done)]
		got, err := p.filePread(in, file, len(chunk), from+int64(done))

		if err != nil || got == 0 {
			if done > 0 {
				err = nil
			}

			return done, err
		}

		put, err := p.filePwrite(out, file, got, to+int64(done))

		done += put

		if err != nil || put < got {
			if done > 0 {
				err = nil
			}

			return done, err
		}
	}

	return done, nil
}

func (p *Process) libcFdatasync(fd uint32) uint32 {
	n, err := p.description(fd)

	if err == nil {
		err = p.request(n, &FileSync{data: true})
	}

	return p.result(0, err)
}

func (p *Process) libcSync() {
	syscall.Sync()
}

func (p *Process) libcSyncfs(fd uint32) uint32 {
	_, err := p.description(fd)

	return p.result(0, err)
}

func (p *Process) libcFlock(fd, op uint32) uint32 {
	l, err := p.description(fd)

	if err != nil {
		return p.result(0, err)
	}

	return p.result(0, p.fileFlock(l, int(op)))
}

func (p *Process) libcPosix_fadvise(fd uint32, off, n uint64, advice uint32) uint32 {
	obj, err := p.description(fd)

	if err != nil {
		return uint32(errnoOf(err))
	}

	var st Stat

	if err := p.fileStat(obj, &st); err != nil {
		return uint32(errnoOf(err))
	}

	switch {
	case st.Mode&S_IFMT == S_IFIFO:
		return uint32(ESPIPE)
	case int64(n) < 0 || advice > POSIX_FADV_NOREUSE:
		return uint32(EINVAL)
	}

	return 0
}

func (p *Process) libcPosix_fallocate(fd uint32, off, n uint64) uint32 {
	obj, err := p.description(fd)

	if err != nil {
		return uint32(errnoOf(err))
	}

	return uint32(errnoOf(p.fallocate(obj, int64(off), int64(n))))
}

func (p *Process) fallocate(d *Description, off, n int64) error {
	if off < 0 || n <= 0 {
		return EINVAL
	}

	if d.status()&O_ACCMODE == O_RDONLY {
		return EBADF
	}

	var st Stat

	if err := p.fileStat(d, &st); err != nil {
		return err
	}

	switch {
	case st.Mode&S_IFMT == S_IFIFO:
		return ESPIPE
	case st.Mode&S_IFMT == S_IFDIR:
		return EISDIR
	case st.Mode&S_IFMT != S_IFREG:
		return ENODEV
	case off > math.MaxInt64-n:
		return EFBIG
	case off+n <= st.Size:
		return nil
	}

	if err := p.request(d, &FileTruncate{size: off + n}); err != EINVAL {
		return err
	}

	return ENODEV
}

func (p *Process) libcSelect(n, r, w, e, tv uint32) uint32 {
	timeout := -1

	var d time.Duration

	if tv != 0 {
		var err error

		if d, err = p.timeval(tv); err != nil {
			return p.result(0, err)
		}

		timeout = waitMs(d)
	}

	start := time.Now()
	count, err := p.selectFds(n, [3]FdSet{{r}, {w}, {e}}, timeout)

	if tv != 0 && err != EINVAL {
		p.putTimeval(tv, max(d-time.Since(start), 0))
	}

	return p.result(count, err)
}

func (p *Process) libcPselect(n, r, w, e, ts, mask uint32) uint32 {
	timeout := -1

	if ts != 0 {
		d, err := p.timespec(ts)

		if err != nil {
			return p.result(0, err)
		}

		timeout = waitMs(d)
	}

	return p.result(p.withMask(mask, func() (int, error) {
		return p.selectFds(n, [3]FdSet{{r}, {w}, {e}}, timeout)
	}))
}

func (p *Process) libcLseek(fd uint32, off uint64, whence uint32) uint64 {
	s, err := p.description(fd)

	if err != nil {
		return p.result64(0, err)
	}

	return p.result64(p.fileSeek(s, int64(off), int(whence)))
}

func (p *Process) libcClose(fd uint32) uint32 {
	if !p.closeFd(int(fd)) {
		return p.result(0, EBADF)
	}

	return p.result(0, nil)
}

func (p *Process) libcDup(fd uint32) uint32 {
	d, err := p.description(fd)

	if err != nil {
		return p.result(0, err)
	}

	d.hold()

	return p.result(p.installDesc(d, 0, false))
}

func (p *Process) libcDup2(old, new uint32) uint32 {
	if _, err := p.description(old); err == nil && old == new {
		return p.result(int(new), nil)
	}

	return p.result(p.dupTo(old, new, false))
}

func (p *Process) libcDup3(old, new, flags uint32) uint32 {
	if old == new || flags&^O_CLOEXEC != 0 {
		return p.result(0, EINVAL)
	}

	return p.result(p.dupTo(old, new, flags&O_CLOEXEC != 0))
}

func (p *Process) libcFsync(fd uint32) uint32 {
	n, err := p.description(fd)

	if err == nil {
		err = p.request(n, &FileSync{data: false})
	}

	return p.result(0, err)
}

func (p *Process) libcFtruncate(fd uint32, size uint64) uint32 {
	n, err := p.description(fd)

	if err == nil {
		err = p.request(n, &FileTruncate{size: int64(size)})
	}

	return p.result(0, err)
}

func statFile(p *Process, obj *Description, st *Stat) error {
	if p.chaosFail("file-stat") {
		return EIO
	}

	return p.fileStat(obj, st)
}

func (p *Process) libcFstat(fd, at uint32) uint32 {
	obj, err := p.description(fd)

	if err != nil {
		return p.result(0, err)
	}

	var st Stat

	if err := statFile(p, obj, &st); err != nil {
		return p.result(0, err)
	}

	p.putStat(at, &st)

	return p.result(0, nil)
}

func (p *Process) libcFchmod(fd, mode uint32) uint32 {
	n, err := p.description(fd)

	if err == nil {
		err = p.request(n, &FileChmod{mode: mode & 0o7777})
	}

	return p.result(0, err)
}

func (p *Process) libcFchown(fd, uid, gid uint32) uint32 {
	n, err := p.description(fd)

	if err == nil {
		err = p.request(n, &FileChown{uid: int(int32(uid)), gid: int(int32(gid))})
	}

	return p.result(0, err)
}

func (p *Process) libcFutimens(fd, times uint32) uint32 {
	n, err := p.description(fd)

	if err == nil {
		err = p.request(n, &FileUtimes{ts: p.timespecs(times)})
	}

	return p.result(0, err)
}

func (p *Process) varArg(va uint32, i uint32) uint32 {
	return p.u32(va + 4*i)
}

func (p *Process) libcFcntl(fd, cmd, va uint32) uint32 {
	d, err := p.description(fd)

	if err != nil {
		return p.result(0, err)
	}

	switch cmd {
	case F_DUPFD, F_DUPFD_CLOEXEC:
		min := p.varArg(va, 0)

		if uint64(min) >= p.limits[RLIMIT_NOFILE].cur {
			return p.result(0, EINVAL)
		}

		d.hold()

		return p.result(p.installDesc(d, int(min), cmd == F_DUPFD_CLOEXEC))
	case F_GETFD:
		if p.files.slots[fd].cloexec {
			return p.result(1, nil)
		}

		return p.result(0, nil)
	case F_SETFD:
		p.files.slots[fd].cloexec = p.varArg(va, 0)&1 != 0

		return p.result(0, nil)
	case F_GETFL:
		return p.result(p.fileFlags(d))
	case F_GETLK, F_SETLK, F_SETLKW:
		return p.result(0, p.recordLock(d, cmd, p.varArg(va, 0)))
	case F_SETFL:
		return p.result(0, p.setFileFlags(d, int(p.varArg(va, 0))))
	}

	return p.result(0, EINVAL)
}

func (p *Process) libcPoll(at, n, timeout uint32) uint32 {
	return p.result(p.poll(at, n, int(int32(timeout))))
}

func (p *Process) libcPpoll(at, n, ts, mask uint32) uint32 {
	timeout := -1

	if ts != 0 {
		d, err := p.timespec(ts)

		if err != nil {
			return p.result(0, err)
		}

		timeout = waitMs(d)
	}

	return p.result(p.withMask(mask, func() (int, error) {
		return p.poll(at, n, timeout)
	}))
}

func (p *Process) poll(at, n uint32, timeout int) (int, error) {
	if n > 1<<16 {
		return 0, EINVAL
	}

	guest := p.span(at, 8*n)
	entries := make([]PollEntry, 0, n)
	slot := make([]int, n)
	invalid := 0

	for i := range n {
		e := guest[8*i:]
		fd := int32(binary.LittleEndian.Uint32(e))

		binary.LittleEndian.PutUint16(e[6:], 0)
		slot[i] = -1

		if fd < 0 {
			continue
		}

		d, err := p.description(uint32(fd))

		if err != nil {
			binary.LittleEndian.PutUint16(e[6:], POLLNVAL)
			invalid++

			continue
		}

		slot[i] = len(entries)
		entries = append(entries, PollEntry{desc: d, events: int16(binary.LittleEndian.Uint16(e[4:]))})
	}

	if invalid > 0 {
		timeout = 0
	}

	ready, err := p.waitObjects(entries, timeout, false)

	if err != nil {
		return 0, err
	}

	if ready > 0 {
		guest = p.span(at, 8*n)

		for i := range n {
			if slot[i] >= 0 {
				binary.LittleEndian.PutUint16(guest[8*i+6:], uint16(entries[slot[i]].revents))
			}
		}
	}

	return ready + invalid, nil
}

func (p *Process) putStat(at uint32, st *Stat) {
	b := p.span(at, 112)

	clear(b)

	le := binary.LittleEndian

	le.PutUint64(b, st.Dev)
	le.PutUint64(b[8:], st.Ino)
	le.PutUint32(b[16:], st.Mode)
	le.PutUint32(b[20:], uint32(st.Nlink))
	le.PutUint32(b[24:], st.Uid)
	le.PutUint32(b[28:], st.Gid)
	le.PutUint64(b[32:], st.Rdev)
	le.PutUint64(b[40:], uint64(st.Size))
	le.PutUint32(b[48:], uint32(st.Blksize))
	le.PutUint64(b[56:], uint64(st.Blocks))

	for i, t := range []Timespec{st.Atim, st.Mtim, st.Ctim} {
		le.PutUint64(b[64+16*i:], uint64(t.Sec))
		le.PutUint32(b[72+16*i:], uint32(t.Nsec))
	}
}

func (p *Process) timespecs(at uint32) []Timespec {
	if at == 0 {
		return nil
	}

	b := p.span(at, 32)
	le := binary.LittleEndian

	return []Timespec{
		{Sec: int64(le.Uint64(b)), Nsec: int64(int32(le.Uint32(b[8:])))},
		{Sec: int64(le.Uint64(b[16:])), Nsec: int64(int32(le.Uint32(b[24:])))},
	}
}

func (p *Process) libcReadv(fd, iovs, count uint32) uint32 {
	return p.vectored(fd, iovs, count, POLLIN, false, 0)
}

func (p *Process) libcWritev(fd, iovs, count uint32) uint32 {
	return p.vectored(fd, iovs, count, POLLOUT, false, 0)
}

func (p *Process) libcPreadv(fd, iovs, count uint32, off uint64) uint32 {
	return p.vectored(fd, iovs, count, POLLIN, true, off)
}

func (p *Process) libcPwritev(fd, iovs, count uint32, off uint64) uint32 {
	return p.vectored(fd, iovs, count, POLLOUT, true, off)
}

func (p *Process) libcPipe(fds uint32) uint32 {
	return p.pipe(fds, 0)
}

func (p *Process) libcPipe2(fds, flags uint32) uint32 {
	return p.pipe(fds, flags)
}

func (p *Process) libc__kernel_fdioctl(fd, req, arg uint32) uint32 {
	obj, err := p.description(fd)

	if err != nil {
		return p.result(0, err)
	}

	switch req {
	case FIONBIO:
		d, _ := p.description(fd)
		fl, err := p.fileFlags(d)

		if err != nil {
			return p.result(0, err)
		}

		fl &^= O_NONBLOCK

		if p.u32(arg) != 0 {
			fl |= O_NONBLOCK
		}

		return p.result(0, p.setFileFlags(d, fl))
	case FIOCLEX, FIONCLEX:
		p.files.slots[fd].cloexec = req == FIOCLEX

		return p.result(0, nil)
	case TIOCSCTTY, TIOCNOTTY:
		switch {
		case p.device(obj) == (FileKey{}):
			return p.result(0, ENOTTY)
		case req == TIOCSCTTY:
			d, _ := p.description(fd)

			return p.result(0, p.controls(d))
		}

		return p.result(0, p.notty(obj))
	case FIONREAD:
		var n int32

		err := p.fileIoctl(obj, FIONREAD, unsafe.Pointer(&n))

		if err == nil {
			p.put32(arg, uint32(n))
		}

		return p.result(0, err)
	}

	return p.result(0, ENOTTY)
}

func (p *Process) putStatvfs(at uint32, st *Statfs) {
	b := p.span(at, 72)

	clear(b)

	le := binary.LittleEndian

	le.PutUint32(b, uint32(st.Bsize))
	le.PutUint32(b[4:], uint32(st.Frsize))
	le.PutUint64(b[8:], st.Blocks)
	le.PutUint64(b[16:], st.Bfree)
	le.PutUint64(b[24:], st.Bavail)
	le.PutUint64(b[32:], st.Files)
	le.PutUint64(b[40:], st.Ffree)
	le.PutUint64(b[48:], st.Ffree)
	le.PutUint32(b[56:], uint32(st.Fsid[0]))
	le.PutUint32(b[60:], uint32(st.Flags))
	le.PutUint32(b[64:], uint32(st.Namelen))
}

func (p *Process) putStatfsOf(at uint32, st *Statfs) {
	b := p.span(at, sizeofStatfs)

	clear(b)

	le := binary.LittleEndian

	le.PutUint32(b, uint32(st.Type))
	le.PutUint32(b[4:], uint32(st.Bsize))
	le.PutUint64(b[8:], st.Blocks)
	le.PutUint64(b[16:], st.Bfree)
	le.PutUint64(b[24:], st.Bavail)
	le.PutUint64(b[32:], st.Files)
	le.PutUint64(b[40:], st.Ffree)
	le.PutUint32(b[48:], uint32(st.Fsid[0]))
	le.PutUint32(b[52:], uint32(st.Fsid[1]))
	le.PutUint32(b[56:], uint32(st.Namelen))
	le.PutUint32(b[60:], uint32(st.Frsize))
	le.PutUint32(b[64:], uint32(st.Flags))
}

func (p *Process) libcFstatvfs(fd, at uint32) uint32 {
	n, err := p.description(fd)

	if err != nil {
		return p.result(0, err)
	}

	var st Statfs

	if err := p.request(n, &FileStatfs{st: &st}); err != nil {
		return p.result(0, err)
	}

	p.putStatvfs(at, &st)

	return p.result(0, nil)
}

func (p *Process) setCwd(d *Description) {
	old := p.cwd

	p.cwd = d

	if old != nil {
		old.release()
	}
}

func (p *Process) libcAttach(fd uint32) uint32 {
	end, err := p.description(fd)

	if err != nil {
		return p.result(0, err)
	}

	end.hold()

	d, err := served(p, openedDir, O_RDONLY, 0, 0, POLLIN|POLLOUT, end)

	if err != nil {
		end.release()

		return p.result(0, err)
	}

	return p.result(p.installDesc(d, 0, false))
}

func (p *Process) ctlDescription(fd int32) (*Description, error) {
	switch fd {
	case AT_FDCWD:
		return p.cwd, nil
	case AT_FDROOT:
		return p.root, nil
	}

	return p.description(uint32(fd))
}

func (p *Process) libcCtl(fd, at, flags uint32) uint32 {
	d, err := p.ctlDescription(int32(fd))

	if err != nil {
		return p.result(0, err)
	}

	in, size, fds, n := p.u32(at), p.u32(at+4), p.u32(at+8), p.u32(at+12)

	switch {
	case p.chaosFail("ctl"):
		return p.result(0, EIO)
	case flags&^(O_CLOEXEC|O_NONBLOCK|O_NOCTTY|CTL_RESTART) != 0:
		return p.result(0, EINVAL)
	case size > packetMax-remoteHeader:
		return p.result(0, EMSGSIZE)
	case n > ctlFdsMax:
		return p.result(0, EINVAL)
	case p.u32(at+28) > 0 && p.descriptorFree() != nil:
		return p.result(0, EMFILE)
	}

	r := p.ctls.get()

	r.data, r.files = append(r.room[:0], p.span(in, size)...), r.slots[:0]

	for i := range n {
		f, err := p.ctlDescription(int32(p.u32(fds + 4*i)))

		if err != nil {
			p.ctls.put(r)

			return p.result(0, err)
		}

		r.files = append(r.files, f)
	}

	err = p.ctlCall(d, r, flags&CTL_RESTART != 0)

	if err == nil {
		err = p.ctlAnswer(at, r, flags)
	}

	p.ctls.put(r)

	return p.result(0, err)
}

func (p *Process) ctlCall(d *Description, r *Ctl, restarts bool) error {
	_, err := p.job(func(group uint32) (int, error) {
		for {
			cancelled, err := d.object().call(p, d, r, group, true)

			switch {
			case restarts && err == EINTR && cancelled && !p.interrupts(true):
				continue
			case err == errUnserved:
				err = r.unserved()
			}

			return 0, err
		}
	})

	return err
}

func (p *Process) ctlOpened(what []byte, files []*Description, flags uint32) (*Description, []*Description, error) {
	kind, access := binary.LittleEndian.Uint32(what), int(binary.LittleEndian.Uint32(what[4:]))

	if kind == openedFifo {
		st := Stat{Dev: binary.LittleEndian.Uint64(what[8:]), Ino: binary.LittleEndian.Uint64(what[16:]), Mode: binary.LittleEndian.Uint32(what[24:])}
		obj, err := p.openFifo(&st, access&O_ACCMODE|int(flags&O_NONBLOCK))

		if err != nil {
			return nil, files, err
		}

		return opened(obj, access&O_ACCMODE|int(flags&O_NONBLOCK)), files, nil
	}

	if len(files) == 0 {
		return nil, files, EIO
	}

	d, err := p.servedOf(files[0], what)

	if err != nil {
		return nil, files[1:], err
	}

	d.setStatus(int(flags & O_NONBLOCK))

	if kind == openedTerminal && flags&O_NOCTTY == 0 {
		p.acquire(d)
	}

	return d, files[1:], nil
}

func (p *Process) ctlAnswer(at uint32, r *Ctl, flags uint32) error {
	n, data, files := int(r.opened), r.answer, r.got

	if len(data) < n*sizeofOpened {
		dropFiles(files)

		return EIO
	}

	var few [4]*Description

	objs := few[:0]

	for i := range n {
		obj, rest, err := p.ctlOpened(data[i*sizeofOpened:(i+1)*sizeofOpened], files, flags)

		if err != nil {
			dropFiles(objs)
			dropFiles(rest)

			return err
		}

		objs, files = append(objs, obj), rest
	}

	if flags&O_NONBLOCK != 0 {
		for _, d := range files {
			d.addStatus(O_NONBLOCK)
		}
	}

	objs = append(objs, files...)
	data = data[n*sizeofOpened:]

	out, room, fds, slots := p.u32(at+16), p.u32(at+20), p.u32(at+24), p.u32(at+28)

	copy(p.span(out, min(room, uint32(len(data)))), data)
	p.put32(at+20, uint32(len(data)))
	p.put32(at+28, uint32(len(objs)))

	for i, d := range objs {
		if uint32(i) >= slots {
			d.release()

			continue
		}

		fd, err := p.installDesc(d, 0, flags&O_CLOEXEC != 0)

		if err != nil {
			dropFiles(objs[i+1:])

			return err
		}

		p.put32(fds+4*uint32(i), uint32(fd))
	}

	return nil
}

func (p *Process) libcFdid(fd, at uint32) uint32 {
	o, err := p.description(fd)

	if err != nil {
		return p.result(0, err)
	}

	p.put64(at, o.object().objectID())

	return 0
}

func (p *Process) libcFuniqid(fd, buf, n uint32) uint32 {
	d, err := p.description(fd)

	if err != nil {
		return p.result(0, err)
	}

	var st Stat

	id, err := p.fileUniqid(d, &st)

	switch {
	case err != nil:
		return p.result(0, err)
	case uint32(len(id)) > n:
		return p.result(0, ERANGE)
	}

	copy(p.span(buf, uint32(len(id))), id)

	return uint32(len(id))
}

func (p *Process) libcFchroot(fd uint32) uint32 {
	d, err := p.description(fd)

	if err != nil {
		return p.result(0, err)
	}

	var st Stat

	switch err := statFile(p, d, &st); {
	case err != nil:
		return p.result(0, err)
	case st.Mode&S_IFMT != S_IFDIR:
		return p.result(0, ENOTDIR)
	}

	d.hold()
	p.root.release()
	p.root = d

	return p.result(0, nil)
}

func (p *Process) libcFchdir(fd uint32) uint32 {
	return p.result(0, p.fchdir(fd))
}

func (p *Process) fchdir(fd uint32) error {
	d, err := p.description(fd)

	if err != nil {
		return err
	}

	d.hold()

	var st Stat

	if err := statFile(p, d, &st); err != nil || st.Mode&S_IFMT != S_IFDIR || !p.permits(&st, 1) {
		d.release()

		switch {
		case err != nil:
		case st.Mode&S_IFMT != S_IFDIR:
			err = ENOTDIR
		default:
			err = EACCES
		}

		return err
	}

	p.setCwd(d)

	return nil
}

func (p *Process) libcFstatfs(fd, at uint32) uint32 {
	n, err := p.description(fd)

	if err != nil {
		return p.result(0, err)
	}

	var st Statfs

	if err := p.request(n, &FileStatfs{st: &st}); err != nil {
		return p.result(0, err)
	}

	p.putStatfsOf(at, &st)

	return p.result(0, nil)
}

func (p *Process) libcAcct(path uint32) uint32 {
	return p.result(0, EPERM)
}

func (p *Process) openFifo(st *Stat, flags int) (Object, error) {
	access := flags & O_ACCMODE
	reads, writes := access != O_WRONLY, access != O_RDONLY
	nonblock := flags&O_NONBLOCK != 0
	key := FileKey{st.Dev, st.Ino}
	k := p.k

	k.mu.Lock()

	pp := k.fifos[key]

	if pp == nil {
		pp = newPipe()
		pp.name = &FifoName{k: k, key: key, mode: st.Mode}

		k.fifos[key] = pp
	}

	if writes && !reads && nonblock {
		pp.mu.Lock()

		alone, empty := pp.readers == 0, pp.readers == 0 && pp.writers == 0

		pp.mu.Unlock()

		if alone {
			if empty {
				delete(k.fifos, key)
			}

			k.mu.Unlock()

			return nil, ENXIO
		}
	}

	readerOpens, writerOpens := pp.join(reads, writes)

	k.mu.Unlock()

	if nonblock || reads && writes {
		return pp, nil
	}

	err := pp.meet(p, reads, readerOpens, writerOpens)

	if err != nil {
		pp.quit(reads, writes)

		return nil, err
	}

	return pp, nil
}

func (p *Process) pipe(at, flags uint32) uint32 {
	if flags&^(O_CLOEXEC|O_NONBLOCK) != 0 {
		return p.result(0, EINVAL)
	}

	pp := newPipe()

	pp.readers, pp.writers = 1, 1

	cloexec := flags&O_CLOEXEC != 0

	var fds [2]int

	for i, access := range [2]int{O_RDONLY, O_WRONLY} {
		fd, err := p.installDesc(opened(pp, access|int(flags&O_NONBLOCK)), 0, cloexec)

		if err != nil {
			if i == 1 {
				p.closeFd(fds[0])
			} else {
				pp.quit(false, true)
			}

			return p.result(0, err)
		}

		fds[i] = fd
	}

	p.put32(at, uint32(fds[0]))
	p.put32(at+4, uint32(fds[1]))

	return p.result(0, nil)
}

func (p *Process) libcMemfile(at, n, flags uint32) uint32 {
	mode := int(flags & O_ACCMODE)

	if flags&^(O_ACCMODE|O_CLOEXEC) != 0 || mode == O_ACCMODE {
		return p.result(0, EINVAL)
	}

	i := p.inst

	if i.memory == nil || uint64(at)+uint64(n) > i.memory.pages*pageSize {
		return p.result(0, EFAULT)
	}

	fd, err := p.installDesc(opened(newMemfd(i.memory, int64(at), int64(n)), mode), 0, flags&O_CLOEXEC != 0)

	if err != nil {
		return p.result(0, err)
	}

	return p.result(fd, nil)
}

func (p *Process) libcSubfile(fd uint32, off uint64, n, stat, statSize, statfs, statfsSize uint32) uint32 {
	base, err := p.description(fd)

	if err != nil {
		return p.result(0, err)
	}

	var st Stat
	var sfs Statfs

	said := p.span(stat, statSize)

	switch {
	case int64(off) < 0 || off+uint64(n) < off || statSize > remoteStat+uniqidMax || statfsSize != remoteStatfs:
		return p.result(0, EINVAL)
	case decodeStat(said, &st) != nil || decodeStatfs(p.span(statfs, statfsSize), &sfs) != nil || st.Mode&S_IFMT != S_IFREG:
		return p.result(0, EINVAL)
	}

	var id []byte

	if len(said) > remoteStat {
		id = bytes.Clone(said[remoteStat:])
	}

	st.Size = int64(n)

	file, err := p.installDesc(opened(newSubFile(base, int64(off), int64(n), st, id, sfs), O_RDONLY), 0, true)

	return p.result(file, err)
}

func (p *Process) libcSocketpair(domain, kind, protocol, at uint32) uint32 {
	if domain != AF_UNIX {
		return p.result(0, EOPNOTSUPP)
	}

	if kind&^(sockTypeMask|SOCK_NONBLOCK|SOCK_CLOEXEC) != 0 {
		return p.result(0, EINVAL)
	}

	if protocol != 0 {
		return p.result(0, EPROTONOSUPPORT)
	}

	base := int(kind & sockTypeMask)

	switch base {
	case SOCK_STREAM, SOCK_DGRAM, SOCK_SEQPACKET:
	case SOCK_RAW:
		base = SOCK_DGRAM
	default:
		return p.result(0, ESOCKTNOSUPPORT)
	}

	a, b := newPairOf(base)
	nonblock, cloexec := kind&SOCK_NONBLOCK != 0, kind&SOCK_CLOEXEC != 0
	x, err := p.installDesc(opened(a, rdwr(nonblock)), 0, cloexec)

	if err != nil {
		b.closed(nil)

		return p.result(0, err)
	}

	y, err := p.installDesc(opened(b, rdwr(nonblock)), 0, cloexec)

	if err != nil {
		p.closeFd(x)

		return p.result(0, err)
	}

	p.put32(at, uint32(x))
	p.put32(at+4, uint32(y))

	return p.result(0, nil)
}

func (p *Process) socket(fd uint32) (*Description, error) {
	d, err := p.description(fd)

	if err != nil {
		return nil, err
	}

	switch d.object().(type) {
	case *PairEnd, *Answer, *RemoteFD:
		return d, nil
	}

	return nil, ENOTSOCK
}

func (p *Process) libc__kernel_sockrecv(fd, iov, count, flags, x uint32) uint32 {
	d, err := p.socket(fd)

	if err != nil {
		return p.result(0, err)
	}

	var (
		spans   [][]byte
		base, n uint32
	)

	if count == 1 {
		table := p.span(iov, 8)
		base, n = binary.LittleEndian.Uint32(table), binary.LittleEndian.Uint32(table[4:])
		p.span(base, n)

		if pe, ok := d.object().(*PairEnd); ok && pe.shared.kind != SOCK_STREAM {
			return p.pairRecvOne(d, pe, base, n, flags, x)
		}
	} else {
		spans, err = p.ioSpans(iov, count)

		if err != nil {
			return p.result(0, err)
		}
	}

	r := p.reads.get()

	defer p.reads.put(r)

	var buf []byte

	if count == 1 {
		r.n, r.mode, r.sock, r.flags = int(n), d.mode(), true, flags
	} else {
		r.n, r.mode, r.sock, r.flags = totalLength(spans), d.mode(), true, flags
	}

	if x != 0 {
		r.room = p.u32(x + 24)
	}

	if count == 1 {
		r.into = p.memory(base, n, O_WRONLY)
	} else {
		buf = make([]byte, r.n)
		r.into = bytesFile(buf)
	}

	err = p.fileCall(d, r, p.group())

	if count == 1 {
		p.memoryDone(r.into)
	} else if err == nil {
		scatterInto(spans, buf[:min(r.count, r.n)])
	}

	if err != nil {
		return p.result(0, err)
	}

	out, put := r.out, uint32(0)

	if x == 0 {
		dropFiles(r.files)
	} else {
		addr, room, fds, slots := p.u32(x), p.u32(x+4), p.u32(x+8), p.u32(x+12)

		if addr != 0 {
			copy(p.span(addr, min(room, uint32(len(r.addr)))), r.addr)
		}

		for _, f := range r.files {
			if put >= slots {
				f.release()

				out |= MSG_CTRUNC

				continue
			}

			got, err := p.installDesc(f, 0, flags&MSG_CMSG_CLOEXEC != 0)

			if err != nil {
				out |= MSG_CTRUNC

				continue
			}

			p.put32(fds+4*put, uint32(got))
			put++
		}

		// The control comes as the server made it, as much of it as there
		// is room for.
		control, took := p.u32(x+20), min(r.room, uint32(len(r.control)))

		if took > 0 {
			copy(p.span(control, took), r.control)
		}

		if took < uint32(len(r.control)) {
			out |= MSG_CTRUNC
		}

		p.put32(x+4, uint32(len(r.addr)))
		p.put32(x+12, put)
		p.put32(x+16, out)
		p.put32(x+24, took)
	}

	p.packetDone(r.pk)

	return p.result(r.count, nil)
}

func (p *Process) pairRecvOne(d *Description, pe *PairEnd, base, n, flags, x uint32) uint32 {
	pk, err := pe.take(p, (flags|d.dontwait())&MSG_DONTWAIT != 0, flags&MSG_PEEK != 0)

	if err != nil {
		return p.result(0, err)
	}

	var (
		copied int
		out    uint32
		files  []*Description
	)

	if pk != nil {
		dst := p.span(base, n)
		copied = copy(dst, pk.data)

		if copied < len(pk.data) {
			out |= MSG_TRUNC
		}

		if flags&MSG_TRUNC != 0 {
			copied = len(pk.data)
		}

		if flags&MSG_PEEK == 0 {
			files = pk.files
		}
	}

	if x == 0 {
		dropFiles(files)
	} else {
		xb := p.span(x, 28)
		fds, slots := binary.LittleEndian.Uint32(xb[8:]), binary.LittleEndian.Uint32(xb[12:])
		put := uint32(0)

		for _, f := range files {
			if put >= slots {
				f.release()

				out |= MSG_CTRUNC

				continue
			}

			got, err := p.installDesc(f, 0, flags&MSG_CMSG_CLOEXEC != 0)

			if err != nil {
				out |= MSG_CTRUNC

				continue
			}

			p.put32(fds+4*put, uint32(got))
			put++
		}

		xb = p.span(x, 28)
		binary.LittleEndian.PutUint32(xb[4:], 0)
		binary.LittleEndian.PutUint32(xb[12:], put)
		binary.LittleEndian.PutUint32(xb[16:], out)
		binary.LittleEndian.PutUint32(xb[24:], 0)
	}

	if pk != nil && flags&MSG_PEEK == 0 {
		p.packetDone(pk)
	}

	return p.result(copied, nil)
}

func (p *Process) answerSend(a *Answer, iov, count, x uint32) uint32 {
	var (
		fbuf  [rightsMax]*Description
		files []*Description
	)

	if x != 0 {
		xb := p.span(x, 28)
		addr, an := binary.LittleEndian.Uint32(xb), binary.LittleEndian.Uint32(xb[4:])
		fds, slots := binary.LittleEndian.Uint32(xb[8:]), binary.LittleEndian.Uint32(xb[12:])
		control, size := binary.LittleEndian.Uint32(xb[20:]), binary.LittleEndian.Uint32(xb[24:])

		if slots > rightsMax {
			return p.result(0, EINVAL)
		}

		if size > controlMax {
			return p.result(0, ENOBUFS)
		}

		if addr != 0 && an <= sizeofSockaddrStorage {
			p.span(addr, an)

			if an > 0 {
				return p.result(0, EISCONN)
			}
		}

		if size > 0 {
			p.span(control, size)

			return p.result(0, EINVAL)
		}

		if slots > 0 {
			files = fbuf[:0]

			for i := range slots {
				f, err := p.description(p.u32(fds + 4*i))

				if err != nil {
					return p.result(0, err)
				}

				files = append(files, f)
			}
		}
	}

	pk := p.packet()

	if count == 1 {
		table := p.span(iov, 8)
		base, n := binary.LittleEndian.Uint32(table), binary.LittleEndian.Uint32(table[4:])
		src := p.span(base, n)

		if int(n) > cap(pk.data) {
			pk.data = make([]byte, n)
		} else {
			pk.data = pk.data[:n]
		}

		copy(pk.data, src)
	} else {
		data, err := p.gatherIn(pk.data[:cap(pk.data)], iov, count, math.MaxInt)

		if err != nil {
			p.packetDone(pk)

			return p.result(0, err)
		}

		pk.data = data
	}

	n, kept, err := a.put(pk, files)

	if !kept {
		p.packetDone(pk)
	}

	return p.result(n, err)
}

func (p *Process) libc__kernel_socksend(fd, iov, count, flags, x uint32) uint32 {
	d, err := p.socket(fd)

	if err != nil {
		return p.result(0, err)
	}

	obj := d.object()

	if a, ok := obj.(*Answer); ok {
		return p.answerSend(a, iov, count, x)
	}

	r := p.writes.get()

	defer p.writes.put(r)

	if x != 0 {
		addr, n, fds, slots := p.u32(x), p.u32(x+4), p.u32(x+8), p.u32(x+12)
		control, size := p.u32(x+20), p.u32(x+24)

		if slots > rightsMax {
			return p.result(0, EINVAL)
		}

		if size > controlMax {
			return p.result(0, ENOBUFS)
		}

		if addr != 0 && n <= sizeofSockaddrStorage {
			r.to = slices.Clone(p.span(addr, n))
		}

		if size > 0 {
			r.control = slices.Clone(p.span(control, size))
		}

		for i := range slots {
			f, err := p.description(p.u32(fds + 4*i))

			if err != nil {
				return p.result(0, err)
			}

			r.files = append(r.files, f)
		}
	}

	var windowed bool

	if count == 1 {
		table := p.span(iov, 8)
		base, n := binary.LittleEndian.Uint32(table), binary.LittleEndian.Uint32(table[4:])

		if _, isPair := obj.(*PairEnd); isPair {
			src := p.span(base, n)
			pk := p.packet()

			if int(n) > cap(pk.data) {
				pk.data = make([]byte, n)
			} else {
				pk.data = pk.data[:n]
			}

			copy(pk.data, src)
			r.n, r.pk = int(n), pk
		} else {
			r.from, r.n, windowed = p.memory(base, n, O_RDONLY), int(n), true
		}
	} else {
		pk := p.packet()
		data, err := p.gatherIn(pk.data[:cap(pk.data)], iov, count, math.MaxInt)

		if err != nil {
			p.packetDone(pk)

			return p.result(0, err)
		}

		// The packet is the write's bytes: an end of a pair and an answer
		// take it, and a served socket makes a file of it (FileWrite.ser).
		pk.data = data
		r.n, r.pk = len(data), pk
	}

	r.mode, r.sock, r.flags = d.mode(), true, flags
	err = p.fileCall(d, r, p.group())

	if windowed {
		p.memoryDone(r.from)
	}

	return p.result(r.count, err)
}

// packet is a packet for the process to fill, one it kept (packetDone)
// with the room of its bytes and of its descriptors, or a new one.
func (p *Process) packet() *Packet {
	k := len(p.packets)

	if k == 0 {
		return &Packet{}
	}

	pk := p.packets[k-1]

	p.packets = p.packets[:k-1]

	return pk
}

// packetDone keeps a packet the process is done with, whose bytes and
// descriptors nothing else has, for its next: a packet goes from who
// fills it to who reads it, a request's to its server and an answer's
// back to who asked.
func (p *Process) packetDone(pk *Packet) {
	if pk == nil || len(p.packets) >= packetsKept {
		return
	}

	data, files := pk.data[:0], pk.files[:0]

	clear(files[:cap(files)])

	if cap(data) > packetRoomKept {
		data = nil
	}

	*pk = Packet{data: data, files: files}
	p.packets = append(p.packets, pk)
}

func (p *Process) libcEpoll_create(size uint32) uint32 {
	if int32(size) <= 0 {
		return p.result(0, EINVAL)
	}

	return p.result(p.install(newEpoll(), 0, false))
}

func (p *Process) libcEpoll_create1(flags uint32) uint32 {
	if flags&^O_CLOEXEC != 0 {
		return p.result(0, EINVAL)
	}

	return p.result(p.install(newEpoll(), 0, flags&O_CLOEXEC != 0))
}

func (p *Process) libcEpoll_ctl(epfd, op, fd, at uint32) uint32 {
	ep, err := p.description(epfd)

	if err != nil {
		return p.result(0, err)
	}

	d, err := p.description(fd)

	if err != nil {
		return p.result(0, err)
	}

	if fd == epfd {
		return p.result(0, EINVAL)
	}

	var events uint32
	var data uint64

	if op != EPOLL_CTL_DEL {
		if at == 0 {
			return p.result(0, EFAULT)
		}

		b := p.span(at, sizeofEpollEvent)

		events, data = binary.LittleEndian.Uint32(b), binary.LittleEndian.Uint64(b[8:])
	}

	return p.result(0, p.epollCtl(ep, op, EpollKey{fd, d}, events, data))
}

func (p *Process) epollWait(epfd, at, max uint32, timeout int, handoff *Process) (int, error) {
	if int32(max) <= 0 || max > epollMaxEvents {
		if handoff != nil {
			handoff.ring()
		}

		return 0, EINVAL
	}

	d, err := p.description(epfd)

	if err != nil {
		if handoff != nil {
			handoff.ring()
		}

		return 0, err
	}

	ep, ok := d.object().(*Epoll)

	if !ok {
		if handoff != nil {
			handoff.ring()
		}

		return 0, EINVAL
	}

	return ep.epollWaitAt(p, handoff, at, int(max), deadline(timeout))
}

func (p *Process) libcEpoll_wait(epfd, at, max, timeout uint32) uint32 {
	return p.result(p.epollWait(epfd, at, max, int(int32(timeout)), nil))
}

func (p *Process) libcEpoll_pwait(epfd, at, max, timeout, mask uint32) uint32 {
	if mask == 0 {
		return p.result(p.epollWait(epfd, at, max, int(int32(timeout)), nil))
	}

	old := p.setMask(p.u64(mask))
	n, err := p.epollWait(epfd, at, max, int(int32(timeout)), nil)

	if err == EINTR {
		p.handleSignals()
	}

	p.setMask(old)

	return p.result(n, err)
}

func (p *Process) libcEpoll_reply_wait(epfd, replyFd, at, max, timeout, mask uint32) uint32 {
	var handoff *Process

	if int32(replyFd) >= 0 {
		p.closeFdHandoff(int(int32(replyFd)), &handoff)
	}

	if mask == 0 {
		return p.result(p.epollWait(epfd, at, max, int(int32(timeout)), handoff))
	}

	old := p.setMask(p.u64(mask))
	n, err := p.epollWait(epfd, at, max, int(int32(timeout)), handoff)

	if err == EINTR {
		p.handleSignals()
	}

	p.setMask(old)

	return p.result(n, err)
}

func (p *Process) opened(pk *Packet) (*Description, bool, error) {
	f := pk.files[0]

	if len(pk.data) == 0 {
		return f, false, nil
	}

	if len(pk.data) != sizeofOpened {
		f.release()

		return nil, false, EIO
	}

	d, err := p.servedOf(f, pk.data)

	return d, err == nil && binary.LittleEndian.Uint32(pk.data) == openedTerminal, err
}

func (p *Process) servedOf(end *Description, b []byte) (*Description, error) {
	d, err := served(p, binary.LittleEndian.Uint32(b), int(binary.LittleEndian.Uint32(b[4:])), binary.LittleEndian.Uint64(b[8:]),
		binary.LittleEndian.Uint64(b[16:]), binary.LittleEndian.Uint32(b[24:]), end)

	if err != nil {
		end.release()

		return nil, EIO
	}

	return d, nil
}

func (p *Process) head(data []byte, op, arg, group uint32) {
	binary.LittleEndian.PutUint32(data, op)
	binary.LittleEndian.PutUint32(data[4:], arg)
	binary.LittleEndian.PutUint32(data[8:], p.cred.euid())
	binary.LittleEndian.PutUint32(data[12:], p.cred.egid())
	binary.LittleEndian.PutUint32(data[16:], group)
	binary.LittleEndian.PutUint32(data[20:], uint32(p.sid.Load()))
}

func (p *Process) permits(st *Stat, want uint32) bool {
	if p.cred.privileged() {
		return want&1 == 0 || st.Mode&S_IFMT == S_IFDIR || st.Mode&0o111 != 0
	}

	bits := st.Mode

	switch {
	case p.cred.euid() == st.Uid:
		bits >>= 6
	case p.cred.inGroup(st.Gid):
		bits >>= 3
	}

	return bits&want == want
}

func (p *Process) sameTerminal(a, b *Description) bool {
	return p.device(a) == p.device(b)
}

func (p *Process) isCtty(d *Description) bool {
	p.k.mu.Lock()

	c := p.k.cttys[p.sid.Load()]

	p.k.mu.Unlock()

	return c != nil && p.sameTerminal(c, d)
}

func (p *Process) acquire(t *Description) {
	p.k.mu.Lock()

	_, has := p.k.cttys[p.sid.Load()]
	leads := p.sid.Load() == p.pid

	p.k.mu.Unlock()

	if leads && !has {
		p.controls(t)
	}
}

func (p *Process) shrugs(sig int) bool {
	p.sig.mu.Lock()

	defer p.sig.mu.Unlock()

	return p.sig.actions[sig].handler == SIG_IGN || p.sig.blocked&sigBit(sig) != 0
}

func (p *Process) group() uint32 {
	return uint32(p.pgid.Load())
}

func (p *Process) background(sig int) (bool, error) {
	if p.shrugs(sig) {
		if sig == SIGTTIN {
			return false, EIO
		}

		return true, nil
	}

	pgid := p.pgid.Load()

	if p.k.orphaned(pgid) {
		return false, EIO
	}

	p.k.signalGroup(pgid, sig)

	if !p.interrupted() {
		return false, EINTR
	}

	return false, nil
}

func (p *Process) leaveSession(going bool) {
	p.k.mu.Lock()

	t := p.k.cttys[p.sid.Load()]
	leads := p.sid.Load() == p.pid

	if leads && t != nil {
		delete(p.k.cttys, p.sid.Load())
	}

	p.k.mu.Unlock()

	if !leads || t == nil {
		return
	}

	how := uint32(cttyDropped)

	if going {
		how = cttyGone
	}

	p.ttyControl(t, how)
	t.release()
}

func (p *Process) controls(t *Description) error {
	p.k.mu.Lock()

	sid := p.sid.Load()
	leads := sid == p.pid
	c := p.k.cttys[sid]

	p.k.mu.Unlock()

	switch {
	case leads && c != nil && p.sameTerminal(c, t):
		return nil
	case !leads || c != nil:
		return EPERM
	}

	if err := p.ttyControl(t, cttyTake); err != nil {
		return err
	}

	t.hold()
	p.k.mu.Lock()
	p.k.cttys[sid] = t
	p.k.mu.Unlock()

	return nil
}

func (p *Process) notty(d *Description) error {
	if !p.isCtty(d) {
		return ENOTTY
	}

	p.leaveSession(false)

	return nil
}

func (p *Process) putTimespec(at uint32, d time.Duration) {
	p.put64(at, uint64(d/time.Second))
	p.put32(at+8, uint32(d%time.Second))
}

func (p *Process) timespec(at uint32) (time.Duration, error) {
	sec, nsec := int64(p.u64(at)), int64(int32(p.u32(at+8)))

	if sec < 0 || nsec < 0 || nsec >= 1e9 {
		return 0, EINVAL
	}

	return time.Duration(min(sec, 1<<33))*time.Second + time.Duration(nsec), nil
}

func (p *Process) timeval(at uint32) (time.Duration, error) {
	sec, usec := int64(p.u64(at)), int64(p.u64(at+8))

	if sec < 0 || usec < 0 || usec >= 1e6 {
		return 0, EINVAL
	}

	return time.Duration(min(sec, 1<<33))*time.Second + time.Duration(usec)*time.Microsecond, nil
}

func (p *Process) putTimeval(at uint32, d time.Duration) {
	p.put64(at, uint64(d/time.Second))
	p.put64(at+8, uint64(d%time.Second/time.Microsecond))
}

type Itimer struct {
	epoch    uint64
	timer    *time.Timer
	end      time.Time
	interval time.Duration
}

func (t *Itimer) left() time.Duration {
	if t.timer == nil {
		return 0
	}

	return max(time.Until(t.end), time.Microsecond)
}

func (p *Process) setTimer(which int, value, interval time.Duration) (time.Duration, time.Duration) {
	t := &p.timers[which]
	left, every := t.left(), t.interval

	if t.timer != nil {
		t.timer.Stop()
	}

	t.epoch++
	t.timer, t.interval = nil, 0

	if value > 0 {
		t.interval = interval
		p.armTimer(which, time.Now().Add(value))
	}

	return left, every
}

func (p *Process) armTimer(which int, end time.Time) {
	t := &p.timers[which]

	t.end = end

	epoch := t.epoch
	e := &Event{kind: eventTimer, run: func(p *Process) { p.timerDue(which, epoch) }}

	t.timer = time.AfterFunc(time.Until(end), func() {
		p.post(e)
		p.nudge()
	})
}

func (p *Process) timerDue(which int, epoch uint64) {
	t := &p.timers[which]

	if epoch != t.epoch {
		return
	}

	t.epoch++

	if t.interval > 0 {
		end := t.end.Add(t.interval)

		if now := time.Now(); end.Before(now) {
			end = now.Add(t.interval)
		}

		p.armTimer(which, end)
	} else {
		t.timer = nil
	}

	p.sendSelf(itimerSignals[which])
}

func (p *Process) stopTimers() {
	for _, t := range p.posixTimers {
		p.disarmPosix(t)
	}

	p.posixTimers = nil

	for i := range p.timers {
		t := &p.timers[i]

		if t.timer != nil {
			t.timer.Stop()
		}

		t.epoch++
		t.timer = nil
	}
}

func (p *Process) libcClock_getres(clock, res uint32) uint32 {
	host, ok := p.hostClock(clock)

	if !ok {
		return p.result(0, EINVAL)
	}

	var t syscall.Timespec
	syscall.Syscall(syscall.SYS_CLOCK_GETRES, host, uintptr(unsafe.Pointer(&t)), 0)

	if res != 0 {
		p.put64(res, uint64(t.Sec))
		p.put32(res+8, uint32(t.Nsec))
	}

	return p.result(0, nil)
}

func (p *Process) libcClock_nanosleep(clock, flags, req, rem uint32) uint32 {
	switch clock {
	case CLOCK_REALTIME, CLOCK_MONOTONIC, CLOCK_BOOTTIME:
	case CLOCK_PROCESS_CPUTIME_ID:
		return uint32(ENOTSUP)
	default:
		return uint32(EINVAL)
	}

	d, err := p.timespec(req)

	if err != nil {
		return uint32(EINVAL)
	}

	if flags&TIMER_ABSTIME != 0 {
		d -= clockGettime(hostClocks[clock])
	}

	left := p.sleep(d)

	if left > 0 {
		if rem != 0 && flags&TIMER_ABSTIME == 0 {
			p.putTimespec(rem, left)
		}

		return uint32(EINTR)
	}

	return 0
}

func (p *Process) libcSetitimer(which, value, old uint32) uint32 {
	if which > ITIMER_PROF {
		return p.result(0, EINVAL)
	}

	interval, err := p.timeval(value)

	if err != nil {
		return p.result(0, err)
	}

	v, err := p.timeval(value + 16)

	if err != nil {
		return p.result(0, err)
	}

	left, every := p.setTimer(int(which), v, interval)

	if old != 0 {
		p.putTimeval(old, every)
		p.putTimeval(old+16, left)
	}

	return p.result(0, nil)
}

func (p *Process) libcGetitimer(which, at uint32) uint32 {
	if which > ITIMER_PROF {
		return p.result(0, EINVAL)
	}

	t := &p.timers[which]
	left, every := t.left(), t.interval

	p.putTimeval(at, every)
	p.putTimeval(at+16, left)

	return p.result(0, nil)
}

func (p *Process) libcTimes(at uint32) uint64 {
	var t syscall.Tms

	ticks, err := syscall.Times(&t)

	if err != nil {
		return p.result64(0, hostErrno(err))
	}

	if at != 0 {
		for i, v := range []int64{t.Utime, t.Stime, t.Cutime, t.Cstime} {
			p.put64(at+uint32(8*i), uint64(v))
		}
	}

	return p.result64(int64(ticks), nil)
}

func (p *Process) libcClock_gettime(clock, ts uint32) uint32 {
	t, err := p.clockNow(clock)

	if err != nil {
		return p.result(0, err)
	}

	p.put64(ts, uint64(t/1e9))
	p.put32(ts+8, uint32(t%1e9))

	return p.result(0, nil)
}

func (p *Process) hostClock(clock uint32) (uintptr, bool) {
	if host, ok := hostClock(clock); ok {
		return host, true
	}

	id := int32(clock)

	if id >= 0 || id&3 == 3 {
		return 0, false
	}

	pid := ^(id >> 3)

	if id&4 != 0 {
		return unix.CLOCK_PROCESS_CPUTIME_ID, pid == p.pid
	}

	if _, err := p.process(pid); err != nil {
		return 0, false
	}

	return unix.CLOCK_PROCESS_CPUTIME_ID, true
}

func (p *Process) libcClock_getcpuclockid(pid, out uint32) uint32 {
	if _, err := p.process(int32(pid)); err != nil {
		return uint32(ESRCH)
	}

	p.put32(out, uint32((-int32(pid)-1)*8+2))

	return 0
}

func (p *Process) clockNow(clock uint32) (int64, error) {
	host, ok := p.hostClock(clock)

	if !ok {
		return 0, EINVAL
	}

	return int64(clockGettime(host)), nil
}

func (p *Process) libcNanosleep(req, rem uint32) uint32 {
	d, err := p.timespec(req)

	if err != nil {
		return p.result(0, err)
	}

	left := p.sleep(d)

	if left > 0 {
		if rem != 0 {
			p.put64(rem, uint64(left/time.Second))
			p.put32(rem+8, uint32(left%time.Second/time.Nanosecond))
		}

		return p.result(0, EINTR)
	}

	return p.result(0, nil)
}

func (p *Process) sleep(d time.Duration) time.Duration {
	end := time.Now().Add(d)

	for {
		left := time.Until(end)

		if left <= 0 {
			return 0
		}

		ms := min(left.Milliseconds()+1, 1<<30)

		if p.idle(int(ms), false) != nil {
			return max(time.Until(end), 0)
		}
	}
}

func (p *Process) libcClock_settime(clock, ts uint32) uint32 {
	return p.result(0, EPERM)
}

func (p *Process) libcSettimeofday(tv, tz uint32) uint32 {
	return p.result(0, EPERM)
}

func (p *Process) libcAdjtime(delta, old uint32) uint32 {
	return p.result(0, EPERM)
}

func (p *Process) pathconf(name uint32) uint32 {
	if name >= uint32(len(pathconfValues)) {
		return p.result(0, EINVAL)
	}

	return p.result(int(pathconfValues[name]), nil)
}

func (p *Process) sysinfo(at uint32) error {
	var si syscall.Sysinfo_t

	if err := syscall.Sysinfo(&si); err != nil {
		return hostErrno(err)
	}

	sizes := []uint64{si.Totalram, si.Freeram, si.Sharedram, si.Bufferram, si.Totalswap, si.Freeswap, si.Totalhigh, si.Freehigh}
	unit := uint64(max(si.Unit, 1))
	scale := unit

	for _, s := range sizes {
		for s*unit/scale > math.MaxUint32 {
			scale *= 2
		}
	}

	b := p.span(at, sizeofSysinfo)

	clear(b)
	p.put32(at, uint32(min(uint64(si.Uptime), math.MaxUint32)))

	for i, l := range si.Loads {
		p.put32(at+4+4*uint32(i), uint32(l))
	}

	for i, s := range sizes[:6] {
		p.put32(at+16+4*uint32(i), uint32(s*unit/scale))
	}

	p.put16(at+40, uint16(min(len(p.k.processes(func(*Process) bool { return true })), math.MaxUint16)))
	p.put32(at+44, uint32(sizes[6]*unit/scale))
	p.put32(at+48, uint32(sizes[7]*unit/scale))
	p.put32(at+52, uint32(scale))

	return nil
}

func pages(free bool) int {
	var si syscall.Sysinfo_t

	if syscall.Sysinfo(&si) != nil {
		return -1
	}

	n := si.Totalram

	if free {
		n = si.Freeram
	}

	return int(min(n*uint64(max(si.Unit, 1))/4096, math.MaxInt32))
}

func (p *Process) putRusage(at uint32, ru *syscall.Rusage) {
	clear(p.span(at, 88))

	if ru == nil {
		return
	}

	p.putTimeval(at, time.Duration(ru.Utime.Nano()))
	p.putTimeval(at+16, time.Duration(ru.Stime.Nano()))

	for i, v := range []int64{ru.Maxrss, ru.Ixrss, ru.Idrss, ru.Isrss, ru.Minflt, ru.Majflt, ru.Nswap, ru.Inblock, ru.Oublock, ru.Msgsnd,
		ru.Msgrcv, ru.Nsignals, ru.Nvcsw, ru.Nivcsw} {
		p.put32(at+32+4*uint32(i), uint32(min(v, math.MaxInt32)))
	}
}

func (p *Process) limitOf(q *Process, res, set, old uint32) error {
	if res >= RLIM_NLIMITS {
		return EINVAL
	}

	var l *Rlimit

	if set != 0 {
		l = &Rlimit{p.u64(set), p.u64(set + 8)}
	}

	cur, err := p.limit(q, res, l)

	if err == nil && old != 0 {
		p.put64(old, cur.cur)
		p.put64(old+8, cur.max)
	}

	return err
}

func (p *Process) limit(q *Process, res uint32, set *Rlimit) (Rlimit, error) {
	p.k.mu.Lock()

	defer p.k.mu.Unlock()

	cur := q.limits[res]

	if set != nil {
		if set.cur > set.max {
			return cur, EINVAL
		}

		if set.max > cur.max && !p.cred.privileged() {
			return cur, EPERM
		}

		q.limits[res] = *set
	}

	return cur, nil
}

func (p *Process) libcSysinfo(at uint32) uint32 {
	return p.result(0, p.sysinfo(at))
}

func (p *Process) libcGet_nprocs() uint32 {
	return uint32(runtime.NumCPU())
}

func (p *Process) libcGet_nprocs_conf() uint32 {
	return uint32(runtime.NumCPU())
}

func (p *Process) libcGet_phys_pages() uint32 {
	return uint32(pages(false))
}

func (p *Process) libcGet_avphys_pages() uint32 {
	return uint32(pages(true))
}

func (p *Process) libcGetloadavg(at, n uint32) uint32 {
	switch {
	case n == 0:
		return 0
	case int32(n) < 0:
		return math.MaxUint32
	}

	var si syscall.Sysinfo_t

	if syscall.Sysinfo(&si) != nil {
		return math.MaxUint32
	}

	n = min(n, 3)

	for i := range n {
		p.put64(at+8*i, math.Float64bits(float64(si.Loads[i])/65536))
	}

	return n
}

func (p *Process) libcGetrusage(who, at uint32) uint32 {
	switch int32(who) {
	case 0, 1:
		var ru syscall.Rusage

		if err := syscall.Getrusage(syscall.RUSAGE_SELF, &ru); err != nil {
			return p.result(0, hostErrno(err))
		}

		p.putRusage(at, &ru)
	case -1:
		p.putRusage(at, nil)
	default:
		return p.result(0, EINVAL)
	}

	return p.result(0, nil)
}

func (p *Process) libcGetrlimit(res, at uint32) uint32 {
	return p.result(0, p.limitOf(p, res, 0, at))
}

func (p *Process) libcSetrlimit(res, at uint32) uint32 {
	return p.result(0, p.limitOf(p, res, at, 0))
}

func (p *Process) libcPrlimit(pid, res, set, old uint32) uint32 {
	q, err := p.process(int32(pid))

	if err == nil {
		err = p.limitOf(q, res, set, old)
	}

	return p.result(0, err)
}

func (p *Process) libcGetdtablesize() uint32 {
	p.k.mu.Lock()

	defer p.k.mu.Unlock()

	return uint32(min(p.limits[RLIMIT_NOFILE].cur, math.MaxInt32))
}

func (p *Process) libcFpathconf(fd, name uint32) uint32 {
	if _, err := p.description(fd); err != nil {
		return p.result(0, err)
	}

	return p.pathconf(name)
}

func (p *Process) name() string {
	if p.comm != nil {
		return *p.comm
	}

	if p.image != nil && p.image.argv.count > 0 {
		return truncate(path.Base(string(p.image.argv.first())), 15)
	}

	return ""
}

func (p *Process) prctl(option, va uint32) uint32 {
	arg := p.varArg(va, 0)

	switch option {
	case PR_SET_PDEATHSIG:
		if arg != 0 && !validSignal(arg) {
			return p.result(0, EINVAL)
		}

		p.k.mu.Lock()
		p.pdeathsig = int(arg)
		p.k.mu.Unlock()
	case PR_GET_PDEATHSIG:
		p.k.mu.Lock()

		sig := p.pdeathsig

		p.k.mu.Unlock()
		p.put32(arg, uint32(sig))
	case PR_GET_DUMPABLE:
		return p.result(int(bit(!p.undumpable)), nil)
	case PR_SET_DUMPABLE:
		if arg > 1 {
			return p.result(0, EINVAL)
		}

		p.undumpable = arg == 0
	case PR_SET_NAME:
		name := truncate(string(p.cstr(arg)), 15)

		p.comm = &name
	case PR_GET_NAME:
		b := p.span(arg, 16)

		clear(b)
		copy(b, p.name())
	case PR_SET_NO_NEW_PRIVS:
		if arg != 1 {
			return p.result(0, EINVAL)
		}

		p.noNewPrivs = true
	case PR_GET_NO_NEW_PRIVS:
		return p.result(int(bit(p.noNewPrivs)), nil)
	default:
		return p.result(0, EINVAL)
	}

	return p.result(0, nil)
}

func (p *Process) libcGethostid() uint32 {
	return 0
}

func (p *Process) libcPrctl(option, va uint32) uint32 {
	return p.prctl(option, va)
}

func (p *Process) libcUname(at uint32) uint32 {
	n := &p.k.names

	n.mu.Lock()

	fields := []string{utsSysname, n.host, utsRelease, utsVersion, utsMachine, n.domain}

	n.mu.Unlock()

	b := p.span(at, utsField*uint32(len(fields)))

	clear(b)

	for i, f := range fields {
		copy(b[i*utsField:], f)
	}

	return p.result(0, nil)
}

func (p *Process) libcSethostname(name, n uint32) uint32 {
	return p.result(0, p.setName(&p.k.names.host, name, n))
}

func (p *Process) libcSetdomainname(name, n uint32) uint32 {
	return p.result(0, p.setName(&p.k.names.domain, name, n))
}

func (p *Process) setName(to *string, name, n uint32) error {
	if !p.cred.privileged() {
		return EPERM
	}

	if n >= utsField {
		return EINVAL
	}

	text := string(p.span(name, n))

	p.k.names.mu.Lock()
	*to = text
	p.k.names.mu.Unlock()

	return nil
}

func (p *Process) bounded(at, n uint32) []byte {
	m := p.mem()

	if uint64(at) > uint64(len(m)) {
		oob()
	}

	end := min(uint64(at)+uint64(n), uint64(len(m)))

	return m[at:end]
}

func (p *Process) search(at, n uint32, c byte) (uint32, bool) {
	b := p.bounded(at, n)
	i := bytes.IndexByte(b, c)

	if i < 0 && uint32(len(b)) < n {
		oob()
	}

	read := uint32(i + 1)

	if i < 0 {
		read = n
	}

	if p.inst.memory.shadow != nil {
		p.asanCheck(at, read)
	}

	if i < 0 {
		return 0, false
	}

	return at + uint32(i), true
}

func (p *Process) strnlen(at, n uint32) uint32 {
	end, ok := p.search(at, n, 0)

	if !ok {
		return n
	}

	return end - at
}

func (p *Process) limited(at, n uint32) []byte {
	b := p.bounded(at, n)

	if i := bytes.IndexByte(b, 0); i >= 0 {
		b = b[:i+1]
	} else if uint32(len(b)) < n {
		oob()
	}

	if p.inst.memory.shadow != nil {
		p.asanCheck(at, uint32(len(b)))
	}

	return b
}

func (p *Process) strncmp(a, b, n uint32, fold bool) uint32 {
	x, y := p.limited(a, n), p.limited(b, n)
	m := min(len(x), len(y))

	if !fold {
		return uint32(int32(bytes.Compare(x[:m], y[:m])))
	}

	for i := range m {
		if c, d := lower(x[i]), lower(y[i]); c != d {
			return cmp(int(c), int(d))
		}
	}

	return 0
}

func (p *Process) set(at uint32) [256]bool {
	var s [256]bool

	for _, c := range p.cstr(at) {
		s[c] = true
	}

	return s
}

func (p *Process) spanSet(at, set uint32, reject bool) uint32 {
	in := p.set(set)
	s := p.cstr(at)

	for i, c := range s {
		if in[c] == reject {
			return uint32(i)
		}
	}

	return uint32(len(s))
}

func (p *Process) strstr(h, n uint32, fold bool) uint32 {
	hay, needle := p.cstr(h), p.cstr(n)

	if fold {
		hay, needle = lowerBytes(hay), lowerBytes(needle)
	}

	i := bytes.Index(hay, needle)

	if i < 0 {
		return 0
	}

	return h + uint32(i)
}

func (p *Process) strcpy(d, s uint32) uint32 {
	src := p.cstr(s)
	n := uint32(len(src))

	copy(p.span(d, n+1), p.span(s, n+1))

	return d + n
}

func (p *Process) stpncpy(d, s, n uint32) uint32 {
	l := p.strnlen(s, n)
	dst := p.span(d, n)

	copy(dst, p.span(s, l))
	clear(dst[l:])

	return d + l
}

func (p *Process) strndup(s, n uint32) uint32 {
	l := p.strnlen(s, n)
	at := p.malloc(l + 1)

	if at == 0 {
		p.setErrno(ENOMEM)

		return 0
	}

	copy(p.span(at, l), p.span(s, l))
	p.span(at+l, 1)[0] = 0

	return at
}

func (p *Process) strtok(s, delim uint32, save uint32) (token, next uint32) {
	if s == 0 {
		s = save
	}

	if s == 0 {
		return 0, 0
	}

	s += p.spanSet(s, delim, false)

	if p.u8(s) == 0 {
		return 0, 0
	}

	end := s + p.spanSet(s, delim, true)

	if p.u8(end) == 0 {
		return s, 0
	}

	p.span(end, 1)[0] = 0

	return s, end + 1
}

func (p *Process) libcStrcasecmp(a, b uint32) uint32 {
	return p.strncmp(a, b, ^uint32(0), true)
}

func (p *Process) libcStrchr(s, c uint32) uint32 {
	str := p.cstr(s)

	if byte(c) == 0 {
		return s + uint32(len(str))
	}

	if i := bytes.IndexByte(str, byte(c)); i >= 0 {
		return s + uint32(i)
	}

	return 0
}

func (p *Process) libcStrchrnul(s, c uint32) uint32 {
	str := p.cstr(s)

	if i := bytes.IndexByte(str, byte(c)); i >= 0 && byte(c) != 0 {
		return s + uint32(i)
	}

	return s + uint32(len(str))
}

func (p *Process) libcStrrchr(s, c uint32) uint32 {
	str := p.cstr(s)

	if byte(c) == 0 {
		return s + uint32(len(str))
	}

	if i := bytes.LastIndexByte(str, byte(c)); i >= 0 {
		return s + uint32(i)
	}

	return 0
}

func (p *Process) libcStrncpy(d, s, n uint32) uint32 {
	p.stpncpy(d, s, n)

	return d
}

func (p *Process) libcStrdup(s uint32) uint32 {
	return p.strndup(s, ^uint32(0))
}

func (p *Process) libcStrtok_r(s, delim, save uint32) uint32 {
	token, next := p.strtok(s, delim, p.u32(save))

	p.put32(save, next)

	return token
}

func (p *Process) libcStrsep(at, delim uint32) uint32 {
	s := p.u32(at)

	if s == 0 {
		return 0
	}

	end := s + p.spanSet(s, delim, true)

	if p.u8(end) == 0 {
		p.put32(at, 0)
	} else {
		p.span(end, 1)[0] = 0
		p.put32(at, end+1)
	}

	return s
}

func (p *Process) libcAbs(n uint32) uint32 {
	if int32(n) < 0 {
		return uint32(-int32(n))
	}

	return n
}

func (p *Process) libcMemrchr(s, c, n uint32) uint32 {
	if i := bytes.LastIndexByte(p.span(s, n), byte(c)); i >= 0 {
		return s + uint32(i)
	}

	return 0
}

func (p *Process) libcMemccpy(d, s, c, n uint32) uint32 {
	end, found := p.search(s, n, byte(c))
	l := n

	if found {
		l = end - s + 1
	}

	copy(p.span(d, l), p.span(s, l))

	if found {
		return d + l
	}

	return 0
}

func (p *Process) libcSwab(s, d, n uint32) {
	if int32(n) < 2 {
		return
	}

	n &^= 1

	src, dst := p.span(s, n), p.span(d, n)

	for i := uint32(0); i < n; i += 2 {
		dst[i], dst[i+1] = src[i+1], src[i]
	}
}

func (p *Process) libcStrtok(s, delim uint32) uint32 {
	save := p.staticAt(staticStrtok)
	token, next := p.strtok(s, delim, p.u32(save))

	p.put32(save, next)

	return token
}

func (p *Process) libcFfs(x uint32) uint32 {
	return ffs(uint64(x))
}

func (p *Process) libcFfsl(x uint32) uint32 {
	return ffs(uint64(x))
}

func (p *Process) libcFfsll(x uint64) uint32 {
	return ffs(x)
}

func (p *Process) libcLabs(n uint32) uint32 {
	if int32(n) < 0 {
		return uint32(-int32(n))
	}

	return n
}

func (p *Process) libcLlabs(n uint64) uint64 {
	if int64(n) < 0 {
		return uint64(-int64(n))
	}

	return n
}

func (p *Process) libcDiv(ret, a, b uint32) {
	q, r := divide(int64(int32(a)), int64(int32(b)), math.MinInt32)

	p.put32(ret, uint32(q))
	p.put32(ret+4, uint32(r))
}

func (p *Process) libcLldiv(ret uint32, a, b uint64) {
	q, r := divide(int64(a), int64(b), math.MinInt64)

	p.put64(ret, uint64(q))
	p.put64(ret+8, uint64(r))
}

func (p *Process) libcStrncmp(a, b, n uint32) uint32 {
	return p.strncmp(a, b, n, false)
}

func (p *Process) libcStrncasecmp(a, b, n uint32) uint32 {
	return p.strncmp(a, b, n, true)
}

func (p *Process) libcStrcasestr(h, n uint32) uint32 {
	return p.strstr(h, n, true)
}

func (p *Process) libcStpcpy(d, s uint32) uint32 {
	return p.strcpy(d, s)
}

func (p *Process) libcStpncpy(d, s, n uint32) uint32 {
	return p.stpncpy(d, s, n)
}

func (p *Process) libcStrndup(s, n uint32) uint32 {
	return p.strndup(s, n)
}

func (p *Process) libcMemmem(h, hn, n, nn uint32) uint32 {
	if i := bytes.Index(p.span(h, hn), p.span(n, nn)); i >= 0 {
		return h + uint32(i)
	}

	return 0
}

func (p *Process) libcMempcpy(d, s, n uint32) uint32 {
	copy(p.span(d, n), p.span(s, n))

	return d + n
}

func (p *Process) libcStrnlen(s, n uint32) uint32 {
	return p.strnlen(s, n)
}

func (p *Process) libcStrncat(d, s, n uint32) uint32 {
	end := d + uint32(len(p.cstr(d)))
	l := p.strnlen(s, n)

	copy(p.span(end, l), p.span(s, l))
	p.span(end+l, 1)[0] = 0

	return d
}

func (p *Process) libcStrlcpy(d, s, n uint32) uint32 {
	src := p.cstr(s)

	if n > 0 {
		k := min(uint32(len(src)), n-1)

		copy(p.span(d, k), src[:k])
		p.span(d+k, 1)[0] = 0
	}

	return uint32(len(src))
}

func (p *Process) libcStrlcat(d, s, n uint32) uint32 {
	l := p.strnlen(d, n)
	src := p.cstr(s)

	if l == n {
		return l + uint32(len(src))
	}

	k := min(uint32(len(src)), n-l-1)

	copy(p.span(d+l, k), src[:k])
	p.span(d+l+k, 1)[0] = 0

	return l + uint32(len(src))
}

func (p *Process) libcStrstr(h, n uint32) uint32 {
	return p.strstr(h, n, false)
}

func (p *Process) libcStrpbrk(s, accept uint32) uint32 {
	n := p.spanSet(s, accept, true)

	if p.u8(s+n) == 0 {
		return 0
	}

	return s + n
}

func (p *Process) libcExplicit_bzero(d, n uint32) {
	clear(p.span(d, n))
}

func (p *Process) libcBcopy(s, d, n uint32) {
	copy(p.span(d, n), p.span(s, n))
}

func (p *Process) libcBzero(d, n uint32) {
	clear(p.span(d, n))
}

func (p *Process) libcMemcpy(d, s, n uint32) uint32 {
	copy(p.span(d, n), p.span(s, n))

	return d
}

func (p *Process) libcMemmove(d, s, n uint32) uint32 {
	copy(p.span(d, n), p.span(s, n))

	return d
}

func (p *Process) libcMemset(d, c, n uint32) uint32 {
	b := p.span(d, n)

	for i := range b {
		b[i] = byte(c)
	}

	return d
}

func (p *Process) libcMemcmp(a, b, n uint32) uint32 {
	return uint32(int32(bytes.Compare(p.span(a, n), p.span(b, n))))
}

func (p *Process) libcBcmp(a, b, n uint32) uint32 {
	return p.libcMemcmp(a, b, n)
}

func (p *Process) libcMemchr(s, c, n uint32) uint32 {
	at, found := p.search(s, n, byte(c))

	if !found {
		return 0
	}

	return at
}

func (p *Process) libcStrlen(s uint32) uint32 {
	return uint32(len(p.cstr(s)))
}

func (p *Process) libcStrcpy(d, s uint32) uint32 {
	p.strcpy(d, s)

	return d
}

func (p *Process) libcStrcat(d, s uint32) uint32 {
	p.strcpy(d+uint32(len(p.cstr(d))), s)

	return d
}

func (p *Process) libcStrcmp(a, b uint32) uint32 {
	return uint32(int32(bytes.Compare(p.cstr(a), p.cstr(b))))
}

func (p *Process) libcStrspn(s, set uint32) uint32 {
	return p.spanSet(s, set, false)
}

func (p *Process) libcStrcspn(s, set uint32) uint32 {
	return p.spanSet(s, set, true)
}

func (p *Process) wide(at, n uint32) []byte {
	m := p.mem()
	end := uint64(at) + 4*uint64(n)

	if end > uint64(len(m)) {
		oob()
	}

	return m[at:end]
}

func (p *Process) libcIconv_open(to, from uint32) uint32 {
	c, ok := newIconv(p.str(to), p.str(from))

	if !ok {
		p.setErrno(EINVAL)

		return ^uint32(0)
	}

	if p.iconvs == nil {
		p.iconvs = map[uint32]*Iconv{}
	}

	p.nextIconv++
	p.iconvs[p.nextIconv] = c

	return p.nextIconv
}

func (p *Process) libcIconv(cd, inbuf, inleft, outbuf, outleft uint32) uint32 {
	c, ok := p.iconvs[cd]

	if !ok {
		p.setErrno(EBADF)

		return ^uint32(0)
	}

	var out []byte

	outAt := uint32(0)

	if outbuf != 0 && outleft != 0 {
		if outAt = p.u32(outbuf); outAt != 0 {
			out = p.span(outAt, p.u32(outleft))
		}
	}

	nIn, nOut, count, e := 0, 0, 0, Errno(0)

	if inbuf == 0 || p.u32(inbuf) == 0 {
		nOut, e = c.reset(out, out != nil)
	} else {
		inAt := p.u32(inbuf)

		nIn, nOut, count, e = c.convert(p.span(inAt, p.u32(inleft)), out)

		p.put32(inbuf, inAt+uint32(nIn))
		p.put32(inleft, p.u32(inleft)-uint32(nIn))
	}

	if out != nil {
		p.put32(outbuf, outAt+uint32(nOut))
		p.put32(outleft, p.u32(outleft)-uint32(nOut))
	}

	if e != 0 {
		p.setErrno(e)

		return ^uint32(0)
	}

	return uint32(count)
}

func (p *Process) libcIconv_close(cd uint32) uint32 {
	if _, ok := p.iconvs[cd]; !ok {
		return p.result(0, EBADF)
	}

	delete(p.iconvs, cd)

	return p.result(0, nil)
}

func (p *Process) sized(call string, sizes ...uint32) {
	for k := 0; k+1 < len(sizes); k += 2 {
		if sizes[k] != sizes[k+1] {
			p.crash(fmt.Sprintf("%s: a structure of %d bytes, which this kernel knows of %d", call, sizes[k], sizes[k+1]), SIGSYS)
		}
	}
}

func (p *Process) job(fn func(group uint32) (int, error)) (int, error) {
	free := false

	for {
		group := uint32(0)

		if !free {
			group = p.group()
		}

		n, err := fn(group)
		sig, held := err.(Background)

		if !held {
			return n, err
		}

		if free, err = p.background(int(sig)); err != nil {
			return 0, err
		}
	}
}

func (p *Process) requestOn(o Object, r Request) error {
	_, err := o.call(p, nil, r, p.group(), false)

	if err == errUnserved {
		err = r.unserved()
	}

	return err
}

func (p *Process) request(d *Description, r Request) error {
	_, err := d.object().call(p, d, r, p.group(), false)

	if err == errUnserved {
		err = r.unserved()
	}

	return err
}

func (p *Process) ttyControl(d *Description, how uint32) error {
	return p.request(d, &TtyControl{how: how})
}

func (p *Process) fileCall(d *Description, r Request, group uint32) error {
	for {
		cancelled, err := d.object().call(p, d, r, group, true)

		switch {
		case err == EINTR && cancelled && !p.interrupts(true) && p.interrupted():
			continue
		case err == errUnserved:
			err = r.unserved()
		}

		return err
	}
}

func (p *Process) fileJob(d *Description, r Request) error {
	free := false

	for {
		group := uint32(0)

		if !free {
			group = p.group()
		}

		err := p.fileCall(d, r, group)
		sig, held := err.(Background)

		if !held {
			return err
		}

		if free, err = p.background(int(sig)); err != nil {
			return err
		}
	}
}

func (p *Process) fileRead(d *Description, into *Description, n int, mode IoMode) (int, error) {
	r := p.reads.get()

	r.into, r.n, r.mode = into, n, mode

	err := p.fileJob(d, r)
	count := r.count

	p.reads.put(r)

	return count, err
}

func (p *Process) filePread(d *Description, into *Description, n int, off int64) (int, error) {
	r := p.reads.get()

	r.into, r.n, r.at, r.explicit = into, n, off, true

	err := p.fileCall(d, r, p.group())
	count := r.count

	p.reads.put(r)

	return count, err
}

func (p *Process) fileWrite(d *Description, from *Description, n int, mode IoMode) (int, error) {
	r := p.writes.get()

	r.from, r.n, r.mode = from, n, mode

	err := p.fileJob(d, r)
	count := r.count

	p.writes.put(r)

	return count, err
}

func (p *Process) filePwrite(d *Description, from *Description, n int, off int64) (int, error) {
	r := p.writes.get()

	r.from, r.n, r.at, r.explicit = from, n, off, true

	err := p.fileCall(d, r, p.group())
	count := r.count

	p.writes.put(r)

	return count, err
}

func (p *Process) fileSeek(d *Description, off int64, whence int) (int64, error) {
	r := FileSeek{off: off, whence: whence}
	err := p.request(d, &r)

	return r.pos, err
}

func (p *Process) fileReaddir(d *Description, into *Description, n int) (int, error) {
	r := FileReaddir{into: into, n: n}
	err := p.request(d, &r)

	return r.count, err
}

func (p *Process) fileFlags(d *Description) (int, error) {
	r := FileGetfl{}

	if _, err := d.object().call(p, d, &r, p.group(), false); err != nil && err != errUnserved {
		return 0, err
	}

	return d.status() | r.flags&^(O_ACCMODE|O_PATH|O_NONBLOCK), nil
}

func (p *Process) setFileFlags(d *Description, fl int) error {
	r := FileSetfl{flags: fl}

	if _, err := d.object().call(p, d, &r, p.group(), false); err != nil && err != errUnserved {
		return err
	}

	d.setStatus(fl)

	return nil
}

func (p *Process) fileCopyTo(o, out *Description, from, to int64, n int) (int, error) {
	r := FileCopyTo{out: out, from: from, to: to, n: n}
	err := p.request(o, &r)

	return r.count, err
}

func (p *Process) fileCopyFrom(o, in *Description, from, to int64, n int) (int, error) {
	r := FileCopyFrom{in: in, from: from, to: to, n: n}
	err := p.request(o, &r)

	return r.count, err
}

func (p *Process) fileIoctl(d *Description, req uintptr, arg unsafe.Pointer) error {
	return p.request(d, &FileIoctl{req: req, arg: arg})
}

func (p *Process) epollCtl(d *Description, op uint32, key EpollKey, events uint32, data uint64) error {
	return p.request(d, &EpollCtl{ctl: op, key: key, events: events, data: data})
}

func (p *Process) epollTake(d *Description, handoff *Process, buf func() []byte, max int, end time.Time) (int, error) {
	r := p.epolls.get()

	r.buf, r.max, r.end, r.handoff = buf, max, end, handoff

	err := p.request(d, r)

	if r.handoff != nil {
		r.handoff.ring()
		r.handoff = nil
	}

	count := r.count

	p.epolls.put(r)

	return count, err
}

func (p *Process) fileStat(d *Description, st *Stat) error {
	r := p.stats.get()

	r.st = st

	err := p.request(d, r)

	p.stats.put(r)

	return err
}

func (p *Process) fileUniqid(d *Description, st *Stat) ([]byte, error) {
	if p.chaosFail("file-stat") {
		return nil, EIO
	}

	r := p.stats.get()

	r.st = st

	err := p.request(d, r)
	id := r.id

	p.stats.put(r)

	if err == nil && id == nil {
		id = uniqidOf(st)
	}

	return id, err
}

func uniqidOf(st *Stat) []byte {
	le := binary.LittleEndian
	id := make([]byte, 32)

	le.PutUint64(id, st.Ino)
	le.PutUint64(id[8:], uint64(st.Size))
	le.PutUint64(id[16:], uint64(st.Mtim.Sec*1e9+st.Mtim.Nsec))
	le.PutUint64(id[24:], uint64(st.Ctim.Sec*1e9+st.Ctim.Nsec))

	return id
}

func (p *Process) identity(d *Description) (FileIdentity, error) {
	r := FileIdentity{}
	err := p.request(d, &r)

	return r, err
}

func (p *Process) device(d *Description) FileKey {
	r, _ := p.identity(d)

	return r.key
}

func (p *Process) lockable(d *Description) (FileKey, int, error) {
	r, err := p.identity(d)

	switch {
	case err != nil || d.status()&O_PATH != 0:
		return FileKey{}, 0, EBADF
	case r.key.ino == 0:
		return FileKey{}, 0, EINVAL
	}

	return r.key, d.status() & O_ACCMODE, nil
}

func (p *Process) fileFlock(d *Description, op int) error {
	key, _, err := p.lockable(d)

	if err != nil {
		return err
	}

	switch kind := op &^ LOCK_NB; kind {
	case LOCK_UN:
		p.k.locks.unlock(d, key, false, 0, 0)

		return nil
	case LOCK_SH, LOCK_EX:
		return p.k.locks.lock(p, &FileLock{owner: d, key: key, write: kind == LOCK_EX}, op&LOCK_NB == 0)
	}

	return EINVAL
}

func (p *Process) fileLock(d *Description, cmd int, lk *Flock) error {
	key, fl, err := p.lockable(d)

	if err != nil {
		return err
	}

	start, length := lk.Start, lk.Len

	switch lk.Whence {
	case 0:
	case 1:
		pos, err := p.fileSeek(d, 0, 1)

		if err != nil {
			return err
		}

		start += pos
	case 2:
		var st Stat

		if err := p.fileStat(d, &st); err != nil {
			return err
		}

		start += st.Size
	default:
		return EINVAL
	}

	if length < 0 {
		start, length = start+length, -length
	}

	if start < 0 || lk.Type != F_RDLCK && lk.Type != F_WRLCK && lk.Type != F_UNLCK {
		return EINVAL
	}

	want := &FileLock{owner: d, key: key, ranged: true, write: lk.Type == F_WRLCK, start: uint64(start), stop: lockPast}

	if length != 0 && want.start <= lockPast-uint64(length) {
		want.stop = want.start + uint64(length)
	}

	accmode := fl & O_ACCMODE

	switch {
	case cmd != fOfdGetlk && (lk.Type == F_RDLCK && accmode == O_WRONLY || lk.Type == F_WRLCK && accmode == O_RDONLY):
		return EBADF
	case cmd == fOfdGetlk:
		lk.Whence, lk.Pid = 0, -1

		way, found := p.k.locks.way(want)

		if !found {
			lk.Type, lk.Start, lk.Len = F_UNLCK, start, length

			return nil
		}

		lk.Type, lk.Start, lk.Len = F_RDLCK, int64(way.start), 0

		if way.write {
			lk.Type = F_WRLCK
		}

		if way.stop != lockPast {
			lk.Len = int64(way.stop - way.start)
		}

		return nil
	case lk.Type == F_UNLCK:
		p.k.locks.unlock(d, key, true, want.start, want.stop)

		return nil
	}

	return p.k.locks.lock(p, want, cmd == fOfdSetlkw)
}

func codeOf(err error) uint32 {
	return uint32(errnoOf(err))
}

func threadsCode(err error) uint32 {
	switch err {
	case nil:
		return thrd_success
	case EBUSY:
		return thrd_busy
	case ETIMEDOUT:
		return thrd_timedout
	case EAGAIN, ENOMEM:
		return thrd_nomem
	}

	return thrd_error
}

func (p *Process) sleepUntil(end time.Time) bool {
	for {
		left := time.Until(end)

		if left <= 0 {
			return false
		}

		p.sleep(left)
	}
}

func (p *Process) deadlineOf(at, clock uint32) (time.Time, error) {
	d, err := p.timespec(at)

	if err != nil {
		return time.Time{}, EINVAL
	}

	host, ok := hostClocks[clock]

	if !ok {
		return time.Time{}, EINVAL
	}

	return time.Now().Add(d - clockGettime(host)), nil
}

func (p *Process) addSync(o Object) int32 {
	for {
		p.nextSync++

		if p.nextSync <= 0 {
			p.nextSync = 1
		}

		if p.syncs[p.nextSync] == nil {
			break
		}
	}

	if p.syncs == nil {
		p.syncs = map[int32]Object{}
	}

	p.syncs[p.nextSync] = o

	return p.nextSync
}

func (p *Process) syncAt(at uint32, made func() Object) (Object, error) {
	if at == 0 {
		return nil, EINVAL
	}

	h := int32(p.u32(at))

	if h == 0 && made != nil {
		o := made()

		p.put32(at, uint32(p.addSync(o)))

		return o, nil
	}

	if o := p.syncs[h]; o != nil {
		return o, nil
	}

	return nil, EINVAL
}

func (p *Process) dropSync(at uint32) {
	if at == 0 {
		return
	}

	h := int32(p.u32(at))

	if o := p.syncs[h]; o != nil {
		delete(p.syncs, h)
		o.closed(nil)
	}

	p.put32(at, 0)
}

func (p *Process) syncCall(at uint32, made func() Object, r Request) error {
	o, err := p.syncAt(at, made)

	if err != nil {
		return err
	}

	return p.requestOn(o, r)
}

func (p *Process) timedLock(at uint32, made func() Object, shared bool, deadline uint32, clock uint32) error {
	r := SyncLock{thread: p.pid, try: true, shared: shared}

	if err := p.syncCall(at, made, &r); err != EBUSY {
		return err
	}

	end, err := p.deadlineOf(deadline, clock)

	if err != nil {
		return err
	}

	r.try, r.end = false, end

	return p.syncCall(at, made, &r)
}

func defaultMutex() Object {
	return newMutex(PTHREAD_MUTEX_NORMAL)
}

func defaultCond() Object {
	return newCond(CLOCK_REALTIME)
}

func defaultRWLock() Object {
	return newRWLock()
}

func defaultSpinLock() Object {
	return newSpinLock()
}

func notRunOnce() Object {
	return newOnce(onceNotRun)
}

func (p *Process) self(thread uint32) bool {
	return int32(thread) == p.pid
}

func (p *Process) libcGettid() uint32 {
	return uint32(p.pid)
}

func (p *Process) libcPthread_create(thread, attr, fn, arg uint32) uint32 {
	return uint32(EAGAIN)
}

func (p *Process) libcPthread_join(thread, out uint32) uint32 {
	if p.self(thread) {
		return uint32(EDEADLK)
	}

	return uint32(ESRCH)
}

func (p *Process) libcPthread_tryjoin_np(thread, out uint32) uint32 {
	if p.self(thread) {
		return uint32(EBUSY)
	}

	return uint32(ESRCH)
}

func (p *Process) libcPthread_timedjoin_np(thread, out, at uint32) uint32 {
	if !p.self(thread) {
		return uint32(ESRCH)
	}

	end, err := p.deadlineOf(at, CLOCK_REALTIME)

	if err != nil {
		return codeOf(err)
	}

	p.sleepUntil(end)

	return uint32(ETIMEDOUT)
}

func (p *Process) libcPthread_detach(thread uint32) uint32 {
	if !p.self(thread) {
		return uint32(ESRCH)
	}

	p.thread.detached = true

	return 0
}

func (p *Process) libcPthread_self() uint32 {
	return uint32(p.pid)
}

func (p *Process) libcPthread_equal(a, b uint32) uint32 {
	return bit(a == b)
}

func (p *Process) libcPthread_kill(thread, sig uint32) uint32 {
	switch {
	case !p.self(thread):
		return uint32(ESRCH)
	case sig == 0:
		return 0
	case !validSignal(sig):
		return uint32(EINVAL)
	}

	p.sendSelf(int(sig))

	return 0
}

func (p *Process) libcPthread_cancel(thread uint32) uint32 {
	if !p.self(thread) {
		return uint32(ESRCH)
	}

	p.thread.cancelled = true

	return 0
}

func (p *Process) libcPthread_setcancelstate(value, out uint32) uint32 {
	if value > PTHREAD_CANCEL_MASKED {
		return uint32(EINVAL)
	}

	if out != 0 {
		p.put32(out, p.thread.cancelState)
	}

	p.thread.cancelState = value

	return 0
}

func (p *Process) libcPthread_setcanceltype(value, out uint32) uint32 {
	if value > PTHREAD_CANCEL_ASYNCHRONOUS {
		return uint32(EINVAL)
	}

	if out != 0 {
		p.put32(out, p.thread.cancelType)
	}

	p.thread.cancelType = value

	return 0
}

func (p *Process) libc__pthread_cancelled(asynchronous uint32) uint32 {
	t := &p.thread
	acts := t.cancelled && t.cancelState == PTHREAD_CANCEL_ENABLE && (asynchronous == 0 || t.cancelType == PTHREAD_CANCEL_ASYNCHRONOUS)

	if acts {
		t.cancelled = false
	}

	return bit(acts)
}

func (p *Process) libcPthread_getschedparam(thread, out, param uint32) uint32 {
	if !p.self(thread) {
		return uint32(ESRCH)
	}

	p.k.mu.Lock()

	policy := p.policy

	p.k.mu.Unlock()
	p.put32(out, uint32(policy))
	p.put32(param, 0)

	return 0
}

func (p *Process) libcPthread_setschedparam(thread, policy, param uint32) uint32 {
	if !p.self(thread) {
		return uint32(ESRCH)
	}

	return codeOf(p.scheduler(p, policy, param))
}

func (p *Process) libcPthread_setschedprio(thread, value uint32) uint32 {
	switch {
	case !p.self(thread):
		return uint32(ESRCH)
	case value != 0:
		return uint32(EINVAL)
	}

	return 0
}

func (p *Process) libcPthread_getcpuclockid(thread, out uint32) uint32 {
	if !p.self(thread) {
		return uint32(ESRCH)
	}

	p.put32(out, uint32((-p.pid-1)*8+6))

	return 0
}

func (p *Process) libcPthread_getname_np(thread, out, n uint32) uint32 {
	name := p.name()

	switch {
	case !p.self(thread):
		return uint32(ESRCH)
	case n < 16:
		return uint32(ERANGE)
	}

	b := p.span(out, uint32(len(name))+1)

	copy(b, name)
	b[len(name)] = 0

	return 0
}

func (p *Process) libcPthread_setname_np(thread, name uint32) uint32 {
	s := p.str(name)

	switch {
	case !p.self(thread):
		return uint32(ESRCH)
	case len(s) > 15:
		return uint32(ERANGE)
	}

	p.comm = &s

	return 0
}

func (p *Process) affinity(size, set uint32, get bool) error {
	n := uint32(runtime.NumCPU())

	if get {
		if size*8 < n {
			return EINVAL
		}

		b := p.span(set, size)

		clear(b)

		for i := range n {
			b[i/8] |= 1 << (i % 8)
		}

		return nil
	}

	b := p.span(set, size)

	for i := uint32(0); i < n && i/8 < size; i++ {
		if b[i/8]&(1<<(i%8)) != 0 {
			return nil
		}
	}

	return EINVAL
}

func (p *Process) libc__sched_cpucount(size, set uint32) uint32 {
	n := 0

	for _, b := range p.span(set, size) {
		n += bits.OnesCount8(b)
	}

	return uint32(n)
}

func (p *Process) libcSched_getaffinity(pid, size, set uint32) uint32 {
	if _, err := p.process(int32(pid)); err != nil {
		return p.result(0, err)
	}

	return p.result(0, p.affinity(size, set, true))
}

func (p *Process) libcSched_setaffinity(pid, size, set uint32) uint32 {
	if _, err := p.process(int32(pid)); err != nil {
		return p.result(0, err)
	}

	return p.result(0, p.affinity(size, set, false))
}

func (p *Process) libcSched_getcpu() uint32 {
	return 0
}

func (p *Process) libcPthread_getaffinity_np(thread, size, set uint32) uint32 {
	if !p.self(thread) {
		return uint32(ESRCH)
	}

	return codeOf(p.affinity(size, set, true))
}

func (p *Process) libcPthread_setaffinity_np(thread, size, set uint32) uint32 {
	if !p.self(thread) {
		return uint32(ESRCH)
	}

	return codeOf(p.affinity(size, set, false))
}

func (p *Process) threadDefaults() (uint32, uint32) {
	stack, guard := p.defaultStack, p.defaultGuard

	if stack == 0 {
		stack = defaultThreadStack
	}

	if guard == 0 {
		guard = defaultThreadGuard
	}

	return stack, guard
}

func (p *Process) libcPthread_attr_init(attr uint32) uint32 {
	stack, guard := p.threadDefaults()

	clear(p.span(attr, sizeofPthreadAttr))
	p.put32(attr+20, stack)
	p.put32(attr+24, guard)

	return 0
}

func (p *Process) libcPthread_attr_destroy(attr uint32) uint32 {
	return 0
}

func (p *Process) libcPthread_attr_setdetachstate(attr, value uint32) uint32 {
	if value > PTHREAD_CREATE_DETACHED {
		return uint32(EINVAL)
	}

	p.put32(attr, value)

	return 0
}

func (p *Process) libcPthread_attr_getdetachstate(attr, out uint32) uint32 {
	p.put32(out, p.u32(attr))

	return 0
}

func (p *Process) libcPthread_attr_setinheritsched(attr, value uint32) uint32 {
	if value > PTHREAD_EXPLICIT_SCHED {
		return uint32(EINVAL)
	}

	p.put32(attr+4, value)

	return 0
}

func (p *Process) libcPthread_attr_getinheritsched(attr, out uint32) uint32 {
	p.put32(out, p.u32(attr+4))

	return 0
}

func (p *Process) libcPthread_attr_setschedpolicy(attr, value uint32) uint32 {
	p.put32(attr+8, value)

	return 0
}

func (p *Process) libcPthread_attr_getschedpolicy(attr, out uint32) uint32 {
	p.put32(out, p.u32(attr+8))

	return 0
}

func (p *Process) libcPthread_attr_setschedparam(attr, param uint32) uint32 {
	p.put32(attr+12, p.u32(param))

	return 0
}

func (p *Process) libcPthread_attr_getschedparam(attr, param uint32) uint32 {
	p.put32(param, p.u32(attr+12))

	return 0
}

func (p *Process) libcPthread_attr_setscope(attr, value uint32) uint32 {
	switch value {
	case PTHREAD_SCOPE_SYSTEM:
		return 0
	case PTHREAD_SCOPE_PROCESS:
		return uint32(ENOTSUP)
	}

	return uint32(EINVAL)
}

func (p *Process) libcPthread_attr_getscope(attr, out uint32) uint32 {
	p.put32(out, PTHREAD_SCOPE_SYSTEM)

	return 0
}

func stackSizeBad(size uint32) bool {
	return size-PTHREAD_STACK_MIN > math.MaxUint32/4
}

func (p *Process) libcPthread_attr_setstacksize(attr, value uint32) uint32 {
	if stackSizeBad(value) {
		return uint32(EINVAL)
	}

	p.put32(attr+20, value)
	p.put32(attr+28, 0)

	return 0
}

func (p *Process) libcPthread_attr_getstacksize(attr, out uint32) uint32 {
	p.put32(out, p.u32(attr+20))

	return 0
}

func (p *Process) libcPthread_attr_setguardsize(attr, value uint32) uint32 {
	if value > math.MaxUint32/8 {
		return uint32(EINVAL)
	}

	p.put32(attr+24, value)

	return 0
}

func (p *Process) libcPthread_attr_getguardsize(attr, out uint32) uint32 {
	p.put32(out, p.u32(attr+24))

	return 0
}

func (p *Process) libcPthread_attr_setstack(attr, stack, size uint32) uint32 {
	if stackSizeBad(size) {
		return uint32(EINVAL)
	}

	p.put32(attr+20, size)
	p.put32(attr+28, stack+size)

	return 0
}

func (p *Process) libcPthread_attr_getstack(attr, stack, size uint32) uint32 {
	top, n := p.u32(attr+28), p.u32(attr+20)

	if top == 0 {
		return uint32(EINVAL)
	}

	p.put32(size, n)
	p.put32(stack, top-n)

	return 0
}

func (p *Process) libcPthread_getattr_np(thread, attr uint32) uint32 {
	if !p.self(thread) {
		return uint32(ESRCH)
	}

	p.libcPthread_attr_init(attr)
	p.put32(attr, bit(p.thread.detached))
	p.k.mu.Lock()
	p.put32(attr+8, uint32(p.policy))
	p.k.mu.Unlock()

	return 0
}

func (p *Process) libcPthread_key_create(key, fn uint32) uint32 {
	if p.keys == nil {
		p.keys = &Keys{}
	}

	t := p.keys

	for k := range t.keys {
		if !t.keys[k].used {
			t.keys[k] = Key{used: true, destructor: fn}
			t.values[k] = 0
			p.put32(key, uint32(k))

			return 0
		}
	}

	return uint32(EAGAIN)
}

func (p *Process) keyUsed(key uint32) bool {
	return p.keys != nil && key < PTHREAD_KEYS_MAX && p.keys.keys[key].used
}

func (p *Process) libcPthread_key_delete(key uint32) uint32 {
	if !p.keyUsed(key) {
		return uint32(EINVAL)
	}

	p.keys.keys[key] = Key{}
	p.keys.values[key] = 0

	return 0
}

func (p *Process) libcPthread_getspecific(key uint32) uint32 {
	if !p.keyUsed(key) {
		return 0
	}

	return p.keys.values[key]
}

func (p *Process) libcPthread_setspecific(key, value uint32) uint32 {
	if !p.keyUsed(key) {
		return uint32(EINVAL)
	}

	p.keys.values[key] = value

	return 0
}

func (p *Process) libc__pthread_key_take(key, fn uint32) uint32 {
	t := p.keys

	for k := p.u32(key); t != nil && k < PTHREAD_KEYS_MAX; k++ {
		if v := t.values[k]; v != 0 && t.keys[k].used && t.keys[k].destructor != 0 {
			t.values[k] = 0
			p.put32(key, k+1)
			p.put32(fn, t.keys[k].destructor)

			return v
		}
	}

	p.put32(key, PTHREAD_KEYS_MAX)

	return 0
}

func (p *Process) libc__pthread_once_begin(once uint32) uint32 {
	r := SyncLock{thread: p.pid}

	if p.syncCall(once, notRunOnce, &r) != nil {
		return 0
	}

	return bit(r.run)
}

func (p *Process) libc__pthread_once_end(once uint32) {
	p.syncCall(once, notRunOnce, &SyncUnlock{thread: p.pid})
}

func (p *Process) attrSet(attr, at, value, most uint32) uint32 {
	if value > most {
		return uint32(EINVAL)
	}

	p.put32(attr+at, value)

	return 0
}

func (p *Process) attrGet(attr, at, out uint32) uint32 {
	p.put32(out, p.u32(attr+at))

	return 0
}

func (p *Process) libcPthread_mutexattr_init(attr uint32) uint32 {
	clear(p.span(attr, sizeofPthreadMutexattr))

	return 0
}

func (p *Process) libcPthread_mutexattr_destroy(attr uint32) uint32 {
	return 0
}

func (p *Process) libcPthread_mutexattr_settype(attr, value uint32) uint32 {
	return p.attrSet(attr, 0, value, PTHREAD_MUTEX_ERRORCHECK)
}

func (p *Process) libcPthread_mutexattr_gettype(attr, out uint32) uint32 {
	return p.attrGet(attr, 0, out)
}

func (p *Process) libcPthread_mutexattr_setprotocol(attr, value uint32) uint32 {
	if value == PTHREAD_PRIO_PROTECT {
		return uint32(ENOTSUP)
	}

	return p.attrSet(attr, 4, value, PTHREAD_PRIO_INHERIT)
}

func (p *Process) libcPthread_mutexattr_getprotocol(attr, out uint32) uint32 {
	return p.attrGet(attr, 4, out)
}

func (p *Process) libcPthread_mutexattr_setrobust(attr, value uint32) uint32 {
	return p.attrSet(attr, 8, value, PTHREAD_MUTEX_ROBUST)
}

func (p *Process) libcPthread_mutexattr_getrobust(attr, out uint32) uint32 {
	return p.attrGet(attr, 8, out)
}

func (p *Process) libcPthread_mutexattr_setpshared(attr, value uint32) uint32 {
	return p.attrSet(attr, 12, value, PTHREAD_PROCESS_SHARED)
}

func (p *Process) libcPthread_mutexattr_getpshared(attr, out uint32) uint32 {
	return p.attrGet(attr, 12, out)
}

func (p *Process) libcPthread_mutexattr_setprioceiling(attr, value uint32) uint32 {
	return p.attrSet(attr, 16, value, math.MaxInt32)
}

func (p *Process) libcPthread_mutexattr_getprioceiling(attr, out uint32) uint32 {
	return p.attrGet(attr, 16, out)
}

func (p *Process) libcPthread_mutex_init(mutex, attr uint32) uint32 {
	kind := uint32(PTHREAD_MUTEX_NORMAL)

	if attr != 0 {
		kind = p.u32(attr)
	}

	p.put32(mutex, uint32(p.addSync(newMutex(kind))))

	return 0
}

func (p *Process) libcPthread_mutex_destroy(mutex uint32) uint32 {
	p.dropSync(mutex)

	return 0
}

func (p *Process) libcPthread_mutex_lock(mutex uint32) uint32 {
	return codeOf(p.syncCall(mutex, defaultMutex, &SyncLock{thread: p.pid}))
}

func (p *Process) libcPthread_mutex_trylock(mutex uint32) uint32 {
	return codeOf(p.syncCall(mutex, defaultMutex, &SyncLock{thread: p.pid, try: true}))
}

func (p *Process) libcPthread_mutex_timedlock(mutex, at uint32) uint32 {
	return codeOf(p.timedLock(mutex, defaultMutex, false, at, CLOCK_REALTIME))
}

func (p *Process) libcPthread_mutex_unlock(mutex uint32) uint32 {
	return codeOf(p.syncCall(mutex, defaultMutex, &SyncUnlock{thread: p.pid}))
}

func (p *Process) libcPthread_mutex_consistent(mutex uint32) uint32 {
	return uint32(EINVAL)
}

func (p *Process) libcPthread_mutex_getprioceiling(mutex, out uint32) uint32 {
	return uint32(EINVAL)
}

func (p *Process) libcPthread_mutex_setprioceiling(mutex, value, out uint32) uint32 {
	return uint32(EINVAL)
}

func (p *Process) libcPthread_condattr_init(attr uint32) uint32 {
	clear(p.span(attr, sizeofPthreadCondattr))

	return 0
}

func (p *Process) libcPthread_condattr_destroy(attr uint32) uint32 {
	return 0
}

func (p *Process) libcPthread_condattr_setclock(attr, clock uint32) uint32 {
	if int32(clock) < 0 || clock == CLOCK_PROCESS_CPUTIME_ID || clock == CLOCK_THREAD_CPUTIME_ID {
		return uint32(EINVAL)
	}

	p.put32(attr, clock)

	return 0
}

func (p *Process) libcPthread_condattr_getclock(attr, out uint32) uint32 {
	return p.attrGet(attr, 0, out)
}

func (p *Process) libcPthread_condattr_setpshared(attr, value uint32) uint32 {
	return p.attrSet(attr, 4, value, PTHREAD_PROCESS_SHARED)
}

func (p *Process) libcPthread_condattr_getpshared(attr, out uint32) uint32 {
	return p.attrGet(attr, 4, out)
}

func (p *Process) libcPthread_cond_init(cond, attr uint32) uint32 {
	clock := uint32(CLOCK_REALTIME)

	if attr != 0 {
		clock = p.u32(attr)
	}

	p.put32(cond, uint32(p.addSync(newCond(clock))))

	return 0
}

func (p *Process) libcPthread_cond_destroy(cond uint32) uint32 {
	p.dropSync(cond)

	return 0
}

func (p *Process) libcPthread_cond_signal(cond uint32) uint32 {
	return codeOf(p.syncCall(cond, defaultCond, &SyncWake{}))
}

func (p *Process) libcPthread_cond_broadcast(cond uint32) uint32 {
	return codeOf(p.syncCall(cond, defaultCond, &SyncWake{all: true}))
}

func (p *Process) condWaitForever(call string) {
	msg := call + ": no other thread to signal\n"

	if d, err := p.description(2); err == nil {
		p.fileWrite(d, bytesFile([]byte(msg)), len(msg), d.mode())
	}

	p.abort()
}

func (p *Process) libcPthread_cond_wait(cond, mutex uint32) uint32 {
	p.condWaitForever("pthread_cond_wait")

	return 0
}

func (p *Process) condTimedwait(cond, mutex, at uint32, clock *uint32) error {
	c, err := p.syncAt(cond, defaultCond)

	if err != nil {
		return err
	}

	m, err := p.syncAt(mutex, defaultMutex)

	if err != nil {
		return err
	}

	return p.requestOn(c, &SyncWait{thread: p.pid, lock: m, at: at, clock: clock})
}

func (p *Process) libcPthread_cond_timedwait(cond, mutex, at uint32) uint32 {
	return codeOf(p.condTimedwait(cond, mutex, at, nil))
}

func (p *Process) libcPthread_rwlockattr_init(attr uint32) uint32 {
	clear(p.span(attr, sizeofPthreadRwlockattr))

	return 0
}

func (p *Process) libcPthread_rwlockattr_destroy(attr uint32) uint32 {
	return 0
}

func (p *Process) libcPthread_rwlockattr_setpshared(attr, value uint32) uint32 {
	return p.attrSet(attr, 0, value, PTHREAD_PROCESS_SHARED)
}

func (p *Process) libcPthread_rwlockattr_getpshared(attr, out uint32) uint32 {
	return p.attrGet(attr, 0, out)
}

func (p *Process) libcPthread_rwlock_init(lock, attr uint32) uint32 {
	p.put32(lock, uint32(p.addSync(newRWLock())))

	return 0
}

func (p *Process) libcPthread_rwlock_destroy(lock uint32) uint32 {
	p.dropSync(lock)

	return 0
}

func (p *Process) libcPthread_rwlock_rdlock(lock uint32) uint32 {
	return codeOf(p.syncCall(lock, defaultRWLock, &SyncLock{thread: p.pid, shared: true}))
}

func (p *Process) libcPthread_rwlock_tryrdlock(lock uint32) uint32 {
	return codeOf(p.syncCall(lock, defaultRWLock, &SyncLock{thread: p.pid, shared: true, try: true}))
}

func (p *Process) libcPthread_rwlock_timedrdlock(lock, at uint32) uint32 {
	return codeOf(p.timedLock(lock, defaultRWLock, true, at, CLOCK_REALTIME))
}

func (p *Process) libcPthread_rwlock_wrlock(lock uint32) uint32 {
	return codeOf(p.syncCall(lock, defaultRWLock, &SyncLock{thread: p.pid}))
}

func (p *Process) libcPthread_rwlock_trywrlock(lock uint32) uint32 {
	return codeOf(p.syncCall(lock, defaultRWLock, &SyncLock{thread: p.pid, try: true}))
}

func (p *Process) libcPthread_rwlock_timedwrlock(lock, at uint32) uint32 {
	return codeOf(p.timedLock(lock, defaultRWLock, false, at, CLOCK_REALTIME))
}

func (p *Process) libcPthread_rwlock_unlock(lock uint32) uint32 {
	return codeOf(p.syncCall(lock, defaultRWLock, &SyncUnlock{thread: p.pid}))
}

func (p *Process) libcPthread_barrierattr_init(attr uint32) uint32 {
	clear(p.span(attr, sizeofPthreadBarrierattr))

	return 0
}

func (p *Process) libcPthread_barrierattr_destroy(attr uint32) uint32 {
	return 0
}

func (p *Process) libcPthread_barrierattr_setpshared(attr, value uint32) uint32 {
	return p.attrSet(attr, 0, value, PTHREAD_PROCESS_SHARED)
}

func (p *Process) libcPthread_barrierattr_getpshared(attr, out uint32) uint32 {
	return p.attrGet(attr, 0, out)
}

func (p *Process) libcPthread_barrier_init(barrier, attr, count uint32) uint32 {
	if count == 0 || count > math.MaxInt32 {
		return uint32(EINVAL)
	}

	p.put32(barrier, uint32(p.addSync(newBarrier(count))))

	return 0
}

func (p *Process) libcPthread_barrier_destroy(barrier uint32) uint32 {
	p.dropSync(barrier)

	return 0
}

func (p *Process) libcPthread_barrier_wait(barrier uint32) uint32 {
	r := SyncArrive{}

	if err := p.syncCall(barrier, nil, &r); err != nil {
		return codeOf(err)
	}

	if r.serial {
		return math.MaxUint32
	}

	return 0
}

func (p *Process) libcPthread_spin_init(lock, value uint32) uint32 {
	p.put32(lock, uint32(p.addSync(newSpinLock())))

	return 0
}

func (p *Process) libcPthread_spin_destroy(lock uint32) uint32 {
	p.dropSync(lock)

	return 0
}

func (p *Process) libcPthread_spin_lock(lock uint32) uint32 {
	return codeOf(p.syncCall(lock, defaultSpinLock, &SyncLock{thread: p.pid}))
}

func (p *Process) libcPthread_spin_trylock(lock uint32) uint32 {
	return codeOf(p.syncCall(lock, defaultSpinLock, &SyncLock{thread: p.pid, try: true}))
}

func (p *Process) libcPthread_spin_unlock(lock uint32) uint32 {
	return codeOf(p.syncCall(lock, defaultSpinLock, &SyncUnlock{thread: p.pid}))
}

func (p *Process) libcSem_init(sem, shared, value uint32) uint32 {
	if value > SEM_VALUE_MAX {
		return p.result(0, EINVAL)
	}

	p.put32(sem, uint32(p.addSync(newSemaphore(value))))

	return p.result(0, nil)
}

func (p *Process) libcSem_destroy(sem uint32) uint32 {
	p.dropSync(sem)

	return p.result(0, nil)
}

func (p *Process) libcSem_wait(sem uint32) uint32 {
	return p.result(0, p.syncCall(sem, nil, &SyncLock{thread: p.pid}))
}

func (p *Process) libcSem_trywait(sem uint32) uint32 {
	return p.result(0, p.syncCall(sem, nil, &SyncLock{thread: p.pid, try: true}))
}

func (p *Process) libcSem_timedwait(sem, at uint32) uint32 {
	err := p.syncCall(sem, nil, &SyncLock{thread: p.pid, try: true})

	if err != EAGAIN {
		return p.result(0, err)
	}

	end, err := p.deadlineOf(at, CLOCK_REALTIME)

	if err != nil {
		return p.result(0, err)
	}

	return p.result(0, p.syncCall(sem, nil, &SyncLock{thread: p.pid, end: end}))
}

func (p *Process) libcSem_post(sem uint32) uint32 {
	return p.result(0, p.syncCall(sem, nil, &SyncPost{}))
}

func (p *Process) libcSem_getvalue(sem, out uint32) uint32 {
	r := SyncValue{}

	if err := p.syncCall(sem, nil, &r); err != nil {
		return p.result(0, err)
	}

	p.put32(out, r.value)

	return p.result(0, nil)
}

func semaphoreName(name string) (string, error) {
	key := strings.TrimLeft(name, "/")

	switch {
	case key == "" || key == "." || key == ".." || strings.Contains(key, "/"):
		return "", EINVAL
	case len(key) > NAME_MAX:
		return "", ENAMETOOLONG
	}

	return key, nil
}

func (p *Process) semOpen(name string, flags, va uint32) (uint32, error) {
	key, err := semaphoreName(name)

	if err != nil {
		return 0, err
	}

	if o := p.semOpens[key]; o != nil {
		if flags&(O_CREAT|O_EXCL) == O_CREAT|O_EXCL {
			return 0, EEXIST
		}

		o.count++

		return o.at, nil
	}

	p.k.mu.Lock()

	s := p.k.semaphores[key]

	switch {
	case s != nil && flags&(O_CREAT|O_EXCL) == O_CREAT|O_EXCL:
		p.k.mu.Unlock()

		return 0, EEXIST
	case s == nil && flags&O_CREAT == 0:
		p.k.mu.Unlock()

		return 0, ENOENT
	case s == nil:
		value := p.u32(va + 4)

		if value > SEM_VALUE_MAX {
			p.k.mu.Unlock()

			return 0, EINVAL
		}

		s = newSemaphore(value)
		s.name, s.mode, s.uid, s.gid = key, p.u32(va)&0o777&^p.umask, p.cred.euid(), p.cred.egid()

		p.k.semaphores[key] = s
	}

	p.k.mu.Unlock()

	if !p.permits(&Stat{Mode: s.mode, Uid: s.uid, Gid: s.gid}, 6) {
		return 0, EACCES
	}

	at := p.malloc(sizeofSem)

	if at == 0 {
		return 0, ENOMEM
	}

	p.put32(at, uint32(p.addSync(s)))
	if p.semOpens == nil {
		p.semOpens = map[string]*SemOpen{}
	}

	p.semOpens[key] = &SemOpen{at: at, count: 1}

	return at, nil
}

func (p *Process) libcSem_open(name, flags, va uint32) uint32 {
	at, err := p.semOpen(p.str(name), flags, va)

	if err != nil {
		p.setErrno(errnoOf(err))

		return 0
	}

	return at
}

func (p *Process) libcSem_close(sem uint32) uint32 {
	for key, o := range p.semOpens {
		if o.at != sem {
			continue
		}

		if o.count--; o.count == 0 {
			p.dropSync(sem)
			p.free(sem)
			delete(p.semOpens, key)
		}

		return p.result(0, nil)
	}

	return p.result(0, EINVAL)
}

func (p *Process) libcSem_unlink(name uint32) uint32 {
	key, err := semaphoreName(p.str(name))

	if err != nil {
		return p.result(0, err)
	}

	p.k.mu.Lock()

	defer p.k.mu.Unlock()

	s := p.k.semaphores[key]

	switch {
	case s == nil:
		return p.result(0, ENOENT)
	case !p.cred.privileged() && p.cred.euid() != s.uid:
		return p.result(0, EACCES)
	}

	delete(p.k.semaphores, key)

	return p.result(0, nil)
}

func (p *Process) libcThrd_create(thread, fn, arg uint32) uint32 {
	return threadsCode(EAGAIN)
}

func (p *Process) libcThrd_join(thread, out uint32) uint32 {
	return thrd_error
}

func (p *Process) libcThrd_detach(thread uint32) uint32 {
	return threadsCode(errnoOrNil(p.libcPthread_detach(thread)))
}

func (p *Process) libcThrd_current() uint32 {
	return uint32(p.pid)
}

func (p *Process) libcThrd_equal(a, b uint32) uint32 {
	return bit(a == b)
}

func (p *Process) libcThrd_sleep(at, rem uint32) uint32 {
	d, err := p.timespec(at)

	if err != nil {
		return math.MaxUint32 - 1
	}

	if left := p.sleep(d); left > 0 {
		if rem != 0 {
			p.putTimespec(rem, left)
		}

		return math.MaxUint32
	}

	return 0
}

func (p *Process) libcThrd_yield() {
	runtime.Gosched()
}

func (p *Process) libcMtx_init(mutex, kind uint32) uint32 {
	m := uint32(PTHREAD_MUTEX_NORMAL)

	if kind&mtx_recursive != 0 {
		m = PTHREAD_MUTEX_RECURSIVE
	}

	p.put32(mutex, uint32(p.addSync(newMutex(m))))

	return thrd_success
}

func (p *Process) libcMtx_destroy(mutex uint32) {
	p.dropSync(mutex)
}

func (p *Process) libcMtx_lock(mutex uint32) uint32 {
	return threadsCode(errnoOrNil(p.libcPthread_mutex_lock(mutex)))
}

func (p *Process) libcMtx_trylock(mutex uint32) uint32 {
	return threadsCode(errnoOrNil(p.libcPthread_mutex_trylock(mutex)))
}

func (p *Process) libcMtx_timedlock(mutex, at uint32) uint32 {
	return threadsCode(errnoOrNil(p.libcPthread_mutex_timedlock(mutex, at)))
}

func (p *Process) libcMtx_unlock(mutex uint32) uint32 {
	return threadsCode(errnoOrNil(p.libcPthread_mutex_unlock(mutex)))
}

func (p *Process) libcCnd_init(cond uint32) uint32 {
	p.put32(cond, uint32(p.addSync(newCond(CLOCK_REALTIME))))

	return thrd_success
}

func (p *Process) libcCnd_destroy(cond uint32) {
	p.dropSync(cond)
}

func (p *Process) libcCnd_broadcast(cond uint32) uint32 {
	return threadsCode(errnoOrNil(p.libcPthread_cond_broadcast(cond)))
}

func (p *Process) libcCnd_signal(cond uint32) uint32 {
	return threadsCode(errnoOrNil(p.libcPthread_cond_signal(cond)))
}

func (p *Process) libcCnd_wait(cond, mutex uint32) uint32 {
	p.condWaitForever("cnd_wait")

	return thrd_error
}

func (p *Process) libcCnd_timedwait(cond, mutex, at uint32) uint32 {
	return threadsCode(p.condTimedwait(cond, mutex, at, nil))
}

func (p *Process) libcTss_create(key, fn uint32) uint32 {
	if p.libcPthread_key_create(key, fn) != 0 {
		return thrd_error
	}

	return thrd_success
}

func (p *Process) libcTss_delete(key uint32) {
	p.libcPthread_key_delete(key)
}

func (p *Process) libcTss_set(key, value uint32) uint32 {
	if p.libcPthread_setspecific(key, value) != 0 {
		return thrd_error
	}

	return thrd_success
}

func (p *Process) libcTss_get(key uint32) uint32 {
	return p.libcPthread_getspecific(key)
}

func errnoOrNil(code uint32) error {
	if code == 0 {
		return nil
	}

	return Errno(code)
}

func (p *Process) libcIssetugid() uint32 {
	return 0
}

func (p *Process) libcTimespec_get(ts, base uint32) uint32 {
	if base != TIME_UTC {
		return 0
	}

	t, err := p.clockNow(CLOCK_REALTIME)

	if err != nil {
		return 0
	}

	p.put64(ts, uint64(t/1e9))
	p.put32(ts+8, uint32(t%1e9))

	return base
}

func (p *Process) libcEventfd(count, flags uint32) uint32 {
	if flags&^(EFD_SEMAPHORE|O_CLOEXEC|O_NONBLOCK) != 0 {
		return p.result(0, EINVAL)
	}

	e := newEventFd(uint64(count), flags&EFD_SEMAPHORE != 0)

	return p.result(p.installDesc(opened(e, O_RDWR|int(flags&O_NONBLOCK)), 0, flags&O_CLOEXEC != 0))
}

func (p *Process) libcEventfd_read(fd, value uint32) uint32 {
	if p.libcRead(fd, value, 8) != 8 {
		return math.MaxUint32
	}

	return 0
}

func (p *Process) libcEventfd_write(fd uint32, value uint64) uint32 {
	d, err := p.description(fd)

	if err != nil {
		return p.result(0, err)
	}

	n, err := p.fileWrite(d, bytesFile(binary.LittleEndian.AppendUint64(nil, value)), 8, d.mode())

	if err == nil && n != 8 {
		err = EIO
	}

	return p.result(0, err)
}

func (p *Process) libcTimerfd_create(clock, flags uint32) uint32 {
	if clock != CLOCK_REALTIME && clock != CLOCK_MONOTONIC && clock != CLOCK_BOOTTIME || flags&^(O_CLOEXEC|O_NONBLOCK) != 0 {
		return p.result(0, EINVAL)
	}

	return p.result(p.installDesc(opened(newTimerFd(clock), O_RDWR|int(flags&O_NONBLOCK)), 0, flags&O_CLOEXEC != 0))
}

func (p *Process) libcTimerfd_settime(fd, flags, value, old uint32) uint32 {
	if flags&^(TFD_TIMER_ABSTIME|TFD_TIMER_CANCEL_ON_SET) != 0 {
		return p.result(0, EINVAL)
	}

	interval, err := p.timespec(value)

	if err != nil {
		return p.result(0, err)
	}

	first, err := p.timespec(value + sizeofTimespec)

	if err != nil {
		return p.result(0, err)
	}

	t, err := p.description(fd)

	if err != nil {
		return p.result(0, err)
	}

	r := TimerSet{value: first, interval: interval, absolute: flags&TFD_TIMER_ABSTIME != 0}

	if err := p.request(t, &r); err != nil {
		return p.result(0, err)
	}

	if old != 0 {
		p.putTimespec(old, r.every)
		p.putTimespec(old+sizeofTimespec, r.left)
	}

	return p.result(0, nil)
}

func (p *Process) libcTimerfd_gettime(fd, at uint32) uint32 {
	t, err := p.description(fd)

	if err != nil {
		return p.result(0, err)
	}

	r := TimerGet{}

	if err := p.request(t, &r); err != nil {
		return p.result(0, err)
	}

	p.putTimespec(at, r.every)
	p.putTimespec(at+sizeofTimespec, r.left)

	return p.result(0, nil)
}

func (p *Process) libcTimer_create(clock, event, at uint32) uint32 {
	switch clock {
	case CLOCK_REALTIME, CLOCK_MONOTONIC, CLOCK_BOOTTIME:
	case CLOCK_PROCESS_CPUTIME_ID, CLOCK_THREAD_CPUTIME_ID:
		return p.result(0, ENOTSUP)
	default:
		if _, ok := p.hostClock(clock); ok && int32(clock) < 0 {
			return p.result(0, ENOTSUP)
		}

		return p.result(0, EINVAL)
	}

	id := int32(0)

	for p.posixTimers[id] != nil {
		id++
	}

	t := &PosixTimer{id: id, clock: clock, notify: SIGEV_SIGNAL, signal: SIGALRM, value: uint32(id)}

	if event != 0 {
		t.value, t.signal, t.notify = p.u32(event), int(p.u32(event+4)), p.u32(event+8)

		switch t.notify {
		case SIGEV_NONE:
		case SIGEV_THREAD:
			return p.result(0, EAGAIN)
		case SIGEV_THREAD_ID:
			if p.u32(event+12) != uint32(p.pid) || !validSignal(uint32(t.signal)) {
				return p.result(0, EINVAL)
			}
		case SIGEV_SIGNAL:
			if !validSignal(uint32(t.signal)) {
				return p.result(0, EINVAL)
			}
		default:
			return p.result(0, EINVAL)
		}
	}

	if p.posixTimers == nil {
		p.posixTimers = map[int32]*PosixTimer{}
	}

	p.posixTimers[id] = t
	p.put32(at, uint32(id))

	return p.result(0, nil)
}

func (p *Process) posixTimer(timer uint32) (*PosixTimer, error) {
	if t := p.posixTimers[int32(timer)]; t != nil {
		return t, nil
	}

	return nil, EINVAL
}

func (p *Process) disarmPosix(t *PosixTimer) {
	if t.timer != nil {
		t.timer.Stop()
	}

	t.epoch++
	t.timer, t.interval = nil, 0
}

func (p *Process) armPosix(t *PosixTimer, end time.Time) {
	t.end = end

	epoch, id := t.epoch, t.id
	e := &Event{kind: eventTimer, run: func(p *Process) { p.posixDue(id, epoch) }}

	t.timer = time.AfterFunc(time.Until(end), func() {
		p.post(e)
		p.nudge()
	})
}

func (p *Process) timerQueued(t *PosixTimer) bool {
	p.sig.mu.Lock()

	defer p.sig.mu.Unlock()

	for _, info := range p.sig.queued(t.signal) {
		if info.code == SI_TIMER && info.timer == t.id {
			return true
		}
	}

	return false
}

func (p *Process) posixDue(id int32, epoch uint64) {
	t := p.posixTimers[id]

	if t == nil || t.epoch != epoch {
		return
	}

	t.epoch++

	passed := int64(1)

	if t.interval > 0 {
		passed += int64(max(time.Since(t.end), 0) / t.interval)
		p.armPosix(t, t.end.Add(time.Duration(passed)*t.interval))
	} else {
		t.timer = nil
	}

	if t.notify == SIGEV_NONE {
		return
	}

	if p.timerQueued(t) {
		t.overrun = int32(min(int64(t.overrun)+passed, DELAYTIMER_MAX))

		return
	}

	t.overrun = int32(min(passed-1, DELAYTIMER_MAX))
	p.sendSelfInfo(t.signal, SigInfo{code: SI_TIMER, value: t.value, timer: t.id})
}

func (p *Process) libcTimer_delete(timer uint32) uint32 {
	t, err := p.posixTimer(timer)

	if err != nil {
		return p.result(0, err)
	}

	p.disarmPosix(t)
	delete(p.posixTimers, t.id)

	return p.result(0, nil)
}

func (p *Process) libcTimer_settime(timer, flags, value, old uint32) uint32 {
	t, err := p.posixTimer(timer)

	if err != nil {
		return p.result(0, err)
	}

	interval, err := p.timespec(value)

	if err != nil {
		return p.result(0, err)
	}

	first, err := p.timespec(value + sizeofTimespec)

	if err != nil {
		return p.result(0, err)
	}

	left, every := t.left(), t.interval

	p.disarmPosix(t)
	t.overrun = 0

	if first > 0 {
		if host, ok := hostClock(t.clock); ok && flags&TIMER_ABSTIME != 0 {
			first = max(first-clockGettime(host), time.Nanosecond)
		}

		t.interval = interval
		p.armPosix(t, time.Now().Add(first))
	}

	if old != 0 {
		p.putTimespec(old, every)
		p.putTimespec(old+sizeofTimespec, left)
	}

	return p.result(0, nil)
}

func (p *Process) libcTimer_gettime(timer, at uint32) uint32 {
	t, err := p.posixTimer(timer)

	if err != nil {
		return p.result(0, err)
	}

	p.putTimespec(at, t.interval)
	p.putTimespec(at+sizeofTimespec, t.left())

	return p.result(0, nil)
}

func (p *Process) libcTimer_getoverrun(timer uint32) uint32 {
	t, err := p.posixTimer(timer)

	if err != nil {
		return p.result(0, err)
	}

	return uint32(t.last)
}
