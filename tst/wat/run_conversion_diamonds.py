#!/usr/bin/env python3
"""Carry integer and saturating float results through conditional loop updates.

    run_conversion_diamonds.py <vm> <native-aot> <wazero> <wat2wasm> <fixture.wat> <rootfs>
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import system  # noqa: E402

MASK = 0xffffffff


def model(seed, selector, rounds):
    values = [seed ^ (((index + 1) * 2654435761) & MASK) for index in range(10)]
    for _ in range(rounds):
        if (selector ^ values[5]) & (1 << 24):
            values[8] = (values[5] * values[7]) & MASK
            numerator = (values[8] << 32) | values[7]
            values[5] = (numerator // (values[9] | 1)) & MASK
        else:
            values[8] = 32 - values[5].bit_length()
        if not (selector ^ values[7]) & (1 << 15):
            # Unsigned 32-bit operands and their sum are exact in f64.
            values[7] = min(MASK, values[2] + values[0])
    result = 0
    for value in values:
        result = (((result << 3) | (result >> 29)) & MASK) ^ value
    return result


def program(template):
    checks = []
    seeds = (0, 1, 17, 0x12345678, 0x7fffffff, 0x80000000, MASK,
             3041712678, 4055616904, 774553834)
    for seed in seeds:
        for selector in (0, 1, 1 << 15, 1 << 24, (1 << 15) | (1 << 24), MASK):
            for rounds in (0, 1, 2, 5, 17):
                expected = model(seed, selector, rounds)
                checks.append(f"(if (i32.ne (call $conversions (i32.const {seed}) (i32.const {selector}) "
                              f"(i32.const {rounds})) (i32.const {expected})) (then unreachable))")
    for x in (-5.0, -0.5, 0.5, 17.25, 4294967294.5, 4294967296.0):
        for y in (-7.0, 0.375, 93.25, 4294967295.75):
            for flag in (0, 1):
                a = max(0, min(MASK, int(x + 0.75))) if flag else 5
                b = max(0, min(MASK, int(y + 0.75)))
                expected = a ^ (((b << 7) | (b >> 25)) & MASK)
                checks.append(f"(if (i32.ne (call $pair (f64.const {x}) (f64.const {y}) "
                              f"(i32.const {flag})) (i32.const {expected})) (then unreachable))")
    for x in (-2147483648.5, -127.75, -0.25, 0.75, 2147483647.75):
        checks.append(f"(if (i32.ne (call $trapping (f64.const {x})) (i32.const {int(x)})) (then unreachable))")
    return template.rstrip()[:-1] + '\n(func (export "_start")\n' + "\n".join(checks) + "\n))\n", len(checks)


def main():
    vm, native, wazero, wat2wasm, fixture, rootfs = sys.argv[1:]
    text, count = program(Path(fixture).read_text())
    with tempfile.TemporaryDirectory(prefix="pizdos-wat-conversion-diamonds-") as directory:
        work = Path(directory)
        source, module, compiled, embedded = (work / name for name in ("input.wat", "input.wasm", "native.o", "embedded.o"))
        source.write_text(text)
        result = subprocess.run([wat2wasm, str(source), "-o", str(module)], capture_output=True, timeout=30)
        assert result.returncode == 0, result.stderr.decode()
        result = subprocess.run([wazero, "-interpreter", str(module)], capture_output=True, timeout=30)
        assert result.returncode == 0 and result.stdout == b"", result
        for strict in (False, True):
            env = dict(os.environ, VM_MEMORY_TAIL="strict" if strict else "optimized", VM_TAIL_PROFILE="")
            result = subprocess.run([native, *(["--strict"] if strict else [])], input=module.read_bytes(), capture_output=True, env=env, timeout=60)
            assert result.returncode == 0, (strict, result.stderr)
            compiled.write_bytes(result.stdout)
            result = subprocess.run([vm, "-o", str(embedded), str(module)], capture_output=True, env=env, timeout=60)
            assert result.returncode == 0 and embedded.read_bytes() == compiled.read_bytes(), (strict, result)
            # A mode is a boot of the system of its own.
            result = system.run(vm, rootfs, [("input", module.read_bytes(), [], b"")], env=env)[0]
            assert result == (0, b"", b""), (strict, result)
    print(f"WAT conversion diamonds: {count} mixed-width divisions, leading-zero counts and float conversions agree with Python, wazero and both AOTs")


if __name__ == "__main__":
    main()
