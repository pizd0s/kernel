#!/usr/bin/env python3
"""Build the Shiton compiler, libsk.a, and extract c.py from the upstream
pizd0s/shiton release tarball.

    shiton.py <go> <go.py> <shiton-tarball> <out-shiton> <out-libsk.a> <out-c.py>
"""
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path


def main():
    go, go_py, tarball, out_shiton, out_libsk, out_c_py = sys.argv[1:7]

    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)

        with tarfile.open(tarball) as archive:
            archive.extractall(work, filter="data")

        tree = next(work.glob("shiton-*"))
        core = [str(p) for p in sorted((tree / "lib" / "sk").glob("*.sk"))]
        srcs = [str(p) for p in sorted((tree / "bin" / "shiton").glob("*.sk"))]
        seed = str(tree / "bin" / "sk" / "shiton.py")

        first_go = work / "first.go"
        first_bin = work / "first"
        shiton_go = work / "shiton.go"

        # Stage 1: bootstrap from checked-in Python seed -> Go -> first compiler.
        subprocess.run(
            [sys.executable, "-B", seed, "cc", "--name", "shiton", "--flag", "to_go", "--flag", "style", "-o", str(first_go), *core, *srcs],
            check=True,
        )
        subprocess.run([sys.executable, "-B", go_py, "build", go, str(first_go), str(first_bin)], check=True)

        # Stage 2: first compiler -> full compiler (all targets + style).
        subprocess.run(
            [
                str(first_bin), "cc", "--name", "shiton",
                "--flag", "to_go", "--flag", "to_python", "--flag", "to_wasm", "--flag", "style",
                "-o", str(shiton_go), *core, *srcs,
            ],
            check=True,
        )
        Path(out_shiton).parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([sys.executable, "-B", go_py, "build", go, str(shiton_go), out_shiton], check=True)

        # Standard library archive (libsk.a) and Clang header extractor (c.py).
        Path(out_libsk).parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([out_shiton, "ar", "-o", out_libsk, *core], check=True)

        Path(out_c_py).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(tree / "bin" / "shiton" / "c.py", out_c_py)


if __name__ == "__main__":
    main()
