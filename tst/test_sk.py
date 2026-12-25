#!/usr/bin/env python3
"""The language, as its compiler has it, bin/shiton: what it does not let a
program say, where, and in which words; the style it wants a file in; and what a
program of tst/sk does when it runs, the ends of it the language has among that;
so too of a program with a GC, in the system, there again with a collection at
each new, and as Python here; and of the tagged unions in tst/sk/shapes.sk.
one; and what bin/shiton/c.py says of a header of C's.

    test_sk.py <vm> <vm with chaos> <rootfs> <runtime> <gc> <shiton> <kernel.json> <names.json of libc> <names.json of tst/sk/c>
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

# What a program says, and what the compiler says of it: where, and why it is none.
# One of None is right.
WRONG = {
    # Numbers.
    "fn f(a: u64) -> u32:\n    return a": "2:12: this is a u64, and a u32 is needed: say u32(...)",
    "fn f(a: i32, b: u32) -> bool:\n    return a < b": "2:14: an i32 and a u32: neither has every value of the other. Say which it is, i32(...)",
    "fn f(a: i32, b: u32) -> i64:\n    return a + b": "2:14: an i32 and a u32: neither has every value of the other. Say which it is, i32(...)",
    "fn f() -> u8:\n    return 256": "2:12: 256 is no u8",
    "fn f() -> u32:\n    return u32(-1)": "2:12: -1 is no u32",
    "const Big = u32(1 << 32)": "1:13: 4294967296 is no u32",
    "fn f(a: u32) -> u32:\n    return a << 32": "2:14: a shift by 32 of a u32",
    "fn f(a: u32) -> u32:\n    return a / 0": "2:14: a division by 0",
    "fn f(a: u32) -> u32:\n    return -a": "2:12: a u32 has no sign",
    "fn f(a: u32) -> u32:\n    return a + true": "2:14: this is of numbers, not of a bool",
    "fn f(a: u32) -> bool:\n    return a > 300u8": "2:16: 300u8 is no number",
    "fn f(a: u32) -> bool:\n    return a > u8(300)": "2:16: 300 is no u8",
    "fn f(a: u32) -> bool:\n    return a < 2 < 3": "2:18: a comparison of a comparison: say which with and",
    "const Mode = 0777": "1:14: a number of base 8 is written in hex: 0x1ff",
    # Names.
    "fn f():\n    cuont = 1": "2:5: cuont is never read",
    "fn f(n: *mut Node):\n    v = new Node\n    v.number = 1": None,
    "fn f():\n    n: Node\n    n.number = 1": "2:5: n is never read",
    "fn f() -> u32:\n    return nothing": "2:12: nothing is named nothing",
    "fn f(a: u32):\n    a: u32": "2:5: a is there already",
    "fn f():\n    a: u32 = 1": "2:12: no type is said with =: say x = T(...)",
    "const Big: u32 = 1": "1:10: a const has no : T: say const X = T(...)",
    "var x: u32 = 1": "1:12: no type is said with =: say var x = T(...)",
    "var x: u32\n\nfn f(x: u32):\n    return": "3:6: x is a global's name",
    "var b: Ref<Node>\n\nfn f() -> u32:\n    return min(u32(1), 2)": None,
    "const a = 1\n\nfn f(b: u32) -> u32:\n    a = b + 1\n    return a": None,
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
    "fn f(n: *mut Node):\n    p = n.parent.get() else:\n        node(1)\n    p.number = 1": "2:5: this else goes on, and there is no p then: it returns, throws or breaks",
    "fn f() -> u32:\n    return fails(1)": "2:12: fails throws, and f does not say so: an else takes the error",
    "fn f():\n    throw 1": "2:5: f does not say it throws",
    "fn f(n: *Node):\n    m = n.find() else e:\n        return\n    node(m.number + u64(e))": "2:23: null says nothing of why it is",
    "fn f():\n    node(1) else:\n        return": "2:5: this neither throws nor may be none: there is no else",
    # Zeros are no *T.
    "fn f() -> u32:\n    p: *u32\n    return *p": "2:5: p is given no value: there is no *u32 of zeros, *u32 is one",
    "fn f() -> usize:\n    v: View\n    return v.name.count": "2:5: v is given no value: there is no View of zeros, View.of is *Node",
    "fn f() -> usize:\n    v = View:\n        name = \"a\".bytesOf()\n    return v.name.count": "2:9: of is not said: there is no *Node of zeros, *Node is one",
    "fn f(n: *Node) -> usize:\n    v = View:\n        of = n\n    return v.name.count": None,
    "fn f(n: *Node) -> u64:\n    all = [2]*Node:\n        [1] = n\n    return all[0].number": "2:11: [0] is not said: there is no *Node of zeros, *Node is one",
    "fn f():\n    call: fn()\n    call()": "2:5: call is given no value: there is no fn() of zeros, fn() is one",
    "struct Two:\n    a: *u32\n    b: *u32\n\nfn construct(t: *mut Two, x: *u32):\n    t.a = x\n    t.b = x\n\nfn f(x: *u32) -> u32:\n    return *Two(x).a": None,
    "struct Two:\n    a: *u32\n    b: *u32\n\nfn construct(t: *mut Two, x: *u32):\n    t.a = x\n\nfn f(x: *u32) -> u32:\n    return *Two(x).a": "5:4: this construct never says t.b, which there are no zeros of: Two.a is *u32",
    "struct Two:\n    a: *u32\n    b: *u32\n\nfn construct(t: *mut Two, x: *u32):\n    t.a = x\n    t.b = t.a\n\nfn f(x: *u32) -> u32:\n    return *Two(x).a": "7:5: t.b is said before this: it is of zeros, and Two.a is *u32 has none",
    "struct One:\n    a: *u32\n\nfn construct(o: *mut One, x: *u32):\n    if *x:\n        o.a = x\n    else:\n        return\n\nfn f(x: *u32) -> u32:\n    return *One(x).a": "5:5: o.a is said before this: it is of zeros, and One.a is *u32 has none",
    "struct One:\n    a: *u32\n\nfn construct(o: *mut One, x: *u32):\n    if *x:\n        return\n    o.a = x\n\nfn f(x: *u32) -> u32:\n    return *One(x).a": "5:5: o.a is said before this: it is of zeros, and One.a is *u32 has none",
    "struct One:\n    a: *u32\n\nfn destroy(o: *mut One):\n    node(u64(*o.a))\n\nfn construct(o: *mut One, x: *u32) throws:\n    o.a = x\n\nfn f(x: *u32) throws -> u32:\n    one = One(x)\n    return *one.a": "7:4: a construct of an One throws nothing: what is half made would end, and a is none yet",
    # Pointers are not kept.
    "struct Kept:\n    at: *Node\n\nvar kept: Kept": "4:5: a global keeps no pointer: Kept.at is *Node",
    "var kept: ?*Node": "1:5: a global keeps no pointer: *Node is one",
    "var names: [2]cstr": "1:5: a global keeps no pointer: cstr is one",
    "const names = [\"a\", \"b\"]\n\nfn f(i: u32) -> cstr:\n    return names[i]": None,
    "struct Many:\n    all: Vec<View>": "2:5: a Vec keeps no View: a pointer is a parameter's or a local's, and View.of is *Node",
    "fn f(v: *mut Vec<*Node>):\n    return": "1:6: a Vec keeps no *Node: a pointer is a parameter's or a local's, and *Node is one",
    "fn f(n: *Node):\n    v = new View:\n        of = n\n    v.of = n": "2:9: new makes no View, which would be kept: View.of is *Node",
    "fn f(v: *mut View, n: *Node):\n    v.of = n": "2:10: a pointer kept behind a pointer: it is one that n was given with, and is not kept past the call",
    "fn f() -> *u32:\n    x = u32(1)\n    return &x": "3:5: a pointer returned: it may be to x, which ends before that",
    "fn f() -> *u32:\n    x = u32(1)\n    p = &x\n    return p": "4:5: a pointer returned: it may be to x, which ends before that",
    "fn g(p: *u32) -> *u32:\n    return p\n\nfn f() -> *u32:\n    x = u32(1)\n    return g(&x)": "6:5: a pointer returned: it may be to x, which ends before that",
    "fn f() -> []u8:\n    b: Buffer\n    return b.all()": "3:5: a pointer returned: it may be to b, which ends before that",
    "fn f() -> View:\n    a: [4]u8\n    n = node(1)\n    return View:\n        of = n\n        name = a.part(0, 2)": "4:5: a pointer returned: it may be to a, which ends before that",
    "fn f(n: *Node) -> *Node:\n    p = n\n    loop:\n        x: Ref<Node>\n        if x.empty():\n            return p\n        q: [1]u32\n        r = &q\n        if (*r)[0]:\n            return p": None,
    "fn f(a: *u32) -> u32:\n    p = a\n    if a[0]:\n        return 1\n    return *p": "3:9: a *T is to one T: an index is of an array, a slice or what has an at()",
    "fn f(a: *u32) -> u32:\n    p = a\n    if *a:\n        x = u32(1)\n        p = &x\n    return *p": "5:11: a pointer in p: it may be to x, which ends before that",
    "fn f() -> u32:\n    x = u32(1)\n    tail g(&x)\n\nfn g(p: *u32) -> u32:\n    return *p": "3:5: a pointer given to a tail call: it may be to x, which ends before that",
    "fn f(a: *mut ?*u32, b: *mut ?*u32):\n    swap(a, b)": "2:5: swap would keep a ?*u32: a pointer is a parameter's or a local's, and *u32 is one",
    # What is not to be changed.
    "fn f(n: *Node):\n    n.number = 1": "2:7: what is behind a *T, with no mut, is not to be changed",
    "fn wipe(b: *mut Buffer) b.clear()\n\nfn f(n: *Node):\n    n.text.wipe()": "4:12: wipe changes what it is of, and this is not to be changed: wipe(b: *mut Vec<u8>)",
    "fn f(n: *Node):\n    n.text.clear()": "2:12: none of these takes (Vec<u8>)\n    clear(m: *mut HashMap<K, V>)\n    clear(m: *mut Map<K, V>)\n    clear(r: *mut Ring<T>)\n    clear(v: *mut Vec<T>)",
    "fn f():\n    for i in irange(3):\n        i = 2": "3:9: i is not to be changed",
    "const three = [3]u32:\n    [0] = 1\n\nfn f():\n    three[0] = 2": "5:10: three is not to be changed",
    "fn f():\n    find(node(1)) = null": "2:5: this is no place to put a value in",
    # Owners, and what new makes.
    "fn f(n: *mut Node):\n    b = n.text\n    b.clear()": "2:11: a Vec<u8> is not copied: say where it is, &x, or take it from there, take(&x)",
    "fn f(b: Buffer):\n    return": "1:6: a Vec<u8> is not copied: a parameter is a pointer to it",
    "struct Many:\n    all: Vec<Buffer>": "2:5: a Vec destroys none of what is in it: no Vec of Vec<u8>, which is an owner",
    "fn f():\n    n: Node\n    n.text.clear()": "2:5: a Node is made by new, and a ref may be of it: there is no value of it, only a *Node",
    "struct Other:\n    a: u32\n\nfn f(o: *mut Other) -> Ref<Other>:\n    return ref(o)": "5:12: a ref is of what new makes, and nothing makes an Other so",
    "fn f(a: *mut Vec<Ref<Node>>, n: *mut Node):\n    a.pushBack(n)": "2:16: this is a *mut Node, and a Ref<Node> is needed, by pushBack(v: *mut Vec<T>, item: T)",
    "struct List<T>:\n    items: Vec<Ref<T>>\n\nstruct End<T>:\n    of: T\n\nstruct Thing:\n    ends: List<End<Of>>\n\nstruct Of:\n    thing: Ref<Thing>\n\nvar list_: List<End<Of>>\n\nfn f() -> usize:\n    return list_.items.size()": None,
    "struct Tree:\n    left: Tree": "2:5: a Tree has a Tree in it, which has no end: a Ref is of another",
    "struct A:\n    b: B\n\nstruct B:\n    a: [2]A": "2:5: a B has a B in it, which has no end: a Ref is of another",
    "struct Other:\n    a: u32\n\nfn destroy(o: *mut Other) throws:\n    throw i32(o.a)": "4:4: destroy gives nothing and throws nothing: nobody is there to take it",
    "fn g() -> Buffer:\n    b: Buffer\n    return take(&b)\n\nfn f() -> usize:\n    return g().all().count": "6:16: none of these takes (Vec<u8>)\n    all(a: *Array<T>) -> []T\n    all(a: *mut Array<T>) -> []mut T\n    all(s: []T) -> []T\n    all(s: []mut T) -> []mut T\n    all(s: *Str) -> []u8\n    all(v: *Vec<T>) -> []T\n    all(v: *mut Vec<T>) -> []mut T",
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
    "struct Own:\n    n: u32\n    v: Buffer\n\nfn own(n: u32) -> *mut Own:\n    o: Own\n    o.n = n\n    yield &o\n\nfn f() -> usize:\n    v: Buffer\n    for o in own(1):\n        v = take(&o.v)\n    w = Vec(o.n for o in own(1))\n    return v.size() + w.size()": None,
    "struct Own:\n    n: u32\n    v: Buffer\n\nfn own(n: u32) -> *mut Own:\n    o: Own\n    o.n = n\n    yield &o\n\nfn f(q: *mut Own) -> *mut Own:\n    for o in own(1):\n        return o\n    return q": "12:9: a pointer returned: it may be to what own has for this turn of the for",
    "struct Own:\n    n: u32\n    v: Buffer\n\nfn own(n: u32) -> *mut Own:\n    o: Own\n    o.n = n\n    yield &o\n\nfn f(q: *u32) -> u32:\n    x = q\n    for o in own(1):\n        x = &o.n\n    return *x": "13:11: a pointer in x: it may be to what own has for this turn of the for",
    "struct Own:\n    n: u32\n    v: Buffer\n\nfn own(n: u32) -> *mut Own:\n    o: Own\n    o.n = n\n    yield &o\n\nfn on(n: u32) -> *mut Own:\n    for o in own(n):\n        yield o\n\nfn f(q: *mut Own) -> *mut Own:\n    for o in on(1):\n        return o\n    return q": "16:9: a pointer returned: it may be to what on has for this turn of the for",
    "struct Own:\n    n: u32\n    v: Buffer\n\nfn own(n: u32) -> *mut Own:\n    o: Own\n    o.n = n\n    yield &o\n\nfn f(q: *mut Own) -> *mut Own:\n    for o in (o for o in own(1)):\n        return o\n    return q": "11:17: a pointer given by a for: it may be to what own has for this turn of the for",
    "struct Own:\n    n: u32\n    v: Buffer\n\nfn own(n: u32) -> *mut Own:\n    o: Own\n    o.n = n\n    yield &o\n\nfn first(i: Iter<*mut Own>, q: *mut Own) -> *mut Own:\n    for o in i:\n        return o\n    return q\n\nfn f(q: *mut Own) -> *mut Own:\n    return first(own(1), q)": "16:18: a pointer in an Iter<*mut Own>: it may be to what own has for this turn of the for",

    # What new makes is no local, and a pointer to it is to none.
    "struct Made:\n    n: u32\n\nfn made(p: *u32) -> *mut Made:\n    m = new Made:\n        n = *p\n    return m\n\nfn f() -> *mut Made:\n    n = u32(1)\n    return made(&n)": None,
    "struct Made:\n    n: u32\n\nfn made(p: *u32) -> (*mut Made, u32):\n    m = new Made:\n        n = *p\n    return (m, u32(1))\n\nfn f() -> (*mut Made, u32):\n    n = u32(1)\n    return made(&n)": None,
    "struct Made:\n    n: u32\n\nfn made(p: *u32) -> (*mut Made, *u32):\n    m = new Made:\n        n = *p\n    return (m, p)\n\nfn f() -> (*mut Made, *u32):\n    n = u32(1)\n    return made(&n)": "11:5: a pointer returned: it may be to n, which ends before that",
    "struct Made:\n    n: u32\n\nfn made(p: *mut Made) -> *mut Made:\n    return p\n\nfn f() -> *mut Made:\n    m: Made\n    return made(&m)": "9:5: a pointer returned: it may be to m, which ends before that",
    "fn g(n: *Node) -> *Node:\n    yield n\n\nfn f(n: *Node) -> *Node:\n    for x in g(n):\n        return x\n    return n": None,
    "fn g(p: *u32) -> *u32:\n    yield p\n\nfn f(n: *u32) -> *u32:\n    y = u32(1)\n    for x in g(&y):\n        return x\n    return n": "7:9: a pointer returned: it may be to y, which ends before that",
    "fn g(n: u32) -> u32:\n    yield n\n    tail fails(n)": "3:5: g yields: no call is the last",
    "fn g(n: u32) -> u32:\n    yield n\n\nfn f(n: u32) -> u32:\n    for x in g(n):\n        tail f(x)\n    return n": None,
    "fn g(n: u32) throws -> u32:\n    yield fails(n)\n\nfn f():\n    for x in g(1):\n        node(x + 1)": "5:14: g throws, and f does not say so: an else takes the error",
    "fn g(n: u32) -> u32:\n    yield n\n\nfn f():\n    for a, b in g(1):\n        node(a + b)": "5:9: a for is given a u32 here, not 2 values",
    "fn f():\n    for a, b in irange(3):\n        node(1)": "2:9: a for is given a u32 here, not 2 values",
    "fn f():\n    for a in 7:\n        node(1)": "2:14: a for goes through what a function yields, or what has an each(): not a number",
    "fn f(n: *Node):\n    for a in n:\n        node(1)": "2:14: none of these takes (*Node)\n    each(m: *Map<K, V>) -> (K, V)\n    each(l: *Refs<T>) -> *mut T\n    each(r: *Ring<T>) -> T\n    each(s: []T) -> T\n    each(v: *Vec<T>) -> T",
    "fn f(v: *Vec<u32>):\n    for x in v:\n        x += 1": "3:9: x is not to be changed",
    "fn f(v: *Vec<u32>):\n    for x in v:\n        node(1)": "2:9: x is never read",
    "fn f(n: *Node):\n    for b in [n.text]:\n        node(b.size())": "2:17: a Vec<u8> is not copied: say where it is, &x, or take it from there, take(&x)",
    # A list of them.
    "fn f(v: *Vec<u32>) -> Vec<u32>:\n    return Vec(x * 2 for x in v if x > 1)": None,
    "fn f(v: *Vec<u32>) -> Vec<u8>:\n    return Vec(x for x in v)": "2:12: this is a Vec<u32>, and a Vec<u8> is needed",
    "fn f(n: *Node):\n    v = Vec(n for i in irange(3) if i)\n    node(v.size())": "2:9: a Vec keeps no *Node: a pointer is a parameter's or a local's, and *Node is one",
    "fn f(n: *Node):\n    v = Vec(n.text for i in irange(3) if i)\n    node(v.size())": "2:15: a Vec<u8> is not copied: say where it is, &x, or take it from there, take(&x)",
    "fn f() -> Vec<u32>:\n    return Vec(fails(i) for i in irange(3))": "2:12: Vec throws, and f does not say so: an else takes the error",
    "fn f() -> Vec<u32>:\n    return Vec(i for i in irange(3), 4)": "2:36: what a for gives goes on with a for or an if, or ends: ')' is needed here, not ','",
    "fn f() -> Vec<u32>:\n    return [i for i in irange(3)]": "2:15: [a, b] is an array of so many: what comes of a for is made a list of by its type, Vec(x for x in y)",
    "fn total(items: Iter<u32>) -> u32:\n    n = u32(0)\n    for x in items:\n        n += x\n    return n\n\nfn f() -> u32:\n    return total(4, i for i in irange(3))": "8:23: what a for gives is in brackets of its own when it is not all that is given: f(a, (x for x in y))",
    "fn total(items: Iter<u32>) -> u32:\n    n = u32(0)\n    for x in items:\n        n += x\n    return n\n\nfn f(v: *Vec<u32>) -> u32:\n    return total(x + 1 for x in v)": None,
    "fn total(items: Iter<u32>) -> u32:\n    n = u32(0)\n    for x in items:\n        n += x\n    return n\n\nfn f(v: *Vec<u32>) -> u32:\n    it = (x + 1 for x in v)\n    return total(it) + total(it)": None,
    "fn total(items: Iter<u32>) -> u32:\n    n = u32(0)\n    for x in items:\n        n += x\n    return n\n\nfn f() -> u32:\n    return total(i for i in irange(3))": None,
    "fn total(items: Iter<u32>) -> u32:\n    n = u32(0)\n    for x in items:\n        n += x\n    return n\n\nfn f() -> u32:\n    return total(1 for i in irange(3) if i)": None,
    "fn total(items: Iter<u32>) -> u32:\n    n = u32(0)\n    for x in items:\n        n += x\n    return n\n\nfn g(n: u32) -> u32:\n    yield n\n\nfn f() -> u32:\n    return total(g(1))": None,
    "fn f() -> Iter<u32>:\n    return (i for i in irange(3))": "2:5: a function returned: it goes through what is of this block, which ends before that",
    "fn g(n: u32) -> u32:\n    yield n\n\nfn f() -> Iter<u32>:\n    return g(1)": "5:5: a function returned: it goes through what is of this block, which ends before that",
    "fn f(n: u32) -> u32:\n    it: ?Iter<u32>\n    if n:\n        it = (i for i in range(n))\n    if of = it:\n        for x in of:\n            return x\n    return 0": "4:12: a function in it: it goes through what is of this block, which ends before that",
    "struct Kept:\n    it: Iter<u32>\n\nfn f(k: *mut Kept):\n    k.it = (i for i in irange(3))": "5:10: a function kept behind a pointer: it goes through what is of this block, which ends before that",
    "struct Kept:\n    it: Iter<u32>\n\nfn f() -> *mut Kept:\n    return new Kept(i for i in irange(3))": "5:23: a function kept in what new makes: it goes through what is of this block, which ends before that",
    "fn f(it: Iter<u32>) -> Iter<u32>:\n    return it": None,
    "fn f(p: *u32) -> *u32:\n    y = u32(1)\n    for x in (q for i in irange(3) if i if q = find2(&y)):\n        return x\n    return p\n\nfn find2(p: *u32) -> ?*u32:\n    return p": "4:9: a pointer returned: it may be to y, which ends before that",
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
    "fn f() -> u32:\n    v = Vec(u32(1), u32(2))\n    return v[0]": "2:9: none of these takes (u32, u32)\n    construct(v: *mut Vec<T>, items: []T)\n    construct(v: *mut Vec<T>, items: Iter<T>)\n    construct(v: *mut Vec<T>, items: TryIter<T>) throws",
    "fn f() -> u32:\n    v = Vec([1, 2, u32(3)])\n    return v[0]": None,
    "fn f() -> usize:\n    v = Vec([1, 2, 3])\n    return v.size()": None,
    "struct Seen:\n    of: *u32\n\nfn construct(s: *mut Seen, p: *u32):\n    s.of = p\n\nfn f(p: *u32) -> Seen:\n    return Seen(p)": None,
    "struct Seen:\n    of: *u32\n\nfn construct(s: *mut Seen, p: *u32):\n    s.of = p\n\nfn f() -> Seen:\n    y = u32(1)\n    return Seen(&y)": "9:5: a pointer returned: it may be to y, which ends before that",
    "struct Seen:\n    of: *u32\n\nfn construct(s: *mut Seen, p: *u32):\n    y = *p\n    s.of = &y": "6:10: a pointer in what construct makes: it may be to y, which ends before that",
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
    "fn id(it: Iter<T>) -> Iter<T>:\n    return it\n\nfn f() -> Iter<u32>:\n    return id(i for i in irange(3))": "5:5: a function returned: it goes through what is of this block, which ends before that",
    "fn f(v: *mut Vec<Iter<u32>>):\n    v.pushBack((i for i in irange(3)))": "2:7: a function kept by pushBack: it goes through what is of this block, which ends before that",
    "fn f(v: *mut Vec<Iter<u32>>, it: Iter<u32>):\n    v.pushBack(it)": "2:7: a function kept by pushBack: it is one that it was given with, and is not kept past the call",
    "fn f(a: *mut Iter<u32>):\n    b = (i for i in irange(3))\n    swap(a, &b)": "3:5: a function kept by swap: it is one that a was given with, and is not kept past the call",
    "var g: ?Iter<u32>\n\nfn f(it: Iter<u32>):\n    g = it": "4:7: a function kept behind a pointer: it is one that it was given with, and is not kept past the call",
    "fn f(n: u32) -> Iter<u32>:\n    yield (i for i in range(n))": "2:5: a function yielded: it goes through what is of this block, which ends before that",
    "fn total(items: Iter<u32>) -> u32:\n    n = u32(0)\n    for x in items:\n        n += x\n    return n\n\nfn f(n: u32) -> u32:\n    if n == 0:\n        return 0\n    tail total(i for i in range(n))": "10:5: a function given to a tail call: it goes through what is of this block, which ends before that",
    "struct Late:\n    it: Iter<u32>\n    n: u32\n\nfn destroy(d: *mut Late):\n    for x in d.it:\n        d.n += x\n\nfn f() -> u32:\n    d = Late((i for i in irange(9)), 1)\n    return d.n": None,
    "struct Late:\n    it: Iter<u32>\n    n: u32\n\nfn destroy(d: *mut Late):\n    for x in d.it:\n        d.n += x\n\nfn f() throws -> u32:\n    d = Late((fails(i) for i in irange(9)), 1)\n    return d.n": "10:24: this is a TryIter<u32>, and an Iter<u32> is needed",
    "struct Late:\n    it: Iter<u32>\n    n: u32\n\nfn destroy(d: *mut Late):\n    for x in d.it:\n        d.n += x\n\nfn f() throws -> u32:\n    d = Late((i for i in irange(9)), 1)\n    d.it = (fails(i) for i in irange(9))\n    return d.n": "11:22: this is a TryIter<u32>, and an Iter<u32> is needed",
    "struct Late:\n    it: Iter<u32>\n    n: u32\n\nfn destroy(d: *mut Late):\n    for x in d.it:\n        d.n += x\n\nfn f(it: Iter<u32>) -> u32:\n    d = Late(it, 1)\n    return d.n": None,
    "fn f(it: TryIter<u32>) -> u32:\n    n = u32(0)\n    for x in it:\n        n += x\n    return n": "3:14: it throws, and f does not say so: an else takes the error",
    "fn f(it: TryIter<u32>) throws -> u32:\n    n = u32(0)\n    for x in it:\n        n += x\n    return n": None,
    "fn gen(n: u32) throws -> u32:\n    if n == 0:\n        throw 1\n    yield n\n\nfn f(n: u32) -> u32:\n    for x in gen(n):\n        return x\n    return 0": "7:14: gen throws, and f does not say so: an else takes the error",
    "fn gen(n: u32) throws -> u32:\n    if n == 0:\n        throw 1\n    yield n\n\nfn f(n: u32) throws -> u32:\n    for x in gen(n):\n        return x\n    return 0": None,
    "fn one() -> ?u32:\n    return null\n\nfn f() -> usize:\n    v = Vec(iter(one))\n    return v.size()": None,
    "fn one(n: u32) -> ?u32:\n    return n\n\nfn f() -> usize:\n    v = Vec(iter(one))\n    return v.size()": "5:18: this is one, and a fn() -> ?T is needed, by iter(next: fn() -> ?T) -> T",
    "type Aa<T> = (T, Aa<T>)": "1:18: Aa is of itself",
    "type Aa<T> = (T, U)": "1:18: no type is named U",
    "fn f(x: *?Buffer) -> ?Buffer:\n    return *x": "2:12: a ?Vec<u8> is not copied: say where it is, &x, or take it from there, take(&x)",
    "fn f(b: *mut Node) -> *mut Node:\n    return new Node(1)": "2:12: Node has 3 fields, not 1",
    "struct Held:\n    by: u32\n\nfn destroy(h: *mut Held):\n    h.by = 0\n\nfn f():\n    h = Held(1)": "8:5: h is never read",
    "struct Held:\n    by: u32\n\nfn destroy(h: *mut Held):\n    h.by = 0\n\nfn f():\n    _ = Held(1)\n    _ = Held(2)": None,
    "struct Held:\n    by: u32\n\nfn destroy(h: *mut Held):\n    h.by = 0\n\nfn f() -> u32:\n    _ = Held(1)\n    return _.by": "9:12: nothing is named _",
    "struct Held:\n    by: u32\n\nfn destroy(h: *mut Held):\n    h.by = 0\n\nfn f():\n    Held(1)": "8:5: this says nothing by itself",
    "fn f(b: *mut Node):\n    _ = b.text": "2:11: a Vec<u8> is not copied: say where it is, &x, or take it from there, take(&x)",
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
    "fn call(f: fn(x: *u32) -> u32) -> u32:\n    y = u32(1)\n    return f(&y)\n\nfn f(p: *u32) -> *u32:\n    q = p\n    n = call fn(x):\n        z = x\n        q = z\n        return 1\n\n    node(u64(n))\n    return q": "9:11: a pointer in q: it is one that x was given with, and is not kept past the call",
    "fn get(f: fn() -> *u32) -> *u32 return f()\n\nfn f() -> *u32:\n    y = u32(1)\n    return get(fn() return &y)": "5:5: a pointer returned: it may be to y, which ends before that",
    "fn get(f: fn() -> *u32) -> *u32 return f()\n\nfn f() -> u32:\n    p = get fn():\n        y = u32(1)\n        return &y\n\n    return *p": "6:9: a pointer returned: it may be to y, which ends before that",
    "fn get(f: fn() -> *u32) -> *u32 return f()\n\nfn f(q: *u32) -> *u32 return get(fn() return q)": None,
    "fn f(n: u32) -> fn() -> u32 return fn() return n": "1:29: a function returned: it goes through what is of this block, which ends before that",
    "fn f() -> fn(a: u32) -> u32 return fn(a) return a + 1": None,
    "var kept: ?fn() -> u32\n\nfn f(n: u32):\n    kept = fn() return n": "4:10: a function kept behind a pointer: it goes through what is of this block, which ends before that",
    "var kept: ?fn() -> u32\n\nfn f():\n    kept = fn() return 1": None,
    "fn f(n: u32):\n    v: Vec<fn() -> u32>\n    v.pushBack(fn() return n)": "3:7: a function kept by pushBack: it goes through what is of this block, which ends before that",
    "fn f():\n    v: Vec<fn() -> u32>\n    v.pushBack(fn() return 1)": None,
    "fn f(q: *u32) -> *u32:\n    it = Iter<*u32> fn(put):\n        y = u32(1)\n        put(&y)\n\n    for x in it return x\n    return q": "2:21: a for keeps no *u32 of this: only what yields, or x for x in y, gives what is there after it",
    "fn g(put: fn(x: *u32) -> bool):\n    y = u32(1)\n    put(&y)\n\nfn f(q: *u32) -> *u32:\n    it = Iter<*u32>(g)\n    for x in it return x\n    return q": "6:21: a for keeps no *u32 of this: only what yields, or x for x in y, gives what is there after it",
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
    "fn f() throws:\n    _ = Defer fn():\n        if fails(1):\n            node(1)": "3:12: fails throws, and this function does not say so: an else takes the error",
    # A value and its parts.
    "const a = [2]u32:\n    [2] = 1": "2:5: which of the 2 is this? A number the compiler knows says",
    "const a = [2]u32:\n    [1] = 1\n    [1] = 2": "3:5: [1] is said twice",
    "fn f(a: u32) -> [2]u32:\n    return {1, 2}": "2:12: a value has no braces: T(a, b), or T: and its fields under it",
    "fn f(a: [2]u32) -> u32:\n    return a[2]": "2:14: 2 of 2",
    "const a = b\n\nconst b = a": "1:7: a is given a value that is of itself",
    # A line.
    "# old": "1:1: a comment begins with //",
    "fn f():\n\treturn": "2:1: a tab: a line is indented by spaces",
    "fn f(\n    a: u32, // one\n    b: u32\n):\n    return": "2:13: a comment within brackets: it goes above the line, or after its end",

    # What a block gives, and a do.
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
    "fn f(a: u32) -> u32:\n    i = u32(0)\n    do:\n        i += 1\n    while i < a\n    return i": None,
    "fn f(a: u32) -> u32:\n    i = u32(0)\n    n = u32(0)\n    do step i += 1:\n        n += i\n    while i < a\n    return n": None,
    "fn f(a: u32):\n    i = u32(0)\n    block done do block next:\n        i += 1\n        if i == 3:\n            break next\n        if i == 7:\n            break done\n    while i < a": None,
    "fn f(a: u32) -> u32:\n    n = u32(0)\n    for i in range(a) step n += i block next:\n        if i == 2:\n            break next\n        node(1)\n    return n": None,
    "fn f(v: *Vec<u32>) -> u32:\n    n = u32(0)\n    for x in v step n += x if x == 3:\n        return n\n    return n": None,
    "fn f(a: u32) -> u32:\n    i = u32(0)\n    while i < a step i += 1:\n        i += 7\n    return i": "4:11: i is changed by step: not inside its block",
    "fn f(n: *mut Node, k: u32):\n    while n.number < k step n.number *= 2, node(n.number):\n        node(1)": None,
    "fn f(n: *Node) -> u64:\n    at = n\n    while at.number != 0 step at = at.parent.must() block next:\n        if at.number == 7:\n            break next\n        node(1)\n    return at.number": None,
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
    "fn f(a: u32) -> u32:\n    do:\n        node(1)\n    return a": "4:5: 'while' is needed here, not 'return'",
    "fn f(a: u32) -> u32:\n    do:\n        x = a\n        node(u64(x))\n    while x\n    return a": "5:11: nothing is named x",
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
    "fn f(a: u32) -> u32:\n    x = block:\n        y = a\n        break &y\n    return *x": "4:9: a pointer given by this block: it may be to y, which ends before that",
    "fn f(a: u32) -> *u32:\n    y = a\n    x = block:\n        break &y\n    return x": "5:5: a pointer returned: it may be to y, which ends before that",
    "fn f(a: u32) -> u32:\n    x = block:\n        break fn() return a\n    return x()": "3:9: a function given by this block: it goes through what is of this block, which ends before that",
    "fn f(n: *mut Node) -> u32:\n    x = block:\n        break n.text\n    return x.size()": "3:17: a Vec<u8> is not copied: say where it is, &x, or take it from there, take(&x)",
    "fn f(n: *mut Node) -> u32:\n    x = block:\n        break take(&n.text)\n    return x.size()": None,
    "fn f(a: u32) -> u32:\n    x = block:\n        break a\n        node(1)\n    return x": "4:9: nothing comes here",
    "fn f(a: u32) -> u32:\n    x = block a:\n        break a 1\n    return u32(x)": "2:9: a is there already: a block's name is of nothing else",
    "fn f(a: u32) -> u32:\n    block b:\n        b = a\n        if b:\n            break b\n    return a": "3:9: b is the name of a block around this",
    "fn f(a: u32) -> u32:\n    x = block b:\n        y = block b:\n            break b a\n        break b y\n    return x": "3:13: a block b is around this one",
    "fn run(f: fn()) f()\n\nfn f(a: u32) -> u32:\n    x = block:\n        run(fn() break a)\n        break a\n    return x": "5:18: no block a is around this",
    "const a = block:\n    break 1": "1:11: a global's value is one the compiler knows",
    "fn f(a: u32) -> u32:\n    x = block:\n        yield a\n        break a\n    yield x": None,

    # What is C's.
    "fn f():\n    c = 1": "2:5: c is what all of C's is said by, c.open: another name is needed here",
    "struct Sum:\n    c: u32": "2:5: c is what all of C's is said by, c.open: another name is needed here",
    "fn f() -> i32:\n    return c.nowhere": "2:12: C has no c.nowhere",
    "fn f(x: *c.nowhere):\n    return": "1:10: C has no c.nowhere",
    "fn f(m: u32) -> bool:\n    return c.S_ISDIR(m)": "2:12: c.S_ISDIR is a macro of arguments",
    "fn f() -> i32:\n    return c.vfork()": "2:12: c.vfork comes back twice: no function here does",
    "fn f() -> u16:\n    return c.htons(1)": "2:12: c.htons is in a header of C's, and in no library",
    "fn f():\n    c.close()": "2:5: c.close takes 1, not 0",
    "fn f():\n    c.open(\"x\")": "2:5: c.open takes at least 2, not 1",
    "fn f(fd: u32):\n    c.close(fd)": "2:13: this is a u32, and an i32 is needed: say i32(...)",
    "fn f(fd: u16) -> i32:\n    return c.close(fd)": None,
    "fn f() -> u8:\n    return c.O_TRUNC": "2:12: 512 is no u8",
    "fn f() throws:\n    if c.errno:\n        throw c.ENOENT\n    c.errno = 0": None,
    "fn f():\n    x = c.M_PI": "2:9: c.M_PI is a f64, and there are none in the language",
    "fn f() -> *mut u8:\n    return c.malloc(4)": "2:12: this is a ?*mut u8, which may be none, and a *mut u8 is needed: if x = ..., or an else",
    "fn f(s: *u8) -> usize:\n    return c.strlen(s)": "2:21: this is a *u8, and a ?cstr is needed",
    "fn f(s: cstr) -> usize:\n    return c.strlen(s)": None,
    "fn f(b: *mut Buffer):\n    c.memset(b, 0, 4)": "2:14: this is a *mut Vec<u8>, and a ?*mut u8 is needed",
    "fn f(v: *mut View):\n    c.memset(v, 0, 4)": "2:14: this is a *mut View, and a ?*mut u8 is needed",
    "fn f(n: *mut Node):\n    c.memset(cast<*mut u8>(n), 0, 4)": None,
    "fn f(n: *Node):\n    c.memset(n, 0, 4)": "2:14: this is a *Node, and a ?*mut u8 is needed",
    "fn f():\n    c.printf(\"%d\", [1, 2])": "2:20: c.printf is given numbers and pointers, not a list",
    "fn f(v: View):\n    c.printf(\"%d\", v)": "2:20: c.printf is given numbers and pointers, not a View",
    "fn f():\n    c.qsort(null, 0, 4, fn(a, b) return 0)": "2:25: C is given a function of a name",
    "fn by(a: u32, b: u32) -> i32:\n    return 0\n\nfn f():\n    c.qsort(null, 0, 4, by)": "5:25: this is by, and a ?c.fn(?*u8, ?*u8) -> i32 is needed",
    "fn by(a: ?*u8, b: ?*u8) -> i32:\n    return 0\n\nfn f():\n    c.qsort(null, 0, 4, by)": None,
    "fn f(x: c.FILE):\n    return": "1:6: C does not say what is in a c.__sFILE: it is only behind a pointer",
    "fn f() -> usize:\n    return sizeof(c.FILE)": "2:12: nobody says how large a c.__sFILE is",
    "fn f(h: *mut c.HEADER) -> *u32:\n    return &h.qr": "2:12: qr is some bits: no pointer is to them",
    "fn f(h: *mut c.HEADER):\n    h.qr += 1": "2:10: qr is some bits: it is given what it is by =",
    "fn f(h: *c.HEADER):\n    h.qr = 1": "2:7: what is behind a *T, with no mut, is not to be changed",
    "fn f():\n    x = c.epoll_data(1, 2)": "2:9: c.epoll_data(...) is of a construct(x: *mut c.epoll_data, ...), and there is none",
    "fn f() -> c.timespec:\n    return c.timespec(1, 2)": None,
    "fn construct(x: *mut c.timespec, ms: u32):\n    x.tv_sec = ms / 1000\n    x.tv_nsec = i32(ms % 1000) * 1000000\n\nfn f() -> c.timespec:\n    return c.timespec(u32(1500))": None,
    "var a: c.iovec": "1:5: a global keeps no pointer: c.iovec.iov_base is ?*mut u8",
    "fn f(e: *mut c.inotify_event) -> *mut u8:\n    return e.name": None,
    "fn f() -> ?*mut u8:\n    a: [4]u8\n    return c.memchr(a.items, 0, 4)": "3:5: a pointer returned: it may be to a, which ends before that",

    # Where the safety of memory ends.
    "fn f(p: ?*u8) -> *u8:\n    return cast<*u8>(p)": "2:22: this is a ?*u8, which may be none: if x = ..., or an else",
    "fn f(p: ?*u8) -> ?*u32:\n    return cast<?*u32>(p)": None,
    "fn f(n: u64) -> *u8:\n    return cast<*u8>(n)": "2:22: no *u8 is made of a u64 so",
    "fn f(p: *u8) -> i32:\n    return cast<i32>(p)": "2:12: cast<*T>(p) is of a pointer, and cast<usize>(p) is where it is to",
    "fn f(p: *u8) -> *u32:\n    return cast<*u32>(cast<usize>(p) + 4)": None,
    "fn f() -> *u8:\n    a = u32(0)\n    return cast<*u8>(&a)": "3:5: a pointer returned: it may be to a, which ends before that",
    "fn f(p: *u8) -> []mut u8:\n    return Span(p, 4)": "2:12: this is a []u8, and a []mut u8 is needed",
    "fn f() -> []u32:\n    a = u32(0)\n    return Span(&a, 1)": "3:5: a pointer returned: it may be to a, which ends before that",
    "fn f() -> *u8:\n    a: [4]u8\n    return a.items": "3:5: a pointer returned: it may be to a, which ends before that",
    "fn f(s: []u8) -> *u8:\n    return s.items": "2:14: this is a ?*u8, which may be none, and a *u8 is needed: if x = ..., or an else",

    # What a struct has by where it is.
    "fn f(a: []mut *Node, b: []*Node):\n    a.copy(b)": "2:7: copy would keep a *Node: a pointer is a parameter's or a local's, and *Node is one",
    "fn f(a: []mut Buffer, b: []Buffer):\n    a.copy(b)": "2:7: a Vec<u8> is not copied: say where it is, &x, or take it from there, take(&x)",
    "@holds\nstruct Box<T>:\n    at: usize\n\nfn f(b: *mut Box<*Node>):\n    return": "5:6: a Box keeps no *Node: a pointer is a parameter's or a local's, and *Node is one",
    "@holds\nstruct Box<T>:\n    at: usize\n\nfn f(b: *mut Box<Buffer>):\n    return": "5:6: a Box destroys none of what is in it: no Box of Vec<u8>, which is an owner",
    "struct Tag<T>:\n    id: u32\n\nfn f(a: *Tag<*Node>, b: *Tag<Buffer>) -> u32:\n    return a.id + b.id": None,
    "@ref\nstruct Handle<T>:\n    at: usize\n\nfn f(a: *Handle<Buffer>, b: *Handle<c.FILE>) -> usize:\n    return a.at + b.at": None,
    "@ref\nstruct Handle<T>:\n    at: usize\n\nfn f(a: *Handle<*Node>):\n    return": "5:6: a Handle keeps no *Node: a pointer is a parameter's or a local's, and *Node is one",
    "@own\nstruct Token:\n    id: u32\n\nfn f(a: *Token):\n    b = *a\n    _ = b.id": "6:9: a Token is not copied: say where it is, &x, or take it from there, take(&x)",
    "@opaque\nfn f():\n    return": "2:1: @opaque is of a struct",
    "@own\nconst X = 1": "2:1: @own is of a struct",
    "@opaque\n@opaque\nstruct A:\n    n: u32": "2:2: @opaque is said twice",
    "struct Box<T>:\n    at: usize\n\nfn put(b: *mut Box<T>, x: T):\n    *cast<*mut T>(b.at) = x\n\nfn f(b: *mut Box<fn() -> u32>, n: u32):\n    b.put(fn() return n)": "8:7: a function kept by put: it goes through what is of this block, which ends before that",
    "struct Box<T>:\n    at: usize\n\nfn put(b: *mut Box<T>, x: T):\n    *cast<*mut T>(b.at) = x\n\nfn f(b: *mut Box<fn() -> u32>):\n    b.put(fn() return 1)": None,
    "struct On:\n    f: fn()\n\nfn keep(v: *mut Vec<T>, x: T, o: *mut On, g: fn()):\n    v.pushBack(x)\n    o.f = g\n\nfn f(v: *mut Vec<u32>, o: *mut On):\n    v.keep(u32(1), o, fn() return)": "6:9: a function kept behind a pointer: it is one that g was given with, and is not kept past the call\n    in keep of T = u32, text:9:7",
    "fn f(v: *Buffer) -> usize:\n    return v.count": None,
    "fn f(v: *mut Buffer):\n    v.count = 3": "2:7: count is what a Vec<u8> knows of its memory: only its file changes it",
    "fn f(v: *mut Buffer) -> *mut usize:\n    return &v.count": "2:12: this is a *u32, and a *mut u32 is needed",
    "fn f(n: *mut Node):\n    n.text = Buffer(0, 0, 0)": "2:14: none of these takes (a number, a number, a number)\n    construct(v: *mut Vec<T>, items: []T)\n    construct(v: *mut Vec<T>, items: Iter<T>)\n    construct(v: *mut Vec<T>, items: TryIter<T>) throws",
    "fn f() -> Buffer:\n    v = Buffer:\n        count = 3\n    return v": "2:9: a Vec<u8> is what its file makes: nobody else knows of its memory",

    # What is said above a function.
    "@cold\nfn f(a: u32) -> u32:\n    return a": None,
    "@cold\nstruct A:\n    n: u32": "2:1: @cold is of a function",
    "@inline\nfn f(a: u32) -> u32:\n    return a": None,
    "@inline\n@cold\nfn f(a: u32) -> u32:\n    return a": "3:1: @cold keeps a function out of who calls it, and @inline puts it there",
    # A function of C's is one of its types.
    "const ways = [1]fn(n: i32) -> i32:\n    [0] = c.abs\n\nfn f(n: i32) -> i32:\n    way = ways[0]\n    return way(n)": None,
    "const ways = [1]fn(n: i32) -> i32:\n    [0] = c.exit": "2:11: this is a c.fn(i32), and a fn(i32) -> i32 is needed",
    "type Way = fn(text: cstr) -> i32\n\nconst way = Way(c.printf)": "3:17: this is a c.fn(?cstr, ...) -> i32, and a fn(cstr) -> i32 is needed",
    # What the compiler makes itself is what it says it does.
    "extern fn f(a: u32)": "1:11: the compiler makes no f, which is what extern says: what C has is said by c.",
    "extern fn drain(a: u32)": "1:11: drain is fn(), as the compiler makes it, not fn(u32)",
    "extern fn take(from: *X) -> X": "1:11: take is fn(*mut T) -> T or fn(?*mut T) -> ?T, as the compiler makes it, not fn(*T) -> T",
    "extern struct Pool<T>": "1:15: the compiler makes no Pool: an extern struct is Ref<T>",
    "extern const Big = 1": "1:1: extern is a function or a struct",
    "@inline\nextern fn f(a: u32)": "2:1: @inline is of a function that is written here",
    "inline f(a: u32) -> u32:\n    return a": "1:1: a file is of functions, structs, unions, enums, types, consts and vars, not 'inline'",
    "fn f(inline: u32) -> u32:\n    return inline": None,
    "@cold\nextern fn f(a: u32)": "2:1: @cold is of a function that is written here",
    "@cold\n@cold\nfn f():\n    return": "2:2: @cold is said twice",
    "@warm\nfn f():\n    return": "1:2: no attribute warm",

    # What C made, and its owner.
    "fn free(f: *mut c.FILE):\n    c.fclose(f)\n\nfn f() -> CPtr<c.FILE>:\n    return CPtr(c.fopen(\"x\", \"r\"))": None,
    "fn free(f: *mut c.FILE):\n    c.fclose(f)\n\nvar log: CPtr<c.FILE>\n\nstruct Log:\n    file: CPtr<c.FILE>\n\nfn f():\n    l = new Log:\n        file = take(&log)\n    delete(l)": None,
    "fn f():\n    x = CPtr(c.fopen(\"x\", \"r\"))\n    x.get()": "2:9: this is a *mut c.__sFILE, and a *mut c.__dirstream is needed, by free(dir: *mut c.__dirstream)\n    in destroy of T = c.__sFILE, cptr.sk:17:14",
    "struct Log:\n    file: CPtr<c.FILE>\n\nfn f(l: *Log):\n    l.file.get()": "2:5: this is a *mut c.__sFILE, and a *mut c.__dirstream is needed, by free(dir: *mut c.__dirstream)\n    in destroy of T = c.__sFILE, cptr.sk:17:14",
    "fn free(f: *mut c.FILE) throws:\n    throw 1\n\nfn f():\n    x = CPtr(c.fopen(\"x\", \"r\"))\n    x.get()": "5:9: free throws, and destroy does not say so: an else takes the error\n    in destroy of T = c.__sFILE, cptr.sk:17:9",
    "fn free(f: *mut c.FILE):\n    c.fclose(f)\n\nfn f(a: *CPtr<c.FILE>):\n    b = *a\n    b.get()": "5:9: a CPtr<c.__sFILE> is not copied: say where it is, &x, or take it from there, take(&x)",
    "fn free(f: *mut c.FILE):\n    c.fclose(f)\n\nfn f(a: *mut CPtr<c.FILE>):\n    a.at = 3": "5:7: at is what a CPtr<c.__sFILE> knows of its memory: only its file changes it",
    "fn free(f: *mut c.FILE):\n    c.fclose(f)\n\nfn f() -> ?*mut c.FILE:\n    x = CPtr(c.fopen(\"x\", \"r\"))\n    return x.get()": "6:5: a pointer returned: it may be to x, which ends before that",
    "fn free(f: *mut c.FILE):\n    c.fclose(f)\n\nfn f(a: *CPtr<c.FILE>):\n    c.fflush(a.get())": "5:16: this is a ?*c.__sFILE, and a ?*mut c.__sFILE is needed",
    "fn f(a: *CPtr<View>):\n    a.get()": "1:6: a CPtr keeps no View: a pointer is a parameter's or a local's, and View.of is *Node",
    "fn f(a: *CPtr<Buffer>):\n    a.get()": "1:6: a CPtr destroys none of what is in it: no CPtr of Vec<u8>, which is an owner",
    "fn f(a: *Vec<c.iovec>):\n    a.size()": "1:6: a Vec keeps no c.iovec: a pointer is a parameter's or a local's, and c.iovec.iov_base is ?*mut u8",
    # What the texts above do not come to.
    "enum:\n    A = sizeof(Node)": "2:9: a member of an enum is a number the compiler knows",
    "enum:\n    A = sizeof(u32)\n\nvar n: u32\n\nenum:\n    B = n": "7:9: a member of an enum is a number the compiler knows",
    "fn all(n: u32) -> u32:\n    yield n\n\nfn f(n: u32) -> u32:\n    all(n)\n    return n": "5:5: this says nothing by itself",
    "var most: u32\n\nfn f() -> u32:\n    a: [most]u32\n    return a[0]": "4:8: an array is of a number the compiler knows",
    "struct Twice:\n    a: u32\n    a: u32\n\nfn f(t: *Twice) -> u32:\n    return t.a": "3:5: Twice has a a already",
    "const none": "1:7: a const is given its value",
    "const none = 1\n\nfn f() -> u8:\n    return none": None,
    "const none = null": "1:7: which type is none of? Say it, none = T(...)",
    "const none = u32(1 / 0)": "1:20: a division by 0",
    "fn f() -> u32:\n    return 1 % 0": "2:14: a division by 0",
    "fn f(n: u32) -> u32:\n    return n / 0": "2:14: a division by 0",
    "const none = u32(1) << 32": "1:21: a shift by 32 of a u32",
    "const none = 1 << 99": "1:16: a shift by 99 of a number",
    "fn f(n: u32) -> u32:\n    return n << 32": "2:14: a shift by 32 of a u32",
    "fn f(n: u32) -> u32:\n    a = n\n    a <<= 32\n    return a": "3:7: <<= 32 of a u32",
    "fn f(n: u32) -> u32:\n    a = n\n    a /= 0\n    return a": "3:7: /= 0 of a u32",
    "fn f(n: u32) -> u32:\n    return 1 << n": "2:12: which type is shifted? Say it, u32(...)",
    "var most: u32\n\nfn f():\n    for most in irange(3):\n        c.abort()": "4:9: most is a global's name",
    "fn f():\n    n = null\n    n = null": "2:9: which type is this of? Say it, T(...)",
    "fn f():\n    n = []\n    n = n": "2:9: an empty list has no type here",
    "fn f() -> i32:\n    n = [1, 2]\n    return n[0]": None,
    "fn f() -> u8:\n    n = [u8(1), 2]\n    return n[1]": None,
    "fn f() -> ?u32:\n    n = [u32(1), null, 3]\n    return n[1]": None,
    "fn f() -> ?u32:\n    a = ?u32(1)\n    b = ?u32(null)\n    return (block if a == null break b else break a)": None,
    "const arr = [u8(1), 2, 3]\nconst opt1 = ?u32(1)\nconst opt0 = ?u32(null)\n\nfn f() -> u32:\n    m = [[u8(1), 2], [3, 4]]\n    a = opt1 else return 0\n    b = block:\n        break opt0 else break 5\n    return u32(arr[2]) + u32(m[1][0]) + a + b": None,
    "fn f():\n    n = [null, null]\n    n = n": "2:9: which type is this list of?",
    "fn f():\n    n = [u32(1), true]\n    n = n": "2:9: this list has a u32 and a bool: of which type is it?",
    "fn no():\n    return\n\nfn f():\n    n = no()": "5:5: n is never read",
    "fn no():\n    return\n\nfn f() -> Unit:\n    n = no()\n    return n": None,
    "fn die() -> Never:\n    c.abort()\n\nfn f():\n    n = die()": "5:9: this gives nothing",
    "fn f() -> u8:\n    return 'ab'": "2:12: a character is one byte",
    "fn f() -> cstr:\n    return \"a\\0b\"": "2:12: a string ends with its first 0: none is in it",
    "fn f():\n    all = (null, 1)\n    all = all": "2:12: which type is this of? Say it, T(...)",
    "fn f():\n    g = fn(b: Buffer) return\n    g = g": "2:12: a Vec<u8> is not copied: a parameter is a pointer to it",
    "fn by(give: fn(n: u32) -> *T) -> *T:\n    return give(1)\n\nfn f() -> *u32:\n    return by(fn(x) return x)": "5:15: this function gives a u32, and a *T is needed, by by(give: fn(u32) -> *T) -> *T",
    "fn f(n: u32) -> u32:\n    return *n": "2:12: a * is of a pointer, not of a u32",
    "fn f(n: u32) -> *u32:\n    return &(n + 1)": "2:12: this is nowhere: name it, and then say where it is",
    "fn made() -> Buffer:\n    b: Buffer\n    return take(&b)\n\nfn f() -> usize:\n    return made().count": "6:19: a Vec<u8> is named before it is looked into: it is to be destroyed",
    "struct Row:\n    n: u32\n\nfn at(r: *Row, i: usize) throws -> *u32:\n    if i:\n        throw 1\n    return &r.n\n\nfn f(r: *Row) -> u32:\n    return r[1]": "10:13: an at() of an index gives a pointer: it yields nothing and throws nothing",
    "fn f() -> u8:\n    return u8(200) + u8(100)": "2:20: 300 is no u8",
    "fn f() -> u8:\n    return u8(u32(300))": "2:12: 300 is no u8",
    "fn f(n: *Node) -> bool:\n    return n < n": "2:14: no < of a *Node and a *Node",
    "fn f(n: *Node) -> bool:\n    return n == 1": "2:14: no == of a *Node and a number",
    "fn f() -> bool:\n    return null == null": "2:17: no == of null and null",
    "fn f() -> *u32:\n    return new u32": "2:12: new makes a struct or a union, not a u32",
    "fn f() -> u32:\n    return u32:\n        a = 1": "2:12: a u32 has no parts",
    "fn f() -> Node:\n    return Node:\n        size = 1": "3:9: a Node has no size",
    "fn f() -> View:\n    return View:\n        [0] = 1": "3:9: a View has no index",
    "type Number = u32\n\nfn f() -> u32:\n    return Number(1, 2)": "4:12: no u32 is made so",
    "fn f():\n    c.close<u32>(1)": "2:5: what is C's is of no types",
    "fn f() -> c.pid_t:\n    return c.pid_t(1)": "2:12: no i32 is made so",
    "fn f(g: ?fn(n: u32)):\n    g(1)": "2:5: g may be none: if f = g, or an else",
    "fn f(n: u32):\n    n(1)": "2:5: a u32 is not called",
    "fn f(g: fn(n: u32)):\n    g(1, 2)": "2:5: g takes 1, not 2",
    "fn f():\n    g = c.dprintf\n    g(1, \"a\")": "3:5: g takes any arguments: only a function of C's by its name is called so",
    "fn f(n: ?*Node) -> bool:\n    return n.fresh()\n\nfn fresh(n: *Node) -> bool:\n    return n.number == 0": "2:14: this is a ?*Node, which may be none: if x = ..., or an else",
    "fn f(n: u32) -> u32:\n    return select(n, 1, 2)": "2:12: no function is named select",
    "fn f(n: u32) -> u32 if n == 0 return 1 else if n == 1 return 2 else return 3": None,
    "fn f(n: u32) -> *Node:\n    return wrap<*Node>(n)": "2:12: wrap<T>(x) is the bits of a number that a T has",
    "fn f(n: *u8) -> []u8:\n    return Span(n)": "2:12: Span has 2 fields, not 1",
    "fn f(n: u32) -> u32:\n    return wrapAdd(n)": "2:12: wrapAdd takes two numbers",
    "fn f() -> []u8:\n    return embed()": "2:12: embed takes a file's name, a string",
    "fn f() -> []u8:\n    return embed(\"a\", \"b\")": "2:12: embed takes a file's name, a string",
    "fn f(name: cstr) -> []u8:\n    return embed(name)": "2:12: embed takes a file's name, a string",
    "fn f() -> []u8:\n    return embed<u8>(\"a\")": "2:12: embed takes a file's name, a string",
    "fn f() -> []u8:\n    return embed(\"no/such.txt\")": "2:18: there is no file no/such.txt",
    "fn f() -> []u8:\n    return embed(\"/\")": "2:18: there is no file /",
    "fn f() -> []u8:\n    return embed(\"a\\0b\")": "2:18: a string ends with its first 0: none is in it",
    "fn f() -> []mut u8:\n    return embed(\"/dev/null\")": "2:12: this is a []u8, and a []mut u8 is needed",
    "var text = embed(\"/dev/null\")": "1:5: a global keeps no pointer: []u8 is one",
    "fn embed(n: u32) -> u32:\n    return n": "1:4: embed is there already",
    "fn f(n: u32) -> cstr:\n    return cstr(n)": "2:12: no cstr is made so",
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
    "fn f() -> *u32:\n    n = u32(1)\n    return at(&n) else:\n        fatal(\"none\")\n\nfn at(n: *u32) -> ?*u32:\n    return n": "3:5: a pointer returned: it may be to n, which ends before that",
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
    "struct Box:\n    n: u32\n\nfn construct(b: *mut Box, n: u32):\n    b.n = n\n    if n > 0:\n        other: Box\n        construct(&other, n - 1)\n\nfn destroy(b: *mut Box):\n    if b.n > 0:\n        b.n -= 1\n        destroy(b)\n\nfn f() -> u32:\n    b = Box(2)\n    return b.n": None,
    "struct Box:\n    n: u32\n\nfn construct(b: *mut Box, n: u32):\n    b.n = n\n    return n": "4:4: construct makes what is behind its first parameter: fn construct(x: *mut T, ...), and gives nothing",
    "struct Box:\n    n: u32\n\nfn destroy(b: *mut Box):\n    return b.n": "4:4: destroy gives nothing and throws nothing: nobody is there to take it",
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
    "fn badLife():\n    x = u32(1)\n    return &x": "3:5: a pointer returned: it may be to x, which ends before that",
    "fn f(a: u32) -> ?u32:\n    g = fn(x: u32):\n        if x == 0:\n            return null\n        return x\n    return g(a)": None,
    "fn f(a: u32) -> u32:\n    g = fn(x: u32):\n        if x == 0:\n            return 0\n        return x\n    return g(a)": None,
    "fn f(a: u32) -> u64:\n    g = fn(x: u32):\n        if x == 0:\n            return x\n        return u64(x)\n    return g(a)": None,
    "fn map(x: T, g: fn(x: T) -> R) -> R return g(x)\n\nfn f(a: u32) -> ?u32:\n    return map(a) fn(x):\n        if x == 0:\n            return null\n        return x": None,
    "fn f(a: u32):\n    g = fn(x: u32):\n        if x:\n            return x\n        return true\n    _ = g(a)": "2:9: this function gives a u32 and a bool: of which type is it? Say it, -> T",
    "fn f() -> *u32:\n    g = fn():\n        x = u32(1)\n        return &x\n    return g()": "4:9: a pointer returned: it may be to x, which ends before that",
    "fn f(n: u32) -> u8:\n    x = block -> u8:\n        if n:\n            break 300\n        break 1\n    return x": "4:19: 300 is no u8",
    "struct Row:\n    n: u32\n\nfn destroy(r: *mut Row) -> u32:\n    yield r.n": "5:5: destroy is called, and is in no for: it yields nothing",
    # Tagged unions, Unit, and Never.
    "union U:\n    a: u32\n    b: u64\n\nfn f() -> u32:\n    u: U\n    return u.a else return 1": None,
    "union U:\n    a: *Node\n    b: u32\n\nfn f():\n    u: U\n    _ = u.b": "6:5: u is given no value: there is no U of zeros, U.a is *Node",
    "union U:\n    a: u32\n    b: u64\n\nfn f() -> U:\n    return U:\n        a = 1\n        b = 2": "8:9: a union U has one variant at a time",
    "union U:\n    a: u32\n    b: Buffer\n\nfn f(u: *U) -> ?Buffer:\n    return u.b": "6:14: a Vec<u8> is not copied: say where it is, &x.b, or take it from there, take(&x.b)",
    "union U:\n    a: u32\n    b: Buffer\n\nfn f(u: *mut U) -> ?Buffer:\n    return take(&u.b)": None,
    "union U:\n    a: *Node\n    b: Buffer\n\nfn f(u: *mut U) -> ?Buffer:\n    return take(&u.b)": "6:12: take leaves zeros: there is no U of zeros, U.a is *Node",
    "union U:\n    a: u32\n    b: Buffer\n\nfn f(u: *U) -> ?Buffer:\n    return take(&u.b)": "6:12: none of these takes (?*Vec<u8>)\n    take(from: *mut T) -> T\n    take(from: ?*mut T) -> ?T",
    "fn f(p: ?*mut u32) -> ?u32:\n    return take(p)": None,
    "fn f(p: ?*mut *Node) -> ?*Node:\n    return take(p)": "2:12: take leaves zeros: there is no *Node of zeros, *Node is one",
    "union U:\n    a: u32\n    b: *Node\n\nfn f(p: *Node) -> ?*Node:\n    u = U:\n        b = p\n    return take(&u.b)": None,
    "union U:\n    a: u32\n    b: *u32\n\nfn f() -> ?*u32:\n    n = u32(1)\n    u = U:\n        b = &n\n    return take(&u.b)": "9:5: a pointer returned: it may be to n, which ends before that",
    "union U:\n    a: u32\n    b: u64\n\nfn f(u: *mut U):\n    u.a = 1": "6:7: a union is changed as a whole: u = U: variant = ...",
    "union U:\n    a: u32\n    b: u64\n\nfn f() -> ?*u32:\n    u = U:\n        a = 1\n    return &u.a": "8:5: a pointer returned: it may be to u, which ends before that",
    "union U:\n    a: Unit\n    b: u32\n\nfn f() -> U:\n    return U:\n        a = Unit()": None,
    "fn f() -> Unit:\n    return Unit(1)": "2:12: Unit() takes nothing",
    "fn f(x: Never):\n    return": "1:6: this gives nothing to name x",
    "struct Bad:\n    x: Never\n\nfn f(b: Bad):\n    return": "4:6: nothing is a Never",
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
    ("""@ref
@holds
@own
@opaque
struct Bag<T>:
    at: usize
""", """@opaque
@own
@holds
@ref
struct Bag<T>:
    at: usize
"""),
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
    do:
      i += 1
    // until then
    while i<a // of i
    for x in s step n+=x, k -= 1 if x > 2:
      g(n)
    for i in range(n) step k.a*=1, g(i,k) , at=at.up():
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

    do:
        i += 1
        // until then
    while i < a // of i

    for x in s step n += x, k -= 1 if x > 2:
        g(n)

    for i in range(n) step k.a *= 1, g(i, k), at = at.up():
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
    # A when is as an if is; a file's first line is one line, however long.
    ("""// sk:build %s
// Of it.

fn f():
    when   ( sk.gc and   not sk.no ) :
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
    when sk.gc and not sk.no:
        g()
    else when T == u8:
        g()
    else h()

    x = block when sizeof(T) == 4 break 1 else break 2
""" % " and not ab and ".join(["a"] * 9)),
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
    "extern fn f<T>(a: *T) -> ?[]mut T\n": "extern fn f<T>(a: *T) -> ?[]mut T\n",
    "fn f():\n    if a:\n        g()\n    // of a\n    else: // other\n        h()\n": "fn f():\n    if a:\n        g()\n        // of a\n    else: // other\n        h()\n",
    "fn f():\n    do:\n        g()\n    // of g\n    while a // more\n": "fn f():\n    do:\n        g()\n        // of g\n    while a // more\n",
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
    "extern type A = u32\n": "1:1: extern is a function or a struct",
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
    "extern fn f() return\n": "1:15: a line ends here, not with 'return'",
    "const a=1\nfn f(  a:u32,b :u32 )->u32 :\n    x=a+b    //  x\n    long = a*b // y\n    if (a): return x\n": "5:13: a block begins on the next line",
    "fn f():\n    a: u32 = 1\n": "2:12: no type is said with =: say x = T(...)",
    "const a: u32 = 1\n": "1:8: a const has no : T: say const X = T(...)",
    "var a: u32 = 1\n": "1:12: no type is said with =: say var x = T(...)",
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
    "fn f():\n    do:\n        g()\n    while %s or b // more\n": {44: "fn f():\n    do:\n        g()\n    while %s or b // more\n", 58: "fn f():\n    do:\n        g()\n        // more\n    while %s or b\n", 66: "fn f():\n    do:\n        g()\n    while (\n        %s or b\n    ) // more\n", 68: "fn f():\n    do:\n        g()\n    while (\n        %s\n        or b\n    ) // more\n"},
    "fn f():\n    do:\n        g()\n    // of g\n    while %s or b // more\n    h()\n": {44: "fn f():\n    do:\n        g()\n        // of g\n    while %s or b // more\n\n    h()\n", 58: "fn f():\n    do:\n        g()\n        // of g\n        // more\n    while %s or b\n\n    h()\n", 66: "fn f():\n    do:\n        g()\n        // of g\n    while (\n        %s or b\n    ) // more\n\n    h()\n", 68: "fn f():\n    do:\n        g()\n        // of g\n    while (\n        %s\n        or b\n    ) // more\n\n    h()\n"},
    "fn f():\n    if a:\n        g()\n    else: // %s\n        h()\n": {44: "fn f():\n    if a:\n        g()\n    else: // %s\n        h()\n", 68: "fn f():\n    if a:\n        g()\n    else:\n        // %s\n        h()\n"},
    "fn f():\n    block _ for x in %s block next:\n        g()\n": {44: "fn f():\n    block _ for x in %s block next:\n        g()\n", 48: "fn f():\n    block _ for x in %s:\n        block next:\n            g()\n", 59: "fn f():\n    block _:\n        for x in %s:\n            block next:\n                g()\n"},
    "struct A:\n    a: %s // one\n": {44: "struct A:\n    a: %s // one\n", 67: "struct A:\n    // one\n    a: %s\n"},
}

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
}
# Those of tst/sk/gc.sk in the system alone, where a collection makes the memory
# less: what was looked at before a call is no more after it.
RUNS_LESS = {
    21: ("an old address after a call", 139, ""),
    22: ("an old address after a call on one of the ways", 139, ""),
    23: ("an old address after a call and a branch", 139, ""),
    24: ("an old address in a loop with a call", 139, ""),
}
# That of tst/sk/gc.sk in so little memory that more than a half of it lives: a
# collection has no place to move that to.
RUNS_TIGHT = {
    25: ("more than a half of the memory lives", 0, ""),
}
TIGHT = "12M"


# Programs of what they say alone, with nothing of lib/sk: a Vec, an each and a
# take of one's own, and what is an error where there is none.
ALONE = {
    "": None,
    """
extern fn take(what: *mut A) -> A

struct Span<T>:
    items: ?*T
    count: usize

struct MutSpan<T>:
    items: ?*mut T
    count: usize

type Each<A> = fn(give: fn(x: A) -> bool)

fn notFits() -> Never c.abort()
fn outside(at: usize, count: usize) -> Never c.abort()

struct Vec<A>:
    at: usize
    n:  usize

fn destroy(v: *mut Vec<A>):
    c.free(cast<?*mut u8>(v.at))

fn construct(v: *mut Vec<A>, items: Each<A>):
    for x in items:
        v.at = cast<usize>(c.realloc(cast<?*mut u8>(v.at), (v.n + 1) * sizeof(A)))
        v.n += 1
        MutSpan(cast<?*mut A>(v.at), v.n)[v.n - 1] = x

fn range(high: u32) -> u32:
    i = u32(0)

    while i < high:
        yield i

        i += 1

fn each(v: *Vec<A>) -> A:
    for i in range(v.n):
        yield Span(cast<?*A>(v.at), v.n)[i]

fn sum(n: u32) -> u32:
    v = Vec(x * x for x in range(n))
    w = take(&v)
    all = u32(0)

    for x in w:
        all += x

    return all
""": None,
    "fn f(a: []u8) -> u32:\n    n = u32(0)\n    for x in a:\n        n += x\n    return n": "3:14: a for goes through what a function yields, or what has an each(): not a []u8",
    "struct Span<T>:\n    items: u32\n    count: usize\n\nfn f(a: []u8) -> usize return a.count": "1:8: Span has fields items: ?*T and count: usize",
    "fn f(a: *mut u32) -> u32:\n    return take(a)": "2:12: no function is named take",
    "fn f(a: Vec<u32>):\n    return": "1:9: no type is named Vec",
    """
type Errno = i32

struct Error<T>:
    ok:   bool
    code: Errno
    val:  T

fn errorOk(v: T) -> Error<T>:
    return Error(true, 0, v)

fn errorWhy<T>(why: Errno) -> Error<T>:
    zero: T
    return Error(false, why, zero)

fn value(e: *Error<T>) -> ?T:
    if e.ok:
        return e.val
    return null

fn error(e: *Error<T>) -> Errno return e.code

fn div(a: u32, b: u32) throws -> u32:
    if b == 0:
        throw 22
    return a / b

fn safe(a: u32, b: u32) -> u32:
    return div(a, b) else e:
        return u32(e)
""": None,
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
    "var kept: *Node": "1:5: kept is given no value: there is no *Node of zeros, *Node is one",
    "type Other = List<u32>\n\nstruct List<T>:\n    of: T\n    next: ?*List<T>\n\nvar kept: ?*Other\n\nfn f():\n    kept = new Other(1, kept)": None,
    "fn f(v: *mut Vec<*Node>, n: *mut Node):\n    v.pushBack(n)": None,
    "fn f(v: *mut Vec<*mut Node>, n: *Node):\n    v.pushBack(n)": "2:16: this is a *Node, and a *mut Node is needed, by pushBack(v: *mut Vec<T>, item: T)",
    "fn f() -> *u64:\n    n = node(1)\n    return &n.number": None,
    "struct Kept:\n    at: *u64\n\nvar kept: Vec<Kept>": "4:5: a Vec keeps no Kept: a pointer is a parameter's or a local's, and Kept.at is *u64",
    "struct Kept:\n    at: *u64\n\nfn f(n: *Node) -> *Kept:\n    return new Kept(&n.number)": "5:12: new makes no Kept, which would be kept: Kept.at is *u64",
    "struct Kept:\n    name: []u8\n\nvar kept: Kept": "4:5: a global keeps no pointer: Kept.name is []u8",
    "struct Other:\n    a: u32\n\nvar kept: ?*Other": "4:5: a global keeps no pointer: *Other is one",
    "fn f() -> *u32:\n    x = u32(1)\n    return &x": "3:5: a pointer returned: it may be to x, which ends before that",
    "fn f(n: *Node) -> View:\n    a: [4]u8\n    return View(n, a.part(0, 2))": "3:5: a pointer returned: it may be to a, which ends before that",
    "fn f() -> u64:\n    n: Node\n    return n.number": "2:5: a Node is made by new, and a ref may be of it: there is no value of it, only a *Node",
    "fn make(x: T) -> *T:\n    return new T(x)\n\nstruct Other:\n    a: u32\n\nfn f() -> *Other:\n    return make(Other(1))": "2:12: new makes a struct by its name with a GC: which is an Other here is known too late\n    in make of T = Other, text:8:12",
    # Nobody ends what it keeps.
    "fn f() -> *Held:\n    return new Held(1)": "2:12: new makes no Held: a GC ends nothing it keeps, and a destroy is called for that",
    "fn f():\n    v: Vec<Held>\n    v.clear()": "2:5: a Vec destroys none of what is in it: no Vec of Held, which is an owner",
    "fn f():\n    v: Vec<Vec<u8>>\n    v.added().pushBack(1)": None,
    "fn f(v: *Vec<u8>):\n    w = *v\n    w.clear()": "2:9: a Vec<u8> is not copied: say where it is, &x, or take it from there, take(&x)",
    "fn f(n: *Node):\n    v = n.of\n    v.clear()": "2:11: a Vec<*Node> is not copied: say where it is, &x, or take it from there, take(&x)",
    "fn f(a: []mut Vec<u8>, b: []Vec<u8>):\n    a.copy(b)": "2:7: a Vec<u8> is not copied: say where it is, &x, or take it from there, take(&x)",
    "fn f(v: *mut Vec<*Node>):\n    v.resize(4)": "2:7: zero is given no value: there is no *Node of zeros, *Node is one\n    in zeroSlice of T = *Node, mem_generic.sk:45:9\n    in resize of T = *Node, vec_generic.sk:37:9",
    "fn f(v: *mut Vec<*Node>) -> ?*Node:\n    return v.pop()": None,
    "fn f(v: *mut Vec<u8>):\n    v.count = 1": "2:7: count is what a Vec<u8> knows of its memory: only its file changes it",
    "extern fn delete(p: *mut T)": "1:11: the compiler makes no delete with a GC, which is what extern says: what C has is said by c.",
    "extern struct Ref<T>": "1:15: the compiler makes no Ref with a GC: an extern struct is Array<T> or Any",
    # It moves what it has.
    "fn f(n: *Node) -> usize:\n    return cast<usize>(n)": "2:12: no cast is of a *Node: a GC has it, and moves it",
    "fn f(n: usize) -> ?*Node:\n    return cast<?*Node>(n)": "2:12: no cast is of a *Node: a GC has it, and moves it",
    "fn f(n: *mut Node):\n    c.free(n)": "2:12: this is a *mut Node, and a ?*mut u8 is needed",
    "fn f(n: *mut Node):\n    c.printf(\"%p\", n)": "2:20: C is given no *mut Node as a *u8: a GC has it, and moves it",
    "fn f(b: *mut Vec<u8>):\n    c.read(0, b.all().items, b.size())": None,
    # An Any.
    "fn f(n: *mut Node) -> bool:\n    t = Tree(n.any())\n    return t.is.as<Node>() == n": None,
    "fn f(x: *mut u32) -> Any:\n    return x.any()": "2:14: an Any is of what new makes, and nothing makes a u32 so",
    "fn f(x: Any) -> ?*View:\n    return x.as<View>()": "2:14: an Any is of what new makes, and nothing makes a View so",
    "fn f(n: *Node) -> Any:\n    return n.any()": "2:12: this is a *Node, and a *mut T is needed, by any(p: *mut T) -> Any",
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
    ("", "fn f(n: u32):\n    when n > 2:\n        return", "2:12: a when asks what the compiler knows: a flag, sk.gc, a const, the size of a number's type, or which type one is"),
    ("", "fn f(n: u32):\n    when sk.no and n > 2:\n        return", None),
    ("", "fn f(n: u32):\n    when not sk.no or n > 2:\n        return", None),
    ("", "fn f(n: T) -> cstr:\n    when T == u8:\n        return n.byte\n    else when sizeof(T) == 8:\n        return n.wide\n    return \"other\"\n\nfn g():\n    c.puts(f(u32(1)))", None),
    ("", "fn f(n: T) -> cstr:\n    when T == u8:\n        return n.byte\n    return \"other\"\n\nfn g():\n    c.puts(f(u8(1)))", "3:18: a u8 has no byte\n    in f of T = u8, text:7:12"),
    ("", "fn f(n: T) -> cstr:\n    when T != u8 and sizeof(T) == 8:\n        return n.wide\n    return \"other\"\n\nfn g():\n    c.puts(f(u64(1)))", "3:18: a u64 has no wide\n    in f of T = u64, text:7:12"),
    ("", "type Word = u32\n\nfn f():\n    when Word == u32 and Node != View:\n        nobody()", "5:9: no function is named nobody"),
    ("", "fn f():\n    when u8 < u16:\n        return", "2:13: of two types a when asks == or !="),
    ("", "fn f():\n    when u8 == 8:\n        return", "2:16: a when asks of a type that has a name"),
    ("", "fn f():\n    when u8 == Nobody:\n        return", "2:16: no type is named Nobody"),
    ("", "fn f():\n    when sizeof(Node) == 8:\n        return", "2:23: a when asks what the compiler knows: a flag, sk.gc, a const, the size of a number's type, or which type one is"),
    # Where it is, and what it is no name for.
    ("", "fn f(n: ?*Node):\n    when m = n:\n        return", "2:5: a when names nothing: what it asks the compiler knows"),
    ("", "when sk.no:\n    fn f() return", "1:1: a when is in a function: which files are of a program their first lines say, // sk:build"),
    ("", "fn f():\n    when sk:\n        return", "2:10: sk is what the flags of the compiler are said by, sk.gc"),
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
    ("gc", "fn f() return", "--flag gc: the compiler itself says it"),
    ("host", "fn f() return", "--flag host: the compiler itself says it"),
    ("", "// sk:build host\n\nfn f() nobody()", None),
    ("a-b", "fn f() return", "--flag a-b: a flag is a name"),
    ("1a", "fn f() return", "--flag 1a: a flag is a name"),
    ("not", "fn f() return", "--flag not: a flag is a name"),
]

MAIN = """
@export_c(main)
fn main(args: []cstr) -> i32:
    return 0
"""


def program(gc, files, where):
    """The files of a program, there, and what the compiler is told of it."""
    for path, text in files:
        Path(where, path).write_text(text)

    return ["--gc"] * gc, [path for path, _ in files]


def of_names(paths):
    return [arg for path in paths for arg in ("--c", path)]


def rejects(shiton, kernel, paths, case):
    """How a program is not what it is to be: one that is right is made wasm
    too, which the compiler looks at before it writes it."""
    gc, others, text, want, *raised = case

    def run(*args):
        got = subprocess.run(args, cwd=where, stdin=subprocess.DEVNULL, capture_output=True, text=True)
        return got.returncode, got.stdout + got.stderr

    with tempfile.TemporaryDirectory() as where:
        flags, files = program(gc, [*others, ("text", text + "\n")], where)
        flags += [arg for flag in raised for arg in ("--flag", flag)]
        ended, said = run(shiton, "--check", *flags, *of_names(paths), *files)
        says = "%s\n" % (want if want.startswith("--") else "text:%s" % want) if want else ""

        if not (said or ended or want):
            ended, said = run(shiton, "--style", *files)
            ended, said = (ended, said) if ended else run(shiton, "--name", "right", *flags, *of_names([kernel, *paths[1:]] if gc else paths), "-o", "it.wasm" if gc else "it.o", *files)

    return "" if (said, ended) == (says, bool(want)) else "---\n%s\n  want: %s\n  says, with status %d: %s" % (text, want, ended, said[:2000])


def rejections(shiton, kernel, paths):
    cases = []

    for of, gc, library, common in (WRONG, False, CORE, COMMON), (ALONE, False, [], MAIN), (WRONG_GC, True, CORE, COMMON_GC):
        others = [*library, ("common", common)]
        cases += [(gc, others, text, want) for text, want in of.items()]

        if of is WRONG:
            cases += [(gc, others, text, want, *flags.split()) for flags, text, want in FLAGS]

    with ThreadPoolExecutor(PARTS) as pool:
        return [said for said in pool.map(lambda case: rejects(shiton, kernel, paths, case), cases) if said]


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


def runs(vm, chaos, rootfs, runtime, gc):
    programs, want = [], []

    for path, name, of in (runtime, "runtime", RUNS), (gc, "gc", RUNS_LESS), (gc, "gc", RUNS_GC):
        programs += [(name.split()[-1], Path(path).read_bytes(), [str(case)], b"") for case in of]
        want += [(name, case) for case in of.values()]

    of_gc = programs[-len(RUNS_GC):]
    want += [("gc, collected at each new", case) for case in RUNS_GC.values()]
    want += [("gc, collected at each new where it is", case) for case in RUNS_GC.values()]
    want += [("gc, --asan", case) for case in RUNS_GC.values()]
    want += [("gc in " + TIGHT, case) for case in RUNS_TIGHT.values()]

    with ThreadPoolExecutor() as pool:
        parts = [pool.submit(system.run, vm, rootfs, programs), pool.submit(system.run, chaos, rootfs, of_gc, by=("env", "PIZDOS_CHAOS=collect@0")),
                 pool.submit(system.run, chaos, rootfs, of_gc, by=("env", "PIZDOS_CHAOS=collect@0,slide@0")),
                 pool.submit(system.run, vm, rootfs, of_gc, flags=["--asan"]),
                 pool.submit(here, RUNS_TIGHT, vm, "run", "--memory", TIGHT, "--", gc)]
        ends = [end for part in parts for end in part.result()]

    return ["%s: %s" % (name, said) for (name, case), end in zip(want, ends, strict=True) if (said := unlike(*case, *end))]


def header(got):
    """The names of tst/sk/c/include/odd.h are those of tst/sk/c/names.json."""
    want = ROOT / "tst" / "sk" / "c" / "names.json"
    lines = list(difflib.unified_diff(want.read_text().splitlines(), Path(got).read_text().splitlines(), str(want), "got", lineterm="", n=0))
    return ["\n".join(lines)] if lines else []


def main():
    if len(sys.argv) != 10:
        raise SystemExit(__doc__)

    *of_runs, shiton, kernel, libc, odd = map(os.path.abspath, sys.argv[1:])

    with ThreadPoolExecutor() as pool:
        parts = [pool.submit(rejections, shiton, kernel, [libc, odd]), pool.submit(unlike_styles, shiton), pool.submit(runs, *of_runs), pool.submit(header, odd)]
        failed = [said for part in parts for said in part.result()]

    print("\n".join(failed), end="\n" * bool(failed))
    print("%d programs, %d styles, %d runs: %s" % (
        len(WRONG) + len(FLAGS) + len(ALONE) + len(WRONG_GC), len(list(styles())), len(RUNS) + len(RUNS_LESS) + len(RUNS_TIGHT) + 4 * len(RUNS_GC), "%d failed" % len(failed) if failed else "OK"))
    sys.exit(bool(failed))


if __name__ == "__main__":
    main()
