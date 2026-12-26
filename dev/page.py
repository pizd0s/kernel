#!/usr/bin/env python3
"""A text in Markdown as one page of HTML, in the dark colors of GitHub's, with
its code colored.

    page.py FILE.md -o PAGE.html
    page.py FILE.md --code WORD -o OUT      the code of one kind in it
    page.py FILE.md --wrong DIRECTORY       each of what is not to compile

A piece of code says what it is after its fence: its language, and then a word
for who takes the pieces out, so that a text on a language is a program too,
and a test compiles it. "```sk" is of every program there is of the text, "```sk
gc" of the one with that word, and "```sk wrong" of none.
"""
import argparse
import html
from pathlib import Path
import re

# What a page is of: GitHub's own colors and measures.
STYLE = """
:root { color-scheme: dark; }
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body { margin: 0; background: #0d1117; color: #e6edf3; line-height: 1.5;
  font: 16px/1.5 -apple-system, BlinkMacSystemFont, "Segoe UI", "Noto Sans", Helvetica, Arial, sans-serif; }
.page { display: grid; grid-template-columns: 230px minmax(0, 860px); gap: 48px; justify-content: center; padding: 32px 24px 96px; }
nav { position: sticky; top: 32px; align-self: start; max-height: calc(100vh - 64px); overflow-y: auto; font-size: 13px; }
nav a { display: block; padding: 3px 10px; color: #8b949e; border-left: 1px solid #30363d; text-decoration: none; }
nav a:hover { color: #e6edf3; border-color: #58a6ff; }
nav a.inner { padding-left: 24px; }
h1, h2, h3 { line-height: 1.25; margin: 40px 0 16px; font-weight: 600; }
h1 { font-size: 32px; margin-top: 0; }
h2 { font-size: 24px; padding-bottom: 8px; border-bottom: 1px solid #30363d; }
h3 { font-size: 18px; }
h2 a, h3 a { color: inherit; text-decoration: none; }
p, ul, ol { margin: 0 0 16px; }
ul, ol { padding-left: 24px; }
li + li { margin-top: 6px; }
li pre { margin-top: 8px; }
a { color: #58a6ff; }
code, pre { font-family: ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, "Liberation Mono", monospace; }
code { font-size: 85%; padding: 2px 6px; border-radius: 6px; background: #6e768166; white-space: break-spaces; }
pre { margin: 0 0 16px; padding: 14px 16px; overflow-x: auto; font-size: 13.5px; line-height: 1.5; background: #161b22;
  border: 1px solid #30363d; border-radius: 6px; tab-size: 4; }
pre code { padding: 0; font-size: inherit; background: none; white-space: pre; }
figure { margin: 0 0 16px; }
figure pre { margin: 0; border-radius: 0 0 6px 6px; }
figcaption { padding: 5px 16px; font-size: 12px; color: #8b949e; background: #21262d; border: 1px solid #30363d; border-bottom: 0;
  border-radius: 6px 6px 0 0; }
figure.wrong pre, figure.wrong figcaption { border-color: #da3633; }
figure.wrong figcaption { color: #ff7b72; }
.wide { overflow-x: auto; margin: 0 0 16px; }
table { border-collapse: collapse; font-size: 14px; }
th, td { padding: 6px 13px; border: 1px solid #30363d; text-align: left; vertical-align: top; }
tr:nth-child(2n) td { background: #161b22; }
.k { color: #ff7b72; } .s { color: #a5d6ff; } .n { color: #79c0ff; } .f { color: #d2a8ff; } .t { color: #ffa657; } .c { color: #8b949e; } .b { color: #7ee787; }
@media (max-width: 1000px) { .page { grid-template-columns: minmax(0, 860px); padding-top: 24px; } nav { display: none; } }
"""

SK_WORDS = """and as block break const defer do else embed enum extern fn for if in loop mut new not or return step struct tail throw throws type
    union until var when while yield"""
SK_TYPES = "bool cstr f64 i8 i16 i32 i64 Never u8 u16 u32 u64 Unit usize"

# Of a language, what its pieces look like: the first that is there is the one.
LANGUAGES = {
    "sk": [("c", r"//[^\n]*"), ("s", r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])\''), ("k", r"@\w+|\b(?:%s)\b" % "|".join(SK_WORDS.split())),
           ("n", r"\b(?:0x[0-9a-fA-F_]+|\d[\d_]*)(?:[ui](?:8|16|32|64))?\b|\b(?:true|false|null)\b"),
           ("t", r"\b(?:%s)\b|\b[A-Z][A-Za-z0-9]*[a-z][A-Za-z0-9]*\b|\b[A-Z]\b" % "|".join(SK_TYPES.split())),
           ("n", r"\b[A-Z][A-Z0-9_]+\b"), ("f", r"\b\w+(?=\(| fn\()"), ("", r"\w+")],
    "python": [("c", r"#[^\n]*"), ("s", r'"(?:\\.|[^"\\\n])*"'), ("k", r"\b(?:and|as|def|for|if|import|in|not|or|return)\b"),
               ("n", r"\b\d+\b|\b(?:True|False|None)\b"), ("f", r"\b\w+(?=\()"), ("", r"\w+")],
    "sh": [("c", r"(?<!\S)#[^\n]*"), ("s", r'"[^"\n]*"'), ("n", r"(?<!\S)--?[a-z][\w-]*"), ("", r"\S+")],
}


def colored(code, language):
    kinds = LANGUAGES.get(language)

    if not kinds:
        return html.escape(code)

    # The names of blocks, where one begins and where it is left.
    names = sorted({name for name in re.findall(r"\bblock (\w+)", code)} - {"_", *SK_WORDS.split()}) if language == "sk" else []

    if names:
        kinds = [*kinds[:2], ("b", r"(?<=block |break )(?:%s)\b" % "|".join(names)), *kinds[2:]]

    out, at = [], 0

    for m in re.finditer("|".join("(%s)" % form for _, form in kinds), code):
        kind = kinds[m.lastindex - 1][0]
        text = html.escape(m.group())
        out.append(html.escape(code[at:m.start()]) + ('<span class="%s">%s</span>' % (kind, text) if kind else text))
        at = m.end()

    return "".join(out) + html.escape(code[at:])


def inline(text):
    """What is in a line: code first, for nothing in it is anything else."""
    parts = re.split(r"(`[^`]+`)", text)

    for i, part in enumerate(parts):
        if i % 2:
            parts[i] = "<code>%s</code>" % html.escape(part[1:-1])
            continue

        part = html.escape(part, quote=False)
        part = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", part)
        part = re.sub(r"(?<![\w*])\*([^*\s][^*]*)\*(?!\w)", r"<em>\1</em>", part)
        parts[i] = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2">\1</a>', part)

    # What is strong or a link may have code in it.
    joined = "".join(parts)
    joined = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", joined)
    return re.sub(r"\[((?:[^\[\]]|<code>.*?</code>)+)\]\(([^)\s]+)\)", r'<a href="\2">\1</a>', joined)


def anchor(text):
    return re.sub(r"[^\w-]", "", re.sub(r"\s+", "-", text.replace("`", "").lower()))


NAMES = {"wrong": "does not compile", "gc": "with a GC", "hand": "memory by hand", "library": "in lib/sk"}


def pieces(text):
    """What a text is of, one after another: (kind, what is said of it, lines)."""
    lines = text.splitlines()
    i = 0

    while i < len(lines):
        line = lines[i]

        if line.startswith("```"):
            end = next((n for n in range(i + 1, len(lines)) if lines[n].startswith("```")), None)

            if end is None:
                raise SystemExit("line %d: the code has no end" % (i + 1))

            yield "code", line[3:].strip(), lines[i + 1:end]
            i = end + 1
        elif not line.strip():
            i += 1
        elif m := re.match(r"(#+) (.*)", line):
            yield "head", len(m[1]), [m[2]]
            i += 1
        elif line.startswith("|"):
            end = i

            while end < len(lines) and lines[end].startswith("|"):
                end += 1

            yield "table", "", lines[i:end]
            i = end
        else:
            listed = re.match(r"(-|\d+\.) ", line)
            end = i + 1

            # What a list has is as deep as its text, with empty lines in it.
            while end < len(lines) and (lines[end].strip() or listed and end + 1 < len(lines) and re.match(r"  |- |\d+\. ", lines[end + 1])):
                if not listed and re.match(r"```|#+ |\||- |\d+\. ", lines[end]):
                    break

                end += 1

            yield "list" if listed else "text", listed and listed[1] != "-", lines[i:end]
            i = end


def body(text, heads):
    for kind, of, lines in pieces(text):
        if kind == "code":
            language, _, word = of.partition(" ")
            code = "<pre><code>%s</code></pre>" % colored("\n".join(lines), language)
            yield '<figure class="%s"><figcaption>%s</figcaption>%s</figure>' % (word, NAMES.get(word, word), code) if word else code
        elif kind == "head":
            name = anchor(lines[0])
            heads.append((of, name, lines[0]))
            yield '<h%d id="%s">%s</h%d>' % (of, name, inline(lines[0]) if of == 1 else '<a href="#%s">%s</a>' % (name, inline(lines[0])), of)
        elif kind == "table":
            rows = [[cell.strip().replace("\\|", "|") for cell in re.split(r"(?<!\\)\|", line.strip()[1:-1])] for line in lines]
            row = lambda cells, tag: "<tr>%s</tr>" % "".join("<%s>%s</%s>" % (tag, inline(cell), tag) for cell in cells)
            yield '<div class="wide"><table><thead>%s</thead><tbody>%s</tbody></table></div>' % (row(rows[0], "th"), "".join(row(cells, "td") for cells in rows[2:]))
        elif kind == "list":
            items = []

            for line in lines:
                if m := re.match(r"(-|\d+\.) (.*)", line):
                    deep = len(m[1]) + 1
                    items.append([m[2]])
                else:
                    items[-1].append(line[deep:])

            tag = "ol" if of else "ul"
            yield "<%s>%s</%s>" % (tag, "".join("<li>%s</li>" % item(one) for one in items), tag)
        else:
            yield "<p>%s</p>" % inline(" ".join(lines))


def item(lines):
    parts = list(body("\n".join(lines), []))

    # One of a single text is no paragraph.
    return parts[0][3:-4] if len(parts) == 1 and parts[0].startswith("<p>") else "".join(parts)


def page(text):
    heads = []
    inner = "\n".join(body(text, heads))
    title = next((name for deep, _, name in heads if deep == 1), "")
    links = "\n".join('<a%s href="#%s">%s</a>' % (' class="inner"' if deep == 3 else "", name, inline(said).replace("<code>", "").replace("</code>", ""))
                      for deep, name, said in heads if deep in (2, 3))
    return """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%s</title>
<style>%s</style>
</head>
<body>
<div class="page">
<nav>
%s
</nav>
<main>
%s
</main>
</div>
</body>
</html>
""" % (html.escape(title), STYLE, links, inner)


def codes(text):
    """The pieces of code: a language, a word or none, and the code."""
    for kind, of, lines in pieces(text):
        if kind == "code":
            language, _, word = of.partition(" ")
            yield language, word, "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(usage=__doc__)
    parser.add_argument("source")
    parser.add_argument("-o", dest="out")
    parser.add_argument("--code")
    parser.add_argument("--of", default="sk")
    parser.add_argument("--wrong")
    args = parser.parse_args()
    text = Path(args.source).read_text()

    if args.wrong:
        for n, code in enumerate(code for language, word, code in codes(text) if language == args.of and word == "wrong"):
            (Path(args.wrong) / ("%02d.%s" % (n, args.of))).write_text(code)
    elif args.code is not None:
        Path(args.out).write_text("\n\n".join(code for language, word, code in codes(text) if language == args.of and word in ("", args.code)))
    else:
        Path(args.out).write_text(page(text))


if __name__ == "__main__":
    main()
