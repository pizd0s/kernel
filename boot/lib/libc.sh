#!/bin/sh
# lib/libc: libc.wasm, the kernel's functions written in C, of the tree's
# sources, the slices of FreeBSD's and of LLVM libc's and Arm's
# optimized routines, as build.py's libc_wasm.
. "$(dirname "$0")/../env.sh"

python3 "$S/lib/libc/make.py" $CC $LD nm "$(ext freebsd -libc.tar.gz)" "$(ext llvm-project -libc.tar.gz)" "$(ext optimized-routines)" \
    "$B/lib/libc/libc.wasm"
