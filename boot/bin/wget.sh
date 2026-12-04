#!/bin/sh
# bin/wget: wget.wasm, GNU wget's, its executable and its package, as
# build.py's wget, wget_exe and wget_pkg. After lib/c.sh, lib/mbedtls.sh
# and lib/z.sh.
. "$(dirname "$0")/../env.sh"

python3 "$S/bin/wget/make.py" $CC $LD "$S/lib/c/include" "$B/lib/c/libc.a" "$(ext wget)" "$B/bin/wget/wget.wasm" \
    "$B/lib/mbedtls/include.tar" "$B/lib/mbedtls/libmbedtls.a" "$B/lib/z/include.tar" "$B/lib/z/libz.a"
python3 "$S/dev/exe.py" "$B/bin/wget/wget.wasm" "$B/bin/wget/wget"
python3 "$S/dev/pkg.py" pack "$B/pkg/bin-wget.tar.zst" "$(stored bin-wget)" --file bin/wget "$B/bin/wget/wget"
