"""The system's wasm32 C toolchain: flags every object is built with and a parallel compiler driver.

Long double is 64-bit (cc1 -mlong-double-64): the ABI has no binary128 and so
no compiler-rt soft-float. -fno-builtin keeps the compiler from inventing
calls to libc functions the translation unit never declared, which would
reach the linker without their kernel import attribute.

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
    "-fno-builtin",
    "-ffunction-sections",
    "-fdata-sections",
]

EXCEPTIONS = ["-fwasm-exceptions", "-mllvm", "-wasm-use-legacy-eh=false"]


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


def patched(tree, patch):
    """Applies a unified diff to a tree: every hunk's old lines are the
    file's at the place the hunk names, or it is an error. What comes
    before the first file's header is the patch's explanation."""
    name = None
    files = {}

    for line in patch.read_text().split("\n"):
        if line.startswith("--- a/"):
            name = None
        elif line.startswith("+++ b/"):
            name = line[len("+++ b/"):]
            files[name] = []
        elif name is not None and line.startswith("@@"):
            start = int(re.match(r"@@ -(\d+)", line)[1])
            files[name].append((start, [], []))
        elif name is not None and files[name] and line[:1] in (" ", "-", "+"):
            _, old, new = files[name][-1]

            if line[0] != "+":
                old.append(line[1:])

            if line[0] != "-":
                new.append(line[1:])

    for name, hunks in files.items():
        path = tree / name
        lines = path.read_text().split("\n")

        # from the last hunk to the first, so that the lines before keep their numbers
        for start, old, new in reversed(hunks):
            if lines[start - 1:start - 1 + len(old)] != old:
                raise SystemExit(f"{patch.name}: {name}: the lines at {start} are not the patch's")

            lines[start - 1:start - 1 + len(old)] = new

        path.write_text("\n".join(lines))
