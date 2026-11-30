#!/bin/sh
# lib/glib: libglib.a and its headers of GLib's release, on PCRE2's
# headers, as build.py's libglib. After lib/pcre2.sh.
. "$(dirname "$0")/../env.sh"

python3 "$S/lib/glib/make.py" $CC $AR "$(ext glib)" "$S/lib/c/include" "$B/lib/pcre2/include.tar" \
    "$B/lib/glib/libglib.a" "$B/lib/glib/include.tar"
