#!/bin/sh
# lib/mbedtls: libmbedtls.a and its headers of Mbed TLS's release, of our
# configuration, as build.py's libmbedtls.
. "$(dirname "$0")/../env.sh"

python3 "$S/lib/mbedtls/make.py" $CC $AR "$(ext mbedtls)" "$S/lib/c/include" "$B/lib/mbedtls/libmbedtls.a" "$B/lib/mbedtls/include.tar"
