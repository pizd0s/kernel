#!/usr/bin/env python3
"""Compile a wasm input through the three-pass native AOT."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path


def run_pass(cmd, stdin_path, stdout_path, extra_fds):
    def preexec():
        moved = []
        for idx, (target_fd, src_fd) in enumerate(extra_fds):
            hi = 20 + idx
            os.dup2(src_fd, hi)
            moved.append((target_fd, hi))
        for target_fd, hi in moved:
            os.dup2(hi, target_fd)
            os.close(hi)

    try:
        with open(stdin_path, "rb") as fin, open(stdout_path, "wb") as fout:
            subprocess.run(cmd, stdin=fin, stdout=fout, close_fds=False, preexec_fn=preexec, check=True)
    finally:
        for _, fd in extra_fds:
            os.close(fd)


def main():
    compiler, source, output, *flags = sys.argv[1:]
    Path(output).parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="aot3p-") as d:
        p1 = os.path.join(d, "p1")
        bd = os.path.join(d, "bd")
        p2 = os.path.join(d, "p2")
        run_pass([compiler, "1", *flags], source, p1, [])
        run_pass(
            [compiler, "2", *flags],
            source,
            bd,
            [(3, os.open(p1, os.O_RDONLY)), (4, os.open(p2, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600))],
        )
        run_pass(
            [compiler, "3", *flags],
            bd,
            output,
            [(3, os.open(p1, os.O_RDONLY)), (4, os.open(p2, os.O_RDONLY)), (5, os.open(source, os.O_RDONLY))],
        )


if __name__ == "__main__":
    main()
