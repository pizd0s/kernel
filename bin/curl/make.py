#!/usr/bin/env python3
"""Build curl for the system, from its release tarball, on lib/c: libcurl
and the curl tool in one module.

    make.py <clang> <wasm-ld> <libc-include> <libc.a> <curl.tar.xz> <curl.wasm> [<include.tar> <library.a>]...

What curl's CMake would make, cross-compiling for the system, is made
here: curl_config.h is ours (bin/curl/curl_config.h), what that CMake
finds of lib/c. libcurl's sources are lib/Makefile.inc's CSOURCES, each
compiled as a static libcurl's, BUILDING_LIBCURL, and cf-quic.c, ours,
HTTP/3 over the system's QUIC sockets, quic's (bin/quic), which curl has
no backend of: it is put in lib/vquic with its header, a QUIC socket is
IPPROTO_QUIC's, curl_setup.h has HTTP/3 of it with nghttp3's, and vquic.c
creates its filter and says its version (PATCHES). The tool's sources are
src/Makefile.inc's CURL_CFILES and the manual the release made of its
pages, tool_hugehelp.c, compressed, which the tool unpacks by zlib; its
curlx functions are libcurl's. The libraries after, each its include.tar
and its archive, are Mbed TLS's, its TLS, nghttp2's HTTP/2, nghttp3's
HTTP/3, zlib's and zstd's, which the transfers' encodings are of.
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

# Each the file, the text of its places, their count and what each
# becomes: a release whose places differ stops the build.
PATCHES = [
    ("lib/curl_setup.h", "#if (defined(USE_NGTCP2) && defined(USE_NGHTTP3)) || defined(USE_QUICHE)\n", 1,
     "#if (defined(USE_NGTCP2) && defined(USE_NGHTTP3)) || defined(USE_QUICHE) || \\\n"
     "  (defined(USE_QUIC_SOCKETS) && defined(USE_NGHTTP3))\n"),
    ("lib/cfilters.c", "  default: /* UDP and QUIC */\n    return IPPROTO_UDP;\n", 1,
     "#ifdef USE_QUIC_SOCKETS\n  case TRNSPRT_QUIC:\n    return 261; /* IPPROTO_QUIC, linux/quic.h's */\n#endif\n"
     "  default: /* UDP and QUIC */\n    return IPPROTO_UDP;\n"),
    ("lib/vquic/vquic.c", '#include "vquic/cf-quiche.h"\n', 1, '#include "vquic/cf-quiche.h"\n#include "vquic/cf-quic.h"\n'),
    ("lib/vquic/vquic.c", "#elif defined(USE_QUICHE)\n  Curl_quiche_ver(p, len);\n", 1,
     "#elif defined(USE_QUICHE)\n  Curl_quiche_ver(p, len);\n#elif defined(USE_QUIC_SOCKETS)\n  Curl_quic_sockets_ver(p, len);\n"),
    ("lib/vquic/vquic.c", "#elif defined(USE_QUICHE)\n  return Curl_cf_quiche_create(pcf, data, origin, peer, conn, addr);\n", 1,
     "#elif defined(USE_QUICHE)\n  return Curl_cf_quiche_create(pcf, data, origin, peer, conn, addr);\n"
     "#elif defined(USE_QUIC_SOCKETS)\n  return Curl_cf_quic_sockets_create(pcf, data, origin, peer, conn, addr);\n"),
    # the branch of no backend's, which no build of curl's compiles
    ("lib/vquic/vquic.c", "  (void)cf)\n", 1, "  (void)cf;\n"),
]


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

    for name in ("cf-quic.c", "cf-quic.h"):
        shutil.copy(HERE / name, tree / "lib/vquic" / name)

    for name, old, count, new in PATCHES:
        path = tree / name
        text = path.read_text()

        if text.count(old) != count:
            raise SystemExit(f"curl: {name} has {text.count(old)} of {old!r}, not {count}")

        path.write_text(text.replace(old, new))

    for headers, _ in libraries:
        with tarfile.open(headers) as archive:
            archive.extractall(work / "deps", filter="data")

    flags = [*CFLAGS, "-isystem", str(Path(include).resolve()), "-I", str(work / "deps/include"), "-I", str(tree / "include"),
             "-I", str(tree / "lib")]
    lib = [f"lib/{name}" for name in [*variables(tree / "lib/Makefile.inc")("CSOURCES"), "vquic/cf-quic.c"]]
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
