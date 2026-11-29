#!/bin/sh
# lib/sqlite3: libsqlite3.a and its headers of sqlite's release, as build.py's libsqlite3.
. "$(dirname "$0")/../env.sh"

python3 "$S/lib/sqlite3/make.py" $CC $AR "$(ext sqlite)" "$S/lib/c/include" "$B/lib/sqlite3/libsqlite3.a" "$B/lib/sqlite3/include.tar"
