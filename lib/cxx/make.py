#!/usr/bin/env python3
"""Build lib/cxx: libc++ and libc++abi of the LLVM release tarball, for lib/c.

    make.py <cc> <ar> <llvm-tarball> <libc-include> <libc++.a> <include.tar> <libc++.a of exceptions>

The flags and sources are those of LLVM's runtimes build configured for this
system (__config_site: lib/c's threads, locales and wide characters, and
the filesystem library), without its probes: new and delete from libc++abi,
thread_local destructors registered with lib/c.
libc++.a holds both libraries; include.tar is include/c++/v1, the headers a
C++ program includes before lib/c's.

The library is made twice. libc++.a is without exceptions, for a program
compiled with -fno-exceptions, as the system's own are: what would throw
aborts, and nothing of exceptions is in it. The other is the library of a
program that throws (dev/wasm.py's EXCEPTIONS): libc++abi's exceptions and
its personality, and of libunwind the file that raises one, by the
instruction, and tells the personality of a landing; who unwinds is the
kernel. A program without exceptions linked with it is half as large again.
Its terminate handler names the type of an exception as the compiler
mangled it: libc++abi's demangler, which that handler alone would bring
into every program, is nine tenths of what a small one has of exceptions.
"""
import os
import shutil
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent.parent / "dev"))

import wasm  # noqa: E402

PARTS = ["libcxx/include/", "libcxx/src/", "libcxx/vendor/", "libcxxabi/include/", "libcxxabi/src/", "libunwind/include/",
         "libunwind/src/", "libc/"]

CXX_SOURCES = """
algorithm.cpp any.cpp atomic.cpp barrier.cpp bind.cpp call_once.cpp charconv.cpp chrono.cpp
condition_variable.cpp condition_variable_destructor.cpp error_category.cpp exception.cpp expected.cpp
filesystem/directory_entry.cpp filesystem/directory_iterator.cpp filesystem/filesystem_clock.cpp
filesystem/filesystem_error.cpp filesystem/int128_builtins.cpp filesystem/operations.cpp filesystem/path.cpp fstream.cpp
functional.cpp future.cpp hash.cpp ios.cpp ios.instantiations.cpp iostream.cpp locale.cpp memory.cpp
memory_resource.cpp mutex.cpp mutex_destructor.cpp new_handler.cpp new_helpers.cpp optional.cpp ostream.cpp
print.cpp random.cpp random_shuffle.cpp regex.cpp ryu/d2fixed.cpp ryu/d2s.cpp ryu/f2s.cpp shared_mutex.cpp
stdexcept.cpp string.cpp strstream.cpp system_error.cpp text_encoding.cpp thread.cpp typeinfo.cpp valarray.cpp
variant.cpp vector.cpp verbose_abort.cpp
""".split()

# libc++abi's sources, with a place for those of its exceptions
CXXABI_SOURCES = """
abort_message.cpp cxa_aux_runtime.cpp cxa_default_handlers.cpp cxa_demangle.cpp cxa_exception_storage.cpp
cxa_guard.cpp cxa_handlers.cpp {} cxa_vector.cpp cxa_virtual.cpp
fallback_malloc.cpp private_typeinfo.cpp stdlib_exception.cpp stdlib_new_delete.cpp stdlib_stdexcept.cpp
stdlib_typeinfo.cpp
"""

# What differs between the two: how exceptions are compiled, and what of
# libc++abi and libunwind they are made of.
PLAIN = (["-fno-exceptions"], "cxa_noexception.cpp", [])
THROWING = ([*wasm.EXCEPTIONS, "-DLIBCXXABI_NON_DEMANGLING_TERMINATE"], "cxa_exception.cpp cxa_personality.cpp", ["Unwind-wasm.c"])

COMMON = ["-O2", "-nostdinc++", "-w", "-DLIBCXX_BUILDING_LIBCXXABI", "-D_FILE_OFFSET_BITS=64",
          "-D_LARGEFILE_SOURCE", "-D_LIBCPP_AVAILABILITY_MINIMUM_HEADER_VERSION=2", "-D_LIBCPP_BUILDING_LIBRARY",
          "-D_LIBCPP_HAS_NO_PRAGMA_SYSTEM_HEADER", "-D__STDC_CONSTANT_MACROS", "-D__STDC_FORMAT_MACROS",
          "-D__STDC_LIMIT_MACROS", "-fvisibility-inlines-hidden", "-fvisibility=hidden", "-fsized-deallocation"]
# libc++'s floating-point from_chars is LLVM libc's, in its own namespace
CXX_FLAGS = ["-std=c++26", "-D_LIBCPP_REMOVE_TRANSITIVE_INCLUDES", "-DLIBC_NAMESPACE=__llvm_libc_common_utils",
             "-faligned-allocation"]
CXXABI_FLAGS = ["-std=c++23", "-D_LIBCPP_HAS_THREAD_API_PTHREAD", "-D_LIBCXXABI_BUILDING_LIBRARY", "-D_DEBUG",
                "-fstrict-aliasing"]
# libunwind's file is C, with no symbol of its own to export and no log
UNWIND_FLAGS = ["-O2", "-w", "-D_LIBUNWIND_HIDE_SYMBOLS", "-DNDEBUG"]


def extract(tarball, work):
    with tarfile.open(tarball) as archive:
        top = None

        for member in archive:
            name = member.name.split("/", 1)

            if len(name) < 2:
                continue

            top = name[0]

            if any(name[1].startswith(part) for part in PARTS):
                archive.extract(member, work, filter="data")

    return work / top


def headers(tree, include):
    shutil.copytree(tree / "libcxx/include", include, ignore=shutil.ignore_patterns("CMakeLists.txt", "*.in"))
    shutil.copy(ROOT / "__config_site", include / "__config_site")
    # the unstable ABI but for the alternate string layout, as ix's libc++
    abi = include / "__configuration/abi.h"
    text = abi.read_text()
    layout = "#  define _LIBCPP_ABI_ALTERNATE_STRING_LAYOUT\n"

    if text.count(layout) != 1:
        raise SystemExit("abi.h does not define _LIBCPP_ABI_ALTERNATE_STRING_LAYOUT once")

    abi.write_text(text.replace(layout, ""))
    # the locale fallback's own strtod_l, strtof_l, strtold_l and vasprintf,
    # for a libc without them: lib/c has them, so C++ gets lib/c's
    ibm = include / "__locale_dir/locale_base_api/ibm.h"
    text = ibm.read_text()
    start = text.find("// The following are not POSIX routines.")
    end = text.find("#endif // _LIBCPP___LOCALE_DIR_LOCALE_BASE_API_IBM_H")

    if start < 0 or end < start:
        raise SystemExit("ibm.h's fallback functions are not where they were")

    ibm.write_text(text[:start] + text[end:])
    shutil.copy(tree / "libcxx/vendor/llvm/default_assertion_handler.in", include / "__assertion_handler")

    for name in ("cxxabi.h", "__cxxabi_config.h"):
        shutil.copy(tree / "libcxxabi/include" / name, include / name)


def units(tree, objects, paths, libc, kind):
    """The units of one of the two libraries, its objects under objects: paths
    are where C++ finds its headers, libc where C does."""
    exceptions, abi, unwind = kind
    out = []

    for source in CXX_SOURCES:
        obj = objects / ("cxx_" + source.replace("/", "_")).replace(".cpp", ".o")
        out.append((tree / "libcxx/src" / source, obj, COMMON + exceptions + CXX_FLAGS + paths))

    for source in CXXABI_SOURCES.format(abi).split():
        obj = objects / ("cxxabi_" + source).replace(".cpp", ".o")
        out.append((tree / "libcxxabi/src" / source, obj, COMMON + exceptions + CXXABI_FLAGS + paths))

    for source in unwind:
        obj = objects / ("unwind_" + source).replace(".c", ".o")
        out.append((tree / "libunwind/src" / source, obj, UNWIND_FLAGS + exceptions + libc))

    return out


def main():
    cc, ar, tarball, libc_include, library, include_tar, throwing = sys.argv[1:8]
    work = Path(os.environ.get("TMPDIR") or "/tmp") / "cxx"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    tree = extract(tarball, work)
    include = work / "out" / "include" / "c++" / "v1"
    headers(tree, include)
    paths = ["-I", str(tree / "libcxx/src"), "-I", str(include), "-I", str(tree / "libcxxabi/include"),
             "-isystem", str(tree / "libc"), "-isystem", str(Path(libc_include).resolve()),
             "-isystem", str(tree / "libunwind/include")]
    libc = ["-isystem", str(Path(libc_include).resolve()), "-isystem", str(tree / "libunwind/include")]
    plain = units(tree, work / "obj", paths, libc, PLAIN)
    thrown = units(tree, work / "obj-exceptions", paths, libc, THROWING)

    wasm.compile_all(cc, plain + thrown)
    wasm.archive(ar, library, [obj for source, obj, flags in plain])
    wasm.archive(ar, throwing, [obj for source, obj, flags in thrown])
    wasm.write_tar(include_tar, work / "out", include)


if __name__ == "__main__":
    main()
