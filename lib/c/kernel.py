"""What a program has of C, which is what the kernel has (its Go and libc.wasm),
as JSON for the compiler: of what `shiton bind` wrote of lib/c, its numbers
and types and the functions of the kernel. A program is linked with no libc.a:
it calls the kernel's import, which is given the size after each pointer to a
struct of its.

    kernel.py <out.json> <names.json> <kernel.go> <kernel.c> <libc.wasm>

A function has "import" here: [[I, SIZE]...], each a size that goes before what C
gives as the I'th.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "libc"))
import symbols

# What gives a program memory of C's, or comes back where C's stack was: there is
# neither. And threads, which no program of the language has.
GONE = re.compile(r"malloc.*|calloc|realloc.*|free|(posix_)?memalign|aligned_alloc|valloc|mallopt|strn?dup|v?asprintf|m(un)?map|.*setjmp|.*longjmp|vfork"
                  r"|pthread_.*|__pthread_.*|mtx_.*|cnd_.*|tss_.*|thrd_.*|call_once|attach|iconv.*"
                  # What the kernel would write to after the call: what new makes moves.
                  r"|aio_.*|lio_listio|sem_.*|sigaltstack")

NUMBER, PLACE, TEXT = "i32", ["*mut", "u8"], ["*", "char"]

# What only the library calls: abstract name -> (kernel import symbol, params, result, collects).
OWN = {
    "gc_new": ("__kernel_gc_new", ["u32", ["*", "u8"]], PLACE, True),
    "gc_room": ("__kernel_gc_room", [PLACE, "u32"], "void", False),
    "gc_collect": ("__kernel_gc_collect", ["u32"], "void", True),
    "gc_manual": ("__kernel_gc_manual", ["u32"], "void", False),
    "gc_tags": ("__kernel_gc_tags", [PLACE], "void", False),
    "__kernel_strerror": ("__kernel_strerror", [NUMBER, PLACE, "u32"], "void", False),
}

DECLARED = re.compile(r"^KERNEL(?:_VOID|_NORETURN)?(_SIZED)?\((.*)\)$", re.M)
DIRECT = re.compile(r"^[^/\n#][^;\n]*?\b__kernel_(\w+)\(([^)]*)\)[^;\n]*\b__KERNEL\(\1\);", re.M)


def written(out):
    """JSON, a name a line."""
    groups = []

    for group, of in out.items():
        items = ["%s: %s" % (json.dumps(name), json.dumps(of[name])) for name in sorted(of)] if isinstance(of, dict) else [json.dumps(name) for name in of]
        ends = "{}" if isinstance(of, dict) else "[]"
        groups.append('"%s": %s\n%s\n%s' % (group, ends[0], ",\n".join(items), ends[1]))

    return "{\n%s\n}\n" % ",\n".join(groups)


def split(text):
    """What is between the commas that are in no brackets."""
    parts, deep = [""], 0

    for x in text:
        deep += (x in "([") - (x in ")]")

        if x == "," and not deep:
            parts.append("")
        else:
            parts[-1] += x

    return [part.strip() for part in parts]


def main():
    out, names, go, forwarders, libc_wasm = sys.argv[1:]
    of = json.load(open(names))
    kernels = set(re.findall(r'^\s*"(\w+)":\s+libc', open(go).read(), re.M))
    obj = symbols.Object(open(libc_wasm, "rb").read())

    for kind, flags, sym_name, _ in obj.symbols:
        if kind == symbols.FUNCTION and sym_name.startswith("__kernel_") and not (flags & symbols.UNDEFINED):
            kernels.add(sym_name[9:])

    functions = {}

    def size(t):
        if isinstance(t, str):
            return {"8": 1, "16": 2, "32": 4, "64": 8}.get(t[1:], 1)

        if t[0] == "struct":
            return of["structs"][t[1]]["size"]

        return t[1] * size(t[2]) if t[0] == "[]" else 4

    def sizeof(name):
        name = name.removeprefix("struct ").removeprefix("union ")
        return size(["struct", name] if name in of["structs"] else of["types"][name])

    text_all = open(forwarders).read()

    for sized, text in DECLARED.findall(text_all):
        *_, last = parts = split(text)
        name = parts[-4 if sized else -3]

        if name not in kernels or name not in of["functions"] or GONE.fullmatch(name):
            continue

        sizes, at = [], 0

        for arg in split(last[1:-1]) if last != "()" else []:
            if arg.startswith("sizeof("):
                sizes.append([at, sizeof(arg[7:-1])])
            else:
                at += 1

        functions[name] = {**of["functions"][name], "module": "kernel", "import": sizes}

    # Direct __kernel_X declarations (variadics and _Fork).
    EXTRA_SIZES = {
        "fcntl": [[3, 0]],
        "ioctl": [[3, 0]],
        "mq_open": [[3, sizeof("struct mq_attr")]],
    }

    for name, params_text in DIRECT.findall(text_all):
        if name in functions or name not in kernels or name not in of["functions"] or GONE.fullmatch(name):
            continue

        params = [p.strip() for p in split(params_text)] if params_text.strip() != "void" else []

        if name in EXTRA_SIZES:
            functions[name] = {**of["functions"][name], "module": "kernel", "import": EXTRA_SIZES[name]}
        elif not params or params[-1] == "va_list":
            functions[name] = {**of["functions"][name], "module": "kernel", "import": []}

    for name, (sym, params, result, collects) in OWN.items():
        assert sym in kernels, sym
        entry = {"params": [["", param] for param in params], "result": result, "module": "kernel", "import": []}

        if sym != name:
            entry["symbol"] = sym

        if collects:
            entry["collects"] = True

        functions[name] = entry

    open(out, "w").write(written({**of, "functions": functions, "vars": {}}))


if __name__ == "__main__":
    main()
