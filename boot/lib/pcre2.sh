#!/bin/sh
# lib/pcre2: libpcre2.a and its headers of PCRE2's release, as build.py's
# libpcre2.
. "$(dirname "$0")/../env.sh"

python3 "$S/lib/pcre2/make.py" $CC $AR "$(ext pcre2)" "$S/lib/c/include" "$B/lib/pcre2/libpcre2.a" "$B/lib/pcre2/include.tar"
