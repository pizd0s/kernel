#!/bin/sh
# bin/doom: doom.wasm, its executable and its package, with the IWAD doom
# looks for there, B's ext/doom/doom1.wad, as build.py's doom. After
# lib/c.sh.
. "$(dirname "$0")/../env.sh"

python3 "$S/bin/doom/make.py" $CC $LD "$(ext doomgeneric)" "$S/bin/doom/doomgeneric_pizdos.c" "$S/lib/c/include" "$B/lib/c/libc.a" \
    "$B/bin/doom/doom.wasm" "$(stored bin-doom)/share/doom"
python3 "$S/dev/exe.py" "$B/bin/doom/doom.wasm" "$B/bin/doom/doom"
python3 "$S/dev/pkg.py" pack "$B/pkg/bin-doom.tar.zst" "$(stored bin-doom)" --file bin/doom "$B/bin/doom/doom" \
    --file share/doom/doom1.wad "$B/ext/doom/doom1.wad"
