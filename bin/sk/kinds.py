"""The types of a program. Two that are the same are equal."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Type:
    """kind: int, float (C's: nothing is done to one), bool, void, cstr, struct,
    pointer, maybe, slice, array, tuple, function (one C is given is named c.fn,
    and is of a count when it takes any arguments), letter (one of a generic's),
    and what a value of no type yet is: number, null, list, name (of functions),
    lambda (a function of none)."""
    kind: str
    name: str = ""
    of: tuple = ()
    mut: bool = False
    count: int = 0
    throws: bool = False

    @property
    def to(self):
        return self.of[0]

    def __str__(self):
        of = [str(t) for t in self.of]

        if self.kind == "pointer":
            return "*%s%s" % ("mut " if self.mut else "", of[0])

        if self.kind == "slice":
            return "[]%s%s" % ("mut " if self.mut else "", of[0])

        if self.kind == "array":
            return "[%d]%s" % (self.count, of[0])

        if self.kind == "maybe":
            return "?" + of[0]

        if self.kind == "tuple":
            return "(%s)" % ", ".join(of)

        if iterated(self):
            return "Iter<%s>" % iterated(self)

        if self.kind == "function":
            return "%s(%s)%s%s" % (self.name or "fn", ", ".join(of[1:] + ["..."] * self.count), " throws" if self.throws else "", "" if self.of[0] == VOID else " -> " + of[0])

        if self.kind == "struct" and of:
            return "%s<%s>" % (self.name, ", ".join(of))

        return self.name or {"number": "a number", "null": "null", "list": "a list", "name": "a function", "lambda": "a function"}[self.kind]


VOID, BOOL, CSTR = Type("void", "void"), Type("bool", "bool"), Type("cstr", "cstr")
INTS = {name: Type("int", name) for name in ("i8", "i16", "i32", "i64", "u8", "u16", "u32", "u64")}
I32, U32 = INTS["i32"], INTS["u32"]
# One target, wasm32: a size is a u32, by another name.
NAMED = {**INTS, "usize": U32, "isize": I32, "bool": BOOL, "void": VOID, "cstr": CSTR}
NUMBER, NULL, LIST, LAMBDA = Type("number"), Type("null"), Type("list"), Type("lambda")


def article(t):
    """A type as an error says it, but for what is none of a type."""
    return str(t) if t.kind in ("null", "number", "list", "lambda", "name") else "a %s" % t


def bits(t):
    return int(t.name[1:])


def signed(t):
    return t.name[0] == "i"


def limits(t):
    n = bits(t)
    return (-(1 << n - 1), (1 << n - 1) - 1) if signed(t) else (0, (1 << n) - 1)


def holds(t, value):
    low, high = limits(t)
    return low <= value <= high


def widens(source, target):
    """Whether every value of an integer type is one of another."""
    low, high = limits(source)
    return holds(target, low) and holds(target, high)


def pointer(to, mut=False):
    return Type("pointer", of=(to,), mut=mut)


def slice_of(to, mut=False):
    return Type("slice", of=(to,), mut=mut)


def maybe(to):
    return Type("maybe", of=(to,))


def iter_of(item):
    """What Iter<T> is: a function that gives another one thing after another,
    until that says it is enough."""
    return Type("function", of=(VOID, Type("function", of=(BOOL, item))))


def iterated(t):
    """What an Iter<T> gives; None of another type."""
    if t.kind != "function" or t.name or t.throws or t.to != VOID or len(t.of) != 2:
        return None

    put = t.of[1]
    return put.of[1] if put.kind == "function" and not put.name and not put.throws and put.to == BOOL and len(put.of) == 2 else None


def replaced(t, letters):
    """A type with the types its letters are."""
    if t.kind == "letter":
        return letters.get(t.name, t)

    if not t.of:
        return t

    return Type(t.kind, t.name, tuple(replaced(x, letters) for x in t.of), t.mut, t.count, t.throws)


def letters_of(t):
    if t.kind == "letter":
        return [t.name]

    return [name for x in t.of for name in letters_of(x)]
