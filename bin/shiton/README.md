# shiton

The compiler of Shiton, written in it: a program with a GC. The language and the
compiler this one begins from are in `bin/sk` (`bin/sk/README.md`), which is
Python and stays as it is.

    shiton --style FILE.sk...
    shiton --check [--gc] [--c NAMES.json]... FILE.sk...

It has the front of a compiler. `--style` writes a file in the one form a file
has; `--check` says what is wrong with a program, which is all of its files, and
nothing when it is right. What is made of a program is to come, and `bin/sk` has
that.

- `source.sk` is the tokens of a file, and its errors.
- `tree.tu` is what a program says, as unions; `parse.sk` makes these, and
  `walk.sk` goes through them.
- `style.sk` is the style.
- `types.sk` is the types there are, each made once: two are one type when they
  are one pointer. `numbers.sk` is what the compiler works out by itself.
- `names.sk` is what C has, of the files `bin/sk/c.py` writes: a name is read
  when a program says it.
- `typed.tu` is what a program does, with the type of every value: what is made
  of it is made of this. `program.sk` has all that is known of a program: its
  types, its globals and its functions, one of each types they are called with.
  `check.sk` is the values a function has, `calls.sk` is which function a call is
  of, `steps.sk` is its statements.
- `host.json` is what the compiler has of C, as `bin/sk/c.py` writes such names:
  no more than `bin/sk/rt.py` has. No clang is asked for it.

`./build shiton` makes it Python, `shiton.py`, which `python3` runs.
`tst/test_shiton.py` gives the same files to both compilers, all there are here
and many whose layout is spoiled: what they make of one is the same. So with
programs: all there are here, these with a word changed, and those of
`tst/test_sk.py`, each wrong in its own way. What the two say is the same, word
for word.
