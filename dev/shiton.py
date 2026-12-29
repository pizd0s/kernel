#!/usr/bin/env python3
"""Build the Shiton compiler and libsk.a from the upstream pizd0s/shiton
release tarball.

    shiton.py <go> <go.py> <shiton-tarball> <out-shiton> <out-libsk.a>
"""
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path


def main():
    go, go_py, tarball, out_shiton, out_libsk = sys.argv[1:6]

    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)

        with tarfile.open(tarball) as archive:
            archive.extractall(work, filter="data")

        tree = next(work.glob("shiton-*"))
        core = [str(p) for p in sorted((tree / "lib" / "sk").glob("*.sk"))]
        ragel_srcs = [str(p) for p in sorted((tree / "bin" / "ragel").glob("*.sk"))]
        srcs = [str(p) for p in sorted((tree / "bin" / "shiton").glob("*.sk"))]
        seed = str(tree / "bin" / "sk" / "shiton.py")

        ragel_core = [p for p in core if not p.endswith(("/json.sk", "/json_common.sk", "/toml.sk", "/toml_common.sk"))]
        ragel_go = work / "ragel.go"
        ragel_bin = work / "ragel"
        json_scan = work / "json_scan.sk"
        toml_scan = work / "toml_scan.sk"
        first_go = work / "first.go"
        first_bin = work / "first"
        shiton_go = work / "shiton.go"

        # Stage 0: bootstrap ragel via Go directly from the checked-in Python seed
        # (ragel does not use JSON/TOML, so json.sk/toml.sk are excluded here).
        subprocess.run(
            [sys.executable, "-B", seed, "cc", "--name", "ragel", "-o", str(ragel_go), *ragel_core, *ragel_srcs],
            check=True,
        )
        subprocess.run([sys.executable, "-B", go_py, "build", go, str(ragel_go), str(ragel_bin)], check=True)
        subprocess.run([str(ragel_bin), "-o", str(json_scan), str(tree / "lib" / "sk" / "json.rl")], check=True)
        subprocess.run([str(ragel_bin), "-o", str(toml_scan), str(tree / "lib" / "sk" / "toml.rl")], check=True)

        full_core = [*core, str(json_scan), str(toml_scan)]

        # Stage 1: bootstrap from checked-in Python seed -> Go -> first compiler.
        subprocess.run(
            [sys.executable, "-B", seed, "cc", "--name", "shiton", "--flag", "to_go", "--flag", "style", "-o", str(first_go), *full_core, *srcs],
            check=True,
        )
        subprocess.run([sys.executable, "-B", go_py, "build", go, str(first_go), str(first_bin)], check=True)

        # Stage 2: first compiler -> full compiler (all targets + style + bind).
        subprocess.run(
            [
                str(first_bin), "cc", "--name", "shiton",
                "--flag", "to_go", "--flag", "to_python", "--flag", "to_wasm", "--flag", "style", "--flag", "bind",
                "-o", str(shiton_go), *full_core, *srcs,
            ],
            check=True,
        )
        Path(out_shiton).parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([sys.executable, "-B", go_py, "build", go, str(shiton_go), out_shiton], check=True)

        # Standard library archive (libsk.a).
        Path(out_libsk).parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([out_shiton, "ar", "-o", out_libsk, *full_core], check=True)


if __name__ == "__main__":
    main()
