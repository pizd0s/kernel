"""A checked program as one file of C++, over bin/sk/rt.h."""
import os

from check import NEVER
from kinds import BOOL, CSTR, NUMBER, VOID, bits
from syntax import Node

RESERVED = set("""alignas alignof asm auto bool break case catch char class concept const consteval constexpr constinit continue co_await co_return
co_yield decltype default delete do double dynamic_cast else enum explicit export extern false float for friend goto if inline int long main mutable
namespace new noexcept nullptr operator private protected public register reinterpret_cast requires return short signed sizeof static static_assert
static_cast struct switch template this thread_local throw true try typedef typeid typename union unsigned using virtual void volatile wchar_t while
errno stdin stdout stderr environ assert NULL EOF sk tools""".split())
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
NAMES = {"+": "add", "-": "sub", "*": "mul", "/": "div", "%": "mod", "<<": "shl", ">>": "shr"}


def own(name):
    """A name of a program's as C++ may have it."""
    return name + "_" if name in RESERVED else name


class Loop:
    """The body of a for of what a function yields, a function of its own in
    C++: the name of how it was left, 1 by a return and the others by a break
    of a block it is in, which are numbered here."""
    def __init__(self, out, around):
        self.out, self.around, self.breaks, self.left = out, around, {}, False


class Writer:
    def __init__(self, program, name, includes):
        self.program, self.name, self.includes = program, name, includes
        self.structs, self.order, self.used, self.externs = set(), [], [], []
        self.seen, self.names, self.taken = set(), {}, set()
        self.count, self.lines, self.deep, self.throws, self.still, self.result = 0, [], 0, False, False, VOID
        self.loop, self.kept, self.puts, self.now, self.calls = None, False, [], None, {}

    # ---- types

    def type(self, t):
        if t in (VOID, BOOL, CSTR) or t.kind == "int":
            return t.name

        if t == NEVER:
            return "void"

        if t.kind == "pointer":
            return ("" if t.mut else "const ") + self.type(t.to) + "*" if t.to.kind not in ("pointer", "cstr", "maybe") else self.type(t.to) + ("*" if t.mut else " const*")

        if t.kind == "maybe":
            return self.type(t.to)

        if t.kind == "slice":
            return "Slice<%s>" % (self.type(t.to) if t.mut else self.type(t.to) + " const" if t.to.kind in ("pointer", "cstr", "maybe") else "const " + self.type(t.to))

        if t.kind == "array":
            return "Array<%s, %d>" % (self.type(t.to), t.count)

        if t.kind == "function":
            return "Fn<%s>" % ", ".join([self.result_of(t.to, t.throws), *(self.type(x) for x in t.of[1:])])

        self.need(t)

        if t.kind == "tuple":
            return "Tuple_" + "_".join(self.word(x) for x in t.of)

        if self.program.structs[t.name].extern:
            return t.name + ("<%s>" % ", ".join(self.type(x) for x in t.of) if t.of else "")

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

        return "_".join([own(t.name) if t.name else "tuple", *(self.word(x) for x in t.of)])

    def result_of(self, t, throws):
        return "Error<%s>" % self.type(t) if throws else self.type(t)

    def parts(self, t):
        return [("_%d" % i, x) for i, x in enumerate(t.of)] if t.kind == "tuple" else [(own(name), x) for name, x in self.program.fields(t).items()]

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
        return '"%s"' % "".join(chr(c) if 32 <= c < 127 and c not in b'"\\?' else "\\%03o" % c for c in v.data)

    def of_function(self, v):
        return self.cast(v.type, "&" + self.function(v.data))

    def of_sizeof(self, v):
        return "u32(sizeof(%s))" % self.type(v.data)

    def of_local(self, v):
        return own(v.data.name)

    def of_global(self, v):
        if v.data.extern:
            self.extern(v.data)
            return "sk::" + v.data.name

        return "sk::%s::%s" % (self.name, own(v.data.name))

    def of_field(self, v):
        of = v.of[0]
        return "%s->%s" % (self(of.of[0]), own(v.data)) if of.kind == "deref" else "%s.%s" % (self(of), own(v.data))

    def of_deref(self, v):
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

    def of_count(self, v):
        return "%s.count" % self(v.of[0])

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
        return "sk::to<%s>(%s)" % (self.type(v.type), self(v.of[0]))

    def of_select(self, v):
        return "(%s ? %s : %s)" % tuple(self(x) for x in v.of)

    def of_make(self, v):
        return "%s{%s}" % (self.type(v.type), ", ".join(self(x) for x in v.of))

    of_tuple = of_make

    def of_list(self, v):
        return "%s{{%s}}" % (self.type(v.type), ", ".join(self(x) for x in v.of))

    def part(self, to, which):
        return "%s.v[%du]" % (to, which) if isinstance(which, int) else "%s.%s" % (to, own(which))

    def of_whole(self, v):
        t = self.type(v.type)
        sets = " ".join("%s = %s;" % (self.part("r__", which), self(x)) for which, x in zip(v.data, v.of))
        return "[] { %s r__{}; %s return r__; }()" % (t, sets) if self.still else "({ %s r__{}; %s r__; })" % (t, sets)

    def of_new(self, v):
        """What is said of it first: one that throws makes nothing."""
        t = self.type(v.type.to)
        first = " ".join("auto a%d__ = %s;" % (i, self(x)) for i, x in enumerate(v.of))
        sets = " ".join("p__->%s = a%d__;" % (own(which), i) for i, which in enumerate(v.data))
        return "({ %s auto* p__ = sk::new_<%s>(); %s p__; })" % (first, t, sets)

    def of_call(self, v):
        return "%s(%s)" % (self.function(v.data), ", ".join(self(x) for x in v.of))

    def of_through(self, v):
        return "%s(%s)" % (self(v.of[0]), ", ".join(self(x) for x in v.of[1:]))

    def of_raise(self, v):
        last = "" if v.type in (VOID, NEVER) else " e__.ok;"
        return "({ auto e__ = %s; if (e__.failed) [[unlikely]] %s%s })" % (self(v.of[0]), self.leave("sk::Fail{e__.failed}"), last)

    def of_gather(self, v):
        """A list is a local of its own while it is made: a throw ends it."""
        name, lines, self.lines = self.fresh("list"), self.lines, []
        self.puts.append(name)
        self.block(v.data)
        self.puts.pop()
        steps, self.lines = "\n".join(self.lines), lines
        return "({ %s %s{}; sk::Ending ends__{%s};\n%s\nsk::take(&%s); })" % (self.type(v.type), name, name, steps, name)

    def of_got(self, v):
        return self.names[v]

    # ---- functions

    def extern(self, what):
        if what not in self.externs:
            self.externs.append(what)

    def function(self, instance):
        """The name of a function, which is to be written then."""
        fn = instance.fn
        self.calls.setdefault(self.now, set()).add(instance)

        if fn.extern:
            if not fn.letters:
                self.extern(instance)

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
        params = ["%s %s" % (self.type(t), own(name.text)) for (name, _), t in zip(fn.item.params, instance.params)]
        params += ["sk::Yield<%s> yield__" % self.type(instance.result)] if fn.yields else []
        inline = fn.item.inline or fn.yields and not self.again(instance)
        how = "[[noreturn]] " if instance.result == NEVER else "[[gnu::always_inline]] inline " if inline else ""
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
        """The end of the function, with what it returns: from within a for of
        what another yields it is put where that for's end finds it."""
        if not self.loop:
            return "return %s;" % value if value else "return;"

        self.loop.left = True

        if not value:
            return "{ %s = 1; return true; }" % self.loop.out

        self.kept = True
        return "{ ret__.put(%s); %s = 1; return true; }" % (value, self.loop.out)

    def named(self, var, text):
        """A local of what is there; an owner that has no name is ended."""
        if var.name != "_":
            self.local(var, text)
        elif self.program.owner(var.type):
            self.say("sk::end(%s);" % text)

    def local(self, var, text):
        """A local, and its end when it is an owner."""
        self.say("%s %s%s;" % (self.type(var.type), own(var.name), " = " + text if text else "{}"))

        if self.program.owner(var.type):
            self.say("sk::Ending %s{%s};" % (self.fresh("ends"), own(var.name)))

    def do_local(self, step):
        self.local(step.var, self(step.value) if step.value else "")

    def do_names(self, step):
        got = self.fresh("got")
        self.say("auto %s = %s;" % (got, self(step.value)))

        for i, var in enumerate(step.vars):
            self.named(var, "%s._%d" % (got, i))

    def do_assign(self, step):
        to, value = step.to, step.value

        if self.program.owner(to.type):
            self.say("sk::give(%s, &%s);" % (self(value), self(to)))
        else:
            self.say("%s = %s;" % (self(to), self(value)))

    def do_change(self, step):
        op, value = step.op, step.value

        if op in ("+", "-", "*") or op in ("/", "%", "<<", ">>") and (value.const is None or value.const == -1):
            self.say("sk::%sTo(%s, %s);" % (NAMES[op], self(step.to), self(value)))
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
            self.named(step.var, got)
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
        for is over; out__ is how, which is done after what yields is."""
        call, out, body, item = step.value, self.fresh("out"), self.fresh("body"), self.fresh("item")
        args = [self(x) for x in call.of]
        self.say("{")
        self.deep += 1
        first = len(self.lines)
        self.say("auto %s = [&](%s %s) -> bool {" % (body, self.type(call.type), item))
        self.loop = Loop(out, self.loop)
        self.deep += 1

        for i, var in enumerate(step.vars):
            self.named(var, item if len(step.vars) == 1 else "%s._%d" % (item, i))

        self.deep -= 1
        self.block(step.body)
        self.say("    return false;")
        self.say("};")
        loop, self.loop = self.loop, self.loop.around

        if loop.left or loop.breaks:
            self.lines.insert(first, "    " * self.deep + "u32 %s = 0;" % out)

        got = self.fresh("got")
        text = "%s(%s)" % (self.function(call.data), ", ".join([*args, "sk::yieldTo<%s>(%s)" % (self.type(call.type), body)]))
        self.say("auto %s = %s;" % (got, text) if call.throws else text + ";")

        if loop.left:
            self.say("if (%s == 1) %s" % (out, self.over()))

        for name, number in loop.breaks.items():
            self.say("if (%s == %d) %s" % (out, number, self.off(name)))

        if call.throws:
            self.say("if (%s.failed) [[unlikely]] %s" % (got, self.leave("sk::Fail{%s.failed}" % got)))

        self.deep -= 1
        self.say("}")

    def over(self):
        """The end of the function, after a for that was left by it."""
        if self.loop:
            self.loop.left = True
            return "{ %s = 1; return true; }" % self.loop.out

        return "return ret__.value;" if self.kept else "return;"

    def off(self, name):
        """A break of a block: a jump, or out of the for first."""
        label, loop = self.names[name]

        if loop is self.loop:
            return "goto %s;" % label

        return "{ %s = %d; return true; }" % (self.loop.out, self.loop.breaks.setdefault(name, len(self.loop.breaks) + 2))

    def do_yield(self, step):
        self.say("if (yield__(%s)) %s" % (self(step.value), self.leave("Ok{}" if self.throws else None)))

    def do_put(self, step):
        self.say("sk::pushBack(&%s, %s);" % (self.puts[-1], self(step.value)))

    def do_loop(self, step):
        steps = []

        for one in step.steps:
            at = len(self.lines)
            self.do_change(one)
            steps.append(self.lines.pop(at).strip().rstrip(";"))

        self.say("for (; %s; %s) {" % (self(step.test) if step.test else "", ", ".join(steps)))
        self.block(step.body)
        self.say("}")

    def do_block(self, step):
        name = self.fresh(step.name)
        before = self.names.get(step.name)
        self.names[step.name] = name, self.loop
        self.say("{")
        self.block(step.body)
        self.say("}")
        self.say("%s:;" % name)
        self.names[step.name] = before

    def do_break(self, step):
        self.say(self.off(step.name))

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
        self.say(self.leave("Fail{%s}" % self(step.value)))

    def do_otherwise(self, step):
        value, got = step.value, self.fresh("got")
        self.say("auto %s = %s;" % (got, self(value)))
        self.say("if (%s) [[unlikely]] {" % (got + ".failed" if value.throws else "!" + got))

        if step.error:
            self.say("    const i32 %s = %s.failed;" % (own(step.error.name), got))

        self.block(step.body)
        self.say("}")
        self.names[step.got] = got + ".ok" if value.throws else got

        if step.then:
            getattr(self, "do_" + step.then.kind)(step.then)
        elif value.throws and value.type != VOID and self.program.owner(value.type):
            self.say("sk::end(%s.ok);" % got)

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

        globals_ = [g for g in program.globals.values() if not g.extern and not (g.const and g.value.const is not None)]
        self.still = True
        values = {g.name: self(g.value) for g in globals_ if g.value}
        kinds = {g.name: self.type(g.type) for g in globals_}
        self.still = False
        bodies, i = [], 0

        while i < len(self.used):
            bodies.append((self.used[i], self.body(self.used[i])))
            i += 1
            self.ends(i)

        text = ["// Of %s.sk, by bin/sk/sk.py: not to be edited." % self.name, *("#include <%s>" % path for path in ["bin/sk/rt.h", *self.includes]), "",
                *('#pragma clang diagnostic ignored "-W%s"' % name for name in ("parentheses-equality", "unused-parameter")), ""]
        heads = [self.head(instance) + ";" for instance in self.used]
        ends = self.enders()
        text += ["namespace sk::%s {" % self.name]
        text += ["struct %s;" % self.type(t) for t in self.order if not self.is_extern(t)]

        for t in self.order:
            if not self.is_extern(t):
                text += ["", "struct %s {" % self.type(t), *("    %s %s;" % (self.type(x), name) for name, x in self.parts(t)), "};"]

        text += ["", *heads, *ends, ""]

        for g in globals_:
            how = "static constexpr " if g.const else "static "
            text.append("%s%s %s%s;" % (how, kinds[g.name], own(g.name), " = " + values[g.name] if g.value else "{}"))

        text += ["", *self.asserts(), ""]

        for instance, (at, *lines) in bodies:
            text += [at, self.head(instance) + " {", *lines, ""]

        return "\n".join([*text, "}", "", *out]) + "\n"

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
        self.now, self.kept = instance, False
        self.lines, self.throws, self.result = [], instance.fn.throws, VOID if instance.fn.yields else instance.result
        self.at(instance.fn.item.token)
        self.block(instance.body)

        if self.kept:
            self.lines.insert(1, "    sk::Kept<%s> ret__;" % self.result_of(self.result, self.throws))

        if self.throws and self.result == VOID:
            self.lines.append("    return Ok{};")

        return [*self.lines, "}"]

    def way(self, instance):
        """main(args: []cstr) -> i32 as C has it; another as it is, when its
        types are ones C has."""
        fn = instance.fn
        name, call = fn.item.exported, self.names[instance]

        if [str(t) for t in instance.params] == ["[]cstr"] and str(instance.result) == "i32" and not fn.throws:
            return "int %s(int argc, char** argv) {\n    return %s({argv, sk::u32(argc)});\n}" % (name, call)

        fn.item.token.error("@export_c is of a main(args: []cstr) -> i32")

    def asserts(self):
        """That what is said to be C++'s is so."""
        out = []

        for g in self.program.globals.values():
            if g.extern and g.const and g.value.const is not None:
                out.append("static_assert(i64(%s) == i64(%d));" % (g.name, g.value.const - (1 << 64) * (g.value.const >= 1 << 63)))

        for t in self.order:
            if self.is_extern(t) and not t.of:
                out += ["static_assert(sk::alike<decltype(%s::%s), %s>);" % (t.name, name, self.type(x)) for name, x in self.program.fields(t).items()]

        for what in self.externs:
            if isinstance(what, type(None)) or not hasattr(what, "fn"):
                out.append("static_assert(sk::alike<decltype(sk::%s), %s>);" % (what.name, self.type(what.type)))
                continue

            fn, params = what.fn, ", ".join(self.type(t) for t in what.params)
            out.append("static_assert(sk::is<%s (*)(%s)>(&sk::%s));" % (self.result_of(what.result, fn.throws), params, own(fn.name)))

        return out


def write(program, name, includes):
    return Writer(program, name, includes).write()


__all__ = ["write", "Node"]
