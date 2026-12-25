"""What a program with a GC has of C, which is what the kernel has itself, as
JSON for the compiler: of what c.py wrote of lib/c, its numbers and types and the
functions of the kernel's Go. Such a program is linked with nothing: it calls the
kernel's import, which is given the size after each pointer to a struct of its.

    kernel.py <out.json> <names.json> <kernel.go> <kernel.c>

A function has "import" here: [[I, SIZE]...], each a size that goes before what C
gives as the I'th.
"""
import json
import re
import sys

import c

# What gives a program memory of C's, or comes back where C's stack was: there is
# neither. And threads, which no program of the language has.
GONE = re.compile(r"malloc.*|calloc|realloc.*|free|(posix_)?memalign|aligned_alloc|valloc|mallopt|strn?dup|m(un)?map|.*setjmp|.*longjmp|v?fork|_Fork"
                  r"|pthread_.*|__pthread_.*|mtx_.*|cnd_.*|tss_.*|thrd_.*|call_once|attach|iconv.*"
                  # What the kernel would write to after the call: what new makes moves.
                  r"|aio_.*|lio_listio|sem_.*|sigaltstack|sigaction|signal")

NUMBER, PLACE, TEXT = "i32", ["*mut", "u8"], ["*", "char"]

# What only the library calls.
OWN = {
    "__kernel_gc_new": (["u32", ["*", "u8"]], PLACE),
    "__kernel_gc_room": ([PLACE, "u32"], "void"),
    "__kernel_gc_collect": (["u32"], "void"),
    "__kernel_gc_manual": (["u32"], "void"),
    "__kernel_strerror": ([NUMBER, PLACE, "u32"], "void"),
}

DECLARED = re.compile(r"^KERNEL(?:_VOID|_NORETURN)?(_SIZED)?\((.*)\)$", re.M)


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
    out, names, go, forwarders = sys.argv[1:]
    of = json.load(open(names))
    kernels = set(re.findall(r'^\s*"(\w+)":\s+libc', open(go).read(), re.M))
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

    for sized, text in DECLARED.findall(open(forwarders).read()):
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

        functions[name] = {**of["functions"][name], "import": sizes}

    for name, (params, result) in OWN.items():
        assert name in kernels, name
        functions[name] = {"params": [["", param] for param in params], "result": result, "import": []}

    open(out, "w").write(c.written({**of, "functions": functions, "vars": {}}))


if __name__ == "__main__":
    main()
