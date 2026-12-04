#!/usr/bin/env python3
"""Build lib/nghttp2: nghttp2's library of its release tarball, for lib/c,
HTTP/2's framing and HPACK, which curl speaks HTTP/2 with (bin/curl).

    make.py <cc> <ar> <tarball> <libc-include> <libnghttp2.a> <include.tar>

libnghttp2.a is lib/Makefile.am's OBJECTS, lib/'s every source. What
autoconf would find of lib/c is given (FLAGS): the monotonic clock of a
time in seconds; the library is static, NGHTTP2_STATICLIB, and so is a
program of it. include.tar is include/, nghttp2/ of lib/includes:
nghttp2.h and nghttp2ver.h, the version the release made of its .in.
"""
import os
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "dev"))

import wasm  # noqa: E402

FLAGS = ["-O2", "-w", "-DNGHTTP2_STATICLIB", "-DBUILDING_NGHTTP2", "-DHAVE_ARPA_INET_H=1", "-DHAVE_NETINET_IN_H=1",
         "-DHAVE_CLOCK_GETTIME=1", "-DHAVE_DECL_CLOCK_MONOTONIC=1", "-I", "lib", "-I", "lib/includes"]
HEADERS = ["lib/includes/nghttp2/nghttp2.h", "lib/includes/nghttp2/nghttp2ver.h"]


def main():
    cc, ar, tarball, libc_include, library, include_tar = sys.argv[1:7]
    work = Path(os.environ.get("TMPDIR") or "/tmp") / "libnghttp2"
    shutil.rmtree(work, ignore_errors=True)
    tree = wasm.unpack(tarball, work / "src")
    sources = [str(path.relative_to(tree)) for path in sorted((tree / "lib").glob("*.c"))]
    flags = FLAGS + ["-isystem", str(Path(libc_include).resolve())]
    wasm.library(cc, ar, tree, sources, flags, library, work)
    wasm.headers(include_tar, work / "out" / "include", [(tree / header, f"nghttp2/{Path(header).name}") for header in HEADERS])


if __name__ == "__main__":
    main()
