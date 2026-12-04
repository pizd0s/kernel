#!/usr/bin/env python3
"""Build GNU wget for the system, from its release tarball, on lib/c.

    make.py <clang> <wasm-ld> <libc-include> <libc.a> <wget.tar.gz> <wget.wasm> [<include.tar> <library.a>]...

What wget's configure would make is made here: config.h is ours
(wget-config.h), what that configure finds of lib/c cross-compiling for
the system, with TLS of Mbed TLS's, which wget has no backend of beside
its GnuTLS's and OpenSSL's: mbedtls.c, ours, is put in src/, wget.h
counts HAVE_MBEDTLS among the libraries of TLS and build_info.c names it
(PATCHES). version.c is made as wget's Makefile makes it, of the version
alone, and css-url.c declares flex's yylex_destroy as flex makes it, an
int's, which a call of another type of traps here. wget's sources are
src/Makefile.am's wget_SOURCES and OPIE's; of its gnulib (lib), the few
modules lib/c has nothing of (GNULIB), and xalloc_die ours
(xalloc-die.c), as gnulib's calls error(), which lib/c has none of. lib/
is searched after the system's headers, so that lib/c's <regex.h> is
found and not gnulib's, whose functions are not compiled; gnulib's
replacements of the system's headers are none, and config.h declares the
little of them wget's sources use. The libraries after, each its
include.tar and its archive, are Mbed TLS's, its TLS, and zlib's, a
transfer's gzip.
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

REALM = "/pzd/realm/system"

CFLAGS = ["-O2", "-w", "-DHAVE_CONFIG_H", '-DSYSTEM_WGETRC="/etc/wgetrc"', f'-DLOCALEDIR="{REALM}/share/locale"']

LINK = ["--stack-first", "--max-memory=4294967296", "--export=__heap_base", "--export=__stack_pointer", "--gc-sections"]

# What gnulib has that lib/c has not, of what wget's sources call.
GNULIB = ["base32.c", "basename-lgpl.c", "basename.c", "c-ctype.c", "c-strcasecmp.c", "c-strncasecmp.c", "exitfail.c",
          "group-member.c", "localcharset.c", "md5.c", "quotearg.c", "sha1-stream.c", "sha1.c", "sha256.c", "tmpdir.c", "xmalloc.c",
          "xmemdup0.c", "xstrndup.c"]

# Each the text of a file, the count of its places and what it becomes:
# a release whose places differ stops the build.
PATCHES = [
    ("src/wget.h", "#if defined HAVE_LIBSSL || defined HAVE_LIBSSL32 || defined HAVE_LIBGNUTLS\n", 1,
     "#if defined HAVE_LIBSSL || defined HAVE_LIBSSL32 || defined HAVE_LIBGNUTLS || defined HAVE_MBEDTLS\n"),
    ("src/build_info.c", '#elif defined HAVE_LIBGNUTLS\n  "+ssl/gnutls",\n', 1,
     '#elif defined HAVE_LIBGNUTLS\n  "+ssl/gnutls",\n#elif defined HAVE_MBEDTLS\n  "+ssl/mbedtls",\n'),
    # flex's yylex_destroy returns an int: a call of another type is a
    # trap in WebAssembly, whose linker makes it one.
    ("src/css-url.c", "extern void yylex_destroy(void);\n", 1, "extern int yylex_destroy(void);\n"),
]


def sources(makefile):
    """wget_SOURCES' first list, the one no condition has: its C files."""
    text = makefile.read_text().replace("\\\n", " ")
    words = re.search(r"^wget_SOURCES\s*=(.*)$", text, re.M).group(1).split()

    return [word for word in words if word.endswith(".c")]


def main():
    if len(sys.argv) < 7 or len(sys.argv) % 2 != 1:
        raise SystemExit(__doc__)

    cc, ld, include, libc, tarball, output = sys.argv[1:7]
    libraries = list(zip(sys.argv[7::2], sys.argv[8::2]))
    work = Path(os.environ.get("TMPDIR") or "/tmp") / "wget"
    shutil.rmtree(work, ignore_errors=True)
    tree = wasm.unpack(tarball, work / "src")
    shutil.copy(HERE / "wget-config.h", tree / "src/config.h")
    shutil.copy(HERE / "mbedtls.c", tree / "src/mbedtls.c")
    shutil.copy(HERE / "xalloc-die.c", tree / "lib/xalloc-die.c")

    for name, old, count, new in PATCHES:
        path = tree / name
        text = path.read_text()

        if text.count(old) != count:
            raise SystemExit(f"wget: {name} has {text.count(old)} of {old!r}, not {count}")

        path.write_text(text.replace(old, new))

    version = re.search(r'#define VERSION "([^"]+)"', (HERE / "wget-config.h").read_text()).group(1)
    (tree / "src/version.c").write_text('#include "version.h"\n'
                                        f'const char *version_string = "{version}";\n'
                                        'const char *compilation_string = "clang";\n'
                                        'const char *link_string = "wasm-ld";\n')

    for headers, _ in libraries:
        with tarfile.open(headers) as archive:
            archive.extractall(work / "deps", filter="data")

    flags = [*CFLAGS, "-isystem", str(Path(include).resolve()), "-I", str(work / "deps/include"), "-I", str(tree / "src"),
             "-idirafter", str(tree / "lib")]
    names = [f"src/{name}" for name in [*sources(tree / "src/Makefile.am"), "ftp-opie.c", "mbedtls.c", "version.c"]]
    names += [f"lib/{name}" for name in [*GNULIB, "xalloc-die.c"]]
    units = [(tree / name, work / "o" / f"{i}-{Path(name).stem}.o", flags) for i, name in enumerate(names)]
    wasm.compile_all(cc, units)
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([ld, *LINK, "-o", output, *(str(obj) for _, obj, _ in units), *(archive for _, archive in libraries), libc], check=True)
    shutil.rmtree(work)


if __name__ == "__main__":
    main()
