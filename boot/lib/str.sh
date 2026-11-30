#!/bin/sh
# lib/str: libstr.o, the string and memory functions of the kernel's
# loader, which str's own compiler compiles, as build.py's libstr.
. "$(dirname "$0")/../env.sh"

python3 "$S/lib/str/make.py" "$(ext str)" "$B/lib/str/libstr.o"
