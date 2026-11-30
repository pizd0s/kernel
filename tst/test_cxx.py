#!/usr/bin/env python3
"""lib/cxx's C++ library in the system: tst/cxx/check.cpp, the image of
the tests' /tests/cxx/check, prints one line of results per area, between
its static and thread_local objects' lines, which must be these. It makes
its files in /run. tst/cxx/throws.cpp, /tests/cxx/throws, is a program
that throws, over the library of exceptions: its lines are one per case,
the last its terminate handler's, which aborts it; and with what nothing
catches the kernel ends it as abort would, its objects on the way
destroyed.

    test_cxx.py <vm> <rootfs> <tests.img>
"""
import subprocess
import sys

EXPECTED = """\
construct first
construct second
construct thread_local
string world 7 1 -42 123 2.50 xxx 1
containers 1 9 1 b seven 4 0 1 3
streams ff ...42 3.142 true 12 3.5 word 6
files line one 18 3 1 .txt 4
algorithms 15 25 15 1 25
memory 5 1 2 1 2
utilities -1 3 variant 2.5 two 15
locks 1 1 1 2 1
time 1 2500 60
random 1791095845 2469588189546311528 48271
regex 1 2024 15 a#b#
locale C Q 1 0
conversions 0.1 1 255 42 ff   ab 0.33
rtti 1 4 1
destroy thread_local
destroy second
destroy first
"""

THROWS = """\
int 3 alive 0 destroyed 7
none 24 alive 0
class error 4 alive 0 destroyed 16
own 7 error 7
again inner 6
again outer 6 alive 0
any replaced alive 0
kept 10 error 10
nested inner in outer
library out_of_range
library invalid_argument
library bad_alloc
constructor half destroyed 1 alive 0
function 9 alive 0
loop 1203051 alive 0 uncaught 0
jump 6 14 4 alive 0
qsort compared 5 alive 0
bsearch 13 alive 0
sorted 1 2 3 found 8
terminate alive 0
Aborted
status 134
uncaught
Aborted
status 134
"""

SCRIPT = """
cd /run && /tests/cxx/check || exit
/tests/cxx/throws
echo "status $?"
/tests/cxx/throws uncaught
echo "status $?"
"""


def main():
    vm, rootfs, image = sys.argv[1:4]
    r = subprocess.run([vm, "run", "--disk", f"image={image}", "--", rootfs, "-c", SCRIPT], capture_output=True, text=True, timeout=120)

    if r.returncode != 0 or r.stdout != EXPECTED + THROWS:
        got, want = r.stdout.splitlines(), (EXPECTED + THROWS).splitlines()

        for i, (g, w) in enumerate(zip(got, want)):
            if g != w:
                print(f"line {i + 1}:\n  got  {g}\n  want {w}")

        print(f"FAIL check: exit {r.returncode}, {len(got)} lines of {len(want)}\n{r.stderr[-2000:]}")
        sys.exit(1)

    print(f"cxx: {len((EXPECTED + THROWS).splitlines())} lines of results as expected")


if __name__ == "__main__":
    main()
