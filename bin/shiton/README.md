# shiton

The compiler of Shiton, written in it: a program with a GC. The language is in
`LANGUAGE.md`, whose code is a program that tst/test_language.py runs;
`./build language` makes a page of it, by dev/page.py.

    shiton --style FILE.sk...
    shiton --check [--gc] [--flag NAME]... [--c NAMES.json]... FILE.sk...
    shiton --name NAME --gc [--flag NAME]... [--c NAMES.json]...
        -o OUT.wasm|OUT.go|OUT.py FILE.sk...
    shiton --name NAME [--flag NAME]... [--c NAMES.json]...
        [--exports NAMES.json] -o OUT.o FILE.sk...

`--style` writes a file in the one form a file has; `--check` says what is wrong
with a program, which is all of its files, and nothing when it is right. `-o`
makes one file of it, all there is to compile or to run:

- of wasm, of a program that ends its memory by hand, an object as clang makes one
  of a file of C: `wasm-ld` links it with libc and with any others. What the
  system has is made so;
- of wasm, of a program with a GC, a module as the kernel runs it: nothing of C's
  is in it, and nothing links it. What it has of C is what the kernel has itself,
  which `kernel.py` picks from what `c.py` wrote;
- of Go, `go build OUT.go`, of a program with a GC: what a machine that builds
  the system has;
- of Python, of a program with a GC: what there is where nothing is made yet.

What a program of wasm exports, `--exports` writes as what C has is written, for a
program that calls it. `-o OUT.ir` is what the wasm is made of, as text, for who
looks at it. `--flag` raises a flag, which a `when` asks for and the first line of
a file, `// sk:build`.

It makes itself, and Python and Go are all that takes:

    bin/sk/shiton.py, in Python  -> shiton.go
    shiton.go                    -> the first shiton, by Go
    the first shiton             -> shiton.go
    shiton.go                    -> shiton, by Go
    shiton                       -> shiton.go, the same bytes

What a compiler can do is of its own flags, as it is made: `to_go`, `to_python` and
`to_wasm` are the outputs it has, `style` is whether it looks at the style. The
compiler has all four, and nobody who has it can tell it to look at less. The
others are steps to it, and have what the next one takes:

- the one in `bin/sk` has `to_go` and `to_python`: Go where there is Go, and where
  there is nothing but Python, as in the system itself, a compiler as Python that
  has `to_wasm` (`boot/bin/tools.sh`). It has no style, which would be most of the
  time it takes: that is for the first shiton to look at;
- the first shiton has `to_go` and `style`.

Of memory they all look at everything: that takes next to nothing.

`bin/sk/shiton.py` is this compiler as it once made itself Python. It is to
compile what is here and nothing else, so it may be older than that; when the
compiler is to be written in what an older one does not know, that is put in the
compiler first, and then the compiler in `bin/sk`:

    ./build shiton_seed && cp .build/bin/shiton/seed/shiton.py bin/sk/shiton.py

One that has a single output is made so too, by `SHITON_SEEDS` in `build.py`.

- `source.sk` is the tokens of a file, and its errors; `flags.sk` is the flags, and
  the first line of a file.
- `tree.sk` is what a program says, as tagged unions; `parse.sk` makes these,
  and `walk.sk` goes through them.
- `style.sk` is the style.
- `types.sk` is the types there are, each made once: two are one type when they
  are one pointer. `numbers.sk` is what the compiler works out by itself.
- `names.sk` is what C has, of the files `c.py` writes: a name is read when a
  program says it.
- `typed.sk` is what a program does, with the type of every value: what is made
  of it is made of this. `program.sk` has all that is known of a program: its
  types, its globals and its functions, one of each types they are called with.
  `check.sk` is the values a function has, `calls.sk` is which function a call is
  of, `steps.sk` is its statements, `errors.sk` lowers `throws` to `Error<T>`.
- `out.sk` is what the outputs have in common. Each is a file that nothing else
  names but `main.sk`, in a `when`: what makes a piece of any of them of a value is
  one function of `typed.sk`, for whichever output it is given.
- `wasm.sk` is a checked program as wasm. The tree is made IR first: a
  function is blocks of what is done one after another, a value is made once, a
  pointer is no number, and what may end the program is one op. That is looked at
  (`verify`), and then written as wasm, with what the linker is to put in it.
  Before that each function is made anew while anything comes of it (`better`):
  small ones are put where they are called, what of the frame nobody else has is
  values and no memory, what is read again or is known is not read, and a check
  of what is so already is no more.
  What it calls by name, for the end of a program and for `new`, is
  `lib/sk/wasm.sk`.
- `go.sk` is one as Go, over `rt.go`. The GC is Go's. A function that yields, a
  `for` over it, and the end of an owner are functions that Go's `range` goes
  through. It is simple, and slower than it might be.
- `python.sk` is one as idiomatic Python, over `rt.py`, for bootstrapping:
  structs and unions are classes with their methods attached, `Vec` is `list`
  (`bytearray` for `Buffer`), `Map` is `dict`, `*Text` is `bytes`, and `throws`
  uses Python exceptions directly.
- `rt.go` and `rt.py` are the first part of each file that is made: runtime
  helpers and as much of C as a compiler asks for. `host.json` is that, as
  `c.py` writes such names: it is what C is where no `--c` says other, and no
  clang is asked for it. All three are in the compiler, by `embed`.

What stands beside it is Python: `c.py` has clang read the headers of a library,
and `kernel.py` picks what the kernel exports for GC programs.

`./build shiton` goes all the way, to what the machine runs; `shiton_again` is the
Go of it that it makes itself, `shiton_python` is the Python, and `shiton_seed` is
what there would be in `bin/sk` now.

`tst/test_sk.py` is what the language is: programs that are wrong, where and why,
the style, and what programs do. `tst/test_shiton.py` is that the compiler is one
as Python and as Go: they say the same, word for word, of all programs there are
here, of these with a word changed, and of files whose layout is spoiled; and they
make the same wasm.
