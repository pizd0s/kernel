#!/bin/sh
# bin/fuse2fs: fuse2fs.wasm of e2fsprogs' release on the system's libfuse,
# its executable and its package, as build.py's fuse2fs, fuse2fs_exe and
# fuse2fs_pkg. After lib/c.sh.
. "$(dirname "$0")/../env.sh"

python3 "$S/bin/fuse2fs/make.py" $CC $LD "$S/lib/c/include" "$B/lib/c/libc.a" "$(ext e2fsprogs)" "$B/bin/fuse2fs/fuse2fs.wasm"
python3 "$S/dev/exe.py" "$B/bin/fuse2fs/fuse2fs.wasm" "$B/bin/fuse2fs/fuse2fs"
python3 "$S/dev/pkg.py" pack "$B/pkg/bin-fuse2fs.tar.zst" "$(stored bin-fuse2fs)" --file bin/fuse2fs "$B/bin/fuse2fs/fuse2fs"
