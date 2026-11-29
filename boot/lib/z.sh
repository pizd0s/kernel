#!/bin/sh
# lib/z: libz.a and its headers of zlib's release, as build.py's libz.
. "$(dirname "$0")/../env.sh"

python3 "$S/lib/z/make.py" $CC $AR "$(ext zlib)" "$S/lib/c/include" "$B/lib/z/libz.a" "$B/lib/z/include.tar"
