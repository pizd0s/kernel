#!/usr/bin/env python3
"""cc in the system: the image of the system and the toolchain has cc, c++,
cpp and ld (bin/cc), clang with what a program of the system is compiled
and linked with, whose linker packs what it links, so that cc of a source
and nothing else makes a program that runs; ar and the other names of
LLVM's tools; make and ninja (bin/make, bin/ninja); and GNU awk for awk
(bin/gawk), which prints by a width that is an argument, matches a brace
that begins no interval and runs a command both ways, as scripts a build
runs have it and busybox's awk does not. A C and a C++ program
are built by cc and c++ alone, with a library of ar's and -lm, one of
libc's other names; strip makes an executable smaller, and it still runs;
a C++ program throws and catches, what the library throws too, its objects
on the way destroyed, and one c++ is told -fno-exceptions of is smaller,
of the library without them; a relocatable link stays an object; make and
ninja
build a program of two sources, in parallel, and build nothing when
nothing changed; and dash is built as its release says, by its configure
and make, and runs.

    test_cc.py <vm> <rootfs> <clang.img> <dash.tar.gz>
"""
import subprocess
import sys

SCRIPT = r"""
set -e
mkdir /run/cc && cd /run/cc
cat > main.c <<'END'
#include <math.h>
#include <stdio.h>

int twice(int);

int main(int argc, char** argv) {
    printf("%s: %d %.3f\n", argv[0], twice(argc), sqrt(2.0));
    return 0;
}
END
cat > twice.c <<'END'
int twice(int n) {
    return 2 * n;
}
END
cat > words.cpp <<'END'
#include <algorithm>
#include <iostream>
#include <map>
#include <string>
#include <vector>

int main() {
    std::vector<std::string> words{"pear", "apple", "fig"};
    std::sort(words.begin(), words.end());
    std::map<std::string, size_t> lengths;
    for (const auto& w : words) {
        lengths[w] = w.size();
    }
    std::cout << words[0] << " " << lengths["pear"] << " " << words.size() << std::endl;
    return 0;
}
END
cat > throws.cpp <<'END'
#include <cstdio>
#include <stdexcept>
#include <string>

struct Guard {
    ~Guard() {
        std::puts("destroyed");
    }
};

static int parse(const std::string& text) {
    Guard guard;

    return std::stoi(text);
}

int main() {
    try {
        std::printf("%d\n", parse("42"));
        std::printf("%d\n", parse("no number"));
    } catch (const std::invalid_argument& e) {
        std::puts("caught");
    }

    return 0;
}
END
echo "- cc"
cc main.c twice.c
./a.out
cc -O2 -c main.c 2> said
cc -O2 -c twice.c 2>> said
wc -c < said
ar rcs libtwice.a twice.o
cc main.o -L. -ltwice -lm -o main
./main and more
head -c 4 main
echo
cc -g main.c twice.c -o whole
cp whole stripped
strip stripped
test $(wc -c < stripped) -lt $(wc -c < whole)
./stripped
echo "- c++"
c++ -O2 words.cpp -o words
./words
c++ -O2 throws.cpp -o throws
./throws
c++ -O2 -fno-exceptions words.cpp -o plain
./plain
test $(wc -c < plain) -lt $(wc -c < words)
echo "- ld"
ld -r -o both.o main.o twice.o
head -c 4 both.o | od -An -c
echo "#include <limits.h>
INT_MAX" | cpp -P - | tail -1
echo "- make"
mkdir /run/cc/make && cd /run/cc/make
cp ../main.c ../twice.c .
cat > Makefile <<'END'
main: main.o twice.o
	cc -o $@ main.o twice.o
%.o: %.c
	cc -O2 -c $< -o $@
END
make -j4 > made
sort made
./main
make
echo "- ninja"
mkdir /run/cc/ninja && cd /run/cc/ninja
cp ../main.c ../twice.c .
cat > build.ninja <<'END'
rule cc
  command = cc -O2 -MD -MF $out.d -c $in -o $out
  depfile = $out.d
  deps = gcc
rule link
  command = cc -o $out $in
build main.o: cc main.c
build twice.o: cc twice.c
build main: link main.o twice.o
END
ninja > built
tail -n 1 built
./main
ninja | cat
touch twice.c
ninja -j1 | cat
echo "- awk"
awk --version | head -n 1
echo "CODE {" | awk '/^CODE[ ]*{$/ { printf "%*s|%-*d|\n", 6, $1, 4, NF }'
awk 'BEGIN { command = "tr a-z A-Z"; print "both ways" |& command; close(command, "to"); command |& getline back; print back }'
echo "- configure"
mkdir /run/cc/dash && cd /run/cc/dash
tar xzf /dev/blk/dash/data
cd dash-*
./configure --build=wasm32-unknown-none > configured 2>&1
make -j4 > made 2>&1
src/dash -c 'echo "$0 $((6 * 7))"'
"""

WANT = """- cc
./a.out: 2 1.414
0
./main: 6 1.414
PZD1
./stripped: 2 1.414
- c++
apple 4 3
destroyed
42
destroyed
caught
apple 4 3
- ld
  \\0   a   s   m
2147483647
- make
cc -O2 -c main.c -o main.o
cc -O2 -c twice.c -o twice.o
cc -o main main.o twice.o
./main: 2 1.414
make: 'main' is up to date.
- ninja
[3/3] cc -o main main.o twice.o
./main: 2 1.414
ninja: no work to do.
[1/2] cc -O2 -MD -MF twice.o.d -c twice.c -o twice.o
[2/2] cc -o main main.o twice.o
- awk
GNU Awk 5.4.0
  CODE|2   |
BOTH WAYS
- configure
src/dash 42
"""


def main():
    vm, rootfs, image, dash = sys.argv[1:5]
    r = subprocess.run([vm, "run", "--disk", f"image={image}", "--disk", f"dash={dash}", "--", rootfs, "-c", SCRIPT],
                       capture_output=True, text=True, timeout=1800)

    if r.returncode != 0 or r.stdout != WANT:
        print(f"FAIL cc: exit {r.returncode}, said {r.stdout!r}, want {WANT!r}\n{r.stderr[-3000:]}")
        sys.exit(1)

    print("cc: cc, c++, ld, ar, make and ninja built their programs, awk is GNU's, and dash's configure and make built a dash that ran")


if __name__ == "__main__":
    main()
