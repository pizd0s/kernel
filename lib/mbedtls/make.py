#!/usr/bin/env python3
"""Build lib/mbedtls: Mbed TLS's library of its release tarball, for lib/c,
as bin/quic takes it: the cryptography picotls does TLS 1.3 and QUIC with
over PSA's interface, and X.509's certificates, parsed and verified; none
of Mbed TLS's own TLS.

    make.py <cc> <ar> <tarball> <libc-include> <libmbedtls.a> <include.tar>

mbedtls_config.h, ours, is the tarball's include/mbedtls/mbedtls_config.h
as the library is compiled and as include.tar has it, so a program of the
library includes the configuration it was built with. random.c is PSA's
random bytes, the kernel's (MBEDTLS_PSA_CRYPTO_EXTERNAL_RNG). Mbed TLS
knows a system of Unix by its compiler's macros, which wasm32 has none of:
its sources are compiled with __unix__, for <unistd.h>, gmtime_r and
clock_gettime. libmbedtls.a is library/'s every source, each compiled to
what the configuration keeps of it, and random.c. include.tar is
include/, mbedtls/ and psa/.
"""
import os
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "dev"))

import wasm  # noqa: E402

FLAGS = ["-O2", "-w", "-D__unix__", "-I", "include", "-I", "library"]


def main():
    cc, ar, tarball, libc_include, library, include_tar = sys.argv[1:7]
    work = Path(os.environ.get("TMPDIR") or "/tmp") / "libmbedtls"
    shutil.rmtree(work, ignore_errors=True)
    tree = wasm.unpack(tarball, work / "src")
    shutil.copy(HERE / "mbedtls_config.h", tree / "include/mbedtls/mbedtls_config.h")
    shutil.copy(HERE / "random.c", tree / "library/pizdos_random.c")
    sources = [str(path.relative_to(tree)) for path in sorted((tree / "library").glob("*.c"))]
    flags = FLAGS + ["-isystem", str(Path(libc_include).resolve())]
    wasm.library(cc, ar, tree, sources, flags, library, work)
    include = tree / "include"
    wasm.headers(include_tar, work / "out" / "include",
                 [(path, str(path.relative_to(include))) for part in ("mbedtls", "psa") for path in sorted((include / part).glob("*.h"))])


if __name__ == "__main__":
    main()
