# pizd0s

[![codecov](https://codecov.io/gh/pizd0s/kernel/branch/main/graph/badge.svg)](https://app.codecov.io/gh/pizd0s/kernel)

An operating system whose kernel is an ordinary program: a WebAssembly VM
written in Go. A process is a wasm module run by a goroutine; a system call
is a call of a kernel import. Bare metal is a port of that program to
hardware, not a different kernel.

## Architecture

- **VM and kernel:** the Go VM *is* the operating system kernel, not a userspace
  sandbox running under another OS. Running it on Linux is only a host harness
  for development and porting; on bare metal the same Go kernel owns the machine
  directly.
- **Processes and IPC:** each process is an AOT-compiled WebAssembly instance
  executing on a goroutine. Filesystems, devices, networking, and services are
  kernel objects reached through imports and descriptor operations.
- **Memory pool:** a single contiguous `Pool` owns all physical RAM available to
  the kernel and hands out relocatable extents to processes, compacting them
  when needed (with a copying GC for Shiton programs).
- **No giving memory back to the host:** never try to return pages to an
  underlying OS (no `madvise(MADV_DONTNEED)`, no host-RSS reclamation tricks).
  *We are the system* — on bare metal there is no host kernel below `Pool` to
  return memory to. Memory usage must be reduced honestly inside programs and
  the kernel's own allocator/compaction, never by leaning on host VM tricks.

Also see https://www.destroyallsoftware.com/talks/the-birth-and-death-of-javascript
