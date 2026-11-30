#!/usr/bin/env python3
"""Build GNU awk for the system, from its release tarball, on lib/c.

    make.py <clang> <wasm-ld> <libc-include> <libc.a> <gawk.tar.xz> <gawk.wasm>

What gawk's configure --disable-extensions --disable-nls --disable-mpfr
--disable-pma --without-readline would make is made here: config.h is
ours (gawk-config.h), what that configure finds when it runs in the
system. gawk's sources are its Makefile.am's, the parsers as bison left
them in the release, and its support library's, the matchers of regular
expressions it brings. The awk files of a program's -i and @include are
sought in the realm's share/awk.

The system has this awk for what busybox's is not enough for: FreeBSD's
scripts, which the network's server is made by (bin/inet), print by a
width that is an argument and match a brace that begins no interval.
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

# gawk's err is its own, of other arguments than lib/c's of err.h.
DEFINES = ["-DHAVE_CONFIG_H", "-DGAWK", "-Derr=gawk_err", f'-DDEFPATH=".:{REALM}/share/awk"', f'-DDEFLIBPATH="{REALM}/lib/gawk"',
           '-DSHLIBEXT="so"', f'-DLOCALEDIR="{REALM}/share/locale"']

CFLAGS = ["-O2", "-w"]

LINK = ["--stack-first", "--max-memory=4294967296", "--export=__heap_base", "--export=__stack_pointer", "--gc-sections"]

# Makefile.am's base_sources, awkgram.y and command.y as the release has
# them compiled, and support/Makefile.am's libsupport_a_SOURCES without the
# persistent allocator.
SOURCES = ["array.c", "awkgram.c", "builtin.c", "cint_array.c", "command.c", "debug.c", "eval.c", "ext.c", "field.c", "floatcomp.c",
           "gawkapi.c", "gawkmisc.c", "int_array.c", "io.c", "main.c", "mpfr.c", "msg.c", "node.c", "printf.c", "profile.c", "re.c",
           "replace.c", "str_array.c", "symbol.c", "version.c",
           "support/dfa.c", "support/getopt.c", "support/getopt1.c", "support/localeinfo.c", "support/minrx.c", "support/random.c",
           "support/regex.c", "support/malloc/dynarray_at_failure.c", "support/malloc/dynarray_emplace_enlarge.c",
           "support/malloc/dynarray_finalize.c", "support/malloc/dynarray_resize.c", "support/malloc/dynarray_resize_clear.c"]


def main():
    if len(sys.argv) != 7:
        raise SystemExit(__doc__)

    cc, ld, include, libc, tarball, output = sys.argv[1:]
    work = Path(os.environ.get("TMPDIR") or "/tmp") / "gawk"
    shutil.rmtree(work, ignore_errors=True)
    tree = wasm.unpack(tarball, work / "src")
    shutil.copy(HERE / "gawk-config.h", tree / "config.h")
    flags = [*CFLAGS, "-isystem", str(Path(include).resolve()), *DEFINES, "-I", str(tree), "-I", str(tree / "support")]
    units = [(tree / name, work / "o" / f"{i}-{Path(name).stem}.o", flags) for i, name in enumerate(SOURCES)]
    wasm.compile_all(cc, units)
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([ld, *LINK, "-o", output, *(str(obj) for _, obj, _ in units), libc], check=True)
    shutil.rmtree(work)


if __name__ == "__main__":
    main()
