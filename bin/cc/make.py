#!/usr/bin/env python3
"""What cc and c++ of the system (bin/cc) compile and link a program with,
as clang's configuration files, and the libraries a program names besides
libc.

    make.py <cc.cfg> <c++.cfg> <c++-noexcept.cfg> <empty.a>

cc.cfg is dev/wasm.py's flags, the ones every program of the system is
compiled with, lib/c's headers and its library, in the realm's include and
lib, and ld (bin/cc/ld) for the linker, which makes what it links an
executable of the kernel. c++.cfg is that after lib/cxx's headers, with
exceptions as the kernel has them (dev/wasm.py's EXCEPTIONS) and lib/cxx's
library of them, in lib/exceptions, before libc. c++-noexcept.cfg is c++
told -fno-exceptions (bin/cc/c++): no exceptions, and lib/cxx's library
without them, the realm's lib's, as the system's own programs are made. An
option of a configuration file is no argument clang warns of when it has
no use for it, and one after a "$" is the linker's, after the arguments,
when clang links.

empty.a is an archive of no members: libm.a, libpthread.a and the others
a program asks the linker for are it, as musl's are, since libc has their
functions.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "dev"))

import wasm  # noqa: E402

REALM = "/pzd/realm/system"

CC = f"""\
# What cc compiles and links a program of this system with (bin/cc/make.py).
{" ".join(wasm.CFLAGS)}
-isystem {REALM}/include
-nostdlib
-fuse-ld=/bin/ld
-L{REALM}/lib
$-lc
"""

CXX = f"""\
# What c++ compiles and links a C++ program of this system with
# (bin/cc/make.py): lib/cxx's headers before lib/c's, exceptions, and its
# library of them before libc.
-nostdinc++
{" ".join(wasm.EXCEPTIONS)}
-isystem {REALM}/include/c++/v1
-L{REALM}/lib/exceptions
$-lc++
@cc.cfg
"""

NOEXCEPT = f"""\
# What c++ -fno-exceptions compiles and links a C++ program of this system
# with (bin/cc/make.py): lib/cxx's headers before lib/c's, its library
# without exceptions before libc.
-nostdinc++
-fno-exceptions
-isystem {REALM}/include/c++/v1
$-lc++
@cc.cfg
"""


def main():
    if len(sys.argv) != 5:
        raise SystemExit(__doc__)

    cc, cxx, noexcept, empty = map(Path, sys.argv[1:])

    for path, content in ((cc, CC.encode()), (cxx, CXX.encode()), (noexcept, NOEXCEPT.encode()), (empty, b"!<arch>\n")):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)


if __name__ == "__main__":
    main()
