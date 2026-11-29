#!/bin/sh
# lib/c: libc.a and the headers, as build.py's libc and libc_headers.
. "$(dirname "$0")/../env.sh"

python3 "$S/lib/c/make.py" $CC $AR "$B/lib/c/libc.a"
python3 "$S/lib/c/make.py" headers "$B/lib/c/include.tar"
