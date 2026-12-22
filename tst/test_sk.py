#!/usr/bin/env python3
"""The compiler of .sk, bin/sk: what it does not let a program say, and in
which words; the style it wants a file in; and what a program of tst/sk does
when it runs, the ends of it the language has among that.

    test_sk.py <vm> <rootfs> <runtime>
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "bin" / "sk"))

import check  # noqa: E402
import cpp  # noqa: E402
import sk  # noqa: E402
import style  # noqa: E402
import system  # noqa: E402
from source import Error  # noqa: E402
from syntax import Parser  # noqa: E402

COMMON = """
struct Node:
    number: u64
    text: Buffer
    parent: Ref<Node>

struct View:
    of: *Node
    name: []u8

fn node(number: u64) -> *mut Node:
    return new Node:
        number = number

fn fails(n: u32) throws -> u32:
    if n > 3:
        throw 22
    return n

fn find(n: *Node) -> ?*Node:
    if n.number == 0:
        return null
    return n

@export_c(main)
fn main(args: []cstr) -> i32:
    return i32(args.count)
"""

# What a program says, and what the compiler says of it.
WRONG = {
    # Numbers.
    "fn f(a: u64) -> u32:\n    return a": "this is a u64, and a u32 is needed: say u32(...)",
    "fn f(a: i32, b: u32) -> bool:\n    return a < b": "an i32 and a u32: neither has every value of the other",
    "fn f(a: i32, b: u32) -> i64:\n    return a + b": "an i32 and a u32: neither has every value of the other",
    "fn f() -> u8:\n    return 256": "256 is no u8",
    "fn f() -> u32:\n    return u32(-1)": "-1 is no u32",
    "const Big: u32 = 1 << 32": "4294967296 is no u32",
    "fn f(a: u32) -> u32:\n    return a << 32": "a shift by 32 of a u32",
    "fn f(a: u32) -> u32:\n    return a / 0": "a division by 0",
    "fn f(a: u32) -> u32:\n    return -a": "a u32 has no sign",
    "fn f(a: u32) -> u32:\n    return a + true": "this is of numbers, not of a bool",
    "fn f(a: u32) -> bool:\n    return a > 300u8": "300 is no u8",
    "fn f(a: u32) -> bool:\n    return a < 2 < 3": "a comparison of a comparison",
    "const Mode = 0777": "a number of base 8 is written in hex: 0x1ff",
    # Names.
    "fn f():\n    cuont = 1": "cuont is never read",
    "fn f(n: *mut Node):\n    v = new Node\n    v.number = 1": None,
    "fn f():\n    n: Node\n    n.number = 1": "n is never read",
    "fn f() -> u32:\n    return nothing": "nothing is named nothing",
    "fn f(a: u32):\n    a: u32 = 1": "a is there already",
    "var x: u32\n\nfn f(x: u32):\n    return": "x is a global's name",
    "var b: Ref<Node>\n\nfn f() -> u32:\n    return min(1u32, 2)": None,
    "const a = 1\n\nfn f(b: u32) -> u32:\n    a = b + 1\n    return a": None,
    "struct Node:\n    a: u32": "Node is there already",
    "fn number(n: *Node) -> u32:\n    return 1": "number is a field of Node: x.number would be two things",
    "fn f():\n    return\n    node(1)": "nothing comes here",
    "fn f() -> u32:\n    if main([\"a\"].all()) == 1:\n        return 1": "",
    "fn f(a: u32) -> u32:\n    if a:\n        return 1": "f ends without the u32 it gives",
    "fn f():\n    3 + 4": "this says nothing by itself",
    "fn f():\n    block done:\n        node(1)": "no break is of done",
    "fn f(a: u32):\n    if a if a > 2:\n        node(1)\n    else:\n        node(2)": "an else after headers in a row: of which?",
    # What may be none, and what throws.
    "fn f(n: *Node) -> u64:\n    return n.find().number": "this is a ?*Node, which may be none: if x = ..., or an else",
    "fn f(n: *Node) -> *Node:\n    return n.find()": "this is a ?*Node, which may be none, and a *Node is needed",
    "fn f(n: *Node) -> bool:\n    if n:\n        return true\n    return false": "a condition is a bool, a number or what may be none, not a *Node",
    "fn f(n: *mut Node):\n    p = n.parent.get() else:\n        node(1)\n    p.number = 1": "this else goes on, and there is no p then",
    "fn f() -> u32:\n    return fails(1)": "fails throws, and f does not say so: an else takes the error",
    "fn f():\n    throw 1": "f does not say it throws",
    "fn f(n: *Node):\n    m = n.find() else e:\n        return\n    node(m.number + u64(e))": "null says nothing of why it is",
    "fn f():\n    node(1) else:\n        return": "this neither throws nor may be none: there is no else",
    # Pointers are not kept.
    "struct Kept:\n    at: *Node\n\nvar kept: Kept": "a global keeps no pointer: Kept.at is *Node",
    "var kept: ?*Node": "a global keeps no pointer: *Node is one",
    "struct Many:\n    all: Vec<View>": "a Vec keeps no View: a pointer is a parameter's or a local's, and View.of is *Node",
    "fn f(v: *mut Vec<*Node>):\n    return": "a Vec keeps no *Node",
    "fn f(n: *Node):\n    v = new View:\n        of = n\n    v.of = n": "new makes no View, which would be kept: View.of is *Node",
    "fn f(v: *mut View, n: *Node):\n    v.of = n": "a pointer kept behind a pointer: it is one that n was given with",
    "fn f() -> *u32:\n    x: u32 = 1\n    return &x": "a pointer returned: it may be to x, which ends before that",
    "fn f() -> *u32:\n    x: u32 = 1\n    p = &x\n    return p": "a pointer returned: it may be to x",
    "fn g(p: *u32) -> *u32:\n    return p\n\nfn f() -> *u32:\n    x: u32 = 1\n    return g(&x)": "a pointer returned: it may be to x",
    "fn f() -> []u8:\n    b: Buffer\n    return b.all()": "a pointer returned: it may be to b",
    "fn f() -> View:\n    a: [4]u8\n    n = node(1)\n    return View:\n        of = n\n        name = a.part(0, 2)": "a pointer returned: it may be to a",
    "fn f(n: *Node) -> *Node:\n    p = n\n    loop:\n        x: Ref<Node>\n        if x.empty():\n            return p\n        q: [1]u32\n        r = &q\n        if (*r)[0]:\n            return p": None,
    "fn f(a: *u32) -> u32:\n    p = a\n    if a[0]:\n        return 1\n    return *p": "a *T is to one T",
    "fn f(a: *u32) -> u32:\n    p = a\n    if *a:\n        x: u32 = 1\n        p = &x\n    return *p": "a pointer in p: it may be to x, which ends before that",
    "fn f() -> u32:\n    x: u32 = 1\n    tail g(&x)\n\nfn g(p: *u32) -> u32:\n    return *p": "a pointer given to a tail call: it may be to x",
    "fn f(a: *mut ?*u32, b: *mut ?*u32):\n    swap(a, b)": "swap would keep a ?*u32",
    # What is not to be changed.
    "fn f(n: *Node):\n    n.number = 1": "what is behind a *T, with no mut, is not to be changed",
    "fn f(n: *Node):\n    n.text.clear()": "clear changes what it is of, and this is not to be changed",
    "fn f():\n    for i in 0..3:\n        i = 2": "i is not to be changed",
    "const three = [3]u32:\n    [0] = 1\n\nfn f():\n    three[0] = 2": "three is not to be changed",
    "fn f():\n    find(node(1)) = null": "this is no place to put a value in",
    # Owners, and what new makes.
    "fn f(n: *mut Node):\n    b = n.text\n    b.clear()": "a Vec<u8> is not copied: say where it is, &x, or take it from there, take(&x)",
    "fn f(b: Buffer):\n    return": "a Vec<u8> is not copied: a parameter is a pointer to it",
    "struct Many:\n    all: Vec<Buffer>": "a Vec destroys none of what is in it",
    "fn f():\n    n: Node\n    n.text.clear()": "a Node is made by new, and a ref may be of it: there is no value of it, only a *Node",
    "struct Other:\n    a: u32\n\nfn f(o: *mut Other) -> Ref<Other>:\n    return ref(o)": "a ref is of what new makes, and nothing makes an Other so",
    "fn f(a: *mut Vec<Ref<Node>>, n: *mut Node):\n    a.pushBack(n)": "",
    "struct Tree:\n    left: Tree": "a Tree has a Tree in it, which has no end",
    "struct A:\n    b: B\n\nstruct B:\n    a: [2]A": "which has no end",
    "struct Other:\n    a: u32\n\nfn destroy(o: *mut Other) throws:\n    throw i32(o.a)": "destroy gives nothing and throws nothing",
    "fn g() -> Buffer:\n    b: Buffer\n    return take(&b)\n\nfn f() -> usize:\n    return g().all().count": "",
    # Calls.
    "fn f(a: u32):\n    return\n\nfn f(a: u64):\n    return\n\nfn g():\n    f(0)": "each of these takes (a number), and none is of less than the others",
    "fn f(a: u32):\n    return\n\nfn f(b: u32):\n    return": "f(b: u32) is there already",
    "fn f(a: u64):\n    return\n\nfn g(a: u32):\n    f(a)": "this is a u32, and a u64 is needed: say u64(...), by f(a: u64)",
    "fn f(a: *T, b: T):\n    return\n\nfn f(a: T, b: *T):\n    return\n\nfn g(a: *u32):\n    f(a, a)": "none of these takes",
    "fn f():\n    node(1, 2)": "node takes 1, not 2",
    "fn f():\n    node(1).nothing()": "no function is named nothing",
    "fn f():\n    view = View(node(1))\n    node(view.of.number)": "View has 2 fields, not 1",
    "fn f(n: *Node) -> u32:\n    return n.nothing": "a Node has no nothing",
    # What a function yields.
    "fn g(n: u32) -> u32:\n    yield n\n\nfn f() -> u32:\n    return g(1)": "g yields: it is what a for goes through",
    "fn g(n: u32) -> u32:\n    yield n\n\nfn f():\n    g(1)": "g yields: it is what a for goes through",
    "fn g(n: u32) -> u32:\n    yield n\n\nfn f():\n    h = g\n    h(1)": "g yields: it is what a for goes through",
    "fn g(n: u32) -> u32:\n    yield n\n\nfn f():\n    h: fn(n: u32) -> u32 = g\n    h(1)": "is needed",
    "fn g(n: u32):\n    yield n": "g says what it yields: fn g(...) -> T",
    "fn g(n: u32) -> u32:\n    yield n\n    return n": "g yields what it gives: its return has no value",
    "fn g(n: u32) -> u32:\n    if n:\n        return\n    yield n": None,
    "fn g(n: u32) -> u8:\n    yield n": "this is a u32, and a u8 is needed",
    "fn g(n: u32) -> *u32:\n    x = n\n    yield &x": "a pointer yielded: it may be to x, which ends before that",
    "fn g(n: *Node) -> *Node:\n    yield n\n\nfn f(n: *Node) -> *Node:\n    for x in g(n):\n        return x\n    return n": None,
    "fn g(p: *u32) -> *u32:\n    yield p\n\nfn f(n: *u32) -> *u32:\n    y: u32 = 1\n    for x in g(&y):\n        return x\n    return n": "a pointer returned: it may be to y",
    "fn g(n: u32) -> u32:\n    yield n\n    tail fails(n)": "g yields: no call is the last",
    "fn g(n: u32) -> u32:\n    yield n\n\nfn f(n: u32) -> u32:\n    for x in g(n):\n        tail f(x)\n    return n": "no call is the last",
    "fn g(n: u32) throws -> u32:\n    yield fails(n)\n\nfn f():\n    for x in g(1):\n        node(x + 1)": "g throws, and f does not say so",
    "fn g(n: u32) -> u32:\n    yield n\n\nfn f():\n    for a, b in g(1):\n        node(a + b)": "g yields a u32, not 2 values",
    "fn f():\n    for a, b in 0..3:\n        node(1)": "a range gives one number at a time",
    "fn f():\n    for a in 7:\n        node(1)": "a for goes through numbers, low..high, what a function yields, or what has an each(): not a number",
    "fn f(n: *Node):\n    for a in n:\n        node(1)": "",
    "fn f(v: *Vec<u32>):\n    for x in v:\n        x += 1": "x is not to be changed",
    "fn f(v: *Vec<u32>):\n    for x in v:\n        node(1)": "x is never read",
    "fn f(n: *Node):\n    for b in [n.text]:\n        node(b.size())": "",
    # A list of them.
    "fn f(v: *Vec<u32>) -> Vec<u32>:\n    return [x * 2 for x in v if x > 1]": None,
    "fn f(v: *Vec<u32>) -> Vec<u8>:\n    return [x for x in v]": "this is a u32, and a u8 is needed",
    "fn f(n: *Node):\n    v = [n for i in 0..3 if i]\n    node(v.size())": "a Vec keeps no *Node",
    "fn f(n: *Node):\n    v = [n.text for i in 0..3 if i]\n    node(v.size())": "a Vec<u8> is not copied",
    "fn f() -> Vec<u32>:\n    return [fails(i) for i in 0..3]": "fails throws, and f does not say so",
    "fn f() -> Vec<u32>:\n    return [i for i in 0..3, 4]": "a list goes on with a for or an if, or ends",
    # A value and its parts.
    "const a = [2]u32:\n    [2] = 1": "which of the 2 is this?",
    "const a = [2]u32:\n    [1] = 1\n    [1] = 2": "[1] is said twice",
    "fn f(a: u32) -> [2]u32:\n    return {1, 2}": "a value has no braces: T(a, b), or T: and its fields under it",
    "fn f(a: [2]u32) -> u32:\n    return a[2]": "2 of 2",
    "const a: u32 = b\n\nconst b: u32 = a": "is given a value that is of itself",
    # A line.
    "# old": "a comment begins with //",
    "fn f():\n\treturn": "a tab: a line is indented by spaces",
    "fn f(\n    a: u32, // one\n    b: u32\n):\n    return": "a comment within brackets",
}

# What a file has, and what the style makes of it.
STYLE = [
    ("""struct T:
    a: u32 // one
    bb: Buffer
    // between
    longName: []u8 // two
    c: u32

    after: u64 // three
    x: bool
    yy: bool // four
""", """struct T:
    a:  u32 // one
    bb: Buffer
    // between
    longName: []u8 // two
    c:        u32

    after: u64 // three
    x:     bool
    yy:    bool // four
"""),
    ("""const a=1
fn f(  a:u32,b :u32 )->u32 :
    x=a+b    //  x
    long = a*b // y
    if (a): return x
""", None),
    ("""const a=1
fn f(  a:u32,b :u32 )->u32 :
    x=a+b    //  x
    long = a*b // y
    if (a):

        return x
    return long
fn g(first: *mut Node, second: []u8, third: *Header, fourth: u32) throws -> (u64, u64):
    while g(first, second, third, fourth) step i += 1 if first.what(second, third) == null if a:
        first.second(third, fourth).fifth(first.second, third.fourth, fifth, sixth)
        x = first and (second or third) and fourthOfTheNames(first, second) and b
        return x // a comment that is so long that it does not fit after what it is of, and not on one line
""", """const a = 1


fn f(a: u32, b: u32) -> u32:
    x = a + b    //  x
    long = a * b // y

    if a:
        return x

    return long


fn g(
    first: *mut Node,
    second: []u8,
    third: *Header,
    fourth: u32
) throws -> (u64, u64):
    while g(first, second, third, fourth) step i += 1:
        if first.what(second, third) == null:
            if a:
                first.second(third, fourth).fifth(
                    first.second,
                    third.fourth,
                    fifth,
                    sixth
                )
                x = (
                    first
                    and (second or third)
                    and fourthOfTheNames(first, second)
                    and b
                )
                // a comment that is so long that it does not fit after what it
                // is of, and not on one line
                return x
"""),
]

# The cases of tst/sk/runtime.sk: how it ends, and what it says then.
RUNS = [
    ("all that a program may do", 0, ""),
    ("a sum that does not fit", 134, "sk: a number does not fit"),
    ("a difference below 0", 134, "sk: a number does not fit"),
    ("a u32 of what is none", 134, "sk: a number does not fit"),
    ("an index past the end", 134, "sk: 3 of 3"),
    ("a part past the end", 134, "sk: 5 of 3"),
    ("a division by 0", 134, "sk: a division by 0"),
    ("a shift past the width", 134, "sk: a shift by more than there is"),
    ("a second delete", 134, "sk: deleted twice"),
    ("fatal", 1, "the words of it 7"),
]


def compiled(text):
    trees = []

    for path, source in ((sk.CORE, sk.CORE.read_text()), ("common", COMMON), ("wrong", text + "\n")):
        trees.append(Parser(str(path), source).file())

    return cpp.write(check.Program(trees), "wrong", [])


def rejections():
    failed = 0

    for text, want in WRONG.items():
        try:
            compiled(text)
            said = None
        except Error as error:
            said = str(error)

        if (said is None) != (want is None) or want and want not in said:
            failed += 1
            print("---\n%s\n  want: %s\n  said: %s" % (text, want, said))

    return failed


def styles():
    failed = 0

    for text, want in STYLE:
        try:
            got = style.styled("style", text)
        except Error:
            got = None

        if got != want:
            failed += 1
            print("---\n%s\n  want:\n%s\n  got:\n%s" % (text, want, got))

    return failed


def runs(vm, rootfs, program):
    failed = 0
    module = Path(program).read_bytes()
    results = system.run(vm, rootfs, [("runtime", module, [str(i)], b"") for i in range(len(RUNS))])

    for (name, status, says), (got, out, err) in zip(RUNS, results):
        first = err.decode().splitlines()[0] if err else ""

        if (got, first) != (status, says) or out:
            failed += 1
            print("%s: status %d, not %d: %r, not %r\n%s" % (name, got, status, first, says, err.decode()))

    return failed


def main():
    failed = rejections() + styles()

    if len(sys.argv) > 1:
        failed += runs(*sys.argv[1:])

    print("%d wrong programs, %d styles, %d runs: %s" % (len(WRONG), len(STYLE), len(RUNS) if len(sys.argv) > 1 else 0, "%d failed" % failed if failed else "OK"))
    sys.exit(bool(failed))


if __name__ == "__main__":
    main()
