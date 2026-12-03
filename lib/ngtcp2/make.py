#!/usr/bin/env python3
"""Build lib/ngtcp2: ngtcp2's library of its release tarball, for lib/c,
QUIC's protocol as bin/quic runs it, with picotls's (lib/picotls) under
its handshake and Mbed TLS's (lib/mbedtls) under that.

    make.py <cc> <ar> <tarball> <libc-include> <picotls include.tar> <mbedtls include.tar> <libngtcp2.a> <include.tar>

libngtcp2.a is lib/'s every source, ngtcp2's crypto/shared.c and its
helper of picotls's, crypto/picotls/picotls.c, which names picotls's
backend of OpenSSL's: its AEADs, its hash, its ciphers of the headers'
protection and its random bytes are those of picotls's backend of Mbed
TLS's here (BACKEND), which has ChaCha20 and Poly1305 always. What
autoconf would find of lib/c is given (FLAGS); the library is static,
NGTCP2_STATICLIB, and so is a program of it. include.tar is include/,
ngtcp2/ of lib/includes and crypto/includes: ngtcp2.h, version.h,
ngtcp2_crypto.h and ngtcp2_crypto_picotls.h.
"""
import os
import shutil
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "dev"))

import wasm  # noqa: E402

FLAGS = ["-O2", "-w", "-DNGTCP2_STATICLIB", "-DHAVE_ARPA_INET_H=1", "-DHAVE_NETINET_IN_H=1", "-DHAVE_UNISTD_H=1",
         "-DHAVE_ENDIAN_H=1", "-DHAVE_DECL_BE64TOH=1", "-DHAVE_EXPLICIT_BZERO=1", "-DPTLS_OPENSSL_HAVE_CHACHA20_POLY1305=1",
         "-I", "lib", "-I", "lib/includes", "-I", "crypto", "-I", "crypto/includes"]

# The helper of picotls's, of its backend of OpenSSL's, made one of Mbed
# TLS's: each name the count of its places, so a helper of another
# release, whose places differ, stops the build.
HELPER = "crypto/picotls/picotls.c"
BACKEND = [("#include <picotls/openssl.h>", "#include <picotls/mbedtls.h>", 1), ("ptls_openssl_", "ptls_mbedtls_", 28)]
HEADERS = ["lib/includes/ngtcp2/ngtcp2.h", "lib/includes/ngtcp2/version.h", "crypto/includes/ngtcp2/ngtcp2_crypto.h",
           "crypto/includes/ngtcp2/ngtcp2_crypto_picotls.h"]


def backend(path):
    text = path.read_text()

    for old, new, count in BACKEND:
        if text.count(old) != count:
            raise SystemExit(f"ngtcp2: {path.name} has {text.count(old)} of {old!r}, not {count}")

        text = text.replace(old, new)

    path.write_text(text)


def main():
    cc, ar, tarball, libc_include, picotls_include, mbedtls_include, library, include_tar = sys.argv[1:9]
    work = Path(os.environ.get("TMPDIR") or "/tmp") / "libngtcp2"
    shutil.rmtree(work, ignore_errors=True)
    tree = wasm.unpack(tarball, work / "src")
    backend(tree / HELPER)

    for name, archive_path in (("picotls", picotls_include), ("mbedtls", mbedtls_include)):
        with tarfile.open(archive_path) as archive:
            archive.extractall(work / name, filter="data")

    sources = [str(path.relative_to(tree)) for path in sorted((tree / "lib").glob("*.c"))] + ["crypto/shared.c", HELPER]
    flags = FLAGS + ["-I", str(work / "picotls" / "include"), "-I", str(work / "mbedtls" / "include"),
                     "-isystem", str(Path(libc_include).resolve())]
    wasm.library(cc, ar, tree, sources, flags, library, work)
    wasm.headers(include_tar, work / "out" / "include", [(tree / header, f"ngtcp2/{Path(header).name}") for header in HEADERS])


if __name__ == "__main__":
    main()
