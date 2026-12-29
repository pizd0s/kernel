#!/usr/bin/env python3
"""Audit regressions for bin/aot/aot.sk (Bug #37):
- 11-byte uleb(64) / sleb(64) rejected cleanly without shift trap/panic
- 6-byte sleb(32) & bad 5th-byte sign bits rejected cleanly
- overlong data segment offset LEB rejected cleanly
- overflowing DWARF .debug_line operands do not trap/panic
- memoryless module with low mutable global 0 accepted in tail mode
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def leb(value):
    result = bytearray()
    while value >= 128:
        result.append(value & 127 | 128)
        value >>= 7
    return bytes(result + bytes([value]))


def text(value):
    data = value.encode()
    return leb(len(data)) + data


def section(kind, body):
    return bytes([kind]) + leb(len(body)) + body


def build_module(code=b"", *, memory=True, globals_sec=None, data=None, custom=None):
    module = b"\0asm\1\0\0\0"
    module += section(1, b"\1\x60\0\0")
    module += section(3, b"\1\0")
    if memory:
        module += section(5, b"\1\0\1")
    if globals_sec is not None:
        module += section(6, globals_sec)
    module += section(7, b"\1" + text("_start") + b"\0\0")
    body = b"\0" + code + b"\x0b"
    module += section(10, b"\1" + leb(len(body)) + body)
    if data is not None:
        module += section(11, data)
    if custom is not None:
        for name, payload in custom:
            module += section(0, text(name) + payload)
    return module


def make_overflow_debug_line():
    # Minimal DWARF v4 .debug_line unit with minInst=2 and:
    # - DW_LNS_advance_pc (op=2) with huge ULEB (0x7fff_ffff_ffff_ffff) -> overflows * minInst
    # - DW_LNS_advance_line (op=3) with huge SLEB (+2^62) twice -> overflows i64 +
    # - DW_LNS_copy (op=1)
    # - DW_LNE_end_sequence (0, 1, 1)
    huge_uleb = b"\xff" * 9 + b"\x01"  # 0xffff_ffff_ffff_ffff
    huge_sleb = b"\xff" * 8 + b"\x3f"  # large positive i64
    prog = (
        b"\x02" + huge_uleb
        + b"\x03" + huge_sleb
        + b"\x03" + huge_sleb
        + b"\x01"
        + b"\x00\x01\x01"
    )
    # Header body (after header_length):
    # min_inst=2, max_ops=1, default_is_stmt=1, line_base=-5 (0xfb), line_range=14, opcode_base=13
    # std_opcode_lengths (12 bytes), dirs (0), files ("a.c\0", 0, 0, 0, 0)
    hdr_body = (
        bytes([2, 1, 1, 0xfb, 14, 13])
        + bytes([0, 1, 1, 1, 1, 0, 0, 0, 1, 0, 0, 1])
        + b"\x00"
        + b"a.c\x00\x00\x00\x00\x00"
    )
    unit = (
        (4).to_bytes(2, "little")
        + len(hdr_body).to_bytes(4, "little")
        + hdr_body
        + prog
    )
    return len(unit).to_bytes(4, "little") + unit


def run_aot(native, data, *, strict=True):
    env = dict(os.environ, VM_MEMORY_TAIL="strict" if strict else "optimized", VM_TAIL_PROFILE="")
    args = [native, "--strict"] if strict else [native]
    return subprocess.run(args, input=data, capture_output=True, env=env, timeout=30)


def main():
    native = sys.argv[1]

    checks = [
        ("Bug #37a (11-byte sleb64)", build_module(b"\x42" + b"\x80" * 10 + b"\x00\x1a"), True, 1, b"a number too long"),
        ("Bug #37b (6-byte sleb32)", build_module(b"\x41" + b"\x80" * 5 + b"\x00\x1a"), True, 1, b"a number too long"),
        ("Bug #37b (bad 5th-byte sleb32 bits)", build_module(b"\x41\x80\x80\x80\x80\x10\x1a"), True, 1, b"a number too long"),
        ("Bug #37b (6-byte Source.i32leb)", build_module(b"", globals_sec=b"\1\x7f\0\x41" + b"\x80" * 5 + b"\x00\x0b"), True, 1, b"a number too long"),
        ("Bug #37c (overlong dataSection LEB)", build_module(b"", data=b"\1\0\x41" + b"\x80" * 5 + b"\x00\x0b\1x"), True, 1, b"a number too long"),
        ("Bug #37d (DWARF .debug_line overflow)", build_module(b"", custom=[(".debug_line", make_overflow_debug_line())]), True, 0, b""),
        ("Bug #37e (memoryless low global 0)", build_module(b"", memory=False, globals_sec=b"\1\x7f\1\x41\x10\x0b"), False, 0, b""),
    ]
    failed = []
    for label, mod, strict, want_rc, want_msg in checks:
        r = run_aot(native, mod, strict=strict)
        rc_ok = (r.returncode == 0) if want_rc == 0 else (r.returncode != 0)
        ok = rc_ok and want_msg in r.stderr and b"panic:" not in r.stderr and b"sk:" not in r.stderr
        if not ok:
            failed.append(f"{label}: rc={r.returncode} (want {'0' if want_rc == 0 else 'nonzero'}) stderr={r.stderr!r}")
    if failed:
        raise SystemExit("\n".join(failed))

    print(f"aot audit: {len(checks)} checks OK")


if __name__ == "__main__":
    main()
