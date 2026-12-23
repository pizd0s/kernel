"""The syntax of a program: what its files say, as trees no type is known in."""
from dataclasses import dataclass, field

from source import KEYWORDS, lex

ASSIGNS = {"=", "+=", "-=", "*=", "/=", "%=", "<<=", ">>=", "&=", "|=", "^="}
# How an operator binds, as in Python: of bits before a comparison.
BINARY = {"or": 1, "and": 2, "==": 4, "!=": 4, "<": 4, ">": 4, "<=": 4, ">=": 4,
          "|": 5, "^": 6, "&": 7, "<<": 8, ">>": 8, "+": 9, "-": 9, "*": 10, "/": 10, "%": 10}
NOT, COMPARES, UNARY = 3, 4, 11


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


class Parser:
    def __init__(self, path, text):
        self.tokens, self.comments = lex(text, path)
        self.i = 0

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
            token.error("%r is needed here, not %s" % (text, self.said(token)))

        return token

    def begins(self):
        """A block's first line: it is deeper than what it is of."""
        if not self.takes("newline"):
            self.token.error("a block begins on the next line")

        if not self.takes("indent"):
            self.token.error("a block is needed here, deeper than what it is of")

    def ends(self):
        if not self.takes("newline"):
            self.token.error("a line ends here, not with %s" % self.said(self.token))

    @staticmethod
    def said(token):
        return {"newline": "the end of a line", "indent": "a deeper line", "dedent": "the end of a block", "end": "the end"}.get(token.kind) or repr(token.text)

    def name(self):
        token = self.token

        if token.kind != "ident" or token.text in KEYWORDS:
            token.error("a name is needed here, not %s" % self.said(token))

        self.i += 1
        return token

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

    def signature(self, named=True):
        """The parameters of a function, whether it throws, and its result."""
        self.need("(")
        params = []

        while not self.take(")"):
            name = None

            if named or self.sees(":", 1):
                name = self.name()
                self.need(":")

            params.append((name, self.type()))

            if not self.sees(")"):
                self.need(",")

        throws = self.take("throws")
        return params, throws, self.type() if self.take("->") else None

    # ---- expressions

    def expression(self, least=1):
        token = self.token

        if self.take("not"):
            left = Node("not", token, {"of": self.expression(NOT)})
        else:
            left = self.unary()

        while True:
            token = self.token
            binds = BINARY.get(token.text, 0) if token.kind in ("ident", "punct") else 0

            if binds < least:
                return left

            self.i += 1
            left = Node("binary", token, {"op": token.text, "left": left, "right": self.expression(binds + 1)})

            if binds == COMPARES and BINARY.get(self.token.text) == COMPARES and self.token.kind == "punct":
                self.token.error("a comparison of a comparison: say which with and")

    def unary(self):
        token = self.token

        for text, kind in (("-", "negate"), ("~", "flip"), ("*", "deref"), ("&", "address")):
            if self.take(text):
                return Node(kind, token, {"of": self.unary()})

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
            items = [self.expression()]

            if self.sees("for"):
                gathered = self.gathered(items[0])
                self.need(")")
                return gathered

            while self.take(","):
                items.append(self.expression())

            self.need(")")
            return Node("items", token, {"items": items}) if len(items) > 1 else Node("within", token, {"of": items[0]})

        if token.text == "[":
            items = []

            while not self.take("]"):
                items.append(self.expression())

                if self.sees("for"):
                    self.token.error("[a, b] is an array of so many: what comes of a for is made a list of by its type, Vec(x for x in y)")

                if not self.sees("]"):
                    self.need(",")

            return Node("list", token, {"items": items})

        self.i -= 1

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
                name = self.name()
                types = self.explicit()

                if types is not None or self.sees("("):
                    left = Node("call", name, {"on": left, "name": name.text, "types": types or [], "args": self.arguments()})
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

                left = Node("call", left.token, {"on": None, "name": left.name, "types": types or [], "args": self.arguments()})
            else:
                return left

    def explicit(self):
        """The types a call says, f<T>(...): None when it says none."""
        if not self.sees("<"):
            return None

        def types():
            self.need("<")
            return self.types()

        return self.tried(types, ("(",))

    def arguments(self):
        self.need("(")
        args = []

        while not self.take(")"):
            args.append(self.expression())

            if self.sees("for"):
                if len(args) > 1:
                    self.token.error("what a for gives is in brackets of its own when it is not all that is given: f(a, (x for x in y))")

                args = [self.gathered(args[0])]
                self.need(")")
                break

            if not self.sees(")"):
                self.need(",")

        return args

    # ---- values said under their type

    def value(self):
        """What a name is given: T: and its parts under it, new T: and those,
        or an expression."""
        start, token = self.i, self.token
        heap = self.take("new")
        of = self.tried(self.type, (":",))

        if of is None:
            self.i = start
            return self.expression()

        self.need(":")
        self.begins()
        return Node("new" if heap else "whole", token, {"type": of, "parts": self.parts(), "args": None})

    def parts(self):
        parts = []

        while not self.takes("dedent"):
            token = self.token

            if self.take("["):
                which = self.expression()
                self.need("]")
            else:
                which = self.name().text

            self.need("=")
            value = self.value()
            self.ended(value)
            parts.append(Node("part", token, {"first": token, "which": which, "value": value}))

        return parts

    def ended(self, value):
        """A line's end after a value, which one said under its type has had."""
        if value.kind != "whole" and not (value.kind == "new" and value.parts):
            self.ends()

    # ---- statements

    def block(self, alone=False):
        """What is under a header, or the one header that goes on from it."""
        if self.take(":"):
            self.begins()
            body = []

            while not self.takes("dedent"):
                body.append(self.statement())

            return body

        if not alone and any(self.sees(word) for word in ("if", "for", "while", "until", "loop", "block")):
            return [self.statement(chained=self.tokens[self.i - 1].text != "else")]

        self.token.error("':' is needed here, not %s" % self.said(self.token))

    def under(self):
        """The body of a header, and whether it is a header on its line."""
        return {"chains": not self.sees(":"), "body": self.block()}

    def steps(self):
        steps = []

        if self.take("step"):
            while True:
                name = self.name()
                op = self.token

                if op.text not in ("+=", "-="):
                    op.error("a step is by += or -=")

                self.i += 1
                target = Node("name", name, {"name": name.text})
                steps.append(Node("assign", op, {"op": op.text, "to": target, "value": self.expression()}))

                if not self.take(","):
                    break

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
            test = self.expression()
            steps = self.steps()
            return Node("loop", token, {"word": token.text, "test": test, "steps": steps, **self.under()})

        if self.take("loop"):
            steps = self.steps()
            return Node("loop", token, {"word": "loop", "test": None, "steps": steps, **self.under()})

        if self.take("block"):
            name = self.name()
            return Node("block", token, {"name": name.text, **self.under()})

        if self.take("break"):
            name = self.name()
            self.ends()
            return Node("break", token, {"name": name.text})

        if self.take("yield"):
            value = self.value()
            self.ended(value)
            return Node("yield", token, {"value": value})

        if self.take("return"):
            value = None

            if self.token.kind == "newline":
                self.ends()
            else:
                value = self.value()
                self.ended(value)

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

        if token.kind == "ident" and self.sees(":", 1):
            name = self.name()
            self.need(":")
            of = self.type()
            value = self.expression() if self.take("=") else None
            self.ends()
            return Node("local", name, {"name": name.text, "type": of, "value": value})

        left = self.expression()

        if self.sees(","):
            names = [left]

            while self.take(","):
                names.append(self.expression())

            for name in names:
                if name.kind != "name":
                    name.token.error("a value of several is given to names")

            self.need("=")
            value = self.expression()
            self.ends()
            return Node("names", token, {"names": [name.token for name in names], "value": value})

        op = self.token

        if op.kind == "punct" and op.text in ASSIGNS:
            self.i += 1
            value = self.value() if op.text == "=" else self.expression()
            node = Node("assign", op, {"op": op.text, "to": left, "value": value})
        else:
            value = left
            node = Node("say", token, {"value": left})

        if self.take("else"):
            error = None if self.sees(":") else self.name()
            return Node("otherwise", token, {"of": node, "error": error, "body": self.block(alone=True)})

        self.ended(value)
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
            if then["chains"] or chained:
                other.error("an else after headers in a row: of which? Give the if a block of its own")

            self.i += 1
            otherwise = self.under()

            if otherwise["chains"] and otherwise["body"][0].kind != "if":
                other.error("an else goes on with an if or with a block")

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

    def thing(self):
        exported = None

        if self.take("@"):
            what = self.name()

            if what.text != "export_c":
                what.error("no attribute %s" % what.text)

            self.need("(")
            exported = self.name().text
            self.need(")")
            self.ends()

        token = self.token
        extern = self.take("extern")
        inline = self.take("inline")

        if self.take("fn") or inline:
            name = self.name()
            types = self.letters()
            params, throws, result = self.signature()
            body = None

            if extern:
                self.ends()
            else:
                body = self.block(alone=True)

            return Node("fn", name, {"name": name.text, "types": types, "params": params, "throws": throws, "result": result, "body": body,
                                     "extern": extern, "inline": inline, "exported": exported})

        if exported:
            token.error("@export_c is of a function")

        if self.take("struct"):
            name = self.name()
            types, fields = self.letters(), []

            if extern and self.takes("newline"):
                return Node("struct", name, {"name": name.text, "types": types, "fields": fields, "extern": True})

            self.need(":")
            self.begins()

            while not self.takes("dedent"):
                part = self.name()
                self.need(":")
                fields.append((part, self.type()))
                self.ends()

            return Node("struct", name, {"name": name.text, "types": types, "fields": fields, "extern": extern})

        if self.take("enum"):
            self.need(":")
            self.begins()
            members = []

            while not self.takes("dedent"):
                name = self.name()
                members.append((name, self.expression() if self.take("=") else None))
                self.ends()

            return Node("enum", token, {"members": members, "extern": extern})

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
                value = self.expression() if of else self.value()
                self.ended(value)
            else:
                self.ends()

            return Node("global", name, {"name": name.text, "const": const, "type": of, "value": value, "extern": extern})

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
