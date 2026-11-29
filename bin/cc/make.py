#!/usr/bin/env python3
"""What cc and c++ of the system (bin/cc) compile and link a program with,
as clang's configuration files, and the libraries a program names besides
libc.

    make.py <cc.cfg> <c++.cfg> <empty.a>

cc.cfg is dev/wasm.py's flags, the ones every program of the system is
compiled with, lib/c's headers and its library, in the realm's include and
lib, and ld (bin/cc/ld) for the linker, which makes what it links an
executable of the kernel. c++.cfg is that after lib/cxx's headers, with its
library before libc, and no exceptions, which lib/cxx has none of. An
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
# (bin/cc/make.py): lib/cxx's headers before lib/c's, its library before libc.
-nostdinc++
-fno-exceptions
-isystem {REALM}/include/c++/v1
$-lc++
@cc.cfg
"""


def main():
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)

    cc, cxx, empty = map(Path, sys.argv[1:])

    for path, content in ((cc, CC.encode()), (cxx, CXX.encode()), (empty, b"!<arch>\n")):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)


if __name__ == "__main__":
    main()
