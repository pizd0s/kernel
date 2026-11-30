#!/bin/sh
# bin/pzd: pzd.wasm, its executable and its package, as build.py's
# pzd_module, pzd and pzd_pkg. After lib/c.sh.
. "$(dirname "$0")/../env.sh"

python3 "$S/tst/libc/make.py" $CC $LD "$S/bin/pzd/pzd.c" "$S/lib/c/include" "$B/lib/c/libc.a" "$B/bin/pzd/pzd.wasm"
python3 "$S/dev/exe.py" "$B/bin/pzd/pzd.wasm" "$B/bin/pzd/pzd"
python3 "$S/dev/pkg.py" pack "$B/pkg/bin-pzd.tar.zst" "$(stored bin-pzd)" --file bin/pzd "$B/bin/pzd/pzd"
