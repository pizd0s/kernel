# shiton

The compiler of Shiton, written in it: a program with a GC. The language and the
compiler this one begins from are in `bin/sk` (`bin/sk/README.md`), which is
Python and stays as it is.

    shiton --style FILE.sk...

It has the front of a compiler: it reads a file, and writes it in the one form a
file has. The types of a program, and what is made of one, are to come, and
`bin/sk` has these.

- `source.sk` is the tokens of a file, and its errors.
- `tree.tu` is what a program says, as unions; `parse.sk` makes these.
- `style.sk` is the style.
- `host.json` is what the compiler has of C, as `bin/sk/c.py` writes such names:
  no more than `bin/sk/rt.py` has. No clang is asked for it.

`./build shiton` makes it Python, `shiton.py`, which `python3` runs.
`tst/test_shiton.py` gives the same files to both compilers, all there are here
and many whose layout is spoiled: what they make of one is the same, and so is
what they say of one that is wrong.
