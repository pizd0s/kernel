# shiton

The compiler of Shiton, written in it. The language is in `LANGUAGE.md`, whose
code is a program that `tst/test_language.py` runs; `./build language` makes a
page of it, by `dev/page.py`.

    shiton cc -o OUT.wasm|OUT.go|OUT.py|OUT.ir [--name NAME]
        [--flag NAME]... [--c NAMES.json]... FILE.sk|LIB.a...
    shiton ar -o OUT.a [--c NAMES.json]... FILE...
    shiton ar -t LIB.a
    shiton check [--flag NAME]... [--c NAMES.json]... FILE.sk|LIB.a...
    shiton fmt FILE.sk...

`fmt` writes files in the one form a file has; `check` says what is wrong with
a program, and nothing when it is right; `ar` packs `.sk` sources (checking
their style), embedded assets, and optional `--c` C-ABI manifests into a `.a`
archive (`SKAR` format: header + index + raw bytes, with no preprocessing, so a
single `.a` works across all `// sk:build` targets); `cc` compiles `.sk`
sources and `.a` libraries into one standalone file (defaulting `--name` to the
output basename):

- of wasm, a module as the kernel runs it (`bin/vm/gc.go`): what it has of C
  is what the kernel and `libc.wasm` export, which `lib/c/kernel.py` picks from
  what `c.py` wrote and packs into `libkernel.a`;
- of Go, `go build OUT.go`: what a machine that builds the system has;
- of Python: what there is where nothing is made yet.

`-o OUT.ir` is what the wasm is made of, as text, for who looks at it. `--flag`
raises a flag, which a `when` asks for and the first line of a file,
`// sk:build`.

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

- `archive.sk` reads and writes `.a` (`SKAR`) source/asset/C-names archives for
  `shiton ar` and `shiton cc`.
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
  of it is made of this. `intrinsics.sk` defines the explicit `@intrinsic("id")`
  contract between the compiler and `lib/sk` (both compiler-implemented
  intrinsics and library hooks). `program.sk` has all that is known of a
  program: its types, its globals and its functions, one of each types they are
  called with. `check.sk` is the values a function has, `calls.sk` is which
  function a call is of, `steps.sk` is its statements, `errors.sk` lowers
  `throws` to the `@intrinsic("error")` type.
- `out.sk` is what the outputs have in common. Each is a file that nothing else
  names but `main.sk`, in a `when`: what makes a piece of any of them of a value is
  one function of `typed.sk`, for whichever output it is given.
- `escape.sk` is interprocedural escape analysis for wasm: it determines which
  locals, parameters, slices, and closure environments outlive their stack frame
  or loop iteration and must be heap-allocated via `newKept`.
- `wasm.sk` is a checked program as wasm. The tree is made IR first: a
  function is blocks of what is done one after another, a value is made once, a
  pointer is no number, and what may end the program is one op. That is looked at
  (`verify`), and then written as a standalone wasm module.
  Before that each function is made anew while anything comes of it (`better`):
  small ones are put where they are called, what of the frame nobody else has is
  values and no memory, what is read again or is known is not read, and a check
  of what is so already is no more.
  What it calls in the library, for traps, GC, and startup, is bound via
  `@intrinsic("...")` in `lib/sk/wasm.sk`, `lib/sk/gc_kernel.sk`, and
  `lib/sk/os_kernel.sk`.
- `go.sk` is one as Go, over `rt.go`. The GC is Go's. A function that yields and
  a `for` over it use Go's `range`-over-func, and `defer` lowers directly to
  block-scoped cleanup. It is simple, and slower than it might be.
- `python.sk` is one as idiomatic Python, over `rt.py`, for bootstrapping:
  structs and unions are classes with their methods attached, `Vec` is `list`
  (`bytearray` for `Buffer`), `Map` is `dict`, `Str` is `bytes`, and `throws`
  uses Python exceptions directly.
- `rt.go` and `rt.py` are the first part of each file that is made: runtime
  helpers and as much of C as a compiler asks for. `host.json` is that, as
  `c.py` writes such names: it is what C is where no `--c` says other, and no
  clang is asked for it. All three are in the compiler, by `embed`.

What stands beside it is `c.py` (which has clang read the headers of a C
library into a `names.json`), while `lib/c/kernel.py` picks what the kernel and
`libc.wasm` export into `kernel.json` / `libkernel.a`.

`./build shiton` goes all the way, to what the machine runs; `shiton_again` is the
Go of it that it makes itself, `shiton_python` is the Python, and `shiton_seed` is
what there would be in `bin/sk` now.

`tst/test_sk.py` is what the language is: programs that are wrong, where and why,
the style, and what programs do. `tst/test_shiton.py` is that the compiler is one
as Python and as Go: they say the same, word for word, of all programs there are
here, of these with a word changed, and of files whose layout is spoiled; and they
make the same wasm.
