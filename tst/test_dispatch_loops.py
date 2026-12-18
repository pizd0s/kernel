#!/usr/bin/env python3
"""Run state machines with many paths returning to one dispatch table.

    test_dispatch_loops.py <vm> <native-aot> <wazero> <rootfs>
"""
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import objects
import system

MASK = (1 << 32) - 1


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


def constant(value):
    value &= MASK
    return b"\x41" + leb(value - (1 << 32) if value >= 1 << 31 else value, True)


def get(index):
    return b"\x20" + leb(index)


def program(count, mask, constant_steps):
    # Each case independently tests its remaining iterations. Its back
    # edge carries the next key to the same dispatch, with no shared latch.
    code = get(1) + b"\x45\x04\x40\x23\0\x0f\x0b"
    code += b"\x02\x40\x03\x40" + b"\x02\x40" * count
    if count == 2:
        code += get(0) + b"\x0d\1\x0c\0"
    else:
        code += get(0) + (constant(mask) + b"\x71" if mask is not None else b"") + b"\x0e" + leb(count) + b"".join(leb(i) for i in range(count)) + leb(count - 1)
    for index in range(count):
        depth = count - index - 1
        code += b"\x0b\x23\0" + constant(index + 1) + b"\x6a\x24\0"
        next_key = constant((index + 1) % count) if constant_steps else get(0) + get(2) + constant(index + 3) + b"\x6c\x6a" + constant(count + 7) + b"\x73"
        code += next_key + b"\x21\0"
        code += get(1) + constant(1) + b"\x6b\x22\1\x0d" + leb(depth)
        code += b"\x0c" + leb(depth + 1)
    code += b"\x0b\x0b\x23\0"
    entry, checks = bytearray(), 0
    for key in (0, 1, count - 1, count, MASK):
        for seed in (0, 1, 17, 0x80000000, MASK):
            for rounds in (0, 1, 2, 17, 65):
                result, current = 0, key
                for _ in range(rounds):
                    index = min(current & mask if mask is not None else current, count - 1)
                    result = (result + index + 1) & MASK
                    current = (index + 1) % count if constant_steps else (((current + seed * (index + 3)) & MASK) ^ (count + 7)) & MASK
                entry += constant(0) + b"\x24\0" + constant(key) + constant(rounds) + constant(seed) + b"\x10\0"
                entry += constant(result) + b"\x47\x04\x40\0\x0b"
                checks += 1
    module = b"\0asm\1\0\0\0" + section(1, b"\2\x60\3\x7f\x7f\x7f\1\x7f\x60\0\0")
    module += section(3, b"\2\0\1") + section(6, b"\1\x7f\1" + constant(0) + b"\x0b")
    module += section(7, b"\1\6_start\0\1")
    bodies = [b"\0" + body + b"\x0b" for body in (code, bytes(entry))]
    return module + section(10, b"\2" + b"".join(leb(len(body)) + body for body in bodies)), checks


def main():
    vm, native, wazero, rootfs = sys.argv[1:]
    checked = 0
    with tempfile.TemporaryDirectory(prefix="pizdos-dispatch-loops-") as directory:
        work = Path(directory)
        source, compiled, embedded = [work / name for name in ("input.wasm", "native.o", "embedded.o")]
        batches = {False: [], True: []}
        cases = [(count, mask, steps) for count in (2, 17, 33)
                 for mask in (None, count - 2) for steps in (False, True) if mask != 0]
        # The unmasked key stays live after the dispatch. The first
        # table covers an entire byte. Shorter ones need a default.
        cases.extend([(257, 255, False), (33, 255, False), (17, 65535, False), (9, 255, False), (9, 65535, False)])
        for count, mask, constant_steps in cases:
            data, checks = program(count, mask, constant_steps)
            source.write_bytes(data)
            result = subprocess.run([wazero, "-interpreter", str(source)], capture_output=True, timeout=60)
            assert result.returncode == 0 and result.stdout == b"", result
            for strict in (False, True):
                env = dict(os.environ, VM_MEMORY_TAIL="strict" if strict else "optimized", VM_TAIL_PROFILE="")
                result = subprocess.run([native, *(["--strict"] if strict else [])], input=data, capture_output=True, env=env, timeout=60)
                assert result.returncode == 0, result.stderr
                compiled.write_bytes(result.stdout)
                if mask in (255, 65535):
                    obj = objects.read(compiled)
                    code = next(obj.text[a:b] for name, a, b in obj.functions if name == "f0")
                    if count == 9:
                        # Small dispatches can still copy the key with MOVZX.
                        opcode = b"\xb6" if mask == 255 else b"\xb7"
                        assert re.search(b"\x0f" + opcode + rb"[\xc0-\xff]", code), (count, mask, strict)
                    else:
                        # Each handler jumps through the same table with
                        # ADD reg, [table + index*8] followed by JMP reg.
                        jumps = re.findall(rb"[\x48-\x4f]\x03.[\xc0-\xff]\x41?\xff[\xe0-\xe7]", code, re.S)
                        assert len(jumps) >= count, (count, mask, strict, len(jumps))
                result = subprocess.run([vm, "-o", str(embedded), str(source)], capture_output=True, env=env, timeout=60)
                assert result.returncode == 0 and embedded.read_bytes() == compiled.read_bytes(), result
                batches[strict].append((count, data))
            checked += checks
        # Each mode's programs run in one boot of the system.
        for strict, runs in batches.items():
            env = dict(os.environ, VM_MEMORY_TAIL="strict" if strict else "optimized", VM_TAIL_PROFILE="")
            results = system.run(vm, rootfs, [("input", data, [], b"") for _, data in runs], env=env)
            for (count, _), result in zip(runs, results):
                assert result == (0, b"", b""), (count, result)
    print(f"dispatch loops: {checked} shared-dispatch state machines agree with the sequential model, wazero and both AOTs")


if __name__ == "__main__":
    main()
