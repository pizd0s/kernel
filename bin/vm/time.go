package main

import (
	"syscall"
	"time"
	"unsafe"

	"golang.org/x/sys/unix"
)

var hostClocks = map[uint32]uintptr{
	CLOCK_REALTIME:           unix.CLOCK_REALTIME,
	CLOCK_MONOTONIC:          unix.CLOCK_MONOTONIC,
	CLOCK_PROCESS_CPUTIME_ID: unix.CLOCK_PROCESS_CPUTIME_ID,
	CLOCK_THREAD_CPUTIME_ID:  unix.CLOCK_PROCESS_CPUTIME_ID,
	CLOCK_MONOTONIC_RAW:      unix.CLOCK_MONOTONIC_RAW,
	CLOCK_REALTIME_COARSE:    unix.CLOCK_REALTIME_COARSE,
	CLOCK_MONOTONIC_COARSE:   unix.CLOCK_MONOTONIC_COARSE,
	CLOCK_BOOTTIME:           unix.CLOCK_BOOTTIME,
}

func hostClock(clock uint32) (uintptr, bool) {
	host, ok := hostClocks[clock]

	return host, ok
}

// clockGettime reads a clock of the host's: the realtime and the monotonic
// one as Go's runtime reads them, through the vDSO and no system call,
// time.Now's and runtime.nanotime's, which is CLOCK_MONOTONIC's on Linux;
// the others by clock_gettime(2).
func clockGettime(clock uintptr) time.Duration {
	switch clock {
	case unix.CLOCK_REALTIME:
		return time.Duration(time.Now().UnixNano())
	case unix.CLOCK_MONOTONIC:
		return time.Duration(nanotime())
	}

	var t syscall.Timespec
	syscall.Syscall(syscall.SYS_CLOCK_GETTIME, clock, uintptr(unsafe.Pointer(&t)), 0)

	return time.Duration(t.Sec)*time.Second + time.Duration(t.Nsec)
}

//go:linkname nanotime runtime.nanotime
func nanotime() int64
