#!/bin/sh
# bin/bash: bash.wasm, of its release with its official patches in their
# order and ours, its executable and its package, as build.py's bash.
# After lib/c.sh and lib/ncurses.sh.
. "$(dirname "$0")/../env.sh"

python3 "$S/bin/bash/make.py" $CC $LD $AR "$S/lib/c/include" "$B/lib/c/libc.a" "$(ext bash)" "$NATIVE" \
    "$B/lib/ncurses/include.tar" "$B/lib/ncurses/libtinfo.a" "$B/bin/bash/bash.wasm" "$B"/ext/bash-*-patches/*
python3 "$S/dev/exe.py" "$B/bin/bash/bash.wasm" "$B/bin/bash/bash"
python3 "$S/dev/pkg.py" pack "$B/pkg/bin-bash.tar.zst" "$(stored bin-bash)" --file bin/bash "$B/bin/bash/bash"
