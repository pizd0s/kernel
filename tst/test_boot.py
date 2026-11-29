#!/usr/bin/env python3
"""boot in the system: the scripts of boot run in the image of the system
and the toolchain, on the tree's sources, a tar on a disk, and on the
releases' tarballs, each on a disk and put in the build's ext, where a
script finds it. They make there, by the recipes build.py runs outside
and by the system's own python3, clang, wasm-ld and ar, lib/c, dash with
its libraries and python with its own: libc.a is the system's own, byte
for byte, as dash's module is, of /bin/dash, and python's with its
standard library, of /bin/python3; the dash and the python built run.

    test_boot.py <vm> <rootfs> <clang.img> <src.tar> <tarball>...

The tarballs are ncurses', libedit's, dash's, zlib's, bzip2's, xz's,
zstd's, sqlite's and Python's, in this order.
"""
import subprocess
import sys
from pathlib import Path

STEPS = ["lib/c", "aux/terminfo", "lib/ncurses", "lib/edit", "bin/dash",
         "lib/z", "lib/bz2", "lib/lzma", "lib/zstd", "lib/sqlite3", "bin/python"]
DISKS = ["ncurses", "libedit", "dash", "zlib", "bzip2", "xz", "zstd", "sqlite", "python"]

SCRIPT = r"""
set -e
mkdir -p /run/src /run/build/ext
cd /run/src
tar xf /dev/blk/src/data
{tarballs}
for step in {steps}; do
    sh /run/src/boot/$step.sh > /run/build/said 2>&1 || {{ echo "boot/$step.sh failed"; tail -n 40 /run/build/said; exit 1; }}
done
cd /run/build
cmp lib/c/libc.a /pzd/realm/system/lib/libc.a && echo "libc.a is the system's"
python3 - <<'END'
import sys

sys.path.insert(0, "/run/src/dev")

import exe


def read(path):
    with open(path, "rb") as f:
        return f.read()


module, tail = exe.unpack(read("/bin/dash"))
print("dash's module is the system's" if read("bin/dash/dash.wasm") == module else "dash's module is another")
module, tail = exe.unpack(read("/bin/python3"))
same = read("bin/python/python.wasm") == module and read("bin/python/stdlib.zip") == tail
print("python's module and its library are the system's" if same else "python's module or its library is another")
END
bin/dash/dash -c 'echo "$0 $((6 * 7))"'
bin/python/python3 -c 'import sqlite3, sys, zlib; print(sys.argv[0], 6 * 7)'
"""

WANT = """libc.a is the system's
dash's module is the system's
python's module and its library are the system's
bin/dash/dash 42
-c 42
"""


def main():
    if len(sys.argv) != 5 + len(DISKS):
        raise SystemExit(__doc__)

    vm, rootfs, image, sources = sys.argv[1:5]
    tarballs = dict(zip(DISKS, sys.argv[5:]))
    copies = "\n".join(f"cat /dev/blk/{name}/data > /run/build/ext/{Path(path).name}" for name, path in tarballs.items())
    script = SCRIPT.format(tarballs=copies, steps=" ".join(STEPS))
    disks = [arg for name, path in {"image": image, "src": sources, **tarballs}.items() for arg in ("--disk", f"{name}={path}")]
    r = subprocess.run([vm, "run", *disks, "--", rootfs, "-c", script], capture_output=True, text=True, timeout=3600)

    if r.returncode != 0 or r.stdout != WANT:
        print(f"FAIL boot: exit {r.returncode}, said {r.stdout!r}, want {WANT!r}\n{r.stderr[-3000:]}")
        sys.exit(1)

    print("boot: lib/c, dash and python, built in the system by their recipes, are the system's own, byte for byte")


if __name__ == "__main__":
    main()
