#!/bin/sh
# lib/slang: libslang.a and its header of S-Lang's release, over the
# terminfo package's database, as build.py's libslang. After
# aux/terminfo.sh.
. "$(dirname "$0")/../env.sh"

python3 "$S/lib/slang/make.py" $CC $AR "$(ext slang)" "$S/lib/c/include" "$B/pkg/aux-terminfo.tar.zst" \
    "$B/lib/slang/libslang.a" "$B/lib/slang/include.tar"
