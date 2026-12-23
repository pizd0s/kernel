"""What the headers of a C library say, as JSON for sk.py: clang reads them, and
a program of .sk has the library with nothing said of it twice.

    c.py <clang> <out.json> <libc-include> [--of include.tar]
         [--with include.tar]... <header>...

What is declared in the files of --of, the library's own, is written, and with
none what is in libc-include; --with is what the library's headers include. Each
is a tar of include/, or the directory that is in. A type is a string, i8 to
u64, f32, f64, char, bool, void; or a list:

    ["struct", NAME]                 a union too
    ["*", T]  ["*mut", T]            to a const T, and to a T
    ["[]", COUNT, T]                 null for what has no length
    ["fn", [T...], RESULT, "..."]    the last for one of any arguments

out.json is of

    consts     NAME: [T, VALUE]      macros and members of enums: a number, a
                                     string's text, a pointer's number
    values     NAME: what else a macro is, {"call": F}, {"at": F} for *F(), or
               {"is": F}, another name of F
    functions  NAME: {"params": [[NAME, T]...], "result": T}, and what it has of
               "variadic", "never", "inline" (no library has it), "twice" (as
               setjmp) and "symbol", when that is another
    vars       NAME: T
    structs    NAME: {"size", "align", "fields": [[NAME, T, OFFSET]...]}, a bit
               field [NAME, T, BIT, WIDTH], BIT from the start of the struct;
               the fields of a member of no name are its struct's; the type of
               a member that has a name and no type's is STRUCT.MEMBER, that
               of a typedef's items TYPEDEF.item
    opaque     the structs whose fields nobody says
    types      NAME: T               of a typedef
    absent     NAME: why it is not above
"""
import json
import re
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "dev"))
import wasm

NUMBERS = {
    "_Bool": "bool", "bool": "bool", "char": "char", "signed char": "i8", "unsigned char": "u8", "short": "i16", "unsigned short": "u16",
    "int": "i32", "unsigned int": "u32", "long": "i32", "unsigned long": "u32", "long long": "i64", "unsigned long long": "u64",
    "float": "f32", "double": "f64", "long double": "f64", "void": "void", "__builtin_va_list": ["*mut", "u8"],
    "__size_t": "u32", "__ptrdiff_t": "i32", "__signed_size_t": "i32",
}
WORDS = re.compile(r"\w+|\.\.\.|[^\s\w]")
NAMELESS = re.compile(r"(struct|union|enum) (?:\w+::)*(?:\((?:unnamed|anonymous)[^)]*\)::)*\((?:unnamed|anonymous)[^)]* at ([^)]*)\)")
NEVER = " __attribute__((noreturn))"
MOVES = re.compile(r"\b__(?:LINE|FILE|DATE|TIME|COUNTER)__\b")
MARKER = re.compile(r'# \d+ "(.*)"')
LAYOUT = re.compile(r"^Type: (.*)\n+Layout: .*\n\s*Size:(\d+)\n.*\n\s*Alignment:(\d+)\n.*FieldOffsets: \[(.*)\]", re.M)
DEFINE = re.compile(r"#define (\w+)(\(.*?\))?(?: (.*))?$")
ESCAPE = re.compile(r"\\(x[0-9a-fA-F]+|[0-7]{1,3}|.)", re.S)
ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "a": "\a", "b": "\b", "f": "\f", "v": "\v"}


class Unknown(Exception):
    """A type the language has nothing for."""


# ---- types, as clang spells them


class Spelled:
    """A type of C's from its text, every typedef gone through, which types has
    with whether it is const. A struct of no
    name is said by its place, which nameless has the name we give it of; enums has the
    numbers the enums are."""

    def __init__(self, text, types, nameless, enums):
        self.names = {}
        self.words, self.at = WORDS.findall(NAMELESS.sub(self.nameless, text).replace(NEVER, "")), 0
        self.types, self.given, self.enums = types, nameless, enums

    def nameless(self, found):
        name = "nameless%d" % len(self.names)
        self.names[name] = found[2]
        return "%s %s" % (found[1], name)

    def sees(self, *words):
        return self.at < len(self.words) and self.words[self.at] in words

    def takes(self, *words):
        found = self.sees(*words)
        self.at += found
        return found

    def qualifiers(self):
        const = False

        while self.sees("const", "volatile", "restrict"):
            const = const or self.words[self.at] == "const"
            self.at += 1

        return const

    def type(self):
        """A type, and whether it is const."""
        const = self.qualifiers()

        if self.takes("struct", "union", "enum"):
            enum, name = self.words[self.at - 1] == "enum", self.words[self.at]
            self.at += 1
            base = self.enums.get(name, "u32") if enum else ["struct", self.given[self.names[name]] if name in self.names else name]
        else:
            first = self.at

            while self.at < len(self.words) and re.match(r"\w", self.words[self.at]) and not self.sees("const", "volatile", "restrict"):
                self.at += 1

            name = " ".join(self.words[first:self.at])
            base, fixed = self.types.get(name, (NUMBERS.get(name), False))
            const = const or fixed

            if base is None:
                raise Unknown("its type is of %s" % (name or " ".join(self.words)))

        const = self.qualifiers() or const
        return self.declared(base, const)

    def declared(self, base, const):
        """What stars, brackets and parameters make of a type."""
        while self.takes("*"):
            base, const = ["*" if const else "*mut", "u8" if base == "void" else base], self.qualifiers()

        inner = None

        if self.sees("(") and self.words[self.at + 1] in ("*", "(", "["):
            inner, deep = self.at + 1, 0

            while True:
                deep += self.sees("(") - self.sees(")")
                self.at += 1

                if not deep:
                    break

        counts = []

        while self.takes("["):
            counts.append(None if self.sees("]") else int(self.words[self.at]))
            self.at += not self.sees("]")
            self.at += 1

        for count in reversed(counts):
            base = ["[]", count, base]

        if self.takes("("):
            base = self.function(base)

        if inner is not None:
            end, self.at = self.at, inner
            base, const = self.declared(base, const)
            self.at = end

        return base, const

    def function(self, result):
        params, more = [], []

        while not self.takes(")"):
            if self.takes("..."):
                more = ["..."]
            else:
                params.append(self.type()[0])

            self.takes(",")

        return ["fn", [] if params == ["void"] else params, result, *more]


# ---- what clang is asked


class Headers:
    def __init__(self, clang, include, roots, own, headers):
        self.clang = [clang, *wasm.CFLAGS, "-std=gnu23", "-w", "-I", str(include), *(arg for root in roots for arg in ("-I", str(root)))]
        self.own = str(own)
        self.source = "".join("#include <%s>\n" % header for header in headers)
        self.types, self.structs, self.owned, self.absent = {}, {}, set(), {}
        self.records, self.layouts, self.places, self.nameless = {}, {}, {}, {}
        self.functions, self.vars, self.members, self.kinds, self.macros = {}, {}, [], {}, {}

    def says(self, text, *args, wrong=False):
        got = subprocess.run([*self.clang, "-xc", *args, "-"], input=text, capture_output=True, text=True)

        if got.returncode and not wrong:
            raise SystemExit("c.py: clang does not take the headers\n" + got.stderr)

        return got.stdout

    def tree(self, text, wrong=False):
        return json.loads(self.says(text, "-fsyntax-only", "-ferror-limit=0", "-Xclang", "-ast-dump=json", wrong=wrong))["inner"]

    def spelled(self, text):
        return Spelled(text, self.types, self.nameless, self.kinds).type()

    def typed(self, text):
        return self.spelled(text)[0]

    def laid(self, nodes):
        """How clang lays out each struct of the tree: its size, its alignment
        and the bit each of its fields begins at. It says them in the order it
        ends to read them in, after one of its own."""
        text = self.says(self.source, "-fsyntax-only", "-Xclang", "-fdump-record-layouts-complete", "-Xclang", "-fdump-record-layouts-simple")
        said = [(name, [int(n) for n in re.findall(r"\d+", " ".join(numbers))]) for name, *numbers in LAYOUT.findall(text) if "__NSConstantString" not in name]
        records = [record for node in nodes for record in complete(node)]

        if len(said) != len(records) or any(record.get("name") and record["name"] != name.split()[-1] for record, (name, _) in zip(records, said)):
            raise SystemExit("c.py: the layouts clang says are not of the structs it says")

        self.layouts = {record["id"]: (size // 8, align // 8, bits) for record, (_, (size, align, *bits)) in zip(records, said)}
        self.places = {record["id"]: found[2] for record, (name, _) in zip(records, said) if (found := NAMELESS.search(name))}

    # ---- the declarations

    def read(self):
        file, nodes = "", self.tree(self.source)
        self.laid(nodes)

        for node in nodes:
            # A place has its file when that is not the one of the place before.
            for place in places(node.get("loc", {})):
                file = place.get("file", file)

            if not node.get("isImplicit"):
                self.declared(node, file.startswith(self.own))

            for place in places({key: value for key, value in node.items() if key != "loc"}):
                file = place.get("file", file)

        self.defined()

    def declared(self, node, own):
        kind, name = node["kind"], node.get("name")

        if kind == "RecordDecl":
            if name:
                self.record(node, name, own)
            else:
                self.records[node["id"]] = node

            return

        if kind == "EnumDecl":
            members = [item for item in node.get("inner", ()) if item["kind"] == "EnumConstantDecl"]
            self.members += [item["name"] for item in members] if own else []
            self.kinds[name or node["id"]] = number(counted(item) or 0 for item in members)
            return

        try:
            if kind == "TypedefDecl":
                owned = owning(node)

                if owned in self.records:
                    self.record(self.records.pop(owned), name if node["type"]["qualType"].endswith(" " + name) else name + ".item", own)
                elif owned in self.kinds:
                    self.kinds[name] = self.kinds[owned]

                self.types[name] = self.spelled(node["type"]["qualType"])

                if own and self.types[name][0] != ["struct", name]:
                    self.owned.add(name)
            elif kind == "VarDecl" and own:
                self.vars[name] = self.typed(node["type"]["qualType"])
            elif kind == "FunctionDecl" and own:
                self.function(node, name)
        except Unknown as e:
            if own:
                self.absent[name] = str(e)

    def function(self, node, name):
        _, _, result, *variadic = self.typed(node["type"]["qualType"])
        inner = node.get("inner", ())
        has = {item["kind"] for item in inner}
        params = [[item.get("name", ""), self.typed(item["type"]["qualType"])] for item in inner if item["kind"] == "ParmVarDecl"]
        fn = self.functions.setdefault(name, {"params": params, "result": result})
        fn.update({
            **({"variadic": True} if variadic else {}),
            **({"never": True} if NEVER in node["type"]["qualType"] or has & {"C11NoReturnAttr", "NoReturnAttr", "CXX11NoReturnAttr"} else {}),
            **({"inline": True} if "CompoundStmt" in has else {}),
            **({"twice": True} if "ReturnsTwiceAttr" in has else {}),
            **({"symbol": node["mangledName"]} if node.get("mangledName", name) != name else {}),
        })

    def record(self, node, name, own):
        if not node.get("completeDefinition"):
            self.structs.setdefault(name, (own, None))
            return

        if node["id"] in self.places:
            self.nameless[self.places[node["id"]]] = name

        size, align, _ = self.layouts[node["id"]]
        self.structs[name] = own, {"size": size, "align": align, "fields": []}

        try:
            self.fields(node, name, own, 0, self.structs[name][1]["fields"])
        except Unknown as e:
            self.structs[name] = own, None

            if own:
                self.absent[name] = str(e)

    def fields(self, node, name, own, base, fields):
        """The fields of a struct that begins at a bit of the one they are of."""
        last, bits = None, iter(self.layouts[node["id"]][2])

        for item in node.get("inner", ()):
            if item["kind"] == "RecordDecl":
                last = item

                if item.get("name"):
                    self.record(item, item["name"], own)

            if item["kind"] != "FieldDecl":
                continue

            text, at, field = item["type"]["qualType"], base + next(bits), item.get("name")

            if last and not last.get("name") and NAMELESS.search(text):
                if not field:
                    self.fields(last, name, own, at, fields)
                    continue

                self.record(last, "%s.%s" % (name, field), own)
                fields.append([field, self.typed(text), at // 8])
            elif not item.get("isBitfield"):
                fields.append([field, self.typed(text), at // 8])
            elif field:
                fields.append([field, self.typed(text), at, int(next(x["value"] for x in item["inner"] if "value" in x))])

    # ---- the macros

    def defined(self):
        """The macros of the library's own files, as they are at the end."""
        own = False

        for line in self.says(self.source, "-E", "-dD").splitlines():
            marker, define = MARKER.match(line), DEFINE.match(line)

            if marker:
                own = marker[1].startswith(self.own)
            elif define and own:
                self.macros[define[1]] = define[2], define[3] or ""
            elif line.startswith("#undef "):
                self.macros.pop(line.split()[1], None)

    # ---- what C knows and the tree does not say

    def ask(self):
        """What the macros and the members of enums are: each is asked in a line
        of its own, and what is no value is an error of that line."""
        lines, wanted = [self.source], [*self.members]

        for name, (args, text) in self.macros.items():
            if args:
                self.absent[name] = "a macro of arguments"
            elif not even(text) or MOVES.search(text):
                self.absent[name] = "a macro, and no value"
            elif text and name not in self.functions and name not in self.vars:
                wanted.append(name)

        for i, name in enumerate(wanted):
            lines.append("__auto_type sk_is_%d = (%s);" % (i, name))
            lines.append("enum { sk_int_%d = (%s) };" % (i, name))
            lines.append("enum { sk_ptr_%d = (unsigned long)(%s) };" % (i, name))

        types, values, numbers = {}, {}, {}

        for node in self.tree("\n".join(lines) + "\n", wrong=True):
            if node["kind"] == "VarDecl" and node.get("name", "").startswith("sk_is_") and not node.get("isInvalid"):
                types[int(node["name"][6:])] = node["type"].get("desugaredQualType", node["type"]["qualType"])
                values[int(node["name"][6:])] = node["inner"][0]
            elif node["kind"] == "EnumDecl":
                for item in node.get("inner", ()):
                    if item.get("name", "").startswith("sk_") and (number := counted(item)) is not None:
                        numbers[item["name"]] = number

        return {name: self.constant(name, types.get(i), values.get(i), numbers.get("sk_int_%d" % i), numbers.get("sk_ptr_%d" % i)) for i, name in enumerate(wanted)}

    def constant(self, name, text, value, number, pointer):
        """What a macro or a member of an enum is: its group, and that."""
        if text is None:
            return "absent", "a macro, and no value"

        try:
            t = self.typed(text)
        except Unknown as e:
            return "absent", str(e)

        while value["kind"] in ("ParenExpr", "ImplicitCastExpr"):
            value = value["inner"][0]

        if value["kind"] == "StringLiteral" and value["value"].startswith('"'):
            return "consts", [["*", "char"], ESCAPE.sub(escaped, value["value"][1:-1])]

        if t in ("f32", "f64"):
            sign = 1

            while value["kind"] in ("ParenExpr", "UnaryOperator", "ImplicitCastExpr"):
                sign = -sign if value.get("opcode") == "-" else sign
                value = value["inner"][0]

            return ("consts", [t, sign * float(value["value"])]) if value["kind"] == "FloatingLiteral" else ("absent", "a number that is computed")

        if number is not None and not isinstance(t, list):
            return "consts", [t, number]

        if pointer is not None and isinstance(t, list):
            return "consts", [t, pointer]

        at = value["kind"] == "UnaryOperator" and value["opcode"] == "*"

        while at and value["kind"] in ("ParenExpr", "UnaryOperator"):
            value = value["inner"][0]

        called = value["inner"][0]["inner"][0] if value["kind"] == "CallExpr" and len(value["inner"]) == 1 else value

        if called["kind"] == "DeclRefExpr" and called["referencedDecl"]["kind"] == "FunctionDecl":
            return "values", {"is" if called is value else "at" if at else "call": called["referencedDecl"]["name"]}

        return "absent", "a macro of what is there as it runs"

    # ---- all of it

    def said(self):
        out = {group: {} for group in ("consts", "values", "functions", "vars", "structs", "opaque", "types", "absent")}

        for name, (group, what) in self.ask().items():
            out[group][name] = what

        out["functions"], out["vars"] = self.functions, self.vars
        out["structs"] = {name: of[1] for name, of in self.structs.items() if of[0] and of[1]}
        out["opaque"] = sorted(name for name, of in self.structs.items() if of[0] and not of[1])
        out["types"] = {name: self.types[name][0] for name in self.owned}
        out["absent"].update(self.absent)
        return out


def complete(node):
    """The structs under a node whose fields are said, as their ends come."""
    for item in node.get("inner", ()):
        yield from complete(item)

    if node.get("kind") == "RecordDecl" and node.get("completeDefinition"):
        yield node


def owning(node):
    """The struct or the enum of no name that a typedef says all of."""
    for item in node.get("inner", ()):
        found = item["decl"]["id"] if item.get("isTagOwned") else owning(item)

        if found:
            return found

    return None


def places(node):
    """The places of a node, in the order clang said them."""
    if isinstance(node, list):
        for item in node:
            yield from places(item)
    elif isinstance(node, dict):
        if "offset" in node:
            yield node

        for key, item in node.items():
            if key != "includedFrom":
                yield from places(item)


def number(values):
    """The type clang has an enum of these for."""
    values = [*values, 0]
    signed = min(values) < 0
    wide = max(values) >= 1 << (31 if signed else 32) or min(values) < -(1 << 31)
    return "%s%d" % ("i" if signed else "u", 64 if wide else 32)


def counted(node):
    """The number clang made of a member of an enum, or None."""
    while node.get("inner"):
        node = node["inner"][0]

        if node["kind"] == "ConstantExpr":
            return int(node["value"]) if "value" in node else None

    return None


def even(text):
    """Whether a macro's brackets are pairs: what else is after it stands."""
    text = re.sub(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'', "", text)
    return all(text.count(a) == text.count(b) for a, b in ("()", "[]", "{}")) and ";" not in text


def escaped(found):
    code = found[1]

    if code[0] == "x":
        return chr(int(code[1:], 16))

    return chr(int(code, 8)) if code[0] in "01234567" else ESCAPES.get(code, code)


def written(out):
    """JSON, a name a line."""
    groups = []

    for group, of in out.items():
        items = ["%s: %s" % (json.dumps(name), json.dumps(of[name])) for name in sorted(of)] if isinstance(of, dict) else [json.dumps(name) for name in of]
        ends = "{}" if isinstance(of, dict) else "[]"
        groups.append('"%s": %s\n%s\n%s' % (group, ends[0], ",\n".join(items), ends[1]))

    return "{\n%s\n}\n" % ",\n".join(groups)


def main(args):
    if len(args) < 4:
        raise SystemExit(__doc__)

    clang, output, include, *rest = args
    own, tars = None, []

    while rest and rest[0] in ("--of", "--with"):
        own = len(tars) if rest[0] == "--of" else own
        tars.append(rest[1])
        rest = rest[2:]

    with tempfile.TemporaryDirectory() as work:
        roots = [Path(tar).resolve() if Path(tar).is_dir() else Path(work) / str(i) for i, tar in enumerate(tars)]

        for tar, root in zip(tars, roots):
            if not Path(tar).is_dir():
                with tarfile.open(tar) as archive:
                    archive.extractall(root, filter="data")

        headers = Headers(clang, Path(include).resolve(), [root / "include" for root in roots], Path(include).resolve() if own is None else roots[own], rest)
        headers.read()
        text = written(headers.said())

    Path(output).parent.mkdir(parents=True, exist_ok=True)
    Path(output).write_text(text)


if __name__ == "__main__":
    main(sys.argv[1:])
