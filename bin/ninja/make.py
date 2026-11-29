#!/usr/bin/env python3
"""Build ninja for the system, from its release tarball, on lib/cxx and lib/c.

    make.py <clang> <wasm-ld> <libc-include> <libc.a> <cxx-include.tar> <libc++.a> <ninja.tar.gz> <ninja.wasm>

What ninja's CMakeLists.txt would make of a POSIX system is made here:
its sources, with the lexer and the parser of depfiles as re2c left them
in the release, the POSIX ones of its subprocesses and its jobserver,
which wait by ppoll, and its browser of a build's graph, a script of
python3 (src/browse.py) the program carries as an array, which ninja's
own script of the host's shell makes of it (src/inline.sh). No
exceptions and no type information, as ninja builds itself.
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

DEFINES = ["-DUSE_PPOLL=1", "-DNINJA_HAVE_BROWSE", '-DNINJA_PYTHON="python3"']

CXXFLAGS = ["-O2", "-w", "-std=c++14", "-fno-exceptions", "-fno-rtti", "-nostdinc++"]

LINK = ["--stack-first", "--max-memory=4294967296", "--export=__heap_base", "--export=__stack_pointer", "--gc-sections"]

# CMakeLists.txt's libninja, libninja-re2c without re2c, the POSIX sources
# and ninja's own, with its browser.
SOURCES = ["build_log.cc", "build.cc", "clean.cc", "clparser.cc", "dyndep.cc", "dyndep_parser.cc", "debug_flags.cc",
           "deps_log.cc", "disk_interface.cc", "edit_distance.cc", "elide_middle.cc", "eval_env.cc", "graph.cc",
           "graphviz.cc", "jobserver.cc", "json.cc", "line_printer.cc", "manifest_parser.cc", "metrics.cc",
           "missing_deps.cc", "parser.cc", "real_command_runner.cc", "state.cc", "status_printer.cc",
           "string_piece_util.cc", "util.cc", "version.cc",
           "depfile_parser.cc", "lexer.cc",
           "jobserver-posix.cc", "subprocess-posix.cc",
           "ninja.cc", "browse.cc"]


def main():
    if len(sys.argv) != 9:
        raise SystemExit(__doc__)

    cc, ld, include, libc, cxx_include, libcxx, tarball, output = sys.argv[1:]
    work = Path(os.environ.get("TMPDIR") or "/tmp") / "ninja"
    shutil.rmtree(work, ignore_errors=True)
    tree = wasm.unpack(tarball, work / "src")
    src = tree / "src"

    with tarfile.open(cxx_include) as archive:
        archive.extractall(work / "cxx", filter="data")

    # browse.cc includes build/browse_py.h, the script as kBrowsePy.
    (work / "gen/build").mkdir(parents=True)

    with open(src / "browse.py", "rb") as script, open(work / "gen/build/browse_py.h", "wb") as header:
        subprocess.run(["sh", str(src / "inline.sh"), "kBrowsePy"], stdin=script, stdout=header, env={**os.environ, "LC_ALL": "C"}, check=True)

    flags = [*CXXFLAGS, "-isystem", str(work / "cxx/include/c++/v1"), "-isystem", str(Path(include).resolve()), *DEFINES,
             "-I", str(work / "gen")]
    units = [(src / name, work / "o" / f"{i}-{Path(name).stem}.o", flags) for i, name in enumerate(SOURCES)]
    wasm.compile_all(cc, units)
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([ld, *LINK, "-o", output, *(str(obj) for _, obj, _ in units), libcxx, libc], check=True)
    shutil.rmtree(work)


if __name__ == "__main__":
    main()
