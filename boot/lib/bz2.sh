#!/bin/sh
# lib/bz2: libbz2.a and its headers of bzip2's release, as build.py's libbz2.
. "$(dirname "$0")/../env.sh"

python3 "$S/lib/bz2/make.py" $CC $AR "$(ext bzip2)" "$S/lib/c/include" "$B/lib/bz2/libbz2.a" "$B/lib/bz2/include.tar"
