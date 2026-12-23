"""The syntax of a program: what its files say, as trees no type is known in."""
from dataclasses import dataclass, field

from source import KEYWORDS, lex, quoted

ASSIGNS = {"=", "+=", "-=", "*=", "/=", "%=", "<<=", ">>=", "&=", "|=", "^="}
# How an operator binds, as in Python: of bits before a comparison.
BINARY = {"or": 1, "and": 2, "==": 4, "!=": 4, "<": 4, ">": 4, "<=": 4, ">=": 4,
          "|": 5, "^": 6, "&": 7, "<<": 8, ">>": 8, "+": 9, "-": 9, "*": 10, "/": 10, "%": 10}
NOT, COMPARES, UNARY = 3, 4, 11
# What is said of a function above it: the name C has it by; that it is seldom
# called, and is not in who calls it; that it is in all who do.
ATTRIBUTES = ("export_c", "cold", "inline")
# What goes on from any header on its line: where it begins is plain.
WORDS = {"if", "for", "while", "until", "loop", "do", "step", "block", "return", "throw", "break", "yield", "tail"}


@dataclass
class Node:
    """A piece of a program: what it is, where, and what it is of."""
    kind: str
    token: object
    at: dict = field(default_factory=dict)

    def __getattr__(self, name):
        try:
            return self.__dict__["at"][name]
        except KeyError:
            raise AttributeError(name) from None


def ending(e):
    """What an expression ends with: a block, when one is in it."""
    while e.kind in ("binary", "not", "negate", "flip", "deref", "address"):
        e = e.right if e.kind == "binary" else e.of

    return e


class Parser:
    def __init__(self, path, text):
        self.tokens, self.comments = lex(text, path)
        # How many brackets a function said in them is in: no line ends there.
        self.i, self.inside = 0, 0
        # The blocks around what is read, and whether each gives a value: one
        # that does need have no name, and is "" then.
        self.blocks = {}

    # ---- tokens

    @property
    def token(self):
        return self.tokens[self.i]

    def sees(self, text, ahead=0):
        token = self.tokens[min(self.i + ahead, len(self.tokens) - 1)]
        return token.text == text and token.kind in ("ident", "punct")

    def take(self, text):
        if self.sees(text):
            self.i += 1
            return True

        return False

    def takes(self, kind):
        if self.token.kind == kind:
            self.i += 1
            return True

        return False

    def need(self, text):
        token = self.token

        if not self.take(text):
            token.error("%s is needed here, not %s" % (quoted(text), self.said(token)))

        return token

    def begins(self):
        """A block's first line: it is deeper than what it is of."""
        if self.inside:
            self.token.error("no block is in brackets: what a function does there goes on from it, fn(x) return x, or it is under the call, f fn(x):")

        if not self.takes("newline"):
            self.token.error("a block begins on the next line")

        if not self.takes("indent"):
            self.token.error("a block is needed here, deeper than what it is of")

    def over(self):
        """Whether a line says nothing more."""
        return self.token.kind == "newline" or self.inside and any(self.sees(text) for text in (")", "]", ","))

    def ends(self):
        if not self.over():
            self.token.error("%s ends here, not with %s" % ("what a function in brackets does" if self.inside else "a line", self.said(self.token)))

        self.takes("newline")

    @property
    def ended(self):
        """Whether what was read last has ended its line, with what is under
        it or gone on from it."""
        return self.tokens[self.i - 1].kind in ("newline", "dedent")

    @staticmethod
    def said(token):
        return {"newline": "the end of a line", "indent": "a deeper line", "dedent": "the end of a block", "end": "the end"}.get(token.kind) or quoted(token.text)

    def name(self):
        token = self.token

        if self.sees("c"):
            token.error("c is what all of C's is said by, c.open: another name is needed here")

        if token.kind != "ident" or token.text in KEYWORDS:
            token.error("a name is needed here, not %s" % self.said(token))

        self.i += 1
        return token

    def member(self):
        """What is after a dot: a word of the language's may be a name there,
        as C's are."""
        if self.token.kind != "ident":
            return self.name()

        self.i += 1
        return self.tokens[self.i - 1]

    def c(self):
        """c.NAME, one of C's."""
        if not self.sees(".", 1):
            self.name()

        self.i += 2
        return "c." + self.member().text

    def close(self):
        """A '>' of a type, the first of a '>>' where two types end."""
        if self.sees(">>"):
            token = self.token
            halves = [type(token)("punct", ">", token.path, token.line, token.column + k) for k in (0, 1)]
            self.tokens[self.i:self.i + 1] = halves

        self.need(">")

    # ---- types

    def type(self):
        token = self.token

        if self.take("?"):
            return Node("maybe", token, {"of": self.type()})

        if self.take("*"):
            return Node("pointer", token, {"mut": self.take("mut"), "of": self.type()})

        if self.take("("):
            items = [self.type()]

            while self.take(","):
                items.append(self.type())

            self.need(")")
            return Node("tuple", token, {"items": items}) if len(items) > 1 else items[0]

        if self.take("["):
            if self.take("]"):
                return Node("slice", token, {"mut": self.take("mut"), "of": self.type()})

            count = self.expression()
            self.need("]")
            return Node("array", token, {"count": count, "of": self.type()})

        if self.take("fn"):
            params, throws, result = self.signature(named=False)
            return Node("function", token, {"params": params, "throws": throws, "result": result})

        if self.sees("c"):
            name = self.c()

            # The type of a member that has none of its own.
            while self.take("."):
                name += "." + self.member().text

            return Node("named", token, {"name": name, "args": []})

        name = self.name()
        return Node("named", name, {"name": name.text, "args": self.types() if self.take("<") else []})

    def types(self):
        """The types of a type or of a call, to the '>' after them."""
        args = [self.type()]

        while self.take(","):
            args.append(self.type())

        self.close()
        return args

    def tried(self, rule, then):
        """What a rule reads when a token of then follows it, or None and
        nothing read."""
        start, tokens = self.i, list(self.tokens)

        try:
            node = rule()

            if any(self.sees(text) for text in then):
                return node
        except Exception as error:
            if type(error).__name__ != "Error":
                raise

        self.i, self.tokens = start, tokens
        return None

    def signature(self, named=True, typed=True):
        """The parameters of a function, whether it throws, and its result."""
        self.need("(")
        params = []

        while not self.take(")"):
            name = None

            if named or self.sees(":", 1):
                name = self.name()

                if typed:
                    self.need(":")

            params.append((name, self.type() if typed or self.take(":") else None))

            if not self.sees(")"):
                self.need(",")

        throws = self.take("throws")
        return params, throws, self.type() if self.take("->") else None

    # ---- expressions

    def expression(self, least=1, gives=False):
        """An expression; gives is whether a block may be the last of it, with
        what is under that."""
        token = self.token

        if self.take("not"):
            left = Node("not", token, {"of": self.expression(NOT, gives)})
        else:
            left = self.unary(gives)

        while True:
            token = self.token

            # A block has had the end of its line, and of all under it.
            if gives and self.ended:
                return left

            binds = BINARY.get(token.text, 0) if token.kind in ("ident", "punct") else 0

            if binds < least:
                return left

            self.i += 1
            left = Node("binary", token, {"op": token.text, "left": left, "right": self.expression(binds + 1, gives)})

            if binds == COMPARES and BINARY.get(self.token.text) == COMPARES and self.token.kind == "punct":
                self.token.error("a comparison of a comparison: say which with and")

    def unary(self, gives=False):
        token = self.token

        for text, kind in (("-", "negate"), ("~", "flip"), ("*", "deref"), ("&", "address")):
            if self.take(text):
                return Node(kind, token, {"of": self.unary(gives)})

        if self.take("block"):
            if not gives:
                token.error("no block is here: one that gives a value is the last of what something is given, x = a + block:")

            return self.giving(token)

        return self.postfix(self.primary())

    def primary(self):
        token = self.token
        self.i += 1

        if token.kind in ("number", "char", "string"):
            return Node(token.kind, token)

        if token.text in ("true", "false", "null"):
            return Node(token.text, token)

        if token.text == "sizeof":
            self.need("(")
            of = self.type()
            self.need(")")
            return Node("sizeof", token, {"of": of})

        if token.text == "new":
            return Node("new", token, {"type": self.type(), "parts": [], "args": self.arguments() if self.sees("(") else None})

        if token.text == "(":
            items = [self.argument()]

            if self.sees("for"):
                gathered = self.gathered(items[0])
                self.need(")")
                return gathered

            while self.take(","):
                items.append(self.argument())

            self.need(")")
            return Node("items", token, {"items": items}) if len(items) > 1 else Node("within", token, {"of": items[0]})

        if token.text == "[":
            items = []

            while not self.take("]"):
                items.append(self.argument())

                if self.sees("for"):
                    self.token.error("[a, b] is an array of so many: what comes of a for is made a list of by its type, Vec(x for x in y)")

                if not self.sees("]"):
                    self.need(",")

            return Node("list", token, {"items": items})

        self.i -= 1

        if self.sees("c"):
            return Node("name", token, {"name": self.c()})

        if self.sees("{"):
            token.error("a value has no braces: T(a, b), or T: and its fields under it")

        self.name()
        return Node("name", token, {"name": token.text})

    def gathered(self, item):
        """item for x in xs if test: the headers of a statement, and under the
        last of them what comes of it."""
        token, heads = self.token, []

        while not self.sees(")"):
            head = self.token

            if self.take("for"):
                heads.append(Node("for", head, self.through()))
            elif self.take("if"):
                heads.append(Node("if", head, {**self.tested(), "otherwise": None}))
            else:
                head.error("what a for gives goes on with a for or an if, or ends: ')' is needed here, not %s" % self.said(head))

        body = Node("put", token, {"value": item, "first": token})

        for head in reversed(heads):
            head.at.update({"body": [body], "chains": body.kind != "put", "first": head.token})
            body = head

        return Node("gather", token, {"item": item, "heads": heads})

    def postfix(self, left):
        while True:
            token = self.token

            if self.take("."):
                name = self.member()
                types = self.explicit()

                if types is not None or self.sees("("):
                    left = Node("call", name, {"on": left, "name": name.text, "types": types or [], "args": self.arguments() if self.sees("(") else []})
                else:
                    left = Node("field", name, {"of": left, "name": name.text})
            elif self.take("["):
                index = self.expression()
                self.need("]")
                left = Node("index", token, {"of": left, "index": index})
            elif left.kind == "name":
                types = self.explicit()

                if types is None and not self.sees("("):
                    return left

                left = Node("call", left.token, {"on": None, "name": left.name, "types": types or [], "args": self.arguments() if self.sees("(") else []})
            else:
                return left

    def explicit(self):
        """The types a call says, f<T>(...): None when it says none."""
        if not self.sees("<"):
            return None

        def types():
            self.need("<")
            return self.types()

        return self.tried(types, ("(", ":", "fn", "new"))

    def arguments(self):
        self.need("(")
        args = []

        while not self.take(")"):
            args.append(self.argument())

            if self.sees("for"):
                if len(args) > 1:
                    self.token.error("what a for gives is in brackets of its own when it is not all that is given: f(a, (x for x in y))")

                args = [self.gathered(args[0])]
                self.need(")")
                break

            if not self.sees(")"):
                self.need(",")

        return args

    def argument(self):
        """A value in brackets, a function among those."""
        if not self.sees("fn"):
            return self.expression()

        self.inside += 1
        fn = self.made()
        self.inside -= 1
        return fn

    def made(self):
        """A function of no name. What its place says of its types it need not."""
        token = self.need("fn")
        params, throws, result = self.signature(typed=False)
        blocks, self.blocks = self.blocks, {}
        under = self.under(over=True)
        self.blocks = blocks
        return Node("lambda", token, {"params": params, "throws": throws, "result": result, **under})

    # ---- values that may have what they are of under them

    def value(self):
        """What a name is given: T: and its parts under it, new T: and those,
        a function, a call and what it is given under it, or an expression."""
        start, token = self.i, self.token

        if self.sees("fn"):
            return self.made()

        heap = self.take("new")
        of = self.tried(self.type, (":",))

        if of is None or not self.fields():
            self.i = start
            return self.given(self.expression(gives=True))

        self.need(":")
        self.begins()
        return Node("new" if heap else "whole", token, {"type": of, "parts": self.parts(), "args": None})

    def fields(self):
        """Whether under a ':' are parts of a value, name = ... or [i] = ...,
        and not what a call is given."""
        at = self.i + 1

        if [token.kind for token in self.tokens[at:at + 2]] != ["newline", "indent"]:
            return True

        at, deep = at + 2, 0

        if self.tokens[at].text == "[":
            while self.tokens[at].kind != "newline":
                deep += {"[": 1, "]": -1}.get(self.tokens[at].text, 0)

                if not deep:
                    break

                at += 1

        return self.tokens[at + 1].text == "="

    def given(self, call):
        """A call with what is under it, or goes on from it: the last it is
        given, one a line."""
        chains = self.sees("fn") or self.sees("new")

        if call.kind not in ("name", "field", "call", "new") or not chains and not self.sees(":"):
            return call

        args = []

        if chains:
            args.append(self.valued())
        else:
            self.need(":")
            self.begins()

            while not self.takes("dedent"):
                args.append(self.valued())
                self.end()

        if call.kind == "name":
            call = Node("call", call.token, {"on": None, "name": call.name, "types": [], "args": []})
        elif call.kind == "field":
            call = Node("call", call.token, {"on": call.of, "name": call.name, "types": [], "args": []})

        call.at.update({"args": [*(call.args or []), *args], "under": len(args), "chains": chains})
        return call

    def giving(self, token):
        """A block that is a value: what a break gives, in each of its ways.
        One that goes on with an if may have the else of that."""
        name = self.name().text if not self.sees(":") and self.token.text not in WORDS else ""
        return Node("block", token, {"name": name, **self.within(name, True)})

    def within(self, name, gives):
        """What is under a block, whose name is said by the breaks there."""
        blocks = self.blocks
        self.blocks = {**blocks, name: gives}
        under = self.under(over=True, other=gives)
        self.blocks = blocks
        return under

    def left(self, token, value):
        """The value of what leaves: with a block for it, each way of that
        would leave by itself."""
        last = ending(value)

        if last.kind == "block":
            last.token.error("each way of a block may %s by itself: there is no value for it to give" % token.text)

        return value

    def valued(self):
        first = self.token
        value = self.value()
        value.at["first"] = first
        return value

    def end(self):
        """A line's end after a value, which one with a block has had."""
        if not self.ended:
            self.ends()

    def parts(self):
        parts = []

        while not self.takes("dedent"):
            token = self.token

            if self.take("["):
                which = self.expression()
                self.need("]")
            else:
                which = self.member().text

            self.need("=")
            value = self.value()
            self.end()
            parts.append(Node("part", token, {"first": token, "which": which, "value": value}))

        return parts

    # ---- statements

    def block(self, over=False, other=False):
        """What is under a header; or, when that is one thing, what goes on
        from it on its line. After a header that is over by itself, as an else
        and fn(...) are, it is any; after another it begins with a word."""
        if self.take(":"):
            self.begins()
            body = []

            while not self.takes("dedent"):
                body.append(self.statement())

            return body

        if not self.over() and (over or self.token.kind == "ident" and self.token.text in WORDS):
            return [self.statement(chained=not (other and self.sees("if")))]

        self.token.error("':' is needed here, not %s%s" % (self.said(self.token), "" if self.over() else ": what goes on from this begins with a word, as block _ is"))

    def under(self, over=False, other=False):
        """The body of a header, and whether it goes on from it on its line."""
        return {"chains": not self.sees(":"), "body": self.block(over, other)}

    def steps(self):
        """What a step says: what is given a value, or a call, one after
        another."""
        steps = []

        while not steps or self.take(","):
            first, of = self.token, self.expression()
            op = self.token

            if op.kind == "punct" and op.text in ASSIGNS:
                self.i += 1
                steps.append(Node("assign", op, {"op": op.text, "to": of, "value": self.expression()}))
            else:
                steps.append(Node("say", first, {"value": of}))

        return steps

    def statement(self, chained=False):
        first = self.token
        node = self.says(chained)
        node.at["first"] = first
        return node

    def says(self, chained):
        token = self.token

        if self.take("if"):
            return self.condition(token, chained)

        if self.take("for"):
            return Node("for", token, {**self.through(), **self.under()})

        if self.take("while") or self.take("until"):
            return Node("loop", token, {"word": token.text, "test": self.expression(), **self.under()})

        if self.take("loop"):
            return Node("loop", token, {"word": "loop", "test": None, **self.under(over=True)})

        if self.take("do"):
            under = self.under(over=True)
            close = self.need("while")
            test = self.expression()
            self.ends()
            return Node("loop", token, {"word": "do", "test": test, **under, "close": close})

        if self.take("step"):
            return Node("step", token, {"steps": self.steps(), **self.under()})

        if self.take("block"):
            name = self.name().text
            return Node("block", token, {"name": name, **self.within(name, False)})

        if self.take("break"):
            named = self.token.kind == "ident" and self.token.text in self.blocks
            around = [name for name, gives in self.blocks.items() if gives]

            if around and not named and "" not in self.blocks:
                token.error("this block has a name, and its break says it: break %s, and what it gives" % around[-1])

            name = self.name().text if named or "" not in self.blocks else ""

            if not self.blocks.get(name):
                self.ends()
                return Node("break", token, {"name": name, "value": None})

            if self.over():
                token.error("this break gives no value, and its block is one")

            value = self.left(token, self.value())
            self.end()
            return Node("break", token, {"name": name, "value": value})

        if self.take("yield"):
            value = self.left(token, self.value())
            self.end()
            return Node("yield", token, {"value": value})

        if self.take("return"):
            value = None

            if self.over():
                self.ends()
            else:
                value = self.left(token, self.value())
                self.end()

            return Node("return", token, {"value": value})

        if self.take("tail"):
            value = self.expression()
            self.ends()

            if value.kind != "call":
                token.error("tail is of a call")

            return Node("tail", token, {"value": value})

        if self.take("throw"):
            value = self.expression()
            self.ends()
            return Node("throw", token, {"value": value})

        if token.kind == "ident" and self.sees(":", 1) and self.tokens[self.i + 2].kind != "newline":
            name = self.name()
            self.need(":")
            of = self.type()
            value = self.value() if self.take("=") else None
            return self.otherwise(token, Node("local", name, {"name": name.text, "type": of, "value": value}))

        left = self.given(self.expression())

        if self.sees(",") and not self.inside:
            names = [left]

            while self.take(","):
                names.append(self.expression())

            for name in names:
                if name.kind != "name":
                    name.token.error("a value of several is given to names")

            self.need("=")
            return self.otherwise(token, Node("names", token, {"names": [name.token for name in names], "value": self.value()}))

        op = self.token

        if not self.ended and op.kind == "punct" and op.text in ASSIGNS:
            self.i += 1
            value = self.value() if op.text == "=" else self.expression(gives=True)
            node = Node("assign", op, {"op": op.text, "to": left, "value": value})
        else:
            node = Node("say", token, {"value": left})

        return self.otherwise(token, node)

    def otherwise(self, token, node):
        """The end of what says a value, or what is done when there is none."""
        if node.value and not self.ended and self.take("else"):
            then = self.tokens[self.i + 1]
            names = self.token.kind == "ident" and self.token.text not in KEYWORDS and (then.text == ":" or then.kind == "ident" and then.text not in BINARY)
            return Node("otherwise", token, {"of": node, "error": self.name() if names else None, **self.under(over=True)})

        self.end()
        return node

    def through(self):
        """What a for goes through: numbers, low..high, or what is given one
        after another."""
        names = [self.name()]

        while self.take(","):
            names.append(self.name())

        self.need("in")
        of = self.expression()

        if self.take(".."):
            if len(names) > 1:
                names[1].error("a range gives one number at a time")

            return {"names": names, "of": None, "low": of, "high": self.expression()}

        return {"names": names, "of": of}

    def tested(self):
        """What an if asks, and the name of what is there then."""
        name = None

        if self.token.kind == "ident" and self.sees("=", 1):
            name = self.name()
            self.need("=")

        return {"name": name, "test": self.expression()}

    def condition(self, token, chained):
        test = self.tested()
        then = self.under()
        other, otherwise = self.token, None

        if self.sees("else"):
            if chained or then["chains"] and "body" in then["body"][0].at:
                other.error("an else after headers in a row: of which? Give the if a block of its own")

            self.i += 1
            otherwise = self.under(over=True, other=True)

        return Node("if", token, {**test, **then, "other": other, "otherwise": otherwise})

    # ---- a file

    def file(self):
        items = []

        while self.token.kind != "end":
            items.append(self.item())

        return items

    def item(self):
        first = self.token
        item = self.thing()
        item.at["first"] = first
        return item

    def attributes(self):
        """What is said of a function on lines above it: ATTRIBUTES, as {name:
        what is in its brackets}."""
        said = {}

        while self.take("@"):
            what = self.name()

            if what.text not in ATTRIBUTES:
                what.error("no attribute %s" % what.text)

            if what.text in said:
                what.error("@%s is said twice" % what.text)

            said[what.text] = True

            if what.text == "export_c":
                self.need("(")
                said[what.text] = self.name().text
                self.need(")")

            self.ends()

        return said

    def thing(self):
        said = self.attributes()
        token = self.token
        extern = self.take("extern")

        if self.take("fn"):
            name = self.name()
            types = self.letters()
            params, throws, result = self.signature()
            under = {"chains": False, "body": None}

            if extern and said:
                token.error("@%s is of a function that is written here" % next(iter(said)))

            if "cold" in said and "inline" in said:
                token.error("@cold keeps a function out of who calls it, and @inline puts it there")

            if extern:
                self.ends()
            else:
                under = self.under(over=True)

            return Node("fn", name, {"name": name.text, "types": types, "params": params, "throws": throws, "result": result, **under, "extern": extern,
                                     "exported": said.get("export_c"), "cold": "cold" in said, "inline": "inline" in said})

        for name in said:
            token.error("@%s is of a function" % name)

        if self.take("struct"):
            name = self.name()
            types, fields = self.letters(), []

            if extern:
                self.ends()
                return Node("struct", name, {"name": name.text, "types": types, "fields": fields, "extern": True})

            self.need(":")
            self.begins()

            while not self.takes("dedent"):
                part = self.name()
                self.need(":")
                fields.append((part, self.type()))
                self.ends()

            return Node("struct", name, {"name": name.text, "types": types, "fields": fields, "extern": False})

        if extern:
            token.error("extern is a function or a struct")

        if self.take("enum"):
            self.need(":")
            self.begins()
            members = []

            while not self.takes("dedent"):
                name = self.name()
                members.append((name, self.expression() if self.take("=") else None))
                self.ends()

            return Node("enum", token, {"members": members})

        if self.take("type"):
            name = self.name()
            types = self.letters()
            self.need("=")
            of = self.type()
            self.ends()
            return Node("type", name, {"name": name.text, "types": types, "of": of})

        if self.take("const") or self.take("var"):
            const = self.tokens[self.i - 1].text == "const"
            name = self.name()
            of = self.type() if self.take(":") else None
            value = None

            if self.take("="):
                value = self.value()
                self.end()
            else:
                self.ends()

            return Node("global", name, {"name": name.text, "const": const, "type": of, "value": value})

        token.error("a file is of functions, structs, enums, types, consts and vars, not %s" % self.said(token))

    def letters(self):
        """The types a function or a struct is of: a letter each."""
        types = []

        if self.take("<"):
            while True:
                name = self.name()

                if len(name.text) != 1 or not name.text.isupper():
                    name.error("a type that something is of is one capital letter")

                types.append(name.text)

                if not self.take(","):
                    break

            self.close()

        return types
