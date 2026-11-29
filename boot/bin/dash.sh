#!/bin/sh
# bin/dash: dash.wasm and its executable, as build.py's dash. After
# lib/c.sh and lib/edit.sh.
. "$(dirname "$0")/../env.sh"

python3 "$S/bin/dash/make.py" $CC $LD "$S/lib/c/include" "$B/lib/c/libc.a" "$(ext dash)" "$NATIVE" \
    "$B/lib/edit/include.tar" "$B/lib/edit/libedit.a" "$B/lib/ncurses/libtinfo.a" "$B/bin/dash/dash.wasm"
python3 "$S/dev/exe.py" "$B/bin/dash/dash.wasm" "$B/bin/dash/dash"
