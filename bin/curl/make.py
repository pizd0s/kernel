#!/usr/bin/env python3
"""Build curl for the system, from its release tarball, on lib/c: libcurl
and the curl tool in one module.

    make.py <clang> <wasm-ld> <libc-include> <libc.a> <curl.tar.xz> <curl.wasm> [<include.tar> <library.a>]...

What curl's CMake would make, cross-compiling for the system, is made
here: curl_config.h is ours (bin/curl/curl_config.h), what that CMake
finds of lib/c. libcurl's sources are lib/Makefile.inc's CSOURCES, each
compiled as a static libcurl's, BUILDING_LIBCURL; the tool's are
src/Makefile.inc's CURL_CFILES and the manual the release made of its
pages, tool_hugehelp.c, compressed, which the tool unpacks by zlib; its
curlx functions are libcurl's. The libraries after, each its include.tar
and its archive, are Mbed TLS's, its TLS, nghttp2's HTTP/2, zlib's and
zstd's, which the transfers' encodings are of.
"""
import os
import re
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "dev"))

import wasm  # noqa: E402

CFLAGS = ["-O2", "-w", "-DHAVE_CONFIG_H", "-DCURL_STATICLIB"]

LINK = ["--stack-first", "--max-memory=4294967296", "--export=__heap_base", "--export=__stack_pointer", "--gc-sections"]


def variables(path):
    """The lists of an automake fragment, NAME = words, a line continued by
    its backslash: the words of a name, $(NAME) of another expanded."""
    values = {}

    for line in path.read_text().replace("\\\n", " ").split("\n"):
        if m := re.match(r"([A-Za-z_][A-Za-z0-9_]*)\s*=(.*)$", line):
            values[m.group(1)] = m.group(2).split()

    def expand(name):
        words = []

        for item in values[name]:
            m = re.fullmatch(r"\$\((\w+)\)", item)
            words += expand(m.group(1)) if m else [item]

        return words

    return expand


def main():
    if len(sys.argv) < 7 or len(sys.argv) % 2 != 1:
        raise SystemExit(__doc__)

    cc, ld, include, libc, tarball, output = sys.argv[1:7]
    libraries = list(zip(sys.argv[7::2], sys.argv[8::2]))
    work = Path(os.environ.get("TMPDIR") or "/tmp") / "curl"
    shutil.rmtree(work, ignore_errors=True)
    tree = wasm.unpack(tarball, work / "src")
    shutil.copy(HERE / "curl_config.h", tree / "lib/curl_config.h")

    for headers, _ in libraries:
        with tarfile.open(headers) as archive:
            archive.extractall(work / "deps", filter="data")

    flags = [*CFLAGS, "-isystem", str(Path(include).resolve()), "-I", str(work / "deps/include"), "-I", str(tree / "include"),
             "-I", str(tree / "lib")]
    lib = [f"lib/{name}" for name in variables(tree / "lib/Makefile.inc")("CSOURCES")]
    tool = [f"src/{name}" for name in variables(tree / "src/Makefile.inc")("CURL_CFILES")] + ["src/tool_hugehelp.c"]
    units = [(tree / name, work / "o" / f"{i}-{Path(name).stem}.o", [*flags, "-DBUILDING_LIBCURL"]) for i, name in enumerate(lib)]
    units += [(tree / name, work / "o" / f"{len(lib) + i}-{Path(name).stem}.o", [*flags, "-I", str(tree / "src")])
              for i, name in enumerate(tool)]
    wasm.compile_all(cc, units)
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([ld, *LINK, "-o", output, *(str(obj) for _, obj, _ in units), *(archive for _, archive in libraries), libc], check=True)
    shutil.rmtree(work)


if __name__ == "__main__":
    main()
