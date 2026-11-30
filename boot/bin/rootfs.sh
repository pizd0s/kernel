#!/bin/sh
# bin/rootfs: rootfs.wasm, the module of every system's first process, as
# build.py's rootfs_module. After lib/c.sh.
. "$(dirname "$0")/../env.sh"

python3 "$S/bin/rootfs/make.py" $CC $LD "$S/lib/c/include" "$B/lib/c/libc.a" "$B/bin/rootfs/rootfs.wasm" \
    "$S/bin/rootfs/rootfs.cpp" "$S/lib/protocol/protocol.cpp"
