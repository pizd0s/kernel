"""What a program means: every name found, every value of a type, every call
of one function. What it makes of the syntax is a tree of values and steps,
which cpp.py writes; what a program may not say is an error here.

Memory. A *T, and what holds one, is short: it is a parameter's or a local's,
given to a call or returned, and kept nowhere else. Of what a place of this
call's frame is, no pointer leaves it. What is kept is an owner, or a Ref. A
function is a value with what it goes through: one that is made in a call, of
what a for gives, is as short as a pointer to what is there."""
from dataclasses import dataclass, field, replace

from kinds import BOOL, CSTR, I32, INTS, LAMBDA, LIST, NAMED, NULL, NUMBER, U32, VOID, Type, bits, holds, iter_of, iterated, letters_of, limits, maybe, pointer, \
    replaced, signed, slice_of, widens
from source import literal, number
from syntax import Node

NEVER = Type("never", "never")
COMPARISONS = {"==", "!=", "<", ">", "<=", ">="}
WRAPS = {"wrapAdd": "+", "wrapSub": "-", "wrapMul": "*"}
# What may be done to an owner that is not known: none of these makes two of it.
OF_OWNERS = {"swap", "take", "delete", "ref"}


@dataclass(eq=False)
class Var:
    """A parameter or a local: how deep its block is, whether it is read, and
    whose places what it holds may be of; or what a function made here goes
    through, and whether that throws."""
    name: str
    type: Type
    token: object
    depth: int
    fixed: bool = False
    param: bool = False
    read: bool = False
    holds: set = field(default_factory=set)
    number: int = 0
    throws: bool = False
    of: object = None       # the function of no name it is a parameter of


@dataclass(eq=False)
class Frame:
    """A function whose steps are being checked: the program's one; one of no
    name; or what gives a for's items, which says no result. here is what one
    made in a call goes through, and near whether that is of this call."""
    name: str
    result: Type
    throws: bool
    here: Var = None
    near: bool = False
    named: bool = False
    vars: list = None
    body: list = None


@dataclass(eq=False)
class Value:
    """kind, and what it is of; const when the compiler knows it. A place is
    where a value is: root is the local it is in, if it is in one. holds is
    whose places it may point to: ("at", x), and all that ("in", x) does; it is
    ("fn", x) for a function made here, which is there as long as the block x is
    of, and gives what points to what x holds."""
    kind: str
    type: Type
    token: object
    of: list = field(default_factory=list)
    data: object = None
    const: object = None
    place: bool = False
    mut: bool = False
    root: object = None
    holds: frozenset = frozenset()
    throws: bool = False


@dataclass(eq=False)
class Global:
    name: str
    item: Node
    const: bool
    extern: bool
    type: Type = None
    value: Value = None
    open: bool = False


@dataclass(eq=False)
class Fn:
    """A function as it is written: its types may have letters."""
    name: str
    item: Node
    letters: list
    params: list
    result: Type
    throws: bool
    yields: bool = False
    fields: bool = False    # T(a, b) of all the fields of a T
    instances: dict = field(default_factory=dict)

    @property
    def extern(self):
        return self.item.extern

    @property
    def type(self):
        return Type("function", of=(self.result, *self.params), throws=self.throws)

    def __str__(self):
        takes = zip(self.item.fields, self.params[1:]) if self.fields else zip(self.item.params, self.params)
        params = ", ".join("%s: %s" % (name.text, t) for (name, _), t in takes)
        return "%s(%s)%s%s" % (self.name, params, " throws" if self.throws else "", "" if self.result == VOID else " -> %s" % self.result)


@dataclass(eq=False)
class Instance:
    """A function of the types its letters are: what is compiled."""
    fn: Fn
    letters: dict
    params: list
    result: Type
    vars: list = None
    body: list = None


class Program:
    def __init__(self, files):
        self.structs, self.aliases, self.globals, self.functions = {}, {}, {}, {}
        self.fields_of, self.shorts, self.owners, self.known, self.within = {}, {}, {}, set(), []
        # Types new makes, those there is a value of, and those a ref is of: where.
        self.heap, self.values, self.refs = {}, {}, {}
        self.makes, self.calls, self.reached, self.open = {}, {}, {}, []
        # The types there are functions made in a call of; what C++ is given
        # that is not a function of a name.
        self.closures, self.outside = {}, []
        self.todo, self.done = [], []
        items = [item for file in files for item in file]

        for item in items:
            for name in [name for name, _ in item.fields] if item.kind == "struct" else [item.token] if item.kind == "fn" else []:
                if name.text == "_":
                    name.error("_ is a local or a parameter nobody reads: it names nothing here")

        for item in items:
            if item.kind == "enum":
                self.enum(item)
            elif item.kind != "fn":
                self.named(item)

        for item in items:
            if item.kind == "fn":
                self.function(item)

        for name in self.structs:
            for part, _ in self.structs[name].fields:
                for fn in self.functions.get(part.text, []):
                    to = fn.params[0] if fn.params else VOID
                    to = to.to if to.kind == "pointer" else to

                    if to.kind == "struct" and to.name == name:
                        fn.item.token.error("%s is a field of %s: x.%s would be two things" % (part.text, name, part.text))

        for item in self.aliases.values():
            self.aliased(item, [Type("letter", x) for x in item.types], item.token)

        for name in list(self.globals):
            self.known_global(self.globals[name])

        for fns in list(self.functions.values()):
            for fn in fns:
                if fn.name == "destroy" and (fn.throws or fn.result != VOID):
                    fn.item.token.error("destroy gives nothing and throws nothing: nobody is there to take it")

                if not fn.letters and not fn.extern:
                    self.instance(fn, {})

        for name, item in self.structs.items():
            if not item.types:
                for part, of in item.fields:
                    self.sound(self.type(of, {}), part)

        while self.todo:
            instance = self.todo.pop(0)
            Body(self, instance).run()
            self.done.append(instance)

        for t, token in self.values.items():
            if t in self.heap:
                token.error("a %s is made by new, and a ref may be of it: there is no value of it, only a *%s" % (t, t))

        for t, token in self.outside:
            if self.closes(t):
                token.error("C++ is given a function of a name: this is a %s, and may be one made in a call" % t)

        for t, token in self.closures.items():
            for name, item in self.structs.items():
                if item.extern and not item.types and t in self.fields(Type("struct", name)).values():
                    token.error("a function made here may be in no %s, which is C++'s" % name)

        for t, token in self.refs.items():
            if t not in self.heap:
                token.error("a ref is of what new makes, and nothing makes a %s so" % t)

    # ---- names

    def free(self, token, name):
        if name == "_":
            token.error("_ is a local or a parameter nobody reads: it names nothing here")

        if name in NAMED or name in self.structs or name in self.aliases or name in self.globals or name in self.functions:
            token.error("%s is there already" % name)

    def variable(self, name):
        """Whether a name is a global variable's, which a local may not have.
        It may have a const's: one of a program's is not to change what a
        function of another file says."""
        return name in self.globals and not self.globals[name].const

    def shadows(self, token):
        """Whether a name that is said to be a parameter's or a local's is a
        global variable's of the same file; what another file has is not known
        to who writes this one."""
        return self.variable(token.text) and self.globals[token.text].item.token.path == token.path

    def named(self, item):
        self.free(item.token, item.name)

        if item.kind == "struct":
            self.structs[item.name] = item
        elif item.kind == "type":
            self.aliases[item.name] = item
        else:
            self.globals[item.name] = Global(item.name, item, item.const, item.extern)

    def enum(self, item):
        after = 0

        for name, value in item.members:
            self.free(name, name.text)

            if value:
                got = Body(self, None).value(value)

                if got.const is None or got.type.kind not in ("number", "int"):
                    value.token.error("a member of an enum is a number the compiler knows")

                after = got.const

            known = Value("const", NUMBER, name, const=after)
            self.globals[name.text] = Global(name.text, item, True, item.extern, NUMBER, known)
            after += 1

    def function(self, item):
        if item.name in NAMED or item.name in self.structs or item.name in self.aliases or item.name in self.globals:
            item.token.error("%s is there already" % item.name)

        letters = list(item.types)
        params = [self.type(t, {}, letters) for _, t in item.params]
        result = VOID if item.result is None else NEVER if item.result.kind == "named" and item.result.name == "never" else self.type(item.result, {}, letters)
        gives = yielding(item.body or [])
        fn = Fn(item.name, item, letters, params, result, item.throws, gives is not None)

        if gives and result in (VOID, NEVER):
            gives.token.error("%s says what it yields: fn %s(...) -> T" % (fn.name, fn.name))

        if gives and (item.exported or fn.name == "destroy"):
            gives.token.error("%s is called, and is in no for: it yields nothing" % fn.name)

        if fn.name == "construct":
            to = params[0].to if params and params[0].kind == "pointer" and params[0].mut else VOID

            if to.kind != "struct" or result != VOID or gives:
                item.token.error("construct makes what is behind its first parameter: fn construct(x: *mut T, ...), and gives nothing")

        for token, _ in item.params:
            if self.shadows(token):
                token.error("%s is a global's name" % token.text)

        for other in self.functions.setdefault(item.name, []):
            if self.takes_all(fn, other) and self.takes_all(other, fn):
                item.token.error("%s is there already, at %s:%d" % (fn, other.item.token.path, other.item.token.line))

        self.functions[item.name].append(fn)

    # ---- types

    def aliased(self, item, args, token):
        """What a name of a type is of, of the types its letters are."""
        if item in self.open:
            token.error("%s is of itself" % item.name)

        self.open.append(item)
        t = self.type(item.of, dict(zip(item.types, args)))
        self.open.pop()
        return t

    def type(self, node, letters, auto=None):
        """The type a node says: letters are what a generic's are, auto is
        where a new letter is put down."""
        if node.kind == "named":
            name, token = node.name, node.token

            if name in letters:
                return letters[name]

            if auto is not None and (name in auto or len(name) == 1 and name.isupper() and name not in self.structs and name not in self.aliases):
                if name not in auto:
                    auto.append(name)

                return Type("letter", name)

            args = tuple(self.type(arg, letters, auto) for arg in node.args)

            if name in NAMED and not args:
                return NAMED[name]

            if name in self.aliases or name in self.structs:
                item = self.aliases.get(name) or self.structs[name]

                if len(args) != len(item.types):
                    token.error("%s is of %d types, not of %d" % (name, len(item.types), len(args)))

                return self.aliased(item, args, token) if item.kind == "type" else Type("struct", name, args)

            token.error("no type is named %s" % name)

        if node.kind == "function":
            result = self.type(node.result, letters, auto) if node.result else VOID
            return Type("function", of=(result, *(self.type(t, letters, auto) for _, t in node.params)), throws=node.throws)

        if node.kind == "tuple":
            return Type("tuple", of=tuple(self.type(t, letters, auto) for t in node.items))

        of = self.type(node.of, letters, auto)

        if node.kind == "pointer":
            return pointer(of, node.mut)

        if node.kind == "slice":
            return slice_of(of, node.mut)

        if node.kind == "maybe":
            if of == VOID:
                node.token.error("a ? is of what may be there: nothing is a void")

            return maybe(of)

        count = Body(self, None).value(node.count)

        if count.const is None or count.type.kind not in ("number", "int") or not 0 < count.const < 1 << 31:
            node.token.error("an array is of a number the compiler knows")

        return Type("array", of=(of,), count=count.const)

    def fields(self, t):
        """The fields of a struct's type, by name."""
        if t not in self.fields_of:
            item = self.structs[t.name]
            letters = dict(zip(item.types, t.of))
            self.fields_of[t] = {}
            found = {}

            for name, of in item.fields:
                if name.text in found:
                    name.error("%s has a %s already" % (t.name, name.text))

                found[name.text] = self.type(of, letters)

            self.fields_of[t] = found

        return self.fields_of[t]

    def short(self, t):
        """Whether a type is a pointer, or holds one."""
        if t not in self.shorts:
            self.shorts[t] = False
            self.shorts[t] = t.kind in ("pointer", "slice", "cstr") or t.kind in ("maybe", "array", "tuple") and any(self.short(x) for x in t.of) \
                or t.kind == "struct" and any(self.short(x) for x in self.fields(t).values())

        return self.shorts[t]

    def functional(self, t):
        """Whether a value of a type is a function, or has one in it."""
        if t not in self.calls:
            self.calls[t] = False
            self.calls[t] = t.kind == "function" or t.kind in ("maybe", "array", "tuple") and any(self.functional(x) for x in t.of) \
                or t.kind == "struct" and any(self.functional(x) for x in self.fields(t).values())

        return self.calls[t]

    def closes(self, t):
        """Whether a function of a type may be one made in a call."""
        return t.kind == "function" and (t in self.closures or iterated(t) is not None or iterated(Type("function", of=(VOID, t))) is not None)

    def reaches(self, t):
        """Whether one made in a call may be in what a value of a type is or
        points to."""
        if t not in self.reached:
            seen, todo = {t}, [t]

            while todo and not self.closes(todo[-1]):
                of = todo.pop()
                more = [x for x in (self.fields(of).values() if of.kind == "struct" else () if of.kind == "function" else of.of) if x not in seen]
                seen.update(more)
                todo += more

            self.reached[t] = bool(todo)

        return self.reached[t]

    def holding(self, t):
        """Whether a value of a type may be of places of a call's."""
        return self.short(t) or self.functional(t)

    def makers(self, name):
        """What makes a T of T(a, b): the functions construct of it, and the
        one of all its fields, unless one of those takes the same."""
        if name not in self.makes:
            item = self.structs[name]
            of = [fn for fn in self.functions.get("construct", []) if fn.params[0].to.name == name]
            t = Type("struct", name, tuple(Type("letter", x) for x in item.types))
            params = [pointer(t, True), *(self.type(x, {}, list(item.types)) for _, x in item.fields)]
            fields = Fn(name, item, list(item.types), params, VOID, False, fields=True)

            if not item.extern and not any(self.takes_all(fields, fn) and self.takes_all(fn, fields) for fn in of):
                of = [*of, fields]

            self.makes[name] = of

        return self.makes[name]

    def why(self, t):
        """What makes a type short: the field that is a pointer."""
        if t.kind == "struct":
            for name, of in self.fields(t).items():
                if self.short(of):
                    inner = self.why(of)
                    return inner if of.kind == "struct" else "%s.%s is %s" % (t.name, name, of)

        if t.kind in ("array", "tuple", "maybe"):
            return next(self.why(x) for x in t.of if self.short(x))

        return "%s is one" % t

    def owner(self, t):
        """Whether a type is to be destroyed: it, or what is in it."""
        if t not in self.owners:
            self.owners[t] = False
            self.owners[t] = t.kind == "struct" and (self.destroy(t) is not None or any(self.owner(x) for x in self.fields(t).values())) \
                or t.kind in ("array", "tuple", "maybe") and any(self.owner(x) for x in t.of)

        return self.owners[t]

    def destroy(self, t):
        for fn in self.functions.get("destroy", []):
            to = fn.params[0] if len(fn.params) == 1 else VOID

            if to.kind == "pointer" and to.mut and to.to.kind == "struct" and to.to.name == t.name:
                return fn

        return None

    def sound(self, t, token, behind=False):
        """An error for a type that keeps what is not to be kept; where there
        is a value of one."""
        if t.kind == "struct" and not behind:
            self.values.setdefault(t, token)

        if t in self.within and not behind:
            token.error("a %s has a %s in it, which has no end: a Ref is of another" % (t, t))

        if (t, behind) in self.known:
            return

        self.known.add((t, behind))

        if t.kind == "struct" and self.structs[t.name].extern and t.of:
            for of in t.of:
                if self.short(of):
                    token.error("a %s keeps no %s: a pointer is a parameter's or a local's, and %s" % (t.name, of, self.why(of)))

                if t.name != "Ref" and self.owner(of):
                    token.error("a %s destroys none of what is in it: no %s of %s, which is an owner" % (t.name, t.name, of))

                self.sound(of, token, t.name == "Ref")
        elif t.kind == "struct":
            self.within.append(t)

            for of in self.fields(t).values():
                self.sound(of, token)

            self.within.pop()
            fn = self.destroy(t)

            if fn and not letters_of(t):
                letters = {}
                relaxed(pointer(t, True), fn.params[0], letters)
                self.instance(fn, letters)
        else:
            for of in t.of:
                self.sound(of, token, t.kind in ("pointer", "function"))

    # ---- globals

    def known_global(self, g):
        """A global with its type, and its value when it is given one."""
        if g.type and (g.value or not g.item.value or g.extern):
            return g

        item = g.item

        if g.open:
            item.token.error("%s is given a value that is of itself" % g.name)

        g.open = True
        body = Body(self, None)

        if item.type:
            g.type = self.type(item.type, {})

        if item.value:
            got = body.value(item.value, want=g.type)
            g.value = body.given(got, g.type or got.type, item.value.token)
            g.type = g.type or got.type

            if not constant(g.value):
                item.value.token.error("a global's value is one the compiler knows")
        elif g.const:
            item.token.error("a const is given its value")

        if g.type.kind in ("null", "list", "name"):
            item.token.error("%s is given its type: %s: T = ..." % (g.name, g.name))

        if self.short(g.type) and g.type != CSTR:
            item.token.error("a global keeps no pointer: %s" % self.why(g.type))

        self.sound(g.type, item.token)
        g.open = False
        return g

    # ---- which function a call is of

    def instance(self, fn, letters):
        key = tuple(letters[name] for name in fn.letters)

        if key not in fn.instances:
            made = Instance(fn, letters, [replaced(t, letters) for t in fn.params], replaced(fn.result, letters))
            fn.instances[key] = made

            if not fn.extern:
                self.todo.append(made)

        return fn.instances[key]

    def takes_all(self, f, g):
        """Whether f takes everything g does."""
        if len(f.params) != len(g.params):
            return False

        opaque = {name: Type("struct", "%s of another" % name) for name in g.letters}
        letters = {}
        return all(relaxed(replaced(t, opaque), of, letters) for t, of in zip(g.params, f.params))


def yielding(nodes):
    """The first yield there is in a block, or in one under it."""
    for node in nodes:
        if node.kind == "yield":
            return node

        other = node.at.get("otherwise")
        found = yielding([*(node.at.get("body") or []), *(other["body"] if other else [])])

        if found:
            return found

    return None


def bare(t):
    """The letters of a type that a ref is not only of."""
    return [t.name] if t.kind == "letter" else [] if t.name == "Ref" else [name for x in t.of for name in bare(x)]


def constant(v):
    return v.const is not None or v.kind in ("null", "text", "function") or v.kind in ("whole", "list", "make", "as") and all(constant(x) for x in v.of)


def relaxed(t, of, letters):
    """Whether a value of a type goes where one of another, with letters, is
    taken: a *mut T where a *T is, a *T where a ?*T is."""
    if of.kind == "maybe" and t.kind != "maybe":
        return relaxed(t, of.to, letters)

    if of.kind == t.kind and t.kind in ("maybe", "pointer", "slice"):
        if of.mut and not t.mut:
            return False

        return relaxed(t.to, of.to, letters) if t.kind == "maybe" else unified(t.to, of.to, letters)

    return unified(t, of, letters)


def unified(t, of, letters):
    if of.kind == "letter":
        return letters.setdefault(of.name, t) == t

    return t == of or bool(of.of) and (t.kind, t.name, t.mut, t.count, t.throws, len(t.of)) == (of.kind, of.name, of.mut, of.count, of.throws, len(of.of)) \
        and all(unified(x, y, letters) for x, y in zip(t.of, of.of))


def folded(op, a, b, token, t=None):
    """What an operator makes of two numbers the compiler knows."""
    if op in ("/", "%"):
        if b == 0:
            token.error("a division by 0")

        quotient = abs(a) // abs(b) * (1 if (a < 0) == (b < 0) else -1)
        return quotient if op == "/" else a - quotient * b

    if op in ("<<", ">>") and not 0 <= b < (bits(t) if t else 64):
        token.error("a shift by %d of %s" % (b, t or "a number"))

    return {"+": lambda: a + b, "-": lambda: a - b, "*": lambda: a * b, "&": lambda: a & b, "|": lambda: a | b, "^": lambda: a ^ b,
            "<<": lambda: a << b, ">>": lambda: a >> b}[op]()


def wrapped(t, value):
    value &= (1 << bits(t)) - 1
    return value - (1 << bits(t)) if signed(t) and value >> bits(t) - 1 else value


class Body:
    """What one function says, of the types its letters are."""

    def __init__(self, program, instance):
        self.program, self.instance = program, instance
        self.fn = instance.fn if instance else None
        self.letters = instance.letters if instance else {}
        self.scopes, self.labels, self.checks, self.calls, self.count = [], {}, [], [], 0
        # The functions this is in, the one of a name first; how many fors of
        # what a function yields.
        self.frames, self.within = [Frame(self.fn.name, instance.result, self.fn.throws, named=True) if instance else Frame("nothing here", VOID, False, named=True)], 0

    @property
    def frame(self):
        return self.frames[-1]

    def run(self):
        fn, instance = self.fn, self.instance
        self.scopes.append({})

        for (name, _), t in zip(fn.item.params, instance.params):
            self.program.sound(t, name)

            if self.program.owner(t):
                name.error("a %s is not copied: a parameter is a pointer to it" % t)

            # Where a construct makes what it does is not to be changed.
            self.declare(name, t, param=True, fixed=fn.name == "construct" and not self.scopes[0])

        self.program.sound(instance.result, fn.item.token)
        instance.vars = list(self.scopes[0].values())
        instance.body, leaves = self.block(fn.item.body)

        if not leaves and instance.result != VOID and not fn.yields:
            fn.item.token.error("%s ends without the %s it gives" % (fn.name, instance.result))

        for check in self.checks:
            self.outlives(*check)

        for call in self.calls:
            self.called(*call)

    # ---- locals

    def find(self, name):
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]

        return None

    def declare(self, token, t, **how):
        name = token.text

        if name == "_":
            self.program.sound(t, token)
            return Var("_", t, token, len(self.scopes), read=True)

        if self.find(name):
            token.error("%s is there already" % name)

        if self.program.shadows(token):
            token.error("%s is a global's name" % name)

        if t.kind in ("null", "list"):
            token.error("%s is given its type: %s: T = ..." % (name, name))

        if t in (VOID, NEVER):
            token.error("this gives nothing to name %s" % name)

        if t == NUMBER:
            t = I32

        self.program.sound(t, token)
        self.count += 1
        var = Var(name, t, token, len(self.scopes), number=self.count, **how)
        self.scopes[-1][name] = var
        return var

    def leave(self):
        for var in self.scopes.pop().values():
            if not var.read and not var.param:
                var.token.error("%s is never read" % var.name)

    def lasts(self, held, depth, token, what, t, given=False):
        """What outlives() is to look at when all of a function is known. given
        is of what one of no name returns, which may be what it was given."""
        frames = self.frames[1:-1] if given else self.frames[1:]
        self.checks.append((held, depth, token, what, t, [frame.here for frame in frames]))

    def outlives(self, held, depth, token, what, t, within):
        """An error when a value of a type goes where it is longer than what it
        is of: depth is how deep the block of where it goes is, 0 for the
        caller, -1 for where not even a parameter's is kept. What is given to a
        function of no name is so for its call, as within that is seen."""
        seen, todo, calls = set(), list(held), self.program.functional(t)
        what = ("a function " if calls and not self.program.short(t) else "a pointer ") + what

        while todo:
            how, var = todo.pop()

            if (how, var) in seen:
                continue

            seen.add((how, var))

            if how == "at" and var.depth > depth:
                token.error("%s: it may be to %s, which ends before that" % (what, var.name))

            if how == "fn":
                if calls and var.depth > depth:
                    token.error("%s: it goes through what is of this block, which ends before that" % what)

                todo += var.holds

            if how == "in":
                if var.param and (depth < 0 or var.of in within and depth < var.depth):
                    token.error("%s: it is one that %s was given with, and is not kept past the call" % (what, var.name))

                todo += var.holds

    def ended(self, t, v, token):
        """A value given to one of a type that calls it as it ends, maybe."""
        if self.program.owner(t) and self.program.functional(t) and self.program.functional(v.type):
            self.calls.append((t, v.holds, token))

    def called(self, t, held, token):
        """An error when what a type calls as it ends may throw."""
        seen, todo = set(), list(held)

        while todo:
            how, var = todo.pop()

            if var not in seen:
                seen.add(var)
                todo += var.holds

                if var.throws or var.param and self.program.functional(var.type):
                    token.error("a %s may call this as it ends, and it may throw: nobody is there to take an error" % t)

    # ---- values

    def value(self, e, want=None, caught=False):
        """What an expression gives. A call that throws is raised here, unless
        what is around it takes the error; one that yields is a for's, which
        says caught is "for"."""
        v = getattr(self, "of_" + e.kind)(e, want) if e.kind in ("list", "whole", "new", "within") else getattr(self, "of_" + e.kind)(e)

        if yields(v):
            return v if caught == "for" else self.later(v)

        if v.throws and (not caught or caught == "for"):
            self.passes(v)
            return Value("raise", v.type, v.token, [v], holds=v.holds)

        return v

    def through_here(self, token, held_=()):
        """What a function made here goes through: it is of this block."""
        return Var("what is here", VOID, token, len(self.scopes), holds=set(held_))

    def later(self, v):
        """The call of a function that yields as a value: what a for may go
        through, or who is given it."""
        if v.throws:
            self.passes(v)

        here = self.through_here(v.token, v.holds)
        here.throws = v.throws
        return Value("later", iter_of(v.type), v.token, data=v, holds=frozenset([("fn", here)]))

    def passes(self, v):
        """An error of a call passed on, by a function that throws."""
        if not self.flies():
            v.token.error("%s throws, and %s does not say so: an else takes the error" % (v.data_name(), self.frames[0].name))

    def flies(self):
        """An error leaves the function this is in: of one that does not say it
        throws, and is made here, it is thrown where that was. False when
        nobody says so."""
        for frame in reversed(self.frames):
            if frame.throws:
                return True

            if frame.here:
                frame.here.throws = True

        return False

    def some(self, v):
        """A value that is there: not what a function of no result gives."""
        if v.type in (VOID, NEVER):
            v.token.error("this gives nothing")

        return v

    def taken(self, v):
        """What is in a place, taken out of it: a copy."""
        self.some(v)

        if v.place and self.program.owner(v.type):
            v.token.error("a %s is not copied: say where it is, &x, or take it from there, take(&x)" % v.type)

        return v

    def fitted(self, v, t, widen):
        """A value as one of a type, or None."""
        s = v.type

        if s == t:
            return self.taken(v)

        if v.kind == "made":
            return v

        if t.kind == "maybe" and s.kind not in ("maybe", "null", "name"):
            got = self.fitted(v, t.to, widen)
            return got and Value("as", t, v.token, [got], holds=got.holds)

        if v.kind == "closure" and iterated(t):
            got = self.fitted(v.data["puts"].value, iterated(t), widen)

            if got is None:
                return None

            v.data["puts"].at["value"] = got
            return Value("closure", t, v.token, data=v.data, holds=v.holds)

        if s == NUMBER:
            return Value("const", t, v.token, const=v.const) if t.kind == "int" and holds(t, v.const) else None

        if s == NULL:
            return Value("null", t, v.token) if t.kind == "maybe" else None

        if s == LIST and t.kind == "slice" and not t.mut:
            # A list has a place of this block's when who is given it wants one.
            of = self.fitted(v, Type("array", of=t.of, count=len(v.of)), widen)
            return of and Value("listed", t, v.token, [of], holds=v.holds | {("at", self.through_here(v.token))})

        if s == LIST:
            if t.kind != "array" or t.count != len(v.of):
                return None

            items = [self.fitted(item, t.to, widen) for item in v.of]
            return Value("list", t, v.token, items, holds=v.holds) if None not in items else None

        if s == LAMBDA:
            to = t.to if t.kind == "maybe" else t

            if letters_of(to) or not self.takes(v, to, {}):
                return None

            self.lasting(to, v.token)
            got = self.lambda_(v, to.of[1:], to.to, to.throws)
            return Value("as", t, v.token, [got], holds=got.holds) if got.kind == "lambda" and t != to else replace(got, type=t)

        if s.kind == "name":
            to = t.to if t.kind == "maybe" else t

            if to.kind == "function":
                self.lasting(to, v.token)

            fns = [fn for fn in self.program.functions[v.data] if not fn.letters and not fn.yields and to == fn.type]
            return Value("function", t, v.token, data=self.program.instance(fns[0], {})) if to.kind == "function" and fns else None

        if s.kind == t.kind == "int":
            if not widen or not widens(s, t):
                return None

            return Value("const", t, v.token, const=v.const) if v.const is not None else Value("widen", t, v.token, [v])

        if relaxed(s, t, {}):
            return Value("as", t, v.token, [v], holds=v.holds)

        return None

    def lasting(self, t, token):
        """What a for goes through gives what is there after that: only one
        that yields is known to."""
        item = iterated(t)

        if item and self.program.short(item):
            token.error("a for keeps no %s of this: only what yields, or x for x in y, gives what is there after it" % item)

    def given(self, v, t, token, widen=True):
        """A value given to a place of a type, or an error."""
        self.some(v)
        got = self.fitted(v, t, widen)

        if got is None:
            token.error(self.misfit(v, t))

        return got

    def misfit(self, v, t):
        s = v.type

        if s == NUMBER and t.kind == "int":
            return "%d is no %s" % (v.const, t)

        if s.kind == t.kind == "int":
            return "this is a %s, and a %s is needed: say %s(...)" % (s, t, t)

        if s.kind == "maybe" and t == s.to:
            return "this is a %s, which may be none, and a %s is needed: if x = ..., or an else" % (s, t)

        if relaxed(t, s, {}) and s.kind == t.kind:
            return "this is a %s, and a %s is needed" % (s, t)

        if s == LAMBDA:
            said, result = self.said(v.data)
            names = ", ".join(name.text + (": %s" % x if x else "") for (name, _), x in zip(v.data.params, said))
            return "this is fn(%s)%s%s, and a %s is needed" % (names, " throws" * v.data.throws, " -> %s" % result if result else "", t)

        return "this is %s, and a %s is needed" % ("a " + str(s) if s.kind not in ("null", "number", "list", "name") else s, t)

    def truth(self, v):
        """A value as a condition."""
        self.some(v)
        t = v.type

        if t == BOOL:
            return v

        if t.kind == "int" or t.kind == "maybe":
            return Value("truth", BOOL, v.token, [v], const=None if v.const is None else bool(v.const))

        v.token.error("a condition is a bool, a number or what may be none, not %s" % ("a " + str(t) if t.name or t.of else t))

    def of_within(self, e, want):
        return self.value(e.of, want, caught=True)

    def of_number(self, e):
        value, t = number(e.token)

        if t is None:
            return Value("const", NUMBER, e.token, const=value)

        if not holds(NAMED[t], value):
            e.token.error("%d is no %s" % (value, t))

        return Value("const", NAMED[t], e.token, const=value)

    def of_char(self, e):
        text = literal(e.token)

        if len(text) != 1:
            e.token.error("a character is one byte")

        return Value("const", NUMBER, e.token, const=text[0])

    def of_string(self, e):
        text = literal(e.token)

        if 0 in text:
            e.token.error("a string ends with its first 0: none is in it")

        return Value("text", CSTR, e.token, data=text)

    def of_true(self, e):
        return Value("const", BOOL, e.token, const=True)

    def of_false(self, e):
        return Value("const", BOOL, e.token, const=False)

    def of_null(self, e):
        return Value("null", NULL, e.token)

    def of_sizeof(self, e):
        return Value("sizeof", U32, e.token, data=self.program.type(e.of, self.letters))

    def of_name(self, e):
        name, var = e.name, self.find(e.name)

        if var:
            var.read = True

            for frame in self.frames[1:]:
                if var.depth <= frame.here.depth:
                    frame.near = True

                    if self.program.functional(var.type):
                        frame.here.holds.add(("in", var))

            return Value("local", var.type, e.token, data=var, place=True, mut=not var.fixed, root=var, holds=frozenset([("in", var)]))

        if name in self.program.globals:
            g = self.program.known_global(self.program.globals[name])

            if g.const and g.value and g.value.const is not None:
                return Value("const", g.type, e.token, const=g.value.const)

            return Value("global", g.type, e.token, data=g, place=True, mut=not g.const)

        if name in self.program.functions:
            return Value("name", Type("name", name), e.token, data=name)

        e.token.error("nothing is named %s" % name)

    def of_items(self, e):
        items = [self.concrete(self.taken(self.value(item))) for item in e.items]
        return Value("tuple", Type("tuple", of=tuple(item.type for item in items)), e.token, items, holds=held(items))

    def concrete(self, v):
        """A value of a type: a number that has none is an i32."""
        if v.type == NUMBER:
            return self.given(v, I32, v.token)

        if iterated(v.type) == NUMBER:
            return self.given(v, iter_of(I32), v.token)

        if v.type == LAMBDA:
            return self.unplaced(v)

        if v.type.kind in ("null", "list", "name"):
            v.token.error("which type is this of? Name it, x: T = ..., before it is given")

        return v

    # ---- a function of no name

    def of_lambda(self, e):
        return Value("lambda", LAMBDA, e.token, data=e)

    def said(self, e):
        """The types one says of itself: of what it is given, and its result,
        which is none when it says none."""
        return [self.program.type(t, self.letters) if t else None for _, t in e.params], self.program.type(e.result, self.letters) if e.result else None

    def unplaced(self, v):
        """One whose place says nothing of its type."""
        params, result = self.said(v.data)

        for (name, _), t in zip(v.data.params, params):
            if t is None:
                name.error("what is %s? Nothing says it here: fn(%s: T)" % (name.text, name.text))

        return self.lambda_(v, params, result or self.lambda_(v, params, None, v.data.throws).type.to, v.data.throws)

    def lambda_(self, v, params, result, throws):
        """One of these types: its result is what it returns when that is none.
        It is one of the program's, as one of a name is, when it goes through
        nothing of the call it is made in."""
        e, here = v.data, self.through_here(v.token)
        self.frames.append(Frame("this function", result, throws, here))
        labels, within, self.labels, self.within = self.labels, self.within, {}, 0
        self.scopes.append({})
        vars_ = []

        for (name, _), t in zip(e.params, params):
            self.program.sound(t, name)

            if self.program.owner(t):
                name.error("a %s is not copied: a parameter is a pointer to it" % t)

            vars_.append(self.declare(name, t, param=True, of=here))

        body, leaves = self.block(e.body)
        self.leave()
        self.labels, self.within = labels, within
        frame = self.frames.pop()
        result = frame.result or VOID

        if not leaves and result != VOID:
            v.token.error("this function ends without the %s it gives" % result)

        self.program.sound(result, v.token)
        t = Type("function", of=(result, *params), throws=throws)

        if frame.near or here.throws:
            frame.vars, frame.body, frame.result = vars_, body, result
            self.program.closures.setdefault(t, v.token)
            return Value("lambda", t, v.token, data=frame, holds=frozenset([("fn", here)]))

        item = Node("fn", v.token, {"name": "unnamed", "types": [], "params": e.params, "inline": False, "extern": False, "exported": None})
        return Value("function", t, v.token, data=Instance(Fn("unnamed", item, [], list(params), result, throws), {}, list(params), result, vars_, body))

    def takes(self, v, of, letters):
        """Whether one goes where a function takes one of a type: by how many
        it takes, and by the types it says."""
        of = of.to if of.kind == "maybe" else of
        params, result = self.said(v.data)

        if of.kind == "letter" and letters.get(of.name) not in (None, NUMBER):
            return self.takes(v, letters[of.name], letters)

        if of.kind == "letter" and None not in (*params, result):
            return self.matches(Value("as", Type("function", of=(result, *params), throws=v.data.throws), v.token), of, letters)

        return of.kind == "function" and len(params) == len(of.of) - 1 and of.throws >= v.data.throws \
            and all(t is None or unified(t, x, letters) for t, x in zip([result, *params], of.of))

    def inferred(self, fn, values, letters):
        """The letters that only what functions of no name return says."""
        for v, of in zip(values, fn.params):
            of = of.to if of.kind == "maybe" else of

            if v.type != LAMBDA or of.kind != "function":
                continue

            params = [replaced(t, letters) for t in of.of[1:]]

            for (name, _), t in zip(v.data.params, params):
                if letters_of(t):
                    name.error("what is %s? Nothing that is given here says it: fn(%s: T)" % (name.text, name.text))

            if letters_of(replaced(of.to, letters)):
                result = self.lambda_(v, params, None, of.throws).type.to

                if not relaxed(result, of.to, letters):
                    v.token.error("this function gives a %s, and a %s is needed, by %s" % (result, replaced(of.to, letters), fn))

    def of_list(self, e, want):
        to = want.to if want and want.kind == "array" else None
        items = [self.value(item, to) for item in e.items]
        return Value("list", LIST, e.token, items, holds=held(items))

    def of_gather(self, e):
        """item for x in xs if test: a function that gives what comes of it."""
        here = self.through_here(e.token)
        self.frames.append(Frame("what a for gives", VOID, False, here))
        steps, _ = self.block(e.heads[:1])
        put = self.frames.pop().body
        return Value("closure", iter_of(put.value.type), e.token, data={"steps": steps, "puts": put}, holds=frozenset([("fn", here)]))

    def do_put(self, node):
        v, here = self.taken(self.value(node.value)), self.frame.here
        v = v if v.type == NUMBER else self.concrete(v)
        here.holds |= v.holds
        self.lasts(v.holds, here.depth, node.token, "given by a for", v.type)
        put = Node("yield", node.token, {"value": v})
        self.frame.body = put
        return put, False

    # ---- places

    def of_deref(self, e):
        v = self.some(self.value(e.of))
        return self.behind(v, e.token)

    def behind(self, v, token):
        if v.type.kind == "maybe":
            token.error("this is a %s, which may be none: if x = ..., or an else" % v.type)

        if v.type.kind != "pointer":
            token.error("a * is of a pointer, not of a %s" % v.type)

        return Value("deref", v.type.to, token, [v], place=True, mut=v.type.mut, holds=v.holds)

    def of_address(self, e):
        return self.address(self.some(self.value(e.of)), e.token)

    def address(self, v, token):
        if not v.place:
            token.error("this is nowhere: name it, and then say where it is")

        held_ = v.holds | {("at", v.root)} if v.root else v.holds
        return Value("address", pointer(v.type, v.mut), token, [v], holds=held_)

    def of_field(self, e):
        v = self.some(self.value(e.of))

        if v.type.kind in ("pointer", "maybe"):
            v = self.behind(v, e.token)

        t = v.type

        if e.name == "count" and t.kind == "slice":
            return Value("count", U32, e.token, [v])

        if e.name == "count" and t.kind == "array":
            return Value("const", U32, e.token, const=t.count)

        if t.kind != "struct" or e.name not in self.program.fields(t):
            e.token.error("a %s has no %s" % (t, e.name))

        if not v.place and self.program.owner(t):
            e.token.error("a %s is named before it is looked into: it is to be destroyed" % t)

        return Value("field", self.program.fields(t)[e.name], e.token, [v], data=e.name, place=v.place, mut=v.mut, root=v.root, holds=v.holds)

    def of_index(self, e):
        v, index = self.some(self.value(e.of)), self.value(e.index)
        t = v.type

        if t.kind == "array":
            index = self.given(index, U32, e.index.token)

            if index.const is not None and index.const >= t.count:
                e.index.token.error("%d of %d" % (index.const, t.count))

            return Value("index", t.to, e.token, [v, index], place=v.place, mut=v.mut, root=v.root, holds=v.holds)

        if t.kind == "slice":
            return Value("index", t.to, e.token, [v, self.given(index, U32, e.index.token)], place=True, mut=t.mut, holds=v.holds)

        to = t.to if t.kind in ("pointer", "maybe") else t

        if to.kind != "struct" or "at" not in self.program.functions:
            e.token.error("a *T is to one T: an index is of an array, a slice or what has an at()" if t.kind == "pointer" else "a %s has no index" % t)

        if index.type.kind in ("int", "number"):
            index = self.given(index, U32, e.index.token)

        got = self.chosen("at", e.token, [index], on=v)

        if yields(got) or got.throws:
            e.token.error("an at() of an index gives a pointer: it yields nothing and throws nothing")

        return self.behind(got, e.token)

    # ---- operators

    def of_not(self, e):
        v = self.truth(self.value(e.of))
        return Value("not", BOOL, e.token, [v], const=None if v.const is None else not v.const)

    def of_negate(self, e):
        v = self.numeric(self.value(e.of), e.token)

        if v.type != NUMBER and not signed(v.type):
            e.token.error("a %s has no sign" % v.type)

        return self.known(e.token, v.type, -v.const) if v.const is not None else Value("binary", v.type, e.token, [Value("const", v.type, e.token, const=0), v], data="-")

    def of_flip(self, e):
        v = self.numeric(self.value(e.of), e.token)

        if v.const is not None:
            return Value("const", v.type, e.token, const=~v.const if v.type == NUMBER else wrapped(v.type, ~v.const))

        return Value("flip", v.type, e.token, [v])

    def numeric(self, v, token):
        self.some(v)

        if v.type.kind not in ("int", "number"):
            token.error("this is of numbers, not of %s" % ("a " + str(v.type) if v.type.name or v.type.of else v.type))

        return v

    def known(self, token, t, value):
        """A number the compiler has worked out."""
        if t != NUMBER and not holds(t, value):
            token.error("%d is no %s" % (value, t))

        return Value("const", t, token, const=value)

    def peers(self, a, b, token):
        """Two numbers as ones of a type that has every value of both."""
        self.numeric(a, token)
        self.numeric(b, token)
        s, t = a.type, b.type

        if s == t:
            return a, b

        for v, to in ((a, t), (b, s)):
            if v.type == NUMBER and not holds(to, v.const):
                v.token.error("%d is no %s, which it is with here" % (v.const, to))

        to = t if s == NUMBER or t != NUMBER and widens(s, t) else s

        if NUMBER not in (s, t) and not (widens(s, to) and widens(t, to)):
            token.error("a %s and a %s: neither has every value of the other. Say which it is, %s(...)" % (s, t, s))

        return self.fitted(a, to, True), self.fitted(b, to, True)

    def of_binary(self, e):
        op, token = e.op, e.token

        if op in ("and", "or"):
            a, b = self.truth(self.value(e.left)), self.truth(self.value(e.right))
            return Value("logic", BOOL, token, [a, b], data=op)

        a, b = self.some(self.value(e.left)), self.some(self.value(e.right))

        if op in COMPARISONS:
            return self.comparison(op, a, b, token)

        if a.type == b.type == BOOL and op in ("&", "|", "^"):
            return Value("binary", BOOL, token, [a, b], data=op)

        if op in ("<<", ">>"):
            self.numeric(a, token)
            self.numeric(b, token)

            if a.const is not None and b.const is not None:
                return self.known(token, a.type, folded(op, a.const, b.const, token, None if a.type == NUMBER else a.type))

            if a.type == NUMBER:
                a.token.error("which type is shifted? Say it, u32(...)")

            if b.const is not None and not 0 <= b.const < bits(a.type):
                token.error("a shift by %d of a %s" % (b.const, a.type))

            return Value("binary", a.type, token, [a, self.concrete(b)], data=op)

        a, b = self.peers(a, b, token)

        if a.const is not None and b.const is not None:
            return self.known(token, a.type, folded(op, a.const, b.const, token, None if a.type == NUMBER else a.type))

        if op in ("/", "%") and b.const == 0:
            token.error("a division by 0")

        return Value("binary", a.type, token, [a, b], data=op)

    def comparison(self, op, a, b, token):
        if a.type.kind in ("int", "number") and b.type.kind in ("int", "number"):
            a, b = self.peers(a, b, token)

            if a.const is not None and b.const is not None:
                x, y = a.const, b.const
                return Value("const", BOOL, token, const={"==": x == y, "!=": x != y, "<": x < y, ">": x > y, "<=": x <= y, ">=": x >= y}[op])

            return Value("compare", BOOL, token, [a, b], data=op)

        def to(t):
            return t.to if t.kind == "maybe" else t

        if op in ("==", "!="):
            s, t = to(a.type), to(b.type)
            pointers = s.kind == t.kind == "pointer" and s.to == t.to or NULL in (s, t) and {a.type.kind, b.type.kind} <= {"maybe", "null"}

            if a.type == b.type == BOOL or pointers and not s == t == NULL:
                return Value("compare", BOOL, token, [a, b], data=op)

        token.error("no %s of %s and %s" % (op, *("a " + str(t) if t.name or t.of else t for t in (a.type, b.type))))

    # ---- a value under its type, and a new one

    def of_whole(self, e, want):
        t = self.program.type(e.type, self.letters)
        parts = self.parts(e, t)

        for _, v in parts:
            self.ended(t, v, v.token)

        return Value("whole", t, e.token, [v for _, v in parts], data=[which for which, _ in parts], holds=held(v for _, v in parts))

    def of_new(self, e, want):
        t, token = self.program.type(e.type, self.letters), e.token

        if t.kind != "struct":
            token.error("new makes a struct, not a %s" % t)

        if self.program.short(t):
            token.error("new makes no %s, which would be kept: %s" % (t, self.program.why(t)))

        self.program.sound(t, token, behind=True)

        for of in self.program.fields(t).values():
            self.program.sound(of, token)

        self.program.heap.setdefault(t, token)

        if e.args is not None:
            made = self.made(e, t.name, t)

            if made.kind == "construct":
                return Value("new_construct", pointer(t, True), token, made.of, data=made.data, throws=made.throws)

            parts = list(zip(self.program.fields(t), made.of))
        else:
            parts = self.parts(e, t)

        for which, v in parts:
            if self.program.functional(v.type):
                self.lasts(v.holds, -1, v.token, "kept in what new makes", v.type)

        return Value("new", pointer(t, True), token, [v for _, v in parts], data=[which for which, _ in parts])

    def parts(self, e, t):
        """What is said of a value of a type under it: which part, and what."""
        said, parts = set(), []

        if t.kind not in ("struct", "array"):
            e.token.error("a %s has no parts" % t)

        for part in e.parts:
            which, token = part.which, part.token

            if isinstance(which, str):
                if t.kind != "struct" or which not in self.program.fields(t):
                    token.error("a %s has no %s" % (t, which))

                to = self.program.fields(t)[which]
            else:
                at = self.given(self.value(which), U32, which.token)

                if t.kind != "array":
                    token.error("a %s has no index" % t)

                if at.const is None or at.const >= t.count:
                    token.error("which of the %d is this? A number the compiler knows says" % t.count)

                which, to = at.const, t.to

            if which in said:
                token.error("%s is said twice" % (which if isinstance(which, str) else "[%d]" % which))

            said.add(which)
            parts.append((which, self.given(self.value(part.value, to), to, part.value.token)))

        return parts

    def made(self, e, name, t=None):
        """T(a, b): a T of zeros, and what construct(&x, a, b) makes of it; or
        a value of all its fields, which is a construct no one has to write. t
        is none when the types T is of are not said."""
        token, fns = e.token, self.program.makers(name)
        args = [self.some(self.value(arg)) for arg in e.args]

        if not fns:
            token.error("%s(...) is of a construct(x: *mut %s, ...), and there is none" % (name, name))

        if [fn.fields for fn in fns] == [True] and len(args) != len(fns[0].params) - 1:
            token.error("%s has %d fields, not %d" % (name, len(fns[0].params) - 1, len(args)))

        x = Value("made", pointer(t or Type("struct", name), True), token, data=t)

        if [fn.fields for fn in fns] == [True] and (t or not fns[0].letters):
            t = t or Type("struct", name)
            fn, letters = fns[0], {}
            values = [x, *(self.given(v, of, v.token) for v, of in zip(args, self.program.fields(t).values()))]
        else:
            fn, letters, values = self.choice(name, token, fns, [x, *args])

        made = t or replaced(fn.params[0].to, letters)

        for v in values[1:]:
            self.ended(made, v, v.token)

        if e.kind != "new":
            self.program.sound(made, token)

        if fn.fields:
            return Value("make", made, token, values[1:], holds=held(values[1:]))

        return Value("construct", made, token, values[1:], data=self.program.instance(fn, letters), throws=fn.throws, holds=self.held(values[1:]))

    def held(self, values):
        return held(v for v in values if self.program.holding(v.type))

    # ---- calls

    def of_call(self, e):
        name, token, on = e.name, e.token, None

        if e.on is not None:
            on = self.some(self.value(e.on))
            t = on.type.to if on.type.kind in ("pointer", "maybe") else on.type

            if t.kind == "struct" and name in self.program.fields(t):
                field_ = self.of_field(Node("field", token, {"of": e.on, "name": name}))
                return self.through(field_, e)
        else:
            if self.find(name) or name in self.program.globals:
                return self.through(self.value(Node("name", token, {"name": name})), e)

            if name == "select" or name == "wrap" or name in WRAPS:
                return getattr(self, "say_" + name, self.say_wraps)(e)

            if name in NAMED:
                return self.cast(e, NAMED[name])

            if name in self.program.structs or name in self.program.aliases:
                if name in self.program.structs and self.program.structs[name].types and not e.types:
                    return self.made(e, name)

                t = self.program.type(Node("named", token, {"name": name, "args": e.types}), self.letters)

                if t.kind != "struct":
                    token.error("no %s is made so" % t)

                return self.made(e, t.name, t)

        if name not in self.program.functions:
            token.error("no function is named %s" % name)

        types = [self.program.type(t, self.letters) for t in e.types]
        return self.chosen(name, token, [self.some(self.value(arg)) for arg in e.args], on, types)

    def through(self, v, e):
        """A call of a value that is a function."""
        if v.type.kind == "maybe":
            e.token.error("%s may be none: if f = %s, or an else" % (e.name, e.name))

        if v.type.kind != "function":
            e.token.error("a %s is not called" % v.type)

        takes = v.type.of[1:]

        if len(takes) != len(e.args):
            e.token.error("%s takes %d, not %d" % (e.name, len(takes), len(e.args)))

        args = [self.given(self.value(arg), t, arg.token, widen=False) for arg, t in zip(e.args, takes)]
        return Value("through", v.type.to, e.token, [v, *args], data=e.name, holds=self.held([v, *args]), throws=v.type.throws)

    def matches(self, v, of, letters):
        """Whether a value goes where a function takes one of a type."""
        t = v.type

        if v.kind == "made":
            return v.data is None or unified(v.data, of.to, letters)

        if t == LAMBDA:
            return self.takes(v, of, letters)

        if iterated(t) == NUMBER:
            to = iterated(of)
            return to is not None and self.matches(v.data["puts"].value, to, letters)

        if of.kind == "maybe" and t.kind in ("number", "list"):
            return self.matches(v, of.to, letters)

        if of.kind == "letter" and t.kind in ("number", "null", "list", "name"):
            # Another argument is to say it; an i32 when all are numbers.
            if letters.get(of.name) in (None, NUMBER):
                letters[of.name] = NUMBER if t == NUMBER and letters.get(of.name, NUMBER) else None
                return True

            return self.fitted(v, letters[of.name], False) is not None

        if of.kind == "letter" and letters.get(of.name, t) in (None, NUMBER):
            letters[of.name] = t
            return True

        if t == NUMBER:
            return of.kind == "int" and holds(of, v.const)

        if t == NULL:
            return of.kind == "maybe"

        if t == LIST:
            return (of.kind == "array" and of.count == len(v.of) or of.kind == "slice" and not of.mut) \
                and all(self.matches(item, of.to, letters) for item in v.of)

        if t.kind == "name":
            of = of.to if of.kind == "maybe" else of
            said = {name: x for name, x in letters.items() if x not in (None, NUMBER)}
            fits = []

            for fn in self.program.functions[v.data]:
                as_ = dict(said)

                if not fn.letters and not fn.yields and unified(fn.type, of, as_):
                    fits.append(as_)

            if len(fits) == 1:
                letters.update(fits[0])

            return len(fits) == 1

        return relaxed(t, of, letters)

    def received(self, on, of):
        """What x is as the first parameter of f, for x.f(): itself, or where
        it is, or what it points to; None when it is none of these."""
        t = on.type

        if of.kind == "letter" or t.kind == "maybe":
            return on

        if of.kind == "pointer" and t.kind != "pointer":
            return self.address(on, on.token) if on.place and (on.mut or not of.mut) else None

        if of.kind == "slice" and t.kind in ("array", "pointer"):
            array = self.behind(on, on.token) if t.kind == "pointer" else on

            if array.type.kind != "array" or not array.place:
                return None

            to = self.address(array, on.token)
            return Value("slice", slice_of(array.type.to, array.mut), on.token, [array], holds=to.holds)

        if t.kind == "pointer" and of.kind not in ("pointer", "maybe"):
            return self.behind(on, on.token)

        return on

    def chosen(self, name, token, args, on=None, types=()):
        """The call of the function of a name that is of these arguments: of
        those that take them, the one every other would take what it does. An
        x of x.f() is given as it is to those that take it so; only when none
        does, it is where it is, or what it points to."""
        fn, letters, values = self.choice(name, token, self.program.functions[name], args, on, types)
        self.sure(fn, letters, values, token)
        instance = self.program.instance(fn, letters)
        self.program.sound(instance.result, token)

        if name == "construct":
            to = values[0].of[0] if values[0].kind == "address" else Value("deref", values[0].type.to, token, [values[0]])
            self.put(to, Value("made", VOID, token, holds=self.held(values[1:])), token)

        return Value("call", instance.result, token, values, data=instance, throws=fn.throws, holds=self.held(values))

    def choice(self, name, token, fns, args, on=None, types=()):
        """The best of these functions for the arguments, the types its letters
        are, and what it is given."""
        fit = self.fitting(fns, args, types) if on is None else self.fitting(fns, [on, *args], types) or self.fitting(fns, args, types, on)
        best = [one for one in fit if all(self.program.takes_all(other[0], one[0]) for other in fit)]

        if len(best) != 1:
            self.unchosen(name, token, args, on, types, fit, fns)

        fn, values, letters = best[0]
        self.inferred(fn, values, letters)
        params = [replaced(t, letters) for t in fn.params]
        return fn, letters, [self.given(v, t, v.token, widen=fn.fields) for v, t in zip(values, params)]

    def fitting(self, fns, args, types, on=None):
        """The functions of these that take these arguments."""
        fit = []

        for fn in fns:
            values = args if on is None else [self.received(on, fn.params[0]) if fn.params else None, *args]
            letters = dict(zip(fn.letters, types))

            if len(values) == len(fn.params) and len(types) <= len(fn.letters) and None not in values \
                    and all(self.matches(v, of, letters) for v, of in zip(values, fn.params)) and None not in letters.values() \
                    and all(name in letters or any(v.type == LAMBDA and name in letters_of(of) for v, of in zip(values, fn.params)) for name in fn.letters):
                fit.append((fn, values, {name: I32 if t == NUMBER else t for name, t in letters.items()}))

        return fit

    def sure(self, fn, letters, values, token):
        """What a function that is not ours is not to be given."""
        if not fn.extern:
            return

        for v, x in zip(values, fn.params):
            if v.type.kind == "function" and v.kind != "function":
                self.program.outside.append((v.type, v.token))

        for name, t in letters.items():
            into = [v for v, x in zip(values, fn.params) if x.kind in ("pointer", "slice") and x.mut and name in letters_of(x)]

            if self.program.functional(t) and into:
                for v, x in zip(values, fn.params):
                    if name in letters_of(x) and (v not in into or len(into) > 1):
                        self.lasts(v.holds, -1, token, "kept by %s" % fn.name, t)

            writes = any(x.kind in ("pointer", "slice") and x.mut and name in letters_of(x) for x in fn.params)

            if self.program.short(t) and writes:
                token.error("%s would keep a %s: a pointer is a parameter's or a local's, and %s" % (fn.name, t, self.program.why(t)))

            if self.program.owner(t) and fn.name not in OF_OWNERS and (fn.result.name == name or any(name in bare(x) for x in fn.params)):
                token.error("%s would copy a %s, which is an owner" % (fn.name, t))

            if fn.name in ("ref", "delete"):
                self.program.refs.setdefault(t, token)

    def unchosen(self, name, token, args, on, types, fit, fns):
        given = [on, *args] if on is not None else args
        fns = [fn for fn, _, _ in fit] or fns
        said = ", ".join(str(v.type) for v in given if v.kind != "made")

        if len(fns) == 1 and not types:
            fn = fns[0]

            if len(fn.params) != len(given):
                more = given[0].kind == "made" if given else 0
                token.error("%s takes %d, not %d: %s" % (name, len(fn.params) - more, len(given) - more, fn))

            letters = {}

            for i, (v, of) in enumerate(zip(given, fn.params)):
                as_ = self.received(v, of) if i == 0 and on is not None else v

                if as_ is None:
                    token.error("%s changes what it is of, and this is not to be changed: %s" % (name, fn) if v.place else "this is nowhere: name it, and then %s it" % name)

                if v.type.kind == "maybe" and of.kind != "maybe" and i == 0 and on is not None:
                    token.error("this is a %s, which may be none: if x = ..., or an else" % v.type)

                if not self.matches(as_, of, letters):
                    v.token.error("%s, by %s" % (self.misfit(as_, replaced(of, {k: x for k, x in letters.items() if x})), fn))

        why = "each of these takes (%s), and none is of less than the others" if fit else "none of these takes (%s)"
        token.error(why % said + "".join("\n    %s" % fn for fn in fns))

    # ---- what the language has as functions

    def say_select(self, e):
        """select(c, a, b): one of two, the other not worked out."""
        if len(e.args) != 3 or e.types:
            e.token.error("select takes a condition and two values")

        test, a, b = self.truth(self.value(e.args[0])), self.taken(self.value(e.args[1])), self.taken(self.value(e.args[2]))

        if a.type.kind in ("int", "number") and b.type.kind in ("int", "number"):
            a, b = self.peers(a, b, e.token)

            if a.type == NUMBER:
                a, b = self.concrete(a), self.concrete(b)
        elif a.type != b.type:
            as_a, as_b = self.fitted(b, a.type, False), self.fitted(a, b.type, False)

            if as_a is None and as_b is None:
                e.token.error("select is of a %s or a %s: of which?" % (a.type, b.type))

            a, b = (a, as_a) if as_a is not None else (as_b, b)

        return Value("select", a.type, e.token, [test, a, b], holds=held([a, b]))

    def say_wrap(self, e):
        """wrap<u32>(x): the low bits of a number."""
        t = self.program.type(e.types[0], self.letters) if len(e.types) == 1 else VOID

        if t.kind != "int" or len(e.args) != 1:
            e.token.error("wrap<T>(x) is the bits of a number that a T has")

        v = self.numeric(self.value(e.args[0]), e.token)
        return Value("const", t, e.token, const=wrapped(t, v.const)) if v.const is not None else Value("wrap", t, e.token, [v])

    def say_wraps(self, e):
        if len(e.args) != 2 or e.types:
            e.token.error("%s takes two numbers" % e.name)

        a, b = self.peers(self.value(e.args[0]), self.value(e.args[1]), e.token)
        a, b = self.concrete(a), self.concrete(b)

        if a.const is not None and b.const is not None:
            return Value("const", a.type, e.token, const=wrapped(a.type, folded(WRAPS[e.name], a.const, b.const, e.token)))

        return Value("wraps", a.type, e.token, [a, b], data=WRAPS[e.name])

    def cast(self, e, t):
        """u32(x): the number x is, or the end of the program."""
        if len(e.args) != 1 or e.types or t.kind not in ("int", "bool"):
            e.token.error("no %s is made so" % t)

        v = self.some(self.value(e.args[0]))

        if t == BOOL:
            return self.truth(v)

        if v.type == BOOL:
            return Value("wrap", t, e.token, [v])

        self.numeric(v, e.token)

        if v.const is not None:
            return self.known(e.token, t, v.const)

        return Value("widen" if widens(v.type, t) else "cast", t, e.token, [v])

    # ---- statements

    def block(self, nodes):
        """The steps of a block, and whether it is always left by a return, a
        throw, a break or the end of the program."""
        self.scopes.append({})
        steps, leaves = [], False

        for node in nodes:
            if leaves:
                node.first.error("nothing comes here")

            step, leaves = getattr(self, "do_" + node.kind)(node)
            steps.append(step)

        self.leave()
        return steps, leaves

    def bound(self, vars_, rule, *args):
        """A block in which new locals are."""
        self.scopes.append({var.name: var for var in vars_ if var.name != "_"})
        got = rule(*args)
        self.leave()
        return got

    def fresh(self, token, t, **how):
        """A local for a block to come: its name is not there now."""
        self.scopes.append({})
        var = self.declare(token, t, **how)
        self.scopes.pop()
        return var

    def do_if(self, node):
        if node.name:
            v = self.taken(self.value(node.test))

            if v.type.kind != "maybe":
                node.name.error("an if names what may be none: this is a %s. Is it %s == ...?" % (v.type, node.name.text))

            var = self.fresh(node.name, v.type.to)
            var.holds |= v.holds
            then, leaves = self.bound([var], self.block, node.body)
        else:
            var, v = None, self.truth(self.value(node.test))
            then, leaves = self.block(node.body)

        other, others = self.block(node.otherwise["body"]) if node.otherwise else ([], False)
        return Node("if", node.token, {"var": var, "test": v, "then": then, "other": other}), leaves and others

    def do_for(self, node):
        if node.of:
            return self.do_each(node), False

        low, high = self.peers(self.value(node.low), self.value(node.high), node.token)

        if low.type == NUMBER:
            # Of two numbers it is of what an index is, if it may be one.
            t = U32 if holds(U32, low.const) and holds(U32, high.const) else I32
            low, high = self.given(low, t, low.token), self.given(high, t, high.token)

        var = self.fresh(node.names[0], low.type, fixed=True)
        body, _ = self.bound([var], self.block, node.body)
        return Node("for", node.token, {"var": var, "low": low, "high": high, "body": body}), False

    def do_each(self, node):
        """A for of what a function yields; of anything else, of what its
        each() does. A local of it is not to be changed, which would change
        nothing, but an owner is, to be taken from there."""
        of, names, token = self.some(self.value(node.of, caught="for")), node.names, node.of.token

        if of.type == LIST:
            of.of = [self.concrete(item) for item in of.of]

        if iterated(of.type):
            of = self.concrete(of)
        elif not yields(of):
            t = of.type.to if of.type.kind == "pointer" else of.type

            if t.kind not in ("struct", "array", "slice", "list") or "each" not in self.program.functions:
                token.error("a for goes through numbers, low..high, what a function yields, or what has an each(): not %s" % (
                    "a " + str(of.type) if of.type.name or of.type.of else of.type))

            of = self.chosen("each", token, [], on=of)

            if not yields(of):
                token.error("%s yields nothing" % of.data.fn)

        if of.throws:
            self.passes(of)

        item = iterated(of.type) or of.type
        types = [item] if len(names) == 1 else item.of if item.kind == "tuple" else []

        if len(types) != len(names):
            names[0].error("a for is given a %s here, not %d values" % (item, len(names)))

        for i, name in enumerate(names):
            if name.text != "_" and name.text in [other.text for other in names[:i]]:
                name.error("%s is there already" % name.text)

        vars_ = [self.fresh(name, t, fixed=not self.program.owner(t)) for name, t in zip(names, types)]

        for var in vars_:
            var.holds |= of.holds

        self.within += 1
        body, _ = self.bound(vars_, self.block, node.body)
        self.within -= 1
        return Node("each", node.token, {"vars": vars_, "value": of, "body": body})

    def do_yield(self, node):
        if not self.frame.named:
            node.token.error("what yields has a name: fn f(...) -> T")

        result = self.instance.result
        v = self.given(self.value(node.value, result), result, node.value.token)

        if self.program.holding(v.type):
            self.lasts(v.holds, 0, node.token, "yielded", v.type)

        return Node("yield", node.token, {"value": v}), False

    def do_loop(self, node):
        test = self.truth(self.value(node.test)) if node.test else None

        if node.word == "until":
            test = Value("not", BOOL, node.token, [test])

        steps = [self.do_assign(step)[0] for step in node.steps]
        body, _ = self.block(node.body)
        return Node("loop", node.token, {"test": test, "steps": steps, "body": body}), test is None

    def do_block(self, node):
        # One of no name is left by nothing: it is what says where it begins.
        if node.name == "_":
            body, leaves = self.block(node.body)
            return Node("block", node.token, {"name": node.name, "body": body}), leaves

        if node.name in self.labels:
            node.token.error("a block %s is around this one" % node.name)

        self.labels[node.name] = False
        body, leaves = self.block(node.body)

        if not self.labels.pop(node.name):
            node.token.error("no break is of %s" % node.name)

        return Node("block", node.token, {"name": node.name, "body": body}), False

    def do_break(self, node):
        if node.name not in self.labels:
            node.token.error("no block %s is around this" % node.name)

        self.labels[node.name] = True
        return Node("break", node.token, {"name": node.name}), True

    def do_return(self, node):
        frame = self.frame
        result = frame.result

        if frame.named and self.fn.yields and node.value is not None:
            node.token.error("%s yields what it gives: its return has no value" % frame.name)

        if node.value is None:
            if result not in (VOID, None) and not (frame.named and self.fn.yields):
                node.token.error("%s gives a %s" % (frame.name, result))

            frame.result = result or VOID
            return Node("return", node.token, {"value": None}), True

        if result in (VOID, NEVER):
            node.token.error("%s gives nothing" % frame.name)

        v = self.value(node.value, result)
        v = self.given(v, result, node.value.token) if result else self.concrete(self.taken(v))
        frame.result = v.type
        self.returned(v, node.token)
        return Node("return", node.token, {"value": v}), True

    def returned(self, v, token):
        if not self.program.holding(v.type):
            return

        here = self.frame.here
        self.lasts(v.holds, here.depth if here else 0, token, "returned", v.type, given=bool(here))

        if here:
            here.holds |= v.holds

    def do_tail(self, node):
        """The last call: nothing of this one's is there while it runs."""
        if not self.frame.named or self.fn.yields or self.within:
            node.token.error("%s: no call is the last" % (
                "this function has no name" if not self.frame.named else "%s yields" % self.fn.name if self.fn.yields else "what this for goes through is not at its end"))

        v = self.value(node.value, caught=True)

        if v.type != self.instance.result or v.throws and not self.fn.throws:
            node.token.error("a tail call gives what %s does, a %s: this is a %s" % (self.fn.name, self.instance.result, v.type))

        for arg in v.of:
            if self.program.holding(arg.type):
                self.lasts(arg.holds, 0, node.token, "given to a tail call", arg.type)

        for scope in self.scopes:
            for var in scope.values():
                if self.program.owner(var.type):
                    node.token.error("%s is destroyed after this call: it is not the last" % var.name)

        return Node("tail", node.token, {"value": v}), True

    def do_throw(self, node):
        if not self.flies():
            node.token.error("%s does not say it throws" % self.frames[0].name)

        return Node("throw", node.token, {"value": self.given(self.value(node.value), I32, node.value.token)}), True

    def do_local(self, node):
        t = self.program.type(node.type, self.letters)
        v = self.given(self.value(node.value, t), t, node.value.token) if node.value else None
        return self.new(node.token, t, v), False

    def new(self, token, t, v):
        """A new local with what it is given: zeros when that is nothing."""
        var = self.declare(token, t)

        if v is not None and self.program.holding(var.type):
            var.holds |= v.holds
            self.lasts(v.holds, var.depth, token, "in %s" % var.name, var.type)

        return Node("local", token, {"var": var, "value": v})

    def do_names(self, node):
        v = self.some(self.value(node.value))

        if v.type.kind != "tuple" or len(v.type.of) != len(node.names):
            node.token.error("this is a %s, and is given to %d names" % (v.type, len(node.names)))

        vars_ = []

        for token, t in zip(node.names, v.type.of):
            if self.find(token.text):
                token.error("%s is there already: a value of several is given to new names" % token.text)

            vars_.append(self.new(token, t, Value("got", t, token, holds=v.holds)).var)

        return Node("names", node.token, {"vars": vars_, "value": v}), False

    def target(self, e):
        """The place a value is put in. To put one there is not to read it."""
        root = e

        while root.kind in ("field", "index", "within"):
            root = root.of

        var = self.find(root.name) if root.kind == "name" else None
        read = var.read if var else False
        place = self.value(e)

        if var and place.root is var:
            var.read = read

        if not place.place:
            e.token.error("this is no place to put a value in")

        if not place.mut:
            held_ = root.name if root.kind == "name" and (not var or place.root is var) else "what is behind a *T, with no mut,"
            e.token.error("%s is not to be changed" % held_)

        return place

    def do_assign(self, node):
        to, op, token = node.to, node.op, node.token

        if op == "=" and to.kind == "name" and to.name != "_" and not self.find(to.name) and not self.program.variable(to.name):
            v = self.taken(self.value(node.value))
            v = self.concrete(v) if v.type.kind != "name" else self.function_of(v)
            return self.new(to.token, v.type, v), False

        if op == "=" and to.kind == "name" and to.name == "_":
            v = self.concrete(self.taken(self.some(self.value(node.value))))
            return self.new(to.token, v.type, v), False

        place = self.target(to)
        t = place.type

        if op == "=":
            v = self.given(self.value(node.value, t), t, node.value.token)
            self.put(place, v, token)
            return Node("assign", token, {"to": place, "value": v}), False

        self.numeric(place, token)
        v = self.numeric(self.value(node.value), token)
        v = self.concrete(v) if op in ("<<=", ">>=") else self.given(v, t, node.value.token)

        if op in ("<<=", ">>=") and v.const is not None and not 0 <= v.const < bits(t) or op in ("/=", "%=") and v.const == 0:
            token.error("%s %d of a %s" % (op, v.const, t))

        return Node("change", token, {"to": place, "value": v, "op": op[:-1]}), False

    def function_of(self, v):
        fns = self.program.functions[v.data]

        if any(fn.yields for fn in fns):
            v.token.error("%s yields: it is what a for goes through" % v.data)

        if len(fns) != 1 or fns[0].letters:
            v.token.error("which %s is this? Name its type, f: fn(...) = %s" % (v.data, v.data))

        return self.given(v, fns[0].type, v.token)

    def put(self, place, v, token):
        if not self.program.holding(place.type):
            return

        of = place

        while of.kind in ("field", "index", "deref"):
            of = of.of[0]
            self.ended(of.type, v, token)

        if place.root:
            place.root.holds |= v.holds
            self.lasts(v.holds, place.root.depth, token, "in %s" % place.root.name, place.type)
        elif self.making(place):
            self.lasts(v.holds, 0, token, "in what construct makes", place.type)
        else:
            self.lasts(v.holds, -1, token, "kept behind a pointer", place.type)

    def making(self, place):
        """Whether a place is in what a construct makes, which is its
        caller's: what that gave it may be there."""
        while place.kind == "field" or place.kind == "index" and place.of[0].type.kind == "array":
            place = place.of[0]

        return self.fn and self.fn.name == "construct" and place.kind == "deref" and place.of[0].kind == "local" \
            and place.of[0].data is self.instance.vars[0]

    def do_say(self, node):
        v = self.value(node.value)

        if v.kind not in ("call", "through", "raise"):
            node.token.error("this says nothing by itself")

        return Node("say", node.token, {"value": v}), v.type == NEVER

    def do_otherwise(self, node):
        """x = f() else e: what is done when f throws, or gives none."""
        of, token = node.of, node.token
        v = self.value(of.value, caught=True)

        if not v.throws and v.type.kind == "maybe":
            v = self.taken(v)

        if not v.throws and v.type.kind != "maybe":
            of.value.token.error("this neither throws nor may be none: there is no else")

        if node.error and not v.throws:
            node.error.error("null says nothing of why it is")

        t = v.type if v.throws else v.type.to
        error = self.fresh(node.error, I32) if node.error else None
        body, leaves = self.bound([error], self.block, node.body) if error else self.block(node.body)
        got = Value("got", t, v.token, holds=v.holds)
        then = None

        if of.kind == "assign":
            if of.op != "=":
                of.token.error("an else is of x = f(), or of f()")

            if not leaves:
                token.error("this else goes on, and there is no %s then: it returns, throws or breaks" % (of.to.name if of.to.kind == "name" else "value"))

            name = of.to.name if of.to.kind == "name" else None
            self.some(got)

            if name and not self.find(name) and not self.program.variable(name):
                then = self.new(of.to.token, t, got)
            else:
                place = self.target(of.to)
                self.put(place, got, token)
                then = Node("assign", token, {"to": place, "value": self.given(got, place.type, token)})

        return Node("otherwise", token, {"value": v, "error": error, "body": body, "then": then, "got": got}), False


def held(values):
    return frozenset().union(*(v.holds for v in values))


def yields(v):
    return v.kind == "call" and v.data.fn.yields


def _data_name(v):
    if v.kind in ("construct", "new_construct"):
        return (v.type if v.kind == "construct" else v.type.to).name

    return v.data.fn.name if v.kind == "call" else v.data


Value.data_name = _data_name
