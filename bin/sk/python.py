"""A checked program with a GC as one file of Python, over bin/sk/rt.py: what a
compiler written in the language begins from, where there is no other. Python is
the GC."""
import builtins
import keyword
import os
import re
from pathlib import Path

from check import NEVER, Frame as Made, Value, numbered
from kinds import BOOL, CSTR, NUMBER, VOID, Type, bits, iterated, limits, signed
from syntax import Node

RESERVED = {*keyword.kwlist, *keyword.softkwlist, *dir(builtins), "os", "re", "sys", "threading"}
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RUNTIME = (Path(__file__).resolve().parent / "rt.py").read_text()
OF_C = set(re.findall(r"^def c__(\w+)\(", RUNTIME, re.M))
BYTE = Type("int", "u8")
# Values that are worked out with nothing changed by it: what is before one, or
# after it, may be.
QUIET = {"const", "null", "text", "function", "c_function", "sizeof", "local", "global", "field", "deref", "address", "index", "slice", "count", "items",
         "binary", "wraps", "flip", "not", "logic", "truth", "compare", "widen", "as", "wrap", "to", "select", "make", "tuple", "list", "got"}
# Those that have steps in them, which are lines before the one it is on.
STEPS = {"lambda", "closure", "block"}
# Those that are the same whenever they are looked at.
FIXED = {"const", "null", "text", "function", "c_function", "sizeof"}


def own(name):
    """A name of a program's as Python may have it."""
    return name + "_" if name in RESERVED else name


def inside(of):
    """The parts of a step or a value, and of what is made in one."""
    if isinstance(of, Value):
        yield from of.of
        yield of.data
    elif isinstance(of, Node):
        yield from of.at.values()
    elif isinstance(of, Made):
        yield of.body
    elif isinstance(of, dict):
        yield from of.values()
    elif isinstance(of, (list, tuple)):
        yield from of


def has(v, kinds):
    return isinstance(v, Value) and v.kind in kinds or any(has(x, kinds) for x in inside(v))


def quiet(v):
    return v.kind in QUIET and all(quiet(x) for x in v.of)


class Level:
    """A loop of Python's, which a block that is left is too: out is the name
    that says this one is left from a loop in it, and through are those of what
    is around it, looked at as it is done."""
    def __init__(self, label):
        self.label, self.out, self.through = label, None, {}


class Frame:
    """A function of Python's: one of the program's, or one made in another.
    mine is what an error of one made in this is known by, which lands here; and
    raises is of one that throws what its type does not say. outer are the names
    of others that it changes."""
    def __init__(self, around, throws, mine):
        self.around, self.throws, self.mine = around, throws, mine
        self.levels, self.lands, self.raises, self.outer = [], False, False, {}


class Writer:
    def __init__(self, program, name):
        self.program, self.name = program, name
        # What there is to be written yet, by who writes it; and the globals.
        self.todo, self.globals = [], []
        self.named, self.taken, self.names, self.had = {}, {}, {}, set()
        self.count, self.lines, self.deep = 0, [], 0
        # Where each local is made; those a pointer is to; and those the step
        # that is being written makes.
        self.frame, self.homes, self.boxed, self.pending = None, {}, set(), []

    def once(self, rule, of, name):
        """The name of what is written once, and is to be written then."""
        if (rule, of) not in self.named:
            self.taken[name] = self.taken.get(name, 0) + 1
            self.named[rule, of] = "%s__%d" % (name, self.taken[name])
            self.todo.append((rule, of, self.named[rule, of]))

        return self.named[rule, of]

    # ---- types

    def thing(self, t):
        """Whether a value of a type is changed where it is: a pointer to one is
        it, and who is given one is given another."""
        return t.kind == "array" or t.kind == "struct" and t.name != "Any"

    def things(self, t):
        """Whether there is a thing in a value of a type."""
        return self.thing(t) or t.kind in ("maybe", "tuple") and any(self.things(x) for x in t.of)

    def depth(self, t):
        """In how many [N] the things of one are."""
        return 1 + self.depth(t.to) if t.kind == "array" and self.thing(t.to) else 0

    def struct(self, t):
        """The name of the class of a struct."""
        if t.name == "Array":
            return "Array__"

        if self.program.layout(t):
            raise SystemExit("%s: the Python has no %s, a struct of C's" % (self.name, t))

        return self.once(self.klass, t, t.name)

    def zero(self, t):
        """A new value of zeros; None of what has none of these."""
        if t == BOOL:
            return "False"

        if t.kind == "int":
            return "0"

        if t.kind == "slice":
            return "NONE__"

        if t.kind == "tuple":
            return "(%s)" % ", ".join(self.zero(x) for x in t.of)

        if t.kind == "array":
            return "bytearray(%d)" % t.count if t.to == BYTE else \
                ("[%s for _ in range(%d)]" if self.things(t.to) else "[%s] * %d") % (self.zero(t.to), t.count)

        if t.kind == "struct" and t.name == "Array":
            return "Array__(bytearray())" if t.to == BYTE else "Array__([])"

        return self.struct(t) + "()" if self.thing(t) else "None"

    def copied(self, t, text):
        """Another of the same."""
        if not self.things(t):
            return text

        return text + ".copy__()" if t.kind == "struct" else "%s(%s)" % (self.copier(t), text)

    def copier(self, t):
        if t.kind == "struct":
            return self.struct(t) + ".copy__"

        return self.once(self.copy, t, "copy") if t.kind != "array" or self.things(t.to) else "all__"

    def ended(self, t, text):
        return "%s(%s)" % (self.ender(t), text)

    def ender(self, t):
        return self.once(self.end, t, "end")

    # ---- values: one as it is, for who looks at it, and given() for who has it

    def __call__(self, v):
        return getattr(self, "of_" + v.kind)(v)

    def given(self, v):
        text = self(v)
        return self.copied(v.type, text) if v.place else text

    def several(self, values, each=None):
        """Values one after another: where one has lines of its own, those
        before it are worked out before these."""
        texts = []

        for v in values:
            before = len(self.lines)
            text = (each or self.given)(v)
            lines = self.lines[before:]

            if lines:
                del self.lines[before:]
                texts = [was if x.kind in FIXED else self.kept(was) for x, was in zip(values, texts)]
                self.lines += lines

            texts.append(text)

        return texts

    def kept(self, text, name="t"):
        name = self.fresh(name)
        self.say("%s = %s" % (name, text))
        return name

    def fits(self, t, text, low=True, high=True):
        """A number, or the end of the program where it is none of its type."""
        least, most = limits(t)
        return "(n__ if %s(n__ := %s)%s else over__())" % ("%d <= " % least if low else "", text, " <= %d" % most if high else "")

    def of_const(self, v):
        return repr(v.const)

    def of_null(self, v):
        return "None"

    def of_text(self, v):
        return repr(v.data)

    def of_function(self, v):
        self.by_hand(v)
        return self.function(v.data)

    def by_hand(self, v):
        if iterated(v.type.to if v.type.kind == "maybe" else v.type):
            v.token.error("the Python goes through what yields, and x for x in y: not through a function that is given put")

    def of_sizeof(self, v):
        if v.data.kind != "int":
            v.token.error("the Python does not know how large a %s is" % v.data)

        return str(bits(v.data) // 8)

    def of_local(self, v):
        return self.local(v.data)

    def local(self, var, changed=False):
        name = self.names.get(var) or own(var.name)

        if var in self.boxed:
            return name + ".v"

        if changed and self.homes[var] is not self.frame:
            self.frame.outer[name] = None

        return name

    def of_global(self, v):
        """A global, which is made before one that has it in what it is."""
        g, name = v.data, own(v.data.name)

        if name not in self.had:
            self.had.add(name)
            was = self.lines, self.deep, self.frame
            self.lines, self.deep, self.frame = [], 0, Frame(None, True, "mine__")
            self.say("G__.%s = %s" % (name, self.given(g.value) if g.value else self.zero(g.type)))
            self.globals += self.lines
            self.lines, self.deep, self.frame = was

        return "G__." + name

    def of_field(self, v):
        self.struct(v.of[0].type)
        return "%s.%s" % (self(v.of[0]), own(v.data))

    def of_bits(self, v):
        self.struct(v.of[0].type)

    def of_deref(self, v):
        return self(v.of[0]) + ("" if self.thing(v.type) else ".v")

    def of_address(self, v):
        """A pointer to a place: to a thing, it is that."""
        of = v.of[0]

        if self.thing(of.type):
            return self(of)

        if of.kind == "local":
            return own(of.data.name)

        if of.kind == "global":
            return "Field__(G__, %r)" % self(of)[len("G__."):]

        if of.kind == "field":
            self.struct(of.of[0].type)
            return "Field__(%s, %r)" % (self(of.of[0]), own(of.data))

        if of.kind == "deref":
            return self(of.of[0])

        if of.kind == "index":
            a, at = self.several(of.of, self)
            return "item__(%s, %s)" % (a, at) if of.of[0].type.kind == "slice" else "Item__(%s, %s)" % (a, self.within(at, of))

        v.token.error("the Python has no pointer to that")

    def within(self, at, v):
        """An index of an [N]T, looked at."""
        count = v.of[0].type.count
        return at if v.of[1].const is not None else "n__ if (n__ := %s) < %d else outside__(n__, %d)" % (at, count, count)

    def of_index(self, v):
        of, at = self.several(v.of, self)

        if v.of[0].type.kind == "array":
            return "%s[%s]" % (of, self.within(at, v))

        s = of if of.isidentifier() else self.fresh("s")
        return "%s.a[%s.o + (n__ if (n__ := %s) < %s.n else outside__(n__, %s.n))]" % (s if s == of else "(%s := %s)" % (s, of), s, at, s, s)

    def of_slice(self, v):
        return "array__(%s)" % self(v.of[0])

    # A list where a slice is wanted.
    of_listed = of_slice

    def of_sliced(self, v):
        self.of_no_things(v, v.type.to)
        return "sliced__(%s, %s)" % tuple(self.several(v.of))

    def of_no_things(self, v, t):
        """A pointer to several is by the place of the first."""
        if self.thing(t):
            v.token.error("the Python has no pointer to several %s" % t)

    def of_count(self, v):
        return self(v.of[0]) + ".n"

    def of_items(self, v):
        of = v.of[0]
        self.of_no_things(v, of.type.to)
        return ("items__(%s)" if of.type.kind == "slice" else "Item__(%s, 0)") % self(of)

    def of_binary(self, v):
        return self.operator(v.data, v.type, *self.several(v.of), v.of[1].const)

    def operator(self, op, t, a, b, known):
        """a op b, of a type: known is b, when the compiler knows it."""
        if op in ("&", "|", "^"):
            return "(%s %s %s)" % (a, op, b)

        if op in ("+", "-", "*"):
            return self.fits(t, "%s %s %s" % (a, op, b), low=signed(t) or op == "-", high=signed(t) or op != "-")

        if op in ("<<", ">>"):
            text = "(%s %s %s)" % (a, op, b if known is not None else "by__(%s, %d)" % (b, bits(t)))
            return self.wrapped(t, text) if op == "<<" else text

        if signed(t):
            return "%s(%s, %s, %d)" % ("quotient__" if op == "/" else "rest__", a, b, bits(t))

        return "(%s %s %s)" % (a, "//" if op == "/" else "%", b if known else "some__(%s)" % b)

    def wrapped(self, t, text):
        return "signed__(%s, %d)" % (text, bits(t)) if signed(t) else "(%s & %d)" % (text, limits(t)[1])

    def of_wraps(self, v):
        return self.wrapped(v.type, "(%s)" % (" %s " % v.data).join(self.several(v.of)))

    def of_flip(self, v):
        text = self(v.of[0])
        return "(~%s)" % text if signed(v.type) else "(%s ^ %d)" % (text, limits(v.type)[1])

    def of_not(self, v):
        return "(not %s)" % self(v.of[0])

    def of_logic(self, v):
        """The second is worked out only when the first does not say."""
        a, b = v.of

        if not has(b, STEPS):
            return "(%s %s %s)" % (self(a), v.data, self(b))

        got = self.kept(self(a))
        self.say("if %s%s:" % ("" if v.data == "and" else "not ", got))
        self.deep += 1
        self.say("%s = %s" % (got, self(b)))
        self.deep -= 1
        return got

    def of_truth(self, v):
        return ("(%s is not None)" if v.of[0].type.kind == "maybe" else "(%s != 0)") % self(v.of[0])

    def of_compare(self, v):
        """Where two pointers to what is no thing are, is looked at; two to a
        thing are of one or not."""
        a, b = self.several(v.of, self)
        t = v.of[0].type.to if v.of[0].type.kind == "maybe" else v.of[0].type
        same = "null" in (v.of[0].kind, v.of[1].kind) or t.kind == "pointer" and self.thing(t.to)
        return "(%s %s %s)" % (a, {"==": "is", "!=": "is not"}[v.data] if same else v.data, b)

    def of_widen(self, v):
        return self.given(v.of[0])

    def of_as(self, v):
        """A ?T is a T that is there; of a T that may itself be none, it is a
        tuple of that."""
        of, t = v.of[0].type, v.type
        double = t.kind == "maybe" and t.to.kind == "maybe" and not (of.kind == "maybe" and of.to.kind == "maybe")
        return ("(%s,)" if double else "%s") % self.given(v.of[0])

    def there(self, t, text):
        return text + "[0]" if t.to.kind == "maybe" else text

    def of_wrap(self, v):
        text = self(v.of[0])
        return "int(%s)" % text if v.of[0].type == BOOL else self.wrapped(v.type, text)

    def of_to(self, v):
        text = self(v.of[0])
        return "int(%s)" % text if v.of[0].type == BOOL else self.fits(v.type, text)

    def of_cast(self, v):
        s, t = (x.to if x.kind == "maybe" else x for x in (v.of[0].type, v.type))
        text = self(v.of[0])

        if s == t or s.kind == t.kind == "pointer" and not self.thing(s.to) and not self.thing(t.to):
            return text

        if t == CSTR and s.kind == "pointer" and s.to in (VOID, BYTE):
            return "text__(%s)" % text

        if s == CSTR and t.kind == "pointer" and t.to in (VOID, BYTE):
            return "Item__(%s + b'\\0', 0)" % text

        v.token.error("the Python has no cast of a %s to a %s" % (v.of[0].type, v.type))

    def of_select(self, v):
        test, a, b = v.of

        if has(a, STEPS) or has(b, STEPS):
            v.token.error("the Python has no block in a select")

        return "(%s if %s else %s)" % (self.given(a), self(test), self.given(b))

    def of_make(self, v):
        return "%s(%s)" % (self.struct(v.type), ", ".join(self.several(v.of)))

    def of_tuple(self, v):
        return "(%s)" % ", ".join(self.several(v.of))

    def of_list(self, v):
        return ("bytearray([%s])" if v.type.to == BYTE else "[%s]") % ", ".join(self.several(v.of))

    def of_whole(self, v):
        return self.whole(v.type, v.data, self.several(v.of))

    def of_new(self, v):
        return self.whole(v.type.to, v.data, self.several(v.of))

    def whole(self, t, which, texts):
        if t.kind == "array":
            return "filled__(%s, %s)" % (self.zero(t), ", ".join("(%d, %s)" % part for part in zip(which, texts)))

        return "%s(%s)" % (self.struct(t), ", ".join("%s=%s" % (own(name), text) for name, text in zip(which, texts)))

    # ---- calls

    def called(self, v, args=None):
        """A call of any kind, and what it is given, when that is known."""
        args = self.several(v.of) if args is None else args

        if v.kind == "through":
            return "%s(%s)" % (args[0], ", ".join(args[1:]))

        if v.kind == "c_call":
            return "%s(%s)" % (self.of_c_function(v), ", ".join(args))

        if v.kind == "call":
            return self.extern(v, args) if v.data.fn.extern else "%s(%s)" % (self.function(v.data), ", ".join(args))

        t = v.type if v.kind == "construct" else v.type.to
        how = "madeOrEnded__(%s, " % self.ender(t) if v.throws and self.program.ends(t) else "made__("
        return how + ", ".join([self.function(v.data), self.zero(t), *args]) + ")"

    of_construct = of_new_construct = of_call = of_c_call = of_through = called

    def of_c_function(self, v):
        if v.data not in OF_C:
            v.token.error("the Python has no c.%s: bin/sk/rt.py is where it would be" % v.data)

        return "c__" + v.data

    of_c_var = of_c_function

    def extern(self, v, args):
        """What the compiler makes itself."""
        name, t = v.data.fn.name, next(iter(v.data.letters.values()), None)

        if name == "any":
            return args[0]

        if name == "as":
            return "as__(%s, %s)" % (*args, self.struct(t))

        if name == "all":
            return "array__(%s.a)" % args[0]

        if name in ("part", "bytesOf"):
            return "%s__(%s)" % (name, ", ".join(args))

        if name == "copy" and self.things(t):
            return "copyThings__(%s, %s, %s, %s)" % (*args, self.copier(t), self.depth(t) if self.thing(t) else None)

        if name == "resize" and self.things(t):
            return "resizeThings__(%s, %s, lambda: %s, %s)" % (*args, self.zero(t), self.copier(t))

        if name in ("copy", "resize"):
            return "%s__(%s)" % (name, ", ".join([*args, *[self.zero(t)] * (name == "resize")]))

        if name == "swap":
            return "swap__(%s, %s, %d)" % (*args, self.depth(t)) if self.thing(t) else "swapValues__(%s, %s)" % tuple(args)

        return "taken__(%s, %s, %d)" % (*args, self.zero(t), self.depth(t)) if self.thing(t) else "takenValue__(%s, %s)" % (*args, self.zero(t))

    def of_raise(self, v):
        self.raised()
        return self(v.of[0])

    def raised(self):
        """An error goes out of this function: of one made in another whose type
        says none, by way of who has it, to there."""
        if not self.frame.throws:
            self.frame.raises = True

    def of_got(self, v):
        return self.names[v]

    # ---- functions made in others

    def made(self, params, throws, steps):
        """A function made here, on lines before the step it is made in."""
        name = self.fresh("make")
        was, pending = self.lines, self.pending
        self.lines, self.pending, self.frame = [], [], Frame(self.frame, throws, self.fresh("mine"))
        self.deep += 1
        heads = self.heads(params)
        self.steps(steps)
        body = self.framed()
        self.deep -= 1
        self.lines, self.pending, self.frame = was, pending, self.frame.around
        self.say("def %s(%s):" % (name, ", ".join(heads)))
        self.lines += body
        return name

    def heads(self, params):
        """The names of what a function is given: None is of one nobody reads."""
        heads = [self.target(var) if var else self.fresh("unread") for var in params]

        for var in params:
            if var:
                self.boxes(var)

        return heads

    def framed(self):
        """The lines of a function with what is around all of them, known when
        they are written: an error of one made here, which came by way of who
        was given it, is this one's; and its own goes that way too, when nobody
        there knows that it throws."""
        frame, lines, self.lines = self.frame, self.lines, []

        if frame.outer:
            self.say("nonlocal %s" % ", ".join(frame.outer))

        if frame.lands:
            self.say("%s = object()" % frame.mine)

        if not frame.lands and not frame.raises:
            self.lines += lines

            if not lines:
                self.say("pass")

            return self.lines

        self.say("try:")
        self.lines += ["    " + line for line in lines]

        if frame.throws:
            on = "raise Error__(e__.error) from None"
        else:
            on = "raise Flown__(e__.error, %s) from None" % frame.around.mine
            frame.around.lands = True

        if frame.lands:
            self.say("except Flown__ as e__:")
            self.say("    if e__.of is not %s:" % frame.mine)
            self.say("        raise")
            self.say("")
            self.say("    " + on)

        if frame.raises:
            self.say("except Error__ as e__:")
            self.say("    " + on)

        return self.lines

    def of_lambda(self, v):
        self.by_hand(v)
        return self.made(v.data.vars, v.data.throws, v.data.body)

    def of_closure(self, v):
        return "Iter__(%s)" % self.made([], False, v.data["steps"])

    def of_later(self, v):
        """The call of a function that yields, for later: what it is given is
        worked out now."""
        call = v.data
        args = [self.function(call.data), *self.several(call.of)]

        if call.throws:
            self.frame.lands = True
            args = ["thrown__", self.frame.mine, *args]

        return "Iter__(%s)" % ", ".join(args)

    # ---- functions

    def function(self, instance):
        if instance.fn.extern:
            return instance.fn.name + "__"

        return self.once(self.body, instance, instance.fn.name)

    def body(self, instance, name):
        fn = instance.fn
        self.deep, self.pending, self.frame = 1, [], Frame(None, True, "mine__")
        self.boxed |= set(self.pointed(instance.body))
        named = {var.name: var for var in instance.vars}
        heads = self.heads([named.get(param.text) for param, _ in fn.item.params])
        self.steps(instance.body)
        path = os.path.relpath(fn.item.token.path, ROOT) if os.path.isabs(fn.item.token.path) else fn.item.token.path
        return ["# %s:%d" % (path, fn.item.token.line), "def %s(%s):" % (name, ", ".join(heads)), *self.framed()]

    def pointed(self, of):
        """The locals a pointer is to, of those that are no things."""
        if isinstance(of, Value) and of.kind == "address" and of.of[0].kind == "local" and not self.thing(of.of[0].type):
            yield of.of[0].data

        for part in inside(of):
            yield from self.pointed(part)

    # ---- steps

    def say(self, text):
        self.lines.append("    " * self.deep + text if text else "")

    def fresh(self, name):
        self.count += 1
        return "%s__%d" % (name, self.count)

    def target(self, var):
        """The name a new local has where Python gives it what it is."""
        if var.name != "_":
            return own(var.name)

        self.names[var] = self.fresh("unread")
        return self.names[var]

    def boxes(self, var):
        """A new local that has its value: in a box, when a pointer is to it."""
        self.homes[var] = self.frame

        if var in self.boxed:
            self.say("%s = Box__(%s)" % (own(var.name), own(var.name)))

    def under(self, rule, *args):
        """What is under a header."""
        self.deep += 1
        before = len(self.lines)
        rule(*args)

        if len(self.lines) == before:
            self.say("pass")

        self.deep -= 1

    def block(self, steps, vars_=()):
        """Steps under a header, where there are new locals of that."""
        for var in vars_:
            self.boxes(var)

        self.ending(vars_, steps)

    def steps(self, steps):
        for i, step in enumerate(steps):
            around, self.pending = self.pending, []
            getattr(self, "do_" + step.kind)(step)
            new, self.pending = self.pending, around

            if any(self.program.ends(var.type) for var in new):
                return self.ending(new, steps[i + 1:])

    def ending(self, vars_, steps):
        """The steps there are once locals are, and the ends of these."""
        ends = [self.ended(var.type, self.local(var)) for var in vars_ if self.program.ends(var.type)]

        if not ends:
            return self.steps(steps)

        self.say("try:")
        self.under(self.steps, steps)
        self.say("finally:")

        for end in reversed(ends):
            self.say("    " + end)

    def do_local(self, step):
        var = step.var
        text = self.given(step.value) if step.value else self.zero(var.type)
        self.say("%s = %s" % (self.target(var), "Box__(%s)" % text if var in self.boxed else text))
        self.homes[var] = self.frame
        self.pending.append(var)

    def do_names(self, step):
        text = self.given(step.value)
        self.say("%s = %s" % (", ".join(self.target(var) for var in step.vars), text))

        for var in step.vars:
            self.boxes(var)

        self.pending += step.vars

    def do_assign(self, step):
        """What a place is given is worked out first, and then which that is."""
        place, value = step.to, step.value
        thing, ends = self.thing(place.type), self.program.ends(place.type)
        text = self.given(value)

        if ends or has(place, STEPS) or thing and place.kind != "local" and not (quiet(place) and quiet(value)):
            text = self.kept(text)

        to = self.local(place.data, changed=not thing) if place.kind == "local" else self(place)

        if ends:
            self.say(self.ended(place.type, to))

        if not thing:
            self.say("%s = %s" % (to, text))
        elif place.type.kind == "struct":
            self.say("%s.set__(%s)" % (to, text))
        else:
            self.say("put__(%s, %s, %d)" % (to, text, self.depth(place.type)))

    def do_change(self, step):
        place, value = step.to, step.value
        text = self(value)

        if not quiet(value):
            text = self.kept(text)

        if place.kind == "local":
            to = self.local(place.data, changed=True)
        elif quiet(place) and not has(place, {"index"}):
            to = self(place)
        else:
            to = self.kept(self.of_address(Value("address", place.type, place.token, [place])), "p") + ".v"

        self.say("%s = %s" % (to, self.operator(step.op, place.type, to, text, value.const)))

    def do_say(self, step):
        value, text = step.value, self(step.value)
        self.say(self.ended(value.type, text) if value.type not in (VOID, NEVER) and self.program.ends(value.type) else text)

    def do_if(self, step, word="if"):
        t, var, other = step.test.type, step.var, step.other

        if not var:
            self.say("%s %s:" % (word, self(step.test)))
            self.under(self.block, step.then)
        elif t.to.kind == "maybe":
            got = self.kept(self.given(step.test), "got")
            self.say("if %s is not None:" % got)
            self.say("    %s = %s[0]" % (self.target(var), got))
            self.under(self.block, step.then, [var])
        else:
            text = self.given(step.test)
            self.say("%s (%s := %s) is not None:" % (word, self.target(var), text))
            self.under(self.block, step.then, [var])

        if not other:
            return

        # One that is alone there goes on with this, if it has no lines before.
        if len(other) == 1 and other[0].kind == "if" and not has(other[0].test, STEPS) and not (other[0].var and other[0].test.type.to.kind == "maybe"):
            self.do_if(other[0], "elif")
        else:
            self.say("else:")
            self.under(self.block, other)

    # A loop, and a block that is left, are loops of Python's: break is of the one
    # it is in, and one that is around that is left after it.

    def level(self, head, label, steps, vars_=(), first=None, last=None):
        """A loop: its header, its steps, and what is done before and after
        these at each turn."""
        level, at = Level(label), len(self.lines)
        self.say(head)
        self.frame.levels.append(level)

        def turn():
            if first:
                first()

            self.block(steps, vars_)

            if last:
                last()

        self.under(turn)
        self.frame.levels.pop()

        if level.out:
            self.lines.insert(at, "    " * self.deep + level.out + " = False")

        for name in level.through:
            self.say("if %s:" % name)
            self.say("    break")

    def off(self, label):
        """A break of a block."""
        levels = self.frame.levels
        at = next(i for i, level in enumerate(levels) if level.label is label)
        to = levels[at]

        if at < len(levels) - 1:
            to.out = to.out or self.fresh("out")
            self.say("%s = True" % to.out)

            for level in levels[at + 1:]:
                level.through[to.out] = None

        self.say("break")

    def do_for(self, step):
        low, high = self.several([step.low, step.high])
        self.level("for %s in range(%s):" % (self.target(step.var), high if low == "0" else "%s, %s" % (low, high)), None, step.body, [step.var])

    def do_each(self, step):
        of = step.value
        text = self(of)

        if of.throws:
            self.raised()

        self.level("for %s in %s:" % (", ".join(self.target(var) for var in step.vars), text), None, step.body, step.vars)

    def do_yield(self, step):
        self.say("yield " + self.given(step.value))

    def do_step(self, step):
        self.steps(step.body)
        self.steps(step.steps)

    def do_loop(self, step):
        def leave():
            self.say("if not %s:" % self(step.test))
            self.say("    break")

        if step.word == "do":
            self.level("while True:", None, step.body, last=leave)
        elif step.test and has(step.test, STEPS):
            self.level("while True:", None, step.body, first=leave)
        else:
            self.level("while %s:" % (self(step.test) if step.test else "True"), None, step.body)

    def do_block(self, step):
        if step.label:
            self.level("while True:", step.label, step.body, last=lambda: self.say("break"))
        else:
            self.steps(step.body)

    def of_block(self, v):
        got = self.fresh("gives")
        self.names[v.data.label] = got, v.type
        self.do_block(v.data)
        return got

    def do_break(self, step):
        if step.value:
            got, of = self.names[step.label]
            self.say("%s = %s" % (got, self.given(numbered(step.value, of) if step.value.type == NUMBER else step.value)))

        self.off(step.label)

    def do_return(self, step):
        self.say("return " + self.given(step.value) if step.value else "return")

    do_tail = do_return

    def do_throw(self, step):
        self.raised()
        self.say("raise Error__(%s)" % self(step.value))

    def do_otherwise(self, step):
        value, got = step.value, self.fresh("got")

        if value.throws:
            # What it is given is worked out first: an error of that is not its.
            args = self.several(value.of)

            if not all(quiet(x) for x in value.of):
                args = [text if x.kind in FIXED else self.kept(text) for x, text in zip(value.of, args)]

            text, error = self.called(value, args), self.fresh("e")
            self.say("try:")
            self.say("    %s = %s" % (got, text))
            self.say("except Error__ as %s:" % error)

            if step.error:
                self.say("    %s = %s.error" % (self.target(step.error), error))

            self.under(self.block, step.body, [step.error] if step.error else [])
        else:
            self.say("%s = %s" % (got, self.given(value)))
            self.say("if %s is None:" % got)
            self.under(self.block, step.body)

        self.names[step.got] = got if value.throws else self.there(value.type, got)

        if step.then:
            getattr(self, "do_" + step.then.kind)(step.then)
        elif value.type != VOID and self.program.ends(value.type):
            self.say("else:")
            self.say("    " + self.ended(value.type, self.names[step.got]))

    # ---- the file

    def write(self):
        ways = [i for fns in self.program.functions.values() for fn in fns if fn.item.exported == "main" for i in fn.instances.values()]

        if not ways:
            raise SystemExit("%s: a program has a way in: @export_c(main) before a function" % self.name)

        main, parts = self.function(ways[0]), []

        # What is come to from there, and from that: a library has more.
        while self.todo:
            rule, of, name = self.todo.pop(0)
            self.lines = []
            parts.append(rule(of, name))

        parts = [[RUNTIME.rstrip("\n")], ["# ---- %s ----" % self.name], *parts, self.globals, ['if __name__ == "__main__":', "    run__(%s)" % main]]
        return "\n\n\n".join("\n".join(part) for part in parts if part) + "\n"

    def end(self, t, name):
        """What is done as a value of a type ends."""
        self.deep = 1

        if t.kind == "maybe":
            self.say("if x is not None:")
            self.say("    " + self.ended(t.to, self.there(t, "x")))
        elif t.kind in ("array", "tuple"):
            for i, of in enumerate(t.of if t.kind == "tuple" else t.of * t.count):
                if self.program.ends(of):
                    self.say(self.ended(of, "x[%d]" % i))
        else:
            fn = self.program.destroy(t)

            if fn:
                self.say("%s(x)" % self.function(next(i for i in fn.instances.values() if i.params[0].to == t)))

            for field, of in self.program.fields(t).items():
                if self.program.ends(of):
                    self.say(self.ended(of, "x." + own(field)))

        return ["def %s(x):" % name, *self.lines]

    def copy(self, t, name):
        """Another of what has things in it."""
        if t.kind == "array":
            text = "[%s for y in x]" % self.copied(t.to, "y")
        elif t.kind == "tuple":
            text = "(%s)" % ", ".join(self.copied(of, "x[%d]" % i) for i, of in enumerate(t.of))
        else:
            text = "None if x is None else %s" % ("(%s,)" if t.to.kind == "maybe" else "%s") % self.copied(t.to, self.there(t, "x"))

        return ["def %s(x):" % name, "    return " + text]

    def klass(self, t, name):
        """A struct: its fields are what they are said to be, or zeros."""
        fields = [(own(field), of, self.zero(of)) for field, of in self.program.fields(t).items()]
        # A zero that is another each time.
        new = {field for field, of, zero in fields if self.things(of) and zero != "None"}
        said = ["%s=%s" % (field, "None" if field in new else zero) for field, _, zero in fields]
        lines = ["class %s(Thing__):" % name,
                 "    __slots__ = (%s,)" % ", ".join(repr(field) for field, *_ in fields),
                 "    things__ = {%s}" % ", ".join("%r: %d" % (field, self.depth(of)) for field, of, _ in fields if self.thing(of)), "",
                 "    def __init__(self, %s):" % ", ".join(said),
                 *("        self.%s = %s" % (field, "%s if %s is None else %s" % (zero, field, field) if field in new else field) for field, _, zero in fields), "",
                 "    def copy__(self):",
                 "        return %s(%s)" % (name, ", ".join(self.copied(of, "self." + field) for field, of, _ in fields)), "",
                 "    def set__(self, x):"]

        for field, of, _ in fields:
            how = "self.%s = x.%s" if not self.thing(of) else "self.%s.set__(x.%s)" if of.kind == "struct" else "put__(self.%%s, x.%%s, %d)" % self.depth(of)
            lines.append("        " + how % (field, field))

        return lines


def write(program, name):
    return Writer(program, name).write()
