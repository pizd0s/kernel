#!/usr/bin/env python3
"""Check the code only an exception reaches, laid out after the function's, and the ways that call around it.

    run_caught_ways.py <vm> <native-aot> <wazero> <wat2wasm> <fixture.wat> <rootfs>

A handler's code is the code of blocks no path reaches but through the
landing of an exception, and the compiler puts them after the function's
other blocks, with the blocks the lowering makes of them: a switch's
dispatch, which had no place in the code at all, and the copies of accesses
checked once. A way that calls is laid out so as well, within a try_table
or a handler as anywhere. The fixture's functions catch what their calls
throw and what they throw themselves, in handlers that switch, call, read
memory and are handlers within a try_table or a loop, each among up to 24
live values, a float and a wide integer of the function's among them. Every
one gives what a model of it gives, its calls in their order, in the native
and the kernel's compiler, optimized, plain and strict; an exception
nothing catches ends the program. The fixture's constants say where the
code is: a handler's after the constant of the code that follows it, in
every mode, and so a way that calls where such ways are laid out after the
code; and the code a handler's call returns to before the handler that
catches what the call throws, the return next to its call as in the code
no exception reaches. wazero's interpreter takes no exceptions and runs
none of this.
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

MASK = 0xffffffff
# The constants of the fixture: of a way that calls, of a handler, of the
# code a handler's calls return to and of the code after the handlers.
SLOW, HANDLER, RETURNED, AFTER = 0x5107c0de, 0x7007c0de, 0x7107c0de, 0x4007c0de
PAIRS = ((5, 3), (3, 5), (0x105, 2), (7, 7), (MASK, 4), (0x7ffffffe, 0x80000000), (9, 1), (0x10c, 0x10b), (2, 7), (6, 3), (8, 2), (4, 8),
         (0x201, 0x103))
ADDRESSES = ((1, 4096), (2, 4096), (0x101, 8192), (3, 60000), (0x7fffffff, 4096), (4, 60524), (5, 60524))


def signed(v):
    v &= MASK
    return v - (1 << 32) if v >> 31 else v


def rotl(v, n):
    return ((v << n) | (v >> (32 - n))) & MASK


class Thrown(Exception):
    def __init__(self, value):
        self.value = value & MASK


class State:
    def __init__(self):
        self.log = 0
        self.memory = bytearray(65536)

    def throw(self, x):
        self.log = (self.log * 31 + x) & MASK
        if x & 1:
            raise Thrown(x)
        return (x + 7) & MASK

    def note(self, x):
        self.log = rotl(self.log, 7) ^ x
        if x & 256:
            return (self.note(x ^ 256) + 1) & MASK
        return (x + 5) & MASK

    def store(self, at, value):
        struct.pack_into("<I", self.memory, at, value & MASK)

    def load(self, at):
        return struct.unpack_from("<I", self.memory, at)[0]


def throws(x, y):
    if signed(x) > signed(y):
        raise Thrown(x + y)
    return (y - x) & MASK


# A model gives the function's $a before the constant of the code after the
# handler is added.
def handler_switches(s, x, y):
    try:
        return s.throw(x) + y
    except Thrown as thrown:
        a = thrown.value ^ HANDLER
        return (a + 11, a ^ 22, a - 33, rotl(a, 4), a * 55, a, a, a)[y & 7]


def way_raises(s, x, y):
    a = y * 3
    try:
        if signed(x) > signed(y):
            a += s.throw(x ^ SLOW)
        return a + 0x1e55
    except Thrown as thrown:
        return HANDLER - thrown.value


def handler_ways(s, x, y):
    try:
        return s.throw(x) + y
    except Thrown as thrown:
        a = thrown.value ^ HANDLER
        return a + s.note(y) if y & 2 else rotl(a, 7)


def way_throws(s, x, y):
    try:
        a = throws(x, y)
        if a & 4:
            raise Thrown(a ^ SLOW)
        return a
    except Thrown as thrown:
        return thrown.value ^ HANDLER


def loop_catches(s, x, y):
    a = y
    for i in range(6):
        try:
            a = (a + s.throw((x + i) & MASK)) & MASK
        except Thrown as thrown:
            a = ((a + thrown.value) & MASK) ^ HANDLER
        a = rotl(a, 3)
    return a


def nested(s, x, y):
    try:
        try:
            return s.throw(x)
        except Thrown as thrown:
            a = thrown.value
        return a + s.throw(y)
    except Thrown as thrown:
        return thrown.value ^ HANDLER


def calls_caught(s, x, y):
    try:
        a = s.throw(x)
        return (a + s.throw(y)) * 0x1e55
    except Thrown as thrown:
        return thrown.value ^ HANDLER


def handler_raises(s, x, y):
    try:
        try:
            return s.throw(x) + y
        except Thrown as thrown:
            a = thrown.value
        a += s.throw(y)
        a += s.throw(x >> 1)
        return a ^ RETURNED
    except Thrown as thrown:
        return thrown.value ^ HANDLER


def handler_checks(s, x, y):
    try:
        return s.throw(x) + 0x1e55
    except Thrown as thrown:
        s.store(y + 5000, thrown.value ^ HANDLER)
        s.store(y + 5008, x)
        return s.load(y + 5002) + s.load(y + 5006)


def values_caught(s, x, y):
    f, w = signed(y) * 1.5, x * 0x100000001
    try:
        a = (s.throw(x) + y) & MASK
    except Thrown as thrown:
        a = thrown.value ^ HANDLER
        f += a
    return a + max(-1 << 31, min((1 << 31) - 1, int(f))) + (((w + a) & (1 << 64) - 1) >> 29)


# A function's model, its arguments, and the constants of its code in the
# order the code has them, in every mode and where the ways that call are
# laid out after the code: a handler only an exception reaches after the
# code that follows it, and so such a way; the code a handler's calls
# return to before the handler of what they throw. The handler a throw of
# the function's own jumps to is none.
CAUGHT = (AFTER, HANDLER)
FUNCTIONS = {
    "handler_switches": (handler_switches, PAIRS + ((1, 0), (3, 1), (5, 2), (7, 4), (9, 5)), (CAUGHT,), ()),
    "way_raises": (way_raises, PAIRS, (CAUGHT,), ((AFTER, SLOW),)),
    "handler_ways": (handler_ways, PAIRS, (CAUGHT,), ()),
    "way_throws": (way_throws, PAIRS, (), ()),
    "loop_catches": (loop_catches, PAIRS, (CAUGHT,), ()),
    "nested": (nested, PAIRS, (CAUGHT,), ()),
    "calls_caught": (calls_caught, PAIRS, (CAUGHT,), ()),
    "handler_raises": (handler_raises, PAIRS, ((AFTER, RETURNED, HANDLER),), ()),
    "handler_checks": (handler_checks, ADDRESSES, (CAUGHT,), ()),
    "values_caught": (values_caught, PAIRS, (CAUGHT,), ()),
}


def programs(template):
    prefix, rest = template.split(";; BEGIN_FUNCTIONS")
    body, suffix = rest.split(";; END_FUNCTIONS")
    pieces = body.split("\n  (func $")
    sources = {piece.split()[0]: "  (func $" + piece for piece in pieces[1:]}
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
        for name, (model, pairs, always, slow) in FUNCTIONS.items():
            # The functions follow the three they call.
            placed[f"f{3 + len(functions)}"] = (name, always, slow)
            functions.append(sources[name].replace("$" + name + " ", f"${name}_{width} ").replace(";; PARAMETERS", parameters).replace(";; RESULT", result))
            for x, y in pairs:
                expected = (model(state, x, y) + AFTER) & MASK
                for value in payload:
                    expected = rotl(expected, 3) ^ value
                checks.append(f"(if (i32.ne (call ${name}_{width} (i32.const {x}) (i32.const {y}) {arguments}) (i32.const {expected})) (then unreachable))\n"
                              f"(if (i32.ne (global.get $log) (i32.const {state.log})) (then unreachable))")
                count += 1
    text = prefix + "\n".join(functions) + suffix.rstrip()[:-1]
    # The second program's last call throws what nothing catches, after a few whose exceptions are caught.
    return [text + '\n(func (export "_start")\n' + "\n".join(body) + "\n))\n" for body in (checks, checks[:5] + ["(drop (call $raise (i32.const 3)))"])], placed, count


def ways(obj, placed, laid):
    obj, seen = objects.read(obj), 0
    for name, start, end in obj.functions:
        if name not in placed:
            continue
        shape, always, slow = placed[name]
        code = obj.text[start:end]
        for constants in (*always, *(slow if laid else ())):
            at = []
            for constant in constants:
                packed = struct.pack("<I", constant)
                # The code after the handlers, where it is short and
                # returns, is copied in the ways that would jump to it
                # (run_return_copies.py): the first of it is the
                # function's, before the code laid out after it.
                assert code.count(packed) == 1 or constant == AFTER and packed in code, (shape, name, hex(constant), code.count(packed))
                at.append(code.index(packed))
            assert at == sorted(at), (shape, name, [hex(constant) for constant in constants], at, code.hex())
            seen += len(at) - 1
    return seen


def main():
    vm, native, _, wat2wasm, fixture, rootfs = sys.argv[1:]
    sources, placed, count = programs(Path(fixture).read_text())
    seen = 0
    with tempfile.TemporaryDirectory(prefix="pizdos-wat-caught-ways-") as directory:
        work = Path(directory)
        modules = []
        for index, text in enumerate(sources):
            source, module = work / f"input{index}.wat", work / f"input{index}.wasm"
            source.write_text(text)
            result = subprocess.run([wat2wasm, str(source), "-o", str(module)], capture_output=True, timeout=60)
            assert result.returncode == 0, result.stderr.decode()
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
                if index == 0:
                    seen += ways(compiled, placed, mode != "strict")
            # A mode is a boot of the system of its own.
            results = system.run(vm, rootfs, [("input", modules[0], [], b""), ("uncaught", modules[1], [], b"")], env=env)
            assert results == [(0, b"", b""), (134, b"", b"")], (mode, results)
    print(f"WAT caught ways: {count} calls of functions that catch what their calls and they throw, among up to 24 live values, give what "
          f"their model gives and take their calls in its order, and an exception nothing catches ends the program, with both AOTs in "
          f"optimized/plain/strict modes; {seen} handlers, ways that call and returns of a handler's calls lie where the layout puts them")


if __name__ == "__main__":
    main()
