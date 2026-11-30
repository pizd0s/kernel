#!/bin/sh
# bin/python: the interpreter's library and the freezer, python.wasm with
# the modules the freezer freezes here, a program of the system like
# another, and python3, the executable with the standard library after
# it, and its package, as build.py's python_core and python. After lib/c.sh and the
# libraries' scripts: lib/z.sh, lib/bz2.sh, lib/lzma.sh, lib/zstd.sh and
# lib/sqlite3.sh.
. "$(dirname "$0")/../env.sh"

libraries=
archives=

for name in z bz2 lzma zstd sqlite3; do
    libraries="$libraries $B/lib/$name/lib$name.a $B/lib/$name/include.tar"
    archives="$archives $B/lib/$name/lib$name.a"
done

python3 "$S/bin/python/make.py" core $CC $AR $LD "$(ext Python)" "$S/bin/python/pyconfig.h" "$S/lib/c/include" "$B/lib/c/libc.a" \
    "$B/bin/python/libpython.a" "$B/bin/python/freeze.wasm" $libraries
python3 "$S/bin/python/make.py" python $CC $LD "" "" "$(ext Python)" "$S/bin/python/pyconfig.h" "$S/lib/c/include" "$B/lib/c/libc.a" \
    "$B/bin/python/libpython.a" "$B/bin/python/freeze.wasm" "$B/bin/python/python.wasm" "$B/bin/python/stdlib.zip" \
    "$(stored bin-python)" $archives
python3 "$S/dev/exe.py" "$B/bin/python/python.wasm" "$B/bin/python/python3" --tail "$B/bin/python/stdlib.zip"
python3 "$S/dev/pkg.py" pack "$B/pkg/bin-python.tar.zst" "$(stored bin-python)" --file bin/python3 "$B/bin/python/python3" \
    --link bin/python python3
