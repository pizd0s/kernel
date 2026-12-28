#!/usr/bin/env python3
"""The compiler of Shiton, bin/shiton, which is written in it: as Python and as
Go it says the same of the same files, and makes the same of them; it makes the
same Go of itself once more; it is a program with less of it, by its flags, and
the seed there would be now makes the first of these; and what the Go, the
Python and the wasm have nothing for is an error, that says where. What the
errors and the style are to be is test_sk.py's.

    test_shiton.py <shiton.py> <seed's shiton.py> <shiton> <shiton.go> <shiton.go again> <tst/sk/run.sk by way of Go> <kernel.json> <names.json of tst/sk/c>
"""
import difflib
import itertools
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

import test_sk  # noqa: E402

PARTS = min(16, os.cpu_count() or 1)
# What a line is of: strings, which stay as they are, and a comment after it.
WORDS = re.compile(r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'|//.*|[ ]|[^ "\'/]+|/')
WORD = re.compile(r"[A-Za-z_]\w*|\d+|->|[-+*/%&|^<>=!]=?|[^\s\w]")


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
    "fn f():\n    n = node(1)\n\n    n.next = n": None,
    "fn f() unsafe c.fork()": "text:1:15: the Go has no c.fork: bin/shiton/rt.go is where it would be",
    "fn f() unsafe:\n    how = c.fork\n\n    need(how() == 0)": "text:2:11: the Go has no c.fork: bin/shiton/rt.go is where it would be",
    "fn f():\n    n = node(1)\n\n    need(sizeof(Vec<u8>) > n.number)": "text:4:10: the Go has no size of a Vec<u8>",
    "fn f() unsafe need(cast<usize>(c.strerror(1)) > 0)": "text:1:20: the Go has no cast of a ?*mut u8 so",
    "fn f():\n    s: c.stat\n\n    need(s.st_size == 0)": "text:2:5: the Go has no c.stat, a struct of C's",
    "fn f() need(embed(\"told.bin\").size() == 8)": None,
    "fn f() need(1  == 1)": "text:1:1: not in the style, which has here\n    fn f() need(1 == 1)\nshiton fmt writes it",
    "fn f() need(true)\nfn g() return": None,
    "fn f() need(true)\n\n": "text:2:1: not in the style, which has here\n    nothing\nshiton fmt writes it",
    # A file that is of another program is to be in it too.
    "// sk:build wasm or host\n\n\nfn f() return": "common:38:5: no function is named f",
    "// sk:build wasm\n\nfn f() return": "text:3:1: not in the style, which has here\n    an empty line\nshiton fmt writes it",
    # What it is made as, it may ask.
    "fn f():\n    when sk.go and not sk.wasm unsafe c.fork()": "text:2:39: the Go has no c.fork: bin/shiton/rt.go is where it would be",
    "fn f():\n    when not sk.go or sk.python or sk.wasm unsafe c.fork()": None,
    "struct CustomKey:\n    n: u32\n\n\nfn hash(k: CustomKey) -> u32 return hash(k.n)\nfn same(a: CustomKey, b: CustomKey) -> bool return a.n == b.n\n\n\nfn f():\n    m: HashMap<CustomKey, u32>\n\n    m.put(CustomKey(1), 2)": "text:10:5: the Go has no HashMap of CustomKey, which Go cannot compare as a key: use Map",
}
WRONG_PYTHON = {
    "fn f():\n    n = node(1)\n\n    n.next = n": None,
    "fn f() unsafe c.fork()": "text:1:15: the Python has no c.fork: bin/shiton/rt.py is where it would be",
    "fn f():\n    when sk.python and not sk.wasm unsafe c.fork()": "text:2:43: the Python has no c.fork: bin/shiton/rt.py is where it would be",
    "fn f():\n    when not sk.python or sk.go or sk.wasm unsafe c.fork()": None,
    "fn f():\n    n = node(1)\n\n    need(sizeof(Vec<u8>) > n.number)": "text:4:10: the Python does not know how large a Vec<u8> is",
    "fn f() unsafe need(cast<usize>(c.strerror(1)) > 0)": "text:1:20: the Python has no cast of a ?*mut u8 to a u32",
    "fn f():\n    s: c.stat\n\n    need(s.st_size == 0)": "text:2:5: the Python has no c.stat, a struct of C's",
    "struct Two:\n    a: u32\n\n\nfn f():\n    row: [2]Two\n\n    need(row.all().items() != null)": "text:8:20: the Python has no pointer to several Two",
    (
        "fn f():\n"
        "    m: Map<u32, u32>\n\n"
        "    m.put(1, 42)\n"
        "    m.put(2, 99)\n\n"
        "    if p = m.find(u32(1)):\n"
        "        *p += 8\n\n"
        "    v1 = m.get(u32(1)) else unsafe c.abort()\n\n"
        "    v2 = m.get(u32(2)) else unsafe c.abort()\n\n"
        "    need(v1 == 50 and v2 == 99 and m.find(u32(3)) == null)\n\n"
        "    a: Array<u32>\n\n"
        "    a.resize(3)\n\n"
        "    a.all()[1] = 20\n\n"
        "    old = a.all()\n\n"
        "    a.resize(5)\n"
        "    need(old.size() == 3 and old[1] == 20 and a.all().size() == 5)\n\n"
        "    v: Vec<u32>\n\n"
        "    v.fill(4, 7)\n"
        "    need(v.size() == 4 and v.room() >= 4 and v[3] == 7)\n\n"
        "    sv1 = Vec<u32>()\n"
        "    sv2 = sv1\n\n"
        "    sv2.pushBack(11)\n"
        "    need(sv1.size() == 1 and sv1[0] == 11)\n"
        "    sv2.clear()\n"
        "    sv2.pushBack(22)\n"
        "    need(sv1.size() == 1 and sv1[0] == 22)\n\n"
        "    sm1 = Map<u32, u32>()\n"
        "    sm2 = sm1\n\n"
        "    sm2.put(1, 5)\n\n"
        "    smv1 = sm1.get(u32(1)) else unsafe c.abort()\n\n"
        "    need(sm1.size() == 1 and smv1 == 5)\n"
        "    sm2.clear()\n"
        "    sm2.put(2, 6)\n\n"
        "    smv2 = sm1.get(u32(2)) else unsafe c.abort()\n\n"
        "    need(sm1.size() == 1 and smv2 == 6)\n\n"
        "    ev: Vec<u32>\n\n"
        "    ov = ?Vec<u32>(ev)\n\n"
        "    if gv = ov:\n"
        "        need(gv.size() == 0)\n"
        "    else unsafe c.abort()\n\n"
        "    it  = Iter<u32>(irange(2, 5))\n"
        "    sum = u32(0)\n\n"
        "    for x in it:\n"
        "        sum += x\n\n"
        "    need(sum == 9)\n\n"
        "    direct = u32(0)\n\n"
        "    it fn(x):\n"
        "        direct += x\n\n"
        "        return x == 3\n\n"
        "    need(direct == 5)\n\n"
        "    empty: Str\n\n"
        "    need(empty.size() == 0 and empty.is(\"\") and empty.same(\"\"))\n\n"
        "    buf: Buffer\n\n"
        "    buf.append(\"hello\")\n\n"
        "    s1 = Str(buf.all())\n\n"
        "    buf[0] = 'X'\n\n"
        "    need(s1.is(\"hello\") and not s1.is(\"Xello\") and s1.size() == 5)\n"
        "    need(s1.same(\"hello\") and s1.same(\"hello\".all()))\n"
        "    need(not s1.same(buf.all()) and s1.hash() == \"hello\".hash())\n\n"
        "    opt: ?Str\n\n"
        "    need(opt == null and not opt)\n\n"
        "    opt = \"\"\n\n"
        "    need(opt != null and opt)\n\n"
        "    if g = opt:\n"
        "        need(g.size() == 0 and g.is(\"\"))\n"
        "    else unsafe c.abort()\n\n"
        "    sm: Map<Str, u32>\n\n"
        "    sm.put(s1, 7)\n\n"
        "    sv = sm.get(\"hello\".all()) else unsafe c.abort()\n\n"
        "    need(sm.has(\"hello\".all()) and sv == 7)\n\n"
        "    out: Buffer\n\n"
        "    out.append(s1)\n"
        "    out.append(\"!\")\n"
        "    need(out.all().is(\"hello!\"))\n\n"
        "    hm: HashMap<Str, u32>\n\n"
        "    hm.put(\"a\", 1)\n"
        "    hm.put(\"b\", 2)\n"
        "    need(hm.size() == 2 and hm.has(\"a\".all()) and not hm.has(\"c\".all()))\n\n"
        "    hv = hm.get(\"a\".all()) else unsafe c.abort()\n\n"
        "    need(hv == 1 and hm.remove(\"a\".all()) and not hm.remove(\"a\".all()))\n"
        "    need(hm.size() == 1 and hm.get(\"a\".all()) == null)\n"
        "    hm.clear()\n"
        "    need(hm.size() == 0)\n\n"
        "    optHm: HashMap<u32, ?u32>\n\n"
        "    optHm.put(1, null)\n"
        "    optHm.put(2, 9)\n"
        "    need(optHm.remove(u32(1)) and not optHm.has(u32(1)) and optHm.size() == 1)"
    ): None,
}
WRONG_WASM = {
    "@entry\nfn start() -> i32 return 0": "text:2:4: @entry is fn(args: []Str) -> i32",
    "fn main(args: []Str) -> i32 return 0": "it:1:1: no way in: a program has an @entry fn(args: []Str) -> i32",
    "fn f() return": "it:1:1: no way in: a program has an @entry fn(args: []Str) -> i32",
    "@entry\nfn start(args: []Str) -> i32 return 0": "<none>:1:1: a wasm is made with @intrinsic(\"gc.new\"), which is of lib/sk",
    "@entry\nfn start(args: []Str) -> i32:\n    when sk.wasm and not sk.go and not sk.python:\n        nobody()\n\n    return i32(args.size())": "text:4:9: no function is named nobody",
}
WRONG_WASM_IN = {
    "fn f():\n    when sk.kernel and sk.wasm and not sk.go unsafe c.getpid()": None,
    "fn f():\n    when not sk.wasm or sk.go or sk.python:\n        nobody()": None,
    "fn f() unsafe c.fork()": None,
    "fn f():\n    a: c.in_addr\n\n    unsafe c.inet_ntoa(a)": "text:4:12: the wasm gives C no c.in_addr itself, only where it is",
}
MAIN = """
fn need(right: bool):
    if not right:
        unsafe c.abort()


@entry
fn startApp(args: []Str) -> i32:
    f()

    return 0
"""


# ---- the style ----


def styles(shiton, compiled):
    """How the two make another of a text, or one does of what it made; and the
    files there are which are not in the style."""
    files = {str(path): path.read_text() for path in sorted(ROOT.glob("*/**/*.sk")) if ".build" not in path.parts}
    texts = [*files.values(), *(spoiled(text, seed) for seed, text in enumerate(files.values())), *(text for text, *_ in test_sk.styles()), *test_sk.WRONG]
    parts = [range(i, len(texts), PARTS) for i in range(PARTS)]

    def every(program, of):
        got = [None] * len(of)

        with ThreadPoolExecutor(PARTS) as pool:
            for part, ends in zip(parts, pool.map(lambda part: test_sk.styled(program, [of[i] for i in part]), parts)):
                for i, end in zip(part, ends):
                    got[i] = end

        return got

    got, python = every([compiled], texts), every(shiton, texts)
    again = every([compiled], [text for text, _ in got])
    failed = ["%s: not in the style" % path for path, end in zip(files, got) if end != (files[path], "")]

    for text, one, other, last in zip(texts, got, python, again):
        failed += differ(one[0], other[0], "as Go: %s" % one[1], "as Python: %s" % other[1]) if one != other else []
        failed += differ(one[0], last[0], "of %r" % text[:60], "of that") if last != one else []

    return len(texts), failed


# ---- the types of a program ----


native = shiton = None
CAN = "to_go", "to_python", "to_wasm", "style"
FLAGS = [arg for flag in CAN for arg in ("--flag", flag)]


# What some of the programs have in them, which is by the files of these.
EMBEDDED = [ROOT / "bin" / "shiton" / "rt.go", ROOT / "bin" / "shiton" / "rt.py", ROOT / "bin" / "shiton" / "host.json", ROOT / "tst" / "sk" / "told.bin"]


def begin(program, compiled, paths):
    """A process that has read the compiler once: each run is a fork of it."""
    global native, shiton
    native, shiton = compiled, {"__name__": "shiton", "paths": paths}
    exec(compile(Path(program).read_text(), program, "exec"), shiton)


def written(texts, where):
    """The files of a program, there: each a text, or a name and a text."""
    files = [of[0] if isinstance(of, tuple) else "text %d" % i for i, of in enumerate(texts)]
    texts = [of[1] if isinstance(of, tuple) else of for of in texts]

    for path in EMBEDDED:
        shutil.copyfile(path, Path(where, path.name))

    for path, text in zip(files, texts):
        Path(where, path).write_text(text)

    return files


def options(flags, paths):
    """What the compiler is told: of the compiler itself, all that it can do."""
    return [*(FLAGS if flags is FLAGS else []), *(arg for path in paths for arg in ("--c", path))]


def says(flags, files, where):
    """What the compiler says of it as Python, and its status."""
    pid = os.fork()

    if not pid:
        os.chdir(where)
        said = os.open("said", os.O_CREAT | os.O_WRONLY)
        os.dup2(said, 1)
        os.dup2(said, 2)
        sys.argv = ["shiton", "check", *options(flags, shiton["paths"]), *files]
        shiton["run_"](shiton["main"])
        os._exit(99)

    return os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]), Path(where, "said").read_text()


def differs(program):
    """How the two are not of one mind about a program, or not of right's."""
    flags, texts, name, right = program

    with tempfile.TemporaryDirectory() as where:
        files = written(texts, where)
        of_python = says(flags, files, where)
        ran = subprocess.run([native, "check", *options(flags, shiton["paths"]), *files], cwd=where, stdin=subprocess.DEVNULL, capture_output=True, text=True)
        of_go = ran.returncode, ran.stdout + ran.stderr

    good = of_go == (0, "") if right or not of_go[1] else of_go[0] == 1 and re.match(r"[\w. ]+:\d+:\d+: ", of_go[1])
    return "" if good and of_go == of_python else "---\n%s\n  as Go, with status %d: %s\n  as Python, with status %d: %s" % (name, *of_go, *of_python)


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

    lines[i] = line
    return [*texts[:at], "\n".join(lines), *texts[at + 1:]], "%s: line %d: %s" % (at, i + 1, line)


def ours(compiled):
    """The programs there are here, and the file of each that is its own."""
    core, protocol = (sorted((ROOT / "lib" / of).glob("*.sk")) for of in ("sk", "protocol/sk"))
    tests = ROOT / "tst" / "sk"

    yield "tools", False, [*core, *protocol, *sorted((ROOT / "bin" / "tools").glob("*.sk"))], []
    yield "run.sk", False, [*core, tests / "common.sk", tests / "run.sk", tests / "shapes.sk"], []
    here = ROOT / "bin" / "shiton"
    yield "shiton", FLAGS, [*core, *sorted(here.glob("*.sk"))], []


def programs(compiled):
    of = random.Random(1)

    for name, flags, paths, made in ours(compiled):
        texts, own = [*(path.read_text() for path in paths), *made], [i for i, path in enumerate(paths) if "lib" not in path.parts]
        yield flags, texts, name, True

        for _ in range(3):
            wrong, what = another(texts, of.choice(own), of)
            yield flags, wrong, "%s, %s" % (name, what), False

    for wrong, library, common in ((test_sk.WRONG, test_sk.CORE, test_sk.COMMON), (test_sk.ALONE, [], test_sk.MAIN)):
        others = [*library, ("common", common)]

        for text in wrong:
            yield False, [*others, ("text", text + "\n")], text, False


# ---- what it makes ----


def of_c():
    """How what a runtime has of C is not what host.json says of it."""
    said = set(json.loads((ROOT / "bin" / "shiton" / "host.json").read_text())["functions"])
    has = {path: set(re.findall(r"^(?:func|def) c__(\w+)\(", (ROOT / "bin" / path).read_text(), re.M)) for path in ("shiton/rt.go", "shiton/rt.py")}
    return ["%s and host.json: not in both are %s" % (path, ", ".join(sorted(said ^ of))) for path, of in has.items() if of != said]


def made(program, paths):
    """How what the Go, the Python and the wasm have not is not what they are to
    have not. A f() is called by the main of these, or a wasm is of its own."""
    common = test_sk.COMMON[:test_sk.COMMON.index("@entry")]
    ((common, _),) = test_sk.styled([program], [common + MAIN])
    others = [*test_sk.CORE, ("common", common)]
    ((wasm_str, _),) = test_sk.styled([program], [test_sk.MAIN])
    failed = []

    for of, first, output in (WRONG_GO, others, "it.go"), (WRONG_PYTHON, others, "it.py"), (WRONG_WASM, [("common", wasm_str)], "it.wasm"), (WRONG_WASM_IN, others, "it.wasm"):
        for text, want in of.items():
            with tempfile.TemporaryDirectory() as where:
                files = written([*first, ("text", text + "\n")], where)
                got = subprocess.run([program, "cc", "--name", "it", *options(False, paths), "-o", output, *files], cwd=where, stdin=subprocess.DEVNULL, capture_output=True, text=True)

                if (got.returncode, got.stderr) != (bool(want), want + "\n" if want else "") or got.stdout or Path(where, output).exists() == bool(want):
                    failed.append("---\n%s\n  as %s, want: %s\n  says, with status %d: %s" % (text, output, want, got.returncode, got.stderr))
                elif not want and output == "it.py":
                    ran = subprocess.run([sys.executable, "-B", "it.py"], cwd=where, stdin=subprocess.DEVNULL, capture_output=True, text=True)

                    if ran.returncode or ran.stdout or ran.stderr:
                        failed.append("---\n%s\n  running it.py: status %d: %s%s" % (text, ran.returncode, ran.stdout, ran.stderr))

    return failed


def fewer(compiled, seed):
    """How the compiler is no program when it is to do less; and how the seed,
    which looks at no style and has no wasm, does not make of it what the compiler
    does."""
    ((_, _, paths, texts),) = [of for of in ours(compiled) if of[0] == "shiton"]
    failed = []

    def run(where, *args):
        got = subprocess.run(args, cwd=where, stdin=subprocess.DEVNULL, capture_output=True, text=True)
        return got.returncode, got.stdout + got.stderr

    with tempfile.TemporaryDirectory() as where:
        files = written([*(path.read_text() for path in paths), *texts], where)

        def check(some):
            return some, run(where, compiled, "check", *(arg for flag in some for arg in ("--flag", flag)), *files)

        def make(output, *program):
            return run(where, *program, "cc", "--name", "shiton", "--flag", "to_go", "-o", output, *files)

        with ThreadPoolExecutor(PARTS) as pool:
            slow, fast = pool.submit(make, "seed.go", sys.executable, "-B", seed), pool.submit(make, "it.go", compiled)
            failed += ["--flag %s: status %d: %s" % (" --flag ".join(some), *got) for some, got in pool.map(check, (some for n in range(len(CAN) + 1) for some in itertools.combinations(CAN, n))) if got != (0, "")]
            ends = slow.result(), fast.result()

        failed += ["a shiton.go, status %d: %s" % end for end in ends if end != (0, "")] or differ(Path(where, "seed.go").read_text(), Path(where, "it.go").read_text(), "by the seed", "by the compiler")
        Path(where, "str_host").write_text("// sk:build go or python\n@intrinsic(\"str\")\nstruct Str\n")
        Path(where, "str_wasm").write_text("// sk:build not go and not python\n@intrinsic(\"fam\")\nstruct Fam<S, T>\nstruct StrHead:\n    count: usize\n@intrinsic(\"str\")\nstruct Str:\n    data: Fam<StrHead, u8>\n")
        Path(where, "loose").write_text("@entry\nfn startApp(args:[]Str)->i32 return 0\n")
        want = {"it.go": (0, ""), "it.py": (0, ""), "it.wasm": (1, "it.wasm: this compiler has no such output\n")}
        failed += ["the seed, -o %s: %d, %s" % (output, *got) for output, end in want.items() if (got := run(where, sys.executable, "-B", seed, "cc", "--name", "it", "-o", output, "str_host", "str_wasm", "loose")) != end]

    return failed


def alike(of_python, compiled, paths):
    """How the wasm the Python makes of a program is not that the Go does."""
    ((_, _, files, _),) = [of for of in ours(compiled) if of[0] == "run.sk"]

    with tempfile.TemporaryDirectory() as where:
        files = written([path.read_text() for path in files], where)

        def make(output, *program):
            got = subprocess.run([*program, "cc", "--name", "it", *options(False, paths), "-o", output, *files], cwd=where, stdin=subprocess.DEVNULL, capture_output=True, text=True)
            return ["%s of run.sk: status %d: %s" % (output, got.returncode, got.stdout + got.stderr)] if got.returncode or got.stdout + got.stderr else []

        with ThreadPoolExecutor(PARTS) as pool:
            ends = pool.submit(make, "python.wasm", sys.executable, "-B", of_python), pool.submit(make, "go.wasm", compiled)
            wrong = [said for end in ends for said in end.result()]

        return wrong or ["the wasm of run.sk as Python and as Go are two"] * (Path(where, "python.wasm").read_bytes() != Path(where, "go.wasm").read_bytes())


def itself(before, after):
    """How the Go of the compiler is another when it is made by itself."""
    return differ(Path(before).read_text(), Path(after).read_text(), before, after)


def differ(of, again, name, another_):
    return ["\n".join([*difflib.unified_diff(of.split("\n"), again.split("\n"), name, another_, lineterm="", n=0)][:40])] if of != again else []


def archives(compiled, of_python, seed, paths):
    """shiton ar and shiton cc with .a libraries: deterministic archives across
    Go and Python, style checks at ar time (not re-checked in cc), embedded
    assets inside .a, bundled C names (--c in ar), deduplication, default
    output stem --name, and corrupt/invalid archive errors."""
    failed = []
    core = sorted((ROOT / "lib" / "sk").glob("*.sk"))

    def run(where, *args):
        got = subprocess.run(args, cwd=where, stdin=subprocess.DEVNULL, capture_output=True, text=True)
        return got.returncode, got.stdout, got.stderr

    with tempfile.TemporaryDirectory() as where:
        w = Path(where)
        # 1. ar in Go and Python produces byte-identical libsk.a; ar -t lists entries.
        r1 = run(where, compiled, "ar", "-o", "libsk_go.a", *(str(p) for p in core))
        r2 = run(where, sys.executable, "-B", of_python, "ar", "-o", "libsk_py.a", *(str(p) for p in reversed(core)))

        if r1 != (0, "", "") or r2 != (0, "", ""):
            return ["ar libsk.a failed: go=%r py=%r" % (r1, r2)]

        if (w / "libsk_go.a").read_bytes() != (w / "libsk_py.a").read_bytes():
            failed.append("libsk.a differs between Go and Python (or input order)")

        listed = run(where, compiled, "ar", "-t", "libsk_go.a")

        if listed[0] or listed[2] or "src\tio.sk\n" not in listed[1]:
            failed.append("ar -t libsk.a unexpected: %r" % (listed,))

        # 2. Bundle kernel.json into libkernel.a and compare cc output vs raw files + --c.
        rk = run(where, compiled, "ar", "-o", "libkernel.a", "--c", paths[0])

        if rk != (0, "", ""):
            return ["ar libkernel.a failed: %r" % (rk,)]

        app = w / "app.sk"
        app.write_text("@entry\nfn main(args: []Str) -> i32:\n    _ = args\n\n    return 0\n")
        c_ar = run(where, compiled, "cc", "-o", "app.wasm", "libkernel.a", "libsk_go.a", "libsk_go.a", "app.sk")
        c_raw = run(where, compiled, "cc", "-o", "raw.wasm", "--name", "app", "--c", paths[0], *(str(p) for p in core), "app.sk")

        if c_ar != (0, "", "") or c_raw != (0, "", ""):
            failed.append("cc with .a failed: ar=%r raw=%r" % (c_ar, c_raw))
        elif (w / "app.wasm").read_bytes() != (w / "raw.wasm").read_bytes():
            failed.append("cc wasm with libkernel.a + libsk.a differs from raw sources")

        # 3. Embedded asset inside .a works even after original files are deleted.
        sub = w / "sub"
        sub.mkdir()
        (sub / "blob.bin").write_bytes(b"hello-ar")
        (sub / "mod.sk").write_text("const BLOB = embed(\"blob.bin\")\n\nfn blobSize() -> usize return BLOB.size()\n")
        ra = run(where, compiled, "ar", "-o", "libmod.a", "sub/mod.sk", "sub/blob.bin")

        if ra != (0, "", ""):
            failed.append("ar libmod.a failed: %r" % (ra,))

        shutil.rmtree(sub)
        use_mod = w / "use_mod.sk"
        use_mod.write_text("@entry\nfn main(args: []Str) -> i32:\n    _ = args\n\n    return i32(blobSize() - 8)\n")
        cm = run(where, compiled, "cc", "-o", "use_mod.py", "libsk_go.a", "libmod.a", "use_mod.sk")

        if cm != (0, "", ""):
            failed.append("cc with asset .a failed: %r" % (cm,))
        else:
            rm = run(where, sys.executable, "-B", "use_mod.py")

            if rm != (0, "", ""):
                failed.append("running use_mod.py failed: %r" % (rm,))

        # 4. ar enforces style on .sk files; cc does not re-check style inside .a.
        bad = w / "bad.sk"
        bad.write_text("fn looseHelper() -> u32 return 1  + 2\n")
        rb = run(where, compiled, "ar", "-o", "bad.a", "bad.sk")

        if rb[0] != 1 or "shiton fmt writes it" not in rb[2] or (w / "bad.a").exists():
            failed.append("ar should reject unstyled .sk: %r" % (rb,))

        # Seed (built without style) can pack bad.sk; full compiler cc accepts it in .a.
        rs = run(where, sys.executable, "-B", seed, "ar", "-o", "loose.a", "bad.sk")
        caller = w / "caller.sk"
        caller.write_text("@entry\nfn main(args: []Str) -> i32:\n    _ = args\n\n    return i32(looseHelper() - 3)\n")
        cc_loose = run(where, compiled, "cc", "-o", "caller.py", "libsk_go.a", "loose.a", "caller.sk")

        if rs != (0, "", "") or cc_loose != (0, "", ""):
            failed.append("cc should not re-check style inside .a: seed=%r cc=%r" % (rs, cc_loose))

        # 5. Error handling: bad magic, missing -o in cc, duplicate entry in ar.
        (w / "corrupt.a").write_bytes(b"NOPE12345678")
        rc = run(where, compiled, "cc", "-o", "x.py", "corrupt.a")

        if rc[0] != 1 or "not a shiton archive" not in rc[2]:
            failed.append("cc corrupt.a unexpected: %r" % (rc,))

        rno = run(where, compiled, "cc", "app.sk")

        if rno[0] != 1 or "missing -o OUT" not in rno[2]:
            failed.append("cc without -o unexpected: %r" % (rno,))

        rdup = run(where, compiled, "ar", "-o", "dup.a", "app.sk", "./app.sk")

        if rdup[0] != 1 or "duplicate archive entry" not in rdup[2]:
            failed.append("ar duplicate entry unexpected: %r" % (rdup,))

    return failed


def main():
    if len(sys.argv) != 9:
        raise SystemExit(__doc__)

    of_python, seed, compiled, before, after, run, *paths = map(os.path.abspath, sys.argv[1:])
    all_ = list(programs(compiled))

    with ProcessPoolExecutor(PARTS, initializer=begin, initargs=(of_python, compiled, paths)) as pool:
        ends = pool.map(differs, all_)
        failed = [*itself(before, after), *of_c(), *made(compiled, paths), *alike(of_python, compiled, paths), *fewer(compiled, seed), *archives(compiled, of_python, seed, paths)]
        failed += [said for case, end in zip(test_sk.RUNS.values(), test_sk.here(test_sk.RUNS, run)) if (said := test_sk.unlike(*case, *end))]
        texts, wrong = styles([sys.executable, "-B", of_python], compiled)
        failed += [*wrong, *(text for text in ends if text)]

    print("\n".join(failed[:400]), end="\n" * bool(failed))
    print("%d texts, %d programs and %d runs, the same as Python and as Go: %s" % (texts, len(all_), len(test_sk.RUNS), "%d failed" % len(failed) if failed else "OK"))
    sys.exit(bool(failed))


if __name__ == "__main__":
    main()
