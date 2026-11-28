#!/usr/bin/env python3
"""Build lib/edit: libedit, NetBSD's line editor and history as its
portable release has them, for lib/c, its terminal lib/ncurses's libtinfo.

    make.py <cc> <ar> <tarball> <libc-include> <tinfo include.tar> <libedit.a> <include.tar>

What its configure would make is made here: config.h is ours, and its
sources are those configure picks of lib/c: vis and unvis its own, which
lib/c has not. The headers of the editor's functions makelist makes, a
script of the host's shell and awk, as src/Makefile.am has it.
include.tar is include/: histedit.h and editline/readline.h.
"""
import os
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "dev"))

import wasm  # noqa: E402

SOURCES = ["chared.c", "common.c", "el.c", "eln.c", "emacs.c", "hist.c", "keymacro.c", "map.c", "chartype.c", "parse.c",
           "prompt.c", "read.c", "refresh.c", "search.c", "sig.c", "terminal.c", "tty.c", "vi.c", "reallocarr.c", "wcsdup.c",
           "tokenizer.c", "tokenizern.c", "history.c", "historyn.c", "filecomplete.c", "readline.c", "literal.c", "vis.c",
           "unvis.c"]

# src/Makefile.am's BUILT_SOURCES: each makelist's arguments.
MADE = {"vi.h": ["-h", "vi.c"], "emacs.h": ["-h", "emacs.c"], "common.h": ["-h", "common.c"],
        "fcns.h": ["-fh", "vi.h", "emacs.h", "common.h"], "help.h": ["-bh", "vi.c", "emacs.c", "common.c"],
        "func.h": ["-fc", "vi.h", "emacs.h", "common.h"]}


def main():
    if len(sys.argv) != 8:
        raise SystemExit(__doc__)

    cc, ar, tarball, libc_include, tinfo_include, library, include_tar = sys.argv[1:]
    work = Path(os.environ.get("TMPDIR") or "/tmp") / "libedit"
    shutil.rmtree(work, ignore_errors=True)
    tree = wasm.unpack(tarball, work / "src")
    src = tree / "src"
    shutil.copy(HERE / "config.h", tree / "config.h")

    with tarfile.open(tinfo_include) as archive:
        archive.extractall(work / "tinfo", filter="data")

    for name, arguments in MADE.items():
        made = subprocess.run(["sh", "./makelist", *arguments], cwd=src, check=True, capture_output=True,
                              env={**os.environ, "AWK": "awk", "LC_ALL": "C"})
        (src / name).write_bytes(made.stdout)

    flags = ["-O2", "-w", "-DHAVE_CONFIG_H", "-I", str(src), "-I", str(tree), "-I", str(work / "tinfo" / "include"),
             "-isystem", str(Path(libc_include).resolve())]
    wasm.library(cc, ar, src, SOURCES, flags, library, work)
    wasm.headers(include_tar, work / "out" / "include",
                 [(src / "histedit.h", "histedit.h"), (src / "editline" / "readline.h", "editline/readline.h")])
    shutil.rmtree(work)


if __name__ == "__main__":
    main()
