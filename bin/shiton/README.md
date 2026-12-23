# shiton

The compiler of Shiton, written in it: a program with a GC. The language is in
`LANGUAGE.md`.

    shiton --style FILE.sk...
    shiton --check [--gc] [--c NAMES.json]... FILE.sk...
    shiton --name NAME --gc [--c NAMES.json]... -o OUT.go FILE.sk...
    shiton --name NAME --gc [--c NAMES.json]... -o OUT.py FILE.sk...
    shiton --name NAME [--gc] [--c NAMES.json]... [--exports NAMES.json]
        -o OUT.cpp FILE.sk...

`--style` writes a file in the one form a file has; `--check` says what is wrong
with a program, which is all of its files, and nothing when it is right. `-o`
makes one file of it, all there is to compile or to run:

- of C++, which clang compiles for wasm32: what the system has is made so;
- of Go, `go build OUT.go`, of a program with a GC: what a machine that builds
  the system has;
- of Python, of a program with a GC: what there is where nothing is made yet.

What a program of C++ exports, `--exports` writes as what C has is written, for a
program that calls it.

It makes itself, and Python and Go are all that takes:

    bin/sk/shiton.py, in Python  -> shiton.go
    shiton.go                    -> the first shiton, by Go
    the first shiton             -> shiton.go
    shiton.go                    -> shiton, by Go
    shiton                       -> shiton.go, the same bytes

The first step is told `--unstyled`: its files may be in no style, which would be
most of the time it takes, and the first shiton looks at that. Of memory it looks
at everything, as they all do: that takes next to nothing.

`bin/sk/shiton.py` is this compiler as it once made itself Python. It is to
compile what is here and nothing else, so it may be older than that; when the
compiler is to be written in what an older one does not know, that is put in the
compiler first, and then the compiler in `bin/sk`:

    ./build shiton_python && cp .build/bin/shiton/shiton.py bin/sk/shiton.py

- `source.sk` is the tokens of a file, and its errors.
- `tree.tu` is what a program says, as unions; `parse.sk` makes these, and
  `walk.sk` goes through them.
- `style.sk` is the style.
- `types.sk` is the types there are, each made once: two are one type when they
  are one pointer. `numbers.sk` is what the compiler works out by itself.
- `names.sk` is what C has, of the files `c.py` writes: a name is read when a
  program says it.
- `typed.tu` is what a program does, with the type of every value: what is made
  of it is made of this. `program.sk` has all that is known of a program: its
  types, its globals and its functions, one of each types they are called with.
  `check.sk` is the values a function has, `calls.sk` is which function a call is
  of, `steps.sk` is its statements.
- `cpp.sk` is a checked program as C++, over `rt.h`. It declares by itself what a
  program has of C, and looks at where the fields of C's structs are. A function
  made in a call is a lambda; an error of one goes by way of who calls it.
- `go.sk` is one as Go, over `rt.go`. The GC is Go's. An error is a panic with
  the call it is for; a function that yields, a `for` over it, and the end of an
  owner are functions that Go's `range` goes through. It is simple, and slower
  than it might be.
- `python.sk` is one as Python, over `rt.py`. Python has no pointer to what is no
  thing, so a local one is to is in a box, and has none to several things.
- `rt.h`, `rt.go` and `rt.py` are the first part of each file that is made:
  numbers that end the program when they do not fit, places, and, of the last
  two, as much of C as a compiler asks for. `host.json` is that, as `c.py` writes
  such names: it is what C is where no `--c` says other, and no clang is asked
  for it. All four are in the compiler, by `embed`.

What stands beside it is Python: `c.py` has clang read the headers of a library,
and `unions.py` writes the unions of a `.tu` as `.sk`.

`./build shiton` goes all the way, to what the machine runs; `shiton_again` is the
Go of it that it makes itself, and `shiton_python` is the Python.

`tst/test_sk.py` is what the language is: programs that are wrong, where and why,
the style, and what programs do. `tst/test_shiton.py` is that the compiler is one
as Python and as Go: they say the same, word for word, of all programs there are
here, of these with a word changed, and of files whose layout is spoiled.
