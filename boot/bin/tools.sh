#!/bin/sh
# bin/tools: the system's tools, tools.wasm, its executable and its
# package, each tool a link to it, as build.py's SK_TOOLS, tools_module,
# tools and tools_pkg. After lib/c.sh.
. "$(dirname "$0")/../env.sh"

mkdir -p "$B/bin/tools"
python3 "$S/bin/sk/sk.py" --name tmpfs --include bin/tools/sk.h -o "$B/bin/tools/tmpfs.cpp" "$S/bin/tools/lib.sk" "$S/bin/tools/tmpfs.sk"
python3 "$S/bin/tools/make.py" $CC $LD "$S/lib/c/include" "$B/lib/c/libc.a" "$B/bin/tools/tools.wasm" \
    "$S"/bin/tools/*.cpp "$S"/lib/protocol/*.cpp "$B/bin/tools/tmpfs.cpp"
python3 "$S/dev/exe.py" "$B/bin/tools/tools.wasm" "$B/bin/tools/tools"
links=

# build.py's TOOLS
for tool in blk console devfs devices dns erofs gencat mount mqueue pty sockmgr spawn tmpfs umount xsi; do
    links="$links --link bin/$tool tools"
done

python3 "$S/dev/pkg.py" pack "$B/pkg/bin-tools.tar.zst" "$(stored bin-tools)" --file bin/tools "$B/bin/tools/tools" $links
