#!/bin/sh
# bin/busybox: busybox.wasm, the names of its applets, its executable and
# its package, a link to it by each name, as build.py's busybox,
# busybox_exe and busybox_pkg. After lib/c.sh.
. "$(dirname "$0")/../env.sh"

python3 "$S/bin/busybox/make.py" $CC $AR $LD "$(ext busybox)" "$S/bin/busybox/config" "$S/lib/c/include" "$B/lib/c/libc.a" \
    "$B/bin/busybox/busybox.wasm" "$B/bin/busybox/busybox.links"
python3 "$S/dev/exe.py" "$B/bin/busybox/busybox.wasm" "$B/bin/busybox/busybox"
python3 "$S/dev/pkg.py" pack "$B/pkg/bin-busybox.tar.zst" "$(stored bin-busybox)" --file bin/busybox "$B/bin/busybox/busybox" \
    --links bin busybox "$B/bin/busybox/busybox.links"
