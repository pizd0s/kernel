#!/bin/sh
# bin/mc: mc.wasm, what mc reads as it runs, which it looks for in its
# package of the store, its executable and that package, mcedit, mcview
# and mcdiff links to mc, as build.py's mc. After lib/c.sh, lib/glib.sh
# and lib/slang.sh.
. "$(dirname "$0")/../env.sh"

python3 "$S/bin/mc/make.py" $CC $LD "$S/lib/c/include" "$B/lib/c/libc.a" "$(ext mc)" "$B/lib/glib/include.tar" "$B/lib/glib/libglib.a" \
    "$B/lib/pcre2/libpcre2.a" "$B/lib/slang/include.tar" "$B/lib/slang/libslang.a" "$B/bin/mc/mc.wasm" "$B/bin/mc/mc.tar" \
    "$(stored bin-mc)"
python3 "$S/dev/exe.py" "$B/bin/mc/mc.wasm" "$B/bin/mc/mc"
python3 "$S/dev/pkg.py" pack "$B/pkg/bin-mc.tar.zst" "$(stored bin-mc)" --file bin/mc "$B/bin/mc/mc" \
    --link bin/mcedit mc --link bin/mcview mc --link bin/mcdiff mc \
    --tar etc/mc "$B/bin/mc/mc.tar" etc/mc --tar share/mc "$B/bin/mc/mc.tar" share/mc --tar libexec/mc "$B/bin/mc/mc.tar" libexec/mc
