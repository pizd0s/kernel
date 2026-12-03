#!/bin/sh
# bin/quic: quic.wasm, QUIC's sockets, its executable and its package, as
# build.py's quic, quic_exe and quic_pkg. After lib/c.sh and lib/ngtcp2.sh.
. "$(dirname "$0")/../env.sh"

python3 "$S/bin/quic/make.py" $CC $LD "$S/lib/c/include" "$B/lib/c/libc.a" "$B/lib/ngtcp2/include.tar" "$B/lib/ngtcp2/libngtcp2.a" \
    "$B/lib/picotls/include.tar" "$B/lib/picotls/libpicotls.a" "$B/lib/mbedtls/include.tar" "$B/lib/mbedtls/libmbedtls.a" \
    "$B/bin/quic/quic.wasm"
python3 "$S/dev/exe.py" "$B/bin/quic/quic.wasm" "$B/bin/quic/quic"
python3 "$S/dev/pkg.py" pack "$B/pkg/bin-quic.tar.zst" "$(stored bin-quic)" --file bin/quic "$B/bin/quic/quic"
