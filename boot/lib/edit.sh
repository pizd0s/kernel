#!/bin/sh
# lib/edit: libedit.a on libtinfo's headers, as build.py's libedit. After
# lib/ncurses.sh.
. "$(dirname "$0")/../env.sh"

python3 "$S/lib/edit/make.py" $CC $AR "$(ext libedit)" "$S/lib/c/include" "$B/lib/ncurses/include.tar" \
    "$B/lib/edit/libedit.a" "$B/lib/edit/include.tar"
