#!/bin/sh
# lib/c/lite: the C library of a program the kernel runs with its Go
# alone, the compiler, as build.py's libc_lite.
. "$(dirname "$0")/../env.sh"

python3 "$S/lib/c/lite/make.py" $CC $AR "$B/lib/c/lite/libc.a"
