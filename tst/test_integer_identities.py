#!/usr/bin/env python3
"""Integer relations, algebraic identities and narrowing through raw Wasm.

    test_integer_identities.py <vm> <native-aot> <wazero> <rootfs>
"""
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import objects
import system


def leb(value, signed=False):
    result = bytearray()
    while True:
        byte = value & 127
        value >>= 7
        if value == 0 and (not signed or byte < 64) or signed and value == -1 and byte >= 64:
            return bytes(result + bytes([byte]))
        result.append(byte | 128)


def section(kind, body):
    return bytes([kind]) + leb(len(body)) + body


def signed(value, bits):
    value &= (1 << bits) - 1
    return value - (1 << bits) if value >= 1 << (bits - 1) else value


def constant(value, bits=32):
    return bytes([0x42 if bits == 64 else 0x41]) + leb(signed(value, bits), True)


def program():
    types, type_ids, functions, entry = [], {}, [], bytearray()
    checks = 0
    required = {}

    def signature(params, result):
        key = tuple(params), result
        if key not in type_ids:
            type_ids[key] = len(types)
            types.append(b"\x60" + leb(len(params)) + bytes(0x7e if bits == 64 else 0x7f for bits in params)
                         + (b"\0" if result is None else b"\1" + bytes([0x7e if result == 64 else 0x7f])))
        return type_ids[key]

    def add(params, result, body, samples, expected):
        nonlocal checks
        index = len(functions)
        functions.append((signature(params, result), b"\0" + body + b"\x0b"))
        for args in samples:
            entry.extend(b"".join(constant(value, bits) for value, bits in zip(args, params)))
            entry.extend(b"\x10" + leb(index) + constant(expected(*args), result))
            entry.extend(bytes([0x52 if result == 64 else 0x47]) + b"\x04\x40\0\x0b")
            checks += 1

    x, y = b"\x20\0", b"\x20\1"
    for bits in (32, 64):
        mask = (1 << bits) - 1
        values = (0, 1, 3, (1 << (bits - 1)) - 1, 1 << (bits - 1), mask - 1, mask)
        samples = [(value,) for value in values]
        for operation in range(4):
            is_signed, remainder = operation in (0, 2), operation >= 2
            divisors = (1, 2, 3, 7, 8, 10, -2, -3, -7, -8, -10, (1 << (bits - 1)) - 1, 1 << (bits - 1), mask)
            if bits == 32:
                divisors += (5, 6, 14, 641, 65537, (1 << 30) + 1, (1 << 31) - 39)
            else:
                divisors += (1 << 31, 1 << 32, -(1 << 31), -(1 << 32))
            for divisor in divisors:
                divisor &= mask
                denominator = signed(divisor, bits) if is_signed else divisor
                probes = list(values)
                if bits == 32 and not is_signed:
                    # Probe both sides of the first and last multiples.
                    # For d = 7 the adjusted UINT32_MAX needs 33 bits.
                    for multiple in (divisor, mask // divisor * divisor):
                        probes.extend(v for v in (multiple - 1, multiple, multiple + 1) if v <= mask)
                    if operation == 1 and divisor in (3, 7):
                        # Each rounding direction ends with one 64-bit shift by 33.
                        required[f"f{len(functions)}"] = rb"[\x48-\x4f]\xc1[\xe8-\xef]\x21"
                valid = [(value,) for value in dict.fromkeys(probes)
                         if not (is_signed and not remainder and denominator == -1 and value == 1 << (bits - 1))]

                def expected(value):
                    numerator = signed(value, bits) if is_signed else value
                    quotient = abs(numerator) // abs(denominator)
                    if (numerator < 0) != (denominator < 0):
                        quotient = -quotient
                    return numerator - quotient * denominator if remainder else quotient

                add([bits], bits, x + constant(divisor, bits) + bytes([(0x7f if bits == 64 else 0x6d) + operation]), valid, expected)
        # Logical shift counts wrap modulo the operand width. Clear
        # either a known zero bit or the highest bit that can survive.
        for amount in (1, 7, 8, 15, 16, 23, 24, 31, 32, 63, 64, 65):
            shift = amount % bits
            limit = mask >> shift
            for kept in (limit, limit >> 1):
                body = x + constant(amount, bits) + bytes([0x88 if bits == 64 else 0x76])
                body += constant(kept, bits) + bytes([0x83 if bits == 64 else 0x71])
                add([bits], bits, body, samples, lambda a: (a >> shift) & kept)
        for kept in (1, 0x80000001, 0xfffffffe):
            body = x + bytes([0x50 if bits == 64 else 0x45]) + constant(kept) + b"\x71"
            add([bits], 32, body, samples, lambda a: int(a == 0) & kept)
        predicates = (lambda a, b: a == b, lambda a, b: a != b,
                      lambda a, b: signed(a, bits) < signed(b, bits), lambda a, b: a < b,
                      lambda a, b: signed(a, bits) > signed(b, bits), lambda a, b: a > b,
                      lambda a, b: signed(a, bits) <= signed(b, bits), lambda a, b: a <= b,
                      lambda a, b: signed(a, bits) >= signed(b, bits), lambda a, b: a >= b)
        for relation, predicate in enumerate(predicates):
            for inversions in (1, 2):
                body = x + y + bytes([(0x51 if bits == 64 else 0x46) + relation]) + b"\x45" * inversions
                add([bits, bits], 32, body, [(a, b) for a in values for b in values],
                    lambda a, b: int(bool(predicate(a, b)) ^ bool(inversions % 2)))

            add([bits], 32, x + x + bytes([(0x51 if bits == 64 else 0x46) + relation]), samples,
                lambda a: int(predicate(a, a)))
            add([bits], 32, x + constant(0, bits) + bytes([(0x51 if bits == 64 else 0x46) + relation]), samples,
                lambda a: int(predicate(a, 0)))
        add([bits], 32, x + bytes([0x50 if bits == 64 else 0x45]) + b"\x45", samples, lambda a: int(a != 0))
        offset = 0x7c if bits == 64 else 0x6a
        for opcode, kind, constants in ((0, "add", (0,)), (1, "sub", (0,)), (2, "mul", (0, 1, 2, 4, 8, mask)),
                                        (7, "and", (0, mask)), (8, "or", (0, mask)), (9, "xor", (0, mask))):
            for value in constants:
                for reverse in (False, True):
                    left, right = (constant(value, bits), x) if reverse else (x, constant(value, bits))
                    def expected(a):
                        left_value, right_value = (value, a) if reverse else (a, value)
                        return {"add": left_value + right_value, "sub": left_value - right_value,
                                "mul": left_value * right_value, "and": left_value & right_value,
                                "or": left_value | right_value, "xor": left_value ^ right_value}[kind] & mask
                    add([bits], bits, left + right + bytes([offset + opcode]), samples, expected)
            if kind in ("sub", "and", "or", "xor"):
                add([bits], bits, x + x + bytes([offset + opcode]), samples,
                    lambda a: a if kind in ("and", "or") else 0)
        # Immediate shifts and rotates include real movement and counts
        # reduced modulo the width, including all high bits set.
        for opcode in range(10, 15):
            for amount in (0, 1, 7, bits - 1, bits, mask - (bits - 1)):
                def shifted(a):
                    n = amount % bits
                    if opcode == 10:
                        return (a << n) & mask
                    if opcode == 11:
                        return signed(a, bits) >> n
                    if opcode == 12:
                        return a >> n
                    if opcode == 13:
                        return ((a << n) | (a >> (-n % bits))) & mask
                    return ((a >> n) | (a << (-n % bits))) & mask
                add([bits], bits, x + constant(amount, bits) + bytes([offset + opcode]), samples, shifted)
        for opcode in (3, 4, 5, 6):
            add([bits], bits, x + constant(1, bits) + bytes([offset + opcode]), samples,
                lambda a: a if opcode in (3, 4) else 0)

    operations = ((0x7c, lambda a, b: a + b), (0x7d, lambda a, b: a - b), (0x7e, lambda a, b: a * b),
                  (0x83, lambda a, b: a & b), (0x84, lambda a, b: a | b), (0x85, lambda a, b: a ^ b),
                  (0x86, lambda a, b: a << (b & 63)))
    values = (0, 1, 0x7fffffff, 0x80000000, 0xffffffff)
    for opcode, operation in operations:
        for extend in (0xac, 0xad):
            body = x + bytes([extend]) + y + bytes([extend, opcode, 0xa7])
            def expected(a, b):
                left, right = (signed(a, 32), signed(b, 32)) if extend == 0xac else (a, b)
                return operation(left, right) & 0xffffffff
            add([32, 32], 32, body, [(a, b) for a in values for b in values], expected)

    for extend in (0xac, 0xad):
        samples = [(value,) for value in values]
        add([32], 32, x + bytes([extend, 0xa7]), samples, lambda a: a)
        for kept in (0xffffffff, 0x461bffffffff, 0xffff7fff, 0x461b7fffffff):
            body = x + bytes([extend]) + constant(kept, 64) + b"\x83"
            add([32], 64, body, samples, lambda a: (signed(a, 32) if extend == 0xac else a) & kept)
        # An unsigned extension and the high half can be added in
        # place of OR. A shift by 31 still has a possible overlap.
        for amount in (31, 32, 33):
            body = x + bytes([extend]) + y + b"\xad" + constant(amount, 64) + b"\x86\x84"
            add([32, 32], 64, body, [(a, b) for a in values for b in values],
                lambda a, b: (signed(a, 32) if extend == 0xac else a) | (b << amount))
        for amount in (1, 31, 32, 63):
            body = x + bytes([extend]) + constant(amount, 64) + b"\x86\xa7"
            add([32], 32, body, samples,
                lambda a: ((signed(a, 32) if extend == 0xac else a) << amount) & 0xffffffff)

    image = bytes((i * 37 + 129) % 256 for i in range(1024))
    for width, opcode in ((2, 0x2f), (4, 0x28)):
        for amount in ((8,) if width == 2 else (16, 24)):
            body = x + bytes([opcode, 0, 0]) + constant(amount) + b"\x76"
            add([32], 32, body, [(1024 + i,) for i in range(0, len(image) - width, 7)],
                lambda address: int.from_bytes(image[address - 1024:address - 1024 + width], "little") >> amount)

    # Load once, branch on the value, then mask it in a different
    # block. The high bits of a signed load and every unmasked bit of
    # the low bytes distinguish redundant and necessary masks.
    removed = {}
    addresses = [(1024 + i, 0) for i in range(32)] + [(4096, 0)]
    for bits, width, opcode in ((32, 1, 0x2c), (32, 2, 0x2e), (64, 1, 0x30), (64, 2, 0x32), (64, 4, 0x34)):
        low = (1 << (width * 8)) - 1
        high = (0x461b << (width * 8)) & ((1 << bits) - 1)
        for signed_load in (False, True):
            load = x + bytes([opcode if signed_load else opcode + 1, 0, 0])
            first = load + b"\x22\1" + (b"\x45" if bits == 32 else b"\x50")
            first += b"\x04\x40" + constant(7, bits) + b"\x0f\x0b"
            for keep in (low, high | low, (high | low) ^ 1, (high | low) ^ (low // 2 + 1)):
                def masked(address, unused):
                    offset = address - 1024
                    value = int.from_bytes(image[offset:offset + width], "little", signed=signed_load)
                    return value & keep if value else 7

                if not signed_load and keep == (high | low):
                    removed[f"f{len(functions)}"] = keep.to_bytes(8 if width == 4 else 4, "little")
                body = first + y + constant(keep, bits) + (b"\x71" if bits == 32 else b"\x83")
                add([32, bits], bits, body, addresses, masked)

    # Reuse a single unsigned comparison over an inversion between selects.
    a, b = b"\x20\2", b"\x20\3"
    choose = a + constant(1) + b"\x6a" + b + x + y + b"\x4b\x22\0\x1b"
    choose += b + a + b + constant(-1) + b"\x73\x6a" + x + b"\x1b\x6a"
    required[f"f{len(functions)}"] = rb"\xf7[\xd0-\xd7]"
    add([32] * 4, 32, choose, [(i, j, 0x81234567, k) for i in (0, 7, 0xffffffff) for j in (0, 7, 8)
                              for k in (0, 1, 0x7fffffff, 0xffffffff)],
        lambda i, j, u, v: u + 1 + v if i > j else v + u + ~v)

    # Move bytes with disjoint shifts and masks. One different input,
    # an incomplete mask or a repeated destination invalidates the swap.
    for bits in (32, 64):
        base = 0x7c if bits == 64 else 0x6a
        last = bits - 8
        pairs = [(value, ~value) for value in (0, 0x0123456789abcdef, -1, 0x8081828384858687)]
        for change in ("", "input", "mask", "repeat"):
            leaves = []
            for shift in range(0, bits, 8):
                i = 0 if change == "repeat" and shift == 8 else shift
                leaf = y if change == "input" and i == 8 else x
                if i not in (0, last):
                    keep = 0x7f if change == "mask" and i == 8 else 0xff
                    leaf += constant(keep << i, bits) + bytes([base + 7])
                leaf += constant(abs(last - 2 * i), bits) + bytes([base + (10 if 2 * i < last else 12)])
                leaves.append(leaf)
            while len(leaves) > 1:
                op = bytes([base if len(leaves) > 2 else base + 8])
                leaves = [l + r + op for l, r in zip(leaves[::2], leaves[1::2])]

            def expected_swap(left, right):
                data = bytearray((left >> i) & 255 for i in range(0, bits, 8))
                if change == "input":
                    data[1] = (right >> 8) & 255
                if change == "mask":
                    data[1] &= 127
                if change == "repeat":
                    data[0] = 2 * data[0] & 255
                    data[1] = 0
                return int.from_bytes(data, "big")

            if not change:
                required[f"f{len(functions)}"] = rb"\x0f[\xc8-\xcf]"
            add([bits, bits], bits, leaves[0], pairs, expected_swap)

    # The same four half-products as multiplyWide. Perturbing one carry
    # or cross product must also perturb the result.
    half, count = constant(0xffffffff, 64), constant(32, 64)
    xl, yl = x + half + b"\x83", y + half + b"\x83"
    xh, yh = x + count + b"\x88", y + count + b"\x88"
    edges = [0, 1, 2**32 - 1, 2**32, 2**32 + 1, 2**63, 2**64 - 1, 0xfedcba9876543210]
    for change in ("", "carry", "cross"):
        p = xl + yl + b"\x7e"
        t = p + count + b"\x88" + xl + yh + b"\x7e\x7c"
        u = t + half + b"\x83" + xh + (xl if change == "cross" else yl) + b"\x7e\x7c"
        hi = xh + yh + b"\x7e" + (p if change == "carry" else t) + count + b"\x88\x7c" + u + count + b"\x88\x7c"
        lo = u + count + b"\x86" + p + half + b"\x83\x7c"

        def expected_product(left, right):
            product = left * right
            if change == "cross":
                product += ((left >> 32) * ((left & 0xffffffff) - (right & 0xffffffff))) << 32
            if change == "carry":
                partial = (left & 0xffffffff) * (right & 0xffffffff)
                carry = (partial >> 32) + (left & 0xffffffff) * (right >> 32)
                product += ((partial >> 32) - (carry >> 32)) << 64
            return product ^ (product >> 64)

        if not change:
            required[f"f{len(functions)}"] = rb"[\x48\x49]\xf7[\xe0-\xe7]"
        add([64, 64], 64, hi + lo + b"\x85", [(i, j) for i in edges for j in edges], expected_product)

    # Replicating one indexed bit works for both shifts. A two-bit
    # mask or subtraction from a nonzero value needs the original math.
    for bits, opcode in ((32, 0x6a), (64, 0x7c)):
        mask = (1 << bits) - 1
        edges = (0, 1, 0xaa55aa55aa55aa55 & mask, mask >> 1, 1 << (bits - 1), mask)
        counts = (0, 1, bits - 1, bits, bits + 3, 3 * bits + 1, mask)
        for arithmetic in (False, True):
            shift = x + y + bytes([opcode + (11 if arithmetic else 12)])
            for keep, start in ((1, 0), (3, 0), (1, 7)):
                code = constant(start, bits) + shift + constant(keep, bits) + bytes([opcode + 7, opcode + 1])
                if keep == 1 and start == 0:
                    required[f"f{len(functions)}"] = rb"\x0f\xa3[\xc0-\xff]"

                def expected_mask(value, count):
                    shifted = (signed(value, bits) if arithmetic else value) >> (count % bits)
                    return start - (shifted & keep)

                add([bits, bits], bits, code, [(a, b) for a in edges for b in counts], expected_mask)

        add([bits], bits, constant(0, bits) + x + bytes([opcode + 1]), [(a,) for a in edges], lambda a: -a)

        # A register mask may zero-extend a byte or word. Keep the
        # input live as well, and test setting or clearing one mask bit.
        for width, movzx in ((8, 0xb6), (16, 0xb7)):
            low = (1 << width) - 1
            samples = [(a,) for a in (*edges, low, low + 1, 1 << (width - 1), low * 3)]
            for keep in (low, low ^ 1, low | (1 << (width + 1))):
                part = x + constant(keep, bits) + bytes([opcode + 7])
                add([bits], bits, part, samples, lambda a: a & keep)
                if keep == low:
                    required[f"f{len(functions)}"] = bytes([0x0f, movzx]) + rb"[\xc0-\xff]"
                add([bits], bits, part + x + bytes([opcode]), samples, lambda a: (a & keep) + a)

        # A byte or halfword load cannot be widened into the multiply.
        for load, width in ((0x28 if bits == 32 else 0x29, bits // 8), (0x2d if bits == 32 else 0x31, 1)):
            for factor in (3, -17, 255, 0x7fffffff, 0x80000001):
                code = x + bytes([load, 0, 0]) + constant(factor, bits) + bytes([opcode + 2])
                if width * 8 == bits and factor == 255:
                    required[f"f{len(functions)}"] = rb"\x69[\x00-\xbf][\x00-\xff]{0,5}\xff\x00\x00\x00"
                add([32], bits, code, [(1024 + i,) for i in range(0, 64, 3)] + [(65536 - width,)],
                    lambda address: int.from_bytes(image[address - 1024:address - 1024 + width], "little") * factor)

        # A store between the load and multiply must not change its input.
        load, store = (0x28, 0x36) if bits == 32 else (0x29, 0x37)
        code = x + bytes([load, 0, 0]) + y + constant(7, bits) + bytes([store, 0, 0])
        code += constant(255, bits) + bytes([opcode + 2])
        address = 4096 + bits
        add([32, 32], bits, code, [(address, address)], lambda p, q: 0)

    # Eight distinct leaves grow the expression table using the
    # same prefix. A value from one leaf cannot supply a sibling,
    # even when the arithmetic and destination address match.
    def tree(bit, path):
        if bit:
            test = y + constant(bit) + b"\x71\x04\x7f"
            return test + tree(bit >> 1, path | bit) + b"\x05" + tree(bit >> 1, path) + b"\x0b"
        expression = x
        for i in range(24):
            expression += constant(16777619) + b"\x6c" + constant(37 * i + 1) + b"\x73"
        address = b"\x20\2"
        return address + expression + constant(path) + b"\x6a\x36\2\0" + address + b"\x28\2\0"

    def leaf(value, path, address):
        for i in range(24):
            value = (value * 16777619 ^ (37 * i + 1)) & 0xffffffff
        return value + path

    paths = [(value, path, 2048 + path) for value in (0, 1, 0x80000000, 0xffffffff) for path in range(8)]
    add([32, 32, 32], 32, tree(4, 0), paths, leaf)

    functions.append((signature([], None), b"\0" + bytes(entry) + b"\x0b"))
    module = b"\0asm\1\0\0\0" + section(1, leb(len(types)) + b"".join(types))
    module += section(3, leb(len(functions)) + b"".join(leb(typ) for typ, _ in functions))
    module += section(5, b"\1\0\1")
    module += section(7, b"\1\6_start\0" + leb(len(functions) - 1))
    module += section(10, leb(len(functions)) + b"".join(leb(len(body)) + body for _, body in functions))
    module += section(11, b"\1\0" + constant(1024) + b"\x0b" + leb(len(image)) + image)
    return module, checks, removed, required


def main():
    vm, native, wazero, rootfs = sys.argv[1:]
    data, checks, removed, required = program()
    with tempfile.TemporaryDirectory(prefix="pizdos-integer-identities-") as directory:
        work = Path(directory)
        source, compiled, embedded = [work / name for name in ("input.wasm", "native.o", "embedded.o")]
        source.write_bytes(data)
        result = subprocess.run([wazero, "-interpreter", str(source)], capture_output=True, timeout=60)
        assert result.returncode == 0 and result.stdout == b"", result
        for strict in (False, True):
            env = dict(os.environ, VM_MEMORY_TAIL="strict" if strict else "optimized", VM_TAIL_PROFILE="")
            result = subprocess.run([native, *(["--strict"] if strict else [])], input=data, capture_output=True, env=env, timeout=60)
            assert result.returncode == 0, result.stderr
            compiled.write_bytes(result.stdout)
            obj = objects.read(compiled)
            functions = {name: obj.text[a:b] for name, a, b in obj.functions if name in removed or name in required}
            assert functions.keys() == removed.keys() | required.keys()
            for name, pattern in required.items():
                assert re.search(pattern, functions[name]), (strict, name, pattern, functions[name].hex())
            for name, marker in removed.items():
                assert marker not in functions[name], (strict, name, marker.hex(), functions[name].hex())
            result = subprocess.run([vm, "-o", str(embedded), str(source)], capture_output=True, env=env, timeout=60)
            assert result.returncode == 0 and embedded.read_bytes() == compiled.read_bytes(), result
            [result] = system.run(vm, rootfs, [("input", data, [], b"")], env=env)
            assert result == (0, b"", b""), result
    print(f"integer identities: {checks} signed/unsigned relations, constant divisions, modular identities and narrowing agree with wazero and both AOTs")


if __name__ == "__main__":
    main()
