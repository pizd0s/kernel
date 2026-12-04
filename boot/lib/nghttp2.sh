#!/bin/sh
# lib/nghttp2: libnghttp2.a and its headers of nghttp2's release, as
# build.py's libnghttp2.
. "$(dirname "$0")/../env.sh"

python3 "$S/lib/nghttp2/make.py" $CC $AR "$(ext nghttp2)" "$S/lib/c/include" "$B/lib/nghttp2/libnghttp2.a" "$B/lib/nghttp2/include.tar"
