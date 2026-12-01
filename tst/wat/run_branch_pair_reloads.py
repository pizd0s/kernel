#!/usr/bin/env python3
"""Check a value the second comparison of a paired branch reloads, read on both ways.

    run_branch_pair_reloads.py <vm> <native-aot> <wazero> <wat2wasm> <fixture.wat> <rootfs>

A block branching on a && b or a || b jumps on a, then on b. A value b
compares that waits in the frame is loaded for b, past the first jump: the
way that jump takes has it in the frame still, and reads it from there.
The comparisons come in either order, so whichever value waits is b's.
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import system  # noqa: E402

MASK = 0xffffffff

COMPARISONS = ["(i32.eq (local.get $syntax) (i32.const 9))", "(i32.eq (local.get $kind) (i32.const 445))"]


def rotate(value):
    return ((value << 3) | (value >> 29)) & MASK


def program(template):
    prefix, rest = template.split(";; BEGIN_FUNCTION")
    body, suffix = rest.split(";; END_FUNCTION")
    functions, checks, count = [], [], 0
    for width in (0, 4, 6, 8, 12, 24):
        payload = [((index + 1) * 0x9e3779b1) & MASK for index in range(width)]
        parameters = " ".join("(param i32)" for _ in payload)
        arguments = " ".join(f"(i32.const {value})" for value in payload)
        # The first of the payload are read between the calls and the branch; all of it after.
        for busy in sorted({0, min(width, 5), min(width, 8)}):
            sink, read = "(i32.const 1)", 1
            for index in range(busy):
                sink = f"(i32.xor (i32.rotl {sink} (i32.const 5)) (local.get {index + 3}))"
                read = (((read << 5) | (read >> 27)) & MASK) ^ payload[index]
            result = "(i32.xor (global.get $tag) (global.get $sink))"
            for index in range(width):
                result = f"(i32.xor (i32.rotl {result} (i32.const 3)) (local.get {index + 3}))"
            for conjunction in (False, True):
                for order in (0, 1):
                    name = f"classify_{width}_{busy}_{int(conjunction)}_{order}"
                    function = body.replace("$classify", "$" + name).replace(";; PARAMETERS", parameters)
                    function = function.replace(";; BOOLEAN", "i32.and" if conjunction else "i32.or")
                    function = function.replace(";; COMPARISONS\n", " ".join(COMPARISONS[::1 - 2 * order]))
                    functions.append(function.replace(";; BUSY\n", sink).replace(";; RESULT", result))
                    for syntax in (9, 1):
                        for kind in (445, 134, 444, 507):
                            branch = (syntax == 9 and kind == 445) if conjunction else (syntax == 9 or kind == 445)
                            expected = ((kind + 123 + (syntax << 8)) if branch else (kind ^ 45 ^ (syntax << 4))) ^ read
                            for value in payload:
                                expected = rotate(expected) ^ value
                            checks.append(f"(if (i32.ne (call ${name} (i32.const {syntax}) (i32.const {kind - 7}) (i32.const 0) "
                                          f"{arguments}) (i32.const {expected})) (then unreachable))")
                            count += 1
    text = prefix + "\n".join(functions) + suffix.rstrip()[:-1]
    return text + '\n(func (export "_start")\n' + "\n".join(checks) + "\n))\n", count


def main():
    vm, native, wazero, wat2wasm, fixture, rootfs = sys.argv[1:]
    text, count = program(Path(fixture).read_text())
    with tempfile.TemporaryDirectory(prefix="pizdos-wat-branch-reloads-") as directory:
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
    print(f"WAT branch reloads: {count} paired branches read on both ways a value the second comparison reloads, "
          "among up to 24 live payloads, with wazero and both AOTs in strict/optimized modes")


if __name__ == "__main__":
    main()
