#!/bin/sh
# bin/cmake: cmake.wasm, ctest.wasm, their executables, the modules they
# find beside them and the package of all, as build.py's cmake: by the
# system's own cmake and ninja, where the host's are outside. After
# lib/c.sh and lib/cxx.sh.
. "$(dirname "$0")/../env.sh"

python3 "$S/bin/cmake/make.py" $CC clang++ $AR ranlib cmake ninja "$(ext cmake)" "$S/lib/c/include" "$B/lib/c/libc.a" \
    "$B/lib/cxx/include.tar" "$B/lib/cxx/exceptions/libc++.a" "$B/bin/cmake/cmake.wasm" "$B/bin/cmake/ctest.wasm" \
    "$B/bin/cmake/share.tar"
python3 "$S/dev/exe.py" "$B/bin/cmake/cmake.wasm" "$B/bin/cmake/cmake"
python3 "$S/dev/exe.py" "$B/bin/cmake/ctest.wasm" "$B/bin/cmake/ctest"
python3 "$S/dev/pkg.py" pack "$B/pkg/bin-cmake.tar.zst" "$(stored bin-cmake)" --file bin/cmake "$B/bin/cmake/cmake" \
    --file bin/ctest "$B/bin/cmake/ctest" --tar share "$B/bin/cmake/share.tar" share
