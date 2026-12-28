# Shiton

The language of the system's services and of its own compiler, in files `.sk`.
It reads like Python, is made wasm, Go or Python, and collects its heap with a
GC.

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
        path   = "/a".all()
        status = 404

    need(h.size == 0 and h.verb.size() == 0)
    need(h.failed()) // failed(&h)

    h.status = 200

    need(not h.failed())

    other = Hit("GET".all(), h.path, 200, 512) // or all of them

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

    loop:
        if n % 3 == 0:
            return n

        n += 5
```

Headers are `if`, `else`, `for`, `while`, `loop`, `when`, `step`,
`block`, `defer`, `unsafe`, `fn`, a value `T:` and a call `f(x):`. `step` runs its updates
at the end of its block, and variables updated by `step` are not modified inside
its body. A nameless `block:` opens a scope without a label. There are four
things to do with a block, and each works with every header, in any mix:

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
    if hits.size() for h in hits if h.failed() block _ marks.pushBack('!')

    while marks.size() % 8 block _ marks.pushBack('.')

    defer marks.pushBack(']')
    defer marks.pushBack(')')
    defer marks.pushBack('>')
```

`defer` runs its body when the enclosing block ends, in LIFO order. `block _`, a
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

    need(kind.is("theirs"))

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


fn sumOf(words: []Str) -> u32:
    n = u32(0)

    for word in words block next:
        n += word.all().number() else: // n is as it was
            break next

    return n


fn numbersOf(words: []Str) -> u32:
    for word in words block next:
        yield word.all().number() else:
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
    need(portOf("80".all()) == 80 and portOf(text) == 8080)
```

When a value was asked for, such an `else` has to leave, and it leaves as any
block does: the function, a turn of a loop, a block around it.

### A header of your own

A `fn` that is last in a call goes under it, so a function that takes one is a
header like the others:

```sk
fn deeper(depth: *mut u32, what: fn()):
    *depth += 1

    defer *depth -= 1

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
        path   = "/".all()
        size   = size
        status = block if passed > 1 break 200 else break 500

    need(h.failed())

    // Each turn: the body, then its defers, then the step.
    said: Buffer

    for x in halves(20) if x % 2 == 0 step said.append(x) defer:
        said.pushBack(' ')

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

    while i < hits.size():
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
| `try`/`finally`, `defer` | `defer ...` |
| `if let`, `guard let` | `if x = f():`, `x = f() else:` |
| `a ?? b`, `f() or return b` | `return a else:`, `break a else:` |
| a callback at the end, `f(x) { ... }` | `f(x) fn(): ...` |
| `with x:`, a macro with a body | a function that takes a `fn()` |
| `#if`, `if constexpr` | `when ...:` |

### On the line

- After a header, what goes on is a word of the language, or `block _`. After
  one that is over by itself, `else`, `loop`, `block name`, `defer`, `unsafe`,
  `fn(...)`, it is anything.
- What leaves, `return`, `yield`, `throw`, `break`, has a line of its own, where
  it is seen. The exceptions are a function that is all on one line, and
  brackets.
- `else` belongs to what stands in its column. An `if` that went on from
  something else has none, but for `x = block if`.
- A file has one form, and `shiton fmt` writes it: lines of 80 characters, columns
  as gofmt has them, two empty lines around a function. A file not in it does
  not compile.

## What may not be there

A `?T` is a `T` or `null`, for any `T`. It is a `T` only after a look:

```sk
fn lengthOf(path: ?[]u8) -> usize:
    if p = path:
        return p.size()

    return 0


fn maybes():
    need(lengthOf(null) == 0 and lengthOf("/a".all()) == 2)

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
    h = parsed("GET / 200 512".all()) else:
        fatal("it is right")

    need(h.size == 512)

    why = block:
        parsed("GET / x 512".all()) else e:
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
fn put(to: *mut Buffer, text: Str) to.append(text)
fn put(to: *mut Buffer, bytes: []u8) to.append(bytes)


fn put(to: *mut Buffer, h: *Hit):
    to.put(h.path)
    to.put(" ")
    to.put(h.status)


fn put(to: *mut Buffer, items: []T):
    for i in range(items.size()):
        if i:
            to.put(", ")

        to.put(&items[i])


fn puts():
    text: Buffer

    hits = [2]Hit:
        [0] = Hit("GET".all(), "/a".all(), 200, 1)
        [1] = Hit("GET".all(), "/b".all(), 404, 2)

    text.put(hits.all())
    need(text.all().is("/a 200, /b 404"))
```

A function with no name takes its types from its place. It sees the locals
around it, and changes them:

```sk
fn sort(s: []mut T, before: fn(a: T, b: T) -> bool):
    for i in range(1, s.size()) for j in range(i) if before(s[i], s[j]):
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

`defer` schedules cleanup to run when the enclosing block leaves — on normal
exit, `return`, `throw`, `break`, or before a `tail` call — in reverse order:

```sk
fn quoted(to: *mut Buffer, text: Str):
    to.put("[")

    defer to.put("]")

    if text.is("none"):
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


const SAMPLE = "GET / 200 512\nGET /a 404 9\nno line\nPOST /b 200 64"


fn sequences():
    all = SAMPLE.all()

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

Leaving the body of a `for` ends the function it goes through too, running its
`defer`s. An error of `f(x)` is thrown where `f(x)` is written, and who goes
through it need not say that it throws.

## What is made

```sk
@vec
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

    ages: Map<Str, u32>

    ages["ada"] = 36 // ages.put("ada", 36)

    age = ages["ada"] else fatal("missing") // ages.get("ada")

    need(age == 36 and ages["none"] == null)
```

`T(...)` and `for y in x` are calls of `construct` and `each`. Indexing on a
`struct` or `union` is explicit: mark it `@vec` for `x[i]` via `*x.at(i)`
(returning `*T` or `*mut T`), or `@map` for `x[k]` via `x.get(k)` and `x[k] = v`
via `x.put(k, v)`. `Vec`, `Map`, `HashMap` and `Buffer` are written this way, in
`lib/sk`.

What goes by a number is a table:

```sk
enum:
    GET
    POST
    OTHER


const VERBS = [2]Str:
    [GET]  = "GET"
    [POST] = "POST"


const RULES = [3]?fn(h: *Hit) -> bool:
    [GET]  = failed
    [POST] = fn(h) return h.size == 0


fn verbOf(h: *Hit) -> u32:
    for i in range(VERBS.size()) if h.verb.is(VERBS[i]):
        return i

    return OTHER


fn isWrong(h: *Hit) -> bool:
    rule = RULES[verbOf(h)] else:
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
    else when T == Str or sizeof(T) == 8:
        return 8

    return 4


fn chosen():
    need(width(u8(1)) == 1 and width(u64(1)) == 8 and width("a") == 8)

    how = block when sk.wasm break "wasm" else break "host"

    when sk.wasm if width(u16(1)) == 4:
        need(how.is("wasm"))
```

- It asks for a flag, `sk.wasm`, for a `const`, for the size of a type, and
  whether two types are one. In a way not taken nobody looks at names or types.
- `// sk:build wasm and not host`, as the first line of a file, says of which
  programs the file is. `--flag NAME` raises a flag.
- `embed("told.bin")` is the bytes of a file, in the program.

## Memory

Pointers (`*T`, `*mut T`), slices (`[]T`), and closures (`fn(...)`) are unified
and garbage-collected: any type `T` can be created by value or on the heap with
`new T`, and any pointer, slice, or closure may be returned from functions or
stored in globals, structs, and containers. There is no `delete` or `destroy`.

On linear-memory (wasm) targets, interprocedural escape analysis keeps
non-escaping locals, slices, and closure environments on the stack with zero
allocations, and automatically heap-allocates values whose addresses escape
(including per-iteration allocations inside loops).

```sk
fn makeCounter(start: u32) -> fn() -> u32:
    n = start

    return fn() -> u32:
        n += 1

        return n
```

`Vec<T>`, `Map<K, V>`, and `HashMap<K, V>` are reference-header handles: copying
a constructed container shares its backing header (and `clear()` clears in
place), while a zero-initialized container allocates lazily on first write.
`Str` is an immutable byte string.

```sk
struct Page:
    path: Str
    hits: u32
    last: ?*Page


var NEWEST: ?*Page


fn seen(pages: *mut Map<Str, *mut Page>, path: []u8):
    p = pages[path] else:
        made = new Page:
            path = Str(path)
            last = NEWEST

        NEWEST           = made
        pages[made.path] = made

        return

    p.hits += 1


fn collected():
    pages = Map<Str, *mut Page>()
    alias = pages

    for h in hitsOf("GET /a 200 1\nGET /b 200 1\nGET /a 200 1".all()):
        alias.seen(h.path)

    a = pages.get("/a".all()) else:
        fatal("no page")

    need(pages.size() == 2 and a.hits == 1)

    last = NEWEST else:
        fatal("no page")

    need(last.path.is("/b") and last.last == a)
```

- Pointers into the middle of heap objects (struct fields, array elements,
  slices) are tracked by the GC, so the collector can relocate live objects
  freely while updating interior pointers.
- The kernel collects the heap (`bin/vm/gc.go`). Mostly it looks only at what is
  new. When there is twice as much as lived the last time, what lives is moved
  close together, so there are no holes, and the rest is given back. Services
  may call `gcManual(true)` and run `gcCollect()` / `gcCollectIf(bytes)` between
  requests.

## Unions

A `union` is one of its variants, with a tag before the payload: its size is
that of the tag plus the largest variant, aligned to both.

```sk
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

        return h.path.size() >= p.size() and h.path.part(0, p.size()).same(p)

    if size = r.over:
        return h.size > size

    if pair = r.both:
        return takes(&pair.a, h) and takes(&pair.b, h)

    return false


fn ruled():
    under = Rule:
        under = "/a"

    over = Rule:
        over = 100

    rule = Rule:
        both = new Both(under, over)

    all = "GET /a 200 512\nGET /a 200 9\nGET /b 200 512".all()

    need(total(h.size for h in hitsOf(all) if rule.takes(&h)) == 512)

    if pair = rule.both:
        need(pair.a.over == null)
```

- Variant 0 is the zero value of a `union`, when its type has zeros. An empty
  variant has type `Unit`, and its value is `Unit()`.
- `u.v` is a `?T` (read by value). Taking `&u.v` is forbidden: reassigning `u`
  would cause type confusion through the pointer; put large or mutable payloads
  behind `*T` / `*mut T`.
- A union is made with one variant (`Rule:\n    over = 100`) or by zeroing when
  variant 0 has zeros; `u.v = x` is not allowed — assign the whole union.

## Interfaces

An `interface` names a set of methods (and may embed other interfaces). Any type
with matching functions satisfies it lazily by duck typing when constructed
explicitly with `I(&x)`:

```sk
interface Sizer:
    fn sizeOf(s: *Sizer) -> usize


struct PrefixReader:
    head:   BytesReader
    closed: bool


fn read(r: *mut PrefixReader, buf: []mut u8) -> usize return r.head.read(buf)
fn close(r: *mut PrefixReader) r.closed = true
fn sizeOf(r: *PrefixReader) -> usize return r.head.data.size()
fn measure(s: Sizer) -> usize return s.sizeOf()


fn drainAndClose(rc: ReadCloser) throws -> Buffer:
    defer Closer(rc).close()

    return readAll(Reader(rc))


fn streamed():
    src = PrefixReader(BytesReader("hello".all()), false)

    need(measure(Sizer(&src)) == 5)

    out = drainAndClose(ReadCloser(&src)) else fatal("stream")

    need(out.all().is("hello") and src.closed)

    dst: Buffer

    src2 = BytesReader("world".all())

    n = copy(Writer(&dst), Reader(&src2)) else fatal("copy")

    need(n == 5 and dst.all().is("world"))

    maybeR: ?Reader

    need(maybeR == null)

    maybeR = Reader(&src2)

    need(maybeR != null)
```

```sk wrong
// needs a *mut
fn badMut(s: *PrefixReader) -> Reader:
    return Reader(s)
```

```sk wrong
// no Reader of zeros
fn badZero():
    r: Reader

    _ = r
```

- A method taking `*mut I` makes the interface mutating (`I(&x)` requires
  `*mut T`); an interface whose methods all take `*I` or `I` accepts `*T` (and
  `*mut T`).
- Satisfaction is checked lazily on `I(&x)` by compiling a synthetic thunk per
  slot calling `self.m(args...)`: a non-throwing function satisfies a `throws`
  interface method automatically.
- Embedded interfaces narrow by value with zero allocation (`Reader(rc)`,
  `Closer(rc)`).
- Interfaces have no zero value (`r: Reader` without initialization is an error)
  and no `==` between values (only `== null` / `!= null` on `?I`). On wasm an
  interface is `(vtable, data)` (8 bytes, `?I` uses `vtable == 0` for `null`);
  in Go it compiles directly to a native Go `interface`.
- Standard streaming I/O lives in `lib/sk/io.sk` (`Reader`, `Writer`, `Closer`,
  `ReadCloser`, `WriteCloser`, `ReadWriteCloser`, `BytesReader`, `Buffer.write`,
  `copy`, `readAll`, `writeAll`) and `lib/sk/file.sk` (`File`).

## C

Everything of C's is said by `c.`: functions, constants, structs, `errno`.
`c.py` reads them from the headers with clang, so there is nothing to declare.

```sk
fn opened(path: Str) throws -> i32:
    z = cBytes(path)

    unsafe:
        fd = c.open(z.all().items(), c.O_RDONLY | c.O_CLOEXEC)

        if fd < 0:
            throw c.errno

        return fd


fn ofC():
    why = block:
        fd = opened("/no/such") else e:
            break e

        defer unsafe c.close(fd)

        break 0

    need(why == c.ENOENT)

    fd = opened("/dev/null") else:
        fatal("no /dev/null")

    defer unsafe c.close(fd)

    event = c.epoll_event: // a struct of C's, by its fields
        events = c.EPOLLIN

    unsafe:
        event.data.fd = fd

        need(event.data.u32 == u32(fd))

    row = [3, 1, 2]

    unsafe c.qsort(cast<*mut u8>(&row), 3, sizeof(i32), upwards)

    need(row[0] == 1)


fn upwards(a: ?*u8, b: ?*u8) -> i32 return asked(a) - asked(b)


fn asked(p: ?*u8) -> i32:
    at = p else:
        return 0

    unsafe:
        return *cast<*i32>(at)
```

A pointer from C may be null, so it is a `?*T`. Calls into C, C variables and
macros (`c.errno`), C union fields, `cast`, and `@unsafe` functions such as
`Span(p, n)` / `MutSpan(p, n)` / `offset(p, i)` are only allowed inside
`unsafe` blocks or `@unsafe` functions.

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
            all[x] = 1

    counts = Vec(Count(x, n) for x, n in all)

    counts.all().sort fn(a, b) return a.hits > b.hits

    return counts


fn report(log: []u8, to: *mut Buffer):
    counts = counted(h.status for h in hitsOf(log))
    n      = u32(0)

    for x in counts step n += 1:
        if n block _ to.put(", ")

        to.put(x.of)

        often = block if x.hits > 1 break " often" else break " once"

        to.put(often)


@entry
fn main(args: []Str) -> i32:
    hits = [
        Hit("GET".all(), "/".all(), 200, 512),
        Hit("GET".all(), "/a".all(), 404, 9),
        Hit("POST".all(), "/b".all(), 200, 900)
    ]

    need(args.size() == 1)
    first()
    need(headers([1, 2]) == 24)
    leaves()
    leavesToo()

    marks: Buffer

    folded(hits.all(), &marks)
    need(marks.all().is("!.......>)]"))
    values(&hits[1], hits.all())
    steps("a b c".all())
    elses("x".all())
    need(firstBad1(hits.all()) == 9 and firstBad2(hits.all()) == 9)
    need(firstBad(hits.all()) == 9 and total(badOnes(hits.all())) == 9)
    ownHeaders()
    mixed(hits.all())
    need(ratio1(6, 2) == 3 and ratio2(6, 2) == 3)
    need(ratio1(6, null) == 0 and ratio2(null, 2) == 0 and ratio2(6, 0) == 0)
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
    marks.clear()
    report("G /a 200 1\nG /b 404 1\nG /c 404 1\n".all(), &marks)
    need(marks.all().is("404 often, 200 once"))

    cnt = makeCounter(10)

    need(cnt() == 11 and cnt() == 12)
    collected()
    ruled()
    streamed()
    ofC()

    return 0
```

## The rules no example shows

### Names, calls, numbers

- Globals (`var`, `const`, and `enum` members) must be `UPPER_SNAKE_CASE`
  (`XYZ_ABC`); locals and parameters must be `camelCase` (with an optional
  trailing `_` for keyword escapes, or `_` alone).
- `type Iter<T> = ...` names a type. `a, b = f()` takes a value of several
  apart, and so does `for a, b in`.
- A number is not made of another type to fit a call. In `x += f()`, `x` is read
  after `f()`.
- `usize` is `u32`. Operators bind as in Python. A `f64` is only given on.
- `tail f(x)` is a last call; pending `defer`s run before the call, escaping
  local addresses passed to `f` are heap-allocated automatically, and in
  Wasm/AOT it lowers to `return_call` / `return_call_indirect` and an x86-64
  tail jump (`JMP`).
- `@inline` puts a function where it is called, and `@cold` keeps it out of
  there. One `-> Never` is cold.
- `@unsafe` marks a function whose callers must be inside `unsafe`. The body of
  an `@unsafe` function is itself an unsafe context; `@entry` cannot be
  `@unsafe`; an `@unsafe` function cannot be taken directly as a `fn(...)`
  value (wrap it in a lambda with `unsafe`).
- Above a `struct` or `union`: `@opaque` limits all field access and struct
  literals to its own file; `@vec` enables `x[i]` (including assignment and `&`)
  via `at(x, i) -> *T / *mut T`; `@map` enables `x[k]` via `get(x, k)` and
  `x[k] = v` via `put(x, k, v)`. `@vec` and `@map` are mutually exclusive.
- A program's entry point is any function marked `@entry` with signature
  `fn(args: []Str) -> i32` (at most one per program).
- A function with no `-> T` infers its return (or yielded) type from all its
  `return`/`tail` (or `yield`) statements, or `Unit` (0 bytes, constructed with
  `Unit()`) when it has none. Recursive functions whose result is used before
  they finish state `-> T`, and `-> Never` is always written explicitly.
- `fn f() throws -> T` returns the `@intrinsic("error")` type (`Error<T>` in
  `core.sk`), constructed via `@intrinsic("error.ok")` / `@intrinsic("error.why")`
  and read via `value(&e) -> ?T` and `error(&e) -> Errno` (`core.sk` defines
  `Error<T>` as a tagged `union`, though any `struct` or `union` implementing
  those hooks and methods works). Any type with `value` (and `error`, when named)
  works with `else`. A throwing yielding function or comprehension produces
  `TryIter<T> = fn(put: fn(x: T) -> bool) throws`.

### Blocks and `defer`

- Numeric literals have no type and fit any integer type they are in range of;
  use `u32(1)`, `?u32(1)` or `block -> u32:` to state a type explicitly.
- The type of a block's value is that of its place, or said with `block -> ?u32:`.
  Without one it is that of the `break` that takes all the others: `n` and
  `null` are a `?*T`.
- `defer` runs in LIFO order when its enclosing block leaves (normal exit,
  `break`, `return`, `throw`, or before `tail`). A `defer` body may not
  `return`, `yield`, `tail`, `throw`, call a throwing function without `else`,
  or `break` out of an enclosing block.
- An `else` of a call that throws is for the error alone: of `throws -> ?T`
  there is a `?T` after it. A `tail` has no `else`.
- With a name it is `break name x`. In a block with no name, `break x` is of the
  nearest one.

### Functions with no name

- `return` is its own. Without `-> T`, the result is the common type of all its
  `return` statements (or `Unit` when there are none). Where the place says no
  types, the function does: `fn(a: u32) -> u32`.
- Capturing closures may be returned or stored anywhere; non-capturing lambdas
  compile as plain top-level functions with no environment.
- An error in it is allowed only when its type `throws` (`fn(a) throws`).
- It has no `yield` and no `break` out of it. In brackets it has no block.

### `for` and `yield`

- A slice and a `Vec` give copies of the items there were at the start.
- What is yielded may be a pointer to a local (automatically heap-allocated if
  the loop body lets it escape). A function that yields may go through itself.
- A throwing comprehension `g(x) for x in s` has type `TryIter<T>`, and its
  errors are returned by the function iterating over it.
- `iter(next)` is what `next() -> ?T` gives, until it gives null.

### What is made

- `T(a, b)` is zeros, and then the `construct` that takes these. One of all the
  fields is there without being written. The letters of a `T` are said by the
  arguments.
- One of a type with a `*T` in it gives that first, `x.at = p`, before anything
  else.

### `when`

- What is after a `when` that leaves is its other way. There is no `when` around
  a function: that is two files with a `// sk:build` each.
- The compiler raises `go`, `python`, or `wasm` by what it makes; `kernel` for
  wasm; and `host` when no `--c` says what C has. A flag that nobody raised is
  false.

### Memory

- Operations where the compiler trusts the programmer require an unsafe context
  (`unsafe:` block, single-line `unsafe stmt`, `defer unsafe stmt`,
  `block unsafe break expr`, or the body of an `@unsafe` function):
  - `cast<*T>(p)`, `cast<*mut T>(p)`, and `cast<usize>(p)`;
  - calling C functions (`c.foo(...)` or through a `c.fn(...)` value), reading
    or writing C variables/macros (`c.errno`, `c.environ`), non-zero C pointer
    constants (`c.MAP_FAILED`, `c.SIG_IGN`), accessing C union fields or C
    flexible array fields (plain C structs and integer/string C constants are
    safe);
  - calling any `@unsafe` function, including `Span(p, n)`, `MutSpan(p, n)`,
    `offset(p, i)`, `fromC(p)`, `Array.resizeRaw`, `Fam.items`,
    `Fam.resizeRaw`, and `rawZero`/`rawFill`/`rawCopy`.
  - A lambda (`fn(...) ...`) inside `unsafe:` or `@unsafe fn` does not inherit
    the unsafe context.
- `new T`, `new T(args...)`, and `new T:` allocate any non-`Never`, non-opaque-C
  type `T` on the GC heap (including primitives, arrays, structs, unions, and
  generic type parameters). Any type can be used both by value and via `new`.
- `Vec<T>` is a flat dynamic array with Go-slice-like rebinding semantics (a
  single 4-byte `Fam<VecHead, T>` pointer to `[cap, count | items...]` on wasm,
  a native `[]T` in Go, and a native `list`/`bytearray` in bootstrap Python):
  size-mutating operations (`pushBack`, `append`, `resize`, `fill`, `cut`,
  `clear`) rebind the `Vec<T>` in place through `*mut Vec<T>` when reallocating,
  so copies made via `b = a` must not be relied on across mutations (pass
  `*mut Vec<T>` to share, or `Vec(v.all())` to clone).
- `Map<K, V>`, `HashMap<K, V>`, and `Ring<T>` are reference-header containers:
  `Map<K, V>()`, `HashMap<K, V>()`, and `Ring<T>(cap)` allocate an immediately
  shareable header, while zero-initialized containers allocate lazily on first
  write. `clear()` mutates the header in place.
- Synchronous C calls accept any pointer (syscalls do not trigger GC);
  `cast<usize>(p)` remains an unsafe cast.
- `Str` is an immutable byte string (string literals `"..."` and `Str(bytes)`):
  a value type (a single 4-byte `Fam<StrHead, u8>` pointer on wasm — compile-time
  deduplicated in `.rodata` for literals and GC-allocated for dynamic strings —
  native `string` in Go, `bytes` in Python). String literals may contain `\0`.
- A key of a `Map` has a `hash(key)` and a `same(key, another)`. A `for` goes
  through a `Map` in the order its keys came; `HashMap<K, V>` is an unordered
  hash table (`size`, `has`, `get`, `put`, `remove`, `clear`, no `each` or
  `find`) lowered to native `map` in Go and `dict` in Python. Both support
  `m[k]` (`m.get(k) -> ?V`) and `m[k] = v` (`m.put(k, v)`).
- The code looks at each address anew after a call, for there may be less memory
  by then: `aot --shrinks`, which the kernel says for what imports
  `__kernel_gc_new`.

### C

- A number goes where C takes a wider one. A constant has no type and is of any
  it fits.
- C's `void*` is `*mut u8` (`const void*` and `const char*` are `?*u8`); use
  `cast<*mut u8>(...)` for pointers to other types, `cBytes(s)` to pass a
  null-terminated buffer to C, and `@unsafe fromC(p)` to read one back. It is
  given a function that has a name.
- A union's fields are in one place, bits are read and given by `=`, and `char
  name[]` is a pointer to its first.
- There is no call of what is only in a header, `htons`, nor of `setjmp`. What
  `c.py` has no word for is in `absent`, with the reason.

### Go and Python

A program is made one file of Go or of Python too: wasm and Go are the primary
targets, while the Python backend exists for bootstrapping the compiler (so
minor semantic differences on Python, such as `Vec` aliasing, are acceptable as
long as bootstrap works). Of C they have what `rt.go` and `rt.py` say,
`c__open` for `c.open`, and no structs. The size of anything but a number is an
error there, and so is a `cast`, but between a string and its bytes.

### What the compiler asks of a library

It adds nothing to a program: `lib/sk` is given to it as any file, and another
may be in its place. It looks for `construct`, `at`, `each`, `Error<T>`, and a
type `fn(put: fn(x: T) -> bool)` where the form that needs one is used. `lib/sk`
is layered by target using `// sk:build`:

- **Layer 0 (core):** `core.sk`, `core_generic.sk` / `core_python.sk`, `wasm.sk`.
- **Layer 1 (OS, raw memory, GC):** `os_kernel.sk` / `os_host.sk`,
  `mem_wasm.sk` / `mem_generic.sk`, `gc_kernel.sk` / `gc_other.sk`.
- **Layer 2 (memory model & `Array` / `Fam`):** `array_generic.sk` (wasm),
  `fam_generic.sk` (wasm), `array_vec.sk` (Go / Python over native `Vec`).
- **Layer 3 (`Span` / `MutSpan`):** `span_generic.sk` (wasm), `span_go.sk`
  (native Go `[]T`), `span_python.sk` (native Python), `span_ops.sk`,
  `span_common.sk`.
- **Layer 4 (containers & strings):** `vec_generic.sk` / `vec_go.sk` /
  `vec_python.sk` / `vec_ops.sk` / `vec_common.sk`, `map_generic.sk` /
  `map_python.sk`, `hashmap_generic.sk` / `hashmap_go.sk` / `hashmap_python.sk`,
  `hash_generic.sk` / `hash_python.sk`, `str_generic.sk` / `str_common.sk` /
  `str_go.sk` / `str_python.sk`, `ring.sk`.
- **Layer 5 (OS & I/O services):** `io.sk`, `file.sk`, `dir.sk`, `net.sk`,
  `process.sk`, `time.sk`.

What a target makes itself and library-implemented hooks called by the compiler
are both declared explicitly with `@intrinsic("id")`: bodyless `fn` and
fieldless `struct` declarations (always opaque, with no visible fields;
accessors like `size()` and `items()` are bodyless `@intrinsic` functions) are
implemented by the compiler, while `@intrinsic("id")` on a `fn` with a body, a
`struct`/`union` with fields, or a `var` binds a library-implemented hook (such
as `@intrinsic("error")`, `@intrinsic("trap.byZero")`, `@intrinsic("gc.heap")`,
`@intrinsic("gc.new")`). Generic / wasm (Go and Python declare their own native
`@intrinsic` slices/containers in `*_go.sk` and `*_python.sk` instead of
`Array` / `offset`):

```sk library
@intrinsic("array")
struct Array<T>

@intrinsic("fam")
struct Fam<S, T>

@intrinsic("array.all")
fn all(a: *Array<T>) -> []T // and of a *mut one

@intrinsic("array.resizeRaw")
@unsafe
fn resizeRaw(a: *mut Array<T>, count: usize)

@intrinsic("fam.head")
fn head(f: *Fam<S, T>) -> ?*S // and of a *mut one

@intrinsic("fam.items")
@unsafe
fn items(f: *Fam<S, T>, h: *S) -> *T // and of a *mut one

@intrinsic("fam.resizeRaw")
@unsafe
fn resizeRaw(f: *mut Fam<S, T>, had: usize, count: usize)

@intrinsic("copy")
fn copy(to: []mut T, from: []T)

@intrinsic("ptr.offset")
@unsafe
fn offset(p: *T, i: usize) -> *T // and of a *mut one

@intrinsic("swap")
fn swap(a: *mut T, b: *mut T)
```
