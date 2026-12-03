#!/usr/bin/env python3
"""Build quic for the system: QUIC's sockets, quic.cpp and tls.cpp, with the
protocol's sources, against lib/c's headers and those of ngtcp2, picotls
and Mbed TLS (lib/ngtcp2, lib/picotls, lib/mbedtls), each its
include.tar; wasm-ld links them with the three's archives and libc.a.

    make.py <clang> <wasm-ld> <libc-include> <libc.a> <ngtcp2 include.tar> <libngtcp2.a> <picotls include.tar>
            <libpicotls.a> <mbedtls include.tar> <libmbedtls.a> <quic.wasm>
"""
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "dev"))

import wasm  # noqa: E402

CXXFLAGS = ["-O2", "-std=c++23", "-fno-exceptions", "-fno-rtti", "-nostdinc++", "-Wall", "-Wextra", "-Werror", "-DNGTCP2_STATICLIB"]

LINK = ["--stack-first", "--max-memory=4294967296", "--export=__heap_base", "--export=__stack_pointer", "--gc-sections"]


def main():
    if len(sys.argv) != 12:
        raise SystemExit(__doc__)
    cc, ld, include, libc = sys.argv[1:5]
    libraries = [(sys.argv[i], sys.argv[i + 1]) for i in (5, 7, 9)]
    output = Path(sys.argv[11])
    output.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(dir=output.parent, prefix="quic-") as work:
        work = Path(work)
        flags = [*CXXFLAGS, "-I", str(ROOT)]
        for i, (headers, _) in enumerate(libraries):
            with tarfile.open(headers) as archive:
                archive.extractall(work / str(i), filter="data")
            flags += ["-isystem", str(work / str(i) / "include")]
        flags += ["-isystem", str(Path(include).resolve())]
        sources = [HERE / "quic.cpp", HERE / "tls.cpp", *sorted((ROOT / "lib/protocol").glob("*.cpp"))]
        units = [(source, work / f"{i}-{source.stem}.o", flags) for i, source in enumerate(sources)]
        wasm.compile_all(cc, units, places=[work])
        archives = [archive for _, archive in libraries]
        subprocess.run([ld, *LINK, "-o", str(output), *(str(o) for _, o, _ in units), *archives, libc], check=True)


if __name__ == "__main__":
    main()
