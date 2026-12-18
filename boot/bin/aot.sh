#!/bin/sh
# bin/aot: aot.wasm, the kernel's compiler as a program of the system, and
# its executable and its package, as build.py's aot, aot_exe and aot_pkg:
# one unit that clang compiles and links, with build.py's AOT_WASM_FLAGS.
# After lib/c-lite.sh.
. "$(dirname "$0")/../env.sh"

mkdir -p "$B/bin/aot/exe"
$CC -x c++ -std=c++20 -O3 -fno-exceptions -fno-rtti -fno-builtin-strlen -fno-builtin-malloc -fno-builtin-free -fno-builtin-calloc \
    -fwrapv -ffp-contract=off -Wno-parentheses-equality -fno-unroll-loops \
    --target=wasm32-unknown-unknown -Xclang -mlong-double-64 -mbulk-memory -nostdinc -nostdinc++ -nostdlib \
    -isystem "$S/lib/c/include" -ffunction-sections -fdata-sections -Xclang -target-abi -Xclang experimental-mv \
    -Wl,--stack-first -Wl,--max-memory=4294967296 -Wl,--export=__heap_base -Wl,--export=__stack_pointer -Wl,--gc-sections \
    "$S/bin/aot/aot.cpp" -x none "$B/lib/c/lite/libc.a" -o "$B/bin/aot/aot.wasm"
python3 "$S/dev/exe.py" "$B/bin/aot/aot.wasm" "$B/bin/aot/exe/aot"
python3 "$S/dev/pkg.py" pack "$B/pkg/bin-aot.tar.zst" "$(stored bin-aot)" --file bin/aot "$B/bin/aot/exe/aot"
