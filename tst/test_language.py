#!/usr/bin/env python3
"""The text on the language, bin/shiton/LANGUAGE.md, is a program: what its
pieces of code say to be so is so, with the memory by hand and with a GC; what
it says not to compile does not, in the words it gives; and each function there
is called. The page made of it has an end for each tag.

    test_language.py <vm> <rootfs> <by hand> <with a GC> <shiton> <names.json of libc>
"""
import re
import subprocess
import sys
import tempfile
from html.parser import HTMLParser
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dev"))

import page  # noqa: E402
import system  # noqa: E402


class Tags(HTMLParser):
    def __init__(self):
        super().__init__()
        self.open = []

    def handle_starttag(self, tag, _):
        if tag != "meta":
            self.open.append(tag)

    def handle_endtag(self, tag):
        assert self.open and self.open.pop() == tag, (tag, self.open, self.getpos())


def rejected(shiton, names, codes):
    """What of the wrong is right, or is wrong for another reason."""
    library = [str(path) for path in sorted((ROOT / "lib" / "sk").glob("*.sk"))]

    with tempfile.TemporaryDirectory() as where:
        right, wrong = Path(where, "right.sk"), Path(where, "wrong.sk")
        right.write_text("\n\n".join(code for word, code in codes if word in ("", "hand")))

        for word, code in codes:
            if word != "wrong":
                continue

            wrong.write_text(code)
            got = subprocess.run([shiton, "--check", "--c", names, *library, str(right), str(wrong)], stdin=subprocess.DEVNULL, capture_output=True, text=True)
            said, want = got.stdout + got.stderr, code.splitlines()[0].removeprefix("// ")

            if not got.returncode or "wrong.sk:" not in said or want not in said:
                yield "---\n%s  says, with status %d: %s" % (code, got.returncode, said)


def uncalled(code):
    """The functions that nobody names but where they are; a value's end is
    called by no name."""
    for name in dict.fromkeys(re.findall(r"(?m)^fn (\w+)", code)):
        if name != "destroy" and len(re.findall(r"\b%s\b" % name, code)) == len(re.findall(r"(?m)^fn %s\b" % name, code)):
            yield "nobody calls " + name


def main():
    if len(sys.argv) != 7:
        raise SystemExit(__doc__)

    vm, rootfs, by_hand, with_gc, shiton, names = sys.argv[1:]
    text = (ROOT / "bin" / "shiton" / "LANGUAGE.md").read_text()
    codes = [(word, code) for language, word, code in page.codes(text) if language == "sk"]
    failed = [*rejected(shiton, names, codes), *uncalled("".join(code for word, code in codes if word not in ("wrong", "library")))]

    for name, (status, out, err) in zip(("by hand", "with a GC"), system.run(vm, rootfs, [("language", Path(path).read_bytes(), [], b"") for path in (by_hand, with_gc)])):
        if status or out or err:
            failed.append("%s: status %d: %s" % (name, status, (out + err).decode(errors="replace")))

    tags = Tags()
    tags.feed(page.page(text))
    failed += ["no end of " + tag for tag in tags.open]
    print("\n".join(failed), end="\n" * bool(failed))
    print("the text on the language: %d pieces of code: %s" % (len(codes), "%d failed" % len(failed) if failed else "OK"))
    sys.exit(bool(failed))


if __name__ == "__main__":
    main()
