#!/bin/sh
# lib/nghttp3: libnghttp3.a and its headers of nghttp3's release, as
# build.py's libnghttp3.
. "$(dirname "$0")/../env.sh"

python3 "$S/lib/nghttp3/make.py" $CC $AR "$(ext nghttp3)" "$S/lib/c/include" "$B/lib/nghttp3/libnghttp3.a" "$B/lib/nghttp3/include.tar"
