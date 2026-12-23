#!/usr/bin/env python3
"""The compiler of .sk. A program is its files and core.sk, compiled together:
there are no modules, and a library is files too. What it makes is C++.

    sk.py --name NAME [--c NAMES.json]... [--include HEADER]... -o OUT.cpp FILE.sk...
    sk.py --style FILE.sk...

What bin/sk/c.py wrote of the headers of a library is a --c: all of these are
the c. of a program. A file that is not in the style is an error; --style writes
it in it.
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True

import check  # noqa: E402
import cpp  # noqa: E402
import style  # noqa: E402
from names import Names  # noqa: E402
from source import Error  # noqa: E402
from syntax import Parser  # noqa: E402

CORE = Path(__file__).resolve().parent / "core.sk"


def compiled(name, includes, files, libraries=()):
    trees = []

    for path in [CORE, *files]:
        text = Path(path).read_text()
        style.check(str(path), text)
        trees.append(Parser(str(path), text).file())

    return cpp.write(check.Program(trees, Names(libraries)), name, includes)


def main(args):
    if args[:1] == ["--style"] and args[1:]:
        for path in args[1:]:
            text = Path(path).read_text()
            want = style.styled(path, text)

            if want != text:
                Path(path).write_text(want)

        return

    name, output, includes, libraries, files = None, None, [], [], []

    while args:
        arg = args.pop(0)

        if arg in ("--name", "--c", "--include", "-o") and args:
            value = args.pop(0)

            if arg == "--include":
                includes.append(value)
            elif arg == "--c":
                libraries.append(value)
            elif arg == "--name":
                name = value
            else:
                output = value
        elif arg.startswith("-"):
            raise SystemExit(__doc__)
        else:
            files.append(arg)

    if not name or not output or not files:
        raise SystemExit(__doc__)

    text = compiled(name, includes, files, libraries)
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    Path(output).write_text(text)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Error as error:
        sys.exit(str(error))
