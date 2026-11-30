#!/usr/bin/env python3
"""Build CMake for the system, cmake and ctest, from its release, by the
host's CMake and ninja, against lib/c and lib/cxx's library of exceptions:
CMake throws.

    make.py <cc> <c++> <ar> <ranlib> <cmake> <ninja> <cmake.tar.gz> <libc-include> <libc.a> <cxx-include.tar> <libc++.a>
            <cmake.wasm> <ctest.wasm> <share.tar>

The host's CMake sees pizdos, the name the system gives itself (uname), by
pizdos.cmake, a Unix whose programs are wasm32 modules and which has no
shared libraries: dev/wasm.py's flags, the libraries, and those a program
names besides libc empty. CMake's own libuv, which runs its processes, has
nothing for the system: it takes the loop of poll and POSIX's clock, as on
QNX, and nothing of the events of files or of a process's title (patch).
No dialog of curses or of Qt, no OpenSSL, and no debugger, whose server
is a thread.

share.tar is share/cmake-<version>, the modules and the templates cmake
finds beside its program, with pizdos.cmake among the platforms: a build
in the system finds there what the system is. It asks the system for its
processor as it asks Linux, by uname -m: -p, which it asks a system it
does not know, is no more than "unknown" here, as there.
"""
import os
import re
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent.parent / "dev"))

import cross  # noqa: E402
import wasm  # noqa: E402

LINK = ["-nostdlib", "-Wl,--stack-first", "-Wl,--max-memory=4294967296",
        "-Wl,--export=__heap_base", "-Wl,--export=__stack_pointer", "-Wl,--gc-sections"]

CONFIG = {
    "CMAKE_BUILD_TYPE": "Release",
    "CMAKE_USE_OPENSSL": "OFF",
    "BUILD_CursesDialog": "OFF",
    "BUILD_QtDialog": "OFF",
    "BUILD_TESTING": "OFF",
    "CMake_ENABLE_DEBUGGER": "OFF",
}

# libuv's sources of the system, and the fields of its loop: poll's.
SOURCES = """\
if(CMAKE_SYSTEM_NAME STREQUAL "pizdos")
  list(APPEND uv_headers
    include/uv/posix.h
    )
  list(APPEND uv_sources
    src/unix/posix-hrtime.c
    src/unix/posix-poll.c
    src/unix/no-fsevents.c
    src/unix/no-proctitle.c
    )
endif()

"""
FIELDS = '#elif defined(__wasm__)\n# include "posix.h"\n'


def patch(tree):
    """libuv's list of sources has a case for the system, before it makes its
    library of them, and its header for a Unix one, before the first of the
    others that take posix.h; the systems whose processor uname -m tells
    have this one among them."""
    path = tree / "Utilities/cmlibuv/CMakeLists.txt"
    anchor = "include_directories(\n  ${uv_includes}\n  ${KWSYS_HEADER_ROOT}\n  )\n"
    text = path.read_text()

    if text.count(anchor) != 1:
        raise SystemExit("cmlibuv's CMakeLists.txt does not include its directories where it did")

    path.write_text(text.replace(anchor, SOURCES + anchor))
    path = tree / "Utilities/cmlibuv/include/uv/unix.h"
    anchor = "#elif defined(__PASE__)"
    text = path.read_text()

    if text.count(anchor) != 1:
        raise SystemExit("uv/unix.h has no case of IBM i")

    path.write_text(text.replace(anchor, FIELDS + anchor))
    path = tree / "Modules/CMakeDetermineSystem.cmake"
    anchor = 'if(CMAKE_HOST_SYSTEM_NAME MATCHES "Linux|CYGWIN.*|MSYS.*|^GNU$|Android")'
    text = path.read_text()

    if text.count(anchor) != 1:
        raise SystemExit("CMakeDetermineSystem.cmake does not ask Linux for its processor as it did")

    path.write_text(text.replace(anchor, anchor.replace("|Android", "|Android|^pizdos$")))


def quiet(command, env):
    """Run command with nothing to say unless it fails: then from the first
    failure on, ninja's, or the end of what it wrote."""
    r = subprocess.run(command, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")

    if r.returncode != 0:
        at = r.stdout.find("FAILED:")
        sys.stderr.write(r.stdout[at:at + 20000] if at >= 0 else r.stdout[-20000:])
        raise SystemExit(f"{Path(command[0]).name} exited {r.returncode}")


def main():
    (cc, cxx, ar, ranlib, cmake, ninja, tarball, libc_include, libc, cxx_include_tar, libcxx, output, ctest,
     share_tar) = sys.argv[1:15]
    work = Path(os.environ.get("TMPDIR") or "/tmp") / "cmake"
    shutil.rmtree(work, ignore_errors=True)
    (work / "lib").mkdir(parents=True)
    tree = wasm.unpack(tarball, work / "src")
    patch(tree)

    with tarfile.open(cxx_include_tar) as archive:
        archive.extractall(work / "cxx", filter="data")

    cross.empty(ar, work / "lib")
    libc_include, libc, libcxx = (str(Path(path).resolve()) for path in (libc_include, libc, libcxx))
    flags = [flag for flag in wasm.CFLAGS if not flag.startswith("--target=")] + wasm.placeless(work)
    cflags = " ".join(flags + ["-isystem", libc_include])
    cxxflags = " ".join(flags + wasm.EXCEPTIONS + ["-nostdinc++", "-isystem", str(work / "cxx/include/c++/v1"), "-isystem", libc_include])
    ldflags = " ".join(LINK + ["-L" + str(work / "lib")])
    platform = (ROOT / "pizdos.cmake").read_text()
    chain = cross.toolchain(work, "pizdos", platform, cc, cxx, ar, ranlib, cflags, cxxflags, ldflags, libc, f"{libcxx} {libc}")
    # the configuration is all here, none from the environment's flags
    env = {k: v for k, v in os.environ.items() if k not in ("CFLAGS", "CXXFLAGS", "CPPFLAGS", "LDFLAGS")}
    build = work / "build"
    quiet([cmake, "-G", "Ninja", "-S", str(tree), "-B", str(build), f"-DCMAKE_MAKE_PROGRAM={ninja}", f"-DCMAKE_TOOLCHAIN_FILE={chain}",
           *(f"-D{k}={v}" for k, v in CONFIG.items())], env)
    quiet([ninja, "-C", str(build), "--quiet", "-j", str(wasm.jobs()), "cmake", "ctest"], env)

    for program, path in (("cmake", output), ("ctest", ctest)):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(build / "bin" / program, path)

    version = (tree / "Source/CMakeVersion.cmake").read_text()
    major, minor = (re.search(rf"set\(CMake_VERSION_{part} (\d+)\)", version).group(1) for part in ("MAJOR", "MINOR"))
    share = work / "out" / "share" / f"cmake-{major}.{minor}"

    for name in ("Modules", "Templates"):
        shutil.copytree(tree / name, share / name)

    shutil.copy(ROOT / "pizdos.cmake", share / "Modules/Platform/pizdos.cmake")
    wasm.write_tar(share_tar, work / "out", work / "out" / "share")
    shutil.rmtree(work)


if __name__ == "__main__":
    main()
