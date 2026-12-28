#!/usr/bin/env python3
"""The language, as its compiler has it, bin/shiton: what it does not let a
program say, where, and in which words; the style it wants a file in; and what a
program of tst/sk does when it runs, the ends of it the language has among that,
in the system, there again with a collection at each new, and as Python here;
and of the tagged unions in tst/sk/shapes.sk; and what bin/shiton/c.py says of a
header of C's.

    test_sk.py <vm> <vm with chaos> <rootfs> <run> <shiton> <kernel.json> <names.json of tst/sk/c>
"""
import difflib
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True

import system  # noqa: E402

PARTS = min(16, os.cpu_count() or 1)
ROOT = Path(__file__).resolve().parent.parent
LIBRARY = ROOT / "lib" / "sk"
# The library, by the names an error says of its files.
CORE = [(path.name, path.read_text()) for path in sorted(LIBRARY.glob("*.sk"))]

COMMON = """
struct Node:
    number: u64
    text: Buffer
    next: ?*Node
    of: Vec<*Node>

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

@entry
fn main(args: []Str) -> i32:
    return i32(args.size())
"""

# What a program says, and what the compiler says of it: where, and why it is none.
# One of None is right.
WRONG = {
    # Numbers.
    "fn f(a: u64) -> u32:\n    return a": "2:12: this is a u64, and a u32 is needed: say u32(...)",
    "fn f(a: i32, b: u32) -> bool:\n    return a < b": "2:14: an i32 and a u32: neither has every value of the other. Say which it is, i32(...)",
    "fn f(a: i32, b: u32) -> i64:\n    return a + b": "2:14: an i32 and a u32: neither has every value of the other. Say which it is, i32(...)",
    "fn f() -> u8:\n    return 256": "2:12: 256 is no u8",
    "fn f() -> u32:\n    return u32(-1)": "2:12: -1 is no u32",
    "const BIG = u32(1 << 32)": "1:13: 4294967296 is no u32",
    "fn f(a: u32) -> u32:\n    return a << 32": "2:14: a shift by 32 of a u32",
    "fn f(a: u32) -> u32:\n    return a / 0": "2:14: a division by 0",
    "fn f(a: u32) -> u32:\n    return -a": "2:12: a u32 has no sign",
    "fn f(a: u32) -> u32:\n    return a + true": "2:14: this is of numbers, not of a bool",
    "fn f(a: u32) -> bool:\n    return a > 300u8": "2:16: 300u8 is no number",
    "fn f(a: u32) -> bool:\n    return a > u8(300)": "2:16: 300 is no u8",
    "fn f(a: u32) -> bool:\n    return a < 2 < 3": "2:18: a comparison of a comparison: say which with and",
    "const MODE = 0777": "1:14: a number of base 8 is written in hex: 0x1ff",
    # Names.
    "fn f():\n    cuont = 1": "2:5: cuont is never read",
    "fn f(n: *mut Node):\n    v = new Node\n    v.number = 1": None,
    "fn f():\n    x = u32(1)": "2:5: x is never read",
    "fn f() -> u32:\n    return nothing": "2:12: nothing is named nothing",
    "fn f(a: u32):\n    a: u32": "2:5: a is there already",
    "fn f():\n    a: u32 = 1": "2:12: no type is said with =: say x = T(...)",
    "const BIG: u32 = 1": "1:10: a const has no : T: say const X = T(...)",
    "var X: u32 = 1": "1:12: no type is said with =: say var X = T(...)",
    "var x: u32": "1:5: x is not UPPER_SNAKE_CASE: a global is XYZ_ABC",
    "const FooBar = 1": "1:7: FooBar is not UPPER_SNAKE_CASE: a global is XYZ_ABC",
    "const FOO_ = 1": "1:7: FOO_ is not UPPER_SNAKE_CASE: a global is XYZ_ABC",
    "const FOO__BAR = 1": "1:7: FOO__BAR is not UPPER_SNAKE_CASE: a global is XYZ_ABC",
    "enum:\n    foo": "2:5: foo is not UPPER_SNAKE_CASE: a global is XYZ_ABC",
    "enum:\n    FooBar": "2:5: FooBar is not UPPER_SNAKE_CASE: a global is XYZ_ABC",
    "const XYZ_ABC = 1\nvar A1_B2: u32": None,
    "const X = 1\n\nfn f():\n    X = 2": "4:5: this is no place to put a value in",
    "fn f(X: u32):\n    return": "1:6: X is not camelCase: a local is camelCase",
    "fn f(foo_bar: u32):\n    return": "1:6: foo_bar is not camelCase: a local is camelCase",
    "fn f():\n    Foo = 1": "2:5: Foo is not camelCase: a local is camelCase",
    "fn f():\n    foo_bar = 1": "2:5: foo_bar is not camelCase: a local is camelCase",
    "fn f():\n    _x = 1": "2:5: _x is not camelCase: a local is camelCase",
    "fn f():\n    x__ = 1": "2:5: x__ is not camelCase: a local is camelCase",
    "fn f():\n    for X in irange(3):\n        c.abort()": "2:9: X is not camelCase: a local is camelCase",
    "fn f(n: ?u32):\n    if X = n:\n        node(u64(X))": "2:8: X is not camelCase: a local is camelCase",
    "fn f() -> u32:\n    x_ = u32(1)\n    _ = x_\n    return x_": None,
    "var B: ?*Node\n\nfn f() -> u32:\n    return min(u32(1), 2)": None,
    "const A = 1\n\nfn f(b: u32) -> u32:\n    a = b + A\n    return a": None,
    "struct Node:\n    a: u32": "1:8: Node is there already",
    "fn number(n: *Node) -> u32:\n    return 1": "1:4: number is a field of Node: x.number would be two things",
    "fn f():\n    return\n    node(1)": "3:5: nothing comes here",
    "fn f() -> u32:\n    if main([\"a\"].all()) == 1:\n        return 1": "1:4: f ends without the u32 it gives",
    "fn f(a: u32) -> u32:\n    if a:\n        return 1": "1:4: f ends without the u32 it gives",
    "fn f():\n    3 + 4": "2:5: this says nothing by itself",
    "fn f():\n    block done:\n        node(1)": "2:5: no break is of done",
    "fn f(a: u32):\n    if a if a > 2:\n        node(1)\n    else:\n        node(2)": "4:5: an else after headers in a row: of which? Give the if a block of its own",
    # What may be none, and what throws.
    "fn f(n: *Node) -> u64:\n    return n.find().number": "2:21: this is a ?*Node, which may be none: if x = ..., or an else",
    "fn f(n: *Node) -> *Node:\n    return n.find()": "2:14: this is a ?*Node, which may be none, and a *Node is needed: if x = ..., or an else",
    "fn f(n: *Node) -> bool:\n    if n:\n        return true\n    return false": "2:8: a condition is a bool, a number or what may be none, not a *Node",
    "fn f(n: *mut Node):\n    p = n.find() else:\n        node(1)\n    _ = p.number": "2:5: this else goes on, and there is no p then: it returns, throws or breaks",
    "fn f() -> u32:\n    return fails(1)": "2:12: fails throws, and f does not say so: an else takes the error",
    "fn f():\n    throw 1": "2:5: f does not say it throws",
    "fn f(n: *Node):\n    m = n.find() else e:\n        return\n    node(m.number + u64(e))": "2:23: null says nothing of why it is",
    "fn f():\n    node(1) else:\n        return": "2:5: this neither throws nor may be none: there is no else",
    # Zeros are no *T.
    "fn f() -> u32:\n    p: *u32\n    return *p": "2:5: p is given no value: there is no *u32 of zeros, *u32 is one",
    "fn f() -> usize:\n    v: View\n    return v.name.size()": "2:5: v is given no value: there is no View of zeros, View.of is *Node",
    "fn f() -> usize:\n    v = View:\n        name = \"a\".all()\n    return v.name.size()": "2:9: of is not said: there is no *Node of zeros, *Node is one",
    "fn f(n: *Node) -> usize:\n    v = View:\n        of = n\n    return v.name.size()": None,
    "fn f(n: *Node) -> u64:\n    all = [2]*Node:\n        [1] = n\n    return all[0].number": "2:11: [0] is not said: there is no *Node of zeros, *Node is one",
    "fn f():\n    call: fn()\n    call()": "2:5: call is given no value: there is no fn() of zeros, fn() is one",
    "struct Two:\n    a: *u32\n    b: *u32\n\nfn construct(t: *mut Two, x: *u32):\n    t.a = x\n    t.b = x\n\nfn f(x: *u32) -> u32:\n    return *Two(x).a": None,
    "struct Two:\n    a: *u32\n    b: *u32\n\nfn construct(t: *mut Two, x: *u32):\n    t.a = x\n\nfn f(x: *u32) -> u32:\n    return *Two(x).a": "5:4: this construct never says t.b, which there are no zeros of: Two.a is *u32",
    "struct Two:\n    a: *u32\n    b: *u32\n\nfn construct(t: *mut Two, x: *u32):\n    t.a = x\n    t.b = t.a\n\nfn f(x: *u32) -> u32:\n    return *Two(x).a": "7:5: t.b is said before this: it is of zeros, and Two.a is *u32 has none",
    "struct One:\n    a: *u32\n\nfn construct(o: *mut One, x: *u32):\n    if *x:\n        o.a = x\n    else:\n        return\n\nfn f(x: *u32) -> u32:\n    return *One(x).a": "5:5: o.a is said before this: it is of zeros, and One.a is *u32 has none",
    "struct One:\n    a: *u32\n\nfn construct(o: *mut One, x: *u32):\n    if *x:\n        return\n    o.a = x\n\nfn f(x: *u32) -> u32:\n    return *One(x).a": "5:5: o.a is said before this: it is of zeros, and One.a is *u32 has none",
    # Unified pointers (*T, []T, closures) and escape analysis.
    "var KEPT: ?*Node\n\nfn f(n: *Node):\n    KEPT = n": None,
    "var KEPT: *Node": "1:5: KEPT is given no value: there is no *Node of zeros, *Node is one",
    "type Other = List<u32>\n\nstruct List<T>:\n    of: T\n    next: ?*List<T>\n\nvar KEPT: ?*Other\n\nfn f():\n    KEPT = new Other(1, KEPT)": None,
    "fn f(v: *mut Vec<*Node>, n: *mut Node):\n    v.pushBack(n)": None,
    "fn f(v: *mut Vec<*mut Node>, n: *Node):\n    v.pushBack(n)": "2:16: this is a *Node, and a *mut Node is needed, by pushBack(v: *mut Vec<T>, item: T)",
    "fn f() -> *u64:\n    n = node(1)\n    return &n.number": None,
    "struct Saved:\n    at: *u64\n\nvar SAVED: Vec<Saved>": None,
    "struct Saved:\n    at: *u64\n\nfn f(n: *Node) -> *Saved:\n    return new Saved(&n.number)": None,
    "struct Saved:\n    name: []u8\n\nvar SAVED: Saved": None,
    "struct Other:\n    a: u32\n\nvar KEPT: ?*Other": None,
    "var NAMES: [2]Str": None,
    "var PTRS: [2]*Node": "1:5: PTRS is given no value: there is no [2]*Node of zeros, *Node is one",
    "const NAMES = [\"a\", \"b\"]\n\nfn f(i: u32) -> Str:\n    return NAMES[i]": None,
    "struct Many:\n    all: Vec<View>": None,
    "fn f(v: *mut Vec<*u32>):\n    return": None,
    "fn f(n: *Node):\n    v = new View:\n        of = n\n        name = \"a\".all()\n    v.of = n": None,
    "fn f(v: *mut View, n: *Node):\n    v.of = n": None,
    "fn f(v: *mut View, s: []u8):\n    v.name = s": None,
    "fn f() -> *u32:\n    x = u32(1)\n    return &x": None,
    "fn f() -> *u32:\n    x = u32(1)\n    p = &x\n    return p": None,
    "fn g(p: *u32) -> *u32:\n    return p\n\nfn f() -> *u32:\n    x = u32(1)\n    return g(&x)": None,
    "fn f() -> []u8:\n    b: Buffer\n    return b.all()": None,
    "fn f() -> View:\n    a: [4]u8\n    n = node(1)\n    return View:\n        of = n\n        name = a.part(0, 2)": None,
    "fn f(n: *Node) -> *Node:\n    p = n\n    loop:\n        if p.next == null:\n            return p\n        q: [1]u32\n        r = &q\n        if (*r)[0]:\n            return p": None,
    "fn f(a: *u32) -> u32:\n    p = a\n    if a[0]:\n        return 1\n    return *p": "3:9: a *T is to one T: an index is of an array, a slice, @vec or @map",
    "fn f(a: *u32) -> u32:\n    p = a\n    if *a:\n        x = u32(1)\n        p = &x\n    return *p": None,
    "fn f() -> u32:\n    x = u32(1)\n    tail g(&x)\n\nfn g(p: *u32) -> u32:\n    return *p": None,
    "fn f(a: *mut ?*u32, b: *mut ?*u32):\n    swap(a, b)": None,
    # What is not to be changed.
    "fn f(n: *Node):\n    n.number = 1": "2:7: what is behind a *T, with no mut, is not to be changed",
    "fn wipe(b: *mut Buffer) b.clear()\n\nfn f(n: *Node):\n    n.text.wipe()": "4:12: wipe changes what it is of, and this is not to be changed: wipe(b: *mut Vec<u8>)",
    "fn f(n: *Node):\n    n.text.clear()": "2:12: none of these takes (Vec<u8>)\n    clear(m: *mut HashMap<K, V>)\n    clear(m: *mut Map<K, V>)\n    clear(r: *mut Ring<T>)\n    clear(v: *mut Vec<T>)",
    "fn f():\n    for i in irange(3):\n        i = 2": "3:9: i is not to be changed",
    "const THREE = [3]u32:\n    [0] = 1\n\nfn f():\n    THREE[0] = 2": "5:10: THREE is not to be changed",
    "fn f():\n    find(node(1)) = null": "2:5: this is no place to put a value in",
    # Reference-header containers, what new makes, and GC rules.
    "fn f(n: *mut Node):\n    b = n.text\n    b.clear()": None,
    "fn f(b: Buffer):\n    b.clear()": None,
    "fn f(a: []mut Buffer, b: []Buffer):\n    a.copy(b)": None,
    "fn f():\n    v: Vec<Vec<u8>>\n    v.added().pushBack(1)": None,
    "fn f():\n    n: Node\n    n.text.clear()": None,
    "fn make(x: T) -> *T:\n    return new T(x)\n\nstruct Other:\n    a: u32\n\nfn f() -> *Other:\n    return make(Other(1))": None,
    "struct TreeNode:\n    kids: Vec<TreeNode>\n\nfn f(t: TreeNode) -> usize:\n    return t.kids.size()": None,
    "struct Tree2:\n    left: Tree2": "2:5: a Tree2 has a Tree2 in it, which has no end: put it behind a *Tree2",
    "struct A:\n    b: B\n\nstruct B:\n    a: [2]A": "2:5: a B has a B in it, which has no end: put it behind a *B",
    "fn g() -> Buffer:\n    b: Buffer\n    return b\n\nfn f() -> usize:\n    return g().all().size()": "6:16: none of these takes (Vec<u8>)\n    all(a: *Array<T>) -> []T\n    all(a: *mut Array<T>) -> []mut T\n    all(s: []T) -> []T\n    all(s: []mut T) -> []mut T\n    all(s: Str) -> []u8\n    all(v: *Vec<T>) -> []T\n    all(v: *mut Vec<T>) -> []mut T",
    "fn f(v: *mut Vec<*Node>):\n    v.resize(4)": "2:7: zero is given no value: there is no *Node of zeros, *Node is one\n    in zeroSlice of T = *Node, mem_generic.sk:25:9\n    in resize of T = *Node, vec_generic.sk:102:13",
    "fn f(a: *mut Array<*Node>):\n    a.resize(4)": "2:7: zero is given no value: there is no *Node of zeros, *Node is one\n    in resize of T = *Node, array_generic.sk:28:9",
    "fn f(v: *mut Vec<*Node>) -> ?*Node:\n    return v.pop()": None,
    # Casts and C interop with unified pointers.
    "@unsafe\nfn f(n: *Node) -> usize:\n    return cast<usize>(n)": None,
    "@unsafe\nfn f(n: usize) -> ?*Node:\n    return cast<?*Node>(n)": None,
    "@unsafe\nfn f(n: *mut Node):\n    c.fclose(n)": "3:14: this is a *mut Node, and a ?*mut c.__sFILE is needed",
    "@unsafe\nfn f(n: *mut Node):\n    c.printf(null, n)": None,
    "@unsafe\nfn f(b: *mut Vec<u8>):\n    c.read(0, b.all().items(), b.size())": None,
    # Calls.
    "fn f(a: u32):\n    return\n\nfn f(a: u64):\n    return\n\nfn g():\n    f(0)": "8:5: each of these takes (a number), and none is of less than the others\n    f(a: u32)\n    f(a: u64)",
    "fn f(a: u32):\n    return\n\nfn f(b: u32):\n    return": "4:4: f(b: u32) is there already, at text:1",
    "fn f(a: u64):\n    return\n\nfn g(a: u32):\n    f(a)": "5:7: this is a u32, and a u64 is needed: say u64(...), by f(a: u64)",
    "fn f(a: *T, b: T):\n    return\n\nfn f(a: T, b: *T):\n    return\n\nfn g(a: *u32):\n    f(a, a)": "8:5: none of these takes (*u32, *u32)\n    f(a: *T, b: T)\n    f(a: T, b: *T)",
    "fn f():\n    node(1, 2)": "2:5: node takes 1, not 2: node(number: u64) -> *mut Node",
    "fn f():\n    node(1).nothing()": "2:13: no function is named nothing",
    "fn f():\n    view = View(node(1))\n    node(view.of.number)": "2:12: View has 2 fields, not 1",
    "fn f(n: *Node) -> u32:\n    return n.nothing": "2:14: a Node has no nothing",
    # What a function yields.
    "fn g(n: u32) -> u32:\n    yield n\n\nfn f() -> u32:\n    return g(1)": "5:12: this is an Iter<u32>, and a u32 is needed",
    "fn g(n: u32) -> u32:\n    yield n\n\nfn f():\n    g(1)": "5:5: this says nothing by itself",
    "fn g(n: u32) -> u32:\n    yield n\n\nfn f():\n    h = g\n    h(1)": "5:9: g yields: it is what a for goes through",
    "type H = fn(n: u32) -> u32\n\nfn g(n: u32) -> u32:\n    yield n\n\nfn f():\n    h = H(g)\n    h(1)": "7:11: this is g, and a fn(u32) -> u32 is needed",
    "fn g(n: u32):\n    yield n": None,
    "fn g(n: u32) -> Unit:\n    yield n": "2:5: g says what it yields: fn g(...) -> T",
    "fn g(n: u32) -> u32:\n    yield n\n    return n": "3:5: g yields what it gives: its return has no value",
    "fn g(n: u32) -> u32:\n    if n:\n        return\n    yield n": None,
    "fn g(n: u32) -> u8:\n    yield n": "2:11: this is a u32, and a u8 is needed: say u8(...)",
    "fn g(n: u32) -> *u32:\n    x = n\n    yield &x\n\nfn f() -> u32:\n    for x in g(1):\n        y = x\n        return *y\n    return 0": None,
    "struct Own:\n    n: u32\n    v: Buffer\n\nfn own(n: u32) -> *mut Own:\n    o: Own\n    o.n = n\n    yield &o\n\nfn f() -> usize:\n    v: Buffer\n    for o in own(1):\n        v = o.v\n    w = Vec(o.n for o in own(1))\n    return v.size() + w.size()": None,
    "struct Own:\n    n: u32\n    v: Buffer\n\nfn own(n: u32) -> *mut Own:\n    o: Own\n    o.n = n\n    yield &o\n\nfn f(q: *mut Own) -> *mut Own:\n    for o in own(1):\n        return o\n    return q": None,
    "struct Own:\n    n: u32\n    v: Buffer\n\nfn own(n: u32) -> *mut Own:\n    o: Own\n    o.n = n\n    yield &o\n\nfn f(q: *u32) -> u32:\n    x = q\n    for o in own(1):\n        x = &o.n\n    return *x": None,
    "struct Own:\n    n: u32\n    v: Buffer\n\nfn own(n: u32) -> *mut Own:\n    o: Own\n    o.n = n\n    yield &o\n\nfn on(n: u32) -> *mut Own:\n    for o in own(n):\n        yield o\n\nfn f(q: *mut Own) -> *mut Own:\n    for o in on(1):\n        return o\n    return q": None,
    "struct Own:\n    n: u32\n    v: Buffer\n\nfn own(n: u32) -> *mut Own:\n    o: Own\n    o.n = n\n    yield &o\n\nfn f(q: *mut Own) -> *mut Own:\n    for o in (o for o in own(1)):\n        return o\n    return q": None,
    "struct Own:\n    n: u32\n    v: Buffer\n\nfn own(n: u32) -> *mut Own:\n    o: Own\n    o.n = n\n    yield &o\n\nfn first(i: Iter<*mut Own>, q: *mut Own) -> *mut Own:\n    for o in i:\n        return o\n    return q\n\nfn f(q: *mut Own) -> *mut Own:\n    return first(own(1), q)": None,

    # Escaping pointers from functions and loops.
    "struct Made:\n    n: u32\n\nfn made(p: *u32) -> *mut Made:\n    m = new Made:\n        n = *p\n    return m\n\nfn f() -> *mut Made:\n    n = u32(1)\n    return made(&n)": None,
    "struct Made:\n    n: u32\n\nfn made(p: *u32) -> (*mut Made, u32):\n    m = new Made:\n        n = *p\n    return (m, u32(1))\n\nfn f() -> (*mut Made, u32):\n    n = u32(1)\n    return made(&n)": None,
    "struct Made:\n    n: u32\n\nfn made(p: *u32) -> (*mut Made, *u32):\n    m = new Made:\n        n = *p\n    return (m, p)\n\nfn f() -> (*mut Made, *u32):\n    n = u32(1)\n    return made(&n)": None,
    "struct Made:\n    n: u32\n\nfn made(p: *mut Made) -> *mut Made:\n    return p\n\nfn f() -> *mut Made:\n    m: Made\n    return made(&m)": None,
    "fn g(n: *Node) -> *Node:\n    yield n\n\nfn f(n: *Node) -> *Node:\n    for x in g(n):\n        return x\n    return n": None,
    "fn g(p: *u32) -> *u32:\n    yield p\n\nfn f(n: *u32) -> *u32:\n    y = u32(1)\n    for x in g(&y):\n        return x\n    return n": None,
    "fn g(n: u32) -> u32:\n    yield n\n    tail fails(n)": "3:5: g yields: no call is the last",
    "fn g(n: u32) -> u32:\n    yield n\n\nfn f(n: u32) -> u32:\n    for x in g(n):\n        tail f(x)\n    return n": None,
    "fn g(n: u32) throws -> u32:\n    yield fails(n)\n\nfn f():\n    for x in g(1):\n        node(x + 1)": "5:14: g throws, and f does not say so: an else takes the error",
    "fn g(n: u32) -> u32:\n    yield n\n\nfn f():\n    for a, b in g(1):\n        node(a + b)": "5:9: a for is given a u32 here, not 2 values",
    "fn f():\n    for a, b in irange(3):\n        node(1)": "2:9: a for is given a u32 here, not 2 values",
    "fn f():\n    for a in 7:\n        node(1)": "2:14: a for goes through what a function yields, or what has an each(): not a number",
    "fn f(n: *Node):\n    for a in n:\n        node(1)": "2:14: none of these takes (*Node)\n    each(m: *Map<K, V>) -> (K, V)\n    each(r: *Ring<T>) -> T\n    each(s: []T) -> T\n    each(v: *Vec<T>) -> T",
    "fn f(v: *Vec<u32>):\n    for x in v:\n        x += 1": "3:9: x is not to be changed",
    "fn f(v: *Vec<u32>):\n    for x in v:\n        node(1)": "2:9: x is never read",
    "fn f(n: *Node):\n    for b in [n.text]:\n        node(u64(b.size()))": None,
    # A list of them.
    "fn f(v: *Vec<u32>) -> Vec<u32>:\n    return Vec(x * 2 for x in v if x > 1)": None,
    "fn f(v: *Vec<u32>) -> Vec<u8>:\n    return Vec(x for x in v)": "2:12: this is a Vec<u32>, and a Vec<u8> is needed",
    "fn f(n: *u32):\n    v = Vec(n for i in irange(3) if i)\n    node(u64(v.size()))": None,
    "fn f(n: *Node):\n    v = Vec(n.text for i in irange(3) if i)\n    node(u64(v.size()))": None,
    "fn f() -> Vec<u32>:\n    return Vec(fails(i) for i in irange(3))": "2:12: Vec throws, and f does not say so: an else takes the error",
    "fn f() -> Vec<u32>:\n    return Vec(i for i in irange(3), 4)": "2:36: what a for gives goes on with a for or an if, or ends: ')' is needed here, not ','",
    "fn f() -> Vec<u32>:\n    return [i for i in irange(3)]": "2:15: [a, b] is an array of so many: what comes of a for is made a list of by its type, Vec(x for x in y)",
    "fn total(items: Iter<u32>) -> u32:\n    n = u32(0)\n    for x in items:\n        n += x\n    return n\n\nfn f() -> u32:\n    return total(4, i for i in irange(3))": "8:23: what a for gives is in brackets of its own when it is not all that is given: f(a, (x for x in y))",
    "fn total(items: Iter<u32>) -> u32:\n    n = u32(0)\n    for x in items:\n        n += x\n    return n\n\nfn f(v: *Vec<u32>) -> u32:\n    return total(x + 1 for x in v)": None,
    "fn total(items: Iter<u32>) -> u32:\n    n = u32(0)\n    for x in items:\n        n += x\n    return n\n\nfn f(v: *Vec<u32>) -> u32:\n    it = (x + 1 for x in v)\n    return total(it) + total(it)": None,
    "fn total(items: Iter<u32>) -> u32:\n    n = u32(0)\n    for x in items:\n        n += x\n    return n\n\nfn f() -> u32:\n    return total(i for i in irange(3))": None,
    "fn total(items: Iter<u32>) -> u32:\n    n = u32(0)\n    for x in items:\n        n += x\n    return n\n\nfn f() -> u32:\n    return total(1 for i in irange(3) if i)": None,
    "fn total(items: Iter<u32>) -> u32:\n    n = u32(0)\n    for x in items:\n        n += x\n    return n\n\nfn g(n: u32) -> u32:\n    yield n\n\nfn f() -> u32:\n    return total(g(1))": None,
    "fn f() -> Iter<u32>:\n    return (i for i in irange(3))": None,
    "fn g(n: u32) -> u32:\n    yield n\n\nfn f() -> Iter<u32>:\n    return g(1)": None,
    "fn f(n: u32) -> u32:\n    it: ?Iter<u32>\n    if n:\n        it = (i for i in range(n))\n    if of = it:\n        for x in of:\n            return x\n    return 0": None,
    "struct Saved:\n    it: Iter<u32>\n\nfn f(k: *mut Saved):\n    k.it = (i for i in irange(3))": None,
    "struct Saved:\n    it: Iter<u32>\n\nfn f() -> *mut Saved:\n    return new Saved(i for i in irange(3))": None,
    "fn f(it: Iter<u32>) -> Iter<u32>:\n    return it": None,
    "fn f(p: *u32) -> *u32:\n    y = u32(1)\n    for x in (q for i in irange(3) if i if q = find2(&y)):\n        return x\n    return p\n\nfn find2(p: *u32) -> ?*u32:\n    return p": None,
    "struct Box:\n    n: u32\n    m: u32\n\nfn f() -> Box:\n    return Box(1, 2)": None,
    "struct Box:\n    n: u32\n    m: u32\n\nfn f() -> Box:\n    return Box(1)": "6:12: Box has 2 fields, not 1",
    "struct Box:\n    n: u32\n    m: u32\n\nfn construct(b: *mut Box, n: u32):\n    b.n = n\n    b.m = n\n\nfn f() -> u32:\n    b = Box(1)\n    d = Box(1, 2)\n    return b.n + d.m": None,
    "struct Box:\n    n: u32\n    m: u32\n\nfn construct(b: *mut Box, n: u32):\n    b.n = n\n    b.m = n\n\nfn f() -> u32:\n    b = Box(1, 2, 3)\n    return b.n": "10:9: none of these takes (a number, a number, a number)\n    construct(b: *mut Box, n: u32)\n    Box(n: u32, m: u32)",
    "struct Box:\n    n: u32\n    m: u32\n\nfn construct(b: *mut Box, n: u32):\n    b.n = n\n\nfn f() -> u32:\n    b: Box\n    b = 1\n    return b.n": "10:9: this is a number, and a Box is needed",
    "struct Box:\n    n: u32\n    m: u32\n\nfn construct(b: *mut Box, n: u32) -> u32:\n    return n": "5:4: construct makes what is behind its first parameter: fn construct(x: *mut T, ...), and gives nothing",
    "struct Box:\n    n: u32\n    m: u32\n\nfn construct(b: *Box, n: u32):\n    node(n)": "5:4: construct makes what is behind its first parameter: fn construct(x: *mut T, ...), and gives nothing",
    "fn construct(b: *mut u32, n: u32):\n    *b = n": "1:4: construct makes what is behind its first parameter: fn construct(x: *mut T, ...), and gives nothing",
    "struct Box:\n    n: u32\n    m: u32\n\nfn construct(b: *mut Box, n: u32) throws:\n    b.n = fails(n)\n\nfn f() -> Box:\n    return Box(1)": "9:12: Box throws, and f does not say so: an else takes the error",
    "struct Box:\n    n: u32\n    m: u32\n\nfn construct(b: *mut Box, n: u32) throws:\n    b.n = fails(n)\n\nfn f() throws -> *mut Box:\n    return new Box(1)": None,
    "fn f() -> u32:\n    v = Vec(u32(1), u32(2))\n    return v[0]": "2:9: none of these takes (u32, u32)\n    construct(v: *mut Vec<T>)\n    construct(v: *mut Vec<T>, items: []T)\n    construct(v: *mut Vec<T>, items: Iter<T>)\n    construct(v: *mut Vec<T>, items: TryIter<T>) throws",
    "fn f() -> u32:\n    v = Vec([1, 2, u32(3)])\n    return v[0]": None,
    "fn f() -> usize:\n    v = Vec([1, 2, 3])\n    return v.size()": None,
    "struct Seen:\n    of: *u32\n\nfn construct(s: *mut Seen, p: *u32):\n    s.of = p\n\nfn f(p: *u32) -> Seen:\n    return Seen(p)": None,
    "struct Seen:\n    of: *u32\n\nfn construct(s: *mut Seen, p: *u32):\n    s.of = p\n\nfn f() -> Seen:\n    y = u32(1)\n    return Seen(&y)": None,
    "struct Seen:\n    of: *u32\n\nfn construct(s: *mut Seen, p: *u32):\n    y = *p\n    s.of = &y": None,
    "fn f(n: u32) -> ?u32:\n    if n > 3:\n        return null\n    return n": None,
    "fn f(n: ?u32) -> u32:\n    return n": "2:12: this is a ?u32, which may be none, and a u32 is needed: if x = ..., or an else",
    "fn f(n: ?u32) -> u32:\n    if x = n:\n        return x\n    return 0": None,
    "fn f(n: ?u32) -> u32:\n    x = n else:\n        return 0\n    return x": None,
    "fn f(n: ?Unit):\n    if n:\n        node(1)": None,
    "fn f(n: ?Never):\n    node(1)": "1:9: a ? is of what may be there: nothing is a Never",
    "fn f(n: ?void):\n    node(1)": "1:10: no type is named void",
    "fn two(a: u32) throws -> (u32, u32):\n    if a == 0:\n        throw 5\n    return (a, a + 1)\n\nfn f(a: u32) -> u32:\n    x, y = two(a) else e:\n        return u32(e)\n    return x + y": None,
    "fn two(a: u32) throws -> (u32, u32):\n    return (a, a + 1)\n\nfn f(a: u32) -> u32:\n    x, y = two(a) else e:\n        node(u64(e))\n    return x + y": "5:5: this else goes on, and there is no x then: it returns, throws or breaks",
    "fn two(a: u32) -> (u32, u32):\n    return (a, a + 1)\n\nfn f(a: u32) -> u32:\n    x, y = two(a) else:\n        return 0\n    return x + y": "5:12: this neither throws nor may be none: there is no else",
    "fn one(a: u32) throws -> u32:\n    return a\n\nfn f(a: u32) -> u32:\n    x = one(a) else:\n        return 0\n    return x": None,
    "type Pair<T> = (T, T)\n\nfn f(p: Pair<u32>) -> u32:\n    a, b = p\n    return a + b": None,
    "type Pair<T> = (T, T)\n\nfn f(p: Pair) -> u32:\n    a, b = p\n    return a + b": "3:9: Pair is of 1 types, not of 0",
    "fn id(it: Iter<T>) -> Iter<T>:\n    return it\n\nfn f() -> Iter<u32>:\n    return id(i for i in irange(3))": None,
    "fn f(v: *mut Vec<Iter<u32>>):\n    v.pushBack((i for i in irange(3)))": None,
    "fn f(v: *mut Vec<Iter<u32>>, it: Iter<u32>):\n    v.pushBack(it)": None,
    "fn f(a: *mut Iter<u32>):\n    b = (i for i in irange(3))\n    swap(a, &b)": None,
    "var G: ?Iter<u32>\n\nfn f(it: Iter<u32>):\n    G = it": None,
    "fn f(n: u32) -> Iter<u32>:\n    yield (i for i in range(n))": None,
    "fn total(items: Iter<u32>) -> u32:\n    n = u32(0)\n    for x in items:\n        n += x\n    return n\n\nfn f(n: u32) -> u32:\n    if n == 0:\n        return 0\n    tail total(i for i in range(n))": None,
    "struct Late:\n    it: Iter<u32>\n    n: u32\n\nfn f() -> u32:\n    d = Late((i for i in irange(9)), 1)\n    return d.n": None,
    "struct Late:\n    it: Iter<u32>\n    n: u32\n\nfn f() throws -> u32:\n    d = Late((fails(i) for i in irange(9)), 1)\n    return d.n": "6:24: this is a TryIter<u32>, and an Iter<u32> is needed",
    "struct Late:\n    it: Iter<u32>\n    n: u32\n\nfn f() throws -> u32:\n    d = Late((i for i in irange(9)), 1)\n    d.it = (fails(i) for i in irange(9))\n    return d.n": "7:22: this is a TryIter<u32>, and an Iter<u32> is needed",
    "struct Late:\n    it: Iter<u32>\n    n: u32\n\nfn f(it: Iter<u32>) -> u32:\n    d = Late(it, 1)\n    return d.n": None,
    "fn f(it: TryIter<u32>) -> u32:\n    n = u32(0)\n    for x in it:\n        n += x\n    return n": "3:14: it throws, and f does not say so: an else takes the error",
    "fn f(it: TryIter<u32>) throws -> u32:\n    n = u32(0)\n    for x in it:\n        n += x\n    return n": None,
    "fn gen(n: u32) throws -> u32:\n    if n == 0:\n        throw 1\n    yield n\n\nfn f(n: u32) -> u32:\n    for x in gen(n):\n        return x\n    return 0": "7:14: gen throws, and f does not say so: an else takes the error",
    "fn gen(n: u32) throws -> u32:\n    if n == 0:\n        throw 1\n    yield n\n\nfn f(n: u32) throws -> u32:\n    for x in gen(n):\n        return x\n    return 0": None,
    "fn one() -> ?u32:\n    return null\n\nfn f() -> usize:\n    v = Vec(iter(one))\n    return v.size()": None,
    "fn one(n: u32) -> ?u32:\n    return n\n\nfn f() -> usize:\n    v = Vec(iter(one))\n    return v.size()": "5:18: this is one, and a fn() -> ?T is needed, by iter(next: fn() -> ?T) -> T",
    "type Aa<T> = (T, Aa<T>)": "1:18: Aa is of itself",
    "type Aa<T> = (T, U)": "1:18: no type is named U",
    "fn f(x: *?Buffer) -> ?Buffer:\n    return *x": None,
    "fn f(b: *mut Node) -> *mut Node:\n    return new Node(1)": "2:12: Node has 4 fields, not 1",
    "struct Held:\n    by: u32\n\nfn f():\n    h = Held(1)": "5:5: h is never read",
    "struct Held:\n    by: u32\n\nfn f():\n    _ = Held(1)\n    _ = Held(2)": None,
    "struct Held:\n    by: u32\n\nfn f() -> u32:\n    _ = Held(1)\n    return _.by": "6:12: nothing is named _",
    "struct Held:\n    by: u32\n\nfn f():\n    Held(1)": "5:5: this says nothing by itself",
    "fn f(b: *mut Node):\n    _ = b.text": None,
    "var _: u32": "1:5: _ is a local or a parameter nobody reads: it names nothing here",
    "struct Pad:\n    _: u32": "2:5: _ is a local or a parameter nobody reads: it names nothing here",
    "fn _():\n    node(1)": "1:4: _ is a local or a parameter nobody reads: it names nothing here",
    "fn f(a: u32) -> u32:\n    if a return 1\n    else return 2": None,
    "fn f(a: u32) -> u32:\n    for i in range(a) if i > 3 return i\n    return 0": None,
    "fn f(a: u32, p: *mut u32):\n    if a block _ *p = 1": None,
    "fn f(a: u32) -> u32:\n    x = fails(a) else return 0\n    fails(a) else e return u32(e)\n    fails(a) else node(1)\n    return x": None,
    "fn f(a: u32) -> u32 return a": None,
    "fn f(a: u32):\n    if a node(1)": "2:10: ':' is needed here, not 'node': what goes on from this begins with a word, as block _ is",
    "fn f(a: u32, p: *mut u32):\n    if a *p = 1": "2:13: ':' is needed here, not '=': what goes on from this begins with a word, as block _ is",
    "fn f(a: u32) -> u32:\n    for i in irange(3) if i return i\n    else return a": "3:5: an else after headers in a row: of which? Give the if a block of its own",
    "fn f() -> *mut Node:\n    return new Node number = 1": "2:21: a line ends here, not with 'number'",
    "fn f():\n    block _:\n        break _": "3:9: no block _ is around this",
    "fn call(f: fn(x: *u32) -> u32) -> u32:\n    y = u32(1)\n    return f(&y)\n\nfn f(n: u32) -> u32 return call(fn(x) return *x + n)": None,
    "fn call(f: fn(x: *u32) -> u32) -> u32:\n    y = u32(1)\n    return f(&y)\n\nfn f(n: u32) -> u32:\n    return call fn(x):\n        return *x + n": None,
    "fn call(f: fn(x: *u32) -> u32) -> u32:\n    y = u32(1)\n    return f(&y)\n\nfn f(n: u32) -> u32:\n    return call:\n        fn(x) return *x + n": None,
    "fn call(f: fn(x: *u32) -> u32) -> u32:\n    y = u32(1)\n    return f(&y)\n\nfn f() -> u32 return call(fn(a, b) return 1)": "5:27: this is fn(a, b), and a fn(*u32) -> u32 is needed, by call(f: fn(*u32) -> u32) -> u32",
    "fn call(f: fn(x: *u32) -> u32) -> u32:\n    y = u32(1)\n    return f(&y)\n\nfn f() -> u32 return call(fn(a: u32) return 1)": "5:27: this is fn(a: u32), and a fn(*u32) -> u32 is needed, by call(f: fn(*u32) -> u32) -> u32",
    "fn call(f: fn(x: *u32) -> u32) -> u32:\n    y = u32(1)\n    return f(&y)\n\nfn f() -> u32 return call(fn(a) return true)": "5:40: this is a bool, and a u32 is needed",
    "fn call(f: fn(x: *u32) -> u32) -> u32:\n    y = u32(1)\n    return f(&y)\n\nfn f() -> u32 return call(fn(a) if *a return 1)": "5:27: this function ends without the u32 it gives",
    "fn call(f: fn(x: *u32) -> u32) -> u32:\n    y = u32(1)\n    return f(&y)\n\nfn f() -> u32 return call(fn(a) return fails(*a))": "5:40: fails throws, and this function does not say so: an else takes the error",
    "fn call(f: fn(x: *u32) -> u32) -> u32:\n    y = u32(1)\n    return f(&y)\n\nfn f() throws -> u32 return call(fn(a) return fails(*a))": "5:47: fails throws, and this function does not say so: an else takes the error",
    "fn call(f: fn(x: *u32) -> u32) -> u32:\n    y = u32(1)\n    return f(&y)\n\nfn f() -> u32 return call(fn(a) throw 1)": "5:33: this function does not say it throws",
    "fn call(f: fn(x: *u32) -> u32) -> u32:\n    y = u32(1)\n    return f(&y)\n\nfn f() throws -> u32 return call(fn(a) throws return fails(*a))": "5:34: this is fn(a) throws, and a fn(*u32) -> u32 is needed, by call(f: fn(*u32) -> u32) -> u32",
    "fn apply(x: u32, f: fn(a: u32) -> u32) -> u32 return f(x)\nfn apply(x: u32, f: fn(a: u32) throws -> u32) throws -> u32 return f(x)\n\nfn f(n: u32) throws -> u32:\n    return apply(n, fn(a) return a + 1) + apply(n, fn(a) throws return fails(a))": None,
    "fn call(f: fn(x: *u32) -> u32) -> u32:\n    y = u32(1)\n    return f(&y)\n\nfn f(p: *u32) -> *u32:\n    q = p\n    n = call fn(x):\n        z = x\n        q = z\n        return 1\n\n    node(u64(n))\n    return q": None,
    "fn get(f: fn() -> *u32) -> *u32 return f()\n\nfn f() -> *u32:\n    y = u32(1)\n    return get(fn() return &y)": None,
    "fn get(f: fn() -> *u32) -> *u32 return f()\n\nfn f() -> u32:\n    p = get fn():\n        y = u32(1)\n        return &y\n\n    return *p": None,
    "fn get(f: fn() -> *u32) -> *u32 return f()\n\nfn f(q: *u32) -> *u32 return get(fn() return q)": None,
    "fn f(n: u32) -> fn() -> u32 return fn() return n": None,
    "fn f() -> fn(a: u32) -> u32 return fn(a) return a + 1": None,
    "var KEPT: ?fn() -> u32\n\nfn f(n: u32):\n    KEPT = fn() return n": None,
    "var KEPT: ?fn() -> u32\n\nfn f():\n    KEPT = fn() return 1": None,
    "fn f(n: u32):\n    v: Vec<fn() -> u32>\n    v.pushBack(fn() return n)": None,
    "fn f():\n    v: Vec<fn() -> u32>\n    v.pushBack(fn() return 1)": None,
    "fn f(q: *u32) -> *u32:\n    it = Iter<*u32> fn(put):\n        y = u32(1)\n        put(&y)\n\n    for x in it return x\n    return q": None,
    "fn g(put: fn(x: *u32) -> bool):\n    y = u32(1)\n    put(&y)\n\nfn f(q: *u32) -> *u32:\n    it = Iter<*u32>(g)\n    for x in it return x\n    return q": None,
    "fn f() -> u32:\n    g = fn(a) return a\n    return g(1)": "2:12: what is a? Nothing says it here: fn(a: T)",
    "fn f() -> i32:\n    g = fn(a: i32) return a\n    return g(1)": None,
    "fn m(f: fn(x: T) -> u32) -> u32 return 1\n\nfn f() -> u32 return m(fn(x) return 1)": "3:27: what is x? Nothing that is given here says it: fn(x: T)",
    "fn map(x: T, f: fn(x: T) -> R) -> R return f(x)\n\nfn f(a: u32) -> u64 return map(a, fn(x) return u64(x)) + map(a, fn(x) return node(1).number)": None,
    "fn run(f: fn()) f()\n\nfn f():\n    block b:\n        run(fn() break b)\n        break b": "5:18: no block b is around this",
    "fn run(f: fn()) f()\n\nfn f() -> u32:\n    run(fn() yield 1)\n    yield 2": "4:14: what yields has a name: fn f(...) -> T",
    "fn run(f: fn()) f()\n\nfn f() -> Unit run(fn() tail f())": None,
    "fn run(f: fn()) f()\n\nfn g() return\n\nfn f() run(fn() tail g())": None,
    "fn run(f: fn()) f()\n\nfn f():\n    run(fn():\n        node(1)\n    )": "5:9: no block is in brackets: what a function does there goes on from it, fn(x) return x, or it is under the call, f fn(x):",
    "fn map(x: T, f: fn(x: T) -> R) -> R return f(x)\n\nfn f(a: u32) -> u32 return map(a, fn(a) return a)": "3:38: a is there already",
    "fn f() throws:\n    defer:\n        if fails(1):\n            node(1)": "3:12: fails throws, and a defer does not: an else takes the error",
    "fn f() -> u32:\n    defer return 1\n    return 2": "2:11: a defer does not return",
    "fn f() -> u32:\n    defer yield 1\n    yield 2": "2:11: a defer does not yield",
    "fn g() return\n\nfn f():\n    defer tail g()": "4:11: a defer has no tail call",
    "fn f() throws:\n    defer throw 1": "2:11: a defer does not throw",
    "fn f():\n    block b:\n        defer break b\n        break b": "3:15: no block b is around this",
    "fn f():\n    defer:\n        block inner:\n            break inner\n        x = block:\n            break u64(1)\n        node(x)": None,
    "fn f() throws:\n    defer:\n        fails(1) else:\n            node(1)": None,
    # A value and its parts.
    "const A = [2]u32:\n    [2] = 1": "2:5: which of the 2 is this? A number the compiler knows says",
    "const A = [2]u32:\n    [1] = 1\n    [1] = 2": "3:5: [1] is said twice",
    "fn f(a: u32) -> [2]u32:\n    return {1, 2}": "2:12: a value has no braces: T(a, b), or T: and its fields under it",
    "fn f(a: [2]u32) -> u32:\n    return a[2]": "2:14: 2 of 2",
    "const A = B\n\nconst B = A": "1:7: A is given a value that is of itself",
    # A line.
    "# old": "1:1: a comment begins with //",
    "fn f():\n\treturn": "2:1: a tab: a line is indented by spaces",
    "fn f(\n    a: u32, // one\n    b: u32\n):\n    return": "2:13: a comment within brackets: it goes above the line, or after its end",

    # What a block gives, and step.
    "fn f(a: u32) -> u32:\n    x = block if a:\n        break u32(6)\n    else:\n        break 3\n    return x": None,
    "fn f(a: u32) -> u32:\n    x = a >> block if a > 9:\n        break 6\n    else if a > 5:\n        break 3\n    else:\n        break 0\n    return x": None,
    "fn f(a: u32) -> u32:\n    x = a + block if a > 9:\n        break 6\n    else:\n        break 3\n    return x": None,
    "fn f(a: u32) -> u32:\n    a_ = a\n    a_ += block if a > 9:\n        break 6\n    else:\n        break 3\n    return a_": None,
    "fn f(a: u32) -> u64:\n    x = u64(1)\n    x += block if a > 1 break 3 else break 4\n    return min(x, block if a > 1 break 3 else break 4) + (block if a > 2 break (block if a > 3 break 1 else break 2) else break 5) + u8(block if a > 1 break 3 else break 4)": None,
    "fn g(a: ?u8) -> ?u8 return a\n\nfn f(a: u32) -> ?u8:\n    x = block if a:\n        break (block if a > 1 break 3 else break 4)\n    else:\n        break 7\n    return g(block if x == 7 break 1 else break 2)": None,
    "fn f(a: u32) -> u8:\n    return (block if a > 1 break 3 else break 256)": "2:47: 256 is no u8",
    "fn f(a: u32) -> u8:\n    return (block if a > 1 break 3 else break 0) | (block if a > 2 break 0x80 else break 0) + 1": None,
    "fn f(a: u32) -> bool:\n    return (block if a > 1 break 3 else break 0) == (block if a > 2 break 3 else break 1) or (block if a > 1 break 3 else break 0) / 2 > 1": None,
    "fn f(a: u32) -> u8:\n    return (block if a > 1 break 3 else break 0) + (block if a > 2 break 253 else break 0)": "2:50: 256 is no u8",
    "fn f(a: u32) -> u32:\n    return a + (block if a > 1 break 3 else break -1)": "2:17: -1 is no u32, which it is with here",
    "fn f(a: u32) -> u8:\n    x = block -> u8 if a:\n        break 1\n    else:\n        break 300\n    return x": "5:15: 300 is no u8",
    "fn f(a: u32) -> u32:\n    return a + -(block if a > 1 break 3 else break 4)": "2:14: a u32 and an i32: neither has every value of the other. Say which it is, u32(...)",
    "fn f(a: u32) -> ?u32:\n    x = block -> ?u32:\n        if a:\n            break a\n        break null\n    return x": None,
    "fn f(a: u32) -> ?u32:\n    x = block:\n        if a:\n            break a\n        break null\n    return x": None,
    "fn f(a: u32, n: *Node) -> bool:\n    x = block:\n        if a:\n            break n\n        break null\n    return bool(x)": None,
    "fn f(a: u32) -> u64:\n    x = block:\n        if a:\n            break a\n        break u64(a)\n    return x": None,
    "fn f(a: u32) -> u32:\n    x = block last:\n        block b:\n            if a:\n                break last u32(1)\n            break b\n        return 3\n    return x": None,
    "fn f(a: u32) -> u32:\n    x = block last -> u32:\n        if a:\n            break last 1\n        break last 2\n    return x": None,
    "fn f(a: u32) -> u32:\n    x = block:\n        y = block:\n            break a\n        break y\n    return x": None,
    "fn f(do: u32) -> u32:\n    return do": None,
    "fn f(a: u32) -> u32:\n    i = u32(0)\n    n = u32(0)\n    block done loop step i += 1:\n        n += i\n        if i >= a:\n            break done\n    return n": None,
    "fn f(a: u32):\n    i = u32(0)\n    block done loop block next:\n        i += 1\n        if i == 3:\n            break next\n        if i == 7 or i >= a:\n            break done": None,
    "fn f(a: u32) -> u32:\n    n = u32(0)\n    for i in range(a) step n += i block next:\n        if i == 2:\n            break next\n        node(1)\n    return n": None,
    "fn f(v: *Vec<u32>) -> u32:\n    n = u32(0)\n    for x in v step n += x if x == 3:\n        return n\n    return n": None,
    "fn f(a: u32) -> u32:\n    i = u32(0)\n    while i < a step i += 1:\n        i += 7\n    return i": "4:11: i is changed by step: not inside its block",
    "fn f(n: *mut Node, k: u32):\n    while n.number < k step n.number *= 2, node(n.number):\n        node(1)": None,
    "fn nextOf(n: *Node) -> *Node return n.next else return n\n\nfn f(n: *Node) -> u64:\n    at = n\n    while at.number != 0 step at = nextOf(at) block next:\n        if at.number == 7:\n            break next\n        node(1)\n    return at.number": None,
    "fn f() -> u32:\n    until = u32(3)\n    block:\n        x = until + 1\n        node(u64(x))\n    return until": None,
    "fn f(a: u32) -> i32:\n    x = block:\n        block:\n            if a:\n                break 1\n        break 2\n    return x": None,
    "fn f(a: u32) throws:\n    for i in range(a) step fails(i):\n        node(1)": None,
    "fn f(a: u32):\n    for i in range(a) step fails(i):\n        node(1)": "2:28: fails throws, and f does not say so: an else takes the error",
    "fn f(a: u32):\n    for i in range(a) step k = i:\n        node(1)": "2:28: a step names nothing: k is to be there before it",
    "fn f(a: u32) -> u32:\n    i = u32(0)\n    while i < a:\n        step i += 1:\n            if i == 3:\n                return i\n    return i": None,
    "fn f(a: u32) -> u32:\n    i = u32(0)\n    n = u32(0)\n    while i < a step i += 1 if i > 3 step n += i block next:\n        if i == 7:\n            break next\n        node(1)\n    return n": None,
    "fn f(a: u32) -> u32:\n    n = a\n    step n += 1:\n        node(u64(n))\n    return n": None,
    "fn f(a: u32) -> u32:\n    i = u32(0)\n    while i < a step i += 1:\n        return i\n    return i": "3:17: this step is never done: what is under it always leaves",
    "fn f(a: u32) -> u32:\n    i = u32(0)\n    while i < a step i += 1\n    return i": "3:28: ':' is needed here, not the end of a line",
    "fn f(a: u32):\n    for i in range(a) step i + 1:\n        node(1)": "2:28: this says nothing by itself",
    "fn f(a: u32):\n    for _ in range(a) step k += 1:\n        k = a\n        node(u64(k))": "2:28: nothing is named k",
    "fn f(a: u32) -> i32:\n    x = block if a:\n        break 1\n    return x": "2:9: this block has a way with no value: each ends with a break, or leaves",
    "fn f(a: u32) -> i32:\n    x = block for _ in range(a):\n        break 1\n    return x": "2:9: this block has a way with no value: each ends with a break, or leaves",
    "fn f(a: u32) -> i32:\n    x = block:\n        return 1\n    return x": "2:9: no break gives this block's value",
    "fn f(a: u32) -> i32:\n    x = block last:\n        break last\n    return x": "3:9: this break gives no value, and its block is one",
    "fn f(a: u32) -> i32:\n    block last:\n        break last 1\n    return 1": "3:20: a line ends here, not with '1'",
    "fn f(a: u32) -> i32:\n    x = block:\n        break\n    return x": "3:9: this break gives no value, and its block is one",
    "fn f(a: u32) -> i32:\n    x = block last:\n        break 1\n    return x": "3:9: this block has a name, and its break says it: break last, and what it gives",
    "fn f(a: u32) -> i32:\n    loop:\n        break\n    return 1": "3:14: a name is needed here, not the end of a line",
    "fn f(a: u32) -> i32:\n    loop:\n        break a\n    return 1": "3:9: no block a is around this",
    "fn f(a: u32) -> i32:\n    block:\n        return 1": None,
    "fn f(a: u32) -> i32:\n    x = block _:\n        return 1\n    return x": "2:9: a block that gives a value is left by a break: it is of no name, or of one",
    "fn f(a: u32) -> u32:\n    return block if a:\n        break 1\n    else:\n        break 2": "2:12: each way of a block may return by itself: there is no value for it to give",
    "fn f(a: u32) -> u32:\n    return a + block if a:\n        break 1\n    else:\n        break 2": "2:16: each way of a block may return by itself: there is no value for it to give",
    "fn f(a: u32) -> u32:\n    x = block:\n        break block:\n            break a\n    return x": "3:15: each way of a block may break by itself: there is no value for it to give",
    "fn f(a: u32) -> u32:\n    x = (block:\n        break a)\n    return x": "3:9: no block is in brackets: what a function does there goes on from it, fn(x) return x, or it is under the call, f fn(x):",
    "fn f(a: u32) -> u32:\n    if block:\n        return a\n    return 1": "2:8: no block is here: one that gives a value is the last of what something is given, x = a + block:",
    "fn f(a: u32) -> u32:\n    x = block if a:\n        break a\n    else:\n        break true\n    return u32(x)": "2:9: this block gives a u32 and a bool: of which type is it? Say it, block -> T:",
    "fn f(a: u32) -> u32:\n    x = block if a:\n        break a\n    else:\n        break -1\n    return u32(x)": "2:9: this block gives a u32 and a number: of which type is it? Say it, block -> T:",
    "fn f(a: u32) -> u32:\n    x = block -> u32 if a:\n        break a\n    else:\n        break true\n    return x": "5:15: this is a bool, and a u32 is needed",
    "fn f(a: u32):\n    x = block if a:\n        break null\n    else:\n        break null\n    if x:\n        node(1)": "2:9: which type is null of here? Say it: block -> ?T:",
    "fn f(a: u32) -> u32:\n    x = block:\n        break node(1)\n    return a": "2:5: x is never read",
    "fn f(a: u32) -> u32:\n    x = block:\n        break keep()\n    return a\n\nfn keep():\n    node(1)": "2:5: x is never read",
    "fn f() -> Unit:\n    x = block:\n        break keep()\n    return x\n\nfn keep():\n    node(1)": None,
    "fn f(a: u32) -> u32:\n    x = block:\n        y = a\n        break &y\n    return *x": None,
    "fn f(a: u32) -> *u32:\n    y = a\n    x = block:\n        break &y\n    return x": None,
    "fn f(a: u32) -> u32:\n    x = block:\n        break fn() return a\n    return x()": None,
    "fn f(n: *mut Node) -> u32:\n    x = block:\n        break n.text\n    return x.size()": None,
    "fn f(a: u32) -> u32:\n    x = block:\n        break a\n        node(1)\n    return x": "4:9: nothing comes here",
    "fn f(a: u32) -> u32:\n    x = block a:\n        break a 1\n    return u32(x)": "2:9: a is there already: a block's name is of nothing else",
    "fn f(a: u32) -> u32:\n    block b:\n        b = a\n        if b:\n            break b\n    return a": "3:9: b is the name of a block around this",
    "fn f(a: u32) -> u32:\n    x = block b:\n        y = block b:\n            break b a\n        break b y\n    return x": "3:13: a block b is around this one",
    "fn run(f: fn()) f()\n\nfn f(a: u32) -> u32:\n    x = block:\n        run(fn() break a)\n        break a\n    return x": "5:18: no block a is around this",
    "const A = block:\n    break 1": "1:11: a global's value is one the compiler knows",
    "fn f(a: u32) -> u32:\n    x = block:\n        yield a\n        break a\n    yield x": None,

    # What is C's.
    "fn f():\n    c = 1": "2:5: c is what all of C's is said by, c.open: another name is needed here",
    "struct Sum:\n    c: u32": "2:5: c is what all of C's is said by, c.open: another name is needed here",
    "fn f() -> i32:\n    return c.nowhere": "2:12: C has no c.nowhere",
    "fn f(x: *c.nowhere):\n    return": "1:10: C has no c.nowhere",
    "fn f(m: u32) -> bool:\n    return c.S_ISDIR(m)": "2:12: c.S_ISDIR is a macro of arguments",
    "fn f() -> i32:\n    return c.vfork()": "2:12: C has no c.vfork",
    "fn f() -> u16:\n    return c.htons(1)": "2:12: C has no c.htons",
    "@unsafe\nfn f():\n    c.close()": "3:5: c.close takes 1, not 0",
    "@unsafe\nfn f():\n    c.open(null)": "3:5: c.open takes at least 2, not 1",
    "@unsafe\nfn f(fd: u32):\n    c.close(fd)": "3:13: this is a u32, and an i32 is needed: say i32(...)",
    "@unsafe\nfn f(fd: u16) -> i32:\n    return c.close(fd)": None,
    "fn f() -> u8:\n    return c.O_TRUNC": "2:12: 512 is no u8",
    "@unsafe\nfn f() throws:\n    if c.errno:\n        throw c.ENOENT\n    c.errno = 0": None,
    "fn f():\n    x = c.M_PI": "2:9: c.M_PI is a f64, and there are none in the language",
    "@unsafe\nfn f() -> *mut c.FILE:\n    return c.fopen(null, null)": "3:12: this is a ?*mut c.__sFILE, which may be none, and a *mut c.__sFILE is needed: if x = ..., or an else",
    "@unsafe\nfn f(s: Str) -> usize:\n    return c.strlen(s)": "3:21: this is a Str, and a ?*u8 is needed",
    "@unsafe\nfn f(s: *u8) -> usize:\n    return c.strlen(s)": None,
    "@unsafe\nfn f(b: *mut Buffer):\n    c.memset(b, 0, 4)": "3:14: this is a *mut Vec<u8>, and a ?*mut u8 is needed",
    "@unsafe\nfn f(v: *mut View):\n    c.memset(v, 0, 4)": "3:14: this is a *mut View, and a ?*mut u8 is needed",
    "@unsafe\nfn f(n: *mut Node):\n    c.memset(cast<*mut u8>(n), 0, 4)": None,
    "@unsafe\nfn f(n: *Node):\n    c.memset(n, 0, 4)": "3:14: this is a *Node, and a ?*mut u8 is needed",
    "@unsafe\nfn f():\n    c.printf(null, [1, 2])": "3:20: c.printf is given numbers and pointers, not a list",
    "@unsafe\nfn f(v: View):\n    c.printf(null, v)": "3:20: c.printf is given numbers and pointers, not a View",
    "@unsafe\nfn f():\n    c.qsort(null, 0, 4, fn(a, b) return 0)": "3:25: C is given a function of a name",
    "fn by(a: u32, b: u32) -> i32:\n    return 0\n\n@unsafe\nfn f():\n    c.qsort(null, 0, 4, by)": "6:25: this is by, and a ?c.fn(?*u8, ?*u8) -> i32 is needed",
    "fn by(a: ?*u8, b: ?*u8) -> i32:\n    return 0\n\n@unsafe\nfn f():\n    c.qsort(null, 0, 4, by)": None,
    "fn f(x: c.FILE):\n    return": "1:6: C does not say what is in a c.__sFILE: it is only behind a pointer",
    "fn f() -> usize:\n    return sizeof(c.FILE)": "2:12: nobody says how large a c.__sFILE is",
    "fn f(h: *mut c.HEADER) -> *u32:\n    return &h.qr": "2:12: qr is some bits: no pointer is to them",
    "fn f(h: *mut c.HEADER):\n    h.qr += 1": "2:10: qr is some bits: it is given what it is by =",
    "fn f(h: *c.HEADER):\n    h.qr = 1": "2:7: what is behind a *T, with no mut, is not to be changed",
    "fn f():\n    x = c.epoll_data(1, 2)": "2:9: c.epoll_data(...) is of a construct(x: *mut c.epoll_data, ...), and there is none",
    "fn f() -> c.timespec:\n    return c.timespec(1, 2)": None,
    "fn construct(x: *mut c.timespec, ms: u32):\n    x.tv_sec = ms / 1000\n    x.tv_nsec = i32(ms % 1000) * 1000000\n\nfn f() -> c.timespec:\n    return c.timespec(u32(1500))": None,
    "var A: c.iovec": None,
    "@unsafe\nfn f(e: *mut c.inotify_event) -> *mut u8:\n    return e.name": None,
    "@unsafe\nfn f() -> ?*mut u8:\n    a: [4]u8\n    return c.memchr(&a[0], 0, a.size())": None,

    # Where the safety of memory ends.
    "@unsafe\nfn f(p: ?*u8) -> *u8:\n    return cast<*u8>(p)": "3:22: this is a ?*u8, which may be none: if x = ..., or an else",
    "@unsafe\nfn f(p: ?*u8) -> ?*u32:\n    return cast<?*u32>(p)": None,
    "@unsafe\nfn f(n: u64) -> *u8:\n    return cast<*u8>(n)": "3:22: no *u8 is made of a u64 so",
    "@unsafe\nfn f(p: *u8) -> i32:\n    return cast<i32>(p)": "3:12: cast<*T>(p) is of a pointer, and cast<usize>(p) is where it is to",
    "@unsafe\nfn f(p: *u8) -> *u32:\n    return cast<*u32>(cast<usize>(p) + 4)": None,
    "@unsafe\nfn f() -> *u8:\n    a = u32(0)\n    return cast<*u8>(&a)": None,
    "@unsafe\nfn f(p: *u8) -> []mut u8:\n    return Span(p, 4)": "3:12: this is a []u8, and a []mut u8 is needed",
    "@unsafe\nfn f() -> []u32:\n    a = u32(0)\n    return Span(&a, 1)": None,
    "fn f() -> *u8:\n    a: [4]u8\n    return &a[0]": None,
    "fn f() -> usize:\n    a: [4]u8\n    return a.size()": None,
    "fn f() -> usize:\n    a: [4]u8\n    return a.count": "3:14: a [4]u8 has no count",
    "fn f() -> *u8:\n    a: [4]u8\n    return a.items": "3:14: a [4]u8 has no items",
    "fn f(s: []u8) -> *u8:\n    return s.items()": "2:14: this is a ?*u8, which may be none, and a *u8 is needed: if x = ..., or an else",
    "fn f(s: []u8) -> usize:\n    return s.len": "2:14: len is what a []u8 knows of its memory: only its file uses it",
    "fn f(s: []u8) -> ?*u8:\n    return s.ptr": "2:14: ptr is what a []u8 knows of its memory: only its file uses it",

    # Attributes and opaque structs.
    "fn f(a: []mut *u32, b: []*u32):\n    a.copy(b)": None,
    "@holds\nstruct Box<T>:\n    at: usize": "1:2: no attribute holds",
    "struct Tag<T>:\n    id: u32\n\nfn f(a: *Tag<*u32>, b: *Tag<Buffer>) -> u32:\n    return a.id + b.id": None,
    "@ref\nstruct Handle<T>:\n    at: usize": "1:2: no attribute ref",
    "@own\nstruct Token:\n    id: u32": "1:2: no attribute own",
    "@export_c(main)\nfn f():\n    return": "1:2: no attribute export_c",
    "@opaque\nfn f():\n    return": "2:1: @opaque is of a struct",
    "@opaque\n@opaque\nstruct A:\n    n: u32": "2:2: @opaque is said twice",
    "struct Box<T>:\n    at: usize\n\nfn put(b: *mut Box<T>, x: T):\n    unsafe *cast<*mut T>(b.at) = x\n\nfn f(b: *mut Box<fn() -> u32>, n: u32):\n    b.put(fn() return n)": None,
    "struct Box<T>:\n    at: usize\n\nfn put(b: *mut Box<T>, x: T):\n    unsafe *cast<*mut T>(b.at) = x\n\nfn f(b: *mut Box<fn() -> u32>):\n    b.put(fn() return 1)": None,
    "struct On:\n    f: fn()\n\nfn keep(v: *mut Vec<T>, x: T, o: *mut On, g: fn()):\n    v.pushBack(x)\n    o.f = g\n\nfn f(v: *mut Vec<u32>, o: *mut On):\n    v.keep(u32(1), o, fn() return)": None,
    "fn f(v: *Buffer) -> bool:\n    return v.data != null": "2:14: data is what a Vec<u8> knows of its memory: only its file uses it",
    "fn f(v: *mut Buffer):\n    v.data = null": "2:7: data is what a Vec<u8> knows of its memory: only its file uses it",
    "fn f(n: *mut Node):\n    n.text = Buffer(0, 0, 0)": "2:14: none of these takes (a number, a number, a number)\n    construct(v: *mut Vec<T>)\n    construct(v: *mut Vec<T>, items: []T)\n    construct(v: *mut Vec<T>, items: Iter<T>)\n    construct(v: *mut Vec<T>, items: TryIter<T>) throws",
    "fn f() -> Buffer:\n    v = Buffer:\n        data = null\n    return v": "2:9: a Vec<u8> is what its file makes: nobody else knows of its memory",

    # What is said above a function.
    "@cold\nfn f(a: u32) -> u32:\n    return a": None,
    "@cold\nstruct A:\n    n: u32": "2:1: @cold is of a function",
    "@inline\nfn f(a: u32) -> u32:\n    return a": None,
    "@inline\n@cold\nfn f(a: u32) -> u32:\n    return a": "3:1: @cold keeps a function out of who calls it, and @inline puts it there",
    # A function of C's is one of its types (only inside unsafe).
    "const WAYS = [1]fn(n: i32) -> i32:\n    [0] = fn(n) unsafe return c.abs(n)\n\nfn f(n: i32) -> i32:\n    way = WAYS[0]\n    return way(n)": None,
    "fn take(g: fn(n: i32) -> i32) _ = g\n\n@unsafe\nfn f() take(c.exit)": "4:13: this is a c.fn(i32), and a fn(i32) -> i32 is needed, by take(g: fn(i32) -> i32)",
    "type Way = fn(text: *u8) -> i32\n\n@unsafe\nfn f() -> Way:\n    return Way(c.printf)": "5:16: this is a c.fn(?*u8, ...) -> i32, and a fn(*u8) -> i32 is needed",
    # What the compiler makes itself is what it says it does.
    "extern fn f(a: u32)": "1:1: a file is of functions, structs, unions, enums, types, consts and vars, not 'extern'",
    "fn f(extern: u32) -> u32:\n    return extern": None,
    "@intrinsic(\"nope\")\nfn f(a: u32)": "2:4: the compiler makes no @intrinsic(\"nope\")",
    "@intrinsic(\"drain\")\nfn drain(a: u32)": "2:4: the compiler makes no @intrinsic(\"drain\")",
    "@intrinsic(\"delete\")\nfn delete(p: *mut T)": "2:4: the compiler makes no @intrinsic(\"delete\")",
    "@intrinsic(\"take\")\nfn take(from: *X) -> X": "2:4: the compiler makes no @intrinsic(\"take\")",
    "@intrinsic(\"swap\")\nfn swap(a: *T, b: *T)": "2:4: @intrinsic(\"swap\") does not match swap(a: *T, b: *T)",
    "@intrinsic(\"pool\")\nstruct Pool<T>": "2:8: the compiler makes no struct @intrinsic(\"pool\")",
    "@intrinsic(\"ref\")\nstruct Ref<T>": "2:8: the compiler makes no struct @intrinsic(\"ref\")",
    "@intrinsic(\"array\")\nstruct BadArray<A, B>": "2:8: @intrinsic(\"array\") takes 1 type parameters, not 2",
    "@opaque\n@intrinsic(\"array\")\nstruct BadOpaqueArray": "3:1: @opaque is of a struct that is written here",
    "@inline\n@intrinsic(\"swap\")\nfn f(a: *mut T, b: *mut T)": "3:1: @inline is of a function that is written here",
    "inline f(a: u32) -> u32:\n    return a": "1:1: a file is of functions, structs, unions, enums, types, consts and vars, not 'inline'",
    "fn f(inline: u32) -> u32:\n    return inline": None,
    "@cold\n@intrinsic(\"swap\")\nfn f(a: *mut T, b: *mut T)": "3:1: @cold is of a function that is written here",
    "@entry\n@intrinsic(\"swap\")\nfn f(a: *mut T, b: *mut T)": "3:1: @entry is of a function that is written here",
    "@entry\n@intrinsic(\"rt.ended\")\nfn f(args: []Str) -> i32 return 0": "3:1: @entry is not an @intrinsic",
    "@entry\nstruct NotEntry:\n    n: u32": "2:1: @entry is of a function",
    "@entry\n@entry\nfn f(args: []Str) -> i32 return 0": "2:2: @entry is said twice",
    "@entry\nfn secondEntry(args: []Str) -> i32 return 0": "2:4: @entry is already defined",
    "fn main() return": None,
    "@cold\n@cold\nfn f():\n    return": "2:2: @cold is said twice",
    "@warm\nfn f():\n    return": "1:2: no attribute warm",

    "fn f(a: *Vec<c.iovec>):\n    a.size()": None,
    # What the texts above do not come to.
    "enum:\n    A = sizeof(Node)": "2:9: a member of an enum is a number the compiler knows",
    "enum:\n    A = sizeof(u32)\n\nvar N: u32\n\nenum:\n    B = N": "7:9: a member of an enum is a number the compiler knows",
    "fn all(n: u32) -> u32:\n    yield n\n\nfn f(n: u32) -> u32:\n    all(n)\n    return n": "5:5: this says nothing by itself",
    "var MOST: u32\n\nfn f() -> u32:\n    a: [MOST]u32\n    return a[0]": "4:8: an array is of a number the compiler knows",
    "struct Twice:\n    a: u32\n    a: u32\n\nfn f(t: *Twice) -> u32:\n    return t.a": "3:5: Twice has a a already",
    "const NONE": "1:7: a const is given its value",
    "const NONE = 1\n\nfn f() -> u8:\n    return NONE": None,
    "const NONE = null": "1:7: which type is NONE of? Say it, NONE = T(...)",
    "const NONE = u32(1 / 0)": "1:20: a division by 0",
    "fn f() -> u32:\n    return 1 % 0": "2:14: a division by 0",
    "fn f(n: u32) -> u32:\n    return n / 0": "2:14: a division by 0",
    "const NONE = u32(1) << 32": "1:21: a shift by 32 of a u32",
    "const NONE = 1 << 99": "1:16: a shift by 99 of a number",
    "fn f(n: u32) -> u32:\n    return n << 32": "2:14: a shift by 32 of a u32",
    "fn f(n: u32) -> u32:\n    a = n\n    a <<= 32\n    return a": "3:7: <<= 32 of a u32",
    "fn f(n: u32) -> u32:\n    a = n\n    a /= 0\n    return a": "3:7: /= 0 of a u32",
    "fn f(n: u32) -> u32:\n    return 1 << n": "2:12: which type is shifted? Say it, u32(...)",
    "fn f():\n    n = null\n    n = null": "2:9: which type is this of? Say it, T(...)",
    "fn f():\n    n = []\n    n = n": "2:9: an empty list has no type here",
    "fn f() -> i32:\n    n = [1, 2]\n    return n[0]": None,
    "fn f() -> u8:\n    n = [u8(1), 2]\n    return n[1]": None,
    "fn f() -> ?u32:\n    n = [u32(1), null, 3]\n    return n[1]": None,
    "fn f() -> ?u32:\n    a = ?u32(1)\n    b = ?u32(null)\n    return (block if a == null break b else break a)": None,
    "const ARR = [u8(1), 2, 3]\nconst OPT1 = ?u32(1)\nconst OPT0 = ?u32(null)\n\nfn f() -> u32:\n    m = [[u8(1), 2], [3, 4]]\n    a = OPT1 else return 0\n    b = block:\n        break OPT0 else break 5\n    return u32(ARR[2]) + u32(m[1][0]) + a + b": None,
    "fn f():\n    n = [null, null]\n    n = n": "2:9: which type is this list of?",
    "fn f():\n    n = [u32(1), true]\n    n = n": "2:9: this list has a u32 and a bool: of which type is it?",
    "fn no():\n    return\n\nfn f():\n    n = no()": "5:5: n is never read",
    "fn no():\n    return\n\nfn f() -> Unit:\n    n = no()\n    return n": None,
    "fn die() -> Never:\n    unsafe c.abort()\n\nfn f():\n    n = die()": "5:9: this gives nothing",
    "fn f() -> u8:\n    return 'ab'": "2:12: a character is one byte",
    "fn f() -> Str:\n    return \"a\\0b\"": None,
    "fn f(cstr: u32) -> u32:\n    return cstr": None,
    "fn f():\n    all = (null, 1)\n    all = all": "2:12: which type is this of? Say it, T(...)",
    "fn f():\n    g = fn(b: Buffer) return\n    g = g": None,
    "fn by(give: fn(n: u32) -> *T) -> *T:\n    return give(1)\n\nfn f() -> *u32:\n    return by(fn(x) return x)": "5:15: this function gives a u32, and a *T is needed, by by(give: fn(u32) -> *T) -> *T",
    "fn f(n: u32) -> u32:\n    return *n": "2:12: a * is of a pointer, not of a u32",
    "fn f(n: u32) -> *u32:\n    return &(n + 1)": "2:12: this is nowhere: name it, and then say where it is",
    "fn made() -> Node:\n    n: Node\n    return n\n\nfn f() -> bool:\n    return made().number != 0": None,
    "@vec\nstruct Row:\n    n: u32\n\nfn at(r: *Row, i: usize) throws -> *u32:\n    if i:\n        throw 1\n    return &r.n\n\nfn f(r: *Row) -> u32:\n    return r[1]": "11:13: an at() of an index gives a pointer: it yields nothing and throws nothing",
    "struct UnmarkedVec:\n    n: u32\n\nfn at(r: *UnmarkedVec, i: usize) -> *u32:\n    _ = i\n    return &r.n\n\nfn f(r: *UnmarkedVec) -> u32:\n    return r[0]": "9:13: a *T is to one T: an index is of an array, a slice, @vec or @map",
    "struct UnmarkedMap:\n    v: u32\n\nfn get(m: *UnmarkedMap, k: Str) -> ?u32:\n    _ = k\n    return m.v\n\nfn put(m: *mut UnmarkedMap, k: Str, v: u32):\n    _ = k\n    m.v = v\n\nfn f(m: *UnmarkedMap) -> ?u32:\n    return m[\"a\"]": "13:13: a *T is to one T: an index is of an array, a slice, @vec or @map",
    "struct UnmarkedMap:\n    v: u32\n\nfn put(m: *mut UnmarkedMap, k: Str, v: u32):\n    _ = k\n    m.v = v\n\nfn f():\n    m: UnmarkedMap\n    m[\"a\"] = 1": "10:6: a UnmarkedMap has no index",
    "fn f(s: Str) -> u8:\n    return s[0]": None,
    "fn f(s: Str):\n    s[0] = 'x'": "2:6: what is behind a *T, with no mut, is not to be changed",
    "fn f(a: *mut Array<u32>) -> u32:\n    a[0] = 1\n    return a[0]": None,
    "fn f(a: *Array<u32>):\n    a[0] = 1": "2:6: what is behind a *T, with no mut, is not to be changed",
    "@vec\nstruct NoAt:\n    v: u32": None,
    "@map\nstruct NoGet:\n    v: u32": None,
    "@map\nstruct WriteOnly:\n    v: u32\n\nfn put(w: *mut WriteOnly, k: Str, v: u32):\n    _ = k\n    w.v = v\n\nfn f():\n    w: WriteOnly\n    w[\"a\"] = 1": None,
    "@vec\n@map\nstruct Both:\n    v: u32": "3:1: @vec and @map are not on the same struct",
    "@vec\n@vec\nstruct Twice:\n    v: u32": "2:2: @vec is said twice",
    "@vec\nfn f():\n    return": "2:1: @vec is of a struct",
    "@map\nfn f():\n    return": "2:1: @map is of a struct",
    "fn f(n: *Node) -> ?u32:\n    m: Map<Str, *Node>\n    m[\"a\"] = n\n    hm: HashMap<u64, u32>\n    hm[1] = 2\n    if x = m[\"a\"]:\n        _ = x\n    return hm[1]": None,
    "fn f(m: *Map<Str, u32>):\n    m[\"a\"] = 1": "2:12: none of these takes (*Map<Str, u32>, Str, a number)\n    put(m: *mut HashMap<K, V>, key: K, value: V)\n    put(m: *mut Map<K, V>, key: K, value: V)",
    "fn f():\n    m: Map<Str, u32>\n    m[\"a\"] += 1": "3:6: this is no place to put a value in",
    "fn f() -> *u32:\n    m: Map<Str, u32>\n    return &m[\"a\"]": "3:12: this is nowhere: name it, and then say where it is",
    "fn f():\n    m: Map<Str, u32>\n    m[\"a\"]": "3:5: this says nothing by itself",
    "fn f(m: ?*Map<Str, u32>) -> ?u32:\n    return m[\"a\"]": "2:13: this is a ?*Map<Str, u32>, which may be none: if x = ..., or an else",
    "fn f(m: ?*mut Map<Str, u32>):\n    m[\"a\"] = 1": "2:6: this is a ?*mut Map<Str, u32>, which may be none: if x = ..., or an else",
    "@map\nstruct ReadOnly:\n    v: u32\n\nfn get(r: *ReadOnly, k: Str) -> ?u32:\n    _ = k\n    return r.v\n\nfn f(r: *mut ReadOnly):\n    r[\"a\"] = 1": "10:12: none of these takes (*mut ReadOnly, Str, a number)\n    put(m: *mut HashMap<K, V>, key: K, value: V)\n    put(m: *mut Map<K, V>, key: K, value: V)",
    "@map\nstruct VoidGet:\n    v: u32\n\nfn get(r: *VoidGet, k: u32):\n    _ = r\n    _ = k\n\nfn f(r: *VoidGet):\n    _ = r[1]": "10:10: a get() of an index gives a value",
    "@map\nstruct ThrowStore:\n    v: u32\n\nfn get(s: *ThrowStore, k: u32) throws -> u32:\n    if k:\n        throw 1\n    return s.v\n\nfn put(s: *mut ThrowStore, k: u32, v: u32) throws:\n    if k:\n        throw 2\n    s.v = v\n\nfn f(s: *ThrowStore) -> u32:\n    return s[1]": "16:13: get throws, and f does not say so: an else takes the error",
    "@map\nstruct ThrowStore:\n    v: u32\n\nfn get(s: *ThrowStore, k: u32) throws -> u32:\n    if k:\n        throw 1\n    return s.v\n\nfn put(s: *mut ThrowStore, k: u32, v: u32) throws:\n    if k:\n        throw 2\n    s.v = v\n\nfn f(s: *mut ThrowStore):\n    s[1] = 2": "16:10: put throws, and f does not say so: an else takes the error",
    "fn f() -> u8:\n    return u8(200) + u8(100)": "2:20: 300 is no u8",
    "fn f() -> u8:\n    return u8(u32(300))": "2:12: 300 is no u8",
    "fn f(n: *Node) -> bool:\n    return n < n": "2:14: no < of a *Node and a *Node",
    "fn f(n: *Node) -> bool:\n    return n == 1": "2:14: no == of a *Node and a number",
    "fn f() -> bool:\n    return null == null": "2:17: no == of null and null",
    "fn f() -> *u32:\n    return new u32": None,
    "fn f() -> *u32:\n    return new u32(5)": None,
    "fn f() -> *[4]u8:\n    return new [4]u8": None,
    "fn f() -> *mut *u32:\n    return new *u32": "2:12: new *u32 is given no value: there is no *u32 of zeros, *u32 is one",
    "fn f():\n    _ = new Never": "2:9: nothing is a Never",
    "fn f() -> *c.FILE:\n    return new c.FILE": "2:12: C does not say what is in a c.__sFILE: it is only behind a pointer",
    "fn f() -> u32:\n    return u32:\n        a = 1": "2:12: a u32 has no parts",
    "fn f() -> Node:\n    return Node:\n        size = 1": "3:9: a Node has no size",
    "fn f() -> View:\n    return View:\n        [0] = 1": "3:9: a View has no index",
    "type Number = u32\n\nfn f() -> u32:\n    return Number(1, 2)": "4:12: no u32 is made so",
    "fn f():\n    c.close<u32>(1)": "2:5: what is C's is of no types",
    "fn f() -> c.pid_t:\n    return c.pid_t(1)": "2:12: no i32 is made so",
    "fn f(g: ?fn(n: u32)):\n    g(1)": "2:5: g may be none: if f = g, or an else",
    "fn f(n: u32):\n    n(1)": "2:5: a u32 is not called",
    "fn f(g: fn(n: u32)):\n    g(1, 2)": "2:5: g takes 1, not 2",
    "@unsafe\nfn f():\n    g = c.dprintf\n    g(1, null)": "4:5: g takes any arguments: only a function of C's by its name is called so",
    "fn f(n: ?*Node) -> bool:\n    return n.fresh()\n\nfn fresh(n: *Node) -> bool:\n    return n.number == 0": "2:14: this is a ?*Node, which may be none: if x = ..., or an else",
    "fn f(n: u32) -> u32:\n    return select(n, 1, 2)": "2:12: no function is named select",
    "fn f(n: u32) -> u32 if n == 0 return 1 else if n == 1 return 2 else return 3": None,
    "fn f(n: u32) -> *Node:\n    return wrap<*Node>(n)": "2:12: wrap<T>(x) is the bits of a number that a T has",
    "fn f(n: *u8) -> []u8:\n    return Span(n)": "2:12: Span takes 2, not 1: construct(s: *mut []T, items: ?*T, count: u32)",
    "fn f(n: u32) -> u32:\n    return wrapAdd(n)": "2:12: wrapAdd takes two numbers",
    "fn f() -> []u8:\n    return embed()": "2:12: embed takes a file's name, a string",
    "fn f() -> []u8:\n    return embed(\"a\", \"b\")": "2:12: embed takes a file's name, a string",
    "fn f(name: Str) -> []u8:\n    return embed(name)": "2:12: embed takes a file's name, a string",
    "fn f() -> []u8:\n    return embed<u8>(\"a\")": "2:12: embed takes a file's name, a string",
    "fn f() -> []u8:\n    return embed(\"no/such.txt\")": "2:18: there is no file no/such.txt",
    "fn f() -> []u8:\n    return embed(\"/\")": "2:18: there is no file /",
    "fn f() -> []u8:\n    return embed(\"a\\0b\")": "2:18: a file name has no 0 byte",
    "fn f() -> []mut u8:\n    return embed(\"/dev/null\")": "2:12: this is a []u8, and a []mut u8 is needed",
    "var TEXT = embed(\"/dev/null\")": None,
    "fn embed(n: u32) -> u32:\n    return n": "1:4: embed is there already",
    "fn f(n: u32):\n    _ = Never(n)": "2:9: no Never is made so",
    "fn f(n: u32) -> u32:\n    if m = n:\n        return m\n    return 0": "2:8: an if names what may be none: this is a u32. Is it m == ...?",
    "struct Row:\n    n: u32\n\nfn each(r: *Row) -> u32:\n    return r.n\n\nfn f(r: *Row):\n    for x in r:\n        c.exit(i32(x))": "8:14: each(r: *Row) -> u32 yields nothing",
    "fn pairs() -> (u32, u32):\n    yield (u32(1), u32(2))\n\nfn f():\n    for a, a in pairs():\n        c.exit(i32(a))": "5:12: a is there already",
    "fn f(n: u32) -> u32:\n    if n:\n        return\n    return 1": "3:9: f gives a u32",
    "fn f(n: u32):\n    return n": None,
    "fn f(n: u32) -> Unit:\n    return n": "2:12: this is a u32, and a Unit is needed",
    "fn g(n: u32) -> u64:\n    return n\n\nfn f(n: u32) -> u32:\n    tail g(n)": "5:5: a tail call gives what f does, a u32: this is a u64",
    "fn g(n: u32) -> u32:\n    return n\n\nfn f(n: u32) -> u32:\n    b: Buffer\n    b.pushBack(1)\n    tail g(n)": None,
    "fn f(n: u32) -> u32:\n    a, b = n\n    return a + b": "2:5: this is a u32, and is given to 2 names",
    "fn two() -> (u32, u32):\n    return (u32(1), u32(2))\n\nfn f(n: u32) -> u32:\n    a, n = two()\n    return a": "5:8: n is there already: a value of several is given to new names",
    "fn g(n: u32) -> u32:\n    return n\n\nfn g(n: u64) -> u64:\n    return n\n\nfn f():\n    h = g\n    h(1)": "8:9: which g is this? Give it a type",
    # An else is of all that takes a value.
    "fn f(n: u32) -> u32:\n    m = n\n    m += fails(1) else:\n        return 1\n    return m": None,
    "fn f(n: u32) -> u32:\n    m = n\n    m += fails(1) else:\n        node(1)\n    return m": "3:5: this else goes on, and there is no value then: it returns, throws or breaks",
    "fn f(n: u32) -> u32:\n    m = n\n    m += n else:\n        return 1\n    return m": "3:10: this neither throws nor may be none: there is no else",
    "fn f(n: u32) -> u32:\n    m = n\n    m += u8Of(n) else:\n        return 1\n    return m\n\nfn u8Of(n: u32) -> ?u64:\n    return n": "3:10: this is a u64, and a u32 is needed: say u32(...)",
    "fn f(n: u32) -> u32:\n    return fails(n) else:\n        node(1)": "2:5: this else goes on, and there is no value then: it returns, throws or breaks",
    "fn f(n: u32) -> u32:\n    return fails(n) else:\n        return true": "3:16: this is a bool, and a u32 is needed",
    "fn f(n: u32) -> u32:\n    return n else:\n        return 1": "2:12: this neither throws nor may be none: there is no else",
    "fn f(n: u32) -> bool:\n    return fails(n) else:\n        return true": "2:12: this is a u32, and a bool is needed",
    "fn f(n: u32):\n    return fails(n) else:\n        return": "3:9: f gives a u32",
    "fn f(n: u32) -> Unit:\n    return fails(n) else:\n        return": "2:12: this is a u32, and a Unit is needed",
    "fn f(n: u32) -> u32:\n    yield fails(n) else:\n        node(1)": "2:5: this else goes on, and there is no value then: it returns, throws or breaks",
    "fn f(n: u32) -> u32:\n    x = block:\n        break fails(n) else:\n            node(1)\n    return x": "3:9: this else goes on, and there is no value then: it returns, throws or breaks",
    "fn f(n: u32) -> u32:\n    x = block:\n        break fails(n) else:\n            break true\n    return u32(x)": "2:9: this block gives a u32 and a bool: of which type is it? Say it, block -> T:",
    "fn f(n: ?i32) throws:\n    throw n else:\n        return": None,
    "fn f(n: ?i32):\n    throw n else:\n        return": "2:5: f does not say it throws",
    "fn f(n: *Node) -> *Node:\n    return n.find() else e:\n        return n": "2:26: null says nothing of why it is",
    "fn f(n: *Node) -> *Node:\n    return n.find() else:\n        return n": None,
    "fn f() -> *u32:\n    n = u32(1)\n    return at(&n) else:\n        fatal(\"none\")\n\nfn at(n: *u32) -> ?*u32:\n    return n": None,
    "fn f(n: u32) -> u32:\n    return fails(n) else:\n        return 1\n    return 2": "4:5: nothing comes here",
    "fn f(n: u32) -> u32:\n    tail fails(n) else:\n        return 1": "2:19: a line ends here, not with 'else'",
    "fn f(n: u32) -> u32:\n    if n:\n        return fails(n) else return 1\n    return 2": None,
    "fn f(n: u32) -> u32:\n    if n return fails(n) else return 1": "2:17: fails throws, and f does not say so: an else takes the error",
    "fn f(n: u32) -> u32:\n    if n return n else return 1": None,
    "fn f(n: u32) -> u32:\n    x = block:\n        break 1 else:\n            break 2\n    return x": "3:15: this neither throws nor may be none: there is no else",
    "fn f():\n    c.odd_twice()": "2:5: C has no c.odd_twice",
    "fn f(n: u32) -> u32:\n    tail n": "2:5: tail is of a call",
    "fn f(n: u32) -> u32:\n    n.a, b = n\n    return b": "2:7: a value of several is given to names",
    "struct Row<Item>:\n    n: Item": "1:12: a type that something is of is one capital letter",
    # What a number is of, and where a letter is said by several.
    "fn f(n: u64) -> u32:\n    return n": "2:12: this is a u64, and a u32 is needed: say u32(...)",
    "fn f(n: u32, m: i32) -> i32:\n    return n + m": "2:14: a u32 and an i32: neither has every value of the other. Say which it is, u32(...)",
    "fn least(a: T, b: T) -> T:\n    if a < b return a else return b\n\nfn f(n: u8) -> u8:\n    return least(n, 300)": "5:12: none of these takes (u8, a number)\n    least(items: Iter<T>) -> ?T\n    least(a: T, b: T) -> T",
    "fn f(n: u8) -> bool:\n    return n == 300": "2:17: 300 is no u8, which it is with here",
    "fn f(n: u32) -> i32:\n    return -n": "2:12: a u32 has no sign",
    "fn f(n: i32) -> i32:\n    return ~n + -1": None,
    "fn f(n: u32) -> u8:\n    return (block if n break 1 else break 300)": "2:43: 300 is no u8",
    "fn f(n: u32) -> u8:\n    x = block:\n        if n:\n            break 300\n        break 1\n    return u8(x)": None,
    # Inferred return / yield types on named functions and lambdas.
    "fn add1(a: u32) return a + 1\n\nfn f(a: u32) -> u32 return add1(a)": None,
    "fn zero() return 0\n\nfn f() -> i32 return zero()": None,
    "fn bytes() return [u8(1), 2]\n\nfn f() -> u8 return bytes()[1]": None,
    "fn maybeNum(a: u32):\n    if a == 0:\n        return null\n    return a\n\nfn f(a: u32) -> ?u32 return maybeNum(a)": None,
    "fn numOr(a: u32):\n    if a == 0:\n        return 0\n    return a\n\nfn f(a: u32) -> u32 return numOr(a)": None,
    "fn wider(a: u32):\n    if a == 0:\n        return a\n    return u64(a)\n\nfn f(a: u32) -> u64 return wider(a)": None,
    "fn id(x: T) return x\n\nfn f(a: u32) -> u32:\n    s = id(\"ok\")\n    _ = s\n    return id(a)": None,
    "fn doubled(xs: []u32):\n    for x in xs:\n        if x == 0:\n            yield null\n        yield x\n\nfn f(xs: []u32) -> ?u32:\n    for x in doubled(xs):\n        return x\n    return null": None,
    "fn g(a: u32) return a + 1\n\nfn h(a: u32) tail g(a)\n\nfn f(a: u32) -> u32 return h(a)": None,
    "fn g(a: u32) return a\n\nfn h(a: u32):\n    if a == 0:\n        return u64(1)\n    tail g(a)": "6:5: a tail call gives what h does, a u64: this is a u32",
    "fn g(a: u32) return a + 1\n\nfn f() -> u32:\n    h = g\n    return h(2)": None,
    "fn ov(a: u32) return a\n\nfn ov(a: bool) return a\n\nfn apply(x: u32, g: fn(u32) -> u32) -> u32 return g(x)\n\nfn f(a: u32) -> u32 return apply(a, ov)": None,
    "fn nope():\n    fatal(\"boom\")\n\nfn f() -> Unit:\n    u = nope()\n    return u": None,
    "fn g():\n    node(1)\n\nfn f() -> Unit:\n    return g()\n\nfn h():\n    return g()\n\nfn k() -> Unit:\n    return h()": None,
    "fn down(n: u32):\n    if n == 0:\n        return\n    return down(n - 1)\n\nfn f() -> Unit return down(3)": None,
    "fn stepA(n: u32):\n    if n == 0:\n        return\n    stepB(n - 1)\n\nfn stepB(n: u32):\n    if n > 0:\n        stepA(n - 1)": None,
    "fn bury(n: u32):\n    if n > 0:\n        tail drop(n - 1)\n\nfn drop(n: u32):\n    if n > 0:\n        tail bury(n - 1)": None,
    "fn gcd(a: u32, b: u32):\n    if b == 0:\n        return a\n    tail gcd(b, a % b)\n\nfn f() -> u32 return gcd(12, 8)": None,
    "fn even(n: u32):\n    if n == 0:\n        return true\n    tail odd(n - 1)\n\nfn odd(n: u32):\n    if n == 0:\n        return false\n    tail even(n - 1)\n\nfn f() -> bool return even(4)": None,
    "fn widenA(n: u32):\n    if n == 0:\n        return u32(1)\n    return widenB(n - 1)\n\nfn widenB(n: u32):\n    if n == 0:\n        return u64(2)\n    return widenA(n - 1)\n\nfn f() -> u64 return widenA(3)": None,
    "fn nullA(n: u32):\n    if n == 0:\n        return null\n    return nullB(n - 1)\n\nfn nullB(n: u32):\n    if n == 0:\n        return u32(1)\n    return nullA(n - 1)\n\nfn f() -> ?u32 return nullA(3)": None,
    "fn sayA(n: u32):\n    if n == 0:\n        return u32(1)\n    return sayB(n) + 1\n\nfn sayB(n: u32):\n    if n > 0:\n        sayA(n - 1)\n    return u32(2)\n\nfn f() -> u32 return sayA(3)": None,
    "struct Box:\n    n: u32\n\nfn construct(b: *mut Box, n: u32):\n    b.n = n\n    if n > 0:\n        other: Box\n        construct(&other, n - 1)\n\nfn f() -> u32:\n    b = Box(2)\n    return b.n": None,
    "struct Box:\n    n: u32\n\nfn construct(b: *mut Box, n: u32):\n    b.n = n\n    return n": "4:4: construct makes what is behind its first parameter: fn construct(x: *mut T, ...), and gives nothing",
    "fn fib(n: u32):\n    if n < 2:\n        return n\n    return fib(n - 1) + fib(n - 2)": "4:12: fib calls itself: say its return type, -> T",
    "fn a(n: u32):\n    if n == 0:\n        return u32(1)\n    return b(n - 1) + 1\n\nfn b(n: u32):\n    if n == 0:\n        return u32(2)\n    return a(n - 1)": "4:12: b calls itself: say its return type, -> T",
    "fn ping(n: u32):\n    tail pong(n)\n\nfn pong(n: u32):\n    tail ping(n)": "4:4: pong calls itself: say its return type, -> T",
    "fn loopRet():\n    return loopRet()": "1:4: loopRet calls itself: say its return type, -> T",
    "fn genRec(n: u32):\n    if n > 0:\n        for x in genRec(n - 1):\n            yield x\n    yield n": "3:18: genRec calls itself: say its return type, -> T",
    "fn selfVal():\n    h = selfVal\n    h()": "2:9: selfVal calls itself: say its return type, -> T",
    "fn mix(a: u32):\n    if a:\n        return a\n    return true": "1:4: this function gives a u32 and a bool: of which type is it? Say it, -> T",
    "fn onlyNull():\n    return null": "1:4: which type is null of here? Say it: -> ?T",
    "fn bareAndVal(a: u32):\n    if a:\n        return\n    return a": "3:9: bareAndVal gives a u32",
    "fn halfRet(a: u32):\n    if a:\n        return a": "1:4: halfRet ends without the u32 it gives",
    "fn retRef():\n    x = u32(1)\n    return &x": None,
    "fn f(a: u32) -> ?u32:\n    g = fn(x: u32):\n        if x == 0:\n            return null\n        return x\n    return g(a)": None,
    "fn f(a: u32) -> u32:\n    g = fn(x: u32):\n        if x == 0:\n            return 0\n        return x\n    return g(a)": None,
    "fn f(a: u32) -> u64:\n    g = fn(x: u32):\n        if x == 0:\n            return x\n        return u64(x)\n    return g(a)": None,
    "fn map(x: T, g: fn(x: T) -> R) -> R return g(x)\n\nfn f(a: u32) -> ?u32:\n    return map(a) fn(x):\n        if x == 0:\n            return null\n        return x": None,
    "fn f(a: u32):\n    g = fn(x: u32):\n        if x:\n            return x\n        return true\n    _ = g(a)": "2:9: this function gives a u32 and a bool: of which type is it? Say it, -> T",
    "fn f() -> *u32:\n    g = fn():\n        x = u32(1)\n        return &x\n    return g()": None,
    "fn f(n: u32) -> u8:\n    x = block -> u8:\n        if n:\n            break 300\n        break 1\n    return x": "4:19: 300 is no u8",
    # Tagged unions, Unit, and Never.
    "union U:\n    a: u32\n    b: u64\n\nfn f() -> u32:\n    u: U\n    return u.a else return 1": None,
    "union U:\n    a: *Node\n    b: u32\n\nfn f():\n    u: U\n    _ = u.b": "6:5: u is given no value: there is no U of zeros, U.a is *Node",
    "union U:\n    a: u32\n    b: u64\n\nfn f() -> U:\n    return U:\n        a = 1\n        b = 2": "8:9: a union U has one variant at a time",
    "union U:\n    a: u32\n    b: Buffer\n\nfn f(u: *U) -> ?Buffer:\n    return u.b": None,
    "union U:\n    a: u32\n    b: u64\n\nfn f(u: *mut U):\n    u.a = 1": "6:7: a union is changed as a whole: u = U: variant = ...",
    "union U:\n    a: u32\n    b: u64\n\nfn f() -> ?*u32:\n    u = U:\n        a = 1\n    return &u.a": "8:12: no pointer is to a variant of a union: read it by value",
    "union U:\n    a: Unit\n    b: u32\n\nfn f() -> U:\n    return U:\n        a = Unit()": None,
    "fn f() -> Unit:\n    return Unit(1)": "2:12: Unit() takes nothing",
    "fn f(x: Never):\n    return": "1:6: this gives nothing to name x",
    "struct Bad:\n    x: Never\n\nfn f(b: Bad):\n    return": "4:6: nothing is a Never",
    # Audit fixes & explicit intrinsics.
    "fn f(s: []mut u8):\n    s.count = 1": "2:7: a []mut u8 has no count",
    "fn f(s: []mut u8):\n    s.items = null": "2:7: a []mut u8 has no items",
    "fn f() -> []u8:\n    return []u8:\n        len = 0": "2:12: a []u8 is what its file makes: nobody else knows of its memory",
    "fn f() -> u32:\n    if 1:\n        return 1\n    return 0": None,
    "var N = 5\n\nfn f() -> i32 return N": None,
    "const A = true and false\nconst B = true == false\nconst C = u32(true)\nconst D = true | false\nconst T = (u32(1), u32(2))\nconst F = fn(a: i32) return a + 1\n\nfn f() -> i32:\n    if A or B:\n        return i32(C)\n    if D:\n        a, _ = T\n        return F(i32(a))\n    return 0": None,
    "fn f(x: u32) -> ???u32:\n    return x": None,
    "fn g() -> u32:\n    yield 1\n\nfn f() -> u32:\n    n = u32(0)\n    for x in (g()):\n        n += x\n    return n": None,
    "union U:\n    a: u32\n    b: u64\n\nfn f(u: *U) -> ?*u32:\n    return &(u.a)": "6:12: no pointer is to a variant of a union: read it by value",
    "fn f() -> (u8, ?u32):\n    return (1, null)": None,
    "fn f() -> u32:\n    tail u32(1)": "2:5: tail is of a call",
    "fn f() -> fn(a: *mut u32, b: *mut u32):\n    return swap": "2:12: this is swap, and a fn(*mut u32, *mut u32) is needed",
    "fn f() -> u32:\n    when true:\n        return 1\n    else:\n        return 2\n    return 3": "6:5: nothing comes here",
    "fn f() -> Array<u32>:\n    return Array<u32>:\n        x = 1": "2:12: an Array<u32> is what its file makes: nobody else knows of its memory",
    "@intrinsic(\"nope\")\nfn f() return": "2:4: no function intrinsic \"nope\"",
    "@intrinsic(\"trap.byZero\")\nfn f() -> u32 return 1": "2:4: @intrinsic(\"trap.byZero\") does not match f() -> u32",
    "@intrinsic(\"trap.byZero\")\nfn a() -> Never unsafe c.abort()\n@intrinsic(\"trap.byZero\")\nfn b() -> Never unsafe c.abort()": "4:4: @intrinsic(\"trap.byZero\") is already defined",
    "@intrinsic(\"nope\")\nstruct Bad:\n    x: u32": "2:8: no struct intrinsic \"nope\"",
    "@intrinsic(\"nope\")\nvar BAD: u32": "2:5: no var intrinsic \"nope\"",
    "@intrinsic(123)\nfn f() return": "1:12: @intrinsic takes a string",
    "@intrinsic(\"error\")\nconst BAD = 1": "2:1: @intrinsic is not of a const",
    "@intrinsic(\"error\")\nenum:\n    BAD": "2:1: @intrinsic is not of an enum",
    "@intrinsic(\"error\")\ntype Bad = u32": "2:1: @intrinsic is not of a type alias",
    "@intrinsic(\"error\")\nstruct BadErr<T>": "2:8: the compiler makes no struct @intrinsic(\"error\")",
    "@intrinsic(\"array\")\nstruct BadArrFields<T>:\n    x: T": "2:8: no struct intrinsic \"array\"",

    # @unsafe functions, unsafe blocks, and union variant address prohibition.
    "union U:\n    a: *Node\n    b: u32\n\nfn f(u: *U) -> ?*Node:\n    return u.a": None,
    "union U:\n    a: u32\n    b: u64\n\nfn f(u: *U) -> ?*u32:\n    return &u.a": "6:12: no pointer is to a variant of a union: read it by value",
    "union U:\n    a: u32\n    b: u64\n\nfn f(u: *mut U) -> ?*mut u32:\n    return &u.a": "6:12: no pointer is to a variant of a union: read it by value",
    "fn f(p: *u8) -> usize:\n    return cast<usize>(p)": "2:12: cast is only inside unsafe",
    "fn f(p: *u8) -> *u32:\n    return cast<*u32>(p)": "2:12: cast is only inside unsafe",
    "fn f():\n    c.close(0)": "2:5: c.close is only inside unsafe",
    "fn f() -> i32:\n    return c.errno": "2:12: c.errno is only inside unsafe",
    "fn f() -> ?*mut u8:\n    return c.MAP_FAILED": "2:12: c.MAP_FAILED is only inside unsafe",
    "fn f():\n    _ = c.SIG_IGN": "2:9: c.SIG_IGN is only inside unsafe",
    "fn f():\n    g = c.abort\n    g()": "2:9: c.abort is only inside unsafe",
    "const WAYS = [1]fn(n: i32) -> i32:\n    [0] = c.abs": "2:11: c.abs is only inside unsafe",
    "fn f():\n    cb = block unsafe break c.abort\n    cb()": "3:5: calling a c.fn is only inside unsafe",
    "fn f(e: *c.epoll_event) -> i32:\n    return e.data.fd": "2:19: field fd of c.epoll_data is only inside unsafe",
    "fn f(e: *c.epoll_event) -> u32:\n    return e.events": None,
    "fn f(e: *mut c.inotify_event) -> *mut u8:\n    return e.name": "2:14: flexible array name is only inside unsafe",
    "fn f(p: *u8) -> []u8:\n    return Span(p, 4)": "2:12: @unsafe Span is only inside unsafe",
    "fn f(p: *mut u8) -> []mut u8:\n    return MutSpan(p, 4)": "2:12: @unsafe MutSpan is only inside unsafe",
    "fn f(p: *u8) -> *u8:\n    return offset(p, 1)": "2:12: @unsafe offset is only inside unsafe",
    "fn f(p: *u8) -> []u8:\n    return fromC(p)": "2:12: @unsafe fromC is only inside unsafe",
    "fn f(a: *mut Array<u8>):\n    a.resizeRaw(4)": "2:7: @unsafe resizeRaw is only inside unsafe",
    "struct H:\n    n: u32\n\nfn f(a: *mut Fam<H, u8>):\n    a.resizeRaw(0, 4)": "5:7: @unsafe resizeRaw is only inside unsafe",
    "struct H:\n    n: u32\n\nfn f(a: *Fam<H, u8>, h: *H) -> *u8:\n    return a.items(h)": "5:14: @unsafe items is only inside unsafe",
    "@unsafe\nfn raw(p: *u8) -> usize return cast<usize>(p)\n\nfn f(p: *u8) -> usize:\n    return raw(p)": "5:12: @unsafe raw is only inside unsafe",
    "@unsafe\nfn raw(p: *u8) -> usize return cast<usize>(p)\n\nfn f(p: *u8) -> usize:\n    x = block unsafe break raw(p)\n    return x": None,
    "@unsafe\nfn raw(p: *u8) -> usize return cast<usize>(p)\n\n@unsafe\nfn f(p: *u8) -> usize:\n    return raw(p)": None,
    "@unsafe\nfn raw() return\n\nfn f():\n    h = raw\n    h()": "5:9: raw is @unsafe: wrap it in a fn(...) with unsafe",
    "@unsafe\nfn raw() return\n\nfn take(h: fn()) h()\n\nfn f() take(raw)": "6:13: raw is @unsafe: wrap it in a fn(...) with unsafe, by take(h: fn())",
    "@unsafe\nfn raw() return\n\nfn f():\n    h = fn() unsafe raw()\n    h()": None,
    "fn f(p: *u8) -> fn() -> usize:\n    unsafe:\n        return fn() return cast<usize>(p)": "3:28: cast is only inside unsafe",
    "@unsafe\nfn f(p: *u8) -> fn() -> usize:\n    return fn() return cast<usize>(p)": "3:24: cast is only inside unsafe",
    "fn f(ps: []*u8) -> Vec<usize>:\n    unsafe:\n        return Vec(cast<usize>(p) for p in ps)": None,
    "fn f(fd: i32):\n    defer unsafe c.close(fd)": None,
    "fn f(p: *u8) -> usize:\n    unsafe:\n        unsafe:\n            a = cast<usize>(p)\n            _ = a\n        return a + cast<usize>(p)": "6:16: nothing is named a",
    "fn f(p: *u8) -> usize:\n    unsafe:\n        a = u32(0)\n        unsafe:\n            a = cast<usize>(p)\n        return a + cast<usize>(p)": None,
    "@entry\n@unsafe\nfn main(args: []Str) -> i32 return 0": "3:1: @entry is not @unsafe",
    "@unsafe\n@unsafe\nfn f() return": "2:2: @unsafe is said twice",
    "@unsafe\nstruct A:\n    n: u32": "2:1: @unsafe is of a function",
    "@unsafe\nvar X: u32": "2:1: @unsafe is of a function",
    "@intrinsic(\"swap\")\nfn badSwapBody(a: *mut T, b: *mut T) return": "2:4: no function intrinsic \"swap\"",
    # Interfaces: lazy duck-typed construction, embedding, nullability, errors.
    "struct NoMethod:\n    n: u32\n\nfn f():\n    x = NoMethod(1)\n    _ = Reader(&x)": "6:9: none of these takes (*mut NoMethod, []mut u8)\n    read(f: *mut File, buf: []mut u8) throws -> u32\n    read(r: *mut BytesReader, buf: []mut u8) -> u32\n    read(r: Reader, buf: []mut u8) throws -> u32\n    read(r: ReadCloser, buf: []mut u8) throws -> u32\n    read(r: ReadWriteCloser, buf: []mut u8) throws -> u32",
    "struct BadRet:\n    n: u32\n\nfn read(b: *mut BadRet, buf: []mut u8) -> bool:\n    _ = buf\n    return b.n != 0\n\nfn f():\n    x = BadRet(1)\n    _ = Reader(&x)": "10:9: this is a bool, and a u32 is needed",
    "interface NoThrow:\n    fn ping(p: *mut NoThrow)\n\nstruct Throwing:\n    n: u32\n\nfn ping(t: *mut Throwing) throws:\n    if t.n == 0:\n        throw 1\n\nfn f():\n    x = Throwing(1)\n    _ = NoThrow(&x)": "13:9: ping throws, and NoThrow.ping does not say so",
    "fn f(x: *File) -> Reader:\n    return Reader(x)": "2:19: Reader needs a *mut File, not a *File",
    "fn f(x: File) -> Reader:\n    return Reader(x)": "2:19: Reader takes a *mut T, not a File",
    "fn f():\n    r: Reader\n    _ = r": "2:5: r is given no value: there is no Reader of zeros, Reader is one",
    "fn f(a: Reader, b: Reader) -> bool:\n    return a == b": "2:14: no == of a Reader and a Reader",
    "interface CycA:\n    CycB\n\ninterface CycB:\n    CycA": "1:11: interface CycA embeds itself",
    "interface DupA:\n    fn m(a: *DupA)\n\ninterface DupB:\n    DupA\n    fn m(b: *DupB)": "6:8: method m is declared twice in interface DupB",
    "fn f(r: Reader) -> Closer:\n    return Closer(r)": "2:19: a Reader does not embed Closer: pass &x to adapt",
    "interface BadFirst:\n    fn m(x: u32)": "2:13: first parameter of m in interface BadFirst is BadFirst, *BadFirst or *mut BadFirst",
    "fn f() -> fn(r: Reader, buf: []mut u8) throws -> usize:\n    return read": "2:12: interface method read cannot be taken as a function value",
    "@opaque\ninterface BadAttr:\n    fn m(x: *BadAttr)": "2:1: @opaque is of a struct",
    "@unsafe\ninterface BadUnsafe:\n    fn m(x: *BadUnsafe)": "2:1: @unsafe is of a function",
    "interface ReadOnly:\n    fn ro(x: *ReadOnly) -> usize\n\nstruct MutOnly:\n    n: u32\n\nfn ro(m: *mut MutOnly) -> usize return m.n\n\nfn f():\n    x = MutOnly(1)\n    _ = ReadOnly(&x)": "11:9: none of these takes (*MutOnly)\n    ro(m: *mut MutOnly) -> u32\n    ro(x: ReadOnly) -> u32",
    "interface GenI<T>:\n    fn put(g: *mut GenI<T>, v: T)\n\nfn f():\n    x = u32(1)\n    _ = GenI(&x)": "6:9: GenI is of 1 types, not of 0",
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
    ("""// what it is of
@cold
fn f(a: u32) -> u32 return a
fn g(a: u32) -> u32 return a
@inline
fn h(a: u32) -> u32 return a
// the way in
@cold
@entry
fn main(args: []Str) -> i32: // seldom
    return 0
""", """// what it is of
@cold
fn f(a: u32) -> u32 return a


fn g(a: u32) -> u32 return a


@inline
fn h(a: u32) -> u32 return a


// the way in
@entry
@cold
fn main(args: []Str) -> i32: // seldom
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
    x    = a + b //  x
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
    defer unlock(m)

    defer:
        unlock(m)
    defer:
        unlock(m)
        unlock(n)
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
    less = Less fn(a, b) return a < b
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

    defer unlock(m)
    defer unlock(m)

    defer:
        unlock(m)
        unlock(n)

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

    less = Less fn(a, b) return a < b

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
    x = block -> ?u32:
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
    for x in s step n+=x, k -= 1 if x > 2:
      g(n)
    for i in range(n) step k.a*=1, g(i,k) , at=at.up():
      g(i)
    while aaaaaaaaaaaaaaaaaaaaaaaaaaaaaa > bbbbbbbbbbbbbbbbbbbbbbbbbbbbbb step i += 1 if x:
      g()
    for x in s if x step i += 1:
      g()
    block done loop step i += 1:
      g()
    g()
""", """fn f(a: u32) -> u32:
    bits = mode >> block if a == 1:
        break 6
        // the group
    else if a == 2:
        break 3
    else:
        break 0 // of others

    x = block -> ?u32:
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
        mode = block if a break 1 else break 2
        kind = a

    for x in s step n += x, k -= 1 if x > 2:
        g(n)

    for i in range(n) step k.a *= 1, g(i, k), at = at.up():
        g(i)

    while aaaaaaaaaaaaaaaaaaaaaaaaaaaaaa > bbbbbbbbbbbbbbbbbbbbbbbbbbbbbb:
        step i += 1 if x:
            g()

    for x in s if x step i += 1:
        g()

    block done loop step i += 1:
        g()

    g()
"""),
    # A when is as an if is; a file's first line is one line, however long.
    ("""// sk:build %s
// Of it.

fn f():
    when   ( sk.wasm and   not sk.no ) :
        g()
    else   when T==u8:
        g()
    else  h()
    x = block when (sizeof( T )==4)  break 1
    else:
        break 2
""" % " and not ab and ".join(["a"] * 9), """// sk:build %s
// Of it.


fn f():
    when sk.wasm and not sk.no:
        g()
    else when T == u8:
        g()
    else h()

    x = block when sizeof(T) == 4 break 1 else break 2
""" % " and not ab and ".join(["a"] * 9)),
    ("interface A:\n    B\n    fn f(a: *mut A, n: u32) throws -> usize\n", "interface A:\n    B\n    fn f(a: *mut A, n: u32) throws -> usize\n"),
]
# Such texts of some lines: what is made of each, and those there is nothing to be
# made of.
STYLE_SHORT = {
    "": "",
    "fn f() return g() else return 0\n": "fn f():\n    return g() else:\n        return 0\n",
    "fn f():\n    for x in y if z yield g(x) else return\n": "fn f():\n    for x in y if z:\n        yield g(x) else:\n            return\n",
    "fn f():\n    x = block break g() else break 1\n": "fn f():\n    x = block:\n        break g() else:\n            break 1\n",
    "fn f():\n    a.sort fn(b) return g(b) else e return e\n": "fn f():\n    a.sort fn(b):\n        return g(b) else e:\n            return e\n",
    "fn f():\n    throw g() else return\n    a += g() else h()\n": "fn f():\n    throw g() else:\n        return\n\n    a += g() else h()\n",
    "\n": "",
    "\n\n\n": "",
    "fn f() return\n\n": "fn f() return\n",
    "fn f():\n  return\n": "fn f() return\n",
    "// один\nconst a = \"два\" // три\nconst bc = 'ч' // четыре\n": "// один\nconst a  = \"два\" // три\nconst bc = 'ч'   // четыре\n",
    "const a = 1 // слово слово слово слово слово слово слово слово слово слово слово слово слово слово слово слово слово слово слово слово слово слово слово слово слово слово слово слово слово слово \n": "// слово слово слово слово слово слово слово слово слово слово слово слово слово\n// слово слово слово слово слово слово слово слово слово слово слово слово слово\n// слово слово слово слово\nconst a = 1\n",
    "//x\n//  y\n//\n// z\n": "// x\n//  y\n//\n// z\n",
    "// ---- a title ---- of two ----\n": "// ---- a title ---- of two ----------------------------------------------------\n",
    "// ---- one ----\n": "// ---- one --------------------------------------------------------------------\n",
    "// ----  ----\n": "// ----  -----------------------------------------------------------------------\n",
    "// ---- ----\n": "// ---- ----\n",
    "// word word word word word word word word word word word word word word word word word word word word word word word word word word word word word word word word word word word word word word word word \n": "// word word word word word word word word word word word word word word word\n// word word word word word word word word word word word word word word word\n// word word word word word word word word word word\n",
    "fn f(x: Vec<Vec<u8>>) return\n": "fn f(x: Vec<Vec<u8>>) return\n",
    "fn f() return a < b >> d\n": "fn f() return a < b >> d\n",
    "fn f() return a<T>(b) >> d\n": "fn f() return a<T>(b) >> d\n",
    "enum:\n    A\n    BCD = 2 // two\n    E\n": "enum:\n    A\n    BCD = 2 // two\n    E\n",
    "@intrinsic(\"id\")\nfn f<T>(a: *T) -> ?[]mut T\n": "@intrinsic(\"id\")\nfn f<T>(a: *T) -> ?[]mut T\n",
    "@opaque\n@intrinsic(\"error\")\nstruct Box<T>:\n    x: T\n": "@intrinsic(\"error\")\n@opaque\nstruct Box<T>:\n    x: T\n",
    "@intrinsic(\"error\")\nunion MyErr<T>:\n    why: i32\n    got: T\n": "@intrinsic(\"error\")\nunion MyErr<T>:\n    why: i32\n    got: T\n",
    "fn f():\n    if a:\n        g()\n    // of a\n    else: // other\n        h()\n": "fn f():\n    if a:\n        g()\n        // of a\n    else: // other\n        h()\n",
    "fn f():\n    g(1):\n        2\n        fn(x):\n            return x\n        new A:\n            b = 3\n            cd = 4\n": "fn f():\n    g(1):\n        2\n        fn(x):\n            return x\n\n        new A:\n            b  = 3\n            cd = 4\n",
    "fn f():\n    x = A:\n        [B] = 1\n        [B + 1] = fn() return 1\n": "fn f():\n    x = A:\n        [B]     = 1\n        [B + 1] = fn() return 1\n",
    "fn f():\n    x = ?(u32, *mut fn(a: u32) throws -> [4]u8)(null)\n": "fn f() x = ?(u32, *mut fn(a: u32) throws -> [4]u8)(null)\n",
    # Implicit blocks, = alignment, scope-aware reassignment, and canonical blank lines.
    "fn f():\n    a: u32\n    b: u32\n    x = 1\n\n    long = 2\n    g(x)\n    x.v = long\n    x = 3\n    x.count += 1\n    yield x\n    yield long\n    z = 3\n    return z\n": "fn f():\n    a: u32\n    b: u32\n\n    x    = 1\n    long = 2\n\n    g(x)\n\n    x.v      = long\n    x        = 3\n    x.count += 1\n\n    yield x\n    yield long\n\n    z = 3\n\n    return z\n",
    # Auto-folding header chains and one-line functions.
    "fn f(a: u32) -> u32:\n    return a + 1\n": "fn f(a: u32) -> u32 return a + 1\n",
    "fn f():\n    if a:\n        g()\n    else:\n        for i in range(n):\n            if i:\n                h(i)\n": "fn f():\n    if a:\n        g()\n    else for i in range(n) if i:\n        h(i)\n",
    "fn f() -> u32:\n    x = block:\n        if a:\n            break 1\n        else:\n            break 2\n    return x\n": "fn f() -> u32:\n    x = block if a break 1 else break 2\n\n    return x\n",
    "fn f() -> u32:\n    x = block -> u32:\n        if a:\n            break 1\n        else:\n            break 2\n    return x\n": "fn f() -> u32:\n    x = block -> u32 if a break 1 else break 2\n\n    return x\n",
    "@unsafe\nfn f() return\n": "@unsafe\nfn f() return\n",
    "fn f():\n    unsafe:\n        c.close(fd)\n": "fn f() unsafe c.close(fd)\n",
    "fn f():\n    defer unsafe:\n        c.close(fd)\n": "fn f() defer unsafe c.close(fd)\n",
    "fn f(p: *u8) -> usize:\n    unsafe:\n        return cast<usize>(p)\n": "fn f(p: *u8) -> usize unsafe return cast<usize>(p)\n",
    "fn f(a: bool, p: *u8) -> usize:\n    if a unsafe return cast<usize>(p)\n    return 0\n": "fn f(a: bool, p: *u8) -> usize:\n    if a unsafe:\n        return cast<usize>(p)\n\n    return 0\n",
    "fn fromC(text: *u8, extra: usize) -> []u8:\n    unsafe return Span(text, c.strlen(text) + extra)\n": "fn fromC(text: *u8, extra: usize) -> []u8 unsafe:\n    return Span(text, c.strlen(text) + extra)\n",
    "fn f() -> usize:\n    x = block:\n        unsafe:\n            break cast<usize>(p)\n    return x\n": "fn f() -> usize:\n    x = block unsafe break cast<usize>(p)\n\n    return x\n",
    "fn f() -> u32:\n    x = block:\n        if a:\n            break 1\n        else:\n            unsafe:\n                break c.open(p, 0)\n    return x\n": "fn f() -> u32:\n    x = block if a break 1 else unsafe break c.open(p, 0)\n\n    return x\n",
}
UNSTYLED = {
    "fn f()": "1:7: ':' is needed here, not the end of a line",
    "\tfn f() return\n": "1:1: a tab: a line is indented by spaces",
    "fn f():\n        return\n    return\n": "3:5: a line as deep as none before it",
    "# no\n": "1:1: a comment begins with //",
    "fn f() return `\n": "1:15: no token begins with '`'",
    "fn f() return g(\"\n": "1:17: no token begins with '\"'",
    "fn f() return g(')\n": "1:17: no token begins with \"'\"",
    "fn f() return (1]\n": "1:17: ']' closes nothing",
    "fn f() return (1\n": "1:15: '(' is not closed",
    "fn f()) return\n": "1:7: ')' closes nothing",
    "fn f() return g(1, // one\n    2)\n": "1:20: a comment within brackets: it goes above the line, or after its end",
    "fn f() return g(1,\n    // one\n    2)\n": "2:5: a comment within brackets: it goes above the line, or after its end",
    "fn f() return a < b < d\n": "1:21: a comparison of a comparison: say which with and",
    "fn f() return a > > b\n": "1:19: a name is needed here, not '>'",
    "x = 1\n": "1:1: a file is of functions, structs, unions, enums, types, consts and vars, not 'x'",
    "@cold\n@inline\nfn f() return\n": "3:1: @cold keeps a function out of who calls it, and @inline puts it there",
    "@cold\n@cold\nfn f() return\n": "2:2: @cold is said twice",
    "@what\nfn f() return\n": "1:2: no attribute what",
    "@cold\nstruct A:\n    a: u32\n": "2:1: @cold is of a function",
    "@entry\nstruct A:\n    a: u32\n": "2:1: @entry is of a function",
    "@unsafe\nstruct A:\n    a: u32\n": "2:1: @unsafe is of a function",
    "@unsafe\n@unsafe\nfn f() return\n": "2:2: @unsafe is said twice",
    "@entry\n@unsafe\nfn main(args: []Str) -> i32 return 0\n": "3:1: @entry is not @unsafe",
    "fn f():\n    break\n": "2:10: a name is needed here, not the end of a line",
    "fn f():\n    x = block a:\n        break\n": "3:9: this block has a name, and its break says it: break a, and what it gives",
    "fn f():\n    x = block a:\n        break 1\n": "3:9: this block has a name, and its break says it: break a, and what it gives",
    "fn f():\n    x = block:\n        break block:\n            break 1\n": "3:15: each way of a block may break by itself: there is no value for it to give",
    "fn f():\n    x = (block: 1)\n": "2:17: no block is in brackets: what a function does there goes on from it, fn(x) return x, or it is under the call, f fn(x):",
    "fn f():\n    a, b.x = g()\n": "2:10: a value of several is given to names",
    "fn f():\n    if a if b:\n        g()\n    else:\n        h()\n": "4:5: an else after headers in a row: of which? Give the if a block of its own",
    "fn f():\n    x = {1}\n": "2:9: a value has no braces: T(a, b), or T: and its fields under it",
    "fn f():\n    tail 1\n": "2:5: tail is of a call",
    "fn f():\n    x = [a for a in b]\n": "2:12: [a, b] is an array of so many: what comes of a for is made a list of by its type, Vec(x for x in y)",
    "fn f():\n    g(a, x for x in y)\n": "2:12: what a for gives is in brackets of its own when it is not all that is given: f(a, (x for x in y))",
    "fn f():\n    g(x for x in y while z)\n": "2:20: what a for gives goes on with a for or an if, or ends: ')' is needed here, not 'while'",
    "fn f():\n    c = 1\n": "2:5: c is what all of C's is said by, c.open: another name is needed here",
    "fn f(c: u32) return\n": "1:6: c is what all of C's is said by, c.open: another name is needed here",
    "struct A<TT>:\n    a: u32\n": "1:10: a type that something is of is one capital letter",
    "fn f():\n    x = [u8; 3]\n": "2:12: ',' is needed here, not ';'",
    "fn f():\n    g(fn(x): x)\n": "2:14: no block is in brackets: what a function does there goes on from it, fn(x) return x, or it is under the call, f fn(x):",
    "const a =\n": "1:10: a name is needed here, not the end of a line",
    "fn f() -> return\n": "1:11: a name is needed here, not 'return'",
    "extern \"id\" fn f() return\n": "1:1: a file is of functions, structs, unions, enums, types, consts and vars, not 'extern'",
    "@inline\n@intrinsic(\"id\")\nfn f()\n": "3:1: @inline is of a function that is written here",
    "@opaque\n@intrinsic(\"id\")\nstruct S\n": "3:1: @opaque is of a struct that is written here",
    "const a=1\nfn f(  a:u32,b :u32 )->u32 :\n    x=a+b    //  x\n    long = a*b // y\n    if (a): return x\n": "5:13: a block begins on the next line",
    "fn f():\n    a: u32 = 1\n": "2:12: no type is said with =: say x = T(...)",
    "const a: u32 = 1\n": "1:8: a const has no : T: say const X = T(...)",
    "var a: u32 = 1\n": "1:12: no type is said with =: say var X = T(...)",
}
# Texts that have a name of 44 to 79 letters: what is made of one from so many on,
# as it goes past the end of a line somewhere among them.
STYLE_WIDE = {
    "fn f():\n    for x in %s if x return x\n": {44: "fn f():\n    for x in %s if x:\n        return x\n", 62: "fn f():\n    for x in %s:\n        if x:\n            return x\n"},
    "fn f():\n    for x in %s if x block _ g(x)\n": {44: "fn f():\n    for x in %s if x block _ g(x)\n", 50: "fn f():\n    for x in %s if x block _:\n        g(x)\n", 54: "fn f():\n    for x in %s if x:\n        block _ g(x)\n", 62: "fn f():\n    for x in %s:\n        if x block _ g(x)\n"},
    "fn f():\n    return %s(1, 2) else return 3\n": {44: "fn f():\n    return %s(1, 2) else:\n        return 3\n", 58: "fn f():\n    return %s(\n        1,\n        2\n    ) else:\n        return 3\n"},
    "fn f():\n    x = %s(1, 2) else return 3\n": {44: "fn f():\n    x = %s(1, 2) else:\n        return 3\n", 61: "fn f():\n    x = %s(\n        1,\n        2\n    ) else:\n        return 3\n"},
    "fn f():\n    x = %s + block if a:\n        break 1\n    else:\n        break 2\n": {44: "fn f():\n    x = %s + block if a:\n        break 1\n    else:\n        break 2\n", 59: "fn f():\n    x = %s + block:\n        if a:\n            break 1\n        else:\n            break 2\n"},
    "fn f():\n    x = %s fn(a) return a\n": {44: "fn f():\n    x = %s fn(a) return a\n", 58: "fn f():\n    x = %s fn(a):\n        return a\n", 66: "fn f():\n    x = %s:\n        fn(a) return a\n"},
    "fn f():\n    x = A:\n        a = %s + 1 // one\n": {44: "fn f():\n    x = A:\n        a = %s + 1 // one\n", 58: "fn f():\n    x = A:\n        // one\n        a = %s + 1\n", 65: "fn f():\n    x = A:\n        a = (\n            %s\n            + 1\n        ) // one\n"},
    "fn f():\n    if %s and b:\n        g()\n": {44: "fn f():\n    if %s and b:\n        g()\n", 67: "fn f():\n    if (\n        %s\n        and b\n    ):\n        g()\n"},
    "fn f():\n    return a + %s\n": {44: "fn f() return a + %s\n", 63: "fn f():\n    return a + %s\n", 66: "fn f():\n    return (\n        a + %s\n    )\n", 69: "fn f():\n    return (\n        a\n        + %s\n    )\n"},
    "fn f(a: %s) -> u32 return 1\n": {44: "fn f(a: %s) -> u32 return 1\n", 56: "fn f(a: %s) -> u32:\n    return 1\n", 64: "fn f(\n    a: %s\n) -> u32:\n    return 1\n"},
    "// of a %s b\nconst a = 1\n": {44: "// of a %s b\nconst a = 1\n", 71: "// of a %s\n// b\nconst a = 1\n", 73: "// of a\n// %s b\nconst a = 1\n", 76: "// of a\n// %s\n// b\nconst a = 1\n"},
    "const a = 1 // of a %s b\n": {44: "const a = 1 // of a %s b\n", 59: "// of a %s b\nconst a = 1\n", 71: "// of a %s\n// b\nconst a = 1\n", 73: "// of a\n// %s b\nconst a = 1\n", 76: "// of a\n// %s\n// b\nconst a = 1\n"},
    "fn f():\n    step_ = g(%s, (x for x in y))\n": {44: "fn f() step_ = g(%s, (x for x in y))\n", 47: "fn f():\n    step_ = g(%s, (x for x in y))\n", 50: "fn f():\n    step_ = g(\n        %s,\n        (x for x in y)\n    )\n"},
    "fn f():\n    while a step %s += 1:\n        g()\n": {44: "fn f():\n    while a step %s += 1:\n        g()\n", 58: "fn f():\n    while a:\n        step %s += 1:\n            g()\n"},
    "fn f():\n    if a:\n        g()\n    else: // %s\n        h()\n": {44: "fn f():\n    if a:\n        g()\n    else: // %s\n        h()\n", 68: "fn f():\n    if a:\n        g()\n    else:\n        // %s\n        h()\n"},
    "fn f():\n    block _ for x in %s block next:\n        g()\n": {44: "fn f():\n    block _ for x in %s block next:\n        g()\n", 48: "fn f():\n    block _ for x in %s:\n        block next:\n            g()\n", 59: "fn f():\n    block _:\n        for x in %s:\n            block next:\n                g()\n"},
    "struct A:\n    a: %s // one\n": {44: "struct A:\n    a: %s // one\n", 67: "struct A:\n    // one\n    a: %s\n"},
}

# The cases of tst/sk/common.sk and tst/sk/run.sk: the number of one, how it
# ends, and what it says then.
RUNS = {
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
# Those of tst/sk/run.sk in the system alone, where a collection makes the memory
# less: what was looked at before a call is no more after it.
RUNS_LESS = {
    21: ("an old address after a call", 139, ""),
    22: ("an old address after a call on one of the ways", 139, ""),
    23: ("an old address after a call and a branch", 139, ""),
    24: ("an old address in a loop with a call", 139, ""),
}
# That of tst/sk/run.sk in so little memory that more than a half of it lives: a
# collection has no place to move that to.
RUNS_TIGHT = {
    25: ("more than a half of the memory lives", 0, ""),
}
TIGHT = "12M"


# Programs of what they say alone, with nothing of lib/sk: a Vec and an each
# of one's own, and what is an error where there is none.
ALONE = {
    "": None,
    """
struct Span<T>:
    ptr: ?*T
    len: usize

struct MutSpan<T>:
    ptr: ?*mut T
    len: usize

type Each<A> = fn(give: fn(x: A) -> bool)

fn notFits() -> Never unsafe c.abort()
fn outside(at: usize, count: usize) -> Never unsafe c.abort()

struct Vec<A>:
    items: [8]A
    n:     usize

fn construct(v: *mut Vec<A>, items: Each<A>):
    for x in items if v.n < 8:
        v.n += 1
        MutSpan(&v.items[0], v.n)[v.n - 1] = x

fn range(high: u32) -> u32:
    i = u32(0)

    while i < high:
        yield i

        i += 1

fn each(v: *Vec<A>) -> A:
    for i in range(v.n):
        yield Span(&v.items[0], v.n)[i]

fn sum(n: u32) -> u32:
    v = Vec(x * x for x in range(n))
    all = u32(0)

    for x in v:
        all += x

    return all
""": None,
    "fn f(a: []u8) -> u32:\n    n = u32(0)\n    for x in a:\n        n += x\n    return n": "3:14: a for goes through what a function yields, or what has an each(): not a []u8",
    "struct Span<T>:\n    items: u32\n    count: usize\n\nfn f(a: []u8) -> usize return a.count": "1:8: Span has fields of ?*T and usize",
    "fn f(a: *mut u32) -> u32:\n    return take(a)": "2:12: no function is named take",
    "fn f(a: Vec<u32>):\n    return": "1:9: no type is named Vec",
    """
type Errno = i32

@intrinsic("error")
struct MyErr<T>:
    ok:   bool
    code: Errno
    val:  T

@intrinsic("error.ok")
fn makeOk(v: T) -> MyErr<T>:
    return MyErr(true, 0, v)

@intrinsic("error.why")
fn makeWhy<T>(why: Errno) -> MyErr<T>:
    zero: T
    return MyErr(false, why, zero)

fn value(e: *MyErr<T>) -> ?T:
    if e.ok:
        return e.val
    return null

fn error(e: *MyErr<T>) -> Errno return e.code

fn div(a: u32, b: u32) throws -> u32:
    if b == 0:
        throw 22
    return a / b

fn safe(a: u32, b: u32) -> u32:
    return div(a, b) else e:
        return u32(e)
""": None,
    "@entry\nfn run(args: []Str) return 0": None,
    "@entry\nfn badArgs() -> i32 return 0": "2:4: @entry is fn(args: []Str) -> i32",
    "@entry\nfn badRet(args: []Str) -> u32 return 0": "2:4: @entry is fn(args: []Str) -> i32",
    "@entry\nfn badInferred(args: []Str):\n    _ = args": "2:4: @entry is fn(args: []Str) -> i32",
    "@entry\nfn badThrows(args: []Str) throws -> i32 return 0": "2:4: @entry is fn(args: []Str) -> i32",
    "@entry\nfn badGeneric<T>(args: []Str) -> i32 return 0": "2:4: @entry is fn(args: []Str) -> i32",
    "@entry\nfn first(args: []Str) -> i32 return 0\n\n@entry\nfn second(args: []Str) -> i32 return 0": "5:4: @entry is already defined",
}

# What a when leaves of a program, and which files a program is of. None is right,
# as above; what is said of a command is no line's.
FLAGS = [
    # A way that is not taken is read, and nobody looks at what it says.
    ("", "fn f():\n    when sk.no:\n        nobody(knows, u8(300))", None),
    ("", "fn f():\n    when not sk.no:\n        nobody(knows, u8(300))", "3:9: no function is named nobody"),
    ("", "fn f():\n    when sk.no:\n        f(", "3:10: '(' is not closed"),
    ("", "fn f():\n    when sk.no:\n        n = 1\n    else when not sk.no:\n        m = 1", "5:9: m is never read"),
    ("yes", "fn f():\n    when sk.yes:\n        n = 1\n    else when not sk.no:\n        m = 1", "3:9: n is never read"),
    ("yes", "fn f():\n    when sk.yes and not sk.no or sk.maybe:\n        n = 1", "3:9: n is never read"),
    ("yes", "fn f():\n    when sk.yes and (sk.no or sk.maybe):\n        n = 1", None),
    ("yes", "fn f():\n    if sk.yes:\n        n = 1", "3:9: n is never read"),
    # What is read there only, and what is left there only, is so.
    ("", "fn f(m: u64):\n    n = m\n    b: Buffer\n    s = b.all()\n    when sk.no:\n        what(n, s)", None),
    ("", "fn f(m: u64):\n    when sk.no:\n        what(m)\n    n = m\n    b: Buffer\n    s = b.all()\n    when not sk.no:\n        return\n    what(n, s)", None),
    ("", "fn f(m: u64):\n    n = m\n    when sk.no:\n        what(m)", "2:5: n is never read"),
    ("", "fn f():\n    block out:\n        when sk.no:\n            break out", None),
    ("", "fn f() -> u32:\n    n = block:\n        when sk.no:\n            break 1\n    return n", "2:9: no break gives this block's value"),
    ("", "fn f() -> u32:\n    n = block when sk.no:\n        break 1\n    else:\n        break u32(2)\n    return n", None),
    # What leaves by one that is taken has what is after it for its other way.
    ("", "fn f() -> u32:\n    when not sk.no:\n        return 1\n    return nobody()", None),
    ("", "fn f() -> u32:\n    when sk.no:\n        return 1\n    return nobody()", "4:12: no function is named nobody"),
    ("", "fn f() -> u32:\n    when sk.no:\n        return 1", "1:4: f ends without the u32 it gives"),
    ("", "fn f() -> u32:\n    return 1\n    when sk.no:\n        return 2", "3:5: nothing comes here"),
    ("", "fn f(n: u32) -> u32:\n    if n:\n        return 1\n    else when sk.no:\n        return nobody()\n    else:\n        return 2", None),
    # What it may ask: of what decides nothing any more nobody asks.
    ("", "const N = 3\n\nfn f():\n    when N > 2 and N * 2 == 6:\n        nobody()", "5:9: no function is named nobody"),
    ("", "fn f(n: u32):\n    when n > 2:\n        return", "2:12: a when asks what the compiler knows: a flag, sk.wasm, a const, the size of a number's type, or which type one is"),
    ("", "fn f(n: u32):\n    when sk.no and n > 2:\n        return", None),
    ("", "fn f(n: u32):\n    when not sk.no or n > 2:\n        return", None),
    ("", "fn f(n: T) -> Str:\n    when T == u8:\n        return n.byte\n    else when sizeof(T) == 8:\n        return n.wide\n    return \"other\"\n\nfn g():\n    _ = f(u32(1))", None),
    ("", "fn f(n: T) -> Str:\n    when T == u8:\n        return n.byte\n    return \"other\"\n\nfn g():\n    _ = f(u8(1))", "3:18: a u8 has no byte\n    in f of T = u8, text:7:9"),
    ("", "fn f(n: T) -> Str:\n    when T != u8 and sizeof(T) == 8:\n        return n.wide\n    return \"other\"\n\nfn g():\n    _ = f(u64(1))", "3:18: a u64 has no wide\n    in f of T = u64, text:7:9"),
    ("", "type Word = u32\n\nfn f():\n    when Word == u32 and Node != View:\n        nobody()", "5:9: no function is named nobody"),
    ("", "fn f():\n    when u8 < u16:\n        return", "2:13: of two types a when asks == or !="),
    ("", "fn f():\n    when u8 == 8:\n        return", "2:16: a when asks of a type that has a name"),
    ("", "fn f():\n    when u8 == Nobody:\n        return", "2:16: no type is named Nobody"),
    ("", "fn f():\n    when sizeof(Node) == 8:\n        return", "2:23: a when asks what the compiler knows: a flag, sk.wasm, a const, the size of a number's type, or which type one is"),
    # Where it is, and what it is no name for.
    ("", "fn f(n: ?*Node):\n    when m = n:\n        return", "2:5: a when names nothing: what it asks the compiler knows"),
    ("", "when sk.no:\n    fn f() return", "1:1: a when is in a function: which files are of a program their first lines say, // sk:build"),
    ("", "fn f():\n    when sk:\n        return", "2:10: sk is what the flags of the compiler are said by, sk.wasm"),
    ("", "fn f(sk: u32) return", "1:6: a name is needed here, not 'sk'"),
    ("", "fn f(n: bool):\n    if n when sk.no return\n    else return", "3:5: an else after headers in a row: of which? Give the if a block of its own"),
    # A file, by its first line.
    ("", "// sk:build no\n\nfn f() nobody()", None),
    ("", "// sk:build not no\n\nfn f() nobody()", "3:8: no function is named nobody"),
    ("a b", "// sk:build a and (no or b)\n\nfn f() nobody()", "3:8: no function is named nobody"),
    ("a b", "// sk:build a and not b or no // why\n\nfn f() nobody()", None),
    ("a", "// sk:build b\n\nfn f():\n    when sk.a:\n        return", None),
    ("", "// sk:build no\n\nfn f() f(", "3:9: '(' is not closed"),
    ("", "// sk:build\n\nfn f() return", "1:12: a flag is needed here, after a space"),
    ("", "// sk:builds\n\nfn f() return", "1:12: a flag is needed here, after a space"),
    ("", "// sk:build a b\n\nfn f() return", "1:15: a line ends here, not with 'b'"),
    ("", "// sk:build a == b\n\nfn f() return", "1:15: what a file is of are flags, with and, or, not and brackets"),
    ("", "// sk:build sk.a\n\nfn f() return", "1:13: what a file is of are flags, with and, or, not and brackets"),
    ("", "// Of it.\n\n// sk:build a\nfn f() return", "3:1: // sk:build is what a file begins with"),
    # A flag of a command.
    ("a", "fn f() return", "--flag a: no file asks for it"),
    ("wasm", "fn f() return", "--flag wasm: the compiler itself says it"),
    ("host", "fn f() return", "--flag host: the compiler itself says it"),
    ("", "// sk:build host\n\nfn f() nobody()", None),
    ("a-b", "fn f() return", "--flag a-b: a flag is a name"),
    ("1a", "fn f() return", "--flag 1a: a flag is a name"),
    ("not", "fn f() return", "--flag not: a flag is a name"),
]

MAIN = """
@intrinsic("fam")
struct Fam<S, T>

struct StrHead:
    count: usize

@intrinsic("str")
struct Str:
    data: Fam<StrHead, u8>

fn helper() return
"""


def program(files, where):
    """The files of a program, there."""
    for path, text in files:
        Path(where, path).write_text(text)

    return [path for path, _ in files]


def of_names(paths):
    return [arg for path in paths for arg in ("--c", path)]


def rejects(shiton, paths, case):
    """How a program is not what it is to be: one that is right is made wasm
    too, which the compiler looks at before it writes it."""
    emit, others, text, want, *raised = case

    def run(*args):
        got = subprocess.run(args, cwd=where, stdin=subprocess.DEVNULL, capture_output=True, text=True)
        return got.returncode, got.stdout + got.stderr

    with tempfile.TemporaryDirectory() as where:
        files = program([*others, ("text", text + "\n")], where)
        flags = [arg for flag in raised for arg in ("--flag", flag)]
        ended, said = run(shiton, "--check", *flags, *of_names(paths), *files)
        says = "%s\n" % (want if want.startswith("--") else "text:%s" % want) if want else ""

        if emit and not (said or ended or want):
            ended, said = run(shiton, "--style", *files)
            ended, said = (ended, said) if ended else run(shiton, "--name", "right", *flags, *of_names(paths), "-o", "it.wasm", *files)

    return "" if (said, ended) == (says, bool(want)) else "---\n%s\n  want: %s\n  says, with status %d: %s" % (text, want, ended, said[:2000])


def rejections(shiton, paths):
    cases = []

    for of, emit, library, common in (WRONG, True, CORE, COMMON), (ALONE, False, [], MAIN):
        others = [*library, ("common", common)]
        cases += [(emit, others, text, want) for text, want in of.items()]

        if of is WRONG:
            cases += [(emit, others, text, want, *flags.split()) for flags, text, want in FLAGS]

    with ThreadPoolExecutor(PARTS) as pool:
        return [said for said in pool.map(lambda case: rejects(shiton, paths, case), cases) if said]


def styled(shiton, texts):
    """What the compiler makes of some texts, each a file, and says of each."""
    with tempfile.TemporaryDirectory() as where:
        paths = [Path(where, "%d.sk" % i) for i in range(len(texts))]

        for path, text in zip(paths, texts):
            path.write_text(text)

        got = subprocess.run([*shiton, "--style", *(path.name for path in paths)], cwd=where, stdin=subprocess.DEVNULL, capture_output=True, text=True)
        said = [""] * len(texts)

        for line in got.stderr.splitlines():
            number, line = re.fullmatch(r"(\d+)\.sk:(.*)", line).groups()
            said[int(number)] += line

        if got.returncode != any(said) or got.stdout:
            raise SystemExit("%s --style: status %d: %s" % (shiton[-1], got.returncode, got.stdout + got.stderr))

        return [(path.read_text(), of) for path, of in zip(paths, said)]


def styles():
    """The texts, and what there is to be of each: that, or what is said."""
    yield from ((text, want, "") for text, want in [*STYLE, *STYLE_SHORT.items()])
    yield from ((text, text, want) for text, want in UNSTYLED.items())

    for text, forms in STYLE_WIDE.items():
        for count in range(44, 80):
            yield text % ("n" * count), forms[max(n for n in forms if n <= count)] % ("n" * count), ""


def unlike_styles(shiton):
    of = list(styles())
    return ["---\n%s\n  want:\n%s%s\n  got:\n%s%s" % (text, want, says, *got)
            for (text, want, says), got in zip(of, styled([shiton], [text for text, *_ in of])) if got != (want, says)]


def here(cases, *program):
    """What a program of this machine does in each of its cases."""
    of = [subprocess.Popen([*program, str(case)], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE) for case in cases]
    ends = [one.communicate() for one in of]
    return [(one.returncode, *said) for one, said in zip(of, ends)]


def unlike(name, status, says, got, out, err):
    """Says that a case does what it is not to."""
    first = err.decode().splitlines()[0] if err else ""

    if (got, first) == (status, says) and not out:
        return ""

    return "%s: status %d, not %d: %r, not %r\n%s" % (name, got, status, first, says, err.decode())


def runs(vm, chaos, rootfs, program):
    programs, want = [], []

    for path, name, of in (program, "sk", RUNS_LESS), (program, "sk", RUNS):
        programs += [(name.split()[-1], Path(path).read_bytes(), [str(case)], b"") for case in of]
        want += [(name, case) for case in of.values()]

    of_sk = programs[-len(RUNS):]
    want += [("sk, collected at each new", case) for case in RUNS.values()]
    want += [("sk, collected at each new where it is", case) for case in RUNS.values()]
    want += [("sk, --asan", case) for case in RUNS.values()]
    want += [("sk in " + TIGHT, case) for case in RUNS_TIGHT.values()]

    with ThreadPoolExecutor() as pool:
        parts = [pool.submit(system.run, vm, rootfs, programs), pool.submit(system.run, chaos, rootfs, of_sk, by=("env", "PIZDOS_CHAOS=collect@0")),
                 pool.submit(system.run, chaos, rootfs, of_sk, by=("env", "PIZDOS_CHAOS=collect@0,slide@0")),
                 pool.submit(system.run, vm, rootfs, of_sk, flags=["--asan"]),
                 pool.submit(here, RUNS_TIGHT, vm, "run", "--memory", TIGHT, "--", program)]
        ends = [end for part in parts for end in part.result()]

    return ["%s: %s" % (name, said) for (name, case), end in zip(want, ends, strict=True) if (said := unlike(*case, *end))]


def header(got):
    """The names of tst/sk/c/include/odd.h are those of tst/sk/c/names.json."""
    want = ROOT / "tst" / "sk" / "c" / "names.json"
    lines = list(difflib.unified_diff(want.read_text().splitlines(), Path(got).read_text().splitlines(), str(want), "got", lineterm="", n=0))
    return ["\n".join(lines)] if lines else []


def main():
    if len(sys.argv) != 8:
        raise SystemExit(__doc__)

    *of_runs, shiton, kernel, odd = map(os.path.abspath, sys.argv[1:])

    with ThreadPoolExecutor() as pool:
        parts = [pool.submit(rejections, shiton, [kernel, odd]), pool.submit(unlike_styles, shiton), pool.submit(runs, *of_runs), pool.submit(header, odd)]
        failed = [said for part in parts for said in part.result()]

    print("\n".join(failed), end="\n" * bool(failed))
    print("%d programs, %d styles, %d runs: %s" % (
        len(WRONG) + len(FLAGS) + len(ALONE), len(list(styles())), len(RUNS_LESS) + len(RUNS_TIGHT) + 4 * len(RUNS), "%d failed" % len(failed) if failed else "OK"))
    sys.exit(bool(failed))


if __name__ == "__main__":
    main()
