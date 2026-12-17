#!/usr/bin/env python3
"""Check the code of an if with no else that the shape of its condition says seldom runs, which the compiler lays out after the function's code.

    run_rare_ways.py <vm> <native-aot> <wazero> <wat2wasm> <fixture.wat> <rootfs>

Of a branch's two ways in one loop the compiler takes for the rarer the one
the shape of its condition says so of: a single bit of a word is set, a
number is the constant it is compared with, a signed number is negative.
When that way is code only the branch enters and it comes back to where the
other way goes, the code of an if with no else, the compiler puts its
blocks after the function's, and the other way runs on into the code that
follows. The fixture's functions have such code, of every shape: a then of
one block, one with ways of its own, code a branch goes past, an if in a
loop and one in the then of another, on conditions whose shape says that
they hold, that they fail and nothing, alone and as one of the two
comparisons of a branch; and code that stays where it is: the two ways of
an if with an else, a then too long to follow, a way both comparisons of a
branch enter, the code of a loop that a branch goes past as it leaves the
loop or goes around it again, a loop's own code, which comes to the loop
that follows by the loop's branch alone, and a then that comes back only
by the slow way of a branch of its own, code laid out after the
function's. Every one gives what a model of it gives and what wazero
gives, the log's changes in their order, among up to 24 live values that a
call leaves in the function, in the native and the kernel's compiler,
optimized, plain and strict. The constants of the code say where it is:
after the constant of the code that follows the branch where it is laid
out after the function's, optimized and plain, and before it otherwise, as
everywhere in a strict function.
"""
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import objects  # noqa: E402
import system  # noqa: E402

MASK, WIDE = 0xffffffff, 0xffffffffffffffff
# The constants of the fixture: of the then's code, of the else's and of
# the code after the branch, and what a time around the loop adds to the
# wide value.
THEN, ELSE, AFTER, STEP = 0x7e11c0de, 0x0e15c0de, 0x4007c0de, 0x7fffffff80000003
# The ifs of the long then, each with its change of the log.
ROW = 40
X, Y, W = "(local.get $x)", "(local.get $y)", "(local.get $w)"
# The values of $x, $y and $w: every condition holds of some and fails of
# others, the loop's on some of its times around.
ARGUMENTS = (
    (0, 3, 0), (1, 0, 7), (4, 77, 0x100000007), (6, 0x80000005, 0x100000000), (16, MASK, 1 << 63), (64, 4, WIDE),
    (77, 77, 0x100000007), (0x24d, 2, 0x1ffffffff), (1 << 31, 1 << 31, 0x8000000100000000), (MASK, 1, 1),
    (40, 0xfffffffe, 0x80000004), (5, 6, (0x100000007 - STEP) & WIDE),
)


def signed(v, bits=32):
    return v - (1 << bits) if v >> (bits - 1) else v


def rotl(v, n):
    return ((v << n) | (v >> (32 - n))) & MASK


# A condition, what it is of the values, what its shape says of it, True
# that it holds more often than not, False that it fails, None nothing,
# and, of the two comparisons of a branch, what joins them.
CONDITIONS = {
    "bit": (f"(i32.and {X} (i32.const 4))", lambda x, y, w: x & 4, False, None),
    "bit_clear": (f"(i32.eqz (i32.and {X} (i32.const 64)))", lambda x, y, w: not x & 64, True, None),
    "wide_bit": (f"(i64.ne (i64.and {W} (i64.const 0x100000000)) (i64.const 0))", lambda x, y, w: w & 1 << 32, False, None),
    "lowest_bit": (f"(i32.and {X} (i32.const 1))", lambda x, y, w: x & 1, None, None),
    "equal": (f"(i32.eq {X} (i32.const 77))", lambda x, y, w: x == 77, False, None),
    "differs": (f"(i32.ne {X} (i32.const 77))", lambda x, y, w: x != 77, True, None),
    "wide_differs": (f"(i64.ne {W} (i64.const -1))", lambda x, y, w: w != WIDE, True, None),
    "equal_values": (f"(i32.eq {X} {Y})", lambda x, y, w: x == y, None, None),
    "not_zero": (X, lambda x, y, w: x, None, None),
    "negative": (f"(i32.lt_s {X} (i32.const 0))", lambda x, y, w: signed(x) < 0, False, None),
    "not_negative": (f"(i32.ge_s {X} (i32.const 0))", lambda x, y, w: signed(x) >= 0, True, None),
    "wide_negative": (f"(i64.lt_s {W} (i64.const 0))", lambda x, y, w: signed(w, 64) < 0, False, None),
    "below": (f"(i32.lt_u {X} (i32.const 5))", lambda x, y, w: x < 5, None, None),
    "both_fail": (f"(i32.and (i32.eq {X} (i32.const 77)) (i32.lt_s {Y} (i32.const 0)))", lambda x, y, w: x == 77 and signed(y) < 0, False, "and"),
    "both_hold": (f"(i32.and (i32.ne {X} (i32.const 77)) (i32.ge_s {Y} (i32.const 0)))", lambda x, y, w: x != 77 and signed(y) >= 0, True, "and"),
    "either_fails": (f"(i32.or (i32.eq {X} (i32.const 77)) (i32.lt_s {Y} (i32.const 0)))", lambda x, y, w: x == 77 or signed(y) < 0, False, "or"),
    "either_holds": (f"(i32.or (i32.ne {X} (i32.const 77)) (i32.ge_s {Y} (i32.const 0)))", lambda x, y, w: x != 77 or signed(y) >= 0, True, "or"),
}


class State:
    def __init__(self):
        self.log = 0

    def note(self, x):
        self.log = (self.log * 31 + x) & MASK
        if x & 256:
            self.note(x ^ 256)

    def then(self, x, n=5):
        self.log = rotl(self.log, n) ^ x

    def other(self, x):
        self.log = (self.log * 31 + x) & MASK

    # The code after the branch.
    def after(self, a):
        a ^= AFTER
        self.other(a)
        return a


# What a time around a loop makes of the values the condition reads.
def around(x, y, w):
    return (x + 37) & MASK, (y + 1) & MASK, (w + STEP) & WIDE


# A model gives the function's $a before the live values are taken into it,
# or, in a tuple, what the function returns as it is.
def then(s, holds, x, y, w):
    s.note(y)
    a = rotl(y, 3)
    if holds(x, y, w):
        a = (a + THEN) & MASK
        s.then(a)
    return s.after(a)


def region(s, holds, x, y, w):
    s.note(y)
    a = rotl(y, 3)
    if holds(x, y, w):
        if y < 5:
            a = (a + THEN) & MASK
            s.then(a)
        else:
            a = (a * 5) & MASK
            s.other(a)
        s.then(y, 7)
    return s.after(a)


def skips(s, holds, x, y, w):
    s.note(y)
    a = rotl(y, 3)
    if not holds(x, y, w):
        a = (a + THEN) & MASK
        s.then(a)
    return s.after(a)


def loops(s, holds, x, y, w):
    s.note(y)
    a = y
    for _ in range(4):
        if holds(x, y, w):
            a = (rotl(a, 5) + THEN) & MASK
            s.then(a)
        a = s.after(a)
        x, y, w = around(x, y, w)
    return a


def inner(s, holds, x, y, w):
    s.note(y)
    a = rotl(y, 3)
    if y < 0x80000000 and holds(x, y, w):
        a = (a + THEN) & MASK
        s.then(a)
    return s.after(a)


def ways(s, holds, x, y, w):
    s.note(y)
    a = rotl(y, 3)
    if holds(x, y, w):
        a = (a + THEN) & MASK
        s.then(a)
    else:
        a = ((a * 3) & MASK) ^ ELSE
        s.other(a)
    return s.after(a)


def long(s, holds, x, y, w):
    s.note(y)
    a = rotl(y, 3)
    if holds(x, y, w):
        a = (a + THEN) & MASK
        for k in range(1, ROW + 1):
            if y < 3 * k:
                s.log = (s.log + k) & MASK
    return s.after(a)


def exits(s, holds, x, y, w):
    s.note(y)
    a = y
    for _ in range(4):
        if holds(x, y, w):
            break
        a = (rotl(a, 5) + THEN) & MASK
        s.then(a)
        x, y, w = around(x, y, w)
    return s.after(a)


def again(s, holds, x, y, w):
    s.note(y)
    a = y
    for _ in range(4):
        x, y, w = around(x, y, w)
        if not holds(x, y, w):
            a = (rotl(a, 5) + THEN) & MASK
            s.then(a)
    return s.after(a)


def twice(s, holds, x, y, w):
    s.note(y)
    a = y
    for _ in range(4):
        if not holds(x, y, w):
            for _ in range(2):
                a = (rotl(a, 7) + y) & MASK
                s.then(a, 7)
            break
        a = (rotl(a, 5) + THEN) & MASK
        s.then(a)
        x, y, w = around(x, y, w)
    return s.after(a)


def slow(s, holds, x, y, w):
    s.note(y)
    a = rotl(y, 3)
    if y < 0x80000000:
        if holds(x, y, w):
            a = (a + THEN) & MASK
            s.then(a)
            if y < 5:
                return (a,)
            s.note(a)
        s.then(y, 7)
    return s.after(a)


# A shape, its model, and the constants of its code with what tells, of
# what the condition's shape says and of what joins its two comparisons,
# whether that code is laid out after the function's. The code of a then
# is the rarer way when the shape says the condition fails, the code a
# branch goes past when it says it holds; a then both comparisons of an
# or enter, and code the branch of an and goes past from either, has two
# entries, and stays.
def then_fails(says, joined):
    return says is False and joined != "or"


def branch_holds(says, joined):
    return says is True and joined != "and"


def stays(says, joined):
    return False


SHAPES = {
    "then": (then, {THEN: then_fails}),
    "region": (region, {THEN: then_fails}),
    "skips": (skips, {THEN: branch_holds}),
    "loops": (loops, {THEN: then_fails}),
    "inner": (inner, {THEN: then_fails}),
    "ways": (ways, {THEN: stays, ELSE: stays}),
    "long": (long, {THEN: stays}),
    "exits": (exits, {THEN: stays}),
    "again": (again, {THEN: stays}),
    "twice": (twice, {THEN: stays}),
    "slow": (slow, {THEN: stays}),
}


def program(template):
    prefix, rest = template.split(";; BEGIN_FUNCTIONS")
    body, suffix = rest.split(";; END_FUNCTIONS")
    pieces = body.split("\n  (func $")
    sources = {piece.split()[0]: "  (func $" + piece for piece in pieces[1:]}
    assert sources.keys() == SHAPES.keys(), sources.keys() ^ SHAPES.keys()
    row = "\n".join(f"(if (i32.lt_u {Y} (i32.const {3 * k})) (then (global.set $log (i32.add (global.get $log) (i32.const {k})))))" for k in range(1, ROW + 1))
    state = State()
    functions, checks, placed, count = [], [], {}, 0
    for width in (0, 8, 24):
        payload = [((index + 1) * 0x9e3779b1) & MASK for index in range(width)]
        parameters = " ".join("(param i32)" for _ in payload)
        arguments = " ".join(f"(i32.const {value})" for value in payload)
        result = "(local.get $a)"
        for index in range(width):
            result = f"(i32.xor (i32.rotl {result} (i32.const 3)) (local.get {index + 3}))"
        for shape, (model, places) in SHAPES.items():
            for condition, (text, holds, says, joined) in CONDITIONS.items():
                name = f"{shape}_{condition}_{width}"
                # The functions follow the one they call.
                placed[f"f{1 + len(functions)}"] = (name, {constant: late(says, joined) for constant, late in places.items()})
                functions.append(sources[shape].replace("$" + shape + " ", "$" + name + " ").replace(";; PARAMETERS", parameters)
                                 .replace(";; CONDITION", text).replace(";; ROW", row).replace(";; RESULT", result))
                calls = []
                for x, y, w in ARGUMENTS:
                    expected = model(state, holds, x, y, w)
                    if not isinstance(expected, tuple):
                        for value in payload:
                            expected = rotl(expected, 3) ^ value
                        expected = (expected,)
                    calls.append(f"(if (i32.ne (call ${name} (i32.const {x}) (i32.const {y}) (i64.const {w}) {arguments}) (i32.const {expected[0] & MASK})) (then unreachable))\n"
                                 f"(if (i32.ne (global.get $log) (i32.const {state.log})) (then unreachable))")
                    count += 1
                # A function's calls are a function's, the functions called in turn.
                checks.append(f"(func $check_{name}\n" + "\n".join(calls) + ")")
    start = '(func (export "_start")\n' + "\n".join(f"(call ${check.split()[1][1:]})" for check in checks) + ")"
    return prefix + "\n".join(functions + checks) + suffix.rstrip()[:-1] + start + "\n)\n", placed, count


def ways_placed(obj, placed, mode):
    obj, seen, late = objects.read(obj), 0, 0
    after = struct.pack("<I", AFTER)
    for name, start, end in obj.functions:
        if name not in placed:
            continue
        function, places = placed[name]
        code = obj.text[start:end]
        assert code.count(after) == 1, (mode, function, code.count(after))
        for constant, rare in places.items():
            way = struct.pack("<I", constant)
            # A strict function's code is in the order of its blocks.
            rare = rare and mode != "strict"
            assert code.count(way) == 1, (mode, function, hex(constant), code.count(way))
            assert (code.index(way) > code.index(after)) == rare, (mode, function, hex(constant), "after the function's code" if rare else "where it is", code.hex())
            late += rare
        seen += 1
    assert seen == len(placed), (mode, seen, len(placed))
    return seen, late


def main():
    vm, native, wazero, wat2wasm, fixture, rootfs = sys.argv[1:]
    text, placed, count = program(Path(fixture).read_text())
    seen = late = 0
    with tempfile.TemporaryDirectory(prefix="pizdos-wat-rare-ways-") as directory:
        work = Path(directory)
        source, module = work / "input.wat", work / "input.wasm"
        source.write_text(text)
        result = subprocess.run([wat2wasm, str(source), "-o", str(module)], capture_output=True, timeout=60)
        assert result.returncode == 0, result.stderr.decode()
        result = subprocess.run([wazero, "-interpreter", str(module)], capture_output=True, timeout=120)
        assert result.returncode == 0 and result.stdout == b"", result
        compiled, embedded = work / "native.o", work / "embedded.o"
        for mode in ("optimized", "plain", "strict"):
            env = dict(os.environ, VM_MEMORY_TAIL=mode, VM_TAIL_PROFILE="")
            result = subprocess.run([native, *([] if mode == "optimized" else ["--" + mode])], input=module.read_bytes(), capture_output=True, env=env, timeout=120)
            assert result.returncode == 0, (mode, result.stderr)
            compiled.write_bytes(result.stdout)
            result = subprocess.run([vm, "-o", str(embedded), str(module)], capture_output=True, env=env, timeout=120)
            assert result.returncode == 0 and embedded.read_bytes() == compiled.read_bytes(), (mode, result)
            functions, ways = ways_placed(compiled, placed, mode)
            seen += functions
            late += ways
            # A mode is a boot of the system of its own.
            results = system.run(vm, rootfs, [("input", module.read_bytes(), [], b"")], env=env)
            assert results == [(0, b"", b"")], (mode, results)
    print(f"WAT rare ways: {count} calls of functions that branch on {len(CONDITIONS)} conditions past code of {len(SHAPES)} shapes, among up to 24 live values, give "
          f"what their model gives, with wazero and both AOTs in optimized/plain/strict modes; in {seen} functions the code lies where the layout "
          f"puts it, {late} times after the function's")


if __name__ == "__main__":
    main()
