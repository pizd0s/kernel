#!/usr/bin/env python3
"""CMake in the system: the image of the system and the toolchain has
cmake and ctest (bin/cmake), which know the system (Platform/pizdos.cmake
of their modules). A project of a library of C and a program of C++ that
throws and catches is configured, cmake finding cc and c++ and what the
realm has of headers and libraries, built and tested, by make and by
ninja; a library asked for as a shared one is an archive.

    test_cmake.py <vm> <rootfs> <clang.img>
"""
import subprocess
import sys

SCRIPT = r"""
set -e
mkdir /run/project && cd /run/project
cat > CMakeLists.txt <<'END'
cmake_minimum_required(VERSION 3.20)
project(hello C CXX)
find_path(STDIO stdio.h)
find_library(MATH m)
message(STATUS "found ${STDIO} ${MATH} on ${CMAKE_SYSTEM_NAME} ${CMAKE_SYSTEM_PROCESSOR}")
add_library(twice SHARED twice.c)
add_executable(hello main.cpp)
target_link_libraries(hello twice)
enable_testing()
add_test(NAME runs COMMAND hello)
END
cat > twice.c <<'END'
int twice(int n) {
    return 2 * n;
}
END
cat > main.cpp <<'END'
#include <iostream>
#include <stdexcept>

extern "C" int twice(int);

int main() {
    try {
        throw std::runtime_error("thrown");
    } catch (const std::exception& e) {
        std::cout << e.what() << " " << twice(21) << std::endl;
    }

    return 0;
}
END
cmake --version | head -n 1
echo "- make"
cmake -S . -B make > configured 2>&1 || { cat configured; exit 1; }
grep -- "-- found" configured
cmake --build make -j4 > built 2>&1 || { cat built; exit 1; }
ls make/libtwice.a
make/hello
ctest --test-dir make > tested 2>&1 || { cat tested; exit 1; }
grep "tests passed" tested
echo "- ninja"
cmake -S . -B ninja -G Ninja > configured 2>&1 || { cat configured; exit 1; }
cmake --build ninja > built 2>&1 || { cat built; exit 1; }
ninja/hello
"""

WANT = """cmake version 3.31.6
- make
-- found /pzd/realm/system/include /pzd/realm/system/lib/libm.a on pizdos wasm32
make/libtwice.a
thrown 42
100% tests passed, 0 tests failed out of 1
- ninja
thrown 42
"""


def main():
    vm, rootfs, image = sys.argv[1:4]
    r = subprocess.run([vm, "run", "--disk", f"image={image}", "--", rootfs, "-c", SCRIPT], capture_output=True, text=True, timeout=1800)

    if r.returncode != 0 or r.stdout != WANT:
        print(f"FAIL cmake: exit {r.returncode}, said {r.stdout!r}, want {WANT!r}\n{r.stderr[-3000:]}")
        sys.exit(1)

    print("cmake: cmake configured a project of C and C++, make and ninja built it, and ctest ran its test")


if __name__ == "__main__":
    main()
