#!/usr/bin/env python3
"""Check the short code that returns, which the compiler copies in place of the jumps to it.

    run_return_copies.py <vm> <native-aot> <wazero> <wat2wasm> <fixture.wat> <rootfs>

Where a function's ways meet in a block that returns, one of at most three
instructions beside its return, none a call, the compiler gives each way
that would jump to the block the block's code instead, the return with it;
a longer block, one that calls and one that goes on keep the jumps to them.
The fixture's functions have four ways each, three with a condition whose
shape says nothing, to code that returns after no instruction, one, two,
three and four, in a leaf and in a function with a frame, among up to 24
live values that a call leaves in it; code that takes each way's value to
the function's result, code that calls, the only call of its function, ways
that call, whose code is laid out after the function's, ways out of a loop,
a table's ways, some straight to that code, code that reads the memory,
code of four instructions that the emitter makes three as it emits them,
with a way laid out after it, code of one instruction that goes on to a
loop, a way that ends with a branch to a loop's head and comes else to the
code that returns by a block that is a jump alone, and a function that
calls itself 1500 deep after two ways that end it. Every one gives what a
model of it gives and what wazero gives, the function's result and every
global the code writes, in the native and the kernel's compiler, optimized,
plain, strict and with the tail profile; asan's code, which vm runs of the
kernel's programs alone, is the same of both compilers. The constants of
the code say where it is, in every mode: the constant of the code that
returns is after every way where it is copied, and in one place where it is
not, whatever the order of the function's code; where that code is the
return alone, no way's constant has a jump after it. An address outside the
memory, read by the code that returns as each way comes to it, its copies
among them, in a function that keeps registers, ends the program there, the
functions it was in named in their order.
"""
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "dev"))

import exe  # noqa: E402
import objects  # noqa: E402
import system  # noqa: E402

MASK = 0xffffffff
# The constants of the fixture: of the four ways, and of the instructions
# of the code that returns.
WAYS = (0x7e11c0d1, 0x7e11c0d2, 0x7e11c0d3, 0x7e11c0d4)
ENDS = (0x4007c0d1, 0x4007c0d2, 0x4007c0d3, 0x4007c0d4)
# The most instructions of the code that returns that is copied.
SHORT = 3
# The memory's bytes at DATA, which the code that returns reads, and an
# address outside the memory.
DATA, BYTES, OUTSIDE = 1024, b"the code that returns", 0x7ffffff0
DEPTH = 1500
X, Y = "(local.get $x)", "(local.get $y)"
# The values of $x and $y: each way is some pair's.
ARGUMENTS = ((1, 2), (7, 3), (9, 9), (8, 100), (0, 0), (MASK, MASK), (5, 5), (4, MASK), (1 << 31, 4), (2, 6), (6, 1 << 31), (77, 9), (-ENDS[0] & MASK, 6))
MODES = ("optimized", "plain", "strict", "asan", "profile")


def rotl(v, n):
    return ((v << n) | (v >> (32 - n))) & MASK


class State:
    def __init__(self):
        self.log = self.way = 0
        self.ends = [0, 0, 0, 0]

    def note(self, x):
        self.log = (self.log * 31 + x) & MASK
        if x & 256:
            self.note(x ^ 256)

    # The four ways' changes of the log, of a: the way taken.
    def take(self, x, y, a):
        way = 0 if x < 5 else 1 if y < 5 else 2 if x == y else 3
        self.log = ((self.log * 31 + a) & MASK, rotl(self.log, 5) ^ a, (self.log - a) & MASK, (self.log + a) & MASK)[way]
        self.way = WAYS[way]
        return way

    def end(self, count):
        self.ends[:count] = ENDS[:count]


# A model gives the function's result, None of a function with none; count
# is the instructions of the code that returns where the shape is made
# with several.
def leaf(s, count, x, y):
    s.take(x, y, (y, x, x, 1)[0 if x < 5 else 1 if y < 5 else 2 if x == y else 3])
    s.end(count)


def frame(s, count, x, y, *payload):
    s.note(y)
    a = rotl(y, 3)
    for value in payload:
        a = rotl(a, 3) ^ value
    s.take(x, y, a)
    s.end(count)


def value(s, count, x, y):
    a = rotl(y, 3)
    a = ((a + WAYS[0]) & MASK, a ^ WAYS[1], (a * WAYS[2]) & MASK, a | WAYS[3])[0 if x < 5 else 1 if y < 5 else 2 if x == y else 3]
    return a ^ ENDS[0]


def calls(s, count, x, y):
    leaf(s, 0, x, y)
    s.note(ENDS[0])


def slow(s, count, x, y):
    way = 0 if x < 5 else 1 if y < 5 else 2 if x == y else 3
    if way == 3:
        s.log = (s.log + 1) & MASK
    else:
        s.note((y, x, (x + 3) & MASK)[way])
    s.way = WAYS[way]
    s.end(1)


def loops(s, count, x, y):
    for _ in range(4):
        if x < 5 or y < 5 or x == y:
            leaf(s, 2, x, y)
            return
        x, y = (x - 3) & MASK, (y + 1) & MASK
    s.log = (s.log + x) & MASK
    s.way = WAYS[3]
    s.end(2)


def table(s, count, x, y):
    if x in (0, 2, 4):
        s.log = ((s.log * 31 + y) & MASK, rotl(s.log, 5) ^ y, (s.log - y) & MASK)[x // 2]
        s.way = WAYS[x // 2]
    s.end(2)


def loads(s, count, x, y, p, *payload):
    frame(s, 1, x, y, *payload)
    return struct.unpack_from("<I", BYTES, p - DATA)[0]


def folds(s, count, x, y):
    if x < 5 or y < 5:
        leaf(s, 0, x, y)
    else:
        s.way = WAYS[3 if x == 77 else 2]
    s.ends[0] = int((x + ENDS[0]) & MASK == 0)


def joins(s, count, x, y):
    leaf(s, 1, x, y)
    for i in range(3):
        s.log = (s.log * 31 + i) & MASK
    s.ends[1] = ENDS[1]


def forwards(s, count, x, y):
    if x < 5 or y < 5:
        leaf(s, 0, x, y)
    else:
        s.way = WAYS[3 if x == 77 else 2]
        s.ends[1] = 3 if x == 77 else 0
    s.end(1)


def deep(s, count, n, x):
    kept = []
    while n and x >= 5:
        kept.append(x)
        n, x = n - 1, rotl(x, 1)
    a = ((x ^ WAYS[1]) if n else (x + WAYS[0]) & MASK) ^ ENDS[0]
    for x in reversed(kept):
        a = ((a + x) & MASK) ^ ENDS[0]
    s.ends[0] = (s.ends[0] + len(kept) + 1) & MASK
    return a


# Whether the code that returns is copied, of its instructions and of the
# compiler's mode.
def short(count, mode):
    return count <= SHORT


def never(count, mode):
    return False


# A shape: its model, the instructions of its code that returns, the
# widths it is made with, its ways with a constant, the constant of the
# code that returns (None: that code is the return alone and the ways end
# with their constants), what tells whether that code is copied, and its
# arguments after $x and $y.
SHAPES = {
    "leaf": (leaf, (0, 1, 2, 3, 4), (0,), 4, True, short, ()),
    "frame": (frame, (0, 1, 2, 3, 4), (0, 8, 24), 4, True, short, ()),
    "value": (value, (2,), (0,), 4, False, short, ()),
    "calls": (calls, (2,), (0,), 4, False, never, ()),
    "slow": (slow, (1,), (0,), 4, False, short, ()),
    "loops": (loops, (2,), (0,), 4, False, short, ()),
    "table": (table, (2,), (0,), 3, False, short, ()),
    "loads": (loads, (3,), (0, 2), 4, False, short, (DATA, DATA + 4, DATA + 17)),
    "folds": (folds, (4,), (0,), 4, False, short, ()),
    "joins": (joins, (1,), (0,), 4, False, never, ()),
    "forwards": (forwards, (1,), (0,), 4, False, short, ()),
}


def text(shape, source, name, count, payload):
    parameters = " ".join("(param i32)" for _ in payload)
    first = 3 if shape == "loads" else 2
    value = f"(i32.rotl {Y} (i32.const 3))"
    for index in range(len(payload)):
        value = f"(i32.xor (i32.rotl {value} (i32.const 3)) (local.get {index + first}))"
    tail = "\n    ".join(f"(global.set $end{k + 1} (i32.const {ENDS[k]}))" for k in range(count))
    return source.replace("$" + shape + " ", "$" + name + " ").replace(";; PARAMETERS", parameters).replace(";; VALUE", value).replace(";; TAIL", tail)


def verdict(state, result):
    lines = [] if result is None else [f"(if (i32.ne (i32.const {result & MASK})) (then unreachable))"]
    lines.append(f"(if (i32.ne (global.get $log) (i32.const {state.log})) (then unreachable))")
    lines.append(f"(if (i32.ne (global.get $way) (i32.const {state.way})) (then unreachable))")
    for k in range(4):
        lines.append(f"(if (i32.ne (global.get $end{k + 1}) (i32.const {state.ends[k]})) (then unreachable))")
        lines.append(f"(global.set $end{k + 1} (i32.const 0))")
    state.ends = [0, 0, 0, 0]
    return "\n".join(lines)


def program(template):
    prefix, rest = template.split(";; BEGIN_FUNCTIONS")
    body, suffix = rest.split(";; END_FUNCTIONS")
    pieces = body.split("\n  (func $")
    sources = {piece.split()[0]: "  (func $" + piece for piece in pieces[1:]}
    assert sources.keys() == SHAPES.keys() | {"deep"}, sources.keys() ^ SHAPES.keys()
    data = f'(data (i32.const {DATA}) "{BYTES.decode()}")\n'
    state = State()
    functions, checks, placed, traps, count = [], [], {}, [], 0
    for shape, (model, counts, widths, ways, bare, copied, more) in SHAPES.items():
        for instructions in counts:
            for width in widths:
                payload = [((index + 1) * 0x9e3779b1) & MASK for index in range(width)]
                name = f"{shape}_{instructions}_{width}"
                # The functions follow the one they call.
                index = 1 + len(functions)
                placed[f"f{index}"] = (name, ways, None if bare and not instructions else ENDS[0], lambda mode, copied=copied, n=instructions: copied(n, mode))
                functions.append(text(shape, sources[shape], name, instructions if bare else 0, payload))
                arguments = " ".join(f"(i32.const {v})" for v in payload)
                lines = []
                for x, y in ARGUMENTS:
                    for extra in more or (None,):
                        given = (x, y) if extra is None else (x, y, extra)
                        result = model(state, instructions, *given, *payload)
                        lines.append(f"(call ${name} " + " ".join(f"(i32.const {v})" for v in given) + f" {arguments})\n" + verdict(state, result))
                        count += 1
                # A function's calls are a function's, the functions called in turn.
                checks.append(f"(func $check_{name}\n" + "\n".join(lines) + ")")
                if shape == "loads" and width:
                    # The ways to the read of an address outside the memory.
                    traps += [(name, index, (x, y, OUTSIDE, *payload)) for x, y in ((1, 2), (7, 3), (9, 9), (8, 100))]
    functions.append(sources["deep"])
    lines = []
    for n, x in ((0, 9), (1, 9), (DEPTH, 9), (DEPTH, 0x55555555), (40, 3), (DEPTH, 0x80000000), (DEPTH, 0x10000000)):
        result = deep(state, 0, n, x)
        lines.append(f"(call $deep (i32.const {n}) (i32.const {x}))\n" + verdict(state, result))
        count += 1
    checks.append("(func $check_deep\n" + "\n".join(lines) + ")")
    start = '(func (export "_start")\n' + "\n".join(f"(call ${check.split()[1][1:]})" for check in checks) + ")"
    whole = prefix + "\n".join(functions + checks) + suffix.rstrip()[:-1] + data + start + "\n)\n"
    # A program that ends in the read: its start calls a function that
    # calls the one that reads, the two after the fixture's own.
    ending = []
    for name, index, given in traps:
        outer = f"(func $outer (param $k i32) (result i32)\n(i32.add (call ${name} " + " ".join(f"(i32.const {v})" for v in given) + ") (local.get $k)))"
        start = '(func (export "_start")\n(drop (call $outer (i32.const 1))))'
        ending.append((prefix + "\n".join(functions + [outer, start]) + suffix.rstrip()[:-1] + data + ")\n", (index, len(functions) + 1, len(functions) + 2)))
    return whole, placed, count, ending


def copies_placed(obj, placed, mode):
    obj, seen, copies = objects.read(obj), 0, 0
    for name, start, end in obj.functions:
        if name not in placed:
            continue
        function, ways, constant, copied = placed[name]
        code = obj.text[start:end]
        # A jump, short or long, right after a way's constant.
        jumps = 0
        for way in WAYS[:ways]:
            way = struct.pack("<I", way)
            assert code.count(way) == 1, (mode, function, code.count(way))
            jumps += code[code.index(way) + 4] in (0xeb, 0xe9)
        if constant is None:
            # The ways end with their constants, and one of them may fall
            # into the return.
            assert (jumps == 0) if copied(mode) else (jumps >= ways - 1), (mode, function, jumps, code.hex())
        else:
            found = code.count(struct.pack("<I", constant))
            # Every way has that code after it, its own copy or the code
            # itself, which a table's entries come to as well.
            assert (ways <= found <= ways + 1) if copied(mode) else (found == 1), (mode, function, found, code.hex())
            copies += found - 1
        seen += 1
    assert seen == len(placed), (mode, seen, len(placed))
    return seen, copies


def compiled(vm, native, mode, module, work):
    env = dict(os.environ, VM_MEMORY_TAIL=mode if mode in ("plain", "strict") else "optimized", VM_TAIL_PROFILE="1" if mode == "profile" else "")
    flag = {"optimized": [], "profile": ["--tail-profile"]}.get(mode, ["--" + mode])
    asan = ["--asan"] if mode == "asan" else []
    first, second = work / "native.o", work / "embedded.o"
    result = subprocess.run([native, *flag], input=module.read_bytes(), capture_output=True, env=env, timeout=120)
    assert result.returncode == 0, (mode, result.stderr)
    first.write_bytes(result.stdout)
    result = subprocess.run([vm, *asan, "-o", str(second), str(module)], capture_output=True, env=env, timeout=120)
    assert result.returncode == 0 and second.read_bytes() == first.read_bytes(), (mode, result)
    return first, env


def main():
    vm, native, wazero, wat2wasm, fixture, rootfs = sys.argv[1:]
    whole, placed, count, ending = program(Path(fixture).read_text())
    seen = copies = ended = 0
    with tempfile.TemporaryDirectory(prefix="pizdos-wat-return-copies-") as directory:
        work = Path(directory)
        source, module = work / "input.wat", work / "input.wasm"
        modules = []
        for text_ in (whole, *(text_ for text_, _ in ending)):
            source.write_text(text_)
            result = subprocess.run([wat2wasm, str(source), "-o", str(module)], capture_output=True, timeout=60)
            assert result.returncode == 0, result.stderr.decode()
            modules.append(module.read_bytes())
        module.write_bytes(modules[0])
        result = subprocess.run([wazero, "-interpreter", str(module)], capture_output=True, timeout=120)
        assert result.returncode == 0 and result.stdout == b"", result
        for mode in MODES:
            obj, env = compiled(vm, native, mode, module, work)
            functions, found = copies_placed(obj, placed, mode)
            seen += functions
            copies += found
            if mode == "asan":
                # vm runs under asan the kernel's programs alone.
                continue
            if mode == "profile":
                # vm writes each program's profile to a file of the host,
                # which a boot of the system fills with its own programs'
                # too: this run is vm's own.
                executable = work / "input"
                executable.write_bytes(exe.pack(modules[0]))
                result = subprocess.run([vm, "run", "--", str(executable)], capture_output=True, env=dict(env, VM_TAIL_PROFILE_FILE=str(work / "profile.jsonl")), timeout=120)
                assert (result.returncode, result.stdout, result.stderr) == (0, b"", b""), (mode, result)
                continue
            # A mode is a boot of the system of its own.
            results = system.run(vm, rootfs, [("input", modules[0], [], b"")], env=env)
            assert results == [(0, b"", b"")], (mode, results)
            results = system.run(vm, rootfs, [("input", data, [], b"") for data in modules[1:]], env=env, faults=True)
            for (_, frames), (status, stdout, stderr) in zip(ending, results):
                assert status == 139 and stdout == b"" and b"panic:" not in stderr, (mode, frames, status, stderr)
                order = b".*".join(rb"\bf%d\+0x" % index for index in frames)
                assert re.match(rb"\[\d+\] wasm trap: out of bounds memory access\n", stderr) and re.search(order, stderr, re.S), (mode, frames, stderr)
                ended += 1
    print(f"WAT return copies: {count} calls of functions whose ways come to code that returns, of {len(SHAPES) + 1} shapes, among up to 24 live values, give "
          f"what their model gives, with wazero and both AOTs in optimized/plain/strict/profile modes; in {seen} functions of {len(MODES)} modes "
          f"that code is copied where it is short, {copies} times, and stays where it is not; {ended} reads outside the memory in it end "
          f"their programs there")


if __name__ == "__main__":
    main()
