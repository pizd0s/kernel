#!/usr/bin/env python3
"""Tagged unions, which the language has none of: a description of some as .sk,
for a program with a GC.

    unions.py IN.tu OUT.sk [SHITON]

SHITON is the compiler, which writes what is made in the style: with none it is
in no style, and is for a compiler that is told so.
A .tu is Python, with one name in it:

    union("Step",
        doc="What is done.",
        fields=["line: u32"],
        variants={
            "Assign": ["to: *Value", "value: *Value"],
            "Loop": ["body: Vec<Step>"],
            "Stop": [],
        },
        choose=["fn write(w: *mut Writer, s: *Step, deep: u32) throws"],
    )

Of it there is a struct of each variant, which new makes, and one of the union,
a value of what it is and of its own fields, kept anywhere: one of zeros is none
of the variants.

    s = asStep(new Assign(to, value), line)
    if loop = s.asLoop():               // ?*mut Loop

A function that is to choose is written as many times as there are variants, one
of a *Loop, and so on, in place of the *Step; what is written here is the one of
a *Step, which calls that of what it is. A variant that has none is an error of
the compiler, and the end of the program is what a union of none comes to.
"""
import re
import subprocess
import sys
from pathlib import Path

NAME = re.compile(r"[A-Z][A-Za-z0-9]*")
FIELD = re.compile(r"([a-z][A-Za-z0-9]*): (.+)")
HEAD = re.compile(r"fn ([a-z]\w*)\((.*?: .*?)\)((?: throws)?(?: -> (.+))?)")


class Unions:
    """What is written of the unions of a file."""

    def __init__(self, path):
        self.path, self.out, self.names = path, [], set()

    def named(self, name):
        if not NAME.fullmatch(name) or name in self.names:
            raise SystemExit("%s: %s is no name of a struct, or is one already" % (self.path, name))

        self.names.add(name)
        return name

    def fields(self, of, fields):
        got = [FIELD.fullmatch(field) for field in fields]

        if None in got:
            raise SystemExit("%s: %s: %s is no field, NAME: TYPE" % (self.path, of, fields[got.index(None)]))

        return [match.groups() for match in got]

    def comment(self, doc):
        return "".join("// %s\n" % line for line in doc.splitlines())

    def struct(self, name, fields, doc=""):
        self.out.append(self.comment(doc) + "struct %s:\n%s" % (name, "".join("    %s: %s\n" % field for field in fields)))

    def union(self, name, variants, fields=(), choose=(), doc=""):
        own = self.fields(self.named(name), fields)
        said = {self.named(variant): self.fields(variant, of) for variant, of in variants.items()}

        for variant, of in said.items():
            # A struct has a field: one of a variant that says nothing is this.
            self.struct(variant, of or [("nothing", "bool")])

        self.struct(name, [("is", "Any"), *own], doc)

        takes, gives = "".join(", %s: %s" % field for field in own), "".join(", %s" % field for field, _ in own)

        for variant in said:
            self.out.append("fn as%s(is: *mut %s%s) -> %s:\n    return %s(is.any()%s)\n" % (name, variant, takes, name, name, gives))
            self.out.append("fn as%s(u: *%s) -> ?*mut %s:\n    return u.is.as<%s>()\n" % (variant, name, variant, variant))

        for head in choose:
            self.choice(name, said, head)

    def choice(self, name, variants, head):
        """The function of a head, which calls the one of what a union is."""
        found = HEAD.fullmatch(head)

        if not found:
            raise SystemExit("%s: %s: a function that chooses is fn NAME(NAME: TYPE, ...) throws -> TYPE" % (self.path, head))

        params, types = zip(*(field.split(": ", 1) for field in split(found[2])))
        which = [i for i, t in enumerate(types) if t in ("*" + name, "*mut " + name)]

        if len(which) != 1:
            raise SystemExit("%s: %s: a function that chooses is given one *%s" % (self.path, head, name))

        u, x, gives = params[which[0]], "x", "return " if found[4] else ""

        while x in params:
            x += "x"

        args = ", ".join(x if i == which[0] else param for i, param in enumerate(params))
        lines = [head + ":"]

        for variant in variants:
            lines += ["    if %s = %s.as%s():" % (x, u, variant), "        %s%s(%s)" % (gives, found[1], args)] + ["        return"] * (not gives) + [""]

        self.out.append("\n".join([*lines, '    fatal("sk: a %s of none")\n' % name]))


def split(params):
    """The parameters of a function: a comma in the brackets of a type is that's."""
    out, depth = [""], 0

    for x in re.findall(r"->|.", params):
        depth += (x in ("(", "<", "[")) - (x in (")", ">", "]"))

        if x == "," and not depth:
            out.append("")
        else:
            out[-1] += x

    return [one.strip() for one in out]


def write(path, text):
    unions = Unions(path)
    exec(compile(text, path, "exec"), {"union": unions.union})  # noqa: S102
    return "// Of %s, by bin/shiton/unions.py: not to be edited.\n\n\n%s" % (Path(path).name, "\n\n".join(unions.out))


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4):
        raise SystemExit(__doc__)

    source, output, *shiton = sys.argv[1:]
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    Path(output).write_text(write(source, Path(source).read_text()))

    if shiton:
        sys.exit(subprocess.run([*shiton, "--style", output], check=False).returncode)
