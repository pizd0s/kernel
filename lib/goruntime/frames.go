// Frames of native code that runs on a goroutine, for vm's kernel
// (bin/vm): a function of its compiled code keeps no frame pointer unless
// it calls a function returning twice, and the kernel finds a goroutine's
// frames by Go's unwinder, which knows them by their stack pointer tables.

package runtime

import (
	"internal/abi"
	"internal/runtime/sys"
)

// framelessFuncID is the funcID of a compiled function that keeps no frame
// pointer (bin/aot's funcIDFrameless): the word below its return address
// is no saved frame pointer, and a move of the stack leaves it as it is
// (adjustframe).
const framelessFuncID abi.FuncID = 255

// StackFrames calls visit with the pc and the frame pointer, as an offset
// below the stack's top, of each frame of the calling goroutine, from its
// caller up, until visit returns false. visit runs on the system stack: it
// must not allocate nor take much of the stack.
func StackFrames(visit func(pc, fp uintptr) bool) {
	sp := sys.GetCallerSP()
	pc := sys.GetCallerPC()
	gp := getg()

	systemstack(func() {
		var u unwinder

		for u.initAt(pc, sp, 0, gp, unwindSilentErrors); u.valid(); u.next() {
			if !visit(u.frame.pc, gp.stack.hi-u.frame.fp) {
				return
			}
		}
	})
}
