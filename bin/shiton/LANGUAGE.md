# Shiton

The language of the system's services and of its own compiler, in files `.sk`. It
comes of pg83/str's `.sk`, without what that has for string kernels: no vectors,
masks or instruction sets. What makes a program of it is in `README.md`.

A program is its files, compiled together: there are no modules and no
libraries, a library is files too, and a name is of one thing in all of them,
but for functions. The compiler adds none: `lib/sk`, all of its files, is given to
it like the others, and a program may have its own in its place (below, what the
compiler asks of it). `bin/tools/tmpfs.sk`, `erofs.sk`
and `devices.sk` are programs of it, `lib/protocol/sk` is what a service is made
of.

A program ends its memory by hand, as below; or, with `--gc`, nobody does (With a
GC). The library is the same: of `memory.sk` and `gc.sk` one is in the program,
and its `Vec` and its `Map` are over either.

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
        throw c.ENOENT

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
  parts of a value under it. `T(a, b)` makes one, see below. There are no zeros
  of a `*T`, a `cstr`, a function and what has one in it: a place of these is
  given its value, or is a `?*T`.
- **What may be none** is a `?T`, of any `T`, which is a `T` only after
  `if p = x:` or `p = x else:`.
- **What nobody reads** is an error, but for `_`: `_ = Guard(x)` is there to
  the end of its block and destroyed then, as any local, and there may be many.
- **Changes.** In `x += f()`, `x` is read after `f()`.
- **Errors.** `throws` is in a function's type; a call of one that throws
  passes the error on, or has an `else:` or an `else e:`, which leaves when a
  value is needed: `x = f() else e:`, `a, b = f() else:`. In a function that
  does not throw it must have one.
- **`tail f(x)`** is the last call, which may have no pointer to a local. It is
  not promised to be a jump yet: bin/aot has no instruction for that.
- **`block name:`** and `break name` leave any number of loops. A loop has no
  `break` and no `continue` of its own: `block done for x in s:` is left, and
  `for x in s block next:` goes on with the next one.
- **`do:`** has its `while c` under it, as deep as it is, and is done once at
  least.
- **`step i += 1, at = at.up(), line.next():`** is a block, and what is done once
  its end is come to: what leaves it does none of that. So `while i < n step i
  += 1:` is of each turn, `for x in s if x > 2 step n += 1:` of those that are
  more, and `step i += 1 block next:` of those a `break next` ended too.
- **`@name`** on a line above a function is what is said of it:
  `@export_c(main)` is the name C has it by, `@inline` puts it in all who call
  it, and `@cold` keeps it out of them, as what is done seldom, `Vec`'s `grow`.
  One `-> never` is cold without a word.
- **`embed("rt.go")`** is the bytes of a file, a `[]u8` that the program has in
  it. The file is looked for from where the one that says it is.

## A block that gives a value

What is chosen by branches is a value, and not a variable each of them changes:

```
bits = p.mode >> block if h.uid == p.uid:
    break 6
else if h.gid == p.gid:
    break 3
else:
    break 0

next: ?u32 = block:
    for i in order if i > last:
        break i

    break null

word = block found for line in lines:
    for word in line.words() if word.is(name):
        break found word

    ...
```

- `break x` gives it, in each of the block's ways: one that does not leaves, by
  a `return`, a `throw` or a break of another block. With a name it is `break
  name x`; in a block of none, `break x` is of the nearest of those.
- It is the last of what something is given: of a name, a field, a place, as `x
  = a + block if ...`, `x += block ...`. What leaves has none: each way of a
  block may `return` by itself. There is none in brackets.
- One that goes on with an `if` has the `else` of that, in the column of its
  line.
- Its type is that of its place, when that has one, `x: ?u32 = block`; else the
  one of its breaks that takes the others: of `n` and `null`, where `n` is a
  `*T`, it is a `?*T`. Numbers alone take the type of what they are given to or
  are with, `a + block`, as one number does; so do those of a `select(c, 1, 2)`.
- What is made in it ends in it: a pointer to that is not given, and an owner is
  given by `take(&x)`.

## A block of one thing

What is alone under a header may go on from it, on its line and with no `:`
between them. These are the same three times:

```
_ = Defer:
    fn():
        unlock(m)

_ = Defer fn():
    unlock(m)

_ = Defer fn() unlock(m)
```

And so with every header:

```
for i in 0..n if entry = slots[i].get():
    entry.drop()

size = given() else size = 16
if count block _ size = count * 2
```

- After a header that is over by itself, `else`, `else e`, `loop`, `do`, `block
  name`, `fn(...)` and `fn(...) -> T`, any thing goes on; after another, one
  that begins with a word of its own: `if`, `when`, `for`, `while`, `until`, `loop`,
  `do`, `block`, `return`, `throw`, `break`, `yield`, `tail`. For all the others
  there is `block _`, a block nobody leaves by its name.
- What is under a call is the last it is given, one a line; a `fn` or a `new`
  that is alone there goes on from it: `run(a) fn(): ...`. The fields of a value
  do not.
- An `else` on a line of its own is of what stands in its column: there is none
  after an `if` that went on from something else, but an `else if` and `x =
  block if`.
- What leaves, `return`, `yield`, `throw`, `break` and `tail`, has a line of its
  own, where it is seen, and `--style` puts it there:

  ```
  entry = dir.lookup(name) else:
      throw c.ENOENT
  ```

  There are two reasons for another: a function that is all on one line, `fn
  isRoot(n: *Node) -> bool return n.ino == 1` or `fn(a, b) return a < b`; and
  brackets, where no block can be.
- `--style` leaves all the rest as it is written while it fits on the line; what
  does not goes back under its header, the last of the line first.

## A function of no name

```
v.sort fn(a, b) return a.hash < b.hash

why = tried fn(n):
    if n > 4:
        throw EINVAL

    return n
```

- Its place says its types; where that does not, it does: `fn(a: u32) -> u32`.
  A result nobody says is that of its first `return`.
- `return` is its own. It goes through the locals of where it is made, as they
  are when it runs, and may change them.
- One that does go through something of a call is as short as a pointer to
  that; one that does not is as good as one of a name, and is kept anywhere.
  What it is given is there for its call.
- An error in it is its own when its type `throws`. Else it is thrown where it
  is made, as one in `f(x) for x in s` is.
- It has no `yield`, no `tail`, and no `break` out of it. In brackets it has no
  block under it. C is given no such function but one that may be kept.
- `_ = Defer fn() ...` is done as its block ends, however it does.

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
- What it yields may be a pointer to a local of its own, which is there until
  the body ends: what a `for` over it is given is then kept no longer than that,
  as in `lib/protocol/sk/service.sk`:

  ```
  for call in service.calls():    // calls() has the Call, and ends it after
      call.answered() else e call.fail(e)
  ```
- `for x in low..high` is of numbers. `for x in s` of anything else is of what
  `s.each()` yields, as `s[i]` is `s.at(i)`: `lib/sk` has one of a slice and
  of a `Vec`, which give copies of as many items as there were at the start.
  `for a, b in` takes a value of several apart.
- `f(x) for x in s if test`, of any number of headers, is a value: in brackets,
  or as all that a call is given. So is the call of a function that yields.
  Nothing runs until a `for` goes through it, and each `for` begins anew.
- Its type is `Iter<T>`, a function that gives what it is given one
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

## What the compiler chooses

```
fn put(to: *mut Buffer, x: T):
    when T == cstr:
        to.append(x)
    else when sizeof(T) == 1:
        to.pushBack(x)
    else:
        to.append(digits(x).all())

fn now() -> u64:
    when sk.wasm:
        return monotonic()

    return 0
```

- A `when` is an `if` the compiler answers, as it makes the program: one way of
  it is there. Of a function of any type it is answered for each type. It is a
  block as an `if` is: `else when`, `x = block when ..`, `when sk.gc if n > 2:`.
- **It asks** what the compiler knows: a flag, `sk.gc`, a `const`, the size of a
  number's type, and whether two types, each by its name, are one, `T == u8`;
  with `and`, `or`, `not`, of which it looks at what still decides. Anything else
  is an error. A flag is a `bool`, known as `true` is, and an `if` may ask for it
  too: both of its ways are there then.
- **A way not taken** is in the language and in the style, and that is all: what
  its names are nobody looks at, nor of which types. What is read there is read,
  and a block that is left there is left, so a program is right or wrong by what
  it says, and not by who left what unread.
- What is after a `when` that leaves is its other way.

`// sk:build gc and not wasm`, the first line of a file, says of which programs it
is: of `and`, `or`, `not`, brackets and flags, which have no `sk.` there. The
others are made as if it was not given; it is to be in the language and in the
style all the same. Around a function there is no `when`: two that are of
different programs are in two files, or it is one, with a `when` in it.

A flag is there or not. The compiler raises `gc`, by `--gc`; `go`, `python` or
`wasm`, by what it makes, and `--check` makes nothing, so none of the three is
there; and `host`, when no `--c` says what C has, and it is the little that a
compiler asks for. The others are raised by who calls it, `--flag NAME`, and are to be asked
for by some file. One that is asked for and not raised is not there: that is no
error.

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
- One of all the fields is there without being written; a `construct` that takes
  the same is in its place.
- One that `throws` makes nothing: what was half made is destroyed, as zeros
  are whole.
- One of a `T` that has a `*T` says it first, `x.at = p`, before there is
  anything else done with `x`.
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
  A `const` may have a `cstr`, or what an `embed` gives: these are the program's.
- What is kept is an owner, as a `Vec`, or a `Ref<T>` of what `new` made, whose
  `get()` is none once it was deleted. A type that `new` makes has no values
  elsewhere, so a pointer to it is to no local, and may be returned by who was
  given pointers to some.
- What goes through what is of a call, `x + n for x in s` or a call of what
  yields, is short as a pointer to that is: it is given to functions, and
  returned and kept by none. A function of a name is kept anywhere.
- A type is an owner when it has a `fn destroy(x: *mut T)`, or something in it
  does. It is destroyed where its name ends, or when another is put in its
  place; it is not copied: `take(&x)` leaves zeros, `swap(&a, &b)` changes two.
  What it may call as it ends does not throw.
- What was let go of is memory again only after a `drain()`: until then a
  pointer to it reads what was there. The loop of a program calls it where it
  has none, as `calls()` of `lib/protocol/sk` does after each call.
- An index and a part of a slice are checked.

This ends at four things, which are as right as who says them:

- `cast<*mut T>(p)` is a pointer as one to a `T`, or a number as where one is;
  `cast<usize>(p)` is that number.
- `slice(p, count)` is the items from where a pointer is to; `s.items` is that
  pointer of a slice, `?*T`, and of an array, `*T`.
- A call of C's, below.
- `drain()`: a pointer to what `new` made, taken before a `for` over `calls()`
  and used in it, may be to another's memory by then. A `Ref` is none then.

What has things by where they are keeps that as a number, the `Array<T>` of
`memory.sk` that a `Vec<T>` is over:

```
struct Array<T>:
    memory: usize // where they are
    count:  usize

fn all(a: *Array<T>) -> []T return slice(cast<?*T>(a.memory), a.count)
```

A `T` that no field says is one it has so. It is then no pointer and no owner:
nobody would see that the one is kept and the other never destroyed. What such a
struct knows, and one that has an `Array` in it, is read by all and changed only
by the functions of its file.

## With a GC

`--gc` is a program for which one rule of these is another: a pointer to what
`new` makes is not short. It is to all of a thing, as there are no values of such
a type, and is a value as a number is: in a field, in a `Vec`, in a global,
returned. What nobody has is no more.

```
struct Node:
    name: *Text
    next: ?*Node
    of:   Vec<*Node>
    all:  Map<*Text, *Node>

var first: ?*Node
```

- All other pointers are as they were: a `*u32` to a field, a `[]T`, a `&v[i]`
  are a parameter's or a local's. So there is none into the middle of anything
  but from a call that runs, and what is kept may be moved.
- `new` says a struct by its name, anywhere in the program: of those is the rule.
- Nothing is called as a thing is no more. What has a `destroy` is a local's, and
  ends with its block as ever; it is in nothing `new` makes and in no `Vec`.
- A `Vec` is not copied here either: `take(&v)`, `swap(&a, &b)`. There may be one
  of `Vec`s, `v.added()` is where one more is.
- There is no `cast` of such a pointer, to a number or to another, and C is given
  none as a `*void`: it is elsewhere later. C may be given `v.all().items`, for
  its call.
- There is no `delete`, no `drain` and no `Ref`.

`lib/sk` has a `Text` then, whose `*Text` is a string. Its `Map<K, V>` is of keys
that have a `hash(key)` and are `same(key, another)`; one goes through a map in
the order its keys came.

The collector of the wasm is in the kernel, `bin/vm/gc.go`. Most of what a
program makes is soon needed by nobody, so mostly only what was made since the
last collection is looked at: what lives of it is put after what there was, one
thing after another. The program notes which 4 KB of its memory it put a pointer
in, and of what is old only these are looked at.

When there is twice as much as lived the last time, all of it is collected, and
that is a move of the program: what lives is copied where it is next, and the
place it was in is free whole. It costs as much as what lives. So there are no
holes, however long a program runs, and it has no more memory after that than it
is to need soon. The code of such a program looks at each address anew after a
call, for there may be less than there was: `aot --shrinks`, which the kernel
says of what is given `__kernel_gc_new`.

When there is no place for it to go to, what lives goes down where it is, so a
program may have nearly all the memory there is. That is a little slower.

The frames of functions are in the same memory, in a piece of their own that is
made larger by a collection when it is not enough; there is no other stack. A
function has a frame when a pointer of its is needed after a call that may come
to a collection, or when something of its is pointed to; when such a call is
seldom made, as that of `new` when there is no room, the frame is for that call
alone.

An `Any` is a pointer to what `new` made, of any type: `x.any()` is one, and
`a.as<Loop>()` is a `?*mut Loop`, there when it is of a `Loop`.

## Unions

The language has none, and no choice of what one is. `unions.py` writes them, for
a program with a GC, of a `.tu`, which is Python:

```
union("Step",
    fields=["line: u32"],
    variants={
        "Assign": ["to: *Value", "value: *Value"],
        "Loop": ["body: Vec<Step>"],
        "Stop": [],
    },
    choose=["fn write(w: *mut Writer, s: *Step)"],
)
```

Each variant is a struct that `new` makes, and a `Step` is a value, of an `Any`
and of its own fields. The functions there are:

```
s = asStep(new Loop, line)      // a Step of one
if loop = s.asLoop():           // ?*mut Loop
    ...

w.write(&s)                     // the one of a *Loop, of a *Stop, ...
```

A function under `choose` is to be there for each variant, `fn write(w: *mut
Writer, l: *Loop)`, and a variant that has none is an error of the compiler. The
one of a `*Step` is written by `unions.py`, and calls that of what it is.
`tst/sk/shapes.tu` is an example.

## Go and Python

A program with a GC is one file of Go too, and one of Python, whose GC is theirs.
It is how the compiler is run, by the machine a system is built on and where
there is none yet, and does what the wasm does: a number that does not fit and an
index past the end are the end of a program there too, in the same words.
`tst/sk/common.sk` and `gc.sk` are looked at all three ways.

They have of C what `rt.go` and `rt.py` say, `c__open` for `c.open`, and no
struct of C's. A call of another, the size of anything but a number, and a cast
but between a string and its bytes, are errors of the compiler; and in Python a
pointer to several things one after another. So is there a function that is given `put` by hand where an `Iter<T>`
is wanted: one goes through what yields, and through `x for x in y`.

## What the compiler and a library ask of each other

What the compiler makes itself is `extern`, for a program that says it, and of
these types: another name or another type is an error. All else a program calls is
of its files, or C's. For one that ends its memory by hand:

```
extern struct Ref<T>
extern fn ref(p: *mut T) -> Ref<T>
extern fn get(r: Ref<T>) -> ?*mut T
extern fn empty(r: Ref<T>) -> bool
extern fn delete(p: *mut T)
extern fn swap(a: *mut T, b: *mut T)
extern fn take(from: *mut T) -> T
extern fn letGo(memory: usize)
extern fn drain()
```

And for one with a GC, where an `Array` of what has no zeros is as right as who
has it: what `resize` adds is zeros all the same.

```
extern struct Array<T>
extern struct Any
extern fn all(a: *Array<T>) -> []T              // and of a *mut one
extern fn resize(a: *mut Array<T>, count: usize)
extern fn part(s: []T, off: usize, count: usize) -> []T     // and of a []mut T
extern fn copy(to: []mut T, from: []T)
extern fn bytesOf(text: cstr) -> []u8
extern fn any(p: *mut T) -> Any
extern fn as<T>(x: Any) -> ?*mut T
extern fn swap(a: *mut T, b: *mut T)
extern fn take(from: *mut T) -> T
```

What it looks for in a program is, where the form that needs it is said:

- `fn destroy(x: *mut T)`, at the end of a `T`; without one it is no owner, but
  for what is in it.
- `fn construct(x: *mut T, ...)`, for `T(...)` and `new T(...)`.
- `fn at(x: *T, i: ...)`, for `x[i]`, and `fn each(x: *T) -> ...`, which yields,
  for `for y in x`. An array and a slice have the first, not the second.
- `fn(put: fn(x: T) -> bool)`, a type of any name: what a function that yields
  is, and `f(x) for x in y`. `lib/sk` calls it `Iter<T>`.
- `CPtr<T>`, when there is one: its `T` is C's, behind a pointer.

## C's libraries

`c.py` has clang read the headers of a library and writes what they say as JSON:
its functions, structs with the place of every field, constants, what macros are
among them, and types. What it has no word for, a macro of arguments or a
complex number, is in `absent` with the reason. `build.py` makes `names.json` of
each library in a node of its own, `names("z", ["zlib.h"], libz)`, and
`./build names` all of them; a program is given libc's.

```
fn opened(path: cstr) throws -> i32:
    fd = c.open(path, c.O_RDONLY | c.O_CLOEXEC)

    if fd < 0:
        throw c.errno

    return fd

event = c.epoll_event:          // a struct of C's, by its fields
    events = c.EPOLLIN

event.data.fd = fd

p = c.malloc(16) else return    // ?*mut void
bytes = slice(cast<*mut u8>(p), 16)
```

- All of C's is said by `c.`, a function, a constant, `errno`, a type, and
  nothing else is: `c` is no other name. C has a `stat` that is a struct and one
  that is a function: a call is of the function.
- A pointer of C's may be null, `?*T`: it is given a `*T`, and what it gives is
  looked at. A `const char*` is a `?cstr`, a `void*` takes every pointer but one
  to an owner or to what holds a pointer: C would make two of it, or keep it.
- A number goes where C takes a wider one. A constant is a number of no type,
  and is of any it fits.
- C is given a function of a name, which is a `c.fn(...)` there; and a function
  of C's is a value of a `fn(...)` of its types.
- Fields of a union are all in one place, some bits are read and given by `=`,
  and a member of any length, `char name[]`, is a pointer to its first.
- What C made and wants back is kept by a `CPtr<T>`, an owner: in a global, in
  what `new` makes, anywhere. `CPtr(p)` is of a `p` from C that has no other
  `CPtr`, which nobody checks; `get()` is a `?*T`, and `must()` a `*T` or the
  end of the program. How C has it back is said once, for all of a type:

  ```
  fn free(db: *mut c.sqlite3):
      c.sqlite3_close_v2(db)

  struct Store:
      db: CPtr<c.sqlite3>
  ```

  It is C's again when its owner ends, at once: what `get()` gave before is no
  more.
- There is no call of what is only in a header, `htons`, of what comes back
  twice, `setjmp`, and nothing is done to a `f64` but to give it on.

Another program is C's to one that calls it: `--exports` writes what a program
exports as such names, `{"functions": {"dnsMain": ...}}`, and `bin/tools/tools.sk`
is given those of all it runs, `c.dnsMain(argc, argv)`.

## Style

A file has one form, which `--style` writes; a file that is not in it does not
compile. Lines are of 80 characters at most: a longer one goes on in brackets,
an item a line, a comment above what it is of. Fields, members and the parts of
a value stand in columns by gofmt's rules. Two empty lines are around a
function, one around a block in it.
