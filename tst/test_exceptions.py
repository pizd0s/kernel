#!/usr/bin/env python3
"""Exceptions: tst/wat/exceptions.wast through `vm spec`, as the spec
testsuite's files go (tst/vm_spec.py), whose own files of exceptions
wast2json mostly does not read. Every check of the file passes, the native
compiler and the one the kernel runs make the same objects of its modules,
and what the file says is no module the compiler refuses with what it says
of it.

    test_exceptions.py <vm> <wast2json> <exceptions.wast> <native-aot>
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import vm_spec

CHECKED = ("module", "assert_return", "assert_trap", "assert_exception")


def main():
    vm, wast2json, wast, native = sys.argv[1:]

    with tempfile.TemporaryDirectory(prefix="exceptions-") as tmp:
        work = Path(tmp) / "work"
        res = vm_spec.run(vm, wast2json, Path(wast), work, native)

        if not isinstance(res, tuple):
            sys.exit(f"FAIL exceptions: {res}")

        passed, failed, skipped, failures, _ = res
        commands = json.loads((work / "t.json").read_text())["commands"]
        checks = sum(c["type"] in CHECKED for c in commands)
        invalid = [c for c in commands if c["type"] == "assert_invalid"]

        if failed or passed != checks or skipped != len(invalid):
            sys.exit(f"FAIL exceptions: {passed} of {checks} checks passed, {failed} failed, {skipped} skipped\n" + "\n".join(failures))

        for c in invalid:
            r = subprocess.run([native, "--strict"], input=(work / c["filename"]).read_bytes(), capture_output=True, timeout=60)

            if r.returncode == 0 or c["text"].encode() not in r.stderr:
                sys.exit(f"FAIL exceptions: line {c['line']}: want {c['text']!r}, the compiler said {r.stderr[-300:]!r}")

    print(f"exceptions: {checks} checks passed, {len(invalid)} modules that are none refused")


if __name__ == "__main__":
    main()
