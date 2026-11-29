#!/usr/bin/env python3
"""Large global initializers must finish, in order, before _start runs.

    test_initializers.py <vm> <native-aot> <wazero> <rootfs>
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


def integer(value, wide=False):
    bits = 64 if wide else 32
    value &= (1 << bits) - 1
    if value >= 1 << (bits - 1):
        value -= 1 << bits
    return bytes([0x42 if wide else 0x41]) + leb(value, True)


def program(count):
    globals, checks = [], b""
    for index in range(count):
        typ = index % 4
        value = (index * 0x9e3779b9 + 7) & 0xffffffff
        code = b"\x23" + leb(index)
        if typ == 0:
            init = integer(value)
            code += integer(value) + b"\x47"
        elif typ == 1:
            value = (value << 32) | (value ^ 0xfeedbeef)
            init = integer(value, True)
            code += integer(value, True) + b"\x52"
        elif typ == 2:
            init = b"\x43" + struct.pack("<I", value)
            code += b"\xbc" + integer(value) + b"\x47"
        else:
            value = (value << 32) | (value ^ 0x12345678)
            init = b"\x44" + struct.pack("<Q", value)
            code += b"\xbd" + integer(value, True) + b"\x52"
        globals.append(bytes([(0x7f, 0x7e, 0x7d, 0x7c)[typ], 1]) + init + b"\x0b")
        checks += code + b"\x04\x40\0\x0b"
    module = b"\0asm\1\0\0\0" + section(1, b"\1\x60\0\0") + section(3, b"\1\0")
    module += section(6, leb(count) + b"".join(globals))
    module += section(7, b"\1\6_start\0\0")
    body = b"\0" + checks + b"\x0b"
    return module + section(10, b"\1" + leb(len(body)) + body)


def main():
    vm, native, wazero, rootfs = sys.argv[1:]
    checked = 0
    with tempfile.TemporaryDirectory(prefix="pizdos-initializers-") as directory:
        work = Path(directory)
        source, compiled, embedded = [work / name for name in ("input.wasm", "native.o", "embedded.o")]
        batches = {False: [], True: []}
        for count in (1, 129, 1025):
            data = program(count)
            source.write_bytes(data)
            result = subprocess.run([wazero, "-interpreter", str(source)], capture_output=True, timeout=30)
            assert result.returncode == 0 and result.stdout == b"", (count, result)
            for strict in (False, True):
                env = dict(os.environ, VM_MEMORY_TAIL="strict" if strict else "optimized", VM_TAIL_PROFILE="")
                result = subprocess.run([native, *(["--strict"] if strict else [])], input=data, capture_output=True, env=env, timeout=60)
                assert result.returncode == 0, (count, strict, result.stderr)
                compiled.write_bytes(result.stdout)
                result = subprocess.run([vm, "-o", str(embedded), str(source)], capture_output=True, env=env, timeout=60)
                assert result.returncode == 0 and embedded.read_bytes() == compiled.read_bytes(), (count, strict, result)
                batches[strict].append((count, data))
        # Each mode's programs run in one boot of the system.
        for strict, runs in batches.items():
            env = dict(os.environ, VM_MEMORY_TAIL="strict" if strict else "optimized", VM_TAIL_PROFILE="")
            results = system.run(vm, rootfs, [("input", data, [], b"") for _, data in runs], env=env)
            for (count, _), result in zip(runs, results):
                assert result == (0, b"", b""), (count, strict, result)
                checked += 1
    print(f"initializers: {checked} large numeric global tables initialize before _start, agreeing with wazero and both AOTs")


if __name__ == "__main__":
    main()
