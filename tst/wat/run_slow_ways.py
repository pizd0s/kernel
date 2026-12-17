#!/usr/bin/env python3
"""Check the ways of branches that call, which the compiler lays out after the function's code.

    run_slow_ways.py <vm> <native-aot> <wazero> <wat2wasm> <fixture.wat> <rootfs>

Of a branch's two ways the compiler takes for the slow one the way that
calls, raises or traps whatever it does, when the other may go on with no
call, and puts its blocks after the function's, with the blocks the
lowering makes of them: a switch's dispatch, the copies of accesses checked
once. The fixture's functions have such ways, of every shape: a then, an
else, a way a branch goes past, one that returns, loops, switches, reads
memory, has ways of its own, is in a loop or leaves one, and ways that are
none, each among up to 24 live values. Every one gives what a model of it
gives and what wazero gives, its calls in their order, in the native and
the kernel's compiler, optimized, plain and strict; a way that traps ends
the program. Where the ways are laid out after the code, optimized and
plain, the fixture's constants say where each way's code is: a slow way's
after the constant of the code that follows the branch, another's before.
The loop within a slow way keeps its header aligned.
"""
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import objects  # noqa: E402
import system  # noqa: E402

MASK = 0xffffffff
# The constants of the fixture: of a way that calls, of a second one, of a
# way that may call nothing and of the code after the branch.
SLOW, SLOWER, QUIET, AFTER = 0x5107c0de, 0x5207c0de, 0x6007c0de, 0x4007c0de
TRAP = 0x7ead7ead
PAIRS = ((5, 3), (3, 5), (0x105, 2), (7, 7), (MASK, 4), (0x7ffffffe, 0x80000000), (9, 1), (0x10c, 0x10b), (2, 7), (6, 3))
ADDRESSES = ((1, 4096), (2, 4096), (0x101, 8192), (3, 60000), (0x7fffffff, 4096), (4, 60524), (5, 60524))


def signed(v):
    v &= MASK
    return v - (1 << 32) if v >> 31 else v


def rotl(v, n):
    return ((v << n) | (v >> (32 - n))) & MASK


class State:
    def __init__(self):
        self.log = 0
        self.tally = 0
        self.memory = bytearray(65536)

    def note(self, x):
        self.log = (self.log * 31 + x) & MASK
        if x & 256:
            return (self.note(x ^ 256) + 1) & MASK
        return (x + 7) & MASK

    def weigh(self, x):
        self.log = rotl(self.log, 7) ^ x
        if x > 0x40000000:
            return (self.weigh(x >> 3) + 3) & MASK
        return (x * 5) & MASK

    def store(self, at, value):
        struct.pack_into("<I", self.memory, at, value & MASK)

    def load(self, at):
        return struct.unpack_from("<I", self.memory, at)[0]


# A model gives the function's $a before the constant of the code after the
# branch is added, or, in a tuple, what the function returns as it is.
def then_calls(s, x, y):
    return s.note(x ^ SLOW) if signed(x) > signed(y) else y * 3


def else_calls(s, x, y):
    return y - x if signed(x) > signed(y) else s.note(x ^ SLOW)


def skips_call(s, x, y):
    a = y ^ 0x33
    return a + s.note(x ^ SLOW) if signed(x) > signed(y) else a


def both_call(s, x, y):
    return s.note(x ^ SLOW) if signed(x) > signed(y) else s.weigh((y + 1) & MASK)


def returns_called(s, x, y):
    return (s.note(x ^ SLOW),) if signed(x) > signed(y) else rotl(y, 9)


def inner_ways(s, x, y):
    if signed(x) <= signed(y):
        return x + y
    return (s.note(x ^ SLOW) if x & 1 else s.weigh(y)) << 1


def quiet_inside(s, x, y):
    a = x - y
    if signed(x) > signed(y):
        if x & 1:
            a = s.note(x ^ SLOW)
        a += QUIET
    return a


def way_loops(s, x, y):
    a = x ^ y
    if signed(x) > signed(y):
        a = s.note(x ^ SLOW)
        for i in range(5):
            a = (rotl(a, 1) + i) & MASK
    return a


def loop_ways(s, x, y):
    a, i = y, 0
    while True:
        a = (rotl(a, 3) + i) & MASK if i & 3 else (a + s.note(i ^ SLOW)) & MASK
        i += 1
        if i >= x & 15:
            return a


def loop_calls(s, x, y):
    a = y
    for _ in range(x & 7):
        a = s.note(a ^ SLOW)
    return a


def leaves_loop(s, x, y):
    a, i = y, 0
    while i != x & 7:
        a = (rotl(a, 3) + i) & MASK
        i += 1
    a = (a + s.note(i ^ SLOW)) & MASK
    for i in range(3):
        a = rotl(a, 5) ^ (i + 0x1e55)
    return a


def way_switches(s, x, y):
    if signed(x) <= signed(y):
        return y * 7
    a = s.note(x ^ SLOW)
    return (a + 11, a ^ 22, a - 33, rotl(a, 4), a * 55, a, a, a)[y & 7]


def way_checks(s, x, y):
    if not x & 1:
        return x ^ 0x1234
    a = s.note(x ^ SLOW)
    s.store(y + 5000, a)
    s.store(y + 5008, x)
    return s.load(y + 5002) + s.load(y + 5006)


def pair_ways(s, x, y):
    a = x + 77
    if signed(x) > signed(y) and y != 3:
        a = s.note(x ^ SLOW)
    if signed(x) < 4 or y == 7:
        return a ^ 0x55
    return a + s.weigh(y ^ SLOWER)


def long_way(steps):
    def model(s, x, y):
        a = y ^ 0x99
        if signed(x) > signed(y):
            for step in range(steps):
                if y & (1 << step % 8):
                    s.tally = (s.tally + 3 * step + 1) & MASK
            a = s.note(((a + s.tally) & MASK) ^ SLOW)
        return a
    return model


def way_in_way(s, x, y):
    if signed(x) <= signed(y):
        return x * 9
    a = s.note(x ^ SLOW)
    if a & 2:
        a = (a + s.weigh(y)) & MASK
    return a ^ 0x77


def indirect_way(s, x, y):
    if signed(x) <= signed(y):
        return y - 21
    return s.weigh(x ^ SLOW) if y & 1 else s.note(x ^ SLOW)


def two_ways(s, x, y):
    a = s.note(x ^ SLOW) if signed(x) > signed(y) else (x + y) & MASK
    a = rotl(a, 11)
    return a ^ s.weigh(y ^ SLOWER) if y & 1 else a


def values_cross(s, x, y):
    f, w, a = signed(y) * 1.5, x * 0x100000001, x ^ 0x4d
    if signed(x) > signed(y):
        a = s.note(x ^ SLOW)
        f += a
    return a + max(-1 << 31, min((1 << 31) - 1, int(f))) + (((w + a) & (1 << 64) - 1) >> 29)


def trap_way(s, x, y):
    return rotl(x, 13) + y


# A function's model, its arguments, and where the code of its constants
# is, where the slow ways are laid out after the code: True after the
# constant of the code that follows the branch, False before it.
FEW, MANY = 4, 40
FUNCTIONS = {
    "then_calls": (then_calls, PAIRS, {SLOW: True}),
    "else_calls": (else_calls, PAIRS, {SLOW: True}),
    "skips_call": (skips_call, PAIRS, {SLOW: True}),
    "both_call": (both_call, PAIRS, {SLOW: False}),
    "returns_called": (returns_called, PAIRS, {SLOW: True}),
    "inner_ways": (inner_ways, PAIRS, {SLOW: True}),
    "quiet_inside": (quiet_inside, PAIRS, {SLOW: True, QUIET: False}),
    "way_loops": (way_loops, PAIRS, {SLOW: True}),
    "loop_ways": (loop_ways, PAIRS, {SLOW: True}),
    "loop_calls": (loop_calls, PAIRS, {}),
    "leaves_loop": (leaves_loop, PAIRS, {}),
    "way_switches": (way_switches, PAIRS + ((8, 0), (8, 1), (8, 2), (8, 4), (8, 5)), {SLOW: True}),
    "way_checks": (way_checks, ADDRESSES, {SLOW: True}),
    "pair_ways": (pair_ways, PAIRS + ((9, 3), (2, 1), (9, 7)), {SLOW: True, SLOWER: True}),
    "long_way": (long_way(FEW), PAIRS, {SLOW: True}),
    "longer_way": (long_way(MANY), PAIRS, {}),
    "way_in_way": (way_in_way, PAIRS, {SLOW: True}),
    "indirect_way": (indirect_way, PAIRS, {SLOW: True}),
    "two_ways": (two_ways, PAIRS, {SLOW: True, SLOWER: True}),
    "values_cross": (values_cross, PAIRS, {SLOW: True}),
    "trap_way": (trap_way, PAIRS, {}),
}


def steps(count):
    return "\n".join(f"(if (i32.and (local.get $y) (i32.const {1 << step % 8})) "
                     f"(then (global.set $tally (i32.add (global.get $tally) (i32.const {3 * step + 1})))))" for step in range(count))


def programs(template):
    prefix, rest = template.split(";; BEGIN_FUNCTIONS")
    body, suffix = rest.split(";; END_FUNCTIONS")
    pieces = body.split("\n  (func $")
    sources = {piece.split()[0]: "  (func $" + piece for piece in pieces[1:]}
    sources["longer_way"] = sources["long_way"].replace("$long_way", "$longer_way").replace(";; STEPS", steps(MANY))
    sources["long_way"] = sources["long_way"].replace(";; STEPS", steps(FEW))
    assert sources.keys() == FUNCTIONS.keys(), sources.keys() ^ FUNCTIONS.keys()
    state = State()
    functions, checks, placed, count = [], [], {}, 0
    for width in (0, 8, 24):
        payload = [((index + 1) * 0x9e3779b1) & MASK for index in range(width)]
        parameters = " ".join("(param i32)" for _ in payload)
        arguments = " ".join(f"(i32.const {value})" for value in payload)
        result = "(local.get $a)"
        for index in range(width):
            result = f"(i32.xor (i32.rotl {result} (i32.const 3)) (local.get {index + 2}))"
        for name, (model, pairs, places) in FUNCTIONS.items():
            # The functions follow the two the ways call.
            placed[f"f{2 + len(functions)}"] = (name, places)
            functions.append(sources[name].replace("$" + name + " ", f"${name}_{width} ").replace(";; PARAMETERS", parameters).replace(";; RESULT", result))
            for x, y in pairs:
                expected = model(state, x, y)
                if not isinstance(expected, tuple):
                    expected = (expected + AFTER) & MASK
                    for value in payload:
                        expected = rotl(expected, 3) ^ value
                    expected = (expected,)
                checks.append(f"(if (i32.ne (call ${name}_{width} (i32.const {x}) (i32.const {y}) {arguments}) (i32.const {expected[0] & MASK})) (then unreachable))\n"
                              f"(if (i32.ne (global.get $log) (i32.const {state.log})) (then unreachable))")
                count += 1
    text = prefix + "\n".join(functions) + suffix.rstrip()[:-1]
    # The second program's last call takes the way that traps, after a few that do not.
    trap = f"(drop (call $trap_way_0 (i32.const {TRAP}) (i32.const 1)))"
    return [text + '\n(func (export "_start")\n' + "\n".join(body) + "\n))\n" for body in (checks, checks[:5] + [trap])], placed, count


def ways(obj, placed):
    obj, seen = objects.read(obj), 0
    for name, start, end in obj.functions:
        shape, places = placed.get(name, (None, {}))
        code = obj.text[start:end]
        for constant, late in places.items():
            way, after = (struct.pack("<I", value) for value in (constant, AFTER))
            # The code after the branch, where it is short and returns, is
            # copied in the ways that would jump to it
            # (run_return_copies.py): the first of it is the function's,
            # before the ways laid out after the code.
            assert code.count(way) == 1 and code.count(after) >= 1, (shape, name, hex(constant), code.count(way), code.count(after))
            assert (code.index(way) > code.index(after)) == late, (shape, name, hex(constant), "a slow way" if late else "no slow way", code.hex())
            seen += 1
        if shape == "way_loops":
            # The five trips end with cmp r32, 5 and a short jb back to
            # the header. Its alignment is relative to the module's text.
            back = re.search(rb"\x83[\xf8-\xff]\x05\x72([\x80-\xff])", code)
            assert back, (shape, name, code.hex())
            header = back.end() + struct.unpack("b", back[1])[0]
            assert code.index(struct.pack("<I", SLOW)) < header < back.start() and (start + header) % 32 == 0, (shape, name, start, header)
    return seen


def main():
    vm, native, wazero, wat2wasm, fixture, rootfs = sys.argv[1:]
    sources, placed, count = programs(Path(fixture).read_text())
    seen = 0
    with tempfile.TemporaryDirectory(prefix="pizdos-wat-slow-ways-") as directory:
        work = Path(directory)
        modules = []
        for index, text in enumerate(sources):
            source, module = work / f"input{index}.wat", work / f"input{index}.wasm"
            source.write_text(text)
            result = subprocess.run([wat2wasm, str(source), "-o", str(module)], capture_output=True, timeout=60)
            assert result.returncode == 0, result.stderr.decode()
            result = subprocess.run([wazero, "-interpreter", str(module)], capture_output=True, timeout=60)
            # The trap is wazero's error; the checks' program ends with none.
            assert (result.returncode == 0) == (index == 0) and result.stdout == b"", result
            modules.append(module.read_bytes())
        compiled, embedded = work / "native.o", work / "embedded.o"
        for mode in ("optimized", "plain", "strict"):
            env = dict(os.environ, VM_MEMORY_TAIL=mode, VM_TAIL_PROFILE="")
            for index, module in enumerate(modules):
                result = subprocess.run([native, *([] if mode == "optimized" else ["--" + mode])], input=module, capture_output=True, env=env, timeout=120)
                assert result.returncode == 0, (mode, result.stderr)
                compiled.write_bytes(result.stdout)
                result = subprocess.run([vm, "-o", str(embedded), str(work / f"input{index}.wasm")], capture_output=True, env=env, timeout=120)
                assert result.returncode == 0 and embedded.read_bytes() == compiled.read_bytes(), (mode, result)
                if index == 0 and mode != "strict":
                    seen += ways(compiled, placed)
            # A mode is a boot of the system of its own.
            results = system.run(vm, rootfs, [("input", modules[0], [], b""), ("trap", modules[1], [], b"")], env=env)
            assert results == [(0, b"", b""), (132, b"", b"")], (mode, results)
    print(f"WAT slow ways: {count} calls of functions with ways that call, among up to 24 live values, give what their model gives and take "
          f"their calls in its order, and a way that traps traps, with wazero and both AOTs in optimized/plain/strict modes; "
          f"{seen} ways lie where the layout puts them")


if __name__ == "__main__":
    main()
