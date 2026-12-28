#!/bin/sh
# bin/tools: the system's tools, tools.wasm, its executable and its
# package, each tool a link to it, as build.py's tools_module, tools and
# tools_pkg. After lib/c.sh and lib/libc.sh.
. "$(dirname "$0")/../env.sh"

# What makes wasm of a program of .sk is the compiler, as Python: the machine
# outside has it as Go. The upstream shiton tarball brings the seed and lib/sk.
mkdir -p "$B/bin/tools" "$B/bin/shiton" "$B/lib/c" "$B/lib/sk" "$B/lib/protocol"

SHITON_SRC="$B/ext/shiton-src"
if [ ! -d "$SHITON_SRC" ]; then
    mkdir -p "$TMPDIR/shiton"
    tar -xzf "$(ext shiton)" -C "$TMPDIR/shiton"
    mv "$TMPDIR/shiton"/shiton-* "$SHITON_SRC"
fi

python3 "$SHITON_SRC/bin/sk/shiton.py" cc --name ragel -o "$B/bin/shiton/ragel.py" "$SHITON_SRC"/lib/sk/*.sk "$SHITON_SRC"/bin/ragel/*.sk
python3 "$B/bin/shiton/ragel.py" -o "$B/lib/sk/json_scan.sk" "$SHITON_SRC/lib/sk/json.rl"
python3 "$B/bin/shiton/ragel.py" -o "$B/lib/sk/toml_scan.sk" "$SHITON_SRC/lib/sk/toml.rl"
python3 "$SHITON_SRC/bin/sk/shiton.py" cc --flag to_wasm --flag bind -o "$B/bin/shiton/shiton.py" "$SHITON_SRC"/lib/sk/*.sk "$SHITON_SRC"/bin/shiton/*.sk
python3 "$B/bin/shiton/shiton.py" ar -o "$B/lib/sk/libsk.a" "$SHITON_SRC"/lib/sk/*.sk "$B/lib/sk/json_scan.sk" "$B/lib/sk/toml_scan.sk"
python3 "$B/bin/shiton/shiton.py" ar -o "$B/lib/protocol/libprotocol.a" "$S"/lib/protocol/sk/*.sk
python3 "$B/bin/shiton/shiton.py" bind $CC "$B/lib/c/names.json" "$S/lib/c/include" $(cd "$S/lib/c/include" && find . -name '*.h' | sed 's|^\./||' | sort)
python3 "$S/lib/c/kernel.py" "$B/lib/c/kernel.json" "$B/lib/c/names.json" "$S/bin/vm/kernel.go" "$S/lib/c/src/kernel.c" "$B/lib/libc/libc.wasm"
python3 "$B/bin/shiton/shiton.py" ar -o "$B/lib/c/libkernel.a" --c "$B/lib/c/kernel.json" "$S"/lib/sk_kernel/*.sk

links=
# build.py's TOOLS
for tool in blk console devfs devices dns erofs gencat mount mqueue pty sockmgr spawn tmpfs umount xsi; do
    links="$links --link bin/$tool tools"
done

python3 "$B/bin/shiton/shiton.py" cc -o "$B/bin/tools/tools.wasm" "$B/lib/c/libkernel.a" "$B/lib/sk/libsk.a" "$B/lib/protocol/libprotocol.a" "$S"/bin/tools/*.sk
python3 "$S/dev/exe.py" "$B/bin/tools/tools.wasm" "$B/bin/tools/tools"

python3 "$S/dev/pkg.py" pack "$B/pkg/bin-tools.tar.zst" "$(stored bin-tools)" --file bin/tools "$B/bin/tools/tools" $links
