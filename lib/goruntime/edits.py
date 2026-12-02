"""vm's fork of Go's runtime, for the Go of build.py (1.25): the files
of this directory join package runtime, and EDITS change these of
$GOROOT/src/runtime, each anchor found exactly once. dev/go.py builds
with them as an overlay.
"""

EDITS = [
    ("runtime2.go",
     "\tvalgrindStackID uintptr\n}\n",
     "\tvalgrindStackID uintptr\n\n\t// interrupt and instance are vm's (interrupt.go).\n\tinterrupt gInterrupt\n\tinstance  uintptr\n}\n"),
    ("signal_unix.go",
     "\t// Check if this G wants to be preempted and is safe to\n\t// preempt.\n\tif wantAsyncPreempt(gp) {\n",
     "\t// Check if this G wants to be preempted and is safe to\n\t// preempt; an interruption goes first.\n\tif interruptG(gp, ctxt) {\n\t} else if wantAsyncPreempt(gp) {\n"),
    ("runtime2.go",
     "\twaitReasonCleanupWait                             // \"cleanup wait\"\n)\n",
     "\twaitReasonCleanupWait                             // \"cleanup wait\"\n\twaitReasonSeat                                    // \"seat\" (seat.go)\n)\n"),
    ("runtime2.go",
     "\twaitReasonCleanupWait:           \"cleanup wait\",\n}\n",
     "\twaitReasonCleanupWait:           \"cleanup wait\",\n\twaitReasonSeat:                  \"seat\",\n}\n"),
    # A compiled function that keeps no frame pointer has no saved one below
    # its return address (frames.go).
    ("stack.go",
     "\tif (goarch.ArchFamily == goarch.AMD64 || goarch.ArchFamily == goarch.ARM64) && frame.argp-frame.varp == 2*goarch.PtrSize {\n",
     "\tif (goarch.ArchFamily == goarch.AMD64 || goarch.ArchFamily == goarch.ARM64) && frame.argp-frame.varp == 2*goarch.PtrSize && frame.fn.funcID != framelessFuncID {\n"),
]
