#!/bin/sh
# bin/clang: LLVM's multicall program, llvm.wasm, the headers clang keeps
# beside it, the two table generators, their executables and the package
# of all, as build.py's clang, llvm_exe and clang_pkg: by the system's
# own cmake, ninja, llvm-tblgen and clang-tblgen, where the host's are
# outside. The work is more than /run holds: B is to be a directory of a
# disk's file system (env.sh). After lib/c.sh and lib/cxx.sh.
. "$(dirname "$0")/../env.sh"

python3 "$S/bin/clang/make.py" $CC clang++ $AR ranlib cmake ninja "$(ext llvm-project .src.tar.xz)" \
    "$(command -v llvm-tblgen)" "$(command -v clang-tblgen)" "$S/lib/c/include" "$B/lib/c/libc.a" \
    "$B/lib/cxx/include.tar" "$B/lib/cxx/libc++.a" "$B/bin/clang/llvm.wasm" "$B/bin/clang/resource.tar" \
    "$B/bin/clang/llvm-tblgen.wasm" "$B/bin/clang/clang-tblgen.wasm"
python3 "$S/dev/exe.py" "$B/bin/clang/llvm.wasm" "$B/bin/clang/llvm" --level 3
python3 "$S/dev/exe.py" "$B/bin/clang/llvm-tblgen.wasm" "$B/bin/clang/llvm-tblgen"
python3 "$S/dev/exe.py" "$B/bin/clang/clang-tblgen.wasm" "$B/bin/clang/clang-tblgen"
python3 "$S/dev/pkg.py" pack "$B/pkg/bin-clang.tar.zst" "$(stored bin-clang)" --file bin/llvm "$B/bin/clang/llvm" \
    --link bin/clang llvm --link bin/clang++ llvm --link bin/wasm-ld llvm --tar lib/clang "$B/bin/clang/resource.tar" lib/clang \
    --file bin/llvm-tblgen "$B/bin/clang/llvm-tblgen" --file bin/clang-tblgen "$B/bin/clang/clang-tblgen"
