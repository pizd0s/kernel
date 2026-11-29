#!/bin/sh
# aux/terminfo: the terminals' descriptions of ncurses' release and their
# package, as build.py's terminfo and terminfo_pkg.
. "$(dirname "$0")/../env.sh"

python3 "$S/dev/terminfo.py" "$(ext ncurses)" "$B/share/terminfo.tar"
python3 "$S/dev/pkg.py" pack "$B/pkg/aux-terminfo.tar.zst" "$(stored aux-terminfo)" --tar share/terminfo "$B/share/terminfo.tar" terminfo
