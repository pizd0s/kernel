#!/usr/bin/env python3
"""The embedded compiler and the same compiler run in the system agree with
C++."""
import os
import resource
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

import system


def main():
    vm, native, compiler, fixture, rootfs = sys.argv[1:]
    # The self-compiled AOT, the program the kernel compiles as it starts,
    # compiles its inputs in the system, all of them in one boot.
    self_compiled = []

    with tempfile.TemporaryDirectory(prefix="vm-") as work:
        out = Path(work) / "out.o"
        isolated = Path(work) / "vm"
        shutil.copyfile(vm, isolated)
        isolated.chmod(0o755)
        env = dict(os.environ, PATH="")

        # What vm compiles of a program is the program with libc.wasm's
        # functions it imports linked into it (vm link).
        linked = Path(work) / "linked.wasm"

        for source in [compiler, fixture]:
            subprocess.run([str(isolated), "link", "-o", str(linked), source], cwd=work, env=env, check=True)
            data = linked.read_bytes()
            flags = []
            want = subprocess.run([native, *flags], input=data, capture_output=True, check=True).stdout
            subprocess.run([str(isolated), "-o", str(out), source], cwd=work, env=env, check=True)
            assert out.read_bytes() == want, f"embedded AOT: {source} differs from native"
            print(f"embedded AOT: {Path(source).name} -> {len(want)} bytes, identical")
            self_compiled.append((Path(source).name, flags, data, want))

        # An ignored custom section makes input end exactly on a page boundary.
        # Supplying it through a pipe also exercises partial stdin reads.
        empty = b"\0asm\1\0\0\0"
        want = subprocess.run([native], input=empty, capture_output=True, check=True).stdout
        payload_size = 2 * 65536 - len(empty) - 4
        length = bytearray()
        remaining = payload_size
        while remaining >= 128:
            length.append((remaining & 127) | 128)
            remaining >>= 7
        length.append(remaining)
        padded = empty + b"\0" + length + bytes(payload_size)
        assert len(padded) == 2 * 65536
        got = subprocess.run([native], input=padded, capture_output=True, check=True, pipesize=4096).stdout
        assert got == want, "native: page-aligned stdin changed the module"
        aligned = Path(work) / "aligned.wasm"
        aligned.write_bytes(padded)
        subprocess.run([str(isolated), "-o", str(out), str(aligned)], cwd=work, env=env, check=True)
        assert out.read_bytes() == want, "embedded AOT: page-aligned stdin changed the module"
        result = subprocess.run([str(isolated), "-v", "-o", str(out), "/dev/stdin"], input=padded, capture_output=True,
                                cwd=work, env=env, check=True, pipesize=4096, timeout=60)
        assert out.read_bytes() == want, "short pipe reads changed the embedded compiler's output"
        assert f"{len(padded)} bytes -> {len(want)} bytes in ".encode() in result.stderr, result.stderr
        self_compiled.append(("page-aligned stdin", [], padded, want))
        program = Path(compiler).read_bytes()
        three_pass = 'aot 1 "$@" < stdin > p1 && aot 2 "$@" < stdin 3< p1 > bd 4> p2 && aot 3 "$@" < bd 3< p1 4< p2 5< stdin'
        results = system.run(vm, rootfs, [("aot", program, flags, data) for _, flags, data, _ in self_compiled],
                             by=["sh", "-c", three_pass])
        for (label, _, _, want), (status, got, err) in zip(self_compiled, results):
            assert status == 0 and got == want, f"self-compiled AOT: {label} differs from native: {status} {err[-500:]!r}"
            print(f"self-compiled AOT: {label} -> {len(want)} bytes, identical")
        print("page-aligned stdin: native/embedded/self-compiled identical")

        bad = Path(work) / "bad.wasm"
        bad.write_bytes(b"not wasm")
        out.write_bytes(b"previous output")
        result = subprocess.run([str(isolated), "-o", str(out), str(bad)], cwd=work, env=env, capture_output=True)
        assert result.returncode != 0 and b"aot exited" in result.stderr
        assert out.read_bytes() == b"previous output", "failed compilation replaced the output"
        assert not list(Path(work).glob(".vm-*")), "failed compilation retained temporary output"

        # A small object first reaches the host on flush. A large object
        # reaches it while the compiler is still writing the file.
        def limit_output():
            signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
            resource.setrlimit(resource.RLIMIT_FSIZE, (4096, 4096))

        for source in (aligned, compiler):
            result = subprocess.run([str(isolated), "-o", str(out), str(source)], cwd=work, env=env,
                                    capture_output=True, preexec_fn=limit_output, timeout=60)
            assert result.returncode == 1 and b"file too large" in result.stderr, result
            assert out.read_bytes() == b"previous output", "short write replaced the output"
            assert not list(Path(work).glob(".vm-*")), "short write retained temporary output"


if __name__ == "__main__":
    main()
