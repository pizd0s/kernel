#!/bin/sh
# lib/picotls: libpicotls.a and its headers of picotls's tree, on Mbed
# TLS's headers, as build.py's libpicotls. After lib/mbedtls.sh.
. "$(dirname "$0")/../env.sh"

python3 "$S/lib/picotls/make.py" $CC $AR "$(ext picotls)" "$S/lib/c/include" "$B/lib/mbedtls/include.tar" \
    "$B/lib/picotls/libpicotls.a" "$B/lib/picotls/include.tar"
