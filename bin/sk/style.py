"""The style of a file: the one text its program has. Fields, members and the
parts of a value stand in columns, as gofmt has them; a line is of WIDTH
characters at most, and what does not fit goes on in brackets, an item a line;
two empty lines are around a function, one is around a block in it. What goes on
from a header on its line does as long as all of it fits there; else the last of
it goes under what it is of, and the one before that. What leaves has a line of
its own, but for the return of a function that is all on one."""
import re
from dataclasses import dataclass, replace

from source import Error, Token
from syntax import BINARY, Node, Parser, ending

WIDTH = 80
STEP = 4
CONTROL = {"if", "for", "loop", "block"}
STATEMENTS = {"return", "yield", "break", "tail", "throw", "local"}
LEAVES = {"return", "yield", "break", "tail", "throw"}
RULER = re.compile(r"// ---- (.*?) -{4,}$")

# ---- a text that is on one line, or goes on over several. A piece of it is a
# string, a list of pieces, or one of these.


@dataclass(frozen=True)
class Gap:
    """A space, or nothing, on one line; else the end of a line."""
    flat: str


@dataclass(frozen=True)
class Mark:
    """A bracket there is only when what is in it is on lines of its own."""
    text: str


@dataclass(frozen=True)
class Deeper:
    of: object


@dataclass(frozen=True)
class Group:
    """What is on one line, or has the end of a line at each of its gaps."""
    of: object


SPACE, NOTHING = Gap(" "), Gap("")


def listed(left, items, right):
    if not items:
        return [left, right]

    inside = [NOTHING, items[0]]

    for item in items[1:]:
        inside += [",", SPACE, item]

    return Group([left, Deeper(inside), NOTHING, right])


def fits(room, group, rest):
    """Whether a group fits on a line with what follows, up to where that may
    end the line itself."""
    todo = [(piece, False) for piece in rest] + [(group, True)]

    while todo:
        piece, flat = todo.pop()

        if isinstance(piece, str):
            room -= len(piece)
        elif isinstance(piece, list):
            todo += [(item, flat) for item in reversed(piece)]
        elif isinstance(piece, Gap):
            if not flat:
                return True

            room -= len(piece.flat)
        elif isinstance(piece, Mark):
            room -= 0 if flat else len(piece.text)
        else:
            todo.append((piece.of, flat))

        if room < 0:
            return False

    return True


def laid(piece, depth):
    """The lines of a piece that begins at a depth."""
    lines, line = [], " " * depth
    todo = [(piece, depth, False)]

    while todo:
        piece, depth, flat = todo.pop()

        if isinstance(piece, str):
            line += piece
        elif isinstance(piece, list):
            todo += [(item, depth, flat) for item in reversed(piece)]
        elif isinstance(piece, Deeper):
            todo.append((piece.of, depth + STEP, flat))
        elif isinstance(piece, Group):
            todo.append((piece.of, depth, flat or fits(WIDTH - len(line), piece.of, [item for item, _, _ in todo])))
        elif isinstance(piece, Mark):
            line += "" if flat else piece.text
        elif flat:
            line += piece.flat
        else:
            lines.append(line)
            line = " " * depth

    return [*lines, line]


# ---- what a program says, as pieces


def typed(t):
    """A type: it is never on two lines."""
    if t.kind == "maybe":
        return "?" + typed(t.of)

    if t.kind == "pointer":
        return "*" + "mut " * t.mut + typed(t.of)

    if t.kind == "slice":
        return "[]" + "mut " * t.mut + typed(t.of)

    if t.kind == "array":
        return "[%s]%s" % (flat(expressed(t.count)), typed(t.of))

    if t.kind == "tuple":
        return "(%s)" % ", ".join(typed(item) for item in t.items)

    if t.kind == "function":
        return "fn" + flat(signed(t))

    return t.name + ("<%s>" % ", ".join(typed(arg) for arg in t.args) if t.args else "")


def signed(f):
    params = [": ".join(([name.text] if name else []) + ([typed(of)] if of else [])) for name, of in f.params]
    return [listed("(", params, ")"), " throws" * f.throws, " -> " + typed(f.result) if f.result else ""]


def flat(piece):
    if isinstance(piece, str):
        return piece

    if isinstance(piece, list):
        return "".join(flat(item) for item in piece)

    return piece.flat if isinstance(piece, Gap) else "" if isinstance(piece, Mark) else flat(piece.of)


def expressed(e):
    """An expression, whose own gaps are what is around it to end a line at."""
    if e.kind == "binary":
        binds, left = BINARY[e.op], e.left
        first = expressed(left) if left.kind == "binary" and BINARY[left.op] == binds else operand(left)
        return [first, SPACE, e.op + " ", operand(e.right)]

    if e.kind == "not":
        return ["not ", operand(e.of)]

    if e.kind in ("negate", "flip", "deref", "address"):
        return [{"negate": "-", "flip": "~", "deref": "*", "address": "&"}[e.kind], expressed(e.of)]

    if e.kind == "within":
        return listed("(", [expressed(e.of)], ")")

    if e.kind in ("items", "list"):
        return listed("([" [e.kind == "list"], [operand(item) for item in e.items], ")]"[e.kind == "list"])

    if e.kind == "gather":
        inside = [NOTHING, operand(e.item)]

        for head in e.heads:
            inside += [SPACE, header(head)]

        return Group(["(", Deeper(inside), NOTHING, ")"])

    if e.kind == "field":
        return [expressed(e.of), "." + e.name]

    if e.kind == "index":
        return [expressed(e.of), listed("[", [expressed(e.index)], "]")]

    if e.kind == "call":
        types = "<%s>" % ", ".join(typed(t) for t in e.types) if e.types else ""
        return [[expressed(e.on), "."] if e.on else "", e.name + types, given(e.args)]

    if e.kind == "lambda":
        return joined(links(e, True))

    if e.kind == "sizeof":
        return "sizeof(%s)" % typed(e.of)

    if e.kind == "new":
        return ["new " + typed(e.type), given(e.args) if e.args is not None else ""]

    return e.name if e.kind == "name" else e.token.text


def given(args):
    """What a call is given: brackets of its own are not around what a for
    gives when that is all."""
    return expressed(args[0]) if [arg.kind for arg in args] == ["gather"] else listed("(", [operand(arg) for arg in args], ")")


def operand(e):
    return Group(expressed(e)) if e.kind == "binary" else expressed(e)


def whole(e):
    """An expression no bracket is around: it gets a pair when it is too long
    for its line, and has none it needs not."""
    while e.kind == "within":
        e = e.of

    if e.kind != "binary" and not (e.kind == "not" and e.of.kind == "binary"):
        return expressed(e)

    return Group([Mark("("), Deeper([NOTHING, operand(e)]), NOTHING, Mark(")")])


def header(node):
    """What a block's header says, up to its colon."""
    if node.kind == "if":
        return ["if ", node.name.text + " = " if node.name else "", whole(node.test)]

    if node.kind == "for":
        names = "for %s in " % ", ".join(name.text for name in node.names)
        return [names, whole(node.of) if node.of else [whole(node.low), "..", whole(node.high)], stepped(node.at.get("steps", []))]

    if node.kind == "block":
        return "block" + " " * bool(node.name) + node.name

    return [node.word, [" ", whole(node.test)] if node.test and node.word != "do" else "", stepped(node.steps)]


def stepped(steps):
    """What is done after each turn of a loop, in its header."""
    return [[", " if i else " step ", step.to.name, " %s " % step.op, whole(step.value)] for i, step in enumerate(steps)]


# ---- what goes on from what, on one line or each under the one before


@dataclass
class Link:
    """A header, what is under it, as a block, as the parts of a value or as
    what a call is given, and whether that goes on from it; or, with nothing
    under it, what a line ends with. And whether it is what leaves; and
    the if whose else, or the do whose while, comes after what is under it."""
    text: object
    under: object = None
    how: str = ""
    chains: bool = False
    leaves: bool = False
    open: object = None


def joined(links_):
    return [[" ", link.text] if i else link.text for i, link in enumerate(links_)]


def goes(text, node, inside=False):
    """A header with its block, and what goes on from it: all, in brackets."""
    leaves = LEAVES - {"return", "yield", "tail"} if node.kind in ("fn", "lambda") else LEAVES
    chains = node.chains and (inside or node.body[0].kind not in leaves)
    open_ = node.kind == "if" and node.otherwise or node.kind == "loop" and node.word == "do"
    return [Link(text, node.body, "block", chains, open=node if open_ else None), *(links(node.body[0], inside) if chains else [])]


def before(e):
    """An expression up to the block it ends with, on one line: what is before
    that gets brackets when it is too long for it."""
    if e.kind == "block":
        return header(e)

    if e.kind == "binary":
        left = operand(e.left)
        return [Group([Mark("("), Deeper([NOTHING, left]), NOTHING, Mark(")")]) if e.left.kind == "binary" else left, " %s " % e.op, before(e.right)]

    return [{"not": "not ", "negate": "-", "flip": "~", "deref": "*", "address": "&"}[e.kind], before(e.of)]


def simple(node):
    """What a statement says before its value, or all of it."""
    kind = node.kind

    if kind in ("return", "yield"):
        return kind + " " * bool(node.value)

    if kind == "break":
        return "break" + " " * bool(node.name) + node.name + " " * bool(node.value)

    if kind in ("tail", "throw"):
        return [kind + " ", whole(node.value)]

    if kind == "local":
        return "%s: %s%s" % (node.name, typed(node.type), " = " if node.value else "")

    if kind == "names":
        return ", ".join(name.text for name in node.names) + " = "

    return [expressed(node.to), " %s " % node.op] if kind == "assign" else ""


def links(node, inside=False):
    """What a statement or a value says, link after link, in brackets or not."""
    kind = node.kind

    if kind in CONTROL:
        return goes(header(node), node, inside)

    if kind == "lambda":
        return goes(["fn", signed(node)], node, inside)

    if kind == "otherwise":
        of = node.of
        return goes([simple(of), whole(of.value) if of.kind == "assign" else expressed(of.value), " else", " " + node.error.text if node.error else ""], node, inside)

    if kind in ("return", "yield", "break", "assign", "local", "names", "say") and node.value:
        first, *rest = links(node.value, inside)
        text = expressed(node.value) if kind == "say" and not first.under else first.text
        return [Link([simple(node), text], first.under, first.how, first.chains, kind in LEAVES), *rest]

    if kind in STATEMENTS:
        return [Link(simple(node), leaves=kind in LEAVES)]

    if ending(node).kind == "block":
        return goes(before(node), ending(node), inside)

    if kind == "whole" or kind == "new" and node.parts:
        return [Link(["new " * (kind == "new"), typed(node.type)], node.parts, "parts")]

    if kind in ("call", "new") and node.at.get("under"):
        count = node.under
        args = node.args[:-count]
        call = expressed(Node(kind, node.token, {**node.at, "args": args, "under": 0}))

        if not args:
            call = [call[0], call[1]] if kind == "call" else call[0]

        return [Link(call, node.args[-count:], "args", node.chains), *(links(node.args[-1], inside) if node.chains else [])]

    return [Link(whole(node))]


# ---- lines


@dataclass
class Row:
    """A line: what stands in its first column, when it has two, and the rest;
    the comment after it. A comment of its own is one too, an empty line None."""
    depth: int
    rest: object
    key: str = ""
    comment: str = ""
    own: bool = False
    inside: bool = False    # a comment too long for the line goes under it

    def lines(self, width=0):
        return laid([self.key.ljust(width) + " " if self.key else "", self.rest], self.depth)


class Styler:
    def __init__(self, path, text):
        parser = Parser(path, text)
        self.comments, self.rows = parser.comments, []
        # Where a line that begins on one ends, and where each of its begins.
        self.ends, self.begins = {}, {}
        self.full = {comment.token.line for comment in self.comments}
        first = None

        for token in parser.tokens:
            if token.kind == "newline":
                self.ends[first] = token.line
                self.full.update(range(first, token.line + 1))
                self.begins.update((line, first) for line in range(first, token.line + 1))
                first = None
            elif first is None and token.kind not in ("indent", "dedent"):
                first = token.line

        self.items = parser.file()

    # ---- comments

    def after(self, line):
        """The comment after what a line, or the lines it goes on over, says."""
        end = self.ends[self.begins[line]]

        if self.comments and not self.comments[0].own and self.comments[0].token.line == end:
            return self.said(self.comments.pop(0))

        return ""

    @staticmethod
    def said(comment):
        text = comment.token.text
        return text if text[2:3] in ("", " ") else "// " + text[2:]

    def empty(self, line):
        return line > 1 and line - 1 not in self.full

    def before(self, line, depth, column):
        """The comments on lines of their own before a line, those as deep as
        what it is of: whether an empty line is before them and before it."""
        group = []

        while self.comments and self.comments[0].token.line < line and self.comments[0].token.column >= column:
            group.append(self.comments.pop(0))

        paragraph, first = [], group[0].token.line if group else line

        for comment in group:
            if paragraph and self.empty(comment.token.line):
                self.paragraph(paragraph, depth)
                self.rows.append(None)
                paragraph = []

            paragraph.append(self.said(comment))

        self.paragraph(paragraph, depth)
        return bool(group), self.empty(first), self.empty(line)

    def paragraph(self, lines, depth):
        self.rows += [Row(depth, line, own=True) for line in filled(lines, WIDTH - depth)]

    def gap(self, count):
        """As many empty lines, but for the first line of a block."""
        while self.rows and self.rows[-1] is None:
            self.rows.pop()

        if self.rows:
            self.rows += [None] * count

    def lead(self, line, depth, column, wants, first):
        """What is before a line of a block: its comments, and the empty line
        that is wanted, or was there."""
        at = len(self.rows)
        self.gap(0)
        base = len(self.rows)
        some, above, below = self.before(line, depth, column)
        new = self.rows[base:]
        del self.rows[base:]

        if not first and (wants or above):
            self.gap(1)

        self.rows += new

        if some and below:
            self.gap(1)

        return at

    def rest(self, line, depth, column):
        """The comments a block ends with."""
        end = min((first for first in self.ends if first > line), default=1 << 30)
        above = bool(self.comments) and self.empty(self.comments[0].token.line)
        base = len(self.rows)
        self.before(end, depth, column)

        if above and len(self.rows) > base:
            self.rows.insert(base, None)

    # ---- blocks

    def block(self, nodes, depth):
        """The rows of what is under a header."""
        column, line = nodes[0].first.column, 0
        deep = False

        for i, node in enumerate(nodes):
            line = node.first.line
            self.lead(line, depth, column, deep or self.tall(node, depth), i == 0)
            deep = self.statement(node, depth)

        self.rest(self.last(nodes[-1]), depth, column)

    def last(self, node):
        """The first line of the last line of a node."""
        while True:
            all_ = links(node.value if node.kind == "part" else node)
            open_ = next((link.open for link in all_ if link.open), None)

            if open_ and open_.kind == "loop":
                return open_.close.line

            under = open_.otherwise["body"] if open_ else all_[-1].under

            if not under:
                return node.first.line

            node = under[-1]

    def row(self, line, depth, rest, key="", inside=False):
        self.rows.append(Row(depth, rest, key, self.after(line), inside=inside))

    def parts(self, parts, depth):
        said = [part.which if isinstance(part.which, str) else "[%s]" % flat(expressed(part.which)) for part in parts]
        room = max(len(which) for which in said) + 1

        for i, (part, which) in enumerate(zip(parts, said)):
            line = part.token.line
            self.lead(line, depth, part.token.column, False, i == 0)
            self.chain(part.value, depth, line, "= ", which, room)

        self.rest(self.last(parts[-1]), depth, parts[-1].token.column)

    def args(self, args, depth):
        deep = False

        for i, arg in enumerate(args):
            line = arg.first.line
            self.lead(line, depth, arg.first.column, deep, i == 0)
            deep = self.chain(arg, depth, line)

        self.rest(self.last(args[-1]), depth, args[-1].first.column)

    @staticmethod
    def fit(all_, depth):
        """How many of the links there are fit on the first line: none that
        leaves, when something is under that."""
        count = 1

        for n in range(2, len(all_) + 1):
            if depth + len(flat(joined(all_[:n]))) + bool(all_[n - 1].under) <= WIDTH:
                count = n

        return next((n for n in range(1, count) if all_[n].leaves), count) if all_[count - 1].under else count

    def tall(self, node, depth):
        """Whether an if, a for, a loop or a block is of more than its line."""
        if node.kind not in CONTROL:
            return False

        all_ = links(node)
        return bool(all_[0].open or all_[self.fit(all_, depth) - 1].under)

    def chain(self, node, depth, line, before="", key="", room=0, inside=False):
        """The rows of a statement or a value, whose links are on one line as
        far as they fit: whether something is under that."""
        first, *rest = links(node)
        all_ = [replace(first, text=[before, first.text]), *rest]
        return self.linked(all_, depth, line, key, room, inside)

    def linked(self, all_, depth, line, key="", room=0, inside=False):
        count = self.fit(all_, depth + room)
        last = all_[count - 1]
        self.row(line, depth, [joined(all_[:count]), ":" * bool(last.under)], key, inside)

        if last.under:
            getattr(self, last.how)(last.under, depth + STEP)

        opened = [link.open for link in all_[:count] if link.open]

        for node in reversed(opened):
            self.closed(node, depth)

        return bool(last.under or opened)

    def closed(self, node, depth):
        """What comes after all that is under a header, as deep as it is: the
        else of an if, the while of a do. A comment before that is of what is
        above it."""
        self.before(node.close.line if node.kind == "loop" else node.other.line, depth + STEP, 0)

        if node.kind == "loop":
            self.row(node.close.line, depth, ["while ", whole(node.test)], inside=True)
            return

        of = Node("else", node.other, node.otherwise)

        if of.chains and of.body[0].kind == "if":
            self.chain(of.body[0], depth, node.other.line, "else ", inside=True)
        else:
            self.linked(goes("else", of), depth, node.other.line, inside=True)

    def statement(self, node, depth):
        """The rows of a statement: whether something is under it."""
        return self.chain(node, depth, node.first.line)

    # ---- a file

    def file(self):
        """Two empty lines are around a function, a struct, an enum and what is
        said on several lines, and a comment that is of nothing after it; the
        others are as near as they were."""
        large = None

        for item in [*self.items, None]:
            line = item.first.line if item else 1 << 30
            groups = self.groups(line)
            attached = groups.pop() if item and groups and not self.empty(line) else []

            for group in groups:
                self.gap(2)
                self.paragraph([self.said(comment) for comment in group], 0)
                large = True

            if not item:
                break

            was, large = large, self.large(item)

            if was is not None:
                self.gap(2 if was or large else int(self.empty(attached[0].token.line if attached else line)))

            self.paragraph([self.said(comment) for comment in attached], 0)
            self.item(item)

        return self.text()

    def groups(self, line):
        """The comments before a line, by the empty lines between them."""
        groups = []

        while self.comments and self.comments[0].own and self.comments[0].token.line < line:
            comment = self.comments.pop(0)

            if not groups or self.empty(comment.token.line):
                groups.append([])

            groups[-1].append(comment)

        return groups

    @staticmethod
    def large(item):
        if item.kind == "fn" and item.body:
            all_ = goes(named(item), item)
            return bool(attributes(item) or all_[Styler.fit(all_, 0) - 1].under)

        value = item.at.get("value")
        return item.kind == "enum" or bool(item.at.get("fields")) or isinstance(value, Node) and value.kind == "whole"

    def item(self, item):
        line, kind = item.first.line, item.kind
        extern = "extern " * bool(item.at.get("extern"))

        if kind == "fn":
            for said in attributes(item):
                self.row(line, 0, said)
                line = min(first for first in self.ends if first > line)

            if item.body:
                self.linked(goes(named(item), item), 0, line)
            else:
                self.row(line, 0, named(item))
        elif kind == "struct":
            self.row(line, 0, [extern, "struct ", item.name, lettered(item), ":" if item.fields else ""])
            self.columns([(name, name.text + ":", typed(of)) for name, of in item.fields])
        elif kind == "enum":
            self.row(line, 0, "enum:")
            self.columns([(name, name.text if value else "", ["= ", whole(value)] if value else name.text) for name, value in item.members])
        elif kind == "type":
            self.row(line, 0, "type %s%s = %s" % (item.name, lettered(item), typed(item.of)))
        else:
            word = "const " if item.const else "var "
            left = [word, item.name, ": " + typed(item.type) if item.type else ""]

            if item.value:
                self.chain(item.value, 0, line, [left, " = "])
            else:
                self.row(line, 0, left)

    def columns(self, rows):
        for i, (token, key, rest) in enumerate(rows):
            self.lead(token.line, STEP, token.column, False, i == 0)
            self.row(token.line, STEP, rest, key)

        if rows:
            self.rest(rows[-1][0].line, STEP, rows[-1][0].column)

    # ---- columns, and what does not fit

    def text(self):
        if self.comments:
            self.comments[0].token.error("a comment here is of nothing")

        while True:
            lines, long = self.spread()

            if long is None:
                return "\n".join(lines) + "\n" if lines else ""

            # The comment goes above what it is of, or under an else.
            row = self.rows[long]
            at, depth = (long + 1, row.depth + STEP) if row.inside else (long, row.depth)
            self.rows[at:at] = [Row(depth, line, own=True) for line in filled([row.comment], WIDTH - depth)]
            row.comment = ""

    def spread(self):
        """The lines of the rows, or the row whose comment does not fit."""
        texts, rows = {}, self.rows

        for start, end in runs(rows, lambda row: row.key):
            self.align(texts, start, end)

        for i, row in enumerate(rows):
            if row and i not in texts:
                texts[i] = row.lines(len(row.key))

        for start, end in runs(rows, lambda row: row.comment, lambda i: len(texts[i]) == 1):
            column = max(len(texts[i][-1]) for i in range(start, end))

            for i in range(start, end):
                text = texts[i][-1].ljust(column) + " " + rows[i].comment

                if len(text) > WIDTH:
                    return None, i

                texts[i][-1] = text

        return [line for i, row in enumerate(rows) for line in (texts[i] if row else [""])], None

    def align(self, texts, start, end):
        """The rows of a run in two columns: one on several lines stands by
        itself, and the runs before it and after it are two."""
        rows = self.rows

        while start < end:
            stop = start

            while stop < end:
                width = max(len(rows[i].key) for i in range(start, stop + 1))

                if any(len(rows[i].lines(width)) > 1 for i in range(start, stop + 1)):
                    break

                stop += 1

            if stop == start:
                texts[start] = rows[start].lines(len(rows[start].key))
                start += 1
                continue

            width = max(len(rows[i].key) for i in range(start, stop))

            for i in range(start, stop):
                texts[i] = rows[i].lines(width)

            start = stop


def named(fn):
    """What a function's first line says of it."""
    return ["extern " * fn.extern, "fn ", fn.name, lettered(fn), signed(fn)]


def lettered(item):
    return "<%s>" % ", ".join(item.types) if item.types else ""


def runs(rows, has, alone=lambda i: True):
    """Where rows of one depth that have a thing are one after another."""
    found, start = [], None

    for i, row in enumerate([*rows, None]):
        goes = row is not None and not row.own and bool(has(row)) and alone(i)

        if start is not None and not (goes and row.depth == rows[start].depth):
            found.append((start, i))
            start = None

        if goes and start is None:
            start = i

    # What is on several lines is a run of its own.
    return found + [(i, i + 1) for i, row in enumerate(rows) if row and not row.own and has(row) and not alone(i)]


def filled(lines, width):
    """A comment's lines, its prose filled again where a line is too long; what
    is deeper than prose stays as it is, a ruler is as wide as a line."""
    out, prose = [], []

    def end():
        if any(len(line) > width for line in prose):
            words, line = " ".join(line[3:] for line in prose).split(), "//"

            for word in words:
                if len(line) + 1 + len(word) > width and line != "//":
                    out.append(line)
                    line = "//"

                line += " " + word

            out.append(line)
        else:
            out.extend(prose)

        prose.clear()

    for line in lines:
        ruler = RULER.match(line)

        if ruler or line == "//" or line.startswith("//  "):
            end()
            out.append(("// ---- %s " % ruler[1]).ljust(width, "-") if ruler else line)
        else:
            prose.append(line)

    end()
    return out


# ---- what is asked of it


def attributes(fn):
    """What is said of a function above it, a line each."""
    return ["@export_c(%s)" % fn.exported] * bool(fn.exported) + ["@cold"] * fn.cold + ["@inline"] * fn.inline


def shape(node):
    """What a tree says, and nothing of where or how."""
    if isinstance(node, (list, tuple)):
        return [shape(item) for item in node]

    if isinstance(node, dict):
        return {key: shape(value) for key, value in node.items() if key not in ("chains", "under", "first", "other")}

    if not isinstance(node, Node):
        return getattr(node, "text", node)

    if node.kind == "within":
        return shape(node.of)

    return [node.kind, node.token.text if node.kind in ("number", "char", "string") else "", shape(node.at)]


def styled(path, text):
    """The text a file has in the style: the same program."""
    out = Styler(path, text).file()

    if shape(Parser(path, out).file()) != shape(Parser(path, text).file()) or Styler(path, out).file() != out:
        raise SystemExit("%s: the styler would change what it says: a bug of bin/sk/style.py's" % path)

    return out


def check(path, text):
    """An error where a file is not in the style."""
    want = Styler(path, text).file()

    if want == text:
        for number, line in enumerate(text.splitlines(), 1):
            if len(line) > WIDTH:
                Token("", "", path, number, WIDTH + 1).error("a line of more than %d characters, which has nowhere to be broken" % WIDTH)

        return

    for number, (is_, was) in enumerate(zip([*text.splitlines(), None], [*want.splitlines(), None]), 1):
        if is_ != was:
            Token("", "", path, number, 1).error("not in the style, which has here\n    %s\nsk.py --style writes it" % (
                "nothing" if was is None else was or "an empty line"))

    raise Error(Parser(path, text).tokens[-1], "a file ends with the end of a line, and no empty one")
