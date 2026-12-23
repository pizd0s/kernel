#!/usr/bin/env python3
"""The compiler of .sk, bin/sk: what it does not let a program say, and in
which words; the style it wants a file in; and what a program of tst/sk does
when it runs, the ends of it the language has among that; so too of a program
with a GC, in the system and as Python here, and of the unions bin/sk/unions.py
writes for one; and what bin/sk/c.py says of a header of C's.

    test_sk.py <vm> <rootfs> <runtime> <gc> <gc.py> <names.json of libc> <names.json of tst/sk/c>
"""
import difflib
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "bin" / "sk"))

import check  # noqa: E402
import cpp  # noqa: E402
import python  # noqa: E402
import style  # noqa: E402
import system  # noqa: E402
from names import Names  # noqa: E402
from source import Error  # noqa: E402
from syntax import Parser  # noqa: E402

LIBRARY = Path(__file__).resolve().parent.parent / "lib" / "sk"
CORE = [LIBRARY / "core.sk", LIBRARY / "memory.sk"]
CORE_GC = [LIBRARY / "core.sk", LIBRARY / "gc" / "memory.sk", LIBRARY / "gc" / "map.sk"]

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
    # Zeros are no *T.
    "fn f() -> u32:\n    p: *u32\n    return *p": "p is given no value: there is no *u32 of zeros, *u32 is one",
    "fn f() -> usize:\n    v: View\n    return v.name.count": "v is given no value: there is no View of zeros, View.of is *Node",
    "fn f() -> usize:\n    v = View:\n        name = \"a\".bytesOf()\n    return v.name.count": "of is not said: there is no *Node of zeros, *Node is one",
    "fn f(n: *Node) -> usize:\n    v = View:\n        of = n\n    return v.name.count": None,
    "fn f(n: *Node) -> u64:\n    all = [2]*Node:\n        [1] = n\n    return all[0].number": "[0] is not said: there is no *Node of zeros",
    "fn f():\n    call: fn()\n    call()": "call is given no value: there is no fn() of zeros, fn() is one",
    "struct Two:\n    a: *u32\n    b: *u32\n\nfn construct(t: *mut Two, x: *u32):\n    t.a = x\n    t.b = x\n\nfn f(x: *u32) -> u32:\n    return *Two(x).a": None,
    "struct Two:\n    a: *u32\n    b: *u32\n\nfn construct(t: *mut Two, x: *u32):\n    t.a = x\n\nfn f(x: *u32) -> u32:\n    return *Two(x).a": "this construct never says t.b, which there are no zeros of: Two.a is *u32",
    "struct Two:\n    a: *u32\n    b: *u32\n\nfn construct(t: *mut Two, x: *u32):\n    t.a = x\n    t.b = t.a\n\nfn f(x: *u32) -> u32:\n    return *Two(x).a": "t.b is said before this: it is of zeros",
    "struct One:\n    a: *u32\n\nfn construct(o: *mut One, x: *u32):\n    if *x:\n        o.a = x\n    else:\n        return\n\nfn f(x: *u32) -> u32:\n    return *One(x).a": "o.a is said before this: it is of zeros",
    "struct One:\n    a: *u32\n\nfn construct(o: *mut One, x: *u32):\n    if *x:\n        return\n    o.a = x\n\nfn f(x: *u32) -> u32:\n    return *One(x).a": "o.a is said before this: it is of zeros",
    "struct One:\n    a: *u32\n\nfn destroy(o: *mut One):\n    node(u64(*o.a))\n\nfn construct(o: *mut One, x: *u32) throws:\n    o.a = x\n\nfn f(x: *u32) throws -> u32:\n    one = One(x)\n    return *one.a": "a construct of an One throws nothing: what is half made would end, and a is none yet",
    # Pointers are not kept.
    "struct Kept:\n    at: *Node\n\nvar kept: Kept": "a global keeps no pointer: Kept.at is *Node",
    "var kept: ?*Node": "a global keeps no pointer: *Node is one",
    "var names: [2]cstr": "a global keeps no pointer: cstr is one",
    "const names: [2]cstr = [\"a\", \"b\"]\n\nfn f(i: u32) -> cstr:\n    return names[i]": None,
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
    "struct List<T>:\n    items: Vec<Ref<T>>\n\nstruct End<T>:\n    of: T\n\nstruct Thing:\n    ends: List<End<Of>>\n\nstruct Of:\n    thing: Ref<Thing>\n\nvar ends: List<End<Of>>\n\nfn f() -> usize:\n    return ends.items.size()": None,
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
    "fn g(n: u32) -> u32:\n    yield n\n\nfn f() -> u32:\n    return g(1)": "this is an Iter<u32>, and a u32 is needed",
    "fn g(n: u32) -> u32:\n    yield n\n\nfn f():\n    g(1)": "this says nothing by itself",
    "fn g(n: u32) -> u32:\n    yield n\n\nfn f():\n    h = g\n    h(1)": "g yields: it is what a for goes through",
    "fn g(n: u32) -> u32:\n    yield n\n\nfn f():\n    h: fn(n: u32) -> u32 = g\n    h(1)": "is needed",
    "fn g(n: u32):\n    yield n": "g says what it yields: fn g(...) -> T",
    "fn g(n: u32) -> u32:\n    yield n\n    return n": "g yields what it gives: its return has no value",
    "fn g(n: u32) -> u32:\n    if n:\n        return\n    yield n": None,
    "fn g(n: u32) -> u8:\n    yield n": "this is a u32, and a u8 is needed",
    "fn g(n: u32) -> *u32:\n    x = n\n    yield &x\n\nfn f() -> u32:\n    for x in g(1):\n        y = x\n        return *y\n    return 0": None,
    "struct Own:\n    n: u32\n    v: Buffer\n\nfn own(n: u32) -> *mut Own:\n    o: Own\n    o.n = n\n    yield &o\n\nfn f() -> usize:\n    v: Buffer\n    for o in own(1):\n        v = take(&o.v)\n    w = Vec(o.n for o in own(1))\n    return v.size() + w.size()": None,
    "struct Own:\n    n: u32\n    v: Buffer\n\nfn own(n: u32) -> *mut Own:\n    o: Own\n    o.n = n\n    yield &o\n\nfn f(q: *mut Own) -> *mut Own:\n    for o in own(1):\n        return o\n    return q": "a pointer returned: it may be to what own has for this turn of the for",
    "struct Own:\n    n: u32\n    v: Buffer\n\nfn own(n: u32) -> *mut Own:\n    o: Own\n    o.n = n\n    yield &o\n\nfn f(q: *u32) -> u32:\n    x = q\n    for o in own(1):\n        x = &o.n\n    return *x": "a pointer in x: it may be to what own has for this turn of the for",
    "struct Own:\n    n: u32\n    v: Buffer\n\nfn own(n: u32) -> *mut Own:\n    o: Own\n    o.n = n\n    yield &o\n\nfn on(n: u32) -> *mut Own:\n    for o in own(n):\n        yield o\n\nfn f(q: *mut Own) -> *mut Own:\n    for o in on(1):\n        return o\n    return q": "it may be to what on has for this turn of the for",
    "struct Own:\n    n: u32\n    v: Buffer\n\nfn own(n: u32) -> *mut Own:\n    o: Own\n    o.n = n\n    yield &o\n\nfn f(q: *mut Own) -> *mut Own:\n    for o in (o for o in own(1)):\n        return o\n    return q": "it may be to what own has for this turn of the for",
    "struct Own:\n    n: u32\n    v: Buffer\n\nfn own(n: u32) -> *mut Own:\n    o: Own\n    o.n = n\n    yield &o\n\nfn first(i: Iter<*mut Own>, q: *mut Own) -> *mut Own:\n    for o in i:\n        return o\n    return q\n\nfn f(q: *mut Own) -> *mut Own:\n    return first(own(1), q)": "a pointer in an Iter<*mut Own>: it may be to what own has for this turn of the for",

    # What new makes is no local, and a pointer to it is to none.
    "struct Made:\n    n: u32\n\nfn made(p: *u32) -> *mut Made:\n    m = new Made:\n        n = *p\n    return m\n\nfn f() -> *mut Made:\n    n: u32 = 1\n    return made(&n)": None,
    "struct Made:\n    n: u32\n\nfn made(p: *u32) -> (*mut Made, u32):\n    m = new Made:\n        n = *p\n    return (m, 1u32)\n\nfn f() -> (*mut Made, u32):\n    n: u32 = 1\n    return made(&n)": None,
    "struct Made:\n    n: u32\n\nfn made(p: *u32) -> (*mut Made, *u32):\n    m = new Made:\n        n = *p\n    return (m, p)\n\nfn f() -> (*mut Made, *u32):\n    n: u32 = 1\n    return made(&n)": "a pointer returned: it may be to n, which ends before that",
    "struct Made:\n    n: u32\n\nfn made(p: *mut Made) -> *mut Made:\n    return p\n\nfn f() -> *mut Made:\n    m: Made\n    return made(&m)": "a pointer returned: it may be to m, which ends before that",
    "fn g(n: *Node) -> *Node:\n    yield n\n\nfn f(n: *Node) -> *Node:\n    for x in g(n):\n        return x\n    return n": None,
    "fn g(p: *u32) -> *u32:\n    yield p\n\nfn f(n: *u32) -> *u32:\n    y: u32 = 1\n    for x in g(&y):\n        return x\n    return n": "a pointer returned: it may be to y",
    "fn g(n: u32) -> u32:\n    yield n\n    tail fails(n)": "g yields: no call is the last",
    "fn g(n: u32) -> u32:\n    yield n\n\nfn f(n: u32) -> u32:\n    for x in g(n):\n        tail f(x)\n    return n": "no call is the last",
    "fn g(n: u32) throws -> u32:\n    yield fails(n)\n\nfn f():\n    for x in g(1):\n        node(x + 1)": "g throws, and f does not say so",
    "fn g(n: u32) -> u32:\n    yield n\n\nfn f():\n    for a, b in g(1):\n        node(a + b)": "a for is given a u32 here, not 2 values",
    "fn f():\n    for a, b in 0..3:\n        node(1)": "a range gives one number at a time",
    "fn f():\n    for a in 7:\n        node(1)": "a for goes through numbers, low..high, what a function yields, or what has an each(): not a number",
    "fn f(n: *Node):\n    for a in n:\n        node(1)": "",
    "fn f(v: *Vec<u32>):\n    for x in v:\n        x += 1": "x is not to be changed",
    "fn f(v: *Vec<u32>):\n    for x in v:\n        node(1)": "x is never read",
    "fn f(n: *Node):\n    for b in [n.text]:\n        node(b.size())": "",
    # A list of them.
    "fn f(v: *Vec<u32>) -> Vec<u32>:\n    return Vec(x * 2 for x in v if x > 1)": None,
    "fn f(v: *Vec<u32>) -> Vec<u8>:\n    return Vec(x for x in v)": "this is a Vec<u32>, and a Vec<u8> is needed",
    "fn f(n: *Node):\n    v = Vec(n for i in 0..3 if i)\n    node(v.size())": "a Vec keeps no *Node",
    "fn f(n: *Node):\n    v = Vec(n.text for i in 0..3 if i)\n    node(v.size())": "a Vec<u8> is not copied",
    "fn f() -> Vec<u32>:\n    return Vec(fails(i) for i in 0..3)": "fails throws, and f does not say so",
    "fn f() -> Vec<u32>:\n    return Vec(i for i in 0..3, 4)": "what a for gives goes on with a for or an if, or ends",
    "fn f() -> Vec<u32>:\n    return [i for i in 0..3]": "Vec(x for x in y)",
    "fn total(items: Iter<u32>) -> u32:\n    n: u32 = 0\n    for x in items:\n        n += x\n    return n\n\nfn f() -> u32:\n    return total(4, i for i in 0..3)": "in brackets of its own",
    "fn total(items: Iter<u32>) -> u32:\n    n: u32 = 0\n    for x in items:\n        n += x\n    return n\n\nfn f(v: *Vec<u32>) -> u32:\n    return total(x + 1 for x in v)": None,
    "fn total(items: Iter<u32>) -> u32:\n    n: u32 = 0\n    for x in items:\n        n += x\n    return n\n\nfn f(v: *Vec<u32>) -> u32:\n    it = (x + 1 for x in v)\n    return total(it) + total(it)": None,
    "fn total(items: Iter<u32>) -> u32:\n    n: u32 = 0\n    for x in items:\n        n += x\n    return n\n\nfn f() -> u32:\n    return total(i for i in 0..3)": None,
    "fn total(items: Iter<u32>) -> u32:\n    n: u32 = 0\n    for x in items:\n        n += x\n    return n\n\nfn f() -> u32:\n    return total(1 for i in 0..3 if i)": None,
    "fn total(items: Iter<u32>) -> u32:\n    n: u32 = 0\n    for x in items:\n        n += x\n    return n\n\nfn g(n: u32) -> u32:\n    yield n\n\nfn f() -> u32:\n    return total(g(1))": None,
    "fn f() -> Iter<u32>:\n    return (i for i in 0..3u32)": "a function returned: it goes through what is of this block, which ends before that",
    "fn g(n: u32) -> u32:\n    yield n\n\nfn f() -> Iter<u32>:\n    return g(1)": "a function returned: it goes through what is of this block, which ends before that",
    "fn f(n: u32) -> u32:\n    it: ?Iter<u32>\n    if n:\n        it = (i for i in 0..n)\n    if of = it:\n        for x in of:\n            return x\n    return 0": "a function in it: it goes through what is of this block, which ends before that",
    "struct Kept:\n    it: Iter<u32>\n\nfn f(k: *mut Kept):\n    k.it = (i for i in 0..3u32)": "a function kept behind a pointer",
    "struct Kept:\n    it: Iter<u32>\n\nfn f() -> *mut Kept:\n    return new Kept(i for i in 0..3u32)": "a function kept in what new makes",
    "fn f(it: Iter<u32>) -> Iter<u32>:\n    return it": None,
    "fn f(p: *u32) -> *u32:\n    y: u32 = 1\n    for x in (q for i in 0..3 if i if q = find2(&y)):\n        return x\n    return p\n\nfn find2(p: *u32) -> ?*u32:\n    return p": "a pointer returned: it may be to y",
    "struct Box:\n    n: u32\n    m: u32\n\nfn f() -> Box:\n    return Box(1, 2)": None,
    "struct Box:\n    n: u32\n    m: u32\n\nfn f() -> Box:\n    return Box(1)": "Box has 2 fields, not 1",
    "struct Box:\n    n: u32\n    m: u32\n\nfn construct(b: *mut Box, n: u32):\n    b.n = n\n    b.m = n\n\nfn f() -> u32:\n    b = Box(1)\n    d = Box(1, 2)\n    return b.n + d.m": None,
    "struct Box:\n    n: u32\n    m: u32\n\nfn construct(b: *mut Box, n: u32):\n    b.n = n\n    b.m = n\n\nfn f() -> u32:\n    b = Box(1, 2, 3)\n    return b.n": "none of these takes (a number, a number, a number)\n    construct(b: *mut Box, n: u32)\n    Box(n: u32, m: u32)",
    "struct Box:\n    n: u32\n    m: u32\n\nfn construct(b: *mut Box, n: u32):\n    b.n = n\n\nfn f() -> u32:\n    b: Box = 1\n    return b.n": "a Box is needed",
    "struct Box:\n    n: u32\n    m: u32\n\nfn construct(b: *mut Box, n: u32) -> u32:\n    return n": "construct makes what is behind its first parameter",
    "struct Box:\n    n: u32\n    m: u32\n\nfn construct(b: *Box, n: u32):\n    node(n)": "construct makes what is behind its first parameter",
    "fn construct(b: *mut u32, n: u32):\n    *b = n": "construct makes what is behind its first parameter",
    "struct Box:\n    n: u32\n    m: u32\n\nfn construct(b: *mut Box, n: u32) throws:\n    b.n = fails(n)\n\nfn f() -> Box:\n    return Box(1)": "Box throws, and f does not say so",
    "struct Box:\n    n: u32\n    m: u32\n\nfn construct(b: *mut Box, n: u32) throws:\n    b.n = fails(n)\n\nfn f() throws -> *mut Box:\n    return new Box(1)": None,
    "fn f() -> u32:\n    v = Vec(1u32, 2u32)\n    return v[0]": "none of these takes (u32, u32)",
    "fn f() -> u32:\n    v: Vec<u32> = Vec([1, 2, 3u32])\n    return v[0]": None,
    "fn f() -> usize:\n    v = Vec([1, 2, 3])\n    return v.size()": None,
    "struct Seen:\n    of: *u32\n\nfn construct(s: *mut Seen, p: *u32):\n    s.of = p\n\nfn f(p: *u32) -> Seen:\n    return Seen(p)": None,
    "struct Seen:\n    of: *u32\n\nfn construct(s: *mut Seen, p: *u32):\n    s.of = p\n\nfn f() -> Seen:\n    y: u32 = 1\n    return Seen(&y)": "a pointer returned: it may be to y",
    "struct Seen:\n    of: *u32\n\nfn construct(s: *mut Seen, p: *u32):\n    y = *p\n    s.of = &y": "a pointer in what construct makes: it may be to y",
    "fn f(n: u32) -> ?u32:\n    if n > 3:\n        return null\n    return n": None,
    "fn f(n: ?u32) -> u32:\n    return n": "this is a ?u32, which may be none, and a u32 is needed",
    "fn f(n: ?u32) -> u32:\n    if x = n:\n        return x\n    return 0": None,
    "fn f(n: ?u32) -> u32:\n    x = n else:\n        return 0\n    return x": None,
    "fn f(n: ?void):\n    node(1)": "a ? is of what may be there: nothing is a void",
    "fn two(a: u32) throws -> (u32, u32):\n    if a == 0:\n        throw 5\n    return (a, a + 1)\n\nfn f(a: u32) -> u32:\n    x, y = two(a) else e:\n        return u32(e)\n    return x + y": None,
    "fn two(a: u32) throws -> (u32, u32):\n    return (a, a + 1)\n\nfn f(a: u32) -> u32:\n    x, y = two(a) else e:\n        node(u64(e))\n    return x + y": "this else goes on, and there is no x then",
    "fn two(a: u32) -> (u32, u32):\n    return (a, a + 1)\n\nfn f(a: u32) -> u32:\n    x, y = two(a) else:\n        return 0\n    return x + y": "this neither throws nor may be none: there is no else",
    "fn one(a: u32) throws -> u32:\n    return a\n\nfn f(a: u32) -> u32:\n    x: u32 = one(a) else:\n        return 0\n    return x": None,
    "type Pair<T> = (T, T)\n\nfn f(p: Pair<u32>) -> u32:\n    a, b = p\n    return a + b": None,
    "type Pair<T> = (T, T)\n\nfn f(p: Pair) -> u32:\n    a, b = p\n    return a + b": "Pair is of 1 types, not of 0",
    "fn id(it: Iter<T>) -> Iter<T>:\n    return it\n\nfn f() -> Iter<u32>:\n    return id(i for i in 0..3u32)": "a function returned: it goes through what is of this block",
    "fn f(v: *mut Vec<Iter<u32>>):\n    v.pushBack((i for i in 0..3u32))": "a function kept by pushBack: it goes through what is of this block",
    "fn f(v: *mut Vec<Iter<u32>>, it: Iter<u32>):\n    v.pushBack(it)": "a function kept by pushBack: it is one that it was given with",
    "fn f(a: *mut Iter<u32>):\n    b = (i for i in 0..3u32)\n    swap(a, &b)": "a function kept by swap",
    "var g: ?Iter<u32>\n\nfn f(it: Iter<u32>):\n    g = it": "is not kept past the call",
    "fn f(n: u32) -> Iter<u32>:\n    yield (i for i in 0..n)": "a function yielded: it goes through what is of this block",
    "fn total(items: Iter<u32>) -> u32:\n    n: u32 = 0\n    for x in items:\n        n += x\n    return n\n\nfn f(n: u32) -> u32:\n    if n == 0:\n        return 0\n    tail total(i for i in 0..n)": "a function given to a tail call",
    "struct Late:\n    it: Iter<u32>\n    n: u32\n\nfn destroy(d: *mut Late):\n    for x in d.it:\n        d.n += x\n\nfn f() -> u32:\n    d = Late((i for i in 0..9u32), 1)\n    return d.n": None,
    "struct Late:\n    it: Iter<u32>\n    n: u32\n\nfn destroy(d: *mut Late):\n    for x in d.it:\n        d.n += x\n\nfn f() throws -> u32:\n    d = Late((fails(i) for i in 0..9), 1)\n    return d.n": "a Late may call this as it ends, and it may throw",
    "struct Late:\n    it: Iter<u32>\n    n: u32\n\nfn destroy(d: *mut Late):\n    for x in d.it:\n        d.n += x\n\nfn f() throws -> u32:\n    d = Late((i for i in 0..9u32), 1)\n    d.it = (fails(i) for i in 0..9)\n    return d.n": "a Late may call this as it ends, and it may throw",
    "struct Late:\n    it: Iter<u32>\n    n: u32\n\nfn destroy(d: *mut Late):\n    for x in d.it:\n        d.n += x\n\nfn f(it: Iter<u32>) -> u32:\n    d = Late(it, 1)\n    return d.n": "a Late may call this as it ends, and it may throw",
    "fn one() -> ?u32:\n    return null\n\nfn f() -> usize:\n    v = Vec(iter(one))\n    return v.size()": None,
    "fn one(n: u32) -> ?u32:\n    return n\n\nfn f() -> usize:\n    v = Vec(iter(one))\n    return v.size()": "this is one, and a fn() -> ?T is needed",
    "type Aa<T> = (T, Aa<T>)": "Aa is of itself",
    "type Aa<T> = (T, U)": "no type is named U",
    "fn f(x: *?Buffer) -> ?Buffer:\n    return *x": "a ?Vec<u8> is not copied",
    "fn f(b: *mut Node) -> *mut Node:\n    return new Node(1)": "Node has 3 fields, not 1",
    "struct Held:\n    by: u32\n\nfn destroy(h: *mut Held):\n    h.by = 0\n\nfn f():\n    h = Held(1)": "h is never read",
    "struct Held:\n    by: u32\n\nfn destroy(h: *mut Held):\n    h.by = 0\n\nfn f():\n    _ = Held(1)\n    _ = Held(2)": None,
    "struct Held:\n    by: u32\n\nfn destroy(h: *mut Held):\n    h.by = 0\n\nfn f() -> u32:\n    _ = Held(1)\n    return _.by": "nothing is named _",
    "struct Held:\n    by: u32\n\nfn destroy(h: *mut Held):\n    h.by = 0\n\nfn f():\n    Held(1)": "this says nothing by itself",
    "fn f(b: *mut Node):\n    _ = b.text": "a Vec<u8> is not copied",
    "var _: u32": "_ is a local or a parameter nobody reads",
    "struct Pad:\n    _: u32": "_ is a local or a parameter nobody reads",
    "fn _():\n    node(1)": "_ is a local or a parameter nobody reads",
    "fn f(a: u32) -> u32:\n    if a return 1\n    else return 2": None,
    "fn f(a: u32) -> u32:\n    for i in 0..a if i > 3 return i\n    return 0": None,
    "fn f(a: u32, p: *mut u32):\n    if a block _ *p = 1": None,
    "fn f(a: u32) -> u32:\n    x = fails(a) else return 0\n    fails(a) else e return u32(e)\n    fails(a) else node(1)\n    return x": None,
    "fn f(a: u32) -> u32 return a": None,
    "fn f(a: u32):\n    if a node(1)": "':' is needed here, not 'node': what goes on from this begins with a word, as block _ is",
    "fn f(a: u32, p: *mut u32):\n    if a *p = 1": "':' is needed here, not '='",
    "fn f(a: u32) -> u32:\n    for i in 0..3 if i return i\n    else return a": "an else after headers in a row: of which?",
    "fn f() -> *mut Node:\n    return new Node number = 1": "a line ends here, not with 'number'",
    "fn f():\n    block _:\n        break _": "no block _ is around this",
    "fn call(f: fn(x: *u32) -> u32) -> u32:\n    y: u32 = 1\n    return f(&y)\n\nfn f(n: u32) -> u32 return call(fn(x) return *x + n)": None,
    "fn call(f: fn(x: *u32) -> u32) -> u32:\n    y: u32 = 1\n    return f(&y)\n\nfn f(n: u32) -> u32:\n    return call fn(x):\n        return *x + n": None,
    "fn call(f: fn(x: *u32) -> u32) -> u32:\n    y: u32 = 1\n    return f(&y)\n\nfn f(n: u32) -> u32:\n    return call:\n        fn(x) return *x + n": None,
    "fn call(f: fn(x: *u32) -> u32) -> u32:\n    y: u32 = 1\n    return f(&y)\n\nfn f() -> u32 return call(fn(a, b) return 1)": "this is fn(a, b), and a fn(*u32) -> u32 is needed",
    "fn call(f: fn(x: *u32) -> u32) -> u32:\n    y: u32 = 1\n    return f(&y)\n\nfn f() -> u32 return call(fn(a: u32) return 1)": "this is fn(a: u32), and a fn(*u32) -> u32 is needed",
    "fn call(f: fn(x: *u32) -> u32) -> u32:\n    y: u32 = 1\n    return f(&y)\n\nfn f() -> u32 return call(fn(a) return true)": "this is a bool, and a u32 is needed",
    "fn call(f: fn(x: *u32) -> u32) -> u32:\n    y: u32 = 1\n    return f(&y)\n\nfn f() -> u32 return call(fn(a) if *a return 1)": "this function ends without the u32 it gives",
    "fn call(f: fn(x: *u32) -> u32) -> u32:\n    y: u32 = 1\n    return f(&y)\n\nfn f() -> u32 return call(fn(a) return fails(*a))": "fails throws, and f does not say so",
    "fn call(f: fn(x: *u32) -> u32) -> u32:\n    y: u32 = 1\n    return f(&y)\n\nfn f() throws -> u32 return call(fn(a) return fails(*a))": None,
    "fn call(f: fn(x: *u32) -> u32) -> u32:\n    y: u32 = 1\n    return f(&y)\n\nfn f() -> u32 return call(fn(a) throw 1)": "f does not say it throws",
    "fn call(f: fn(x: *u32) -> u32) -> u32:\n    y: u32 = 1\n    return f(&y)\n\nfn f() throws -> u32 return call(fn(a) throws return fails(*a))": "this is fn(a) throws, and a fn(*u32) -> u32 is needed",
    "fn call(f: fn(x: *u32) -> u32) -> u32:\n    y: u32 = 1\n    return f(&y)\n\nfn f(p: *u32) -> *u32:\n    q = p\n    n = call fn(x):\n        z = x\n        q = z\n        return 1\n\n    node(u64(n))\n    return q": "a pointer in q: it is one that x was given with, and is not kept past the call",
    "fn get(f: fn() -> *u32) -> *u32 return f()\n\nfn f() -> *u32:\n    y: u32 = 1\n    return get(fn() return &y)": "a pointer returned: it may be to y",
    "fn get(f: fn() -> *u32) -> *u32 return f()\n\nfn f() -> u32:\n    p = get fn():\n        y: u32 = 1\n        return &y\n\n    return *p": "a pointer returned: it may be to y",
    "fn get(f: fn() -> *u32) -> *u32 return f()\n\nfn f(q: *u32) -> *u32 return get(fn() return q)": None,
    "fn f(n: u32) -> fn() -> u32 return fn() return n": "a function returned: it goes through what is of this block",
    "fn f() -> fn(a: u32) -> u32 return fn(a) return a + 1": None,
    "var kept: ?fn() -> u32\n\nfn f(n: u32):\n    kept = fn() return n": "a function kept behind a pointer",
    "var kept: ?fn() -> u32\n\nfn f():\n    kept = fn() return 1": None,
    "fn f(n: u32):\n    v: Vec<fn() -> u32>\n    v.pushBack(fn() return n)": "a function kept by pushBack",
    "fn f():\n    v: Vec<fn() -> u32>\n    v.pushBack(fn() return 1)": None,
    "fn f(q: *u32) -> *u32:\n    it: Iter<*u32> = fn(put):\n        y: u32 = 1\n        put(&y)\n\n    for x in it return x\n    return q": "a for keeps no *u32 of this",
    "fn g(put: fn(x: *u32) -> bool):\n    y: u32 = 1\n    put(&y)\n\nfn f(q: *u32) -> *u32:\n    it: Iter<*u32> = g\n    for x in it return x\n    return q": "a for keeps no *u32 of this",
    "fn f() -> u32:\n    g = fn(a) return a\n    return g(1)": "what is a? Nothing says it here: fn(a: T)",
    "fn f() -> i32:\n    g = fn(a: i32) return a\n    return g(1)": None,
    "fn m(f: fn(x: T) -> u32) -> u32 return 1\n\nfn f() -> u32 return m(fn(x) return 1)": "what is x? Nothing that is given here says it",
    "fn map(x: T, f: fn(x: T) -> R) -> R return f(x)\n\nfn f(a: u32) -> u64 return map(a, fn(x) return u64(x)) + map(a, fn(x) return node(1).number)": None,
    "fn run(f: fn()) f()\n\nfn f():\n    block b:\n        run(fn() break b)\n        break b": "no block b is around this",
    "fn run(f: fn()) f()\n\nfn f() -> u32:\n    run(fn() yield 1)\n    yield 2": "what yields has a name",
    "fn run(f: fn()) f()\n\nfn f() run(fn() tail f())": "this function has no name: no call is the last",
    "fn run(f: fn()) f()\n\nfn f():\n    run(fn():\n        node(1)\n    )": "no block is in brackets",
    "fn map(x: T, f: fn(x: T) -> R) -> R return f(x)\n\nfn f(a: u32) -> u32 return map(a, fn(a) return a)": "a is there already",
    "fn f() throws:\n    _ = Defer fn():\n        if fails(1):\n            node(1)": "a Defer may call this as it ends, and it may throw",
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

    # What a block gives, and a do.
    "fn f(a: u32) -> u32:\n    x = block if a:\n        break 6u32\n    else:\n        break 3\n    return x": None,
    "fn f(a: u32) -> u32:\n    x = a >> block if a > 9:\n        break 6\n    else if a > 5:\n        break 3\n    else:\n        break 0\n    return x": None,
    "fn f(a: u32) -> u32:\n    x = a + block if a > 9:\n        break 6\n    else:\n        break 3\n    return x": None,
    "fn f(a: u32) -> u32:\n    a_ = a\n    a_ += block if a > 9:\n        break 6\n    else:\n        break 3\n    return a_": None,
    "fn f(a: u32) -> u64:\n    x: u64 = 1\n    x += select(a > 1, 3, 4)\n    return min(x, select(a > 1, 3, 4)) + select(a > 2, select(a > 3, 1, 2), 5) + u8(select(a > 1, 3, 4))": None,
    "fn g(a: ?u8) -> ?u8 return a\n\nfn f(a: u32) -> ?u8:\n    x = block if a:\n        break select(a > 1, 3, 4)\n    else:\n        break 7\n    return g(select(x == 7, 1, 2))": None,
    "fn f(a: u32) -> u8:\n    return select(a > 1, 3, 256)": "256 is no u8",
    "fn f(a: u32) -> u8:\n    return select(a > 1, 3, 0) | select(a > 2, 0x80, 0) + 1": None,
    "fn f(a: u32) -> bool:\n    return select(a > 1, 3, 0) == select(a > 2, 3, 1) or select(a > 1, 3, 0) / 2 > 1": None,
    "fn f(a: u32) -> u8:\n    return select(a > 1, 3, 0) + select(a > 2, 253, 0)": "256 is no u8",
    "fn f(a: u32) -> u32:\n    return a + select(a > 1, 3, -1)": "-1 is no u32, which it is with here",
    "fn f(a: u32) -> u8:\n    x: u8 = block if a:\n        break 1\n    else:\n        break 300\n    return x": "300 is no u8",
    "fn f(a: u32) -> u32:\n    return a + -select(a > 1, 3, 4)": "a u32 and an i32: neither has every value of the other",
    "fn f(a: u32) -> ?u32:\n    x: ?u32 = block:\n        if a:\n            break a\n        break null\n    return x": None,
    "fn f(a: u32, n: *Node) -> bool:\n    x = block:\n        if a:\n            break n\n        break null\n    return bool(x)": None,
    "fn f(a: u32) -> u64:\n    x = block:\n        if a:\n            break a\n        break u64(a)\n    return x": None,
    "fn f(a: u32) -> u32:\n    x = block last:\n        block b:\n            if a:\n                break last 1u32\n            break b\n        return 3\n    return x": None,
    "fn f(a: u32) -> u32:\n    x = block:\n        y = block:\n            break a\n        break y\n    return x": None,
    "fn f(a: u32) -> u32:\n    i: u32 = 0\n    do:\n        i += 1\n    while i < a\n    return i": None,
    "fn f(a: u32) -> u32:\n    i: u32 = 0\n    n: u32 = 0\n    do step i += 1:\n        n += i\n    while i < a\n    return n": None,
    "fn f(a: u32):\n    i: u32 = 0\n    block done do block next:\n        i += 1\n        if i == 3:\n            break next\n        if i == 7:\n            break done\n    while i < a": None,
    "fn f(a: u32) -> u32:\n    n: u32 = 0\n    for i in 0..a step n += i block next:\n        if i == 2:\n            break next\n        node(1)\n    return n": None,
    "fn f(v: *Vec<u32>) -> u32:\n    n: u32 = 0\n    for x in v step n += x if x == 3:\n        return n\n    return n": None,
    "fn f(a: u32) -> u32:\n    i: u32 = 0\n    while i < a step i += 1:\n        i += 7\n    return i": None,
    "fn f(n: *mut Node, k: u32):\n    while n.number < k step n.number *= 2, node(n.number):\n        node(1)": None,
    "fn f(n: *Node) -> u64:\n    at = n\n    until at.number == 0 step at = at.parent.must() block next:\n        if at.number == 7:\n            break next\n        node(1)\n    return at.number": None,
    "fn f(a: u32) throws:\n    for i in 0..a step fails(i):\n        node(1)": None,
    "fn f(a: u32):\n    for i in 0..a step fails(i):\n        node(1)": "fails throws, and f does not say so",
    "fn f(a: u32):\n    for i in 0..a step k = i:\n        node(1)": "a step names nothing: k is to be there before it",
    "fn f(a: u32) -> u32:\n    i: u32 = 0\n    while i < a:\n        step i += 1:\n            if i == 3:\n                return i\n    return i": None,
    "fn f(a: u32) -> u32:\n    i: u32 = 0\n    n: u32 = 0\n    while i < a step i += 1 if i > 3 step n += i block next:\n        if i == 7:\n            break next\n        node(1)\n    return n": None,
    "fn f(a: u32) -> u32:\n    n = a\n    step n += 1:\n        node(u64(n))\n    return n": None,
    "fn f(a: u32) -> u32:\n    i: u32 = 0\n    while i < a step i += 1:\n        return i\n    return i": "this step is never done",
    "fn f(a: u32) -> u32:\n    i: u32 = 0\n    while i < a step i += 1\n    return i": "':' is needed here, not the end of a line",
    "fn f(a: u32):\n    for i in 0..a step i + 1:\n        node(1)": "this says nothing by itself",
    "fn f(a: u32):\n    for _ in 0..a step k += 1:\n        k = a\n        node(u64(k))": "nothing is named k",
    "fn f(a: u32) -> u32:\n    do:\n        node(1)\n    return a": "'while' is needed here, not 'return'",
    "fn f(a: u32) -> u32:\n    do:\n        x = a\n        node(u64(x))\n    while x\n    return a": "nothing is named x",
    "fn f(a: u32) -> i32:\n    x = block if a:\n        break 1\n    return x": "this block has a way with no value",
    "fn f(a: u32) -> i32:\n    x = block for _ in 0..a:\n        break 1\n    return x": "this block has a way with no value",
    "fn f(a: u32) -> i32:\n    x = block:\n        return 1\n    return x": "no break gives this block's value",
    "fn f(a: u32) -> i32:\n    x = block last:\n        break last\n    return x": "this break gives no value, and its block is one",
    "fn f(a: u32) -> i32:\n    block last:\n        break last 1\n    return 1": "a line ends here, not with '1'",
    "fn f(a: u32) -> i32:\n    x = block:\n        break\n    return x": "this break gives no value, and its block is one",
    "fn f(a: u32) -> i32:\n    x = block last:\n        break 1\n    return x": "this block has a name, and its break says it: break last",
    "fn f(a: u32) -> i32:\n    loop:\n        break\n    return 1": "a name is needed here, not the end of a line",
    "fn f(a: u32) -> i32:\n    loop:\n        break a\n    return 1": "no block a is around this",
    "fn f(a: u32) -> i32:\n    block:\n        return 1": "a name is needed here, not ':'",
    "fn f(a: u32) -> i32:\n    x = block _:\n        return 1\n    return x": "a block that gives a value is left by a break",
    "fn f(a: u32) -> u32:\n    return block if a:\n        break 1\n    else:\n        break 2": "each way of a block may return by itself",
    "fn f(a: u32) -> u32:\n    return a + block if a:\n        break 1\n    else:\n        break 2": "each way of a block may return by itself",
    "fn f(a: u32) -> u32:\n    x = block:\n        break block:\n            break a\n    return x": "each way of a block may break by itself",
    "fn f(a: u32) -> u32:\n    x = (block:\n        break a)\n    return x": "no block is here",
    "fn f(a: u32) -> u32:\n    if block:\n        return a\n    return 1": "no block is here",
    "fn f(a: u32) -> u32:\n    x = block if a:\n        break a\n    else:\n        break true\n    return u32(x)": "this block gives a u32 and a bool: of which type is it?",
    "fn f(a: u32) -> u32:\n    x = block if a:\n        break a\n    else:\n        break -1\n    return u32(x)": "this block gives a u32 and a number: of which type is it?",
    "fn f(a: u32) -> u32:\n    x: u32 = block if a:\n        break a\n    else:\n        break true\n    return x": "this is a bool, and a u32 is needed",
    "fn f(a: u32):\n    x = block if a:\n        break null\n    else:\n        break null\n    if x:\n        node(1)": "which type is null of here?",
    "fn f(a: u32) -> u32:\n    x = block:\n        break node(1)\n    return a": "x is never read",
    "fn f(a: u32) -> u32:\n    x = block:\n        break keep()\n    return a\n\nfn keep():\n    node(1)": "this gives nothing",
    "fn f(a: u32) -> u32:\n    x = block:\n        y = a\n        break &y\n    return *x": "a pointer given by this block: it may be to y, which ends before that",
    "fn f(a: u32) -> *u32:\n    y = a\n    x = block:\n        break &y\n    return x": "a pointer returned: it may be to y",
    "fn f(a: u32) -> u32:\n    x = block:\n        break fn() return a\n    return x()": "a function given by this block: it goes through what is of this block",
    "fn f(n: *mut Node) -> u32:\n    x = block:\n        break n.text\n    return x.size()": "a Vec<u8> is not copied",
    "fn f(n: *mut Node) -> u32:\n    x = block:\n        break take(&n.text)\n    return x.size()": None,
    "fn f(a: u32) -> u32:\n    x = block:\n        break a\n        node(1)\n    return x": "nothing comes here",
    "fn f(a: u32) -> u32:\n    x = block a:\n        break a 1\n    return u32(x)": "a is there already: a block's name is of nothing else",
    "fn f(a: u32) -> u32:\n    block b:\n        b = a\n        if b:\n            break b\n    return a": "b is the name of a block around this",
    "fn f(a: u32) -> u32:\n    x = block b:\n        y = block b:\n            break b a\n        break b y\n    return x": "a block b is around this one",
    "fn run(f: fn()) f()\n\nfn f(a: u32) -> u32:\n    x = block:\n        run(fn() break a)\n        break a\n    return x": "no block a is around this",
    "const a = block:\n    break 1": "a global's value is one the compiler knows",
    "fn f(a: u32) -> u32:\n    x = block:\n        yield a\n        break a\n    yield x": None,

    # What is C's.
    "fn f():\n    c = 1": "c is what all of C's is said by, c.open: another name is needed here",
    "struct Sum:\n    c: u32": "c is what all of C's is said by",
    "fn f() -> i32:\n    return c.nowhere": "C has no c.nowhere",
    "fn f(x: *c.nowhere):\n    return": "C has no c.nowhere",
    "fn f(m: u32) -> bool:\n    return c.S_ISDIR(m)": "c.S_ISDIR is a macro of arguments",
    "fn f() -> i32:\n    return c.vfork()": "c.vfork comes back twice: no function here does",
    "fn f() -> u16:\n    return c.htons(1)": "c.htons is in a header of C's, and in no library",
    "fn f():\n    c.close()": "c.close takes 1, not 0",
    "fn f():\n    c.open(\"x\")": "c.open takes at least 2, not 1",
    "fn f(fd: u32):\n    c.close(fd)": "this is a u32, and an i32 is needed: say i32(...)",
    "fn f(fd: u16) -> i32:\n    return c.close(fd)": None,
    "fn f() -> u8:\n    return c.O_TRUNC": "512 is no u8",
    "fn f() throws:\n    if c.errno:\n        throw c.ENOENT\n    c.errno = 0": None,
    "fn f():\n    x = c.M_PI": "c.M_PI is a f64, and there are none in the language",
    "fn f() -> *mut void:\n    return c.malloc(4)": "this is a ?*mut void, which may be none, and a *mut void is needed",
    "fn f():\n    p = c.malloc(4) else return\n    x = *p": "a *mut void is to nobody knows what: say cast<*T>(...)",
    "fn f(s: *u8) -> usize:\n    return c.strlen(s)": "this is a *u8, and a ?cstr is needed",
    "fn f(s: cstr) -> usize:\n    return c.strlen(s)": None,
    "fn f(b: *mut Buffer):\n    c.memset(b, 0, 4)": "a *void of a Vec<u8> is what makes two of it, and it is an owner: cast<*mut void>(...) says it does not",
    "fn f(v: *mut View):\n    c.memset(v, 0, 4)": "a *void of a View is what keeps it: a pointer is a parameter's or a local's, and View.of is *Node",
    "fn f(n: *mut Node):\n    c.memset(cast<*mut void>(n), 0, 4)": None,
    "fn f(n: *Node):\n    c.memset(n, 0, 4)": "this is a *Node, and a ?*mut void is needed",
    "fn f():\n    c.printf(\"%d\", [1, 2])": "c.printf is given numbers and pointers, not a list",
    "fn f(v: View):\n    c.printf(\"%d\", v)": "c.printf is given numbers and pointers, not a View",
    "fn f():\n    c.qsort(null, 0, 4, fn(a, b) return 0)": "C is given a function of a name",
    "fn by(a: u32, b: u32) -> i32:\n    return 0\n\nfn f():\n    c.qsort(null, 0, 4, by)": "a ?c.fn(?*void, ?*void) -> i32 is needed",
    "fn by(a: ?*void, b: ?*void) -> i32:\n    return 0\n\nfn f():\n    c.qsort(null, 0, 4, by)": None,
    "fn f(x: c.FILE):\n    return": "C does not say what is in a c.__sFILE: it is only behind a pointer",
    "fn f() -> usize:\n    return sizeof(c.FILE)": "nobody says how large a c.__sFILE is",
    "fn f(h: *mut c.HEADER) -> *u32:\n    return &h.qr": "qr is some bits: no pointer is to them",
    "fn f(h: *mut c.HEADER):\n    h.qr += 1": "qr is some bits: it is given what it is by =",
    "fn f(h: *c.HEADER):\n    h.qr = 1": "is not to be changed",
    "fn f():\n    x = c.epoll_data(1, 2)": "c.epoll_data(...) is of a construct(x: *mut c.epoll_data, ...), and there is none",
    "fn f() -> c.timespec:\n    return c.timespec(1, 2)": None,
    "fn construct(x: *mut c.timespec, ms: u32):\n    x.tv_sec = ms / 1000\n    x.tv_nsec = i32(ms % 1000) * 1000000\n\nfn f() -> c.timespec:\n    return c.timespec(1500u32)": None,
    "var a: c.iovec": "a global keeps no pointer: c.iovec.iov_base is ?*mut void",
    "fn f(e: *mut c.inotify_event) -> *mut u8:\n    return e.name": None,
    "fn f() -> ?*mut void:\n    a: [4]u8\n    return c.memchr(&a, 0, 4)": "a pointer returned: it may be to a, which ends before that",
    "fn slice(a: u32):\n    return": "slice is there already",

    # Where the safety of memory ends.
    "fn f(p: ?*void) -> *u8:\n    return cast<*u8>(p)": "this is a ?*void, which may be none: if x = ..., or an else",
    "fn f(p: ?*void) -> ?*u8:\n    return cast<?*u8>(p)": None,
    "fn f(n: u64) -> *u8:\n    return cast<*u8>(n)": "no *u8 is made of a u64 so",
    "fn f(p: *u8) -> i32:\n    return cast<i32>(p)": "cast<*T>(p) is of a pointer, and cast<usize>(p) is where it is to",
    "fn f(p: *u8) -> *u32:\n    return cast<*u32>(cast<usize>(p) + 4)": None,
    "fn f() -> *u8:\n    a: u32 = 0\n    return cast<*u8>(&a)": "a pointer returned: it may be to a, which ends before that",
    "fn f(p: *void) -> []u8:\n    return slice(p, 4)": "a slice is of what a *T is to, not of a *void",
    "fn f(p: *u8) -> []mut u8:\n    return slice(p, 4)": "this is a []u8, and a []mut u8 is needed",
    "fn f() -> []u32:\n    a: u32 = 0\n    return slice(&a, 1)": "a pointer returned: it may be to a, which ends before that",
    "fn f() -> *u8:\n    a: [4]u8\n    return a.items": "a pointer returned: it may be to a, which ends before that",
    "fn f(s: []u8) -> *u8:\n    return s.items": "this is a ?*u8, which may be none, and a *u8 is needed",

    # What a struct has by where it is.
    "fn f(a: []mut *Node, b: []*Node):\n    a.copy(b)": "a *void of a *Node is what keeps it",
    "fn f(a: []mut Buffer, b: []Buffer):\n    a.copy(b)": "a *void of a Vec<u8> is what makes two of it",
    "struct Box<T>:\n    at: usize\n\nfn f(b: *mut Box<*Node>):\n    return": "a Box keeps no *Node",
    "struct Box<T>:\n    at: usize\n\nfn f(b: *mut Box<Buffer>):\n    return": "a Box destroys none of what is in it",
    "struct Box<T>:\n    at: usize\n\nfn put(b: *mut Box<T>, x: T):\n    *cast<*mut T>(b.at) = x\n\nfn f(b: *mut Box<fn() -> u32>, n: u32):\n    b.put(fn() return n)": "a function kept by put",
    "struct Box<T>:\n    at: usize\n\nfn put(b: *mut Box<T>, x: T):\n    *cast<*mut T>(b.at) = x\n\nfn f(b: *mut Box<fn() -> u32>):\n    b.put(fn() return 1)": None,
    "struct On:\n    f: fn()\n\nfn keep(v: *mut Vec<T>, x: T, o: *mut On, g: fn()):\n    v.pushBack(x)\n    o.f = g\n\nfn f(v: *mut Vec<u32>, o: *mut On):\n    v.keep(1u32, o, fn() return)": "a function kept behind a pointer: it is one that g was given with",
    "fn f(v: *Buffer) -> usize:\n    return v.count": None,
    "fn f(v: *mut Buffer):\n    v.count = 3": "count is what a Vec<u8> knows of its memory: only its file changes it",
    "fn f(v: *mut Buffer) -> *mut usize:\n    return &v.count": "this is a *u32, and a *mut u32 is needed",
    "fn f(n: *mut Node):\n    n.text = Buffer(0, 0, 0)": "none of these takes (a number, a number, a number)",
    "fn f() -> Buffer:\n    v = Buffer:\n        count = 3\n    return v": "a Vec<u8> is what its file makes: nobody else knows of its memory",

    # What is said above a function.
    "@cold\nfn f(a: u32) -> u32:\n    return a": None,
    "@cold\nstruct A:\n    n: u32": "@cold is of a function",
    "@inline\nfn f(a: u32) -> u32:\n    return a": None,
    "@inline\n@cold\nfn f(a: u32) -> u32:\n    return a": "@cold keeps a function out of who calls it, and @inline puts it there",
    # A function of C's is one of its types.
    "const ways = [1]fn(n: i32) -> i32:\n    [0] = c.abs\n\nfn f(n: i32) -> i32:\n    way = ways[0]\n    return way(n)": None,
    "const ways = [1]fn(n: i32) -> i32:\n    [0] = c.exit": "this is a c.fn(i32), and a fn(i32) -> i32 is needed",
    "const way: fn(text: cstr) -> i32 = c.printf": "this is a c.fn(?cstr, ...) -> i32, and a fn(cstr) -> i32 is needed",
    # What the compiler makes itself is what it says it does.
    "extern fn f(a: u32)": "the compiler makes no f, which is what extern says: what C has is said by c.",
    "extern fn drain(a: u32)": "drain is fn(), as the compiler makes it, not fn(u32)",
    "extern fn take(from: *X) -> X": "take is fn(*mut T) -> T, as the compiler makes it, not fn(*T) -> T",
    "extern struct Pool<T>": "the compiler makes no Pool: an extern struct is Ref<T>",
    "extern const Big: u32 = 1": "extern is a function or a struct",
    "@inline\nextern fn f(a: u32)": "@inline is of a function that is written here",
    "inline f(a: u32) -> u32:\n    return a": "a file is of functions",
    "fn f(inline: u32) -> u32:\n    return inline": None,
    "@cold\nextern fn f(a: u32)": "@cold is of a function that is written here",
    "@cold\n@cold\nfn f():\n    return": "@cold is said twice",
    "@warm\nfn f():\n    return": "no attribute warm",

    # What C made, and its owner.
    "fn free(f: *mut c.FILE):\n    c.fclose(f)\n\nfn f() -> CPtr<c.FILE>:\n    return CPtr(c.fopen(\"x\", \"r\"))": None,
    "fn free(f: *mut c.FILE):\n    c.fclose(f)\n\nvar log: CPtr<c.FILE>\n\nstruct Log:\n    file: CPtr<c.FILE>\n\nfn f():\n    l = new Log:\n        file = take(&log)\n    delete(l)": None,
    "fn f():\n    x = CPtr(c.fopen(\"x\", \"r\"))\n    x.get()": "no function is named free",
    "struct Log:\n    file: CPtr<c.FILE>\n\nfn f(l: *Log):\n    l.file.get()": "in destroy of T = c.__sFILE, ",
    "fn free(f: *mut c.FILE) throws:\n    throw 1\n\nfn f():\n    x = CPtr(c.fopen(\"x\", \"r\"))\n    x.get()": "free throws, and destroy does not say so",
    "fn free(f: *mut c.FILE):\n    c.fclose(f)\n\nfn f(a: *CPtr<c.FILE>):\n    b = *a\n    b.get()": "a CPtr<c.__sFILE> is not copied",
    "fn free(f: *mut c.FILE):\n    c.fclose(f)\n\nfn f(a: *mut CPtr<c.FILE>):\n    a.at = 3": "only its file changes it",
    "fn free(f: *mut c.FILE):\n    c.fclose(f)\n\nfn f() -> ?*mut c.FILE:\n    x = CPtr(c.fopen(\"x\", \"r\"))\n    return x.get()": "a pointer returned: it may be to x, which ends before that",
    "fn free(f: *mut c.FILE):\n    c.fclose(f)\n\nfn f(a: *CPtr<c.FILE>):\n    c.fflush(a.get())": "a ?*mut c.__sFILE is needed",
    "fn f(a: *CPtr<View>):\n    a.get()": "a CPtr keeps no View",
    "fn f(a: *CPtr<Buffer>):\n    a.get()": "a CPtr destroys none of what is in it",
    "fn f(a: *Vec<c.iovec>):\n    a.size()": "a Vec keeps no c.iovec",
    # What the texts above do not come to.
    "enum:\n    A = sizeof(u32)\n\nvar n: u32\n\nenum:\n    B = n": "a member of an enum is a number the compiler knows",
    "fn all(n: u32) -> u32:\n    yield n\n\nfn f(n: u32) -> u32:\n    all(n)\n    return n": "this says nothing by itself",
    "var n: u32\n\nfn f() -> u32:\n    a: [n]u32\n    return a[0]": "an array is of a number the compiler knows",
    "struct Twice:\n    a: u32\n    a: u32\n\nfn f(t: *Twice) -> u32:\n    return t.a": "Twice has a a already",
    "const none: u32": "a const is given its value",
    "const none = 1\n\nfn f() -> u8:\n    return none": None,
    "const none = null": "none is given its type: none: T = ...",
    "const none: u32 = 1 / 0": "a division by 0",
    "fn f() -> u32:\n    return 1 % 0": "a division by 0",
    "fn f(n: u32) -> u32:\n    return n / 0": "a division by 0",
    "const none: u32 = 1u32 << 32": "a shift by 32 of a u32",
    "const none: u32 = 1 << 99": "a shift by 99 of a number",
    "fn f(n: u32) -> u32:\n    return n << 32": "a shift by 32 of a u32",
    "fn f(n: u32) -> u32:\n    a = n\n    a <<= 32\n    return a": "<<= 32 of a u32",
    "fn f(n: u32) -> u32:\n    a = n\n    a /= 0\n    return a": "/= 0 of a u32",
    "fn f(n: u32) -> u32:\n    return 1 << n": "which type is shifted? Say it, u32(...)",
    "var count: u32\n\nfn f():\n    for count in 0..3:\n        c.abort()": "count is a global's name",
    "fn f():\n    n = null\n    n = null": "which type is this of?",
    "fn f():\n    n = [1, 2]": "which type is this of? Name it, x: T = ..., before it is given",
    "fn no():\n    return\n\nfn f():\n    n = no()": "this gives nothing",
    "fn f() -> u8:\n    return 'ab'": "a character is one byte",
    "fn f() -> cstr:\n    return \"a\\0b\"": "a string ends with its first 0: none is in it",
    "fn f():\n    all = (null, 1)\n    all = all": "which type is this of? Name it, x: T = ..., before it is given",
    "fn f():\n    g = fn(b: Buffer) return\n    g = g": "a Vec<u8> is not copied: a parameter is a pointer to it",
    "fn by(give: fn(n: u32) -> *T) -> *T:\n    return give(1)\n\nfn f() -> *u32:\n    return by(fn(x) return x)": "this function gives a u32, and a *T is needed, by by(",
    "fn f(n: u32) -> u32:\n    return *n": "a * is of a pointer, not of a u32",
    "fn f(n: u32) -> *u32:\n    return &(n + 1)": "this is nowhere: name it, and then say where it is",
    "fn made() -> Buffer:\n    b: Buffer\n    return take(&b)\n\nfn f() -> usize:\n    return made().count": "a Vec<u8> is named before it is looked into: it is to be destroyed",
    "struct Row:\n    n: u32\n\nfn at(r: *Row, i: usize) throws -> *u32:\n    if i:\n        throw 1\n    return &r.n\n\nfn f(r: *Row) -> u32:\n    return r[1]": "an at() of an index gives a pointer: it yields nothing and throws nothing",
    "fn f() -> u8:\n    return 200u8 + 100u8": "300 is no u8",
    "fn f() -> u8:\n    return u8(300u32)": "300 is no u8",
    "fn f(n: *Node) -> bool:\n    return n < n": "no < of a *Node and a *Node",
    "fn f(n: *Node) -> bool:\n    return n == 1": "no == of a *Node and a number",
    "fn f() -> bool:\n    return null == null": "no == of null and null",
    "fn f() -> *u32:\n    return new u32": "new makes a struct, not a u32",
    "fn f() -> u32:\n    return u32:\n        a = 1": "a u32 has no parts",
    "fn f() -> Node:\n    return Node:\n        size = 1": "a Node has no size",
    "fn f() -> View:\n    return View:\n        [0] = 1": "a View has no index",
    "type Number = u32\n\nfn f() -> u32:\n    return Number(1, 2)": "no u32 is made so",
    "fn f():\n    c.close<u32>(1)": "what is C's is of no types",
    "fn f() -> c.pid_t:\n    return c.pid_t(1)": "no i32 is made so",
    "fn f(g: ?fn(n: u32)):\n    g(1)": "g may be none: if f = g, or an else",
    "fn f(n: u32):\n    n(1)": "a u32 is not called",
    "fn f(g: fn(n: u32)):\n    g(1, 2)": "g takes 1, not 2",
    "fn f():\n    g = c.dprintf\n    g(1, \"a\")": "g takes any arguments: only a function of C's by its name is called so",
    "fn f(n: ?*Node) -> bool:\n    return n.fresh()\n\nfn fresh(n: *Node) -> bool:\n    return n.number == 0": "this is a ?*Node, which may be none: if x = ..., or an else",
    "fn f(n: u32) -> u32:\n    return select(n, 1)": "select takes a condition and two values",
    "fn f(n: u32, a: *Node, b: []u8):\n    x = select(n, a, b)\n    x = x": "select is of a *Node or a []u8: of which?",
    "fn f(n: u32) -> *Node:\n    return wrap<*Node>(n)": "wrap<T>(x) is the bits of a number that a T has",
    "fn f(n: *u8) -> []u8:\n    return slice(n)": "slice takes a pointer and a count",
    "fn f(n: u32) -> u32:\n    return wrapAdd(n)": "wrapAdd takes two numbers",
    "fn f() -> []u8:\n    return embed()": "embed takes a file's name, a string",
    "fn f() -> []u8:\n    return embed(\"a\", \"b\")": "embed takes a file's name, a string",
    "fn f(name: cstr) -> []u8:\n    return embed(name)": "embed takes a file's name, a string",
    "fn f() -> []u8:\n    return embed<u8>(\"a\")": "embed takes a file's name, a string",
    "fn f() -> []u8:\n    return embed(\"no/such.txt\")": "text 3:2:18: there is no file no/such.txt",
    "fn f() -> []u8:\n    return embed(\"/\")": "there is no file /",
    "fn f() -> []u8:\n    return embed(\"a\\0b\")": "a string ends with its first 0: none is in it",
    "fn f() -> []mut u8:\n    return embed(\"/dev/null\")": "this is a []u8, and a []mut u8 is needed",
    "var text = embed(\"/dev/null\")": "a global keeps no pointer",
    "fn embed(n: u32) -> u32:\n    return n": "embed is there already",
    "fn f(n: u32) -> cstr:\n    return cstr(n)": "no cstr is made so",
    "fn f(n: u32) -> u32:\n    if m = n:\n        return m\n    return 0": "an if names what may be none: this is a u32. Is it m == ...?",
    "struct Row:\n    n: u32\n\nfn each(r: *Row) -> u32:\n    return r.n\n\nfn f(r: *Row):\n    for x in r:\n        c.exit(i32(x))": "each(r: *Row) -> u32 yields nothing",
    "fn pairs() -> (u32, u32):\n    yield (1u32, 2u32)\n\nfn f():\n    for a, a in pairs():\n        c.exit(i32(a))": "a is there already",
    "fn f(n: u32) -> u32:\n    if n:\n        return\n    return 1": "f gives a u32",
    "fn f(n: u32):\n    return n": "f gives nothing",
    "fn g(n: u32) -> u64:\n    return n\n\nfn f(n: u32) -> u32:\n    tail g(n)": "a tail call gives what f does, a u32: this is a u64",
    "fn g(n: u32) -> u32:\n    return n\n\nfn f(n: u32) -> u32:\n    b: Buffer\n    b.pushBack(1)\n    tail g(n)": "b is destroyed after this call: it is not the last",
    "fn f(n: u32) -> u32:\n    a, b = n\n    return a + b": "this is a u32, and is given to 2 names",
    "fn two() -> (u32, u32):\n    return (1u32, 2u32)\n\nfn f(n: u32) -> u32:\n    a, n = two()\n    return a": "n is there already: a value of several is given to new names",
    "fn g(n: u32) -> u32:\n    return n\n\nfn g(n: u64) -> u64:\n    return n\n\nfn f():\n    h = g\n    h(1)": "which g is this? Name its type, f: fn(...) = g",
    "fn f(n: u32) -> u32:\n    m = n\n    m += fails(1) else:\n        return 1\n    return m": "an else is of x = f(), or of f()",
    "fn f():\n    c.odd_twice()": "C has no c.odd_twice",
    "fn f(n: u32) -> u32:\n    tail n": "tail is of a call",
    "fn f(n: u32) -> u32:\n    n.a, b = n\n    return b": "a value of several is given to names",
    "struct Row<Item>:\n    n: Item": "a type that something is of is one capital letter",
    # What a number is of, and where a letter is said by several.
    "fn f(n: u64) -> u32:\n    return n": "this is a u64, and a u32 is needed: say u32(...)",
    "fn f(n: u32, m: i32) -> i32:\n    return n + m": "a u32 and an i32: neither has every value of the other",
    "fn least(a: T, b: T) -> T:\n    return select(a < b, a, b)\n\nfn f(n: u8) -> u8:\n    return least(n, 300)": "none of these takes",
    "fn f(n: u8) -> bool:\n    return n == 300": "300 is no u8, which it is with here",
    "fn f(n: u32) -> i32:\n    return -n": "a u32 has no sign",
    "fn f(n: i32) -> i32:\n    return ~n + -1": None,
    "fn f(n: u32) -> u8:\n    return select(n, 1, 300)": "300 is no u8",
    "fn f(n: u32) -> u8:\n    x = block:\n        if n:\n            break 300\n        break 1\n    return u8(x)": None,
    "fn f(n: u32) -> u8:\n    x: u8 = block:\n        if n:\n            break 300\n        break 1\n    return x": "300 is no u8",
    "struct Row:\n    n: u32\n\nfn destroy(r: *mut Row) -> u32:\n    yield r.n": "destroy is called, and is in no for: it yields nothing",
}

# What a file has, and what the style makes of it.
STYLE = [
    ("""struct T:
    a: u32 // one
    bb: Buffer
    // between
    longName: []u8 // two
    d: u32

    after: u64 // three
    x: bool
    yy: bool // four
""", """struct T:
    a:  u32 // one
    bb: Buffer
    // between
    longName: []u8 // two
    d:        u32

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
    ("""// what it is of
@cold
fn f(a: u32) -> u32 return a
fn g(a: u32) -> u32 return a
@inline
fn h(a: u32) -> u32 return a
// the way in
@cold
@export_c( main )
fn main(args: []cstr) -> i32: // seldom
    return 0
""", """// what it is of
@cold
fn f(a: u32) -> u32 return a


fn g(a: u32) -> u32 return a


@inline
fn h(a: u32) -> u32 return a


// the way in
@export_c(main)
@cold
fn main(args: []cstr) -> i32: // seldom
    return 0
"""),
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
        if first.what(second, third) == null if a:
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
            // a comment that is so long that it does not fit after what it is
            // of, and not on one line
            return x
"""),
    ("""fn isRoot(n: *Node) -> bool return n.ino == 1
fn mode(n: *Node) -> u32 return formats[n.kind] | n.perm
// what onNoDir is of
fn onNoDir(n: *mut Node, k: *mut Call) throws throw ENOTDIR
fn long(aaaaaaaaaaaaaaaaaaa: *mut Node, bbbbbbbbbbbbbbbbbb: *mut Call) throws return aaaaaaaaaaaaaaaa
fn f(a: u32) -> u32:
    entry = dir.lookup(name) else throw ENOENT // why
    entry = dir.lookup(name) else e return e
    if not t.count return null
    if a block _ *p = 1
    if t.count block _ size = (t.mask + 1) * 2
    if a return 1
    else return 2
    if a return 1
    else if b return 3
    else:
        x()
    x = g() else hi = mid
    for x in s if x > 1 if aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa > 1 return bbbbbbbbbbbbbbbbbbbbbbbbbbbb
    _ = Defer fn() unlock(m)
    _ = Defer fn():
        unlock(m)
    _ = Defer:
        fn():
            unlock(m)
    _ = Defer:
        fn() unlock(m)
    v.sort fn(a, b) return a.hash < b.hash
    v.sort(fn(a, b) return a.hash < b.hash)
    run(a) fn(x: u32) throws -> u32:
        return x // c
    run:
        // of a
        a // aaa

        fn(x) return x
    p = new Node(1):
        2
    p = f new Node:
        a = 1
        bb = fn() if x return 1
    q = Defer fn() if aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa return bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
    less: Less = fn(a, b) return a < b
    loop if a:
        g()
    loop f(a)
    return Defer fn(a) *a = 1
fn g(a: u32) -> Pair return Pair:
    first = a
    second = 2
fn h(a: u32) tail g(a)
fn k(a: u32):
    x = tried(fn(n) if n > 4 throw 12)
    run(fn() if a return)
    block b for e in a if not e break b
    y = f(a) else tail k(2)
    if a: // of a
        return b // of b
    v.sort fn(a, b) return Pair:
        first = a
    x = tried fn(n) throw 12
fn n(s: []u32) -> u32 for x in s if x > 1 yield x
fn o(a: u32) -> u32 yield a
""", """fn isRoot(n: *Node) -> bool return n.ino == 1
fn mode(n: *Node) -> u32 return formats[n.kind] | n.perm


// what onNoDir is of
fn onNoDir(n: *mut Node, k: *mut Call) throws:
    throw ENOTDIR


fn long(aaaaaaaaaaaaaaaaaaa: *mut Node, bbbbbbbbbbbbbbbbbb: *mut Call) throws:
    return aaaaaaaaaaaaaaaa


fn f(a: u32) -> u32:
    entry = dir.lookup(name) else: // why
        throw ENOENT

    entry = dir.lookup(name) else e:
        return e

    if not t.count:
        return null

    if a block _ *p = 1
    if t.count block _ size = (t.mask + 1) * 2

    if a:
        return 1
    else:
        return 2

    if a:
        return 1
    else if b:
        return 3
    else:
        x()

    x = g() else hi = mid

    for x in s if x > 1 if aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa > 1:
        return bbbbbbbbbbbbbbbbbbbbbbbbbbbb

    _ = Defer fn() unlock(m)
    _ = Defer fn():
        unlock(m)

    _ = Defer:
        fn():
            unlock(m)

    _ = Defer:
        fn() unlock(m)

    v.sort fn(a, b) return a.hash < b.hash
    v.sort(fn(a, b) return a.hash < b.hash)
    run(a) fn(x: u32) throws -> u32:
        return x // c

    run:
        // of a
        a // aaa

        fn(x) return x

    p = new Node(1):
        2

    p = f new Node:
        a  = 1
        bb = fn() if x:
            return 1

    q = Defer fn() if aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa:
        return bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb

    less: Less = fn(a, b) return a < b

    loop if a:
        g()

    loop f(a)
    return Defer fn(a) *a = 1


fn g(a: u32) -> Pair:
    return Pair:
        first  = a
        second = 2


fn h(a: u32) tail g(a)


fn k(a: u32):
    x = tried(fn(n) if n > 4 throw 12)
    run(fn() if a return)

    block b for e in a if not e:
        break b

    y = f(a) else:
        tail k(2)

    if a: // of a
        return b // of b

    v.sort fn(a, b):
        return Pair:
            first = a

    x = tried fn(n):
        throw 12


fn n(s: []u32) -> u32 for x in s if x > 1:
    yield x


fn o(a: u32) -> u32 yield a
"""),
    ("""fn f(a: u32) -> u32:
    bits = mode>>block if a==1:
      break 6
    // the group
    else if a == 2:
      break 3
    else:
      break 0 // of others
    x: ?u32 = block:
      for i in v if i > a break i
      break null
    y = block last loop if a break last Pair:
        first = 1
    y += (aaaaaaaaaaaaaaaaaaaaaaaaa + bbbbbbbbbbbbbbbbbbbbbbbbbbbbbb + ccccccccccc) * block if a:
      break 1
    else break 2
    z = block if aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa if bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb:
      break 1
    st = Stat:
      mode = block if a:
          break 1
      else:
          break 2
      kind = a
    do:
      i += 1
    // until then
    while i<a // of i
    for x in s step n+=x, k -= 1 if x > 2:
      g(n)
    for i in 0..n step k.a*=1, g(i,k) , at=at.up():
      g(i)
    while aaaaaaaaaaaaaaaaaaaaaaaaaaaaaa > bbbbbbbbbbbbbbbbbbbbbbbbbbbbbb step i += 1 if x:
      g()
    for x in s if x step i += 1:
      g()
    block done do step i += 1:
      g()
    while not (a | b)
    g()
""", """fn f(a: u32) -> u32:
    bits = mode >> block if a == 1:
        break 6
        // the group
    else if a == 2:
        break 3
    else:
        break 0 // of others

    x: ?u32 = block:
        for i in v if i > a:
            break i

        break null

    y = block last loop if a:
        break last Pair:
            first = 1

    y += (
        aaaaaaaaaaaaaaaaaaaaaaaaa
        + bbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
        + ccccccccccc
    ) * block:
        if a:
            break 1
        else:
            break 2

    z = block if aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa:
        if bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb:
            break 1

    st = Stat:
        mode = block if a:
            break 1
        else:
            break 2
        kind = a

    do:
        i += 1
        // until then
    while i < a // of i

    for x in s step n += x, k -= 1 if x > 2:
        g(n)

    for i in 0..n step k.a *= 1, g(i, k), at = at.up():
        g(i)

    while aaaaaaaaaaaaaaaaaaaaaaaaaaaaaa > bbbbbbbbbbbbbbbbbbbbbbbbbbbbbb:
        step i += 1 if x:
            g()

    for x in s if x step i += 1:
        g()

    block done do step i += 1:
        g()
    while not (a | b)

    g()
"""),
    # A comment that has no place after the while of a do is above it.
    ("""fn f():
    do:
        g()
    while %s or b // more
""" % ("n" * 60), """fn f():
    do:
        g()
        // more
    while %s or b
""" % ("n" * 60)),
]

# The cases of tst/sk/common.sk: the number of one, how it ends, and what it
# says then.
RUNS_ALL = {
    0: ("all that a program may do", 0, ""),
    1: ("a sum that does not fit", 134, "sk: a number does not fit"),
    2: ("a difference below 0", 134, "sk: a number does not fit"),
    3: ("a u32 of what is none", 134, "sk: a number does not fit"),
    4: ("an index past the end", 134, "sk: 3 of 3"),
    5: ("a part past the end", 134, "sk: 5 of 3"),
    6: ("a division by 0", 134, "sk: a division by 0"),
    7: ("a shift past the width", 134, "sk: a shift by more than there is"),
    8: ("a quotient that does not fit", 134, "sk: a number does not fit"),
    9: ("an index past what a Vec has", 134, "sk: 5 of 3"),
    10: ("fatal", 1, "the words of it 7"),
}
# With those of tst/sk/runtime.sk, and with those of tst/sk/gc.sk.
RUNS = {
    **RUNS_ALL,
    20: ("a second delete", 134, "sk: deleted twice"),
    21: ("some bits of a number that is more", 134, "sk: a number does not fit"),
}
RUNS_GC = {
    **RUNS_ALL,
    20: ("a choice of a union of none", 1, "sk: a Tree of none"),
}


# Programs of what they say alone, with nothing of lib/sk: a Vec, an each and a
# take of one's own, and what is an error where there is none.
ALONE = {
    "": None,
    """
extern fn take(what: *mut A) -> A

type Each<A> = fn(give: fn(x: A) -> bool)

struct Vec<A>:
    at: usize
    n:  usize

fn destroy(v: *mut Vec<A>):
    c.free(cast<?*mut void>(v.at))

fn construct(v: *mut Vec<A>, items: Each<A>):
    for x in items:
        v.at = cast<usize>(c.realloc(cast<?*mut void>(v.at), (v.n + 1) * sizeof(A)))
        v.n += 1
        slice(cast<?*mut A>(v.at), v.n)[v.n - 1] = x

fn each(v: *Vec<A>) -> A:
    for i in 0..v.n:
        yield slice(cast<?*A>(v.at), v.n)[i]

fn sum(n: u32) -> u32:
    v = Vec(x * x for x in 0..n)
    w = take(&v)
    all: u32 = 0

    for x in w:
        all += x

    return all
""": None,
    "fn f(a: []u8) -> u32:\n    n: u32 = 0\n    for x in a:\n        n += x\n    return n": "a for goes through numbers, low..high, what a function yields, or what has an each()",
    "fn f(a: *mut u32) -> u32:\n    return take(a)": "no function is named take",
    "fn f(a: Vec<u32>):\n    return": "no type is named Vec",
}
# With a GC, and its library.
COMMON_GC = """
struct Node:
    number: u64
    next: ?*Node
    of: Vec<*Node>

struct Tree:
    is: Any

struct View:
    of: *Node
    name: []u8

struct Held:
    fd: i32

fn destroy(h: *mut Held):
    c.close(h.fd)

fn node(number: u64) -> *mut Node:
    return new Node:
        number = number

@export_c(main)
fn main(args: []cstr) -> i32:
    return i32(args.count)
"""
WRONG_GC = {
    # What new makes is kept, and nothing else a pointer is to.
    "var kept: ?*Node\n\nfn f(n: *Node):\n    kept = n": None,
    "var kept: *Node": "kept is given no value: there is no *Node of zeros, *Node is one",
    "type Other = List<u32>\n\nstruct List<T>:\n    of: T\n    next: ?*List<T>\n\nvar kept: ?*Other\n\nfn f():\n    kept = new Other(1, kept)": None,
    "fn f(v: *mut Vec<*Node>, n: *mut Node):\n    v.pushBack(n)": None,
    "fn f(v: *mut Vec<*mut Node>, n: *Node):\n    v.pushBack(n)": "this is a *Node, and a *mut Node is needed, by pushBack(v: *mut Vec<T>, item: T)",
    "fn f() -> *u64:\n    n = node(1)\n    return &n.number": None,
    "struct Kept:\n    at: *u64\n\nvar kept: Vec<Kept>": "an Array keeps no Kept: a pointer is a parameter's or a local's, and Kept.at is *u64",
    "struct Kept:\n    at: *u64\n\nfn f(n: *Node) -> *Kept:\n    return new Kept(&n.number)": "new makes no Kept, which would be kept: Kept.at is *u64",
    "struct Kept:\n    name: []u8\n\nvar kept: Kept": "a global keeps no pointer: Kept.name is []u8",
    "struct Other:\n    a: u32\n\nvar kept: ?*Other": "a global keeps no pointer: *Other is one",
    "fn f() -> *u32:\n    x: u32 = 1\n    return &x": "a pointer returned: it may be to x, which ends before that",
    "fn f(n: *Node) -> View:\n    a: [4]u8\n    return View(n, a.part(0, 2))": "a pointer returned: it may be to a",
    "fn f() -> u64:\n    n: Node\n    return n.number": "a Node is made by new, and a ref may be of it: there is no value of it, only a *Node",
    "fn make(x: T) -> *T:\n    return new T(x)\n\nstruct Other:\n    a: u32\n\nfn f() -> *Other:\n    return make(Other(1))": "new makes a struct by its name with a GC",
    # Nobody ends what it keeps.
    "fn f() -> *Held:\n    return new Held(1)": "new makes no Held: a GC ends nothing it keeps, and a destroy is called for that",
    "fn f():\n    v: Vec<Held>\n    v.clear()": "an Array destroys none of what is in it: no Array of Held, which is an owner",
    "fn f():\n    v: Vec<Vec<u8>>\n    v.added().pushBack(1)": None,
    "fn f(v: *Vec<u8>):\n    w = *v\n    w.clear()": "a Vec<u8> is not copied: say where it is, &x, or take it from there, take(&x)",
    "fn f(n: *Node):\n    v = n.of\n    v.clear()": "a Vec<*Node> is not copied",
    "fn f(a: []mut Vec<u8>, b: []Vec<u8>):\n    a.copy(b)": "a Vec<u8> is not copied",
    "fn f(v: *mut Vec<*Node>):\n    v.resize(4)": "zero is given no value: there is no *Node of zeros",
    "fn f(v: *mut Vec<u8>):\n    v.count = 1": "count is what a Vec<u8> knows of its memory: only its file changes it",
    "extern fn delete(p: *mut T)": "the compiler makes no delete with a GC",
    "extern struct Ref<T>": "the compiler makes no Ref with a GC: an extern struct is Array<T> or Any",
    # It moves what it has.
    "fn f(n: *Node) -> usize:\n    return cast<usize>(n)": "no cast is of a *Node: a GC has it, and moves it",
    "fn f(n: usize) -> ?*Node:\n    return cast<?*Node>(n)": "no cast is of a *Node: a GC has it, and moves it",
    "fn f(n: *mut Node):\n    c.free(n)": "C is given no *mut Node as a *mut void: a GC has it, and moves it",
    "fn f(b: *mut Vec<u8>):\n    c.read(0, b.all().items, b.size())": None,
    # An Any.
    "fn f(n: *mut Node) -> bool:\n    t = Tree(n.any())\n    return t.is.as<Node>() == n": None,
    "fn f(x: *mut u32) -> Any:\n    return x.any()": "an Any is of what new makes, and nothing makes a u32 so",
    "fn f(x: Any) -> ?*View:\n    return x.as<View>()": "an Any is of what new makes, and nothing makes a View so",
    "fn f(n: *Node) -> Any:\n    return n.any()": "this is a *Node, and a *mut T is needed, by any(p: *mut T) -> Any",
}

# What only the Python has not: main calls f().
WRONG_PYTHON = {
    "fn f():\n    n = node(1)\n    n.next = n": None,
    "fn f():\n    c.fork()": "the Python has no c.fork: bin/shiton/rt.py is where it would be",
    "fn f():\n    n = node(1)\n    need(sizeof(Vec<u8>) > n.number)": "the Python does not know how large a Vec<u8> is",
    "fn f():\n    need(cast<usize>(c.strerror(1)) > 0)": "the Python has no cast of a ?*mut u8 to a u32",
}
MAIN_PYTHON = """
fn need(right: bool):
    if not right:
        c.abort()

@export_c(main)
fn main(args: []cstr) -> i32:
    f()
    return 0
"""

MAIN = """
@export_c(main)
fn main(args: []cstr) -> i32:
    return i32(args.count)
"""


def compiled(names, gc, *texts, to=cpp):
    trees = [Parser("text %d" % i, text + "\n").file() for i, text in enumerate(texts)]

    return to.write(check.Program(trees, names, gc), "wrong")


def rejections(names):
    failed = 0
    programs = []

    for of, gc, paths, common, to in (
        (WRONG, False, CORE, COMMON, cpp), (ALONE, False, [], MAIN, cpp), (WRONG_GC, True, CORE_GC, COMMON_GC, cpp),
        (WRONG_PYTHON, True, CORE_GC, COMMON_GC[:COMMON_GC.index("@export_c")] + MAIN_PYTHON, python),
    ):
        others = [*(path.read_text() for path in paths), common]
        programs += [(text, want, gc, others, to) for text, want in of.items()]

    for text, want, gc, others, to in programs:
        try:
            compiled(names, gc, *others, text, to=to)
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


def here(*program):
    """What a program of this machine does in each of its cases."""
    of = [subprocess.Popen([*program, str(case)], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE) for case in RUNS_GC]
    ends = [one.communicate() for one in of]
    return [(one.returncode, *said) for one, said in zip(of, ends)]


def unlike(name, status, says, got, out, err):
    """Says that a case does what it is not to."""
    first = err.decode().splitlines()[0] if err else ""

    if (got, first) == (status, says) and not out:
        return ""

    said = "%s: status %d, not %d: %r, not %r\n%s" % (name, got, status, first, says, err.decode())
    print(said)
    return said


def runs(vm, rootfs, program, gc, of_python):
    failed = 0
    module, with_gc = Path(program).read_bytes(), Path(gc).read_bytes()
    programs = [("runtime", module, [str(case)], b"") for case in RUNS] + [("gc", with_gc, [str(case)], b"") for case in RUNS_GC]
    ends = [*system.run(vm, rootfs, programs), *here(sys.executable, "-B", of_python)]

    for (name, status, says), (got, out, err) in zip([*RUNS.values(), *RUNS_GC.values(), *RUNS_GC.values()], ends, strict=True):
        failed += bool(unlike(name, status, says, got, out, err))

    return failed


def header(got):
    """The names of tst/sk/c/include/odd.h are those of tst/sk/c/names.json."""
    want = Path(__file__).resolve().parent / "sk" / "c" / "names.json"
    lines = list(difflib.unified_diff(want.read_text().splitlines(), Path(got).read_text().splitlines(), str(want), "got", lineterm="", n=0))
    print("\n".join(lines), end="\n" * bool(lines))
    return bool(lines)


def main():
    if len(sys.argv) != 8:
        raise SystemExit(__doc__)

    failed = rejections(Names(sys.argv[6:])) + styles() + runs(*sys.argv[1:6]) + header(sys.argv[7])
    wrong, ran = len(WRONG) + len(ALONE) + len(WRONG_GC) + len(WRONG_PYTHON), len(RUNS) + 2 * len(RUNS_GC)
    print("%d wrong programs, %d styles, %d runs: %s" % (wrong, len(STYLE), ran, "%d failed" % failed if failed else "OK"))
    sys.exit(bool(failed))


if __name__ == "__main__":
    main()
