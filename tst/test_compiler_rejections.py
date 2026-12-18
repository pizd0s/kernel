#!/usr/bin/env python3
"""Reject malformed control flow, segments, unsupported import addresses,
uses of the stack pointer a frame of a growing stack cannot have, what is
malformed of exceptions, their tags and their clauses, and what a valid
module may have that our programs do not: a start function, tables of more
than one, of externref, values of reference types or v128, passive
segments, a block of parameters, a tag another module gives or one of more
than an i32.

    test_compiler_rejections.py <vm> <native-aot> <wazero> <rootfs>
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import system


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


def program(code, *, elements=None, data=None, exports=None, import_name=None, addressable=False, global_import=False, globals=None, start=None, memory_import=False, stack=False, locals=0, tables=b"\1\x70\0\1", tags=None, tag_import=False):
    types = b"\2\x60\0\0" + (b"\x60\1\x7f\1\x7f" if import_name == "strlen" else b"\x60\0\1\x7f")
    if tags is not None:
        # a third type, of an i64 and no result, for a tag
        types = b"\3" + types[1:] + b"\x60\1\x7e\0"
    module = b"\0asm\1\0\0\0" + section(1, types)
    if import_name:
        module += section(2, b"\1" + text("kernel") + text(import_name) + b"\0\1")
    elif global_import:
        module += section(2, b"\1" + text("env") + text("base") + b"\3\x7f\0")
    elif memory_import:
        module += section(2, b"\1" + text("env") + text("memory") + b"\2\0\1")
    elif tag_import:
        module += section(2, b"\1" + text("env") + text("tag") + b"\4\0\0")
    module += section(3, b"\1\0") + section(4, tables)
    if not memory_import:
        module += section(5, b"\1\0\1")
    if tags is not None:
        module += section(13, tags)
    if globals is not None:
        module += section(6, globals)
    elif stack:
        # wasm-ld's __stack_pointer, linked first: 64 KiB.
        module += section(6, b"\1\x7f\1\x41\x80\x80\4\x0b")
    exports = exports if exports is not None else text("_start") + b"\0" + leb(bool(import_name))
    if addressable:
        exports += text("alias") + b"\0\0"
    if stack:
        exports += text("__stack_pointer") + b"\3\0"
    module += section(7, leb(1 + addressable + stack) + exports)
    if start is not None:
        module += section(8, leb(start))
    if elements is not None:
        module += section(9, elements)
    body = (b"\1" + leb(locals) + b"\x7f" if locals else b"\0") + code + b"\x0b"
    module += section(10, b"\1" + leb(len(body)) + body)
    if data is not None:
        module += section(11, data)
    return module


# The cases of valid modules, which wazero compiles.
VALID = {"imported-global", "low-data", "low-stack", "imported-memory", "start", "table-get", "ref-func", "table-init", "passive-data",
         "declared-elements", "two-tables", "externref-table", "externref-global", "v128-global", "parameter-block",
         "null-function"}


def main():
    vm, native, wazero, rootfs = sys.argv[1:]
    cases = [("large-branch-table", program(b"\x41\0\x0e" + leb(1048577)), "br_table too large"),
             ("branch-table-arity", program(b"\x02\x7f\x02\x40\x41\x2a\x41\0\x0e\1\0\1\x0b\x0b\x1a"), "type mismatch: br_table arity"),
             ("trailing-operators", program(b"\x0b\1"), "operators remaining after end of function"),
             ("else-without-if", program(b"\5"), "else without if"),
             ("unknown-block-type", program(b"\x02\2\x0b"), "unknown type"),
             ("unknown-table", program(b"\x41\0\x11\0\1"), "unknown table 1"),
             ("unknown-memarg-memory", program(b"\x41\0\x28\x42\1\0\x1a"), "unknown memory"),
             ("bad-memarg-flags", program(b"\x41\0\x28\x20\0\x1a"), "malformed memop flags"),
             ("unknown-bulk-operator", program(b"\xfc\22"), "illegal opcode 0xfc"),
             ("bad-element-kind", program(b"", elements=b"\1\2\0\x41\0\x0b\1\0"), "malformed element kind 1"),
             ("bad-elements-mode", program(b"", elements=b"\1\10"), "malformed elements segment kind"),
             ("bad-data-mode", program(b"", data=b"\1\3"), "malformed data segment kind"),

             ("bad-global-mutability", program(b"", globals=b"\1\x7f\2\x41\0\x0b"), "malformed mutability"),
             ("imported-global", program(b"", global_import=True), "unsupported: an imported global"),
             ("low-data", program(b"", data=b"\1\0\x41\0\x0b\1x"), "unsupported: data or the stack in the first KiB"),
             ("low-stack", program(b"", globals=b"\1\x7f\1\x41\x10\x0b"), "unsupported: data or the stack in the first KiB"),
             ("imported-memory", program(b"", memory_import=True), "unsupported: an imported memory"),
             ("start", program(b"", start=0), "unsupported: a start function"),
             ("bad-export-kind", program(b"", exports=text("_start") + b"\5\0"), "malformed export kind"),
             ("duplicate-export", program(b"", exports=text("alias") + b"\0\0", addressable=True), "duplicate export name"),
             ("table-get", program(b"\x41\0\x25\0\x1a"), "illegal opcode 0x25"),
             ("ref-func", program(b"\xd2\0\x1a"), "illegal opcode 0xd2"),
             ("table-init", program(b"\x41\0" * 3 + b"\xfc\14\0\0", elements=b"\1\1\0\0"), "unsupported: element segment 0 of kind 1"),
             ("passive-data", program(b"", data=b"\1\1\1x"), "unsupported: passive data segment 0"),
             ("declared-elements", program(b"", elements=b"\1\3\0\1\0"), "unsupported: element segment 0 of kind 3"),
             ("two-tables", program(b"", tables=b"\2\x70\0\1\x70\0\1"), "unsupported: 2 tables"),
             ("externref-table", program(b"", tables=b"\1\x6f\0\1"), "unsupported: a table of externref"),
             ("externref-global", program(b"", globals=b"\1\x6f\0\xd0\x6f\x0b"), "unsupported: a value of reference type 0x6f"),
             ("v128-global", program(b"", globals=b"\1\x7b\0\xfd\x0c" + b"\0" * 16 + b"\x0b"), "unsupported: v128"),
             ("parameter-block", program(b"\x41\0\x02\1\x0b\x1a", import_name="strlen"), "unsupported: a block of parameters, of type 1"),
             # Exceptions: wazero has none of them, so each is no module to it.
             ("unknown-tag", program(b"\x08\0"), "unknown tag 0"),
             ("unknown-tag-export", program(b"", exports=text("_start") + b"\4\0"), "unknown tag 0"),
             ("bad-tag-attribute", program(b"", tags=b"\1\1\0"), "malformed attribute of tag 0"),
             ("unknown-tag-type", program(b"", tags=b"\1\0\5"), "unknown type 5"),
             ("tag-results", program(b"", tags=b"\1\0\1"), "non-empty tag result type"),
             ("wide-tag", program(b"", tags=b"\1\0\2"), "unsupported: tag 0 of values other than one i32"),
             ("imported-tag", program(b"", tag_import=True), "unsupported: an imported tag"),
             ("bad-catch-kind", program(b"\x1f\x40\1\4\0\x0b", tags=b"\1\0\0"), "malformed catch clause of kind 4"),
             ("unknown-catch-label", program(b"\x1f\x40\1\2\5\x0b", tags=b"\1\0\0"), "unknown label 5"),
             ("unknown-catch-tag", program(b"\x1f\x40\1\0\3\0\x0b", tags=b"\1\0\0"), "unknown tag 3"),
             ("catch-label-type", program(b"\x1f\x40\1\3\0\x08\0\x0b", tags=b"\1\0\0"), "type mismatch: a catch clause's label"),
             ("null-function", program(b"\xd0\x70\x1a"), "unsupported: a null reference of type 0x70"),
             # A frame below the stack pointer read, and below that read
             # an address of its own: where the frame would have been.
             ("stack-address-below-frame", program(b"\x23\0\x22\0\x41\x10\x6b\x24\0\x20\0\x41\x08\x6b\x41\0\x36\2\0", stack=True, locals=1),
              "unsupported: an address below a stack pointer a frame is taken below, other than the frame"),
             # Either of two frames, written to the stack pointer after the join.
             ("stack-frame-through-join", program(b"\x23\0\x04\x7f\x23\0\x41\x20\x6b\x05\x23\0\x41\x30\x6b\x0b\x24\0", stack=True),
              "unsupported: a frame of the stack written to the stack pointer through a join"),
             # Both incoming edges carry the original top. An address
             # below the joined value is still below that top.
             ("stack-address-below-join", program(b"\x23\0\x22\0\x41\x10\x6b\x24\0\x23\0\x04\x7f\x20\0\x05\x20\0\x0b\x41\6\x6b\x1a", stack=True, locals=1),
              "unsupported: an address below a stack pointer a frame is taken below, other than the frame"),
             # Even a dropped result uses the unaligned address on
             # the edge that supplies it to the join.
             ("stack-unaligned-edge", program(b"\x23\0\x41\x28\x6b\x22\0\x41\x70\x71\x24\0\x23\0\x04\x7f\x20\0\x05\x23\0\x0b\x1a", stack=True, locals=1),
              "unsupported: an unaligned frame of the stack used"),
             # An aligned frame, its unaligned address stored to as well.
             ("stack-unaligned-frame", program(b"\x23\0\x41\x28\x6b\x22\0\x41\x70\x71\x24\0\x20\0\x41\0\x36\2\0", stack=True, locals=1),
              "unsupported: an unaligned frame of the stack used")]
    env = dict(os.environ, VM_MEMORY_TAIL="strict", VM_TAIL_PROFILE="")
    with tempfile.TemporaryDirectory(prefix="pizdos-compiler-rejections-") as directory:
        work = Path(directory)
        source, output = work / "input.wasm", work / "output.o"
        runs = []
        for label, data, diagnostic in cases:
            low_memory = label in ("low-data", "low-stack")
            padded = low_memory
            env = dict(env, VM_MEMORY_TAIL="optimized" if padded else "strict")
            source.write_bytes(data)
            reference = subprocess.run([wazero, "-compile", str(source)], capture_output=True, timeout=30)
            if label not in VALID and not label.startswith("stack-"):
                assert reference.returncode != 0, (label, reference)
            else:
                assert reference.returncode == 0, (label, reference)
            result = subprocess.run([native, *([] if padded else ["--strict"])], input=data, capture_output=True, env=env, timeout=30)
            assert result.returncode != 0 and diagnostic.encode() in result.stderr, (label, result.returncode, result.stderr)
            output.write_bytes(b"previous object")
            result = subprocess.run([vm, "-o", str(output), str(source)], capture_output=True, env=env, timeout=30)
            assert result.returncode == 1 and diagnostic.encode() in result.stderr and b"panic:" not in result.stderr, (label, result)
            assert output.read_bytes() == b"previous object" and not list(work.glob(".vm-*")), label
            if low_memory:
                strict_env = dict(env, VM_MEMORY_TAIL="strict")
                result = subprocess.run([native, "--strict"], input=data, capture_output=True, env=strict_env, timeout=30)
                assert result.returncode == 0, (label, result)
                reference = result.stdout
                compiled = work / "native.o"
                compiled.write_bytes(reference)
                result = subprocess.run([vm, "-o", str(output), str(source)], capture_output=True, env=strict_env, timeout=30)
                assert result.returncode == 0 and output.read_bytes() == reference, (label, result)
                runs.append((label, data))
        # The low data and stack, which strict mode compiles, run in one boot
        # of the system.
        results = system.run(vm, rootfs, [("input", data, [], b"") for _, data in runs], env=dict(env, VM_MEMORY_TAIL="strict"))
        for (label, _), result in zip(runs, results):
            assert result == (0, b"", b""), (label, result)
    print(f"compiler rejections: {len(cases)} control, segment, index, import-address, stack and unsupported-feature errors preserve output with both AOTs")


if __name__ == "__main__":
    main()
