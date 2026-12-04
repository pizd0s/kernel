#!/usr/bin/env python3
"""Build test_fetch's HTTP/3 server (tst/h3_server.cpp) for the kernel, as
bin/tools/make.py builds a program of the system, with nghttp3's headers
and its archive (lib/nghttp3).

    make.py <clang> <wasm-ld> <libc-include> <libc.a> <nghttp3 include.tar> <libnghttp3.a> <output.wasm> <source.cpp>
"""
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "dev"))

import wasm  # noqa: E402

CXXFLAGS = ["-O2", "-std=c++23", "-fno-exceptions", "-fno-rtti", "-nostdinc++", "-Wall", "-Wextra", "-Werror", "-DNGHTTP3_STATICLIB"]

LINK = ["--stack-first", "--max-memory=4294967296", "--export=__heap_base", "--export=__stack_pointer", "--gc-sections"]


def main():
    if len(sys.argv) != 9:
        raise SystemExit(__doc__)
    cc, ld, include, libc, headers, archive, output, source = sys.argv[1:9]
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(dir=output.parent, prefix=output.stem + "-") as work:
        work = Path(work)

        with tarfile.open(headers) as tar:
            tar.extractall(work / "deps", filter="data")

        flags = [*CXXFLAGS, "-I", str(work / "deps/include"), "-isystem", str(Path(include).resolve())]
        units = [(Path(source), work / "server.o", flags)]
        wasm.compile_all(cc, units)
        subprocess.run([ld, *LINK, "-o", str(output), str(work / "server.o"), archive, libc], check=True)


if __name__ == "__main__":
    main()
