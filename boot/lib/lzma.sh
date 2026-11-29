#!/bin/sh
# lib/lzma: liblzma.a and its headers of xz's release, as build.py's liblzma.
. "$(dirname "$0")/../env.sh"

python3 "$S/lib/lzma/make.py" $CC $AR "$(ext xz)" "$S/lib/c/include" "$B/lib/lzma/liblzma.a" "$B/lib/lzma/include.tar"
