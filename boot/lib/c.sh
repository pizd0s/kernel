#!/bin/sh
# lib/c: libc.a, the headers and the package of both, as build.py's libc,
# libc_headers and libc_pkg.
. "$(dirname "$0")/../env.sh"

python3 "$S/lib/c/make.py" $CC $AR "$B/lib/c/libc.a"
python3 "$S/lib/c/make.py" headers "$B/lib/c/include.tar"
python3 "$S/dev/pkg.py" pack "$B/pkg/lib-c.tar.zst" "$(stored lib-c)" --tar include "$B/lib/c/include.tar" include --file lib/libc.a "$B/lib/c/libc.a"
