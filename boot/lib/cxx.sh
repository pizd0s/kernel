#!/bin/sh
# lib/cxx: libc++.a, the headers, the library of exceptions and the
# package of the three, as build.py's libcxx and libcxx_pkg. After
# lib/c.sh.
. "$(dirname "$0")/../env.sh"

python3 "$S/lib/cxx/make.py" $CC $AR "$(ext llvm-project .src.tar.xz)" "$S/lib/c/include" "$B/lib/cxx/libc++.a" "$B/lib/cxx/include.tar" \
    "$B/lib/cxx/exceptions/libc++.a"
python3 "$S/dev/pkg.py" pack "$B/pkg/lib-cxx.tar.zst" "$(stored lib-cxx)" --tar include/c++ "$B/lib/cxx/include.tar" include/c++ \
    --file lib/libc++.a "$B/lib/cxx/libc++.a" --file lib/exceptions/libc++.a "$B/lib/cxx/exceptions/libc++.a"
