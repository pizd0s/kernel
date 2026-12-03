#!/usr/bin/env python3
"""Build lib/picotls: picotls's library of its tree at a commit, for lib/c,
with Mbed TLS's (lib/mbedtls) under its cryptography: TLS 1.3 alone, made
for QUIC, which bin/quic does over ngtcp2 (lib/ngtcp2).

    make.py <cc> <ar> <tarball> <libc-include> <mbedtls include.tar> <libpicotls.a> <include.tar>

libpicotls.a is lib/'s core, picotls.c, hpke.c and pembase64.c, and its
backend of Mbed TLS's, mbedtls.c: the hashes, the ciphers, the AEADs, the
cipher suites and the key exchanges over PSA's interface. Not
mbedtls_sign.c, whose keys are parsed by its own hand: bin/quic signs and
verifies with Mbed TLS's own parsers. Nor minicrypto, OpenSSL's, fusion,
or the compression of certificates. include.tar is include/, picotls.h
and picotls/.
"""
import os
import shutil
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "dev"))

import wasm  # noqa: E402

SOURCES = ["lib/picotls.c", "lib/hpke.c", "lib/pembase64.c", "lib/mbedtls.c"]
FLAGS = ["-O2", "-w", "-I", "include"]


def main():
    cc, ar, tarball, libc_include, mbedtls_include, library, include_tar = sys.argv[1:8]
    work = Path(os.environ.get("TMPDIR") or "/tmp") / "libpicotls"
    shutil.rmtree(work, ignore_errors=True)
    tree = wasm.unpack(tarball, work / "src")

    with tarfile.open(mbedtls_include) as archive:
        archive.extractall(work / "mbedtls", filter="data")

    flags = FLAGS + ["-I", str(work / "mbedtls" / "include"), "-isystem", str(Path(libc_include).resolve())]
    wasm.library(cc, ar, tree, SOURCES, flags, library, work)
    include = tree / "include"
    wasm.headers(include_tar, work / "out" / "include",
                 [(include / "picotls.h", "picotls.h"), *((path, f"picotls/{path.name}") for path in sorted((include / "picotls").glob("*.h")))])


if __name__ == "__main__":
    main()
