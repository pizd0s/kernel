#!/usr/bin/env python3
"""Build dash for the system, from its release tarball, on lib/c, with
lib/edit's line editor and history.

    make.py <clang> <wasm-ld> <libc-include> <libc.a> <dash.tar.gz> <native tools>
            <libedit include.tar> <libedit.a> <libtinfo.a> <dash.wasm>

What dash's configure --with-libedit would make is made here: config.h is
ours (dash-config.h). The sources its build makes
its own generators make: mktokens and mkbuiltins, scripts of the host's
shell, and mkinit, mknodes, mksyntax and mksignames, programs the host's C
compiler makes and runs, by native tools, a JSON object of its cc,
cppflags and ldflags. The signals' names and numbers are lib/c's, which
mksignames reads in a signal.h made of lib/c's (dev/wasm.py's signals),
not in the host's. clang compiles dash for wasm32 against lib/c's headers and
libedit's, and wasm-ld links it with libedit.a, lib/ncurses's libtinfo.a,
libedit's terminal, and libc.a.
"""
import json
import os
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "dev"))

import wasm  # noqa: E402

DEFINES = ["-DBSD=1", "-DSHELL"]

CFLAGS = ["-O2", "-w"]

LINK = ["--stack-first", "--max-memory=4294967296", "--export=__heap_base", "--export=__stack_pointer", "--gc-sections"]

# src/Makefile.am's dash_CFILES, which mkinit reads too, and the sources
# the generators make.
SOURCES = ["alias.c", "arith_yacc.c", "arith_yylex.c", "cd.c", "error.c", "eval.c", "exec.c", "expand.c", "histedit.c",
           "input.c", "jobs.c", "mail.c", "main.c", "memalloc.c", "miscbltin.c", "mystring.c", "options.c", "parser.c",
           "redir.c", "show.c", "trap.c", "output.c", "bltin/printf.c", "system.c", "bltin/test.c", "bltin/times.c", "var.c"]
GENERATED = ["builtins.c", "init.c", "nodes.c", "signames.c", "syntax.c"]
HELPERS = ["mkinit", "mksyntax", "mknodes", "mksignames"]


def main():
    if len(sys.argv) != 11:
        raise SystemExit(__doc__)

    cc, ld, include, libc, tarball, native, edit_include, libedit, libtinfo, output = sys.argv[1:]
    native = json.loads(native)
    work = Path(os.environ.get("TMPDIR") or "/tmp") / "dash"
    shutil.rmtree(work, ignore_errors=True)
    tree = wasm.unpack(tarball, work / "src")
    src = tree / "src"
    shutil.copy(HERE / "dash-config.h", tree / "config.h")

    with tarfile.open(edit_include) as archive:
        archive.extractall(work / "edit", filter="data")

    flags = ["-isystem", str(Path(include).resolve()), "-include", str(tree / "config.h"), *DEFINES, "-I", str(src), "-I", str(tree),
             "-I", str(work / "edit" / "include")]
    scripts = {**os.environ, "TMPDIR": str(work), "LC_ALL": "C"}
    subprocess.run(["sh", "mktokens"], cwd=src, env=scripts, check=True)
    subprocess.run([cc, *wasm.CFLAGS, *flags, "-E", "-P", "-x", "c", "-o", "builtins.def", "builtins.def.in"], cwd=src, check=True)
    subprocess.run(["sh", "mkbuiltins", "builtins.def"], cwd=src, env=scripts, check=True)

    wasm.signals(cc, include, work / "signals")

    for helper in HELPERS:
        subprocess.run([native["cc"], "-I", str(work / "signals"), *native["cppflags"], *DEFINES, "-I", ".", "-O2", "-w", f"{helper}.c",
                        "-o", helper, *native["ldflags"]], cwd=src, check=True)

    subprocess.run(["./mkinit", *SOURCES], cwd=src, check=True)
    subprocess.run(["./mknodes", "nodetypes", "nodes.c.pat"], cwd=src, check=True)
    subprocess.run(["./mksyntax"], cwd=src, check=True)
    subprocess.run(["./mksignames"], cwd=src, check=True)
    units = [(src / name, work / "o" / f"{i}-{Path(name).stem}.o", [*CFLAGS, *flags]) for i, name in enumerate(SOURCES + GENERATED)]
    wasm.compile_all(cc, units)
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([ld, *LINK, "-o", output, *(str(obj) for _, obj, _ in units), libedit, libtinfo, libc], check=True)
    shutil.rmtree(work)


if __name__ == "__main__":
    main()
