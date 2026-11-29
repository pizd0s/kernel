#!/usr/bin/env python3
"""Run generated Wasm programs of many data segments, which the kernel lays
out in the memory before the instance starts, and check what is dropped.

    test_data_segments.py <vm> <native-aot> <rootfs>

The active segments follow one another, two meeting, then a gap: the
kernel copies those that meet as one. Every active segment is dropped
before the instance starts, a memory.init of one copying nothing and
trapping unless empty; a passive one stays until its data.drop. A segment
before the end of the one before it, past the memory's initial size or at
a computed address is unsupported, and both compilers reject it alike.
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import system

# An access out of bounds ends its program with SIGSEGV.
SEGV = 128 + 11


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


def module(bodies, segments, start=False, globals_=b""):
    out = b"\0asm\1\0\0\0" + section(1, b"\1\x60\0\0")
    out += section(3, leb(len(bodies)) + b"\0" * len(bodies)) + section(5, b"\1\0\1")
    if globals_:
        out += section(6, globals_)
    out += section(7, b"\1\6_start\0" + leb(len(bodies) - 1))
    if start:
        out += section(8, b"\0")
    out += section(12, leb(len(segments)))
    code = [b"\0" + body + b"\x0b" for body in bodies]
    out += section(10, leb(len(code)) + b"".join(leb(len(body)) + body for body in code))
    return out + section(11, leb(len(segments)) + b"".join(segments))


def program(count, start, trap=False, boundary=False):
    image = bytearray(65536)
    segments = [b"\x01\x07passive"]
    at = end = 0
    for i in range(count):
        value = bytes((i + j * 11) & 255 for j in range(19))
        if boundary and i == count - 1:
            at, value = 65536, b""
        segments.append(active(at, value))
        image[at:at + len(value)] = value
        end = max(end, at + len(value)) if value else end
        at += len(value) + (5 if i % 2 else 0)
    segments.append(b"\x01\x04last")
    # The data and the zeros past it, as the kernel laid them out.
    checks = b"".join(equal(constant(i) + b"\x2d\0\0", value) for i, value in enumerate(image[:end + 16]))
    # Every active segment is already dropped, including the empty one at
    # the boundary. A zero-length memory.init still succeeds at source 0.
    if count:
        checks += constant(65536) + constant(0) + constant(0) + b"\xfc\x08\x01\0"
        checks += b"\xfc\x09\x01\xfc\x09\x01"
    # Passive data stays available until explicitly dropped.
    checks += constant(8192) + constant(0) + constant(7) + b"\xfc\x08\0\0"
    checks += equal(constant(8192) + b"\x28\x02\0", int.from_bytes(b"pass", "little"))
    checks += constant(8199) + constant(0) + constant(4) + b"\xfc\x08" + leb(count + 1) + b"\0"
    checks += equal(constant(8199) + b"\x28\x02\0", int.from_bytes(b"last", "little"))
    checks += b"\xfc\x09\0\xfc\x09" + leb(count + 1)
    if start:
        initializer = checks + constant(9000) + constant(91) + b"\x3a\0\0"
        entry = equal(constant(9000) + b"\x2d\0\0", 91)
        bodies = [initializer, entry]
    else:
        bodies = [checks]
    if trap:
        bodies[-1] += constant(0) + constant(0) + constant(1) + b"\xfc\x08\x01\0"
    return module(bodies, segments, start)


# Modules of a data segment the kernel does not lay out, and why the
# compilers reject them.
REJECTED = [
    (module([b""], [b"\x01\x07passive", active(0, b"x" * 19), active(10, b"y" * 4)]),
     b"unsupported: data segment 2 before the end of the one before it"),
    (module([b""], [b"\x01\x07passive", active(65530, b"z" * 19)]), b"unsupported: data segment 1 past the memory's initial size"),
    (module([b""], [b"\x01\x07passive", b"\0\x23\0\x0b\x01w"], globals_=b"\1\x7f\0\x41\0\x0b"),
     b"unsupported: data segment 1 at a computed address"),
]


def main():
    vm, native, rootfs = sys.argv[1:]
    env = dict(os.environ, VM_MEMORY_TAIL="strict", VM_TAIL_PROFILE="")
    runs = []
    with tempfile.TemporaryDirectory(prefix="pizdos-segments-") as directory:
        work = Path(directory)
        source, embedded, compiled = (work / name for name in ("input.wasm", "embedded.o", "native.o"))
        for count in (0, 1, 2, 3, 257):
            for start in (False, True):
                for boundary in (False, True):
                    for trap in ((False, True) if count else (False,)):
                        data = program(count, start, trap, boundary)
                        source.write_bytes(data)
                        result = subprocess.run([native, "--strict"], input=source.read_bytes(), env=env,
                                                capture_output=True, timeout=60)
                        assert result.returncode == 0, result.stderr
                        compiled.write_bytes(result.stdout)
                        result = subprocess.run([vm, "-o", str(embedded), str(source)], env=env,
                                                capture_output=True, timeout=60)
                        assert result.returncode == 0, result.stderr
                        assert embedded.read_bytes() == compiled.read_bytes(), (count, start, trap, boundary)
                        runs.append(((count, start, trap, boundary), data))
        for data, reason in REJECTED:
            source.write_bytes(data)
            host = subprocess.run([native, "--strict"], input=data, env=env, capture_output=True, timeout=60)
            target = subprocess.run([vm, "-o", str(embedded), str(source)], env=env, capture_output=True, timeout=60)
            assert host.returncode != 0 and reason in host.stderr, host.stderr
            assert target.returncode != 0 and reason in target.stderr, target.stderr
    # The programs run in one boot of the system.
    results = system.run(vm, rootfs, [("input", data, [], b"") for _, data in runs], env=env)
    for ((count, start, trap, boundary), _), result in zip(runs, results):
        expected = SEGV if trap else 0
        assert result[0] == expected and result[1] == b"", (count, start, trap, boundary, result)
        assert result[2] == b"", result
    print(f"data segments: {len(runs)} programs agree through native/Wasm AOT and execute as expected, "
          f"{len(REJECTED)} unsupported rejected alike")


if __name__ == "__main__":
    main()
