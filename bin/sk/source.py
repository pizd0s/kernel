"""What a program is read from: its tokens, by lines and by how deep a line
begins, and the error a place of it has."""
import re
from dataclasses import dataclass


class Error(Exception):
    def __init__(self, token, message):
        self.token, self.message = token, message
        # A type's name is put after an article without a look at it.
        message = re.sub(r"\ba (?=i\d|[AEIO]\w)", "an ", message)
        super().__init__("%s:%d:%d: %s" % (token.path, token.line, token.column, message))


@dataclass(frozen=True)
class Token:
    kind: str
    text: str
    path: str = "<none>"
    line: int = 1
    column: int = 1

    def error(self, message):
        raise Error(self, message)


KEYWORDS = {
    "fn", "extern", "struct", "enum", "type", "const", "var", "new",
    "if", "else", "for", "in", "while", "until", "loop", "do", "step", "block", "break", "return", "tail", "throw", "throws", "yield",
    "and", "or", "not", "mut", "true", "false", "null", "sizeof", "c",
}

TOKEN = re.compile(
    r"(?P<space>[^\S\n]+)|"
    r"(?P<comment>//[^\n]*)|"
    r"(?P<ident>[A-Za-z_][A-Za-z_0-9]*)|"
    r"(?P<number>[0-9][0-9A-Za-z_]*)|"
    r'(?P<string>"(?:[^"\\\n]|\\[^\n])*")|'
    r"(?P<char>'(?:[^'\\\n]|\\[^\n])*')|"
    r"(?P<punct><<=|>>=|\.\.|->|<=|>=|==|!=|<<|>>|\+=|-=|\*=|/=|%=|&=|\|=|\^=|[{}\[\]();,:?~!+*/%&|^<>=.@\-])"
)
NUMBER = re.compile(r"(0[xX][0-9a-fA-F_]+?|0[bB][01_]+?|[0-9][0-9_]*?)(u8|u16|u32|u64|usize|i8|i16|i32|i64|isize)?$")
ESCAPES = {"a": 7, "b": 8, "f": 12, "n": 10, "r": 13, "t": 9, "v": 11, "0": 0, "\\": 92, "'": 39, '"': 34}


@dataclass
class Comment:
    """A comment: on a line of its own, or after what a line says."""
    token: Token
    own: bool


def quoted(text):
    """A piece of a file as an error shows it."""
    return '"%s"' % text if "'" in text and '"' not in text else "'%s'" % text


def lex(text, path):
    """The tokens of a text, and its comments: a line that is deeper than the
    one before it begins with an indent, one less deep with the dedents it is
    less by. What is in brackets goes on over lines."""
    tokens, comments, depths, brackets = [], [], [0], []
    lines = text.splitlines()

    for number, line in enumerate(lines, 1):
        at = len(line) - len(line.lstrip(" "))

        if at == len(line):
            continue

        if line.startswith("//", at):
            comments.append(Comment(Token("comment", line[at:].rstrip(), path, number, at + 1), True))

            if brackets:
                comments[-1].token.error("a comment within brackets: it goes above the line, or after its end")

            continue

        if line[at] == "\t":
            Token("", "\t", path, number, at + 1).error("a tab: a line is indented by spaces")

        if not brackets:
            if at > depths[-1]:
                depths.append(at)
                tokens.append(Token("indent", "", path, number, 1))

            while at < depths[-1]:
                depths.pop()
                tokens.append(Token("dedent", "", path, number, 1))

            if at != depths[-1]:
                Token("", "", path, number, at + 1).error("a line as deep as none before it")

        while at < len(line):
            match = TOKEN.match(line, at)

            if line[at] == "#":
                Token("", "#", path, number, at + 1).error("a comment begins with //")

            if not match:
                Token("", line[at], path, number, at + 1).error("no token begins with %s" % quoted(line[at]))

            token = Token(match.lastgroup, match.group(), path, number, at + 1)
            at = match.end()

            if token.kind == "comment":
                comments.append(Comment(token, False))

                if brackets:
                    token.error("a comment within brackets: it goes above the line, or after its end")

            if token.kind in ("space", "comment"):
                continue

            if token.text in ("(", "[", "{"):
                brackets.append(token)
            elif token.text in (")", "]", "}"):
                if not brackets or brackets.pop().text + token.text not in ("()", "[]", "{}"):
                    token.error("%s closes nothing" % quoted(token.text))

            tokens.append(token)

        if not brackets:
            tokens.append(Token("newline", "", path, number, len(line) + 1))

    if brackets:
        brackets[-1].error("%s is not closed" % quoted(brackets[-1].text))

    end = len(lines) + 1
    tokens += [Token("dedent", "", path, end, 1)] * (len(depths) - 1)
    return [*tokens, Token("end", "", path, end, 1)], comments


def number(token):
    """A number's value, and the type it says or None."""
    match = NUMBER.match(token.text)

    if not match:
        token.error("%s is no number" % token.text)

    digits = match[1].replace("_", "")

    if digits[0] == "0" and digits.isdigit() and len(digits) > 1:
        token.error("a number of base 8 is written in hex: %#x" % int(digits, 8) if re.fullmatch("[0-7]+", digits) else "a number begins with no 0")

    return int(digits, 0), match[2]


def literal(token):
    """The bytes of a string or a character."""
    text, out, at = token.text[1:-1], bytearray(), 0

    while at < len(text):
        if text[at] != "\\":
            out += text[at].encode()
            at += 1
            continue

        code = text[at + 1]

        if code == "x":
            digits = re.match("[0-9a-fA-F]{2}", text[at + 2:]) or token.error("\\x takes two digits of hex")
            out.append(int(digits[0], 16))
            at += 4
            continue

        if code not in ESCAPES:
            token.error("no escape \\%s" % code)

        out.append(ESCAPES[code])
        at += 2

    return bytes(out)
