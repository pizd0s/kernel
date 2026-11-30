#!/bin/sh
# bin/make: make.wasm, its executable and its package, as build.py's
# make. After lib/c.sh.
. "$(dirname "$0")/../env.sh"

python3 "$S/bin/make/make.py" $CC $LD "$S/lib/c/include" "$B/lib/c/libc.a" "$(ext make)" "$B/bin/make/make.wasm"
python3 "$S/dev/exe.py" "$B/bin/make/make.wasm" "$B/bin/make/make"
python3 "$S/dev/pkg.py" pack "$B/pkg/bin-make.tar.zst" "$(stored bin-make)" --file bin/make "$B/bin/make/make"
