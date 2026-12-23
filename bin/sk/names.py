"""What C has, as bin/sk/c.py wrote it down of the headers of libraries: all of
them are one c., and a type of C's is one of ours. A pointer of C's may be null,
a const char* is a cstr, and what a function is given of is c.fn(...), the code
of a function of a name and nothing it goes through."""
import json
from dataclasses import dataclass
from pathlib import Path

from kinds import BOOL, CSTR, INTS, VOID, Type, bits, maybe, pointer
from source import Token
from syntax import Node

PLAIN = {**INTS, "char": INTS["u8"], "bool": BOOL, "void": VOID, "f32": Type("float", "f32"), "f64": Type("float", "f64")}
VALUES, TYPES = ("functions", "consts", "values", "vars"), ("types", "structs", "opaque")


# What an exported main(args: []cstr) -> i32 is to C.
MAIN = {"params": [["argc", "i32"], ["argv", ["*", ["*", "char"]]]], "result": "i32"}


def exported(program):
    """What C has of a program, as what a program has of C is written."""
    names = [fn.item.exported for fns in program.functions.values() for fn in fns if fn.item.exported]
    return {**{group: {} for group in (*VALUES, *TYPES, "absent")}, "functions": dict.fromkeys(names, MAIN)}


@dataclass
class Layout:
    """Where the fields of a struct of C's are: at bytes, or at which bits and
    how many. One is plain when its fields, one after another, are there."""
    size: int
    align: int
    at: dict
    bits: dict
    plain: bool
    opaque: bool = False


class Names:
    def __init__(self, paths=()):
        self.of = {group: {} for group in (*VALUES, *TYPES, "absent")}
        self.twice = set()

        for path in paths:
            read = json.loads(Path(path).read_text())

            for group, of in self.of.items():
                got = read[group] if isinstance(read[group], dict) else dict.fromkeys(read[group])
                self.twice |= {name for name in of.keys() & got.keys() if of[name] != got[name] and group != "absent"}
                of.update(got)

    def find(self, name, groups, token):
        """What a c.NAME is among some groups: which, and what is said of it."""
        name = name.removeprefix("c.")

        for group in groups:
            if name in self.of[group]:
                if name in self.twice:
                    token.error("two libraries have a c.%s, and each its own" % name)

                return group, self.of[group][name]

        return None

    def none(self, name, token):
        """The error for a name that is not there."""
        why = self.of["absent"].get(name.removeprefix("c."))
        token.error("%s is %s" % (name, why) if why else "C has no %s" % name)

    def type(self, t):
        """A type of C's: of a struct only its name is looked at."""
        if isinstance(t, str):
            return PLAIN[t]

        kind, *of = t

        if kind == "struct":
            return Type("struct", "c." + of[0])

        if kind == "[]":
            return Type("array", of=(self.type(of[1]),), count=of[0] or 0)

        if kind == "fn":
            return Type("function", "c.fn", (self.type(of[1]), *(self.type(x) for x in of[0])), count=len(of) - 2)

        if of[0] == "char" and kind == "*":
            return maybe(CSTR)

        to = self.type(of[0])
        return maybe(to if to.kind == "function" else pointer(to, kind == "*mut"))

    def struct(self, name):
        """A struct as the program's are, and its layout."""
        token = Token("ident", name)
        said = self.of["structs"].get(name.removeprefix("c."))
        # One of a library whose names are not given says nothing.
        said = said and None not in [self.room(field[1]) for field in said["fields"]] and said
        fields = [(Token("ident", field[0]), Node("known", token, {"type": self.type(field[1])})) for field in said["fields"]] if said else []
        return Node("struct", token, {"name": name, "types": [], "fields": fields, "extern": False, "layout": self.layout(said)})

    def layout(self, said):
        if not said:
            return Layout(0, 1, {}, {}, False, opaque=True)

        at = {field[0]: field[2] for field in said["fields"] if len(field) == 3}
        places = {field[0]: (field[2], field[3]) for field in said["fields"] if len(field) == 4}
        end, most = 0, 1

        for name, t, where, *_ in said["fields"]:
            size, align = self.room(t)
            most = max(most, align)
            end = -(-end // align) * align
            end = end + size if end == where and size else said["size"] + 1

        return Layout(said["size"], said["align"], at, places, not places and most == said["align"] and -(-end // most) * most == said["size"])

    def room(self, t):
        """How many bytes a type of C's takes, and what they are aligned to; None
        when it is not known."""
        if isinstance(t, str):
            size = {"char": 1, "bool": 1, "f32": 4, "f64": 8}.get(t) or bits(PLAIN[t]) // 8
            return size, size

        if t[0] == "struct":
            said = self.of["structs"].get(t[1])
            return said and (said["size"], said["align"])

        if t[0] == "[]":
            of = self.room(t[2])
            return of and (of[0] * (t[1] or 0), of[1])

        return 4, 4
