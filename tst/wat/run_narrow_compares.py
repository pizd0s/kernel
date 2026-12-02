#!/usr/bin/env python3
"""Check loads compared with constants and tested with masks in memory.

    run_narrow_compares.py <vm> <native-aot> <wazero> <wat2wasm> <fixture.wat> <rootfs>

A load used once, by a comparison with a constant, is the comparison's
operand in memory: a load of fewer bytes than its value compares its own
bytes with a constant they hold, zero-extended ones as unsigned bytes, for
a signed condition too, both being nonnegative, and sign-extended ones as
the signed bytes they are. A load tested with a mask, for a branch, a
select or an eqz, is tested in memory, at the one byte that holds the mask
where one does; the bits past a sign-extended load's bytes are its sign.
Every load of both types, at every width and extension, compared by every
condition with constants on both sides of each width's range, either way
round, compared with zero and tested with masks of every byte, on values at
the edges of every width, in a branch, a select and a value, gives what
wazero gives, in the native and the kernel's compiler, strict and
optimized.
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import system  # noqa: E402

VALUES = (0, 1, 0x7f, 0x80, 0x81, 0xfe, 0xff, 0x100, 0x17f, 0x7fff, 0x8000, 0x8001, 0xfffe, 0xffff, 0x10000, 0x7fffffff,
          0x80000000, 0x80000001, 0xfffffffe, 0xffffffff, 0x100000000, 0x7fffffffffffffff, 0x8000000000000000,
          0xffffffffffffffff, 0x123456789abcdef0)
# Loads of each type: the instruction, its bytes, whether it sign-extends.
LOADS = {
    32: (("i32.load8_u", 1, False), ("i32.load8_s", 1, True), ("i32.load16_u", 2, False), ("i32.load16_s", 2, True),
         ("i32.load", 4, False)),
    64: (("i64.load8_u", 1, False), ("i64.load8_s", 1, True), ("i64.load16_u", 2, False), ("i64.load16_s", 2, True),
         ("i64.load32_u", 4, False), ("i64.load32_s", 4, True), ("i64.load", 8, False)),
}
EDGES = (0, 1, 0x7f, 0x80, 0xfe, 0xff, 0x100, 0x7fff, 0x8000, 0xffff, 0x10000, -1, -2, -0x80, -0x81, -0x8000, -0x8001,
         0x7fffffff, -0x80000000)
CONSTANTS = {32: EDGES, 64: EDGES + (0x80000000, 0xffffffff, 0x100000000, -0x80000001, 0x7fffffffffffffff, -0x8000000000000000)}
MASKS = {32: (0, 1, 0x7f, 0x80, 0xff, 0x100, 0x180, 0xff00, 0x8000, 0x10000, 0x80000000, -1),
         64: (0, 1, 0x80, 0xff, 0x100, 0x8000, 0x10000, 0x80000000, 0xff000000, 0x100000000, 0x8000000000000000,
              -0x100000000, 0x7fffffff, -1)}
OPS = {"eq": "eq", "ne": "ne", "lt_s": "gt_s", "lt_u": "gt_u", "gt_s": "lt_s", "gt_u": "lt_u", "le_s": "ge_s",
       "le_u": "ge_u", "ge_s": "le_s", "ge_u": "le_u"}


def loaded(value, width, signed, bits):
    v = value & ((1 << (8 * width)) - 1)
    if signed and v >> (8 * width - 1):
        v -= 1 << (8 * width)
    return v & ((1 << bits) - 1)


def compare(op, x, y, bits):
    if op.endswith("_s"):
        x, y = (v - (1 << bits) if v >> (bits - 1) else v for v in (x, y))
    return {"eq": x == y, "ne": x != y, "lt": x < y, "gt": x > y, "le": x <= y, "ge": x >= y}[op[:2]]


def program(template):
    prefix, rest = template.split(";; BEGIN_FUNCTION")
    body, suffix = rest.split(";; END_FUNCTION")
    data = "".join(f"\\{b:02x}" for v in VALUES for b in v.to_bytes(8, "little"))
    prefix = prefix.replace(";; VALUES", f'(data (i32.const 4096) "{data}")')
    functions, checks = [], []
    for bits, loads in LOADS.items():
        t = f"i{bits}"
        for name, width, signed in loads:
            load = f"({name} offset=4096 (local.get $p))"
            cases = []
            for op, swapped in OPS.items():
                for c in CONSTANTS[bits]:
                    k = c & ((1 << bits) - 1)
                    cases.append((f"({t}.{op} {load} ({t}.const {c}))", f"({t}.{swapped} ({t}.const {c}) {load})",
                                  f"({t}.{op} {load} ({t}.const {c}))",
                                  lambda x, op=op, k=k: (compare(op, x, k, bits),) * 3))
            cases.append((f"({t}.eqz {load})",) * 3 + (lambda x: (x == 0,) * 3,))
            for m in MASKS[bits]:
                k = m & ((1 << bits) - 1)
                test = f"({t}.and {load} ({t}.const {m}))"
                if bits == 32:
                    cases.append((test, test, f"(i32.eqz {test})", lambda x, k=k: (x & k != 0, x & k != 0, x & k == 0)))
                else:
                    cases.append((f"(i64.eqz {test})",) * 3 + (lambda x, k=k: (x & k == 0,) * 3,))
            for branch, select, value, model in cases:
                index = len(functions)
                function = body.replace("$case (type", f"$case{index} (type").replace(";; BRANCH", branch)
                functions.append(function.replace(";; SELECT", select).replace(";; VALUE", value))
                h = 0
                for v in VALUES:
                    b, s, w = model(loaded(v, width, signed, bits))
                    h = (h * 31 + int(b) + 2 * int(s) + 4 * int(w)) & 0xffffffff
                checks.append(f"(if (i32.ne (call $hash (i32.const {index}) (i32.const {len(VALUES)})) (i32.const {h - (h >> 31 << 32)})) "
                              "(then unreachable))")
    names = " ".join(f"$case{index}" for index in range(len(functions)))
    text = prefix + "\n".join(functions) + suffix.rstrip()[:-1]
    text += f"\n(table {len(functions)} funcref)\n(elem (i32.const 0) func {names})\n"
    return text + '(func (export "_start")\n' + "\n".join(checks) + "\n))\n", len(functions)


def main():
    vm, native, wazero, wat2wasm, fixture, rootfs = sys.argv[1:]
    text, count = program(Path(fixture).read_text())
    with tempfile.TemporaryDirectory(prefix="pizdos-wat-narrow-compares-") as directory:
        work = Path(directory)
        source, module, compiled, embedded = (work / name for name in ("input.wat", "input.wasm", "native.o", "embedded.o"))
        source.write_text(text)
        result = subprocess.run([wat2wasm, str(source), "-o", str(module)], capture_output=True, timeout=120)
        assert result.returncode == 0, result.stderr.decode()
        result = subprocess.run([wazero, "-interpreter", str(module)], capture_output=True, timeout=120)
        assert result.returncode == 0 and result.stdout == b"", result
        for strict in (False, True):
            env = dict(os.environ, VM_MEMORY_TAIL="strict" if strict else "optimized", VM_TAIL_PROFILE="")
            result = subprocess.run([native, *(["--strict"] if strict else [])], input=module.read_bytes(), capture_output=True, env=env, timeout=300)
            assert result.returncode == 0, (strict, result.stderr)
            compiled.write_bytes(result.stdout)
            result = subprocess.run([vm, "-o", str(embedded), str(module)], capture_output=True, env=env, timeout=300)
            assert result.returncode == 0 and embedded.read_bytes() == compiled.read_bytes(), (strict, result)
            # A mode is a boot of the system of its own.
            result = system.run(vm, rootfs, [("input", module.read_bytes(), [], b"")], env=env)[0]
            assert result == (0, b"", b""), (strict, result)
    print(f"WAT narrow compares: {count} conditions of loads of every width and extension, compared with constants and zero "
          f"and tested with masks, over {len(VALUES)} values, with wazero and both AOTs in strict/optimized modes")


if __name__ == "__main__":
    main()
