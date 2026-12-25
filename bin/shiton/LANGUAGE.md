# Shiton

The language of the system's services and of its own compiler, in files `.sk`.
It reads like Python, is made wasm, Go or Python, and has its memory by hand or
with a GC.

This is the language as one story: the reader of a web server's log, from its
first line to its last. All the pieces below are one program, which a test
compiles and runs, so what a `need(...)` in them says is true. The rules that no
example shows are at the end.

## A program

```sk
// GET /index.html 200 512
struct Hit:
    verb:   []u8
    path:   []u8
    status: u32
    size:   u32


fn failed(h: *Hit) -> bool return h.status >= 400


fn need(right: bool):
    if not right:
        fatal("wrong")


fn first():
    h = Hit: // some of its parts, and the rest are zeros
        path   = "/a".bytesOf()
        status = 404

    need(h.size == 0 and h.verb.count == 0)
    need(h.failed()) // failed(&h)

    h.status = 200

    need(not h.failed())

    other = Hit("GET".bytesOf(), h.path, 200, 512) // or all of them

    need(other.path.is("/a"))
```

- The first `=` makes a name; `x: u64` makes one of zeros. Everything begins as
  zeros. A name nobody reads is an error, but for `_`.
- `x.f(a)` is `f(x, a)`, with `&x` when `f` wants a pointer. There are no
  methods and no inheritance.
- A program is its files, compiled together, with no modules. A library is files
  too.

## One block

This is the one thing to learn, and the rest of the language is made of it. **A
header, a colon, and a block under it:**

```sk
fn headers(rows: []u32) -> u32:
    n = u32(0)

    for x in rows:
        n += x

    for i in irange(4): // 0, 1, 2, 3
        n += i

    while n > 100:
        n /= 2

    while n % 7 != 0:
        n += 1

    do:
        n += 1
    while n % 5 != 0

    loop:
        if n % 3 == 0:
            return n

        n += 5
```

Headers are `if`, `else`, `for`, `while`, `loop`, `do`, `when`, `step`,
`block`, `fn`, a value `T:` and a call `f(x):`. `step` runs its updates at the
end of its block, and variables updated by `step` are not modified inside its
body. A nameless `block:` opens a scope without a label. There are four things
to do with a block, and each works with every header, in any mix:

1. **leave** it, from any depth;
2. put it **under** another on the same line;
3. have it **give** a value;
4. say what is done at its **end**.

### Leave it

`block name:` only has a name, and `break name` leaves it. Loops have no `break`
and no `continue` of their own: which of the two it is depends on where the
block stands.

```sk
fn leaves():
    grid: [3][4]u32

    grid[1][2] = 7

    before = u32(0)

    block found: // around the loops: both are left
        for row in grid for x in row:
            if x:
                break found

            before += 1

    need(before == 6)

    odd = u32(0)

    for i in irange(10):
        block next: // inside the loop: this turn is left
            if i % 2 == 0:
                break next

            odd += i

    need(odd == 25)

    block small: // and no loop is needed at all
        if odd < 100:
            break small

        odd = 100

    need(odd == 25)
```

### One under another

A header that is alone under another may go on from it on its line, with no
colon between them. The same loops again:

```sk
fn leavesToo():
    grid: [3][4]u32

    grid[1][2] = 7

    before = u32(0)

    block found for row in grid for x in row:
        if x:
            break found

        before += 1

    need(before == 6)

    odd = u32(0)

    for i in irange(10) block next:
        if i % 2 == 0:
            break next

        odd += i

    need(odd == 25)

    even = u32(0)

    for i in irange(10) if i % 2 == 0:
        even += i

    need(even == 20)
```

So a loop with a filter, a loop in a loop and a loop with a label are not three
forms but one rule. It holds for any header:

```sk
fn folded(hits: []Hit, marks: *mut Buffer):
    if hits.count for h in hits if h.failed() block _ marks.pushBack('!')

    while marks.size() % 8 block _ marks.pushBack('.')

    _ = Defer:
        fn():
            marks.pushBack(']')

    _ = Defer fn():
        marks.pushBack(')')

    _ = Defer fn() marks.pushBack('>')
```

The last three are the same thing, folded once more each time. `block _`, a
block with no name to leave it by, is for what begins with no word of the
language.

### It gives a value

`break x` makes the block a value, the last thing of whatever it is given to:

```sk
fn values(h: *Hit, hits: []Hit):
    kind = block if h.status < 300:
        break "good"
    else if h.status < 500:
        break "theirs"
    else:
        break "ours"

    need(kind.bytesOf().is("theirs"))

    largest = block:
        n = u32(0)

        for x in hits:
            n = max(n, x.size)

        break n

    need(largest == 900)

    // Out of any depth, by a name.
    bad = block found:
        for x in hits if x.failed():
            break found x.size

        break found 0

    need(bad == 9)

    // And as the last thing of anything that is given.
    cost = 10 + 2 * block if h.failed() break 5 else break 1

    need(cost == 20)
```

So there is no `?:`, no `match` and no `if` that is an expression: an `if` in a
block is all of these. Each way of the block gives a value or leaves by a
`return`, a `throw` or a `break` of another block; a way that does neither is an
error.

### What is done at its end

`step` is a block too. What it says is done each time the block runs to its end,
and not when it is left:

```sk
fn steps(line: []u8):
    n = u32(0)
    i = u32(0)

    while i < 5 step i += 1:
        n += i

    need(n == 10)

    // For each turn, or only for some: it depends on where it stands.
    all    = u32(0)
    spaces = u32(0)

    for b in line step all += 1 if b == ' ' step spaces += 1:
        need(b != 0)

    need(all == 5 and spaces == 2)

    // The block is inside the step, so a turn that is left counts.
    seen   = u32(0)
    others = u32(0)

    for b in line step seen += 1 block next:
        if b == ' ':
            break next

        others += 1

    need(seen == 5 and others == 3)
```

### `else` is a block

After an `if` it is what it is everywhere. After a call it is for when the call
gave nothing, or threw. What the value is for makes no difference: a name, a
`+=`, or what leaves with it.

```sk
fn sizeOf(text: []u8) -> u32:
    n = text.number() else: // ?u32, and no number here
        return 0

    return n * 512


fn sumOf(words: []cstr) -> u32:
    n = u32(0)

    for word in words block next:
        n += word.bytesOf().number() else: // n is as it was
            break next

    return n


fn numbersOf(words: []cstr) -> u32:
    for word in words block next:
        yield word.bytesOf().number() else:
            break next


fn portOf(text: []u8) -> u32:
    return text.number() else:
        return 8080


fn elses(text: []u8):
    size = block:
        break text.number() else: // a value for when there is none
            break 7

    need(size == 7 and sizeOf(text) == 0)

    words = ["1", "x", "3"]

    need(sumOf(words.all()) == 4)
    need(total(numbersOf(words.all())) == 4)
    need(portOf("80".bytesOf()) == 80 and portOf(text) == 8080)
```

When a value was asked for, such an `else` has to leave, and it leaves as any
block does: the function, a turn of a loop, a block around it.

### A header of your own

A `fn` that is last in a call goes under it, so a function that takes one is a
header like the others:

```sk
fn deeper(depth: *mut u32, what: fn()):
    *depth += 1

    _ = Defer fn() *depth -= 1

    what()


fn tried(times: u32, what: fn(turn: u32) throws -> u32) throws -> u32:
    why = 0

    for turn in range(times) block next:
        got = what(turn) else e:
            why = e

            break next

        return got

    throw why


fn late() throws -> u32:
    return tried(3) fn(turn):
        if turn < 2:
            throw c.EAGAIN

        return turn * 10


fn ownHeaders():
    depth = u32(0)

    deeper(&depth) fn() deeper(&depth) fn():
        need(depth == 2)

    need(depth == 0)

    n = late() else:
        fatal("the third time is right")

    need(n == 20)
```

### All of it in any mix

```sk
// A value on its way out: what is yielded, and what goes on.
fn halves(n: u32) -> u32:
    now = n

    loop:
        next = block if now > 1:
            yield now

            break now / 2
        else:
            break null

        now = next else:
            return


fn mixed(hits: []Hit):
    passed = u32(0)

    // Left with a value from a for, an if and a step at once.
    size = block found:
        for h in hits step passed += 1 if h.status == 404:
            break found h.size

        break found 0

    need(size == 9 and passed == 1)

    // A part of a value, from a block.
    h = Hit:
        path   = "/".bytesOf()
        size   = size
        status = block if passed > 1 break 200 else break 500

    need(h.failed())

    // Each turn: the body, then the end of what it owns, then the step.
    said: Buffer

    for x in halves(20) if x % 2 == 0 step said.append(x):
        _ = Defer fn() said.pushBack(' ')

    need(said.all().is(" 20 10 2"))
```

### How to use it

Write it as it comes, then take away what says nothing. With no blocks it needs
a flag and an index:

```sk
fn firstBad1(hits: []Hit) -> u32:
    size  = u32(1)
    found = false
    i     = u32(0)

    while i < hits.count:
        if not found:
            h = hits[i]

            if h.failed():
                size  = h.size
                found = true

        i += 1

    return size
```

The flag is there only to leave the loop, so it is a block. Then `size` gets its
value in one place, and nothing changes it later:

```sk
fn firstBad2(hits: []Hit) -> u32:
    size = block:
        for h in hits if h.failed():
            break h.size

        break 1

    return size
```

The `if` is alone under the `for`, so it goes on its line. And a block that
gives a value is a function in its place: `break x` there is `return x` here. To
take a part of a function out, or to put it back, change that word:

```sk
fn firstBad(hits: []Hit) -> u32:
    for h in hits if h.failed():
        return h.size

    return 1
```

With `yield` for `return` it is all of them and not the first:

```sk
fn badOnes(hits: []Hit) -> u32:
    for h in hits if h.failed():
        yield h.size
```

Depth goes the same way. What is nested stands on one line, or what is wrong
leaves first and the rest stays at the left:

```sk
fn ratio1(a: ?u32, b: ?u32) -> u32:
    if x = a if y = b if y:
        return x / y

    return 0


fn ratio2(a: ?u32, b: ?u32) -> u32:
    if x = a if y = b if y:
        return x / y

    return 0


fn ratio3(a: ?u32, b: ?u32) -> u32:
    x = a else:
        return 0

    y = b else:
        return 0

    if not y:
        return 0

    return x / y
```

| Elsewhere | Here |
|---|---|
| `break`, `continue` | `break name`, by where `block name` stands |
| a labelled `break`, a flag, `goto end` | `break name` |
| `c ? a : b`, `match`, a lambda called in place | `block if c break a else break b` |
| `for (;; i++)` | `while ... step i += 1:` |
| `for x in y if z` | `for x in y if z:`, two headers |
| `try`/`finally`, `defer` | `_ = Defer fn(): ...` |
| `if let`, `guard let` | `if x = f():`, `x = f() else:` |
| `a ?? b`, `f() or return b` | `return a else:`, `break a else:` |
| a callback at the end, `f(x) { ... }` | `f(x) fn(): ...` |
| `with x:`, a macro with a body | a function that takes a `fn()` |
| `#if`, `if constexpr` | `when ...:` |

### On the line

- After a header, what goes on is a word of the language, or `block _`. After
  one that is over by itself, `else`, `loop`, `do`, `block name`, `fn(...)`, it
  is anything.
- What leaves, `return`, `yield`, `throw`, `break`, has a line of its own, where
  it is seen. The exceptions are a function that is all on one line, and
  brackets.
- `else` belongs to what stands in its column. An `if` that went on from
  something else has none, but for `x = block if`.
- A file has one form, and `--style` writes it: lines of 80 characters, columns
  as gofmt has them, two empty lines around a function. A file not in it does
  not compile.

## What may not be there

A `?T` is a `T` or `null`, for any `T`. It is a `T` only after a look:

```sk
fn lengthOf(path: ?[]u8) -> usize:
    if p = path:
        return p.count

    return 0


fn maybes():
    need(lengthOf(null) == 0 and lengthOf("/a".bytesOf()) == 2)

    row = [u32(1), null, 3]
    n   = u32(0)

    for x in row if y = x:
        n += y

    need(n == 4)
```

A `*T` is never null. It has no zero either, so a field of that type is given
its value when a struct is made, or is a `?*T`.

## Errors

An error is a number, and `throws` is in the type of a function. A call of one
passes the error on, or takes it with an `else`:

```sk
fn parsed(line: []u8) throws -> Hit:
    words: [4][]u8

    count = u32(0)

    for word in line.split(' ') if count < 4 step count += 1:
        words[count] = word

    if count < 4:
        throw c.EINVAL

    return Hit:
        verb   = words[0]
        path   = words[1]
        status = asked(words[2])
        size   = asked(words[3])


fn asked(text: []u8) throws -> u32:
    return text.number() else:
        throw c.ERANGE


fn errors():
    h = parsed("GET / 200 512".bytesOf()) else:
        fatal("it is right")

    need(h.size == 512)

    why = block:
        parsed("GET / x 512".bytesOf()) else e:
            break e

        break 0

    need(why == c.ERANGE)
```

The calls of `asked` need no mark, for the type of `parsed` says that it throws.
Where the type does not, there must be an `else`:

```sk wrong
// parsed throws, and firstSize does not say so: an else takes the error
fn firstSize(line: []u8) -> u32 return parsed(line).size
```

## Functions

Functions of one name are told apart by the types of all their arguments, and
the most specific one is called. A capital letter is any type:

```sk
fn put(to: *mut Buffer, n: u32) to.append(n)
fn put(to: *mut Buffer, text: cstr) to.append(text)
fn put(to: *mut Buffer, bytes: []u8) to.append(bytes)


fn put(to: *mut Buffer, h: *Hit):
    to.put(h.path)
    to.put(" ")
    to.put(h.status)


fn put(to: *mut Buffer, items: []T):
    for i in range(items.count):
        if i:
            to.put(", ")

        to.put(&items[i])


fn puts():
    text: Buffer

    hits = [2]Hit:
        [0] = Hit("GET".bytesOf(), "/a".bytesOf(), 200, 1)
        [1] = Hit("GET".bytesOf(), "/b".bytesOf(), 404, 2)

    text.put(hits.all())
    need(text.all().is("/a 200, /b 404"))
```

A function with no name takes its types from its place. It sees the locals
around it, and changes them:

```sk
fn sort(s: []mut T, before: fn(a: T, b: T) -> bool):
    for i in range(1, s.count) for j in range(i) if before(s[i], s[j]):
        swap(&s[i], &s[j])


fn functions():
    row = [u32(5), 2, 9, 4, 1]

    row.sort fn(a, b) return a < b
    need(row[0] == 1 and row[4] == 9)

    turns = u32(0)

    row.sort fn(a, b): // the odd first
        turns += 1

        if a % 2 != b % 2:
            return a % 2 > b % 2

        return a < b

    need(turns == 10 and row[2] == 9 and row[3] == 2)
```

`Defer` is not in the language. It is a struct of the library with a function in
it, which is called when the struct ends, as everything does at the end of its
block:

```sk
fn quoted(to: *mut Buffer, text: cstr):
    to.put("[")

    _ = Defer fn() to.put("]")

    if text.bytesOf().is("none"):
        return

    to.put(text)
```

## One after another

A function with a `yield` is what a `for` goes through. There is no list and no
thread: the body of the `for` is put where the `yield` is.

```sk
fn hitsOf(log: []u8) -> Hit:
    for line in log.split('\n') block next:
        yield parsed(line) else:
            break next // a line that is none is passed by


fn total(items: Iter<u32>) -> u32:
    n = u32(0)

    for x in items:
        n += x

    return n


const sample = "GET / 200 512\nGET /a 404 9\nno line\nPOST /b 200 64"


fn sequences():
    all = sample.bytesOf()

    need(total(h.size for h in hitsOf(all)) == 585)
    need(total(h.size for h in hitsOf(all) if h.failed()) == 9)

    sizes = Vec(h.size for h in hitsOf(all) if not h.failed())

    need(sizes.size() == 2 and sizes[1] == 64)

    pairs = Vec(x * 10 + y for x in irange(3) for y in range(x))

    need(pairs.size() == 3 and pairs[2] == 21)
```

`f(x) for x in y if z` is the same headers in brackets, and a value of type
`Iter<T>`. Nothing runs until a `for` goes through it, so such values are put
together freely:

```sk
fn firstOf(items: Iter<T>, count: u32) -> T:
    left = count

    if left for x in items:
        yield x

        left -= 1

        if not left:
            return


fn both(a: Iter<T>, b: Iter<T>) -> T:
    for x in a:
        yield x

    for x in b:
        yield x


fn onSequences():
    row    = [u32(1), 2, 3]
    threes = (x * 3 for x in row)

    need(total(threes) == 18 and total(threes) == 18) // each time anew
    need(total(firstOf(threes, 2)) == 9)
    need(total(both(firstOf(row.each(), 1), threes)) == 19)
```

Leaving the body of a `for` ends the function it goes through too, with what it
owns. An error of `f(x)` is thrown where `f(x)` is written, and who goes through
it need not say that it throws.

## What is made

```sk
struct Range:
    low:  u32
    high: u32


fn construct(r: *mut Range, high: u32) r.high = high


fn each(r: Range) -> u32:
    for i in range(r.low, r.high):
        yield i


fn at(r: *mut Range, i: u32) -> *mut u32:
    if i == 0:
        return &r.low

    return &r.high


fn makes():
    r = Range(4) // zeros, and then construct(&r, 4)

    // all of its fields: that one is there by itself
    s = Range(2, 4)

    need(r[1] == 4 and s[0] == 2) // *at(&r, 1)

    n = u32(0)

    for x in r for y in s: // r.each(), s.each()
        n += x * y

    need(n == 30)

    three = Vec([u32(1), 2, 3]) // T of Vec<T> is said by what it is given

    need(three.size() == 3)
```

`T(...)`, `x[i]`, `for y in x` and the end of a block are calls of `construct`,
`at`, `each` and `destroy`. Write such a function, and the type has that form.
`Vec`, `Map` and `Buffer` are written this way, in `lib/sk`.

What goes by a number is a table:

```sk
enum:
    Get
    Post
    Other


const verbs = [2]cstr:
    [Get]  = "GET"
    [Post] = "POST"


const rules = [3]?fn(h: *Hit) -> bool:
    [Get]  = failed
    [Post] = fn(h) return h.size == 0


fn verbOf(h: *Hit) -> u32:
    for i in range(verbs.count) if h.verb.is(verbs[i]):
        return i

    return Other


fn isWrong(h: *Hit) -> bool:
    rule = rules[verbOf(h)] else:
        return true

    return rule(h)
```

## Numbers

```sk
fn numbers(n: u32): // 5
    need(u64(n) << 40 > 0xffff_ffff)
    need(wrap<u8>(n + 255) == 4) // its low bits
    need(wrapSub(n, 6) == 0xffff_ffff)
    need(n & 4 == 4) // (n & 4) == 4
    need(i32(n) - 6 == -1)
    need((block if n > 3 break n else break 0) == 5)
```

A number becomes one of a wider type by itself. Otherwise it is said: `u8(n)` is
`n`, or the end of the program if it does not fit. The same goes for `+`, `-`
and `*` that do not fit, a division by 0 and an index past the end. An `i32` and
a `u32` do not mix:

```sk wrong
// a u32 and an i32: neither has every value of the other
fn mixed(a: u32, b: i32) -> bool return a < b
```

## What the compiler chooses

`when` is an `if` that is answered as the program is compiled, and a block as
any:

```sk
fn width(x: T) -> u32:
    when T == u8:
        return 1
    else when T == cstr or sizeof(T) == 8:
        return 8

    return 4


fn chosen():
    need(width(u8(1)) == 1 and width(u64(1)) == 8 and width("a") == 8)

    how = block when sk.gc break "with a GC" else break "by hand"

    when not sk.gc if width(u16(1)) == 4:
        need(how.bytesOf().is("by hand"))
```

- It asks for a flag, `sk.gc`, for a `const`, for the size of a type, and
  whether two types are one. In a way not taken nobody looks at names or types.
- `// sk:build gc and not wasm`, as the first line of a file, says of which
  programs the file is. `--flag NAME` raises a flag.
- `embed("told.bin")` is the bytes of a file, in the program.

## Memory, by hand

A program has its memory by hand, or a GC (`--gc`). All of the above is the same
in both. What has a `destroy` is an **owner**:

```sk
var closed: u32


struct File:
    fd: i32


fn destroy(f: *mut File):
    if f.fd > 0:
        closed += 1


fn owners():
    block _:
        a = File(3)

        need(a.fd == 3 and closed == 0)

    need(closed == 1) // its name ended

    b = File(4)

    b = File(5) // another in its place

    need(closed == 2)

    held = take(&b) // zeros are left there: nothing is to be closed

    need(b.fd == 0 and held.fd == 5)
    swap(&b, &held)
    need(b.fd == 5 and closed == 2)
```

An owner is moved, by `take` and `swap`, and never copied, so its end comes
once. A struct with an owner in it is one too. A `Vec` does not end what is in
it, so it takes none.

A `*T`, a `[]T` and what holds one are **short**: only parameters and locals
have them. A global, a `Vec` and what `new` makes do not, so no pointer outlives
what it is to:

```sk wrong
// a pointer returned: it may be to n, which ends before that
fn dangling() -> *u32:
    n = u32(1)
    return &n
```

```sk wrong
// new makes no Kept, which would be kept: Kept.path is []u8
struct Kept:
    path: []u8


fn keep(path: []u8) -> *mut Kept return new Kept(path)
```

To keep bytes, copy them to a `Buffer`. To keep what `new` made, have a `Ref` to
it, whose `get()` is null once that was deleted:

```sk hand
struct Page:
    path: Buffer
    hits: u32
    last: Ref<Page> // who was before it


fn construct(p: *mut Page, path: []u8) p.path.append(path)


fn pages():
    a = new Page("/a".bytesOf())
    b = new Page("/b".bytesOf())

    b.last = ref(a)

    if last = b.last.get():
        last.hits += 1

    need(a.hits == 1)
    delete(a)
    need(b.last.get() == null)
    delete(b)
    drain()
```

`delete` ends what a thing owns at once. Its memory goes to others only at a
`drain()`, which a program calls in its main loop, where it has no pointers.

## Memory, with a GC

With `--gc` a pointer to what `new` made may be kept anywhere, and there is no
`delete`:

```sk gc
struct Page:
    path: Str
    hits: u32
    last: ?*Page


var newest: ?*Page


fn seen(pages: *mut Map<Str, *mut Page>, path: []u8):
    p = pages.get(path) else:
        made = new Page:
            path = Str(path)
            last = newest

        newest = made

        pages.put(made.path, made)

        return

    p.hits += 1


fn collected():
    pages: Map<Str, *mut Page>

    for h in hitsOf("GET /a 200 1\nGET /b 200 1\nGET /a 200 1".bytesOf()):
        pages.seen(h.path)

    a = pages.get("/a".bytesOf()) else:
        fatal("no page")

    need(pages.size() == 2 and a.hits == 1)

    last = newest else:
        fatal("no page")

    need(last.path.is("/b") and last.last == a)
```

- All other pointers are short as before, so none is kept into the middle of a
  thing, and things may be moved.
- A wasm of it has nothing of C's: the kernel collects its memory
  (`bin/vm/gc.go`). Mostly it looks only at what is new. When there is twice as
  much as lived the last time, what lives is moved close together, so there are
  no holes, and the rest is given back.
- `x.any()` is an `Any`, a pointer of any type, and `a.as<Page>()` is a `?*mut
  Page`.

## Unions

A `union` is one of its variants, with a tag before the payload: its size is
that of the tag plus the largest variant, aligned to both.

```sk gc
struct Both:
    a: Rule
    b: Rule


union Rule:
    over:  u32
    under: Str
    both:  *Both


fn takes(r: *Rule, h: *Hit) -> bool:
    if path = r.under:
        p = path.all()

        return h.path.count >= p.count and h.path.part(0, p.count).same(p)

    if size = r.over:
        return h.size > size

    if pair = r.both:
        return takes(&pair.a, h) and takes(&pair.b, h)

    return false


fn ruled():
    under = Rule:
        under = Str("/a")

    over = Rule:
        over = 100

    rule = Rule:
        both = new Both(under, over)

    all = "GET /a 200 512\nGET /a 200 9\nGET /b 200 512".bytesOf()

    need(total(h.size for h in hitsOf(all) if rule.takes(&h)) == 512)

    if pair = rule.both:
        need(pair.a.over == null)
```

- Variant 0 is the zero value of a `union`, when its type has zeros. An empty
  variant has type `Unit`, and its value is `Unit()`.
- `u.v` is a `?T` (a copy, not for an owner); `&u.v` is a `?*T` or `?*mut T`
  into the union; `take(&u.v)` moves the value out as a `?T` and zeroes `u` to
  variant 0 when the tag matches, and leaves `u` untouched when it does not.
- A union is made with one variant (`Rule:\n    over = 100`) or by zeroing when
  variant 0 has zeros; `u.v = x` is not allowed — assign the whole union.

## C

Everything of C's is said by `c.`: functions, constants, structs, `errno`.
`c.py` reads them from the headers with clang, so there is nothing to declare.

```sk hand
fn opened(path: cstr) throws -> File:
    fd = c.open(path, c.O_RDONLY | c.O_CLOEXEC)

    if fd < 0:
        throw c.errno

    return File(fd)


fn free(f: *mut c.FILE) c.fclose(f)


fn ofC():
    why = block:
        opened("/no/such") else e:
            break e

        break 0

    need(why == c.ENOENT)

    event = c.epoll_event: // a struct of C's, by its fields
        events = c.EPOLLIN

    event.data.fd = 3

    need(event.data.u32 == 3)

    file = CPtr(c.fopen("/dev/null", "r")) // an owner: free() is how it ends

    need(file.get() != null)

    row = [3, 1, 2]

    c.qsort(cast<*mut u8>(&row), 3, sizeof(i32), upwards)
    need(row[0] == 1)


fn upwards(a: ?*u8, b: ?*u8) -> i32 return asked(a) - asked(b)


fn asked(p: ?*u8) -> i32:
    at = p else:
        return 0

    return *cast<*i32>(at)
```

A pointer from C may be null, so it is a `?*T`. `cast`, `Span(p, n)`/`MutSpan(p, n)` and calls
of C are where the compiler takes your word.

## All of it together

How many hits there were of each status, the most common first:

```sk
struct Count:
    of:   u32
    hits: u32


fn counted(items: Iter<u32>) -> Vec<Count>:
    all: Map<u32, u32>

    for x in items:
        if n = all.find(x):
            *n += 1
        else:
            all.put(x, 1)

    counts = Vec(Count(x, n) for x, n in all)

    counts.all().sort fn(a, b) return a.hits > b.hits

    return take(&counts)


fn report(log: []u8, to: *mut Buffer):
    counts = counted(h.status for h in hitsOf(log))
    n      = u32(0)

    for x in counts step n += 1:
        if n block _ to.put(", ")

        to.put(x.of)

        often = block if x.hits > 1 break " often" else break " once"

        to.put(often)


@export_c(main)
fn main(args: []cstr) -> i32:
    hits = [
        Hit("GET".bytesOf(), "/".bytesOf(), 200, 512),
        Hit("GET".bytesOf(), "/a".bytesOf(), 404, 9),
        Hit("POST".bytesOf(), "/b".bytesOf(), 200, 900)
    ]

    need(args.count == 1)
    first()
    need(headers([1, 2]) == 15)
    leaves()
    leavesToo()

    marks: Buffer

    folded(hits.all(), &marks)
    need(marks.all().is("!.......>)]"))
    values(&hits[1], hits.all())
    steps("a b c".bytesOf())
    elses("x".bytesOf())
    need(firstBad1(hits.all()) == 9 and firstBad2(hits.all()) == 9)
    need(firstBad(hits.all()) == 9 and total(badOnes(hits.all())) == 9)
    ownHeaders()
    mixed(hits.all())
    need(ratio1(6, 2) == 3 and ratio2(6, 2) == 3 and ratio3(6, 2) == 3)
    need(ratio1(6, null) == 0 and ratio2(null, 2) == 0 and ratio3(6, 0) == 0)
    need(isWrong(&hits[1]) and not isWrong(&hits[2]))
    maybes()
    errors()
    puts()
    functions()
    marks.clear()
    quoted(&marks, "a")
    quoted(&marks, "none")
    need(marks.all().is("[a][]"))
    sequences()
    onSequences()
    makes()
    numbers(5)
    chosen()
    owners()
    marks.clear()
    report("G /a 200 1\nG /b 404 1\nG /c 404 1\n".bytesOf(), &marks)
    need(marks.all().is("404 often, 200 once"))

    when sk.gc:
        collected()
        ruled()
    else:
        pages()
        ofC()

    return 0
```

## The rules no example shows

### Names, calls, numbers

- `type Iter<T> = ...` names a type. `a, b = f()` takes a value of several
  apart, and so does `for a, b in`.
- A number is not made of another type to fit a call. In `x += f()`, `x` is read
  after `f()`.
- `usize` is `u32`. Operators bind as in Python. A `f64` is only given on.
- `tail f(x)` is a last call that may have no pointer to a local. Local owners
  are destroyed before the call, and in Wasm/AOT it lowers to `return_call` /
  `return_call_indirect` and an x86-64 tail jump (`JMP`).
- `@export_c(main)` gives a function its name in C, `@inline` puts it where it
  is called, and `@cold` keeps it out of there. One `-> Never` is cold.
- Above a `struct` or `union`: `@opaque` limits field writes and struct literals
  to its own file; `@own` marks a type as move-only (`take(&x)`) even without a
  `destroy`; `@holds` marks a generic container holding values behind raw
  memory (rejecting short pointers and owners that need `destroy`); `@ref`
  marks a generic handle holding `T` behind a pointer (allowing recursive types
  and opaque C structs, while still rejecting short pointers).
- A function with no `-> T` infers its return (or yielded) type from all its
  `return`/`tail` (or `yield`) statements, or `Unit` (0 bytes, constructed with
  `Unit()`) when it has none. Recursive functions whose result is used before
  they finish state `-> T`, and `-> Never` is always written explicitly.
- `fn f() throws -> T` returns `Error<T>`, constructed via `errorOk`/`errorWhy`
  and read via `value(&e) -> ?T` and `error(&e) -> Errno` (`core.sk` defines
  `Error<T>` as a tagged `union`, though any `struct` or `union` implementing
  those four functions works). Any type with `value` (and `error`, when named)
  works with `else`. A throwing yielding function or comprehension produces
  `TryIter<T> = fn(put: fn(x: T) -> bool) throws`.

### Blocks

- Numeric literals have no type and fit any integer type they are in range of;
  use `u32(1)`, `?u32(1)` or `block -> u32:` to state a type explicitly.
- The type of a block's value is that of its place, or said with `block -> ?u32:`.
  Without one it is that of the `break` that takes all the others: `n` and
  `null` are a `?*T`.
- What is made in a block ends in it. A pointer to it is not given; an owner is
  given by `break take(&x)`.
- An `else` of a call that throws is for the error alone: of `throws -> ?T`
  there is a `?T` after it. A `tail` has no `else`.
- With a name it is `break name x`. In a block with no name, `break x` is of the
  nearest one.

### Functions with no name

- `return` is its own. Without `-> T`, the result is the common type of all its
  `return` statements (or `Unit` when there are none). Where the place says no
  types, the function does: `fn(a: u32) -> u32`.
- One that sees a local is as short as a pointer to it. One that does not may be
  kept anywhere.
- An error in it is allowed only when its type `throws` (`fn(a) throws`).
- It has no `yield` and no `break` out of it. In brackets it has no block.

### `for` and `yield`

- A slice and a `Vec` give copies of the items there were at the start.
- What is yielded may be a pointer to a local, which is there until the body
  ends. A function that yields may go through itself.
- A throwing comprehension `g(x) for x in s` has type `TryIter<T>`, and its
  errors are returned by the function iterating over it.
- `iter(next)` is what `next() -> ?T` gives, until it gives null.

### What is made

- `T(a, b)` is zeros, and then the `construct` that takes these. One of all the
  fields is there without being written. The letters of a `T` are said by the
  arguments.
- When a `construct` throws, what was half made is ended.
- One of a type with a `*T` in it gives that first, `x.at = p`, before anything
  else.

### `when`

- What is after a `when` that leaves is its other way. There is no `when` around
  a function: that is two files with a `// sk:build` each.
- The compiler raises `gc`, by `--gc`; `go`, `python` or `wasm`, by what it
  makes; `kernel`, for a wasm with a GC; and `host`, when no `--c` says what C
  has. A flag that nobody raised is false.

### Memory, by hand

- The compiler takes your word for four things: `cast<*mut T>(p)` and
  `cast<usize>(p)`; `Span(p, n)` / `MutSpan(p, n)` / `offset(p, i)`; a call of C; and a `drain()` while there are
  pointers, as a `*T` taken before a `for` over the calls of a service and used
  in it.
- A type that `new` makes has no values elsewhere, so a pointer to it is to no
  local.
- What has things by where they are keeps that as a number, as the `Array<T>`
  under a `Vec` does: `memory: usize`, marked `@opaque` and `@holds` (and `@ref`
  for pointer handles like `Ref<T>` and `CPtr<T>`, `@own` for move-only types
  without a `destroy`).

### Memory, with a GC

- `new` says a struct by its name. Nothing is called when a thing is no more, so
  what has a `destroy` is only a local.
- A `Vec` is not copied: `take(&v)`, `swap(&a, &b)`. In a `Vec` of `Vec`s,
  `v.added()` is one more.
- There is no `cast` of a pointer to what `new` made, no `drain` and no `Ref`. C
  is given `v.all().items`, for its call.
- `Str` is an immutable byte string (`Str(bytes)` or `Str("...")`): a value
  type under `--gc` (a single GC allocation on wasm, native `string` in Go,
  `bytes` in Python) and an owned buffer without `--gc` (`s.clone()` copies it).
- A key of a `Map` has a `hash(key)` and a `same(key, another)`. A `for` goes
  through a `Map` in the order its keys came; `HashMap<K, V>` is an unordered
  hash table (`size`, `has`, `get`, `put`, `remove`, `clear`, no `each` or
  `find`) lowered to native `map` in Go and `dict` in Python.
- The code looks at each address anew after a call, for there may be less memory
  by then: `aot --shrinks`, which the kernel says for what imports
  `__kernel_gc_new`.

### C

- A number goes where C takes a wider one. A constant has no type and is of any
  it fits.
- C's `void*` is `*mut u8` (`const void*` is `*u8`); use `cast<*mut u8>(...)`
  for pointers to other types. A `const char*` is a `?cstr`. It is given a
  function that has a name.
- A union's fields are in one place, bits are read and given by `=`, and `char
  name[]` is a pointer to its first.
- `CPtr<T>` keeps what C wants back; `free(p: *mut T)` says how. `get()` is a
  `?*T`, `must()` a `*T` or the end of the program.
- There is no call of what is only in a header, `htons`, nor of `setjmp`. What
  `c.py` has no word for is in `absent`, with the reason.
- `--exports` writes what a program gives to C as such names, for another
  program that calls it.

### Go and Python

A program with a GC is made one file of Go or of Python too, and does the same:
the compiler is made so where there is no system yet. Of C they have what
`rt.go` and `rt.py` say, `c__open` for `c.open`, and no structs. The size of
anything but a number is an error there, and so is a `cast`, but between a
string and its bytes.

### What the compiler asks of a library

It adds nothing to a program: `lib/sk` is given to it as any file, and another
may be in its place. It looks for `destroy`, `construct`, `at`, `each`, a type
`fn(put: fn(x: T) -> bool)` and `CPtr<T>` where the form that needs one is used.
`lib/sk` is layered by target and memory model using `// sk:build`:

- **Layer 0 (core):** `core.sk`, `core_generic.sk` / `core_python.sk`, `wasm.sk`.
- **Layer 1 (OS, raw memory, allocator):** `os_kernel.sk` / `os_posix.sk` /
  `os_host.sk`, `mem_wasm.sk` / `mem_generic.sk`, `alloc_libc.sk`,
  `gc_kernel.sk`, `manual_wasm.sk`.
- **Layer 2 (memory model & `Array`):** `any.sk`, `ref.sk`, `array_gc.sk`
  (wasm GC), `array_manual.sk` (manual over `alloc_*`), `array_vec.sk`
  (Go / Python over native `Vec`).
- **Layer 3 (`Span` / `MutSpan`):** `span_generic.sk` (wasm), `span_go.sk`
  (native Go `[]T`), `span_python.sk` (native Python), `span_ops.sk`,
  `span_common.sk`.
- **Layer 4 (containers):** `vec_generic.sk` / `vec_go.sk` / `vec_python.sk` /
  `vec_manual.sk` / `vec_ops.sk` / `vec_common.sk`, `map_generic.sk` /
  `map_python.sk`, `hash_generic.sk` / `hash_python.sk`, `text_generic.sk` /
  `text_python.sk`, `ring.sk`, `cptr.sk`, `refs.sk`.
- **Layer 5 (OS services):** `file.sk`, `dir.sk`, `net.sk`, `process.sk`,
  `time.sk`.

What a target makes itself is declared explicitly as `extern` (`extern struct`
may list interface fields such as `items`/`count` on `Span<T>`). Generic / wasm
by hand:

```sk library
@opaque
@ref
extern struct Ref<T>
extern fn ref(p: *mut T) -> Ref<T>
extern fn get(r: Ref<T>) -> ?*mut T
extern fn empty(r: Ref<T>) -> bool
extern fn delete(p: *mut T)
extern fn swap(a: *mut T, b: *mut T)
extern fn take(from: *mut T) -> T
extern fn take(from: ?*mut T) -> ?T
extern fn copy(to: []mut T, from: []T)
extern fn offset(p: *T, i: usize) -> *T // and of a *mut one
extern fn letGo(memory: usize)
extern fn drain()
```

Generic / wasm with a GC (Go and Python declare their own native `extern`
slices/containers in `*_go.sk` and `*_python.sk` instead of `Array` / `offset`):

```sk library
@opaque
@own
@holds
extern struct Array<T>
extern struct Any
extern fn all(a: *Array<T>) -> []T // and of a *mut one
extern fn resize(a: *mut Array<T>, count: usize) // what it adds is zeros
extern fn takeAt(a: *mut Array<T>, i: usize) -> T
extern fn copy(to: []mut T, from: []T)
extern fn offset(p: *T, i: usize) -> *T // and of a *mut one
extern fn any(p: *mut T) -> Any
extern fn as<T>(x: Any) -> ?*mut T
extern fn swap(a: *mut T, b: *mut T)
extern fn take(from: *mut T) -> T
extern fn take(from: ?*mut T) -> ?T
```
