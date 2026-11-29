#!/usr/bin/env python3
"""boot in the system: the scripts of boot run in the image of the system
and the toolchain, on the tree's sources, a tar on a disk, and on the
releases' tarballs, each on a disk and put in the build's ext, where a
script finds it. They make there, by the recipes build.py runs outside
and by the system's own python3, clang, wasm-ld and ar, lib/c and then
dash with its libraries: libc.a is the system's own, byte for byte, as
dash's module is, of /bin/dash, and the dash built runs.

    test_boot.py <vm> <rootfs> <clang.img> <src.tar> <ncurses.tar.gz> <libedit.tar.gz> <dash.tar.gz>
"""
import subprocess
import sys
from pathlib import Path

STEPS = ["lib/c", "aux/terminfo", "lib/ncurses", "lib/edit", "bin/dash"]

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

module, tail = exe.unpack(open("/bin/dash", "rb").read())
print("dash's module is the system's" if open("bin/dash/dash.wasm", "rb").read() == module else "dash's module is another")
END
bin/dash/dash -c 'echo "$0 $((6 * 7))"'
"""

WANT = "libc.a is the system's\ndash's module is the system's\nbin/dash/dash 42\n"


def main():
    vm, rootfs, image, sources = sys.argv[1:5]
    tarballs = {name: path for name, path in zip(("ncurses", "libedit", "dash"), sys.argv[5:8])}
    copies = "\n".join(f"cat /dev/blk/{name}/data > /run/build/ext/{Path(path).name}" for name, path in tarballs.items())
    script = SCRIPT.format(tarballs=copies, steps=" ".join(STEPS))
    disks = [arg for name, path in {"image": image, "src": sources, **tarballs}.items() for arg in ("--disk", f"{name}={path}")]
    r = subprocess.run([vm, "run", *disks, "--", rootfs, "-c", script], capture_output=True, text=True, timeout=3600)

    if r.returncode != 0 or r.stdout != WANT:
        print(f"FAIL boot: exit {r.returncode}, said {r.stdout!r}, want {WANT!r}\n{r.stderr[-3000:]}")
        sys.exit(1)

    print("boot: lib/c and dash, built in the system by their recipes, are the system's own, byte for byte")


if __name__ == "__main__":
    main()
