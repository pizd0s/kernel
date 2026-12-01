"""The system's wasm32 C toolchain: flags every object is built with and a parallel compiler driver.

Long double is 64-bit (cc1 -mlong-double-64): the ABI has no binary128 and so
no compiler-rt soft-float.

The compiler knows the C library's functions in a program, as on any
system: a memcpy of a word is a load and a store, a sqrt an instruction,
and what it calls of the library that the unit never declared is libc.a's
like the rest, which has every function. Every object was compiled without
that knowledge (-fno-builtin), once, when a function of lib/c was an import
its header declared: clang, which reads a pointer and its bits by a memcpy
of a word, kept the word in memory for that in every such function, and
took 0.82 s over a file of libc++'s headers that it takes 0.66 s over, the
host's clang 0.50. The compiler does not know the four functions that
return twice, setjmp's three and vfork: lib/c's headers define them inline,
the kernel's call in the frame of who calls, and a compiler that knows
them keeps such a definition a function of its own, whose frame is gone
when the call returns again. The library itself is compiled without the
knowledge (LIBC): of a loop that is a strlen the compiler makes a call of
strlen, which in strlen is no strlen. So are the programs that test the
library (tst/libc, tst/unit): a call they make of it is a call, whatever
the compiler knows of what is called.

The compiler folds no call of a floating-point function of constants
(-disable-fp-call-folding): it folds one by the mathematics of the machine
it runs on, and where that says the call is an error it does not fold.
The host's and the system's are two, the system's raising no exception of
floating point: an object of sqrt(-1.0) was one made on the host and
another made in the system.

An object has no name of the directory it was built in: a source's name in
it, an assert's __FILE__ and a debug line's file, is its path from the
tree's root or from the build's temporary directory (placeless), so that
the same sources make the same object wherever they are built.

A C++ program that throws is compiled with EXCEPTIONS besides, and linked
with lib/cxx's library of them: WebAssembly's exceptions as its standard
has them, which the kernel's compiler compiles (bin/aot), not the legacy
instructions clang makes of them unless told.
"""
import io
import os
import re
import selectors
import subprocess
import sys
import tarfile
from pathlib import Path

CFLAGS = [
    "--target=wasm32-unknown-unknown",
    "-Xclang",
    "-mlong-double-64",
    "-mbulk-memory",
    "-nostdinc",
    "-fno-builtin-setjmp",
    "-fno-builtin-_setjmp",
    "-fno-builtin-sigsetjmp",
    "-fno-builtin-vfork",
    "-mllvm",
    "-disable-fp-call-folding",
    "-ffunction-sections",
    "-fdata-sections",
]

EXCEPTIONS = ["-fwasm-exceptions", "-mllvm", "-wasm-use-legacy-eh=false"]

# What the C library's own sources are compiled with besides.
LIBC = ["-fno-builtin"]


def jobs():
    return int(os.environ.get("BUILD_JOBS") or os.cpu_count() or 4)


def placeless(*directories):
    """The flags that leave the directories of a build out of the names of
    the sources in what is compiled: the tree's root, the temporary
    directory the build's scripts unpack and generate under, and those
    given, a script's own of a random name. A path under one of them is its
    path from there, and the directory itself ".". They go from the outer to
    the inner, so that the inner one's flag is taken of those that fit a
    path, whether a compiler takes the longest or the last."""
    roots = [Path(__file__).resolve().parent.parent, Path(os.environ.get("TMPDIR") or "/tmp"), *directories]

    return [flag for root in roots for flag in (f"-ffile-prefix-map={root}=.", f"-ffile-prefix-map={root}/=")]


def compile_all(cc, units, cwd=None, places=()):
    """Compiles the units, each a source, its object and its flags. places
    are the directories of random names a script has sources in, which
    placeless leaves out of their names with the build's own. The compilers
    run jobs() at once, each a process whose errors are read as they come,
    and no thread is made for them: the system itself, whose processes
    have one thread, compiles so too."""
    failed = []
    waiting = list(reversed(units))

    with selectors.DefaultSelector() as running:
        while waiting or running.get_map():
            while waiting and len(running.get_map()) < jobs():
                source, output, flags = waiting.pop()
                Path(output).parent.mkdir(parents=True, exist_ok=True)
                compiler = subprocess.Popen([cc, *CFLAGS, *placeless(*places), *flags, "-c", str(source), "-o", str(output)],
                                            cwd=cwd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
                running.register(compiler.stderr, selectors.EVENT_READ, (compiler, source, []))

            for key, _ in running.select():
                compiler, source, said = key.data
                part = os.read(key.fd, 1 << 16)

                if part:
                    said.append(part)
                    continue

                # Its errors have ended: so has the compiler.
                running.unregister(key.fileobj)
                key.fileobj.close()

                if compiler.wait() != 0:
                    failed.append((str(source), b"".join(said).decode(errors="replace")))

    for source, stderr in sorted(failed):
        sys.stderr.write(stderr)

    if failed:
        raise SystemExit(f"{len(failed)} of {len(units)} objects failed to compile")


def signals(cc, include, directory):
    """Makes directory's signal.h, the signals of include's, lib/c's: their
    names and numbers, its macros, and nothing else of it. A program a
    build makes and runs as it goes, with this directory before its own
    headers, writes the system's table of signals whatever libc the
    program itself is on: the host's has other real-time ones."""
    preprocessed = subprocess.run([cc, *CFLAGS, "-isystem", str(include), "-E", "-dM", "-x", "c", "-"], input="#include <signal.h>\n",
                                  capture_output=True, text=True, check=True)
    macros = sorted(line for line in preprocessed.stdout.split("\n") if re.match(r"#define (SIG[A-Z0-9]+|_?NSIG) ", line))
    Path(directory).mkdir(parents=True, exist_ok=True)
    (Path(directory) / "signal.h").write_text("\n".join(macros) + "\n")


def archive(ar, output, objects):
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    Path(output).unlink(missing_ok=True)
    subprocess.run([ar, "rcs", str(output), *map(str, objects)], check=True)


def write_tar(output, base, root):
    """Write the tree under root to output, each entry named by its path from
    base, with no times or owners: the same tree is the same archive."""
    Path(output).parent.mkdir(parents=True, exist_ok=True)

    with tarfile.open(output, "w", format=tarfile.PAX_FORMAT) as archive:
        for path in sorted(Path(root).rglob("*")):
            info = archive.gettarinfo(path, str(path.relative_to(base)))
            info.mtime, info.uid, info.gid, info.uname, info.gname = 0, 0, 0, "", ""
            info.mode = 0o755 if path.is_dir() else 0o644

            if path.is_dir():
                archive.addfile(info)
            else:
                archive.addfile(info, io.BytesIO(path.read_bytes()))


def unpack(tarball, work):
    """A release tarball extracted under work: its tree, the one directory at
    its top."""
    Path(work).mkdir(parents=True, exist_ok=True)

    with tarfile.open(tarball) as archive:
        archive.extractall(work, filter="data")

    (tree,) = [path for path in Path(work).iterdir() if path.is_dir()]

    return tree


def library(cc, ar, tree, sources, flags, output, work):
    """The archive output of sources, paths of the tree, each compiled with
    flags in the tree, its object in work's obj."""
    units = [(tree / source, Path(work) / "obj" / (str(Path(source).with_suffix("")).replace("/", "_") + ".o"), flags)
             for source in sources]
    compile_all(cc, units, cwd=tree)
    archive(ar, output, [obj for _, obj, _ in units])


def headers(output, include, files):
    """output, the tar of include/, the headers of files: each a source path
    and its name under include."""
    for source, name in files:
        target = Path(include) / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(Path(source).read_bytes())

    write_tar(output, Path(include).parent, include)


UNIFIED = re.compile(rb"@@ -(\d+)(?:,(\d+))? \+\d+(?:,(\d+))? @@")
CONTEXT_OLD = re.compile(rb"\*\*\* (\d+)(?:,\d+)? \*\*\*\*$")
CONTEXT_NEW = re.compile(rb"--- (\d+)(?:,(\d+))? ----$")


def unified(lines, at):
    """The hunks of a file's unified diff from lines[at] on, each the line
    its old lines start at, those lines and the new ones, and where the
    diff ends."""
    hunks = []

    while at < len(lines) and (header := UNIFIED.match(lines[at])):
        start, olds, news = int(header[1]), int(header[2] or 1), int(header[3] or 1)
        old, new = [], []
        at += 1

        while len(old) < olds or len(new) < news:
            line = lines[at]
            at += 1

            # a context line that is empty has lost its space on some way here
            if line[:1] in (b" ", b"-", b""):
                old.append(line[1:])

            if line[:1] in (b" ", b"+", b""):
                new.append(line[1:])

        hunks.append((start, old, new))

    return hunks, at


def context(lines, at):
    """The same of a file's diff of context: a hunk's old lines and its
    new ones each with what is around them, and those of the two with no
    change of their own left out, which are the other's lines around."""
    hunks = []

    while at + 1 < len(lines) and lines[at].startswith(b"***************") and (header := CONTEXT_OLD.match(lines[at + 1])):
        at += 2
        parts = [[], []]

        while not (ends := CONTEXT_NEW.match(lines[at])):
            parts[0].append(lines[at])
            at += 1

        at += 1
        count = int(ends[2] or ends[1]) - int(ends[1]) + 1 if int(ends[1]) else 0

        if at < len(lines) and lines[at][:2] in (b"  ", b"+ ", b"! "):
            parts[1] = lines[at:at + count]
            at += count

        around = [[line[2:] for line in part if line[:2] not in (b"- ", b"+ ", b"! ")] for part in parts]
        old, new = ([line[2:] for line in part] if part else around[1 - i] for i, part in enumerate(parts))
        hunks.append((int(header[1]), old, new))

    return hunks, at


def patched(tree, patch, strip=1):
    """Applies a diff to a tree, a unified one or one of context, as patch
    -p<strip> applies one that fits: a hunk's old lines are the file's at
    the place the hunk names, or at the nearest to it past the hunk
    before, the one after first of two as near, where the hunks before
    were found counted in; with no such place it is an error. The file is
    the one the diff's new name says, less strip directories of it. What
    is no file's diff is the patch's explanation. No program does this,
    so that a recipe patches the same wherever it runs, the system
    itself, whose patch is not the host's, among them."""
    lines = patch.read_bytes().split(b"\n")
    at = 0

    while at + 2 < len(lines):
        if lines[at].startswith(b"--- ") and lines[at + 1].startswith(b"+++ ") and UNIFIED.match(lines[at + 2]):
            hunks, end = unified(lines, at + 2)
        elif lines[at].startswith(b"*** ") and lines[at + 1].startswith(b"--- ") and lines[at + 2].startswith(b"***************"):
            hunks, end = context(lines, at + 2)
        else:
            at += 1
            continue

        name = lines[at + 1][4:].split(b"\t")[0].decode().split("/", strip)[-1]
        path = tree / name
        at = end
        text = path.read_bytes().split(b"\n")
        found = []
        moved, floor = 0, 0

        for start, old, new in hunks:
            guess = (start - 1 if old else start) + moved
            places = (guess + sign * far for far in range(len(text) + 1) for sign in (1, -1) if far or sign > 0)
            first = next((place for place in places if place >= floor and text[place:place + len(old)] == old), None)

            if first is None:
                raise SystemExit(f"{patch.name}: {name}: the lines at {start} are not the patch's, nor are any near")

            found.append((first, old, new))
            moved, floor = moved + first - guess, first + len(old)

        # from the last hunk to the first, so that the lines before keep their numbers
        for first, old, new in reversed(found):
            text[first:first + len(old)] = new

        path.write_bytes(b"\n".join(text))
