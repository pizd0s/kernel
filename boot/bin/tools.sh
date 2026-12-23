#!/bin/sh
# bin/tools: the system's tools, tools.wasm, its executable and its
# package, each tool a link to it, as build.py's SK_TOOLS, tools_module,
# tools and tools_pkg. After lib/c.sh.
. "$(dirname "$0")/../env.sh"

# What makes C++ of a program of .sk is the compiler, as Python: the machine
# outside has it as Go. The one in bin/sk makes no C++, but makes the one that
# does, as build.py's shiton_by.
sk() {
    name=$1
    shift
    python3 "$B/bin/shiton/shiton.py" --name "$name" --c "$B/lib/c/names.json" -o "$B/bin/tools/$name.cpp" "$@"
}

mkdir -p "$B/bin/tools" "$B/bin/shiton"

for of in tree typed; do
    python3 "$S/bin/shiton/unions.py" "$S/bin/shiton/$of.tu" "$B/bin/shiton/$of.sk"
done

python3 "$S/bin/sk/shiton.py" --name shiton --gc --flag to_cpp -o "$B/bin/shiton/shiton.py" "$S/lib/sk/core.sk" "$S"/lib/sk/gc/*.sk "$S/lib/sk/text.sk" "$S"/bin/shiton/*.sk "$B"/bin/shiton/*.sk
python3 "$S/bin/shiton/c.py" $CC "$B/lib/c/names.json" "$S/lib/c/include" $(cd "$S/lib/c/include" && find . -name '*.h' | sed 's|^\./||' | sort)
links=
names=

# build.py's TOOLS
for tool in blk console devfs devices dns erofs gencat mount mqueue pty sockmgr spawn tmpfs umount xsi; do
    sk $tool --exports "$B/bin/tools/$tool.json" "$S"/lib/sk/*.sk "$S"/lib/protocol/sk/*.sk "$S/bin/tools/$tool.sk"
    names="$names --c $B/bin/tools/$tool.json"
    links="$links --link bin/$tool tools"
done

sk tools $names "$S/lib/sk/core.sk" "$S/lib/sk/memory.sk" "$S/lib/sk/text.sk" "$S/bin/tools/tools.sk"
python3 "$S/bin/tools/make.py" $CC $LD "$S/lib/c/include" "$B/lib/c/libc.a" "$B/bin/tools/tools.wasm" "$B"/bin/tools/*.cpp
python3 "$S/dev/exe.py" "$B/bin/tools/tools.wasm" "$B/bin/tools/tools"

python3 "$S/dev/pkg.py" pack "$B/pkg/bin-tools.tar.zst" "$(stored bin-tools)" --file bin/tools "$B/bin/tools/tools" $links
