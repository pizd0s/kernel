# What a script of boot begins with (. "$(dirname "$0")/../env.sh"). The
# scripts run in the system and make there what build.py makes outside, by
# the same recipes: S is the tree the script is of and B where what is
# built goes, as build.py's $(S) and $(B) are, with the releases'
# tarballs, which the system does not fetch, in B's ext. TMPDIR is a
# directory of the script's own, made anew, where its recipe unpacks and
# compiles, as ix gives each build its own and no /tmp, and gone with
# the script: B is in memory unless told, /run/build, which the work the
# recipes leave, all of them together, fills. LLVM's alone does: its B
# is a disk's file system, mounted and told (bin/clang.sh). A recipe is told
# its tools: the system's clang, wasm-ld and ar, and for a program the
# build makes and runs as it goes cc, whose programs run here.
set -eu

S=$(cd "$(dirname "$0")/../.." && pwd)
B=${B:-/run/build}

export TMPDIR="$B/tmp/$(basename "$(dirname "$0")")-$(basename "$0" .sh)"
export HOME="$TMPDIR"
export PYTHONDONTWRITEBYTECODE=1

rm -rf "$TMPDIR"
mkdir -p "$TMPDIR"
trap 'rm -rf "$TMPDIR"' EXIT

CC=clang
LD=wasm-ld
AR=ar
NATIVE='{"cc": "cc", "cppflags": [], "ldflags": []}'

# ext <name> [<end>]: the tarball of a release, the one file of B's ext
# of that name, and of that end where a release has more than one, as its
# sources and a slice of them.
ext() {
    tarball=

    for path in "$B"/ext/"$1"-*"${2:-}"; do
        if [ ! -f "$path" ]; then
            continue
        fi

        if [ -n "$tarball" ]; then
            echo "boot: $B/ext has more than one tarball of $1: $tarball and $path" >&2
            exit 1
        fi

        tarball=$path
    done

    if [ -z "$tarball" ]; then
        echo "boot: $B/ext has no tarball of $1" >&2
        exit 1
    fi

    echo "$tarball"
}

# stored <name>: the directory of the store the system has a package in,
# which is where what is built of it here is to be: its uid is its
# recipe's outside.
stored() {
    package=$1
    set -- /pzd/store/*-"$package"

    if [ $# != 1 ] || [ ! -d "$1" ]; then
        echo "boot: the store has no one package $package" >&2
        exit 1
    fi

    echo "$1"
}
