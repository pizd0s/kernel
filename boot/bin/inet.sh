#!/bin/sh
# bin/inet: inet.wasm, FreeBSD's TCP/IP of F-Stack's release, its
# executable and its package, as build.py's inet, inet_exe and inet_pkg.
# FreeBSD's scripts that make its headers run by the system's awk, GNU's.
# After lib/c.sh.
. "$(dirname "$0")/../env.sh"

python3 "$S/bin/inet/make.py" $CC $LD "$S/lib/c/include" "$B/lib/c/libc.a" "$(ext f-stack)" "$B/bin/inet/inet.wasm"
python3 "$S/dev/exe.py" "$B/bin/inet/inet.wasm" "$B/bin/inet/inet"
python3 "$S/dev/pkg.py" pack "$B/pkg/bin-inet.tar.zst" "$(stored bin-inet)" --file bin/inet "$B/bin/inet/inet"
