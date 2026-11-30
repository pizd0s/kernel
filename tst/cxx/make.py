#!/usr/bin/env python3
"""Build a program of test_cxx's against lib/cxx and lib/c.

    make.py <cc> <wasm-ld> <source.cpp> <libc-include> <libc.a> <cxx-include.tar> <libc++.a> <program.wasm> [exceptions]

With exceptions the program is one that throws (dev/wasm.py's EXCEPTIONS),
and the library lib/cxx's of them; else it is compiled without, as the
system's own programs are.
"""
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "dev"))

import wasm  # noqa: E402

LINK = ["--stack-first", "--max-memory=4294967296", "--export=__heap_base",
        "--export=__stack_pointer", "--gc-sections"]


def main():
    cc, ld, source, include, libc, cxx_include, libcxx, output, *mode = sys.argv[1:]
    exceptions = wasm.EXCEPTIONS if mode == ["exceptions"] else ["-fno-exceptions"]

    with tempfile.TemporaryDirectory() as tmp:
        with tarfile.open(cxx_include) as archive:
            archive.extractall(tmp, filter="data")

        obj = Path(tmp) / "check.o"
        wasm.compile_all(cc, [(Path(source), obj, ["-O2", "-std=c++23", *exceptions, "-nostdinc++",
                                                   "-isystem", str(Path(tmp) / "include/c++/v1"),
                                                   "-isystem", str(Path(include).resolve())])])
        Path(output).parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([ld, *LINK, "-o", output, str(obj), libcxx, libc], check=True)


if __name__ == "__main__":
    main()
