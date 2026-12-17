#!/usr/bin/env python3
"""Check default labels and shared value-carrying branches in tables.

    test_table_defaults.py <vm> <native-aot> <wazero> <rootfs>
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import system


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


def integer(value):
    value &= 0xffffffff
    return b"\x41" + leb(value - (1 << 32) if value >= 1 << 31 else value, True)


def check(value, expected):
    return value + integer(expected) + b"\x47\x04\x40\0\x0b"


def program():
    functions, entry, checks = [], bytearray(), 0
    for target in ("block", "outer", "return"):
        for entries in (0, 1, 3, 4, 129):
            # Every index goes to the default label. The index remains a
            # function parameter so constant folding cannot choose an edge.
            depth = 1 if target == "outer" else 0
            code = integer(4096) + b"\x20\1\x36\2\0"
            if target != "return":
                code += b"\x02\x7f"
            if target == "outer":
                code += b"\x02\x40"
            code += b"\x20\1" + integer(17) + b"\x6a\x20\0\x0e"
            code += leb(entries) + leb(depth) * (entries + 1) + b"\0"
            if target == "outer":
                code += b"\x0b\0"
            if target != "return":
                code += b"\x0b" + integer(0x5a5a5a5a) + b"\x73"
            index = len(functions)
            functions.append(b"\0" + code + b"\x0b")
            for selector in (0, 1, 2, 3, 4, 127, 128, 129, 0x7fffffff, 0x80000000, 0xffffffff):
                for seed in (0, 1, 0x7fffffff, 0x80000000, 0xffffffff, 0x12345678):
                    expected = (seed + 17) & 0xffffffff
                    if target != "return":
                        expected ^= 0x5a5a5a5a
                    entry += check(integer(selector) + integer(seed) + b"\x10" + leb(index), expected)
                    entry += check(integer(4096) + b"\x28\2\0", seed)
                    checks += 1
    # Many entries from the same source reach the address join directly.
    # The other entries change the low bit before reaching that join.
    count = 4097
    targets = bytes(0 if i % 7 == 2 else 1 for i in range(count)) + b"\0"
    code = b"\0\x02\x7f\x02\x7f\x20\1\x20\0\x0e" + leb(count) + targets
    code += b"\x0b" + integer(1) + b"\x73\x0b"
    index = len(functions)
    functions.append(code + b"\x2d\0\0\x0b")
    # Use the same join for a condition. The selector can reach
    # either arm even though most table entries have the same target.
    functions.append(code + b"\x04\x7f" + integer(37) + b"\x05" + integer(53) + b"\x0b\x0b")
    entry += integer(4096) + integer(0xd325) + b"\x36\2\0"
    for selector in (0, 1, 2, 9, count - 1, count, 0xffffffff):
        for byte in (0, 1):
            flip = selector >= count or selector % 7 == 2
            expected = (0x25, 0xd3)[byte ^ flip]
            entry += check(integer(selector) + integer(4096 + byte) + b"\x10" + leb(index), expected)
            entry += check(integer(selector) + integer(byte) + b"\x10" + leb(index + 1), 37 if byte ^ flip else 53)
            checks += 2
    # Two tables enter overlapping sets of result blocks. The first
    # two labels only forward their arguments. Different paths can
    # reach the same result block with different values.
    for count in (14, 15, 16, 65):
        odd = [0, 1, 3, 4] * (count // 4 + 1)
        even = [0, 2, 4, 3] * (count // 4 + 1)
        odd, even = odd[:count] + [1], even[:count] + [3]
        code = b"\x02\x7f" * 5
        # The if adds one to the first table's label depths.
        code += b"\x20\1" + integer(1) + b"\x71\x04\x40"
        code += b"\x20\1" + integer(19) + b"\x6a\x20\0\x0e" + leb(count) + bytes(x + 1 for x in odd) + b"\x0b"
        code += b"\x20\1" + integer(3) + b"\x6b\x20\0\x0e" + leb(count) + bytes(even)
        code += b"\x0b\x0c\0\x0b\x0c\0\x0b" + integer(7) + b"\x6a\x0c\1\x0b" + integer(0x5a5a5a5a) + b"\x73\x0b"
        index = len(functions)
        functions.append(b"\0" + code + b"\x0b")
        for selector in (*range(count + 1), 0x80000000, 0xffffffff):
            for seed in (0, 1, 0x7fffffff, 0x80000000, 0xffffffff):
                case = (odd if seed & 1 else even)[min(selector, count)]
                expected = seed + (19 if seed & 1 else -3)
                if case <= 2:
                    expected += 7
                elif case == 3:
                    expected ^= 0x5a5a5a5a
                entry += check(integer(selector) + integer(seed) + b"\x10" + leb(index), expected)
                checks += 1
    # Two result blocks have thirteen parameters. On the outer
    # block some are identical across the incoming edges, others
    # are unused. Keep the remaining arguments in order when both
    # kinds of parameter are removed from repeated table targets.
    lanes = 13
    targets = [i % 3 == 1 for i in range(41)] + [True]
    code = b"\1" + leb(lanes) + b"\x7f\x02\2\x02\2"
    for outer in (True, False):
        for i in range(lanes):
            code += b"\x20\1"
            if i % 4:
                code += integer(i * 31 + outer) + b"\x6a"
        if outer:
            code += b"\x20\0\x0e" + leb(len(targets) - 1) + bytes(targets) + b"\x0b" + b"\x1a" * lanes
    code += b"\x0b"
    for i in reversed(range(lanes)):
        code += b"\x21" + leb(2 + i)
    code += integer(0)
    for i in range(lanes):
        if i % 4 != 3:
            code += integer(33) + b"\x6c\x20" + leb(2 + i) + b"\x73"
    index = len(functions)
    functions.append(code + b"\x0b")
    for selector in (*range(len(targets) + 1), 0xffffffff):
        outer = targets[min(selector, len(targets) - 1)]
        for seed in (0, 0x7fffffff, 0xffffffff):
            expected = 0
            for i in range(lanes):
                if i % 4 != 3:
                    expected = ((expected * 33) ^ (seed + (i * 31 + outer if i % 4 else 0))) & 0xffffffff
            entry += check(integer(selector) + integer(seed) + b"\x10" + leb(index), expected)
            checks += 1
    functions.append(b"\0" + bytes(entry) + b"\x0b")
    types = b"\3\x60\2\x7f\x7f\1\x7f\x60\0\0\x60\0" + leb(lanes) + b"\x7f" * lanes
    module = b"\0asm\1\0\0\0" + section(1, types)
    module += section(3, leb(len(functions)) + b"\0" * (len(functions) - 1) + b"\1")
    module += section(5, b"\1\1\1\1") + section(7, b"\1\6_start\0" + leb(len(functions) - 1))
    return module + section(10, leb(len(functions)) + b"".join(leb(len(body)) + body for body in functions)), checks


def main():
    vm, native, wazero, rootfs = sys.argv[1:]
    batches = {False: [], True: []}
    data, checks = program()
    with tempfile.TemporaryDirectory(prefix="pizdos-table-defaults-") as directory:
        work = Path(directory)
        source, compiled, embedded = [work / name for name in ("input.wasm", "native.o", "embedded.o")]
        source.write_bytes(data)
        result = subprocess.run([wazero, "-interpreter", str(source)], capture_output=True, timeout=30)
        assert result.returncode == 0 and result.stdout == b"", result
        for strict in (False, True):
            env = dict(os.environ, VM_MEMORY_TAIL="strict" if strict else "optimized", VM_TAIL_PROFILE="")
            result = subprocess.run([native, *(["--strict"] if strict else [])], input=data, capture_output=True, env=env, timeout=60)
            assert result.returncode == 0, result.stderr
            compiled.write_bytes(result.stdout)
            result = subprocess.run([vm, "-o", str(embedded), str(source)], capture_output=True, env=env, timeout=60)
            assert result.returncode == 0 and embedded.read_bytes() == compiled.read_bytes(), result
            batches[strict].append(((strict), source.read_bytes()))
    # Each mode's programs run in one boot of the system.
    for strict, runs in batches.items():
        env = dict(os.environ, VM_MEMORY_TAIL="strict" if strict else "optimized", VM_TAIL_PROFILE="")
        results = system.run(vm, rootfs, [("input", data, [], b"") for _, data in runs], env=env)
        for label, result in zip((label for label, _ in runs), results):
            assert result == (0, b"", b""), (label, result)
    print(f"table defaults: {checks} checks of empty, repeated and overlapping tables preserve branch values and memory with wazero and both AOTs")


if __name__ == "__main__":
    main()
