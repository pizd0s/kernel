#!/bin/sh
# lib/ngtcp2: libngtcp2.a and its headers of ngtcp2's release, on
# picotls's and Mbed TLS's headers, as build.py's libngtcp2. After
# lib/picotls.sh.
. "$(dirname "$0")/../env.sh"

python3 "$S/lib/ngtcp2/make.py" $CC $AR "$(ext ngtcp2)" "$S/lib/c/include" "$B/lib/picotls/include.tar" "$B/lib/mbedtls/include.tar" \
    "$B/lib/ngtcp2/libngtcp2.a" "$B/lib/ngtcp2/include.tar"
