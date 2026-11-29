#!/usr/bin/env python3
"""Rotate checked and unchecked addresses through long cyclic chains of values
a loop carries.

    run_address_rotation.py <vm> <native-aot> <wazero> <wat2wasm> <fixture.wat> <rootfs>
"""
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import system  # noqa: E402


def program(template, trap_depth=None):
    prefix, rest = template.split(";; BEGIN_FUNCTION")
    body, suffix = rest.split(";; END_FUNCTION")
    functions, checks = [], []
    for depth in (32, 64, 96, 128):
        function = body.replace("$rotate", f"$rotate{depth}")
        function = function.replace(";; LOCALS", " ".join(f"(local $p{i} i32)" for i in range(depth)))
        # The loop carries p0..pN, a's address in all but the last, b's;
        # each pass gives each its successor's value, and the last p0's.
        initial = [f"(local.set $p{i} (local.get $a))" for i in range(depth - 1)] + [f"(local.set $p{depth - 1} (local.get $b))"]
        function = function.replace(";; INITIAL", " ".join(initial))
        rotation = ["(local.set $first (local.get $p0))", *(f"(local.set $p{i} (local.get $p{i + 1}))" for i in range(depth - 1)),
                    f"(local.set $p{depth - 1} (local.get $first))"]
        functions.append(function.replace(";; ROTATION", " ".join(rotation)))
        for count in (1, 2, depth - 2, depth - 1, depth, depth + 1, 2 * depth - 1):
            expected = 231 if count % depth == depth - 1 else 19
            checks.append(f"(if (i32.ne (call $rotate{depth} (i32.const 8192) (i32.const 12288) "
                          f"(i32.const {count})) (i32.const {expected})) (then unreachable))")
        for count in (1, depth - 2):
            checks.append(f"(if (i32.ne (call $rotate{depth} (i32.const 8192) (i32.const 131072) "
                          f"(i32.const {count})) (i32.const 19)) (then unreachable))")
    entry = "\n".join(checks)
    if trap_depth is not None:
        entry = (f"(drop (call $rotate{trap_depth} (i32.const 8192) (i32.const 131072) "
                 f"(i32.const {trap_depth - 1})))")
    text = prefix + "\n".join(functions) + suffix.rstrip()[:-1]
    return text + '\n(func (export "_start")\n' + entry + "\n))\n", len(checks)


def main():
    vm, native, wazero, wat2wasm, fixture, rootfs = sys.argv[1:]
    template = Path(fixture).read_text()
    with tempfile.TemporaryDirectory(prefix="pizdos-wat-address-rotation-") as directory:
        work = Path(directory)
        source, module, compiled, embedded = (work / name for name in ("input.wat", "input.wasm", "native.o", "embedded.o"))
        batches = {False: [], True: []}
        for trap_depth in (None, 32, 128):
            text, count = program(template, trap_depth)
            source.write_text(text)
            result = subprocess.run([wat2wasm, str(source), "-o", str(module)], capture_output=True, timeout=30)
            assert result.returncode == 0, result.stderr.decode()
            result = subprocess.run([wazero, "-interpreter", str(module)], capture_output=True, timeout=30)
            if trap_depth is None:
                assert result.returncode == 0 and result.stdout == b"", result
            else:
                assert result.returncode != 0 and b"out of bounds memory access" in result.stderr, result
            for strict in (False, True):
                env = dict(os.environ, VM_MEMORY_TAIL="strict" if strict else "optimized", VM_TAIL_PROFILE="")
                result = subprocess.run([native, *(["--strict"] if strict else [])], input=module.read_bytes(), capture_output=True, env=env, timeout=60)
                assert result.returncode == 0, (strict, result.stderr)
                compiled.write_bytes(result.stdout)
                result = subprocess.run([vm, "-o", str(embedded), str(module)], capture_output=True, env=env, timeout=60)
                assert result.returncode == 0 and embedded.read_bytes() == compiled.read_bytes(), (strict, result)
                batches[strict].append((trap_depth, module.read_bytes()))
        # Each mode's programs run in one boot of the system. The access out
        # of bounds ends its process by SIGSEGV, each line of its report
        # marked with its argv[0] and pid.
        for strict, runs in batches.items():
            env = dict(os.environ, VM_MEMORY_TAIL="strict" if strict else "optimized", VM_TAIL_PROFILE="")
            results = system.run(vm, rootfs, [("input", data, [], b"") for _, data in runs], env=env)
            for (trap_depth, _), result in zip(runs, results):
                if trap_depth is None:
                    assert result == (0, b"", b""), (trap_depth, strict, result)
                else:
                    status, out, err = result
                    assert status == 128 + signal.SIGSEGV and out == b"", (trap_depth, strict, result)
                    assert err == b"", (trap_depth, strict, result)
    print(f"WAT address rotation: {count} address checks and short/long out-of-bounds chains agree with a rotation model, wazero and both AOTs")


if __name__ == "__main__":
    main()
