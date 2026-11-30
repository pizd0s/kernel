"""The host's CMake told of the system, for what it builds for it (bin/clang,
bin/cmake): a toolchain file, and the libraries a program names besides
libc.

    toolchain(work, system, platform, cc, cxx, ar, ranlib, cflags, cxxflags, ldflags, libraries, cxx_libraries)

writes work/toolchain.cmake and gives its path: CMake cross-compiles for
system, whose description platform is, Platform/<system>.cmake of a
directory of modules beside the file; the compilers and their flags, for
wasm32; and the libraries every C and every C++ program is linked with.
What CMake finds is the system's, a program it runs the host's.

    empty(ar, directory)

makes libm.a, libpthread.a, librt.a and libdl.a in directory, archives of
no members, as musl's are: libc has their functions.
"""
import subprocess

EMPTY = ["libm.a", "libpthread.a", "librt.a", "libdl.a"]


def empty(ar, directory):
    for name in EMPTY:
        subprocess.run([ar, "rcs", str(directory / name)], check=True)


def toolchain(work, system, platform, cc, cxx, ar, ranlib, cflags, cxxflags, ldflags, libraries, cxx_libraries):
    (work / "cmake/Platform").mkdir(parents=True)
    (work / f"cmake/Platform/{system}.cmake").write_text(platform)
    path = work / "toolchain.cmake"
    path.write_text(f"""\
list(APPEND CMAKE_MODULE_PATH "{work / "cmake"}")
set(CMAKE_SYSTEM_NAME {system})
set(CMAKE_SYSTEM_PROCESSOR wasm32)
set(CMAKE_C_COMPILER "{cc}")
set(CMAKE_CXX_COMPILER "{cxx}")
set(CMAKE_AR "{ar}")
set(CMAKE_RANLIB "{ranlib}")
set(CMAKE_C_COMPILER_TARGET wasm32-unknown-unknown)
set(CMAKE_CXX_COMPILER_TARGET wasm32-unknown-unknown)
set(CMAKE_C_FLAGS_INIT "{cflags}")
set(CMAKE_CXX_FLAGS_INIT "{cxxflags}")
set(CMAKE_EXE_LINKER_FLAGS_INIT "{ldflags}")
set(CMAKE_C_STANDARD_LIBRARIES "{libraries}")
set(CMAKE_CXX_STANDARD_LIBRARIES "{cxx_libraries}")
set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
set(CMAKE_FIND_ROOT_PATH_MODE_LIBRARY ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_INCLUDE ONLY)
""")

    return path
