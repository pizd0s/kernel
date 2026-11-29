#!/bin/sh
# lib/zstd: libzstd.a and its headers of zstd's release, as build.py's libzstd.
. "$(dirname "$0")/../env.sh"

python3 "$S/lib/zstd/make.py" $CC $AR "$(ext zstd)" "$S/lib/c/include" "$B/lib/zstd/libzstd.a" "$B/lib/zstd/include.tar"
