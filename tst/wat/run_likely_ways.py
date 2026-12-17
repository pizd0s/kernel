#!/usr/bin/env python3
"""Check the way of a branch that the shape of its condition favours, which the compiler lays out next to the branch.

    run_likely_ways.py <vm> <native-aot> <wazero> <wat2wasm> <fixture.wat> <rootfs>

Of a branch's two ways in one loop the compiler puts next to the branch the
one the shape of its condition says it takes more often than not: a single
bit of a word is clear, a number is not the constant it is compared with, a
signed number is not negative, whatever tests for zero the condition is
made of and whichever side the constant is on, of 32 bits and of 64, alone
and as one of the two comparisons of a branch; where the shape says
nothing, the lowest bit, several bits, two values compared, an unsigned
comparison, the way whose code is first in the module. When a second
test can leave a loop or reach the same body, the direct continuation
takes precedence over module order. The fixture exercises an if, a
return, a loop and a loop with two tests, among up to 24 live values
that a call leaves in the function. Every one gives what a model of it
gives and what wazero gives, the log's changes in their order, in the
native and the kernel's compiler, optimized, plain and strict, and the
constants of the ways say which of them is first in the function's code.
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
# The constants of the fixture: of the then's code and of the else's, and
# what a time around the loop adds to the wide value.
THEN, ELSE, STEP = 0x7e11c0de, 0x0e15c0de, 0x7fffffff80000003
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


# A condition, what it is of the values, and what its shape says of it:
# True that it holds more often than not, False that it fails, None nothing.
CONDITIONS = {
    "bit": (f"(i32.and {X} (i32.const 4))", lambda x, y, w: x & 4, False),
    "bit_clear": (f"(i32.eqz (i32.and {X} (i32.const 64)))", lambda x, y, w: not x & 64, True),
    "bit_is_not_zero": (f"(i32.ne (i32.and {X} (i32.const 0x200)) (i32.const 0))", lambda x, y, w: x & 0x200, False),
    "bit_is_zero": (f"(i32.eq (i32.and {X} (i32.const 0x200)) (i32.const 0))", lambda x, y, w: not x & 0x200, True),
    "zero_is_bit": (f"(i32.eq (i32.const 0) (i32.and {X} (i32.const 0x200)))", lambda x, y, w: not x & 0x200, True),
    "bit_of_constant": (f"(i32.and (i32.const 16) {X})", lambda x, y, w: x & 16, False),
    "top_bit": (f"(i32.and {X} (i32.const 0x80000000))", lambda x, y, w: x >> 31, False),
    "wide_bit": (f"(i64.ne (i64.and {W} (i64.const 0x100000000)) (i64.const 0))", lambda x, y, w: w & 1 << 32, False),
    "wide_top_bit": (f"(i64.eqz (i64.and {W} (i64.const 0x8000000000000000)))", lambda x, y, w: not w >> 63, True),
    "lowest_bit": (f"(i32.and {X} (i32.const 1))", lambda x, y, w: x & 1, None),
    "bits": (f"(i32.and {X} (i32.const 6))", lambda x, y, w: x & 6, None),
    "bits_of_value": (f"(i32.and {X} {Y})", lambda x, y, w: x & y, None),
    "equal": (f"(i32.eq {X} (i32.const 77))", lambda x, y, w: x == 77, False),
    "differs": (f"(i32.ne {X} (i32.const 77))", lambda x, y, w: x != 77, True),
    "constant_equal": (f"(i32.eq (i32.const 77) {X})", lambda x, y, w: x == 77, False),
    "not_equal": (f"(i32.eqz (i32.eq {X} (i32.const 77)))", lambda x, y, w: x != 77, True),
    "wide_equal": (f"(i64.eq {W} (i64.const 0x100000007))", lambda x, y, w: w == 0x100000007, False),
    "wide_differs": (f"(i64.ne {W} (i64.const -1))", lambda x, y, w: w != WIDE, True),
    "wide_equal_above": (f"(i64.eq {W} (i64.const 0x100000000))", lambda x, y, w: w == 0x100000000, False),
    "bits_equal": (f"(i32.eq (i32.and {X} (i32.const 0xff)) (i32.const 0x4d))", lambda x, y, w: x & 0xff == 0x4d, False),
    "equal_values": (f"(i32.eq {X} {Y})", lambda x, y, w: x == y, None),
    "zero": (f"(i32.eqz {X})", lambda x, y, w: not x, None),
    "not_zero": (X, lambda x, y, w: x, None),
    "equal_zero": (f"(i32.eq {X} (i32.const 0))", lambda x, y, w: not x, None),
    "negative": (f"(i32.lt_s {X} (i32.const 0))", lambda x, y, w: signed(x) < 0, False),
    "not_negative": (f"(i32.ge_s {X} (i32.const 0))", lambda x, y, w: signed(x) >= 0, True),
    "above_minus_one": (f"(i32.gt_s {X} (i32.const -1))", lambda x, y, w: signed(x) > -1, True),
    "not_above_minus_one": (f"(i32.le_s {X} (i32.const -1))", lambda x, y, w: signed(x) <= -1, False),
    "zero_above": (f"(i32.gt_s (i32.const 0) {X})", lambda x, y, w: signed(x) < 0, False),
    "zero_not_above": (f"(i32.le_s (i32.const 0) {X})", lambda x, y, w: signed(x) >= 0, True),
    "minus_one_below": (f"(i32.lt_s (i32.const -1) {X})", lambda x, y, w: signed(x) > -1, True),
    "minus_one_not_below": (f"(i32.ge_s (i32.const -1) {X})", lambda x, y, w: signed(x) <= -1, False),
    "wide_negative": (f"(i64.lt_s {W} (i64.const 0))", lambda x, y, w: signed(w, 64) < 0, False),
    "wide_not_negative": (f"(i64.gt_s {W} (i64.const -1))", lambda x, y, w: signed(w, 64) >= 0, True),
    "wide_less_above": (f"(i64.lt_s {W} (i64.const 0x100000000))", lambda x, y, w: signed(w, 64) < 0x100000000, None),
    "positive": (f"(i32.gt_s {X} (i32.const 0))", lambda x, y, w: signed(x) > 0, None),
    "below": (f"(i32.lt_u {X} (i32.const 5))", lambda x, y, w: x < 5, None),
    "less": (f"(i32.lt_s {X} {Y})", lambda x, y, w: signed(x) < signed(y), None),
    "both_fail": (f"(i32.and (i32.eq {X} (i32.const 77)) (i32.lt_s {Y} (i32.const 0)))", lambda x, y, w: x == 77 and signed(y) < 0, False),
    "both_hold": (f"(i32.and (i32.ne {X} (i32.const 77)) (i32.ge_s {Y} (i32.const 0)))", lambda x, y, w: x != 77 and signed(y) >= 0, True),
    "either_fails": (f"(i32.or (i32.eq {X} (i32.const 77)) (i32.lt_s {Y} (i32.const 0)))", lambda x, y, w: x == 77 or signed(y) < 0, False),
    "either_holds": (f"(i32.or (i32.ne {X} (i32.const 77)) (i32.ge_s {Y} (i32.const 0)))", lambda x, y, w: x != 77 or signed(y) >= 0, True),
}


class State:
    def __init__(self):
        self.log = 0

    def note(self, x):
        self.log = (self.log * 31 + x) & MASK
        if x & 256:
            self.note(x ^ 256)

    def then(self, x):
        self.log = rotl(self.log, 5) ^ x

    def other(self, x):
        self.log = (self.log * 31 + x) & MASK


# A model gives the function's $a before the live values are taken into it,
# or, in a tuple, what the function returns as it is.
def ways(s, holds, x, y, w):
    s.note(y)
    if holds(x, y, w):
        a = (y + THEN) & MASK
        s.then(a)
    else:
        a = y ^ ELSE
        s.other(a)
    return a


def leaves(s, holds, x, y, w):
    s.note(y)
    a = rotl(x, 3)
    if holds(x, y, w):
        s.then(y)
        return ((a + THEN) & MASK,)
    a = (a + (y ^ ELSE)) & MASK
    s.other(a)
    return a


def loops(s, holds, x, y, w):
    s.note(y)
    a = y
    for _ in range(4):
        if holds(x, y, w):
            a = (rotl(a, 5) + THEN) & MASK
            s.then(a)
        else:
            a = ((a ^ ELSE) * 3) & MASK
            s.other(a)
        x, y, w = (x + 37) & MASK, (y + 1) & MASK, (w + STEP) & WIDE
    return a


def guard(s, holds, x, y, w):
    s.note(y)
    a = y
    for i in range(4):
        if not holds(x, y, w) and (x & 3) == i:
            a ^= ELSE
            s.other(a)
            break
        a = (rotl(a, 5) + THEN) & MASK
        s.then(a)
        x, y, w = (x + 38) & MASK, (y + 1) & MASK, (w + STEP) & WIDE
    return a


SHAPES = {"ways": ways, "leaves": leaves, "loops": loops, "guard": guard}


def program(template):
    prefix, rest = template.split(";; BEGIN_FUNCTIONS")
    body, suffix = rest.split(";; END_FUNCTIONS")
    pieces = body.split("\n  (func $")
    sources = {piece.split()[0]: "  (func $" + piece for piece in pieces[1:]}
    assert sources.keys() == SHAPES.keys(), sources.keys() ^ SHAPES.keys()
    state = State()
    functions, checks, placed, count = [], [], {}, 0
    for width in (0, 8, 24):
        payload = [((index + 1) * 0x9e3779b1) & MASK for index in range(width)]
        parameters = " ".join("(param i32)" for _ in payload)
        arguments = " ".join(f"(i32.const {value})" for value in payload)
        result = "(local.get $a)"
        for index in range(width):
            result = f"(i32.xor (i32.rotl {result} (i32.const 3)) (local.get {index + 3}))"
        for shape, model in SHAPES.items():
            for condition, (text, holds, says) in CONDITIONS.items():
                name = f"{shape}_{condition}_{width}"
                # In guard, THEN marks the loop body reached directly
                # by the first test. ELSE marks the exit after both tests.
                placed[f"f{1 + len(functions)}"] = (name, says is not False)
                functions.append(sources[shape].replace("$" + shape + " ", "$" + name + " ").replace(";; PARAMETERS", parameters)
                                 .replace(";; CONDITION", text).replace(";; RESULT", result))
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
    obj, seen = objects.read(obj), 0
    then, other = (struct.pack("<I", value) for value in (THEN, ELSE))
    for name, start, end in obj.functions:
        if name not in placed:
            continue
        function, first = placed[name]
        code = obj.text[start:end]
        assert code.count(then) == 1 and code.count(other) == 1, (mode, function, code.count(then), code.count(other))
        assert (code.index(then) < code.index(other)) == first, (mode, function, "the then's code first" if first else "the else's code first", code.hex())
        seen += 1
    assert seen == len(placed), (mode, seen, len(placed))
    return seen


def main():
    vm, native, wazero, wat2wasm, fixture, rootfs = sys.argv[1:]
    text, placed, count = program(Path(fixture).read_text())
    seen = 0
    with tempfile.TemporaryDirectory(prefix="pizdos-wat-likely-ways-") as directory:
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
            seen += ways_placed(compiled, placed, mode)
            # A mode is a boot of the system of its own.
            results = system.run(vm, rootfs, [("input", module.read_bytes(), [], b"")], env=env)
            assert results == [(0, b"", b"")], (mode, results)
    print(f"WAT likely ways: {count} calls of functions that branch on {len(CONDITIONS)} conditions, among up to 24 live values, give what "
          f"their model gives, with wazero and both AOTs in optimized/plain/strict modes; in {seen} functions the way the condition's shape "
          f"favours, the direct loop continuation or the first in the module appears first")


if __name__ == "__main__":
    main()
