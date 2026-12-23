# shiton

The compiler of Shiton, written in it: a program with a GC. The language and the
compiler this one begins from are in `bin/sk` (`bin/sk/README.md`), which is
Python and stays as it is.

    shiton --style FILE.sk...
    shiton --check [--gc] [--c NAMES.json]... FILE.sk...
    shiton --name NAME --gc [--c NAMES.json]... -o OUT.go FILE.sk...
    shiton --name NAME --gc [--c NAMES.json]... -o OUT.py FILE.sk...

`--style` writes a file in the one form a file has; `--check` says what is wrong
with a program, which is all of its files, and nothing when it is right. `-o`
makes a program with a GC a file of Go, which is all there is to compile, `go
build OUT.go`, or of Python, which is all there is to run. One that ends its memory by hand, and one for the system, are
`bin/sk`'s to make, for now.

It makes itself, and Python and Go are all that takes:

    bin/sk, in Python      -> shiton.py
    shiton.py, in Python   -> shiton.go
    shiton.go              -> shiton, by Go
    shiton                 -> shiton.go, the same bytes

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
- `go.sk` is a checked program as Go, and `rt.go` is what that stands on, the
  first part of each file it makes: numbers that end the program when they do not fit, places, and as much of C as a
  compiler asks for. The GC is Go's. An error is a panic with the call it is for;
  a function that yields, a `for` over it, and the end of an owner are functions
  that Go's `range` goes through. It is simple, and slower than it might be: it
  is for the programs of the machine a system is built on.
- `python.sk` is a checked program as Python, over `rt.py`: the same that
  `bin/sk` makes, byte for byte. Python has no pointer to what is no thing, so a
  local one is to is in a box, and has none to several things.
- `host.json` is what the compiler has of C, as `bin/sk/c.py` writes such names:
  what `rt.go` and `rt.py` have. It is what C is where no `--c` says other, and
  no clang is asked for it. The three files are in the compiler, by `embed`.

`./build shiton` goes all the way, to what the machine runs; `shiton_python` and
`shiton_go` are the steps, and `shiton_again` is the Go of it that it makes
itself.

`tst/test_shiton.py` gives the same files to both compilers, all there are here
and many whose layout is spoiled: what they make of one is the same. So with
programs: all there are here, these with a word changed, and those of
`tst/test_sk.py`, each wrong in its own way. What the two say is the same, word
for word. This one is run as Python and as Go, the Go it makes of itself is the
same both ways, and `tst/sk/gc.sk` does by way of it what it does by way of C++.
