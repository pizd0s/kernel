#!/usr/bin/env python3
"""boot in the system: the scripts of boot run in the image of the system
and the toolchain, on the tree's sources, a tar on a disk, and on the
releases' tarballs, another, which is the build's ext, where a script
finds one. They make there, by the recipes build.py runs outside and by
the system's own python3, clang, wasm-ld, ar, make, ninja, cmake and awk,
what the system and its toolchain are made of but LLVM and the kernel:
lib/c and lib/cxx, the libraries, the programs, their packages, and of
those the system itself, its realm, its image and rootfs, the one
executable it is. What is made is the system's own, byte for byte: a
library the realm's, a program's module the one of its executable in
/bin, python's with its standard library, a package's every file and
link its directory's of the store; rootfs's module and libc.wasm, which
no image has, the host's; and rootfs the very file this test boots,
whose realm's name the host's realm tells. libstr.o is made and not
compared: str's compiler makes one of two objects by the directory it
runs in (lib/str/make.py). The dash and the python built run.

    test_boot.py <vm> <rootfs> <clang.img> <src.tar> <ext.tar> <rootfs.wasm> <libc.wasm> <realm.tar.zst>
"""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "dev"))

import pkg  # noqa: E402

STEPS = ["lib/c", "lib/c-lite", "aux/terminfo", "lib/ncurses", "lib/edit", "bin/dash",
         "lib/z", "lib/bz2", "lib/lzma", "lib/zstd", "lib/sqlite3", "bin/python",
         "lib/cxx", "bin/make", "bin/ninja", "bin/cmake", "bin/pzd", "bin/cc", "bin/aot",
         "bin/gawk", "bin/tools", "bin/rootfs", "bin/doom", "bin/busybox", "bin/bash",
         "lib/pcre2", "lib/glib", "lib/slang", "bin/mc", "bin/fuse2fs", "bin/inet", "lib/mbedtls", "lib/picotls", "lib/ngtcp2", "bin/quic",
         "lib/nghttp2", "lib/nghttp3", "bin/curl", "bin/wget", "etc/cacert", "etc/base", "lib/libc", "lib/str", "rlm/system"]

SCRIPT = r"""
set -e
mkdir -p /run/src /run/build /run/host
cd /run/src
tar xf /dev/blk/src/data
tar xf /dev/blk/ext/data -C /run/build
{files}
export REALM={realm}
for step in {steps}; do
    sh /run/src/boot/$step.sh > /run/build/said 2>&1 || {{ echo "boot/$step.sh failed"; tail -n 40 /run/build/said; exit 1; }}
done
cd /run/build
python3 - <<'END'
import os
import stat
import sys

sys.path.insert(0, "/run/src/dev")

import exe
import pkg

REALM = "/pzd/realm/system"
FILES = [("lib/c/libc.a", REALM + "/lib/libc.a"), ("lib/cxx/libc++.a", REALM + "/lib/libc++.a"),
         ("lib/cxx/exceptions/libc++.a", REALM + "/lib/exceptions/libc++.a"), ("bin/cc/cc.cfg", REALM + "/etc/cc/cc.cfg"),
         ("bin/cc/c++.cfg", REALM + "/etc/cc/c++.cfg"), ("bin/cc/c++-noexcept.cfg", REALM + "/etc/cc/c++-noexcept.cfg"),
         ("bin/cc/empty.a", REALM + "/lib/libm.a"), ("bin/rootfs/rootfs.wasm", "/run/host/rootfs.wasm"),
         ("lib/libc/libc.wasm", "/run/host/libc.wasm"), ("bin/rootfs/rootfs", "/run/host/rootfs")]
MODULES = [("bin/dash/dash.wasm", "dash"), ("bin/python/python.wasm", "python3"), ("bin/make/make.wasm", "make"),
           ("bin/ninja/ninja.wasm", "ninja"), ("bin/cmake/cmake.wasm", "cmake"), ("bin/cmake/ctest.wasm", "ctest"),
           ("bin/pzd/pzd.wasm", "pzd"), ("bin/aot/aot.wasm", "aot"), ("bin/tools/tools.wasm", "tools"), ("bin/doom/doom.wasm", "doom"),
           ("bin/busybox/busybox.wasm", "busybox"), ("bin/bash/bash.wasm", "bash"), ("bin/mc/mc.wasm", "mc"),
           ("bin/fuse2fs/fuse2fs.wasm", "fuse2fs"), ("bin/gawk/gawk.wasm", "gawk"), ("bin/inet/inet.wasm", "inet"),
           ("bin/quic/quic.wasm", "quic"), ("bin/curl/curl.wasm", "curl"), ("bin/wget/wget.wasm", "wget")]


def read(path):
    with open(path, "rb") as f:
        return f.read()


def packaged(package):
    # Whether the package's every entry is its directory's of the store, which has no other.
    top = pkg.root(package)
    paths = set()

    for path, kind, content, mode in pkg.entries(package):
        where = os.path.join(top, path)
        paths.add(path)

        try:
            status = os.lstat(where)
        except OSError:
            return False

        if kind == "dir":
            same = stat.S_ISDIR(status.st_mode)
        elif kind == "link":
            same = stat.S_ISLNK(status.st_mode) and os.readlink(where) == content
        else:
            same = stat.S_ISREG(status.st_mode) and stat.S_IMODE(status.st_mode) == mode and read(where) == content

        if not same:
            return False

    return all(os.path.relpath(os.path.join(directory, name), top) in paths
               for directory, directories, files in os.walk(top) for name in directories + files)


for built, own in FILES:
    print(built, "the same" if read(built) == read(own) else "another")

for built, program in MODULES:
    module, tail = exe.unpack(read("/bin/" + program))
    print(built, "the same" if read(built) == module and (program != "python3" or read("bin/python/stdlib.zip") == tail) else "another")

for package in sorted(os.listdir("pkg")):
    print("pkg/" + package, "the same" if packaged("pkg/" + package) else "another")
END
test -s lib/str/libstr.o && echo "lib/str/libstr.o made"
bin/dash/dash -c 'echo "$0 $((6 * 7))"'
bin/python/python3 -c 'import sqlite3, sys, zlib; print(sys.argv[0], 6 * 7)'
"""

SAME = ["lib/c/libc.a", "lib/cxx/libc++.a", "lib/cxx/exceptions/libc++.a", "bin/cc/cc.cfg", "bin/cc/c++.cfg", "bin/cc/c++-noexcept.cfg",
        "bin/cc/empty.a", "bin/rootfs/rootfs.wasm", "lib/libc/libc.wasm", "bin/rootfs/rootfs",
        "bin/dash/dash.wasm", "bin/python/python.wasm", "bin/make/make.wasm", "bin/ninja/ninja.wasm", "bin/cmake/cmake.wasm",
        "bin/cmake/ctest.wasm", "bin/pzd/pzd.wasm", "bin/aot/aot.wasm", "bin/tools/tools.wasm", "bin/doom/doom.wasm",
        "bin/busybox/busybox.wasm", "bin/bash/bash.wasm", "bin/mc/mc.wasm", "bin/fuse2fs/fuse2fs.wasm", "bin/gawk/gawk.wasm",
        "bin/inet/inet.wasm", "bin/quic/quic.wasm", "bin/curl/curl.wasm", "bin/wget/wget.wasm",
        *(f"pkg/{name}.tar.zst" for name in sorted(["aux-terminfo", "bin-aot", "bin-bash", "bin-busybox", "bin-cc", "bin-cmake", "bin-curl",
                                                   "bin-dash", "bin-doom", "bin-fuse2fs", "bin-gawk", "bin-inet", "bin-make", "bin-mc",
                                                   "bin-ninja", "bin-python", "bin-pzd", "bin-quic", "bin-tools", "bin-wget", "etc-base",
                                                   "etc-cacert", "lib-c", "lib-cxx"]))]
WANT = "".join(f"{name} the same\n" for name in SAME) + "lib/str/libstr.o made\nbin/dash/dash 42\n-c 42\n"


def main():
    if len(sys.argv) != 9:
        raise SystemExit(__doc__)

    vm, rootfs, image, sources, releases, *files, realm = sys.argv[1:]
    disks = ["--disk", f"image={image}", "--disk", f"src={sources}", "--disk", f"ext={releases}"]
    copies = []

    # the host's, to compare with: rootfs's module, libc.wasm and the system this test boots another's image by
    for number, path in enumerate([*files, rootfs]):
        disks += ["--disk", f"host{number}={path}"]
        copies.append(f"cat /dev/blk/host{number}/data > /run/host/{Path(path).name}")

    script = SCRIPT.format(files="\n".join(copies), steps=" ".join(STEPS), realm=pkg.root(realm))
    r = subprocess.run([vm, "run", *disks, "--", rootfs, "-c", script], capture_output=True, text=True, timeout=3600)

    if r.returncode != 0 or r.stdout != WANT:
        got, want = r.stdout.splitlines(), WANT.splitlines()
        other = [line for line in got if line not in want] + [f"no {line!r}" for line in want if line not in got]
        print(f"FAIL boot: exit {r.returncode}, said besides what it should: {other}\n{r.stderr[-3000:]}")
        sys.exit(1)

    print(f"boot: {len(SAME)} libraries, programs and packages, built in the system by their recipes, the system's executable among them, "
          "are the system's own, byte for byte")


if __name__ == "__main__":
    main()
