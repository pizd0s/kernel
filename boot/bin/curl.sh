#!/bin/sh
# bin/curl: curl.wasm, libcurl and its tool, its executable and its
# package, as build.py's curl, curl_exe and curl_pkg. After lib/c.sh,
# lib/mbedtls.sh, lib/nghttp2.sh, lib/nghttp3.sh, lib/z.sh and lib/zstd.sh.
. "$(dirname "$0")/../env.sh"

python3 "$S/bin/curl/make.py" $CC $LD "$S/lib/c/include" "$B/lib/c/libc.a" "$(ext curl)" "$B/bin/curl/curl.wasm" \
    "$B/lib/mbedtls/include.tar" "$B/lib/mbedtls/libmbedtls.a" "$B/lib/nghttp2/include.tar" "$B/lib/nghttp2/libnghttp2.a" \
    "$B/lib/nghttp3/include.tar" "$B/lib/nghttp3/libnghttp3.a" "$B/lib/z/include.tar" "$B/lib/z/libz.a" \
    "$B/lib/zstd/include.tar" "$B/lib/zstd/libzstd.a"
python3 "$S/dev/exe.py" "$B/bin/curl/curl.wasm" "$B/bin/curl/curl"
python3 "$S/dev/pkg.py" pack "$B/pkg/bin-curl.tar.zst" "$(stored bin-curl)" --file bin/curl "$B/bin/curl/curl"
