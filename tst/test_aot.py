#!/usr/bin/env python3
"""The compiler, a program of the system, matches the kernel's.

    test_aot.py <aot.wasm> <vm> <fixture.wasm> <rootfs>

vm -o compiles with the compiler the kernel runs as a process of its own.
The same aot.wasm, an executable of the batch, compiles the same inputs in
the system, all of them one batch of a boot (tst/system.py), and refuses
what is no module, as vm -o does.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import system


def main():
    aot, vm, fixture, rootfs = sys.argv[1:]
    env = dict(os.environ, VM_MEMORY_TAIL="optimized", VM_TAIL_PROFILE="")
    empty = b"\0asm\1\0\0\0"
    malformed = [b"", b"bad!\1\0\0\0", b"\0asm\1\0\0\0\1\1\x80"]

    with tempfile.TemporaryDirectory(prefix="aot-") as directory:
        directory = Path(directory)
        source, output = directory / "input.wasm", directory / "output.o"
        references = {}
        # What vm compiles of the fixture is the fixture with libc.wasm's
        # functions it imports linked into it, which the compiler in the
        # system gets as its input.
        subprocess.run([vm, "link", "-o", str(source), fixture], env=env, capture_output=True, check=True)
        sources = {
            "empty": empty,
            # A malformed optional name subsection must not reject the module.
            "optional-names": empty + b"\0\x0b\x04name\x01\x04\x01\0\x01\xff",
            "fixture": source.read_bytes(),
            "aot": Path(aot).read_bytes(),
        }

        for name, data in sources.items():
            source.write_bytes(data)
            subprocess.run([vm, "-o", str(output), str(source)], env=env, capture_output=True, check=True)
            references[name] = output.read_bytes()

        for data in malformed:
            source.write_bytes(data)
            result = subprocess.run([vm, "-o", str(output), str(source)], env=env, capture_output=True)
            assert result.returncode == 1 and b"aot exited with code 134: " in result.stderr, (data, result)

    program = Path(aot).read_bytes()
    cases = [([], data) for data in sources.values()]
    cases += [([], data) for data in malformed]
    three_pass = 'aot 1 "$@" < stdin > p1 && aot 2 "$@" < stdin 3< p1 > bd 4> p2 && aot 3 "$@" < bd 3< p1 4< p2 5< stdin'
    results = system.run(vm, rootfs, [("aot", program, flags, data) for flags, data in cases],
                         env=env, by=["sh", "-c", three_pass])

    for name, (status, out, err) in zip(sources, results):
        assert status == 0 and out == references[name], f"aot in the system differs for {name}: {status} {err[-500:]!r}"
        print(f"aot in the system: {name} -> {len(out)} bytes, identical")

    for data, (status, out, err) in zip(malformed, results[len(sources):]):
        assert status == 134 and out == b"" and err, (data, status, out, err)

    print(f"aot in the system and vm -o: {len(malformed)} malformed modules refused")


if __name__ == "__main__":
    main()
