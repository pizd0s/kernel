# .sk

The language of the system's services, and its compiler. It comes of pg83/str's
`.sk`, without what that has for string kernels: no vectors, masks or
instruction sets. The compiler is Python; what it makes is C++ over `rt.h`,
which clang compiles for wasm32.

    sk.py --name NAME [--include HEADER]... -o OUT.cpp FILE.sk...
    sk.py --style FILE.sk...

A program is its files and `core.sk`, compiled together: there are no modules
and no libraries, a library is files too, and a name is of one thing in all of
them, but for functions. `bin/tools/tmpfs.sk` is a program of it,
`bin/tools/lib.sk` what C++ has for it.

## What there is

```
struct Entry:
    node: Ref<Node>
    text: Buffer
    hash: u32

fn place(dir: *mut Node, name: []u8, n: *mut Node):
    e = new Entry:              // on the heap, zeros but for what is said
        node = ref(n)
        hash = NameKey(dir, name).hash()

    e.text.append(name)

fn open(dir: *Node, name: []u8) throws -> u64:
    checkName(name)             // throws, and so does this then

    entry = dir.lookup(name) else:
        throw ENOENT

    if parent = entry.node.get():
        return parent.ino

    return 0
```

- **Calls.** `x.f(a)` is `f(x, a)`: of `x` as it is, else of where it is or of
  what it points to. A function is chosen by the types of all its arguments; of
  those that take them it is the one that takes the least, and when there is
  none such the call is an error. No number is made of another type for a call.
- **Generics.** A capital letter in a function's types is any type; a struct
  says its letters, `struct Table<T>`, and so does a name of a type,
  `type Iter<T> = ...`.
- **Values.** Everything begins as zeros. `x = T:` and `return T:` say some
  parts of a value under it. `T(a, b)` makes one, see below.
- **What may be none** is a `?T`, of any `T`, which is a `T` only after
  `if p = x:` or `p = x else:`.
- **What nobody reads** is an error, but for `_`: `_ = Guard(x)` is there to
  the end of its block and destroyed then, as any local, and there may be many.
- **Changes.** In `x += f()`, `x` is read after `f()`.
- **Errors.** `throws` is in a function's type; a call of one that throws
  passes the error on, or has an `else:` or an `else e:`, which leaves when a
  value is needed. In a function that does not throw it must have one.
- **`tail f(x)`** is the last call, which may have no pointer to a local. It is
  not promised to be a jump yet: bin/aot has no instruction for that.
- **`block name:`** and `break name` leave any number of loops; headers go on
  in a row, `for i in 0..n if a[i]:`, and then have no else.

## What a for goes through

```
// A directory's entries after a position.
fn entries(n: *Node, after: u64) -> *Entry:
    for i in firstAfter(&n.order, after)..n.order.size():
        if e = n.order[i].entry.get():
            yield e

for e in n.entries(0) if e.hash == hash:
    return e

sizes = Vec(e.name().count for e in n.entries(0) if e.pos > 2)
total = sum(e.name().count for e in n.entries(0))
```

- A function that has a `yield` is what a `for` goes through; `-> T` is of each
  thing it yields. It is no function apart as it runs: the body of the `for` is
  where the `yield` is, and costs as much. A `return`, a `throw` and a `break`
  in the body end it too, and what it owns. It may go through itself. One that
  `throws` passes the error to who has the `for`.
- `for x in low..high` is of numbers. `for x in s` of anything else is of what
  `s.each()` yields, as `s[i]` is `s.at(i)`: `core.sk` has one of a slice and
  of a `Vec`, which give copies of as many items as there were at the start.
  `for a, b in` takes a value of several apart.
- `f(x) for x in s if test`, of any number of headers, is a value: in brackets,
  or as all that a call is given. So is the call of a function that yields.
  Nothing runs until a `for` goes through it, and each `for` begins anew.
- Its type is `core.sk`'s `Iter<T>`, a function that gives what it is given one
  thing after another, until that says it is enough:

```
type Iter<T> = fn(put: fn(x: T) -> bool)

fn sum(items: Iter<u32>) -> u32:
    n: u32 = 0

    for x in items:
        n += x

    return n
```

- An error of `f(x)` is of where `f(x)` is written, and is thrown there: who
  goes through it ends, with what it owns, and need not say that it throws. An
  `else` of the call takes the call's own error, not that one.
- `iter(next)` is of what `next() -> ?T` gives until it gives none.

## What is made

```
fn construct(v: *mut Vec<T>, items: Iter<T>):
    for x in items:
        v.pushBack(x)

v = Vec(x for x in items)       // v: Vec<T>, and construct(&v, ...)
n = new Node(Dir, header)       // on the heap, and construct(n, ...)
```

- `T(a, b)` is a `T` of zeros and then `construct(&x, a, b)`, one of the
  functions of that name by the types of all it takes. The letters of a `T` are
  said by what it is given.
- One of all the fields is there without being written, but for a `T` that is
  extern; a `construct` that takes the same is in its place.
- One that `throws` makes nothing: what was half made is destroyed, as zeros
  are whole.
- `x: T` calls nothing, and nothing is made of another type unsaid.

## Numbers

A number goes where every number of its type has a place, and else is said:
`u32(x)` is `x`, or the end of the program; `wrap<u32>(x)` its low bits.
`+`, `-` and `*` that do not fit, a division by 0 and a shift by the width end
the program; `wrapAdd`, `wrapSub` and `wrapMul` go around. An `i32` and a `u32`
do not meet in one operator. `usize` is `u32`. Operators bind as in Python:
`flags & mask == 0` is of `flags & mask`.

## Memory

- A `*T`, a `[]T`, a `cstr` and what holds one are short: a parameter's or a
  local's. They are in no global, in nothing `new` makes and in no `Vec`, and
  none is put behind another pointer. One to a local does not leave its block.
- What is kept is an owner, as a `Vec`, or a `Ref<T>` of what `new` made, whose
  `get()` is none once it was deleted. A type that `new` makes has no values
  elsewhere.
- What goes through what is of a call, `x + n for x in s` or a call of what
  yields, is short as a pointer to that is: it is given to functions, and
  returned and kept by none. A function of a name is kept anywhere.
- A type is an owner when it has a `fn destroy(x: *mut T)`, or something in it
  does. It is destroyed where its name ends, or when another is put in its
  place; it is not copied: `take(&x)` leaves zeros, `swap(&a, &b)` changes two.
  What it may call as it ends does not throw.
- What was let go of is memory again only after what is being handled, when the
  loop of `serve` drains: until then a pointer to it reads what was there.
- An index and a part of a slice are checked.

`extern` is where this ends: what C++ says it is, is so. The types of what is
extern are compared with C++'s in the build, and no more than the types.

## Style

A file has one form, which `--style` writes; a file that is not in it does not
compile. Lines are of 80 characters at most: a longer one goes on in brackets,
an item a line, a comment above what it is of. Fields, members and the parts of
a value stand in columns by gofmt's rules. Two empty lines are around a
function, one around a block in it.
