#!/usr/bin/env python3
"""Check branches and selects that read flags an instruction before them left.

    run_flag_reuse.py <vm> <native-aot> <wazero> <wat2wasm> <fixture.wat> <rootfs>

The compiler drops a test whose flags the flags hold already: a condition a
setcc made a register's 0 or 1, read again by selects and branches while
the flags still hold it, which then read the condition itself, and the
result of an and, an or, a xor, an add or a sub, whose flags a test would
make again but for an add's and a sub's carry and overflow. A lea of a
register to itself that such a test follows is an add. Every comparison,
operation and test of the fixture's, among up to 24 live values, gives what
wazero gives, in the native and the kernel's compiler, strict and optimized.
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import system  # noqa: E402

MASK = 0xffffffff


def signed(v):
    v &= MASK
    return v - (1 << 32) if v >> 31 else v


def rotate(value):
    return ((value << 3) | (value >> 29)) & MASK


COMPARES = {
    "i32.lt_s": lambda x, y: signed(x) < signed(y), "i32.lt_u": lambda x, y: x < y, "i32.gt_s": lambda x, y: signed(x) > signed(y),
    "i32.ge_u": lambda x, y: x >= y, "i32.eq": lambda x, y: x == y, "i32.ne": lambda x, y: x != y,
}
OPERATIONS = {
    "and": ("(i32.and (local.get $x) (i32.const 0x7f))", lambda x: x & 0x7f),
    "or": ("(i32.or (local.get $x) (i32.const 0x80000000))", lambda x: x | 0x80000000),
    "xor": ("(i32.xor (local.get $x) (i32.const 0x55))", lambda x: x ^ 0x55),
    "add": ("(i32.add (local.get $x) (i32.const 0x7fffffff))", lambda x: (x + 0x7fffffff) & MASK),
    "sub": ("(i32.sub (local.get $x) (i32.const 1))", lambda x: (x - 1) & MASK),
}
TESTS = {
    "nonzero": ("", lambda m: m != 0), "zero": ("i32.eqz", lambda m: m == 0),
    "negative": ("i32.lt_s (i32.const 0)", lambda m: signed(m) < 0), "positive": ("i32.gt_s (i32.const 0)", lambda m: signed(m) > 0),
    "not-positive": ("i32.le_s (i32.const 0)", lambda m: signed(m) <= 0),
}
VALUES = (0, 1, 2, 3, 5, 0x55, 0x7f, 0x80, 0x7fffffff, 0x80000000, 0x80000001, MASK)


def program(template):
    prefix, rest = template.split(";; BEGIN_FUNCTION")
    body, suffix = rest.split(";; END_FUNCTION")
    functions, checks, count = [], [], 0
    for width in (0, 8, 24):
        payload = [((index + 1) * 0x9e3779b1) & MASK for index in range(width)]
        parameters = " ".join("(param i32)" for _ in payload)
        arguments = " ".join(f"(i32.const {value})" for value in payload)
        result = "(i32.xor (global.get $tag) (i32.load (i32.const 4096)))"
        for index in range(width):
            result = f"(i32.xor (i32.rotl {result} (i32.const 3)) (local.get {index + 4}))"
        for compare, cmodel in COMPARES.items():
            for operation, (expression, omodel) in OPERATIONS.items():
                for testname, (testtext, tmodel) in TESTS.items():
                    name = f"flags_{width}_{compare[4:]}_{operation}_{testname.replace('-', '_')}"
                    function = body.replace("$flags", "$" + name).replace(";; PARAMETERS", parameters)
                    function = function.replace(";; COMPARE\n", compare).replace(";; OPERATION\n", expression)
                    if not testtext:
                        function = function.replace("(if (;; TEST\n         (local.get $m))", "(if (local.get $m)")
                    elif testtext == "i32.eqz":
                        function = function.replace(";; TEST\n", "i32.eqz")
                    else:
                        op, other = testtext.split(" ", 1)
                        function = function.replace("(;; TEST\n         (local.get $m))", f"({op} (local.get $m) {other})")
                    functions.append(function.replace(";; RESULT", result))
                    for x, y in ((VALUES[(count + k) % len(VALUES)], VALUES[(3 * count + 5 * k) % len(VALUES)]) for k in range(6)):
                        p, q = 0x1234 + x, 0x4321 - y
                        c = cmodel(x, y)
                        a, b = (p, q) if c else (q, p)
                        tag = 3 if signed(a) < signed(b) else 5
                        if c:
                            tag += 16
                        if tmodel(omodel(x)):
                            tag += 64
                        index = (y - 1) & MASK
                        tag += {0: 256, 1: 512, 2: 1024, 3: 2048, 4: 512, 5: 1024}.get(index, 0)
                        expected = (tag ^ int(c)) & MASK
                        for value in payload:
                            expected = rotate(expected) ^ value
                        checks.append(f"(if (i32.ne (call ${name} (i32.const {x}) (i32.const {y}) (i32.const {p & MASK}) "
                                      f"(i32.const {q & MASK}) {arguments}) (i32.const {expected})) (then unreachable))")
                        count += 1
    text = prefix + "\n".join(functions) + suffix.rstrip()[:-1]
    return text + '\n(func (export "_start")\n' + "\n".join(checks) + "\n))\n", count


def main():
    vm, native, wazero, wat2wasm, fixture, rootfs = sys.argv[1:]
    text, count = program(Path(fixture).read_text())
    with tempfile.TemporaryDirectory(prefix="pizdos-wat-flag-reuse-") as directory:
        work = Path(directory)
        source, module, compiled, embedded = (work / name for name in ("input.wat", "input.wasm", "native.o", "embedded.o"))
        source.write_text(text)
        result = subprocess.run([wat2wasm, str(source), "-o", str(module)], capture_output=True, timeout=60)
        assert result.returncode == 0, result.stderr.decode()
        result = subprocess.run([wazero, "-interpreter", str(module)], capture_output=True, timeout=60)
        assert result.returncode == 0 and result.stdout == b"", result
        for strict in (False, True):
            env = dict(os.environ, VM_MEMORY_TAIL="strict" if strict else "optimized", VM_TAIL_PROFILE="")
            result = subprocess.run([native, *(["--strict"] if strict else [])], input=module.read_bytes(), capture_output=True, env=env, timeout=120)
            assert result.returncode == 0, (strict, result.stderr)
            compiled.write_bytes(result.stdout)
            result = subprocess.run([vm, "-o", str(embedded), str(module)], capture_output=True, env=env, timeout=120)
            assert result.returncode == 0 and embedded.read_bytes() == compiled.read_bytes(), (strict, result)
            # A mode is a boot of the system of its own.
            result = system.run(vm, rootfs, [("input", module.read_bytes(), [], b"")], env=env)[0]
            assert result == (0, b"", b""), (strict, result)
    print(f"WAT flag reuse: {count} conditions read again by selects and branches, results of operations tested by their zero "
          "and sign, and switches on a value less one, among up to 24 live values, with wazero and both AOTs in strict/optimized modes")


if __name__ == "__main__":
    main()
