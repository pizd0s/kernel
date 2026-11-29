#!/usr/bin/env python3
"""Run generated Wasm programs of many data segments, which the kernel lays
out in the memory before the instance starts.

    test_data_segments.py <vm> <native-aot> <rootfs>

The segments follow one another, two meeting, then a gap: the kernel
copies those that meet as one, and the memory past them is zeros. A
segment before the end of the one before it, past the memory's initial
size, at a computed address or passive, and a start function, are
unsupported, and both compilers reject them alike.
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


def section(kind, body):
    return bytes([kind]) + leb(len(body)) + body


def constant(value):
    return b"\x41" + leb(value, True)


def equal(actual, expected):
    # An unexpected value traps; success is an ordinary process exit.
    return actual + constant(expected) + b"\x47\x04\x40\x00\x0b"


def active(at, value):
    return b"\0" + constant(at) + b"\x0b" + leb(len(value)) + value


def module(body, segments, start=False, globals_=b""):
    out = b"\0asm\1\0\0\0" + section(1, b"\1\x60\0\0") + section(3, b"\1\0") + section(5, b"\1\0\1")
    if globals_:
        out += section(6, globals_)
    out += section(7, b"\1\6_start\0\0")
    if start:
        out += section(8, b"\0")
    code = b"\0" + body + b"\x0b"
    out += section(10, b"\1" + leb(len(code)) + code)
    return out + section(11, leb(len(segments)) + b"".join(segments))


def program(count, boundary=False):
    image = bytearray(65536)
    segments = []
    at = end = 0
    for i in range(count):
        value = bytes((i + j * 11) & 255 for j in range(19))
        if boundary and i == count - 1:
            at, value = 65536, b""
        segments.append(active(at, value))
        image[at:at + len(value)] = value
        end = max(end, at + len(value)) if value else end
        at += len(value) + (5 if i % 2 else 0)
    # The data and the zeros past it, as the kernel laid them out.
    checks = b"".join(equal(constant(i) + b"\x2d\0\0", value) for i, value in enumerate(image[:end + 16]))
    return module(checks, segments)


# Modules of a data segment the kernel does not lay out, and why the
# compilers reject them.
REJECTED = [
    (module(b"", [active(0, b"x" * 19), active(10, b"y" * 4)]), b"unsupported: data segment 1 before the end of the one before it"),
    (module(b"", [active(65530, b"z" * 19)]), b"unsupported: data segment 0 past the memory's initial size"),
    (module(b"", [b"\0\x23\0\x0b\x01w"], globals_=b"\1\x7f\0\x41\0\x0b"), b"unsupported: data segment 0 at a computed address"),
    (module(b"", [b"\x01\x07passive"]), b"unsupported: passive data segment 0"),
    (module(b"", [active(0, b"x")], start=True), b"unsupported: a start function"),
]


def main():
    vm, native, rootfs = sys.argv[1:]
    env = dict(os.environ, VM_MEMORY_TAIL="strict", VM_TAIL_PROFILE="")
    runs = []
    with tempfile.TemporaryDirectory(prefix="pizdos-segments-") as directory:
        work = Path(directory)
        source, embedded, compiled = (work / name for name in ("input.wasm", "embedded.o", "native.o"))
        for count in (0, 1, 2, 3, 257):
            for boundary in (False, True) if count else (False,):
                data = program(count, boundary)
                source.write_bytes(data)
                result = subprocess.run([native, "--strict"], input=source.read_bytes(), env=env, capture_output=True, timeout=60)
                assert result.returncode == 0, result.stderr
                compiled.write_bytes(result.stdout)
                result = subprocess.run([vm, "-o", str(embedded), str(source)], env=env, capture_output=True, timeout=60)
                assert result.returncode == 0, result.stderr
                assert embedded.read_bytes() == compiled.read_bytes(), (count, boundary)
                runs.append(((count, boundary), data))
        for data, reason in REJECTED:
            source.write_bytes(data)
            host = subprocess.run([native, "--strict"], input=data, env=env, capture_output=True, timeout=60)
            target = subprocess.run([vm, "-o", str(embedded), str(source)], env=env, capture_output=True, timeout=60)
            assert host.returncode != 0 and reason in host.stderr, host.stderr
            assert target.returncode != 0 and reason in target.stderr, target.stderr
    # The programs run in one boot of the system.
    results = system.run(vm, rootfs, [("input", data, [], b"") for _, data in runs], env=env)
    for (case, _), result in zip(runs, results):
        assert result == (0, b"", b""), (case, result)
    print(f"data segments: {len(runs)} programs agree through native/Wasm AOT and execute as expected, "
          f"{len(REJECTED)} unsupported rejected alike")


if __name__ == "__main__":
    main()
