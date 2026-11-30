#!/bin/sh
# etc/base: the system's own /etc, a package of the tree's files, as
# build.py's base_etc.
. "$(dirname "$0")/../env.sh"

python3 "$S/dev/pkg.py" pack "$B/pkg/etc-base.tar.zst" "$(stored etc-base)" --tree etc "$S/bin/rootfs/etc"
