#!/bin/sh
# bin/tools: the system's tools, tools.wasm, its executable and its
# package, each tool a link to it, as build.py's tools_module, tools and
# tools_pkg. After lib/c.sh and lib/libc.sh.
. "$(dirname "$0")/../env.sh"

# What makes wasm of a program of .sk is the compiler, as Python: the machine
# outside has it as Go. The one in bin/sk makes no wasm, but makes the one that
# does, as build.py's shiton_by.
mkdir -p "$B/bin/tools" "$B/bin/shiton" "$B/lib/c" "$B/lib/sk" "$B/lib/protocol"

python3 "$S/bin/sk/shiton.py" cc --flag to_wasm -o "$B/bin/shiton/shiton.py" "$S"/lib/sk/*.sk "$S"/bin/shiton/*.sk
python3 "$B/bin/shiton/shiton.py" ar -o "$B/lib/sk/libsk.a" "$S"/lib/sk/*.sk
python3 "$B/bin/shiton/shiton.py" ar -o "$B/lib/protocol/libprotocol.a" "$S"/lib/protocol/sk/*.sk
python3 "$S/bin/shiton/c.py" $CC "$B/lib/c/names.json" "$S/lib/c/include" $(cd "$S/lib/c/include" && find . -name '*.h' | sed 's|^\./||' | sort)
python3 "$S/lib/c/kernel.py" "$B/lib/c/kernel.json" "$B/lib/c/names.json" "$S/bin/vm/kernel.go" "$S/lib/c/src/kernel.c" "$B/lib/libc/libc.wasm"
python3 "$B/bin/shiton/shiton.py" ar -o "$B/lib/c/libkernel.a" --c "$B/lib/c/kernel.json"

links=
# build.py's TOOLS
for tool in blk console devfs devices dns erofs gencat mount mqueue pty sockmgr spawn tmpfs umount xsi; do
    links="$links --link bin/$tool tools"
done

python3 "$B/bin/shiton/shiton.py" cc -o "$B/bin/tools/tools.wasm" "$B/lib/c/libkernel.a" "$B/lib/sk/libsk.a" "$B/lib/protocol/libprotocol.a" "$S"/bin/tools/*.sk
python3 "$S/dev/exe.py" "$B/bin/tools/tools.wasm" "$B/bin/tools/tools"

python3 "$S/dev/pkg.py" pack "$B/pkg/bin-tools.tar.zst" "$(stored bin-tools)" --file bin/tools "$B/bin/tools/tools" $links
