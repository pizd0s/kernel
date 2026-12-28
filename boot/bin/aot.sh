#!/bin/sh
# bin/aot: aot.wasm, the kernel's compiler as a program of the system, and
# its executable and its package, as build.py's aot, aot_exe and aot_pkg.
# After bin/tools.sh.
. "$(dirname "$0")/../env.sh"

mkdir -p "$B/bin/aot/exe" "$B/bin/shiton" "$B/lib/c" "$B/lib/sk"
SHITON_SRC="$B/ext/shiton-src"
if [ ! -d "$SHITON_SRC" ]; then
    mkdir -p "$TMPDIR/shiton"
    tar -xzf "$(ext shiton)" -C "$TMPDIR/shiton"
    mv "$TMPDIR/shiton"/shiton-* "$SHITON_SRC"
fi
if [ ! -f "$B/bin/shiton/shiton.py" ]; then
    python3 "$SHITON_SRC/bin/sk/shiton.py" cc --flag to_wasm --flag bind -o "$B/bin/shiton/shiton.py" "$SHITON_SRC"/lib/sk/*.sk "$SHITON_SRC"/bin/shiton/*.sk
fi
if [ ! -f "$B/lib/sk/libsk.a" ]; then
    python3 "$SHITON_SRC/bin/sk/shiton.py" cc --name ragel -o "$B/bin/shiton/ragel.py" "$SHITON_SRC"/lib/sk/*.sk "$SHITON_SRC"/bin/ragel/*.sk
    python3 "$B/bin/shiton/ragel.py" -o "$B/lib/sk/json_scan.sk" "$SHITON_SRC/lib/sk/json.rl"
    python3 "$B/bin/shiton/ragel.py" -o "$B/lib/sk/toml_scan.sk" "$SHITON_SRC/lib/sk/toml.rl"
    python3 "$B/bin/shiton/shiton.py" ar -o "$B/lib/sk/libsk.a" "$SHITON_SRC"/lib/sk/*.sk "$B/lib/sk/json_scan.sk" "$B/lib/sk/toml_scan.sk"
fi
if [ ! -f "$B/lib/c/names.json" ]; then
    python3 "$B/bin/shiton/shiton.py" bind $CC "$B/lib/c/names.json" "$S/lib/c/include" $(cd "$S/lib/c/include" && find . -name '*.h' | sed 's|^\./||' | sort)
fi
if [ ! -f "$B/lib/c/kernel.json" ]; then
    python3 "$S/lib/c/kernel.py" "$B/lib/c/kernel.json" "$B/lib/c/names.json" "$S/bin/vm/kernel.go" "$S/lib/c/src/kernel.c" "$B/lib/libc/libc.wasm"
fi
if [ ! -f "$B/lib/c/libkernel.a" ]; then
    python3 "$B/bin/shiton/shiton.py" ar -o "$B/lib/c/libkernel.a" --c "$B/lib/c/kernel.json" "$S"/lib/sk_kernel/*.sk
fi
python3 "$B/bin/shiton/shiton.py" cc -o "$B/bin/aot/aot.wasm" "$B/lib/c/libkernel.a" "$B/lib/sk/libsk.a" "$S/bin/aot/aot.sk"
python3 "$S/dev/exe.py" "$B/bin/aot/aot.wasm" "$B/bin/aot/exe/aot"
python3 "$S/dev/pkg.py" pack "$B/pkg/bin-aot.tar.zst" "$(stored bin-aot)" --file bin/aot "$B/bin/aot/exe/aot"
