#!/bin/sh
# bin/ninja: ninja.wasm, its executable and its package, as build.py's
# ninja. After lib/c.sh and lib/cxx.sh.
. "$(dirname "$0")/../env.sh"

python3 "$S/bin/ninja/make.py" $CC $LD "$S/lib/c/include" "$B/lib/c/libc.a" "$B/lib/cxx/include.tar" "$B/lib/cxx/libc++.a" \
    "$(ext ninja)" "$B/bin/ninja/ninja.wasm"
python3 "$S/dev/exe.py" "$B/bin/ninja/ninja.wasm" "$B/bin/ninja/ninja"
python3 "$S/dev/pkg.py" pack "$B/pkg/bin-ninja.tar.zst" "$(stored bin-ninja)" --file bin/ninja "$B/bin/ninja/ninja"
