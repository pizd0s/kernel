#!/bin/sh
# lib/ncurses: libtinfo.a over the terminfo package's database, as
# build.py's libtinfo. After lib/c.sh and aux/terminfo.sh.
. "$(dirname "$0")/../env.sh"

python3 "$S/lib/ncurses/make.py" $CC $AR "$(ext ncurses)" "$S/lib/c/include" "$B/pkg/aux-terminfo.tar.zst" "$NATIVE" \
    "$B/lib/ncurses/libtinfo.a" "$B/lib/ncurses/include.tar"
