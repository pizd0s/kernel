#!/bin/sh
# bin/cc: what cc and c++ compile and link a program of the system with,
# clang's configuration files, the library of no members a program names
# besides libc, and the package of them with cc's scripts and the links
# to LLVM's tools, as build.py's cc_pkg.
. "$(dirname "$0")/../env.sh"

python3 "$S/bin/cc/make.py" "$B/bin/cc/cc.cfg" "$B/bin/cc/c++.cfg" "$B/bin/cc/c++-noexcept.cfg" "$B/bin/cc/empty.a"
contents=

# build.py's CC_SCRIPTS, CC_TOOLS and CC_LIBRARIES
for name in cc c++ cpp ld strip; do
    contents="$contents --file bin/$name $S/bin/cc/$name"
done

contents="$contents --link bin/gcc cc --link bin/g++ c++"

for name in ar ranlib nm objcopy objdump readelf size; do
    contents="$contents --link bin/$name /bin/llvm"
done

for name in cc.cfg c++.cfg c++-noexcept.cfg; do
    contents="$contents --file etc/cc/$name $B/bin/cc/$name"
done

for name in m pthread rt dl crypt util resolv xnet; do
    contents="$contents --file lib/lib$name.a $B/bin/cc/empty.a"
done

python3 "$S/dev/pkg.py" pack "$B/pkg/bin-cc.tar.zst" "$(stored bin-cc)" $contents
