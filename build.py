import build
import json
import os
import re
import shlex
import shutil


def tool(name):
    path = shutil.which(name)

    if path is None:
        raise RuntimeError(f"{name} is not on PATH")

    return path


def touch(path):
    return [
        "python3",
        "-c",
        f"from pathlib import Path; p=Path(r'{path}'); p.parent.mkdir(parents=True, exist_ok=True); p.touch()",
    ]


# Tool paths are absolute in every command line, so a toolchain change is a
# node UID change.
CLANG = tool("clang")
CLANGXX = tool("clang++")
LLVM_AR = tool("llvm-ar")
LLVM_RANLIB = tool("llvm-ranlib")
LLVM_NM = tool("llvm-nm")
WASM_LD = tool("wasm-ld")
GO = tool("go")

BUSYBOX = "1.36.1"
E2FSPROGS = "1.47.4"
DOOMGENERIC = "e257a09527062bfb986b6e5e0780839b6cbd5b71"
PYTHON = "3.14.10"
STR = "e96fca3f07464a01a4a0f52deb0f6e69be293bd3"
LLVM = "23.1.5"
FREEBSD = "14.3"
OPTIMIZED_ROUTINES = "26.07"
MC = "4.8.33"
DASH = "0.5.13.6"
BASH = "5.3"
LIBEDIT = "20260512-3.1"
GLIB = "2.90.1"
SLANG = "2.3.3"
PCRE2 = "10.49"
NCURSES = "6.6"
FSTACK = "2.0"
MAKE = "4.4.1"
NINJA = "1.13.2"
CMAKE = "3.31.6"
GAWK = "5.4.0"
ZLIB = "1.3.2"
BZIP2 = "1.0.8"
XZ = "5.8.4"
ZSTD = "1.5.7"
# SQLite 3.54.1, as its download names it, and the year of its directory.
SQLITE = "3540100"
SQLITE_YEAR = "2026"
# QUIC's (bin/quic): ngtcp2's release, picotls at the commit ngtcp2's own
# builds pin, and Mbed TLS's release of long-term support.
NGTCP2 = "1.26.0"
PICOTLS = "a2d95de4c875d6dcb27658e476e3b624f4381bf0"
MBEDTLS = "3.6.8"
# curl and wget (bin/curl, bin/wget): curl's release, with nghttp2's
# HTTP/2 and nghttp3's HTTP/3 under it, GNU wget's, and the authorities a
# client trusts, Mozilla's, as curl's site extracts them, of that day.
CURL = "8.23.0"
NGHTTP2 = "1.71.0"
NGHTTP3 = "1.19.0"
WGET = "1.25.0"
CACERT = "2026-12-03"


# The host's C compiler, for the programs a build makes and runs as it
# goes: its clang, CPPFLAGS and LDFLAGS.
NATIVE_TOOLS = json.dumps({"cc": CLANG, "cppflags": build.cppflags, "ldflags": build.ldflags})


def fetch(name, url, sha256, output):
    return command(
        name=name,
        local=True,
        inputs=["$(S)/dev/fetch.py"],
        outputs=[output],
        cmd=["python3", "$(S)/dev/fetch.py", url, sha256, output],
        descr="FE",
        color="blue",
    )


busybox_tarball = fetch(
    "busybox_tarball",
    f"https://busybox.net/downloads/busybox-{BUSYBOX}.tar.bz2",
    "b8cc24c9574d809e7279c3be349795c5d5ceb6fdf19ca709f80cde50e47de314",
    f"$(B)/ext/busybox-{BUSYBOX}.tar.bz2",
)

fstack_tarball = fetch(
    "fstack_tarball",
    f"https://github.com/F-Stack/f-stack/archive/refs/tags/v{FSTACK}.tar.gz",
    "edc80768b31f1582044e9e4183b97160ce2abb887265b3a98db59f1522b6a2ad",
    f"$(B)/ext/f-stack-{FSTACK}.tar.gz",
)

doomgeneric_tarball = fetch(
    "doomgeneric_tarball",
    f"https://github.com/ozkl/doomgeneric/archive/{DOOMGENERIC}.tar.gz",
    "26f8f60daa6c6e4d3c01e5eac9fb700d592dede803d13ac848154ff356b2a2e7",
    f"$(B)/ext/doomgeneric-{DOOMGENERIC}.tar.gz",
)

e2fsprogs_tarball = fetch(
    "e2fsprogs_tarball",
    f"https://mirrors.edge.kernel.org/pub/linux/kernel/people/tytso/e2fsprogs/v{E2FSPROGS}/e2fsprogs-{E2FSPROGS}.tar.xz",
    "fd5bf388cbdbe006a3d3b318d983b2948382440acc85a87f1e7d108653e8db0b",
    f"$(B)/ext/e2fsprogs-{E2FSPROGS}.tar.xz",
)

zlib_tarball = fetch(
    "zlib_tarball",
    f"https://zlib.net/fossils/zlib-{ZLIB}.tar.gz",
    "bb329a0a2cd0274d05519d61c667c062e06990d72e125ee2dfa8de64f0119d16",
    f"$(B)/ext/zlib-{ZLIB}.tar.gz",
)

bzip2_tarball = fetch(
    "bzip2_tarball",
    f"https://sourceware.org/pub/bzip2/bzip2-{BZIP2}.tar.gz",
    "ab5a03176ee106d3f0fa90e381da478ddae405918153cca248e682cd0c4a2269",
    f"$(B)/ext/bzip2-{BZIP2}.tar.gz",
)

xz_tarball = fetch(
    "xz_tarball",
    f"https://github.com/tukaani-project/xz/releases/download/v{XZ}/xz-{XZ}.tar.gz",
    "0014c7886930454fe8bd4228665b51af55eeae560ea135c9c4cd33f55b2591d9",
    f"$(B)/ext/xz-{XZ}.tar.gz",
)

zstd_tarball = fetch(
    "zstd_tarball",
    f"https://github.com/facebook/zstd/releases/download/v{ZSTD}/zstd-{ZSTD}.tar.gz",
    "eb33e51f49a15e023950cd7825ca74a4a2b43db8354825ac24fc1b7ee09e6fa3",
    f"$(B)/ext/zstd-{ZSTD}.tar.gz",
)

sqlite_tarball = fetch(
    "sqlite_tarball",
    f"https://www.sqlite.org/{SQLITE_YEAR}/sqlite-autoconf-{SQLITE}.tar.gz",
    "926ef8d3eab93fbf6e06011901273eec076b25594a4e1cdadd50c987f4f6d64e",
    f"$(B)/ext/sqlite-autoconf-{SQLITE}.tar.gz",
)

python_tarball = fetch(
    "python_tarball",
    f"https://www.python.org/ftp/python/{PYTHON}/Python-{PYTHON}.tgz",
    "9e4996c19ae5a3df31f10c37723661f71d3455d73bd005f79df7098e5cc13192",
    f"$(B)/ext/Python-{PYTHON}.tgz",
)

str_tarball = fetch(
    "str_tarball",
    f"https://github.com/pg83/str/archive/{STR}.tar.gz",
    "0ecc2afb9b111cf0890c0482c81bdbfdb30d1b83cb3f9ea738c82b64b3f2bbec",
    f"$(B)/ext/str-{STR}.tar.gz",
)

llvm_tarball = fetch(
    "llvm_tarball",
    f"https://github.com/llvm/llvm-project/releases/download/llvmorg-{LLVM}/llvm-project-{LLVM}.src.tar.xz",
    "fb50b1eac93ddeb3aa8dab4cfe324dff74f4a9c2bdee6160c9e36188f8d06a6e",
    f"$(B)/ext/llvm-project-{LLVM}.src.tar.xz",
)

# FreeBSD's sources, of which lib/c builds msun and of its libc the stdio
# and more (lib/libc/freebsd): its release's src.txz.
freebsd_tarball = fetch(
    "freebsd_tarball",
    f"http://ftp-archive.freebsd.org/pub/FreeBSD-Archive/old-releases/amd64/{FREEBSD}-RELEASE/src.txz",
    "a93adfc20d8f783ceb2c09c5d37e8591ce973944b01362146f99242223904ab6",
    f"$(B)/ext/freebsd-{FREEBSD}-src.txz",
)


# Arm's optimized-routines, of which libc.wasm builds math (lib/libc/arm): 1 MB,
# unpacked whole.
arm_tarball = fetch(
    "arm_tarball",
    f"https://github.com/ARM-software/optimized-routines/archive/refs/tags/v{OPTIMIZED_ROUTINES}.tar.gz",
    "0db974d39531e1e922cd1b31da2c3118881c4ce86b3323daf2c13830ef2b229c",
    f"$(B)/ext/optimized-routines-{OPTIMIZED_ROUTINES}.tar.gz",
)


# What a build takes of a big source tarball, the paths a list names under
# the tree's root, cut out of it once after its download, so the build
# unpacks only that (dev/slice.py).
def cut(name, tarball, root, prefixes, output):
    return command(
        name=name,
        inputs=["$(S)/dev/slice.py", prefixes],
        outputs=[output],
        deps=[tarball],
        cmd=["python3", "$(S)/dev/slice.py", tarball.outputs[0], root, prefixes, output],
        descr="SL",
        color="blue",
    )


freebsd_slice = cut("freebsd_slice", freebsd_tarball, "usr/src", "$(S)/lib/libc/freebsd/slice.txt",
                    f"$(B)/ext/freebsd-{FREEBSD}-libc.tar.gz")
llvm_libc_slice = cut("llvm_libc_slice", llvm_tarball, f"llvm-project-{LLVM}.src", "$(S)/lib/libc/llvm/slice.txt",
                      f"$(B)/ext/llvm-project-{LLVM}-libc.tar.gz")

libedit_tarball = fetch(
    "libedit_tarball",
    f"https://thrysoee.dk/editline/libedit-{LIBEDIT}.tar.gz",
    "432d5e7ea8b0116dd39f2eca7bc11d0eed77faa6b77ea526ace89907c23ea4a0",
    f"$(B)/ext/libedit-{LIBEDIT}.tar.gz",
)

dash_tarball = fetch(
    "dash_tarball",
    f"http://gondor.apana.org.au/~herbert/dash/files/dash-{DASH}.tar.gz",
    "26aac476f476cef391c600cb064417d82a5465d8fc7c4fd56158c276e86538c1",
    f"$(B)/ext/dash-{DASH}.tar.gz",
)

bash_tarball = fetch(
    "bash_tarball",
    f"https://ftp.gnu.org/gnu/bash/bash-{BASH}.tar.gz",
    "0d5cd86965f869a26cf64f4b71be7b96f90a3ba8b3d74e27e8e9d9d5550f31ba",
    f"$(B)/ext/bash-{BASH}.tar.gz",
)

# bash's official patches of its release, bash53-001 and on, in their
# order: each its sha256.
BASH_PATCHES = [
    "1f608434364af86b9b45c8b0ea3fb3b165fb830d27697e6cdfc7ac17dee3287f",
    "e385548a00130765ec7938a56fbdca52447ab41fabc95a25f19ade527e282001",
    "f245d9c7dc3f5a20d84b53d249334747940936f09dc97e1dcb89fc3ab37d60ed",
    "9591d245045529f32f0812f94180b9d9ce9023f5a765c039b852e5dfc99747d0",
    "cca1ef52dbbf433bc98e33269b64b2c814028efe2538be1e2c9a377da90bc99d",
    "29119addefed8eff91ae37fd51822c31780ee30d4a28376e96002706c995ff10",
    "c0976bbfffa1453c7cfdd62058f206a318568ff2d690f5d4fa048793fa3eb299",
    "097cd723cbfb8907674ac32214063a3fd85282657ec5b4e544d2c0f719653fb4",
    "eee30fe78a4b0cb2fe20e010e00308899cfc613e0774ebb3c8557a1552f24f8c",
    "cf76f1cce2ea300c18bff9f002d21f280cc931acd17c28518110b93fe6e72569",
    "0298df8f5ea2a31d3be43ed7d269c5b3c7c342dd5b570bea7f64d66dcbbe7531",
    "d71379b39bebaedaf123414414e77fb458a0a43b9ad3116594c6df7ca6754573",
    "042f9cda967e24bf4211944697441e93d06ff42b4b998629a98a1b249279f200",
    "bd4360b401d38507e358783dcad8536a99c6789f0d3a5bd0cfb8c4a34144696c",
    "55b79ceee2fc27f6767eed697e939a7eb2fe2a28c01556bd75f18d581014f46e",
    "9ea29b266b7d24cb34d0ff3f1c4631e4d527bfe2d1ef15d17cdb924bf31ef767",
    "443b927b45c1558ca72052410f8b8f6e5152b617ed707061a2781d4375b0d1c3",
    "ae715d76c50341d7d7095e9a8d2eeed1ca9546152c2ac7289206f90cf30ac697",
    "a25c581e4d0057dea3833918438a930e2e86ee4c6dc17fe15267b7f04cbc4e3d",
    "df217ed3a9122aa2286d9b67bbe348661b6a9db262b580c29150dae55d532896",
]
bash_patches = []

for number, sha256 in enumerate(BASH_PATCHES, 1):
    name = f"bash{BASH.replace('.', '')}-{number:03}"
    bash_patches.append(fetch(f"bash_patch_{number:03}", f"https://ftp.gnu.org/gnu/bash/bash-{BASH}-patches/{name}", sha256,
                              f"$(B)/ext/bash-{BASH}-patches/{name}"))

# Midnight Commander and what it stands on (bin/mc); ncurses for its
# source of the terminals' descriptions (dev/terminfo.py).
mc_tarball = fetch(
    "mc_tarball",
    f"http://ftp.midnight-commander.org/mc-{MC}.tar.xz",
    "cae149d42f844e5185d8c81d7db3913a8fa214c65f852200a9d896b468af164c",
    f"$(B)/ext/mc-{MC}.tar.xz",
)

glib_tarball = fetch(
    "glib_tarball",
    f"https://download.gnome.org/sources/glib/{GLIB.rsplit('.', 1)[0]}/glib-{GLIB}.tar.xz",
    "93c941aa17d5eb1d53fe838365f29a8b4e539c222a256d974ec8f30fc413e396",
    f"$(B)/ext/glib-{GLIB}.tar.xz",
)

slang_tarball = fetch(
    "slang_tarball",
    f"https://www.jedsoft.org/releases/slang/slang-{SLANG}.tar.bz2",
    "f9145054ae131973c61208ea82486d5dd10e3c5cdad23b7c4a0617743c8f5a18",
    f"$(B)/ext/slang-{SLANG}.tar.bz2",
)

pcre2_tarball = fetch(
    "pcre2_tarball",
    f"https://github.com/PCRE2Project/pcre2/releases/download/pcre2-{PCRE2}/pcre2-{PCRE2}.tar.bz2",
    "53c156e1ba416a20da8e65395daa132da0d80e76910424caca3fcdae7831d384",
    f"$(B)/ext/pcre2-{PCRE2}.tar.bz2",
)

ngtcp2_tarball = fetch(
    "ngtcp2_tarball",
    f"https://github.com/ngtcp2/ngtcp2/releases/download/v{NGTCP2}/ngtcp2-{NGTCP2}.tar.gz",
    "85174d674e7f8fd911a827c6e483fd417b21b1f54d7853dac464cee446c8d35f",
    f"$(B)/ext/ngtcp2-{NGTCP2}.tar.gz",
)

picotls_tarball = fetch(
    "picotls_tarball",
    f"https://github.com/h2o/picotls/archive/{PICOTLS}.tar.gz",
    "d54263601c4652ef28451533bb2e2fae3f5f44aff54338cf5110b9c12c4bab3a",
    f"$(B)/ext/picotls-{PICOTLS}.tar.gz",
)

mbedtls_tarball = fetch(
    "mbedtls_tarball",
    f"https://github.com/Mbed-TLS/mbedtls/releases/download/mbedtls-{MBEDTLS}/mbedtls-{MBEDTLS}.tar.bz2",
    "bc54b818e87f49c0b3281dd85d24adaede0e63b4e822e3fbd49c005a38b9595b",
    f"$(B)/ext/mbedtls-{MBEDTLS}.tar.bz2",
)

curl_tarball = fetch(
    "curl_tarball",
    f"https://curl.se/download/curl-{CURL}.tar.xz",
    "8dadd7d2536a314f982ad05a651b713f426bf7d02cc2c76cffb9796f2218e6c5",
    f"$(B)/ext/curl-{CURL}.tar.xz",
)

nghttp2_tarball = fetch(
    "nghttp2_tarball",
    f"https://github.com/nghttp2/nghttp2/releases/download/v{NGHTTP2}/nghttp2-{NGHTTP2}.tar.xz",
    "c0f55121d88650e4b9227aec28cebaf664d2417ca60fe70be0f8d38829f52116",
    f"$(B)/ext/nghttp2-{NGHTTP2}.tar.xz",
)

nghttp3_tarball = fetch(
    "nghttp3_tarball",
    f"https://github.com/ngtcp2/nghttp3/releases/download/v{NGHTTP3}/nghttp3-{NGHTTP3}.tar.xz",
    "228e17f5cc3d4de7bfced9912bd09de30e7f45741cc47503cf88d3fa9209e155",
    f"$(B)/ext/nghttp3-{NGHTTP3}.tar.xz",
)

wget_tarball = fetch(
    "wget_tarball",
    f"https://ftp.gnu.org/gnu/wget/wget-{WGET}.tar.gz",
    "766e48423e79359ea31e41db9e5c289675947a7fcf2efdcedb726ac9d0da3784",
    f"$(B)/ext/wget-{WGET}.tar.gz",
)

cacert = fetch(
    "cacert",
    f"https://curl.se/ca/cacert-{CACERT}.pem",
    "e356a5219f234da64b8589947e3a6f1ed9fc0906358c8d354d804bf3c0ff2f12",
    f"$(B)/ext/cacert-{CACERT}.pem",
)

ncurses_tarball = fetch(
    "ncurses_tarball",
    f"https://ftp.gnu.org/gnu/ncurses/ncurses-{NCURSES}.tar.gz",
    "355b4cbbed880b0381a04c46617b7656e362585d52e9cf84a67e2009b749ff11",
    f"$(B)/ext/ncurses-{NCURSES}.tar.gz",
)

# What builds a program inside the system: GNU make, ninja, CMake and
# GNU awk (bin/make, bin/ninja, bin/cmake, bin/gawk), the releases ix
# builds.
make_tarball = fetch(
    "make_tarball",
    f"https://ftp.gnu.org/gnu/make/make-{MAKE}.tar.gz",
    "dd16fb1d67bfab79a72f5e8390735c49e3e8e70b4945a15ab1f81ddb78658fb3",
    f"$(B)/ext/make-{MAKE}.tar.gz",
)

ninja_tarball = fetch(
    "ninja_tarball",
    f"https://github.com/ninja-build/ninja/archive/refs/tags/v{NINJA}.tar.gz",
    "974d6b2f4eeefa25625d34da3cb36bdcebe7fbce40f4c16ac0835fd1c0cbae17",
    f"$(B)/ext/ninja-{NINJA}.tar.gz",
)

cmake_tarball = fetch(
    "cmake_tarball",
    f"https://github.com/Kitware/CMake/archive/refs/tags/v{CMAKE}.tar.gz",
    "a325dc0566c1421c611dd7507dabd2706419081af8126273dc436d4b1066873c",
    f"$(B)/ext/cmake-{CMAKE}.tar.gz",
)

gawk_tarball = fetch(
    "gawk_tarball",
    f"https://ftp.gnu.org/gnu/gawk/gawk-{GAWK}.tar.xz",
    "3dd430f0cd3b4428c6c3f6afc021b9cd3c1f8c93f7a688dc268ca428a90b4ac1",
    f"$(B)/ext/gawk-{GAWK}.tar.xz",
)

# doom1.wad of the shareware 1.9, the last one id released
doom_wad = fetch(
    "doom_wad",
    "https://silicon-pirates.com/doom/doom1.wad",
    "1d7d43be501e67d927e415e0b8f3e29c3bf33075e859721816f652a526cac771",
    "$(B)/ext/doom/doom1.wad",
)

LIBC_HEADERS = build.glob("$(S)/lib/c/include/**/*.h")

# lib/c: what of the C library a program keeps, its forwarders to the
# kernel, its entry and the compiler's runtime; every other function of the
# headers is the kernel's, its Go or its libc.wasm (lib/libc).
libc = command(
    name="libc",
    inputs=[*LIBC_HEADERS, *build.glob("$(S)/lib/c/src/*"), "$(S)/lib/c/make.py", "$(S)/dev/wasm.py"],
    outputs=["$(B)/lib/c/libc.a"],
    cmd=["python3", "$(S)/lib/c/make.py", CLANG, LLVM_AR, "$(B)/lib/c/libc.a"],
    descr="CC",
    color="green",
)

# What the headers of a C library say, for a program of .sk (bin/shiton/c.py):
# its structs, functions and constants, as names.json, made again when a
# header of it changes; uses are the libraries whose headers its own include.
def names(name, headers, library=None, uses=()):
    output = f"$(B)/lib/{name}/names.json"
    return command(
        name=f"{name}_names",
        inputs=[*LIBC_HEADERS, "$(S)/bin/shiton/c.py", "$(S)/dev/wasm.py"],
        outputs=[output],
        deps=[*([library] if library else []), *uses],
        cmd=["python3", "$(S)/bin/shiton/c.py", CLANG, output, "$(S)/lib/c/include", *(["--of", library.outputs[1]] if library else []),
             *(arg for used in uses for arg in ("--with", used.outputs[1])), *headers],
        descr="HD",
        color="green",
    )


libc_names = names("c", [header.removeprefix("$(S)/lib/c/include/") for header in LIBC_HEADERS])
# What of that the kernel has itself, for a program with a GC, which is linked
# with nothing.
libc_kernel = command(
    name="c_kernel_names",
    inputs=["$(S)/bin/shiton/kernel.py", "$(S)/bin/shiton/c.py", "$(S)/dev/wasm.py", "$(S)/bin/vm/kernel.go", "$(S)/lib/c/src/kernel.c"],
    outputs=["$(B)/lib/c/kernel.json"],
    deps=[libc_names],
    cmd=["python3", "$(S)/bin/shiton/kernel.py", "$(B)/lib/c/kernel.json", libc_names.outputs[0], "$(S)/bin/vm/kernel.go", "$(S)/lib/c/src/kernel.c"],
    descr="HD",
    color="green",
)

# lib/c/lite: the C library of a program the kernel runs with its Go alone
# and no libc.wasm, the compiler: its entry and the forwarders of the
# kernel's functions it calls, on lib/c's headers.
libc_lite = command(
    name="libc_lite",
    inputs=[*LIBC_HEADERS, *build.glob("$(S)/lib/c/lite/*"), "$(S)/lib/c/src/kernel.h", "$(S)/dev/wasm.py"],
    outputs=["$(B)/lib/c/lite/libc.a"],
    cmd=["python3", "$(S)/lib/c/lite/make.py", CLANG, LLVM_AR, "$(B)/lib/c/lite/libc.a"],
    descr="CC",
    color="green",
)

# lib/c's headers as a program compiled inside the system finds them.
libc_headers = command(
    name="libc_headers",
    inputs=[*LIBC_HEADERS, "$(S)/lib/c/make.py", "$(S)/dev/wasm.py"],
    outputs=["$(B)/lib/c/include.tar"],
    cmd=["python3", "$(S)/lib/c/make.py", "headers", "$(B)/lib/c/include.tar"],
    descr="HD",
    color="green",
)

# lib/cxx: libc++ and libc++abi of the LLVM release, for lib/c: the library
# and include/c++/v1, the headers a C++ program includes before lib/c's.
libcxx = command(
    name="libcxx",
    inputs=[*LIBC_HEADERS, "$(S)/lib/cxx/make.py", "$(S)/lib/cxx/__config_site", "$(S)/dev/wasm.py"],
    outputs=["$(B)/lib/cxx/libc++.a", "$(B)/lib/cxx/include.tar", "$(B)/lib/cxx/exceptions/libc++.a"],
    deps=[llvm_tarball],
    cmd=["python3", "$(S)/lib/cxx/make.py", CLANG, LLVM_AR, llvm_tarball.outputs[0], "$(S)/lib/c/include",
         "$(B)/lib/cxx/libc++.a", "$(B)/lib/cxx/include.tar", "$(B)/lib/cxx/exceptions/libc++.a"],
    descr="CC",
    color="green",
)

# lib/z, lib/bz2, lib/lzma, lib/zstd, lib/sqlite3, lib/pcre2, lib/glib and
# lib/slang: the libraries of their release tarballs, for lib/c, each its
# archive and include.tar, the headers a program of it includes; extra,
# its make.py's arguments after lib/c's headers.
def library(name, tarball, archive, extra=(), deps=(), inputs=()):
    return command(
        name="lib" + name,
        inputs=[*LIBC_HEADERS, f"$(S)/lib/{name}/make.py", "$(S)/dev/wasm.py", *inputs],
        outputs=[f"$(B)/lib/{name}/{archive}", f"$(B)/lib/{name}/include.tar"],
        deps=[tarball, *deps],
        cmd=["python3", f"$(S)/lib/{name}/make.py", CLANG, LLVM_AR, tarball.outputs[0], "$(S)/lib/c/include", *extra,
             f"$(B)/lib/{name}/{archive}", f"$(B)/lib/{name}/include.tar"],
        descr="CC",
        color="green",
    )


libz = library("z", zlib_tarball, "libz.a")
libbz2 = library("bz2", bzip2_tarball, "libbz2.a")
liblzma = library("lzma", xz_tarball, "liblzma.a")
libzstd = library("zstd", zstd_tarball, "libzstd.a")
libsqlite3 = library("sqlite3", sqlite_tarball, "libsqlite3.a")
# python's: each an archive and its include.tar.
PYTHON_LIBRARIES = [libz, libbz2, liblzma, libzstd, libsqlite3]

# QUIC's of bin/quic: Mbed TLS's cryptography and certificates, with our
# configuration; picotls's TLS 1.3 over it; ngtcp2's QUIC over picotls.
libmbedtls = library("mbedtls", mbedtls_tarball, "libmbedtls.a", inputs=["$(S)/lib/mbedtls/mbedtls_config.h", "$(S)/lib/mbedtls/random.c"])
libpicotls = library("picotls", picotls_tarball, "libpicotls.a", extra=[libmbedtls.outputs[1]], deps=[libmbedtls])
libngtcp2 = library("ngtcp2", ngtcp2_tarball, "libngtcp2.a", extra=[libpicotls.outputs[1], libmbedtls.outputs[1]],
                    deps=[libpicotls, libmbedtls])

# curl's HTTP/2 and HTTP/3 (bin/curl): nghttp2's framing and HPACK over
# curl's TLS, nghttp3's and QPACK over quic's QUIC.
libnghttp2 = library("nghttp2", nghttp2_tarball, "libnghttp2.a")
libnghttp3 = library("nghttp3", nghttp3_tarball, "libnghttp3.a")

# lib/str: pg83/str's string and memory functions, compiled by str's own
# compiler in the convention of the code vm compiles, for its loader.
libstr = command(
    name="libstr",
    inputs=["$(S)/lib/str/make.py"],
    outputs=["$(B)/lib/str/libstr.o"],
    deps=[str_tarball],
    cmd=["python3", "$(S)/lib/str/make.py", str_tarball.outputs[0], "$(B)/lib/str/libstr.o"],
    descr="CC",
    color="green",
)

# The executable of a program of the kernel (dev/exe.py): the PZD1 header,
# its module compressed by zstd, and the tail of the program's own; the
# kernel runs nothing else. The module, the .wasm, stays what the compilers
# and the ABI checks read.
def packing(module, output, tail=None, level=None):
    """The command that packs a module into an executable (dev/exe.py)."""
    return ["python3", "$(S)/dev/exe.py", module, output, *(["--tail", tail] if tail else []), *(["--level", str(level)] if level else [])]


def executable(name, program, output, tail=None, level=None, deps=()):
    return command(
        name=name,
        inputs=["$(S)/dev/exe.py"],
        outputs=[output],
        deps=[program, *deps],
        cmd=packing(program.outputs[0], output, tail, level),
        descr="PK",
        color="cyan",
    )


# Packages as ix makes them (dev/pkg.py): a package is its directory of the
# store, /pzd/store/<uid>-<name>, the uid its recipe's ($(UID)), and its
# file the tar.zst of that directory, $(B)/pkg/<name>.tar.zst, its last
# output. A recipe whose program names where it is, as mc its data, python
# its prefix and doom its IWAD, builds in the package's own node: the
# directory is its own uid's.
STORE = "/pzd/store"


def store_name(name):
    return name.replace("/", "-")


def store(name):
    """The package's directory of the store, as its own recipe names it."""
    return f"{STORE}/$(UID)-{store_name(name)}"


def package(name, contents, deps=(), inputs=(), recipe=(), outputs=(), descr="PG", color="cyan"):
    """A package: the recipe's commands, then its directory laid out of
    contents, pkg.py pack's arguments."""
    tarball = f"$(B)/pkg/{store_name(name)}.tar.zst"
    return command(
        name="pkg_" + store_name(name).replace("-", "_"),
        inputs=["$(S)/dev/pkg.py", *inputs],
        outputs=[*outputs, tarball],
        deps=deps,
        cmd=[*recipe, ["python3", "$(S)/dev/pkg.py", "pack", tarball, store(name), *contents]],
        descr=descr,
        color=color,
    )


busybox = command(
    name="busybox",
    inputs=[
        *LIBC_HEADERS,
        "$(S)/bin/busybox/config",
        "$(S)/bin/busybox/gen.py",
        "$(S)/bin/busybox/make.py",
        *build.glob("$(S)/bin/busybox/patches/*"),
        "$(S)/dev/wasm.py",
    ],
    outputs=["$(B)/bin/busybox/busybox.wasm", "$(B)/bin/busybox/busybox.links"],
    deps=[busybox_tarball, libc],
    cmd=[
        "python3", "$(S)/bin/busybox/make.py",
        CLANG, LLVM_AR, WASM_LD,
        busybox_tarball.outputs[0],
        "$(S)/bin/busybox/config",
        "$(S)/lib/c/include",
        libc.outputs[0],
        "$(B)/bin/busybox/busybox.wasm",
        "$(B)/bin/busybox/busybox.links",
    ],
    descr="BB",
    color="cyan",
)
busybox_exe = executable("busybox_exe", busybox, "$(B)/bin/busybox/busybox")
busybox_pkg = package("bin/busybox", ["--file", "bin/busybox", busybox_exe.outputs[0], "--links", "bin", "busybox", busybox.outputs[1]],
                      deps=[busybox, busybox_exe])

# The kernel ABI busybox needs: every import and export of the module.
busybox_abi = command(
    name="busybox_abi",
    inputs=["$(S)/dev/wasm_info.py"],
    outputs=["$(B)/bin/busybox/abi.txt"],
    deps=[busybox],
    cmd=["python3", "$(S)/dev/wasm_info.py", busybox.outputs[0], "$(B)/bin/busybox/abi.txt"],
    descr="AB",
    color="magenta",
)

# doom: doomgeneric with our terminal backend, drawn as ANSI half blocks on
# the tty the kernel passes through, and the shareware IWAD, which it
# finds in its own share/doom.
doom = package(
    "bin/doom",
    ["--file", "bin/doom", "$(B)/bin/doom/doom", "--file", "share/doom/doom1.wad", doom_wad.outputs[0]],
    inputs=[
        *LIBC_HEADERS,
        "$(S)/bin/doom/doomgeneric_pizdos.c",
        "$(S)/bin/doom/make.py",
        "$(S)/dev/wasm.py",
        "$(S)/dev/exe.py",
    ],
    outputs=["$(B)/bin/doom/doom.wasm", "$(B)/bin/doom/doom"],
    deps=[doomgeneric_tarball, libc, doom_wad],
    recipe=[
        [
            "python3", "$(S)/bin/doom/make.py",
            CLANG, WASM_LD,
            doomgeneric_tarball.outputs[0],
            "$(S)/bin/doom/doomgeneric_pizdos.c",
            "$(S)/lib/c/include",
            libc.outputs[0],
            "$(B)/bin/doom/doom.wasm",
            store("bin/doom") + "/share/doom",
        ],
        packing("$(B)/bin/doom/doom.wasm", "$(B)/bin/doom/doom"),
    ],
    descr="DM",
    color="light-magenta",
)

# CPython's interpreter and built-in modules, and its freezer: nothing of
# vm, so a change of the compiler rebuilds none of it.
python_core = command(
    name="python_core",
    inputs=[*LIBC_HEADERS, "$(S)/bin/python/pyconfig.h", "$(S)/bin/python/make.py", "$(S)/dev/wasm.py"],
    outputs=["$(B)/bin/python/libpython.a", "$(B)/bin/python/freeze.wasm"],
    deps=[python_tarball, libc, *PYTHON_LIBRARIES],
    cmd=[
        "python3", "$(S)/bin/python/make.py", "core",
        CLANG, LLVM_AR, WASM_LD,
        python_tarball.outputs[0],
        "$(S)/bin/python/pyconfig.h",
        "$(S)/lib/c/include",
        libc.outputs[0],
        "$(B)/bin/python/libpython.a",
        "$(B)/bin/python/freeze.wasm",
        *(output for library in PYTHON_LIBRARIES for output in library.outputs),
    ],
    descr="PY",
    color="yellow",
)

# lib/libc: libc.wasm, the kernel's functions written in C: our sources,
# FreeBSD's in lib/libc/freebsd/files.txt, msun and of its libc the stdio,
# the multibyte functions and more, LLVM libc's in lib/libc/llvm/files.txt
# and Arm's optimized-routines' in lib/libc/arm/files.txt. It is a
# relocatable object the kernel's compiler links what a program imports of
# into the program before it compiles it (bin/aot/aot.cpp's linkLibc).
libc_wasm = command(
    name="libc_wasm",
    inputs=[
        *LIBC_HEADERS,
        *build.glob("$(S)/lib/c/src/*"),
        "$(S)/lib/protocol/calls.h",
        *build.glob("$(S)/lib/libc/*.c"),
        *build.glob("$(S)/lib/libc/*.py"),
        *build.glob("$(S)/lib/libc/freebsd/**/*.h"),
        *build.glob("$(S)/lib/libc/freebsd/*.txt"),
        *build.glob("$(S)/lib/libc/freebsd/*.c"),
        *build.glob("$(S)/lib/libc/freebsd/patches/*"),
        *build.glob("$(S)/lib/libc/llvm/*.txt"),
        *build.glob("$(S)/lib/libc/llvm/patches/*"),
        *build.glob("$(S)/lib/libc/arm/*"),
        "$(S)/dev/wasm.py",
    ],
    outputs=["$(B)/lib/libc/libc.wasm"],
    deps=[freebsd_slice, llvm_libc_slice, arm_tarball],
    cmd=["python3", "$(S)/lib/libc/make.py", CLANG, WASM_LD, LLVM_NM, freebsd_slice.outputs[0], llvm_libc_slice.outputs[0],
         arm_tarball.outputs[0], "$(B)/lib/libc/libc.wasm"],
    descr="CC",
    color="green",
)

# bin/aot is a single C++ translation unit, a command: the module comes on
# fd 0, the object goes to fd 1, the options are its arguments. Its wasm
# build is a program of the system on lib/c/lite, the one the kernel runs as
# its compiler; the native build is the same program on the host's libc.
def aot_flags(level, *builtins):
    return ["-x", "c++", "-std=c++20", level, "-fno-exceptions", "-fno-rtti", *builtins, "-fwrapv", "-ffp-contract=off", "-Wno-parentheses-equality"]


AOT_FLAGS = aot_flags("-O2", "-fno-builtin")
# A program's flags and link (dev/wasm.py, bin/tools/make.py). The
# multivalue ABI passes and returns small structs, the compiler's slices and
# views among them, as values instead of through the shadow stack; what it
# calls of lib/c/lite takes and returns scalars only.
# Allow Clang to lower copies and fills to bulk memory operations. Keep
# the kernel allocation calls explicit. The lite library has no strlen
# or calloc. Disabling loop unrolling keeps the hot compiler walks small.
AOT_WASM_FLAGS = [*aot_flags("-O3", "-fno-builtin-strlen", "-fno-builtin-malloc", "-fno-builtin-free", "-fno-builtin-calloc"),
                  "-fno-unroll-loops", "--target=wasm32-unknown-unknown", "-Xclang", "-mlong-double-64", "-mbulk-memory", "-nostdinc", "-nostdinc++",
                  "-nostdlib", "-isystem", "$(S)/lib/c/include", "-ffunction-sections", "-fdata-sections",
                  "-Xclang", "-target-abi", "-Xclang", "experimental-mv", "-Wl,--stack-first", "-Wl,--max-memory=4294967296",
                  "-Wl,--export=__heap_base", "-Wl,--export=__stack_pointer", "-Wl,--gc-sections"]

aot = command(
    name="aot",
    inputs=["$(S)/bin/aot/aot.cpp", *LIBC_HEADERS],
    outputs=["$(B)/bin/aot/aot.wasm"],
    deps=[libc_lite],
    cmd=[CLANG, *AOT_WASM_FLAGS, "$(S)/bin/aot/aot.cpp", "-x", "none", libc_lite.outputs[0], "-o", "$(B)/bin/aot/aot.wasm"],
    descr="CC", color="green",
)

# A native build needs host libc headers/libraries, supplied by the usual
# CPPFLAGS/LDFLAGS. The C driver links libc without a C++ runtime.
aot_native = command(
    name="aot_native",
    inputs=["$(S)/bin/aot/aot.cpp"],
    outputs=["$(B)/bin/aot/aot"],
    cmd=[CLANG, *build.cppflags, *build.cxxflags, *AOT_FLAGS, "-O3", "$(S)/bin/aot/aot.cpp", "-o", "$(B)/bin/aot/aot", *build.ldflags],
    descr="CC", color="green",
)

coverage_profile_runtime = os.environ.get("COVERAGE_PROFILE_RUNTIME", "")
coverage_native_inputs = ["$(S)/bin/aot/aot.cpp", "$(S)/dev/coverage_build.py", "$(S)/dev/coverage_native.c", *([coverage_profile_runtime] if coverage_profile_runtime else [])]
coverage_cppflags = shlex.split(os.environ["COVERAGE_CPPFLAGS"]) if "COVERAGE_CPPFLAGS" in os.environ else build.cppflags
coverage_ldflags = shlex.split(os.environ["COVERAGE_LDFLAGS"]) if "COVERAGE_LDFLAGS" in os.environ else build.ldflags
coverage_native_tools = {"cc": CLANG, "cppflags": coverage_cppflags, "cxxflags": build.cxxflags, "ldflags": coverage_ldflags, "flags": AOT_FLAGS, "profile_runtime": coverage_profile_runtime}
aot_coverage = command(
    name="aot_coverage",
    inputs=coverage_native_inputs,
    outputs=["$(B)/coverage/bin/aot"],
    cmd=["python3", "$(S)/dev/coverage_build.py", "$(S)/bin/aot/aot.cpp", "$(S)/dev/coverage_native.c",
         "$(B)/coverage/bin/aot", json.dumps(coverage_native_tools)],
    descr="CC", color="green",
)

aot_chaos_coverage = command(
    name="aot_chaos_coverage",
    inputs=coverage_native_inputs,
    outputs=["$(B)/coverage/chaos/aot"],
    cmd=["python3", "$(S)/dev/coverage_build.py", "$(S)/bin/aot/aot.cpp", "$(S)/dev/coverage_native.c",
         "$(B)/coverage/chaos/aot", json.dumps({**coverage_native_tools, "chaos": True})],
    descr="CC", color="green",
)

aot_measure = command(
    name="aot_measure",
    inputs=["$(S)/dev/aot_measure.c"],
    outputs=["$(B)/dev/aot_measure"],
    cmd=[CLANG, *build.cppflags, "-O2", "$(S)/dev/aot_measure.c", "-o", "$(B)/dev/aot_measure", *build.ldflags],
    descr="CC", color="green",
)

# Bootstrap without an existing vm: the native C++ compiler compiles the
# wasm compiler to the machine-code object embedded in the Go loader.
aot_aot = command(
    name="aot_aot",
    inputs=["$(S)/dev/aot.py"],
    outputs=["$(B)/bin/aot/aot.aot"],
    deps=[aot_native, aot],
    cmd=["python3", "$(S)/dev/aot.py", aot_native.outputs[0], aot.outputs[0], "$(B)/bin/aot/aot.aot"],
    descr="AO", color="light-cyan",
)

aot_native_chaos = command(
    name="aot_native_chaos",
    inputs=["$(S)/bin/aot/aot.cpp"],
    outputs=["$(B)/chaos/bin/aot"],
    cmd=[CLANG, *build.cppflags, *build.cxxflags, *AOT_FLAGS, "-O3", "-DAOT_CHAOS", "$(S)/bin/aot/aot.cpp",
         "-o", "$(B)/chaos/bin/aot", *build.ldflags],
    descr="CC", color="green",
)

aot_wasm_chaos = command(
    name="aot_wasm_chaos",
    inputs=["$(S)/bin/aot/aot.cpp", *LIBC_HEADERS],
    outputs=["$(B)/chaos/bin/aot.wasm"],
    deps=[libc_lite],
    cmd=[CLANG, *AOT_WASM_FLAGS, "-DAOT_CHAOS", "$(S)/bin/aot/aot.cpp", "-x", "none", libc_lite.outputs[0], "-o", "$(B)/chaos/bin/aot.wasm"],
    descr="CC", color="green",
)

aot_chaos_aot = command(
    name="aot_chaos_aot",
    inputs=["$(S)/dev/aot.py"],
    outputs=["$(B)/chaos/compiler/aot.aot"],
    deps=[aot_native, aot_wasm_chaos],
    cmd=["python3", "$(S)/dev/aot.py", aot_native.outputs[0], aot_wasm_chaos.outputs[0], "$(B)/chaos/compiler/aot.aot"],
    descr="AO", color="light-cyan",
)

# Keep LLVM's coverage mapping in the Wasm module. Only coverage VMs embed
# these compilers; the production and chaos executables use the usual ones.
wasm_coverage = []
for chaos in (False, True):
    variant = "chaos/" if chaos else ""
    prefix = f"$(B)/coverage/{variant}compiler"
    compiler = command(
        name="aot_wasm_chaos_coverage" if chaos else "aot_wasm_coverage",
        inputs=["$(S)/bin/aot/aot.cpp", "$(S)/dev/coverage_wasm.c", "$(S)/dev/coverage_wasm_build.py", *LIBC_HEADERS],
        outputs=[prefix + "/aot.wasm"],
        deps=[libc_lite],
        cmd=["python3", "$(S)/dev/coverage_wasm_build.py", CLANG, WASM_LD,
             "$(S)/bin/aot/aot.cpp", "$(S)/dev/coverage_wasm.c", prefix + "/aot.wasm",
             json.dumps({"flags": AOT_WASM_FLAGS, "chaos": chaos, "libc": libc_lite.outputs[0]})],
        descr="CC", color="green",
    )
    embedded = command(
        name="aot_chaos_coverage_aot" if chaos else "aot_coverage_aot",
        inputs=["$(S)/dev/aot.py"],
        outputs=[prefix + "/aot.aot"],
        deps=[aot_native, compiler],
        cmd=["python3", "$(S)/dev/aot.py", aot_native.outputs[0], compiler.outputs[0], prefix + "/aot.aot"],
        descr="AO", color="light-cyan",
    )
    wasm_coverage.append((compiler, embedded))

WASM2O_SOURCES = [*build.glob("$(S)/bin/vm/*.go"), *build.glob("$(S)/bin/vm/*.s"), "$(S)/bin/vm/go.mod", "$(S)/bin/vm/go.sum", "$(S)/dev/go.py"]
GO_RUNTIME = [*build.glob("$(S)/lib/goruntime/*.go"), "$(S)/lib/goruntime/edits.py"]

# vm's modules (the zstd decoder of compressed modules), checked against
# go.sum, are fetched once; its builds have no network.
vm_modules = command(
    name="vm_modules",
    local=True,
    inputs=["$(S)/dev/go.py", "$(S)/bin/vm/go.mod", "$(S)/bin/vm/go.sum"],
    outputs=["$(B)/bin/vm/modules.tar"],
    cmd=["python3", "$(S)/dev/go.py", "download", GO, "$(S)/bin/vm", "$(B)/bin/vm/modules.tar"],
    descr="FE",
    color="blue",
)
VM_MODULES = ["--modules", vm_modules.outputs[0]]

vm = command(
    name="vm",
    inputs=[*WASM2O_SOURCES, *GO_RUNTIME],
    outputs=["$(B)/bin/vm/vm"],
    deps=[aot_aot, libstr, libc_wasm, vm_modules],
    cmd=["python3", "$(S)/dev/go.py", "build", GO, "$(S)/bin/vm", "$(B)/bin/vm/vm", "--runtime", "$(S)/lib/goruntime", "--embed", aot_aot.outputs[0],
         "--embed", libstr.outputs[0], "--embed", libc_wasm.outputs[0], *VM_MODULES],
    descr="GO", color="light-blue",
)

runtime_abi_vms = []
for mode in ("version", "layout"):
    output = f"$(B)/tst/runtime_abi/{mode}"
    runtime_abi_vms.append(command(
        name=f"vm_runtime_{mode}",
        inputs=[*WASM2O_SOURCES, *GO_RUNTIME, "$(S)/tst/runtime_abi/make.py"],
        outputs=[output],
        deps=[aot_aot, libstr, libc_wasm, vm_modules],
        cmd=["python3", "$(S)/tst/runtime_abi/make.py", GO, "$(S)", mode,
             aot_aot.outputs[0], libstr.outputs[0], libc_wasm.outputs[0], vm_modules.outputs[0], output],
        descr="GO", color="light-blue",
    ))

vm_coverage = command(
    name="vm_coverage",
    inputs=[*WASM2O_SOURCES, *GO_RUNTIME, "$(S)/dev/coverage_collect.go"],
    outputs=["$(B)/coverage/bin/vm"],
    deps=[wasm_coverage[0][1], libstr, libc_wasm, vm_modules],
    cmd=["python3", "$(S)/dev/go.py", "build", GO, "$(S)/bin/vm", "$(B)/coverage/bin/vm",
         "--cover", "--tags", "pizdoscoverage", "--runtime", "$(S)/lib/goruntime",
         "--embed", wasm_coverage[0][1].outputs[0], "--embed", libstr.outputs[0], "--embed", libc_wasm.outputs[0],
         "--embed", "$(S)/dev/coverage_collect.go", *VM_MODULES],
    descr="GO", color="light-blue",
)

vm_chaos = command(
    name="vm_chaos",
    inputs=[*WASM2O_SOURCES, *GO_RUNTIME],
    outputs=["$(B)/chaos/bin/vm"],
    deps=[aot_chaos_aot, libstr, libc_wasm, vm_modules],
    cmd=["python3", "$(S)/dev/go.py", "build", GO, "$(S)/bin/vm", "$(B)/chaos/bin/vm", "--tags", "pizdoschaos",
         "--runtime", "$(S)/lib/goruntime", "--embed", aot_chaos_aot.outputs[0], "--embed", libstr.outputs[0],
         "--embed", libc_wasm.outputs[0], *VM_MODULES],
    descr="GO", color="light-blue",
)

vm_chaos_coverage = command(
    name="vm_chaos_coverage",
    inputs=[*WASM2O_SOURCES, *GO_RUNTIME, "$(S)/dev/coverage_collect.go"],
    outputs=["$(B)/coverage/chaos/vm"],
    deps=[wasm_coverage[1][1], libstr, libc_wasm, vm_modules],
    cmd=["python3", "$(S)/dev/go.py", "build", GO, "$(S)/bin/vm", "$(B)/coverage/chaos/vm", "--cover", "--tags", "pizdoschaos,pizdoscoverage",
         "--runtime", "$(S)/lib/goruntime", "--embed", wasm_coverage[1][1].outputs[0], "--embed", libstr.outputs[0],
         "--embed", libc_wasm.outputs[0], "--embed", "$(S)/dev/coverage_collect.go", *VM_MODULES],
    descr="GO", color="light-blue",
)

# The tools of the system, its services and the commands that speak to
# them, in one multicall executable, /bin/tools, each a link to it in the
# image (bin/tools): programs of .sk, and one that runs them.
TOOLS = ["blk", "console", "devfs", "devices", "dns", "erofs", "gencat", "mount", "mqueue", "pty", "sockmgr", "spawn", "tmpfs", "umount", "xsi"]
PROTOCOL_SOURCES = build.glob("$(S)/lib/protocol/*.cpp")
PROTOCOL_HEADERS = build.glob("$(S)/lib/protocol/*.h")
# A program of .sk: what the compiler makes of its sources, with C's names of
# libc and of other programs, an object of wasm, or a file of Python; and what one
# of wasm exports, as such names. embedded are files the sources say they have in
# them.
def sk_program(name, sources, output, programs=(), gc=False, made=(), embedded=()):
    exports = [output.rpartition(".")[0] + ".json"] if output.endswith(".o") else []
    of_c = libc_kernel if output.endswith(".wasm") else libc_names
    return command(
        name="%s_sk" % name,
        inputs=[*sources, *embedded],
        outputs=[output, *exports],
        deps=[shiton, of_c, *programs, *made],
        cmd=[shiton.outputs[0], "--name", name, *["--gc"] * gc, "--c", of_c.outputs[0],
             *(arg for program in programs for arg in ("--c", program.outputs[1])), *(arg for path in exports for arg in ("--exports", path)), "-o", output, *sources,
             *(node.outputs[0] for node in made)],
        descr="SK",
        color="cyan",
    )


# Unions as .sk, of a .tu; in the style, which a compiler puts them in, when one
# is given.
def sk_unions(name, source, output, *compiler, made=()):
    return command(
        name=name,
        inputs=["$(S)/bin/shiton/unions.py", *([] if made else [source])],
        outputs=[output],
        deps=[*compiler, *made],
        cmd=["python3", "$(S)/bin/shiton/unions.py", source, output, *(node.outputs[0] for node in compiler)],
        descr="SK",
        color="cyan",
    )


# The library, which every program is given: what of it is of one with a GC, or of
# one that has all of C, its files say. A service has the protocol too.
SK_CORE = build.glob("$(S)/lib/sk/*.sk")
SK_LIBRARY = [*SK_CORE, *build.glob("$(S)/lib/protocol/sk/*.sk")]

# The compiler, which is written in its language. bin/sk/shiton.py is what it
# once made of itself: that makes the one there is now Go, which is the first
# compiler; and what the first makes of the same is the compiler, for the machine
# it is built on. What it has of C is what the runtimes have, bin/shiton/rt.*, and
# no clang is asked for it. These are in it: one file is made of a program, and is
# all there is to compile.
#
# Its flags say what it can: which outputs it has, and whether it looks at the
# style, which is most of the time it takes as Python. All is what there is to
# have; the others are steps to that. The seed makes Go where there is Go, and
# Python where there is nothing else (boot/bin/tools.sh), and looks at no style.
SHITON_SEED = "$(S)/bin/sk/shiton.py"
SHITON_EMBEDDED = ["$(S)/bin/shiton/host.json", *("$(S)/bin/shiton/rt.%s" % name for name in ("go", "py"))]
SHITON_ALL = ["to_go", "to_python", "to_wasm", "style"]
SHITON_FIRST = ["to_go", "style"]
SHITON_SEEDS = ["to_go", "to_python"]
SHITON = [*SK_CORE, *build.glob("$(S)/bin/shiton/*.sk")]


def shiton_unions(name, where, *compiler):
    return [sk_unions("%s_%s" % (name, of), "$(S)/bin/shiton/%s.tu" % of, "$(B)/bin/shiton/%s%s.sk" % (where, of), *compiler) for of in ("tree", "typed")]


def shiton_by(name, compiler, output, unions, *made, inputs=(), flags=SHITON_ALL):
    return command(
        name=name,
        inputs=[*SHITON, *SHITON_EMBEDDED, *inputs],
        outputs=[output],
        deps=[*unions, *made],
        cmd=[*compiler, "--name", "shiton", "--gc", *(arg for flag in flags for arg in ("--flag", flag)), "-o", output, *SHITON, *(node.outputs[0] for node in unions)],
        descr="SK",
        color="cyan",
    )


# A program of Go's that shiton makes, for the machine it is built on.
def shiton_program(name, source, output):
    return command(
        name=name,
        inputs=["$(S)/dev/go.py"],
        outputs=[output],
        deps=[source],
        cmd=["python3", "$(S)/dev/go.py", "build", GO, source.outputs[0], output],
        descr="GO",
        color="light-blue",
    )


shiton_first_go = shiton_by("shiton_first_go", ["python3", SHITON_SEED], "$(B)/bin/shiton/first/shiton.go", shiton_unions("shiton_first", "first/"),
                            inputs=[SHITON_SEED], flags=SHITON_FIRST)
shiton_first = shiton_program("shiton_first", shiton_first_go, "$(B)/bin/shiton/first/shiton")
SHITON_UNIONS = shiton_unions("shiton", "", shiton_first)
shiton_go = shiton_by("shiton_go", [shiton_first.outputs[0]], "$(B)/bin/shiton/go/shiton.go", SHITON_UNIONS, shiton_first)
shiton = shiton_program("shiton", shiton_go, "$(B)/bin/shiton/shiton")
# What it makes of itself: the same Go, or it was not made right; Python, which is
# to do the same; and the seed there would be now.
shiton_again = shiton_by("shiton_again", [shiton.outputs[0]], "$(B)/bin/shiton/again/shiton.go", SHITON_UNIONS, shiton)
shiton_python = shiton_by("shiton_python", [shiton.outputs[0]], "$(B)/bin/shiton/shiton.py", SHITON_UNIONS, shiton)
shiton_seed = shiton_by("shiton_seed", [shiton.outputs[0]], "$(B)/bin/shiton/seed/shiton.py", SHITON_UNIONS, shiton, flags=SHITON_SEEDS)

SK_TOOLS = [sk_program(name, [*SK_LIBRARY, "$(S)/bin/tools/%s.sk" % name], "$(B)/bin/tools/%s.o" % name)
            for name in TOOLS]
SK_TOOLS.append(sk_program("tools", [*SK_CORE, "$(S)/bin/tools/tools.sk"], "$(B)/bin/tools/tools.o", SK_TOOLS))
TOOL_INPUTS = [*PROTOCOL_HEADERS, "$(S)/bin/tools/make.py", "$(S)/dev/wasm.py", *LIBC_HEADERS]
tools_module = command(
    name="tools_module",
    inputs=[*TOOL_INPUTS],
    outputs=["$(B)/bin/tools/tools.wasm"],
    deps=[libc, *SK_TOOLS],
    cmd=["python3", "$(S)/bin/tools/make.py", CLANG, WASM_LD, "$(S)/lib/c/include", libc.outputs[0], "$(B)/bin/tools/tools.wasm",
         *(tool.outputs[0] for tool in SK_TOOLS)],
    descr="CC",
    color="cyan",
)
tools = executable("tools_exe", tools_module, "$(B)/bin/tools/tools")
tools_pkg = package("bin/tools", ["--file", "bin/tools", tools.outputs[0], *(arg for tool in TOOLS for arg in ("--link", "bin/" + tool, "tools"))],
                    deps=[tools])
# A service of tst/test_devices.py, which hands it to the system it runs.
devices_service = executable("devices_service_exe", command(
    name="devices_service_module",
    inputs=["$(S)/tst/devices_service.cpp", *PROTOCOL_SOURCES, *TOOL_INPUTS],
    outputs=["$(B)/tst/devices_service.wasm"],
    deps=[libc],
    cmd=["python3", "$(S)/bin/tools/make.py", CLANG, WASM_LD, "$(S)/lib/c/include", libc.outputs[0], "$(B)/tst/devices_service.wasm",
         "$(S)/tst/devices_service.cpp", *PROTOCOL_SOURCES],
    descr="CC",
    color="cyan",
), "$(B)/tst/devices_service")

# QUIC's sockets of tst/test_quic.py's system, which it hands to the
# system with the certificates of tst/quic, a tar of them.
quic_sockets = executable("quic_sockets_exe", command(
    name="quic_sockets_module",
    inputs=["$(S)/tst/quic_sockets.cpp", *TOOL_INPUTS],
    outputs=["$(B)/tst/quic_sockets.wasm"],
    deps=[libc],
    cmd=["python3", "$(S)/bin/tools/make.py", CLANG, WASM_LD, "$(S)/lib/c/include", libc.outputs[0], "$(B)/tst/quic_sockets.wasm",
         "$(S)/tst/quic_sockets.cpp"],
    descr="CC",
    color="cyan",
), "$(B)/tst/quic_sockets")
quic_certificates = command(
    name="quic_certificates",
    inputs=[*build.glob("$(S)/tst/quic/*"), "$(S)/dev/wasm.py"],
    outputs=["$(B)/tst/quic/certificates.tar"],
    cmd=["python3", "-c", "import sys; sys.path.insert(0, sys.argv[1]); import wasm; wasm.write_tar(sys.argv[2], sys.argv[3], sys.argv[3])",
         "$(S)/dev", "$(B)/tst/quic/certificates.tar", "$(S)/tst/quic"],
    descr="TR",
    color="cyan",
)

# test_fetch's HTTP/3 server of quic's sockets and nghttp3's, which the
# test hands the system.
h3_server = executable("h3_server_exe", command(
    name="h3_server_module",
    inputs=["$(S)/tst/h3_server.cpp", "$(S)/tst/h3/make.py", "$(S)/dev/wasm.py", *LIBC_HEADERS],
    outputs=["$(B)/tst/h3_server.wasm"],
    deps=[libc, libnghttp3],
    cmd=["python3", "$(S)/tst/h3/make.py", CLANG, WASM_LD, "$(S)/lib/c/include", libc.outputs[0], libnghttp3.outputs[1],
         libnghttp3.outputs[0], "$(B)/tst/h3_server.wasm", "$(S)/tst/h3_server.cpp"],
    descr="CC",
    color="cyan",
), "$(B)/tst/h3_server")

# test_fetch's certificates, tst/fetch's: an authority's, the host's
# servers' for host.internal of it, and another authority's.
fetch_certificates = command(
    name="fetch_certificates",
    inputs=[*build.glob("$(S)/tst/fetch/*"), "$(S)/dev/wasm.py"],
    outputs=["$(B)/tst/fetch/certificates.tar"],
    cmd=["python3", "-c", "import sys; sys.path.insert(0, sys.argv[1]); import wasm; wasm.write_tar(sys.argv[2], sys.argv[3], sys.argv[3])",
         "$(S)/dev", "$(B)/tst/fetch/certificates.tar", "$(S)/tst/fetch"],
    descr="TR",
    color="cyan",
)

# The sockets of tst/test_net.py's system, which it hands to the system.
inet_sockets = executable("inet_sockets_exe", command(
    name="inet_sockets_module",
    inputs=["$(S)/tst/inet_sockets.cpp", *TOOL_INPUTS],
    outputs=["$(B)/tst/inet_sockets.wasm"],
    deps=[libc],
    cmd=["python3", "$(S)/bin/tools/make.py", CLANG, WASM_LD, "$(S)/lib/c/include", libc.outputs[0], "$(B)/tst/inet_sockets.wasm",
         "$(S)/tst/inet_sockets.cpp"],
    descr="CC",
    color="cyan",
), "$(B)/tst/inet_sockets")

# The programs of tst/test_sk.py: of what one of .sk does; and one with a GC, which
# is a module as it is made, and is made Python and Go too.
# What tst/sk/common.sk has in it.
SK_EMBEDDED = "$(S)/tst/sk/told.bin"
SK_RUNTIME = [*SK_CORE, "$(S)/tst/sk/common.sk", "$(S)/tst/sk/runtime.sk"]
sk_runtime_object = sk_program("runtime", SK_RUNTIME, "$(B)/tst/sk/runtime.o", embedded=[SK_EMBEDDED])
sk_runtime = executable("sk_runtime_exe", command(
    name="sk_runtime_module",
    inputs=[*TOOL_INPUTS],
    outputs=["$(B)/tst/sk/runtime.wasm"],
    deps=[libc, sk_runtime_object],
    cmd=["python3", "$(S)/bin/tools/make.py", CLANG, WASM_LD, "$(S)/lib/c/include", libc.outputs[0], "$(B)/tst/sk/runtime.wasm", sk_runtime_object.outputs[0]],
    descr="CC",
    color="cyan",
), "$(B)/tst/sk/runtime")
sk_shapes = sk_unions("sk_shapes", "$(S)/tst/sk/shapes.tu", "$(B)/tst/sk/shapes.sk", shiton)
SK_GC = [*SK_CORE, "$(S)/tst/sk/common.sk", "$(S)/tst/sk/gc.sk"]
sk_gc = executable("sk_gc_exe", sk_program("gc", SK_GC, "$(B)/tst/sk/gc.wasm", gc=True, made=[sk_shapes], embedded=[SK_EMBEDDED]), "$(B)/tst/sk/gc")
sk_gc_python = sk_program("gc_python", SK_GC, "$(B)/tst/sk/gc.py", gc=True, made=[sk_shapes], embedded=[SK_EMBEDDED])
sk_gc_go = shiton_program("sk_gc_go", command(
    name="gc_go",
    inputs=[*SK_GC, SK_EMBEDDED],
    outputs=["$(B)/tst/sk/gc.go"],
    deps=[shiton, sk_shapes],
    cmd=[shiton.outputs[0], "--name", "gc", "--gc", "-o", "$(B)/tst/sk/gc.go", *SK_GC, sk_shapes.outputs[0]],
    descr="SK",
    color="cyan",
), "$(B)/tst/sk/gc_go")
# Its header of odd things, as bin/shiton/c.py reads it.
sk_names = command(
    name="sk_names",
    inputs=[*LIBC_HEADERS, "$(S)/tst/sk/c/include/odd.h", "$(S)/bin/shiton/c.py", "$(S)/dev/wasm.py"],
    outputs=["$(B)/tst/sk/names.json"],
    cmd=["python3", "$(S)/bin/shiton/c.py", CLANG, "$(B)/tst/sk/names.json", "$(S)/lib/c/include", "--of", "$(S)/tst/sk/c", "odd.h"],
    descr="HD",
    color="green",
)

# The text on the language as a page, and the two programs it is, of
# tst/test_language.py: with its memory by hand, and with a GC.
LANGUAGE = "$(S)/bin/shiton/LANGUAGE.md"
language_page = command(
    name="language",
    inputs=[LANGUAGE, "$(S)/dev/page.py"],
    outputs=["$(B)/doc/language.html"],
    cmd=["python3", "$(S)/dev/page.py", LANGUAGE, "-o", "$(B)/doc/language.html"],
    descr="MD",
    color="cyan",
)


def language_code(word, of="sk"):
    output = "$(B)/tst/language/%s.%s" % (word, of)
    return command(
        name="language_code_%s" % word,
        inputs=[LANGUAGE, "$(S)/dev/page.py"],
        outputs=[output],
        cmd=["python3", "$(S)/dev/page.py", LANGUAGE, "--code", word, "--of", of, "-o", output],
        descr="MD",
        color="cyan",
    )


language_rules = language_code("rules", "python")
language_unions = sk_unions("language_unions", language_rules.outputs[0], "$(B)/tst/language/rules.sk", shiton, made=[language_rules])
language_object = sk_program("language", SK_CORE, "$(B)/tst/language/hand.o", made=[language_code("hand")])
language_hand = executable("language_hand_exe", command(
    name="language_hand_module",
    inputs=[*TOOL_INPUTS],
    outputs=["$(B)/tst/language/hand.wasm"],
    deps=[libc, language_object],
    cmd=["python3", "$(S)/bin/tools/make.py", CLANG, WASM_LD, "$(S)/lib/c/include", libc.outputs[0], "$(B)/tst/language/hand.wasm", language_object.outputs[0]],
    descr="CC",
    color="cyan",
), "$(B)/tst/language/hand")
language_gc = executable("language_gc_exe", sk_program("language_gc", SK_CORE, "$(B)/tst/language/gc.wasm", gc=True, made=[language_code("gc"), language_unions]), "$(B)/tst/language/gc")

# The program of tst/test_watchdir.py, which hands it to the system.
watch_dir = executable("watch_dir_exe", command(
    name="watch_dir_module",
    inputs=["$(S)/tst/watch_dir.cpp", *PROTOCOL_SOURCES, *TOOL_INPUTS],
    outputs=["$(B)/tst/watch_dir.wasm"],
    deps=[libc],
    cmd=["python3", "$(S)/bin/tools/make.py", CLANG, WASM_LD, "$(S)/lib/c/include", libc.outputs[0], "$(B)/tst/watch_dir.wasm",
         "$(S)/tst/watch_dir.cpp", *PROTOCOL_SOURCES],
    descr="CC",
    color="cyan",
), "$(B)/tst/watch_dir")

# The probe of vm's network device of tst/test_net.py, which vm runs.
net_probe = executable("net_probe_exe", command(
    name="net_probe_module",
    inputs=["$(S)/tst/net_probe.cpp", *TOOL_INPUTS],
    outputs=["$(B)/tst/net_probe.wasm"],
    deps=[libc],
    cmd=["python3", "$(S)/bin/tools/make.py", CLANG, WASM_LD, "$(S)/lib/c/include", libc.outputs[0], "$(B)/tst/net_probe.wasm",
         "$(S)/tst/net_probe.cpp"],
    descr="CC",
    color="cyan",
), "$(B)/tst/net_probe")

# The sockets of tst/test_unix_sockets.py, which hands them to the system.
unix_sockets = executable("unix_sockets_exe", command(
    name="unix_sockets_module",
    inputs=["$(S)/tst/unix_sockets.cpp", *PROTOCOL_SOURCES, *TOOL_INPUTS],
    outputs=["$(B)/tst/unix_sockets.wasm"],
    deps=[libc],
    cmd=["python3", "$(S)/bin/tools/make.py", CLANG, WASM_LD, "$(S)/lib/c/include", libc.outputs[0], "$(B)/tst/unix_sockets.wasm",
         "$(S)/tst/unix_sockets.cpp", *PROTOCOL_SOURCES],
    descr="CC",
    color="cyan",
), "$(B)/tst/unix_sockets")

# fuse2fs, e2fsprogs' FUSE server of ext2, ext3 and ext4, on the system's
# libfuse (lib/fuse), which blk starts for such a partition (bin/fuse2fs).
FUSE_SOURCES = [*build.glob("$(S)/lib/fuse/*.cpp"), *build.glob("$(S)/lib/fuse/*.h")]
fuse2fs = command(
    name="fuse2fs",
    inputs=["$(S)/bin/fuse2fs/make.py", "$(S)/bin/fuse2fs/config.h", "$(S)/bin/fuse2fs/blkid.c", *FUSE_SOURCES, *PROTOCOL_SOURCES,
            *PROTOCOL_HEADERS, "$(S)/dev/wasm.py", *LIBC_HEADERS],
    outputs=["$(B)/bin/fuse2fs/fuse2fs.wasm"],
    deps=[libc, e2fsprogs_tarball],
    cmd=["python3", "$(S)/bin/fuse2fs/make.py", CLANG, WASM_LD, "$(S)/lib/c/include", libc.outputs[0], e2fsprogs_tarball.outputs[0],
         "$(B)/bin/fuse2fs/fuse2fs.wasm"],
    descr="CC",
    color="cyan",
)
fuse2fs_exe = executable("fuse2fs_exe", fuse2fs, "$(B)/bin/fuse2fs/fuse2fs")

# inet, the system's TCP/IP: FreeBSD's stack as F-Stack runs it in a
# program, on the network device of vm run --net (bin/inet).
inet = command(
    name="inet",
    inputs=["$(S)/bin/inet/make.py", "$(S)/bin/inet/fstack-wasm32.patch", "$(S)/bin/inet/names.h", "$(S)/bin/inet/glue.c",
            "$(S)/bin/inet/address.c", "$(S)/bin/inet/host.c", *build.glob("$(S)/bin/inet/*.h"), *build.glob("$(S)/bin/inet/*.cpp"),
            *build.glob("$(S)/bin/inet/machine/*.h"), *PROTOCOL_SOURCES, *PROTOCOL_HEADERS, "$(S)/dev/wasm.py", *LIBC_HEADERS],
    outputs=["$(B)/bin/inet/inet.wasm"],
    deps=[libc, fstack_tarball],
    cmd=["python3", "$(S)/bin/inet/make.py", CLANG, WASM_LD, "$(S)/lib/c/include", libc.outputs[0], fstack_tarball.outputs[0],
         "$(B)/bin/inet/inet.wasm"],
    descr="CC",
    color="cyan",
)
inet_exe = executable("inet_exe", inet, "$(B)/bin/inet/inet")
inet_pkg = package("bin/inet", ["--file", "bin/inet", inet_exe.outputs[0]], deps=[inet_exe])

# quic, QUIC's sockets of the system: the protocol whole, its handshake
# too, over the network's UDP, of ngtcp2's, picotls's and Mbed TLS's
# (bin/quic).
quic = command(
    name="quic",
    inputs=["$(S)/bin/quic/make.py", *build.glob("$(S)/bin/quic/*.cpp"), *build.glob("$(S)/bin/quic/*.h"), *PROTOCOL_SOURCES,
            *PROTOCOL_HEADERS, "$(S)/dev/wasm.py", *LIBC_HEADERS],
    outputs=["$(B)/bin/quic/quic.wasm"],
    deps=[libc, libngtcp2, libpicotls, libmbedtls],
    cmd=["python3", "$(S)/bin/quic/make.py", CLANG, WASM_LD, "$(S)/lib/c/include", libc.outputs[0], libngtcp2.outputs[1],
         libngtcp2.outputs[0], libpicotls.outputs[1], libpicotls.outputs[0], libmbedtls.outputs[1], libmbedtls.outputs[0],
         "$(B)/bin/quic/quic.wasm"],
    descr="CC",
    color="cyan",
)
quic_exe = executable("quic_exe", quic, "$(B)/bin/quic/quic")
quic_pkg = package("bin/quic", ["--file", "bin/quic", quic_exe.outputs[0]], deps=[quic_exe])

# The authorities a client trusts, Mozilla's, as curl's site extracts them:
# /etc/ssl/certs/ca-certificates.crt, where quic's clients (lib/libc's
# handshake), curl and wget look for them.
cacert_pkg = package("etc/cacert", ["--file", "etc/ssl/certs/ca-certificates.crt", cacert.outputs[0]], deps=[cacert])

fuse2fs_pkg = package("bin/fuse2fs", ["--file", "bin/fuse2fs", fuse2fs_exe.outputs[0]], deps=[fuse2fs_exe])

# The system's own /etc: its message of the day and its users, root alone.
base_etc = package("etc/base", ["--tree", "etc", "$(S)/bin/rootfs/etc"], inputs=build.glob("$(S)/bin/rootfs/etc/*"))

# rootfs, the first process and the VFS, has its image after it in its
# file: a system of one executable (bin/rootfs), which vm gives the image
# of as a disk. erofs of the tools serves the image at the root, with /dev
# and /run of its own, to the shell rootfs starts, and the kernel compiles
# each module as it is executed. An image is packages and their realm
# (bin/rootfs/image.py). The base system has busybox, the tools,
# fuse2fs, the network's stack and QUIC's, and the authorities a client
# trusts: its rootfs runs python's freezer as python builds.
BASE = [busybox_pkg, tools_pkg, fuse2fs_pkg, inet_pkg, quic_pkg, cacert_pkg, base_etc]
rootfs_module = command(
    name="rootfs_module",
    inputs=["$(S)/bin/rootfs/rootfs.cpp", "$(S)/lib/protocol/protocol.cpp", "$(S)/lib/protocol/protocol.h", "$(S)/bin/rootfs/make.py",
            "$(S)/dev/wasm.py", *LIBC_HEADERS],
    outputs=["$(B)/bin/rootfs/rootfs.wasm"],
    deps=[libc],
    cmd=["python3", "$(S)/bin/rootfs/make.py", CLANG, WASM_LD, "$(S)/lib/c/include", libc.outputs[0], "$(B)/bin/rootfs/rootfs.wasm",
         "$(S)/bin/rootfs/rootfs.cpp", "$(S)/lib/protocol/protocol.cpp"],
    descr="CC",
    color="cyan",
)


# The realms of the images, by an image's name.
REALMS = {}


def image(name, output, packages, arguments=(), deps=()):
    """The image of packages: their realm, the system, as ix links one
    (dev/pkg.py), and the root that names it, with the files of
    arguments, image.py's."""
    realm = f"$(B)/realm/{name}.tar.zst"
    linked = REALMS[name] = command(
        name=name + "_realm",
        inputs=["$(S)/dev/pkg.py"],
        outputs=[realm],
        deps=packages,
        cmd=["python3", "$(S)/dev/pkg.py", "realm", realm, store("rlm/system"), *(node.outputs[-1] for node in packages)],
        descr="RL",
        color="cyan",
    )
    return command(
        name=name,
        inputs=["$(S)/bin/rootfs/image.py", "$(S)/dev/pkg.py"],
        outputs=[output],
        deps=[linked, *packages, *deps],
        cmd=["python3", "$(S)/bin/rootfs/image.py", output, "--realm", realm, *(arg for node in packages for arg in ("--package", node.outputs[-1])),
             *arguments, "--server", "/bin/tools"],
        descr="IM",
        color="cyan",
    )


def system(name, packages, directory):
    """The image of a system and the rootfs of it: rootfs's executable with
    the image after it."""
    built = image(name + "_image", f"$(B)/{directory}/rootfs.img", packages)
    return built, executable(name, rootfs_module, f"$(B)/{directory}/rootfs", tail=built.outputs[0], deps=[built])


base_image, rootfs_base = system("rootfs_base", BASE, "bin/rootfs/base")

# python.wasm, its modules frozen by the freezer running in the base system, and
# the standard library as a zip; python3, the executable, ends with that
# zip, which python imports from its own file.
python = package(
    "bin/python",
    ["--file", "bin/python3", "$(B)/bin/python/python3", "--link", "bin/python", "python3"],
    inputs=[*LIBC_HEADERS, "$(S)/bin/python/pyconfig.h", "$(S)/bin/python/make.py", "$(S)/bin/python/main.c", "$(S)/dev/wasm.py",
            "$(S)/dev/exe.py"],
    outputs=["$(B)/bin/python/python.wasm", "$(B)/bin/python/stdlib.zip", "$(B)/bin/python/python3"],
    deps=[python_tarball, libc, python_core, vm, rootfs_base, *PYTHON_LIBRARIES],
    recipe=[
        [
            "python3", "$(S)/bin/python/make.py", "python",
            CLANG, WASM_LD, vm.outputs[0], rootfs_base.outputs[0],
            python_tarball.outputs[0],
            "$(S)/bin/python/pyconfig.h",
            "$(S)/lib/c/include",
            libc.outputs[0],
            *python_core.outputs,
            "$(B)/bin/python/python.wasm",
            "$(B)/bin/python/stdlib.zip",
            store("bin/python"),
            *(library.outputs[0] for library in PYTHON_LIBRARIES),
        ],
        packing("$(B)/bin/python/python.wasm", "$(B)/bin/python/python3", tail="$(B)/bin/python/stdlib.zip"),
    ],
    descr="PY",
    color="yellow",
)

# The terminfo database, aux/terminfo's share/terminfo: every terminal
# ncurses describes, as the console's type is the host's to name (TERM).
terminfo = command(
    name="terminfo",
    inputs=["$(S)/dev/terminfo.py"],
    outputs=["$(B)/share/terminfo.tar"],
    deps=[ncurses_tarball],
    cmd=["python3", "$(S)/dev/terminfo.py", ncurses_tarball.outputs[0], "$(B)/share/terminfo.tar"],
    descr="TI",
    color="cyan",
)
terminfo_pkg = package("aux/terminfo", ["--tar", "share/terminfo", terminfo.outputs[0], "terminfo"], deps=[terminfo])

# mc's libraries: PCRE2's, under GLib's regular expressions; GLib, with
# lib/glib's patch; S-Lang's screen, which reads the terminals'
# descriptions in terminfo's package.
libpcre2 = library("pcre2", pcre2_tarball, "libpcre2.a")
libglib = library("glib", glib_tarball, "libglib.a", extra=[libpcre2.outputs[1]], deps=[libpcre2],
                  inputs=["$(S)/lib/glib/glib-config.h", *build.glob("$(S)/lib/glib/*.patch")])
libslang = library("slang", slang_tarball, "libslang.a", extra=[terminfo_pkg.outputs[-1]], deps=[terminfo_pkg],
                   inputs=["$(S)/lib/slang/slang-config.h", "$(S)/dev/pkg.py"])

# ncurses' terminfo library (lib/ncurses), the termcap functions over the
# terminfo package's database, which bash's readline stands on, and
# libedit (lib/edit) on it: the line editor and history of dash.
libtinfo = library("ncurses", ncurses_tarball, "libtinfo.a", extra=[terminfo_pkg.outputs[-1], NATIVE_TOOLS], deps=[terminfo_pkg],
                   inputs=["$(S)/lib/ncurses/ncurses_cfg.h", "$(S)/dev/pkg.py"])
libedit = library("edit", libedit_tarball, "libedit.a", extra=[libtinfo.outputs[1]], deps=[libtinfo],
                  inputs=["$(S)/lib/edit/config.h"])

# What .sk has of each library.
LIBRARY_NAMES = [
    libc_names,
    names("z", ["zlib.h"], libz),
    names("bz2", ["bzlib.h"], libbz2),
    names("lzma", ["lzma.h"], liblzma),
    names("zstd", ["zstd.h", "zdict.h", "zstd_errors.h"], libzstd),
    names("sqlite3", ["sqlite3.h"], libsqlite3),
    names("mbedtls", ["mbedtls/ssl.h", "mbedtls/x509_crt.h", "mbedtls/x509_csr.h", "mbedtls/pem.h", "mbedtls/entropy.h", "mbedtls/ctr_drbg.h",
                      "mbedtls/error.h", "mbedtls/version.h", "psa/crypto.h"], libmbedtls),
    names("picotls", ["picotls.h", "picotls/mbedtls.h"], libpicotls, uses=[libmbedtls]),
    names("ngtcp2", ["ngtcp2/ngtcp2.h", "ngtcp2/ngtcp2_crypto.h", "ngtcp2/ngtcp2_crypto_picotls.h"], libngtcp2, uses=[libpicotls, libmbedtls]),
    names("nghttp2", ["nghttp2/nghttp2.h"], libnghttp2),
    names("nghttp3", ["nghttp3/nghttp3.h"], libnghttp3),
]

# mc: Midnight Commander on GLib and S-Lang, with bin/mc's patches,
# mc.wasm, and mc.tar, what it reads as it runs: its configuration, skins,
# syntax rules, scripts and help, in its package; mcedit, mcview and
# mcdiff are mc by another name.
mc = package(
    "bin/mc",
    ["--file", "bin/mc", "$(B)/bin/mc/mc", *(arg for name in ("mcedit", "mcview", "mcdiff") for arg in ("--link", "bin/" + name, "mc")),
     *(arg for member in ("etc/mc", "share/mc", "libexec/mc") for arg in ("--tar", member, "$(B)/bin/mc/mc.tar", member))],
    inputs=[*LIBC_HEADERS, "$(S)/bin/mc/make.py", "$(S)/bin/mc/man2hlp.py", "$(S)/bin/mc/mc-config.h", *build.glob("$(S)/bin/mc/*.patch"),
            "$(S)/dev/wasm.py", "$(S)/dev/exe.py"],
    outputs=["$(B)/bin/mc/mc.wasm", "$(B)/bin/mc/mc.tar", "$(B)/bin/mc/mc"],
    deps=[mc_tarball, libc, libglib, libpcre2, libslang],
    recipe=[
        ["python3", "$(S)/bin/mc/make.py", CLANG, WASM_LD, "$(S)/lib/c/include", libc.outputs[0], mc_tarball.outputs[0],
         libglib.outputs[1], libglib.outputs[0], libpcre2.outputs[0], libslang.outputs[1], libslang.outputs[0],
         "$(B)/bin/mc/mc.wasm", "$(B)/bin/mc/mc.tar", store("bin/mc")],
        packing("$(B)/bin/mc/mc.wasm", "$(B)/bin/mc/mc"),
    ],
    descr="CC",
    color="cyan",
)

# dash, the shell of POSIX (bin/dash), with libedit's line editor and
# history, dash.wasm packed.
dash = package(
    "bin/dash",
    ["--file", "bin/dash", "$(B)/bin/dash/dash"],
    inputs=[*LIBC_HEADERS, "$(S)/bin/dash/make.py", "$(S)/bin/dash/dash-config.h", "$(S)/dev/wasm.py", "$(S)/dev/exe.py"],
    outputs=["$(B)/bin/dash/dash.wasm", "$(B)/bin/dash/dash"],
    deps=[dash_tarball, libc, libedit, libtinfo],
    recipe=[
        ["python3", "$(S)/bin/dash/make.py", CLANG, WASM_LD, "$(S)/lib/c/include", libc.outputs[0], dash_tarball.outputs[0],
         NATIVE_TOOLS, libedit.outputs[1], libedit.outputs[0], libtinfo.outputs[0], "$(B)/bin/dash/dash.wasm"],
        packing("$(B)/bin/dash/dash.wasm", "$(B)/bin/dash/dash"),
    ],
    descr="CC",
    color="cyan",
)

# bash, the GNU shell (bin/bash), with its official patches and ours, its
# line editor its readline on libtinfo, bash.wasm packed.
bash = package(
    "bin/bash",
    ["--file", "bin/bash", "$(B)/bin/bash/bash"],
    inputs=[*LIBC_HEADERS, "$(S)/bin/bash/make.py", "$(S)/bin/bash/bash-config.h", "$(S)/bin/bash/buildconf.h",
            *build.glob("$(S)/bin/bash/patches/*.patch"), "$(S)/dev/wasm.py", "$(S)/dev/exe.py"],
    outputs=["$(B)/bin/bash/bash.wasm", "$(B)/bin/bash/bash"],
    deps=[bash_tarball, *bash_patches, libc, libtinfo],
    recipe=[
        ["python3", "$(S)/bin/bash/make.py", CLANG, WASM_LD, LLVM_AR, "$(S)/lib/c/include", libc.outputs[0], bash_tarball.outputs[0],
         NATIVE_TOOLS, libtinfo.outputs[1], libtinfo.outputs[0], "$(B)/bin/bash/bash.wasm", *(patch.outputs[0] for patch in bash_patches)],
        packing("$(B)/bin/bash/bash.wasm", "$(B)/bin/bash/bash"),
    ],
    descr="CC",
    color="cyan",
)

# GNU make (bin/make): make.wasm packed.
make = package(
    "bin/make",
    ["--file", "bin/make", "$(B)/bin/make/make"],
    inputs=[*LIBC_HEADERS, "$(S)/bin/make/make.py", "$(S)/bin/make/make-config.h", "$(S)/dev/wasm.py", "$(S)/dev/exe.py"],
    outputs=["$(B)/bin/make/make.wasm", "$(B)/bin/make/make"],
    deps=[make_tarball, libc],
    recipe=[
        ["python3", "$(S)/bin/make/make.py", CLANG, WASM_LD, "$(S)/lib/c/include", libc.outputs[0], make_tarball.outputs[0],
         "$(B)/bin/make/make.wasm"],
        packing("$(B)/bin/make/make.wasm", "$(B)/bin/make/make"),
    ],
    descr="CC",
    color="cyan",
)

# ninja (bin/ninja), on lib/cxx: ninja.wasm packed.
ninja = package(
    "bin/ninja",
    ["--file", "bin/ninja", "$(B)/bin/ninja/ninja"],
    inputs=[*LIBC_HEADERS, "$(S)/bin/ninja/make.py", "$(S)/dev/wasm.py", "$(S)/dev/exe.py"],
    outputs=["$(B)/bin/ninja/ninja.wasm", "$(B)/bin/ninja/ninja"],
    deps=[ninja_tarball, libc, libcxx],
    recipe=[
        ["python3", "$(S)/bin/ninja/make.py", CLANG, WASM_LD, "$(S)/lib/c/include", libc.outputs[0], libcxx.outputs[1], libcxx.outputs[0],
         ninja_tarball.outputs[0], "$(B)/bin/ninja/ninja.wasm"],
        packing("$(B)/bin/ninja/ninja.wasm", "$(B)/bin/ninja/ninja"),
    ],
    descr="CC",
    color="cyan",
)

# CMake (bin/cmake), on lib/cxx's library of exceptions: cmake and ctest,
# their modules packed, and the modules and templates they find beside
# their programs, share/cmake-<version>. The host gives cmake and ninja, as
# for LLVM.
cmake = package(
    "bin/cmake",
    ["--file", "bin/cmake", "$(B)/bin/cmake/cmake", "--file", "bin/ctest", "$(B)/bin/cmake/ctest",
     "--tar", "share", "$(B)/bin/cmake/share.tar", "share"],
    inputs=[*LIBC_HEADERS, "$(S)/bin/cmake/make.py", "$(S)/bin/cmake/pizdos.cmake", "$(S)/dev/cross.py", "$(S)/dev/wasm.py",
            "$(S)/dev/exe.py"],
    outputs=["$(B)/bin/cmake/cmake.wasm", "$(B)/bin/cmake/ctest.wasm", "$(B)/bin/cmake/share.tar", "$(B)/bin/cmake/cmake",
             "$(B)/bin/cmake/ctest"],
    deps=[cmake_tarball, libc, libcxx],
    recipe=[
        ["python3", "$(S)/bin/cmake/make.py", CLANG, CLANGXX, LLVM_AR, LLVM_RANLIB,
         shutil.which("cmake") or "cmake", shutil.which("ninja") or "ninja", cmake_tarball.outputs[0],
         "$(S)/lib/c/include", libc.outputs[0], libcxx.outputs[1], libcxx.outputs[2],
         "$(B)/bin/cmake/cmake.wasm", "$(B)/bin/cmake/ctest.wasm", "$(B)/bin/cmake/share.tar"],
        packing("$(B)/bin/cmake/cmake.wasm", "$(B)/bin/cmake/cmake"),
        packing("$(B)/bin/cmake/ctest.wasm", "$(B)/bin/cmake/ctest"),
    ],
    descr="CC",
    color="cyan",
)

# GNU awk (bin/gawk): gawk.wasm packed, and awk a link to it: the awk of
# a system that builds, where busybox's is the base system's.
gawk = package(
    "bin/gawk",
    ["--file", "bin/gawk", "$(B)/bin/gawk/gawk", "--link", "bin/awk", "gawk"],
    inputs=[*LIBC_HEADERS, "$(S)/bin/gawk/make.py", "$(S)/bin/gawk/gawk-config.h", "$(S)/dev/wasm.py", "$(S)/dev/exe.py"],
    outputs=["$(B)/bin/gawk/gawk.wasm", "$(B)/bin/gawk/gawk"],
    deps=[gawk_tarball, libc],
    recipe=[
        ["python3", "$(S)/bin/gawk/make.py", CLANG, WASM_LD, "$(S)/lib/c/include", libc.outputs[0], gawk_tarball.outputs[0],
         "$(B)/bin/gawk/gawk.wasm"],
        packing("$(B)/bin/gawk/gawk.wasm", "$(B)/bin/gawk/gawk"),
    ],
    descr="CC",
    color="cyan",
)

# /bin/aot: the compiler as a program of the system, aot.wasm packed.
aot_exe = executable("aot_exe", aot, "$(B)/bin/aot/exe/aot")
aot_pkg = package("bin/aot", ["--file", "bin/aot", aot_exe.outputs[0]], deps=[aot_exe])

# curl (bin/curl): libcurl and its tool, its TLS Mbed TLS's, HTTP/2
# nghttp2's, HTTP/3 nghttp3's over quic's sockets (bin/curl/cf-quic.c),
# and the encodings of a transfer zlib's and zstd's.
CURL_LIBRARIES = [libmbedtls, libnghttp2, libnghttp3, libz, libzstd]
curl = command(
    name="curl",
    inputs=[*LIBC_HEADERS, "$(S)/bin/curl/make.py", "$(S)/bin/curl/curl_config.h", "$(S)/bin/curl/cf-quic.c", "$(S)/bin/curl/cf-quic.h",
            "$(S)/dev/wasm.py"],
    outputs=["$(B)/bin/curl/curl.wasm"],
    deps=[curl_tarball, libc, *CURL_LIBRARIES],
    cmd=["python3", "$(S)/bin/curl/make.py", CLANG, WASM_LD, "$(S)/lib/c/include", libc.outputs[0], curl_tarball.outputs[0],
         "$(B)/bin/curl/curl.wasm", *(output for library in CURL_LIBRARIES for output in (library.outputs[1], library.outputs[0]))],
    descr="CC",
    color="cyan",
)
curl_exe = executable("curl_exe", curl, "$(B)/bin/curl/curl")
curl_pkg = package("bin/curl", ["--file", "bin/curl", curl_exe.outputs[0]], deps=[curl_exe])

# GNU wget (bin/wget): its TLS Mbed TLS's, through a backend of ours, and a
# transfer's gzip zlib's. Its package is after busybox's, whose wget the
# realm's bin/wget is no more.
WGET_LIBRARIES = [libmbedtls, libz]
wget = command(
    name="wget",
    inputs=[*LIBC_HEADERS, "$(S)/bin/wget/make.py", "$(S)/bin/wget/wget-config.h", "$(S)/bin/wget/mbedtls.c", "$(S)/bin/wget/xalloc-die.c",
            "$(S)/dev/wasm.py"],
    outputs=["$(B)/bin/wget/wget.wasm"],
    deps=[wget_tarball, libc, *WGET_LIBRARIES],
    cmd=["python3", "$(S)/bin/wget/make.py", CLANG, WASM_LD, "$(S)/lib/c/include", libc.outputs[0], wget_tarball.outputs[0],
         "$(B)/bin/wget/wget.wasm", *(output for library in WGET_LIBRARIES for output in (library.outputs[1], library.outputs[0]))],
    descr="CC",
    color="cyan",
)
wget_exe = executable("wget_exe", wget, "$(B)/bin/wget/wget")
wget_pkg = package("bin/wget", ["--file", "bin/wget", wget_exe.outputs[0]], deps=[wget_exe])

# The system: the base system, python, mc, the terminals' descriptions,
# doom, the compiler, dash, bash, curl and wget.
SYSTEM = [*BASE, python, mc, terminfo_pkg, doom, aot_pkg, dash, bash, curl_pkg, wget_pkg]
rootfs_image, rootfs = system("rootfs", SYSTEM, "bin/rootfs")

# clang for this system: LLVM's multicall program of the release lib/cxx
# comes from, compiled against lib/c and lib/cxx, the headers clang keeps
# beside it, and the release's two table generators for the system, which
# LLVM's recipe is given there. The host gives cmake, ninja and its own
# llvm-tblgen and clang-tblgen of the release on PATH.
LLVM_TBLGEN = shutil.which("llvm-tblgen") or ""
CLANG_TBLGEN = shutil.which("clang-tblgen") or ""

clang = command(
    name="clang",
    inputs=[*LIBC_HEADERS, "$(S)/bin/clang/make.py", "$(S)/dev/cross.py", "$(S)/dev/wasm.py"],
    outputs=["$(B)/bin/clang/llvm.wasm", "$(B)/bin/clang/resource.tar", "$(B)/bin/clang/llvm-tblgen.wasm",
             "$(B)/bin/clang/clang-tblgen.wasm"],
    deps=[llvm_tarball, libc, libcxx],
    cmd=[
        "python3", "$(S)/bin/clang/make.py",
        CLANG, CLANGXX, LLVM_AR, LLVM_RANLIB,
        shutil.which("cmake") or "cmake", shutil.which("ninja") or "ninja",
        llvm_tarball.outputs[0], LLVM_TBLGEN, CLANG_TBLGEN,
        "$(S)/lib/c/include", libc.outputs[0], libcxx.outputs[1], libcxx.outputs[0],
        "$(B)/bin/clang/llvm.wasm", "$(B)/bin/clang/resource.tar", "$(B)/bin/clang/llvm-tblgen.wasm", "$(B)/bin/clang/clang-tblgen.wasm",
    ],
    descr="CL",
    color="green",
)
# llvm's module is 230 MB: zstd's level 3 packs it in a second.
llvm_exe = executable("llvm_exe", clang, "$(B)/bin/clang/llvm", level=3)

# pzd packs a module into an executable inside the system, as dev/exe.py
# does outside: test_clang runs what clang links there.
pzd_module = command(
    name="pzd_module",
    inputs=[*LIBC_HEADERS, "$(S)/bin/pzd/pzd.c", "$(S)/tst/libc/make.py", "$(S)/dev/wasm.py"],
    outputs=["$(B)/bin/pzd/pzd.wasm"],
    deps=[libc],
    cmd=["python3", "$(S)/tst/libc/make.py", CLANG, WASM_LD, "$(S)/bin/pzd/pzd.c", "$(S)/lib/c/include", libc.outputs[0], "$(B)/bin/pzd/pzd.wasm"],
    descr="CC",
    color="green",
)
pzd = executable("pzd", pzd_module, "$(B)/bin/pzd/pzd")

# test_libc's program: lib/c's functions with deterministic results.
libc_check = command(
    name="libc_check",
    inputs=[*LIBC_HEADERS, "$(S)/tst/libc/check.c", "$(S)/tst/libc/make.py", "$(S)/dev/wasm.py"],
    outputs=["$(B)/tst/libc/check.wasm"],
    deps=[libc],
    cmd=["python3", "$(S)/tst/libc/make.py", CLANG, WASM_LD, "$(S)/tst/libc/check.c", "$(S)/lib/c/include", libc.outputs[0], "$(B)/tst/libc/check.wasm"],
    descr="CC",
    color="green",
)
libc_check_exe = executable("libc_check_exe", libc_check, "$(B)/tst/libc/check")

# test_asan's program: lib/c's allocator, string functions and calls misused,
# one memory error a case, built as test_libc's is but with -g, so the
# traces name the lines; `vm run --asan` compiles it with the shadow map.
asan_check = command(
    name="asan_check",
    inputs=[*LIBC_HEADERS, "$(S)/tst/asan/check.c", "$(S)/tst/libc/make.py", "$(S)/dev/wasm.py"],
    outputs=["$(B)/tst/asan/check.wasm"],
    deps=[libc],
    cmd=["python3", "$(S)/tst/libc/make.py", CLANG, WASM_LD, "$(S)/tst/asan/check.c", "$(S)/lib/c/include", libc.outputs[0], "$(B)/tst/asan/check.wasm", "-g"],
    descr="CC",
    color="green",
)
asan_check_exe = executable("asan_check_exe", asan_check, "$(B)/tst/asan/check")

# test_libc_link's program: ndbm's, with -g and functions of its own besides,
# as many as make its count of functions 127.
libc_link_check = command(
    name="libc_link_check",
    inputs=[*LIBC_HEADERS, "$(S)/tst/link/check.c", "$(S)/tst/link/make.py", "$(S)/dev/wasm.py"],
    outputs=["$(B)/tst/link/check.wasm"],
    deps=[libc],
    cmd=["python3", "$(S)/tst/link/make.py", CLANG, WASM_LD, "$(S)/tst/link/check.c", "$(S)/lib/c/include", libc.outputs[0],
         "$(B)/tst/link/check.wasm"],
    descr="CC",
    color="green",
)

# test_cxx's program: lib/cxx's library over lib/c with deterministic results.
cxx_check = command(
    name="cxx_check",
    inputs=[*LIBC_HEADERS, "$(S)/tst/cxx/check.cpp", "$(S)/tst/cxx/make.py", "$(S)/dev/wasm.py"],
    outputs=["$(B)/tst/cxx/check.wasm"],
    deps=[libc, libcxx],
    cmd=["python3", "$(S)/tst/cxx/make.py", CLANG, WASM_LD, "$(S)/tst/cxx/check.cpp", "$(S)/lib/c/include", libc.outputs[0],
         libcxx.outputs[1], libcxx.outputs[0], "$(B)/tst/cxx/check.wasm"],
    descr="CC",
    color="green",
)
cxx_check_exe = executable("cxx_check_exe", cxx_check, "$(B)/tst/cxx/check")

# Its program that throws, over lib/cxx's library of exceptions.
cxx_throws = command(
    name="cxx_throws",
    inputs=[*LIBC_HEADERS, "$(S)/tst/cxx/throws.cpp", "$(S)/tst/cxx/make.py", "$(S)/dev/wasm.py"],
    outputs=["$(B)/tst/cxx/throws.wasm"],
    deps=[libc, libcxx],
    cmd=["python3", "$(S)/tst/cxx/make.py", CLANG, WASM_LD, "$(S)/tst/cxx/throws.cpp", "$(S)/lib/c/include", libc.outputs[0],
         libcxx.outputs[1], libcxx.outputs[2], "$(B)/tst/cxx/throws.wasm", "exceptions"],
    descr="CC",
    color="green",
)
cxx_throws_exe = executable("cxx_throws_exe", cxx_throws, "$(B)/tst/cxx/throws")


# The WebAssembly spec testsuite through `vm spec`; wast2json comes from
# wabt, under ix run bld/wabt.
TESTSUITE = "9b9fbf8260507169066bf3e8de7b01fb8c145e55"
WAST2JSON = shutil.which("wast2json") or ""
WAT2WASM = shutil.which("wat2wasm") or ""

testsuite_tarball = fetch(
    "testsuite_tarball",
    f"https://github.com/WebAssembly/testsuite/archive/{TESTSUITE}.tar.gz",
    "0d0ed50f55f17f25b5db9e28d3d84d4a0a9feb5e97fd9a718f6d7017b16eb2e4",
    f"$(B)/ext/testsuite-{TESTSUITE}.tar.gz",
)

vm_spec_test = command(
    name="test_vm_spec",
    inputs=["$(S)/tst/vm_spec.py"],
    outputs=["$(B)/tst/vm_spec.stamp"],
    deps=[vm, aot_native, testsuite_tarball],
    cmd=["python3", "$(S)/tst/vm_spec.py", vm.outputs[0], WAST2JSON, testsuite_tarball.outputs[0], "$(B)/tst/vm_spec.stamp", aot_native.outputs[0]],
    descr="TS",
    color="green",
)

# Exceptions, a file of our own through `vm spec` (tst/wat/exceptions.wast):
# wast2json reads too little of the testsuite's.
exceptions_test = command(
    name="test_exceptions",
    inputs=["$(S)/tst/test_exceptions.py", "$(S)/tst/vm_spec.py", "$(S)/tst/wat/exceptions.wast"],
    outputs=["$(B)/tst/exceptions.stamp"],
    deps=[vm, aot_native],
    cmd=[["python3", "$(S)/tst/test_exceptions.py", vm.outputs[0], WAST2JSON, "$(S)/tst/wat/exceptions.wast", aot_native.outputs[0]],
         touch("$(B)/tst/exceptions.stamp")],
    descr="TS",
    color="green",
)

# tst/wazero: a WASI runner on wazero, what vm is measured against. Its
# modules, checked against go.sum, are fetched once; the build has no network.
wazero_modules = command(
    name="wazero_modules",
    local=True,
    inputs=["$(S)/dev/go.py", "$(S)/tst/wazero/go.mod", "$(S)/tst/wazero/go.sum"],
    outputs=["$(B)/tst/wazero/modules.tar"],
    cmd=["python3", "$(S)/dev/go.py", "download", GO, "$(S)/tst/wazero", "$(B)/tst/wazero/modules.tar"],
    descr="FE",
    color="blue",
)

wazero = command(
    name="wazero",
    inputs=[*build.glob("$(S)/tst/wazero/*.go"), "$(S)/tst/wazero/go.mod", "$(S)/tst/wazero/go.sum", "$(S)/dev/go.py"],
    outputs=["$(B)/tst/wazero/wazero"],
    deps=[wazero_modules],
    cmd=[
        "python3", "$(S)/dev/go.py", "build", GO, "$(S)/tst/wazero", "$(B)/tst/wazero/wazero",
        "--modules", wazero_modules.outputs[0],
    ],
    descr="GO",
    color="light-blue",
)

# The stand compares vm's code with native code of the same programs:
# the C++ compiler, and decode release 16, pure C/C++ wasm whose native
# column uses the same wrappers and the libraries of the ix revision that
# built that release. dev/stand/build.sh supplies those libraries and the
# host toolchain.
DECODE_IX = "53f12e265c480e7849bfa58eedf608db63020b1b"
DECODE = {
    "im": ("im", "0a168cb80eb61c6540a4e445a509f0d57b086565e99da0605671fb8d61b99783", "lib/image/magick/wasm/decode.c", "06a48395995911dc4f6ddeaf5fd07b13232de1872eb5d5f340fc01cad735a8c1"),
    "pdf": ("pdf", "ab2c0067403b605b2bdc2009e4bb0a48df80511a19c5ccca9785f27dd9d4df0d", "lib/pdf/ium/wasm/pdf.c", "e6ae5484e10deb16e338a4dbc7dc9d9f0d8834b51f9bff397eba6b4eb6282e65"),
    "djvu": ("djvu", "82468c78dcc7d9a3a5f2cd2d9a7cc961b215e485f09104cdefa3da11e32137a3", "lib/djvulibre/wasm/djvu.cpp", "68cecb4c5947fdb340e56a9d8627f7a16ce1f286279e43826aeff8f253ae5e5c"),
    "svg": ("svg_simple", "377cdcf753d46b07c749a2a593edbd7bc3c6539537779591f6ba9af93ee48ebb", "lib/svg/wasm/simple/svg.c", "054cb55d74726ef04be7c03af517b016d5207ab2854f0f6b5dffbec785af33b8"),
    "magic": ("magic", "3d5a2a4a148126b587836004d1e09e0c90d2c062b6b94179c4f40c57b092d41e", "lib/magic/wasm/magic.c", "9caceafefa48fed7ef7ca358f249c0b4347f595f79b5976d133ca90738e9a658"),
}
NATIVE_CONFIG = json.dumps({
    "cc": CLANG,
    "ar": LLVM_AR,
    "cxx": shutil.which("clang++") or "clang++",
    "pkg_config": shutil.which("pkg-config") or "pkg-config",
    "cppflags": build.cppflags,
    "cflags": build.cflags,
    "cxxflags": build.cxxflags,
    "ldflags": build.ldflags,
    "magic_data": os.environ.get("MAGIC_DATA", ""),
    "ix": os.environ.get("STAND_IX_REV", ""),
    "scalar": os.environ.get("STAND_NATIVE_SCALAR", ""),
}, sort_keys=True)
decode_stand = []

for kind, (module, digest, source, source_digest) in DECODE.items():
    folder = f"$(B)/stand/decode/{kind}"
    packed = fetch(f"stand_{kind}_download", f"https://github.com/impulse-desktop/decode/releases/download/16/{module}.wasm.zstd", digest, f"{folder}/input.wasm.zstd")
    wasm = command(
        name=f"stand_{kind}_wasm",
        deps=[packed],
        outputs=[f"{folder}/input.wasm"],
        cmd=[shutil.which("zstd") or "zstd", "-d", "-q", "-f", packed.outputs[0], "-o", f"{folder}/input.wasm"],
        descr="UZ", color="blue",
    )
    obj = command(
        name=f"stand_{kind}_aot",
        deps=[vm, wasm],
        outputs=[f"{folder}/module.o"],
        cmd=[vm.outputs[0], "-o", f"{folder}/module.o", wasm.outputs[0]],
        descr="AO", color="light-cyan",
    )
    wrapper = fetch(f"stand_{kind}_source", f"https://raw.githubusercontent.com/pg83/ix/{DECODE_IX}/pkgs/{source}", source_digest, f"{folder}/wrapper" + os.path.splitext(source)[1])
    native = command(
        name=f"stand_{kind}_native",
        inputs=["$(S)/dev/stand/native.py", "$(S)/dev/stand/native.h", "$(S)/dev/stand/decode.c"],
        deps=[wrapper],
        outputs=[f"{folder}/native"],
        cmd=["python3", "$(S)/dev/stand/native.py", kind, wrapper.outputs[0], f"{folder}/native", NATIVE_CONFIG],
        env={"PKG_CONFIG_PATH": os.environ.get("PKG_CONFIG_PATH", "")},
        descr="CC", color="green",
    )
    decode_stand.extend([obj, native])

# CPython built natively from the tarball python.wasm comes from, with its
# built-in modules, against python.wasm on dev/stand/pybench.py.
stand_python_native = command(
    name="stand_python_native",
    inputs=["$(S)/dev/stand/python.py", "$(S)/bin/python/make.py", "$(S)/dev/wasm.py"],
    deps=[python_tarball],
    outputs=["$(B)/stand/python/native"],
    cmd=["python3", "$(S)/dev/stand/python.py", python_tarball.outputs[0], "$(B)/stand/python/native", NATIVE_CONFIG],
    descr="CC", color="green",
)

stand_corpus = fetch(
    "stand_corpus",
    "https://raw.githubusercontent.com/pg83/store/1a4411b2ee6fdf6c3a05b7ddafd4d71ab79dbb54/decode-corpus-1.tgz",
    "0d6a8975159dd12a0a8d6bee270659791780bef806151790054205326c6d2685",
    "$(B)/stand/decode-corpus-1.tgz",
)

# A reactor of no imports the stand links (test_stand.py): it exports what
# the stand calls, and its stack is the one it links, for the stand gives
# no stack blocks.
stand_fixture = command(
    name="stand_fixture",
    inputs=["$(S)/tst/stand/fixture.cpp"],
    outputs=["$(B)/tst/stand/fixture.wasm"],
    cmd=[CLANG, *AOT_FLAGS, "--target=wasm32-unknown-unknown", "-ffreestanding", "-nostdlib", "-nostdinc", "-nostdinc++", "-mbulk-memory",
         "-Xclang", "-target-abi", "-Xclang", "experimental-mv", "-Wl,--no-entry", "-Wl,--export-memory", "-Wl,--stack-first",
         "-Wl,-z,stack-size=4195328", "$(S)/tst/stand/fixture.cpp", "-o", "$(B)/tst/stand/fixture.wasm"],
    descr="CC", color="green",
)

# What each test runs against: its arguments are the outputs of these nodes.
chaos_check = command(
    name="chaos_check",
    inputs=[*LIBC_HEADERS, "$(S)/tst/chaos/check.c", "$(S)/tst/libc/make.py", "$(S)/dev/wasm.py"],
    outputs=["$(B)/tst/chaos/check.wasm"],
    deps=[libc],
    cmd=["python3", "$(S)/tst/libc/make.py", CLANG, WASM_LD, "$(S)/tst/chaos/check.c", "$(S)/lib/c/include", libc.outputs[0], "$(B)/tst/chaos/check.wasm", "-g"],
    descr="CC", color="green",
)
chaos_check_exe = executable("chaos_check_exe", chaos_check, "$(B)/tst/chaos/check")
# The first process of test_memory_pool.py's vm, whose guests' memory it
# makes small.
memory_pool = executable("memory_pool_exe", command(
    name="memory_pool_module",
    inputs=[*LIBC_HEADERS, "$(S)/tst/memory_pool.c", "$(S)/tst/libc/make.py", "$(S)/dev/wasm.py"],
    outputs=["$(B)/tst/memory_pool.wasm"],
    deps=[libc],
    cmd=["python3", "$(S)/tst/libc/make.py", CLANG, WASM_LD, "$(S)/tst/memory_pool.c", "$(S)/lib/c/include", libc.outputs[0], "$(B)/tst/memory_pool.wasm"],
    descr="CC", color="green",
), "$(B)/tst/memory_pool")
host_syscalls_filter = command(
    name="host_syscalls_filter",
    inputs=["$(S)/tst/host_syscalls/filter.c"],
    outputs=["$(B)/tst/host_syscalls/filter"],
    cmd=[CLANG, *build.cppflags, *build.cflags, "-O2", "$(S)/tst/host_syscalls/filter.c", "-o", "$(B)/tst/host_syscalls/filter", *build.ldflags],
    descr="CC", color="green",
)

UNIT_TOOLS = json.dumps({
    "cc": CLANG,
    "ld": WASM_LD,
    "aot": aot_native.outputs[0],
    "vm": vm.outputs[0],
    "c_headers": "$(S)/lib/c/include",
    "libc": libc.outputs[0],
    "cxx_headers": libcxx.outputs[1],
    "libcxx": libcxx.outputs[0],
    "host_cflags": [*build.cppflags, *build.cxxflags],
    "host_ldflags": build.ldflags,
}, sort_keys=True)
unit_tests = []
coverage_cases = []
coverage_dependencies = []
coverage_inputs = ["$(S)/dev/coverage.py", "$(S)/dev/coverage_wasm.py", "$(S)/tst/unit/run.py", "$(S)/dev/wasm.py", "$(S)/dev/wasm_info.py"]
coverage_filter = os.environ.get("COVERAGE_TESTS", "")


def coverage_case(name, command_line, inputs, dependencies):
    if coverage_filter and not re.search(coverage_filter, name):
        return
    coverage_cases.append({"name": name, "command": command_line})
    coverage_inputs.extend(inputs)
    coverage_dependencies.extend(dependencies)

# A unit test is built first, its executable /tests/unit/<name> of the
# image of the tests, which every test of the system boots rootfs from:
# the system's programs and the tests' own (tst/unit/run.py).
unit_cases = []
for source in build.glob("$(S)/tst/unit/**/*.cpp"):
    name = source[len("$(S)/tst/unit/"):-len(".cpp")]
    prefix = f"$(B)/tst/unit/{name}"
    unit_cases.append((name, source, prefix, command(
        name="unit_" + name.replace("/", "_") + "_exe",
        inputs=[source, "$(S)/tst/unit/run.py", "$(S)/dev/wasm.py", "$(S)/dev/exe.py", *LIBC_HEADERS],
        outputs=[prefix + suffix for suffix in (".exe", ".wasm", ".native.o", ".embedded.o")],
        deps=[aot_native, vm, libc, libcxx],
        cmd=["python3", "$(S)/tst/unit/run.py", "build", source, prefix, UNIT_TOOLS],
        env={"PYTHONDONTWRITEBYTECODE": "1"},
        descr="EE", color="green",
    )))

# The programs and data of the tests of the system, each test's under
# /tests/<test> of the image of the tests: files from outputs, trees of
# the source.
TEST_FILES = [
    ("/tests/libc/check", libc_check_exe),
    ("/tests/cxx/check", cxx_check_exe),
    ("/tests/cxx/throws", cxx_throws_exe),
    ("/tests/asan/check", asan_check_exe),
    ("/tests/chaos/check", chaos_check_exe),
]
TEST_TREES = [("/tests/libc/etc", "$(S)/tst/libc/etc"), ("/tests/busybox", "$(S)/tst/busybox")]
# CPython's own tests, the package test, which test_python puts on
# PYTHONPATH.
TEST_TARS = [("/tests/python/test", python_tarball, f"Python-{PYTHON}/Lib/test")]

tests_image = image(
    "tests_image", "$(B)/tst/tests.img", SYSTEM,
    [*(arg for name, _, prefix, _ in unit_cases for arg in ("--file", "/tests/unit/" + name, prefix + ".exe")),
     *(arg for path, node in TEST_FILES for arg in ("--file", path, node.outputs[0])),
     *(arg for path, tree in TEST_TREES for arg in ("--tree", path, tree)),
     *(arg for path, node, member in TEST_TARS for arg in ("--tar", path, node.outputs[0], member))],
    deps=[*(built for _, _, _, built in unit_cases), *dict.fromkeys(node for _, node in TEST_FILES), *(node for _, node, _ in TEST_TARS)],
)
SYSTEM_TOOLS = {"vm": vm.outputs[0], "rootfs": rootfs.outputs[0], "image": tests_image.outputs[0]}

# The image of the system and its toolchain, which test_clang, test_cc and
# test_cmake boot: the system's packages, clang's and those of what builds
# a program inside. bin/clang is LLVM's multicall executable, bin/llvm, with clang,
# clang++ and wasm-ld links, its resource headers in lib/clang beside
# it, where clang finds them from its file, and llvm-tblgen and
# clang-tblgen, which a build of LLVM runs; lib/c and lib/cxx are lib/c's
# and lib/cxx's headers and libraries, which the realm has in its include
# and lib; bin/pzd is pzd; bin/cc is cc and the other usual names of a
# toolchain; bin/make, bin/ninja and bin/cmake are make, ninja and CMake,
# and bin/gawk GNU awk, awk here: its link is the realm's of the two awks,
# the package being after busybox's.
clang_pkg = package("bin/clang", ["--file", "bin/llvm", llvm_exe.outputs[0],
                                  *(arg for name in ("clang", "clang++", "wasm-ld") for arg in ("--link", "bin/" + name, "llvm")),
                                  "--tar", "lib/clang", clang.outputs[1], "lib/clang",
                                  "--file", "bin/llvm-tblgen", "$(B)/bin/clang/llvm-tblgen",
                                  "--file", "bin/clang-tblgen", "$(B)/bin/clang/clang-tblgen"],
                    inputs=["$(S)/dev/exe.py"], outputs=["$(B)/bin/clang/llvm-tblgen", "$(B)/bin/clang/clang-tblgen"],
                    recipe=[packing(clang.outputs[2], "$(B)/bin/clang/llvm-tblgen"), packing(clang.outputs[3], "$(B)/bin/clang/clang-tblgen")],
                    deps=[llvm_exe, clang])
libc_pkg = package("lib/c", ["--tar", "include", libc_headers.outputs[0], "include", "--file", "lib/libc.a", libc.outputs[0]],
                   deps=[libc_headers, libc])
libcxx_pkg = package("lib/cxx", ["--tar", "include/c++", libcxx.outputs[1], "include/c++", "--file", "lib/libc++.a", libcxx.outputs[0],
                                 "--file", "lib/exceptions/libc++.a", libcxx.outputs[2]],
                     deps=[libcxx])
pzd_pkg = package("bin/pzd", ["--file", "bin/pzd", pzd.outputs[0]], deps=[pzd])

# cc for this system (bin/cc): cc, c++ and cpp, clang with what a program
# of the system is compiled and linked with, clang's configuration files
# of etc/cc; ld, wasm-ld whose output pzd packs, so that what is linked
# runs, and strip, which strips such an executable's module; gcc and g++,
# their other names; the names LLVM's program has its other tools by; and
# the libraries a program names besides libc, empty.
CC_SCRIPTS = ["cc", "c++", "cpp", "ld", "strip"]
CC_TOOLS = ["ar", "ranlib", "nm", "objcopy", "objdump", "readelf", "size"]
CC_LIBRARIES = ["m", "pthread", "rt", "dl", "crypt", "util", "resolv", "xnet"]
cc_pkg = package(
    "bin/cc",
    [*(arg for name in CC_SCRIPTS for arg in ("--file", "bin/" + name, "$(S)/bin/cc/" + name)),
     "--link", "bin/gcc", "cc", "--link", "bin/g++", "c++",
     *(arg for name in CC_TOOLS for arg in ("--link", "bin/" + name, "/bin/llvm")),
     "--file", "etc/cc/cc.cfg", "$(B)/bin/cc/cc.cfg", "--file", "etc/cc/c++.cfg", "$(B)/bin/cc/c++.cfg",
     "--file", "etc/cc/c++-noexcept.cfg", "$(B)/bin/cc/c++-noexcept.cfg",
     *(arg for name in CC_LIBRARIES for arg in ("--file", f"lib/lib{name}.a", "$(B)/bin/cc/empty.a"))],
    inputs=[*("$(S)/bin/cc/" + name for name in CC_SCRIPTS), "$(S)/bin/cc/make.py", "$(S)/dev/wasm.py"],
    outputs=["$(B)/bin/cc/cc.cfg", "$(B)/bin/cc/c++.cfg", "$(B)/bin/cc/c++-noexcept.cfg", "$(B)/bin/cc/empty.a"],
    recipe=[["python3", "$(S)/bin/cc/make.py", "$(B)/bin/cc/cc.cfg", "$(B)/bin/cc/c++.cfg", "$(B)/bin/cc/c++-noexcept.cfg",
             "$(B)/bin/cc/empty.a"]],
)
clang_image = image("clang_image", "$(B)/tst/clang.img", [*SYSTEM, clang_pkg, libc_pkg, libcxx_pkg, pzd_pkg, cc_pkg, make, ninja, cmake, gawk])

# What boot's scripts make of in the system (boot/env.sh): the scripts,
# the recipes they run and what those read of the tree, a tar test_boot
# gives the system on a disk (dev/tree.py).
ROOT = os.path.dirname(os.path.abspath(__file__))


def tree(*patterns):
    """The files of the tree the patterns name, but those python leaves
    beside its sources."""
    return [path for pattern in patterns for path in build.glob(pattern)
            if "/__pycache__" not in path and os.path.isfile(path.replace("$(S)", ROOT, 1))]


BOOT_SOURCES = tree("$(S)/boot/**/*", "$(S)/dev/*.py", "$(S)/lib/**/*", "$(S)/bin/**/*", "$(S)/tst/libc/make.py")
boot_sources = command(
    name="boot_sources",
    inputs=["$(S)/dev/tree.py", *BOOT_SOURCES],
    outputs=["$(B)/tst/boot/src.tar"],
    cmd=["python3", "$(S)/dev/tree.py", "$(B)/tst/boot/src.tar", "$(S)", *BOOT_SOURCES],
    descr="TR",
    color="cyan",
)

# The releases boot's scripts make of, as the build's ext has them, in one
# tar for test_boot to give the system on a disk: a system is given some
# thirty disks and no more.
BOOT_RELEASES = [ncurses_tarball, libedit_tarball, dash_tarball, zlib_tarball, bzip2_tarball, xz_tarball, zstd_tarball, sqlite_tarball,
                 python_tarball, llvm_tarball, make_tarball, ninja_tarball, cmake_tarball, gawk_tarball, doomgeneric_tarball, doom_wad,
                 busybox_tarball, bash_tarball, *bash_patches, pcre2_tarball, glib_tarball, slang_tarball, mc_tarball, e2fsprogs_tarball,
                 fstack_tarball, freebsd_slice, llvm_libc_slice, arm_tarball, str_tarball, mbedtls_tarball, picotls_tarball,
                 ngtcp2_tarball, nghttp2_tarball, nghttp3_tarball, curl_tarball, wget_tarball, cacert]
boot_releases = command(
    name="boot_releases",
    inputs=["$(S)/dev/tree.py"],
    outputs=["$(B)/tst/boot/ext.tar"],
    deps=BOOT_RELEASES,
    cmd=["python3", "$(S)/dev/tree.py", "$(B)/tst/boot/ext.tar", "$(B)", *(node.outputs[0] for node in BOOT_RELEASES)],
    descr="TR",
    color="cyan",
)

E2E_TESTED = {
    "aot": [aot, vm, chaos_check, rootfs],
    "asan": [vm, rootfs, tests_image],
    "asan_bounds": [vm, aot_native, wazero, rootfs],
    "bounded_copy_loops": [vm, aot_native, wazero, rootfs],
    "chaos": [vm, vm_chaos, aot_native, aot_native_chaos, chaos_check, rootfs, tests_image],
    "memory_pool": [vm, memory_pool, busybox_exe],
    "cli_errors": [vm, aot_native],
    "compiled_calls": [vm, rootfs, busybox],
    "compiler_modes": [vm, aot_native, rootfs],
    "compiler_rejections": [vm, aot_native, wazero, rootfs],
    "conditional_floats": [vm, aot_native, wazero, rootfs],
    "constant_arithmetic": [vm, aot_native, wazero, rootfs],
    "copy_loops": [vm, aot_native, rootfs],
    "cxx": [vm, rootfs, tests_image],
    "data_segments": [vm, aot_native, rootfs],
    "dead_instructions": [vm, aot_native, wazero, rootfs],
    "deep_control": [vm, aot_native, wazero, rootfs],
    "dispatch_loops": [vm, aot_native, wazero, rootfs],
    "fork_modes": [vm, aot_native, wazero],
    "float_boundaries": [vm, aot_native, wazero, rootfs],
    "float_integer_phis": [vm, aot_native, wazero, rootfs],
    "float_permutations": [vm, aot_native, wazero, rootfs],
    "debug_lines": [vm, aot_native, rootfs],
    "debug_names": [vm, aot_native, rootfs],
    "import_errors": [vm, aot_native, wazero],
    "initializers": [vm, aot_native, wazero, rootfs],
    "interleaved_float_selects": [vm, aot_native, wazero, rootfs],
    "integer_identities": [vm, aot_native, wazero, rootfs],
    "kernel_exhaustion": [vm, aot_native, wazero],
    "invariant_loops": [vm, aot_native, wazero, rootfs],
    "invariant_results": [vm, aot_native, wazero, rootfs],
    "host_io": [vm, aot_native, rootfs],
    "host_resources": [vm, aot_native],
    "host_syscalls": [vm, aot_native, host_syscalls_filter],
    "runtime_abi": [vm, aot_native, *runtime_abi_vms],
    "host_signals": [vm, aot_native, wazero],
    "libc": [vm, rootfs, tests_image],
    "libc_link": [vm, libc_link_check, aot_native, libc_wasm],
    "large_functions": [vm, aot_native, rootfs],
    "large_switches": [vm, aot_native, wazero, rootfs],
    "loop_limits": [vm, aot_native, wazero, rootfs],
    "profile_artifacts": [vm, aot_native],
    "runtime_errors": [vm, aot_native, rootfs],
    "runtime_safety": [vm, aot_native, wazero, rootfs],
    "spec_cli": [vm, aot_native],
    "sparse_values": [vm, aot_native, wazero, rootfs],
    "stand": [vm, aot_native, stand_fixture],
    "table_defaults": [vm, aot_native, wazero, rootfs],
    "tail_profile": [vm, aot_native],
    "unary_loops": [vm, aot_native, wazero, rootfs],
    "vfork_traps": [vm, aot_native, wazero, rootfs],
    "wide_results": [vm, aot_native, wazero, rootfs],
    "vm": [vm, aot_native, aot, chaos_check, rootfs],
}
APPLICATION_TESTED = {
    "rootfs": [vm, rootfs],
    "console": [vm, rootfs],
    "devices": [vm, rootfs, devices_service],
    "disks": [vm, rootfs],
    "mounts": [vm, rootfs, watch_dir],
    "net": [vm, net_probe, inet_exe, rootfs, inet_sockets],
    "quic": [vm, rootfs, quic_sockets, quic_certificates],
    "fetch": [vm, rootfs, fetch_certificates, h3_server, quic_certificates],
    "sk": [vm, vm_chaos, rootfs, sk_runtime, sk_gc, sk_gc_python, shiton, libc_kernel, libc_names, sk_names],
    "shiton": [shiton_python, shiton_seed, shiton, shiton_go, shiton_again, sk_gc_go, libc_kernel, libc_names, sk_names],
    "language": [vm, rootfs, language_hand, language_gc, shiton, libc_names],
    "watchdir": [vm, rootfs, watch_dir],
    "unix_sockets": [vm, rootfs, unix_sockets],
    "vfs": [vm, rootfs],
    "boot": [vm, rootfs, clang_image, boot_sources, boot_releases, rootfs_module, libc_wasm, REALMS["rootfs_image"]],
    "busybox_abi": [busybox],
    "busybox": [vm, rootfs, tests_image],
    "cc": [vm, rootfs, clang_image, dash_tarball],
    "clang": [vm, rootfs, clang_image],
    "cmake": [vm, rootfs, clang_image],
    "doom": [vm, rootfs, tests_image],
    "mc": [vm, rootfs, tests_image],
    "python": [vm, rootfs, tests_image],
    "spawn": [vm, rootfs, tests_image],
    "terminfo": [ncurses_tarball, terminfo],
}
TESTED = {**E2E_TESTED, **APPLICATION_TESTED}
# What a test reads beside what is made for it.
READ = {"language": [*SK_CORE, LANGUAGE, "$(S)/dev/page.py"],
        "sk": [*SK_CORE, "$(S)/tst/sk/c/names.json", *LIBC_HEADERS],
        "shiton": ["$(S)/tst/test_sk.py", "$(S)/bin/shiton/unions.py", *SHITON_EMBEDDED, SK_EMBEDDED, *build.glob("$(S)/bin/**/*.sk"), *build.glob("$(S)/lib/**/*.sk"), *build.glob("$(S)/tst/**/*.sk"),
                   *build.glob("$(S)/**/*.tu")]}
tests = []
e2e_tests = []
# Tests of groups of their own, run when asked, not of test's: test_boot's,
# the system built in the system, the bootstrap; and toolchain's, of the
# system's clang, LLVM's, which a change of lib/c's headers makes again.
GROUPED = {"boot": "bootstrap", "cc": "toolchain", "clang": "toolchain", "cmake": "toolchain"}
grouped_tests = {"bootstrap": [], "toolchain": []}

for name, source, prefix, built in unit_cases:
    unit_tests.append(command(
        name="unit_" + name.replace("/", "_"),
        inputs=[source, "$(S)/tst/unit/run.py"],
        outputs=[prefix + ".stamp"],
        deps=[vm, rootfs, tests_image, built],
        cmd=["python3", "$(S)/tst/unit/run.py", "run", source, prefix, name, json.dumps(SYSTEM_TOOLS, sort_keys=True)],
        env={"PYTHONDONTWRITEBYTECODE": "1"},
        descr="EE", color="green",
    ))
    coverage_tools = {**json.loads(UNIT_TOOLS), **SYSTEM_TOOLS}
    coverage_tools.update(vm="$VM", aot="$AOT")
    coverage_case("unit_" + name.replace("/", "_"),
                  ["python3", "$(S)/tst/unit/run.py", "all", source, "$OUT", name, json.dumps(coverage_tools)],
                  [source, *LIBC_HEADERS], [libc, libcxx, rootfs, tests_image])

for test in build.glob("$(S)/tst/test_*.py"):
    name = test.rsplit("/", 1)[-1][len("test_"):-len(".py")]
    stamp = f"$(B)/tst/{name}.stamp"

    if name not in TESTED:
        continue

    tested = TESTED[name]
    case_test = command(
        name=f"test_{name}",
        inputs=[test, "$(S)/dev/wasm_info.py", "$(S)/dev/exe.py", "$(S)/tst/system.py", "$(S)/tst/objects.py", *READ.get(name, [])],
        outputs=[stamp],
        deps=tested,
        cmd=[
            ["python3", test, *(output for node in tested for output in node.outputs)],
            touch(stamp),
        ],
        env={"PYTHONDONTWRITEBYTECODE": "1"},
        descr="TS",
        color="green",
    )
    (grouped_tests[GROUPED[name]] if name in GROUPED else tests).append(case_test)
    if name not in E2E_TESTED:
        continue
    e2e_tests.append(case_test)
    coverage_arguments = []
    for node in tested:
        if node is vm:
            coverage_arguments.append("$VM")
        elif node is aot_native:
            coverage_arguments.append("$AOT")
        elif node is vm_chaos:
            coverage_arguments.append("$VM_CHAOS")
        elif node is aot_native_chaos:
            coverage_arguments.append("$AOT_CHAOS")
        else:
            coverage_arguments.extend(node.outputs)
    coverage_case("test_" + name, ["python3", test, *coverage_arguments], [test],
                  [node for node in tested if node not in (vm, aot_native, vm_chaos, aot_native_chaos)])

# The constants the kernel shares with lib/c, the sizes of the structures
# lib/c hands it among them, against lib/c's headers as clang has them.
libc_consts_test = command(
    name="test_libc_consts",
    inputs=["$(S)/tst/test_libc_consts.py", "$(S)/bin/vm/libc_consts.go", "$(S)/bin/vm/kernel.go", "$(S)/lib/c/src/kernel.c",
            *LIBC_HEADERS],
    outputs=["$(B)/tst/libc_consts.stamp"],
    deps=[],
    cmd=[["python3", "$(S)/tst/test_libc_consts.py", CLANG, "$(S)"], touch("$(B)/tst/libc_consts.stamp")],
    env={"PYTHONDONTWRITEBYTECODE": "1"},
    descr="TS", color="green",
)
tests.append(libc_consts_test)
e2e_tests.append(libc_consts_test)

# How the kernel writes the arguments of a traced call, against lib/c's
# declarations of the kernel's functions.
call_formats_test = command(
    name="test_call_formats",
    inputs=["$(S)/tst/test_call_formats.py", "$(S)/bin/vm/traced_imports.go", "$(S)/bin/vm/kernel.go", "$(S)/lib/c/src/kernel.c",
            "$(S)/lib/libc/symbols.py", *LIBC_HEADERS],
    outputs=["$(B)/tst/call_formats.stamp"],
    deps=[libc_wasm],
    cmd=[["python3", "$(S)/tst/test_call_formats.py", CLANG, "$(S)", libc_wasm.outputs[0]], touch("$(B)/tst/call_formats.stamp")],
    env={"PYTHONDONTWRITEBYTECODE": "1"},
    descr="TS", color="green",
)
tests.append(call_formats_test)
e2e_tests.append(call_formats_test)

for name, runner, fixture in (("wat_updates", "run_updates.py", "update_branches.wat"),
                              ("wat_float_selects", "run_float_selects.py", "float_selects.wat"),
                              ("wat_memory_arithmetic", "run_memory_arithmetic.py", "memory_arithmetic.wat"),
                              ("wat_copy_addresses", "run_copy_addresses.py", "copy_addresses.wat"),
                              ("wat_dispatch_values", "run_dispatch_values.py", "dispatch_values.wat"),
                              ("wat_go_float_results", "run_go_float_results.py", "go_float_results.wat"),
                              ("wat_deep_addresses", "run_deep_addresses.py", "deep_addresses.wat"),
                              ("wat_result_masks", "run_result_masks.py", "result_masks.wat"),
                              ("wat_exit_values", "run_exit_values.py", "exit_values.wat"),
                              ("wat_branch_threads", "run_branch_threads.py", "branch_threads.wat"),
                              ("wat_branch_pairs", "run_branch_pairs.py", "branch_pairs.wat"),
                              ("wat_branch_pair_addresses", "run_branch_pair_addresses.py", "branch_pair_addresses.wat"),
                              ("wat_branch_pair_constants", "run_branch_pair_constants.py", "branch_pair_constants.wat"),
                              ("wat_branch_pair_reloads", "run_branch_pair_reloads.py", "branch_pair_reloads.wat"),
                              ("wat_flag_reuse", "run_flag_reuse.py", "flag_reuse.wat"),
                              ("wat_narrow_compares", "run_narrow_compares.py", "narrow_compares.wat"),
                              ("wat_diamond_lifetimes", "run_diamond_lifetimes.py", "diamond_lifetimes.wat"),
                              ("wat_conversion_diamonds", "run_conversion_diamonds.py", "conversion_diamonds.wat"),
                              ("wat_threaded_parameters", "run_threaded_parameters.py", "threaded_parameters.wat"),
                              ("wat_single_target_dispatch", "run_single_target_dispatch.py", "single_target_dispatch.wat"),
                              ("wat_unrolled_results", "run_unrolled_results.py", "unrolled_results.wat"),
                              ("wat_late_constants", "run_late_constants.py", "late_constants.wat"),
                              ("wat_shared_addresses", "run_shared_addresses.py", "shared_addresses.wat"),
                              ("wat_address_rotation", "run_address_rotation.py", "address_rotation.wat"),
                              ("wat_adjacent_loops", "run_adjacent_loops.py", "adjacent_loops.wat"),
                              ("wat_wide_allocation_limit", "run_wide_allocation_limit.py", "wide_allocation_limit.wat"),
                              ("wat_loop_escapes", "run_loop_escapes.py", "loop_escapes.wat"),
                              ("wat_slow_ways", "run_slow_ways.py", "slow_ways.wat"),
                              ("wat_caught_ways", "run_caught_ways.py", "caught_ways.wat"),
                              ("wat_likely_ways", "run_likely_ways.py", "likely_ways.wat"),
                              ("wat_rare_ways", "run_rare_ways.py", "rare_ways.wat"),
                              ("wat_return_copies", "run_return_copies.py", "return_copies.wat")):
    runner, fixture = "$(S)/tst/wat/" + runner, "$(S)/tst/wat/" + fixture
    stamp = f"$(B)/tst/{name}.stamp"
    case_test = command(
        name="test_" + name,
        inputs=[runner, fixture, "$(S)/dev/exe.py", "$(S)/tst/system.py", "$(S)/tst/objects.py"],
        outputs=[stamp],
        deps=[vm, aot_native, wazero, rootfs],
        cmd=[["python3", runner, vm.outputs[0], aot_native.outputs[0], wazero.outputs[0], WAT2WASM, fixture, rootfs.outputs[0]], touch(stamp)],
        descr="EE", color="green",
    )
    tests.append(case_test)
    e2e_tests.append(case_test)
    coverage_case("test_" + name, ["python3", runner, "$VM", "$AOT", wazero.outputs[0], WAT2WASM, fixture, rootfs.outputs[0]],
                  [runner, fixture], [wazero, rootfs])

coverage_case("test_vm_spec",
              ["python3", "$(S)/tst/vm_spec.py", "$VM", WAST2JSON, testsuite_tarball.outputs[0], "$OUT.stamp", "$AOT"],
              ["$(S)/tst/vm_spec.py"], [testsuite_tarball])
coverage_case("test_exceptions",
              ["python3", "$(S)/tst/test_exceptions.py", "$VM", WAST2JSON, "$(S)/tst/wat/exceptions.wast", "$AOT"],
              ["$(S)/tst/test_exceptions.py", "$(S)/tst/vm_spec.py", "$(S)/tst/wat/exceptions.wast"], [])

coverage = command(
    name="coverage",
    inputs=[*dict.fromkeys(coverage_inputs), *WASM2O_SOURCES, "$(S)/bin/aot/aot.cpp"],
    outputs=["$(B)/coverage/" + name for name in ("summary.json", "summary.txt", "uncovered.txt", "aot.json", "aot-chaos.json", "vm.out", "vm-codecov.out", "aot-native.info", "aot-wasm.info")]
            + ["$(B)/coverage/" + stem + suffix for stem in ("aot-native", "aot-native-chaos") for suffix in (".profdata", ".lcov")]
            + ["$(B)/coverage/" + stem + suffix for stem in ("aot-wasm", "aot-wasm-chaos") for suffix in (".proftext", ".profdata", ".lcov")]
            + ["$(B)/coverage/" + case["name"] + ".log" for case in coverage_cases],
    deps=[aot_coverage, vm_coverage, aot_chaos_coverage, vm_chaos_coverage,
          *[compiler for compiler, embedded in wasm_coverage], *dict.fromkeys(coverage_dependencies)],
    cmd=["python3", "$(S)/dev/coverage.py", "$(B)/coverage", json.dumps({
        "jobs": int(os.environ.get("COVERAGE_JOBS") or os.environ.get("BUILD_JOBS") or "4"),
        "wrapper_tools": {"cc": CLANG, "cppflags": build.cppflags, "ldflags": build.ldflags},
        "source_root": "$(S)", "aot": aot_coverage.outputs[0], "vm": vm_coverage.outputs[0],
        "aot_chaos": aot_chaos_coverage.outputs[0], "vm_chaos": vm_chaos_coverage.outputs[0],
        "go": GO,
        "aot_wasm": wasm_coverage[0][0].outputs[0], "aot_wasm_chaos": wasm_coverage[1][0].outputs[0],
        "llvm_cov": os.environ.get("LLVM_COV") or shutil.which("llvm-cov") or "llvm-cov",
        "llvm_profdata": os.environ.get("LLVM_PROFDATA") or shutil.which("llvm-profdata") or "llvm-profdata",
        "cases": coverage_cases,
    })],
    descr="CV", color="cyan",
)

coverage_check = command(
    name="coverage_check",
    inputs=["$(S)/dev/coverage.py"],
    outputs=["$(B)/coverage/check.stamp"],
    deps=[coverage],
    cmd=[["python3", "$(S)/dev/coverage.py", "--check", coverage.outputs[0], "100"], touch("$(B)/coverage/check.stamp")],
    descr="CV", color="cyan",
)

group("install", libcxx, libc_headers, clang, llvm_exe, busybox, busybox_exe, busybox_abi, doom, python, pzd,
      vm, aot_native, aot, aot_aot, wazero, rootfs)
group("names", *LIBRARY_NAMES)
group("unit", *unit_tests)
group("e2e", *e2e_tests, *unit_tests, vm_spec_test, exceptions_test)
group("test", *tests, *unit_tests, vm_spec_test, exceptions_test)
for grouped, members in grouped_tests.items():
    group(grouped, *members)
group("stand", vm, aot_native, aot, aot_aot, busybox, stand_corpus, *decode_stand, python, rootfs, stand_python_native)
