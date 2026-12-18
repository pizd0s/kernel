#!/usr/bin/env python3
"""Keep early call arguments live across a long stateful integer calculation.

    test_sparse_values.py <vm> <native-aot> <wazero> <rootfs>
"""
import itertools
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import system

MASK = (1 << 64) - 1


def leb(value, signed=False):
    out = bytearray()
    while True:
        byte = value & 127
        value >>= 7
        if value == 0 and (not signed or byte < 64) or signed and value == -1 and byte >= 64:
            return bytes(out + bytes([byte]))
        out.append(byte | 128)


def section(kind, data):
    return bytes([kind]) + leb(len(data)) + data


def constant(value, bits=64):
    value &= (1 << bits) - 1
    return bytes([0x41 if bits == 32 else 0x42]) + leb(value - (1 << bits) if value >= 1 << (bits - 1) else value, True)


def get(index):
    return b"\x20" + leb(index)


def program(steps, seeds, repeated=False):
    code = get(0) + b"\x24\0"
    for index in range(steps):
        factor = get(1) if repeated and index >= 32 else constant(1664525)
        term = get(2 + index % 14) if repeated else constant(index * 37 + 11)
        code += b"\x23\0" + factor + b"\x7e\x23\0" + constant(17) + b"\x88\x85"
        code += term + b"\x85\x24\0"
    code += b"\x23\0\x21\x11" + get(16) + constant(1, 32) + b"\x71\x04\x7e"
    code += get(17) + get(0) + b"\x7c\x22\x11\x24\0" + get(17) + b"\x05"
    code += get(17) + get(1) + b"\x85\x22\x11\x24\0" + get(17) + b"\x0b\x21\x11" + constant(0)
    for index in range(18):
        if index == 16:
            continue
        code += constant(33) + b"\x7e" + get(index) + b"\x85"
    entry = b""
    for seed in seeds:
        values = [((seed + index * 0x9e3779b185ebca87) ^ (index * 37)) & MASK for index in range(16)]
        state = values[0]
        for index in range(steps):
            factor = values[1] if repeated and index >= 32 else 1664525
            term = values[2 + index % 14] if repeated else index * 37 + 11
            state = ((state * factor) ^ (state >> 17) ^ term) & MASK
        for flags in (0, 1, 2, 0xffffffff):
            last = (state + values[0]) & MASK if flags & 1 else state ^ values[1]
            expected = 0
            for value in (*values, last):
                expected = ((expected * 33) ^ value) & MASK
            entry += b"".join(constant(value) for value in values) + constant(flags, 32) + b"\x10\0"
            entry += constant(expected) + b"\x52\x04\x40\0\x0b"
            entry += b"\x23\0" + constant(last) + b"\x52\x04\x40\0\x0b"
    signature = b"\x60\x11" + b"\x7e" * 16 + b"\x7f\1\x7e"
    module = b"\0asm\1\0\0\0" + section(1, b"\2" + signature + b"\x60\0\0") + section(3, b"\2\0\1")
    module += section(6, b"\1\x7e\1" + constant(0) + b"\x0b") + section(7, b"\1\6_start\0\1")
    bodies = [b"\1\1\x7e" + code + b"\x0b", b"\0" + entry + b"\x0b"]
    return module + section(10, b"\2" + b"".join(leb(len(body)) + body for body in bodies))


def overlapping_values(count, seeds):
    # Keep one group of products live, consume every other one and
    # reuse its locals. The remaining half overlaps both generations.
    # A wrong choice of stack slot corrupts the final checksum.
    code = bytearray(b"\1" + leb(count) + b"\x7e")
    expected = [91] * len(seeds)
    code += constant(91)
    for generation in range(2):
        for i in range(0, count, 1 + generation):
            factor = 13 + 2 * (i + generation * count)
            code += get(0) + constant(factor) + b"\x7e\x21" + leb(i + 1)
        for i in range(0, count, 2 - generation):
            factor = 13 + 2 * (i + (count if generation and i % 2 == 0 else 0))
            code += constant(5) + b"\x89" + get(i + 1) + b"\x85"
            for j, seed in enumerate(seeds):
                x = expected[j]
                expected[j] = (((x << 5) | (x >> 59)) ^ (seed * factor)) & MASK
    code += b"\x0b"
    entry = bytearray(b"\0")
    for seed, value in zip(seeds, expected):
        entry += constant(seed) + b"\x10\0" + constant(value) + b"\x52\x04\x40\0\x0b"
    entry += b"\x0b"
    module = b"\0asm\1\0\0\0" + section(1, b"\2\x60\1\x7e\1\x7e\x60\0\0") + section(3, b"\2\0\1")
    module += section(7, b"\1\x06_start\0\1")
    return module + section(10, b"\2" + leb(len(code)) + code + leb(len(entry)) + entry)


def main():
    vm, native, wazero, rootfs = sys.argv[1:]
    batches = {False: [], True: []}
    with tempfile.TemporaryDirectory(prefix="pizdos-sparse-values-") as directory:
        work = Path(directory)
        source, compiled, embedded = [work / name for name in ("input.wasm", "native.o", "embedded.o")]
        # Small and large calculations keep the same early arguments
        # live through both dense and sparse register sets.
        cases = [(steps, (0, 1, MASK), False) for steps in (0, 7, 127, 256, 511, 8193, 16385)]
        # In the caller, 1024 calls with 17 arguments put a list of
        # operand IDs across the boundary of a 64 KiB pool page.
        cases.append((3, range(256), False))
        # Rotating the other parameters before the first use of the
        # multiplier forces a split. Its 16385 multiplies put the
        # remaining use positions across a 64 KiB page.
        cases.append((32 + 16385, (1, MASK), True))
        # Exercise overlapping groups just below and above the
        # threshold for large frames, then across several pages.
        regular = ((n, repeated, program(n, seeds, repeated)) for n, seeds, repeated in cases)
        overlapping = ((n, "overlap", overlapping_values(n, (1, 0x123456789abcdef0, MASK))) for n in (98, 99, 259, 2048, 8193))
        for steps, repeated, data in itertools.chain(regular, overlapping):
            source.write_bytes(data)
            result = subprocess.run([wazero, "-interpreter", str(source)], capture_output=True, timeout=60)
            assert result.returncode == 0 and result.stdout == b"", (steps, result)
            for strict in (False, True):
                env = dict(os.environ, VM_MEMORY_TAIL="strict" if strict else "optimized", VM_TAIL_PROFILE="")
                result = subprocess.run([native, *(["--strict"] if strict else [])], input=data, capture_output=True, env=env, timeout=180)
                assert result.returncode == 0, (steps, result.stderr)
                compiled.write_bytes(result.stdout)
                result = subprocess.run([vm, "-o", str(embedded), str(source)], capture_output=True, env=env, timeout=180)
                assert result.returncode == 0 and embedded.read_bytes() == compiled.read_bytes(), (steps, result)
                batches[strict].append(((steps, repeated, strict), source.read_bytes()))
    # Each mode's programs run in one boot of the system.
    for strict, runs in batches.items():
        env = dict(os.environ, VM_MEMORY_TAIL="strict" if strict else "optimized", VM_TAIL_PROFILE="")
        results = system.run(vm, rootfs, [("input", data, [], b"") for _, data in runs], env=env)
        for label, result in zip((label for label, _ in runs), results):
            assert result == (0, b"", b""), (label, result)
    print("sparse values: early arguments and overlapping lifetimes of up to 8193 products agree with a model, wazero and both AOTs")


if __name__ == "__main__":
    main()
