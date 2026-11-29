#!/usr/bin/env python3
"""Build GNU make for the system, from its release tarball, on lib/c.

    make.py <clang> <wasm-ld> <libc-include> <libc.a> <make.tar.gz> <make.wasm>

What make's configure --disable-load --disable-nls --without-guile would
make is made here: config.h is ours (make-config.h), what that configure
finds when it runs in the system. make's sources are its Makefile.am's:
its own, the POSIX ones of its jobserver and its output, no remote
execution, and of its gnulib (lib) the names of files and the search of
PATH, with its own glob and fnmatch, as lib/c's are not GNU's, whose
headers are their .in.h as they are. The libraries of a -lname
prerequisite and the makefiles of an include are sought in the realm's
lib and include.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "dev"))

import wasm  # noqa: E402

REALM = "/pzd/realm/system"

DEFINES = ["-DHAVE_CONFIG_H", f'-DLIBDIR="{REALM}/lib"', f'-DINCLUDEDIR="{REALM}/include"', f'-DLOCALEDIR="{REALM}/share/locale"']

CFLAGS = ["-O2", "-w"]

LINK = ["--stack-first", "--max-memory=4294967296", "--export=__heap_base", "--export=__stack_pointer", "--gc-sections"]

# Makefile.am's make_SRCS with src/posixos.c and src/remote-stub.c, and
# lib/Makefile.am's libgnu_a_SOURCES with the glob and fnmatch configure adds.
SOURCES = ["src/ar.c", "src/arscan.c", "src/commands.c", "src/default.c", "src/dir.c", "src/expand.c", "src/file.c",
           "src/function.c", "src/getopt.c", "src/getopt1.c", "src/guile.c", "src/hash.c", "src/implicit.c", "src/job.c",
           "src/load.c", "src/loadapi.c", "src/main.c", "src/misc.c", "src/output.c", "src/read.c", "src/remake.c",
           "src/rule.c", "src/shuffle.c", "src/signame.c", "src/strcache.c", "src/variable.c", "src/version.c", "src/vpath.c",
           "src/posixos.c", "src/remote-stub.c",
           "lib/concat-filename.c", "lib/findprog-in.c", "lib/fnmatch.c", "lib/glob.c"]
HEADERS = ["fnmatch", "glob"]


def main():
    if len(sys.argv) != 7:
        raise SystemExit(__doc__)

    cc, ld, include, libc, tarball, output = sys.argv[1:]
    work = Path(os.environ.get("TMPDIR") or "/tmp") / "make"
    shutil.rmtree(work, ignore_errors=True)
    tree = wasm.unpack(tarball, work / "src")
    shutil.copy(HERE / "make-config.h", tree / "src/config.h")

    for name in HEADERS:
        shutil.copy(tree / f"lib/{name}.in.h", tree / f"lib/{name}.h")

    flags = [*CFLAGS, "-isystem", str(Path(include).resolve()), *DEFINES, "-I", str(tree / "src"), "-I", str(tree / "lib")]
    units = [(tree / name, work / "o" / f"{i}-{Path(name).stem}.o", flags) for i, name in enumerate(SOURCES)]
    wasm.compile_all(cc, units)
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([ld, *LINK, "-o", output, *(str(obj) for _, obj, _ in units), libc], check=True)
    shutil.rmtree(work)


if __name__ == "__main__":
    main()
