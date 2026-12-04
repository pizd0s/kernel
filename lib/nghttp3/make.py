#!/usr/bin/env python3
"""Build lib/nghttp3: nghttp3's library of its release tarball, for lib/c,
HTTP/3's framing and QPACK over the streams of any QUIC's, which curl
speaks HTTP/3 with over QUIC's sockets, quic's (bin/curl, bin/quic).

    make.py <cc> <ar> <tarball> <libc-include> <libnghttp3.a> <include.tar>

libnghttp3.a is lib/Makefile.am's OBJECTS: lib/'s every source and
sfparse's, structured fields' parser. What autoconf would find of lib/c
is given (FLAGS), its be64toh of endian.h; the library is static,
NGHTTP3_STATICLIB, and so is a program of it. include.tar is include/,
nghttp3/ of lib/includes: nghttp3.h and version.h, the version the
release made of its .in.
"""
import os
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "dev"))

import wasm  # noqa: E402

FLAGS = ["-O2", "-w", "-DNGHTTP3_STATICLIB", "-DBUILDING_NGHTTP3", "-DHAVE_ARPA_INET_H=1", "-DHAVE_NETINET_IN_H=1",
         "-DHAVE_UNISTD_H=1", "-DHAVE_ENDIAN_H=1", "-DHAVE_DECL_BE64TOH=1", "-I", "lib", "-I", "lib/includes"]
HEADERS = ["lib/includes/nghttp3/nghttp3.h", "lib/includes/nghttp3/version.h"]


def main():
    cc, ar, tarball, libc_include, library, include_tar = sys.argv[1:7]
    work = Path(os.environ.get("TMPDIR") or "/tmp") / "libnghttp3"
    shutil.rmtree(work, ignore_errors=True)
    tree = wasm.unpack(tarball, work / "src")
    sources = [str(path.relative_to(tree)) for path in sorted((tree / "lib").glob("*.c"))] + ["lib/sfparse/sfparse.c"]
    flags = FLAGS + ["-isystem", str(Path(libc_include).resolve())]
    wasm.library(cc, ar, tree, sources, flags, library, work)
    wasm.headers(include_tar, work / "out" / "include", [(tree / header, f"nghttp3/{Path(header).name}") for header in HEADERS])


if __name__ == "__main__":
    main()
