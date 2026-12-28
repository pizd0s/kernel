#!/usr/bin/env python3
"""Integration test for the pizdos kernel Shiton overlay (lib/sk_kernel +
libkernel.a + upstream libsk.a) running on vm, vm_chaos (collect + slide),
vm --asan, and aot --shrinks (stale memory traps).

    test_sk_kernel.py <vm> <vm_chaos> <rootfs> <sk_kernel_exe>
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True

import system  # noqa: E402

STALE = {
    21: ("stale after call", 139),
    22: ("stale after call on one branch", 139),
    23: ("stale after call and branch", 139),
    24: ("stale in loop with call", 139),
}


def main():
    if len(sys.argv) != 5:
        raise SystemExit(__doc__)

    vm, chaos, rootfs, program = map(os.path.abspath, sys.argv[1:])
    blob = Path(program).read_bytes()

    normal = [("sk_kernel", blob, ["0"], b""), *(("sk_kernel", blob, [str(k)], b"") for k in STALE)]
    single = [("sk_kernel", blob, ["0"], b"")]

    with ThreadPoolExecutor() as pool:
        f_norm = pool.submit(system.run, vm, rootfs, normal)
        f_chaos = pool.submit(system.run, chaos, rootfs, single, by=("env", "PIZDOS_CHAOS=collect@0"))
        f_slide = pool.submit(system.run, chaos, rootfs, single, by=("env", "PIZDOS_CHAOS=collect@0,slide@0"))
        f_asan = pool.submit(system.run, vm, rootfs, single, flags=["--asan"])

        res_norm = f_norm.result()
        res_chaos = f_chaos.result()
        res_slide = f_slide.result()
        res_asan = f_asan.result()

    checks = [
        ("normal", 0, res_norm[0]),
        *((name, code, got) for (_, (name, code)), got in zip(STALE.items(), res_norm[1:])),
        ("chaos collect@0", 0, res_chaos[0]),
        ("chaos collect@0,slide@0", 0, res_slide[0]),
        ("asan", 0, res_asan[0]),
    ]

    failed = []
    for name, want, (got, out, err) in checks:
        if got != want or out or (want == 0 and err):
            failed.append("%s: status %d (want %d): out=%r err=%r" % (name, got, want, out, err))

    print("\n".join(failed), end="\n" * bool(failed))
    print("sk_kernel (%d checks): %s" % (len(checks), "%d failed" % len(failed) if failed else "OK"))
    sys.exit(bool(failed))


if __name__ == "__main__":
    main()
