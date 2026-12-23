"""A checked program as one file of C++, over bin/sk/rt.h."""
import os

from check import NEVER, numbered, quiet
from kinds import BOOL, CSTR, NUMBER, VOID, Type, bits, iterated
from syntax import Node

RESERVED = set("""alignas alignof asm auto bool break case catch char class concept const consteval constexpr constinit continue co_await co_return
co_yield decltype default delete do double dynamic_cast else enum explicit export extern false float for friend goto if inline int long main mutable
namespace new noexcept nullptr operator private protected public register reinterpret_cast requires return short signed sizeof static static_assert
static_cast struct switch template this thread_local throw true try typedef typeid typename union unsigned using virtual void volatile wchar_t while
errno stdin stdout stderr environ assert NULL EOF sk tools""".split())
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# What may be none of these is null then.
NULLS = {"pointer", "function", "cstr"}
# What the compiler makes, where C++ has another thing of that name.
EXTERN = {"Array": "Items"}
NAMES = {"+": "add", "-": "sub", "*": "mul", "/": "div", "%": "mod", "<<": "shl", ">>": "shr"}


def own(name):
    """A name of a program's as C++ may have it."""
    return name + "_" if name in RESERVED else name


class Frame:
    """A function of C++'s, with its result and whether it throws: one of the
    program's; the body of a for of what a function gives, a loop; or one made
    in a call, a closure.
    out is how a loop was left, 1 by a return and the others by a break of a
    block it is in, numbered in breaks. put is who is given what a yield gives.
    mine is the error of what this function made and gave to another, which
    went through it: it is thrown here."""
    def __init__(self, kind, around=None, out="", put="put__", mine="mine__", result=VOID, throws=False):
        self.kind, self.around, self.out, self.put, self.mine = kind, around, out, put, mine
        self.breaks, self.left, self.kept, self.lands = {}, False, False, False
        self.result, self.throws = result, throws
        self.base = around.base if kind == "loop" else self


def string(data):
    return '"%s"' % "".join(chr(c) if 32 <= c < 127 and c not in b'"\\?' else "\\%03o" % c for c in data)


class Writer:
    def __init__(self, program, name):
        self.program, self.name = program, name
        self.structs, self.order, self.used, self.had, self.embedded = set(), [], [], {}, {}
        self.seen, self.names, self.taken = set(), {}, set()
        self.count, self.lines, self.deep, self.still = 0, [], 0, False
        self.frame, self.now, self.calls, self.pointed = Frame("function"), None, {}, set()
        # C's structs a pointer is to, and its functions and variables: how each is declared.
        self.behind, self.of_c = {}, {}

    @property
    def result(self):
        return self.frame.base.result

    @property
    def throws(self):
        return self.frame.base.throws

    # ---- types

    def type(self, t):
        if t in (VOID, BOOL, CSTR) or t.kind == "int":
            return t.name

        if t == NEVER:
            return "void"

        if t.kind == "float":
            return {"f32": "float", "f64": "double"}[t.name]

        if t.kind == "pointer" and self.program.layout(t.to):
            self.behind.setdefault(t.to)
            return "%s%s*" % ("" if t.mut else "const ", self.word(t.to))

        if t.kind == "pointer":
            return ("" if t.mut else "const ") + self.type(t.to) + "*" if t.to.kind not in ("pointer", "cstr", "maybe") else self.type(t.to) + ("*" if t.mut else " const*")

        if t.kind == "maybe":
            return self.type(t.to) if t.to.kind in NULLS else "Maybe<%s>" % self.type(t.to)

        if t.kind == "slice":
            return "Slice<%s>" % (self.type(t.to) if t.mut else self.type(t.to) + " const" if t.to.kind in ("pointer", "cstr", "maybe") else "const " + self.type(t.to))

        if t.kind == "array":
            return "Array<%s, %d>" % (self.type(t.to), t.count)

        if t.kind == "function":
            return "%s<%s>" % ("Variadic" if t.count else "Fn" if self.program.closes(t) else "Bare", ", ".join([self.result_of(t.to, t.throws), *(self.type(x) for x in t.of[1:])]))

        self.need(t)

        if t.kind == "tuple":
            return "Tuple_" + "_".join(self.word(x) for x in t.of)

        if self.program.structs[t.name].extern:
            return EXTERN.get(t.name, t.name) + ("<%s>" % ", ".join(self.type(x) for x in t.of) if t.of else "")

        return self.word(t)

    def word(self, t):
        """A type as a part of a name."""
        if t.kind == "pointer":
            return ("mut_" if t.mut else "to_") + self.word(t.to)

        if t.kind == "slice":
            return ("muts_" if t.mut else "slice_") + self.word(t.to)

        if t.kind == "array":
            return "%d_%s" % (t.count, self.word(t.to))

        if t.kind in ("function", "maybe"):
            return t.kind + "_" + "_".join(self.word(x) for x in t.of)

        return "_".join(["C" + t.name[1:].replace(".", "__") if t.name[:2] == "c." else own(t.name) if t.name else "tuple", *(self.word(x) for x in t.of)])

    def result_of(self, t, throws):
        return "Error<%s>" % self.type(t) if throws else self.type(t)

    def parts(self, t):
        return [("_%d" % i, x) for i, x in enumerate(t.of)] if t.kind == "tuple" else [(self.field(t, name), x) for name, x in self.program.fields(t).items()]

    def field(self, t, name):
        """A field of a struct: what C's are named is a macro too, some."""
        return name + "__" if self.program.layout(t) else own(name)

    def need(self, t):
        """A struct before those that have a value of it."""
        if t in self.structs:
            return

        self.structs.add(t)

        if t.kind == "struct" and self.program.structs[t.name].extern:
            for x in t.of:
                self.type(x)
        else:
            for _, x in self.parts(t):
                self.type(x)

        self.order.append(t)

    # ---- values

    def __call__(self, v):
        return getattr(self, "of_" + v.kind)(v)

    def cast(self, t, text):
        return "static_cast<%s>(%s)" % (self.type(t), text)

    def of_const(self, v):
        t, n = v.type, v.const

        if t == BOOL:
            return "true" if n else "false"

        if t == NUMBER or bits(t) < 32:
            return "%s(%d)" % ("i32" if t == NUMBER else t.name, n)

        if n == -(1 << bits(t) - 1):
            return "%s(%d - 1)" % (t.name, n + 1)

        return "%d%s" % (n, {"u32": "u", "i32": "", "u64": "ull", "i64": "ll"}[t.name])

    def of_null(self, v):
        return "nullptr" if v.type.kind == "null" else self.cast(v.type, "nullptr")

    def of_text(self, v):
        return string(v.data)

    def of_embed(self, v):
        """The bytes of a file, which are the program's: a const may have them."""
        name = self.embedded.setdefault(v.data, "embed%d__" % (len(self.embedded) + 1))
        return "%s{%s, %du}" % (self.type(v.type), name, len(v.data))

    def of_function(self, v):
        t = v.type.to if v.type.kind == "maybe" else v.type
        result, name = self.result_of(t.to, t.throws), self.function(v.data)
        self.pointed.add(v.data)

        if not self.program.closes(t):
            return self.cast(v.type, "&" + name)

        return self.closing(t, result, name)

    def closing(self, t, result, name):
        """A function as a value of a type whose others go through something."""
        text = "static_cast<%s (*)(%s)>(&%s)" % (result, ", ".join(self.type(x) for x in t.of[1:]), name)
        return "sk::named<%s>(%s)" % (text, text)

    def there(self, t, text):
        """What is there of what may be."""
        return text if t.to.kind in NULLS else text + ".value"

    def of_sizeof(self, v):
        return "u32(sizeof(%s))" % self.type(v.data)

    def of_local(self, v):
        return own(v.data.name)

    def of_global(self, v):
        self.had.setdefault(v.data.name, v.data)
        return "sk::%s::%s" % (self.name, own(v.data.name))

    def of_field(self, v):
        of = v.of[0]
        self.type(of.type)
        name = self.field(of.type, v.data)
        return "%s->%s" % (self(of.of[0]), name) if of.kind == "deref" else "%s.%s" % (self(of), name)

    def of_bits(self, v):
        of = v.of[0]
        return "sk::bits%s(&%s)" % (self.some(of.type, v.data), self(of))

    def some(self, t, name):
        """Which bits a field is, for sk::bits and sk::setBits: a number of so
        many of its struct, from which bit of it, and how many."""
        self.type(t)
        of, (at, width) = self.program.fields(t)[name], self.program.layout(t).bits[name]
        size = 8 if of == BOOL else bits(of)
        return "<%s, %du, %du, %du>" % (self.type(of), at // size * size // 8, at % size, width)

    def of_deref(self, v):
        self.type(v.type)
        return "(*%s)" % self(v.of[0])

    def of_address(self, v):
        of = v.of[0]
        return self(of.of[0]) if of.kind == "deref" else "(&%s)" % self(of)

    def of_index(self, v):
        of, at = v.of

        if of.type.kind == "slice":
            return "sk::item(%s, %s)" % (self(of), self(at))

        return "%s.v[%s]" % (self(of), self(at) if at.const is not None else "sk::within(%s, %du)" % (self(at), of.type.count))

    def of_slice(self, v):
        return "%s{%s.v, %du}" % (self.type(v.type), self(v.of[0]), v.of[0].type.count)

    def of_sliced(self, v):
        self.type(v.type.to)
        return "%s{%s, %s}" % (self.type(v.type), self(v.of[0]), self(v.of[1]))

    def of_count(self, v):
        return "%s.count" % self(v.of[0])

    def of_items(self, v):
        of = v.of[0]
        return self(of) + ("" if of.type.kind == "array" and not of.type.count else ".v" if of.type.kind == "array" else ".items")

    def of_binary(self, v):
        (a, b), op, t = v.of, v.data, v.type
        x, y = self(a), self(b)

        if op in ("+", "-", "*") or op in ("/", "%", "<<", ">>") and (b.const is None or b.const == -1):
            return "sk::%s<%s>(%s, %s)" % (NAMES[op], self.type(t), x, y)

        text = "(%s %s %s)" % (x, op, y)
        return self.cast(t, text) if t == BOOL or bits(t) < 32 else text

    def of_wraps(self, v):
        return "sk::wrap%s<%s>(%s, %s)" % ({"+": "Add", "-": "Sub", "*": "Mul"}[v.data], self.type(v.type), self(v.of[0]), self(v.of[1]))

    def of_flip(self, v):
        return self.cast(v.type, "~" + self(v.of[0]))

    def of_not(self, v):
        return "(!%s)" % self(v.of[0])

    def of_logic(self, v):
        return "(%s %s %s)" % (self(v.of[0]), {"and": "&&", "or": "||"}[v.data], self(v.of[1]))

    def of_truth(self, v):
        of = v.of[0]
        return "(%s != %s)" % (self(of), "nullptr" if of.type.kind == "maybe" else "0")

    def of_compare(self, v):
        return "(%s %s %s)" % (self(v.of[0]), v.data, self(v.of[1]))

    def of_widen(self, v):
        return self.cast(v.type, self(v.of[0]))

    of_as = of_wrap = of_widen

    def of_cast(self, v):
        text = "(%s)(%s)" % (self.type(v.type), self(v.of[0]))
        return "u32(reinterpret_cast<uintptr_t>(%s))" % self(v.of[0]) if v.type.kind == "int" else "(%s)" % text

    def of_to(self, v):
        return "sk::to<%s>(%s)" % (self.type(v.type), self(v.of[0]))

    def of_select(self, v):
        return "(%s ? %s : %s)" % tuple(self(x) for x in v.of)

    def of_make(self, v):
        return "%s{%s}" % (self.type(v.type), ", ".join(self(x) for x in v.of))

    of_tuple = of_make

    def of_list(self, v):
        return "%s{{%s}}" % (self.type(v.type), ", ".join(self(x) for x in v.of))

    def set(self, to, t, which, text):
        """A part of a value of a type given what it is."""
        layout = self.program.layout(t)

        if layout and which in layout.bits:
            return "sk::setBits%s(&%s, %s);" % (self.some(t, which), to, text)

        return "%s.v[%du] = %s;" % (to, which, text) if isinstance(which, int) else "%s.%s = %s;" % (to, self.field(t, which), text)

    def of_whole(self, v):
        t = self.type(v.type)
        sets = " ".join(self.set("r__", v.type, which, self(x)) for which, x in zip(v.data, v.of))
        return "[] { %s r__{}; %s return r__; }()" % (t, sets) if self.still else "({ %s r__{}; %s r__; })" % (t, sets)

    def of_new(self, v):
        """What is said of it first: one that throws makes nothing."""
        t = self.type(v.type.to)
        first = " ".join("auto a%d__ = %s;" % (i, self(x)) for i, x in enumerate(v.of))
        sets = " ".join(self.set("(*p__)", v.type.to, which, "a%d__" % i) for i, which in enumerate(v.data))
        return "({ %s auto* p__ = sk::new_<%s>(); %s p__; })" % (first, t, sets)

    def of_call(self, v):
        text = "%s(%s)" % (self.function(v.data), ", ".join(self(x) for x in v.of))
        return self.flown(text, v.type) if self.flies(v.of) else text

    def of_c_call(self, v):
        return "%s(%s)" % (self.c(v.data, "functions"), ", ".join(self(x) for x in v.of))

    def of_c_function(self, v):
        t, name = v.type.to if v.type.kind == "maybe" else v.type, self.c(v.data, "functions")
        return self.closing(t, self.type(t.to), name) if self.program.closes(t) else "&" + name

    def of_c_var(self, v):
        return self.c(v.data, "vars")

    def c(self, name, group):
        """One of C's, declared here: its headers are not included, and what
        they say of it was looked at."""
        names, own_ = self.program.names, "c__" + name

        if name not in self.of_c:
            what = names.of[group][name]

            if group == "vars":
                self.of_c[name] = 'extern %s %s __asm__("%s");' % (self.type(names.type(what)), own_, name)
            else:
                params = [self.type(names.type(t)) for _, t in what["params"]] + ["..."] * ("variadic" in what)
                result = "[[noreturn]] void" if "never" in what else self.type(names.type(what["result"]))
                self.of_c[name] = '%s %s(%s) __asm__("%s");' % (result, own_, ", ".join(params), name)

        return own_

    def of_through(self, v):
        text = "%s(%s)" % (self(v.of[0]), ", ".join(self(x) for x in v.of[1:]))
        return self.flown(text, v.type) if self.program.closes(v.of[0].type) or self.flies(v.of[1:]) else text

    # An error of what a function made here does, as it is gone through by
    # another that was given it, is in mine__ here, and thrown__ is how many
    # there are on their way: that other one ends then, and all up to here, each
    # giving zeros nobody looks at; and it is thrown here.

    def flies(self, values):
        """Whether a call that is given these may end so."""
        return any(self.program.reaches(v.type) and v.kind != "function" for v in values)

    def flown(self, text, t):
        """A call, and what is done when it ended so."""
        if t == NEVER:
            return text

        got = ("", "") if t == VOID and not text.startswith("auto") else ("auto got__ = ", " got__;")
        return "({ const u32 was__ = thrown__; %s%s; if (thrown__ != was__) [[unlikely]] %s%s })" % (got[0], text, self.flight("was__"), got[1])

    def flight(self, was):
        """The end of this function in such a case, or a throw."""
        base = self.frame.base
        end = self.leave("sk::Fail{1}" if self.throws else self.zeros())

        if not base.lands:
            return end

        thrown = self.raised("e__")
        return "{ if (%s) { const i32 e__ = %s; %s = 0; thrown__ = %s; %s } %s }" % (base.mine, base.mine, base.mine, was, thrown, end)

    def raised(self, error):
        """The end of this function by an error; of one made in another, by
        way of who goes through it."""
        base = self.frame.base

        if base.throws:
            return self.leave("sk::Fail{%s}" % error)

        maker = base.around.base
        maker.lands = True
        return "{ %s = %s; ++thrown__; %s }" % (maker.mine, error, self.leave(self.zeros()))

    def zeros(self):
        """What a function that has nothing to return ends with."""
        if self.result == VOID:
            return None

        t = self.type(self.result)
        return "static_cast<%s>(nullptr)" % t if t.endswith("*") else t + "{}"

    def inner(self, frame, head, rule, *args):
        """A function made here, on lines before the step it is made in."""
        self.say(head)
        first, self.frame = len(self.lines), frame
        rule(*args)
        self.framed(frame, first)
        self.frame = frame.around
        self.say("};")

    def framed(self, frame, first):
        """What a function begins with and ends with, known after the rest."""
        if frame.lands:
            self.lines.insert(first, "    i32 %s = 0;" % frame.mine)

        if frame.kept:
            self.lines.insert(first, "    sk::Kept<%s> ret__;" % self.result_of(frame.result, frame.throws))

        if frame.throws and frame.result == VOID:
            self.lines.append("    return Ok{};")

    def closure(self, item, rule, *args):
        """A function that gives what a for goes through."""
        name = self.fresh("make")
        frame = Frame("closure", self.frame, put=self.fresh("put"), mine=self.fresh("mine"))
        self.inner(frame, "auto %s = [&](Fn<bool, %s> %s) -> void {" % (name, item, frame.put), rule, *args)
        return "Fn<void, Fn<bool, %s>>::of(%s)" % (item, name)

    def of_lambda(self, v):
        of, t = v.data, v.type
        name, result = self.fresh("make"), self.result_of(of.result, of.throws)
        frame = Frame("closure", self.frame, mine=self.fresh("mine"), result=of.result, throws=of.throws)
        params = ", ".join("%s %s" % (self.type(var.type), own(var.name) if var.name != "_" else self.fresh("unread")) for var in of.vars)
        self.inner(frame, "auto %s = [&](%s) -> %s {" % (name, params, result), self.block, of.body)
        return "%s::of(%s)" % (self.type(t), name)

    def of_closure(self, v):
        return self.closure(self.type(v.data["puts"].value.type), self.block, v.data["steps"])

    def of_later(self, v):
        """The call of a function that yields, for later: what it is given is
        worked out now."""
        call = v.data
        names = [self.fresh("arg") for _ in call.of]

        for name, x in zip(names, call.of):
            self.say("%s %s{};" % (self.type(x.type), name))

        sets = "".join("%s = %s; " % (name, self(x)) for name, x in zip(names, call.of))
        made = self.closure(self.type(call.type), self.resumed, call, names)
        return "({ %s%s; })" % (sets, made) if sets else made

    def resumed(self, call, names):
        text = "%s(%s)" % (self.function(call.data), ", ".join([*names, self.frame.put]))

        if call.throws:
            self.say("    const u32 was__ = thrown__;")
            self.say("    auto got__ = %s;" % text)
            self.say("    if (thrown__ == was__ && got__.failed) %s" % self.raised("got__.failed"))
        else:
            self.say("    %s;" % text)

    def of_listed(self, v):
        """A list where a slice is wanted: it has a place of its own."""
        of, t = v.of[0], self.type(v.type)

        if not of.of:
            return "%s{}" % t

        name = self.fresh("list")
        self.say("%s %s{};" % (self.type(of.type), name))
        return "({ %s = %s; %s{%s.v, %du}; })" % (name, self(of), t, name, of.type.count)

    def of_construct(self, v):
        t, owner = self.type(v.type), self.program.owner(v.type)
        call = "%s(%s)" % (self.function(v.data), ", ".join(["&x__", *(self(x) for x in v.of)]))
        result = Type("name", "Error") if v.throws else VOID
        call = self.flown(call, result) if self.flies(v.of) else call
        x = "sk::take(&x__)" if owner else "x__"
        ends = " sk::Ending ends__{x__};" if owner else ""

        if v.throws:
            return "({ %s x__{};%s auto done__ = %s; done__.failed ? Error<%s>(sk::Fail{done__.failed}) : Error<%s>(%s); })" % (t, ends, call, t, t, x)

        return "({ %s x__{};%s %s; %s; })" % (t, ends, call, x)

    def of_new_construct(self, v):
        """What it is given is worked out first: one that throws then makes
        nothing."""
        t = self.type(v.type.to)
        first = " ".join("auto a%d__ = %s;" % (i, self(x)) for i, x in enumerate(v.of))
        call = "%s(%s)" % (self.function(v.data), ", ".join(["making__.p", *("a%d__" % i for i in range(len(v.of)))]))
        call = self.flown(call, Type("name", "Error") if v.throws else VOID) if self.flies(v.of) else call
        text = "%s sk::Making making__{sk::new_<%s>()};" % (first, t)

        if v.throws:
            return "({ %s auto done__ = %s; done__.failed ? Error<%s*>(sk::Fail{done__.failed}) : Error<%s*>(making__.done()); })" % (text, call, t, t)

        return "({ %s %s; making__.done(); })" % (text, call)

    def of_raise(self, v):
        last = "" if v.type in (VOID, NEVER) else " e__.ok;"
        return "({ auto e__ = %s; if (e__.failed) [[unlikely]] %s%s })" % (self(v.of[0]), self.raised("e__.failed"), last)

    def of_got(self, v):
        return self.names[v]

    # ---- functions

    def function(self, instance):
        """The name of a function, which is to be written then."""
        fn = instance.fn
        self.calls.setdefault(self.now, set()).add(instance)

        if fn.extern:
            types = "<%s>" % ", ".join(self.type(instance.letters[x]) for x in fn.item.types) if fn.item.types else ""
            return "sk::" + own(fn.name) + types

        if instance not in self.names:
            name, params = own(fn.name), tuple(self.type(t) for t in instance.params)

            while (name, params) in self.taken:
                name += "".join("_" + self.word(instance.letters[x]) for x in fn.letters) or "_"

            self.taken.add((name, params))
            self.names[instance] = "sk::%s::%s" % (self.name, name)
            self.used.append(instance)

        return self.names[instance]

    def head(self, instance):
        fn = instance.fn
        params = ["%s %s" % (self.type(t), own(name.text)) if name.text != "_" else self.type(t) for (name, _), t in zip(fn.item.params, instance.params)]
        params += ["Fn<bool, %s> put__" % self.type(instance.result)] if fn.yields else []
        gone = fn.yields or instance not in self.pointed and any(self.program.functional(t) for t in instance.params)
        inline = fn.item.inline or gone and not self.again(instance)
        how = "[[noreturn]] " * (instance.result == NEVER)
        how += "[[gnu::cold, gnu::noinline]] " if fn.item.cold or instance.result == NEVER else "[[gnu::always_inline]] inline " if inline else ""
        result = self.result_of(VOID if fn.yields else instance.result, fn.throws)
        return "%sstatic %s %s(%s)" % (how, result, self.names[instance].rsplit("::", 1)[1], ", ".join(params))

    def again(self, instance):
        """Whether a function calls itself, by others or not."""
        seen, todo = set(), [instance]

        while todo:
            for other in self.calls.get(todo.pop(), ()):
                if other is instance:
                    return True

                if other not in seen:
                    seen.add(other)
                    todo.append(other)

        return False

    # ---- steps

    def say(self, text):
        self.lines.append("    " * self.deep + text)

    def fresh(self, name):
        self.count += 1
        return "%s__%d" % (name, self.count)

    def block(self, steps):
        self.deep += 1

        for step in steps:
            self.at(step.token)
            getattr(self, "do_" + step.kind)(step)

        self.deep -= 1

    def at(self, token):
        """Where a step is from, by its path in the tree: what is made of a
        tree is the same wherever that is."""
        path = os.path.relpath(token.path, ROOT) if os.path.isabs(token.path) else token.path
        self.lines.append('#line %d "%s"' % (token.line, path))

    def leave(self, value=None):
        """The end of the function, with what it returns: from within a loop
        that is put where the end of that finds it."""
        base = self.frame.base

        if self.frame is base:
            return "return %s;" % value if value else "return;"

        self.frame.left = True

        if not value:
            return "{ %s = 1; return true; }" % self.frame.out

        base.kept = True
        return "{ ret__.put(%s); %s = 1; return true; }" % (value, self.frame.out)

    def named(self, var, text):
        """A local of what is there; one nobody reads is there for its end."""
        if var.name != "_" or self.program.owner(var.type):
            self.local(var, text)

    def local(self, var, text):
        """A local, and its end when it is an owner."""
        name = own(var.name) if var.name != "_" else self.fresh("unread")
        self.say("%s%s %s%s;" % ("[[maybe_unused]] " * (var.name == "_"), self.type(var.type), name, " = " + text if text else "{}"))

        if self.program.owner(var.type):
            self.say("sk::Ending %s{%s};" % (self.fresh("ends"), name))

    def do_local(self, step):
        self.local(step.var, self(step.value) if step.value else "")

    def do_names(self, step):
        got = self.fresh("got")
        self.say("auto %s = %s;" % (got, self(step.value)))

        for i, var in enumerate(step.vars):
            self.named(var, "%s._%d" % (got, i))

    def do_assign(self, step):
        to, value = step.to, step.value

        if to.kind == "bits":
            self.say("sk::setBits%s(&%s, %s);" % (self.some(to.of[0].type, to.data), self(to.of[0]), self(value)))
        else:
            self.put(self(to), value)

    def do_change(self, step):
        op, value = step.op, step.value

        if op in ("+", "-", "*") or op in ("/", "%", "<<", ">>") and (value.const is None or value.const == -1):
            if quiet(value):
                self.say("sk::%sTo(%s, %s);" % (NAMES[op], self(step.to), self(value)))
                return

            # The place is what it is after that: it may be another then.
            by = self.fresh("by")
            self.say("{")
            self.say("    %s %s = %s;" % (self.type(value.type), by, self(value)))
            self.say("    sk::%sTo(%s, %s);" % (NAMES[op], self(step.to), by))
            self.say("}")
        else:
            self.say("%s %s= %s;" % (self(step.to), op, self(value)))

    def do_say(self, step):
        value = step.value

        if value.type not in (VOID, NEVER) and self.program.owner(value.type):
            self.say("sk::end(%s);" % self(value))
        else:
            self.say("(void)%s;" % self(value))

    def do_if(self, step):
        if step.var:
            got = self.fresh("got")
            self.say("if (auto %s = %s; %s) {" % (got, self(step.test), got))
            self.deep += 1
            self.named(step.var, self.there(step.test.type, got))
            self.deep -= 1
        else:
            self.say("if (%s) {" % self(step.test))

        self.block(step.then)

        if step.other:
            self.say("} else {")
            self.block(step.other)

        self.say("}")

    def do_for(self, step):
        name, end = own(step.var.name) if step.var.name != "_" else self.fresh("i"), self.fresh("end")
        self.say("for (%s %s = %s, %s = %s; %s < %s; ++%s) {" % (self.type(step.var.type), name, self(step.low), end, self(step.high), name, end, name))
        self.block(step.body)
        self.say("}")

    def do_each(self, step):
        """The body is a function: it is given an item, and returns whether the
        for is over; out__ is how, which is done after what gives them is."""
        of, out, body, item = step.value, self.fresh("out"), self.fresh("body"), self.fresh("item")
        t = self.type(iterated(of.type) or of.type)
        made = iterated(of.type) is not None
        args = [self(of)] if made else [self(x) for x in of.of]
        self.say("{")
        self.deep += 1
        first, loop = len(self.lines), Frame("loop", self.frame, out)
        self.inner(loop, "auto %s = [&](%s %s) -> bool {" % (body, t, item), self.each, step, item)

        if loop.left or loop.breaks:
            self.lines.insert(first, "    " * self.deep + "u32 %s = 0;" % out)

        was, got = self.fresh("was"), self.fresh("got")
        flies = made or self.flies(of.of)
        body = "Fn<bool, %s>::of(%s)" % (t, body)
        text = "%s(%s)" % (args[0], body) if made else "%s(%s)" % (self.function(of.data), ", ".join([*args, body]))

        if flies:
            self.say("const u32 %s = thrown__;" % was)

        self.say("auto %s = %s;" % (got, text) if of.throws else text + ";")

        if loop.left:
            self.say("if (%s == 1) %s" % (out, self.over()))

        for label, number in loop.breaks.items():
            self.say("if (%s == %d) %s" % (out, number, self.off(label)))

        if flies:
            self.say("if (thrown__ != %s) [[unlikely]] %s" % (was, self.flight(was)))

        if of.throws:
            self.say("if (%s.failed) [[unlikely]] %s" % (got, self.raised(got + ".failed")))

        self.deep -= 1
        self.say("}")

    def each(self, step, item):
        self.deep += 1

        for i, var in enumerate(step.vars):
            self.named(var, item if len(step.vars) == 1 else "%s._%d" % (item, i))

        self.deep -= 1
        self.block(step.body)
        self.say("    return false;")

    def over(self):
        """The end of the function, after a loop that was left by it."""
        if self.frame.kind == "loop":
            self.frame.left = True
            return "{ %s = 1; return true; }" % self.frame.out

        return "return ret__.value;" if self.frame.kept else "return;"

    def off(self, label):
        """A break of a block: a jump, or out of the loop first."""
        name, frame, *_ = self.names[label]

        if frame is self.frame:
            return "goto %s;" % name

        return "{ %s = %d; return true; }" % (self.frame.out, self.frame.breaks.setdefault(label, len(self.frame.breaks) + 2))

    def do_yield(self, step):
        self.say("if (%s(%s)) %s" % (self.frame.base.put, self(step.value), self.leave("Ok{}" if self.throws else None)))

    def do_step(self, step):
        self.say("{")
        self.block(step.body)
        self.say("}")
        self.deep -= 1
        self.block(step.steps)
        self.deep += 1

    def do_loop(self, step):
        if step.word == "do":
            test = self(step.test)
            self.say("do {")
            self.block(step.body)
            self.say("} while (%s);" % test)
            return

        self.say("for (; %s;) {" % (self(step.test) if step.test else ""))
        self.block(step.body)
        self.say("}")

    def do_block(self, step, got=None, of=None):
        """A block, and where a break of it goes; got is what is given what it
        gives, when it does, and of the type of that."""
        name = self.fresh(step.name) if step.label else None
        self.names[step.label] = name, self.frame, got, of
        self.say("{")
        self.block(step.body)
        self.say("}")

        if name:
            self.say("%s:;" % name)

    def of_block(self, v):
        """Its steps are where it is in what is said: what is before it there
        is done before it."""
        got, before, self.lines = self.fresh("gives"), self.lines, []
        self.say("%s %s{};" % (self.type(v.type), got))
        self.do_block(v.data, got, v.type)
        lines, self.lines = self.lines, before
        return "({\n%s\n%s; })" % ("\n".join(lines), "sk::take(&%s)" % got if self.program.owner(v.type) else got)

    def do_break(self, step):
        if step.value:
            _, _, got, of = self.names[step.label]
            self.put(got, numbered(step.value, of) if step.value.type == NUMBER else step.value)

        self.say(self.off(step.label))

    def put(self, to, value):
        """A value put in a place that is said so."""
        self.say("sk::give(%s, &%s);" % (self(value), to) if self.program.owner(value.type) else "%s = %s;" % (to, self(value)))

    def do_return(self, step):
        if step.value is None:
            self.say(self.leave("Ok{}" if self.throws else None))
        else:
            text = self(step.value)
            self.say(self.leave("%s(%s)" % (self.result_of(self.result, True), text) if self.throws else text))

    def do_tail(self, step):
        value = step.value

        if value.throws == self.throws:
            self.say("return %s;" % self(value))
        elif value.type == VOID:
            self.say("%s;" % self(value))
            self.say("return Ok{};")
        else:
            self.say("return %s(%s);" % (self.result_of(self.result, True), self(value)))

    def do_throw(self, step):
        text = self(step.value)
        self.say(self.leave("Fail{%s}" % text) if self.throws else self.raised(text))

    def do_otherwise(self, step):
        value, got = step.value, self.fresh("got")
        self.say("auto %s = %s;" % (got, self(value)))
        self.say("if (%s) [[unlikely]] {" % (got + ".failed" if value.throws else "!" + got))

        if step.error:
            self.say("    const i32 %s = %s.failed;" % (own(step.error.name), got))

        self.block(step.body)
        self.say("}")
        self.names[step.got] = got + ".ok" if value.throws else self.there(value.type, got)

        if step.then:
            getattr(self, "do_" + step.then.kind)(step.then)
        elif value.type != VOID and self.program.owner(value.type):
            self.say("sk::end(%s);" % self.names[step.got])

    # ---- the file

    def write(self):
        program = self.program
        ways = [i for fns in program.functions.values() for fn in fns if fn.item.exported for i in fn.instances.values()]

        if not ways:
            raise SystemExit("%s: a program has a way in: @export_c(name) before a function" % self.name)

        out = []

        for way in ways:
            self.function(way)
            out.append(self.way(way))

        bodies, kinds, values = [], {}, {}

        # What is come to from there, and from that: a library has more.
        while len(bodies) < len(self.used) or len(kinds) < len(self.had):
            if len(kinds) < len(self.had):
                g = list(self.had.values())[len(kinds)]
                self.still = True
                kinds[g.name] = self.type(g.type)
                values[g.name] = self(g.value) if g.value else ""
                self.still = False
            else:
                bodies.append((self.used[len(bodies)], self.body(self.used[len(bodies)])))
                self.ends(len(bodies))

        text = ["// Of %s.sk, by bin/sk/sk.py: not to be edited." % self.name, *["#define SK_GC"] * program.gc, "#include <bin/sk/rt.h>", "",
                *('#pragma clang diagnostic ignored "-W%s"' % name for name in ("parentheses-equality", "unused-parameter")), ""]
        heads = [self.head(instance) + ";" for instance in self.used]
        ends = self.enders()
        text += ["namespace sk::%s {" % self.name, "", "[[maybe_unused]] static u32 thrown__;", ""]
        text += ["struct %s;" % self.word(t) for t in dict.fromkeys([*self.order, *self.behind]) if not self.is_extern(t)]

        for t in self.laid():
            if self.program.layout(t):
                text += ["", *self.struct_of_c(t)]
            elif not self.is_extern(t):
                text += ["", "struct %s {" % self.type(t), *("    %s %s;" % (self.type(x), name) for name, x in self.parts(t)), "};"]

        text += ["", *self.of_c.values(), "", *heads, *ends, ""]

        for data, name in self.embedded.items():
            text.append("static constexpr u8 %s[] = %s;" % (name, string(data)))

        for g in (g for g in program.globals.values() if g.name in kinds):
            how = "static constexpr " if g.const else "static "
            text.append("%s%s %s%s;" % (how, kinds[g.name], own(g.name), " = " + values[g.name] if g.value else "{}"))

        text.append("")

        for instance, (at, *lines) in bodies:
            text += [at, self.head(instance) + " {", *lines, ""]

        return "\n".join([*text, "}", "", *out]) + "\n"

    def laid(self):
        """The structs, each after those it has a value of: a Ref has none."""
        done, out = set(), []

        def put(t):
            if t in done:
                return

            if t.kind in ("struct", "tuple"):
                done.add(t)

            if t.kind in ("struct", "tuple") and not self.is_extern(t):
                for _, x in self.parts(t):
                    put(x)
            elif t.kind in ("array", "maybe"):
                for x in t.of:
                    put(x)

            if t in self.structs:
                out.append(t)

        for t in self.order:
            put(t)

        return out

    def struct_of_c(self, t):
        """A struct of C's: its fields one after another when they are so there,
        or each where it is; and that they are is looked at."""
        layout, name = self.program.layout(t), self.word(t)
        fields = [(what, x, layout.at[what]) for what, x in self.program.fields(t).items() if what in layout.at]
        said = ["%s %s__%s;" % (self.type(x.to if x.kind == "array" and not x.count else x), what, "[]" * (x.kind == "array" and not x.count)) for what, x, _ in fields]

        if layout.plain:
            lines = ["    " + one for one in said]
        else:
            lines = ["    union {", "        u8 all__[%d];" % layout.size]
            lines += ["        struct { %s%s };" % ("u8 to_%s__[%d]; " % (what, at) if at else "", one) for (what, _, at), one in zip(fields, said)] + ["    };"]

        packed = any(at % self.align(x) for _, x, at in fields) or any(self.align(x) > layout.align for _, x, _ in fields)
        head = "struct %s%s {" % ("[[gnu::packed]] " * packed + "alignas(%d) " % layout.align, name)
        places = ["sizeof(%s) == %d" % (name, layout.size), *("__builtin_offsetof(%s, %s__) == %d" % (name, what, at) for what, _, at in fields)]
        return [head, *lines, "};", *("static_assert(%s);" % place for place in places)]

    def align(self, t):
        """What a value of a type C has is aligned to, as wasm32 has it."""
        if t.kind == "struct":
            return self.program.layout(t).align

        if t.kind == "array":
            return self.align(t.to)

        return bits(t) // 8 if t.kind == "int" else 1 if t == BOOL else 8 if t.name == "f64" else 4

    def is_extern(self, t):
        return t.kind == "struct" and self.program.structs[t.name].extern

    def ends(self, _):
        """What destroys the owners there are is to be written too."""
        for t in list(self.order):
            if t.kind == "struct" and not self.is_extern(t) and self.program.owner(t):
                fn = self.program.destroy(t)

                if fn:
                    self.function(next(i for i in fn.instances.values() if i.params[0].to == t))

    def enders(self):
        heads, bodies = [], []

        for t in self.order:
            if self.is_extern(t) or not self.program.owner(t):
                continue

            head = "[[maybe_unused]] static void end_(%s* x)" % self.type(t)
            fn = self.program.destroy(t) if t.kind == "struct" else None
            calls = ["%s(x);" % self.function(next(i for i in fn.instances.values() if i.params[0].to == t))] if fn else []
            calls += ["end_(&x->%s);" % name for name, x in self.parts(t) if self.program.owner(x)]
            heads.append(head + ";")
            bodies.append("%s { %s }" % (head, " ".join(calls)))

        return heads + bodies

    def body(self, instance):
        """The lines of a function, without its head: whether it calls itself
        is known when all are written."""
        self.now, self.lines = instance, []
        self.frame = Frame("function", result=VOID if instance.fn.yields else instance.result, throws=instance.fn.throws)
        self.at(instance.fn.item.token)
        self.block(instance.body)

        self.framed(self.frame, 1)
        return [*self.lines, "}"]

    def way(self, instance):
        """main(args: []cstr) -> i32 as C has it; another as it is, when its
        types are ones C has."""
        fn = instance.fn
        name, call = fn.item.exported, self.names[instance]

        if [str(t) for t in instance.params] == ["[]cstr"] and str(instance.result) == "i32" and not fn.throws:
            c = 'extern "C" ' * (name != "main")
            return "%sint %s(int argc, char** argv) {\n    return %s({argv, sk::u32(argc)});\n}" % (c, name, call)

        fn.item.token.error("@export_c is of a main(args: []cstr) -> i32")


def write(program, name):
    return Writer(program, name).write()


__all__ = ["write", "Node"]
