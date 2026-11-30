#!/bin/sh
# bin/gawk: gawk.wasm, its executable and its package, where awk is a
# link to it, as build.py's gawk. After lib/c.sh.
. "$(dirname "$0")/../env.sh"

python3 "$S/bin/gawk/make.py" $CC $LD "$S/lib/c/include" "$B/lib/c/libc.a" "$(ext gawk)" "$B/bin/gawk/gawk.wasm"
python3 "$S/dev/exe.py" "$B/bin/gawk/gawk.wasm" "$B/bin/gawk/gawk"
python3 "$S/dev/pkg.py" pack "$B/pkg/bin-gawk.tar.zst" "$(stored bin-gawk)" --file bin/gawk "$B/bin/gawk/gawk" --link bin/awk gawk
