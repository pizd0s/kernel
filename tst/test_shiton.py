#!/usr/bin/env python3
"""The compiler written in Shiton, bin/shiton, against the one it begins from,
bin/sk: what the two make of the same files is the same, and so are the errors.

    test_shiton.py <shiton.py>
"""
import difflib
import os
import random
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "bin" / "sk"), str(ROOT / "tst")]

import style  # noqa: E402
import test_sk  # noqa: E402
from source import Error  # noqa: E402

PARTS = 8
# What a line is of: strings, which stay as they are, and a comment after it.
WORDS = re.compile(r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'|//.*|[ ]|[^ "\'/]+|/')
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

    got = subprocess.run([sys.executable, "-B", program, "--style", *(path.name for path in paths)], cwd=where, stdin=subprocess.DEVNULL, capture_output=True, text=True)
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


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)

    files = [path.read_text() for path in sorted([*ROOT.glob("*/**/*.sk")]) if ".build" not in path.parts]
    texts = [*TEXTS, *(text % ("n" * count) for text in WIDE for count in range(44, 80)), *files, *(text for text, _ in test_sk.STYLE), *test_sk.WRONG, *test_sk.WRONG_GC]
    texts += [spoiled(text, seed) for seed, text in enumerate(files)]
    # The large ones are not all in one part.
    texts.sort(key=len, reverse=True)

    with tempfile.TemporaryDirectory() as where, ThreadPoolExecutor(PARTS) as pool:
        for i in range(PARTS):
            os.mkdir("%s/%d" % (where, i))

        failed = [text for of in pool.map(lambda i: ran(sys.argv[1], texts[i::PARTS], Path(where, str(i))), range(PARTS)) for text in of]

    print("\n".join(failed[:400]), end="\n" * bool(failed))
    print("%d texts, as bin/sk has them: %s" % (len(texts), "%d failed" % len(failed) if failed else "OK"))
    sys.exit(bool(failed))


if __name__ == "__main__":
    main()
