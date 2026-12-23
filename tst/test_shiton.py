#!/usr/bin/env python3
"""The compiler written in Shiton, bin/shiton, against the one it begins from,
bin/sk: what the two make of the same files is the same, and so are the errors.
It is run as Python, and as what it is once it has made itself Go; and it makes
the same Go of itself either way.

    test_shiton.py <shiton.py> <shiton> <shiton.go> <shiton.go again> <tst/sk/gc.sk by way of Go> <names.json of libc> <names.json of tst/sk/c>
"""
import difflib
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "bin" / "sk"), str(ROOT / "tst")]

import check  # noqa: E402
import python  # noqa: E402
import style  # noqa: E402
import test_sk  # noqa: E402
import unions  # noqa: E402
from names import Names  # noqa: E402
from source import Error  # noqa: E402
from syntax import Parser  # noqa: E402

PARTS = min(16, os.cpu_count() or 1)
# What a line is of: strings, which stay as they are, and a comment after it.
WORDS = re.compile(r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'|//.*|[ ]|[^ "\'/]+|/')
WORD = re.compile(r"[A-Za-z_]\w*|\d+|->|[-+*/%&|^<>=!]=?|[^\s\w]")
# Texts that have in them what the files of the system do not.
TEXTS = [
    "", "\n", "\n\n\n", "fn f()", "fn f() return\n\n", "\tfn f() return\n", "fn f():\n  return\n", "fn f():\n        return\n    return\n", "# no\n", "fn f() return `\n",
    'fn f() return g("\n', "fn f() return g(')\n", "fn f() return (1]\n", "fn f() return (1\n", "fn f()) return\n", "fn f() return g(1, // one\n    2)\n",
    "fn f() return g(1,\n    // one\n    2)\n", "// один\nconst a = \"два\" // три\nconst bc = 'ч' // четыре\n", "const a = 1 // %s\n" % ("слово " * 30), "//x\n//  y\n//\n// z\n",
    "// ---- a title ---- of two ----\n", "// ---- one ----\n", "// ----  ----\n", "// ---- ----\n", "// %s\n" % ("word " * 40), "fn f(x: Vec<Vec<u8>>) return\n",
    "fn f() return a < b >> d\n", "fn f() return a < b < d\n", "fn f() return a<T>(b) >> d\n", "fn f() return a > > b\n", "x = 1\n", "enum:\n    A\n    BCD = 2 // two\n    E\n",
    "@cold\n@inline\nfn f() return\n", "@cold\n@cold\nfn f() return\n", "@what\nfn f() return\n", "@cold\nstruct A:\n    a: u32\n", "extern fn f<T>(a: *T) -> ?[]mut T\n", "extern type A = u32\n",
    "fn f():\n    if a:\n        g()\n    // of a\n    else: // other\n        h()\n", "fn f():\n    do:\n        g()\n    // of g\n    while a // more\n", "fn f():\n    break\n",
    "fn f():\n    x = block a:\n        break\n", "fn f():\n    x = block a:\n        break 1\n", "fn f():\n    x = block:\n        break block:\n            break 1\n", "fn f():\n    x = (block: 1)\n",
    "fn f():\n    a, b.x = g()\n", "fn f():\n    for a, b in 1..2:\n        g()\n", "fn f():\n    if a if b:\n        g()\n    else:\n        h()\n", "fn f():\n    x = {1}\n", "fn f():\n    tail 1\n",
    "fn f():\n    x = [a for a in b]\n", "fn f():\n    g(a, x for x in y)\n", "fn f():\n    g(x for x in y while z)\n", "fn f():\n    c = 1\n", "fn f(c: u32) return\n", "struct A<TT>:\n    a: u32\n",
    "fn f():\n    g(1):\n        2\n        fn(x):\n            return x\n        new A:\n            b = 3\n            cd = 4\n", "fn f():\n    x = A:\n        [B] = 1\n        [B + 1] = fn() return 1\n",
    "fn f():\n    x = [u8; 3]\n", "fn f():\n    g(fn(x): x)\n", "fn f():\n    x: ?(u32, *mut fn(a: u32) throws -> [4]u8) = null\n", "const a =\n", "fn f() -> return\n", "extern fn f() return\n",
]
# Texts of one line that has a name of so many letters: each goes past the end of
# a line somewhere among them.
WIDE = [
    "fn f():\n    for x in %s if x return x\n", "fn f():\n    for x in %s if x block _ g(x)\n", "fn f():\n    x = %s(1, 2) else return 3\n", "fn f():\n    x = %s + block if a:\n        break 1\n    else:\n        break 2\n",
    "fn f():\n    x = %s fn(a) return a\n", "fn f():\n    x = A:\n        a = %s + 1 // one\n        bcd = 2 // two\n", "fn f():\n    if %s and b:\n        g()\n", "fn f():\n    return a + %s\n",
    "fn f(a: %s) -> u32 return 1\n", "// of a %s b\nconst a = 1\n", "const a = 1 // of a %s b\n", "fn f():\n    step_ = g(%s, (x for x in y))\n", "fn f():\n    while a step %s += 1:\n        g()\n",
    "fn f():\n    do:\n        g()\n    while %s or b // more\n", "fn f():\n    do:\n        g()\n    // of g\n    while %s or b // more\n    h()\n", "fn f():\n    if a:\n        g()\n    else: // %s\n        h()\n",
   "fn f():\n    block _ for x in %s block next:\n        g()\n", "struct A:\n    a: %s // one\n    bcd: u32 // two\n",
]


def spoiled(text, seed):
    """A text of the same program, or nearly, whose layout is another."""
    of, out = random.Random(seed), []

    for line in text.split("\n"):
        depth, words = len(line) - len(line.lstrip(" ")), WORDS.findall(line.strip())

        if not words:
            out += [""] * of.choice((0, 1, 1, 1, 2, 3))
            continue

        if not words[0].startswith("//"):
            words = [word + " " * of.choice((0, 0, 0, 0, 0, 0, 1, 4)) if word == " " else word for word in words]
            words = [word + "\n" + " " * of.randrange(9) if word[-1:] in "([," and of.random() < 0.06 else word for word in words]

        # A line deeper than it is, or less, or a word lost, is an error, mostly.
        if of.random() < 0.001:
            depth += of.choice((-2, 1, 4))

        if of.random() < 0.001:
            words.pop(of.randrange(len(words)))

        out.append(" " * depth + "".join(words))

    return "\n".join(out)


# Programs that are right, and that the Go has nothing for, or that are not in the
# style, which is an error of one that is to be made.
WRONG_GO = {
    "fn f():\n    n = node(1)\n    n.next = n": None,
    "fn f():\n    c.fork()": "text 4:2:5: the Go has no c.fork: bin/shiton/rt.go is where it would be",
    "fn f():\n    how = c.fork\n    need(how() == 0)": "text 4:2:11: the Go has no c.fork: bin/shiton/rt.go is where it would be",
    "fn f():\n    n = node(1)\n    need(sizeof(Vec<u8>) > n.number)": "text 4:3:10: the Go has no size of a Vec<u8>",
    "fn f():\n    need(cast<usize>(c.strerror(1)) > 0)": "text 4:2:10: the Go has no cast of a ?*mut u8 so",
    "fn f():\n    s: c.stat\n    need(s.st_size == 0)": "text 4:2:5: the Go has no c.stat, a struct of C's",
    "fn f():\n    need(embed(\"told.bin\").count == 8)": None,
    "fn f():\n    need(1  == 1)": "text 4:2:1: not in the style, which has here\n        need(1 == 1)\nshiton --style writes it",
    "fn f():\n    need(true)\nfn g() return": "text 4:3:1: not in the style, which has here\n    an empty line\nshiton --style writes it",
    "fn f():\n    need(true)\n\n": "text 4:3:1: not in the style, which has here\n    nothing\nshiton --style writes it",
}
WRONG_PYTHON = {
    "fn f():\n    n = node(1)\n    n.next = n": None,
    "fn f():\n    c.fork()": "text 4:2:5: the Python has no c.fork: bin/shiton/rt.py is where it would be",
    "fn f():\n    n = node(1)\n    need(sizeof(Vec<u8>) > n.number)": "text 4:3:10: the Python does not know how large a Vec<u8> is",
    "fn f():\n    need(cast<usize>(c.strerror(1)) > 0)": "text 4:2:10: the Python has no cast of a ?*mut u8 to a u32",
    "fn f():\n    s: c.stat\n    need(s.st_size == 0)": "text 4:2:5: the Python has no c.stat, a struct of C's",
    "struct Two:\n    a: u32\n\n\nfn f():\n    row: [2]Two\n    need(row.items.a == 0)": "text 4:7:14: the Python has no pointer to several Two",
}


def right(path, text):
    """What is to be made of a file: its text then, and what is said."""
    try:
        return style.styled(path, text), ""
    except Error as error:
        return text, str(error) + "\n"


def ran(program, texts, where):
    """What the compiler makes of some texts, each a file."""
    paths = [where / ("%d.sk" % i) for i in range(len(texts))]

    for path, text in zip(paths, texts):
        path.write_text(text)

    got = subprocess.run([*program, "--style", *(path.name for path in paths)], cwd=where, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    want = [right(path.name, text) for path, text in zip(paths, texts)]
    failed = []

    for path, text, (after, _) in zip(paths, texts, want):
        if path.read_text() != after:
            failed.append("\n".join(difflib.unified_diff(after.split("\n"), path.read_text().split("\n"), "is to be", "of %r..." % text[:60], lineterm="", n=2)))

    says = "".join(said for _, said in want)

    if got.stderr != says or got.stdout or got.returncode != bool(says):
        failed.append("status %d\n" % got.returncode + "\n".join(difflib.unified_diff(
            says.split("\n"), (got.stdout + got.stderr).split("\n"), "is to say", "says", lineterm="", n=0)))

    return failed


# ---- the types of a program ----


names = native = shiton = None


# What some of the programs have in them, which is by the files of these.
EMBEDDED = [ROOT / "bin" / "shiton" / "rt.go", ROOT / "bin" / "shiton" / "rt.py", ROOT / "bin" / "shiton" / "host.json", ROOT / "tst" / "sk" / "told.bin"]


def begin(program, compiled, paths):
    """A process that has read the compiler once: each run is a fork of it."""
    global names, native, shiton
    names, native, shiton = Names(paths), compiled, {"__name__": "shiton", "paths": paths}
    exec(compile(Path(program).read_text(), program, "exec"), shiton)


def checked(gc, texts, where):
    """What bin/sk says of a program."""
    os.chdir(where)

    try:
        check.Program([Parser("text %d" % i, text).file() for i, text in enumerate(texts)], names, gc)
        return ""
    except Error as error:
        return str(error) + "\n"
    finally:
        os.chdir(ROOT)


def written(texts, where):
    """The files of a program, there."""
    files = ["text %d" % i for i in range(len(texts))]

    for path in EMBEDDED:
        shutil.copyfile(path, Path(where, path.name))

    for path, text in zip(files, texts):
        Path(where, path).write_text(text)

    return files


def options(gc, paths):
    return [*["--gc"] * gc, *(arg for path in paths for arg in ("--c", path))]


def says(gc, files, where):
    """What the compiler says of it as Python, and its status."""
    pid = os.fork()

    if not pid:
        os.chdir(where)
        said = os.open("said", os.O_CREAT | os.O_WRONLY)
        os.dup2(said, 1)
        os.dup2(said, 2)
        sys.argv = ["shiton", "--check", *options(gc, shiton["paths"]), *files]
        shiton["run__"](shiton["main__1"])
        os._exit(99)

    return os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]), Path(where, "said").read_text()


def differs(program):
    """How the two are not of one mind about a program, when they are not."""
    gc, texts, name = program

    with tempfile.TemporaryDirectory() as where:
        files = written(texts, where)
        want = checked(gc, texts, where)
        ends = {"Python": says(gc, files, where)}
        ran_ = subprocess.run([native, "--check", *options(gc, shiton["paths"]), *files], cwd=where, stdin=subprocess.DEVNULL, capture_output=True, text=True)
        ends["Go"] = ran_.returncode, ran_.stdout + ran_.stderr

    return "\n".join("---\n%s\n  bin/sk says: %s\n  this says as %s, with status %d: %s" % (name, want.strip(), of, status, said.strip()[-2000:])
                     for of, (status, said) in ends.items() if (status, said) != (bool(want), want))


def another(texts, at, of):
    """A program with one word of a file another one, or gone, or with none of
    one line: wrong, mostly."""
    lines = texts[at].split("\n")
    i = of.choice([i for i, line in enumerate(lines) if WORD.search(line) and not line.lstrip().startswith("//")])
    near = [word[0] for word in WORD.finditer("\n".join(lines[max(0, i - 25):i + 25]))]
    word, how = of.choice(list(WORD.finditer(lines[i]))), of.random()
    alike = [x for x in near if x[0].isalpha() == word[0][0].isalpha() and x != word[0]]
    by = "" if how < 0.15 else of.choice(alike if how < 0.7 and alike else near)
    line = lines[i][:word.start()] + by + lines[i][word.end():] if how < 0.85 else ""

    # A '>>' is a token of bin/sk's, and two of this one's: "not '>'".
    if ">>" in line and ">>" not in lines[i]:
        line = ""

    lines[i] = line
    return [*texts[:at], "\n".join(lines), *texts[at + 1:]], "%s: line %d: %s" % (at, i + 1, line)


def ours():
    """The programs there are here, and the file of each that is its own."""
    def unions_of(path):
        return unions.write(path.name, path.read_text())

    library = sorted([*(ROOT / "lib" / "sk").glob("*.sk"), *(ROOT / "lib" / "protocol" / "sk").glob("*.sk")])
    text, tests = ROOT / "lib" / "sk" / "text.sk", ROOT / "tst" / "sk"

    for path in sorted((ROOT / "bin" / "tools").glob("*.sk")):
        # That one has the others for its C.
        if path.name != "tools.sk":
            yield path.name, False, [*library, path], []

    yield "runtime.sk", False, [*test_sk.CORE, tests / "common.sk", tests / "runtime.sk"], []
    yield "gc.sk", True, [*test_sk.CORE_GC, text, tests / "common.sk", tests / "gc.sk"], [unions_of(tests / "shapes.tu")]
    here = ROOT / "bin" / "shiton"
    yield "shiton", True, [*test_sk.CORE_GC, text, *sorted(here.glob("*.sk"))], [unions_of(path) for path in sorted(here.glob("*.tu"))]


def programs():
    of = random.Random(1)

    for name, gc, paths, made in ours():
        texts, own = [*(path.read_text() for path in paths), *made], [i for i, path in enumerate(paths) if "lib" not in path.parts]
        yield gc, texts, name

        for _ in range(3):
            spoiled, what = another(texts, of.choice(own), of)
            yield gc, spoiled, "%s, %s" % (name, what)

    for wrong, gc, paths, common in ((test_sk.WRONG, False, test_sk.CORE, test_sk.COMMON), (test_sk.ALONE, False, [], test_sk.MAIN), (test_sk.WRONG_GC, True, test_sk.CORE_GC, test_sk.COMMON_GC)):
        others = [*(path.read_text() for path in paths), common]

        for text in wrong:
            yield gc, [*others, text + "\n"], text


def styles(program):
    files = [path.read_text() for path in sorted([*ROOT.glob("*/**/*.sk")]) if ".build" not in path.parts]
    texts = [*TEXTS, *(text % ("n" * count) for text in WIDE for count in range(44, 80)), *files, *(text for text, _ in test_sk.STYLE), *test_sk.WRONG, *test_sk.WRONG_GC]
    texts += [spoiled(text, seed) for seed, text in enumerate(files)]
    # The large ones are not all in one part.
    texts.sort(key=len, reverse=True)

    with tempfile.TemporaryDirectory() as where, ThreadPoolExecutor(PARTS) as pool:
        for i in range(PARTS):
            os.mkdir("%s/%d" % (where, i))

        failed = [text for of in pool.map(lambda i: ran(program, texts[i::PARTS], Path(where, str(i))), range(PARTS)) for text in of]

    return len(texts), failed


# ---- what it makes ----


def of_c():
    """How what a runtime has of C is not what host.json says of it."""
    said = set(json.loads((ROOT / "bin" / "shiton" / "host.json").read_text())["functions"])
    has = {path: set(re.findall(r"^(?:func|def) c__(\w+)\(", (ROOT / "bin" / path).read_text(), re.M)) for path in ("shiton/rt.go", "shiton/rt.py")}
    return ["%s and host.json: not in both are %s" % (path, ", ".join(sorted(said ^ of))) for path, of in has.items() if of != said]


def made(program, paths):
    """How what the Go and the Python have is not what they are to have."""
    others = [*(path.read_text() for path in test_sk.CORE_GC), style.styled("", test_sk.COMMON_GC[:test_sk.COMMON_GC.index("@export_c")] + test_sk.MAIN_PYTHON)]
    failed = []

    for text, want, output in [*((*of, "it.go") for of in WRONG_GO.items()), *((*of, "it.py") for of in WRONG_PYTHON.items())]:
        with tempfile.TemporaryDirectory() as where:
            files = written([*others, text + "\n"], where)
            got = subprocess.run([program, "--name", "it", *options(True, paths), "-o", output, *files], cwd=where, stdin=subprocess.DEVNULL, capture_output=True, text=True)

            if (got.returncode, got.stderr) != (bool(want), want + "\n" if want else "") or got.stdout or Path(where, output).exists() == bool(want):
                failed.append("---\n%s\n  want: %s\n  says, with status %d: %s" % (text, want, got.returncode, got.stderr))

    return failed


def itself(by_python, by_itself):
    """How the Go of the compiler is another when it is made by itself."""
    return differ(Path(by_python).read_text(), Path(by_itself).read_text(), by_python, by_itself)


def differ(of, again, name, another_):
    return ["\n".join([*difflib.unified_diff(of.split("\n"), again.split("\n"), name, another_, lineterm="", n=0)][:40])] if of != again else []


def as_python(program):
    """How the Python of a program is another than bin/sk's."""
    texts, name = program

    with tempfile.TemporaryDirectory() as where:
        files = written(texts, where)
        got = subprocess.run([native, "--name", name, "--gc", *options(True, shiton["paths"]), "-o", "it.py", *files], cwd=where, stdin=subprocess.DEVNULL, capture_output=True, text=True)

        if got.returncode:
            return ["%s as Python: %s" % (name, got.stderr)]

        os.chdir(where)
        want = python.write(check.Program([Parser(path, text).file() for path, text in zip(files, texts)], names, True), name)
        os.chdir(ROOT)
        return differ(want, Path(where, "it.py").read_text(), "%s by bin/sk" % name, "by this")


def main():
    if len(sys.argv) != 8:
        raise SystemExit(__doc__)

    of_python, compiled, by_python, by_itself, gc, *paths = map(os.path.abspath, sys.argv[1:])
    all_ = list(programs())

    with ProcessPoolExecutor(PARTS, initializer=begin, initargs=(of_python, compiled, paths)) as pool:
        ends = pool.map(differs, all_)
        pythons = pool.map(as_python, [(texts, name.removesuffix(".sk")) for gc_, texts, name in all_ if name in ("gc.sk", "shiton")])
        failed = [*itself(by_python, by_itself), *of_c(), *made(compiled, paths)]
        failed += [said for case, end in zip(test_sk.RUNS_GC.values(), test_sk.here(gc)) if (said := test_sk.unlike(*case, *end))]

        for program in [sys.executable, "-B", of_python], [compiled]:
            texts, wrong = styles(program)
            failed += wrong

        failed += [text for text in ends if text]
        failed += [text for of in pythons for text in of]

    print("\n".join(failed[:400]), end="\n" * bool(failed))
    print("%d texts, %d programs and %d runs, as bin/sk has them: %s" % (texts, len(all_), len(test_sk.RUNS_GC), "%d failed" % len(failed) if failed else "OK"))
    sys.exit(bool(failed))


if __name__ == "__main__":
    main()
