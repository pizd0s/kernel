#!/usr/bin/env python3
"""The compiler of Shiton a compiler written in it begins from. A program is its
files, compiled together: there are no modules, and a library is files too,
lib/sk or what a program has in its place. What it makes is C++; of a program
with a GC it is Python too, which --run runs at once, with what is after a --.

    sk.py --name NAME [--gc] [--c NAMES.json]... [--exports NAMES.json] -o OUT.cpp FILE.sk...
    sk.py --name NAME --gc [--c NAMES.json]... -o OUT.py FILE.sk...
    sk.py --name NAME --gc [--c NAMES.json]... --run FILE.sk... [-- ARG...]
    sk.py --style FILE.sk...

What bin/sk/c.py wrote of the headers of a library is a --c: all of these are
the c. of a program. What a program exports, --exports writes so for another,
which it is C's to. A file that is not in the style is an error; --style writes
it in it. --gc is a program whose memory nobody ends by hand.
"""
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True

import check  # noqa: E402
import cpp  # noqa: E402
import python  # noqa: E402
import style  # noqa: E402
from names import Names, exported  # noqa: E402
from source import Error  # noqa: E402
from syntax import Parser  # noqa: E402


def checked(files, libraries=(), gc=False):
    trees = []

    for path in files:
        text = Path(path).read_text()
        style.check(str(path), text)
        trees.append(Parser(str(path), text).file())

    return check.Program(trees, Names(libraries), gc)


def main(args):
    if args[:1] == ["--style"] and args[1:]:
        for path in args[1:]:
            text = Path(path).read_text()
            want = style.styled(path, text)

            if want != text:
                Path(path).write_text(want)

        return

    name, output, exports, gc, run, libraries, files = None, None, None, False, False, [], []

    while args and args[0] != "--":
        arg = args.pop(0)

        if arg in ("--name", "--c", "--exports", "-o") and args:
            value = args.pop(0)

            if arg == "--c":
                libraries.append(value)
            elif arg == "--name":
                name = value
            elif arg == "--exports":
                exports = value
            else:
                output = value
        elif arg == "--gc":
            gc = True
        elif arg == "--run":
            run = True
        elif arg.startswith("-"):
            raise SystemExit(__doc__)
        else:
            files.append(arg)

    of_python = run or output and output.endswith(".py")

    if not name or bool(output) == run or not files or args and not run or of_python and (not gc or exports):
        raise SystemExit(__doc__)

    program = checked(files, libraries, gc)
    text = (python if of_python else cpp).write(program, name)

    if run:
        sys.argv = [name, *args[1:]]
        exec(compile(text, name + ".py", "exec"), {"__name__": "__main__"})

    Path(output).parent.mkdir(parents=True, exist_ok=True)
    Path(output).write_text(text)

    if exports:
        Path(exports).write_text(json.dumps(exported(program), indent=1) + "\n")


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Error as error:
        sys.exit(str(error))
