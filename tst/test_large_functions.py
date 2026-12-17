#!/usr/bin/env python3
"""Compile and run large checksums, wide calls and loops with many branches or constants.

    test_large_functions.py <vm> <native-aot> <rootfs>

Python computes the expected results independently. Both compiler builds
must emit identical objects, and the programs, run in the system, must
produce those results.
"""
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

import system


def leb(value, signed=False):
    result = bytearray()
    while True:
        byte = value & 127
        value >>= 7
        if value == 0 and (not signed or byte < 64) or signed and value == -1 and byte >= 64:
            return bytes(result + bytes([byte]))
        result.append(byte | 128)


def section(kind, body):
    return bytes([kind]) + leb(len(body)) + body


# kind: Wasm type, memory load, add, not-equal, alignment, integer width.
KINDS = {
    "i32": (0x7f, 0x28, 0x6a, 0x47, 2, 32),
    "i64": (0x7e, 0x29, 0x7c, 0x52, 3, 64),
    "f32": (0x7d, 0x2a, 0x92, 0x5c, 2, 0),
    "f64": (0x7c, 0x2b, 0xa0, 0x62, 3, 0),
}
FORMATS = {"i32": "I", "i64": "Q", "f32": "f", "f64": "d"}


def constant(kind, value):
    width = KINDS[kind][5]
    if width:
        value &= (1 << width) - 1
        if value >= 1 << (width - 1):
            value -= 1 << width
        return bytes([0x41 if width == 32 else 0x42]) + leb(value, True)
    return bytes([0x43 if kind == "f32" else 0x44]) + struct.pack("<" + FORMATS[kind], value)


def value(kind, index):
    width = KINDS[kind][5]
    if width:
        return ((index * 0x9e3779b185ebca87) ^ (index * 37 + 19)) & ((1 << width) - 1)
    # Quarter integers have exact sums here, for both floating-point types.
    return ((index * 13) % 61 - 30) / 4


def module(parameters, result, calculate, entry, image=b"", extra_locals=0):
    types = b"\2\x60" + leb(len(parameters)) + bytes(parameters) + b"\1" + bytes([result]) + b"\x60\0\0"
    out = b"\0asm\1\0\0\0" + section(1, types) + section(3, b"\2\0\1")
    if image:
        out += section(5, b"\1\0" + leb((2048 + len(image) + 65535) // 65536))
    out += section(7, b"\1\6_start\0\1")
    locals_ = b"\1" + leb(extra_locals) + b"\x7e" if extra_locals else b"\0"
    bodies = [locals_ + calculate + b"\x0b", b"\0" + entry + b"\x0b"]
    out += section(10, b"\2" + b"".join(leb(len(code)) + code for code in bodies))
    if image:
        out += section(11, b"\1\0" + constant("i32", 2048) + b"\x0b" + leb(len(image)) + image)
    return out


def checksum(kind, count):
    typ, load, add, unequal, alignment, _ = KINDS[kind]
    values = [value(kind, i) for i in range(count + 1)]
    image = struct.pack("<" + FORMATS[kind] * len(values), *values)
    calculate = b"".join(b"\x20\0" + bytes([load, alignment]) + leb(i << alignment)
                         + (bytes([add]) if i else b"") for i in range(count))
    entry = b""
    for begin in (0, 1):
        expected = sum(values[begin:begin + count])
        entry += constant("i32", 2048 + (begin << alignment)) + b"\x10\0" + constant(kind, expected)
        entry += bytes([unequal]) + b"\x04\x40\0\x0b"
    return module([0x7f], typ, calculate, entry, image)


def wide_call(count):
    parameters, arguments, operations = [], [], [constant("i64", 0)]
    expected = 0
    for index in range(count):
        kind = tuple(KINDS)[index % 4]
        v = value(kind, index)
        bits = int.from_bytes(struct.pack("<" + FORMATS[kind], v), "little")
        expected = ((expected * 33) ^ bits) & ((1 << 64) - 1)
        parameters.append(KINDS[kind][0])
        arguments.append(constant(kind, v))
        operations.append(constant("i64", 33) + b"\x7e\x20" + leb(index))
        if kind == "i32":
            operations.append(b"\xad")
        elif kind == "f32":
            operations.append(b"\xbc\xad")
        elif kind == "f64":
            operations.append(b"\xbd")
        operations.append(b"\x85")
    entry = b"".join(arguments) + b"\x10\0" + constant("i64", expected) + b"\x52\x04\x40\0\x0b"
    return module(parameters, 0x7e, b"".join(operations), entry)


def constant_loop(count):
    # The unmodified seed loses its loop phi. All later constant IDs
    # move, including constants with identical i64 and f64 bits.
    code = bytearray(b"\x03\x40\x20\2\x20\0\x85")
    special = (0, 1 << 63, 0x7ff8000000000123, (1 << 64) - 1)
    terms = list(special) + [value("i64", i) for i in range(count)]
    for bits in terms:
        # The last expression folds to a constant already in the index.
        for term in (constant("i64", bits), b"\x44" + struct.pack("<Q", bits) + b"\xbd",
                     constant("i64", bits - 1) + constant("i64", 1) + b"\x7c"):
            code += constant("i64", 7) + b"\x89" + term + b"\x85"
    code += b"\x21\2\x20\1\x41\1\x6b\x22\1\x0d\0\x0b"
    # The address is near the end of the SSA value table.
    code += b"\x20\2\x20\2\xa7" + constant("i32", 255) + b"\x71\x31\0" + leb(2048) + b"\x7c"
    entry = bytearray()
    for seed in special:
        for rounds in (1, 2, 5):
            expected = 0
            for _ in range(rounds):
                expected ^= seed
                for bits in terms:
                    for _ in range(3):
                        expected = (((expected << 7) | (expected >> 57)) ^ bits) & ((1 << 64) - 1)
            expected += expected & 255
            entry += constant("i64", seed) + constant("i32", rounds) + b"\x10\0"
            entry += constant("i64", expected) + b"\x52\x04\x40\0\x0b"
    return module([0x7e, 0x7f], 0x7e, code, entry, bytes(range(256)), extra_locals=1)


def wide_loop(count, extra_locals=0):
    # Every arm defines a distinct value for the same join. Keep the
    # selector and both operands live across the loop's back edge.
    code = bytearray(b"\x03\x7e\x02\x7e" + b"\x02\x40" * count)
    code += b"\x20\0\x0e" + leb(count) + b"".join(leb(i) for i in range(count)) + leb(count - 1)
    for i in range(count):
        code += b"\x0b\x20\1" + constant("i64", 17 + 2 * i) + b"\x7e"
        if extra_locals:
            # Touch a different local in each arm. The last local starts
            # at zero and carries the sum through the join and back edge.
            saved = leb(4 + i * 367 % (extra_locals - 1))
            last = leb(3 + extra_locals)
            code += b"\x21" + saved + b"\x20" + saved + b"\x20" + last + b"\x7c\x22" + last
        code += b"\x20\2\x85"
        code += constant("i64", 101 + 13 * i) + b"\x7c\x0c" + leb(count - 1 - i)
    code += b"\x0b\x21\1\x20\0" + constant("i32", 37) + b"\x6a\x21\0"
    code += b"\x20\3\x41\1\x6b\x22\3\x0d\0\x20\1\x0b"
    entry = bytearray()
    for key in (0, 1, 127, count // 2, count - 2, count - 1, count, 0xffffffff):
        x, y = 0x7fffffffffffffff, 0xfedcba9876543210
        entry += constant("i32", key) + constant("i64", x) + constant("i64", y) + constant("i32", 5) + b"\x10\0"
        total = 0
        for _ in range(5):
            arm = min(key, count - 1)
            product = x * (17 + 2 * arm)
            if extra_locals:
                total = (total + product) & ((1 << 64) - 1)
                product = total
            x = ((product ^ y) + 101 + 13 * arm) & ((1 << 64) - 1)
            key = (key + 37) & 0xffffffff
        entry += constant("i64", x) + b"\x52\x04\x40\0\x0b"
    return module([0x7f, 0x7e, 0x7e, 0x7f], 0x7e, code, entry, extra_locals=extra_locals)


def main():
    vm, native, rootfs = sys.argv[1:]
    checked = 0
    with tempfile.TemporaryDirectory(prefix="pizdos-large-functions-") as directory:
        work = Path(directory)
        cases = [(kind, count) for count in (16383, 16385, 32769) for kind in KINDS]
        cases += [("mixed-call", count) for count in (28, 31, 32, 33, 64, 96, 1000)]
        cases.append(("wide-loop", 40960))
        cases.append(("constant-loop", 4099))
        cases += [("wide-locals", count) for count in (4092, 49996)]
        batches = {False: [], True: []}
        for name, count in cases:
            if name == "wide-loop":
                data = wide_loop(count)
            elif name == "constant-loop":
                data = constant_loop(count)
            elif name == "wide-locals":
                data = wide_loop(1024, count)
            elif name == "mixed-call":
                data = wide_call(count)
            else:
                data = checksum(name, count)
            source = work / "input.wasm"
            source.write_bytes(data)
            for strict in (False, True):
                env = dict(os.environ, VM_MEMORY_TAIL="strict" if strict else "optimized", VM_TAIL_PROFILE="")
                compiled, embedded = work / "native.o", work / "embedded.o"
                result = subprocess.run([native, *(["--strict"] if strict else [])], input=data,
                                        capture_output=True, env=env, timeout=180)
                assert result.returncode == 0, (name, count, strict, result.stderr)
                compiled.write_bytes(result.stdout)
                result = subprocess.run([vm, "-o", str(embedded), str(source)], capture_output=True, env=env, timeout=180)
                assert result.returncode == 0, (name, count, strict, result.stderr)
                assert compiled.read_bytes() == embedded.read_bytes(), (name, count, strict)
                batches[strict].append(((name, count), data))
        # Each mode's programs run in one boot of the system.
        for strict, runs in batches.items():
            env = dict(os.environ, VM_MEMORY_TAIL="strict" if strict else "optimized", VM_TAIL_PROFILE="")
            results = system.run(vm, rootfs, [("input", data, [], b"") for _, data in runs], env=env)
            for ((name, count), _), result in zip(runs, results):
                assert result == (0, b"", b""), (name, count, strict, result)
                checked += 1
    print(f"large functions: {checked} checksum, call and loop programs agree with independent results and both AOTs")


if __name__ == "__main__":
    main()
