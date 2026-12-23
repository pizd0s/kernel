# What a program of Shiton stands on, as Python: it is the first part of each
# file bin/shiton/python.sk writes. What ends in __ or has c__ before it is ours: no
# name of a program is so.
#
# A number is an int, whose operators are looked at where they are written. A
# struct, an [N]T and an Array are things that are changed where they are, so a
# pointer to one is it; a pointer to anything else has where that is, and v is
# what is there. What may be none is None, or itself.
import os
import re
import sys
import threading


# ---- the end of a program ---------------------------------------------------


def ended__(status):
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(status)


def stop__(text):
    """Of what the language does not let be, as a wasm has it: status 134 is an
    abort's."""
    os.write(2, b"sk: " + text.encode() + b"\n")
    ended__(134)


def over__(*_):
    stop__("a number does not fit")


def outside__(at, count):
    stop__("%d of %d" % (at, count))


# ---- numbers ----------------------------------------------------------------


def signed__(x, bits):
    x &= (1 << bits) - 1
    return x - (1 << bits) if x >> bits - 1 else x


def some__(x):
    return x or stop__("a division by 0")


def by__(x, bits):
    return x if 0 <= x < bits else stop__("a shift by more than there is")


def quotient__(a, b, bits):
    if b == 0 or b == -1 and a == -1 << bits - 1:
        stop__("a division by 0") if b == 0 else over__()

    return a // b if (a < 0) == (b < 0) else -(-a // b)


def rest__(a, b, bits):
    return a - quotient__(a, b, bits) * b


# ---- pointers to what is changed by being another ---------------------------


class Box__:
    """A local a pointer is to."""
    __slots__ = ("v",)

    def __init__(self, v):
        self.v = v


class Field__:
    __slots__ = ("of", "name")

    def __init__(self, of, name):
        self.of, self.name = of, name

    @property
    def v(self):
        return getattr(self.of, self.name)

    @v.setter
    def v(self, value):
        setattr(self.of, self.name, value)

    def __eq__(self, other):
        return isinstance(other, Field__) and self.of is other.of and self.name == other.name


class Item__:
    __slots__ = ("of", "at")

    def __init__(self, of, at):
        self.of, self.at = of, at

    @property
    def v(self):
        return self.of[self.at]

    @v.setter
    def v(self, value):
        self.of[self.at] = value

    def __eq__(self, other):
        return isinstance(other, Item__) and self.of is other.of and self.at == other.at


# ---- things ----------------------------------------------------------------
#
# How deep one is, is in how many [N] there are structs.


class Thing__:
    """A struct: things__ are the names of its fields that are things, and how
    deep each is."""
    __slots__ = ()
    things__ = {}


class Array__(Thing__):
    """An Array<T>: another list as it is made larger."""
    __slots__ = ("a",)

    def __init__(self, a):
        self.a = a

    def copy__(self):
        return Array__(self.a)

    def set__(self, x):
        self.a = x.a


def put__(to, x, deep):
    """What a thing is, put in another."""
    if deep:
        for a, b in zip(to, x):
            put__(a, b, deep - 1)
    elif isinstance(to, Thing__):
        to.set__(x)
    else:
        to[:] = x


def swap__(a, b, deep):
    if a is b:
        return

    if deep:
        for x, y in zip(a, b):
            swap__(x, y, deep - 1)
    elif isinstance(a, Thing__):
        for name in a.__slots__:
            x, y = getattr(a, name), getattr(b, name)

            if name in a.things__:
                swap__(x, y, a.things__[name])
            else:
                setattr(a, name, y)
                setattr(b, name, x)
    else:
        a[:], b[:] = b[:], a[:]


def taken__(a, zero, deep):
    swap__(a, zero, deep)
    return zero


def swapValues__(a, b):
    a.v, b.v = b.v, a.v


def takenValue__(a, zero):
    was, a.v = a.v, zero
    return was


def filled__(of, *parts):
    for at, x in parts:
        of[at] = x

    return of


def all__(x):
    return x[:]


def made__(construct, x, *args):
    construct(x, *args)
    return x


def madeOrEnded__(end, construct, x, *args):
    try:
        construct(x, *args)
    except BaseException:
        end(x)
        raise

    return x


# ---- slices -----------------------------------------------------------------


class Slice__:
    __slots__ = ("a", "o", "n")

    def __init__(self, a, o, n):
        self.a, self.o, self.n = a, o, n


NONE__ = Slice__(b"", 0, 0)


def part__(s, off, count):
    if off + count > s.n:
        outside__(off + count, s.n)

    return Slice__(s.a, s.o + off, count)


def item__(s, at):
    """Where one is of what is no thing."""
    return Item__(s.a, s.o + at) if at < s.n else outside__(at, s.n)


def items__(s):
    return Item__(s.a, s.o) if s.a is not NONE__.a and len(s.a) else None


def sliced__(p, count):
    return Slice__(p.of, p.at, count) if p is not None else Slice__(b"", 0, count)


def copy__(to, of):
    if of.n > to.n:
        outside__(of.n, to.n)

    to.a[to.o:to.o + of.n] = of.a[of.o:of.o + of.n]


def copyThings__(to, of, copy, deep):
    """A thing stays where it is, for who has a pointer to it; deep is None of
    what only has some in it."""
    if of.n > to.n:
        outside__(of.n, to.n)

    new = [copy(x) for x in of.a[of.o:of.o + of.n]]

    if deep is None:
        to.a[to.o:to.o + of.n] = new
    else:
        put__(to.a[to.o:to.o + of.n], new, deep + 1)


def array__(a):
    return Slice__(a, 0, len(a))


def resize__(array, count, zero):
    more = count - len(array.a)
    array.a = array.a[:count]

    if more > 0:
        array.a.extend(bytes(more) if type(array.a) is bytearray else [zero] * more)


def resizeThings__(array, count, make, copy):
    """What is there is another too: a slice may be of what there was."""
    array.a = [copy(x) for x in array.a[:count]]
    array.a.extend(make() for _ in range(count - len(array.a)))


def bytesOf__(text):
    return Slice__(text, 0, len(text))


def text__(p):
    """A string of C's from where its first byte is."""
    return bytes(p.of[p.at:p.of.index(0, p.at)])


def as__(x, of):
    return x if type(x) is of else None


# ---- errors -----------------------------------------------------------------


class Error__(Exception):
    """One that a function throws, to who calls it."""
    def __init__(self, error):
        self.error = error


class Flown__(Exception):
    """One of what a function made and gave to another, which is thrown where it
    was made: no else on the way is of it."""
    def __init__(self, error, of):
        self.error, self.of = error, of


# ---- what a for goes through ------------------------------------------------


class Iter__:
    """An Iter<T>: each for begins it anew."""
    __slots__ = ("make", "args")

    def __init__(self, make, *args):
        self.make, self.args = make, args

    def __iter__(self):
        return self.make(*self.args)

    def __call__(self, put):
        for x in self:
            if put(x):
                return


def thrown__(maker, make, *args):
    """What a function that throws yields, for one who does not know of it."""
    try:
        yield from make(*args)
    except Error__ as e:
        raise Flown__(e.error, maker) from None


# ---- what is C's: as much as there is here ----------------------------------


c__errno = Box__(0)


def c____errno_location():
    return c__errno


def tried__(call, *args):
    """A call of the system's: -1 and why, when it does not."""
    try:
        return call(*args)
    except OSError as error:
        c__errno.v = error.errno
        return -1


def form__(form, args):
    """What printf makes of a form: of numbers, strings and characters."""
    args = iter(args)

    def one(m):
        if m[1] == b"%":
            return b"%"

        x = next(args)
        return (b"(null)" if x is None else x) if m[1] == b"s" else bytes([x]) if m[1] == b"c" else b"%x" % x if m[1] == b"x" else b"%d" % x

    return re.sub(rb"%[lzh]*([%scdux])", one, form)


def c__dprintf(fd, form, *args):
    return tried__(os.write, fd, form__(form, args))


def c__snprintf(to, count, form, *args):
    text = form__(form, args)

    if count:
        kept = text[:count - 1] + b"\0"
        to.of[to.at:to.at + len(kept)] = kept

    return len(text)


def c__exit(status):
    ended__(status & 0xff)


def c__abort():
    ended__(134)


def c__strlen(text):
    return len(text)


def c__atoi(text):
    return int(text)


def c__abs(x):
    return abs(x)


def c__strerror(error):
    return Item__(bytearray(os.strerror(error).encode() + b"\0"), 0)


def c__memchr(p, byte, count):
    at = p.of.find(byte, p.at, p.at + count) if p else -1
    return Item__(p.of, at) if at >= 0 else None


def c__open(path, flags, *mode):
    return tried__(os.open, path, flags, *mode)


def c__close(fd):
    return tried__(lambda: os.close(fd) or 0)


def c__read(fd, to, count):
    got = tried__(os.read, fd, count)

    if got == -1:
        return got

    if got:
        to.of[to.at:to.at + len(got)] = got

    return len(got)


def c__write(fd, of, count):
    return tried__(os.write, fd, bytes(of.of[of.at:of.at + count]) if count else b"")


# ---- the program ------------------------------------------------------------


class Globals__:
    pass


G__ = Globals__()


def run__(main):
    """The program: what it calls may be deep in one another."""
    def run():
        try:
            ended__(main(Slice__([os.fsencode(arg) for arg in sys.argv], 0, len(sys.argv))) & 0xff)
        except BaseException:
            sys.excepthook(*sys.exc_info())
            ended__(70)

    sys.setrecursionlimit(1 << 20)
    threading.stack_size(1 << 28)
    thread = threading.Thread(target=run)
    thread.start()
    thread.join()


# ---- shiton ----


# main.sk:266
def main__1(args):
    status = 0
    if ((args.n > 2) and is__1(bytesOf__(args.a[args.o + (n__ if (n__ := 1) < args.n else outside__(n__, args.n))]), b'--style')):
        status
    if ((args.n > 2) and is__1(bytesOf__(args.a[args.o + (n__ if (n__ := 1) < args.n else outside__(n__, args.n))]), b'--check')):
        t__2 = rest__1(args, 2)
        try:
            got__1 = program__1(t__2)
        except Error__ as e__3:
            return 1
        return 0
    if ((args.n > 4) and is__1(bytesOf__(args.a[args.o + (n__ if (n__ := 1) < args.n else outside__(n__, args.n))]), b'--name')):
        t__5 = rest__1(args, 1)
        try:
            got__4 = program__1(t__5)
        except Error__ as e__6:
            return 1
        return 0
    for line in each__1(array__(G__.usage)):
        said__1(b'', line)
    return 2


# core.sk:155
def is__1(s, text):
    return same__1(s, bytesOf__(text))


# core.sk:135
def rest__1(s, off):
    return part__(s, off, (n__ if 0 <= (n__ := s.n - off) else over__()))


# main.sk:209
def program__1(args):
    knowTypes__1()
    o = Options__1(names=noNames__1())
    options__1(o, args)
    try:
        got__7 = raiseAll__1(o)
    except Error__ as e__8:
        e = e__8.error
        saidOf__1(b'shiton', e)
        raise Error__(e)
    for i in each__2(o.files):
        try:
            got__9 = parsed__1(o, args.a[args.o + (n__ if (n__ := i) < args.n else outside__(n__, args.n))])
        except Error__ as e__10:
            e = e__10.error
            saidOf__1(args.a[args.o + (n__ if (n__ := i) < args.n else outside__(n__, args.n))], e)
            raise Error__(e)
    if (not o.given):
        add__1(o.names, text__1(G__.hostNames))
    try:
        got__11 = checked__1(o.items, o.names, o.gc)
    except Error__ as e__12:
        e = e__12.error
        saidOf__1(b'shiton', e)
        raise Error__(e)
    p = got__11
    got__13 = o.to
    if got__13 is None:
        return
    to_ = got__13
    t__15 = p
    t__16 = orElse__1(o.name, text__2(b'program'))
    t__17 = to_
    try:
        got__14 = madeAs__1(t__15, t__16, t__17)
    except Error__ as e__18:
        e = e__18.error
        saidOf__1(b'shiton', e)
        raise Error__(e)
    made = got__14
    writeAs__1(to_, made)


# core.sk:160
def each__1(s):
    for i in range(s.n):
        yield s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))]


# core.sk:46
def said__1(what, text):
    c__dprintf(2, b'%s%s\n', what, text)


# core.sk:142
def same__1(a, b):
    if (a.n != b.n):
        return False
    for i in range(a.n):
        if (a.a[a.o + (n__ if (n__ := i) < a.n else outside__(n__, a.n))] != b.a[b.o + (n__ if (n__ := i) < b.n else outside__(n__, b.n))]):
            return False
    return True


# types.sk:121
def knowTypes__1():
    kind_ = 0
    for name in split__1(bytesOf__(G__.KINDS), 124):
        pushBack__1(G__.basics, named__1(kind_, text__1(name)))
        kind_ = (n__ if (n__ := kind_ + 1) <= 4294967295 else over__())
    for name in split__1(bytesOf__(b'i8 i16 i32 i64 u8 u16 u32 u64'), 32):
        t = Type__1(kind=0, name=text__1(name), count=orElse__2(number__1(rest__2(name, 1)), 0))
        pushBack__1(G__.ints, theOne__1(t))
        put__1(G__.plain, t.name, theOne__1(t))
    put__1(G__.plain, text__2(b'usize'), int__1(6))
    put__1(G__.plain, text__2(b'isize'), int__1(2))
    put__1(G__.plain, text__2(b'bool'), boolean__1())
    put__1(G__.plain, text__2(b'void'), nothing__1())
    put__1(G__.plain, text__2(b'cstr'), basic__1(4))


# names.sk:210
def noNames__1():
    n = NamesOfC__1()
    for unread__19 in range(8):
        added__1(n.of)
    return n


class Options__1(Thing__):
    __slots__ = ('gc', 'flags', 'names', 'given', 'files', 'items', 'name', 'to', 'exports',)
    things__ = {'flags': 0, 'files': 0, 'items': 0}

    def __init__(self, gc=False, flags=None, names=None, given=False, files=None, items=None, name=None, to=None, exports=None):
        self.gc = gc
        self.flags = Vec__2() if flags is None else flags
        self.names = names
        self.given = given
        self.files = Vec__3() if files is None else files
        self.items = Vec__4() if items is None else items
        self.name = name
        self.to = to
        self.exports = exports

    def copy__(self):
        return Options__1(self.gc, self.flags.copy__(), self.names, self.given, self.files.copy__(), self.items.copy__(), self.name, self.to, self.exports)

    def set__(self, x):
        self.gc = x.gc
        self.flags.set__(x.flags)
        self.names = x.names
        self.given = x.given
        self.files.set__(x.files)
        self.items.set__(x.items)
        self.name = x.name
        self.to = x.to
        self.exports = x.exports


# main.sk:88
def options__1(o, args):
    i = 0
    while (i < args.n):
        arg = bytesOf__(args.a[args.o + (n__ if (n__ := i) < args.n else outside__(n__, args.n))])
        if is__1(arg, b'--gc'):
            o.gc = True
        elif (is__1(arg, b'--flag') and ((n__ if (n__ := i + 1) <= 4294967295 else over__()) < args.n)):
            i = (n__ if (n__ := i + 1) <= 4294967295 else over__())
            pushBack__2(o.flags, text__2(args.a[args.o + (n__ if (n__ := i) < args.n else outside__(n__, args.n))]))
        elif (is__1(arg, b'--c') and ((n__ if (n__ := i + 1) <= 4294967295 else over__()) < args.n)):
            i = (n__ if (n__ := i + 1) <= 4294967295 else over__())
            try:
                got__20 = readFile__1(args.a[args.o + (n__ if (n__ := i) < args.n else outside__(n__, args.n))])
            except Error__ as e__21:
                e = e__21.error
                saidOf__1(args.a[args.o + (n__ if (n__ := i) < args.n else outside__(n__, args.n))], e)
                raise Error__(e)
            of = got__20
            add__1(o.names, text__1(all__1(of)))
            o.given = True
        elif (is__1(arg, b'--name') and ((n__ if (n__ := i + 1) <= 4294967295 else over__()) < args.n)):
            i = (n__ if (n__ := i + 1) <= 4294967295 else over__())
            o.name = text__2(args.a[args.o + (n__ if (n__ := i) < args.n else outside__(n__, args.n))])
        elif (is__1(arg, b'--exports') and ((n__ if (n__ := i + 1) <= 4294967295 else over__()) < args.n)):
            i = (n__ if (n__ := i + 1) <= 4294967295 else over__())
            o.exports = text__2(args.a[args.o + (n__ if (n__ := i) < args.n else outside__(n__, args.n))])
        elif (is__1(arg, b'-o') and ((n__ if (n__ := i + 1) <= 4294967295 else over__()) < args.n)):
            i = (n__ if (n__ := i + 1) <= 4294967295 else over__())
            o.to = text__2(args.a[args.o + (n__ if (n__ := i) < args.n else outside__(n__, args.n))])
        else:
            pushBack__3(o.files, i)
        i = (n__ if (n__ := i + 1) <= 4294967295 else over__())


# main.sk:121
def raiseAll__1(o):
    own = [b'gc', b'go', b'python', b'wasm', b'host', b'kernel']
    ends_ = [b'', b'.go', b'.py', (b'.wasm' if o.gc else b'.o')]
    made = False
    if (not (size__1(G__.known) != 0)):
        knowAll__1()
    if o.gc:
        raise__1(text__2(own[0]))
    if (not o.given):
        raise__1(text__2(own[4]))
    if (to_ := o.to) is not None:
        for i in range(1, 4):
            if ends__1(all__2(to_), bytesOf__(ends_[n__ if (n__ := i) < 4 else outside__(n__, 4)])):
                raise__1(text__2(own[n__ if (n__ := i) < 6 else outside__(n__, 6)]))
                made = True
        made
        if (not made):
            raise Error__(error__1(placeOf__1(to_, 0), b'what is made is a .go, .py, .o or, with a GC, .wasm, as its %', b'name ends'))
    if (o.gc and isRaised__1(bytesOf__(b'wasm'))):
        raise__1(text__2(own[5]))
    for flag in each__3(o.flags):
        for name in each__1(array__(own)):
            if is__2(flag, name):
                raise Error__(wrongFlag__1(flag, b'the compiler itself says it'))
        if (not isFlag__1(flag)):
            raise Error__(wrongFlag__1(flag, b'a flag is a name'))
        raise__1(flag)


# main.sk:184
def saidOf__1(path, e):
    said_ = Vec__5()
    if (error := G__.wrong) is not None:
        append__1(said_, error)
    else:
        append__2(said_, path)
        append__2(said_, b': ')
        append__2(said_, words__1(e))
    append__2(said_, b'\n')
    c__write(2, items__(all__1(said_)), size__2(said_))
    G__.wrong = None


# vec.sk:117
def each__2(v):
    for i in range(size__3(v)):
        yield at__1(v, i).v


# main.sk:67
def parsed__1(o, path):
    all_ = readFile__1(path)
    built = isBuilt__1(text__2(path), all__1(all_))
    if (not built):
        return
    p = made__(construct__1, Parser__1(), text__2(path), all__1(all_))
    items = file__1(p)
    if built:
        append__3(o.items, all__3(items))


# gc.sk:45
def text__1(bytes_):
    made = Text__1()
    append__4(made.bytes_, bytes_)
    return made


# names.sk:220
def add__1(n, file):
    group = None
    at = 0
    for line in split__1(all__2(file), 10):
        s = trimmed__1(line)
        while True:
            if ((s.n > 2) and (s.a[s.o + (n__ if (n__ := 0) < s.n else outside__(n__, s.n))] == 34)):
                name = upTo__1(rest__2(s, 1), 34)
                rest_ = rest__2(s, (n__ if (n__ := name.n + 2) <= 4294967295 else over__()))
                if ((rest_.n != 0) and (rest_.a[rest_.o + (n__ if (n__ := (n__ if 0 <= (n__ := rest_.n - 1) else over__())) < rest_.n else outside__(n__, rest_.n))] == 44)):
                    rest_ = part__(rest_, 0, (n__ if 0 <= (n__ := rest_.n - 1) else over__()))
                if (is__1(rest_, b': {') or is__1(rest_, b': [')):
                    group = groupOf__1(name)
                    break
                if (which_ := group) is not None:
                    put__2(n, which_, name, file, (n__ if (n__ := (n__ if (n__ := at + name.n) <= 4294967295 else over__()) + 2) <= 4294967295 else over__()), rest_.n)
            break
        at = (n__ if (n__ := at + (n__ if (n__ := line.n + 1) <= 4294967295 else over__())) <= 4294967295 else over__())


# program.sk:349
def checked__1(items, names, gc):
    p = Program__1(gc=gc, names=names)
    for item in each__4(items):
        if (asFunction__1(item) is not None):
            isNamed__1(item.at)
        if (struct_ := asStruct__1(item)) is not None:
            for i in range(size__4(struct_.fields)):
                isNamed__1(at__2(struct_.fields, i).name)
    for item in each__4(items):
        if (enum_ := asEnum__1(item)) is not None:
            enumerated__1(p, enum_)
        elif (not (asFunction__1(item) is not None)):
            named__2(p, item)
    if gc:
        for item in each__4(items):
            newIn__1(p, item)
    for item in each__4(items):
        if (f := asFunction__1(item)) is not None:
            function__1(p, item.at, f)
    apart__1(p)
    for unread__22, alias in each__5(p.aliases):
        letters = asLetters__1(alias.types)
        aliased__1(p, alias, all__4(letters.types), alias.at)
    for unread__23, g in each__6(p.globals_):
        knownGlobal__1(p, g)
    for unread__24, fns in each__7(p.functions):
        for f in each__8(fns.of):
            if (is__2(f.name, b'destroy') and (f.throws_ or (f.result is not nothing__1()))):
                raise Error__(error__2(f.at, array__([b'destroy gives nothing and throws nothing: nobody is ', b'there to take it'])))
            if ((not (size__5(f.letters) != 0)) and (not f.foreign)):
                instance__1(p, f, Letters__1(), None)
    for unread__25, record in each__9(p.records):
        if (not (size__5(record.types) != 0)):
            for i in range(size__6(record.fields)):
                field = at__3(record.fields, i)
                sound__1(p, typeOf__1(p, field, Letters__1()), field.name)
    checkAll__1(p)
    return p


# gc.sk:51
def text__2(of):
    return text__1(bytesOf__(of))


# source.sk:191
def orElse__1(x, other):
    got__26 = x
    if got__26 is None:
        return other
    return got__26


# main.sk:252
def madeAs__1(p, name, to_):
    if isRaised__1(bytesOf__(b'go')):
        return asGo__1(p, name)
    if isRaised__1(bytesOf__(b'python')):
        return asPython__1(p, name)
    raise Error__(error__3(placeOf__1(to_, 0), b'this compiler has no such output'))


# main.sk:199
def writeAs__1(path, of):
    b = Vec__5()
    append__5(b, path)
    t__28 = string__1(b)
    t__29 = all__2(of)
    try:
        got__27 = writeFile__1(t__28, t__29)
    except Error__ as e__30:
        e = e__30.error
        saidOf__1(string__1(b), e)
        raise Error__(e)


# text.sk:14
def split__1(s, by):
    at = 0
    while (at < s.n):
        item = upTo__1(rest__2(s, at), by)
        yield item
        at = (n__ if (n__ := at + (n__ if (n__ := item.n + 1) <= 4294967295 else over__())) <= 4294967295 else over__())


class Vec__1(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__1(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# types.sk:147
def named__1(kind, name):
    t = Type__1(kind=kind, name=name)
    return theOne__1(t)


# vec.sk:67
def pushBack__1(v, item):
    if (v.count == room__1(v)):
        grow__1(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__31 := array__(v.items.a)).a[s__31.o + (n__ if (n__ := v.count) < s__31.n else outside__(n__, s__31.n))] = item
    v.count = ((v.count + 1) & 4294967295)


# core.sk:135
def rest__2(s, off):
    return part__(s, off, (n__ if 0 <= (n__ := s.n - off) else over__()))


# text.sk:47
def number__1(s):
    n = 0
    for b in each__10(s):
        if (((b < 48) or (b > 57)) or (n > 4294967295)):
            return None
        n = (n__ if (n__ := (n__ if (n__ := n * 10) <= 18446744073709551615 else over__()) + (n__ if 0 <= (n__ := b - 48) else over__())) <= 18446744073709551615 else over__())
    if ((not (s.n != 0)) or (n > 4294967295)):
        return None
    return (n__ if 0 <= (n__ := n) <= 4294967295 else over__())


# source.sk:191
def orElse__2(x, other):
    got__32 = x
    if got__32 is None:
        return other
    return got__32


class Type__1(Thing__):
    __slots__ = ('kind', 'name', 'of', 'changes', 'throws_', 'count', 'id_', 'text',)
    things__ = {'of': 0}

    def __init__(self, kind=0, name=None, of=None, changes=False, throws_=False, count=0, id_=0, text=None):
        self.kind = kind
        self.name = name
        self.of = Vec__1() if of is None else of
        self.changes = changes
        self.throws_ = throws_
        self.count = count
        self.id_ = id_
        self.text = text

    def copy__(self):
        return Type__1(self.kind, self.name, self.of.copy__(), self.changes, self.throws_, self.count, self.id_, self.text)

    def set__(self, x):
        self.kind = x.kind
        self.name = x.name
        self.of.set__(x.of)
        self.changes = x.changes
        self.throws_ = x.throws_
        self.count = x.count
        self.id_ = x.id_
        self.text = x.text


# types.sk:82
def theOne__1(made):
    if (t := get__1(G__.formed, Form__1(made))) is not None:
        return t
    made.id_ = size__7(G__.formed)
    put__3(G__.formed, Form__1(made), made)
    return made


class Map__1(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__6() if entries is None else entries
        self.slots = Vec__3() if slots is None else slots

    def copy__(self):
        return Map__1(self.entries.copy__(), self.slots.copy__())

    def set__(self, x):
        self.entries.set__(x.entries)
        self.slots.set__(x.slots)


# map.sk:131
def put__1(m, key, value):
    if (at := find__1(m, key)) is not None:
        at.v = value
    else:
        add__2(m, Keyed__1(key, value, hash__1(key)))


# types.sk:113
def int__1(which):
    return at__4(G__.ints, which).v


# types.sk:115
def boolean__1():
    return basic__1(2)


# types.sk:114
def nothing__1():
    return basic__1(3)


# types.sk:112
def basic__1(kind):
    return at__4(G__.basics, kind).v


class NamesOfC__1(Thing__):
    __slots__ = ('of', 'twice',)
    things__ = {'of': 0, 'twice': 0}

    def __init__(self, of=None, twice=None):
        self.of = Vec__7() if of is None else of
        self.twice = Map__4() if twice is None else twice

    def copy__(self):
        return NamesOfC__1(self.of.copy__(), self.twice.copy__())

    def set__(self, x):
        self.of.set__(x.of)
        self.twice.set__(x.twice)


# vec.sk:80
def added__1(v):
    resize__1(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    return at__5(v, (n__ if 0 <= (n__ := v.count - 1) else over__()))


class Vec__2(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__2(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


class Vec__3(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__3(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


class Vec__4(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__4(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# vec.sk:67
def pushBack__2(v, item):
    if (v.count == room__2(v)):
        grow__2(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__33 := array__(v.items.a)).a[s__33.o + (n__ if (n__ := v.count) < s__33.n else outside__(n__, s__33.n))] = item
    v.count = ((v.count + 1) & 4294967295)


# main.sk:39
def readFile__1(path):
    fd = openFile__1(path, 524288, 0)
    def make__34():
        c__close(fd)
    unread__36 = Defer__1(make__34)
    try:
        all_ = readAll__1(fd)
        return taken__(all_, Vec__5(), 0)
    finally:
        end__1(unread__36)


# vec.sk:18
def all__1(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:67
def pushBack__3(v, item):
    if (v.count == room__3(v)):
        grow__3(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__37 := array__(v.items.a)).a[s__37.o + (n__ if (n__ := v.count) < s__37.n else outside__(n__, s__37.n))] = item
    v.count = ((v.count + 1) & 4294967295)


class Map__2(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__8() if entries is None else entries
        self.slots = Vec__3() if slots is None else slots

    def copy__(self):
        return Map__2(self.entries.copy__(), self.slots.copy__())

    def set__(self, x):
        self.entries.set__(x.entries)
        self.slots.set__(x.slots)


# map.sk:53
def size__1(m):
    return size__8(m.entries)


# source.sk:254
def knowAll__1():
    know__1(b'fn extern struct enum type const var new if when else for in while', 0)
    know__1(b'until loop do step block break return tail throw throws yield', 0)
    know__1(b'not mut true false null sizeof c sk', 0)
    know__1(b'or', 1)
    know__1(b'and', 2)
    know__1(b'== != < > <= >=', 4)
    know__1(b'|', 5)
    know__1(b'^', 6)
    know__1(b'&', 7)
    know__1(b'<< >>', 8)
    know__1(b'+ -', 9)
    know__1(b'* / %', 10)


# flags.sk:13
def raise__1(flag):
    put__4(G__.flagsUp, flag, True)


# gc.sk:52
def all__2(t):
    return all__5(t.bytes_)


# numbers.sk:239
def ends__1(s, with_):
    return ((s.n >= with_.n) and same__1(rest__2(s, (n__ if 0 <= (n__ := s.n - with_.n) else over__())), with_))


# source.sk:79
def placeOf__1(path, line):
    return Token__1(text=text__2(b''), path=path, line=line, column=1)


# source.sk:58
def error__1(at, what, more):
    return error__4(at, what, bytesOf__(more))


# flags.sk:14
def isRaised__1(flag):
    return has__1(G__.flagsUp, flag)


# vec.sk:117
def each__3(v):
    for i in range(size__5(v)):
        yield at__6(v, i).v


# gc.sk:53
def is__2(t, of):
    return is__1(all__2(t), of)


# main.sk:164
def wrongFlag__1(flag, what):
    return error__3(placeOf__1(filled__1(b'--flag %', all__2(flag)), 0), what)


# main.sk:168
def isFlag__1(flag):
    s = all__2(flag)
    for b in each__10(s):
        if (not isWord__1(b)):
            return False
    return (((s.n > 0) and (not isDigit__1(s.a[s.o + (n__ if (n__ := 0) < s.n else outside__(n__, s.n))]))) and (not has__2(G__.known, flag)))


class Vec__5(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__(bytearray()) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__5(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# source.sk:157
def append__1(b, w):
    append__4(b, all__2(w.at.path))
    if (w.at.line != 0):
        append__2(b, b':')
        append__6(b, w.at.line)
        append__2(b, b':')
        append__6(b, w.at.column)
    append__2(b, b': ')
    s = all__2(w.what)
    for i in range(s.n):
        pushBack__4(b, s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))])
        if (((((s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))] == 97) and ((i == 0) or (not isWord__1(s.a[s.o + (n__ if (n__ := (n__ if 0 <= (n__ := i - 1) else over__())) < s.n else outside__(n__, s.n))])))) and ((n__ if (n__ := i + 3) <= 4294967295 else over__()) < s.n)) and (s.a[s.o + (n__ if (n__ := (n__ if (n__ := i + 1) <= 4294967295 else over__())) < s.n else outside__(n__, s.n))] == 32)) and isVowel__1(s.a[s.o + (n__ if (n__ := (n__ if (n__ := i + 2) <= 4294967295 else over__())) < s.n else outside__(n__, s.n))], s.a[s.o + (n__ if (n__ := (n__ if (n__ := i + 3) <= 4294967295 else over__())) < s.n else outside__(n__, s.n))])):
            pushBack__4(b, 110)


# text.sk:36
def append__2(b, text):
    append__4(b, bytesOf__(text))


# text.sk:73
def words__1(e):
    got__38 = c__strerror(e)
    if got__38 is None:
        fatal__1(b'sk: an error of no words')
    text = got__38
    return text__(text)


# vec.sk:7
def size__2(v):
    return v.count


# vec.sk:7
def size__3(v):
    return v.count


# vec.sk:113
def at__1(v, i):
    return item__(all__6(v), i)


# flags.sk:18
def isBuilt__1(path, of):
    line = upTo__1(of, 10)
    count = bytesOf__(G__.building).n
    if (not begins__1(line, bytesOf__(G__.building))):
        return True
    asks = Vec__5()
    for unread__39 in range(count):
        pushBack__4(asks, 32)
    append__4(asks, rest__2(line, count))
    l = lexer__1(path, while___1(all__1(asks), unnamed__1))
    l.line = 1
    if ((size__2(asks) == count) or (at__7(asks, count).v != 32)):
        raise Error__(wrongAt__1(l, (n__ if (n__ := count + 1) <= 4294967295 else over__()), b'a flag is needed here, after a space'))
    read__1(l, all__1(asks))
    put__5(l, 11, (n__ if (n__ := line.n + 1) <= 4294967295 else over__()))
    p = made__(construct__2, Parser__1(), l)
    e = expression__1(p)
    ends__2(p)
    return isOf__1(e)


# parse.sk:80
def construct__1(p, path, of):
    takeOver__1(p, lex__1(path, of))
    for x in each__11(p.comments):
        if (x.token.line > 1):
            if begins__1(all__2(x.token.text), bytesOf__(G__.building)):
                raise Error__(error__1(x.token, b'% is what a file begins with', G__.building))


class Parser__1(Thing__):
    __slots__ = ('tokens', 'comments', 'i', 'inside', 'blocks', 'others',)
    things__ = {'tokens': 0, 'comments': 0, 'blocks': 0}

    def __init__(self, tokens=None, comments=None, i=0, inside=0, blocks=None, others=0):
        self.tokens = Vec__9() if tokens is None else tokens
        self.comments = Vec__10() if comments is None else comments
        self.i = i
        self.inside = inside
        self.blocks = Vec__11() if blocks is None else blocks
        self.others = others

    def copy__(self):
        return Parser__1(self.tokens.copy__(), self.comments.copy__(), self.i, self.inside, self.blocks.copy__(), self.others)

    def set__(self, x):
        self.tokens.set__(x.tokens)
        self.comments.set__(x.comments)
        self.i = x.i
        self.inside = x.inside
        self.blocks.set__(x.blocks)
        self.others = x.others


# parse.sk:1192
def file__1(p):
    items = Vec__4()
    while (now__1(p).kind != 11):
        pushBack__5(items, item__1(p))
    return taken__(items, Vec__4(), 0)


# vec.sk:18
def all__3(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:98
def append__3(v, items):
    count = (n__ if (n__ := v.count + items.n) <= 4294967295 else over__())
    if (count > room__4(v)):
        grow__4(v, count)
    copyThings__(part__(array__(v.items.a), v.count, items.n), items, Item__1.copy__, 0)
    v.count = count


class Text__1(Thing__):
    __slots__ = ('bytes_',)
    things__ = {'bytes_': 0}

    def __init__(self, bytes_=None):
        self.bytes_ = Vec__5() if bytes_ is None else bytes_

    def copy__(self):
        return Text__1(self.bytes_.copy__())

    def set__(self, x):
        self.bytes_.set__(x.bytes_)


# vec.sk:98
def append__4(v, items):
    count = (n__ if (n__ := v.count + items.n) <= 4294967295 else over__())
    if (count > room__5(v)):
        grow__5(v, count)
    copy__(part__(array__(v.items.a), v.count, items.n), items)
    v.count = count


# source.sk:220
def trimmed__1(s):
    count = s.n
    while ((count != 0) and isSpace__1(s.a[s.o + (n__ if (n__ := (n__ if 0 <= (n__ := count - 1) else over__())) < s.n else outside__(n__, s.n))])):
        count = (n__ if 0 <= (n__ := count - 1) else over__())
    return part__(s, 0, count)


# text.sk:5
def upTo__1(s, b):
    for i in range(s.n):
        if (s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))] == b):
            return part__(s, 0, i)
    return s


# names.sk:242
def groupOf__1(name):
    i = 0
    for word in split__1(bytesOf__(G__.cGroups), 32):
        if same__1(word, name):
            return i
        i = (n__ if (n__ := i + 1) <= 4294967295 else over__())
    return None


# names.sk:252
def put__2(n, group, name, file, from_, count):
    e = Entry__1(of=file, from_=from_, count=count, read=None)
    of = at__5(n.of, group)
    if (was := get__2(of, name)) is not None:
        if ((not same__1(said__2(was), said__2(e))) and (group != 7)):
            put__4(n.twice, text__1(name), True)
    put__6(of, text__1(name), e)


class Program__1(Thing__):
    __slots__ = ('gc', 'names', 'records', 'aliases', 'globals_', 'functions', 'news', 'fielded', 'shorts', 'owners', 'ending', 'zeros', 'calls', 'reached', 'makes', 'keeps', 'known', 'behind', 'within', 'heap', 'values', 'refs', 'closures', 'all_', 'late', 'count',)
    things__ = {'records': 0, 'aliases': 0, 'globals_': 0, 'functions': 0, 'news': 0, 'fielded': 0, 'shorts': 0, 'owners': 0, 'ending': 0, 'zeros': 0, 'calls': 0, 'reached': 0, 'makes': 0, 'keeps': 0, 'known': 0, 'behind': 0, 'within': 0, 'heap': 0, 'values': 0, 'refs': 0, 'closures': 0, 'all_': 0, 'late': 0}

    def __init__(self, gc=False, names=None, records=None, aliases=None, globals_=None, functions=None, news=None, fielded=None, shorts=None, owners=None, ending=None, zeros=None, calls=None, reached=None, makes=None, keeps=None, known=None, behind=None, within=None, heap=None, values=None, refs=None, closures=None, all_=None, late=None, count=0):
        self.gc = gc
        self.names = names
        self.records = Map__5() if records is None else records
        self.aliases = Map__6() if aliases is None else aliases
        self.globals_ = Map__7() if globals_ is None else globals_
        self.functions = Map__8() if functions is None else functions
        self.news = Map__4() if news is None else news
        self.fielded = Map__9() if fielded is None else fielded
        self.shorts = Map__10() if shorts is None else shorts
        self.owners = Map__10() if owners is None else owners
        self.ending = Map__10() if ending is None else ending
        self.zeros = Map__11() if zeros is None else zeros
        self.calls = Map__10() if calls is None else calls
        self.reached = Map__10() if reached is None else reached
        self.makes = Map__12() if makes is None else makes
        self.keeps = Map__13() if keeps is None else keeps
        self.known = Map__10() if known is None else known
        self.behind = Map__10() if behind is None else behind
        self.within = Vec__1() if within is None else within
        self.heap = Map__14() if heap is None else heap
        self.values = Map__14() if values is None else values
        self.refs = Map__14() if refs is None else refs
        self.closures = Map__14() if closures is None else closures
        self.all_ = Vec__12() if all_ is None else all_
        self.late = Vec__13() if late is None else late
        self.count = count

    def copy__(self):
        return Program__1(self.gc, self.names, self.records.copy__(), self.aliases.copy__(), self.globals_.copy__(), self.functions.copy__(), self.news.copy__(), self.fielded.copy__(), self.shorts.copy__(), self.owners.copy__(), self.ending.copy__(), self.zeros.copy__(), self.calls.copy__(), self.reached.copy__(), self.makes.copy__(), self.keeps.copy__(), self.known.copy__(), self.behind.copy__(), self.within.copy__(), self.heap.copy__(), self.values.copy__(), self.refs.copy__(), self.closures.copy__(), self.all_.copy__(), self.late.copy__(), self.count)

    def set__(self, x):
        self.gc = x.gc
        self.names = x.names
        self.records.set__(x.records)
        self.aliases.set__(x.aliases)
        self.globals_.set__(x.globals_)
        self.functions.set__(x.functions)
        self.news.set__(x.news)
        self.fielded.set__(x.fielded)
        self.shorts.set__(x.shorts)
        self.owners.set__(x.owners)
        self.ending.set__(x.ending)
        self.zeros.set__(x.zeros)
        self.calls.set__(x.calls)
        self.reached.set__(x.reached)
        self.makes.set__(x.makes)
        self.keeps.set__(x.keeps)
        self.known.set__(x.known)
        self.behind.set__(x.behind)
        self.within.set__(x.within)
        self.heap.set__(x.heap)
        self.values.set__(x.values)
        self.refs.set__(x.refs)
        self.closures.set__(x.closures)
        self.all_.set__(x.all_)
        self.late.set__(x.late)
        self.count = x.count


# vec.sk:117
def each__4(v):
    for i in range(size__9(v)):
        yield at__8(v, i).copy__()


# tree.sk:983
def asFunction__1(u):
    return as__(u.is_, Function__1)


class Item__1(Thing__):
    __slots__ = ('is_', 'at', 'first',)
    things__ = {}

    def __init__(self, is_=None, at=None, first=None):
        self.is_ = is_
        self.at = at
        self.first = first

    def copy__(self):
        return Item__1(self.is_, self.at, self.first)

    def set__(self, x):
        self.is_ = x.is_
        self.at = x.at
        self.first = x.first


# program.sk:504
def isNamed__1(at):
    if is__2(at.text, b'_'):
        raise Error__(error__3(at, b'_ is a local or a parameter nobody reads: it names nothing here'))


# tree.sk:991
def asStruct__1(u):
    return as__(u.is_, Struct__1)


class Struct__1(Thing__):
    __slots__ = ('types', 'fields', 'foreign',)
    things__ = {'types': 0, 'fields': 0}

    def __init__(self, types=None, fields=None, foreign=False):
        self.types = Vec__2() if types is None else types
        self.fields = Vec__14() if fields is None else fields
        self.foreign = foreign

    def copy__(self):
        return Struct__1(self.types.copy__(), self.fields.copy__(), self.foreign)

    def set__(self, x):
        self.types.set__(x.types)
        self.fields.set__(x.fields)
        self.foreign = x.foreign


# vec.sk:7
def size__4(v):
    return v.count


class Slot__1(Thing__):
    __slots__ = ('name', 'of',)
    things__ = {'of': 0}

    def __init__(self, name=None, of=None):
        self.name = name
        self.of = Shape__1() if of is None else of

    def copy__(self):
        return Slot__1(self.name, self.of.copy__())

    def set__(self, x):
        self.name = x.name
        self.of.set__(x.of)


# vec.sk:114
def at__2(v, i):
    return (s__40 := all__7(v)).a[s__40.o + (n__ if (n__ := i) < s__40.n else outside__(n__, s__40.n))]


# tree.sk:999
def asEnum__1(u):
    return as__(u.is_, Enum__1)


# program.sk:639
def enumerated__1(p, of):
    after = num__1(0)
    for i in range(size__10(of.members)):
        member = at__9(of.members, i)
        free__1(p, member.name)
        if (value := copy__1(member.value)) is not None:
            got = value__1(nobody__1(p), value)
            while True:
                if (n := copy__2(got.known)) is not None:
                    if isNumeric__1(got.t):
                        gives__41 = n.copy__()
                        break
                raise Error__(error__3(value.at, b'a member of an enum is a number the compiler knows'))
                break
            after.set__(gives__41)
        g = Global___1(name=member.name.text, at=member.name, fixed=True, t=basic__1(13), value=constant__1(after.copy__(), basic__1(13), member.name))
        put__7(p.globals_, g.name, g)
        after.set__(orElse__3(plus__1(after.copy__(), num__1(1)), num__1(0)))


# program.sk:547
def named__2(p, item):
    at = item.at
    free__1(p, at)
    if (of := asStruct__1(item)) is not None:
        if of.foreign:
            isMade__1(p, at, of)
        record = Record__1(name=at.text, at=at, foreign=of.foreign)
        append__7(record.types, all__8(of.types))
        for i in range(size__4(of.fields)):
            field = at__2(of.fields, i)
            pushBack__6(record.fields, Column__1(field.name, field.of.copy__(), None))
        put__8(p.records, at.text, record)
    if (of := asAlias__1(item)) is not None:
        types = Vec__2()
        append__7(types, all__8(of.types))
        put__9(p.aliases, at.text, Aliased__1(name=at.text, at=at, types=taken__(types, Vec__2(), 0), of=of.of.copy__(), open_=False))
    if (of := asGlobal__1(item)) is not None:
        g = Global___1(name=at.text, at=at, fixed=of.constant, said=copy__3(of.of), given=copy__1(of.value))
        put__7(p.globals_, at.text, g)


# program.sk:609
def newIn__1(p, item):
    def make__42(s, e):
        if (of := e) is not None:
            if (new_ := asNew__1(of)) is not None:
                newOf__1(p, new_.of)
        return 0
    look = make__42
    if (f := asFunction__1(item)) is not None:
        if (body := f.body) is not None:
            walk__1(body, look)
    if (g := asGlobal__1(item)) is not None:
        if (value := copy__1(g.value)) is not None:
            walk__2(value, look)


# program.sk:779
def function__1(p, at, of):
    name = at.text
    if (isThere__1(p, name) or isOfLanguage__1(name)):
        raise Error__(error__5(at, b'% is there already', name))
    head = of.head
    letters = asLetters__1(of.types)
    auto = Vec__2()
    append__7(auto, all__8(of.types))
    f = Fn__1(name=name, at=at, of=of, result=nothing__1(), throws_=head.throws_, foreign=of.foreign)
    for param in each__12(head.params):
        pushBack__7(f.names, param.name)
        if (shape := copy__3(param.of)) is not None:
            pushBack__1(f.params, typeOf__2(p, shape, letters, auto))
    if (shape := copy__3(head.result)) is not None:
        while True:
            if (named_ := asNamed__1(shape)) is not None:
                if is__2(named_.name, b'never'):
                    gives__44 = basic__1(18)
                    break
            gives__44 = typeOf__2(p, shape, letters, auto)
            break
            break
        f.result = gives__44
    append__7(f.letters, all__8(auto))
    while True:
        if (body := of.body) is not None:
            gives__45 = yielding__1(body)
            break
        else:
            gives__45 = None
            break
        break
    gives = gives__45
    f.yields = (gives is not None)
    if f.foreign:
        isMade__2(p, f)
    if (yields := gives) is not None:
        if ((f.result is nothing__1()) or (f.result is basic__1(18))):
            raise Error__(error__6(yields, b'% says what it yields: fn %(...) -> T', array__([name, name])))
        if ((of.said.exported is not None) or is__2(name, b'destroy')):
            raise Error__(error__5(yields, b'% is called, and is in no for: it yields nothing', name))
    if is__2(name, b'construct'):
        while True:
            if (size__11(f.params) != 0):
                if (at__4(f.params, 0).v.kind == 6):
                    to_ = at__4(f.params, 0).v
                    gives__46 = (((to_.changes and (to__1(to_).kind == 5)) and (f.result is nothing__1())) and (gives is None))
                    break
            gives__46 = False
            break
            break
        right = gives__46
        if (not right):
            raise Error__(error__2(at, array__([b'construct makes what is behind its first parameter: fn ', b'construct(x: *mut T, ...), and gives nothing'])))
    for each in each__13(f.names):
        if (param := each) is not None:
            if shadows__1(p, param):
                raise Error__(error__5(param, b"% is a global's name", param.text))
    all_ = orElse__4(get__3(p.functions, name), Fns__1())
    for other in each__8(all_.of):
        if (takesAll__1(p, f, other) and takesAll__1(p, other, f)):
            raise Error__(error__6(at, b'% is there already, at %:%', array__([said__3(f), other.at.path, said__4(num__2(other.at.line))])))
    pushBack__8(all_.of, f)
    put__10(p.functions, name, all_)


# program.sk:916
def apart__1(p):
    for name, record in each__9(p.records):
        for i in range(size__6(record.fields)):
            part = at__3(record.fields, i).name
            fns = orElse__4(get__3(p.functions, part.text), Fns__1())
            for f in each__8(fns.of):
                if (size__11(f.params) != 0):
                    to_ = behind__1(at__4(f.params, 0).v)
                    if ((to_.kind == 5) and same__2(to_.name, name)):
                        raise Error__(error__6(f.at, b'% is a field of %: x.% would be two things', array__([part.text, name, part.text])))


# map.sk:138
def each__5(m):
    for i in range(size__12(m)):
        yield (at__10(m.entries, i).key, at__10(m.entries, i).value)


class Aliased__1(Thing__):
    __slots__ = ('name', 'at', 'types', 'of', 'open_',)
    things__ = {'types': 0, 'of': 0}

    def __init__(self, name=None, at=None, types=None, of=None, open_=False):
        self.name = name
        self.at = at
        self.types = Vec__2() if types is None else types
        self.of = Shape__1() if of is None else of
        self.open_ = open_

    def copy__(self):
        return Aliased__1(self.name, self.at, self.types.copy__(), self.of.copy__(), self.open_)

    def set__(self, x):
        self.name = x.name
        self.at = x.at
        self.types.set__(x.types)
        self.of.set__(x.of)
        self.open_ = x.open_


# program.sk:667
def asLetters__1(types):
    l = Letters__1()
    for name in each__3(types):
        put__11(l, name, named__1(12, name))
    return l


class Letters__1(Thing__):
    __slots__ = ('names', 'types',)
    things__ = {'names': 0, 'types': 0}

    def __init__(self, names=None, types=None):
        self.names = Vec__2() if names is None else names
        self.types = Vec__15() if types is None else types

    def copy__(self):
        return Letters__1(self.names.copy__(), self.types.copy__())

    def set__(self, x):
        self.names.set__(x.names)
        self.types.set__(x.types)


# vec.sk:18
def all__4(v):
    return part__(array__(v.items.a), 0, v.count)


# program.sk:1156
def aliased__1(p, of, args, at):
    l = Letters__1()
    for i in range(args.n):
        put__11(l, at__11(of.types, i).v, args.a[args.o + (n__ if (n__ := i) < args.n else outside__(n__, args.n))])
    if of.open_:
        raise Error__(error__5(at, b'% is of itself', of.name))
    of.open_ = True
    t = typeOf__3(p, of.of, l)
    of.open_ = False
    return t


# map.sk:138
def each__6(m):
    for i in range(size__13(m)):
        yield (at__12(m.entries, i).key, at__12(m.entries, i).value)


# program.sk:1673
def knownGlobal__1(p, g):
    if (t := g.t) is not None:
        if ((g.value is not None) or (not (g.given is not None))):
            return t
    if g.open_:
        raise Error__(error__5(g.at, b'% is given a value that is of itself', g.name))
    g.open_ = True
    checker = nobody__1(p)
    if (shape := copy__3(g.said)) is not None:
        g.t = typeOf__3(p, shape, Letters__1())
    if (value := copy__1(g.given)) is not None:
        got = value__2(checker, value, g.t)
        t = orElse__5(g.t, got.t)
        v = given__1(checker, got, t, value.at)
        g.value = v
        g.t = t
        if (not isConstant__1(v)):
            raise Error__(error__3(value.at, b"a global's value is one the compiler knows"))
    elif g.fixed:
        raise Error__(error__3(g.at, b'a const is given its value'))
    t = orElse__5(g.t, nothing__1())
    if (((t.kind == 14) or (t.kind == 15)) or (t.kind == 16)):
        raise Error__(error__6(g.at, b'% is given its type: %: T = ...', array__([g.name, g.name])))
    if ((isShort__1(p, t) and (t.kind != 4)) and (not g.fixed)):
        raise Error__(error__5(g.at, b'a global keeps no pointer: %', why__1(p, t)))
    if (not (g.given is not None)):
        zeroed__1(p, t, g.at, filled__1(b'% is given no value', all__2(g.name)))
    sound__1(p, t, g.at)
    g.open_ = False
    return t


# map.sk:138
def each__7(m):
    for i in range(size__14(m)):
        yield (at__13(m.entries, i).key, at__13(m.entries, i).value)


class Fns__1(Thing__):
    __slots__ = ('of',)
    things__ = {'of': 0}

    def __init__(self, of=None):
        self.of = Vec__16() if of is None else of

    def copy__(self):
        return Fns__1(self.of.copy__())

    def set__(self, x):
        self.of.set__(x.of)


# vec.sk:117
def each__8(v):
    for i in range(size__15(v)):
        yield at__14(v, i).v


class Fn__1(Thing__):
    __slots__ = ('name', 'at', 'names', 'of', 'letters', 'params', 'result', 'throws_', 'yields', 'fields', 'foreign', 'instances',)
    things__ = {'names': 0, 'letters': 0, 'params': 0, 'instances': 0}

    def __init__(self, name=None, at=None, names=None, of=None, letters=None, params=None, result=None, throws_=False, yields=False, fields=False, foreign=False, instances=None):
        self.name = name
        self.at = at
        self.names = Vec__17() if names is None else names
        self.of = of
        self.letters = Vec__2() if letters is None else letters
        self.params = Vec__1() if params is None else params
        self.result = result
        self.throws_ = throws_
        self.yields = yields
        self.fields = fields
        self.foreign = foreign
        self.instances = Vec__12() if instances is None else instances

    def copy__(self):
        return Fn__1(self.name, self.at, self.names.copy__(), self.of, self.letters.copy__(), self.params.copy__(), self.result, self.throws_, self.yields, self.fields, self.foreign, self.instances.copy__())

    def set__(self, x):
        self.name = x.name
        self.at = x.at
        self.names.set__(x.names)
        self.of = x.of
        self.letters.set__(x.letters)
        self.params.set__(x.params)
        self.result = x.result
        self.throws_ = x.throws_
        self.yields = x.yields
        self.fields = x.fields
        self.foreign = x.foreign
        self.instances.set__(x.instances)


# source.sk:103
def error__2(at, what):
    return error__7(at, what, text__2(b''))


# vec.sk:7
def size__5(v):
    return v.count


# program.sk:933
def instance__1(p, f, letters, at):
    own = Letters__1()
    for name in each__3(f.letters):
        put__11(own, name, get__4(letters, name))
    for x in each__14(f.instances):
        if isSame__1(x.letters, own):
            return x
    p.count = (n__ if (n__ := p.count + 1) <= 4294967295 else over__())
    made = Instance__1(fn_=f, letters=own, result=replaced__1(f.result, own), at=at, id_=p.count)
    for t in each__15(f.params):
        pushBack__1(made.params, replaced__1(t, own))
    pushBack__9(f.instances, made)
    if (not f.foreign):
        pushBack__9(p.all_, made)
    return made


# map.sk:138
def each__9(m):
    for i in range(size__16(m)):
        yield (at__15(m.entries, i).key, at__15(m.entries, i).value)


class Record__1(Thing__):
    __slots__ = ('name', 'at', 'types', 'fields', 'foreign', 'layout',)
    things__ = {'types': 0, 'fields': 0}

    def __init__(self, name=None, at=None, types=None, fields=None, foreign=False, layout=None):
        self.name = name
        self.at = at
        self.types = Vec__2() if types is None else types
        self.fields = Vec__18() if fields is None else fields
        self.foreign = foreign
        self.layout = layout

    def copy__(self):
        return Record__1(self.name, self.at, self.types.copy__(), self.fields.copy__(), self.foreign, self.layout)

    def set__(self, x):
        self.name = x.name
        self.at = x.at
        self.types.set__(x.types)
        self.fields.set__(x.fields)
        self.foreign = x.foreign
        self.layout = x.layout


# vec.sk:7
def size__6(v):
    return v.count


# vec.sk:114
def at__3(v, i):
    return (s__47 := all__9(v)).a[s__47.o + (n__ if (n__ := i) < s__47.n else outside__(n__, s__47.n))]


# program.sk:993
def typeOf__1(p, field, letters):
    if (t := field.of) is not None:
        return t
    got__48 = copy__3(field.said)
    if got__48 is None:
        fatal__1(b'shiton: a field of no type')
    shape = got__48
    return typeOf__3(p, shape, letters)


class Column__1(Thing__):
    __slots__ = ('name', 'said', 'of',)
    things__ = {}

    def __init__(self, name=None, said=None, of=None):
        self.name = name
        self.said = said
        self.of = of

    def copy__(self):
        return Column__1(self.name, copy__3(self.said), self.of)

    def set__(self, x):
        self.name = x.name
        self.said = x.said
        self.of = x.of


# program.sk:1502
def sound__1(p, t, at):
    sound__2(p, t, at, False)


# program.sk:411
def checkAll__1(p):
    i = 0
    while (i < size__17(p.all_)):
        instance = at__16(p.all_, i).v
        try:
            got__49 = run__1(p, instance)
        except Error__ as e__50:
            raise Error__(blamed__1(instance))
        i = (n__ if (n__ := i + 1) <= 4294967295 else over__())
    lately__1(p)
    for t, at in each__16(p.values):
        if has__3(p.heap, t):
            raise Error__(error__8(at, array__([b'a % is made by new, and a ref may be of it: there is no ', b'value of it, only a *%']), array__([said__5(t), said__5(t)])))
    for t, at in each__16(p.refs):
        if (not has__3(p.heap, t)):
            raise Error__(error__5(at, b'a ref is of what new makes, and nothing makes a % so', said__5(t)))


# go.sk:1629
def asGo__1(p, name):
    g = Go__1(p=p, frame=goFrame__1(None, True, text__2(b'mine__')))
    words__2(g.words, all__10(array__(G__.goWords)))
    for line in split__1(G__.goRuntime, 10):
        if (of := after__1(line, b'func c__')) is not None:
            put__4(g.cs, text__1(upTo__1(of, 40)), True)
    say__1(g, b'// ---- % ----', name)
    say__2(g, b'')
    say__1(g, b'func main() { run__(%) }', function__2(g, wayIn__1(p, name)))
    i = 0
    while (i < size__18(g.todo)):
        of = at__17(g.todo, i).copy__()
        say__2(g, b'')
        if (x := of.of) is not None:
            body__1(g, x, of.name)
        elif (t := of.struct_) is not None:
            structOf__1(g, t, of.name)
        elif (t := of.end) is not None:
            endOf__1(g, t, of.name)
        i = (n__ if (n__ := i + 1) <= 4294967295 else over__())
    b = Vec__5()
    append__4(b, G__.goRuntime)
    append__2(b, b'\n')
    for line in each__3(g.lines):
        append__5(b, line)
        append__2(b, b'\n')
    append__2(b, b'\n')
    for line in each__3(g.globals_):
        append__5(b, line)
        append__2(b, b'\n')
    return text__1(all__1(b))


# python.sk:1741
def asPython__1(p, name):
    y = Py__1(p=p, frame=pyFrame__1(None, True, text__2(b'mine__')))
    words__2(y.words, all__10(array__(G__.pyWords)))
    for line in split__1(G__.pyRuntime, 10):
        if (of := after__1(line, b'def c__')) is not None:
            put__4(y.cs, text__1(upTo__1(of, 40)), True)
    b = Vec__5()
    append__4(b, G__.pyRuntime)
    part__1(b, array__([filled__2(b'# ---- % ----', array__([name]))]))
    main_ = function__3(y, wayIn__1(p, name))
    i = 0
    while (i < size__19(y.todo)):
        of = at__18(y.todo, i).copy__()
        clear__1(y.lines)
        if (x := of.of) is not None:
            body__2(y, x, of.name)
        elif (t := of.class_) is not None:
            classOf__1(y, t, of.name)
        elif (t := of.copy) is not None:
            copyOf__1(y, t, of.name)
        elif (t := of.end) is not None:
            endOf__2(y, t, of.name)
        part__1(b, all__8(y.lines))
        i = (n__ if (n__ := i + 1) <= 4294967295 else over__())
    part__1(b, all__8(y.globals_))
    part__1(b, array__([text__2(b'if __name__ == "__main__":'), filled__2(b'    run__(%)', array__([main_]))]))
    return text__1(all__1(b))


# source.sk:54
def error__3(at, what):
    return error__9(at, text__2(what))


# types.sk:322
def append__5(b, t):
    append__4(b, all__2(t))


# text.sk:64
def string__1(b):
    count = size__2(b)
    pushBack__4(b, 0)
    resize__2(b, count)
    got__51 = items__(part__2(b, 0, 0))
    if got__51 is None:
        fatal__1(b'sk: a string of no bytes')
    at = got__51
    return text__(at)


# main.sk:46
def writeFile__1(path, of):
    flags = 524865
    fd = openFile__1(path, flags, 438)
    def make__52():
        c__close(fd)
    unread__54 = Defer__1(make__52)
    try:
        writeAll__1(fd, of)
    finally:
        end__1(unread__54)


# vec.sk:26
def room__1(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__1(v, count):
    while True:
        gives__55 = max__1(room__1(v), 4)
        break
        break
    room_ = gives__55
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, None)


# core.sk:160
def each__10(s):
    for i in range(s.n):
        yield s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))]


class Map__3(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__19() if entries is None else entries
        self.slots = Vec__3() if slots is None else slots

    def copy__(self):
        return Map__3(self.entries.copy__(), self.slots.copy__())

    def set__(self, x):
        self.entries.set__(x.entries)
        self.slots.set__(x.slots)


class Form__1(Thing__):
    __slots__ = ('of',)
    things__ = {}

    def __init__(self, of=None):
        self.of = of

    def copy__(self):
        return Form__1(self.of)

    def set__(self, x):
        self.of = x.of


# map.sk:79
def get__1(m, key):
    got__56 = which__1(m, key.copy__())
    if got__56 is None:
        return None
    i = got__56
    return at__19(m.entries, i).value


# map.sk:53
def size__7(m):
    return size__20(m.entries)


# map.sk:131
def put__3(m, key, value):
    if (at := find__2(m, key.copy__())) is not None:
        at.v = value
    else:
        add__3(m, Keyed__6(key.copy__(), value, hash__2(key.copy__())))


class Vec__6(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__6(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# map.sk:94
def find__1(m, key):
    got__57 = which__2(m, key)
    if got__57 is None:
        return None
    i = got__57
    return Field__(at__20(m.entries, i), 'value')


class Keyed__1(Thing__):
    __slots__ = ('key', 'value', 'hash_',)
    things__ = {}

    def __init__(self, key=None, value=None, hash_=0):
        self.key = key
        self.value = value
        self.hash_ = hash_

    def copy__(self):
        return Keyed__1(self.key, self.value, self.hash_)

    def set__(self, x):
        self.key = x.key
        self.value = x.value
        self.hash_ = x.hash_


# gc.sk:54
def hash__1(t):
    return hash__3(all__2(t))


# map.sk:123
def add__2(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__21(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__3(m.slots) * 3) <= 4294967295 else over__())):
        grow__6(m)
    slot__1(m, e.hash_, size__21(m.entries))
    pushBack__10(m.entries, e.copy__())


# vec.sk:114
def at__4(v, i):
    return item__(all__11(v), i)


class Vec__7(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__7(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


class Map__4(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__20() if entries is None else entries
        self.slots = Vec__3() if slots is None else slots

    def copy__(self):
        return Map__4(self.entries.copy__(), self.slots.copy__())

    def set__(self, x):
        self.entries.set__(x.entries)
        self.slots.set__(x.slots)


# vec.sk:47
def resize__1(v, count):
    if (count > room__6(v)):
        grow__7(v, count)
    for i in range(v.count, count):
        zero = Map__15()
        t__58 = taken__(zero, Map__15(), 0)
        (s__59 := array__(v.items.a)).a[s__59.o + (n__ if (n__ := i) < s__59.n else outside__(n__, s__59.n))].set__(t__58)
    v.count = count


# vec.sk:114
def at__5(v, i):
    return (s__60 := all__12(v)).a[s__60.o + (n__ if (n__ := i) < s__60.n else outside__(n__, s__60.n))]


# vec.sk:26
def room__2(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__2(v, count):
    while True:
        gives__61 = max__1(room__2(v), 4)
        break
        break
    room_ = gives__61
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, None)


# file.sk:8
def openFile__1(path, flags, bits):
    fd = c__open(path, flags, bits)
    if (fd < 0):
        raise Error__(c____errno_location().v)
    return fd


class Defer__1(Thing__):
    __slots__ = ('what',)
    things__ = {}

    def __init__(self, what=None):
        self.what = what

    def copy__(self):
        return Defer__1(self.what)

    def set__(self, x):
        self.what = x.what


def end__1(x):
    destroy__1(x)


# file.sk:21
def readAll__1(fd):
    got = Vec__5()
    while True:
        at = size__2(got)
        resize__2(got, (n__ if (n__ := at + 65536) <= 4294967295 else over__()))
        n = c__read(fd, at__7(got, at), 65536)
        resize__2(got, (n__ if (n__ := at + (n__ if 0 <= (n__ := max__2(n, 0)) <= 4294967295 else over__())) <= 4294967295 else over__()))
        if (not (n != 0)):
            return taken__(got, Vec__5(), 0)
        if ((n < 0) and (not isAgain__1())):
            raise Error__(c____errno_location().v)


# vec.sk:26
def room__3(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__3(v, count):
    while True:
        gives__62 = max__1(room__3(v), 4)
        break
        break
    room_ = gives__62
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, 0)


class Vec__8(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__8(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# vec.sk:7
def size__8(v):
    return v.count


# source.sk:249
def know__1(all_, binds):
    for word in split__1(bytesOf__(all_), 32):
        put__12(G__.known, text__1(word), binds)


# map.sk:131
def put__4(m, key, value):
    if (at := find__3(m, key)) is not None:
        at.v = value
    else:
        add__4(m, Keyed__7(key, value, hash__1(key)))


# vec.sk:11
def all__5(v):
    return part__(array__(v.items.a), 0, v.count)


class Token__1(Thing__):
    __slots__ = ('kind', 'text', 'path', 'line', 'column', 'binds', 'word',)
    things__ = {}

    def __init__(self, kind=0, text=None, path=None, line=0, column=0, binds=0, word=False):
        self.kind = kind
        self.text = text
        self.path = path
        self.line = line
        self.column = column
        self.binds = binds
        self.word = word

    def copy__(self):
        return Token__1(self.kind, self.text, self.path, self.line, self.column, self.binds, self.word)

    def set__(self, x):
        self.kind = x.kind
        self.text = x.text
        self.path = x.path
        self.line = x.line
        self.column = x.column
        self.binds = x.binds
        self.word = x.word


# source.sk:66
def error__4(at, what, a):
    return error__9(at, filled__3(what, a, a, a))


# map.sk:75
def has__1(m, key):
    return (which__3(m, key) is not None)


# vec.sk:113
def at__6(v, i):
    return item__(all__13(v), i)


# source.sk:87
def filled__1(what, a):
    return filled__3(what, a, a, a)


# source.sk:202
def isWord__1(b):
    return (((((b >= 97) and (b <= 122)) or ((b >= 65) and (b <= 90))) or (b == 95)) or isDigit__1(b))


# source.sk:199
def isDigit__1(b):
    return ((b >= 48) and (b <= 57))


# map.sk:75
def has__2(m, key):
    return (which__4(m, key) is not None)


class Wrong__1(Thing__):
    __slots__ = ('at', 'what',)
    things__ = {}

    def __init__(self, at=None, what=None):
        self.at = at
        self.what = what

    def copy__(self):
        return Wrong__1(self.at, self.what)

    def set__(self, x):
        self.at = x.at
        self.what = x.what


# text.sk:41
def append__6(b, n):
    room = bytearray(10)
    append__4(b, digitsIn__1(n, all__14(array__(room))))


# vec.sk:67
def pushBack__4(v, item):
    if (v.count == room__5(v)):
        grow__5(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__63 := array__(v.items.a)).a[s__63.o + (n__ if (n__ := v.count) < s__63.n else outside__(n__, s__63.n))] = item
    v.count = ((v.count + 1) & 4294967295)


# source.sk:183
def isVowel__1(first, second):
    if (first == 105):
        return isDigit__1(second)
    return (has__4(bytesOf__(b'AEIO'), first) and isWord__1(second))


# core.sk:13
def fatal__1(text):
    said__1(b'', text)
    leave__1(1)


# vec.sk:11
def all__6(v):
    return part__(array__(v.items.a), 0, v.count)


# source.sk:228
def begins__1(s, with_):
    return ((s.n >= with_.n) and same__1(part__(s, 0, with_.n), with_))


# flags.sk:32
def unnamed__1(b):
    return (b == 32)


# source.sk:326
def while___1(s, right):
    for i in range(s.n):
        if (not right(s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))])):
            return i
    return s.n


# source.sk:463
def lexer__1(path, depth):
    if (not (size__1(G__.known) != 0)):
        knowAll__1()
    l = Lexer__1(path=path)
    pushBack__3(l.depths, depth)
    return l


class Lexer__1(Thing__):
    __slots__ = ('path', 'tokens', 'comments', 'depths', 'brackets', 'line',)
    things__ = {'tokens': 0, 'comments': 0, 'depths': 0, 'brackets': 0}

    def __init__(self, path=None, tokens=None, comments=None, depths=None, brackets=None, line=0):
        self.path = path
        self.tokens = Vec__9() if tokens is None else tokens
        self.comments = Vec__10() if comments is None else comments
        self.depths = Vec__3() if depths is None else depths
        self.brackets = Vec__9() if brackets is None else brackets
        self.line = line

    def copy__(self):
        return Lexer__1(self.path, self.tokens.copy__(), self.comments.copy__(), self.depths.copy__(), self.brackets.copy__(), self.line)

    def set__(self, x):
        self.path = x.path
        self.tokens.set__(x.tokens)
        self.comments.set__(x.comments)
        self.depths.set__(x.depths)
        self.brackets.set__(x.brackets)
        self.line = x.line


# vec.sk:114
def at__7(v, i):
    return item__(all__1(v), i)


# source.sk:364
def wrongAt__1(l, column, what):
    return wrongAt__2(l, column, what, bytesOf__(b''))


# source.sk:384
def read__1(l, line):
    at = while___1(line, unnamed__2)
    if (at == line.n):
        return
    if begins__2(rest__2(line, at), b'//'):
        comment__1(l, token__1(l, 7, trimmed__1(rest__2(line, at)), (n__ if (n__ := at + 1) <= 4294967295 else over__())), True)
        return
    if (line.a[line.o + (n__ if (n__ := at) < line.n else outside__(n__, line.n))] == 9):
        raise Error__(wrongAt__1(l, (n__ if (n__ := at + 1) <= 4294967295 else over__()), b'a tab: a line is indented by spaces'))
    if (not (size__22(l.brackets) != 0)):
        indented__1(l, at)
    more = 0
    while (at < line.n):
        s = rest__2(line, at)
        column = (n__ if 0 <= (n__ := (n__ if (n__ := at + 1) <= 4294967295 else over__()) - more) else over__())
        of = tokenOf__1(s)
        kind, count = (of.kind, of.count)
        if (s.a[s.o + (n__ if (n__ := 0) < s.n else outside__(n__, s.n))] == 35):
            raise Error__(wrongAt__1(l, column, b'a comment begins with //'))
        if (kind == 0):
            raise Error__(wrongAt__2(l, column, b'no token begins with %', part__(s, 0, count)))
        at = (n__ if (n__ := at + count) <= 4294967295 else over__())
        t = token__1(l, kind, trimmed__1(part__(s, 0, count)), column)
        if (kind == 7):
            comment__1(l, t, False)
        elif (kind != 6):
            bracket__1(l, t)
            pushBack__11(l.tokens, t)
        if ((kind == 3) or (kind == 4)):
            t__64 = (n__ if 0 <= (n__ := count - width__1(part__(s, 0, count))) else over__())
            more = (n__ if (n__ := more + t__64) <= 4294967295 else over__())
    if (not (size__22(l.brackets) != 0)):
        put__5(l, 10, (n__ if (n__ := line.n + 1) <= 4294967295 else over__()))


# source.sk:360
def put__5(l, kind, column):
    pushBack__11(l.tokens, token__1(l, kind, bytesOf__(b''), column))


# parse.sk:88
def construct__2(p, l):
    takeOver__1(p, l)


# parse.sk:372
def expression__1(p):
    return expression__2(p, 1, False)


# parse.sk:165
def ends__2(p):
    if (not over__1(p)):
        what = (b'what a function in brackets does' if (p.inside > 0) else b'a line')
        raise Error__(error__10(now__1(p), b'% ends here, not with %', bytesOf__(what), all__2(said__6(now__1(p)))))
    takes__1(p, 10)


# flags.sk:47
def isOf__1(e):
    if (of := asWithin__1(e)) is not None:
        return isOf__1(of.of)
    if (of := asUnary__1(e)) is not None:
        if is__2(of.op, b'not'):
            return (not isOf__1(of.of))
    if (of := asBinary__1(e)) is not None:
        if (is__2(of.op, b'and') or is__2(of.op, b'or')):
            left = isOf__1(of.left)
            right = isOf__1(of.right)
            return ((left and right) if is__2(of.op, b'and') else (left or right))
    if (of := asName__1(e)) is not None:
        if (not has__4(all__2(of.name), 46)):
            put__4(G__.flagsAsked, of.name, True)
            return isRaised__1(all__2(of.name))
    raise Error__(error__3(e.at, b'what a file is of are flags, with and, or, not and brackets'))


# source.sk:474
def lex__1(path, of):
    l = lexer__1(path, 0)
    for line in split__1(of, 10):
        l.line = (n__ if (n__ := l.line + 1) <= 4294967295 else over__())
        read__1(l, line)
    if (open_ := pop__1(l.brackets)) is not None:
        raise Error__(error__4(open_, b'% is not closed', all__2(quoted__1(all__2(open_.text)))))
    l.line = (n__ if (n__ := l.line + 1) <= 4294967295 else over__())
    for unread__65 in range(1, size__3(l.depths)):
        put__5(l, 9, 1)
    put__5(l, 11, 1)
    return l


# parse.sk:91
def takeOver__1(p, l):
    swap__(p.tokens, l.tokens, 0)
    swap__(p.comments, l.comments, 0)


# vec.sk:117
def each__11(v):
    for i in range(size__23(v)):
        yield at__21(v, i).copy__()


class Comment__1(Thing__):
    __slots__ = ('token', 'own',)
    things__ = {}

    def __init__(self, token=None, own=False):
        self.token = token
        self.own = own

    def copy__(self):
        return Comment__1(self.token, self.own)

    def set__(self, x):
        self.token = x.token
        self.own = x.own


class Vec__9(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__9(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


class Vec__10(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__10(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


class Vec__11(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__11(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# parse.sk:99
def now__1(p):
    return at__22(p.tokens, p.i).v


# parse.sk:1235
def item__1(p):
    first = now__1(p)
    attribute = Box__(None)
    noted = attributes__1(p, attribute)
    at = now__1(p)
    foreign = takes__2(p, b'extern')
    if takes__2(p, b'fn'):
        name = name__1(p)
        types = letters__1(p)
        head = head__1(p, True, True)
        if (word := attribute.v) is not None:
            if foreign:
                raise Error__(error__4(at, b'@% is of a function that is written here', all__2(word)))
        if (noted.cold and noted.inline):
            raise Error__(error__1(at, b'@cold keeps a function out of who calls it, and %', b'@inline puts it there'))
        body = None
        if foreign:
            ends__2(p)
        else:
            body = under__1(p, True, False)
        made = Function__1(types=taken__(types, Vec__2(), 0), head=head, body=body, foreign=foreign, said=noted.copy__())
        return asItem__1(made, name, first)
    if (word := attribute.v) is not None:
        raise Error__(error__4(at, b'@% is of a function', all__2(word)))
    if takes__2(p, b'struct'):
        return struct___1(p, first, foreign)
    if foreign:
        raise Error__(error__3(at, b'extern is a function or a struct'))
    if takes__2(p, b'enum'):
        members = Vec__21()
        need__1(p, b':')
        begins__3(p)
        while (not takes__1(p, 9)):
            name = name__1(p)
            value = None
            if takes__2(p, b'='):
                value = expression__1(p)
            pushBack__12(members, Member__1(name, copy__1(value)))
            ends__2(p)
        return asItem__2(Enum__1(members=taken__(members, Vec__21(), 0)), at, first)
    if takes__2(p, b'type'):
        name = name__1(p)
        types = letters__1(p)
        need__1(p, b'=')
        of = shape__1(p)
        ends__2(p)
        return asItem__3(Alias__1(types=taken__(types, Vec__2(), 0), of=of.copy__()), name, first)
    if (takes__2(p, b'const') or takes__2(p, b'var')):
        name = name__1(p)
        global_ = Global__1(constant=says__1(at, b'const'), of=None, value=None)
        if takes__2(p, b':'):
            global_.of = shape__1(p)
        if takes__2(p, b'='):
            global_.value = value__3(p)
            end__2(p)
        else:
            ends__2(p)
        return asItem__4(global_, name, first)
    if says__1(at, b'when'):
        raise Error__(error__1(at, b'a when is in a function: which files are of a program %', b'their first lines say, // sk:build'))
    raise Error__(error__4(at, b'a file is of functions, structs, enums, types, consts and vars, not %', all__2(said__6(at))))


# vec.sk:67
def pushBack__5(v, item):
    if (v.count == room__4(v)):
        grow__4(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__66 = item.copy__()
    (s__67 := array__(v.items.a)).a[s__67.o + (n__ if (n__ := v.count) < s__67.n else outside__(n__, s__67.n))].set__(t__66)
    v.count = ((v.count + 1) & 4294967295)


# vec.sk:26
def room__4(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__4(v, count):
    while True:
        gives__68 = max__1(room__4(v), 4)
        break
        break
    room_ = gives__68
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Item__1(), Item__1.copy__)


# vec.sk:26
def room__5(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__5(v, count):
    while True:
        gives__69 = max__1(room__5(v), 4)
        break
        break
    room_ = gives__69
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, 0)


# source.sk:208
def isSpace__1(b):
    return ((b == 32) or ((b >= 9) and (b <= 13)))


class Entry__1(Thing__):
    __slots__ = ('of', 'from_', 'count', 'read',)
    things__ = {}

    def __init__(self, of=None, from_=0, count=0, read=None):
        self.of = of
        self.from_ = from_
        self.count = count
        self.read = read

    def copy__(self):
        return Entry__1(self.of, self.from_, self.count, self.read)

    def set__(self, x):
        self.of = x.of
        self.from_ = x.from_
        self.count = x.count
        self.read = x.read


# map.sk:79
def get__2(m, key):
    got__70 = which__5(m, key)
    if got__70 is None:
        return None
    i = got__70
    return at__23(m.entries, i).value


# names.sk:270
def said__2(e):
    return part__3(e.of, e.from_, e.count)


# map.sk:131
def put__6(m, key, value):
    if (at := find__4(m, key)) is not None:
        at.v = value
    else:
        add__5(m, Keyed__8(key, value, hash__1(key)))


class Map__5(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__22() if entries is None else entries
        self.slots = Vec__3() if slots is None else slots

    def copy__(self):
        return Map__5(self.entries.copy__(), self.slots.copy__())

    def set__(self, x):
        self.entries.set__(x.entries)
        self.slots.set__(x.slots)


class Map__6(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__23() if entries is None else entries
        self.slots = Vec__3() if slots is None else slots

    def copy__(self):
        return Map__6(self.entries.copy__(), self.slots.copy__())

    def set__(self, x):
        self.entries.set__(x.entries)
        self.slots.set__(x.slots)


class Map__7(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__24() if entries is None else entries
        self.slots = Vec__3() if slots is None else slots

    def copy__(self):
        return Map__7(self.entries.copy__(), self.slots.copy__())

    def set__(self, x):
        self.entries.set__(x.entries)
        self.slots.set__(x.slots)


class Map__8(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__25() if entries is None else entries
        self.slots = Vec__3() if slots is None else slots

    def copy__(self):
        return Map__8(self.entries.copy__(), self.slots.copy__())

    def set__(self, x):
        self.entries.set__(x.entries)
        self.slots.set__(x.slots)


class Map__9(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__26() if entries is None else entries
        self.slots = Vec__3() if slots is None else slots

    def copy__(self):
        return Map__9(self.entries.copy__(), self.slots.copy__())

    def set__(self, x):
        self.entries.set__(x.entries)
        self.slots.set__(x.slots)


class Map__10(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__27() if entries is None else entries
        self.slots = Vec__3() if slots is None else slots

    def copy__(self):
        return Map__10(self.entries.copy__(), self.slots.copy__())

    def set__(self, x):
        self.entries.set__(x.entries)
        self.slots.set__(x.slots)


class Map__11(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__28() if entries is None else entries
        self.slots = Vec__3() if slots is None else slots

    def copy__(self):
        return Map__11(self.entries.copy__(), self.slots.copy__())

    def set__(self, x):
        self.entries.set__(x.entries)
        self.slots.set__(x.slots)


class Map__12(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__29() if entries is None else entries
        self.slots = Vec__3() if slots is None else slots

    def copy__(self):
        return Map__12(self.entries.copy__(), self.slots.copy__())

    def set__(self, x):
        self.entries.set__(x.entries)
        self.slots.set__(x.slots)


class Map__13(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__30() if entries is None else entries
        self.slots = Vec__3() if slots is None else slots

    def copy__(self):
        return Map__13(self.entries.copy__(), self.slots.copy__())

    def set__(self, x):
        self.entries.set__(x.entries)
        self.slots.set__(x.slots)


class Map__14(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__31() if entries is None else entries
        self.slots = Vec__3() if slots is None else slots

    def copy__(self):
        return Map__14(self.entries.copy__(), self.slots.copy__())

    def set__(self, x):
        self.entries.set__(x.entries)
        self.slots.set__(x.slots)


class Vec__12(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__12(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


class Vec__13(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__13(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# vec.sk:7
def size__9(v):
    return v.count


# vec.sk:113
def at__8(v, i):
    return (s__71 := all__15(v)).a[s__71.o + (n__ if (n__ := i) < s__71.n else outside__(n__, s__71.n))]


class Function__1(Thing__):
    __slots__ = ('types', 'head', 'body', 'foreign', 'said',)
    things__ = {'types': 0, 'said': 0}

    def __init__(self, types=None, head=None, body=None, foreign=False, said=None):
        self.types = Vec__2() if types is None else types
        self.head = head
        self.body = body
        self.foreign = foreign
        self.said = Said__1() if said is None else said

    def copy__(self):
        return Function__1(self.types.copy__(), self.head, self.body, self.foreign, self.said.copy__())

    def set__(self, x):
        self.types.set__(x.types)
        self.head = x.head
        self.body = x.body
        self.foreign = x.foreign
        self.said.set__(x.said)


class Vec__14(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__14(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


class Shape__1(Thing__):
    __slots__ = ('is_', 'at',)
    things__ = {}

    def __init__(self, is_=None, at=None):
        self.is_ = is_
        self.at = at

    def copy__(self):
        return Shape__1(self.is_, self.at)

    def set__(self, x):
        self.is_ = x.is_
        self.at = x.at


# vec.sk:18
def all__7(v):
    return part__(array__(v.items.a), 0, v.count)


class Enum__1(Thing__):
    __slots__ = ('members',)
    things__ = {'members': 0}

    def __init__(self, members=None):
        self.members = Vec__21() if members is None else members

    def copy__(self):
        return Enum__1(self.members.copy__())

    def set__(self, x):
        self.members.set__(x.members)


# numbers.sk:10
def num__1(n):
    return Num__1(False, (n__ if 0 <= (n__ := n) <= 18446744073709551615 else over__()))


# vec.sk:7
def size__10(v):
    return v.count


# vec.sk:113
def at__9(v, i):
    return (s__72 := all__16(v)).a[s__72.o + (n__ if (n__ := i) < s__72.n else outside__(n__, s__72.n))]


class Member__1(Thing__):
    __slots__ = ('name', 'value',)
    things__ = {}

    def __init__(self, name=None, value=None):
        self.name = name
        self.value = value

    def copy__(self):
        return Member__1(self.name, copy__1(self.value))

    def set__(self, x):
        self.name = x.name
        self.value = x.value


# program.sk:511
def free__1(p, at):
    isNamed__1(at)
    if (isThere__1(p, at.text) or has__5(p.functions, at.text)):
        raise Error__(error__5(at, b'% is there already', at.text))


def copy__1(x):
    return None if x is None else x.copy__()


# check.sk:57
def nobody__1(p):
    k = Checker__1(p=p, letters=Letters__1())
    first = frameOf__1(text__2(b'nothing here'), nothing__1(), False)
    first.named = True
    pushBack__13(k.frames, first)
    return k


# check.sk:511
def value__1(k, e):
    return value__4(k, e, None, 0)


class Value__1(Thing__):
    __slots__ = ('is_', 't', 'at', 'of', 'known', 'place', 'changes', 'root', 'holds', 'throws_',)
    things__ = {'is_': 0, 'of': 0}

    def __init__(self, is_=None, t=None, at=None, of=None, known=None, place=False, changes=False, root=None, holds=None, throws_=False):
        self.is_ = Kind__1() if is_ is None else is_
        self.t = t
        self.at = at
        self.of = Vec__32() if of is None else of
        self.known = known
        self.place = place
        self.changes = changes
        self.root = root
        self.holds = holds
        self.throws_ = throws_

    def copy__(self):
        return Value__1(self.is_.copy__(), self.t, self.at, self.of.copy__(), copy__2(self.known), self.place, self.changes, self.root, self.holds, self.throws_)

    def set__(self, x):
        self.is_.set__(x.is_)
        self.t = x.t
        self.at = x.at
        self.of.set__(x.of)
        self.known = x.known
        self.place = x.place
        self.changes = x.changes
        self.root = x.root
        self.holds = x.holds
        self.throws_ = x.throws_


def copy__2(x):
    return None if x is None else x.copy__()


# types.sk:247
def isNumeric__1(t):
    return ((t.kind == 0) or (t.kind == 13))


class Expr__1(Thing__):
    __slots__ = ('is_', 'at',)
    things__ = {}

    def __init__(self, is_=None, at=None):
        self.is_ = is_
        self.at = at

    def copy__(self):
        return Expr__1(self.is_, self.at)

    def set__(self, x):
        self.is_ = x.is_
        self.at = x.at


# program.sk:171
def constant__1(n, t, at):
    v = asValue__1(VConst__1(), t, at)
    v.known = n.copy__()
    return v


class Global___1(Thing__):
    __slots__ = ('name', 'at', 'fixed', 'said', 'given', 't', 'value', 'open_', 'called',)
    things__ = {}

    def __init__(self, name=None, at=None, fixed=False, said=None, given=None, t=None, value=None, open_=False, called=None):
        self.name = name
        self.at = at
        self.fixed = fixed
        self.said = said
        self.given = given
        self.t = t
        self.value = value
        self.open_ = open_
        self.called = called

    def copy__(self):
        return Global___1(self.name, self.at, self.fixed, copy__3(self.said), copy__1(self.given), self.t, self.value, self.open_, self.called)

    def set__(self, x):
        self.name = x.name
        self.at = x.at
        self.fixed = x.fixed
        self.said = x.said
        self.given = x.given
        self.t = x.t
        self.value = x.value
        self.open_ = x.open_
        self.called = x.called


# map.sk:131
def put__7(m, key, value):
    if (at := find__5(m, key)) is not None:
        at.v = value
    else:
        add__6(m, Keyed__3(key, value, hash__1(key)))


# numbers.sk:60
def plus__1(a, b):
    if (a.below == b.below):
        size = ((a.size + b.size) & 18446744073709551615)
        if (size < a.size):
            return None
        return signed__1(a.below, size)
    if (a.size >= b.size):
        return signed__1(a.below, (n__ if 0 <= (n__ := a.size - b.size) else over__()))
    return signed__1(b.below, (n__ if 0 <= (n__ := b.size - a.size) else over__()))


# source.sk:191
def orElse__3(x, other):
    got__73 = copy__2(x)
    if got__73 is None:
        return other.copy__()
    return got__73


# program.sk:588
def isMade__1(p, at, of):
    while True:
        if p.gc:
            gives__74 = ((is__2(at.text, b'Array') and (size__5(of.types) == 1)) or (is__2(at.text, b'Any') and (not (size__5(of.types) != 0))))
            break
        else:
            gives__74 = (is__2(at.text, b'Ref') and (size__5(of.types) == 1))
            break
        break
    right = gives__74
    if (not right):
        raise Error__(error__6(at, b'the compiler makes no %%: an extern struct is %', array__([at.text, text__2((b' with a GC' if p.gc else b'')), text__2((b'Array<T> or Any' if p.gc else b'Ref<T>'))])))


# vec.sk:18
def all__8(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:98
def append__7(v, items):
    count = (n__ if (n__ := v.count + items.n) <= 4294967295 else over__())
    if (count > room__2(v)):
        grow__2(v, count)
    copy__(part__(array__(v.items.a), v.count, items.n), items)
    v.count = count


# vec.sk:67
def pushBack__6(v, item):
    if (v.count == room__7(v)):
        grow__8(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__75 = item.copy__()
    (s__76 := array__(v.items.a)).a[s__76.o + (n__ if (n__ := v.count) < s__76.n else outside__(n__, s__76.n))].set__(t__75)
    v.count = ((v.count + 1) & 4294967295)


# map.sk:131
def put__8(m, key, value):
    if (at := find__6(m, key)) is not None:
        at.v = value
    else:
        add__7(m, Keyed__5(key, value, hash__1(key)))


# tree.sk:1007
def asAlias__1(u):
    return as__(u.is_, Alias__1)


class Alias__1(Thing__):
    __slots__ = ('types', 'of',)
    things__ = {'types': 0, 'of': 0}

    def __init__(self, types=None, of=None):
        self.types = Vec__2() if types is None else types
        self.of = Shape__1() if of is None else of

    def copy__(self):
        return Alias__1(self.types.copy__(), self.of.copy__())

    def set__(self, x):
        self.types.set__(x.types)
        self.of.set__(x.of)


# map.sk:131
def put__9(m, key, value):
    if (at := find__7(m, key)) is not None:
        at.v = value
    else:
        add__8(m, Keyed__2(key, value, hash__1(key)))


# tree.sk:1015
def asGlobal__1(u):
    return as__(u.is_, Global__1)


class Global__1(Thing__):
    __slots__ = ('constant', 'of', 'value',)
    things__ = {}

    def __init__(self, constant=False, of=None, value=None):
        self.constant = constant
        self.of = of
        self.value = value

    def copy__(self):
        return Global__1(self.constant, copy__3(self.of), copy__1(self.value))

    def set__(self, x):
        self.constant = x.constant
        self.of = x.of
        self.value = x.value


def copy__3(x):
    return None if x is None else x.copy__()


# tree.sk:338
def asNew__1(u):
    return as__(u.is_, New__1)


class New__1(Thing__):
    __slots__ = ('of', 'args', 'parts',)
    things__ = {'of': 0}

    def __init__(self, of=None, args=None, parts=None):
        self.of = Shape__1() if of is None else of
        self.args = args
        self.parts = parts

    def copy__(self):
        return New__1(self.of.copy__(), self.args, self.parts)

    def set__(self, x):
        self.of.set__(x.of)
        self.args = x.args
        self.parts = x.parts


# program.sk:625
def newOf__1(p, s):
    if (named_ := asNamed__1(s)) is not None:
        if (alias := get__5(p.aliases, named_.name)) is not None:
            newOf__1(p, alias.of)
        elif has__6(p.records, named_.name):
            put__4(p.news, named_.name, True)


# walk.sk:27
def walk__1(b, look):
    for i in range(size__24(b.steps)):
        if walk__3(at__24(b.steps, i), look):
            return True
    return False


# walk.sk:17
def walk__2(e, look):
    what = look(None, e)
    return ((what == 2) or ((what == 0) and inner__1(e, look)))


# program.sk:518
def isThere__1(p, name):
    return (((has__7(G__.plain, name) or has__6(p.records, name)) or has__8(p.aliases, name)) or has__9(p.globals_, name))


# program.sk:754
def isOfLanguage__1(name):
    return (((((is__2(name, b'select') or is__2(name, b'wrap')) or is__2(name, b'cast')) or is__2(name, b'slice')) or is__2(name, b'embed')) or (wrapping__1(name) is not None))


# source.sk:95
def error__5(at, what, of):
    return error__9(at, filled__4(array__([what]), array__([of])))


class Head__1(Thing__):
    __slots__ = ('params', 'throws_', 'result',)
    things__ = {'params': 0}

    def __init__(self, params=None, throws_=False, result=None):
        self.params = Vec__33() if params is None else params
        self.throws_ = throws_
        self.result = result

    def copy__(self):
        return Head__1(self.params.copy__(), self.throws_, copy__3(self.result))

    def set__(self, x):
        self.params.set__(x.params)
        self.throws_ = x.throws_
        self.result = x.result


# vec.sk:117
def each__12(v):
    for i in range(size__25(v)):
        yield at__25(v, i).copy__()


class Param__1(Thing__):
    __slots__ = ('name', 'of',)
    things__ = {}

    def __init__(self, name=None, of=None):
        self.name = name
        self.of = of

    def copy__(self):
        return Param__1(self.name, copy__3(self.of))

    def set__(self, x):
        self.name = x.name
        self.of = x.of


# vec.sk:67
def pushBack__7(v, item):
    if (v.count == room__8(v)):
        grow__9(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__77 := array__(v.items.a)).a[s__77.o + (n__ if (n__ := v.count) < s__77.n else outside__(n__, s__77.n))] = item
    v.count = ((v.count + 1) & 4294967295)


# program.sk:979
def typeOf__2(p, s, letters, auto):
    return typeOf__4(p, s, s.at, letters, auto)


# tree.sk:94
def asNamed__1(u):
    return as__(u.is_, Named__1)


class Named__1(Thing__):
    __slots__ = ('name', 'args',)
    things__ = {'args': 0}

    def __init__(self, name=None, args=None):
        self.name = name
        self.args = Vec__34() if args is None else args

    def copy__(self):
        return Named__1(self.name, self.args.copy__())

    def set__(self, x):
        self.name = x.name
        self.args.set__(x.args)


# walk.sk:158
def yielding__1(b):
    found = None
    t__80 = b
    def make__78(s, e):
        nonlocal found
        if (step_ := s) is not None:
            if (asYield__1(step_) is not None):
                found = step_.at
                return 2
        if (of := e) is not None:
            if (asLambda__1(of) is not None):
                return 1
        return 0
    walk__1(t__80, make__78)
    return found


# program.sk:872
def isMade__2(p, f):
    got__81 = madeAs__2(p, f.name)
    if got__81 is None:
        raise Error__(error__8(f.at, array__([b'the compiler makes no %%, which is what extern says: what C ', b'has is said by c.']), array__([f.name, text__2((b' with a GC' if p.gc else b''))])))
    made = got__81
    l = Letters__1()
    for name in each__3(f.letters):
        put__11(l, name, named__1(12, text__2(b'T')))
    said_ = said__5(replaced__1(function__4(f.result, all__17(f.params), f.throws_), l))
    if (not isOneOf__1(all__2(said_), bytesOf__(made))):
        raise Error__(error__6(f.at, b'% is %, as the compiler makes it, not %', array__([f.name, text__2(made), said_])))


# source.sk:99
def error__6(at, what, of):
    return error__9(at, filled__4(array__([what]), of))


class Said__1(Thing__):
    __slots__ = ('exported', 'cold', 'inline',)
    things__ = {}

    def __init__(self, exported=None, cold=False, inline=False):
        self.exported = exported
        self.cold = cold
        self.inline = inline

    def copy__(self):
        return Said__1(self.exported, self.cold, self.inline)

    def set__(self, x):
        self.exported = x.exported
        self.cold = x.cold
        self.inline = x.inline


# vec.sk:7
def size__11(v):
    return v.count


# types.sk:227
def to__1(t):
    return at__26(t.of, 0).v


# vec.sk:117
def each__13(v):
    for i in range(size__26(v)):
        yield at__27(v, i).v


# program.sk:540
def shadows__1(p, at):
    if (g := get__6(p.globals_, at.text)) is not None:
        return ((not g.fixed) and same__2(g.at.path, at.path))
    return False


# map.sk:79
def get__3(m, key):
    got__82 = which__6(m, key)
    if got__82 is None:
        return None
    i = got__82
    return at__13(m.entries, i).value


# source.sk:191
def orElse__4(x, other):
    got__83 = x
    if got__83 is None:
        return other
    return got__83


# program.sk:897
def takesAll__1(p, f, g):
    if (size__11(f.params) != size__11(g.params)):
        return False
    opaque = Letters__1()
    for name in each__3(g.letters):
        put__11(opaque, name, named__1(5, filled__1(b'% of another', all__2(name))))
    letters = Letters__1()
    for i in range(size__11(f.params)):
        if (not relaxed__1(replaced__1(at__26(g.params, i).v, opaque), at__26(f.params, i).v, letters)):
            return False
    return True


# program.sk:259
def said__3(f):
    b = Vec__5()
    append__5(b, f.name)
    append__2(b, b'(')
    for i in range((1 if f.fields else 0), size__11(f.params)):
        if (i > (1 if f.fields else 0)):
            append__2(b, b', ')
        if (name := at__27(f.names, i).v) is not None:
            append__5(b, name.text)
        append__2(b, b': ')
        append__8(b, at__26(f.params, i).v)
    append__2(b, (b') throws' if f.throws_ else b')'))
    if (f.result is not nothing__1()):
        append__2(b, b' -> ')
        append__8(b, f.result)
    return text__1(all__1(b))


# numbers.sk:10
def num__2(n):
    return Num__1(False, n)


# numbers.sk:37
def said__4(n):
    b = Vec__5()
    if n.below:
        append__2(b, b'-')
    append__9(b, n.size)
    return text__1(all__1(b))


# vec.sk:67
def pushBack__8(v, item):
    if (v.count == room__9(v)):
        grow__10(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__84 := array__(v.items.a)).a[s__84.o + (n__ if (n__ := v.count) < s__84.n else outside__(n__, s__84.n))] = item
    v.count = ((v.count + 1) & 4294967295)


# map.sk:131
def put__10(m, key, value):
    if (at := find__8(m, key)) is not None:
        at.v = value
    else:
        add__9(m, Keyed__4(key, value, hash__1(key)))


# types.sk:240
def behind__1(t):
    if (t.kind == 6):
        return to__1(t)
    return t


# gc.sk:55
def same__2(a, b):
    return ((a is b) or same__1(all__2(a), all__2(b)))


# map.sk:53
def size__12(m):
    return size__27(m.entries)


class Keyed__2(Thing__):
    __slots__ = ('key', 'value', 'hash_',)
    things__ = {}

    def __init__(self, key=None, value=None, hash_=0):
        self.key = key
        self.value = value
        self.hash_ = hash_

    def copy__(self):
        return Keyed__2(self.key, self.value, self.hash_)

    def set__(self, x):
        self.key = x.key
        self.value = x.value
        self.hash_ = x.hash_


# vec.sk:113
def at__10(v, i):
    return (s__85 := all__18(v)).a[s__85.o + (n__ if (n__ := i) < s__85.n else outside__(n__, s__85.n))]


# types.sk:414
def put__11(l, name, t):
    if (i := which__7(l, name)) is not None:
        at__28(l.types, i).v = t
    else:
        pushBack__2(l.names, name)
        pushBack__14(l.types, t)


class Vec__15(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__15(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# vec.sk:114
def at__11(v, i):
    return item__(all__8(v), i)


# program.sk:988
def typeOf__3(p, s, letters):
    return typeOf__4(p, s, s.at, letters, None)


# map.sk:53
def size__13(m):
    return size__28(m.entries)


class Keyed__3(Thing__):
    __slots__ = ('key', 'value', 'hash_',)
    things__ = {}

    def __init__(self, key=None, value=None, hash_=0):
        self.key = key
        self.value = value
        self.hash_ = hash_

    def copy__(self):
        return Keyed__3(self.key, self.value, self.hash_)

    def set__(self, x):
        self.key = x.key
        self.value = x.value
        self.hash_ = x.hash_


# vec.sk:113
def at__12(v, i):
    return (s__86 := all__19(v)).a[s__86.o + (n__ if (n__ := i) < s__86.n else outside__(n__, s__86.n))]


# check.sk:515
def value__2(k, e, want):
    return value__4(k, e, want, 0)


# source.sk:191
def orElse__5(x, other):
    got__87 = x
    if got__87 is None:
        return other
    return got__87


# check.sk:820
def given__1(k, v, t, at):
    return given__2(k, v, t, at, True)


# program.sk:1715
def isConstant__1(v):
    is_ = v.is_
    if ((((((v.known is not None) or (asVNull__1(is_) is not None)) or (asVText__1(is_) is not None)) or (asVEmbed__1(is_) is not None)) or (asVFunction__1(is_) is not None)) or (asVOfC__1(is_) is not None)):
        return True
    if ((((asVWhole__1(is_) is None) and (asVList__1(is_) is None)) and (asVMake__1(is_) is None)) and (asVAs__1(is_) is None)):
        return False
    for x in each__17(v.of):
        if (not isConstant__1(x)):
            return False
    return True


# program.sk:1260
def isShort__1(p, t):
    if ((t.kind == 8) or (t.kind == 4)):
        return True
    if (t.kind == 6):
        return (not lives__1(p, to__1(t)))
    if isAround__1(t):
        t__90 = t.of
        def make__88(x):
            return isShort__1(p, x)
        return anyOf__1(t__90, make__88)
    if (t.kind != 5):
        return False
    if (known_ := get__7(p.shorts, t)) is not None:
        return known_
    put__13(p.shorts, t, False)
    t__93 = fieldsOf__1(p, t).types
    def make__91(x):
        return isShort__1(p, x)
    is_ = anyOf__1(t__93, make__91)
    put__13(p.shorts, t, is_)
    return is_


# program.sk:1416
def why__1(p, t):
    if (t.kind == 5):
        fields = fieldsOf__1(p, t)
        for i in range(size__5(fields.names)):
            if isShort__1(p, at__26(fields.types, i).v):
                inner = why__1(p, at__26(fields.types, i).v)
                if (at__26(fields.types, i).v.kind == 5):
                    return inner
                return filled__2(b'%.% is %', array__([t.name, at__6(fields.names, i).v, said__5(at__26(fields.types, i).v)]))
    if isAround__1(t):
        for x in each__15(t.of):
            if isShort__1(p, x):
                return why__1(p, x)
    return filled__1(b'% is one', all__2(said__5(t)))


# program.sk:1317
def zeroed__1(p, t, at, what):
    if (why := lacks__1(p, t)) is not None:
        raise Error__(error__6(at, b'%: there is no % of zeros, %', array__([what, said__5(t), why])))


# map.sk:53
def size__14(m):
    return size__29(m.entries)


class Keyed__4(Thing__):
    __slots__ = ('key', 'value', 'hash_',)
    things__ = {}

    def __init__(self, key=None, value=None, hash_=0):
        self.key = key
        self.value = value
        self.hash_ = hash_

    def copy__(self):
        return Keyed__4(self.key, self.value, self.hash_)

    def set__(self, x):
        self.key = x.key
        self.value = x.value
        self.hash_ = x.hash_


# vec.sk:113
def at__13(v, i):
    return (s__94 := all__20(v)).a[s__94.o + (n__ if (n__ := i) < s__94.n else outside__(n__, s__94.n))]


class Vec__16(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__16(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# vec.sk:7
def size__15(v):
    return v.count


# vec.sk:113
def at__14(v, i):
    return item__(all__21(v), i)


class Vec__17(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__17(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# source.sk:106
def error__7(at, what, of):
    return error__9(at, filled__4(what, array__([of])))


# types.sk:407
def get__4(l, name):
    got__95 = which__7(l, name)
    if got__95 is None:
        return None
    i = got__95
    return at__29(l.types, i).v


# vec.sk:117
def each__14(v):
    for i in range(size__17(v)):
        yield at__30(v, i).v


class Instance__1(Thing__):
    __slots__ = ('fn_', 'letters', 'params', 'result', 'vars_', 'body', 'at', 'near', 'after', 'id_', 'called',)
    things__ = {'params': 0, 'vars_': 0, 'body': 0, 'after': 0}

    def __init__(self, fn_=None, letters=None, params=None, result=None, vars_=None, body=None, at=None, near=False, after=None, id_=0, called=None):
        self.fn_ = fn_
        self.letters = letters
        self.params = Vec__1() if params is None else params
        self.result = result
        self.vars_ = Vec__35() if vars_ is None else vars_
        self.body = Vec__36() if body is None else body
        self.at = at
        self.near = near
        self.after = Vec__12() if after is None else after
        self.id_ = id_
        self.called = called

    def copy__(self):
        return Instance__1(self.fn_, self.letters, self.params.copy__(), self.result, self.vars_.copy__(), self.body.copy__(), self.at, self.near, self.after.copy__(), self.id_, self.called)

    def set__(self, x):
        self.fn_ = x.fn_
        self.letters = x.letters
        self.params.set__(x.params)
        self.result = x.result
        self.vars_.set__(x.vars_)
        self.body.set__(x.body)
        self.at = x.at
        self.near = x.near
        self.after.set__(x.after)
        self.id_ = x.id_
        self.called = x.called


# program.sk:966
def isSame__1(a, b):
    for i in range(size__30(a.types)):
        if (x := at__29(a.types, i).v) is not None:
            if (y := at__29(b.types, i).v) is not None:
                if (x is not y):
                    return False
    return True


# types.sk:430
def replaced__1(t, l):
    if (t.kind == 12):
        got__96 = get__4(l, t.name)
        if got__96 is None:
            return t
        return got__96
    if (not isOpen__1(t)):
        return t
    made = Type__1(kind=t.kind, name=t.name, changes=t.changes, throws_=t.throws_, count=t.count)
    for x in each__15(t.of):
        pushBack__1(made.of, replaced__1(x, l))
    return theOne__1(made)


# vec.sk:117
def each__15(v):
    for i in range(size__11(v)):
        yield at__26(v, i).v


# vec.sk:67
def pushBack__9(v, item):
    if (v.count == room__10(v)):
        grow__11(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__97 := array__(v.items.a)).a[s__97.o + (n__ if (n__ := v.count) < s__97.n else outside__(n__, s__97.n))] = item
    v.count = ((v.count + 1) & 4294967295)


# map.sk:53
def size__16(m):
    return size__31(m.entries)


class Keyed__5(Thing__):
    __slots__ = ('key', 'value', 'hash_',)
    things__ = {}

    def __init__(self, key=None, value=None, hash_=0):
        self.key = key
        self.value = value
        self.hash_ = hash_

    def copy__(self):
        return Keyed__5(self.key, self.value, self.hash_)

    def set__(self, x):
        self.key = x.key
        self.value = x.value
        self.hash_ = x.hash_


# vec.sk:113
def at__15(v, i):
    return (s__98 := all__22(v)).a[s__98.o + (n__ if (n__ := i) < s__98.n else outside__(n__, s__98.n))]


class Vec__18(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__18(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# vec.sk:18
def all__9(v):
    return part__(array__(v.items.a), 0, v.count)


# program.sk:1507
def sound__2(p, t, at, behind):
    if (((t.kind == 5) and (not behind)) and (not has__3(p.values, t))):
        put__14(p.values, t, at)
    if (not behind):
        for x in each__15(p.within):
            if (x is t):
                raise Error__(error__6(at, b'a % has a % in it, which has no end: a Ref is of another', array__([said__5(t), said__5(t)])))
    while True:
        if behind:
            gives__99 = p.behind
            break
        else:
            gives__99 = p.known
            break
        break
    known_ = gives__99
    if has__10(known_, t):
        return
    put__13(known_, t, True)
    if (layout := layout__1(p, t)) is not None:
        if (layout.opaque and (not behind)):
            raise Error__(error__5(at, b'C does not say what is in a %: it is only behind a pointer', said__5(t)))
        return
    if (t.kind != 5):
        inner = ((t.kind == 6) or (t.kind == 11))
        for of in each__15(t.of):
            sound__2(p, of, at, inner)
        return
    if (size__11(t.of) != 0):
        keepsSound__1(p, t, at)
    around = Vec__1()
    swap__(around, p.within, 0)
    if (not behind):
        append__10(p.within, all__11(around))
    pushBack__1(p.within, t)
    fields = fieldsOf__1(p, t)
    for of in each__15(fields.types):
        sound__1(p, of, at)
    swap__(around, p.within, 0)
    if (f := destroyOf__1(p, t)) is not None:
        if (not isOpen__1(t)):
            letters = Letters__1()
            relaxed__1(pointer__1(t, True), at__4(f.params, 0).v, letters)
            instance__1(p, f, letters, at)


# vec.sk:7
def size__17(v):
    return v.count


# vec.sk:114
def at__16(v, i):
    return item__(all__23(v), i)


# check.sk:68
def run__1(p, x):
    f = x.fn_
    k = Checker__1(p=p, of=x, letters=x.letters)
    first = frameOf__1(f.name, x.result, f.throws_)
    first.named = True
    pushBack__13(k.frames, first)
    scope = Scope__1()
    pushBack__15(k.scopes, scope)
    got__100 = f.of
    if got__100 is None:
        return
    of = got__100
    got__101 = of.body
    if got__101 is None:
        return
    body = got__101
    constructs = is__2(f.name, b'construct')
    for i in range(size__11(x.params)):
        if (name := at__31(f.names, i).v) is not None:
            t = at__4(x.params, i).v
            sound__1(p, t, name)
            isParameter__1(p, t, name)
            var_ = declared__1(k, name, t)
            var_.param = True
            var_.fixed = (constructs and (i == 0))
    if constructs:
        wholeOf__1(k, to__1(at__4(x.params, 0).v), body)
    sound__1(p, x.result, f.at)
    append__11(x.vars_, all__24(scope.of))
    leaves = block___1(k, body, x.body)
    if (((not leaves) and (x.result is not nothing__1())) and (not f.yields)):
        raise Error__(error__6(f.at, b'% ends without the % it gives', array__([f.name, said__5(x.result)])))
    for check in each__18(k.checks):
        outlives__1(k, check)
    for call in each__19(k.calls):
        called__1(k, call)


# program.sk:470
def blamed__1(x):
    if (at := x.at) is not None:
        if (error := G__.wrong) is not None:
            if (size__5(x.letters.names) != 0):
                b = Vec__5()
                append__5(b, x.fn_.name)
                append__2(b, b' of ')
                for i in range(size__5(x.letters.names)):
                    if (i != 0):
                        append__2(b, b', ')
                    append__5(b, at__6(x.letters.names, i).v)
                    append__2(b, b' = ')
                    if (t := at__29(x.letters.types, i).v) is not None:
                        append__8(b, t)
                far = (not same__2(error.at.path, at.path))
                by = (error.at if far else at)
                where = filled__2(b'%:%:%', array__([by.path, said__4(num__2(by.line)), said__4(num__2(by.column))]))
                return error__6((at if far else error.at), b'%\n    in %, %', array__([error.what, text__1(all__1(b)), where]))
    return 22


# program.sk:439
def lately__1(p):
    todo = Vec__12()
    for x in each__14(p.all_):
        if x.near:
            pushBack__9(todo, x)
    while (size__17(todo) != 0):
        got__102 = pop__2(todo)
        if got__102 is None:
            return
        x = got__102
        for after in each__14(x.after):
            if (not after.near):
                after.near = True
                pushBack__9(todo, after)
    for l in each__20(p.late):
        while True:
            if (of := l.turns) is not None:
                gives__103 = of.near
                break
            else:
                gives__103 = True
                break
            break
        near = gives__103
        if (near and (not nobodys__1(p, l.t))):
            e = error__9(l.at, l.what)
            if (of := l.of) is not None:
                raise Error__(blamed__1(of))
            raise Error__(e)


# map.sk:138
def each__16(m):
    for i in range(size__32(m)):
        yield (at__32(m.entries, i).key, at__32(m.entries, i).value)


# map.sk:75
def has__3(m, key):
    return (which__8(m, key) is not None)


# types.sk:313
def said__5(t):
    if (known_ := t.text) is not None:
        return known_
    b = Vec__5()
    append__8(b, t)
    return text__1(all__1(b))


# source.sk:110
def error__8(at, what, of):
    return error__9(at, filled__4(what, of))


# go.sk:77
def goFrame__1(around, throws_, mine):
    return GoFrame__1(around=around, throws_=throws_, mine=mine)


class Go__1(Thing__):
    __slots__ = ('p', 'words', 'cs', 'counts', 'types', 'enders', 'todo', 'globals_', 'lines', 'deep', 'count', 'frame', 'fresh', 'at',)
    things__ = {'words': 0, 'cs': 0, 'counts': 0, 'types': 0, 'enders': 0, 'todo': 0, 'globals_': 0, 'lines': 0, 'fresh': 0}

    def __init__(self, p=None, words=None, cs=None, counts=None, types=None, enders=None, todo=None, globals_=None, lines=None, deep=0, count=0, frame=None, fresh=None, at=None):
        self.p = p
        self.words = Map__4() if words is None else words
        self.cs = Map__4() if cs is None else cs
        self.counts = Map__2() if counts is None else counts
        self.types = Map__16() if types is None else types
        self.enders = Map__16() if enders is None else enders
        self.todo = Vec__37() if todo is None else todo
        self.globals_ = Vec__2() if globals_ is None else globals_
        self.lines = Vec__2() if lines is None else lines
        self.deep = deep
        self.count = count
        self.frame = frame
        self.fresh = Vec__35() if fresh is None else fresh
        self.at = at

    def copy__(self):
        return Go__1(self.p, self.words.copy__(), self.cs.copy__(), self.counts.copy__(), self.types.copy__(), self.enders.copy__(), self.todo.copy__(), self.globals_.copy__(), self.lines.copy__(), self.deep, self.count, self.frame, self.fresh.copy__(), self.at)

    def set__(self, x):
        self.p = x.p
        self.words.set__(x.words)
        self.cs.set__(x.cs)
        self.counts.set__(x.counts)
        self.types.set__(x.types)
        self.enders.set__(x.enders)
        self.todo.set__(x.todo)
        self.globals_.set__(x.globals_)
        self.lines.set__(x.lines)
        self.deep = x.deep
        self.count = x.count
        self.frame = x.frame
        self.fresh.set__(x.fresh)
        self.at = x.at


# core.sk:131
def all__10(s):
    return s


# out.sk:99
def words__2(of, all_):
    for line in each__1(all_):
        for word in split__1(bytesOf__(line), 32):
            put__4(of, text__1(word), True)


# text.sk:29
def after__1(s, start):
    if (not begins__2(s, start)):
        return None
    return rest__2(s, c__strlen(start))


# go.sk:99
def say__1(g, what, of):
    say__3(g, filled__2(what, array__([of])))


# go.sk:98
def say__2(g, what):
    say__3(g, text__2(what))


# out.sk:105
def wayIn__1(p, name):
    for unread__104, fns in each__7(p.functions):
        for f in each__8(fns.of):
            if (of := f.of) is not None:
                if (by := of.said.exported) is not None:
                    if is__2(by, b'main'):
                        if (size__17(f.instances) != 0):
                            return at__16(f.instances, 0).v
    raise Error__(noWayIn__1(name))


# go.sk:1162
def function__2(g, of):
    if (name := of.called) is not None:
        return name
    name = once__1(g, of.fn_.name)
    of.called = name
    pushBack__16(g.todo, Todo__1(name, None, None, of))
    return name


# vec.sk:7
def size__18(v):
    return v.count


# vec.sk:114
def at__17(v, i):
    return (s__105 := all__25(v)).a[s__105.o + (n__ if (n__ := i) < s__105.n else outside__(n__, s__105.n))]


class Todo__1(Thing__):
    __slots__ = ('name', 'struct_', 'end', 'of',)
    things__ = {}

    def __init__(self, name=None, struct_=None, end=None, of=None):
        self.name = name
        self.struct_ = struct_
        self.end = end
        self.of = of

    def copy__(self):
        return Todo__1(self.name, self.struct_, self.end, self.of)

    def set__(self, x):
        self.name = x.name
        self.struct_ = x.struct_
        self.end = x.end
        self.of = x.of


# go.sk:1172
def body__1(g, of, name):
    f = of.fn_
    g.at = f.at
    vars_ = Vec__38()
    named_ = Vec__35()
    for i in range(size__11(of.params)):
        x = None
        if (not (size__26(f.names) != 0)):
            x = at__33(of.vars_, i).v
        elif (at := at__31(f.names, i).v) is not None:
            for y in each__21(of.vars_):
                if same__2(y.name, at.text):
                    x = y
        if (y := x) is not None:
            pushBack__17(named_, y)
        pushBack__18(vars_, x)
    frame = goFrame__1(None, True, named__3(g, b'mine'))
    frame.yields = f.yields
    g.frame = frame
    head = heads__1(g, all__26(vars_), all__11(of.params))
    while True:
        if f.yields:
            gives__106 = filled__2(b' func(func(%) bool)', array__([goType__1(g, of.result)]))
            break
        else:
            gives__106 = resulting__1(g, of.result)
            break
        break
    result = gives__106
    say__4(g, b'// %:%', array__([fileOf__1(f.at.path), said__4(num__2(f.at.line))]))
    say__4(g, b'func %(%)% {', array__([name, head, result]))
    g.deep = (n__ if (n__ := g.deep + 1) <= 4294967295 else over__())
    if f.yields:
        say__1(g, b'return func(yield__ func(%) bool) {', goType__1(g, of.result))
        g.deep = (n__ if (n__ := g.deep + 1) <= 4294967295 else over__())
        for x in each__21(named_):
            if x.changed:
                say__4(g, b'% := %', array__([local__1(g, x), local__1(g, x)]))
    was = Vec__2()
    swap__(was, g.lines, 0)
    ending__1(g, all__24(named_), all__27(of.body))
    if (not f.yields):
        lastly__1(g, of.result)
    framed__1(g, frame, was)
    if f.yields:
        g.deep = (n__ if 0 <= (n__ := g.deep - 1) else over__())
        say__2(g, b'}')
    g.deep = (n__ if 0 <= (n__ := g.deep - 1) else over__())
    say__2(g, b'}')


# go.sk:1672
def structOf__1(g, t, name):
    fields = fieldsOf__1(g.p, t)
    say__1(g, b'type % struct {', name)
    for i in range(size__5(fields.names)):
        of = goType__1(g, at__26(fields.types, i).v)
        say__4(g, b'\t% %', array__([own__1(g, at__6(fields.names, i).v), of]))
    say__2(g, b'}')


# go.sk:1684
def endOf__1(g, t, name):
    say__4(g, b'func %(x *%) {', array__([name, goType__1(g, t)]))
    g.deep = (n__ if (n__ := g.deep + 1) <= 4294967295 else over__())
    if (t.kind == 7):
        say__2(g, b'if x.ok {')
        say__1(g, b'\t%(&x.v)', ender__1(g, to__1(t)))
        say__2(g, b'}')
    elif (t.kind == 9):
        say__2(g, b'for i := range x {')
        say__1(g, b'\t%(&x[i])', ender__1(g, to__1(t)))
        say__2(g, b'}')
    elif (t.kind == 10):
        for i in range(size__11(t.of)):
            if ends__3(g.p, at__26(t.of, i).v):
                say__4(g, b'%(&x.a%)', array__([ender__1(g, at__26(t.of, i).v), said__4(num__2(i))]))
    else:
        if (f := destroyOf__1(g.p, t)) is not None:
            for x in each__14(f.instances):
                if (to__1(at__4(x.params, 0).v) is t):
                    say__1(g, b'%(x)', function__2(g, x))
        fields = fieldsOf__1(g.p, t)
        for i in range(size__5(fields.names)):
            if ends__3(g.p, at__26(fields.types, i).v):
                of = ender__1(g, at__26(fields.types, i).v)
                say__4(g, b'%(&x.%)', array__([of, own__1(g, at__6(fields.names, i).v)]))
    g.deep = (n__ if 0 <= (n__ := g.deep - 1) else over__())
    say__2(g, b'}')


# python.sk:106
def pyFrame__1(around, throws_, mine):
    return PyFrame__1(around=around, throws_=throws_, mine=mine)


class Py__1(Thing__):
    __slots__ = ('p', 'words', 'cs', 'counts', 'classes', 'copiers', 'enders', 'todo', 'globals_', 'lines', 'deep', 'count', 'frame', 'fresh', 'at',)
    things__ = {'words': 0, 'cs': 0, 'counts': 0, 'classes': 0, 'copiers': 0, 'enders': 0, 'todo': 0, 'globals_': 0, 'lines': 0, 'fresh': 0}

    def __init__(self, p=None, words=None, cs=None, counts=None, classes=None, copiers=None, enders=None, todo=None, globals_=None, lines=None, deep=0, count=0, frame=None, fresh=None, at=None):
        self.p = p
        self.words = Map__4() if words is None else words
        self.cs = Map__4() if cs is None else cs
        self.counts = Map__2() if counts is None else counts
        self.classes = Map__16() if classes is None else classes
        self.copiers = Map__16() if copiers is None else copiers
        self.enders = Map__16() if enders is None else enders
        self.todo = Vec__39() if todo is None else todo
        self.globals_ = Vec__2() if globals_ is None else globals_
        self.lines = Vec__2() if lines is None else lines
        self.deep = deep
        self.count = count
        self.frame = frame
        self.fresh = Vec__35() if fresh is None else fresh
        self.at = at

    def copy__(self):
        return Py__1(self.p, self.words.copy__(), self.cs.copy__(), self.counts.copy__(), self.classes.copy__(), self.copiers.copy__(), self.enders.copy__(), self.todo.copy__(), self.globals_.copy__(), self.lines.copy__(), self.deep, self.count, self.frame, self.fresh.copy__(), self.at)

    def set__(self, x):
        self.p = x.p
        self.words.set__(x.words)
        self.cs.set__(x.cs)
        self.counts.set__(x.counts)
        self.classes.set__(x.classes)
        self.copiers.set__(x.copiers)
        self.enders.set__(x.enders)
        self.todo.set__(x.todo)
        self.globals_.set__(x.globals_)
        self.lines.set__(x.lines)
        self.deep = x.deep
        self.count = x.count
        self.frame = x.frame
        self.fresh.set__(x.fresh)
        self.at = x.at


# source.sk:114
def filled__2(what, of):
    return filled__4(array__([what]), of)


# python.sk:1729
def part__1(b, lines):
    if (not (lines.n != 0)):
        return
    append__2(b, b'\n\n')
    for line in each__22(lines):
        append__5(b, line)
        append__2(b, b'\n')


# python.sk:1270
def function__3(y, of):
    if (name := of.called) is not None:
        return name
    name = once__2(y, of.fn_.name)
    of.called = name
    pushBack__19(y.todo, PyTodo__1(name, None, None, None, of))
    return name


# vec.sk:7
def size__19(v):
    return v.count


# vec.sk:114
def at__18(v, i):
    return (s__107 := all__28(v)).a[s__107.o + (n__ if (n__ := i) < s__107.n else outside__(n__, s__107.n))]


# vec.sk:150
def clear__1(v):
    resize__(v.items, 0, None)
    v.count = 0


class PyTodo__1(Thing__):
    __slots__ = ('name', 'class_', 'copy', 'end', 'of',)
    things__ = {}

    def __init__(self, name=None, class_=None, copy=None, end=None, of=None):
        self.name = name
        self.class_ = class_
        self.copy = copy
        self.end = end
        self.of = of

    def copy__(self):
        return PyTodo__1(self.name, self.class_, self.copy, self.end, self.of)

    def set__(self, x):
        self.name = x.name
        self.class_ = x.class_
        self.copy = x.copy
        self.end = x.end
        self.of = x.of


# python.sk:1280
def body__2(y, of, name):
    f = of.fn_
    y.at = f.at
    y.deep = 1
    y.frame = pyFrame__1(None, True, text__2(b'mine__'))
    box__1(y, all__27(of.body))
    vars_ = Vec__38()
    for i in range(size__11(of.params)):
        pushBack__18(vars_, given__3(of, i))
    heads_ = heads__2(y, all__26(vars_))
    steps__1(y, all__27(of.body))
    framed__2(y)
    lines = Vec__2()
    swap__(lines, y.lines, 0)
    y.deep = 0
    say__5(y, b'# %:%', array__([fileOf__1(f.at.path), said__4(num__2(f.at.line))]))
    say__5(y, b'def %(%):', array__([name, heads_]))
    append__7(y.lines, all__8(lines))


# python.sk:1831
def classOf__1(y, t, name):
    fields = fieldsOf__1(y.p, t)
    count = size__5(fields.names)
    names = Vec__2()
    zeros = Vec__2()
    params = Vec__2()
    slots = Vec__2()
    things = Vec__2()
    for i in range(count):
        of = at__26(fields.types, i).v
        field = own__2(y, at__6(fields.names, i).v)
        zero_ = zero__1(y, of)
        pushBack__2(names, field)
        pushBack__2(zeros, zero_)
        pushBack__2(slots, filled__2(b"'%'", array__([field])))
        none = (text__2(b'None') if hasThings__1(of) else zero_)
        pushBack__2(params, filled__2(b'%=%', array__([field, none])))
        if isThing__1(of):
            pushBack__2(things, filled__2(b"'%': %", array__([field, said__4(num__2(depth__1(of)))])))
    y.deep = 0
    say__6(y, b'class %(Thing__):', name)
    say__6(y, b'    __slots__ = (%,)', listed__1(all__8(slots)))
    say__6(y, b'    things__ = {%}', listed__1(all__8(things)))
    say__7(y, b'')
    say__6(y, b'    def __init__(self, %):', listed__1(all__8(params)))
    for i in range(count):
        field = at__11(names, i).v
        value = field
        if (hasThings__1(at__26(fields.types, i).v) and (not is__2(at__11(zeros, i).v, b'None'))):
            value = filled__2(b'% if % is None else %', array__([at__11(zeros, i).v, field, field]))
        say__5(y, b'        self.% = %', array__([field, value]))
    copies = Vec__2()
    for i in range(count):
        of = filled__2(b'self.%', array__([at__11(names, i).v]))
        pushBack__2(copies, another__1(y, at__26(fields.types, i).v, of))
    say__7(y, b'')
    say__7(y, b'    def copy__(self):')
    say__5(y, b'        return %(%)', array__([name, listed__1(all__8(copies))]))
    say__7(y, b'')
    say__7(y, b'    def set__(self, x):')
    for i in range(count):
        of = at__26(fields.types, i).v
        field = at__11(names, i).v
        if (not isThing__1(of)):
            say__5(y, b'        self.% = x.%', array__([field, field]))
        elif (of.kind == 5):
            say__5(y, b'        self.%.set__(x.%)', array__([field, field]))
        else:
            say__5(y, b'        put__(self.%, x.%, %)', array__([field, field, said__4(num__2(depth__1(of)))]))


# python.sk:1807
def copyOf__1(y, t, name):
    while True:
        if (t.kind == 9):
            gives__108 = filled__2(b'[% for y in x]', array__([another__1(y, to__1(t), text__2(b'y'))]))
            break
        elif (t.kind == 10):
            all_ = Vec__2()
            for i in range(size__11(t.of)):
                pushBack__2(all_, another__1(y, at__26(t.of, i).v, filled__2(b'x[%]', array__([said__4(num__2(i))]))))
            gives__108 = filled__2(b'(%)', array__([listed__1(all__8(all_))]))
            break
        else:
            form = (b'None if x is None else (%,)' if isDouble__1(t) else b'None if x is None else %')
            gives__108 = filled__2(form, array__([another__1(y, to__1(t), whatIs__1(t, text__2(b'x')))]))
            break
        break
    of = gives__108
    y.deep = 0
    say__6(y, b'def %(x):', name)
    say__6(y, b'    return %', of)


# python.sk:1780
def endOf__2(y, t, name):
    y.deep = 0
    say__6(y, b'def %(x):', name)
    y.deep = 1
    if (t.kind == 7):
        say__7(y, b'if x is not None:')
        say__6(y, b'    %', ended__1(y, to__1(t), whatIs__1(t, text__2(b'x'))))
    elif (t.kind == 9):
        for i in range(t.count):
            say__8(y, ended__1(y, to__1(t), filled__2(b'x[%]', array__([said__4(num__2(i))]))))
    elif (t.kind == 10):
        for i in range(size__11(t.of)):
            if ends__3(y.p, at__26(t.of, i).v):
                say__8(y, ended__1(y, at__26(t.of, i).v, filled__2(b'x[%]', array__([said__4(num__2(i))]))))
    else:
        if (f := destroyOf__1(y.p, t)) is not None:
            for x in each__14(f.instances):
                if (to__1(at__4(x.params, 0).v) is t):
                    say__6(y, b'%(x)', function__3(y, x))
        fields = fieldsOf__1(y.p, t)
        for i in range(size__5(fields.names)):
            if ends__3(y.p, at__26(fields.types, i).v):
                of = filled__2(b'x.%', array__([own__2(y, at__6(fields.names, i).v)]))
                say__8(y, ended__1(y, at__26(fields.types, i).v, of))


# source.sk:49
def error__9(at, what):
    G__.wrong = Wrong__1(at=at, what=what)
    return 22


# vec.sk:47
def resize__2(v, count):
    if (count > room__5(v)):
        grow__5(v, count)
    for i in range(v.count, count):
        zero = Box__(0)
        (s__109 := array__(v.items.a)).a[s__109.o + (n__ if (n__ := i) < s__109.n else outside__(n__, s__109.n))] = takenValue__(zero, 0)
    v.count = count


# vec.sk:126
def part__2(v, off, count):
    return part__(all__1(v), off, count)


# file.sk:37
def writeAll__1(fd, bytes_):
    left = bytes_
    while (left.n != 0):
        n = c__write(fd, items__(left), left.n)
        n
        if ((n < 0) and (not isAgain__1())):
            raise Error__(c____errno_location().v)
        left = rest__2(left, (n__ if 0 <= (n__ := max__2(n, 0)) <= 4294967295 else over__()))


# core.sk:86
def max__1(a, b):
    return (b if (a < b) else a)


class Vec__19(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__19(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# map.sk:57
def which__1(m, key):
    if (not (size__3(m.slots) != 0)):
        return None
    h = hash__2(key.copy__())
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__1(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__1(m.slots, at).v - 1) else over__())
        e = at__19(m.entries, i)
        if ((e.hash_ == h) and same__3(e.key.copy__(), key.copy__())):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


class Keyed__6(Thing__):
    __slots__ = ('key', 'value', 'hash_',)
    things__ = {'key': 0}

    def __init__(self, key=None, value=None, hash_=0):
        self.key = Form__1() if key is None else key
        self.value = value
        self.hash_ = hash_

    def copy__(self):
        return Keyed__6(self.key.copy__(), self.value, self.hash_)

    def set__(self, x):
        self.key.set__(x.key)
        self.value = x.value
        self.hash_ = x.hash_


# vec.sk:113
def at__19(v, i):
    return (s__110 := all__29(v)).a[s__110.o + (n__ if (n__ := i) < s__110.n else outside__(n__, s__110.n))]


# vec.sk:7
def size__20(v):
    return v.count


# map.sk:94
def find__2(m, key):
    got__111 = which__1(m, key.copy__())
    if got__111 is None:
        return None
    i = got__111
    return Field__(at__34(m.entries, i), 'value')


# types.sk:49
def hash__2(f):
    t = f.of
    h = (hash__1(t.name) ^ t.kind)
    for x in each__15(t.of):
        h = (((h ^ x.id_) * 16777619) & 4294967295)
    return ((h + (t.count & 4294967295)) & 4294967295)


# map.sk:123
def add__3(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__20(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__3(m.slots) * 3) <= 4294967295 else over__())):
        grow__12(m)
    slot__2(m, e.hash_, size__20(m.entries))
    pushBack__20(m.entries, e.copy__())


# map.sk:57
def which__2(m, key):
    if (not (size__3(m.slots) != 0)):
        return None
    h = hash__1(key)
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__1(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__1(m.slots, at).v - 1) else over__())
        e = at__35(m.entries, i)
        if ((e.hash_ == h) and same__2(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


# vec.sk:114
def at__20(v, i):
    return (s__112 := all__30(v)).a[s__112.o + (n__ if (n__ := i) < s__112.n else outside__(n__, s__112.n))]


# map.sk:9
def hash__3(bytes_):
    h = 2166136261
    for b in each__10(bytes_):
        h = (((h ^ b) * 16777619) & 4294967295)
    return h


# vec.sk:7
def size__21(v):
    return v.count


# map.sk:102
def grow__6(m):
    count = max__1((n__ if (n__ := size__3(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__3(m.slots, count)
    for i in range(size__21(m.entries)):
        slot__1(m, at__20(m.entries, i).hash_, i)


# map.sk:112
def slot__1(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__36(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__36(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())


# vec.sk:67
def pushBack__10(v, item):
    if (v.count == room__11(v)):
        grow__13(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__113 = item.copy__()
    (s__114 := array__(v.items.a)).a[s__114.o + (n__ if (n__ := v.count) < s__114.n else outside__(n__, s__114.n))].set__(t__113)
    v.count = ((v.count + 1) & 4294967295)


# vec.sk:18
def all__11(v):
    return part__(array__(v.items.a), 0, v.count)


class Vec__20(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__20(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# vec.sk:26
def room__6(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__7(v, count):
    while True:
        gives__115 = max__1(room__6(v), 4)
        break
        break
    room_ = gives__115
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Map__15(), Map__15.copy__)


class Map__15(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__40() if entries is None else entries
        self.slots = Vec__3() if slots is None else slots

    def copy__(self):
        return Map__15(self.entries.copy__(), self.slots.copy__())

    def set__(self, x):
        self.entries.set__(x.entries)
        self.slots.set__(x.slots)


# vec.sk:18
def all__12(v):
    return part__(array__(v.items.a), 0, v.count)


# core.sk:173
def destroy__1(d):
    if (what := d.what) is not None:
        what()


# core.sk:86
def max__2(a, b):
    return (b if (a < b) else a)


# file.sk:54
def isAgain__1():
    return False


# map.sk:131
def put__12(m, key, value):
    if (at := find__9(m, key)) is not None:
        at.v = value
    else:
        add__10(m, Keyed__10(key, value, hash__1(key)))


# map.sk:94
def find__3(m, key):
    got__116 = which__9(m, key)
    if got__116 is None:
        return None
    i = got__116
    return Field__(at__37(m.entries, i), 'value')


class Keyed__7(Thing__):
    __slots__ = ('key', 'value', 'hash_',)
    things__ = {}

    def __init__(self, key=None, value=False, hash_=0):
        self.key = key
        self.value = value
        self.hash_ = hash_

    def copy__(self):
        return Keyed__7(self.key, self.value, self.hash_)

    def set__(self, x):
        self.key = x.key
        self.value = x.value
        self.hash_ = x.hash_


# map.sk:123
def add__4(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__33(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__3(m.slots) * 3) <= 4294967295 else over__())):
        grow__14(m)
    slot__3(m, e.hash_, size__33(m.entries))
    pushBack__21(m.entries, e.copy__())


# source.sk:132
def filled__3(what, a, b, d):
    made = Vec__5()
    at = 0
    for letter in each__10(bytesOf__(what)):
        if (letter != 37):
            pushBack__4(made, letter)
        else:
            append__4(made, (a if (at == 0) else (b if (at == 1) else d)))
            at = (n__ if -2147483648 <= (n__ := at + 1) <= 2147483647 else over__())
    return text__1(all__1(made))


# map.sk:57
def which__3(m, key):
    if (not (size__3(m.slots) != 0)):
        return None
    h = hash__3(key)
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__1(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__1(m.slots, at).v - 1) else over__())
        e = at__38(m.entries, i)
        if ((e.hash_ == h) and same__4(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


# vec.sk:11
def all__13(v):
    return part__(array__(v.items.a), 0, v.count)


# map.sk:57
def which__4(m, key):
    if (not (size__3(m.slots) != 0)):
        return None
    h = hash__1(key)
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__1(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__1(m.slots, at).v - 1) else over__())
        e = at__39(m.entries, i)
        if ((e.hash_ == h) and same__2(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


# core.sk:132
def all__14(s):
    return s


# core.sk:61
def digitsIn__1(n, room):
    at = room.n
    left = n
    while True:
        at = (n__ if 0 <= (n__ := at - 1) else over__())
        room.a[room.o + (n__ if (n__ := at) < room.n else outside__(n__, room.n))] = (n__ if (n__ := 48 + (n__ if 0 <= (n__ := (left % 10)) <= 255 else over__())) <= 255 else over__())
        left = (left // 10)
        if (not (left != 0)):
            return rest__3(room, at)


# text.sk:90
def has__4(s, b):
    return ((s.n != 0) and (c__memchr(items__(s), b, s.n) is not None))


# core.sk:75
def leave__1(status):
    c__exit(status)


# source.sk:368
def wrongAt__2(l, column, what, s):
    return error__4(token__1(l, 0, s, column), what, all__2(quoted__1(s)))


# source.sk:385
def unnamed__2(b):
    return (b == 32)


# text.sk:23
def begins__2(s, with_):
    head = bytesOf__(with_)
    return ((s.n >= head.n) and same__1(part__(s, 0, head.n), head))


# source.sk:344
def token__1(l, kind, of, column):
    t = Token__1(kind=kind, text=text__1(of), path=l.path, line=l.line, column=column)
    if ((kind == 1) or (kind == 5)):
        if (binds := get__8(G__.known, of)) is not None:
            t.binds = binds
            t.word = (kind == 1)
    return t


# source.sk:372
def comment__1(l, t, own):
    pushBack__22(l.comments, Comment__1(t, own))
    if (size__22(l.brackets) != 0):
        raise Error__(error__1(t, b'a comment within brackets: it goes above the line, or %', b'after its end'))


# vec.sk:7
def size__22(v):
    return v.count


# source.sk:431
def indented__1(l, at):
    if (at > at__36(l.depths, (n__ if 0 <= (n__ := size__3(l.depths) - 1) else over__())).v):
        pushBack__3(l.depths, at)
        put__5(l, 8, 1)
    while (at < at__36(l.depths, (n__ if 0 <= (n__ := size__3(l.depths) - 1) else over__())).v):
        cut__1(l.depths, (n__ if 0 <= (n__ := size__3(l.depths) - 1) else over__()))
        put__5(l, 9, 1)
    if (at != at__36(l.depths, (n__ if 0 <= (n__ := size__3(l.depths) - 1) else over__())).v):
        raise Error__(wrongAt__1(l, (n__ if (n__ := at + 1) <= 4294967295 else over__()), b'a line as deep as none before it'))


# source.sk:291
def tokenOf__1(s):
    b = s.a[s.o + (n__ if (n__ := 0) < s.n else outside__(n__, s.n))]
    if isSpace__1(b):
        return Span__1(6, while___1(s, isSpace__1))
    if isDigit__1(b):
        return Span__1(2, while___1(s, isWord__1))
    if isWord__1(b):
        return Span__1(1, while___1(s, isWord__1))
    if ((b == 34) or (b == 39)):
        got__117 = quotedIn__1(s)
        if got__117 is None:
            return Span__1(0, 1)
        count = got__117
        return Span__1((3 if (b == 34) else 4), count)
    if begins__2(s, b'//'):
        return Span__1(7, s.n)
    if ((s.n > 1) and has__4(bytesOf__(b'=<>.'), s.a[s.o + (n__ if (n__ := 1) < s.n else outside__(n__, s.n))])):
        for mark in split__1(bytesOf__(G__.marks), 32):
            if begins__1(s, mark):
                return Span__1(5, mark.n)
    if has__4(bytesOf__(b'{}[]();,:?~!+*/%&|^<>=.@-'), b):
        return Span__1(5, 1)
    return Span__1(0, 1)


class Span__1(Thing__):
    __slots__ = ('kind', 'count',)
    things__ = {}

    def __init__(self, kind=0, count=0):
        self.kind = kind
        self.count = count

    def copy__(self):
        return Span__1(self.kind, self.count)

    def set__(self, x):
        self.kind = x.kind
        self.count = x.count


# source.sk:444
def bracket__1(l, t):
    if ((t.kind != 5) or (all__2(t.text).n != 1)):
        return
    b = (s__118 := all__2(t.text)).a[s__118.o + (n__ if (n__ := 0) < s__118.n else outside__(n__, s__118.n))]
    if (((b == 40) or (b == 91)) or (b == 123)):
        pushBack__11(l.brackets, t)
    elif (((b == 41) or (b == 93)) or (b == 125)):
        opens = (b'(' if (b == 41) else (b'[' if (b == 93) else b'{'))
        if (open_ := pop__1(l.brackets)) is not None:
            if is__2(open_.text, opens):
                return
        raise Error__(error__4(t, b'% closes nothing', all__2(quoted__1(all__2(t.text)))))


# vec.sk:67
def pushBack__11(v, item):
    if (v.count == room__12(v)):
        grow__15(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__119 := array__(v.items.a)).a[s__119.o + (n__ if (n__ := v.count) < s__119.n else outside__(n__, s__119.n))] = item
    v.count = ((v.count + 1) & 4294967295)


# source.sk:212
def width__1(s):
    count = 0
    for b in each__10(s):
        if ((b & 192) != 128):
            count = (n__ if (n__ := count + 1) <= 4294967295 else over__())
    return count


# parse.sk:377
def expression__2(p, least, gives):
    at = now__1(p)
    while True:
        if takes__2(p, b'not'):
            gives__120 = asExpr__1(Unary__1(op=at.text, of=expression__2(p, 3, gives)), at)
            break
        else:
            gives__120 = unary__1(p, gives)
            break
        break
    left = gives__120
    while True:
        if (gives and ended__2(p)):
            return left.copy__()
        op = now__1(p)
        shifts = ((says__1(op, b'>') and says__1(ahead__1(p, 1), b'>')) and touch__1(op, ahead__1(p, 1)))
        binds = (8 if shifts else op.binds)
        if (binds < least):
            return left.copy__()
        p.i = (n__ if (n__ := p.i + (2 if shifts else 1)) <= 4294967295 else over__())
        word = (text__2(b'>>') if shifts else op.text)
        left.set__(asExpr__2(Binary__1(op=word, left=left.copy__(), right=expression__2(p, (n__ if (n__ := binds + 1) <= 4294967295 else over__()), gives)), op))
        if ((binds == 4) and (now__1(p).binds == 4)):
            raise Error__(error__3(now__1(p), b'a comparison of a comparison: say which with and'))


# parse.sk:158
def over__1(p):
    if (now__1(p).kind == 10):
        return True
    return ((p.inside > 0) and ((sees__1(p, b')') or sees__1(p, b']')) or sees__1(p, b',')))


# parse.sk:188
def said__6(t):
    if (t.kind == 10):
        return text__2(b'the end of a line')
    if (t.kind == 8):
        return text__2(b'a deeper line')
    if (t.kind == 9):
        return text__2(b'the end of a block')
    if (t.kind == 11):
        return text__2(b'the end')
    return quoted__1(all__2(t.text))


# source.sk:70
def error__10(at, what, a, b):
    return error__9(at, filled__3(what, a, b, b))


# parse.sk:121
def takes__1(p, kind):
    if (now__1(p).kind != kind):
        return False
    p.i = (n__ if (n__ := p.i + 1) <= 4294967295 else over__())
    return True


# tree.sk:266
def asWithin__1(u):
    return as__(u.is_, Within__1)


class Within__1(Thing__):
    __slots__ = ('of',)
    things__ = {'of': 0}

    def __init__(self, of=None):
        self.of = Expr__1() if of is None else of

    def copy__(self):
        return Within__1(self.of.copy__())

    def set__(self, x):
        self.of.set__(x.of)


# tree.sk:258
def asUnary__1(u):
    return as__(u.is_, Unary__1)


class Unary__1(Thing__):
    __slots__ = ('op', 'of',)
    things__ = {'of': 0}

    def __init__(self, op=None, of=None):
        self.op = op
        self.of = Expr__1() if of is None else of

    def copy__(self):
        return Unary__1(self.op, self.of.copy__())

    def set__(self, x):
        self.op = x.op
        self.of.set__(x.of)


# tree.sk:250
def asBinary__1(u):
    return as__(u.is_, Binary__1)


class Binary__1(Thing__):
    __slots__ = ('op', 'left', 'right',)
    things__ = {'left': 0, 'right': 0}

    def __init__(self, op=None, left=None, right=None):
        self.op = op
        self.left = Expr__1() if left is None else left
        self.right = Expr__1() if right is None else right

    def copy__(self):
        return Binary__1(self.op, self.left.copy__(), self.right.copy__())

    def set__(self, x):
        self.op = x.op
        self.left.set__(x.left)
        self.right.set__(x.right)


# tree.sk:354
def asName__1(u):
    return as__(u.is_, Name__1)


class Name__1(Thing__):
    __slots__ = ('name',)
    things__ = {}

    def __init__(self, name=None):
        self.name = name

    def copy__(self):
        return Name__1(self.name)

    def set__(self, x):
        self.name = x.name


# vec.sk:86
def pop__1(v):
    if (not (v.count != 0)):
        return None
    v.count = (n__ if 0 <= (n__ := v.count - 1) else over__())
    return (s__121 := array__(v.items.a)).a[s__121.o + (n__ if (n__ := v.count) < s__121.n else outside__(n__, s__121.n))]


# source.sk:146
def quoted__1(s):
    by = (b'"' if (has__4(s, 39) and (not has__4(s, 34))) else b"'")
    made = Vec__5()
    append__2(made, by)
    append__4(made, s)
    append__2(made, by)
    return text__1(all__1(made))


# vec.sk:7
def size__23(v):
    return v.count


# vec.sk:113
def at__21(v, i):
    return (s__122 := all__31(v)).a[s__122.o + (n__ if (n__ := i) < s__122.n else outside__(n__, s__122.n))]


# vec.sk:113
def at__22(v, i):
    return item__(all__32(v), i)


# parse.sk:1202
def attributes__1(p, last):
    noted = Said__1()
    while takes__2(p, b'@'):
        what = name__1(p)
        name = what.text
        if (((is__2(name, b'export_c') and (noted.exported is not None)) or (is__2(name, b'cold') and noted.cold)) or (is__2(name, b'inline') and noted.inline)):
            raise Error__(error__4(what, b'@% is said twice', all__2(name)))
        if is__2(name, b'export_c'):
            need__1(p, b'(')
            noted.exported = name__1(p).text
            need__1(p, b')')
        elif is__2(name, b'cold'):
            noted.cold = True
        elif is__2(name, b'inline'):
            noted.inline = True
        else:
            raise Error__(error__4(what, b'no attribute %', all__2(name)))
        if (not (last.v is not None)):
            last.v = name
        ends__2(p)
    return noted.copy__()


# parse.sk:113
def takes__2(p, what):
    if (not sees__1(p, what)):
        return False
    p.i = (n__ if (n__ := p.i + 1) <= 4294967295 else over__())
    return True


# parse.sk:204
def name__1(p):
    t = now__1(p)
    if says__1(t, b'c'):
        raise Error__(error__1(t, b"c is what all of C's is said by, c.open: another name is %", b'needed here'))
    if ((t.kind != 1) or t.word):
        raise Error__(error__4(t, b'a name is needed here, not %', all__2(said__6(t))))
    p.i = (n__ if (n__ := p.i + 1) <= 4294967295 else over__())
    return t


# parse.sk:1352
def letters__1(p):
    types = Vec__2()
    if (not takes__2(p, b'<')):
        return taken__(types, Vec__2(), 0)
    while True:
        name = name__1(p)
        letter = all__2(name.text)
        if (((letter.n != 1) or (letter.a[letter.o + (n__ if (n__ := 0) < letter.n else outside__(n__, letter.n))] < 65)) or (letter.a[letter.o + (n__ if (n__ := 0) < letter.n else outside__(n__, letter.n))] > 90)):
            raise Error__(error__3(name, b'a type that something is of is one capital letter'))
        pushBack__2(types, name.text)
        if not takes__2(p, b','):
            break
    need__1(p, b'>')
    return taken__(types, Vec__2(), 0)


# parse.sk:340
def head__1(p, named, typed):
    head = Head__1()
    need__1(p, b'(')
    while (not takes__2(p, b')')):
        param = Param__1()
        if (named or says__1(ahead__1(p, 1), b':')):
            param.name = name__1(p)
            if typed:
                need__1(p, b':')
        if (typed or takes__2(p, b':')):
            param.of = shape__1(p)
        pushBack__23(head.params, param.copy__())
        if (not sees__1(p, b')')):
            need__1(p, b',')
    head.throws_ = takes__2(p, b'throws')
    if takes__2(p, b'->'):
        head.result = shape__1(p)
    return head


# parse.sk:887
def under__1(p, over, other):
    body = Body__1()
    fill__1(p, body, over, other)
    return body


# tree.sk:979
def asItem__1(is_, at, first):
    return Item__1(is_, at, first)


# parse.sk:1331
def struct___1(p, first, foreign):
    name = name__1(p)
    types = letters__1(p)
    fields = Vec__14()
    if foreign:
        ends__2(p)
    else:
        need__1(p, b':')
        begins__3(p)
        while (not takes__1(p, 9)):
            part = name__1(p)
            need__1(p, b':')
            pushBack__24(fields, Slot__1(part, shape__1(p)))
            ends__2(p)
    return asItem__5(Struct__1(types=taken__(types, Vec__2(), 0), fields=taken__(fields, Vec__14(), 0), foreign=foreign), name, first)


class Vec__21(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__21(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# parse.sk:129
def need__1(p, what):
    t = now__1(p)
    if (not takes__2(p, what)):
        raise Error__(error__10(t, b'% is needed here, not %', all__2(quoted__1(bytesOf__(what))), all__2(said__6(t))))
    return t


# parse.sk:143
def begins__3(p):
    if (p.inside != 0):
        raise Error__(error__1(now__1(p), b'no block is in brackets: what a function does there goes on %', b'from it, fn(x) return x, or it is under the call, f fn(x):'))
    if (not takes__1(p, 10)):
        raise Error__(error__3(now__1(p), b'a block begins on the next line'))
    if (not takes__1(p, 8)):
        raise Error__(error__3(now__1(p), b'a block is needed here, deeper than what it is of'))


# vec.sk:67
def pushBack__12(v, item):
    if (v.count == room__13(v)):
        grow__16(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__123 = item.copy__()
    (s__124 := array__(v.items.a)).a[s__124.o + (n__ if (n__ := v.count) < s__124.n else outside__(n__, s__124.n))].set__(t__123)
    v.count = ((v.count + 1) & 4294967295)


# tree.sk:995
def asItem__2(is_, at, first):
    return Item__1(is_, at, first)


# parse.sk:255
def shape__1(p):
    at = now__1(p)
    if takes__2(p, b'?'):
        return asShape__1(MaybeOf__1(of=shape__1(p)), at)
    if takes__2(p, b'*'):
        changes = takes__2(p, b'mut')
        return asShape__2(PointerTo__1(changes=changes, of=shape__1(p)), at)
    if takes__2(p, b'('):
        items = Vec__34()
        pushBack__25(items, shape__1(p))
        while takes__2(p, b','):
            pushBack__25(items, shape__1(p))
        need__1(p, b')')
        if (size__34(items) == 1):
            return at__40(items, 0).copy__()
        return asShape__3(TupleOf__1(items=taken__(items, Vec__34(), 0)), at)
    if takes__2(p, b'['):
        if takes__2(p, b']'):
            changes = takes__2(p, b'mut')
            return asShape__4(SliceOf__1(changes=changes, of=shape__1(p)), at)
        count = expression__1(p)
        need__1(p, b']')
        return asShape__5(ArrayOf__1(count=count.copy__(), of=shape__1(p)), at)
    if takes__2(p, b'fn'):
        return asShape__6(FnOf__1(head=head__1(p, False, True)), at)
    args = Vec__34()
    if sees__1(p, b'c'):
        name = ofC__1(p)
        while takes__2(p, b'.'):
            name = filled__5(b'%.%', all__2(name), all__2(member__1(p).text))
        return asShape__7(Named__1(name=name, args=taken__(args, Vec__34(), 0)), at)
    name = name__1(p)
    if takes__2(p, b'<'):
        args.set__(shapes__1(p))
    return asShape__7(Named__1(name=name.text, args=taken__(args, Vec__34(), 0)), at)


# tree.sk:1003
def asItem__3(is_, at, first):
    return Item__1(is_, at, first)


# parse.sk:106
def says__1(t, what):
    return (((t.kind == 1) or (t.kind == 5)) and is__2(t.text, what))


# parse.sk:673
def value__3(p):
    if sees__1(p, b'fn'):
        return made__1(p)
    at = now__1(p)
    i = p.i
    heap = takes__2(p, b'new')
    of = None
    t__127 = p
    def make__125():
        nonlocal of
        of = shape__1(p)
        return (sees__1(p, b':') and fields__1(p))
    right = tried__1(t__127, make__125)
    if (shape := copy__3(of)) is not None:
        if right:
            need__1(p, b':')
            begins__3(p)
            parts = parts__1(p)
            if heap:
                return asExpr__3(New__1(of=shape.copy__(), args=None, parts=parts), at)
            return asExpr__4(Whole__1(of=shape.copy__(), parts=parts), at)
    p.i = i
    return given__4(p, expression__2(p, 1, True))


# parse.sk:815
def end__2(p):
    if (not ended__2(p)):
        ends__2(p)


# tree.sk:1011
def asItem__4(is_, at, first):
    return Item__1(is_, at, first)


# map.sk:57
def which__5(m, key):
    if (not (size__3(m.slots) != 0)):
        return None
    h = hash__3(key)
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__1(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__1(m.slots, at).v - 1) else over__())
        e = at__23(m.entries, i)
        if ((e.hash_ == h) and same__4(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


class Keyed__8(Thing__):
    __slots__ = ('key', 'value', 'hash_',)
    things__ = {}

    def __init__(self, key=None, value=None, hash_=0):
        self.key = key
        self.value = value
        self.hash_ = hash_

    def copy__(self):
        return Keyed__8(self.key, self.value, self.hash_)

    def set__(self, x):
        self.key = x.key
        self.value = x.value
        self.hash_ = x.hash_


# vec.sk:113
def at__23(v, i):
    return (s__128 := all__33(v)).a[s__128.o + (n__ if (n__ := i) < s__128.n else outside__(n__, s__128.n))]


# names.sk:273
def part__3(t, off, count):
    return part__(all__2(t), off, count)


# map.sk:94
def find__4(m, key):
    got__129 = which__10(m, key)
    if got__129 is None:
        return None
    i = got__129
    return Field__(at__41(m.entries, i), 'value')


# map.sk:123
def add__5(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__35(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__3(m.slots) * 3) <= 4294967295 else over__())):
        grow__17(m)
    slot__4(m, e.hash_, size__35(m.entries))
    pushBack__26(m.entries, e.copy__())


class Vec__22(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__22(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


class Vec__23(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__23(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


class Vec__24(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__24(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


class Vec__25(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__25(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


class Vec__26(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__26(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


class Vec__27(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__27(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


class Vec__28(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__28(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


class Vec__29(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__29(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


class Vec__30(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__30(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


class Vec__31(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__31(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# vec.sk:11
def all__15(v):
    return part__(array__(v.items.a), 0, v.count)


class Num__1(Thing__):
    __slots__ = ('below', 'size',)
    things__ = {}

    def __init__(self, below=False, size=0):
        self.below = below
        self.size = size

    def copy__(self):
        return Num__1(self.below, self.size)

    def set__(self, x):
        self.below = x.below
        self.size = x.size


# vec.sk:11
def all__16(v):
    return part__(array__(v.items.a), 0, v.count)


# map.sk:75
def has__5(m, key):
    return (which__6(m, key) is not None)


class Checker__1(Thing__):
    __slots__ = ('p', 'of', 'letters', 'scopes', 'labels', 'checks', 'calls', 'count', 'frames', 'within',)
    things__ = {'scopes': 0, 'labels': 0, 'checks': 0, 'calls': 0, 'frames': 0}

    def __init__(self, p=None, of=None, letters=None, scopes=None, labels=None, checks=None, calls=None, count=0, frames=None, within=0):
        self.p = p
        self.of = of
        self.letters = letters
        self.scopes = Vec__41() if scopes is None else scopes
        self.labels = Vec__42() if labels is None else labels
        self.checks = Vec__43() if checks is None else checks
        self.calls = Vec__44() if calls is None else calls
        self.count = count
        self.frames = Vec__45() if frames is None else frames
        self.within = within

    def copy__(self):
        return Checker__1(self.p, self.of, self.letters, self.scopes.copy__(), self.labels.copy__(), self.checks.copy__(), self.calls.copy__(), self.count, self.frames.copy__(), self.within)

    def set__(self, x):
        self.p = x.p
        self.of = x.of
        self.letters = x.letters
        self.scopes.set__(x.scopes)
        self.labels.set__(x.labels)
        self.checks.set__(x.checks)
        self.calls.set__(x.calls)
        self.count = x.count
        self.frames.set__(x.frames)
        self.within = x.within


# check.sk:49
def frameOf__1(name, result, throws_):
    return Frame__1(name=name, result=result, throws_=throws_)


class Frame__1(Thing__):
    __slots__ = ('name', 'result', 'throws_', 'here', 'near', 'named', 'vars_', 'body', 'puts',)
    things__ = {'vars_': 0, 'body': 0}

    def __init__(self, name=None, result=None, throws_=False, here=None, near=False, named=False, vars_=None, body=None, puts=None):
        self.name = name
        self.result = result
        self.throws_ = throws_
        self.here = here
        self.near = near
        self.named = named
        self.vars_ = Vec__35() if vars_ is None else vars_
        self.body = Vec__36() if body is None else body
        self.puts = puts

    def copy__(self):
        return Frame__1(self.name, self.result, self.throws_, self.here, self.near, self.named, self.vars_.copy__(), self.body.copy__(), self.puts)

    def set__(self, x):
        self.name = x.name
        self.result = x.result
        self.throws_ = x.throws_
        self.here = x.here
        self.near = x.near
        self.named = x.named
        self.vars_.set__(x.vars_)
        self.body.set__(x.body)
        self.puts = x.puts


# vec.sk:67
def pushBack__13(v, item):
    if (v.count == room__14(v)):
        grow__18(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__130 := array__(v.items.a)).a[s__130.o + (n__ if (n__ := v.count) < s__130.n else outside__(n__, s__130.n))] = item
    v.count = ((v.count + 1) & 4294967295)


# check.sk:521
def value__4(k, e, want, by):
    v = valued__1(k, e, e.at, want)
    if isYielding__1(v):
        if (by == 2):
            return v
        return later__1(k, v)
    if (v.throws_ and (by != 1)):
        passes__1(k, v)
        return holding__1(with__1(asValue__2(VRaise__1(), v.t, v.at), v), v.holds)
    return v


class Kind__1(Thing__):
    __slots__ = ('is_',)
    things__ = {}

    def __init__(self, is_=None):
        self.is_ = is_

    def copy__(self):
        return Kind__1(self.is_)

    def set__(self, x):
        self.is_ = x.is_


class Vec__32(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__32(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


class VConst__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VConst__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


# program.sk:154
def asValue__1(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# map.sk:94
def find__5(m, key):
    got__131 = which__11(m, key)
    if got__131 is None:
        return None
    i = got__131
    return Field__(at__42(m.entries, i), 'value')


# map.sk:123
def add__6(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__28(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__3(m.slots) * 3) <= 4294967295 else over__())):
        grow__19(m)
    slot__5(m, e.hash_, size__28(m.entries))
    pushBack__27(m.entries, e.copy__())


# numbers.sk:15
def signed__1(below, size):
    return Num__1((below and (size != 0)), size)


# vec.sk:26
def room__7(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__8(v, count):
    while True:
        gives__132 = max__1(room__7(v), 4)
        break
        break
    room_ = gives__132
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Column__1(), Column__1.copy__)


# map.sk:94
def find__6(m, key):
    got__133 = which__12(m, key)
    if got__133 is None:
        return None
    i = got__133
    return Field__(at__43(m.entries, i), 'value')


# map.sk:123
def add__7(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__31(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__3(m.slots) * 3) <= 4294967295 else over__())):
        grow__20(m)
    slot__6(m, e.hash_, size__31(m.entries))
    pushBack__28(m.entries, e.copy__())


# map.sk:94
def find__7(m, key):
    got__134 = which__13(m, key)
    if got__134 is None:
        return None
    i = got__134
    return Field__(at__44(m.entries, i), 'value')


# map.sk:123
def add__8(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__27(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__3(m.slots) * 3) <= 4294967295 else over__())):
        grow__21(m)
    slot__7(m, e.hash_, size__27(m.entries))
    pushBack__29(m.entries, e.copy__())


# map.sk:79
def get__5(m, key):
    got__135 = which__13(m, key)
    if got__135 is None:
        return None
    i = got__135
    return at__10(m.entries, i).value


# map.sk:75
def has__6(m, key):
    return (which__12(m, key) is not None)


class Body__1(Thing__):
    __slots__ = ('steps', 'chains',)
    things__ = {'steps': 0}

    def __init__(self, steps=None, chains=False):
        self.steps = Vec__46() if steps is None else steps
        self.chains = chains

    def copy__(self):
        return Body__1(self.steps.copy__(), self.chains)

    def set__(self, x):
        self.steps.set__(x.steps)
        self.chains = x.chains


# vec.sk:7
def size__24(v):
    return v.count


# vec.sk:113
def at__24(v, i):
    return (s__136 := all__34(v)).a[s__136.o + (n__ if (n__ := i) < s__136.n else outside__(n__, s__136.n))]


# walk.sk:22
def walk__3(s, look):
    what = look(s, None)
    return ((what == 2) or ((what == 0) and inner__2(s, look)))


# tree.sk:442
def inner__1(e, look):
    if (x := asBinary__1(e)) is not None:
        return inner__3(x, look)
    if (x := asUnary__1(e)) is not None:
        return inner__4(x, look)
    if (x := asWithin__1(e)) is not None:
        return inner__5(x, look)
    if (x := asSeveral__1(e)) is not None:
        return inner__6(x, look)
    if (x := asListed__1(e)) is not None:
        return inner__7(x, look)
    if (x := asGather__1(e)) is not None:
        return inner__8(x, look)
    if (x := asField__1(e)) is not None:
        return inner__9(x, look)
    if (x := asIndex__1(e)) is not None:
        return inner__10(x, look)
    if (x := asCall__1(e)) is not None:
        return inner__11(x, look)
    if (x := asLambda__1(e)) is not None:
        return inner__12(x, look)
    if (x := asSizeOf__1(e)) is not None:
        return inner__13(x, look)
    if (x := asNew__1(e)) is not None:
        return inner__14(x, look)
    if (x := asWhole__1(e)) is not None:
        return inner__15(x, look)
    if (x := asName__1(e)) is not None:
        return inner__16(x, look)
    if (x := asLiteral__1(e)) is not None:
        return inner__17(x, look)
    if (x := asGiving__1(e)) is not None:
        return inner__18(x, look)
    fatal__1(b'sk: a Expr of none')


# map.sk:75
def has__7(m, key):
    return (which__2(m, key) is not None)


# map.sk:75
def has__8(m, key):
    return (which__13(m, key) is not None)


# map.sk:75
def has__9(m, key):
    return (which__11(m, key) is not None)


# program.sk:766
def wrapping__1(name):
    if is__2(name, b'wrapAdd'):
        return text__2(b'+')
    if is__2(name, b'wrapSub'):
        return text__2(b'-')
    if is__2(name, b'wrapMul'):
        return text__2(b'*')
    return None


# source.sk:117
def filled__4(what, of):
    made = Vec__5()
    at = 0
    for part in each__1(what):
        for letter in each__10(bytesOf__(part)):
            if (letter != 37):
                pushBack__4(made, letter)
            else:
                append__4(made, all__2(of.a[of.o + (n__ if (n__ := at) < of.n else outside__(n__, of.n))]))
                at = (n__ if (n__ := at + 1) <= 4294967295 else over__())
    return text__1(all__1(made))


class Vec__33(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__33(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# vec.sk:7
def size__25(v):
    return v.count


# vec.sk:113
def at__25(v, i):
    return (s__137 := all__35(v)).a[s__137.o + (n__ if (n__ := i) < s__137.n else outside__(n__, s__137.n))]


# vec.sk:26
def room__8(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__9(v, count):
    while True:
        gives__138 = max__1(room__8(v), 4)
        break
        break
    room_ = gives__138
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, None)


# tree.sk:130
def typeOf__4(p, s, at, letters, auto):
    if (x := asMaybeOf__1(s)) is not None:
        return typeOf__5(p, x, at, letters, auto)
    if (x := asPointerTo__1(s)) is not None:
        return typeOf__6(p, x, at, letters, auto)
    if (x := asSliceOf__1(s)) is not None:
        return typeOf__7(p, x, at, letters, auto)
    if (x := asArrayOf__1(s)) is not None:
        return typeOf__8(p, x, at, letters, auto)
    if (x := asTupleOf__1(s)) is not None:
        return typeOf__9(p, x, at, letters, auto)
    if (x := asFnOf__1(s)) is not None:
        return typeOf__10(p, x, at, letters, auto)
    if (x := asNamed__1(s)) is not None:
        return typeOf__11(p, x, at, letters, auto)
    fatal__1(b'sk: a Shape of none')


class Vec__34(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__34(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# tree.sk:695
def asYield__1(u):
    return as__(u.is_, Yield__1)


class Step__1(Thing__):
    __slots__ = ('is_', 'at', 'first',)
    things__ = {}

    def __init__(self, is_=None, at=None, first=None):
        self.is_ = is_
        self.at = at
        self.first = first

    def copy__(self):
        return Step__1(self.is_, self.at, self.first)

    def set__(self, x):
        self.is_ = x.is_
        self.at = x.at
        self.first = x.first


# tree.sk:322
def asLambda__1(u):
    return as__(u.is_, Lambda__1)


# program.sk:681
def madeAs__2(p, name):
    if is__2(name, b'swap'):
        return b'fn(*mut T, *mut T)'
    if is__2(name, b'take'):
        return b'fn(*mut T) -> T'
    if p.gc:
        return madeWithGC__1(name)
    if is__2(name, b'ref'):
        return b'fn(*mut T) -> Ref<T>'
    if is__2(name, b'get'):
        return b'fn(Ref<T>) -> ?*mut T'
    if is__2(name, b'empty'):
        return b'fn(Ref<T>) -> bool'
    if is__2(name, b'delete'):
        return b'fn(*mut T)'
    if is__2(name, b'letGo'):
        return b'fn(u32)'
    if is__2(name, b'drain'):
        return b'fn()'
    return None


# vec.sk:11
def all__17(v):
    return part__(array__(v.items.a), 0, v.count)


# types.sk:193
def function__4(result, takes, throws_):
    t = Type__1(kind=11, name=text__2(b''), throws_=throws_)
    pushBack__1(t.of, result)
    append__10(t.of, takes)
    return theOne__1(t)


# program.sk:738
def isOneOf__1(words_, all_):
    if same__1(all_, words_):
        return True
    joint = bytesOf__(b' or ')
    if (all_.n < (n__ if (n__ := words_.n + joint.n) <= 4294967295 else over__())):
        return False
    return ((begins__1(all_, words_) and begins__1(rest__2(all_, words_.n), joint)) or ends__1(all_, words_))


# vec.sk:113
def at__26(v, i):
    return item__(all__17(v), i)


# vec.sk:7
def size__26(v):
    return v.count


# vec.sk:113
def at__27(v, i):
    return item__(all__36(v), i)


# map.sk:79
def get__6(m, key):
    got__139 = which__11(m, key)
    if got__139 is None:
        return None
    i = got__139
    return at__12(m.entries, i).value


# map.sk:57
def which__6(m, key):
    if (not (size__3(m.slots) != 0)):
        return None
    h = hash__1(key)
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__1(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__1(m.slots, at).v - 1) else over__())
        e = at__13(m.entries, i)
        if ((e.hash_ == h) and same__2(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


# types.sk:453
def relaxed__1(t, of, l):
    if ((of.kind == 7) and (t.kind != 7)):
        return relaxed__1(t, to__1(of), l)
    if ((of.kind == 6) and (to__1(of) is nothing__1())):
        if ((t.kind == 6) or (t.kind == 4)):
            return (t.changes or (not of.changes))
    if (of.kind == 7):
        return relaxed__1(to__1(t), to__1(of), l)
    if ((of.kind == t.kind) and ((t.kind == 6) or (t.kind == 8))):
        if (of.changes and (not t.changes)):
            return False
        return unified__1(to__1(t), to__1(of), l)
    return unified__1(t, of, l)


# types.sk:326
def append__8(b, t):
    if (t.kind == 6):
        append__2(b, (b'*mut ' if t.changes else b'*'))
        append__8(b, to__1(t))
    elif (t.kind == 8):
        append__2(b, (b'[]mut ' if t.changes else b'[]'))
        append__8(b, to__1(t))
    elif (t.kind == 9):
        append__2(b, b'[')
        append__6(b, t.count)
        append__2(b, b']')
        append__8(b, to__1(t))
    elif (t.kind == 7):
        append__2(b, b'?')
        append__8(b, to__1(t))
    elif (t.kind == 10):
        append__2(b, b'(')
        listed__2(b, all__17(t.of))
        append__2(b, b')')
    elif (item := iterated__1(t)) is not None:
        append__2(b, b'Iter<')
        append__8(b, item)
        append__2(b, b'>')
    elif (t.kind == 11):
        append__2(b, (b'c.fn(' if isFnOfC__1(t) else b'fn('))
        listed__2(b, takes__3(t))
        if (t.count != 0):
            append__2(b, (b', ...' if (size__11(t.of) > 1) else b'...'))
        append__2(b, (b') throws' if t.throws_ else b')'))
        if (to__1(t) is not nothing__1()):
            append__2(b, b' -> ')
            append__8(b, to__1(t))
    elif (t.kind == 17):
        append__2(b, b'a function')
    else:
        append__5(b, t.name)
        if (size__11(t.of) != 0):
            append__2(b, b'<')
            listed__2(b, all__17(t.of))
            append__2(b, b'>')


# numbers.sk:30
def append__9(b, n):
    if (n > 9):
        append__9(b, (n // 10))
    pushBack__4(b, (n__ if (n__ := 48 + (n__ if 0 <= (n__ := (n % 10)) <= 255 else over__())) <= 255 else over__()))


# vec.sk:26
def room__9(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__10(v, count):
    while True:
        gives__140 = max__1(room__9(v), 4)
        break
        break
    room_ = gives__140
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, None)


# map.sk:94
def find__8(m, key):
    got__141 = which__6(m, key)
    if got__141 is None:
        return None
    i = got__141
    return Field__(at__45(m.entries, i), 'value')


# map.sk:123
def add__9(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__29(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__3(m.slots) * 3) <= 4294967295 else over__())):
        grow__22(m)
    slot__8(m, e.hash_, size__29(m.entries))
    pushBack__30(m.entries, e.copy__())


# vec.sk:7
def size__27(v):
    return v.count


# vec.sk:11
def all__18(v):
    return part__(array__(v.items.a), 0, v.count)


# types.sk:397
def which__7(l, name):
    for i in range(size__5(l.names)):
        if same__2(at__6(l.names, i).v, name):
            return i
    return None


# vec.sk:114
def at__28(v, i):
    return item__(all__4(v), i)


# vec.sk:67
def pushBack__14(v, item):
    if (v.count == room__15(v)):
        grow__23(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__142 := array__(v.items.a)).a[s__142.o + (n__ if (n__ := v.count) < s__142.n else outside__(n__, s__142.n))] = item
    v.count = ((v.count + 1) & 4294967295)


# vec.sk:7
def size__28(v):
    return v.count


# vec.sk:11
def all__19(v):
    return part__(array__(v.items.a), 0, v.count)


# check.sk:829
def given__2(k, v, t, at, widen):
    some__1(v)
    got_ = fitted__1(k, v, t, widen)
    got__143 = got_
    if got__143 is None:
        raise Error__(error__9(at, misfit__1(k, v, t)))
    return got__143


# typed.sk:234
def asVNull__1(u):
    return as__(u.is_, VNull__1)


# typed.sk:242
def asVText__1(u):
    return as__(u.is_, VText__1)


# typed.sk:250
def asVEmbed__1(u):
    return as__(u.is_, VEmbed__1)


# typed.sk:258
def asVFunction__1(u):
    return as__(u.is_, VFunction__1)


# typed.sk:266
def asVOfC__1(u):
    return as__(u.is_, VOfC__1)


# typed.sk:562
def asVWhole__1(u):
    return as__(u.is_, VWhole__1)


# typed.sk:546
def asVList__1(u):
    return as__(u.is_, VList__1)


# typed.sk:578
def asVMake__1(u):
    return as__(u.is_, VMake__1)


# typed.sk:362
def asVAs__1(u):
    return as__(u.is_, VAs__1)


# vec.sk:117
def each__17(v):
    for i in range(size__36(v)):
        yield at__46(v, i).v


# program.sk:635
def lives__1(p, t):
    return ((t.kind == 5) and has__11(p.news, t.name))


# program.sk:1255
def isAround__1(t):
    return (((t.kind == 7) or (t.kind == 9)) or (t.kind == 10))


# program.sk:1247
def anyOf__1(all_, right):
    for t in each__15(all_):
        if right(t):
            return True
    return False


# map.sk:79
def get__7(m, key):
    got__144 = which__14(m, key)
    if got__144 is None:
        return None
    i = got__144
    return at__47(m.entries, i).value


# map.sk:131
def put__13(m, key, value):
    if (at := find__10(m, key)) is not None:
        at.v = value
    else:
        add__11(m, Keyed__11(key, value, hash__4(key)))


class Fields__1(Thing__):
    __slots__ = ('names', 'types',)
    things__ = {'names': 0, 'types': 0}

    def __init__(self, names=None, types=None):
        self.names = Vec__2() if names is None else names
        self.types = Vec__1() if types is None else types

    def copy__(self):
        return Fields__1(self.names.copy__(), self.types.copy__())

    def set__(self, x):
        self.names.set__(x.names)
        self.types.set__(x.types)


# program.sk:1219
def fieldsOf__1(p, t):
    if (known_ := get__9(p.fielded, t)) is not None:
        return known_
    record = record__1(p, t.name)
    letters = Letters__1()
    for i in range(size__5(record.types)):
        put__11(letters, at__11(record.types, i).v, at__26(t.of, i).v)
    made = Fields__1()
    put__15(p.fielded, t, made)
    found = Fields__1()
    for i in range(size__6(record.fields)):
        field = at__3(record.fields, i)
        name = field.name.text
        if (get__10(found, name) is not None):
            raise Error__(error__6(field.name, b'% has a % already', array__([t.name, name])))
        pushBack__2(found.names, name)
        pushBack__1(found.types, typeOf__1(p, field, letters))
    put__15(p.fielded, t, found)
    return found


# program.sk:1284
def lacks__1(p, t):
    if (((t.kind == 6) or (t.kind == 11)) or (t.kind == 4)):
        return filled__1(b'% is one', all__2(said__5(t)))
    if ((t.kind == 9) or (t.kind == 10)):
        for x in each__15(t.of):
            if (why := lacks__1(p, x)) is not None:
                return why
    if (t.kind != 5):
        return None
    got__145 = get__11(p.zeros, t)
    if got__145 is not None:
        known_ = got__145[0]
        return known_
    put__16(p.zeros, t, None)
    fields = fieldsOf__1(p, t)
    for i in range(size__5(fields.names)):
        of = at__26(fields.types, i).v
        if (why := lacks__1(p, of)) is not None:
            while True:
                if (of.kind == 5):
                    gives__146 = why
                    break
                else:
                    gives__146 = filled__2(b'%.% is %', array__([t.name, at__6(fields.names, i).v, said__5(of)]))
                    break
                break
            all_ = gives__146
            put__16(p.zeros, t, all_)
            return all_
    return None


# vec.sk:7
def size__29(v):
    return v.count


# vec.sk:11
def all__20(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:11
def all__21(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:113
def at__29(v, i):
    return item__(all__37(v), i)


# vec.sk:113
def at__30(v, i):
    return item__(all__38(v), i)


class Vec__35(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__35(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


class Vec__36(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__36(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# vec.sk:7
def size__30(v):
    return v.count


# types.sk:290
def isOpen__1(t):
    if (t.kind == 12):
        return True
    for x in each__15(t.of):
        if isOpen__1(x):
            return True
    return False


# vec.sk:26
def room__10(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__11(v, count):
    while True:
        gives__147 = max__1(room__10(v), 4)
        break
        break
    room_ = gives__147
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, None)


# vec.sk:7
def size__31(v):
    return v.count


# vec.sk:11
def all__22(v):
    return part__(array__(v.items.a), 0, v.count)


# map.sk:131
def put__14(m, key, value):
    if (at := find__11(m, key)) is not None:
        at.v = value
    else:
        add__12(m, Keyed__9(key, value, hash__4(key)))


# map.sk:75
def has__10(m, key):
    return (which__14(m, key) is not None)


# program.sk:1204
def layout__1(p, t):
    if (t.kind != 5):
        return None
    return record__1(p, t.name).layout


class Layout__1(Thing__):
    __slots__ = ('size', 'align', 'bits', 'at', 'wide', 'plain', 'opaque',)
    things__ = {'bits': 0, 'at': 0, 'wide': 0}

    def __init__(self, size=0, align=0, bits=None, at=None, wide=None, plain=False, opaque=False):
        self.size = size
        self.align = align
        self.bits = Vec__2() if bits is None else bits
        self.at = Vec__3() if at is None else at
        self.wide = Vec__3() if wide is None else wide
        self.plain = plain
        self.opaque = opaque

    def copy__(self):
        return Layout__1(self.size, self.align, self.bits.copy__(), self.at.copy__(), self.wide.copy__(), self.plain, self.opaque)

    def set__(self, x):
        self.size = x.size
        self.align = x.align
        self.bits.set__(x.bits)
        self.at.set__(x.at)
        self.wide.set__(x.wide)
        self.plain = x.plain
        self.opaque = x.opaque


# program.sk:1591
def keepsSound__1(p, t, at):
    record = record__1(p, t.name)
    kept = keptBy__1(p, record)
    for i in range(size__11(t.of)):
        if has__12(kept, at__11(record.types, i).v):
            of = at__26(t.of, i).v
            if (isShort__1(p, of) and (not (is__2(t.name, b'CPtr') and (layout__1(p, of) is not None)))):
                raise Error__(error__8(at, array__([b"a % keeps no %: a pointer is a parameter's or a local's, ", b'and %']), array__([keeperOf__1(p, t, of), said__5(of), why__1(p, of)])))
            while True:
                if p.gc:
                    gives__148 = ends__3(p, of)
                    break
                else:
                    gives__148 = isOwner__1(p, of)
                    break
                break
            ends_ = gives__148
            if (ends_ and (not is__2(t.name, b'Ref'))):
                name = keeperOf__1(p, t, of)
                raise Error__(error__8(at, array__([b'a % destroys none of what is in it: no % of %, which is ', b'an owner']), array__([name, name, said__5(of)])))
            sound__2(p, of, at, isBehind__1(t.name))


# vec.sk:98
def append__10(v, items):
    count = (n__ if (n__ := v.count + items.n) <= 4294967295 else over__())
    if (count > room__1(v)):
        grow__1(v, count)
    copy__(part__(array__(v.items.a), v.count, items.n), items)
    v.count = count


# program.sk:1480
def destroyOf__1(p, t):
    got__149 = get__3(p.functions, text__2(b'destroy'))
    if got__149 is None:
        return None
    fns = got__149
    for f in each__8(fns.of):
        if (size__11(f.params) == 1):
            to_ = at__4(f.params, 0).v
            if (((to_.kind == 6) and to_.changes) and (to__1(to_).kind == 5)):
                if same__2(to__1(to_).name, t.name):
                    return f
    return None


# types.sk:165
def pointer__1(to, changes):
    return one__1(6, to, changes)


# vec.sk:18
def all__23(v):
    return part__(array__(v.items.a), 0, v.count)


class Scope__1(Thing__):
    __slots__ = ('of',)
    things__ = {'of': 0}

    def __init__(self, of=None):
        self.of = Vec__35() if of is None else of

    def copy__(self):
        return Scope__1(self.of.copy__())

    def set__(self, x):
        self.of.set__(x.of)


# vec.sk:67
def pushBack__15(v, item):
    if (v.count == room__16(v)):
        grow__24(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__150 := array__(v.items.a)).a[s__150.o + (n__ if (n__ := v.count) < s__150.n else outside__(n__, s__150.n))] = item
    v.count = ((v.count + 1) & 4294967295)


# vec.sk:114
def at__31(v, i):
    return item__(all__39(v), i)


# check.sk:117
def isParameter__1(p, t, name):
    if isOwner__1(p, t):
        raise Error__(error__5(name, b'a % is not copied: a parameter is a pointer to it', said__5(t)))


# check.sk:210
def declared__1(k, at, given_):
    name = at.text
    if is__2(name, b'_'):
        sound__1(k.p, given_, at)
        unread = variable__1(name, given_, at, depth__2(k))
        unread.read = True
        return unread
    if (find__12(k, name) is not None):
        raise Error__(error__5(at, b'% is there already', name))
    if shadows__1(k.p, at):
        raise Error__(error__5(at, b"% is a global's name", name))
    if (labelOf__1(k, name) is not None):
        raise Error__(error__5(at, b'% is the name of a block around this', name))
    if ((given_.kind == 14) or (given_.kind == 15)):
        raise Error__(error__6(at, b'% is given its type: %: T = ...', array__([name, name])))
    if ((given_ is nothing__1()) or (given_.kind == 18)):
        raise Error__(error__5(at, b'this gives nothing to name %', name))
    t = (int__1(2) if (given_.kind == 13) else given_)
    sound__1(k.p, t, at)
    k.count = (n__ if (n__ := k.count + 1) <= 4294967295 else over__())
    made = variable__1(name, t, at, depth__2(k))
    made.number = k.count
    pushBack__17(at__48(k.scopes, (n__ if 0 <= (n__ := size__37(k.scopes) - 1) else over__())).v.of, made)
    return made


class Var__1(Thing__):
    __slots__ = ('name', 't', 'at', 'depth', 'fixed', 'param', 'read', 'holds', 'number', 'throws_', 'maker', 'turns', 'changed', 'shared', 'called', 'boxed', 'home',)
    things__ = {'holds': 0}

    def __init__(self, name=None, t=None, at=None, depth=0, fixed=False, param=False, read=False, holds=None, number=0, throws_=False, maker=None, turns=None, changed=False, shared=False, called=None, boxed=False, home=None):
        self.name = name
        self.t = t
        self.at = at
        self.depth = depth
        self.fixed = fixed
        self.param = param
        self.read = read
        self.holds = Vec__47() if holds is None else holds
        self.number = number
        self.throws_ = throws_
        self.maker = maker
        self.turns = turns
        self.changed = changed
        self.shared = shared
        self.called = called
        self.boxed = boxed
        self.home = home

    def copy__(self):
        return Var__1(self.name, self.t, self.at, self.depth, self.fixed, self.param, self.read, self.holds.copy__(), self.number, self.throws_, self.maker, self.turns, self.changed, self.shared, self.called, self.boxed, self.home)

    def set__(self, x):
        self.name = x.name
        self.t = x.t
        self.at = x.at
        self.depth = x.depth
        self.fixed = x.fixed
        self.param = x.param
        self.read = x.read
        self.holds.set__(x.holds)
        self.number = x.number
        self.throws_ = x.throws_
        self.maker = x.maker
        self.turns = x.turns
        self.changed = x.changed
        self.shared = x.shared
        self.called = x.called
        self.boxed = x.boxed
        self.home = x.home


# check.sk:128
def wholeOf__1(k, t, body):
    got__151 = k.of
    if got__151 is None:
        return
    x = got__151
    f = x.fn_
    got__152 = at__31(f.names, 0).v
    if got__152 is None:
        return
    first = got__152
    name = first.text
    fields = fieldsOf__1(k.p, t)
    left = Vec__2()
    for i in range(size__5(fields.names)):
        if (lacks__1(k.p, at__26(fields.types, i).v) is not None):
            pushBack__2(left, at__6(fields.names, i).v)
    if (not (size__5(left) != 0)):
        return
    if (f.throws_ and ends__3(k.p, t)):
        raise Error__(error__8(f.at, array__([b'a construct of a % throws nothing: what is half made would ', b'end, and % is none yet']), array__([said__5(t), at__11(left, 0).v])))
    lacks_ = orElse__1(lacks__1(k.p, t), text__2(b''))
    for i in range(size__24(body.steps)):
        if (size__5(left) != 0):
            s = at__24(body.steps, i)
            while True:
                if (of := asAssign__1(s)) is not None:
                    if is__2(of.op, b'='):
                        if (field := asField__1(of.to)) is not None:
                            if (to_ := asName__1(field.of)) is not None:
                                if same__2(to_.name, name):
                                    if (not mentions__1(of.value, name)):
                                        t__155 = left
                                        def make__153(y):
                                            return (not same__2(y.v, field.name))
                                        only__1(t__155, make__153)
                                        break
                if (mentions__2(s, name) or mentions__2(s, None)):
                    raise Error__(error__8(s.first, array__([b'%.% is said before this: it is of zeros, and % has ', b'none']), array__([name, at__11(left, 0).v, lacks_])))
                break
    if (size__5(left) != 0):
        raise Error__(error__6(f.at, b'this construct never says %.%, which there are no zeros of: %', array__([name, at__11(left, 0).v, lacks_])))


# vec.sk:18
def all__24(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:98
def append__11(v, items):
    count = (n__ if (n__ := v.count + items.n) <= 4294967295 else over__())
    if (count > room__17(v)):
        grow__25(v, count)
    copy__(part__(array__(v.items.a), v.count, items.n), items)
    v.count = count


# steps.sk:11
def block___1(k, b, to_):
    enter__1(k)
    leaves = False
    chosen_ = False
    for i in range(size__24(b.steps)):
        s = at__24(b.steps, i)
        if chosen_:
            pass__1(k, s, to_)
        elif leaves:
            raise Error__(error__3(s.first, b'nothing comes here'))
        else:
            done = step___1(k, s, s.at)
            pushBack__31(to_, done.act.copy__())
            leaves = done.leaves
            chosen_ = (leaves and isWhen__1(s))
    leave__2(k)
    return leaves


# vec.sk:117
def each__18(v):
    for i in range(size__38(v)):
        yield at__49(v, i).v


# check.sk:332
def outlives__1(k, x):
    calls = isFunctional__1(k.p, x.t)
    seen = Vec__47()
    todo = Vec__47()
    add__13(todo, x.held)
    got__156 = k.of
    if got__156 is None:
        return
    of = got__156
    yielded = ((x.depth == 0) and is__2(x.what, b'yielded'))
    what = filled__1((b'a function %' if (calls and (not isShort__1(k.p, x.t))) else b'a pointer %'), all__2(x.what))
    while (size__39(todo) != 0):
        got__157 = pop__3(todo)
        if got__157 is None:
            return
        h = got__157
        deep = h.of.depth
        while True:
            if contains__1(seen, h.copy__()):
                break
            pushBack__32(seen, h.copy__())
            if ((h.how == 0) and ((n__ if -2147483648 <= (n__ := deep) <= 2147483647 else over__()) > x.depth)):
                if (yielded and of.fn_.yields):
                    of.near = True
                else:
                    pushBack__33(k.p.late, Late__1(x.t, None, of, x.at, filled__2(b'%: it may be to %, which ends before that', array__([what, h.of.name]))))
            if ((h.how == 3) and ((n__ if -2147483648 <= (n__ := deep) <= 2147483647 else over__()) > x.depth)):
                if (by := h.of.turns) is not None:
                    if yielded:
                        pushBack__9(by.after, of)
                    else:
                        turn__1(k, by, x.at, what, x.t)
            if (h.how == 2):
                if (calls and ((n__ if -2147483648 <= (n__ := deep) <= 2147483647 else over__()) > x.depth)):
                    raise Error__(error__7(x.at, array__([b'%: it goes through what is of this block, which ', b'ends before that']), what))
                append__12(todo, all__40(h.of.holds))
            if (h.how == 1):
                kept = (h.of.param and (((x.depth < 0) and (not isTrusted__1(k, h.of))) or ((x.depth < (n__ if -2147483648 <= (n__ := deep) <= 2147483647 else over__())) and isWithin__1(x, h.of))))
                if kept:
                    raise Error__(error__8(x.at, array__([b'%: it is one that % was given with, and is not ', b'kept past the call']), array__([what, h.of.name])))
                append__12(todo, all__40(h.of.holds))
            break


# vec.sk:117
def each__19(v):
    for i in range(size__40(v)):
        yield at__50(v, i).copy__()


# check.sk:475
def called__1(k, x):
    seen = Vec__47()
    todo = Vec__47()
    add__13(todo, x.held)
    while (size__39(todo) != 0):
        got__158 = pop__3(todo)
        if got__158 is None:
            return
        h = got__158
        of = Hold__1(0, h.of)
        if (not contains__1(seen, of.copy__())):
            pushBack__32(seen, of.copy__())
            append__12(todo, all__40(h.of.holds))
            if (h.of.throws_ or (h.of.param and isFunctional__1(k.p, h.of.t))):
                raise Error__(error__7(x.at, array__([b'a % may call this as it ends, and it may throw: ', b'nobody is there to take an error']), said__5(x.t)))


# vec.sk:86
def pop__2(v):
    if (not (v.count != 0)):
        return None
    v.count = (n__ if 0 <= (n__ := v.count - 1) else over__())
    return (s__159 := array__(v.items.a)).a[s__159.o + (n__ if (n__ := v.count) < s__159.n else outside__(n__, s__159.n))]


# vec.sk:117
def each__20(v):
    for i in range(size__41(v)):
        yield at__51(v, i).copy__()


class Late__1(Thing__):
    __slots__ = ('t', 'turns', 'of', 'at', 'what',)
    things__ = {}

    def __init__(self, t=None, turns=None, of=None, at=None, what=None):
        self.t = t
        self.turns = turns
        self.of = of
        self.at = at
        self.what = what

    def copy__(self):
        return Late__1(self.t, self.turns, self.of, self.at, self.what)

    def set__(self, x):
        self.t = x.t
        self.turns = x.turns
        self.of = x.of
        self.at = x.at
        self.what = x.what


# program.sk:1349
def nobodys__1(p, t):
    if (t.kind == 6):
        return has__3(p.heap, to__1(t))
    if (((t.kind == 8) or (t.kind == 4)) or (t.kind == 11)):
        return False
    while True:
        if (t.kind == 5):
            gives__160 = fieldsOf__1(p, t).types
            break
        else:
            gives__160 = t.of
            break
        break
    all_ = gives__160
    t__163 = all_
    def make__161(x):
        return (not nobodys__1(p, x))
    return (not anyOf__1(t__163, make__161))


# map.sk:53
def size__32(m):
    return size__42(m.entries)


class Keyed__9(Thing__):
    __slots__ = ('key', 'value', 'hash_',)
    things__ = {}

    def __init__(self, key=None, value=None, hash_=0):
        self.key = key
        self.value = value
        self.hash_ = hash_

    def copy__(self):
        return Keyed__9(self.key, self.value, self.hash_)

    def set__(self, x):
        self.key = x.key
        self.value = x.value
        self.hash_ = x.hash_


# vec.sk:113
def at__32(v, i):
    return (s__164 := all__41(v)).a[s__164.o + (n__ if (n__ := i) < s__164.n else outside__(n__, s__164.n))]


# map.sk:57
def which__8(m, key):
    if (not (size__3(m.slots) != 0)):
        return None
    h = hash__4(key)
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__1(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__1(m.slots, at).v - 1) else over__())
        e = at__32(m.entries, i)
        if ((e.hash_ == h) and same__5(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


class GoFrame__1(Thing__):
    __slots__ = ('around', 'throws_', 'yields', 'mine', 'lands', 'raises',)
    things__ = {}

    def __init__(self, around=None, throws_=False, yields=False, mine=None, lands=False, raises=False):
        self.around = around
        self.throws_ = throws_
        self.yields = yields
        self.mine = mine
        self.lands = lands
        self.raises = raises

    def copy__(self):
        return GoFrame__1(self.around, self.throws_, self.yields, self.mine, self.lands, self.raises)

    def set__(self, x):
        self.around = x.around
        self.throws_ = x.throws_
        self.yields = x.yields
        self.mine = x.mine
        self.lands = x.lands
        self.raises = x.raises


class Map__16(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__48() if entries is None else entries
        self.slots = Vec__3() if slots is None else slots

    def copy__(self):
        return Map__16(self.entries.copy__(), self.slots.copy__())

    def set__(self, x):
        self.entries.set__(x.entries)
        self.slots.set__(x.slots)


class Vec__37(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__37(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# go.sk:88
def say__3(g, what):
    b = Vec__5()
    for unread__165 in range(g.deep):
        pushBack__4(b, 9)
    append__5(b, what)
    pushBack__2(g.lines, text__1(all__1(b)))


# out.sk:113
def noWayIn__1(name):
    return error__3(placeOf__1(name, 1), b'no way in: a program has an @export_c(main) before its main')


# go.sk:110
def once__1(g, name):
    count = (n__ if (n__ := orElse__2(get__12(g.counts, name), 0) + 1) <= 4294967295 else over__())
    put__12(g.counts, name, count)
    return filled__2(b'%__%', array__([name, said__4(num__2(count))]))


# vec.sk:67
def pushBack__16(v, item):
    if (v.count == room__18(v)):
        grow__26(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__166 = item.copy__()
    (s__167 := array__(v.items.a)).a[s__167.o + (n__ if (n__ := v.count) < s__167.n else outside__(n__, s__167.n))].set__(t__166)
    v.count = ((v.count + 1) & 4294967295)


# vec.sk:18
def all__25(v):
    return part__(array__(v.items.a), 0, v.count)


class Vec__38(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__38(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# vec.sk:114
def at__33(v, i):
    return item__(all__24(v), i)


# vec.sk:117
def each__21(v):
    for i in range(size__43(v)):
        yield at__52(v, i).v


# vec.sk:67
def pushBack__17(v, item):
    if (v.count == room__17(v)):
        grow__25(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__168 := array__(v.items.a)).a[s__168.o + (n__ if (n__ := v.count) < s__168.n else outside__(n__, s__168.n))] = item
    v.count = ((v.count + 1) & 4294967295)


# vec.sk:67
def pushBack__18(v, item):
    if (v.count == room__19(v)):
        grow__27(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__169 := array__(v.items.a)).a[s__169.o + (n__ if (n__ := v.count) < s__169.n else outside__(n__, s__169.n))] = item
    v.count = ((v.count + 1) & 4294967295)


# go.sk:104
def named__3(g, name):
    g.count = (n__ if (n__ := g.count + 1) <= 4294967295 else over__())
    return filled__2(b'%__%', array__([text__2(name), said__4(num__2(g.count))]))


# vec.sk:18
def all__26(v):
    return part__(array__(v.items.a), 0, v.count)


# go.sk:1101
def heads__1(g, vars_, types):
    b = Vec__5()
    for i in range(types.n):
        append__2(b, (b'' if (i == 0) else b', '))
        name = text__2(b'_')
        if (x := vars_.a[vars_.o + (n__ if (n__ := i) < vars_.n else outside__(n__, vars_.n))]) is not None:
            name = local__1(g, x)
        append__5(b, name)
        append__2(b, b' ')
        append__5(b, goType__1(g, types.a[types.o + (n__ if (n__ := i) < types.n else outside__(n__, types.n))]))
    return text__1(all__1(b))


# go.sk:126
def goType__1(g, t):
    if (known_ := get__13(g.types, t)) is not None:
        return known_
    made = typeAs__1(g, t)
    put__17(g.types, t, made)
    return made


# go.sk:1119
def resulting__1(g, t):
    if ((t is nothing__1()) or (t.kind == 18)):
        return text__2(b'')
    return filled__2(b' %', array__([goType__1(g, t)]))


# out.sk:89
def fileOf__1(path):
    name = NONE__
    for part_ in split__1(all__2(path), 47):
        name = part_
    return text__1(name)


# go.sk:100
def say__4(g, what, of):
    say__3(g, filled__2(what, of))


# go.sk:512
def local__1(g, x):
    got__170 = x.called
    if got__170 is None:
        return own__1(g, x.name)
    return got__170


# vec.sk:18
def all__27(v):
    return part__(array__(v.items.a), 0, v.count)


# go.sk:1269
def ending__1(g, vars_, all_):
    b = Vec__5()
    i = vars_.n
    while (i != 0):
        i = (n__ if 0 <= (n__ := i - 1) else over__())
        if ends__3(g.p, vars_.a[vars_.o + (n__ if (n__ := i) < vars_.n else outside__(n__, vars_.n))].t):
            append__2(b, (b'' if (size__2(b) == 0) else b'; '))
            name = local__1(g, vars_.a[vars_.o + (n__ if (n__ := i) < vars_.n else outside__(n__, vars_.n))])
            append__5(b, filled__2(b'%(&%)', array__([ender__1(g, vars_.a[vars_.o + (n__ if (n__ := i) < vars_.n else outside__(n__, vars_.n))].t), name])))
    if (not (size__2(b) != 0)):
        steps__2(g, all_)
        return
    say__1(g, b'for range ending__(func() { % }) {', text__1(all__1(b)))
    g.deep = (n__ if (n__ := g.deep + 1) <= 4294967295 else over__())
    steps__2(g, all_)
    g.deep = (n__ if 0 <= (n__ := g.deep - 1) else over__())
    say__2(g, b'}')


# go.sk:1086
def lastly__1(g, t):
    if ((t is nothing__1()) or (t.kind == 18)):
        return
    if (size__5(g.lines) != 0):
        last = all__2(at__11(g.lines, (n__ if 0 <= (n__ := size__5(g.lines) - 1) else over__())).v)
        if begins__2(rest__2(last, min__1(g.deep, last.n)), b'return '):
            return
    say__2(g, b'panic("nothing comes here")')


# go.sk:1011
def framed__1(g, frame, was):
    lines = Vec__2()
    swap__(lines, g.lines, 0)
    swap__(g.lines, was, 0)
    if (frame.lands or frame.raises):
        around = text__2(b'nil')
        mine = text__2(b'nil')
        away = text__2(b'nil')
        if (of := frame.around) is not None:
            if (not frame.throws_):
                around = of.mine
                of.lands = True
        if frame.lands:
            mine = frame.mine
            say__1(g, b'% := new(frame__)', mine)
        if frame.yields:
            away = text__2(b'&away__1')
            say__2(g, b'away__1 := false')
            say__2(g, b'yield__ = away__(&away__1, yield__)')
        raises = text__2((b'true' if frame.raises else b'false'))
        say__4(g, b'defer func() { lands__(recover(), %, %, %, %) }()', array__([mine, around, raises, away]))
    append__7(g.lines, all__8(lines))


# go.sk:116
def own__1(g, name):
    if has__11(g.words, name):
        return filled__2(b'%__', array__([name]))
    return name


# go.sk:228
def ender__1(g, t):
    if (known_ := get__13(g.enders, t)) is not None:
        return known_
    name = once__1(g, text__2(b'end'))
    put__17(g.enders, t, name)
    pushBack__16(g.todo, Todo__1(name, None, t, None))
    return name


# program.sk:1461
def ends__3(p, t):
    if isAround__1(t):
        t__173 = t.of
        def make__171(x):
            return ends__3(p, x)
        return anyOf__1(t__173, make__171)
    if (t.kind != 5):
        return False
    if (known_ := get__7(p.ending, t)) is not None:
        return known_
    put__13(p.ending, t, False)
    t__174 = (destroyOf__1(p, t) is not None)
    if not t__174:
        t__177 = fieldsOf__1(p, t).types
        def make__175(x):
            return ends__3(p, x)
        t__174 = anyOf__1(t__177, make__175)
    is_ = t__174
    put__13(p.ending, t, is_)
    return is_


class PyFrame__1(Thing__):
    __slots__ = ('around', 'throws_', 'mine', 'levels', 'lands', 'raises', 'outer',)
    things__ = {'levels': 0, 'outer': 0}

    def __init__(self, around=None, throws_=False, mine=None, levels=None, lands=False, raises=False, outer=None):
        self.around = around
        self.throws_ = throws_
        self.mine = mine
        self.levels = Vec__49() if levels is None else levels
        self.lands = lands
        self.raises = raises
        self.outer = Vec__2() if outer is None else outer

    def copy__(self):
        return PyFrame__1(self.around, self.throws_, self.mine, self.levels.copy__(), self.lands, self.raises, self.outer.copy__())

    def set__(self, x):
        self.around = x.around
        self.throws_ = x.throws_
        self.mine = x.mine
        self.levels.set__(x.levels)
        self.lands = x.lands
        self.raises = x.raises
        self.outer.set__(x.outer)


class Vec__39(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__39(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# core.sk:160
def each__22(s):
    for i in range(s.n):
        yield s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))]


# python.sk:139
def once__2(y, name):
    count = (n__ if (n__ := orElse__2(get__12(y.counts, name), 0) + 1) <= 4294967295 else over__())
    put__12(y.counts, name, count)
    return filled__2(b'%__%', array__([name, said__4(num__2(count))]))


# vec.sk:67
def pushBack__19(v, item):
    if (v.count == room__20(v)):
        grow__28(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__178 = item.copy__()
    (s__179 := array__(v.items.a)).a[s__179.o + (n__ if (n__ := v.count) < s__179.n else outside__(n__, s__179.n))].set__(t__178)
    v.count = ((v.count + 1) & 4294967295)


# vec.sk:18
def all__28(v):
    return part__(array__(v.items.a), 0, v.count)


# python.sk:347
def box__1(y, steps):
    for i in range(steps.n):
        box__2(y, steps.a[steps.o + (n__ if (n__ := i) < steps.n else outside__(n__, steps.n))])


# python.sk:1303
def given__3(of, i):
    names = of.fn_.names
    if (not (size__26(names) != 0)):
        return at__52(of.vars_, i).v
    got = None
    if (at := at__31(names, i).v) is not None:
        for x in each__21(of.vars_):
            if same__2(x.name, at.text):
                got = x
    return got


# python.sk:1173
def heads__2(y, vars_):
    names = Vec__2()
    for i in range(vars_.n):
        if (x := vars_.a[vars_.o + (n__ if (n__ := i) < vars_.n else outside__(n__, vars_.n))]) is not None:
            pushBack__2(names, target__1(y, x))
        else:
            pushBack__2(names, named__4(y, b'unread'))
    for i in range(vars_.n):
        if (x := vars_.a[vars_.o + (n__ if (n__ := i) < vars_.n else outside__(n__, vars_.n))]) is not None:
            boxes__1(y, x)
    return listed__1(all__8(names))


# python.sk:1359
def steps__1(y, all_):
    for i in range(all_.n):
        around = Vec__35()
        swap__(around, y.fresh, 0)
        y.at = all_.a[all_.o + (n__ if (n__ := i) < all_.n else outside__(n__, all_.n))].at
        does__1(y, all_.a[all_.o + (n__ if (n__ := i) < all_.n else outside__(n__, all_.n))])
        swap__(around, y.fresh, 0)
        for x in each__21(around):
            if ends__3(y.p, x.t):
                ending__2(y, all__24(around), rest__4(all_, (n__ if (n__ := i + 1) <= 4294967295 else over__())))
                return


# python.sk:1192
def framed__2(y):
    frame = y.frame
    lines = Vec__2()
    swap__(lines, y.lines, 0)
    if (size__5(frame.outer) != 0):
        say__6(y, b'nonlocal %', listed__1(all__8(frame.outer)))
    if frame.lands:
        say__6(y, b'% = object()', frame.mine)
    if ((not frame.lands) and (not frame.raises)):
        append__7(y.lines, all__8(lines))
        if (not (size__5(lines) != 0)):
            say__7(y, b'pass')
        return
    say__7(y, b'try:')
    for line in each__3(lines):
        pushBack__2(y.lines, filled__2(b'    %', array__([line])))
    on = text__2(b'raise Error__(e__.error) from None')
    if (around := frame.around) is not None:
        if (not frame.throws_):
            on = filled__2(b'raise Flown__(e__.error, %) from None', array__([around.mine]))
            around.lands = True
    if frame.lands:
        say__7(y, b'except Flown__ as e__:')
        say__6(y, b'    if e__.of is not %:', frame.mine)
        say__7(y, b'        raise')
        say__7(y, b'')
        say__6(y, b'    %', on)
    if frame.raises:
        say__7(y, b'except Error__ as e__:')
        say__6(y, b'    %', on)


# python.sk:129
def say__5(y, what, of):
    say__8(y, filled__2(what, of))


# python.sk:145
def own__2(y, name):
    if has__11(y.words, name):
        return filled__2(b'%_', array__([name]))
    return name


# python.sk:204
def zero__1(y, t):
    kind = t.kind
    if (kind == 2):
        return text__2(b'False')
    if (kind == 0):
        return text__2(b'0')
    if (kind == 8):
        return text__2(b'NONE__')
    if (kind == 10):
        all_ = Vec__2()
        for x in each__15(t.of):
            pushBack__2(all_, zero__1(y, x))
        return filled__2(b'(%)', array__([listed__1(all__8(all_))]))
    if (kind == 9):
        count = said__4(num__2(t.count))
        if isByte__1(to__1(t)):
            return filled__2(b'bytearray(%)', array__([count]))
        form = (b'[% for _ in range(%)]' if hasThings__1(to__1(t)) else b'[%] * %')
        return filled__2(form, array__([zero__1(y, to__1(t)), count]))
    if ((kind == 5) and is__2(t.name, b'Array')):
        return text__2((b'Array__(bytearray())' if isByte__1(to__1(t)) else b'Array__([])'))
    if isThing__1(t):
        return filled__2(b'%()', array__([class__1(y, t)]))
    return text__2(b'None')


# python.sk:161
def hasThings__1(t):
    if isThing__1(t):
        return True
    if ((t.kind != 7) and (t.kind != 10)):
        return False
    for x in each__15(t.of):
        if hasThings__1(x):
            return True
    return False


# python.sk:156
def isThing__1(t):
    return ((t.kind == 9) or ((t.kind == 5) and (not is__2(t.name, b'Any'))))


# python.sk:175
def depth__1(t):
    if ((t.kind == 9) and isThing__1(to__1(t))):
        return (n__ if (n__ := 1 + depth__1(to__1(t))) <= 4294967295 else over__())
    return 0


# python.sk:128
def say__6(y, what, of):
    say__8(y, filled__2(what, array__([of])))


# out.sk:9
def listed__1(all_):
    b = Vec__5()
    for i in range(all_.n):
        append__2(b, (b'' if (i == 0) else b', '))
        append__5(b, all_.a[all_.o + (n__ if (n__ := i) < all_.n else outside__(n__, all_.n))])
    return text__1(all__1(b))


# python.sk:127
def say__7(y, what):
    say__8(y, text__2(what))


# python.sk:245
def another__1(y, t, of):
    if (not hasThings__1(t)):
        return of
    if (t.kind == 5):
        return filled__2(b'%.copy__()', array__([of]))
    return filled__2(b'%(%)', array__([copier__1(y, t), of]))


# python.sk:872
def isDouble__1(t):
    return ((t.kind == 7) and (to__1(t).kind == 7))


# python.sk:882
def whatIs__1(t, of):
    return filled__2((b'%[0]' if isDouble__1(t) else b'%'), array__([of]))


# python.sk:271
def ended__1(y, t, of):
    return filled__2(b'%(%)', array__([ender__2(y, t), of]))


# python.sk:117
def say__8(y, what):
    b = Vec__5()
    for unread__180 in range((y.deep if (all__2(what).n != 0) else 0)):
        append__2(b, b'    ')
    append__5(b, what)
    pushBack__2(y.lines, text__1(all__1(b)))


# types.sk:59
def same__3(a, b):
    s = a.of
    t = b.of
    if ((((((s.kind != t.kind) or (s.changes != t.changes)) or (s.throws_ != t.throws_)) or (s.count != t.count)) or (size__11(s.of) != size__11(t.of))) or (not same__2(s.name, t.name))):
        return False
    for i in range(size__11(s.of)):
        if (at__26(s.of, i).v is not at__26(t.of, i).v):
            return False
    return True


# vec.sk:11
def all__29(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:114
def at__34(v, i):
    return (s__181 := all__42(v)).a[s__181.o + (n__ if (n__ := i) < s__181.n else outside__(n__, s__181.n))]


# map.sk:102
def grow__12(m):
    count = max__1((n__ if (n__ := size__3(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__3(m.slots, count)
    for i in range(size__20(m.entries)):
        slot__2(m, at__34(m.entries, i).hash_, i)


# map.sk:112
def slot__2(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__36(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__36(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())


# vec.sk:67
def pushBack__20(v, item):
    if (v.count == room__21(v)):
        grow__29(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__182 = item.copy__()
    (s__183 := array__(v.items.a)).a[s__183.o + (n__ if (n__ := v.count) < s__183.n else outside__(n__, s__183.n))].set__(t__182)
    v.count = ((v.count + 1) & 4294967295)


# vec.sk:113
def at__35(v, i):
    return (s__184 := all__43(v)).a[s__184.o + (n__ if (n__ := i) < s__184.n else outside__(n__, s__184.n))]


# vec.sk:18
def all__30(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:150
def clear__2(v):
    resize__(v.items, 0, 0)
    v.count = 0


# vec.sk:47
def resize__3(v, count):
    if (count > room__3(v)):
        grow__3(v, count)
    for i in range(v.count, count):
        zero = Box__(0)
        (s__185 := array__(v.items.a)).a[s__185.o + (n__ if (n__ := i) < s__185.n else outside__(n__, s__185.n))] = takenValue__(zero, 0)
    v.count = count


# vec.sk:114
def at__36(v, i):
    return item__(all__44(v), i)


# vec.sk:26
def room__11(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__13(v, count):
    while True:
        gives__186 = max__1(room__11(v), 4)
        break
        break
    room_ = gives__186
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Keyed__1(), Keyed__1.copy__)


class Vec__40(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__40(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# map.sk:94
def find__9(m, key):
    got__187 = which__4(m, key)
    if got__187 is None:
        return None
    i = got__187
    return Field__(at__53(m.entries, i), 'value')


class Keyed__10(Thing__):
    __slots__ = ('key', 'value', 'hash_',)
    things__ = {}

    def __init__(self, key=None, value=0, hash_=0):
        self.key = key
        self.value = value
        self.hash_ = hash_

    def copy__(self):
        return Keyed__10(self.key, self.value, self.hash_)

    def set__(self, x):
        self.key = x.key
        self.value = x.value
        self.hash_ = x.hash_


# map.sk:123
def add__10(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__8(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__3(m.slots) * 3) <= 4294967295 else over__())):
        grow__30(m)
    slot__9(m, e.hash_, size__8(m.entries))
    pushBack__34(m.entries, e.copy__())


# map.sk:57
def which__9(m, key):
    if (not (size__3(m.slots) != 0)):
        return None
    h = hash__1(key)
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__1(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__1(m.slots, at).v - 1) else over__())
        e = at__38(m.entries, i)
        if ((e.hash_ == h) and same__2(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


# vec.sk:114
def at__37(v, i):
    return (s__188 := all__45(v)).a[s__188.o + (n__ if (n__ := i) < s__188.n else outside__(n__, s__188.n))]


# vec.sk:7
def size__33(v):
    return v.count


# map.sk:102
def grow__14(m):
    count = max__1((n__ if (n__ := size__3(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__3(m.slots, count)
    for i in range(size__33(m.entries)):
        slot__3(m, at__37(m.entries, i).hash_, i)


# map.sk:112
def slot__3(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__36(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__36(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())


# vec.sk:67
def pushBack__21(v, item):
    if (v.count == room__22(v)):
        grow__31(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__189 = item.copy__()
    (s__190 := array__(v.items.a)).a[s__190.o + (n__ if (n__ := v.count) < s__190.n else outside__(n__, s__190.n))].set__(t__189)
    v.count = ((v.count + 1) & 4294967295)


# vec.sk:113
def at__38(v, i):
    return (s__191 := all__46(v)).a[s__191.o + (n__ if (n__ := i) < s__191.n else outside__(n__, s__191.n))]


# gc.sk:56
def same__4(a, b):
    return same__1(all__2(a), b)


# vec.sk:113
def at__39(v, i):
    return (s__192 := all__47(v)).a[s__192.o + (n__ if (n__ := i) < s__192.n else outside__(n__, s__192.n))]


# core.sk:138
def rest__3(s, off):
    return part__(s, off, (n__ if 0 <= (n__ := s.n - off) else over__()))


# map.sk:79
def get__8(m, key):
    got__193 = which__15(m, key)
    if got__193 is None:
        return None
    i = got__193
    return at__39(m.entries, i).value


# vec.sk:67
def pushBack__22(v, item):
    if (v.count == room__23(v)):
        grow__32(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__194 = item.copy__()
    (s__195 := array__(v.items.a)).a[s__195.o + (n__ if (n__ := v.count) < s__195.n else outside__(n__, s__195.n))].set__(t__194)
    v.count = ((v.count + 1) & 4294967295)


# vec.sk:63
def cut__1(v, count):
    v.count = part__(all__44(v), 0, count).n


# source.sk:334
def quotedIn__1(s):
    i = 1
    while (i < s.n):
        if (s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))] == s.a[s.o + (n__ if (n__ := 0) < s.n else outside__(n__, s.n))]):
            return (n__ if (n__ := i + 1) <= 4294967295 else over__())
        i = (n__ if (n__ := i + (2 if (s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))] == 92) else 1)) <= 4294967295 else over__())
    return None


# vec.sk:26
def room__12(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__15(v, count):
    while True:
        gives__196 = max__1(room__12(v), 4)
        break
        break
    room_ = gives__196
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, None)


# tree.sk:254
def asExpr__1(is_, at):
    return Expr__1(is_, at)


# parse.sk:414
def unary__1(p, gives):
    at = now__1(p)
    if (((takes__2(p, b'-') or takes__2(p, b'~')) or takes__2(p, b'*')) or takes__2(p, b'&')):
        return asExpr__1(Unary__1(op=at.text, of=unary__1(p, gives)), at)
    if takes__2(p, b'block'):
        if (not gives):
            raise Error__(error__1(at, b'no block is here: one that gives a value is the last %', b'of what something is given, x = a + block:'))
        return giving__1(p, at)
    return postfix__1(p, primary__1(p))


# parse.sk:183
def ended__2(p):
    kind = at__22(p.tokens, (n__ if 0 <= (n__ := p.i - 1) else over__())).v.kind
    return ((kind == 10) or (kind == 9))


# parse.sk:102
def ahead__1(p, count):
    return at__22(p.tokens, min__1((n__ if (n__ := p.i + count) <= 4294967295 else over__()), (n__ if 0 <= (n__ := size__22(p.tokens) - 1) else over__()))).v


# parse.sk:410
def touch__1(a, b):
    return ((a.line == b.line) and ((n__ if (n__ := a.column + 1) <= 4294967295 else over__()) == b.column))


# tree.sk:246
def asExpr__2(is_, at):
    return Expr__1(is_, at)


# parse.sk:110
def sees__1(p, what):
    return says__1(now__1(p), what)


# vec.sk:11
def all__31(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:11
def all__32(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:67
def pushBack__23(v, item):
    if (v.count == room__24(v)):
        grow__33(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__197 = item.copy__()
    (s__198 := array__(v.items.a)).a[s__198.o + (n__ if (n__ := v.count) < s__198.n else outside__(n__, s__198.n))].set__(t__197)
    v.count = ((v.count + 1) & 4294967295)


# parse.sk:862
def fill__1(p, body, over, other):
    if takes__2(p, b':'):
        begins__3(p)
        while (not takes__1(p, 9)):
            pushBack__35(body.steps, statement__1(p, False))
        return
    if (over__1(p) or ((not over) and (not isHeader__1(now__1(p))))):
        raise Error__(error__10(now__1(p), b"':' is needed here, not %%", all__2(said__6(now__1(p))), bytesOf__((b'' if over__1(p) else b': what goes on from this begins with a word, as block _ is'))))
    body.chains = True
    chained = ((not other) or ((not sees__1(p, b'if')) and (not sees__1(p, b'when'))))
    pushBack__35(body.steps, statement__1(p, chained))


# vec.sk:67
def pushBack__24(v, item):
    if (v.count == room__25(v)):
        grow__34(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__199 = item.copy__()
    (s__200 := array__(v.items.a)).a[s__200.o + (n__ if (n__ := v.count) < s__200.n else outside__(n__, s__200.n))].set__(t__199)
    v.count = ((v.count + 1) & 4294967295)


# tree.sk:987
def asItem__5(is_, at, first):
    return Item__1(is_, at, first)


# vec.sk:26
def room__13(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__16(v, count):
    while True:
        gives__201 = max__1(room__13(v), 4)
        break
        break
    room_ = gives__201
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Member__1(), Member__1.copy__)


class MaybeOf__1(Thing__):
    __slots__ = ('of',)
    things__ = {'of': 0}

    def __init__(self, of=None):
        self.of = Shape__1() if of is None else of

    def copy__(self):
        return MaybeOf__1(self.of.copy__())

    def set__(self, x):
        self.of.set__(x.of)


# tree.sk:42
def asShape__1(is_, at):
    return Shape__1(is_, at)


class PointerTo__1(Thing__):
    __slots__ = ('changes', 'of',)
    things__ = {'of': 0}

    def __init__(self, changes=False, of=None):
        self.changes = changes
        self.of = Shape__1() if of is None else of

    def copy__(self):
        return PointerTo__1(self.changes, self.of.copy__())

    def set__(self, x):
        self.changes = x.changes
        self.of.set__(x.of)


# tree.sk:50
def asShape__2(is_, at):
    return Shape__1(is_, at)


# vec.sk:67
def pushBack__25(v, item):
    if (v.count == room__26(v)):
        grow__35(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__202 = item.copy__()
    (s__203 := array__(v.items.a)).a[s__203.o + (n__ if (n__ := v.count) < s__203.n else outside__(n__, s__203.n))].set__(t__202)
    v.count = ((v.count + 1) & 4294967295)


# vec.sk:7
def size__34(v):
    return v.count


# vec.sk:114
def at__40(v, i):
    return (s__204 := all__48(v)).a[s__204.o + (n__ if (n__ := i) < s__204.n else outside__(n__, s__204.n))]


class TupleOf__1(Thing__):
    __slots__ = ('items',)
    things__ = {'items': 0}

    def __init__(self, items=None):
        self.items = Vec__34() if items is None else items

    def copy__(self):
        return TupleOf__1(self.items.copy__())

    def set__(self, x):
        self.items.set__(x.items)


# tree.sk:74
def asShape__3(is_, at):
    return Shape__1(is_, at)


class SliceOf__1(Thing__):
    __slots__ = ('changes', 'of',)
    things__ = {'of': 0}

    def __init__(self, changes=False, of=None):
        self.changes = changes
        self.of = Shape__1() if of is None else of

    def copy__(self):
        return SliceOf__1(self.changes, self.of.copy__())

    def set__(self, x):
        self.changes = x.changes
        self.of.set__(x.of)


# tree.sk:58
def asShape__4(is_, at):
    return Shape__1(is_, at)


class ArrayOf__1(Thing__):
    __slots__ = ('count', 'of',)
    things__ = {'count': 0, 'of': 0}

    def __init__(self, count=None, of=None):
        self.count = Expr__1() if count is None else count
        self.of = Shape__1() if of is None else of

    def copy__(self):
        return ArrayOf__1(self.count.copy__(), self.of.copy__())

    def set__(self, x):
        self.count.set__(x.count)
        self.of.set__(x.of)


# tree.sk:66
def asShape__5(is_, at):
    return Shape__1(is_, at)


class FnOf__1(Thing__):
    __slots__ = ('head',)
    things__ = {}

    def __init__(self, head=None):
        self.head = head

    def copy__(self):
        return FnOf__1(self.head)

    def set__(self, x):
        self.head = x.head


# tree.sk:82
def asShape__6(is_, at):
    return Shape__1(is_, at)


# parse.sk:231
def ofC__1(p):
    if (not says__1(ahead__1(p, 1), b'.')):
        name__1(p)
    p.i = (n__ if (n__ := p.i + 2) <= 4294967295 else over__())
    return filled__1(b'c.%', all__2(member__1(p).text))


# parse.sk:222
def member__1(p):
    if (now__1(p).kind != 1):
        return name__1(p)
    p.i = (n__ if (n__ := p.i + 1) <= 4294967295 else over__())
    return at__54(p.tokens, (n__ if 0 <= (n__ := p.i - 1) else over__())).v


# source.sk:90
def filled__5(what, a, b):
    return filled__3(what, a, b, b)


# tree.sk:90
def asShape__7(is_, at):
    return Shape__1(is_, at)


# parse.sk:311
def shapes__1(p):
    all_ = Vec__34()
    pushBack__25(all_, shape__1(p))
    while takes__2(p, b','):
        pushBack__25(all_, shape__1(p))
    need__1(p, b'>')
    return taken__(all_, Vec__34(), 0)


# parse.sk:640
def made__1(p):
    at = need__1(p, b'fn')
    head = head__1(p, True, False)
    others = p.others
    p.others = size__44(p.blocks)
    body = under__1(p, True, False)
    p.others = others
    return asExpr__5(Lambda__1(head=head, body=body), at)


# parse.sk:702
def fields__1(p):
    if ((ahead__1(p, 1).kind != 10) or (ahead__1(p, 2).kind != 8)):
        return True
    i = 3
    deep = 0
    if says__1(ahead__1(p, i), b'['):
        out__207 = False
        while True:
            while (ahead__1(p, i).kind != 10):
                t__205 = (1 if says__1(ahead__1(p, i), b'[') else 0)
                deep = (n__ if -2147483648 <= (n__ := deep + t__205) <= 2147483647 else over__())
                t__206 = (1 if says__1(ahead__1(p, i), b']') else 0)
                deep = (n__ if -2147483648 <= (n__ := deep - t__206) <= 2147483647 else over__())
                if (deep == 0):
                    out__207 = True
                    break
                i = (n__ if (n__ := i + 1) <= 4294967295 else over__())
            if out__207:
                break
            break
    return says__1(ahead__1(p, (n__ if (n__ := i + 1) <= 4294967295 else over__())), b'=')


# parse.sk:323
def tried__1(p, rule):
    i = p.i
    inside = p.inside
    try:
        got__208 = rule()
    except Error__ as e__209:
        G__.wrong = None
        p.i = i
        p.inside = inside
        return False
    right = got__208
    if (not right):
        p.i = i
    return right


# parse.sk:820
def parts__1(p):
    parts = Parts__1()
    while (not takes__1(p, 9)):
        first = now__1(p)
        name = text__2(b'')
        index = None
        if takes__2(p, b'['):
            index = expression__1(p)
            need__1(p, b']')
        else:
            name = member__1(p).text
        need__1(p, b'=')
        pushBack__36(parts.of, Part__1(first, name, copy__1(index), value__3(p)))
        end__2(p)
    return parts


# tree.sk:334
def asExpr__3(is_, at):
    return Expr__1(is_, at)


class Whole__1(Thing__):
    __slots__ = ('of', 'parts',)
    things__ = {'of': 0}

    def __init__(self, of=None, parts=None):
        self.of = Shape__1() if of is None else of
        self.parts = parts

    def copy__(self):
        return Whole__1(self.of.copy__(), self.parts)

    def set__(self, x):
        self.of.set__(x.of)
        self.parts = x.parts


# tree.sk:342
def asExpr__4(is_, at):
    return Expr__1(is_, at)


# parse.sk:722
def given__4(p, call):
    chains = (sees__1(p, b'fn') or sees__1(p, b'new'))
    if ((not chains) and (not sees__1(p, b':'))):
        return call.copy__()
    made = call.copy__()
    types = Vec__34()
    while True:
        if (name := asName__1(call)) is not None:
            args = Args__1()
            made.set__(asExpr__6(Call__1(on=None, name=name.name, types=taken__(types, Vec__34(), 0), args=args), call.at))
            gives__210 = args
            break
        elif (field := asField__1(call)) is not None:
            args = Args__1()
            on = field.of.copy__()
            made.set__(asExpr__6(Call__1(on=on.copy__(), name=field.name, types=taken__(types, Vec__34(), 0), args=args), call.at))
            gives__210 = args
            break
        elif (other := asCall__1(call)) is not None:
            gives__210 = other.args
            break
        elif (heap := asNew__1(call)) is not None:
            while True:
                if (some := heap.args) is not None:
                    gives__211 = some
                    break
                else:
                    gives__211 = Args__1()
                    break
                break
            args = gives__211
            heap.args = args
            gives__210 = args
            break
        else:
            return call.copy__()
        break
    args = gives__210
    was = size__45(args.of)
    if chains:
        pushBack__37(args.of, value__3(p))
    else:
        need__1(p, b':')
        begins__3(p)
        while (not takes__1(p, 9)):
            pushBack__37(args.of, value__3(p))
            end__2(p)
    args.under = (n__ if 0 <= (n__ := size__45(args.of) - was) else over__())
    args.chains = chains
    return made.copy__()


# vec.sk:11
def all__33(v):
    return part__(array__(v.items.a), 0, v.count)


# map.sk:57
def which__10(m, key):
    if (not (size__3(m.slots) != 0)):
        return None
    h = hash__1(key)
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__1(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__1(m.slots, at).v - 1) else over__())
        e = at__23(m.entries, i)
        if ((e.hash_ == h) and same__2(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


# vec.sk:114
def at__41(v, i):
    return (s__212 := all__49(v)).a[s__212.o + (n__ if (n__ := i) < s__212.n else outside__(n__, s__212.n))]


# vec.sk:7
def size__35(v):
    return v.count


# map.sk:102
def grow__17(m):
    count = max__1((n__ if (n__ := size__3(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__3(m.slots, count)
    for i in range(size__35(m.entries)):
        slot__4(m, at__41(m.entries, i).hash_, i)


# map.sk:112
def slot__4(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__36(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__36(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())


# vec.sk:67
def pushBack__26(v, item):
    if (v.count == room__27(v)):
        grow__36(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__213 = item.copy__()
    (s__214 := array__(v.items.a)).a[s__214.o + (n__ if (n__ := v.count) < s__214.n else outside__(n__, s__214.n))].set__(t__213)
    v.count = ((v.count + 1) & 4294967295)


class Vec__41(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__41(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


class Vec__42(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__42(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


class Vec__43(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__43(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


class Vec__44(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__44(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


class Vec__45(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__45(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# vec.sk:26
def room__14(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__18(v, count):
    while True:
        gives__215 = max__1(room__14(v), 4)
        break
        break
    room_ = gives__215
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, None)


# tree.sk:494
def valued__1(k, e, at, want):
    if (x := asBinary__1(e)) is not None:
        return valued__2(k, x, at, want)
    if (x := asUnary__1(e)) is not None:
        return valued__3(k, x, at, want)
    if (x := asWithin__1(e)) is not None:
        return valued__4(k, x, at, want)
    if (x := asSeveral__1(e)) is not None:
        return valued__5(k, x, at, want)
    if (x := asListed__1(e)) is not None:
        return valued__6(k, x, at, want)
    if (x := asGather__1(e)) is not None:
        return valued__7(k, x, at, want)
    if (x := asField__1(e)) is not None:
        return valued__8(k, x, at, want)
    if (x := asIndex__1(e)) is not None:
        return valued__9(k, x, at, want)
    if (x := asCall__1(e)) is not None:
        return valued__10(k, x, at, want)
    if (x := asLambda__1(e)) is not None:
        return valued__11(k, x, at, want)
    if (x := asSizeOf__1(e)) is not None:
        return valued__12(k, x, at, want)
    if (x := asNew__1(e)) is not None:
        return valued__13(k, x, at, want)
    if (x := asWhole__1(e)) is not None:
        return valued__14(k, x, at, want)
    if (x := asName__1(e)) is not None:
        return valued__15(k, x, at, want)
    if (x := asLiteral__1(e)) is not None:
        return valued__16(k, x, at, want)
    if (x := asGiving__1(e)) is not None:
        return valued__17(k, x, at, want)
    fatal__1(b'sk: a Expr of none')


# check.sk:544
def isYielding__1(v):
    if (of := callOf__1(v)) is not None:
        return of.fn_.yields
    return False


# check.sk:558
def later__1(k, v):
    if v.throws_:
        passes__1(k, v)
    here_ = here__1(k, v.at)
    add__13(here_.holds, v.holds)
    here_.throws_ = v.throws_
    item = iterOf__1(v.t)
    if isHolding__1(k.p, v.t):
        if (of := callOf__1(v)) is not None:
            turn__1(k, of, v.at, filled__1(b'a pointer in an %', all__2(said__5(item))), v.t)
    return holding__1(asValue__3(VLater__1(of=v), item, v.at), holding__2(2, here_))


# check.sk:575
def passes__1(k, v):
    if (not flies__1(k)):
        raise Error__(error__6(v.at, b'% throws, and % does not say so: an else takes the error', array__([callee__1(v), at__55(k.frames, 0).v.name])))


class VRaise__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VRaise__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


# program.sk:154
def asValue__2(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# program.sk:161
def with__1(v, part):
    pushBack__38(v.of, part)
    return v


# program.sk:166
def holding__1(v, holds):
    v.holds = holds
    return v


# map.sk:57
def which__11(m, key):
    if (not (size__3(m.slots) != 0)):
        return None
    h = hash__1(key)
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__1(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__1(m.slots, at).v - 1) else over__())
        e = at__12(m.entries, i)
        if ((e.hash_ == h) and same__2(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


# vec.sk:114
def at__42(v, i):
    return (s__216 := all__50(v)).a[s__216.o + (n__ if (n__ := i) < s__216.n else outside__(n__, s__216.n))]


# map.sk:102
def grow__19(m):
    count = max__1((n__ if (n__ := size__3(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__3(m.slots, count)
    for i in range(size__28(m.entries)):
        slot__5(m, at__42(m.entries, i).hash_, i)


# map.sk:112
def slot__5(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__36(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__36(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())


# vec.sk:67
def pushBack__27(v, item):
    if (v.count == room__28(v)):
        grow__37(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__217 = item.copy__()
    (s__218 := array__(v.items.a)).a[s__218.o + (n__ if (n__ := v.count) < s__218.n else outside__(n__, s__218.n))].set__(t__217)
    v.count = ((v.count + 1) & 4294967295)


# map.sk:57
def which__12(m, key):
    if (not (size__3(m.slots) != 0)):
        return None
    h = hash__1(key)
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__1(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__1(m.slots, at).v - 1) else over__())
        e = at__15(m.entries, i)
        if ((e.hash_ == h) and same__2(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


# vec.sk:114
def at__43(v, i):
    return (s__219 := all__51(v)).a[s__219.o + (n__ if (n__ := i) < s__219.n else outside__(n__, s__219.n))]


# map.sk:102
def grow__20(m):
    count = max__1((n__ if (n__ := size__3(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__3(m.slots, count)
    for i in range(size__31(m.entries)):
        slot__6(m, at__43(m.entries, i).hash_, i)


# map.sk:112
def slot__6(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__36(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__36(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())


# vec.sk:67
def pushBack__28(v, item):
    if (v.count == room__29(v)):
        grow__38(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__220 = item.copy__()
    (s__221 := array__(v.items.a)).a[s__221.o + (n__ if (n__ := v.count) < s__221.n else outside__(n__, s__221.n))].set__(t__220)
    v.count = ((v.count + 1) & 4294967295)


# map.sk:57
def which__13(m, key):
    if (not (size__3(m.slots) != 0)):
        return None
    h = hash__1(key)
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__1(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__1(m.slots, at).v - 1) else over__())
        e = at__10(m.entries, i)
        if ((e.hash_ == h) and same__2(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


# vec.sk:114
def at__44(v, i):
    return (s__222 := all__52(v)).a[s__222.o + (n__ if (n__ := i) < s__222.n else outside__(n__, s__222.n))]


# map.sk:102
def grow__21(m):
    count = max__1((n__ if (n__ := size__3(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__3(m.slots, count)
    for i in range(size__27(m.entries)):
        slot__7(m, at__44(m.entries, i).hash_, i)


# map.sk:112
def slot__7(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__36(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__36(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())


# vec.sk:67
def pushBack__29(v, item):
    if (v.count == room__30(v)):
        grow__39(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__223 = item.copy__()
    (s__224 := array__(v.items.a)).a[s__224.o + (n__ if (n__ := v.count) < s__224.n else outside__(n__, s__224.n))].set__(t__223)
    v.count = ((v.count + 1) & 4294967295)


class Vec__46(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__46(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# vec.sk:11
def all__34(v):
    return part__(array__(v.items.a), 0, v.count)


# tree.sk:839
def inner__2(s, look):
    if (x := asIf__1(s)) is not None:
        return inner__19(x, look)
    if (x := asFor__1(s)) is not None:
        return inner__20(x, look)
    if (x := asLoop__1(s)) is not None:
        return inner__21(x, look)
    if (x := asStepping__1(s)) is not None:
        return inner__22(x, look)
    if (x := asBlock__1(s)) is not None:
        return inner__23(x, look)
    if (x := asBreak__1(s)) is not None:
        return inner__24(x, look)
    if (x := asYield__1(s)) is not None:
        return inner__25(x, look)
    if (x := asReturn__1(s)) is not None:
        return inner__26(x, look)
    if (x := asTail__1(s)) is not None:
        return inner__27(x, look)
    if (x := asThrow__1(s)) is not None:
        return inner__28(x, look)
    if (x := asLocal__1(s)) is not None:
        return inner__29(x, look)
    if (x := asNames__1(s)) is not None:
        return inner__30(x, look)
    if (x := asAssign__1(s)) is not None:
        return inner__31(x, look)
    if (x := asSay__1(s)) is not None:
        return inner__32(x, look)
    if (x := asOtherwise__1(s)) is not None:
        return inner__33(x, look)
    if (x := asPut__1(s)) is not None:
        return inner__34(x, look)
    fatal__1(b'sk: a Step of none')


# walk.sk:56
def inner__3(e, look):
    return (walk__2(e.left, look) or walk__2(e.right, look))


# walk.sk:60
def inner__4(e, look):
    return walk__2(e.of, look)


# walk.sk:61
def inner__5(e, look):
    return walk__2(e.of, look)


# tree.sk:274
def asSeveral__1(u):
    return as__(u.is_, Several__1)


# walk.sk:62
def inner__6(e, look):
    return walk__4(e.items, look)


# tree.sk:282
def asListed__1(u):
    return as__(u.is_, Listed__1)


# walk.sk:63
def inner__7(e, look):
    return walk__4(e.items, look)


# tree.sk:290
def asGather__1(u):
    return as__(u.is_, Gather__1)


# walk.sk:66
def inner__8(e, look):
    if walk__2(e.item, look):
        return True
    return ((size__24(e.heads) != 0) and walk__3(at__24(e.heads, 0), look))


# tree.sk:298
def asField__1(u):
    return as__(u.is_, Field__1)


# walk.sk:73
def inner__9(e, look):
    return walk__2(e.of, look)


# tree.sk:306
def asIndex__1(u):
    return as__(u.is_, Index__1)


# walk.sk:76
def inner__10(e, look):
    return (walk__2(e.of, look) or walk__2(e.index, look))


# tree.sk:314
def asCall__1(u):
    return as__(u.is_, Call__1)


# walk.sk:80
def inner__11(e, look):
    return (walk__5(copy__1(e.on), look) or walk__4(e.args.of, look))


# walk.sk:84
def inner__12(e, look):
    return walk__1(e.body, look)


# tree.sk:330
def asSizeOf__1(u):
    return as__(u.is_, SizeOf__1)


# walk.sk:85
def inner__13(unread__225, unread__226):
    return False


# walk.sk:88
def inner__14(e, look):
    if (args := e.args) is not None:
        return walk__4(args.of, look)
    if (parts_ := e.parts) is not None:
        return walk__6(parts_, look)
    return False


# tree.sk:346
def asWhole__1(u):
    return as__(u.is_, Whole__1)


# walk.sk:98
def inner__15(e, look):
    return walk__6(e.parts, look)


# walk.sk:99
def inner__16(unread__227, unread__228):
    return False


# tree.sk:362
def asLiteral__1(u):
    return as__(u.is_, Literal__1)


# walk.sk:100
def inner__17(unread__229, unread__230):
    return False


# tree.sk:370
def asGiving__1(u):
    return as__(u.is_, Giving__1)


# walk.sk:101
def inner__18(e, look):
    return walk__1(e.body, look)


# vec.sk:11
def all__35(v):
    return part__(array__(v.items.a), 0, v.count)


# tree.sk:46
def asMaybeOf__1(u):
    return as__(u.is_, MaybeOf__1)


# program.sk:1001
def typeOf__5(p, s, at, letters, auto):
    of = typeOf__2(p, s.of, letters, auto)
    if (of is nothing__1()):
        raise Error__(error__3(at, b'a ? is of what may be there: nothing is a void'))
    return maybe__1(of)


# tree.sk:54
def asPointerTo__1(u):
    return as__(u.is_, PointerTo__1)


# program.sk:1016
def typeOf__6(p, s, unread__231, letters, auto):
    return pointer__1(typeOf__2(p, s.of, letters, auto), s.changes)


# tree.sk:62
def asSliceOf__1(u):
    return as__(u.is_, SliceOf__1)


# program.sk:1026
def typeOf__7(p, s, unread__232, letters, auto):
    return slice___1(typeOf__2(p, s.of, letters, auto), s.changes)


# tree.sk:70
def asArrayOf__1(u):
    return as__(u.is_, ArrayOf__1)


# program.sk:1036
def typeOf__8(p, s, at, letters, auto):
    of = typeOf__2(p, s.of, letters, auto)
    count = value__1(nobody__1(p), s.count)
    if (n := copy__2(count.known)) is not None:
        if isNumeric__1(count.t):
            if (((not n.below) and (n.size != 0)) and (n.size < 2147483648)):
                return array__1(of, (n.size & 4294967295))
    raise Error__(error__3(at, b'an array is of a number the compiler knows'))


# tree.sk:78
def asTupleOf__1(u):
    return as__(u.is_, TupleOf__1)


# program.sk:1053
def typeOf__9(p, s, unread__233, letters, auto):
    of = Vec__1()
    for x in each__23(s.items):
        pushBack__1(of, typeOf__2(p, x, letters, auto))
    return compound__1(10, text__2(b''), all__11(of))


# tree.sk:86
def asFnOf__1(u):
    return as__(u.is_, FnOf__1)


# program.sk:1068
def typeOf__10(p, s, unread__234, letters, auto):
    while True:
        if (shape := copy__3(s.head.result)) is not None:
            gives__235 = typeOf__2(p, shape, letters, auto)
            break
        else:
            gives__235 = nothing__1()
            break
        break
    result = gives__235
    takes_ = Vec__1()
    for param in each__12(s.head.params):
        if (shape := copy__3(param.of)) is not None:
            pushBack__1(takes_, typeOf__2(p, shape, letters, auto))
    return function__4(result, all__11(takes_), s.head.throws_)


# program.sk:1088
def typeOf__11(p, s, at, letters, auto):
    name = s.name
    if begins__2(all__2(name), b'c.'):
        return typeNamed__1(p.names, name, at)
    if (t := get__4(letters, name)) is not None:
        return t
    if (new_ := auto) is not None:
        if (says__2(new_, name) or isLetter__1(p, name)):
            if (not says__2(new_, name)):
                pushBack__2(new_, name)
            return named__1(12, name)
    args = Vec__1()
    for x in each__23(s.args):
        pushBack__1(args, typeOf__2(p, x, letters, auto))
    if (t := get__14(G__.plain, name)) is not None:
        if (not (size__11(args) != 0)):
            return t
    if (record := get__15(p.records, name)) is not None:
        areAll__1(at, name, size__5(record.types), size__11(args))
        return compound__1(5, name, all__11(args))
    if (alias := get__5(p.aliases, name)) is not None:
        areAll__1(at, name, size__5(alias.types), size__11(args))
        return aliased__2(p, alias, all__11(args), at)
    raise Error__(error__5(at, b'no type is named %', name))


class Yield__1(Thing__):
    __slots__ = ('value',)
    things__ = {'value': 0}

    def __init__(self, value=None):
        self.value = Expr__1() if value is None else value

    def copy__(self):
        return Yield__1(self.value.copy__())

    def set__(self, x):
        self.value.set__(x.value)


class Lambda__1(Thing__):
    __slots__ = ('head', 'body',)
    things__ = {}

    def __init__(self, head=None, body=None):
        self.head = head
        self.body = body

    def copy__(self):
        return Lambda__1(self.head, self.body)

    def set__(self, x):
        self.head = x.head
        self.body = x.body


# program.sk:712
def madeWithGC__1(name):
    if is__2(name, b'resize'):
        return b'fn(*mut Array<T>, u32)'
    if is__2(name, b'all'):
        return b'fn(*Array<T>) -> []T or fn(*mut Array<T>) -> []mut T'
    if is__2(name, b'part'):
        return b'fn([]T, u32, u32) -> []T or fn([]mut T, u32, u32) -> []mut T'
    if is__2(name, b'copy'):
        return b'fn([]mut T, []T)'
    if is__2(name, b'bytesOf'):
        return b'fn(cstr) -> []u8'
    if is__2(name, b'any'):
        return b'fn(*mut T) -> Any'
    if is__2(name, b'as'):
        return b'fn(Any) -> ?*mut T'
    return None


# vec.sk:11
def all__36(v):
    return part__(array__(v.items.a), 0, v.count)


# types.sk:473
def unified__1(t, of, l):
    if (of.kind == 12):
        if (was := get__4(l, of.name)) is not None:
            return (was is t)
        put__11(l, of.name, t)
        return True
    if (t is of):
        return True
    if (((((((not (size__11(of.of) != 0)) or (t.kind != of.kind)) or (t.changes != of.changes)) or (t.throws_ != of.throws_)) or (t.count != of.count)) or (size__11(t.of) != size__11(of.of))) or (not same__2(t.name, of.name))):
        return False
    for i in range(size__11(t.of)):
        if (not unified__1(at__26(t.of, i).v, at__26(of.of, i).v, l)):
            return False
    return True


# types.sk:372
def listed__2(b, all_):
    for i in range(all_.n):
        if (i != 0):
            append__2(b, b', ')
        append__8(b, all_.a[all_.o + (n__ if (n__ := i) < all_.n else outside__(n__, all_.n))])


# types.sk:253
def iterated__1(t):
    if (((t.kind != 11) or t.throws_) or (size__11(t.of) != 2)):
        return None
    put = at__26(t.of, 1).v
    if (((((((to__1(t) is not nothing__1()) or (put.kind != 11)) or put.throws_) or (size__11(put.of) != 2)) or (to__1(put) is not boolean__1())) or isFnOfC__1(t)) or isFnOfC__1(put)):
        return None
    return at__26(put.of, 1).v


# types.sk:249
def isFnOfC__1(t):
    return ((t.kind == 11) and is__2(t.name, b'c.fn'))


# types.sk:229
def takes__3(t):
    return rest__5(all__17(t.of), 1)


# vec.sk:114
def at__45(v, i):
    return (s__236 := all__53(v)).a[s__236.o + (n__ if (n__ := i) < s__236.n else outside__(n__, s__236.n))]


# map.sk:102
def grow__22(m):
    count = max__1((n__ if (n__ := size__3(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__3(m.slots, count)
    for i in range(size__29(m.entries)):
        slot__8(m, at__45(m.entries, i).hash_, i)


# map.sk:112
def slot__8(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__36(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__36(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())


# vec.sk:67
def pushBack__30(v, item):
    if (v.count == room__31(v)):
        grow__40(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__237 = item.copy__()
    (s__238 := array__(v.items.a)).a[s__238.o + (n__ if (n__ := v.count) < s__238.n else outside__(n__, s__238.n))].set__(t__237)
    v.count = ((v.count + 1) & 4294967295)


# vec.sk:26
def room__15(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__23(v, count):
    while True:
        gives__239 = max__1(room__15(v), 4)
        break
        break
    room_ = gives__239
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, None)


# check.sk:622
def some__1(v):
    if ((v.t is nothing__1()) or (v.t.kind == 18)):
        raise Error__(error__3(v.at, b'this gives nothing'))
    return v


# check.sk:651
def fitted__1(k, v, t, widen):
    s = v.t
    if (s is t):
        return taken__1(k, v)
    if (asVMade__1(v.is_) is not None):
        return v
    if ((((t.kind == 7) and (s.kind != 7)) and (s.kind != 14)) and (s.kind != 16)):
        got_ = fitted__1(k, v, to__1(t), widen)
        got__240 = got_
        if got__240 is None:
            return None
        got = got__240
        return as___1(got, t)
    if (of := asVClosure__1(v.is_)) is not None:
        if (item := iterated__1(t)) is not None:
            got_ = fitted__1(k, of.puts.value, item, widen)
            got__241 = got_
            if got__241 is None:
                return None
            got = got__241
            of.puts.value = got
            made = copied__1(v)
            made.t = t
            return made
    if (s.kind == 13):
        if suits__1(v, t):
            return numbered__1(v, t)
        return None
    if (s.kind == 14):
        if (t.kind == 7):
            return asValue__4(VNull__1(), t, v.at)
        return None
    if (s.kind == 15):
        return listFitted__1(k, v, t, widen)
    if (of := asVUntyped__1(v.is_)) is not None:
        to_ = there__1(t)
        if isFnOfC__1(to_):
            raise Error__(error__3(v.at, b'C is given a function of a name'))
        if (isOpen__1(to_) or (not takes__4(k, v, of.of, to_, Letters__1()))):
            return None
        lasting__1(k, to_, v.at)
        got = lambda__1(k, v, of.of, takes__3(to_), to__1(to_), to_.throws_)
        if (asVLambda__1(got.is_) is not None):
            if (t is not to_):
                return as___1(got, t)
        made = copied__1(got)
        made.t = t
        return made
    if (of := asVNamed__1(v.is_)) is not None:
        return nameFitted__1(k, v, of.name, t)
    if (asVOfC__1(v.is_) is not None):
        if ((not (s.count != 0)) and (function__4(to__1(s), takes__3(s), False) is there__1(t))):
            made = copied__1(v)
            made.t = t
            return made
    if ((s.kind == 0) and (t.kind == 0)):
        if ((not widen) or (not widens__1(s, t))):
            return None
        if (n := copy__2(v.known)) is not None:
            return constant__1(n.copy__(), t, v.at)
        return with__1(asValue__5(VWiden__1(), t, v.at), v)
    if relaxed__1(s, t, Letters__1()):
        lost__1(k, v, t)
        return as___1(v, t)
    return None


# check.sk:844
def misfit__1(k, v, t):
    s = v.t
    if ((s.kind == 13) and (t.kind == 0)):
        return filled__2(b'% is no %', array__([said__4(leastOut__1(numbers__1(v), t)), said__5(t)]))
    if ((s.kind == 0) and (t.kind == 0)):
        return filled__2(b'this is a %, and a % is needed: say %(...)', array__([said__5(s), said__5(t), said__5(t)]))
    if ((s.kind == 7) and (t is to__1(s))):
        return filled__4(array__([b'this is a %, which may be none, and a % is needed: if x = ', b'..., or an else']), array__([said__5(s), said__5(t)]))
    if (of := asVUntyped__1(v.is_)) is not None:
        return filled__2(b'this is %, and a % is needed', array__([saidOf__2(k, of.of), said__5(t)]))
    return filled__2(b'this is %, and a % is needed', array__([article__1(t, s), said__5(t)]))


class VNull__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VNull__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


class VText__1(Thing__):
    __slots__ = ('bytes_',)
    things__ = {}

    def __init__(self, bytes_=None):
        self.bytes_ = bytes_

    def copy__(self):
        return VText__1(self.bytes_)

    def set__(self, x):
        self.bytes_ = x.bytes_


class VEmbed__1(Thing__):
    __slots__ = ('bytes_',)
    things__ = {}

    def __init__(self, bytes_=None):
        self.bytes_ = bytes_

    def copy__(self):
        return VEmbed__1(self.bytes_)

    def set__(self, x):
        self.bytes_ = x.bytes_


class VFunction__1(Thing__):
    __slots__ = ('of',)
    things__ = {}

    def __init__(self, of=None):
        self.of = of

    def copy__(self):
        return VFunction__1(self.of)

    def set__(self, x):
        self.of = x.of


class VOfC__1(Thing__):
    __slots__ = ('name', 'of',)
    things__ = {}

    def __init__(self, name=None, of=None):
        self.name = name
        self.of = of

    def copy__(self):
        return VOfC__1(self.name, self.of)

    def set__(self, x):
        self.name = x.name
        self.of = x.of


class VWhole__1(Thing__):
    __slots__ = ('which',)
    things__ = {'which': 0}

    def __init__(self, which=None):
        self.which = Vec__50() if which is None else which

    def copy__(self):
        return VWhole__1(self.which.copy__())

    def set__(self, x):
        self.which.set__(x.which)


class VList__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VList__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


class VMake__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VMake__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


class VAs__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VAs__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


# vec.sk:7
def size__36(v):
    return v.count


# vec.sk:113
def at__46(v, i):
    return item__(all__54(v), i)


# map.sk:75
def has__11(m, key):
    return (which__9(m, key) is not None)


# map.sk:57
def which__14(m, key):
    if (not (size__3(m.slots) != 0)):
        return None
    h = hash__4(key)
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__1(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__1(m.slots, at).v - 1) else over__())
        e = at__47(m.entries, i)
        if ((e.hash_ == h) and same__5(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


class Keyed__11(Thing__):
    __slots__ = ('key', 'value', 'hash_',)
    things__ = {}

    def __init__(self, key=None, value=False, hash_=0):
        self.key = key
        self.value = value
        self.hash_ = hash_

    def copy__(self):
        return Keyed__11(self.key, self.value, self.hash_)

    def set__(self, x):
        self.key = x.key
        self.value = x.value
        self.hash_ = x.hash_


# vec.sk:113
def at__47(v, i):
    return (s__242 := all__55(v)).a[s__242.o + (n__ if (n__ := i) < s__242.n else outside__(n__, s__242.n))]


# map.sk:94
def find__10(m, key):
    got__243 = which__14(m, key)
    if got__243 is None:
        return None
    i = got__243
    return Field__(at__56(m.entries, i), 'value')


# types.sk:46
def hash__4(t):
    return hash__5(t.id_)


# map.sk:123
def add__11(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__46(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__3(m.slots) * 3) <= 4294967295 else over__())):
        grow__41(m)
    slot__10(m, e.hash_, size__46(m.entries))
    pushBack__39(m.entries, e.copy__())


# map.sk:79
def get__9(m, key):
    got__244 = which__16(m, key)
    if got__244 is None:
        return None
    i = got__244
    return at__57(m.entries, i).value


# program.sk:1194
def record__1(p, name):
    if (record := get__15(p.records, name)) is not None:
        return record
    made = record__2(p.names, name)
    put__8(p.records, name, made)
    return made


# map.sk:131
def put__15(m, key, value):
    if (at := find__13(m, key)) is not None:
        at.v = value
    else:
        add__14(m, Keyed__12(key, value, hash__4(key)))


# program.sk:309
def get__10(f, name):
    got__245 = which__17(f, name)
    if got__245 is None:
        return None
    i = got__245
    return at__26(f.types, i).v


# map.sk:79
def get__11(m, key):
    got__246 = which__18(m, key)
    if got__246 is None:
        return None
    i = got__246
    return (at__58(m.entries, i).value,)


# map.sk:131
def put__16(m, key, value):
    if (at := find__14(m, key)) is not None:
        at.v = value
    else:
        add__15(m, Keyed__13(key, value, hash__4(key)))


# vec.sk:11
def all__37(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:11
def all__38(v):
    return part__(array__(v.items.a), 0, v.count)


# map.sk:94
def find__11(m, key):
    got__247 = which__8(m, key)
    if got__247 is None:
        return None
    i = got__247
    return Field__(at__59(m.entries, i), 'value')


# map.sk:123
def add__12(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__42(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__3(m.slots) * 3) <= 4294967295 else over__())):
        grow__42(m)
    slot__11(m, e.hash_, size__42(m.entries))
    pushBack__40(m.entries, e.copy__())


# program.sk:1627
def keptBy__1(p, of):
    if (known_ := get__16(p.keeps, of.name)) is not None:
        return known_
    letters = asLetters__1(of.types)
    kept = Letters__1()
    for name in each__3(of.types):
        said_ = False
        for i in range(size__6(of.fields)):
            said_ = (said_ or says__3(typeOf__1(p, at__3(of.fields, i), letters), name))
        if (not said_):
            put__11(kept, name, None)
    put__18(p.keeps, of.name, kept)
    return kept


# types.sk:404
def has__12(l, name):
    return (which__7(l, name) is not None)


# program.sk:1571
def keeperOf__1(p, t, of):
    name = t.name
    i = size__11(p.within)
    out__248 = False
    while True:
        while (i != 0):
            around = at__26(p.within, (n__ if 0 <= (n__ := i - 1) else over__())).v
            has_ = False
            for x in each__15(around.of):
                has_ = (has_ or (x is of))
            if (not has_):
                out__248 = True
                break
            name = around.name
            i = (n__ if 0 <= (n__ := i - 1) else over__())
        if out__248:
            break
        break
    return name


# program.sk:1440
def isOwner__1(p, t):
    if isAround__1(t):
        t__251 = t.of
        def make__249(x):
            return isOwner__1(p, x)
        return anyOf__1(t__251, make__249)
    if (t.kind != 5):
        return False
    if (known_ := get__7(p.owners, t)) is not None:
        return known_
    put__13(p.owners, t, False)
    t__252 = ((destroyOf__1(p, t) is not None) or (p.gc and is__2(t.name, b'Array')))
    if not t__252:
        t__255 = fieldsOf__1(p, t).types
        def make__253(x):
            return isOwner__1(p, x)
        t__252 = anyOf__1(t__255, make__253)
    is_ = t__252
    put__13(p.owners, t, is_)
    return is_


# program.sk:1500
def isBehind__1(name):
    return (is__2(name, b'Ref') or is__2(name, b'CPtr'))


# types.sk:155
def one__1(kind, of, changes):
    t = Type__1(kind=kind, name=text__2(b''), changes=changes)
    pushBack__1(t.of, of)
    return theOne__1(t)


# vec.sk:26
def room__16(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__24(v, count):
    while True:
        gives__256 = max__1(room__16(v), 4)
        break
        break
    room_ = gives__256
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, None)


# vec.sk:18
def all__39(v):
    return part__(array__(v.items.a), 0, v.count)


# check.sk:199
def depth__2(k):
    return size__37(k.scopes)


# check.sk:202
def variable__1(name, t, at, depth_):
    return Var__1(name=name, t=t, at=at, depth=depth_)


# check.sk:186
def find__12(k, name):
    i = size__37(k.scopes)
    while (i != 0):
        i = (n__ if 0 <= (n__ := i - 1) else over__())
        for x in each__21(at__60(k.scopes, i).v.of):
            if same__2(x.name, name):
                return x
    return None


# check.sk:280
def labelOf__1(k, name):
    i = size__47(k.labels)
    while (i != 0):
        i = (n__ if 0 <= (n__ := i - 1) else over__())
        if same__2(at__61(k.labels, i).name, name):
            return at__61(k.labels, i).label
    return None


# vec.sk:7
def size__37(v):
    return v.count


# vec.sk:114
def at__48(v, i):
    return item__(all__56(v), i)


class Vec__47(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__47(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# tree.sk:743
def asAssign__1(u):
    return as__(u.is_, Assign__1)


class Assign__1(Thing__):
    __slots__ = ('op', 'to', 'value',)
    things__ = {'to': 0, 'value': 0}

    def __init__(self, op=None, to=None, value=None):
        self.op = op
        self.to = Expr__1() if to is None else to
        self.value = Expr__1() if value is None else value

    def copy__(self):
        return Assign__1(self.op, self.to.copy__(), self.value.copy__())

    def set__(self, x):
        self.op = x.op
        self.to.set__(x.to)
        self.value.set__(x.value)


class Field__1(Thing__):
    __slots__ = ('of', 'name',)
    things__ = {'of': 0}

    def __init__(self, of=None, name=None):
        self.of = Expr__1() if of is None else of
        self.name = name

    def copy__(self):
        return Field__1(self.of.copy__(), self.name)

    def set__(self, x):
        self.of.set__(x.of)
        self.name = x.name


# walk.sk:190
def mentions__1(of, name):
    t__259 = of
    def make__257(s, e):
        return isMention__1(s, e, name)
    return walk__2(t__259, make__257)


# vec.sk:140
def only__1(v, right):
    count = 0
    for i in range(size__5(v)):
        if right(at__11(v, i)):
            at__11(v, count).v = at__11(v, i).v
            count = (n__ if (n__ := count + 1) <= 4294967295 else over__())
    cut__2(v, count)


# walk.sk:186
def mentions__2(of, name):
    t__262 = of
    def make__260(s, e):
        return isMention__1(s, e, name)
    return walk__3(t__262, make__260)


# vec.sk:26
def room__17(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__25(v, count):
    while True:
        gives__263 = max__1(room__17(v), 4)
        break
        break
    room_ = gives__263
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, None)


# check.sk:243
def enter__1(k):
    pushBack__15(k.scopes, Scope__1())


# steps.sk:110
def pass__1(k, step_, to_):
    unread = Vec__35()
    t__266 = step_
    def make__264(s, e):
        if (of := e) is not None:
            if (name := asName__1(of)) is not None:
                if (x := find__12(k, name.name)) is not None:
                    if (not x.read):
                        pushBack__17(unread, x)
                    x.read = True
        if (of := s) is not None:
            if (left := asBreak__1(of)) is not None:
                if (label := labelOf__1(k, left.name)) is not None:
                    label.passed = True
        return 0
    walk__3(t__266, make__264)
    at = step_.at
    for x in each__21(unread):
        if ((not x.param) and (not isOwner__1(k.p, x.t))):
            pushBack__31(to_, asAct__1(DoSay__1(value=asValue__6(VLocal__1(of=x), x.t, at)), at))


# tree.sk:891
def step___1(k, s, at):
    if (x := asIf__1(s)) is not None:
        return step___2(k, x, at)
    if (x := asFor__1(s)) is not None:
        return step___3(k, x, at)
    if (x := asLoop__1(s)) is not None:
        return step___4(k, x, at)
    if (x := asStepping__1(s)) is not None:
        return step___5(k, x, at)
    if (x := asBlock__1(s)) is not None:
        return step___6(k, x, at)
    if (x := asBreak__1(s)) is not None:
        return step___7(k, x, at)
    if (x := asYield__1(s)) is not None:
        return step___8(k, x, at)
    if (x := asReturn__1(s)) is not None:
        return step___9(k, x, at)
    if (x := asTail__1(s)) is not None:
        return step___10(k, x, at)
    if (x := asThrow__1(s)) is not None:
        return step___11(k, x, at)
    if (x := asLocal__1(s)) is not None:
        return step___12(k, x, at)
    if (x := asNames__1(s)) is not None:
        return step___13(k, x, at)
    if (x := asAssign__1(s)) is not None:
        return step___14(k, x, at)
    if (x := asSay__1(s)) is not None:
        return step___15(k, x, at)
    if (x := asOtherwise__1(s)) is not None:
        return step___16(k, x, at)
    if (x := asPut__1(s)) is not None:
        return step___17(k, x, at)
    fatal__1(b'sk: a Step of none')


class Done__1(Thing__):
    __slots__ = ('act', 'leaves',)
    things__ = {'act': 0}

    def __init__(self, act=None, leaves=False):
        self.act = Act__1() if act is None else act
        self.leaves = leaves

    def copy__(self):
        return Done__1(self.act.copy__(), self.leaves)

    def set__(self, x):
        self.act.set__(x.act)
        self.leaves = x.leaves


# vec.sk:67
def pushBack__31(v, item):
    if (v.count == room__32(v)):
        grow__43(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__267 = item.copy__()
    (s__268 := array__(v.items.a)).a[s__268.o + (n__ if (n__ := v.count) < s__268.n else outside__(n__, s__268.n))].set__(t__267)
    v.count = ((v.count + 1) & 4294967295)


# steps.sk:74
def isWhen__1(s):
    if (of := asIf__1(s)) is not None:
        return is__2(of.word, b'when')
    return False


# check.sk:246
def leave__2(k):
    got__269 = pop__4(k.scopes)
    if got__269 is None:
        return
    scope = got__269
    for x in each__21(scope.of):
        if ((not x.read) and (not x.param)):
            raise Error__(error__5(x.at, b'% is never read', x.name))


# vec.sk:7
def size__38(v):
    return v.count


# vec.sk:113
def at__49(v, i):
    return item__(all__57(v), i)


class Lasting__1(Thing__):
    __slots__ = ('held', 'depth', 'at', 'what', 't', 'within',)
    things__ = {'within': 0}

    def __init__(self, held=None, depth=0, at=None, what=None, t=None, within=None):
        self.held = held
        self.depth = depth
        self.at = at
        self.what = what
        self.t = t
        self.within = Vec__35() if within is None else within

    def copy__(self):
        return Lasting__1(self.held, self.depth, self.at, self.what, self.t, self.within.copy__())

    def set__(self, x):
        self.held = x.held
        self.depth = x.depth
        self.at = x.at
        self.what = x.what
        self.t = x.t
        self.within.set__(x.within)


# program.sk:1323
def isFunctional__1(p, t):
    if (t.kind == 11):
        return True
    if isAround__1(t):
        t__272 = t.of
        def make__270(x):
            return isFunctional__1(p, x)
        return anyOf__1(t__272, make__270)
    if (t.kind != 5):
        return False
    if (known_ := get__7(p.calls, t)) is not None:
        return known_
    put__13(p.calls, t, False)
    t__275 = fieldsOf__1(p, t).types
    def make__273(x):
        return isFunctional__1(p, x)
    is_ = anyOf__1(t__275, make__273)
    put__13(p.calls, t, is_)
    return is_


# program.sk:59
def add__13(to_, of):
    if (all_ := of) is not None:
        for h in each__24(all_.of):
            if (not contains__1(to_, h.copy__())):
                pushBack__32(to_, h.copy__())


# vec.sk:7
def size__39(v):
    return v.count


# vec.sk:86
def pop__3(v):
    if (not (v.count != 0)):
        return None
    v.count = (n__ if 0 <= (n__ := v.count - 1) else over__())
    return (s__276 := array__(v.items.a)).a[s__276.o + (n__ if (n__ := v.count) < s__276.n else outside__(n__, s__276.n))].copy__()


class Hold__1(Thing__):
    __slots__ = ('how', 'of',)
    things__ = {}

    def __init__(self, how=0, of=None):
        self.how = how
        self.of = of

    def copy__(self):
        return Hold__1(self.how, self.of)

    def set__(self, x):
        self.how = x.how
        self.of = x.of


# program.sk:65
def contains__1(all_, h):
    for x in each__24(all_):
        if ((x.how == h.how) and (x.of is h.of)):
            return True
    return False


# vec.sk:67
def pushBack__32(v, item):
    if (v.count == room__33(v)):
        grow__44(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__277 = item.copy__()
    (s__278 := array__(v.items.a)).a[s__278.o + (n__ if (n__ := v.count) < s__278.n else outside__(n__, s__278.n))].set__(t__277)
    v.count = ((v.count + 1) & 4294967295)


# vec.sk:67
def pushBack__33(v, item):
    if (v.count == room__34(v)):
        grow__45(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__279 = item.copy__()
    (s__280 := array__(v.items.a)).a[s__280.o + (n__ if (n__ := v.count) < s__280.n else outside__(n__, s__280.n))].set__(t__279)
    v.count = ((v.count + 1) & 4294967295)


# check.sk:425
def turn__1(k, by, at, what, t):
    pushBack__33(k.p.late, Late__1(t, by, k.of, at, filled__2(b'%: it may be to what % has for this turn of the for', array__([what, by.fn_.name]))))


# vec.sk:18
def all__40(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:98
def append__12(v, items):
    count = (n__ if (n__ := v.count + items.n) <= 4294967295 else over__())
    if (count > room__33(v)):
        grow__44(v, count)
    copyThings__(part__(array__(v.items.a), v.count, items.n), items, Hold__1.copy__, 0)
    v.count = count


# check.sk:451
def isTrusted__1(k, x):
    got__281 = k.of
    if got__281 is None:
        return False
    of = got__281
    f = of.fn_
    if (x.maker is not None):
        return False
    for i in range(size__11(f.params)):
        if (name := at__31(f.names, i).v) is not None:
            if same__2(name.text, x.name):
                for letter in lettersOf__1(at__4(f.params, i).v):
                    for t in each__15(f.params):
                        if mayChange__1(t, letter):
                            return True
    return False


# check.sk:415
def isWithin__1(x, of):
    if (maker := of.maker) is not None:
        for y in each__21(x.within):
            if (y is maker):
                return True
    return False


# vec.sk:7
def size__40(v):
    return v.count


# vec.sk:113
def at__50(v, i):
    return (s__282 := all__58(v)).a[s__282.o + (n__ if (n__ := i) < s__282.n else outside__(n__, s__282.n))]


class Ending__1(Thing__):
    __slots__ = ('t', 'held', 'at',)
    things__ = {}

    def __init__(self, t=None, held=None, at=None):
        self.t = t
        self.held = held
        self.at = at

    def copy__(self):
        return Ending__1(self.t, self.held, self.at)

    def set__(self, x):
        self.t = x.t
        self.held = x.held
        self.at = x.at


# vec.sk:7
def size__41(v):
    return v.count


# vec.sk:113
def at__51(v, i):
    return (s__283 := all__59(v)).a[s__283.o + (n__ if (n__ := i) < s__283.n else outside__(n__, s__283.n))]


# vec.sk:7
def size__42(v):
    return v.count


# vec.sk:11
def all__41(v):
    return part__(array__(v.items.a), 0, v.count)


# map.sk:35
def same__5(a, b):
    return (a is b)


class Vec__48(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__48(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# map.sk:79
def get__12(m, key):
    got__284 = which__4(m, key)
    if got__284 is None:
        return None
    i = got__284
    return at__39(m.entries, i).value


# vec.sk:26
def room__18(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__26(v, count):
    while True:
        gives__285 = max__1(room__18(v), 4)
        break
        break
    room_ = gives__285
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Todo__1(), Todo__1.copy__)


# vec.sk:7
def size__43(v):
    return v.count


# vec.sk:113
def at__52(v, i):
    return item__(all__60(v), i)


# vec.sk:26
def room__19(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__27(v, count):
    while True:
        gives__286 = max__1(room__19(v), 4)
        break
        break
    room_ = gives__286
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, None)


# map.sk:79
def get__13(m, key):
    got__287 = which__19(m, key)
    if got__287 is None:
        return None
    i = got__287
    return at__62(m.entries, i).value


# go.sk:135
def typeAs__1(g, t):
    kind = t.kind
    if (kind == 0):
        return filled__2((b'int%' if isSigned__1(t) else b'uint%'), array__([said__4(num__2(t.count))]))
    if (kind == 1):
        return filled__1(b'float%', rest__2(all__2(t.name), 1))
    if (kind == 2):
        return text__2(b'bool')
    if (kind == 4):
        return text__2(b'string')
    if ((kind == 3) or (kind == 18)):
        return text__2(b'')
    if (kind == 6):
        if (to__1(t) is nothing__1()):
            return text__2(b'unsafe.Pointer')
        return filled__2(b'*%', array__([goType__1(g, to__1(t))]))
    if (kind == 7):
        of = goType__1(g, to__1(t))
        return (of if isNil__1(t) else filled__2(b'maybe__[%]', array__([of])))
    if (kind == 8):
        return filled__2(b'[]%', array__([goType__1(g, to__1(t))]))
    if (kind == 9):
        return filled__2(b'[%]%', array__([said__4(num__2(t.count)), goType__1(g, to__1(t))]))
    if (kind == 10):
        b = Vec__5()
        append__2(b, b'struct{')
        for i in range(size__11(t.of)):
            append__2(b, (b'a' if (i == 0) else b'; a'))
            append__6(b, i)
            append__2(b, b' ')
            append__5(b, goType__1(g, at__26(t.of, i).v))
        append__2(b, b'}')
        return text__1(all__1(b))
    if (kind == 11):
        b = Vec__5()
        append__2(b, b'func(')
        takes_ = takes__3(t)
        for i in range(takes_.n):
            append__2(b, (b'' if (i == 0) else b', '))
            append__5(b, goType__1(g, takes_.a[takes_.o + (n__ if (n__ := i) < takes_.n else outside__(n__, takes_.n))]))
        append__2(b, b') ')
        append__5(b, goType__1(g, to__1(t)))
        return text__1(trimmed__1(all__2(text__1(all__1(b)))))
    if (kind == 5):
        return structAs__1(g, t)
    fatal__1(b'shiton: a type Go is not to come to')


# map.sk:131
def put__17(m, key, value):
    if (at := find__15(m, key)) is not None:
        at.v = value
    else:
        add__16(m, Keyed__14(key, value, hash__4(key)))


# go.sk:1255
def steps__2(g, all_):
    for i in range(all_.n):
        around = Vec__35()
        swap__(around, g.fresh, 0)
        g.at = all_.a[all_.o + (n__ if (n__ := i) < all_.n else outside__(n__, all_.n))].at
        does__2(g, all_.a[all_.o + (n__ if (n__ := i) < all_.n else outside__(n__, all_.n))])
        swap__(around, g.fresh, 0)
        for x in each__21(around):
            if ends__3(g.p, x.t):
                ending__1(g, all__24(around), rest__4(all_, (n__ if (n__ := i + 1) <= 4294967295 else over__())))
                return


# core.sk:82
def min__1(a, b):
    return (b if (b < a) else a)


class Vec__49(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__49(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# vec.sk:26
def room__20(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__28(v, count):
    while True:
        gives__288 = max__1(room__20(v), 4)
        break
        break
    room_ = gives__288
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: PyTodo__1(), PyTodo__1.copy__)


# typed.sk:1335
def box__2(o, s):
    if (x := asDoIf__1(s)) is not None:
        box__3(o, x)
        return
    if (x := asDoFor__1(s)) is not None:
        box__4(o, x)
        return
    if (x := asDoEach__1(s)) is not None:
        box__5(o, x)
        return
    if (x := asDoLoop__1(s)) is not None:
        box__6(o, x)
        return
    if (x := asDoStep__1(s)) is not None:
        box__7(o, x)
        return
    if (x := asDoBlock__1(s)) is not None:
        box__8(o, x)
        return
    if (x := asDoBreak__1(s)) is not None:
        box__9(o, x)
        return
    if (x := asDoYield__1(s)) is not None:
        box__10(o, x)
        return
    if (x := asDoReturn__1(s)) is not None:
        box__11(o, x)
        return
    if (x := asDoTail__1(s)) is not None:
        box__12(o, x)
        return
    if (x := asDoThrow__1(s)) is not None:
        box__13(o, x)
        return
    if (x := asDoLocal__1(s)) is not None:
        box__14(o, x)
        return
    if (x := asDoNames__1(s)) is not None:
        box__15(o, x)
        return
    if (x := asDoAssign__1(s)) is not None:
        box__16(o, x)
        return
    if (x := asDoChange__1(s)) is not None:
        box__17(o, x)
        return
    if (x := asDoSay__1(s)) is not None:
        box__18(o, x)
        return
    if (x := asDoOtherwise__1(s)) is not None:
        box__19(o, x)
        return
    fatal__1(b'sk: a Act of none')


# python.sk:1322
def target__1(y, x):
    if (not is__2(x.name, b'_')):
        return own__2(y, x.name)
    name = named__4(y, b'unread')
    x.called = name
    return name


# python.sk:133
def named__4(y, name):
    y.count = (n__ if (n__ := y.count + 1) <= 4294967295 else over__())
    return filled__2(b'%__%', array__([text__2(name), said__4(num__2(y.count))]))


# python.sk:1332
def boxes__1(y, x):
    x.home = y.frame
    if x.boxed:
        name = own__2(y, x.name)
        say__5(y, b'% = Box__(%)', array__([name, name]))


class Act__1(Thing__):
    __slots__ = ('is_', 'at',)
    things__ = {}

    def __init__(self, is_=None, at=None):
        self.is_ = is_
        self.at = at

    def copy__(self):
        return Act__1(self.is_, self.at)

    def set__(self, x):
        self.is_ = x.is_
        self.at = x.at


# typed.sk:1191
def does__1(o, s):
    if (x := asDoIf__1(s)) is not None:
        does__3(o, x)
        return
    if (x := asDoFor__1(s)) is not None:
        does__4(o, x)
        return
    if (x := asDoEach__1(s)) is not None:
        does__5(o, x)
        return
    if (x := asDoLoop__1(s)) is not None:
        does__6(o, x)
        return
    if (x := asDoStep__1(s)) is not None:
        does__7(o, x)
        return
    if (x := asDoBlock__1(s)) is not None:
        does__8(o, x)
        return
    if (x := asDoBreak__1(s)) is not None:
        does__9(o, x)
        return
    if (x := asDoYield__1(s)) is not None:
        does__10(o, x)
        return
    if (x := asDoReturn__1(s)) is not None:
        does__11(o, x)
        return
    if (x := asDoTail__1(s)) is not None:
        does__12(o, x)
        return
    if (x := asDoThrow__1(s)) is not None:
        does__13(o, x)
        return
    if (x := asDoLocal__1(s)) is not None:
        does__14(o, x)
        return
    if (x := asDoNames__1(s)) is not None:
        does__15(o, x)
        return
    if (x := asDoAssign__1(s)) is not None:
        does__16(o, x)
        return
    if (x := asDoChange__1(s)) is not None:
        does__17(o, x)
        return
    if (x := asDoSay__1(s)) is not None:
        does__18(o, x)
        return
    if (x := asDoOtherwise__1(s)) is not None:
        does__19(o, x)
        return
    fatal__1(b'sk: a Act of none')


# core.sk:135
def rest__4(s, off):
    return part__(s, off, (n__ if 0 <= (n__ := s.n - off) else over__()))


# python.sk:1373
def ending__2(y, vars_, all_):
    ends_ = Vec__2()
    for x in each__25(vars_):
        if ends__3(y.p, x.t):
            pushBack__2(ends_, ended__1(y, x.t, local__2(y, x, False)))
    if (not (size__5(ends_) != 0)):
        steps__1(y, all_)
        return
    say__7(y, b'try:')
    y.deep = (n__ if (n__ := y.deep + 1) <= 4294967295 else over__())
    before = size__5(y.lines)
    steps__1(y, all_)
    if (size__5(y.lines) == before):
        say__7(y, b'pass')
    y.deep = (n__ if 0 <= (n__ := y.deep - 1) else over__())
    say__7(y, b'finally:')
    i = size__5(ends_)
    while (i != 0):
        i = (n__ if 0 <= (n__ := i - 1) else over__())
        say__6(y, b'    %', at__11(ends_, i).v)


# python.sk:182
def isByte__1(t):
    return (t is int__1(4))


# python.sk:186
def class__1(y, t):
    if is__2(t.name, b'Array'):
        return text__2(b'Array__')
    if (layout__1(y.p, t) is not None):
        got__289 = y.at
        if got__289 is None:
            fatal__1(b"shiton: a struct of C's, nowhere")
        at = got__289
        raise Error__(noPython__1(at, b"has no %, a struct of C's", array__([said__5(t)])))
    if (known_ := get__13(y.classes, t)) is not None:
        return known_
    name = once__2(y, t.name)
    put__17(y.classes, t, name)
    pushBack__19(y.todo, PyTodo__1(name, t, None, None, None))
    return name


# python.sk:255
def copier__1(y, t):
    if (t.kind == 5):
        return filled__2(b'%.copy__', array__([class__1(y, t)]))
    if ((t.kind == 9) and (not hasThings__1(to__1(t)))):
        return text__2(b'all__')
    if (known_ := get__13(y.copiers, t)) is not None:
        return known_
    name = once__2(y, text__2(b'copy'))
    put__17(y.copiers, t, name)
    pushBack__19(y.todo, PyTodo__1(name, None, t, None, None))
    return name


# python.sk:275
def ender__2(y, t):
    if (known_ := get__13(y.enders, t)) is not None:
        return known_
    name = once__2(y, text__2(b'end'))
    put__17(y.enders, t, name)
    pushBack__19(y.todo, PyTodo__1(name, None, None, t, None))
    return name


# vec.sk:18
def all__42(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__21(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__29(v, count):
    while True:
        gives__290 = max__1(room__21(v), 4)
        break
        break
    room_ = gives__290
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Keyed__6(), Keyed__6.copy__)


# vec.sk:11
def all__43(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:18
def all__44(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:114
def at__53(v, i):
    return (s__291 := all__61(v)).a[s__291.o + (n__ if (n__ := i) < s__291.n else outside__(n__, s__291.n))]


# map.sk:102
def grow__30(m):
    count = max__1((n__ if (n__ := size__3(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__3(m.slots, count)
    for i in range(size__8(m.entries)):
        slot__9(m, at__53(m.entries, i).hash_, i)


# map.sk:112
def slot__9(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__36(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__36(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())


# vec.sk:67
def pushBack__34(v, item):
    if (v.count == room__35(v)):
        grow__46(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__292 = item.copy__()
    (s__293 := array__(v.items.a)).a[s__293.o + (n__ if (n__ := v.count) < s__293.n else outside__(n__, s__293.n))].set__(t__292)
    v.count = ((v.count + 1) & 4294967295)


# vec.sk:18
def all__45(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__22(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__31(v, count):
    while True:
        gives__294 = max__1(room__22(v), 4)
        break
        break
    room_ = gives__294
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Keyed__7(), Keyed__7.copy__)


# vec.sk:11
def all__46(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:11
def all__47(v):
    return part__(array__(v.items.a), 0, v.count)


# map.sk:57
def which__15(m, key):
    if (not (size__3(m.slots) != 0)):
        return None
    h = hash__3(key)
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__1(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__1(m.slots, at).v - 1) else over__())
        e = at__39(m.entries, i)
        if ((e.hash_ == h) and same__4(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


# vec.sk:26
def room__23(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__32(v, count):
    while True:
        gives__295 = max__1(room__23(v), 4)
        break
        break
    room_ = gives__295
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Comment__1(), Comment__1.copy__)


# parse.sk:771
def giving__1(p, at):
    while True:
        if (sees__1(p, b':') or isHeader__1(now__1(p))):
            gives__296 = text__2(b'')
            break
        else:
            gives__296 = name__1(p).text
            break
        break
    name = gives__296
    return asExpr__7(Giving__1(word=at, name=name, body=within__1(p, name, True)), at)


# parse.sk:432
def primary__1(p):
    at = now__1(p)
    if ((((((at.kind == 2) or (at.kind == 4)) or (at.kind == 3)) or says__1(at, b'true')) or says__1(at, b'false')) or says__1(at, b'null')):
        p.i = (n__ if (n__ := p.i + 1) <= 4294967295 else over__())
        return asExpr__8(Literal__1(text=at.text), at)
    if takes__2(p, b'sizeof'):
        need__1(p, b'(')
        of = shape__1(p)
        need__1(p, b')')
        return asExpr__9(SizeOf__1(of=of.copy__()), at)
    if takes__2(p, b'new'):
        made = New__1(of=shape__1(p), args=None, parts=None)
        if sees__1(p, b'('):
            made.args = args__1(p)
        return asExpr__3(made, at)
    if takes__2(p, b'('):
        first = argument__1(p)
        if sees__1(p, b'for'):
            gathered = gathered__1(p, first.copy__())
            need__1(p, b')')
            return gathered.copy__()
        if takes__2(p, b')'):
            return asExpr__10(Within__1(of=first.copy__()), at)
        several = Several__1()
        pushBack__37(several.items, first.copy__())
        while takes__2(p, b','):
            pushBack__37(several.items, argument__1(p))
        need__1(p, b')')
        return asExpr__11(several, at)
    if takes__2(p, b'['):
        list_ = Listed__1()
        while (not takes__2(p, b']')):
            pushBack__37(list_.items, argument__1(p))
            if sees__1(p, b'for'):
                raise Error__(error__1(now__1(p), b'[a, b] is an array of so many: what comes of a for %', b'is made a list of by its type, Vec(x for x in y)'))
            if (not sees__1(p, b']')):
                need__1(p, b',')
        return asExpr__12(list_, at)
    if sees__1(p, b'c'):
        return asExpr__13(Name__1(name=ofC__1(p)), at)
    if sees__1(p, b'sk'):
        return asExpr__13(Name__1(name=flag__1(p)), at)
    if sees__1(p, b'{'):
        raise Error__(error__3(at, b'a value has no braces: T(a, b), or T: and its fields under it'))
    return asExpr__13(Name__1(name=name__1(p).text), at)


# parse.sk:548
def postfix__1(p, first):
    left = first.copy__()
    while True:
        at = now__1(p)
        if takes__2(p, b'.'):
            name = member__1(p)
            types = Vec__34()
            if (explicit__1(p, types) or sees__1(p, b'(')):
                left.set__(called__2(p, left.copy__(), name.text, types, name))
            else:
                left.set__(asExpr__14(Field__1(of=left.copy__(), name=name.text), name))
        elif takes__2(p, b'['):
            index = expression__1(p)
            need__1(p, b']')
            left.set__(asExpr__15(Index__1(of=left.copy__(), index=index.copy__()), at))
        elif (name := asName__1(left)) is not None:
            types = Vec__34()
            if ((not explicit__1(p, types)) and (not sees__1(p, b'('))):
                return left.copy__()
            left.set__(called__2(p, None, name.name, types, left.at))
        else:
            return left.copy__()


# vec.sk:26
def room__24(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__33(v, count):
    while True:
        gives__297 = max__1(room__24(v), 4)
        break
        break
    room_ = gives__297
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Param__1(), Param__1.copy__)


# parse.sk:926
def statement__1(p, chained):
    at = now__1(p)
    if (takes__2(p, b'if') or takes__2(p, b'when')):
        return condition__1(p, at, chained)
    if takes__2(p, b'for'):
        body = Body__1()
        head_ = through__1(p, body)
        fill__1(p, body, False, False)
        return head_.copy__()
    if (takes__2(p, b'while') or takes__2(p, b'until')):
        test = expression__1(p)
        loop_ = Loop__1(word=at.text, test=test.copy__(), body=under__1(p, False, False), close=None)
        return asStep__1(loop_, at, at)
    if takes__2(p, b'loop'):
        body = under__1(p, True, False)
        return asStep__1(Loop__1(word=at.text, test=None, body=body, close=None), at, at)
    if takes__2(p, b'do'):
        body = under__1(p, True, False)
        close = need__1(p, b'while')
        test = expression__1(p)
        ends__2(p)
        return asStep__1(Loop__1(word=at.text, test=test.copy__(), body=body, close=close), at, at)
    if takes__2(p, b'step'):
        steps = stepping__1(p)
        body = under__1(p, False, False)
        return asStep__2(Stepping__1(steps=taken__(steps, Vec__46(), 0), body=body), at, at)
    if takes__2(p, b'block'):
        name = name__1(p).text
        return asStep__3(Block__1(name=name, body=within__1(p, name, False)), at, at)
    if takes__2(p, b'break'):
        return leaving__1(p, at)
    if takes__2(p, b'yield'):
        return otherwise__1(p, asStep__4(Yield__1(value=apart__2(p, at)), at, at), True)
    if takes__2(p, b'return'):
        of = None
        if (not over__1(p)):
            of = apart__2(p, at)
        return otherwise__1(p, asStep__5(Return__1(value=copy__1(of)), at, at), (of is not None))
    if takes__2(p, b'tail'):
        of = expression__1(p)
        ends__2(p)
        if (not (asCall__1(of) is not None)):
            raise Error__(error__3(at, b'tail is of a call'))
        return asStep__6(Tail__1(value=of.copy__()), at, at)
    if takes__2(p, b'throw'):
        return otherwise__1(p, asStep__7(Throw__1(value=apart__2(p, at)), at, at), True)
    if (((at.kind == 1) and says__1(ahead__1(p, 1), b':')) and (ahead__1(p, 2).kind != 10)):
        name = name__1(p)
        need__1(p, b':')
        of = shape__1(p)
        value = None
        if takes__2(p, b'='):
            value = value__3(p)
        return otherwise__1(p, asStep__8(Local__1(name=name, of=of.copy__(), value=copy__1(value)), name, at), (value is not None))
    left = given__4(p, expression__1(p))
    if (sees__1(p, b',') and (not (p.inside != 0))):
        return names__1(p, left.copy__(), at)
    op = now__1(p)
    if (ended__2(p) or (not isAssign__1(op))):
        return otherwise__1(p, asStep__9(Say__1(value=left.copy__()), at, at), True)
    p.i = (n__ if (n__ := p.i + 1) <= 4294967295 else over__())
    while True:
        if is__2(op.text, b'='):
            gives__298 = value__3(p)
            break
        else:
            gives__298 = expression__2(p, 1, True)
            break
        break
    of = gives__298
    return otherwise__1(p, asStep__10(Assign__1(op=op.text, to=left.copy__(), value=of.copy__()), op, at), True)


# vec.sk:67
def pushBack__35(v, item):
    if (v.count == room__36(v)):
        grow__47(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__299 = item.copy__()
    (s__300 := array__(v.items.a)).a[s__300.o + (n__ if (n__ := v.count) < s__300.n else outside__(n__, s__300.n))].set__(t__299)
    v.count = ((v.count + 1) & 4294967295)


# parse.sk:845
def isHeader__1(t):
    if ((t.kind != 1) or (not t.word)):
        return False
    for word in split__1(bytesOf__(G__.headers), 32):
        if same__4(t.text, word):
            return True
    return ((is__2(t.text, b'return') or is__2(t.text, b'yield')) or is__2(t.text, b'tail'))


# vec.sk:26
def room__25(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__34(v, count):
    while True:
        gives__301 = max__1(room__25(v), 4)
        break
        break
    room_ = gives__301
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Slot__1(), Slot__1.copy__)


# vec.sk:26
def room__26(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__35(v, count):
    while True:
        gives__302 = max__1(room__26(v), 4)
        break
        break
    room_ = gives__302
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Shape__1(), Shape__1.copy__)


# vec.sk:18
def all__48(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:114
def at__54(v, i):
    return item__(all__62(v), i)


# vec.sk:7
def size__44(v):
    return v.count


# tree.sk:318
def asExpr__5(is_, at):
    return Expr__1(is_, at)


class Parts__1(Thing__):
    __slots__ = ('of',)
    things__ = {'of': 0}

    def __init__(self, of=None):
        self.of = Vec__51() if of is None else of

    def copy__(self):
        return Parts__1(self.of.copy__())

    def set__(self, x):
        self.of.set__(x.of)


class Part__1(Thing__):
    __slots__ = ('first', 'name', 'index', 'value',)
    things__ = {'value': 0}

    def __init__(self, first=None, name=None, index=None, value=None):
        self.first = first
        self.name = name
        self.index = index
        self.value = Expr__1() if value is None else value

    def copy__(self):
        return Part__1(self.first, self.name, copy__1(self.index), self.value.copy__())

    def set__(self, x):
        self.first = x.first
        self.name = x.name
        self.index = x.index
        self.value.set__(x.value)


# vec.sk:67
def pushBack__36(v, item):
    if (v.count == room__37(v)):
        grow__48(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__303 = item.copy__()
    (s__304 := array__(v.items.a)).a[s__304.o + (n__ if (n__ := v.count) < s__304.n else outside__(n__, s__304.n))].set__(t__303)
    v.count = ((v.count + 1) & 4294967295)


class Args__1(Thing__):
    __slots__ = ('of', 'under', 'chains',)
    things__ = {'of': 0}

    def __init__(self, of=None, under=0, chains=False):
        self.of = Vec__52() if of is None else of
        self.under = under
        self.chains = chains

    def copy__(self):
        return Args__1(self.of.copy__(), self.under, self.chains)

    def set__(self, x):
        self.of.set__(x.of)
        self.under = x.under
        self.chains = x.chains


class Call__1(Thing__):
    __slots__ = ('on', 'name', 'types', 'args',)
    things__ = {'types': 0}

    def __init__(self, on=None, name=None, types=None, args=None):
        self.on = on
        self.name = name
        self.types = Vec__34() if types is None else types
        self.args = args

    def copy__(self):
        return Call__1(copy__1(self.on), self.name, self.types.copy__(), self.args)

    def set__(self, x):
        self.on = x.on
        self.name = x.name
        self.types.set__(x.types)
        self.args = x.args


# tree.sk:310
def asExpr__6(is_, at):
    return Expr__1(is_, at)


# vec.sk:7
def size__45(v):
    return v.count


# vec.sk:67
def pushBack__37(v, item):
    if (v.count == room__38(v)):
        grow__49(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__305 = item.copy__()
    (s__306 := array__(v.items.a)).a[s__306.o + (n__ if (n__ := v.count) < s__306.n else outside__(n__, s__306.n))].set__(t__305)
    v.count = ((v.count + 1) & 4294967295)


# vec.sk:18
def all__49(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__27(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__36(v, count):
    while True:
        gives__307 = max__1(room__27(v), 4)
        break
        break
    room_ = gives__307
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Keyed__8(), Keyed__8.copy__)


# check.sk:1985
def valued__2(k, e, at, unread__308):
    op = e.op
    if (is__2(op, b'and') or is__2(op, b'or')):
        a = truth__1(value__1(k, e.left))
        b = truth__1(value__1(k, e.right))
        return with__1(with__1(asValue__7(VLogic__1(op=op), boolean__1(), at), a), b)
    a = some__1(value__1(k, e.left))
    b = some__1(value__1(k, e.right))
    if (bindsOf__1(op) == 4):
        return comparison__1(k, op, a, b, at)
    if ((a.t is boolean__1()) and (b.t is boolean__1())):
        if ((is__2(op, b'&') or is__2(op, b'|')) or is__2(op, b'^')):
            return with__1(with__1(asValue__8(VBinary__1(op=op), boolean__1(), at), a), b)
    if (is__2(op, b'<<') or is__2(op, b'>>')):
        return shift__1(k, op, numeric__1(a, at), numeric__1(b, at), at)
    two = peers__1(k, a, b, at)
    if (x := copy__2(two.a.known)) is not None:
        if (y := copy__2(two.b.known)) is not None:
            return worked__1(at, two.a.t, folded__1(op, x.copy__(), y.copy__(), at, typeKnown__1(two.a.t)))
    if (is__2(op, b'/') or is__2(op, b'%')):
        if (y := copy__2(two.b.known)) is not None:
            if isZero__1(y.copy__()):
                raise Error__(error__3(at, b'a division by 0'))
        two.set__(peers__1(k, settled__1(k, two.a), settled__1(k, two.b), at))
    return with__1(with__1(asValue__8(VBinary__1(op=op), two.a.t, at), two.a), two.b)


# check.sk:1866
def valued__3(k, e, at, unread__309):
    if is__2(e.op, b'*'):
        return behind__2(some__1(value__1(k, e.of)), at)
    if is__2(e.op, b'&'):
        return address__1(some__1(value__1(k, e.of)), at)
    if is__2(e.op, b'not'):
        v = truth__1(value__1(k, e.of))
        made = with__1(asValue__9(VNot__1(), boolean__1(), at), v)
        if (n := copy__2(v.known)) is not None:
            made.known = num__3(isZero__1(n.copy__()))
        return made
    v = settled__1(k, numeric__1(value__1(k, e.of), at))
    if is__2(e.op, b'-'):
        if ((not isNumber__1(v)) and (not isSigned__1(v.t))):
            raise Error__(error__5(at, b'a % has no sign', said__5(v.t)))
        if (n := copy__2(v.known)) is not None:
            return worked__1(at, v.t, minus__1(n.copy__()))
        zero = constant__1(num__1(0), v.t, at)
        return with__1(with__1(asValue__8(VBinary__1(op=text__2(b'-')), v.t, at), zero), v)
    if (n := copy__2(v.known)) is not None:
        all_ = orElse__3(plus__1(signed__1(True, 1), minus__1(n.copy__())), num__1(0))
        if isNumber__1(v):
            return constant__1(all_.copy__(), v.t, at)
        return constant__1(wrapped__1(v.t, all_.copy__()), v.t, at)
    return with__1(asValue__10(VFlip__1(), v.t, at), v)


# check.sk:1032
def valued__4(k, e, unread__310, want):
    return value__4(k, e.of, want, 1)


# check.sk:1372
def valued__5(k, e, at, unread__311):
    types = Vec__1()
    items = Vec__32()
    for i in range(size__45(e.items)):
        v = concrete__1(k, taken__1(k, value__1(k, at__63(e.items, i))))
        pushBack__38(items, v)
        pushBack__1(types, v.t)
    made = asValue__11(VTuple__1(), compound__1(10, text__2(b''), all__11(types)), at)
    made.holds = heldBy__1(all__63(items))
    append__13(made.of, all__63(items))
    return made


# check.sk:1411
def valued__6(k, e, at, want):
    item = None
    if (t := want) is not None:
        if (t.kind == 9):
            item = to__1(t)
    made = asValue__12(VList__1(), basic__1(15), at)
    for i in range(size__45(e.items)):
        pushBack__38(made.of, value__2(k, at__63(e.items, i), item))
    made.holds = heldBy__1(all__63(made.of))
    return made


# check.sk:1432
def valued__7(k, e, at, unread__312):
    here_ = here__1(k, at)
    frame = frameOf__1(text__2(b'what a for gives'), nothing__1(), False)
    frame.here = here_
    pushBack__13(k.frames, frame)
    steps = Vec__36()
    body = Body__1()
    pushBack__35(body.steps, at__24(e.heads, 0).copy__())
    block___1(k, body, steps)
    pop__5(k.frames)
    got__313 = frame.puts
    if got__313 is None:
        fatal__1(b'shiton: a for that gives nothing')
    puts = got__313
    t = iterOf__1(puts.value.t)
    of = VClosure__1(steps=taken__(steps, Vec__36(), 0), puts=puts)
    return holding__1(asValue__13(of, t, at), holding__2(2, here_))


# check.sk:1717
def valued__8(k, e, at, unread__314):
    return fieldOf__1(k, value__1(k, e.of), e.name, at)


# check.sk:1800
def valued__9(k, e, at, unread__315):
    v = some__1(value__1(k, e.of))
    index = value__1(k, e.index)
    t = v.t
    if (t.kind == 9):
        i = given__1(k, index, int__1(6), e.index.at)
        if (n := copy__2(i.known)) is not None:
            if (n.size >= t.count):
                raise Error__(error__6(e.index.at, b'% of %', array__([said__4(n.copy__()), said__4(num__2(t.count))])))
        made = with__1(with__1(asValue__14(VIndex__1(), to__1(t), at), v), i)
        made.place = v.place
        made.changes = v.changes
        made.root = v.root
        made.holds = v.holds
        return made
    if (t.kind == 8):
        i = given__1(k, index, int__1(6), e.index.at)
        made = with__1(with__1(asValue__14(VIndex__1(), to__1(t), at), v), i)
        made.place = True
        made.changes = t.changes
        made.holds = v.holds
        return made
    to_ = behind__1(there__1(t))
    if (t.kind == 7):
        to_ = to__1(t)
    if ((to_.kind != 5) or (not has__5(k.p.functions, text__2(b'at')))):
        if (t.kind == 6):
            raise Error__(error__2(at, array__([b'a *T is to one T: an index is of an array, a slice or ', b'what has an at()'])))
        raise Error__(error__5(at, b'a % has no index', said__5(t)))
    if isNumeric__1(index.t):
        index = given__1(k, index, int__1(6), e.index.at)
    got = chosen__1(k, text__2(b'at'), at, array__([index]), v, array__([]))
    if (isYielding__1(got) or got.throws_):
        raise Error__(error__2(at, array__([b'an at() of an index gives a pointer: it yields nothing and ', b'throws nothing'])))
    return behind__2(got, at)


# calls.sk:281
def valued__10(k, e, at, unread__316):
    name = e.name
    p = k.p
    on = None
    if (of := copy__1(e.on)) is not None:
        v = some__1(value__1(k, of))
        on = v
        while True:
            if ((v.t.kind == 6) or (v.t.kind == 7)):
                gives__317 = to__1(v.t)
                break
            else:
                gives__317 = v.t
                break
            break
        t = gives__317
        if (t.kind == 5):
            if (get__10(fieldsOf__1(p, t), name) is not None):
                return through__2(k, fieldOf__1(k, v, name, at), e, at)
    elif begins__2(all__2(name), b'c.'):
        return callIn__1(k, e, at)
    else:
        if ((find__12(k, name) is not None) or has__9(p.globals_, name)):
            return through__2(k, nameOf__1(k, name, at), e, at)
        if isOfLanguage__1(name):
            return ofLanguage__1(k, e, at)
        if (t := get__14(G__.plain, name)) is not None:
            return casting__1(k, e, t, at)
        if (has__6(p.records, name) or has__8(p.aliases, name)):
            if (record := get__15(p.records, name)) is not None:
                if ((size__5(record.types) != 0) and (not (size__34(e.types) != 0))):
                    return madeOf__1(k, name, None, e.args, at, False)
            t = saidIn__1(k, e, at)
            if (t.kind != 5):
                raise Error__(error__5(at, b'no % is made so', said__5(t)))
            return madeOf__1(k, t.name, t, e.args, at, False)
    if (not has__5(p.functions, name)):
        raise Error__(error__5(at, b'no function is named %', name))
    types = Vec__1()
    for i in range(size__34(e.types)):
        pushBack__1(types, typeOf__3(p, at__64(e.types, i), k.letters))
    args = Vec__32()
    for i in range(size__45(e.args.of)):
        pushBack__38(args, some__1(value__1(k, at__65(e.args.of, i))))
    return chosen__1(k, name, at, all__63(args), on, all__11(types))


# check.sk:1456
def valued__11(unread__318, e, at, unread__319):
    return asValue__15(VUntyped__1(of=e), basic__1(17), at)


# check.sk:1075
def valued__12(k, e, at, unread__320):
    t = typeOf__3(k.p, e.of, k.letters)
    sound__2(k.p, t, at, True)
    if ((t is nothing__1()) or isOpaque__1(k.p, t)):
        raise Error__(error__5(at, b'nobody says how large a % is', said__5(t)))
    made = asValue__16(VSize__1(of=t), int__1(6), at)
    if (t.kind == 0):
        made.known = num__2((t.count // 8))
    return made


# calls.sk:28
def valued__13(k, e, at, unread__321):
    p = k.p
    t = typeOf__3(p, e.of, k.letters)
    if (t.kind != 5):
        raise Error__(error__5(at, b'new makes a struct, not a %', said__5(t)))
    if isShort__1(p, t):
        raise Error__(error__6(at, b'new makes no %, which would be kept: %', array__([said__5(t), why__1(p, t)])))
    if (p.gc and (not lives__1(p, t))):
        raise Error__(error__7(at, array__([b'new makes a struct by its name with a GC: which is a % here ', b'is known too late']), said__5(t)))
    if (p.gc and ends__3(p, t)):
        raise Error__(error__7(at, array__([b'new makes no %: a GC ends nothing it keeps, and a destroy is ', b'called for that']), said__5(t)))
    sound__2(p, t, at, True)
    fields = fieldsOf__1(p, t)
    for of in each__15(fields.types):
        sound__1(p, of, at)
    if (not has__3(p.heap, t)):
        put__14(p.heap, t, at)
    of = VNew__1()
    parts = Vec__32()
    if (args := e.args) is not None:
        made = madeOf__1(k, t.name, t, args, at, True)
        if (x := asVConstruct__1(made.is_)) is not None:
            got = asValue__17(VNewConstruct__1(of=x.of), pointer__1(t, True), at)
            append__13(got.of, all__63(made.of))
            got.throws_ = made.throws_
            return got
        append__13(parts, all__63(made.of))
        for name in each__3(fields.names):
            pushBack__41(of.which, Which__1(name, 0))
    else:
        while True:
            if (under := e.parts) is not None:
                gives__322 = under
                break
            else:
                gives__322 = Parts__1()
                break
            break
        said_ = gives__322
        partsOf__1(k, said_, t, at, of.which, parts)
    for v in each__17(parts):
        if isFunctional__1(p, v.t):
            lasts__1(k, v.holds, -1, v.at, text__2(b'kept in what new makes'), v.t)
    made = asValue__18(of, pointer__1(t, True), at)
    append__13(made.of, all__63(parts))
    return made


# calls.sk:8
def valued__14(k, e, at, unread__323):
    t = typeOf__3(k.p, e.of, k.letters)
    of = VWhole__1()
    parts = Vec__32()
    partsOf__1(k, e.parts, t, at, of.which, parts)
    for v in each__17(parts):
        ended__3(k, t, v, v.at)
    made = asValue__19(of, t, at)
    append__13(made.of, all__63(parts))
    made.holds = heldBy__1(all__63(parts))
    return made


# check.sk:1095
def valued__15(k, e, at, unread__324):
    return nameOf__1(k, e.name, at)


# check.sk:1041
def valued__16(unread__325, unread__326, at, unread__327):
    if (at.kind == 2):
        n = number__2(at)
        if (t := n.of) is not None:
            if (not holds__1(t, n.value.copy__())):
                raise Error__(error__6(at, b'% is no %', array__([said__4(n.value.copy__()), said__5(t)])))
            return constant__1(n.value.copy__(), t, at)
        return constant__1(n.value.copy__(), basic__1(13), at)
    if (at.kind == 4):
        s = literal__1(at)
        if (all__2(s).n != 1):
            raise Error__(error__3(at, b'a character is one byte'))
        return constant__1(num__4((s__328 := all__2(s)).a[s__328.o + (n__ if (n__ := 0) < s__328.n else outside__(n__, s__328.n))]), basic__1(13), at)
    if (at.kind == 3):
        return asValue__20(VText__1(bytes_=string__2(at)), basic__1(4), at)
    if is__2(at.text, b'null'):
        return asValue__4(VNull__1(), basic__1(14), at)
    return constant__1(num__3(is__2(at.text, b'true')), boolean__1(), at)


# steps.sk:418
def valued__17(k, e, unread__329, want):
    at = e.word
    if is__2(e.name, b'_'):
        raise Error__(error__2(at, array__([b'a block that gives a value is left by a break: it is of no ', b'name, or of one'])))
    label = Label__1(giving=True, want=want, depth=depth__2(k))
    body = Vec__36()
    leaves = labelled__1(k, e.name, e.body, at, label, body)
    if (not (size__48(label.gives) != 0)):
        raise Error__(error__3(at, b"no break gives this block's value"))
    if (not leaves):
        raise Error__(error__1(at, b'this block has a way with no value: each ends with a break, or %', b'leaves'))
    while True:
        if (of := want) is not None:
            gives__330 = of
            break
        else:
            gives__330 = agreed__1(k, at, label)
            break
        break
    t = gives__330
    held = None
    for x in each__26(label.gives):
        if (v := x.by.value) is not None:
            while True:
                if (t.kind == 13):
                    gives__331 = v
                    break
                else:
                    gives__331 = given__1(k, v, t, v.at)
                    break
                break
            got = gives__331
            x.by.value = got
            held = both__1(held, got.holds)
            if isHolding__1(k.p, t):
                what = text__2(b'given by this block')
                lasts__1(k, got.holds, (n__ if -2147483648 <= (n__ := label.depth) <= 2147483647 else over__()), x.at, what, t)
    name = (e.name if (all__2(e.name).n != 0) else text__2(b'block'))
    made = DoBlock__1(name=name, label=label, body=taken__(body, Vec__36(), 0))
    return holding__1(asValue__21(VBlock__1(of=made), t, at), held)


# check.sk:537
def callOf__1(v):
    if (call := asVCall__1(v.is_)) is not None:
        return call.of
    return None


# check.sk:552
def here__1(k, at):
    return variable__1(text__2(b'what is here'), nothing__1(), at, depth__2(k))


# types.sk:218
def iterOf__1(item):
    put = function__4(boolean__1(), array__([item]), False)
    return function__4(nothing__1(), array__([put]), False)


# program.sk:1343
def isHolding__1(p, t):
    return (isShort__1(p, t) or isFunctional__1(p, t))


class VLater__1(Thing__):
    __slots__ = ('of',)
    things__ = {}

    def __init__(self, of=None):
        self.of = of

    def copy__(self):
        return VLater__1(self.of)

    def set__(self, x):
        self.of = x.of


# program.sk:154
def asValue__3(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# program.sk:41
def holding__2(how, of):
    all_ = Holds__1()
    pushBack__32(all_.of, Hold__1(how, of))
    return all_


# check.sk:605
def flies__1(k):
    i = size__49(k.frames)
    while (i != 0):
        i = (n__ if 0 <= (n__ := i - 1) else over__())
        frame = at__55(k.frames, i).v
        if frame.throws_:
            return True
        if (here_ := frame.here) is not None:
            here_.throws_ = True
    return False


# check.sk:584
def callee__1(v):
    if (asVConstruct__1(v.is_) is not None):
        return v.t.name
    if (asVNewConstruct__1(v.is_) is not None):
        return to__1(v.t).name
    if (of := callOf__1(v)) is not None:
        return of.fn_.name
    if (of := asVThrough__1(v.is_)) is not None:
        return of.name
    if (of := asVCallOfC__1(v.is_)) is not None:
        return of.name
    return text__2(b'')


# vec.sk:114
def at__55(v, i):
    return item__(all__64(v), i)


# vec.sk:67
def pushBack__38(v, item):
    if (v.count == room__39(v)):
        grow__50(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__332 := array__(v.items.a)).a[s__332.o + (n__ if (n__ := v.count) < s__332.n else outside__(n__, s__332.n))] = item
    v.count = ((v.count + 1) & 4294967295)


# vec.sk:18
def all__50(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__28(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__37(v, count):
    while True:
        gives__333 = max__1(room__28(v), 4)
        break
        break
    room_ = gives__333
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Keyed__3(), Keyed__3.copy__)


# vec.sk:18
def all__51(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__29(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__38(v, count):
    while True:
        gives__334 = max__1(room__29(v), 4)
        break
        break
    room_ = gives__334
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Keyed__5(), Keyed__5.copy__)


# vec.sk:18
def all__52(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__30(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__39(v, count):
    while True:
        gives__335 = max__1(room__30(v), 4)
        break
        break
    room_ = gives__335
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Keyed__2(), Keyed__2.copy__)


# tree.sk:647
def asIf__1(u):
    return as__(u.is_, If__1)


# walk.sk:104
def inner__19(s, look):
    if (walk__2(s.test, look) or walk__1(s.body, look)):
        return True
    if (other := s.otherwise) is not None:
        return walk__1(other, look)
    return False


# tree.sk:655
def asFor__1(u):
    return as__(u.is_, For__1)


# walk.sk:114
def inner__20(s, look):
    return ((walk__2(s.of, look) or walk__5(copy__1(s.high), look)) or walk__1(s.body, look))


# tree.sk:663
def asLoop__1(u):
    return as__(u.is_, Loop__1)


# walk.sk:118
def inner__21(s, look):
    return (walk__5(copy__1(s.test), look) or walk__1(s.body, look))


# tree.sk:671
def asStepping__1(u):
    return as__(u.is_, Stepping__1)


# walk.sk:122
def inner__22(s, look):
    for i in range(size__24(s.steps)):
        if walk__3(at__24(s.steps, i), look):
            return True
    return walk__1(s.body, look)


# tree.sk:679
def asBlock__1(u):
    return as__(u.is_, Block__1)


# walk.sk:129
def inner__23(s, look):
    return walk__1(s.body, look)


# tree.sk:687
def asBreak__1(u):
    return as__(u.is_, Break__1)


# walk.sk:130
def inner__24(s, look):
    return walk__5(copy__1(s.value), look)


# walk.sk:131
def inner__25(s, look):
    return walk__2(s.value, look)


# tree.sk:703
def asReturn__1(u):
    return as__(u.is_, Return__1)


# walk.sk:132
def inner__26(s, look):
    return walk__5(copy__1(s.value), look)


# tree.sk:711
def asTail__1(u):
    return as__(u.is_, Tail__1)


# walk.sk:133
def inner__27(s, look):
    return walk__2(s.value, look)


# tree.sk:719
def asThrow__1(u):
    return as__(u.is_, Throw__1)


# walk.sk:134
def inner__28(s, look):
    return walk__2(s.value, look)


# tree.sk:727
def asLocal__1(u):
    return as__(u.is_, Local__1)


# walk.sk:135
def inner__29(s, look):
    return walk__5(copy__1(s.value), look)


# tree.sk:735
def asNames__1(u):
    return as__(u.is_, Names__1)


# walk.sk:136
def inner__30(s, look):
    return walk__2(s.value, look)


# walk.sk:139
def inner__31(s, look):
    return (walk__2(s.to, look) or walk__2(s.value, look))


# tree.sk:751
def asSay__1(u):
    return as__(u.is_, Say__1)


# walk.sk:143
def inner__32(s, look):
    return walk__2(s.value, look)


# tree.sk:759
def asOtherwise__1(u):
    return as__(u.is_, Otherwise__1)


# walk.sk:146
def inner__33(s, look):
    return (walk__3(s.of, look) or walk__1(s.body, look))


# tree.sk:767
def asPut__1(u):
    return as__(u.is_, Put__1)


# walk.sk:150
def inner__34(s, look):
    return walk__2(s.value, look)


class Several__1(Thing__):
    __slots__ = ('items',)
    things__ = {'items': 0}

    def __init__(self, items=None):
        self.items = Vec__52() if items is None else items

    def copy__(self):
        return Several__1(self.items.copy__())

    def set__(self, x):
        self.items.set__(x.items)


# walk.sk:34
def walk__4(all_, look):
    for i in range(size__45(all_)):
        if walk__2(at__63(all_, i), look):
            return True
    return False


class Listed__1(Thing__):
    __slots__ = ('items',)
    things__ = {'items': 0}

    def __init__(self, items=None):
        self.items = Vec__52() if items is None else items

    def copy__(self):
        return Listed__1(self.items.copy__())

    def set__(self, x):
        self.items.set__(x.items)


class Gather__1(Thing__):
    __slots__ = ('item', 'heads',)
    things__ = {'item': 0, 'heads': 0}

    def __init__(self, item=None, heads=None):
        self.item = Expr__1() if item is None else item
        self.heads = Vec__46() if heads is None else heads

    def copy__(self):
        return Gather__1(self.item.copy__(), self.heads.copy__())

    def set__(self, x):
        self.item.set__(x.item)
        self.heads.set__(x.heads)


class Index__1(Thing__):
    __slots__ = ('of', 'index',)
    things__ = {'of': 0, 'index': 0}

    def __init__(self, of=None, index=None):
        self.of = Expr__1() if of is None else of
        self.index = Expr__1() if index is None else index

    def copy__(self):
        return Index__1(self.of.copy__(), self.index.copy__())

    def set__(self, x):
        self.of.set__(x.of)
        self.index.set__(x.index)


# walk.sk:41
def walk__5(e, look):
    if (of := copy__1(e)) is not None:
        return walk__2(of, look)
    return False


class SizeOf__1(Thing__):
    __slots__ = ('of',)
    things__ = {'of': 0}

    def __init__(self, of=None):
        self.of = Shape__1() if of is None else of

    def copy__(self):
        return SizeOf__1(self.of.copy__())

    def set__(self, x):
        self.of.set__(x.of)


# walk.sk:48
def walk__6(p, look):
    for i in range(size__50(p.of)):
        if (walk__5(copy__1(at__66(p.of, i).index), look) or walk__2(at__66(p.of, i).value, look)):
            return True
    return False


class Literal__1(Thing__):
    __slots__ = ('text',)
    things__ = {}

    def __init__(self, text=None):
        self.text = text

    def copy__(self):
        return Literal__1(self.text)

    def set__(self, x):
        self.text = x.text


class Giving__1(Thing__):
    __slots__ = ('word', 'name', 'body',)
    things__ = {}

    def __init__(self, word=None, name=None, body=None):
        self.word = word
        self.name = name
        self.body = body

    def copy__(self):
        return Giving__1(self.word, self.name, self.body)

    def set__(self, x):
        self.word = x.word
        self.name = x.name
        self.body = x.body


# types.sk:170
def maybe__1(of):
    return one__1(7, of, False)


# types.sk:169
def slice___1(of, changes):
    return one__1(8, of, changes)


# types.sk:173
def array__1(of, count):
    t = Type__1(kind=9, name=text__2(b''), count=count)
    pushBack__1(t.of, of)
    return theOne__1(t)


# vec.sk:117
def each__23(v):
    for i in range(size__34(v)):
        yield at__64(v, i).copy__()


# types.sk:184
def compound__1(kind, name, of):
    t = Type__1(kind=kind, name=name)
    append__10(t.of, of)
    return theOne__1(t)


# names.sk:338
def typeNamed__1(n, name, at):
    got_ = find__16(n, name, 4, 7, at)
    got__336 = copy__4(got_)
    if got__336 is None:
        return typeOfC__1(none__1(n, name, at).of)
    got = got__336
    if (got.group == 4):
        return typeOfC__1(got.of)
    return structOfC__1(text__1(rest__2(all__2(name), 2)))


# program.sk:1137
def says__2(all_, name):
    for x in each__3(all_):
        if same__2(x, name):
            return True
    return False


# program.sk:1144
def isLetter__1(p, name):
    s = all__2(name)
    return (((((s.n == 1) and (s.a[s.o + (n__ if (n__ := 0) < s.n else outside__(n__, s.n))] >= 65)) and (s.a[s.o + (n__ if (n__ := 0) < s.n else outside__(n__, s.n))] <= 90)) and (not has__6(p.records, name))) and (not has__8(p.aliases, name)))


# map.sk:79
def get__14(m, key):
    got__337 = which__2(m, key)
    if got__337 is None:
        return None
    i = got__337
    return at__35(m.entries, i).value


# map.sk:79
def get__15(m, key):
    got__338 = which__12(m, key)
    if got__338 is None:
        return None
    i = got__338
    return at__15(m.entries, i).value


# program.sk:1129
def areAll__1(at, name, count, given_):
    if (count != given_):
        raise Error__(error__6(at, b'% is of % types, not of %', array__([name, said__4(num__2(count)), said__4(num__2(given_))])))


# program.sk:1176
def aliased__2(p, of, args, at):
    all_ = Vec__15()
    for t in each__27(args):
        pushBack__14(all_, t)
    return aliased__1(p, of, all__4(all_), at)


# core.sk:135
def rest__5(s, off):
    return part__(s, off, (n__ if 0 <= (n__ := s.n - off) else over__()))


# vec.sk:18
def all__53(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__31(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__40(v, count):
    while True:
        gives__339 = max__1(room__31(v), 4)
        break
        break
    room_ = gives__339
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Keyed__4(), Keyed__4.copy__)


# check.sk:630
def taken__1(k, v):
    some__1(v)
    if (v.place and isOwner__1(k.p, v.t)):
        raise Error__(error__7(v.at, array__([b'a % is not copied: say where it is, &x, or take it from ', b'there, take(&x)']), said__5(v.t)))
    return v


# typed.sk:314
def asVMade__1(u):
    return as__(u.is_, VMade__1)


# check.sk:646
def as___1(v, t):
    return holding__1(with__1(asValue__22(VAs__1(), t, v.at), v), v.holds)


# typed.sk:338
def asVClosure__1(u):
    return as__(u.is_, VClosure__1)


class DoYield__1(Thing__):
    __slots__ = ('value',)
    things__ = {}

    def __init__(self, value=None):
        self.value = value

    def copy__(self):
        return DoYield__1(self.value)

    def set__(self, x):
        self.value = x.value


class VClosure__1(Thing__):
    __slots__ = ('steps', 'puts',)
    things__ = {'steps': 0}

    def __init__(self, steps=None, puts=None):
        self.steps = Vec__36() if steps is None else steps
        self.puts = puts

    def copy__(self):
        return VClosure__1(self.steps.copy__(), self.puts)

    def set__(self, x):
        self.steps.set__(x.steps)
        self.puts = x.puts


# program.sk:177
def copied__1(v):
    made = Value__1(is_=v.is_.copy__(), t=v.t, at=v.at, known=copy__2(v.known), place=v.place, changes=v.changes, root=v.root, holds=v.holds, throws_=v.throws_)
    append__13(made.of, all__54(v.of))
    return made


# check.sk:987
def suits__1(v, t):
    if (t.kind != 0):
        return False
    all_ = numbers__1(v)
    for n in each__28(all_.of):
        if (not holds__1(t, n.copy__())):
            return False
    if (asVBinary__1(v.is_) is not None):
        if (not (v.known is not None)):
            return (suits__1(at__46(v.of, 0).v, t) and suits__1(at__46(v.of, 1).v, t))
    return True


# check.sk:1004
def numbered__1(v, t):
    if (n := copy__2(v.known)) is not None:
        return constant__1(n.copy__(), t, v.at)
    made = copied__1(v)
    made.t = t
    for i in range(size__36(made.of)):
        if (at__67(made.of, i).v.t.kind == 13):
            at__67(made.of, i).v = numbered__1(at__67(made.of, i).v, t)
    return made


# program.sk:154
def asValue__4(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# check.sk:748
def listFitted__1(k, v, t, widen):
    if ((t.kind == 8) and (not t.changes)):
        of_ = fitted__1(k, v, array__1(to__1(t), size__36(v.of)), widen)
        got__340 = of_
        if got__340 is None:
            return None
        of = got__340
        return holding__1(with__1(asValue__23(VListed__1(), t, v.at), of), both__1(v.holds, holding__2(0, here__1(k, v.at))))
    if ((t.kind != 9) or (t.count != size__36(v.of))):
        return None
    made = holding__1(asValue__12(VList__1(), t, v.at), v.holds)
    for item in each__17(v.of):
        got_ = fitted__1(k, item, to__1(t), widen)
        got__341 = got_
        if got__341 is None:
            return None
        got = got__341
        pushBack__38(made.of, got)
    return made


# typed.sk:322
def asVUntyped__1(u):
    return as__(u.is_, VUntyped__1)


# types.sk:233
def there__1(t):
    if (t.kind == 7):
        return to__1(t)
    return t


class VUntyped__1(Thing__):
    __slots__ = ('of',)
    things__ = {}

    def __init__(self, of=None):
        self.of = of

    def copy__(self):
        return VUntyped__1(self.of)

    def set__(self, x):
        self.of = x.of


# check.sk:1585
def takes__4(k, v, e, to_, letters):
    of = there__1(to_)
    says_ = saysOf__1(k, e)
    count = size__30(says_.types)
    if (of.kind == 12):
        if (t := get__4(letters, of.name)) is not None:
            if (t.kind != 13):
                return takes__4(k, v, e, t, letters)
        all_ = Vec__1()
        for x in each__29(says_.types):
            if (t := x) is not None:
                pushBack__1(all_, t)
        if (size__11(all_) < count):
            return False
        t = function__4(at__4(all_, 0).v, rest__6(all__11(all_), 1), e.head.throws_)
        as__ = asValue__22(VAs__1(), t, v.at)
        return matches__1(k, as__, of, letters, None)
    if (((of.kind != 11) or (count != size__11(of.of))) or (e.head.throws_ and (not of.throws_))):
        return False
    for i in range(count):
        if (t := at__28(says_.types, i).v) is not None:
            if (not unified__1(t, at__26(of.of, i).v, letters)):
                return False
    return True


# check.sk:808
def lasting__1(k, t, at):
    if (item := iterated__1(t)) is not None:
        if isShort__1(k.p, item):
            raise Error__(error__7(at, array__([b'a for keeps no % of this: only what yields, or x for x in y, ', b'gives what is there after it']), said__5(item)))


# check.sk:1513
def lambda__1(k, v, e, params, says_, throws_):
    here_ = here__1(k, v.at)
    frame = frameOf__1(text__2(b'this function'), says_, throws_)
    frame.here = here_
    pushBack__13(k.frames, frame)
    labels = Vec__42()
    swap__(labels, k.labels, 0)
    within = k.within
    k.within = 0
    enter__1(k)
    for i in range(params.n):
        if (name := at__25(e.head.params, i).name) is not None:
            sound__1(k.p, params.a[params.o + (n__ if (n__ := i) < params.n else outside__(n__, params.n))], name)
            isParameter__1(k.p, params.a[params.o + (n__ if (n__ := i) < params.n else outside__(n__, params.n))], name)
            x = declared__1(k, name, params.a[params.o + (n__ if (n__ := i) < params.n else outside__(n__, params.n))])
            x.param = True
            x.maker = here_
            pushBack__17(frame.vars_, x)
    leaves = block___1(k, e.body, frame.body)
    leave__2(k)
    swap__(labels, k.labels, 0)
    k.within = within
    pop__5(k.frames)
    result = orElse__5(frame.result, nothing__1())
    if ((not leaves) and (result is not nothing__1())):
        raise Error__(error__5(v.at, b'this function ends without the % it gives', said__5(result)))
    sound__1(k.p, result, v.at)
    t = function__4(result, params, throws_)
    if (frame.near or here_.throws_):
        frame.result = result
        if (not has__3(k.p.closures, t)):
            put__14(k.p.closures, t, v.at)
        return holding__1(asValue__24(VLambda__1(of=frame), t, v.at), holding__2(2, here_))
    f = Fn__1(name=text__2(b'unnamed'), at=v.at, result=result, throws_=throws_)
    k.p.count = (n__ if (n__ := k.p.count + 1) <= 4294967295 else over__())
    made = Instance__1(fn_=f, letters=Letters__1(), result=result, id_=k.p.count)
    append__10(f.params, params)
    append__10(made.params, params)
    append__11(made.vars_, all__24(frame.vars_))
    swap__(made.body, frame.body, 0)
    return asValue__25(VFunction__1(of=made), t, v.at)


# typed.sk:330
def asVLambda__1(u):
    return as__(u.is_, VLambda__1)


# typed.sk:306
def asVNamed__1(u):
    return as__(u.is_, VNamed__1)


class VNamed__1(Thing__):
    __slots__ = ('name',)
    things__ = {}

    def __init__(self, name=None):
        self.name = name

    def copy__(self):
        return VNamed__1(self.name)

    def set__(self, x):
        self.name = x.name


# check.sk:782
def nameFitted__1(k, v, name, t):
    to_ = there__1(t)
    if (to_.kind != 11):
        return None
    lasting__1(k, to_, v.at)
    as__ = function__4(to__1(to_), takes__3(to_), to_.throws_)
    got__342 = get__3(k.p.functions, name)
    if got__342 is None:
        return None
    fns = got__342
    for f in each__8(fns.of):
        if ((not (size__5(f.letters) != 0)) and (not f.yields)):
            if (function__4(f.result, all__11(f.params), f.throws_) is as__):
                of = instance__1(k.p, f, Letters__1(), None)
                return asValue__25(VFunction__1(of=of), t, v.at)
    return None


# types.sk:274
def widens__1(s, t):
    if (isSigned__1(s) == isSigned__1(t)):
        return (s.count <= t.count)
    return (isSigned__1(t) and (s.count < t.count))


class VWiden__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VWiden__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


# program.sk:154
def asValue__5(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# check.sk:1327
def lost__1(k, v, to_):
    s = there__1(v.t)
    t = there__1(to_)
    if ((((t.kind != 6) or (to__1(t) is not nothing__1())) or (s.kind != 6)) or (to__1(s) is nothing__1())):
        return
    while True:
        if (to__1(s).kind == 9):
            gives__343 = to__1(to__1(s))
            break
        else:
            gives__343 = to__1(s)
            break
        break
    of = gives__343
    if lives__1(k.p, of):
        raise Error__(error__6(v.at, b'C is given no % as a %: a GC has it, and moves it', array__([said__5(s), said__5(t)])))
    if isOwner__1(k.p, of):
        raise Error__(error__8(v.at, array__([b'a *void of a % is what makes two of it, and it is an owner: ', b'cast<%>(...) says it does not']), array__([said__5(of), said__5(t)])))
    if (isShort__1(k.p, of) and (layout__1(k.p, of) is None)):
        raise Error__(error__8(v.at, array__([b"a *void of a % is what keeps it: a pointer is a parameter's ", b"or a local's, and %; cast<%>(...) says it does not"]), array__([said__5(of), why__1(k.p, of), said__5(t)])))


# check.sk:928
def numbers__1(v):
    all_ = Vec___1()
    if (n := copy__2(v.known)) is not None:
        pushBack__42(all_.of, n.copy__())
        return all_
    if (of := asVBinary__1(v.is_)) is not None:
        a = numbers__1(at__46(v.of, 0).v)
        b = numbers__1(at__46(v.of, 1).v)
        for x in each__28(a.of):
            for y in each__28(b.of):
                pushBack__42(all_.of, folded__1(of.op, x.copy__(), y.copy__(), v.at, None))
        return all_
    for x in ways__1(v):
        got = numbers__1(x)
        append__14(all_.of, all__65(got.of))
    return all_


# check.sk:966
def leastOut__1(all_, t):
    found = None
    any_ = None
    for n in each__28(all_.of):
        any_ = lesser__1(copy__2(any_), n.copy__())
        if (not holds__1(t, n.copy__())):
            found = lesser__1(copy__2(found), n.copy__())
    return orElse__3(copy__2(found), orElse__3(copy__2(any_), num__1(0)))


# check.sk:879
def saidOf__2(k, of):
    b = Vec__5()
    append__2(b, b'fn(')
    for i in range(size__25(of.head.params)):
        if (i != 0):
            append__2(b, b', ')
        if (name := at__25(of.head.params, i).name) is not None:
            append__5(b, name.text)
        if (shape := copy__3(at__25(of.head.params, i).of)) is not None:
            append__2(b, b': ')
            append__8(b, typeOf__3(k.p, shape, k.letters))
    append__2(b, (b') throws' if of.head.throws_ else b')'))
    if (shape := copy__3(of.head.result)) is not None:
        append__2(b, b' -> ')
        append__8(b, typeOf__3(k.p, shape, k.letters))
    return text__1(all__1(b))


# check.sk:875
def article__1(unread__344, s):
    return article__2(s)


class Vec__50(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__50(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# vec.sk:11
def all__54(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:11
def all__55(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:114
def at__56(v, i):
    return (s__345 := all__66(v)).a[s__345.o + (n__ if (n__ := i) < s__345.n else outside__(n__, s__345.n))]


# map.sk:18
def hash__5(n):
    h = (((n ^ (n >> 16)) * 2654435761) & 4294967295)
    return (h ^ (h >> 15))


# vec.sk:7
def size__46(v):
    return v.count


# map.sk:102
def grow__41(m):
    count = max__1((n__ if (n__ := size__3(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__3(m.slots, count)
    for i in range(size__46(m.entries)):
        slot__10(m, at__56(m.entries, i).hash_, i)


# map.sk:112
def slot__10(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__36(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__36(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())


# vec.sk:67
def pushBack__39(v, item):
    if (v.count == room__40(v)):
        grow__51(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__346 = item.copy__()
    (s__347 := array__(v.items.a)).a[s__347.o + (n__ if (n__ := v.count) < s__347.n else outside__(n__, s__347.n))].set__(t__346)
    v.count = ((v.count + 1) & 4294967295)


# map.sk:57
def which__16(m, key):
    if (not (size__3(m.slots) != 0)):
        return None
    h = hash__4(key)
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__1(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__1(m.slots, at).v - 1) else over__())
        e = at__57(m.entries, i)
        if ((e.hash_ == h) and same__5(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


class Keyed__12(Thing__):
    __slots__ = ('key', 'value', 'hash_',)
    things__ = {}

    def __init__(self, key=None, value=None, hash_=0):
        self.key = key
        self.value = value
        self.hash_ = hash_

    def copy__(self):
        return Keyed__12(self.key, self.value, self.hash_)

    def set__(self, x):
        self.key = x.key
        self.value = x.value
        self.hash_ = x.hash_


# vec.sk:113
def at__57(v, i):
    return (s__348 := all__67(v)).a[s__348.o + (n__ if (n__ := i) < s__348.n else outside__(n__, s__348.n))]


# names.sk:468
def record__2(n, name):
    made = Record__1(name=name, at=nowhere__1(name))
    layout = Layout__1(align=1, opaque=True)
    made.layout = layout
    got__349 = get__2(at__68(n.of, 5), rest__2(all__2(name), 2))
    if got__349 is None:
        return made
    e = got__349
    of = json__1(e)
    fields = must__1(of, b'fields')
    for field in each__30(fields.of):
        if (room__41(n, at__69(field.of, 1).v) is None):
            return made
    size = count__1(must__1(of, b'size'))
    end = 0
    most = 1
    for field in each__30(fields.of):
        got__350 = room__41(n, at__69(field.of, 1).v)
        if got__350 is None:
            return made
        room = got__350
        pushBack__6(made.fields, Column__1(nowhere__1(at__69(field.of, 0).v.text), None, typeOfC__1(at__69(field.of, 1).v)))
        some = (size__51(field.of) == 4)
        pushBack__3(layout.at, count__1(at__69(field.of, 2).v))
        while True:
            if some:
                gives__351 = count__1(at__69(field.of, 3).v)
                break
            else:
                gives__351 = 0
                break
            break
        wide = gives__351
        pushBack__3(layout.wide, wide)
        if some:
            pushBack__2(layout.bits, at__69(field.of, 0).v.text)
        most = max__1(most, room.align)
        end = (n__ if (n__ := ((n__ if 0 <= (n__ := (n__ if (n__ := end + room.align) <= 4294967295 else over__()) - 1) else over__()) // some__(room.align)) * room.align) <= 4294967295 else over__())
        fits = ((end == count__1(at__69(field.of, 2).v)) and (room.size != 0))
        end = ((n__ if (n__ := end + room.size) <= 4294967295 else over__()) if fits else (n__ if (n__ := size + 1) <= 4294967295 else over__()))
    layout.size = size
    layout.align = count__1(must__1(of, b'align'))
    layout.opaque = False
    layout.plain = (((not (size__5(layout.bits) != 0)) and (most == layout.align)) and ((n__ if (n__ := ((n__ if 0 <= (n__ := (n__ if (n__ := end + most) <= 4294967295 else over__()) - 1) else over__()) // some__(most)) * most) <= 4294967295 else over__()) == size))
    return made


# map.sk:94
def find__13(m, key):
    got__352 = which__16(m, key)
    if got__352 is None:
        return None
    i = got__352
    return Field__(at__70(m.entries, i), 'value')


# map.sk:123
def add__14(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__52(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__3(m.slots) * 3) <= 4294967295 else over__())):
        grow__52(m)
    slot__12(m, e.hash_, size__52(m.entries))
    pushBack__43(m.entries, e.copy__())


# program.sk:302
def which__17(f, name):
    for i in range(size__5(f.names)):
        if same__2(at__6(f.names, i).v, name):
            return i
    return None


# map.sk:57
def which__18(m, key):
    if (not (size__3(m.slots) != 0)):
        return None
    h = hash__4(key)
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__1(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__1(m.slots, at).v - 1) else over__())
        e = at__58(m.entries, i)
        if ((e.hash_ == h) and same__5(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


class Keyed__13(Thing__):
    __slots__ = ('key', 'value', 'hash_',)
    things__ = {}

    def __init__(self, key=None, value=None, hash_=0):
        self.key = key
        self.value = value
        self.hash_ = hash_

    def copy__(self):
        return Keyed__13(self.key, self.value, self.hash_)

    def set__(self, x):
        self.key = x.key
        self.value = x.value
        self.hash_ = x.hash_


# vec.sk:113
def at__58(v, i):
    return (s__353 := all__68(v)).a[s__353.o + (n__ if (n__ := i) < s__353.n else outside__(n__, s__353.n))]


# map.sk:94
def find__14(m, key):
    got__354 = which__18(m, key)
    if got__354 is None:
        return None
    i = got__354
    return Field__(at__71(m.entries, i), 'value')


# map.sk:123
def add__15(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__53(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__3(m.slots) * 3) <= 4294967295 else over__())):
        grow__53(m)
    slot__13(m, e.hash_, size__53(m.entries))
    pushBack__44(m.entries, e.copy__())


# vec.sk:114
def at__59(v, i):
    return (s__355 := all__69(v)).a[s__355.o + (n__ if (n__ := i) < s__355.n else outside__(n__, s__355.n))]


# map.sk:102
def grow__42(m):
    count = max__1((n__ if (n__ := size__3(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__3(m.slots, count)
    for i in range(size__42(m.entries)):
        slot__11(m, at__59(m.entries, i).hash_, i)


# map.sk:112
def slot__11(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__36(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__36(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())


# vec.sk:67
def pushBack__40(v, item):
    if (v.count == room__42(v)):
        grow__54(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__356 = item.copy__()
    (s__357 := array__(v.items.a)).a[s__357.o + (n__ if (n__ := v.count) < s__357.n else outside__(n__, s__357.n))].set__(t__356)
    v.count = ((v.count + 1) & 4294967295)


# map.sk:79
def get__16(m, key):
    got__358 = which__20(m, key)
    if got__358 is None:
        return None
    i = got__358
    return at__72(m.entries, i).value


# types.sk:300
def says__3(t, letter):
    if (t.kind == 12):
        return same__2(t.name, letter)
    for x in each__15(t.of):
        if says__3(x, letter):
            return True
    return False


# map.sk:131
def put__18(m, key, value):
    if (at := find__17(m, key)) is not None:
        at.v = value
    else:
        add__17(m, Keyed__15(key, value, hash__1(key)))


# vec.sk:113
def at__60(v, i):
    return item__(all__70(v), i)


# vec.sk:7
def size__47(v):
    return v.count


class Labelled__1(Thing__):
    __slots__ = ('name', 'label',)
    things__ = {}

    def __init__(self, name=None, label=None):
        self.name = name
        self.label = label

    def copy__(self):
        return Labelled__1(self.name, self.label)

    def set__(self, x):
        self.name = x.name
        self.label = x.label


# vec.sk:113
def at__61(v, i):
    return (s__359 := all__71(v)).a[s__359.o + (n__ if (n__ := i) < s__359.n else outside__(n__, s__359.n))]


# vec.sk:18
def all__56(v):
    return part__(array__(v.items.a), 0, v.count)


# walk.sk:175
def isMention__1(s, e, name):
    if (of := name) is not None:
        if (x := e) is not None:
            if (named_ := asName__1(x)) is not None:
                if same__2(named_.name, of):
                    return 2
    elif (step_ := s) is not None:
        if (asReturn__1(step_) is not None):
            return 2
    return 0


# vec.sk:63
def cut__2(v, count):
    v.count = part__(all__8(v), 0, count).n


class Break__1(Thing__):
    __slots__ = ('name', 'value',)
    things__ = {}

    def __init__(self, name=None, value=None):
        self.name = name
        self.value = value

    def copy__(self):
        return Break__1(self.name, copy__1(self.value))

    def set__(self, x):
        self.name = x.name
        self.value = x.value


class Label__1(Thing__):
    __slots__ = ('used', 'passed', 'giving', 'gives', 'want', 'depth', 'called', 'into', 't', 'home',)
    things__ = {'gives': 0}

    def __init__(self, used=False, passed=False, giving=False, gives=None, want=None, depth=0, called=None, into=None, t=None, home=None):
        self.used = used
        self.passed = passed
        self.giving = giving
        self.gives = Vec__53() if gives is None else gives
        self.want = want
        self.depth = depth
        self.called = called
        self.into = into
        self.t = t
        self.home = home

    def copy__(self):
        return Label__1(self.used, self.passed, self.giving, self.gives.copy__(), self.want, self.depth, self.called, self.into, self.t, self.home)

    def set__(self, x):
        self.used = x.used
        self.passed = x.passed
        self.giving = x.giving
        self.gives.set__(x.gives)
        self.want = x.want
        self.depth = x.depth
        self.called = x.called
        self.into = x.into
        self.t = x.t
        self.home = x.home


class VLocal__1(Thing__):
    __slots__ = ('of',)
    things__ = {}

    def __init__(self, of=None):
        self.of = of

    def copy__(self):
        return VLocal__1(self.of)

    def set__(self, x):
        self.of = x.of


# program.sk:154
def asValue__6(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


class DoSay__1(Thing__):
    __slots__ = ('value',)
    things__ = {}

    def __init__(self, value=None):
        self.value = value

    def copy__(self):
        return DoSay__1(self.value)

    def set__(self, x):
        self.value = x.value


# typed.sk:1175
def asAct__1(is_, at):
    return Act__1(is_, at)


# steps.sk:37
def step___2(k, s, at):
    if is__2(s.word, b'when'):
        return choice__1(k, s, at)
    named_ = None
    then = Vec__36()
    other = Vec__36()
    test = value__1(k, s.test)
    while True:
        if (name := s.name) is not None:
            v = taken__1(k, test)
            if (v.t.kind != 7):
                raise Error__(error__6(name, b'an if names what may be none: this is a %. Is it % == ...?', array__([said__5(v.t), name.text])))
            x = fresh__1(k, name, to__1(v.t))
            add__13(x.holds, v.holds)
            named_ = x
            gives__360 = bound__1(k, array__([x]), s.body, then)
            break
        else:
            test = truth__1(test)
            gives__360 = block___1(k, s.body, then)
            break
        break
    leaves = gives__360
    while True:
        if (body := s.otherwise) is not None:
            gives__361 = block___1(k, body, other)
            break
        else:
            gives__361 = False
            break
        break
    others = gives__361
    made = DoIf__1(named=named_, test=test, then=taken__(then, Vec__36(), 0), other=taken__(other, Vec__36(), 0))
    return Done__1(asAct__2(made, at), (leaves and others))


# steps.sk:191
def step___3(k, s, at):
    got__362 = copy__1(s.high)
    if got__362 is None:
        return done__1(each__31(k, s, at))
    end = got__362
    two = peers__1(k, value__1(k, s.of), value__1(k, end), at)
    if (x := copy__2(two.a.known)) is not None:
        if (y := copy__2(two.b.known)) is not None:
            if isNumber__1(two.a):
                fits_ = (holds__1(int__1(6), x.copy__()) and holds__1(int__1(6), y.copy__()))
                t = (int__1(6) if fits_ else int__1(2))
                two.set__(Pair__1(given__1(k, two.a, t, two.a.at), given__1(k, two.b, t, two.b.at)))
    x = fresh__1(k, at__22(s.names, 0).v, two.a.t)
    x.fixed = True
    body = Vec__36()
    bound__1(k, array__([x]), s.body, body)
    return done__1(asAct__3(DoFor__1(named=x, low=two.a, high=two.b, body=taken__(body, Vec__36(), 0)), at))


# steps.sk:355
def step___4(k, s, at):
    test = None
    if (e := copy__1(s.test)) is not None:
        v = truth__1(value__1(k, e))
        if is__2(s.word, b'until'):
            v = with__1(asValue__9(VNot__1(), boolean__1(), at), v)
        test = v
    body = Vec__36()
    leaves = block___1(k, s.body, body)
    never = (leaves if is__2(s.word, b'do') else (test is None))
    return Done__1(asAct__4(DoLoop__1(word=s.word, test=test, body=taken__(body, Vec__36(), 0)), at), never)


# steps.sk:212
def step___5(k, s, at):
    body = Vec__36()
    steps = Vec__36()
    if block___1(k, s.body, body):
        raise Error__(error__3(at, b'this step is never done: what is under it always leaves'))
    for i in range(size__24(s.steps)):
        one_ = at__24(s.steps, i)
        pushBack__31(steps, step___1(k, one_, one_.at).act)
    for x in each__32(steps):
        if (asDoLocal__1(x) is not None):
            raise Error__(error__5(x.at, b'a step names nothing: % is to be there before it', x.at.text))
    return done__1(asAct__5(DoStep__1(body=taken__(body, Vec__36(), 0), steps=taken__(steps, Vec__36(), 0)), at))


# steps.sk:372
def step___6(k, s, at):
    body = Vec__36()
    if is__2(s.name, b'_'):
        leaves = block___1(k, s.body, body)
        return Done__1(asAct__6(DoBlock__1(name=s.name, label=None, body=taken__(body, Vec__36(), 0)), at), leaves)
    label = Label__1()
    leaves = labelled__1(k, s.name, s.body, at, label, body)
    if label.used:
        return done__1(asAct__6(DoBlock__1(name=s.name, label=label, body=taken__(body, Vec__36(), 0)), at))
    if (not label.passed):
        raise Error__(error__5(at, b'no break is of %', s.name))
    made = DoBlock__1(name=s.name, label=None, body=taken__(body, Vec__36(), 0))
    return Done__1(asAct__6(made, at), leaves)


# steps.sk:557
def step___7(k, s, at):
    label = left__1(k, s, at)
    if (e := copy__1(s.value)) is not None:
        return give__1(k, label, value__2(k, e, label.want), at)
    label.used = True
    return Done__1(asAct__7(DoBreak__1(label=label, value=None), at), True)


# steps.sk:336
def step___8(k, s, at):
    got__363 = k.of
    if got__363 is None:
        fatal__1(b'shiton: a yield of nobody')
    x = got__363
    return yields__1(k, value__2(k, s.value, x.result), at)


# steps.sk:588
def step___9(k, s, at):
    frame = frame__1(k)
    got__364 = copy__1(s.value)
    if got__364 is None:
        if (t := frame.result) is not None:
            if ((t is not nothing__1()) and (not isYielding__2(k))):
                raise Error__(error__6(at, b'% gives a %', array__([frame.name, said__5(t)])))
        if (not (frame.result is not None)):
            frame.result = nothing__1()
        return Done__1(asAct__8(DoReturn__1(value=None), at), True)
    e = got__364
    gives__1(k, at)
    return returns__1(k, value__2(k, e, frame.result), at)


# steps.sk:652
def step___10(k, s, at):
    got__365 = k.of
    if got__365 is None:
        fatal__1(b'shiton: a tail of nobody')
    x = got__365
    f = x.fn_
    if (not frame__1(k).named):
        raise Error__(error__3(at, b'this function has no name: no call is the last'))
    if f.yields:
        raise Error__(error__5(at, b'% yields: no call is the last', f.name))
    if (k.within != 0):
        raise Error__(error__2(at, array__([b'what this for goes through is not at its end: no call is the ', b'last'])))
    v = value__4(k, s.value, None, 1)
    if ((v.t is not x.result) or (v.throws_ and (not f.throws_))):
        raise Error__(error__6(at, b'a tail call gives what % does, a %: this is a %', array__([f.name, said__5(x.result), said__5(v.t)])))
    for arg in each__17(v.of):
        if isHolding__1(k.p, arg.t):
            lasts__1(k, arg.holds, 0, at, text__2(b'given to a tail call'), arg.t)
    for scope in each__33(k.scopes):
        for y in each__21(scope.of):
            if isOwner__1(k.p, y.t):
                raise Error__(error__5(at, b'% is destroyed after this call: it is not the last', y.name))
    return Done__1(asAct__9(DoTail__1(value=v), at), True)


# steps.sk:690
def step___11(k, s, at):
    return throws___1(k, value__1(k, s.value), at)


# steps.sk:702
def step___12(k, s, at):
    t = typeOf__3(k.p, s.of, k.letters)
    if (e := copy__1(s.value)) is not None:
        return done__1(new___1(k, at, t, given__1(k, value__2(k, e, t), t, e.at)))
    zeroed__1(k.p, t, at, filled__1(b'% is given no value', all__2(at.text)))
    return done__1(new___1(k, at, t, None))


# steps.sk:729
def step___13(k, s, at):
    return done__1(apart__3(k, s, at, some__1(value__1(k, s.value))))


# steps.sk:831
def step___14(k, s, at):
    e = s.value
    if is__2(s.op, b'='):
        if (name := asName__1(s.to)) is not None:
            if isNew__1(k, name.name):
                v = taken__1(k, value__1(k, e))
                while True:
                    if (v.t.kind == 16):
                        gives__366 = functionOf__1(k, v)
                        break
                    else:
                        gives__366 = concrete__1(k, v)
                        break
                    break
                v = gives__366
                return done__1(new___1(k, s.to.at, v.t, v))
            if is__2(name.name, b'_'):
                v = concrete__1(k, taken__1(k, some__1(value__1(k, e))))
                return done__1(new___1(k, s.to.at, v.t, v))
    place = target__2(k, s.to)
    t = place.t
    if is__2(s.op, b'='):
        v = given__1(k, value__2(k, e, t), t, e.at)
        put__19(k, place, v, at)
        return done__1(asAct__10(DoAssign__1(to=place, value=v), at))
    want = None
    if ((not is__2(s.op, b'<<=')) and (not is__2(s.op, b'>>='))):
        want = t
    return done__1(change__1(k, place, s.op, value__2(k, e, want), at))


# steps.sk:966
def step___15(k, s, at):
    v = value__1(k, s.value)
    if ((((not (asVCall__1(v.is_) is not None)) and (not (asVCallOfC__1(v.is_) is not None))) and (not (asVThrough__1(v.is_) is not None))) and (not (asVRaise__1(v.is_) is not None))):
        raise Error__(error__3(at, b'this says nothing by itself'))
    return Done__1(asAct__1(DoSay__1(value=v), at), (v.t.kind == 18))


# steps.sk:981
def step___16(k, s, unread__367):
    got__368 = valueOf__1(s.of)
    if got__368 is None:
        fatal__1(b'shiton: an else of nothing')
    e = got__368
    at = s.of.at
    v = value__4(k, e, None, 1)
    if ((not v.throws_) and (v.t.kind == 7)):
        v = taken__1(k, v)
    if ((not v.throws_) and (v.t.kind != 7)):
        raise Error__(error__3(e.at, b'this neither throws nor may be none: there is no else'))
    if (name := s.error) is not None:
        if (not v.throws_):
            raise Error__(error__3(name, b'null says nothing of why it is'))
    t = (v.t if v.throws_ else there__1(v.t))
    made = DoOtherwise__1(value=v, got=holding__1(asValue__26(VGot__1(), t, v.at), v.holds))
    then = leaving__2(k, s.of, made.got, at)
    while True:
        if (name := s.error) is not None:
            x = fresh__1(k, name, int__1(2))
            made.error = x
            gives__369 = bound__1(k, array__([x]), s.body, made.body)
            break
        else:
            gives__369 = block___1(k, s.body, made.body)
            break
        break
    leaves = gives__369
    if ((not leaves) and (not (asSay__1(s.of) is not None))):
        raise Error__(error__7(s.of.first, array__([b'this else goes on, and there is no % then: it returns, ', b'throws or breaks']), nameIn__1(s.of)))
    if (of := copy__5(then)) is not None:
        made.then = of.act.copy__()
        return Done__1(asAct__11(made, at), of.leaves)
    afterElse__1(k, s, made)
    return done__1(asAct__11(made, at))


# steps.sk:318
def step___17(k, s, at):
    frame = frame__1(k)
    v = taken__1(k, value__1(k, s.value))
    if (not isNumber__1(v)):
        v = concrete__1(k, v)
    if (here_ := frame.here) is not None:
        add__13(here_.holds, v.holds)
        if isHolding__1(k.p, v.t):
            lasts__1(k, v.holds, (n__ if -2147483648 <= (n__ := here_.depth) <= 2147483647 else over__()), at, text__2(b'given by a for'), v.t)
    made = DoYield__1(value=v)
    frame.puts = made
    return done__1(asAct__12(made, at))


# vec.sk:26
def room__32(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__43(v, count):
    while True:
        gives__370 = max__1(room__32(v), 4)
        break
        break
    room_ = gives__370
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Act__1(), Act__1.copy__)


class If__1(Thing__):
    __slots__ = ('word', 'name', 'test', 'body', 'other', 'otherwise',)
    things__ = {'test': 0}

    def __init__(self, word=None, name=None, test=None, body=None, other=None, otherwise=None):
        self.word = word
        self.name = name
        self.test = Expr__1() if test is None else test
        self.body = body
        self.other = other
        self.otherwise = otherwise

    def copy__(self):
        return If__1(self.word, self.name, self.test.copy__(), self.body, self.other, self.otherwise)

    def set__(self, x):
        self.word = x.word
        self.name = x.name
        self.test.set__(x.test)
        self.body = x.body
        self.other = x.other
        self.otherwise = x.otherwise


# vec.sk:86
def pop__4(v):
    if (not (v.count != 0)):
        return None
    v.count = (n__ if 0 <= (n__ := v.count - 1) else over__())
    return (s__371 := array__(v.items.a)).a[s__371.o + (n__ if (n__ := v.count) < s__371.n else outside__(n__, s__371.n))]


# vec.sk:11
def all__57(v):
    return part__(array__(v.items.a), 0, v.count)


class Holds__1(Thing__):
    __slots__ = ('of',)
    things__ = {'of': 0}

    def __init__(self, of=None):
        self.of = Vec__47() if of is None else of

    def copy__(self):
        return Holds__1(self.of.copy__())

    def set__(self, x):
        self.of.set__(x.of)


# vec.sk:117
def each__24(v):
    for i in range(size__39(v)):
        yield at__73(v, i).copy__()


# vec.sk:26
def room__33(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__44(v, count):
    while True:
        gives__372 = max__1(room__33(v), 4)
        break
        break
    room_ = gives__372
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Hold__1(), Hold__1.copy__)


# vec.sk:26
def room__34(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__45(v, count):
    while True:
        gives__373 = max__1(room__34(v), 4)
        break
        break
    room_ = gives__373
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Late__1(), Late__1.copy__)


# types.sk:282
def lettersOf__1(t):
    if (t.kind == 12):
        yield t.name
    for x in each__15(t.of):
        for name in lettersOf__1(x):
            yield name


# check.sk:442
def mayChange__1(t, name):
    if ((t.kind != 6) and (t.kind != 8)):
        return False
    return (t.changes and says__3(t, name))


# vec.sk:11
def all__58(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:11
def all__59(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:11
def all__60(v):
    return part__(array__(v.items.a), 0, v.count)


# map.sk:57
def which__19(m, key):
    if (not (size__3(m.slots) != 0)):
        return None
    h = hash__4(key)
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__1(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__1(m.slots, at).v - 1) else over__())
        e = at__62(m.entries, i)
        if ((e.hash_ == h) and same__5(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


class Keyed__14(Thing__):
    __slots__ = ('key', 'value', 'hash_',)
    things__ = {}

    def __init__(self, key=None, value=None, hash_=0):
        self.key = key
        self.value = value
        self.hash_ = hash_

    def copy__(self):
        return Keyed__14(self.key, self.value, self.hash_)

    def set__(self, x):
        self.key = x.key
        self.value = x.value
        self.hash_ = x.hash_


# vec.sk:113
def at__62(v, i):
    return (s__374 := all__72(v)).a[s__374.o + (n__ if (n__ := i) < s__374.n else outside__(n__, s__374.n))]


# types.sk:248
def isSigned__1(t):
    return ((s__375 := all__2(t.name)).a[s__375.o + (n__ if (n__ := 0) < s__375.n else outside__(n__, s__375.n))] == 105)


# go.sk:223
def isNil__1(t):
    return ((t.kind == 7) and (to__1(t).kind == 6))


# go.sk:204
def structAs__1(g, t):
    if is__2(t.name, b'Any'):
        return text__2(b'any')
    if is__2(t.name, b'Array'):
        return filled__2(b'[]%', array__([goType__1(g, to__1(t))]))
    if (layout__1(g.p, t) is not None):
        got__376 = g.at
        if got__376 is None:
            fatal__1(b"shiton: a struct of C's, nowhere")
        at = got__376
        raise Error__(no__1(at, b"%, a struct of C's", said__5(t)))
    name = once__1(g, t.name)
    pushBack__16(g.todo, Todo__1(name, t, None, None))
    put__17(g.types, t, name)
    return name


# map.sk:94
def find__15(m, key):
    got__377 = which__19(m, key)
    if got__377 is None:
        return None
    i = got__377
    return Field__(at__74(m.entries, i), 'value')


# map.sk:123
def add__16(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__54(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__3(m.slots) * 3) <= 4294967295 else over__())):
        grow__55(m)
    slot__14(m, e.hash_, size__54(m.entries))
    pushBack__45(m.entries, e.copy__())


# typed.sk:1191
def does__2(o, s):
    if (x := asDoIf__1(s)) is not None:
        does__20(o, x)
        return
    if (x := asDoFor__1(s)) is not None:
        does__21(o, x)
        return
    if (x := asDoEach__1(s)) is not None:
        does__22(o, x)
        return
    if (x := asDoLoop__1(s)) is not None:
        does__23(o, x)
        return
    if (x := asDoStep__1(s)) is not None:
        does__24(o, x)
        return
    if (x := asDoBlock__1(s)) is not None:
        does__25(o, x)
        return
    if (x := asDoBreak__1(s)) is not None:
        does__26(o, x)
        return
    if (x := asDoYield__1(s)) is not None:
        does__27(o, x)
        return
    if (x := asDoReturn__1(s)) is not None:
        does__28(o, x)
        return
    if (x := asDoTail__1(s)) is not None:
        does__29(o, x)
        return
    if (x := asDoThrow__1(s)) is not None:
        does__30(o, x)
        return
    if (x := asDoLocal__1(s)) is not None:
        does__31(o, x)
        return
    if (x := asDoNames__1(s)) is not None:
        does__32(o, x)
        return
    if (x := asDoAssign__1(s)) is not None:
        does__33(o, x)
        return
    if (x := asDoChange__1(s)) is not None:
        does__34(o, x)
        return
    if (x := asDoSay__1(s)) is not None:
        does__35(o, x)
        return
    if (x := asDoOtherwise__1(s)) is not None:
        does__36(o, x)
        return
    fatal__1(b'sk: a Act of none')


# typed.sk:1059
def asDoIf__1(u):
    return as__(u.is_, DoIf__1)


# python.sk:352
def box__3(y, s):
    box__20(y, s.test)
    box__1(y, all__73(s.then))
    box__1(y, all__73(s.other))


# typed.sk:1067
def asDoFor__1(u):
    return as__(u.is_, DoFor__1)


# python.sk:358
def box__4(y, s):
    box__20(y, s.low)
    box__20(y, s.high)
    box__1(y, all__73(s.body))


# typed.sk:1075
def asDoEach__1(u):
    return as__(u.is_, DoEach__1)


# python.sk:364
def box__5(y, s):
    box__20(y, s.of)
    box__1(y, all__73(s.body))


# typed.sk:1083
def asDoLoop__1(u):
    return as__(u.is_, DoLoop__1)


# python.sk:369
def box__6(y, s):
    box__21(y, s.test)
    box__1(y, all__73(s.body))


# typed.sk:1091
def asDoStep__1(u):
    return as__(u.is_, DoStep__1)


# python.sk:374
def box__7(y, s):
    box__1(y, all__73(s.body))
    box__1(y, all__73(s.steps))


# typed.sk:1099
def asDoBlock__1(u):
    return as__(u.is_, DoBlock__1)


# python.sk:397
def box__8(y, s):
    box__1(y, all__73(s.body))


# typed.sk:1107
def asDoBreak__1(u):
    return as__(u.is_, DoBreak__1)


# python.sk:398
def box__9(y, s):
    box__21(y, s.value)


# typed.sk:1115
def asDoYield__1(u):
    return as__(u.is_, DoYield__1)


# python.sk:399
def box__10(y, s):
    box__20(y, s.value)


# typed.sk:1123
def asDoReturn__1(u):
    return as__(u.is_, DoReturn__1)


# python.sk:400
def box__11(y, s):
    box__21(y, s.value)


# typed.sk:1131
def asDoTail__1(u):
    return as__(u.is_, DoTail__1)


# python.sk:401
def box__12(y, s):
    box__20(y, s.value)


# typed.sk:1139
def asDoThrow__1(u):
    return as__(u.is_, DoThrow__1)


# python.sk:402
def box__13(y, s):
    box__20(y, s.value)


# typed.sk:1147
def asDoLocal__1(u):
    return as__(u.is_, DoLocal__1)


# python.sk:403
def box__14(y, s):
    box__21(y, s.value)


# typed.sk:1155
def asDoNames__1(u):
    return as__(u.is_, DoNames__1)


# python.sk:404
def box__15(y, s):
    box__20(y, s.value)


# typed.sk:1163
def asDoAssign__1(u):
    return as__(u.is_, DoAssign__1)


# python.sk:387
def box__16(y, s):
    box__20(y, s.to)
    box__20(y, s.value)


# typed.sk:1171
def asDoChange__1(u):
    return as__(u.is_, DoChange__1)


# python.sk:392
def box__17(y, s):
    box__20(y, s.to)
    box__20(y, s.value)


# typed.sk:1179
def asDoSay__1(u):
    return as__(u.is_, DoSay__1)


# python.sk:405
def box__18(y, s):
    box__20(y, s.value)


# typed.sk:1187
def asDoOtherwise__1(u):
    return as__(u.is_, DoOtherwise__1)


# python.sk:379
def box__19(y, s):
    box__20(y, s.value)
    box__1(y, all__73(s.body))
    if (then := copy__6(s.then)) is not None:
        box__2(y, then)


# python.sk:1488
def does__3(y, s):
    conditional__1(y, s, b'if')


# python.sk:1578
def does__4(y, s):
    two = several__1(y, array__([s.low, s.high]))
    from_ = filled__2(b'%, ', array__([at__11(two.of, 0).v]))
    if is__2(at__11(two.of, 0).v, b'0'):
        from_ = text__2(b'')
    head = filled__2(b'for % in range(%%):', array__([target__1(y, s.named), from_, at__11(two.of, 1).v]))
    level__1(y, head, None, all__73(s.body), array__([s.named]), None, None)


# python.sk:1589
def does__5(y, s):
    of = py__1(y, s.of)
    if s.of.throws_:
        raised__1(y)
    names = Vec__2()
    for x in each__21(s.named):
        pushBack__2(names, target__1(y, x))
    head = filled__2(b'for % in %:', array__([listed__1(all__8(names)), of]))
    level__1(y, head, None, all__73(s.body), all__60(s.named), None, None)


# python.sk:1604
def does__6(y, s):
    always = text__2(b'while True:')
    if is__2(s.word, b'do'):
        level__1(y, always, None, all__73(s.body), array__([]), None, s.test)
        return
    head = always
    first = None
    if (test := s.test) is not None:
        if hasSteps__1(test):
            first = test
        else:
            head = filled__2(b'while %:', array__([py__1(y, test)]))
    level__1(y, head, None, all__73(s.body), array__([]), first, None)


# python.sk:1623
def does__7(y, s):
    steps__1(y, all__73(s.body))
    steps__1(y, all__73(s.steps))


# python.sk:1628
def does__8(y, s):
    if (s.label is None):
        steps__1(y, all__73(s.body))
        return
    level__1(y, text__2(b'while True:'), s.label, all__73(s.body), array__([]), None, None)


# python.sk:1636
def does__9(y, s):
    label = s.label
    if (v := s.value) is not None:
        if (into := label.into) is not None:
            if (t := label.t) is not None:
                while True:
                    if isNumber__1(v):
                        gives__378 = numbered__1(v, t)
                        break
                    else:
                        gives__378 = v
                        break
                    break
                of = gives__378
                say__5(y, b'% = %', array__([into, given__5(y, of)]))
    levels = y.frame.levels
    last = (n__ if 0 <= (n__ := size__55(levels) - 1) else over__())
    at = last
    while (at__75(levels, at).v.label is not label):
        at = (n__ if 0 <= (n__ := at - 1) else over__())
    if (at < last):
        to_ = at__75(levels, at).v
        if (to_.out is None):
            to_.out = named__4(y, b'out')
        got__379 = to_.out
        if got__379 is None:
            fatal__1(b'shiton: a loop that is left, and no name')
        out = got__379
        say__6(y, b'% = True', out)
        for i in range((n__ if (n__ := at + 1) <= 4294967295 else over__()), size__55(levels)):
            put__20(at__75(levels, i).v.through, out)
    say__7(y, b'break')


# python.sk:1669
def does__10(y, s):
    say__6(y, b'yield %', given__5(y, s.value))


# python.sk:1672
def does__11(y, s):
    if (v := s.value) is not None:
        say__6(y, b'return %', given__5(y, v))
    else:
        say__7(y, b'return')


# python.sk:1679
def does__12(y, s):
    say__6(y, b'return %', given__5(y, s.value))


# python.sk:1682
def does__13(y, s):
    raised__1(y)
    say__6(y, b'raise Error__(%)', py__1(y, s.value))


# python.sk:1400
def does__14(y, s):
    x = s.named
    while True:
        if (v := s.value) is not None:
            gives__380 = given__5(y, v)
            break
        else:
            gives__380 = zero__1(y, x.t)
            break
        break
    value = gives__380
    form = (b'% = Box__(%)' if x.boxed else b'% = %')
    say__5(y, form, array__([target__1(y, x), value]))
    x.home = y.frame
    pushBack__17(y.fresh, x)


# python.sk:1413
def does__15(y, s):
    value = given__5(y, s.value)
    names = Vec__2()
    for x in each__21(s.named):
        pushBack__2(names, target__1(y, x))
    say__5(y, b'% = %', array__([listed__1(all__8(names)), value]))
    for x in each__21(s.named):
        boxes__1(y, x)
    append__11(y.fresh, all__60(s.named))


# python.sk:1429
def does__16(y, s):
    place = s.to
    thing = isThing__1(place.t)
    ends_ = ends__3(y.p, place.t)
    v = given__5(y, s.value)
    local_ = asVLocal__1(place.is_)
    if ((ends_ or hasSteps__1(place)) or ((thing and (local_ is None)) and (not (isIdle__1(place) and isIdle__1(s.value))))):
        v = kept__1(y, v, b't')
    while True:
        if (x := local_) is not None:
            gives__381 = local__2(y, x.of, (not thing))
            break
        else:
            gives__381 = py__1(y, place)
            break
        break
    to_ = gives__381
    if ends_:
        say__8(y, ended__1(y, place.t, to_))
    if (not thing):
        say__5(y, b'% = %', array__([to_, v]))
    elif (place.t.kind == 5):
        say__5(y, b'%.set__(%)', array__([to_, v]))
    else:
        say__5(y, b'put__(%, %, %)', array__([to_, v, said__4(num__2(depth__1(place.t)))]))


# python.sk:1461
def does__17(y, s):
    place = s.to
    by = py__1(y, s.value)
    if (not isIdle__1(s.value)):
        by = kept__1(y, by, b't')
    while True:
        if (x := asVLocal__1(place.is_)) is not None:
            gives__382 = local__2(y, x.of, True)
            break
        elif (isIdle__1(place) and (not hasIndex__1(place))):
            gives__382 = py__1(y, place)
            break
        else:
            gives__382 = filled__2(b'%.v', array__([kept__1(y, whereIs__1(y, place), b'p')]))
            break
        break
    to_ = gives__382
    say__5(y, b'% = %', array__([to_, operated__1(s.op, place.t, to_, by, copy__2(s.value.known))]))


# python.sk:1478
def does__18(y, s):
    t = s.value.t
    of = py__1(y, s.value)
    if (((t is not nothing__1()) and (t.kind != 18)) and ends__3(y.p, t)):
        say__8(y, ended__1(y, t, of))
    else:
        say__8(y, of)


# python.sk:1688
def does__19(y, s):
    v = s.value
    got = named__4(y, b'got')
    got__383 = asVGot__1(s.got.is_)
    if got__383 is None:
        fatal__1(b'shiton: an else of nothing')
    told = got__383
    told.text = got
    vars_ = Vec__35()
    if v.throws_:
        all_ = several__1(y, all__63(v.of))
        idle = areIdle__1(all__63(v.of))
        for i in range(size__36(v.of)):
            if ((not idle) and (not isSame__2(at__67(v.of, i).v))):
                at__11(all_.of, i).v = kept__1(y, at__11(all_.of, i).v, b't')
        call_ = called__3(y, v, all__8(all_.of))
        error = named__4(y, b'e')
        say__7(y, b'try:')
        say__5(y, b'    % = %', array__([got, call_]))
        say__6(y, b'except Error__ as %:', error)
        if (x := s.error) is not None:
            say__5(y, b'    % = %.error', array__([target__1(y, x), error]))
            pushBack__17(vars_, x)
    else:
        say__5(y, b'% = %', array__([got, given__5(y, v)]))
        say__6(y, b'if % is None:', got)
        told.text = whatIs__1(v.t, got)
    under__2(y, all__73(s.body), all__24(vars_))
    if (then := copy__6(s.then)) is not None:
        does__1(y, then)
    elif ((v.t is not nothing__1()) and ends__3(y.p, v.t)):
        say__7(y, b'else:')
        say__6(y, b'    %', ended__1(y, v.t, py__1(y, s.got)))


# core.sk:160
def each__25(s):
    for i in range(s.n):
        yield s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))]


# python.sk:577
def local__2(y, x, changed):
    name = orElse__1(x.called, own__2(y, x.name))
    if x.boxed:
        return filled__2(b'%.v', array__([name]))
    if (changed and (as__(x.home, PyFrame__1) is not y.frame)):
        put__20(y.frame.outer, name)
    return name


# python.sk:113
def noPython__1(at, what, of):
    return error__5(at, b'the Python %', filled__2(what, of))


# vec.sk:18
def all__61(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__35(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__46(v, count):
    while True:
        gives__384 = max__1(room__35(v), 4)
        break
        break
    room_ = gives__384
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Keyed__10(), Keyed__10.copy__)


# parse.sk:781
def within__1(p, name, gives):
    pushBack__46(p.blocks, Around__1(name, gives))
    body = under__1(p, True, gives)
    pop__6(p.blocks)
    return body


# tree.sk:366
def asExpr__7(is_, at):
    return Expr__1(is_, at)


# tree.sk:358
def asExpr__8(is_, at):
    return Expr__1(is_, at)


# tree.sk:326
def asExpr__9(is_, at):
    return Expr__1(is_, at)


# parse.sk:604
def args__1(p):
    args = Args__1()
    need__1(p, b'(')
    while (not takes__2(p, b')')):
        pushBack__37(args.of, argument__1(p))
        if sees__1(p, b'for'):
            if (size__45(args.of) > 1):
                raise Error__(error__1(now__1(p), b'what a for gives is in brackets of its own when it %', b'is not all that is given: f(a, (x for x in y))'))
            t__385 = gathered__1(p, at__65(args.of, 0).copy__())
            at__65(args.of, 0).set__(t__385)
            need__1(p, b')')
            return args
        if (not sees__1(p, b')')):
            need__1(p, b',')
    return args


# parse.sk:629
def argument__1(p):
    if (not sees__1(p, b'fn')):
        return expression__1(p)
    p.inside = (n__ if (n__ := p.inside + 1) <= 4294967295 else over__())
    made = made__1(p)
    p.inside = (n__ if 0 <= (n__ := p.inside - 1) else over__())
    return made.copy__()


# parse.sk:513
def gathered__1(p, item):
    all_ = Gather__1(item=item.copy__())
    token = now__1(p)
    under = None
    while (not sees__1(p, b')')):
        head = now__1(p)
        body = Body__1()
        while True:
            if takes__2(p, b'for'):
                gives__386 = through__1(p, body)
                break
            elif takes__2(p, b'if'):
                gives__386 = tested__1(p, body)
                break
            else:
                raise Error__(error__11(head, b'what a for gives goes on with a for or an if, or ends: % %', b"')' is needed here, not", all__2(said__6(head))))
            break
        head_ = gives__386
        pushBack__35(all_.heads, head_.copy__())
        if (around := under) is not None:
            pushBack__35(around.steps, head_.copy__())
            around.chains = True
        under = body
    if (last := under) is not None:
        pushBack__35(last.steps, asStep__11(Put__1(value=item.copy__()), token, token))
    return asExpr__16(all_, token)


# tree.sk:262
def asExpr__10(is_, at):
    return Expr__1(is_, at)


# tree.sk:270
def asExpr__11(is_, at):
    return Expr__1(is_, at)


# tree.sk:278
def asExpr__12(is_, at):
    return Expr__1(is_, at)


# tree.sk:350
def asExpr__13(is_, at):
    return Expr__1(is_, at)


# parse.sk:240
def flag__1(p):
    if (not says__1(ahead__1(p, 1), b'.')):
        raise Error__(error__3(now__1(p), b'sk is what the flags of the compiler are said by, sk.gc'))
    p.i = (n__ if (n__ := p.i + 2) <= 4294967295 else over__())
    name = name__1(p).text
    put__4(G__.flagsAsked, name, True)
    return filled__1(b'sk.%', all__2(name))


# parse.sk:593
def explicit__1(p, types):
    if (not sees__1(p, b'<')):
        return False
    t__389 = p
    def make__387():
        need__1(p, b'<')
        all_ = shapes__1(p)
        swap__(types, all_, 0)
        return (((sees__1(p, b'(') or sees__1(p, b':')) or sees__1(p, b'fn')) or sees__1(p, b'new'))
    return tried__1(t__389, make__387)


# parse.sk:577
def called__2(p, on, name, types, at):
    while True:
        if sees__1(p, b'('):
            gives__390 = args__1(p)
            break
        else:
            gives__390 = Args__1()
            break
        break
    args = gives__390
    return asExpr__6(Call__1(on=copy__1(on), name=name, types=taken__(types, Vec__34(), 0), args=args), at)


# tree.sk:294
def asExpr__14(is_, at):
    return Expr__1(is_, at)


# tree.sk:302
def asExpr__15(is_, at):
    return Expr__1(is_, at)


# parse.sk:1154
def condition__1(p, at, chained):
    body = Body__1()
    head_ = tested__1(p, body)
    fill__1(p, body, False, False)
    other = now__1(p)
    if (not says__1(other, b'else')):
        return head_.copy__()
    if (chained or (body.chains and hasBody__1(at__76(body.steps, 0)))):
        raise Error__(error__1(other, b'an else after headers in a row: of which? Give the if a %', b'block of its own'))
    p.i = (n__ if (n__ := p.i + 1) <= 4294967295 else over__())
    if (if_ := asIf__1(head_)) is not None:
        if_.other = other
        if_.otherwise = under__1(p, True, True)
    return head_.copy__()


# parse.sk:1112
def through__1(p, body):
    at = at__54(p.tokens, (n__ if 0 <= (n__ := p.i - 1) else over__())).v
    names = Vec__9()
    pushBack__11(names, name__1(p))
    while takes__2(p, b','):
        pushBack__11(names, name__1(p))
    need__1(p, b'in')
    of = expression__1(p)
    high = None
    if takes__2(p, b'..'):
        if (size__22(names) > 1):
            raise Error__(error__3(at__54(names, 1).v, b'a range gives one number at a time'))
        high = expression__1(p)
    return asStep__12(For__1(names=taken__(names, Vec__9(), 0), of=of.copy__(), high=copy__1(high), body=body), at, at)


class Loop__1(Thing__):
    __slots__ = ('word', 'test', 'body', 'close',)
    things__ = {}

    def __init__(self, word=None, test=None, body=None, close=None):
        self.word = word
        self.test = test
        self.body = body
        self.close = close

    def copy__(self):
        return Loop__1(self.word, copy__1(self.test), self.body, self.close)

    def set__(self, x):
        self.word = x.word
        self.test = x.test
        self.body = x.body
        self.close = x.close


# tree.sk:659
def asStep__1(is_, at, first):
    return Step__1(is_, at, first)


# parse.sk:907
def stepping__1(p):
    steps = Vec__46()
    while ((not (size__24(steps) != 0)) or takes__2(p, b',')):
        first = now__1(p)
        of = expression__1(p)
        op = now__1(p)
        if isAssign__1(op):
            p.i = (n__ if (n__ := p.i + 1) <= 4294967295 else over__())
            given = Assign__1(op=op.text, to=of.copy__(), value=expression__1(p))
            pushBack__35(steps, asStep__10(given, op, first))
        else:
            pushBack__35(steps, asStep__9(Say__1(value=of.copy__()), first, first))
    return taken__(steps, Vec__46(), 0)


class Stepping__1(Thing__):
    __slots__ = ('steps', 'body',)
    things__ = {'steps': 0}

    def __init__(self, steps=None, body=None):
        self.steps = Vec__46() if steps is None else steps
        self.body = body

    def copy__(self):
        return Stepping__1(self.steps.copy__(), self.body)

    def set__(self, x):
        self.steps.set__(x.steps)
        self.body = x.body


# tree.sk:667
def asStep__2(is_, at, first):
    return Step__1(is_, at, first)


class Block__1(Thing__):
    __slots__ = ('name', 'body',)
    things__ = {}

    def __init__(self, name=None, body=None):
        self.name = name
        self.body = body

    def copy__(self):
        return Block__1(self.name, self.body)

    def set__(self, x):
        self.name = x.name
        self.body = x.body


# tree.sk:675
def asStep__3(is_, at, first):
    return Step__1(is_, at, first)


# parse.sk:1055
def leaving__1(p, at):
    named = ((now__1(p).kind == 1) and (around__1(p, all__2(now__1(p).text)) is not None))
    nameless = (around__1(p, bytesOf__(b'')) is not None)
    i = size__44(p.blocks)
    while (((i > p.others) and (not named)) and (not nameless)):
        i = (n__ if 0 <= (n__ := i - 1) else over__())
        if at__77(p.blocks, i).gives:
            raise Error__(error__10(at, b'this block has a name, and its break says it: break %, %', all__2(at__77(p.blocks, i).name), bytesOf__(b'and what it gives')))
    while True:
        if (named or (not nameless)):
            gives__391 = name__1(p).text
            break
        else:
            gives__391 = text__2(b'')
            break
        break
    name = gives__391
    while True:
        if (of := around__1(p, all__2(name))) is not None:
            gives__392 = of.gives
            break
        else:
            gives__392 = False
            break
        break
    gives = gives__392
    if (not gives):
        ends__2(p)
        return asStep__13(Break__1(name=name, value=None), at, at)
    if over__1(p):
        raise Error__(error__3(at, b'this break gives no value, and its block is one'))
    return otherwise__1(p, asStep__13(Break__1(name=name, value=apart__2(p, at)), at, at), True)


# parse.sk:801
def apart__2(p, at):
    of = value__3(p)
    if (last := ending__3(of)) is not None:
        raise Error__(error__10(last.word, b'each way of a block may % by itself: there is no value %', all__2(at.text), bytesOf__(b'for it to give')))
    return of.copy__()


# tree.sk:691
def asStep__4(is_, at, first):
    return Step__1(is_, at, first)


# parse.sk:1091
def otherwise__1(p, of, says):
    if (((not says) or ended__2(p)) or (not takes__2(p, b'else'))):
        end__2(p)
        return of.copy__()
    error = None
    then = ahead__1(p, 1)
    if (((now__1(p).kind == 1) and (not now__1(p).word)) and (says__1(then, b':') or ((then.kind == 1) and (not (then.binds != 0))))):
        error = name__1(p)
    body = under__1(p, True, False)
    return asStep__14(Otherwise__1(of=of.copy__(), error=error, body=body), of.first, of.first)


class Return__1(Thing__):
    __slots__ = ('value',)
    things__ = {}

    def __init__(self, value=None):
        self.value = value

    def copy__(self):
        return Return__1(copy__1(self.value))

    def set__(self, x):
        self.value = x.value


# tree.sk:699
def asStep__5(is_, at, first):
    return Step__1(is_, at, first)


class Tail__1(Thing__):
    __slots__ = ('value',)
    things__ = {'value': 0}

    def __init__(self, value=None):
        self.value = Expr__1() if value is None else value

    def copy__(self):
        return Tail__1(self.value.copy__())

    def set__(self, x):
        self.value.set__(x.value)


# tree.sk:707
def asStep__6(is_, at, first):
    return Step__1(is_, at, first)


class Throw__1(Thing__):
    __slots__ = ('value',)
    things__ = {'value': 0}

    def __init__(self, value=None):
        self.value = Expr__1() if value is None else value

    def copy__(self):
        return Throw__1(self.value.copy__())

    def set__(self, x):
        self.value.set__(x.value)


# tree.sk:715
def asStep__7(is_, at, first):
    return Step__1(is_, at, first)


class Local__1(Thing__):
    __slots__ = ('name', 'of', 'value',)
    things__ = {'of': 0}

    def __init__(self, name=None, of=None, value=None):
        self.name = name
        self.of = Shape__1() if of is None else of
        self.value = value

    def copy__(self):
        return Local__1(self.name, self.of.copy__(), copy__1(self.value))

    def set__(self, x):
        self.name = x.name
        self.of.set__(x.of)
        self.value = x.value


# tree.sk:723
def asStep__8(is_, at, first):
    return Step__1(is_, at, first)


# parse.sk:1023
def names__1(p, left, at):
    all_ = Vec__52()
    pushBack__37(all_, left.copy__())
    while takes__2(p, b','):
        pushBack__37(all_, expression__1(p))
    names = Vec__9()
    for e in each__34(all_):
        if (not (asName__1(e) is not None)):
            raise Error__(error__3(e.at, b'a value of several is given to names'))
        pushBack__11(names, e.at)
    need__1(p, b'=')
    return otherwise__1(p, asStep__15(Names__1(names=taken__(names, Vec__9(), 0), value=value__3(p)), at, at), True)


# parse.sk:893
def isAssign__1(t):
    if (t.kind != 5):
        return False
    for op in split__1(bytesOf__(G__.assigns), 32):
        if same__4(t.text, op):
            return True
    return False


class Say__1(Thing__):
    __slots__ = ('value',)
    things__ = {'value': 0}

    def __init__(self, value=None):
        self.value = Expr__1() if value is None else value

    def copy__(self):
        return Say__1(self.value.copy__())

    def set__(self, x):
        self.value.set__(x.value)


# tree.sk:747
def asStep__9(is_, at, first):
    return Step__1(is_, at, first)


# tree.sk:739
def asStep__10(is_, at, first):
    return Step__1(is_, at, first)


# vec.sk:26
def room__36(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__47(v, count):
    while True:
        gives__393 = max__1(room__36(v), 4)
        break
        break
    room_ = gives__393
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Step__1(), Step__1.copy__)


# vec.sk:18
def all__62(v):
    return part__(array__(v.items.a), 0, v.count)


class Vec__51(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__51(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# vec.sk:26
def room__37(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__48(v, count):
    while True:
        gives__394 = max__1(room__37(v), 4)
        break
        break
    room_ = gives__394
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Part__1(), Part__1.copy__)


class Vec__52(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__52(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# vec.sk:26
def room__38(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__49(v, count):
    while True:
        gives__395 = max__1(room__38(v), 4)
        break
        break
    room_ = gives__395
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Expr__1(), Expr__1.copy__)


# check.sk:904
def truth__1(v):
    some__1(v)
    if (v.t is boolean__1()):
        return v
    if ((v.t.kind == 0) or (v.t.kind == 7)):
        made = with__1(asValue__27(VTruth__1(), boolean__1(), v.at), v)
        if (n := copy__2(v.known)) is not None:
            made.known = num__3((not isZero__1(n.copy__())))
        return made
    raise Error__(error__5(v.at, b'a condition is a bool, a number or what may be none, not %', article__2(v.t)))


class VLogic__1(Thing__):
    __slots__ = ('op',)
    things__ = {}

    def __init__(self, op=None):
        self.op = op

    def copy__(self):
        return VLogic__1(self.op)

    def set__(self, x):
        self.op = x.op


# program.sk:154
def asValue__7(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# source.sk:244
def bindsOf__1(op):
    got__396 = get__12(G__.known, op)
    if got__396 is None:
        return 0
    return got__396


# check.sk:2044
def comparison__1(k, op, a, b, at):
    if (isNumeric__1(a.t) and isNumeric__1(b.t)):
        two = peers__1(k, a, b, at)
        if (x := copy__2(two.a.known)) is not None:
            if (y := copy__2(two.b.known)) is not None:
                return constant__1(num__3(isRight__1(op, x.copy__(), y.copy__())), boolean__1(), at)
        made = asValue__28(VCompare__1(op=op), boolean__1(), at)
        return with__1(with__1(made, concrete__1(k, two.a)), concrete__1(k, two.b))
    if (is__2(op, b'==') or is__2(op, b'!=')):
        s = there__1(a.t)
        t = there__1(b.t)
        nulls = (((((s.kind == 14) or (t.kind == 14)) and (s is not t)) and ((a.t.kind == 7) or (a.t.kind == 14))) and ((b.t.kind == 7) or (b.t.kind == 14)))
        pointers = (((s.kind == 6) and (t.kind == 6)) and (to__1(s) is to__1(t)))
        if (((pointers or nulls) or ((s is t) and isFnOfC__1(s))) or ((a.t is boolean__1()) and (b.t is boolean__1()))):
            return with__1(with__1(asValue__28(VCompare__1(op=op), boolean__1(), at), a), b)
    raise Error__(error__6(at, b'no % of % and %', array__([op, article__2(a.t), article__2(b.t)])))


class VBinary__1(Thing__):
    __slots__ = ('op',)
    things__ = {}

    def __init__(self, op=None):
        self.op = op

    def copy__(self):
        return VBinary__1(self.op)

    def set__(self, x):
        self.op = x.op


# program.sk:154
def asValue__8(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# check.sk:1911
def numeric__1(v, at):
    some__1(v)
    if (not isNumeric__1(v.t)):
        raise Error__(error__5(at, b'this is of numbers, not of %', article__2(v.t)))
    return v


# check.sk:2025
def shift__1(k, op, a, b, at):
    if (x := copy__2(a.known)) is not None:
        if (y := copy__2(b.known)) is not None:
            return worked__1(at, a.t, folded__1(op, x.copy__(), y.copy__(), at, typeKnown__1(a.t)))
    if isNumber__1(a):
        raise Error__(error__3(a.at, b'which type is shifted? Say it, u32(...)'))
    if (y := copy__2(b.known)) is not None:
        if (y.below or (y.size >= a.t.count)):
            raise Error__(error__6(at, b'a shift by % of a %', array__([said__4(y.copy__()), said__5(a.t)])))
    return with__1(with__1(asValue__8(VBinary__1(op=op), a.t, at), a), concrete__1(k, b))


# check.sk:1943
def peers__1(k, a, b, at):
    numeric__1(a, at)
    numeric__1(b, at)
    s = a.t
    t = b.t
    if (s is t):
        return Pair__1(a, b)
    if (isNumber__1(a) and (not suits__1(a, t))):
        raise Error__(error__5(a.at, b'%, which it is with here', misfit__1(k, a, t)))
    if (isNumber__1(b) and (not suits__1(b, s))):
        raise Error__(error__5(b.at, b'%, which it is with here', misfit__1(k, b, s)))
    to_ = (t if (isNumber__1(a) or ((not isNumber__1(b)) and widens__1(s, t))) else s)
    if ((not isNumber__1(a)) and (not isNumber__1(b))):
        if ((not widens__1(s, to_)) or (not widens__1(t, to_))):
            raise Error__(error__8(at, array__([b'a % and a %: neither has every value of the other. Say ', b'which it is, %(...)']), array__([said__5(s), said__5(t), said__5(s)])))
    return Pair__1(given__1(k, a, to_, a.at), given__1(k, b, to_, b.at))


class Pair__1(Thing__):
    __slots__ = ('a', 'b',)
    things__ = {}

    def __init__(self, a=None, b=None):
        self.a = a
        self.b = b

    def copy__(self):
        return Pair__1(self.a, self.b)

    def set__(self, x):
        self.a = x.a
        self.b = x.b


# check.sk:1978
def typeKnown__1(t):
    if (t.kind == 13):
        return None
    return t


# numbers.sk:106
def folded__1(op, a, b, at, t):
    got_ = foldedIn__1(op, a.copy__(), b.copy__(), at, t)
    got__397 = copy__2(got_)
    if got__397 is None:
        raise Error__(error__3(at, b'a number too large for the compiler'))
    return got__397


# check.sk:1930
def worked__1(at, t, n):
    if ((t.kind == 0) and (not holds__1(t, n.copy__()))):
        raise Error__(error__6(at, b'% is no %', array__([said__4(n.copy__()), said__5(t)])))
    return constant__1(n.copy__(), t, at)


# numbers.sk:12
def isZero__1(n):
    return (n.size == 0)


# check.sk:1922
def settled__1(k, v):
    if (isNumber__1(v) and (not (v.known is not None))):
        return concrete__1(k, v)
    return v


# check.sk:1674
def behind__2(v, at):
    if (v.t.kind == 7):
        raise Error__(error__5(at, b'this is a %, which may be none: if x = ..., or an else', said__5(v.t)))
    if (v.t.kind != 6):
        raise Error__(error__5(at, b'a * is of a pointer, not of a %', said__5(v.t)))
    if (to__1(v.t) is nothing__1()):
        raise Error__(error__5(at, b'a % is to nobody knows what: say cast<*T>(...)', said__5(v.t)))
    made = holding__1(with__1(asValue__29(VDeref__1(), to__1(v.t), at), v), v.holds)
    made.place = True
    made.changes = v.t.changes
    return made


# check.sk:1696
def address__1(v, at):
    if (not v.place):
        raise Error__(error__3(at, b'this is nowhere: name it, and then say where it is'))
    if (bits := asVBits__1(v.is_)) is not None:
        raise Error__(error__5(at, b'% is some bits: no pointer is to them', bits.name))
    made = with__1(asValue__30(VAddress__1(), pointer__1(v.t, v.changes), at), v)
    if (x := v.root) is not None:
        x.changed = True
        x.shared = True
    while True:
        if (root := v.root) is not None:
            gives__398 = both__1(v.holds, holding__2(0, root))
            break
        else:
            gives__398 = v.holds
            break
        break
    made.holds = gives__398
    return made


class VNot__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VNot__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


# program.sk:154
def asValue__9(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# numbers.sk:11
def num__3(is_):
    return Num__1(False, (1 if is_ else 0))


# check.sk:1017
def isNumber__1(v):
    return (v.t.kind == 13)


# numbers.sk:75
def minus__1(n):
    return signed__1((not n.below), n.size)


# numbers.sk:96
def wrapped__1(t, n):
    bits = (bitsOf__1(n.copy__()) & (18446744073709551615 >> by__((n__ if 0 <= (n__ := 64 - t.count) else over__()), 64)))
    if ((not isSigned__1(t)) or ((bits >> by__((n__ if 0 <= (n__ := t.count - 1) else over__()), 64)) == 0)):
        return num__5(bits)
    return ofBits__1(True, (bits | ((18446744073709551614 << by__((n__ if 0 <= (n__ := t.count - 1) else over__()), 64)) & 18446744073709551615)))


class VFlip__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VFlip__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


# program.sk:154
def asValue__10(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# vec.sk:113
def at__63(v, i):
    return (s__399 := all__74(v)).a[s__399.o + (n__ if (n__ := i) < s__399.n else outside__(n__, s__399.n))]


# check.sk:1393
def concrete__1(k, v):
    if isNumber__1(v):
        return given__1(k, v, int__1(2), v.at)
    if (item := iterated__1(v.t)) is not None:
        if (item.kind == 13):
            return given__1(k, v, iterOf__1(int__1(2)), v.at)
    if (of := asVUntyped__1(v.is_)) is not None:
        return unplaced__1(k, v, of.of)
    if (((v.t.kind == 14) or (v.t.kind == 15)) or (v.t.kind == 16)):
        raise Error__(error__3(v.at, b'which type is this of? Name it, x: T = ..., before it is given'))
    return v


class VTuple__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VTuple__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


# program.sk:154
def asValue__11(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# vec.sk:18
def all__63(v):
    return part__(array__(v.items.a), 0, v.count)


# program.sk:193
def heldBy__1(all_):
    got = None
    for v in each__35(all_):
        if (v.holds is not None):
            got = both__1(got, v.holds)
    return got


# vec.sk:98
def append__13(v, items):
    count = (n__ if (n__ := v.count + items.n) <= 4294967295 else over__())
    if (count > room__39(v)):
        grow__50(v, count)
    copy__(part__(array__(v.items.a), v.count, items.n), items)
    v.count = count


# program.sk:154
def asValue__12(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# vec.sk:86
def pop__5(v):
    if (not (v.count != 0)):
        return None
    v.count = (n__ if 0 <= (n__ := v.count - 1) else over__())
    return (s__400 := array__(v.items.a)).a[s__400.o + (n__ if (n__ := v.count) < s__400.n else outside__(n__, s__400.n))]


# program.sk:154
def asValue__13(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# check.sk:1726
def fieldOf__1(k, of, name, at):
    some__1(of)
    while True:
        if ((of.t.kind == 6) or (of.t.kind == 7)):
            gives__401 = behind__2(of, at)
            break
        else:
            gives__401 = of
            break
        break
    v = gives__401
    t = v.t
    if (is__2(name, b'count') and (t.kind == 8)):
        return with__1(asValue__31(VCount__1(), int__1(6), at), v)
    if (is__2(name, b'count') and (t.kind == 9)):
        return constant__1(num__2(t.count), int__1(6), at)
    if (is__2(name, b'items') and ((t.kind == 8) or ((t.kind == 9) and v.place))):
        return items__1(v, at)
    while True:
        if (t.kind == 5):
            gives__402 = fieldsOf__1(k.p, t)
            break
        else:
            gives__402 = Fields__1()
            break
        break
    fields = gives__402
    got__403 = get__10(fields, name)
    if got__403 is None:
        raise Error__(error__6(at, b'a % has no %', array__([said__5(t), name])))
    to_ = got__403
    if ((not v.place) and isOwner__1(k.p, t)):
        raise Error__(error__5(at, b'a % is named before it is looked into: it is to be destroyed', said__5(t)))
    while True:
        if (layout := layout__1(k.p, t)) is not None:
            gives__404 = hasBits__1(layout, name)
            break
        else:
            gives__404 = False
            break
        break
    isBits = gives__404
    while True:
        if isBits:
            gives__405 = asValue__32(VBits__1(name=name), to_, at)
            break
        else:
            gives__405 = asValue__33(VField__1(name=name), to_, at)
            break
        break
    got = gives__405
    pushBack__38(got.of, v)
    got.place = v.place
    got.root = v.root
    got.holds = v.holds
    got.changes = (v.changes and (not isClosed__1(k.p, t, at)))
    if (((to_.kind == 9) and (not (to_.count != 0))) and v.place):
        return items__1(got, at)
    return got


class VIndex__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VIndex__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


# program.sk:154
def asValue__14(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# calls.sk:585
def chosen__1(k, name, at, args, on, types):
    fns = orElse__4(get__3(k.p.functions, name), Fns__1())
    one_ = choice__2(k, name, at, fns, args, on, types)
    f = one_.f
    sure__1(k, f, one_.letters, all__63(one_.values), at)
    instance = instance__1(k.p, f, one_.letters, at)
    sound__1(k.p, instance.result, at)
    if is__2(name, b'construct'):
        first = at__67(one_.values, 0).v
        while True:
            if (asVAddress__1(first.is_) is not None):
                gives__406 = at__67(first.of, 0).v
                break
            else:
                gives__406 = derefed__1(first, at)
                break
            break
        to_ = gives__406
        held = heldIn__1(k, rest__7(all__63(one_.values), 1))
        put__19(k, to_, holding__1(asValue__26(VGot__1(), nothing__1(), at), held), at)
    made = asValue__34(VCall__1(of=instance), instance.result, at)
    append__13(made.of, all__63(one_.values))
    made.throws_ = f.throws_
    made.holds = heldIn__1(k, all__63(one_.values))
    return made


# calls.sk:378
def through__2(k, v, e, at):
    if (v.t.kind == 7):
        raise Error__(error__6(at, b'% may be none: if f = %, or an else', array__([e.name, e.name])))
    if (v.t.kind != 11):
        raise Error__(error__5(at, b'a % is not called', said__5(v.t)))
    if (v.t.count != 0):
        raise Error__(error__7(at, array__([b"% takes any arguments: only a function of C's by its name is ", b'called so']), e.name))
    takes_ = takes__3(v.t)
    count = size__45(e.args.of)
    if (takes_.n != count):
        raise Error__(error__6(at, b'% takes %, not %', array__([e.name, said__4(num__2(takes_.n)), said__4(num__2(count))])))
    made = with__1(asValue__35(VThrough__1(name=e.name), to__1(v.t), at), v)
    for i in range(count):
        arg = at__65(e.args.of, i)
        pushBack__38(made.of, given__2(k, value__1(k, arg), takes_.a[takes_.o + (n__ if (n__ := i) < takes_.n else outside__(n__, takes_.n))], arg.at, False))
    made.holds = heldIn__1(k, all__63(made.of))
    made.throws_ = v.t.throws_
    return made


# calls.sk:350
def callIn__1(k, e, at):
    name = e.name
    if (size__34(e.types) != 0):
        raise Error__(error__3(at, b"what is C's is of no types"))
    if (find__16(k.p.names, name, 0, 4, at) is not None):
        v = ofC__2(k, name, at)
        if (not (asVOfC__1(v.is_) is not None)):
            return through__2(k, v, e, at)
        args = Vec__32()
        for i in range(size__45(e.args.of)):
            pushBack__38(args, some__1(value__1(k, at__65(e.args.of, i))))
        return callOfC__1(k, name, all__63(args), at)
    t = saidIn__1(k, e, at)
    if (t.kind != 5):
        raise Error__(error__5(at, b'no % is made so', said__5(t)))
    return madeOf__1(k, t.name, t, e.args, at, False)


# check.sk:1104
def nameOf__1(k, name, at):
    if begins__2(all__2(name), b'c.'):
        return ofC__2(k, name, at)
    if begins__2(all__2(name), b'sk.'):
        return constant__1(num__3(isRaised__1(rest__2(all__2(name), 3))), boolean__1(), at)
    if (x := find__12(k, name)) is not None:
        x.read = True
        for i in range(1, size__49(k.frames)):
            if (here_ := at__55(k.frames, i).v.here) is not None:
                if (x.depth <= here_.depth):
                    at__55(k.frames, i).v.near = True
                    if isFunctional__1(k.p, x.t):
                        add__13(here_.holds, holding__2(1, x))
        v = holding__1(asValue__6(VLocal__1(of=x), x.t, at), holding__2(1, x))
        v.place = True
        v.changes = (not x.fixed)
        v.root = x
        return v
    if (g := get__6(k.p.globals_, name)) is not None:
        t = knownGlobal__1(k.p, g)
        if (value := g.value) is not None:
            if g.fixed:
                if (n := copy__2(value.known)) is not None:
                    return constant__1(n.copy__(), t, at)
        v = asValue__36(VGlobal__1(of=g), t, at)
        v.place = True
        v.changes = (not g.fixed)
        return v
    if has__5(k.p.functions, name):
        return asValue__37(VNamed__1(name=name), named__1(16, name), at)
    raise Error__(error__5(at, b'nothing is named %', name))


# calls.sk:927
def ofLanguage__1(k, e, at):
    if is__2(e.name, b'select'):
        return selected__1(k, e, at)
    if is__2(e.name, b'wrap'):
        return wrapOf__1(k, e, at)
    if is__2(e.name, b'cast'):
        return pointed__1(k, e, at)
    if is__2(e.name, b'slice'):
        return sliced__1(k, e, at)
    if is__2(e.name, b'embed'):
        return embedded__1(e, at)
    return wrapsOf__1(k, e, at)


# calls.sk:1113
def casting__1(k, e, t, at):
    if (((size__45(e.args.of) != 1) or (size__34(e.types) != 0)) or ((t.kind != 0) and (t.kind != 2))):
        raise Error__(error__5(at, b'no % is made so', said__5(t)))
    v = some__1(value__1(k, at__65(e.args.of, 0)))
    if (t is boolean__1()):
        return truth__1(v)
    if (v.t is boolean__1()):
        return with__1(asValue__38(VWrap__1(), t, at), v)
    numeric__1(v, at)
    if isNumber__1(v):
        return given__1(k, v, t, at)
    if (n := copy__2(v.known)) is not None:
        return worked__1(at, t, n.copy__())
    if widens__1(v.t, t):
        return with__1(asValue__5(VWiden__1(), t, at), v)
    return with__1(asValue__39(VTo__1(), t, at), v)


# calls.sk:189
def madeOf__1(k, name, said_, args, at, heap):
    plain_ = compound__1(5, name, array__([]))
    closed = isClosed__1(k.p, plain_, at)
    makers = makersOf__1(k.p, name)
    fns = Fns__1()
    for f in each__8(makers.of):
        if ((not f.fields) or (not closed)):
            pushBack__8(fns.of, f)
    given_ = Vec__32()
    pushBack__38(given_, asValue__40(VMade__1(of=said_), pointer__1(orElse__5(said_, plain_), True), at))
    for i in range(size__45(args.of)):
        pushBack__38(given_, some__1(value__1(k, at__63(args.of, i))))
    count = size__45(args.of)
    if (not (size__15(fns.of) != 0)):
        raise Error__(error__6(at, b'%(...) is of a construct(x: *mut %, ...), and there is none', array__([name, name])))
    first = at__78(fns.of, 0).v
    alone = ((size__15(fns.of) == 1) and first.fields)
    if (alone and (count != (n__ if 0 <= (n__ := size__11(first.params) - 1) else over__()))):
        raise Error__(error__6(at, b'% has % fields, not %', array__([name, said__4(num__2((n__ if 0 <= (n__ := size__11(first.params) - 1) else over__()))), said__4(num__2(count))])))
    values = Vec__32()
    letters = Letters__1()
    f = first
    of = None
    if (alone and ((said_ is not None) or (not (size__5(first.letters) != 0)))):
        t = orElse__5(said_, plain_)
        of = t
        fields = fieldsOf__1(k.p, t)
        for i in range(count):
            v = at__67(given_, (n__ if (n__ := i + 1) <= 4294967295 else over__())).v
            pushBack__38(values, given__1(k, v, at__26(fields.types, i).v, v.at))
    else:
        one_ = choice__2(k, name, at, fns, all__63(given_), None, array__([]))
        f = one_.f
        letters = one_.letters
        append__13(values, rest__7(all__63(one_.values), 1))
    made = orElse__5(said_, orElse__5(of, replaced__1(to__1(at__4(f.params, 0).v), letters)))
    for v in each__17(values):
        ended__3(k, made, v, v.at)
    if (not heap):
        sound__1(k.p, made, at)
    if f.fields:
        got = holding__1(asValue__41(VMake__1(), made, at), heldBy__1(all__63(values)))
        append__13(got.of, all__63(values))
        return got
    got = asValue__42(VConstruct__1(of=instance__1(k.p, f, letters, at)), made, at)
    append__13(got.of, all__63(values))
    got.throws_ = f.throws_
    got.holds = heldIn__1(k, all__63(values))
    return got


# calls.sk:342
def saidIn__1(k, e, at):
    args = Vec__34()
    append__15(args, all__75(e.types))
    shape = asShape__7(Named__1(name=e.name, args=taken__(args, Vec__34(), 0)), at)
    return typeOf__3(k.p, shape, k.letters)


# vec.sk:113
def at__64(v, i):
    return (s__407 := all__75(v)).a[s__407.o + (n__ if (n__ := i) < s__407.n else outside__(n__, s__407.n))]


# vec.sk:114
def at__65(v, i):
    return (s__408 := all__76(v)).a[s__408.o + (n__ if (n__ := i) < s__408.n else outside__(n__, s__408.n))]


# program.sk:154
def asValue__15(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# program.sk:1211
def isOpaque__1(p, t):
    if (layout := layout__1(p, t)) is not None:
        return layout.opaque
    return False


class VSize__1(Thing__):
    __slots__ = ('of',)
    things__ = {}

    def __init__(self, of=None):
        self.of = of

    def copy__(self):
        return VSize__1(self.of)

    def set__(self, x):
        self.of = x.of


# program.sk:154
def asValue__16(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


class VNew__1(Thing__):
    __slots__ = ('which',)
    things__ = {'which': 0}

    def __init__(self, which=None):
        self.which = Vec__50() if which is None else which

    def copy__(self):
        return VNew__1(self.which.copy__())

    def set__(self, x):
        self.which.set__(x.which)


# typed.sk:586
def asVConstruct__1(u):
    return as__(u.is_, VConstruct__1)


class VConstruct__1(Thing__):
    __slots__ = ('of',)
    things__ = {}

    def __init__(self, of=None):
        self.of = of

    def copy__(self):
        return VConstruct__1(self.of)

    def set__(self, x):
        self.of = x.of


class VNewConstruct__1(Thing__):
    __slots__ = ('of',)
    things__ = {}

    def __init__(self, of=None):
        self.of = of

    def copy__(self):
        return VNewConstruct__1(self.of)

    def set__(self, x):
        self.of = x.of


# program.sk:154
def asValue__17(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


class Which__1(Thing__):
    __slots__ = ('name', 'index',)
    things__ = {}

    def __init__(self, name=None, index=0):
        self.name = name
        self.index = index

    def copy__(self):
        return Which__1(self.name, self.index)

    def set__(self, x):
        self.name = x.name
        self.index = x.index


# vec.sk:67
def pushBack__41(v, item):
    if (v.count == room__43(v)):
        grow__56(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__409 = item.copy__()
    (s__410 := array__(v.items.a)).a[s__410.o + (n__ if (n__ := v.count) < s__410.n else outside__(n__, s__410.n))].set__(t__409)
    v.count = ((v.count + 1) & 4294967295)


# calls.sk:111
def partsOf__1(k, parts, t, at, which, values):
    if ((t.kind != 5) and (t.kind != 9)):
        raise Error__(error__5(at, b'a % has no parts', said__5(t)))
    if isClosed__1(k.p, t, at):
        raise Error__(error__5(at, b'a % is what its file makes: nobody else knows of its memory', said__5(t)))
    while True:
        if (t.kind == 5):
            gives__411 = fieldsOf__1(k.p, t)
            break
        else:
            gives__411 = Fields__1()
            break
        break
    fields = gives__411
    for i in range(size__50(parts.of)):
        part = at__66(parts.of, i)
        one_ = Which__1(part.name, 0)
        while True:
            if (index := copy__1(part.index)) is not None:
                n = partAt__1(k, t, index, part.first)
                one_.index = n
                gives__412 = to__1(t)
                break
            else:
                got__413 = get__10(fields, part.name)
                if got__413 is None:
                    raise Error__(error__6(part.first, b'a % has no %', array__([said__5(t), part.name])))
                gives__412 = got__413
                break
            break
        to_ = gives__412
        for x in each__36(which):
            if (same__2(x.name, one_.name) and (x.index == one_.index)):
                raise Error__(error__5(part.first, b'% is said twice', said__7(one_.copy__())))
        pushBack__41(which, one_.copy__())
        v = value__2(k, part.value, to_)
        pushBack__38(values, given__1(k, v, to_, part.value.at))
    for i in range((size__5(fields.names) if (t.kind == 5) else t.count)):
        while True:
            if (t.kind == 5):
                gives__414 = Which__1(at__6(fields.names, i).v, 0)
                break
            else:
                gives__414 = Which__1(text__2(b''), i)
                break
            break
        one_ = gives__414
        out__415 = False
        while True:
            for x in each__36(which):
                if (same__2(x.name, one_.name) and (x.index == one_.index)):
                    out__415 = True
                    break
            if out__415:
                break
            while True:
                if (t.kind == 5):
                    gives__416 = at__26(fields.types, i).v
                    break
                else:
                    gives__416 = to__1(t)
                    break
                break
            of = gives__416
            zeroed__1(k.p, of, at, filled__1(b'% is not said', all__2(said__7(one_.copy__()))))
            break


# check.sk:295
def lasts__1(k, held, depth_, at, what, t):
    lasts__2(k, held, depth_, at, what, t, size__49(k.frames))


# program.sk:154
def asValue__18(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# check.sk:469
def ended__3(k, t, v, at):
    if ((isOwner__1(k.p, t) and isFunctional__1(k.p, t)) and isFunctional__1(k.p, v.t)):
        pushBack__47(k.calls, Ending__1(t, v.holds, at))


# program.sk:154
def asValue__19(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# numbers.sk:190
def number__2(at):
    s = all__2(at.text)
    of = None
    out__417 = False
    while True:
        for name, t in each__37(G__.plain):
            if ((s.n > all__2(name).n) and ends__1(s, all__2(name))):
                of = t
                s = part__(s, 0, (n__ if 0 <= (n__ := s.n - all__2(name).n) else over__()))
                out__417 = True
                break
        if out__417:
            break
        break
    base = 10
    if ((s.n > 2) and (s.a[s.o + (n__ if (n__ := 0) < s.n else outside__(n__, s.n))] == 48)):
        while True:
            if ((s.a[s.o + (n__ if (n__ := 1) < s.n else outside__(n__, s.n))] == 120) or (s.a[s.o + (n__ if (n__ := 1) < s.n else outside__(n__, s.n))] == 88)):
                gives__418 = 16
                break
            elif ((s.a[s.o + (n__ if (n__ := 1) < s.n else outside__(n__, s.n))] == 98) or (s.a[s.o + (n__ if (n__ := 1) < s.n else outside__(n__, s.n))] == 66)):
                gives__418 = 2
                break
            else:
                gives__418 = 10
                break
            break
        base = gives__418
    digits = rest__2(s, (0 if (base == 10) else 2))
    n = 0
    octal = 0
    count = 0
    isOctal = True
    for b in each__10(digits):
        if (b != 95):
            x = digit__1(b)
            if (x >= base):
                raise Error__(error__5(at, b'% is no number', at.text))
            if (n > ((n__ if 0 <= (n__ := 18446744073709551615 - x) else over__()) // some__(base))):
                raise Error__(error__3(at, b'a number too large for the compiler'))
            n = (n__ if (n__ := (n__ if (n__ := n * base) <= 18446744073709551615 else over__()) + x) <= 18446744073709551615 else over__())
            octal = ((((octal * 8) & 18446744073709551615) + x) & 18446744073709551615)
            isOctal = (isOctal and (x < 8))
            count = (n__ if -2147483648 <= (n__ := count + 1) <= 2147483647 else over__())
    if (((s.a[s.o + (n__ if (n__ := 0) < s.n else outside__(n__, s.n))] == 48) and (base == 10)) and (count > 1)):
        if (not isOctal):
            raise Error__(error__3(at, b'a number begins with no 0'))
        raise Error__(error__5(at, b'a number of base 8 is written in hex: %', hexed__1(octal)))
    return Numeral__1(num__5(n), of)


class Numeral__1(Thing__):
    __slots__ = ('value', 'of',)
    things__ = {'value': 0}

    def __init__(self, value=None, of=None):
        self.value = Num__1() if value is None else value
        self.of = of

    def copy__(self):
        return Numeral__1(self.value.copy__(), self.of)

    def set__(self, x):
        self.value.set__(x.value)
        self.of = x.of


# numbers.sk:48
def holds__1(t, n):
    if n.below:
        return (isSigned__1(t) and (n.size <= ((1 << by__((n__ if 0 <= (n__ := t.count - 1) else over__()), 64)) & 18446744073709551615)))
    bits = (n__ if 0 <= (n__ := t.count - (1 if isSigned__1(t) else 0)) else over__())
    return (n.size <= (18446744073709551615 >> by__((n__ if 0 <= (n__ := 64 - bits) else over__()), 64)))


# numbers.sk:266
def literal__1(at):
    s = part__(all__2(at.text), 1, (n__ if 0 <= (n__ := all__2(at.text).n - 2) else over__()))
    made = Vec__5()
    i = 0
    while (i < s.n):
        if (s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))] != 92):
            pushBack__4(made, s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))])
            i = (n__ if (n__ := i + 1) <= 4294967295 else over__())
        elif (s.a[s.o + (n__ if (n__ := (n__ if (n__ := i + 1) <= 4294967295 else over__())) < s.n else outside__(n__, s.n))] == 120):
            if ((((n__ if (n__ := i + 3) <= 4294967295 else over__()) >= s.n) or (digit__1(s.a[s.o + (n__ if (n__ := (n__ if (n__ := i + 2) <= 4294967295 else over__())) < s.n else outside__(n__, s.n))]) > 15)) or (digit__1(s.a[s.o + (n__ if (n__ := (n__ if (n__ := i + 3) <= 4294967295 else over__())) < s.n else outside__(n__, s.n))]) > 15)):
                raise Error__(error__3(at, b'\\x takes two digits of hex'))
            pushBack__4(made, (n__ if 0 <= (n__ := (n__ if (n__ := (n__ if (n__ := digit__1(s.a[s.o + (n__ if (n__ := (n__ if (n__ := i + 2) <= 4294967295 else over__())) < s.n else outside__(n__, s.n))]) * 16) <= 4294967295 else over__()) + digit__1(s.a[s.o + (n__ if (n__ := (n__ if (n__ := i + 3) <= 4294967295 else over__())) < s.n else outside__(n__, s.n))])) <= 4294967295 else over__())) <= 255 else over__()))
            i = (n__ if (n__ := i + 4) <= 4294967295 else over__())
        else:
            pushBack__4(made, escaped__1(at, s.a[s.o + (n__ if (n__ := (n__ if (n__ := i + 1) <= 4294967295 else over__())) < s.n else outside__(n__, s.n))]))
            i = (n__ if (n__ := i + 2) <= 4294967295 else over__())
    return text__1(all__1(made))


# numbers.sk:10
def num__4(n):
    return Num__1(False, n)


# check.sk:1023
def string__2(at):
    s = literal__1(at)
    for b in each__10(all__2(s)):
        if (not (b != 0)):
            raise Error__(error__3(at, b'a string ends with its first 0: none is in it'))
    return s


# program.sk:154
def asValue__20(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# steps.sk:393
def labelled__1(k, name, b, at, label, to_):
    if (all__2(name).n != 0):
        if (labelOf__1(k, name) is not None):
            raise Error__(error__5(at, b'a block % is around this one', name))
        if (find__12(k, name) is not None):
            raise Error__(error__5(at, b"% is there already: a block's name is of nothing else", name))
    pushBack__48(k.labels, Labelled__1(name, label))
    leaves = block___1(k, b, to_)
    cut__3(k.labels, (n__ if 0 <= (n__ := size__47(k.labels) - 1) else over__()))
    return leaves


# vec.sk:7
def size__48(v):
    return v.count


# steps.sk:498
def agreed__1(unread__419, at, label):
    types = Vec__1()
    values = Vec__32()
    for x in each__26(label.gives):
        if (v := x.by.value) is not None:
            pushBack__38(values, v)
            there_ = False
            for t in each__15(types):
                there_ = (there_ or (t is v.t))
            if (not there_):
                pushBack__1(types, v.t)
    if ((size__11(types) == 1) and (at__4(types, 0).v.kind == 13)):
        return at__4(types, 0).v
    ways_ = Vec__1()
    for t in each__15(types):
        if ((t.kind != 13) and (t.kind != 14)):
            pushBack__1(ways_, t)
    count = size__11(ways_)
    for i in range(count):
        if (at__4(ways_, i).v.kind != 7):
            pushBack__1(ways_, maybe__1(at__4(ways_, i).v))
    for t in each__15(ways_):
        right = True
        for v in each__17(values):
            right = (right and goes__1(v, t))
        if right:
            return t
    if (not (count != 0)):
        raise Error__(error__3(at, b'which type is null of here? Say it: x: ?T = block'))
    b = Vec__5()
    for i in range(size__11(types)):
        if (i != 0):
            append__2(b, b' and ')
        append__5(b, article__2(at__4(types, i).v))
    raise Error__(error__5(at, b'this block gives %: of which type is it? Say it, x: T = block', text__1(all__1(b))))


# vec.sk:117
def each__26(v):
    for i in range(size__48(v)):
        yield at__79(v, i).copy__()


class DoBreak__1(Thing__):
    __slots__ = ('label', 'value',)
    things__ = {}

    def __init__(self, label=None, value=None):
        self.label = label
        self.value = value

    def copy__(self):
        return DoBreak__1(self.label, self.value)

    def set__(self, x):
        self.label = x.label
        self.value = x.value


class Gives__1(Thing__):
    __slots__ = ('at', 'by',)
    things__ = {}

    def __init__(self, at=None, by=None):
        self.at = at
        self.by = by

    def copy__(self):
        return Gives__1(self.at, self.by)

    def set__(self, x):
        self.at = x.at
        self.by = x.by


# program.sk:48
def both__1(a, b):
    if (x := a) is not None:
        if (y := b) is not None:
            made = Holds__1()
            append__12(made.of, all__77(x.of))
            add__13(made.of, y)
            return made
    got__420 = a
    if got__420 is None:
        return b
    return got__420


class DoBlock__1(Thing__):
    __slots__ = ('name', 'label', 'body',)
    things__ = {'body': 0}

    def __init__(self, name=None, label=None, body=None):
        self.name = name
        self.label = label
        self.body = Vec__36() if body is None else body

    def copy__(self):
        return DoBlock__1(self.name, self.label, self.body.copy__())

    def set__(self, x):
        self.name = x.name
        self.label = x.label
        self.body.set__(x.body)


class VBlock__1(Thing__):
    __slots__ = ('of',)
    things__ = {}

    def __init__(self, of=None):
        self.of = of

    def copy__(self):
        return VBlock__1(self.of)

    def set__(self, x):
        self.of = x.of


# program.sk:154
def asValue__21(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# typed.sk:602
def asVCall__1(u):
    return as__(u.is_, VCall__1)


class VCall__1(Thing__):
    __slots__ = ('of',)
    things__ = {}

    def __init__(self, of=None):
        self.of = of

    def copy__(self):
        return VCall__1(self.of)

    def set__(self, x):
        self.of = x.of


# vec.sk:7
def size__49(v):
    return v.count


# typed.sk:594
def asVNewConstruct__1(u):
    return as__(u.is_, VNewConstruct__1)


# typed.sk:618
def asVThrough__1(u):
    return as__(u.is_, VThrough__1)


class VThrough__1(Thing__):
    __slots__ = ('name',)
    things__ = {}

    def __init__(self, name=None):
        self.name = name

    def copy__(self):
        return VThrough__1(self.name)

    def set__(self, x):
        self.name = x.name


# typed.sk:610
def asVCallOfC__1(u):
    return as__(u.is_, VCallOfC__1)


class VCallOfC__1(Thing__):
    __slots__ = ('name', 'of',)
    things__ = {}

    def __init__(self, name=None, of=None):
        self.name = name
        self.of = of

    def copy__(self):
        return VCallOfC__1(self.name, self.of)

    def set__(self, x):
        self.name = x.name
        self.of = x.of


# vec.sk:18
def all__64(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__39(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__50(v, count):
    while True:
        gives__421 = max__1(room__39(v), 4)
        break
        break
    room_ = gives__421
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, None)


class For__1(Thing__):
    __slots__ = ('names', 'of', 'high', 'body',)
    things__ = {'names': 0, 'of': 0}

    def __init__(self, names=None, of=None, high=None, body=None):
        self.names = Vec__9() if names is None else names
        self.of = Expr__1() if of is None else of
        self.high = high
        self.body = body

    def copy__(self):
        return For__1(self.names.copy__(), self.of.copy__(), copy__1(self.high), self.body)

    def set__(self, x):
        self.names.set__(x.names)
        self.of.set__(x.of)
        self.high = x.high
        self.body = x.body


class Names__1(Thing__):
    __slots__ = ('names', 'value',)
    things__ = {'names': 0, 'value': 0}

    def __init__(self, names=None, value=None):
        self.names = Vec__9() if names is None else names
        self.value = Expr__1() if value is None else value

    def copy__(self):
        return Names__1(self.names.copy__(), self.value.copy__())

    def set__(self, x):
        self.names.set__(x.names)
        self.value.set__(x.value)


class Otherwise__1(Thing__):
    __slots__ = ('of', 'error', 'body',)
    things__ = {'of': 0}

    def __init__(self, of=None, error=None, body=None):
        self.of = Step__1() if of is None else of
        self.error = error
        self.body = body

    def copy__(self):
        return Otherwise__1(self.of.copy__(), self.error, self.body)

    def set__(self, x):
        self.of.set__(x.of)
        self.error = x.error
        self.body = x.body


class Put__1(Thing__):
    __slots__ = ('value',)
    things__ = {'value': 0}

    def __init__(self, value=None):
        self.value = Expr__1() if value is None else value

    def copy__(self):
        return Put__1(self.value.copy__())

    def set__(self, x):
        self.value.set__(x.value)


# vec.sk:7
def size__50(v):
    return v.count


# vec.sk:113
def at__66(v, i):
    return (s__422 := all__78(v)).a[s__422.o + (n__ if (n__ := i) < s__422.n else outside__(n__, s__422.n))]


# names.sk:283
def find__16(n, name, from_, until_, at):
    s = rest__2(all__2(name), 2)
    for group in range(from_, until_):
        if (e := get__2(at__68(n.of, group), s)) is not None:
            if has__1(n.twice, s):
                raise Error__(error__5(at, b'two libraries have a c.%, and each its own', text__1(s)))
            return Found__1(group, json__1(e))
    return None


def copy__4(x):
    return None if x is None else x.copy__()


class Found__1(Thing__):
    __slots__ = ('group', 'of',)
    things__ = {}

    def __init__(self, group=0, of=None):
        self.group = group
        self.of = of

    def copy__(self):
        return Found__1(self.group, self.of)

    def set__(self, x):
        self.group = x.group
        self.of = x.of


# names.sk:316
def none__1(n, name, at):
    if (e := get__2(at__68(n.of, 7), rest__2(all__2(name), 2))) is not None:
        raise Error__(error__6(at, b'% is %', array__([name, json__1(e).text])))
    raise Error__(error__5(at, b'C has no %', name))


# names.sk:351
def typeOfC__1(j):
    if (j.kind == 2):
        s = j.text
        if is__2(s, b'char'):
            return int__1(4)
        if (is__2(s, b'f32') or is__2(s, b'f64')):
            return named__1(1, s)
        got__423 = get__14(G__.plain, s)
        if got__423 is None:
            fatal__1(b"shiton: a type of C's nobody knows")
        return got__423
    kind = at__69(j.of, 0).v.text
    of = at__69(j.of, 1).v
    if is__2(kind, b'struct'):
        return structOfC__1(of.text)
    if is__2(kind, b'[]'):
        return array__1(typeOfC__1(at__69(j.of, 2).v), countOf__1(of))
    if is__2(kind, b'fn'):
        takes_ = Vec__1()
        for x in each__30(of.of):
            pushBack__1(takes_, typeOfC__1(x))
        return functionOfC__1(typeOfC__1(at__69(j.of, 2).v), all__11(takes_), (size__51(j.of) > 3))
    if (is__2(kind, b'*') and is__2(of.text, b'char')):
        return maybe__1(basic__1(4))
    to_ = typeOfC__1(of)
    if (to_.kind == 11):
        return maybe__1(to_)
    return maybe__1(pointer__1(to_, is__2(kind, b'*mut')))


# names.sk:333
def structOfC__1(name):
    return compound__1(5, filled__1(b'c.%', all__2(name)), array__([]))


# core.sk:160
def each__27(s):
    for i in range(s.n):
        yield s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))]


class VMade__1(Thing__):
    __slots__ = ('of',)
    things__ = {}

    def __init__(self, of=None):
        self.of = of

    def copy__(self):
        return VMade__1(self.of)

    def set__(self, x):
        self.of = x.of


# program.sk:154
def asValue__22(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


class Vec___1(Thing__):
    __slots__ = ('of',)
    things__ = {'of': 0}

    def __init__(self, of=None):
        self.of = Vec__54() if of is None else of

    def copy__(self):
        return Vec___1(self.of.copy__())

    def set__(self, x):
        self.of.set__(x.of)


# vec.sk:117
def each__28(v):
    for i in range(size__56(v)):
        yield at__80(v, i).copy__()


# typed.sk:434
def asVBinary__1(u):
    return as__(u.is_, VBinary__1)


# vec.sk:114
def at__67(v, i):
    return item__(all__63(v), i)


class VListed__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VListed__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


# program.sk:154
def asValue__23(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# check.sk:1467
def saysOf__1(k, e):
    all_ = Letters__1()
    result = None
    if (shape := copy__3(e.head.result)) is not None:
        result = typeOf__3(k.p, shape, k.letters)
    pushBack__14(all_.types, result)
    for param in each__12(e.head.params):
        t = None
        if (shape := copy__3(param.of)) is not None:
            t = typeOf__3(k.p, shape, k.letters)
        pushBack__14(all_.types, t)
    return all_


# vec.sk:117
def each__29(v):
    for i in range(size__30(v)):
        yield at__29(v, i).v


# core.sk:138
def rest__6(s, off):
    return part__(s, off, (n__ if 0 <= (n__ := s.n - off) else over__()))


# calls.sk:422
def matches__1(k, v, of, letters, said_):
    t = v.t
    if (made := asVMade__1(v.is_)) is not None:
        if (x := made.of) is not None:
            return unified__1(x, to__1(of), letters)
        return True
    if (e := asVUntyped__1(v.is_)) is not None:
        return takes__4(k, v, e.of, of, letters)
    if (closure := asVClosure__1(v.is_)) is not None:
        if (item := iterated__1(t)) is not None:
            if (item.kind == 13):
                got__424 = iterated__1(of)
                if got__424 is None:
                    return False
                to_ = got__424
                return matches__1(k, closure.puts.value, to_, letters, None)
    if ((of.kind == 7) and ((t.kind == 13) or (t.kind == 15))):
        return matches__1(k, v, to__1(of), letters, None)
    if (of.kind == 12):
        was = get__4(letters, of.name)
        while True:
            if (x := was) is not None:
                gives__425 = (x.kind != 13)
                break
            else:
                gives__425 = False
                break
            break
        settled = gives__425
        if ((((t.kind == 13) or (t.kind == 14)) or (t.kind == 15)) or (t.kind == 16)):
            if (x := was) is not None:
                if settled:
                    return (fitted__1(k, v, x, False) is not None)
            is_ = ((t.kind == 13) and ((was is not None) or (not has__12(letters, of.name))))
            put__11(letters, of.name, None)
            if is_:
                put__11(letters, of.name, t)
            return True
        if ((not settled) and ((was is not None) or (not has__12(letters, of.name)))):
            put__11(letters, of.name, t)
            return True
        if (was is None):
            put__11(letters, of.name, t)
            return True
        if (x := was) is not None:
            if (names := said_) is not None:
                if says__2(names, of.name):
                    return relaxed__1(t, x, Letters__1())
    if (t.kind == 13):
        return suits__1(v, of)
    if (t.kind == 14):
        return (of.kind == 7)
    if (t.kind == 15):
        array_ = ((of.kind == 9) and (of.count == size__36(v.of)))
        if ((not array_) and ((of.kind != 8) or of.changes)):
            return False
        for item in each__17(v.of):
            if (not matches__1(k, item, to__1(of), letters, None)):
                return False
        return True
    if (named_ := asVNamed__1(v.is_)) is not None:
        return isNamedSo__1(k, named_.name, there__1(of), letters)
    return relaxed__1(t, of, letters)


class VLambda__1(Thing__):
    __slots__ = ('of',)
    things__ = {}

    def __init__(self, of=None):
        self.of = of

    def copy__(self):
        return VLambda__1(self.of)

    def set__(self, x):
        self.of = x.of


# program.sk:154
def asValue__24(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# program.sk:154
def asValue__25(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# vec.sk:67
def pushBack__42(v, item):
    if (v.count == room__44(v)):
        grow__57(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__426 = item.copy__()
    (s__427 := array__(v.items.a)).a[s__427.o + (n__ if (n__ := v.count) < s__427.n else outside__(n__, s__427.n))].set__(t__426)
    v.count = ((v.count + 1) & 4294967295)


# check.sk:956
def ways__1(v):
    if (asVSelect__1(v.is_) is not None):
        yield at__46(v.of, 1).v
        yield at__46(v.of, 2).v
    elif (of := asVBlock__1(v.is_)) is not None:
        if (label := of.of.label) is not None:
            for x in each__26(label.gives):
                if (value := x.by.value) is not None:
                    yield value


# vec.sk:18
def all__65(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:98
def append__14(v, items):
    count = (n__ if (n__ := v.count + items.n) <= 4294967295 else over__())
    if (count > room__44(v)):
        grow__57(v, count)
    copyThings__(part__(array__(v.items.a), v.count, items.n), items, Num__1.copy__, 0)
    v.count = count


# check.sk:979
def lesser__1(a, b):
    if (x := copy__2(a)) is not None:
        if isLess__1(x.copy__(), b.copy__()):
            return x.copy__()
    return b.copy__()


# types.sk:381
def article__2(t):
    if ((t.kind < 13) or (t.kind == 18)):
        return filled__1(b'a %', all__2(said__5(t)))
    return said__5(t)


# vec.sk:18
def all__66(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__40(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__51(v, count):
    while True:
        gives__428 = max__1(room__40(v), 4)
        break
        break
    room_ = gives__428
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Keyed__11(), Keyed__11.copy__)


# vec.sk:11
def all__67(v):
    return part__(array__(v.items.a), 0, v.count)


# names.sk:457
def nowhere__1(name):
    return Token__1(kind=1, text=name, path=text__2(b'<none>'), line=1, column=1)


# vec.sk:113
def at__68(v, i):
    return (s__429 := all__79(v)).a[s__429.o + (n__ if (n__ := i) < s__429.n else outside__(n__, s__429.n))]


# names.sk:304
def json__1(e):
    if (of := e.read) is not None:
        return of
    s = said__2(e)
    of = json__2(text__1((rest__2(s, 1) if (s.n > 1) else bytesOf__(b'0'))))
    e.read = of
    return of


# names.sk:141
def must__1(j, key):
    got__430 = get__17(j, key)
    if got__430 is None:
        fatal__1(key)
    return got__430


class Json__1(Thing__):
    __slots__ = ('kind', 'text', 'keys', 'of',)
    things__ = {'keys': 0, 'of': 0}

    def __init__(self, kind=0, text=None, keys=None, of=None):
        self.kind = kind
        self.text = text
        self.keys = Vec__2() if keys is None else keys
        self.of = Vec__55() if of is None else of

    def copy__(self):
        return Json__1(self.kind, self.text, self.keys.copy__(), self.of.copy__())

    def set__(self, x):
        self.kind = x.kind
        self.text = x.text
        self.keys.set__(x.keys)
        self.of.set__(x.of)


# vec.sk:117
def each__30(v):
    for i in range(size__51(v)):
        yield at__69(v, i).v


# vec.sk:113
def at__69(v, i):
    return item__(all__80(v), i)


# names.sk:406
def room__41(n, j):
    if (j.kind == 2):
        t = typeOfC__1(j)
        while True:
            if (t.kind == 0):
                gives__431 = (t.count // 8)
                break
            elif is__2(t.name, b'f32'):
                gives__431 = 4
                break
            elif is__2(t.name, b'f64'):
                gives__431 = 8
                break
            else:
                gives__431 = 1
                break
            break
        size = gives__431
        return Room__1(size, size)
    if is__2(at__69(j.of, 0).v.text, b'struct'):
        got__432 = get__18(at__68(n.of, 5), at__69(j.of, 1).v.text)
        if got__432 is None:
            return None
        e = got__432
        of = json__1(e)
        return Room__1(count__1(must__1(of, b'size')), count__1(must__1(of, b'align')))
    if is__2(at__69(j.of, 0).v.text, b'[]'):
        got__433 = room__41(n, at__69(j.of, 2).v)
        if got__433 is None:
            return None
        of = got__433
        return Room__1((n__ if (n__ := of.size * countOf__1(at__69(j.of, 1).v)) <= 4294967295 else over__()), of.align)
    return Room__1(4, 4)


# names.sk:149
def count__1(j):
    got__434 = number__1(all__2(j.text))
    if got__434 is None:
        fatal__1(b'shiton: a size that is no number')
    return got__434


# vec.sk:7
def size__51(v):
    return v.count


class Room__1(Thing__):
    __slots__ = ('size', 'align',)
    things__ = {}

    def __init__(self, size=0, align=0):
        self.size = size
        self.align = align

    def copy__(self):
        return Room__1(self.size, self.align)

    def set__(self, x):
        self.size = x.size
        self.align = x.align


# vec.sk:114
def at__70(v, i):
    return (s__435 := all__81(v)).a[s__435.o + (n__ if (n__ := i) < s__435.n else outside__(n__, s__435.n))]


# vec.sk:7
def size__52(v):
    return v.count


# map.sk:102
def grow__52(m):
    count = max__1((n__ if (n__ := size__3(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__3(m.slots, count)
    for i in range(size__52(m.entries)):
        slot__12(m, at__70(m.entries, i).hash_, i)


# map.sk:112
def slot__12(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__36(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__36(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())


# vec.sk:67
def pushBack__43(v, item):
    if (v.count == room__45(v)):
        grow__58(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__436 = item.copy__()
    (s__437 := array__(v.items.a)).a[s__437.o + (n__ if (n__ := v.count) < s__437.n else outside__(n__, s__437.n))].set__(t__436)
    v.count = ((v.count + 1) & 4294967295)


# vec.sk:11
def all__68(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:114
def at__71(v, i):
    return (s__438 := all__82(v)).a[s__438.o + (n__ if (n__ := i) < s__438.n else outside__(n__, s__438.n))]


# vec.sk:7
def size__53(v):
    return v.count


# map.sk:102
def grow__53(m):
    count = max__1((n__ if (n__ := size__3(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__3(m.slots, count)
    for i in range(size__53(m.entries)):
        slot__13(m, at__71(m.entries, i).hash_, i)


# map.sk:112
def slot__13(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__36(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__36(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())


# vec.sk:67
def pushBack__44(v, item):
    if (v.count == room__46(v)):
        grow__59(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__439 = item.copy__()
    (s__440 := array__(v.items.a)).a[s__440.o + (n__ if (n__ := v.count) < s__440.n else outside__(n__, s__440.n))].set__(t__439)
    v.count = ((v.count + 1) & 4294967295)


# vec.sk:18
def all__69(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__42(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__54(v, count):
    while True:
        gives__441 = max__1(room__42(v), 4)
        break
        break
    room_ = gives__441
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Keyed__9(), Keyed__9.copy__)


# map.sk:57
def which__20(m, key):
    if (not (size__3(m.slots) != 0)):
        return None
    h = hash__1(key)
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__1(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__1(m.slots, at).v - 1) else over__())
        e = at__72(m.entries, i)
        if ((e.hash_ == h) and same__2(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


class Keyed__15(Thing__):
    __slots__ = ('key', 'value', 'hash_',)
    things__ = {}

    def __init__(self, key=None, value=None, hash_=0):
        self.key = key
        self.value = value
        self.hash_ = hash_

    def copy__(self):
        return Keyed__15(self.key, self.value, self.hash_)

    def set__(self, x):
        self.key = x.key
        self.value = x.value
        self.hash_ = x.hash_


# vec.sk:113
def at__72(v, i):
    return (s__442 := all__83(v)).a[s__442.o + (n__ if (n__ := i) < s__442.n else outside__(n__, s__442.n))]


# map.sk:94
def find__17(m, key):
    got__443 = which__20(m, key)
    if got__443 is None:
        return None
    i = got__443
    return Field__(at__81(m.entries, i), 'value')


# map.sk:123
def add__17(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__57(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__3(m.slots) * 3) <= 4294967295 else over__())):
        grow__60(m)
    slot__15(m, e.hash_, size__57(m.entries))
    pushBack__49(m.entries, e.copy__())


# vec.sk:11
def all__70(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:11
def all__71(v):
    return part__(array__(v.items.a), 0, v.count)


class Vec__53(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__53(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# steps.sk:82
def choice__1(k, s, at):
    body = Vec__36()
    right = knows__1(k, s.test)
    while True:
        if right:
            gives__444 = block___1(k, s.body, body)
            break
        else:
            pass__2(k, s.body, body)
            gives__444 = False
            break
        break
    leaves = gives__444
    if (other := s.otherwise) is not None:
        if right:
            pass__2(k, other, body)
        else:
            leaves = block___1(k, other, body)
    made = DoBlock__1(name=text__2(b'_'), label=None, body=taken__(body, Vec__36(), 0))
    return Done__1(asAct__6(made, at), leaves)


# check.sk:255
def fresh__1(k, at, t):
    enter__1(k)
    made = declared__1(k, at, t)
    pop__4(k.scopes)
    return made


# check.sk:263
def bound__1(k, vars_, body, to_):
    enter__1(k)
    scope = at__48(k.scopes, (n__ if 0 <= (n__ := size__37(k.scopes) - 1) else over__())).v
    for x in each__25(vars_):
        if (not is__2(x.name, b'_')):
            pushBack__17(scope.of, x)
    leaves = block___1(k, body, to_)
    leave__2(k)
    return leaves


class DoIf__1(Thing__):
    __slots__ = ('named', 'test', 'then', 'other',)
    things__ = {'then': 0, 'other': 0}

    def __init__(self, named=None, test=None, then=None, other=None):
        self.named = named
        self.test = test
        self.then = Vec__36() if then is None else then
        self.other = Vec__36() if other is None else other

    def copy__(self):
        return DoIf__1(self.named, self.test, self.then.copy__(), self.other.copy__())

    def set__(self, x):
        self.named = x.named
        self.test = x.test
        self.then.set__(x.then)
        self.other.set__(x.other)


# typed.sk:1055
def asAct__2(is_, at):
    return Act__1(is_, at)


# steps.sk:237
def each__31(k, s, at):
    first = s.of.at
    of = some__1(value__4(k, s.of, None, 2))
    if (of.t.kind == 15):
        for i in range(size__36(of.of)):
            at__67(of.of, i).v = concrete__1(k, at__67(of.of, i).v)
    if (iterated__1(of.t) is not None):
        of = concrete__1(k, of)
    elif (not isYielding__1(of)):
        kind = behind__1(of.t).kind
        if (((((kind != 5) and (kind != 9)) and (kind != 8)) and (kind != 15)) or (not has__5(k.p.functions, text__2(b'each')))):
            raise Error__(error__7(first, array__([b'a for goes through numbers, low..high, what a function ', b'yields, or what has an each(): not %']), article__2(of.t)))
        of = chosen__1(k, text__2(b'each'), first, array__([]), of, array__([]))
        if (not isYielding__1(of)):
            while True:
                if (by := callOf__1(of)) is not None:
                    gives__445 = said__3(by.fn_)
                    break
                else:
                    gives__445 = text__2(b'')
                    break
                break
            what = gives__445
            raise Error__(error__5(first, b'% yields nothing', what))
    if of.throws_:
        passes__1(k, of)
    item = orElse__5(iterated__1(of.t), of.t)
    types = Vec__1()
    if (size__22(s.names) == 1):
        pushBack__1(types, item)
    elif (item.kind == 10):
        append__10(types, all__17(item.of))
    if (size__11(types) != size__22(s.names)):
        raise Error__(error__6(at__22(s.names, 0).v, b'a for is given a % here, not % values', array__([said__5(item), said__4(num__2(size__22(s.names)))])))
    for i in range(size__22(s.names)):
        if (not is__2(at__22(s.names, i).v.text, b'_')):
            for j in range(i):
                if same__2(at__22(s.names, i).v.text, at__22(s.names, j).v.text):
                    raise Error__(error__5(at__22(s.names, i).v, b'% is there already', at__22(s.names, i).v.text))
    made = DoEach__1(of=of)
    for i in range(size__22(s.names)):
        x = fresh__1(k, at__22(s.names, i).v, at__4(types, i).v)
        x.fixed = (not isOwner__1(k.p, at__4(types, i).v))
        pushBack__17(made.named, x)
    for x in each__21(made.named):
        add__13(x.holds, of.holds)
        if (by := callOf__1(of)) is not None:
            turn_ = variable__1(text__2(b'a turn'), nothing__1(), at, x.depth)
            turn_.turns = by
            add__13(x.holds, holding__2(3, turn_))
    k.within = (n__ if (n__ := k.within + 1) <= 4294967295 else over__())
    bound__1(k, all__24(made.named), s.body, made.body)
    k.within = (n__ if 0 <= (n__ := k.within - 1) else over__())
    return asAct__13(made, at)


# steps.sk:34
def done__1(act):
    return Done__1(act.copy__(), False)


class DoFor__1(Thing__):
    __slots__ = ('named', 'low', 'high', 'body',)
    things__ = {'body': 0}

    def __init__(self, named=None, low=None, high=None, body=None):
        self.named = named
        self.low = low
        self.high = high
        self.body = Vec__36() if body is None else body

    def copy__(self):
        return DoFor__1(self.named, self.low, self.high, self.body.copy__())

    def set__(self, x):
        self.named = x.named
        self.low = x.low
        self.high = x.high
        self.body.set__(x.body)


# typed.sk:1063
def asAct__3(is_, at):
    return Act__1(is_, at)


class DoLoop__1(Thing__):
    __slots__ = ('word', 'test', 'body',)
    things__ = {'body': 0}

    def __init__(self, word=None, test=None, body=None):
        self.word = word
        self.test = test
        self.body = Vec__36() if body is None else body

    def copy__(self):
        return DoLoop__1(self.word, self.test, self.body.copy__())

    def set__(self, x):
        self.word = x.word
        self.test = x.test
        self.body.set__(x.body)


# typed.sk:1079
def asAct__4(is_, at):
    return Act__1(is_, at)


# vec.sk:117
def each__32(v):
    for i in range(size__58(v)):
        yield at__82(v, i).copy__()


class DoStep__1(Thing__):
    __slots__ = ('body', 'steps',)
    things__ = {'body': 0, 'steps': 0}

    def __init__(self, body=None, steps=None):
        self.body = Vec__36() if body is None else body
        self.steps = Vec__36() if steps is None else steps

    def copy__(self):
        return DoStep__1(self.body.copy__(), self.steps.copy__())

    def set__(self, x):
        self.body.set__(x.body)
        self.steps.set__(x.steps)


# typed.sk:1087
def asAct__5(is_, at):
    return Act__1(is_, at)


# typed.sk:1095
def asAct__6(is_, at):
    return Act__1(is_, at)


# steps.sk:552
def left__1(k, s, at):
    got__446 = labelOf__1(k, s.name)
    if got__446 is None:
        raise Error__(error__5(at, b'no block % is around this', s.name))
    return got__446


# steps.sk:567
def give__1(k, label, of, at):
    v = taken__1(k, of)
    if (t := label.want) is not None:
        v = given__1(k, v, t, v.at)
    elif (v.t.kind == 16):
        v = functionOf__1(k, v)
    elif ((v.t.kind != 13) and (v.t.kind != 14)):
        v = concrete__1(k, v)
    made = DoBreak__1(label=label, value=v)
    label.used = True
    pushBack__50(label.gives, Gives__1(at, made))
    return Done__1(asAct__7(made, at), True)


# typed.sk:1103
def asAct__7(is_, at):
    return Act__1(is_, at)


# steps.sk:341
def yields__1(k, of, at):
    got__447 = k.of
    if got__447 is None:
        fatal__1(b'shiton: a yield of nobody')
    x = got__447
    if (not frame__1(k).named):
        raise Error__(error__3(at, b'what yields has a name: fn f(...) -> T'))
    v = given__1(k, of, x.result, of.at)
    if isHolding__1(k.p, v.t):
        lasts__1(k, v.holds, 0, at, text__2(b'yielded'), v.t)
    return done__1(asAct__12(DoYield__1(value=v), at))


# check.sk:198
def frame__1(k):
    return at__83(k.frames, (n__ if 0 <= (n__ := size__49(k.frames) - 1) else over__())).v


# steps.sk:605
def isYielding__2(k):
    if (x := k.of) is not None:
        return (x.fn_.yields and at__83(k.frames, (n__ if 0 <= (n__ := size__49(k.frames) - 1) else over__())).v.named)
    return False


class DoReturn__1(Thing__):
    __slots__ = ('value',)
    things__ = {}

    def __init__(self, value=None):
        self.value = value

    def copy__(self):
        return DoReturn__1(self.value)

    def set__(self, x):
        self.value = x.value


# typed.sk:1119
def asAct__8(is_, at):
    return Act__1(is_, at)


# steps.sk:613
def gives__1(k, at):
    frame = frame__1(k)
    if isYielding__2(k):
        raise Error__(error__5(at, b'% yields what it gives: its return has no value', frame.name))
    if (t := frame.result) is not None:
        if ((t is nothing__1()) or (t.kind == 18)):
            raise Error__(error__5(at, b'% gives nothing', frame.name))


# steps.sk:626
def returns__1(k, v, at):
    frame = frame__1(k)
    while True:
        if (t := frame.result) is not None:
            gives__448 = given__1(k, v, t, v.at)
            break
        else:
            gives__448 = concrete__1(k, taken__1(k, v))
            break
        break
    got = gives__448
    frame.result = got.t
    returned__1(k, got, at)
    return Done__1(asAct__8(DoReturn__1(value=got), at), True)


# vec.sk:117
def each__33(v):
    for i in range(size__37(v)):
        yield at__60(v, i).v


class DoTail__1(Thing__):
    __slots__ = ('value',)
    things__ = {}

    def __init__(self, value=None):
        self.value = value

    def copy__(self):
        return DoTail__1(self.value)

    def set__(self, x):
        self.value = x.value


# typed.sk:1127
def asAct__9(is_, at):
    return Act__1(is_, at)


# steps.sk:694
def throws___1(k, of, at):
    if (not flies__1(k)):
        raise Error__(error__5(at, b'% does not say it throws', at__55(k.frames, 0).v.name))
    v = given__1(k, of, int__1(2), of.at)
    return Done__1(asAct__14(DoThrow__1(value=v), at), True)


# steps.sk:713
def new___1(k, at, t, given_):
    x = declared__1(k, at, t)
    if (v := given_) is not None:
        if isHolding__1(k.p, x.t):
            add__13(x.holds, v.holds)
            what = filled__1(b'in %', all__2(x.name))
            lasts__1(k, v.holds, (n__ if -2147483648 <= (n__ := x.depth) <= 2147483647 else over__()), at, what, x.t)
    return asAct__15(DoLocal__1(named=x, value=given_), at)


# steps.sk:734
def apart__3(k, s, at, v):
    if ((v.t.kind != 10) or (size__11(v.t.of) != size__22(s.names))):
        raise Error__(error__6(at, b'this is a %, and is given to % names', array__([said__5(v.t), said__4(num__2(size__22(s.names)))])))
    made = DoNames__1(value=v)
    for i in range(size__22(s.names)):
        name = at__22(s.names, i).v
        if (find__12(k, name.text) is not None):
            raise Error__(error__5(name, b'% is there already: a value of several is given to new names', name.text))
        t = at__26(v.t.of, i).v
        got = holding__1(asValue__26(VGot__1(), t, name), v.holds)
        act = new___1(k, name, t, got)
        if (local := asDoLocal__1(act)) is not None:
            pushBack__17(made.named, local.named)
    return asAct__16(made, at)


# steps.sk:899
def isNew__1(k, name):
    return ((((not is__2(name, b'_')) and (not begins__2(all__2(name), b'c.'))) and (not (find__12(k, name) is not None))) and (not isVariable__1(k.p, name)))


# steps.sk:908
def functionOf__1(k, v):
    got__449 = asVNamed__1(v.is_)
    if got__449 is None:
        return v
    named_ = got__449
    name = named_.name
    fns = orElse__4(get__3(k.p.functions, name), Fns__1())
    for f in each__8(fns.of):
        if f.yields:
            raise Error__(error__5(v.at, b'% yields: it is what a for goes through', name))
    if ((size__15(fns.of) != 1) or (size__5(at__78(fns.of, 0).v.letters) != 0)):
        raise Error__(error__6(v.at, b'which % is this? Name its type, f: fn(...) = %', array__([name, name])))
    f = at__78(fns.of, 0).v
    return given__1(k, v, function__4(f.result, all__11(f.params), f.throws_), v.at)


# steps.sk:764
def target__2(k, e):
    name = rootOf__1(e)
    while True:
        if (of := name) is not None:
            gives__450 = find__12(k, of)
            break
        else:
            gives__450 = None
            break
        break
    x = gives__450
    while True:
        if (of := x) is not None:
            gives__451 = of.read
            break
        else:
            gives__451 = False
            break
        break
    was = gives__451
    place = value__1(k, e)
    while True:
        if (of := x) is not None:
            if (root := place.root) is not None:
                gives__452 = (root is of)
                break
        gives__452 = False
        break
        break
    own = gives__452
    if (of := x) is not None:
        if own:
            of.read = was
    if (not place.place):
        raise Error__(error__3(e.at, b'this is no place to put a value in'))
    if place.changes:
        if (of := place.root) is not None:
            of.changed = True
            for i in range(1, size__49(k.frames)):
                if (here_ := at__55(k.frames, i).v.here) is not None:
                    of.shared = (of.shared or (of.depth <= here_.depth))
        return place
    if (field := asVField__1(place.is_)) is not None:
        if isClosed__1(k.p, at__67(place.of, 0).v.t, e.at):
            raise Error__(error__8(e.at, array__([b'% is what a % knows of its memory: only its file changes ', b'it']), array__([field.name, said__5(at__67(place.of, 0).v.t)])))
    while True:
        if (of := name) is not None:
            if (own or (not (x is not None))):
                gives__453 = of
                break
        gives__453 = text__2(b'what is behind a *T, with no mut,')
        break
        break
    what = gives__453
    raise Error__(error__5(e.at, b'% is not to be changed', what))


# steps.sk:928
def put__19(k, place, v, at):
    if (not isHolding__1(k.p, place.t)):
        return
    of = place
    while (((asVField__1(of.is_) is not None) or (asVIndex__1(of.is_) is not None)) or (asVDeref__1(of.is_) is not None)):
        of = at__46(of.of, 0).v
        ended__3(k, of.t, v, at)
    if (root := place.root) is not None:
        add__13(root.holds, v.holds)
        what = filled__1(b'in %', all__2(root.name))
        lasts__1(k, v.holds, (n__ if -2147483648 <= (n__ := root.depth) <= 2147483647 else over__()), at, what, place.t)
    elif isMaking__1(k, place):
        lasts__1(k, v.holds, 0, at, text__2(b'in what construct makes'), place.t)
    else:
        lasts__1(k, v.holds, -1, at, text__2(b'kept behind a pointer'), place.t)


class DoAssign__1(Thing__):
    __slots__ = ('to', 'value',)
    things__ = {}

    def __init__(self, to=None, value=None):
        self.to = to
        self.value = value

    def copy__(self):
        return DoAssign__1(self.to, self.value)

    def set__(self, x):
        self.to = x.to
        self.value = x.value


# typed.sk:1159
def asAct__10(is_, at):
    return Act__1(is_, at)


# steps.sk:865
def change__1(k, place, op_, of, at):
    if (bits := asVBits__1(place.is_)) is not None:
        raise Error__(error__5(at, b'% is some bits: it is given what it is by =', bits.name))
    numeric__1(place, at)
    t = place.t
    op = text__1(part__(all__2(op_), 0, (n__ if 0 <= (n__ := all__2(op_).n - 1) else over__())))
    shifts = (is__2(op, b'<<') or is__2(op, b'>>'))
    v = numeric__1(of, at)
    while True:
        if shifts:
            gives__454 = concrete__1(k, v)
            break
        else:
            gives__454 = given__1(k, v, t, v.at)
            break
        break
    v = gives__454
    if (n := copy__2(v.known)) is not None:
        wrong_ = ((n.below or (n.size >= t.count)) if shifts else (isZero__1(n.copy__()) and (is__2(op, b'/') or is__2(op, b'%'))))
        if wrong_:
            raise Error__(error__6(at, b'% % of a %', array__([op_, said__4(n.copy__()), said__5(t)])))
    return asAct__17(DoChange__1(to=place, value=v, op=op), at)


# typed.sk:354
def asVRaise__1(u):
    return as__(u.is_, VRaise__1)


# walk.sk:196
def valueOf__1(s):
    if (return_ := asReturn__1(s)) is not None:
        return copy__1(return_.value)
    if (break_ := asBreak__1(s)) is not None:
        return copy__1(break_.value)
    if (local := asLocal__1(s)) is not None:
        return copy__1(local.value)
    if (yield_ := asYield__1(s)) is not None:
        return yield_.value.copy__()
    if (throw_ := asThrow__1(s)) is not None:
        return throw_.value.copy__()
    if (names := asNames__1(s)) is not None:
        return names.value.copy__()
    if (assign := asAssign__1(s)) is not None:
        return assign.value.copy__()
    if (say := asSay__1(s)) is not None:
        return say.value.copy__()
    return None


class VGot__1(Thing__):
    __slots__ = ('text', 'home',)
    things__ = {}

    def __init__(self, text=None, home=None):
        self.text = text
        self.home = home

    def copy__(self):
        return VGot__1(self.text, self.home)

    def set__(self, x):
        self.text = x.text
        self.home = x.home


# program.sk:154
def asValue__26(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


class DoOtherwise__1(Thing__):
    __slots__ = ('value', 'error', 'body', 'then', 'got',)
    things__ = {'body': 0}

    def __init__(self, value=None, error=None, body=None, then=None, got=None):
        self.value = value
        self.error = error
        self.body = Vec__36() if body is None else body
        self.then = then
        self.got = got

    def copy__(self):
        return DoOtherwise__1(self.value, self.error, self.body.copy__(), copy__6(self.then), self.got)

    def set__(self, x):
        self.value = x.value
        self.error = x.error
        self.body.set__(x.body)
        self.then = x.then
        self.got = x.got


# steps.sk:1030
def leaving__2(k, s, v, at):
    if (of := asBreak__1(s)) is not None:
        return give__1(k, left__1(k, of, at), some__1(v), at)
    if (asReturn__1(s) is not None):
        gives__1(k, at)
        return returns__1(k, some__1(v), at)
    if (asYield__1(s) is not None):
        return yields__1(k, some__1(v), at)
    if (asThrow__1(s) is not None):
        return throws___1(k, some__1(v), at)
    return None


# steps.sk:1086
def nameIn__1(s):
    if (names := asNames__1(s)) is not None:
        return at__54(names.names, 0).v.text
    if (local := asLocal__1(s)) is not None:
        return local.name.text
    if (assign := asAssign__1(s)) is not None:
        if is__2(assign.op, b'='):
            if (name := asName__1(assign.to)) is not None:
                return name.name
    return text__2(b'value')


def copy__5(x):
    return None if x is None else x.copy__()


# typed.sk:1183
def asAct__11(is_, at):
    return Act__1(is_, at)


# steps.sk:1053
def afterElse__1(k, s, made):
    of = s.of
    at = of.first
    got = made.got
    if (asSay__1(of) is not None):
        return
    some__1(got)
    if (names := asNames__1(of)) is not None:
        made.then = apart__3(k, names, of.at, got)
    if (local := asLocal__1(of)) is not None:
        t = typeOf__3(k.p, local.of, k.letters)
        made.then = new___1(k, of.at, t, given__1(k, got, t, at))
    if (x := asAssign__1(of)) is not None:
        if (not is__2(x.op, b'=')):
            made.then = change__1(k, target__2(k, x.to), x.op, got, of.at)
            return
        if (name := asName__1(x.to)) is not None:
            if (is__2(name.name, b'_') or isNew__1(k, name.name)):
                made.then = new___1(k, x.to.at, got.t, got)
                return
        place = target__2(k, x.to)
        put__19(k, place, got, at)
        v = given__1(k, got, place.t, at)
        made.then = asAct__10(DoAssign__1(to=place, value=v), at)


# typed.sk:1111
def asAct__12(is_, at):
    return Act__1(is_, at)


# vec.sk:113
def at__73(v, i):
    return (s__455 := all__77(v)).a[s__455.o + (n__ if (n__ := i) < s__455.n else outside__(n__, s__455.n))]


# vec.sk:11
def all__72(v):
    return part__(array__(v.items.a), 0, v.count)


# go.sk:84
def no__1(at, what, of):
    return error__9(at, filled__1(b'the Go has no %', all__2(filled__2(what, array__([of])))))


# vec.sk:114
def at__74(v, i):
    return (s__456 := all__84(v)).a[s__456.o + (n__ if (n__ := i) < s__456.n else outside__(n__, s__456.n))]


# vec.sk:7
def size__54(v):
    return v.count


# map.sk:102
def grow__55(m):
    count = max__1((n__ if (n__ := size__3(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__3(m.slots, count)
    for i in range(size__54(m.entries)):
        slot__14(m, at__74(m.entries, i).hash_, i)


# map.sk:112
def slot__14(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__36(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__36(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())


# vec.sk:67
def pushBack__45(v, item):
    if (v.count == room__47(v)):
        grow__61(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__457 = item.copy__()
    (s__458 := array__(v.items.a)).a[s__458.o + (n__ if (n__ := v.count) < s__458.n else outside__(n__, s__458.n))].set__(t__457)
    v.count = ((v.count + 1) & 4294967295)


# go.sk:1377
def does__20(g, s):
    got__459 = s.named
    if got__459 is None:
        say__1(g, b'if % {', go__1(g, s.test))
        under__3(g, all__73(s.then), array__([]))
        otherwise__2(g, s)
        return
    x = got__459
    of = go__1(g, s.test)
    name = target__3(g, x)
    if (isNil__1(s.test.t) and (not is__2(name, b'_'))):
        say__4(g, b'if % := %; % != nil {', array__([name, of, name]))
    else:
        got = named__3(g, b'got')
        form = (b'if % := %; % != nil {' if isNil__1(s.test.t) else b'if % := %; %.ok {')
        say__4(g, form, array__([got, of, got]))
        form = (b'\t% = %.v' if is__2(name, b'_') else b'\t% := %.v')
        if (not isNil__1(s.test.t)):
            say__4(g, form, array__([name, got]))
    under__3(g, all__73(s.then), array__([x]))
    otherwise__2(g, s)


# go.sk:1414
def does__21(g, s):
    two = several__2(g, array__([s.low, s.high]))
    name = target__3(g, s.named)
    if is__2(name, b'_'):
        name = named__3(g, b'i')
    high = at__11(two.of, 1).v
    if (not isFixed__1(s.high)):
        end = named__3(g, b'end')
        say__4(g, b'for %, % := %, %; % < %; %++ {', array__([name, end, at__11(two.of, 0).v, high, name, end, name]))
    else:
        say__4(g, b'for % := %; % < %; %++ {', array__([name, at__11(two.of, 0).v, name, high, name]))
    under__3(g, all__73(s.body), array__([s.named]))
    say__2(g, b'}')


# go.sk:1436
def does__22(g, s):
    of = go__1(g, s.of)
    if s.of.throws_:
        raised__2(g)
    if (size__43(s.named) == 1):
        name = target__3(g, at__52(s.named, 0).v)
        if is__2(name, b'_'):
            say__1(g, b'for range % {', of)
        else:
            say__4(g, b'for % := range % {', array__([name, of]))
    else:
        got = named__3(g, b'got')
        say__4(g, b'for % := range % {', array__([got, of]))
        say__1(g, b'\t_ = %', got)
        for i in range(size__43(s.named)):
            name = target__3(g, at__52(s.named, i).v)
            if (not is__2(name, b'_')):
                say__4(g, b'\t% := %.a%', array__([name, got, said__4(num__2(i))]))
    under__3(g, all__73(s.body), all__60(s.named))
    say__2(g, b'}')


# go.sk:1464
def does__23(g, s):
    got__460 = s.test
    if got__460 is None:
        say__2(g, b'for {')
        under__3(g, all__73(s.body), array__([]))
        say__2(g, b'}')
        return
    test = got__460
    g.deep = (n__ if (n__ := g.deep + 1) <= 4294967295 else over__())
    of = piece__1(g, test)
    g.deep = (n__ if 0 <= (n__ := g.deep - 1) else over__())
    last = is__2(s.word, b'do')
    if ((not last) and (not (size__5(of.lines) != 0))):
        say__1(g, b'for % {', of.text)
        under__3(g, all__73(s.body), array__([]))
        say__2(g, b'}')
        return
    say__2(g, b'for {')
    if last:
        under__3(g, all__73(s.body), array__([]))
    append__7(g.lines, all__8(of.lines))
    say__1(g, b'\tif !% {', of.text)
    say__2(g, b'\t\tbreak')
    say__2(g, b'\t}')
    if (not last):
        under__3(g, all__73(s.body), array__([]))
    say__2(g, b'}')


# go.sk:1498
def does__24(g, s):
    say__2(g, b'{')
    under__3(g, all__73(s.body), array__([]))
    say__2(g, b'}')
    steps__2(g, all__73(s.steps))


# go.sk:1505
def does__25(g, s):
    blockOf__1(g, s)


# go.sk:1525
def does__26(g, s):
    label = s.label
    if (v := s.value) is not None:
        if (into := label.into) is not None:
            if (t := label.t) is not None:
                while True:
                    if isNumber__1(v):
                        gives__461 = numbered__1(v, t)
                        break
                    else:
                        gives__461 = v
                        break
                    break
                of = gives__461
                say__4(g, b'% = %', array__([into, go__1(g, of)]))
    got__462 = label.called
    if got__462 is None:
        fatal__1(b'shiton: a break of no block')
    name = got__462
    say__1(g, b'break %', name)


# go.sk:1540
def does__27(g, s):
    say__1(g, b'if !yield__(%) {', go__1(g, s.value))
    say__2(g, b'\treturn')
    say__2(g, b'}')


# go.sk:1546
def does__28(g, s):
    if (v := s.value) is not None:
        say__1(g, b'return %', go__1(g, v))
    else:
        say__2(g, b'return')


# go.sk:1553
def does__29(g, s):
    if ((s.value.t is nothing__1()) or (s.value.t.kind == 18)):
        say__3(g, go__1(g, s.value))
        say__2(g, b'return')
    else:
        say__1(g, b'return %', go__1(g, s.value))


# go.sk:1561
def does__30(g, s):
    raised__2(g)
    say__1(g, b'panic(thrown__{%})', go__1(g, s.value))


# go.sk:1292
def does__31(g, s):
    x = s.named
    pushBack__17(g.fresh, x)
    if (v := s.value) is not None:
        of = go__1(g, v)
        name = target__3(g, x)
        say__4(g, (b'% = %' if is__2(name, b'_') else b'% := %'), array__([name, of]))
    else:
        say__4(g, b'var % %', array__([target__3(g, x), goType__1(g, x.t)]))
    if (x.t.kind == 9):
        say__1(g, b'_ = %', local__1(g, x))


# go.sk:1308
def does__32(g, s):
    got = kept__2(g, go__1(g, s.value))
    for i in range(size__43(s.named)):
        x = at__52(s.named, i).v
        name = target__3(g, x)
        if (not is__2(name, b'_')):
            say__4(g, b'% := %.a%', array__([name, got, said__4(num__2(i))]))
        pushBack__17(g.fresh, x)


# go.sk:1322
def does__33(g, s):
    place = s.to
    ends_ = ends__3(g.p, place.t)
    v = go__1(g, s.value)
    to_ = piece__1(g, place)
    if (((ends_ or ((size__5(to_.lines) != 0) and (not isFixed__1(s.value)))) or ((not isQuiet__1(place)) and (not isStill__1(s.value)))) or ((not isQuiet__1(s.value)) and (not isStillThere__1(place)))):
        v = kept__2(g, v)
    append__7(g.lines, all__8(to_.lines))
    if ends_:
        say__4(g, b'%(&%)', array__([ender__1(g, place.t), to_.text]))
    say__4(g, b'% = %', array__([to_.text, v]))


# go.sk:1344
def does__34(g, s):
    place = s.to
    by = go__1(g, s.value)
    if (not isQuiet__1(s.value)):
        by = kept__2(g, by)
    to_ = piece__1(g, place)
    if ((size__5(to_.lines) != 0) and (not isFixed__1(s.value))):
        by = kept__2(g, by)
    append__7(g.lines, all__8(to_.lines))
    name = to_.text
    if ((not isQuiet__1(place)) or (asVIndex__1(place.is_) is not None)):
        name = filled__2(b'(*%)', array__([kept__2(g, filled__2(b'&%', array__([name])))]))
    say__4(g, b'% = %', array__([name, worked__2(g, s.op, place.t, name, by, s.value)]))


# go.sk:1365
def does__35(g, s):
    t = s.value.t
    of = go__1(g, s.value)
    if ((t is nothing__1()) or (t.kind == 18)):
        say__3(g, of)
    elif ends__3(g.p, t):
        say__4(g, b'%(&%)', array__([ender__1(g, t), kept__2(g, of)]))
    else:
        say__1(g, b'_ = %', of)


# go.sk:1567
def does__36(g, s):
    v = s.value
    got = named__3(g, b'got')
    got__463 = asVGot__1(s.got.is_)
    if got__463 is None:
        fatal__1(b'shiton: an else of nothing')
    told = got__463
    told.text = got
    vars_ = Vec__35()
    if (not v.throws_):
        say__4(g, b'% := %', array__([got, go__1(g, v)]))
        say__1(g, (b'if % == nil {' if isNil__1(v.t) else b'if !%.ok {'), got)
        if (not isNil__1(v.t)):
            told.text = filled__2(b'%.v', array__([got]))
    else:
        all_ = several__2(g, all__63(v.of))
        for i in range(size__36(v.of)):
            if (not isQuiet__1(at__67(v.of, i).v)):
                at__11(all_.of, i).v = kept__2(g, at__11(all_.of, i).v)
        error = text__2(b'_')
        if (x := s.error) is not None:
            error = target__3(g, x)
            pushBack__17(vars_, x)
        call_ = called__4(g, v, all__8(all_.of))
        failed = named__3(g, b'failed')
        if ((v.t is nothing__1()) or (v.t.kind == 18)):
            say__4(g, b'%, % := tryNothing__(func() { % })', array__([error, failed, call_]))
        else:
            unread = (isNone__1(copy__6(s.then)) and (not ends__3(g.p, v.t)))
            say__4(g, b'%, %, % := try__(func() % { return % })', array__([(text__2(b'_') if unread else got), error, failed, goType__1(g, v.t), call_]))
        say__1(g, b'if % {', failed)
    under__3(g, all__73(s.body), all__24(vars_))
    say__2(g, b'}')
    if (then := copy__6(s.then)) is not None:
        does__2(g, then)
    elif ends__3(g.p, v.t):
        say__4(g, b'%(&%)', array__([ender__1(g, v.t), got]))


# python.sk:320
def box__20(y, v):
    is_ = v.is_
    if (asVAddress__1(is_) is not None):
        if (x := asVLocal__1(at__67(v.of, 0).v.is_)) is not None:
            if (not isThing__1(x.of.t)):
                x.of.boxed = True
    for x in each__17(v.of):
        box__20(y, x)
    if (x := asVLambda__1(is_)) is not None:
        box__1(y, all__27(x.of.body))
    if (x := asVClosure__1(is_)) is not None:
        box__1(y, all__27(x.steps))
    if (x := asVBlock__1(is_)) is not None:
        box__1(y, all__27(x.of.body))
    if (x := asVLater__1(is_)) is not None:
        box__20(y, x.of)


# vec.sk:11
def all__73(v):
    return part__(array__(v.items.a), 0, v.count)


class DoEach__1(Thing__):
    __slots__ = ('named', 'of', 'body',)
    things__ = {'named': 0, 'body': 0}

    def __init__(self, named=None, of=None, body=None):
        self.named = Vec__35() if named is None else named
        self.of = of
        self.body = Vec__36() if body is None else body

    def copy__(self):
        return DoEach__1(self.named.copy__(), self.of, self.body.copy__())

    def set__(self, x):
        self.named.set__(x.named)
        self.of = x.of
        self.body.set__(x.body)


# python.sk:342
def box__21(y, v):
    if (x := v) is not None:
        box__20(y, x)


class DoThrow__1(Thing__):
    __slots__ = ('value',)
    things__ = {}

    def __init__(self, value=None):
        self.value = value

    def copy__(self):
        return DoThrow__1(self.value)

    def set__(self, x):
        self.value = x.value


class DoLocal__1(Thing__):
    __slots__ = ('named', 'value',)
    things__ = {}

    def __init__(self, named=None, value=None):
        self.named = named
        self.value = value

    def copy__(self):
        return DoLocal__1(self.named, self.value)

    def set__(self, x):
        self.named = x.named
        self.value = x.value


class DoNames__1(Thing__):
    __slots__ = ('named', 'value',)
    things__ = {'named': 0}

    def __init__(self, named=None, value=None):
        self.named = Vec__35() if named is None else named
        self.value = value

    def copy__(self):
        return DoNames__1(self.named.copy__(), self.value)

    def set__(self, x):
        self.named.set__(x.named)
        self.value = x.value


class DoChange__1(Thing__):
    __slots__ = ('to', 'value', 'op',)
    things__ = {}

    def __init__(self, to=None, value=None, op=None):
        self.to = to
        self.value = value
        self.op = op

    def copy__(self):
        return DoChange__1(self.to, self.value, self.op)

    def set__(self, x):
        self.to = x.to
        self.value = x.value
        self.op = x.op


def copy__6(x):
    return None if x is None else x.copy__()


# python.sk:1491
def conditional__1(y, s, word):
    t = s.test.t
    if (x := s.named) is not None:
        if isDouble__1(t):
            got = kept__1(y, given__5(y, s.test), b'got')
            say__6(y, b'if % is not None:', got)
            say__5(y, b'    % = %[0]', array__([target__1(y, x), got]))
        else:
            of = given__5(y, s.test)
            say__5(y, b'% (% := %) is not None:', array__([text__2(word), target__1(y, x), of]))
        under__2(y, all__73(s.then), array__([x]))
    else:
        say__5(y, b'% %:', array__([text__2(word), py__1(y, s.test)]))
        under__2(y, all__73(s.then), array__([]))
    if (not (size__58(s.other) != 0)):
        return
    if (size__58(s.other) == 1):
        if (other := asDoIf__1(at__82(s.other, 0))) is not None:
            if (not hasSteps__1(other.test)):
                if ((other.named is None) or (not isDouble__1(other.test.t))):
                    conditional__1(y, other, b'elif')
                    return
    say__7(y, b'else:')
    under__2(y, all__73(s.other), array__([]))


# python.sk:457
def several__1(y, values):
    return several__3(y, values, False)


class Texts__1(Thing__):
    __slots__ = ('of',)
    things__ = {'of': 0}

    def __init__(self, of=None):
        self.of = Vec__2() if of is None else of

    def copy__(self):
        return Texts__1(self.of.copy__())

    def set__(self, x):
        self.of.set__(x.of)


# python.sk:1526
def level__1(y, head, label, steps, vars_, first, last):
    level_ = Level__1(label=label)
    was = Vec__2()
    swap__(was, y.lines, 0)
    say__8(y, head)
    pushBack__51(y.frame.levels, level_)
    y.deep = (n__ if (n__ := y.deep + 1) <= 4294967295 else over__())
    before = size__5(y.lines)
    if (test := first) is not None:
        leaves__1(y, test)
    within__2(y, steps, vars_)
    if (test := last) is not None:
        leaves__1(y, test)
    if (label is not None):
        say__7(y, b'break')
    if (size__5(y.lines) == before):
        say__7(y, b'pass')
    y.deep = (n__ if 0 <= (n__ := y.deep - 1) else over__())
    pop__7(y.frame.levels)
    swap__(was, y.lines, 0)
    if (out := level_.out) is not None:
        say__6(y, b'% = False', out)
    append__7(y.lines, all__8(was))
    for name in each__3(level_.through):
        say__6(y, b'if %:', name)
        say__7(y, b'    break')


# python.sk:411
def py__1(y, v):
    got__464 = copy__2(v.known)
    if got__464 is None:
        return written__1(y, v.is_, v)
    n = got__464
    if (v.t.kind == 2):
        return text__2((b'False' if isZero__1(n.copy__()) else b'True'))
    return said__4(n.copy__())


# python.sk:1138
def raised__1(y):
    if (not y.frame.throws_):
        y.frame.raises = True


# python.sk:289
def hasSteps__1(v):
    is_ = v.is_
    if (((asVLambda__1(is_) is not None) or (asVClosure__1(is_) is not None)) or (asVBlock__1(is_) is not None)):
        return True
    if (x := asVLater__1(is_)) is not None:
        return hasSteps__1(x.of)
    for x in each__17(v.of):
        if hasSteps__1(x):
            return True
    return False


# python.sk:421
def given__5(y, v):
    of = py__1(y, v)
    if v.place:
        return another__1(y, v.t, of)
    return of


# vec.sk:7
def size__55(v):
    return v.count


class Level__1(Thing__):
    __slots__ = ('label', 'out', 'through',)
    things__ = {'through': 0}

    def __init__(self, label=None, out=None, through=None):
        self.label = label
        self.out = out
        self.through = Vec__2() if through is None else through

    def copy__(self):
        return Level__1(self.label, self.out, self.through.copy__())

    def set__(self, x):
        self.label = x.label
        self.out = x.out
        self.through.set__(x.through)


# vec.sk:114
def at__75(v, i):
    return item__(all__85(v), i)


# python.sk:589
def put__20(all_, name):
    for x in each__3(all_):
        if same__2(x, name):
            return
    pushBack__2(all_, name)


# typed.sk:290
def asVLocal__1(u):
    return as__(u.is_, VLocal__1)


# out.sk:58
def isIdle__1(v):
    is_ = v.is_
    if (((((((((asVCast__1(is_) is not None) or (asVWhole__1(is_) is not None)) or (asVNew__1(is_) is not None)) or (asVSliced__1(is_) is not None)) or (asVListed__1(is_) is not None)) or (asVLambda__1(is_) is not None)) or (asVClosure__1(is_) is not None)) or (asVPlaceOfC__1(is_) is not None)) or (asVBits__1(is_) is not None)):
        return False
    if (not isQuiet__1(v)):
        return False
    return areIdle__1(all__54(v.of))


# python.sk:461
def kept__1(y, what, name):
    name_ = named__4(y, name)
    say__5(y, b'% = %', array__([name_, what]))
    return name_


# python.sk:304
def hasIndex__1(v):
    if (asVIndex__1(v.is_) is not None):
        return True
    for x in each__17(v.of):
        if hasIndex__1(x):
            return True
    return False


# python.sk:655
def whereIs__1(y, of):
    is_ = of.is_
    if isThing__1(of.t):
        return py__1(y, of)
    if (x := asVLocal__1(is_)) is not None:
        return own__2(y, x.of.name)
    if (x := asVGlobal__1(is_)) is not None:
        py__1(y, of)
        return filled__2(b"Field__(G__, '%')", array__([own__2(y, x.of.name)]))
    if (x := asVField__1(is_)) is not None:
        class__1(y, at__67(of.of, 0).v.t)
        return filled__2(b"Field__(%, '%')", array__([py__1(y, at__67(of.of, 0).v), own__2(y, x.name)]))
    if (asVDeref__1(is_) is not None):
        return py__1(y, at__67(of.of, 0).v)
    if (asVIndex__1(is_) is not None):
        two = several__3(y, all__63(of.of), True)
        if (at__67(of.of, 0).v.t.kind == 8):
            return filled__2(b'item__(%, %)', array__([at__11(two.of, 0).v, at__11(two.of, 1).v]))
        return filled__2(b'Item__(%, %)', array__([at__11(two.of, 0).v, within__3(at__11(two.of, 1).v, of)]))
    raise Error__(error__3(of.at, b'the Python has no pointer to that'))


# python.sk:767
def operated__1(op, t, a, b, known):
    if ((is__2(op, b'&') or is__2(op, b'|')) or is__2(op, b'^')):
        return filled__2(b'(% % %)', array__([a, op, b]))
    if ((is__2(op, b'+') or is__2(op, b'-')) or is__2(op, b'*')):
        of = filled__2(b'% % %', array__([a, op, b]))
        less = is__2(op, b'-')
        return fits__1(t, of, (isSigned__1(t) or less), (isSigned__1(t) or (not less)))
    width_ = said__4(num__2(t.count))
    if (is__2(op, b'<<') or is__2(op, b'>>')):
        by = (filled__2(b'by__(%, %)', array__([b, width_])) if (known is None) else b)
        of = filled__2(b'(% % %)', array__([a, op, by]))
        if is__2(op, b'<<'):
            return around__2(t, of)
        return of
    if isSigned__1(t):
        form = (b'quotient__(%, %, %)' if is__2(op, b'/') else b'rest__(%, %, %)')
        return filled__2(form, array__([a, b, width_]))
    by = filled__2(b'some__(%)', array__([b]))
    if (n := copy__2(known)) is not None:
        if (not isZero__1(n.copy__())):
            by = b
    return filled__2(b'(% % %)', array__([a, text__2((b'//' if is__2(op, b'/') else b'%')), by]))


# typed.sk:634
def asVGot__1(u):
    return as__(u.is_, VGot__1)


# out.sk:80
def areIdle__1(all_):
    for v in each__35(all_):
        if (not isIdle__1(v)):
            return False
    return True


# python.sk:315
def isSame__2(v):
    return ((isFixed__1(v) and (not (asVGot__1(v.is_) is not None))) and (not (asVBlock__1(v.is_) is not None)))


# python.sk:1028
def called__3(y, v, args):
    if (asVThrough__1(v.is_) is not None):
        return filled__2(b'%(%)', array__([args.a[args.o + (n__ if (n__ := 0) < args.n else outside__(n__, args.n))], listed__1(rest__8(args, 1))]))
    if (x := asVCallOfC__1(v.is_)) is not None:
        return filled__2(b'%(%)', array__([ofC__3(y, x.name, v.at), listed__1(args)]))
    if (x := asVCall__1(v.is_)) is not None:
        if x.of.fn_.foreign:
            return foreign__1(y, x.of, args)
        return filled__2(b'%(%)', array__([function__3(y, x.of), listed__1(args)]))
    if (x := asVConstruct__1(v.is_)) is not None:
        return constructed__1(y, x.of, v.t, v.throws_, args)
    if (x := asVNewConstruct__1(v.is_)) is not None:
        return constructed__1(y, x.of, to__1(v.t), v.throws_, args)
    fatal__1(b'shiton: a call of nothing')


# python.sk:1341
def under__2(y, steps, vars_):
    y.deep = (n__ if (n__ := y.deep + 1) <= 4294967295 else over__())
    before = size__5(y.lines)
    within__2(y, steps, vars_)
    if (size__5(y.lines) == before):
        say__7(y, b'pass')
    y.deep = (n__ if 0 <= (n__ := y.deep - 1) else over__())


class Around__1(Thing__):
    __slots__ = ('name', 'gives',)
    things__ = {}

    def __init__(self, name=None, gives=False):
        self.name = name
        self.gives = gives

    def copy__(self):
        return Around__1(self.name, self.gives)

    def set__(self, x):
        self.name = x.name
        self.gives = x.gives


# vec.sk:67
def pushBack__46(v, item):
    if (v.count == room__48(v)):
        grow__62(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__465 = item.copy__()
    (s__466 := array__(v.items.a)).a[s__466.o + (n__ if (n__ := v.count) < s__466.n else outside__(n__, s__466.n))].set__(t__465)
    v.count = ((v.count + 1) & 4294967295)


# vec.sk:86
def pop__6(v):
    if (not (v.count != 0)):
        return None
    v.count = (n__ if 0 <= (n__ := v.count - 1) else over__())
    return (s__467 := array__(v.items.a)).a[s__467.o + (n__ if (n__ := v.count) < s__467.n else outside__(n__, s__467.n))].copy__()


# parse.sk:1134
def tested__1(p, body):
    at = at__54(p.tokens, (n__ if 0 <= (n__ := p.i - 1) else over__())).v
    name = None
    if ((now__1(p).kind == 1) and says__1(ahead__1(p, 1), b'=')):
        name = name__1(p)
        need__1(p, b'=')
        if says__1(at, b'when'):
            raise Error__(error__3(at, b'a when names nothing: what it asks the compiler knows'))
    return asStep__16(If__1(word=at.text, name=name, test=expression__1(p), body=body, other=None, otherwise=None), at, at)


# source.sk:62
def error__11(at, what, more, a):
    return error__10(at, what, bytesOf__(more), a)


# tree.sk:763
def asStep__11(is_, at, first):
    return Step__1(is_, at, first)


# tree.sk:286
def asExpr__16(is_, at):
    return Expr__1(is_, at)


# vec.sk:114
def at__76(v, i):
    return (s__468 := all__86(v)).a[s__468.o + (n__ if (n__ := i) < s__468.n else outside__(n__, s__468.n))]


# parse.sk:1178
def hasBody__1(s):
    return ((((((asIf__1(s) is not None) or (asFor__1(s) is not None)) or (asLoop__1(s) is not None)) or (asStepping__1(s) is not None)) or (asBlock__1(s) is not None)) or (asOtherwise__1(s) is not None))


# tree.sk:651
def asStep__12(is_, at, first):
    return Step__1(is_, at, first)


# parse.sk:1043
def around__1(p, name):
    i = size__44(p.blocks)
    while (i > p.others):
        i = (n__ if 0 <= (n__ := i - 1) else over__())
        if same__4(at__84(p.blocks, i).name, name):
            return at__84(p.blocks, i).copy__()
    return None


# vec.sk:114
def at__77(v, i):
    return (s__469 := all__87(v)).a[s__469.o + (n__ if (n__ := i) < s__469.n else outside__(n__, s__469.n))]


# tree.sk:683
def asStep__13(is_, at, first):
    return Step__1(is_, at, first)


# parse.sk:789
def ending__3(e):
    if (binary := asBinary__1(e)) is not None:
        return ending__3(binary.right)
    if (unary := asUnary__1(e)) is not None:
        return ending__3(unary.of)
    return asGiving__1(e)


# tree.sk:755
def asStep__14(is_, at, first):
    return Step__1(is_, at, first)


# vec.sk:117
def each__34(v):
    for i in range(size__45(v)):
        yield at__63(v, i).copy__()


# tree.sk:731
def asStep__15(is_, at, first):
    return Step__1(is_, at, first)


class VTruth__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VTruth__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


# program.sk:154
def asValue__27(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# check.sk:2084
def isRight__1(op, a, b):
    if is__2(op, b'=='):
        return same__6(a.copy__(), b.copy__())
    if is__2(op, b'!='):
        return (not same__6(a.copy__(), b.copy__()))
    if is__2(op, b'<'):
        return isLess__1(a.copy__(), b.copy__())
    if is__2(op, b'>'):
        return isLess__1(b.copy__(), a.copy__())
    if is__2(op, b'<='):
        return (not isLess__1(b.copy__(), a.copy__()))
    return (not isLess__1(a.copy__(), b.copy__()))


class VCompare__1(Thing__):
    __slots__ = ('op',)
    things__ = {}

    def __init__(self, op=None):
        self.op = op

    def copy__(self):
        return VCompare__1(self.op)

    def set__(self, x):
        self.op = x.op


# program.sk:154
def asValue__28(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# numbers.sk:113
def foldedIn__1(op, a, b, at, t):
    if is__2(op, b'+'):
        return plus__1(a.copy__(), b.copy__())
    if is__2(op, b'-'):
        return plus__1(a.copy__(), minus__1(b.copy__()))
    if is__2(op, b'*'):
        return times__1(a.copy__(), b.copy__())
    if (is__2(op, b'/') or is__2(op, b'%')):
        if isZero__1(b.copy__()):
            raise Error__(error__3(at, b'a division by 0'))
        if is__2(op, b'/'):
            return signed__1((a.below != b.below), (a.size // some__(b.size)))
        return signed__1(a.below, (a.size % some__(b.size)))
    if (is__2(op, b'<<') or is__2(op, b'>>')):
        while True:
            if (of := t) is not None:
                gives__470 = of.count
                break
            else:
                gives__470 = 64
                break
            break
        width_ = gives__470
        if (b.below or (b.size >= width_)):
            while True:
                if (of := t) is not None:
                    gives__471 = said__5(of)
                    break
                else:
                    gives__471 = text__2(b'number')
                    break
                break
            what = gives__471
            raise Error__(error__6(at, b'a shift by % of a %', array__([said__4(b.copy__()), what])))
        by = (b.size & 4294967295)
        if is__2(op, b'<<'):
            return times__1(a.copy__(), num__5(((1 << by__(by, 64)) & 18446744073709551615)))
        if a.below:
            return signed__1(True, (n__ if (n__ := ((n__ if 0 <= (n__ := a.size - 1) else over__()) >> by__(by, 64)) + 1) <= 18446744073709551615 else over__()))
        return num__5((a.size >> by__(by, 64)))
    x = bitsOf__1(a.copy__())
    y = bitsOf__1(b.copy__())
    if is__2(op, b'&'):
        return ofBits__1((a.below and b.below), (x & y))
    if is__2(op, b'|'):
        return ofBits__1((a.below or b.below), (x | y))
    return ofBits__1((a.below != b.below), (x ^ y))


class VDeref__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VDeref__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


# program.sk:154
def asValue__29(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# typed.sk:474
def asVBits__1(u):
    return as__(u.is_, VBits__1)


class VBits__1(Thing__):
    __slots__ = ('name',)
    things__ = {}

    def __init__(self, name=None):
        self.name = name

    def copy__(self):
        return VBits__1(self.name)

    def set__(self, x):
        self.name = x.name


class VAddress__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VAddress__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


# program.sk:154
def asValue__30(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# numbers.sk:88
def bitsOf__1(n):
    return (((0 - n.size) & 18446744073709551615) if n.below else n.size)


# numbers.sk:10
def num__5(n):
    return Num__1(False, n)


# numbers.sk:91
def ofBits__1(below, bits):
    return signed__1(below, (((0 - bits) & 18446744073709551615) if below else bits))


# vec.sk:11
def all__74(v):
    return part__(array__(v.items.a), 0, v.count)


# check.sk:1488
def unplaced__1(k, v, e):
    says_ = saysOf__1(k, e)
    params = Vec__1()
    for i in range(size__25(e.head.params)):
        if (name := at__25(e.head.params, i).name) is not None:
            got__472 = at__28(says_.types, (n__ if (n__ := i + 1) <= 4294967295 else over__())).v
            if got__472 is None:
                raise Error__(error__6(name, b'what is %? Nothing says it here: fn(%: T)', array__([name.text, name.text])))
            t = got__472
            pushBack__1(params, t)
    throws_ = e.head.throws_
    while True:
        if (t := at__28(says_.types, 0).v) is not None:
            gives__473 = t
            break
        else:
            gives__473 = to__1(lambda__1(k, v, e, all__11(params), None, throws_).t)
            break
        break
    result = gives__473
    return lambda__1(k, v, e, all__11(params), result, throws_)


# core.sk:160
def each__35(s):
    for i in range(s.n):
        yield s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))]


class VCount__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VCount__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


# program.sk:154
def asValue__31(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# check.sk:1791
def items__1(v, at):
    if (v.t.kind == 8):
        t = maybe__1(pointer__1(to__1(v.t), v.t.changes))
        return holding__1(with__1(asValue__43(VItems__1(), t, at), v), v.holds)
    t = pointer__1(to__1(v.t), v.changes)
    return holding__1(with__1(asValue__43(VItems__1(), t, at), v), address__1(v, at).holds)


# names.sk:528
def hasBits__1(l, name):
    for x in each__3(l.bits):
        if same__2(x, name):
            return True
    return False


# program.sk:154
def asValue__32(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


class VField__1(Thing__):
    __slots__ = ('name',)
    things__ = {}

    def __init__(self, name=None):
        self.name = name

    def copy__(self):
        return VField__1(self.name)

    def set__(self, x):
        self.name = x.name


# program.sk:154
def asValue__33(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# program.sk:1649
def isClosed__1(p, t, at):
    if (t.kind != 5):
        return False
    record = record__1(p, t.name)
    if same__2(record.at.path, at.path):
        return False
    if (size__5(keptBy__1(p, record).names) != 0):
        return True
    for i in range(size__6(record.fields)):
        if (shape := copy__3(at__3(record.fields, i).said)) is not None:
            if (named_ := asNamed__1(shape)) is not None:
                if is__2(named_.name, b'Array'):
                    return True
    return False


# calls.sk:629
def choice__2(k, name, at, fns, args, on, types):
    all_ = Vec__32()
    if (first := on) is not None:
        pushBack__38(all_, first)
    append__13(all_, args)
    fit = Vec__56()
    fitting__1(k, fns, all__63(all_), types, False, fit)
    if ((on is not None) and (not (size__59(fit) != 0))):
        fitting__1(k, fns, all__63(all_), types, True, fit)
    best = None
    count = 0
    for one_ in each__38(fit):
        least_ = True
        if (size__59(fit) > 1):
            for other in each__38(fit):
                if (not takesAll__1(k.p, other.f, one_.f)):
                    least_ = False
        if least_:
            best = one_
            count = (n__ if -2147483648 <= (n__ := count + 1) <= 2147483647 else over__())
    if (count != 1):
        unchosen__1(k, name, at, all__63(all_), (on is not None), (types.n != 0), fit, fns)
    got__474 = best
    if got__474 is None:
        fatal__1(b'shiton: no function was chosen')
    got = got__474
    inferred__1(k, got.f, all__63(got.values), got.letters)
    given_ = Vec__32()
    for i in range(size__36(got.values)):
        v = at__67(got.values, i).v
        t = replaced__1(at__4(got.f.params, i).v, got.letters)
        pushBack__38(given_, given__2(k, v, t, v.at, got.f.fields))
    return Choice__1(f=got.f, letters=got.letters, values=taken__(given_, Vec__32(), 0))


class Choice__1(Thing__):
    __slots__ = ('f', 'letters', 'values',)
    things__ = {'values': 0}

    def __init__(self, f=None, letters=None, values=None):
        self.f = f
        self.letters = letters
        self.values = Vec__32() if values is None else values

    def copy__(self):
        return Choice__1(self.f, self.letters, self.values.copy__())

    def set__(self, x):
        self.f = x.f
        self.letters = x.letters
        self.values.set__(x.values)


# calls.sk:751
def sure__1(k, f, letters, values, at):
    p = k.p
    for i in range(size__5(letters.names)):
        if (t := at__29(letters.types, i).v) is not None:
            name = at__6(letters.names, i).v
            into = 0
            for of in each__15(f.params):
                if mayChange__1(of, name):
                    into = (n__ if -2147483648 <= (n__ := into + 1) <= 2147483647 else over__())
            if (isFunctional__1(p, t) and (into != 0)):
                for j in range(values.n):
                    if says__3(at__26(f.params, j).v, name):
                        if ((into > 1) or (not mayChange__1(at__26(f.params, j).v, name))):
                            what = filled__1(b'kept by %', all__2(f.name))
                            lasts__1(k, values.a[values.o + (n__ if (n__ := j) < values.n else outside__(n__, values.n))].holds, -1, at, what, t)
    if (not f.foreign):
        return
    for i in range(size__5(letters.names)):
        if (t := at__29(letters.types, i).v) is not None:
            name = at__6(letters.names, i).v
            writes = False
            for of in each__15(f.params):
                writes = (writes or mayChange__1(of, name))
            if (writes and isShort__1(p, t)):
                raise Error__(error__8(at, array__([b"% would keep a %: a pointer is a parameter's or a ", b"local's, and %"]), array__([f.name, said__5(t), why__1(p, t)])))
            if (is__2(f.name, b'ref') or is__2(f.name, b'delete')):
                if (not has__3(p.refs, t)):
                    put__14(p.refs, t, at)
            if ((is__2(f.name, b'any') or is__2(f.name, b'as')) and (not lives__1(p, t))):
                raise Error__(error__5(at, b'an Any is of what new makes, and nothing makes % so', filled__1(b'a %', all__2(said__5(t)))))
            if (is__2(f.name, b'copy') and isOwner__1(p, t)):
                raise Error__(error__7(at, array__([b'a % is not copied: say where it is, &x, or take it from ', b'there, take(&x)']), said__5(t)))
            if is__2(f.name, b'take'):
                zeroed__1(p, t, at, text__2(b'take leaves zeros'))


# typed.sk:498
def asVAddress__1(u):
    return as__(u.is_, VAddress__1)


# calls.sk:617
def derefed__1(v, at):
    return with__1(asValue__29(VDeref__1(), to__1(v.t), at), v)


# core.sk:138
def rest__7(s, off):
    return part__(s, off, (n__ if 0 <= (n__ := s.n - off) else over__()))


# calls.sk:269
def heldIn__1(k, all_):
    some_ = Vec__32()
    for v in each__35(all_):
        if isHolding__1(k.p, v.t):
            pushBack__38(some_, v)
    return heldBy__1(all__63(some_))


# program.sk:154
def asValue__34(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# program.sk:154
def asValue__35(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# check.sk:1148
def ofC__2(k, name, at):
    names = k.p.names
    got = value__5(names, name, at)
    short_ = text__1(rest__2(all__2(name), 2))
    what = got.of
    if (got.group == 0):
        isCallable__1(what, name, at)
        takes_ = takesOfC__1(what)
        t = functionOfC__1(typeOfC__1(must__1(what, b'result')), all__17(takes_.of), has__13(what, b'variadic'))
        return asValue__44(VOfC__1(name=symbolOf__1(what, short_), of=what), t, at)
    if (got.group == 3):
        v = asValue__45(VPlaceOfC__1(name=short_, of=what), typeOfC__1(what), at)
        v.place = True
        v.changes = True
        return v
    if (got.group == 2):
        how = at__6(what.keys, 0).v
        of = filled__1(b'c.%', all__2(at__69(what.of, 0).v.text))
        if is__2(how, b'is'):
            return ofC__2(k, of, at)
        v = callOfC__1(k, of, array__([]), at)
        if is__2(how, b'call'):
            return v
        return behind__2(as___1(v, to__1(v.t)), at)
    t = typeOfC__1(at__69(what.of, 0).v)
    value = at__69(what.of, 1).v
    if (t.kind == 1):
        raise Error__(error__6(at, b'% is a %, and there are none in the language', array__([name, said__5(t)])))
    if (t is boolean__1()):
        return constant__1(num__3((is__2(value.text, b'true') or is__2(value.text, b'1'))), t, at)
    if (t.kind == 0):
        return constant__1(numeral__1(value), basic__1(13), at)
    if (value.kind == 2):
        return asValue__20(VText__1(bytes_=value.text), basic__1(4), at)
    return with__1(asValue__46(VCast__1(), t, at), constant__1(numeral__1(value), int__1(6), at))


# check.sk:1238
def callOfC__1(k, name, args, at):
    names = k.p.names
    got_ = find__16(names, name, 0, 1, at)
    got__475 = copy__4(got_)
    if got__475 is None:
        none__1(names, name, at)
        return constant__1(num__1(0), nothing__1(), at)
    got = got__475
    what = got.of
    isCallable__1(what, name, at)
    params = takesOfC__1(what)
    count = size__11(params.of)
    any_ = has__13(what, b'variadic')
    if ((args.n != count) and ((not any_) or (args.n < count))):
        raise Error__(error__6(at, b'% takes %%, not %', array__([name, text__2((b'at least ' if any_ else b'')), said__4(num__2(count)), said__4(num__2(args.n))])))
    given_ = Vec__32()
    for i in range(args.n):
        v = args.a[args.o + (n__ if (n__ := i) < args.n else outside__(n__, args.n))]
        if (i < count):
            pushBack__38(given_, given__1(k, v, at__26(params.of, i).v, v.at))
        else:
            pushBack__38(given_, anything__1(k, name, v))
    while True:
        if has__13(what, b'never'):
            gives__476 = basic__1(18)
            break
        else:
            gives__476 = typeOfC__1(must__1(what, b'result'))
            break
        break
    t = gives__476
    sound__1(k.p, t, at)
    symbol = symbolOf__1(what, text__1(rest__2(all__2(name), 2)))
    made = asValue__47(VCallOfC__1(name=symbol, of=what), t, at)
    append__13(made.of, all__63(given_))
    if isHolding__1(k.p, t):
        made.holds = heldIn__1(k, all__63(given_))
    return made


class VGlobal__1(Thing__):
    __slots__ = ('of',)
    things__ = {}

    def __init__(self, of=None):
        self.of = of

    def copy__(self):
        return VGlobal__1(self.of)

    def set__(self, x):
        self.of = x.of


# program.sk:154
def asValue__36(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# program.sk:154
def asValue__37(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# calls.sk:947
def selected__1(k, e, at):
    args = e.args.of
    if ((size__45(args) != 3) or (size__34(e.types) != 0)):
        raise Error__(error__3(at, b'select takes a condition and two values'))
    test = truth__1(value__1(k, at__65(args, 0)))
    two = Pair__1(taken__1(k, value__1(k, at__65(args, 1))), taken__1(k, value__1(k, at__65(args, 2))))
    s = two.a.t
    t = two.b.t
    if (isNumeric__1(s) and isNumeric__1(t)):
        two.set__(peers__1(k, two.a, two.b, at))
    elif (s is not t):
        if (v := fitted__1(k, two.b, s, False)) is not None:
            two.b = v
        elif (v := fitted__1(k, two.a, t, False)) is not None:
            two.a = v
        else:
            raise Error__(error__6(at, b'select is of a % or a %: of which?', array__([said__5(s), said__5(t)])))
    made = asValue__48(VSelect__1(), two.a.t, at)
    append__13(made.of, all__88(array__([test, two.a, two.b])))
    made.holds = both__1(two.a.holds, two.b.holds)
    return made


# calls.sk:986
def wrapOf__1(k, e, at):
    t = typeIn__1(k, e)
    if ((t.kind != 0) or (size__45(e.args.of) != 1)):
        raise Error__(error__3(at, b'wrap<T>(x) is the bits of a number that a T has'))
    v = settled__1(k, numeric__1(value__1(k, at__65(e.args.of, 0)), at))
    if (n := copy__2(v.known)) is not None:
        return constant__1(wrapped__1(t, n.copy__()), t, at)
    return with__1(asValue__38(VWrap__1(), t, at), v)


# calls.sk:1007
def pointed__1(k, e, at):
    t = typeIn__1(k, e)
    size = int__1(6)
    if (((not isAddress__1(t)) and (t is not size)) or (size__45(e.args.of) != 1)):
        raise Error__(error__2(at, array__([b'cast<*T>(p) is of a pointer, and cast<usize>(p) is where it ', b'is to'])))
    v = some__1(value__1(k, at__65(e.args.of, 0)))
    if isNumber__1(v):
        v = given__1(k, v, size, v.at)
    if ((not isAddress__1(v.t)) and ((v.t is not size) or (t is size))):
        raise Error__(error__6(v.at, b'no % is made of % so', array__([said__5(t), article__2(v.t)])))
    if (((v.t.kind == 7) and (t.kind != 7)) and (t is not size)):
        raise Error__(error__5(v.at, b'this is a %, which may be none: if x = ..., or an else', said__5(v.t)))
    for x in each__27(array__([there__1(t), there__1(v.t)])):
        if (x.kind == 6):
            if lives__1(k.p, to__1(x)):
                raise Error__(error__5(at, b'no cast is of a %: a GC has it, and moves it', said__5(x)))
    sound__1(k.p, t, at)
    made = with__1(asValue__46(VCast__1(), t, at), v)
    if (t is not size):
        made.holds = v.holds
    return made


# calls.sk:1051
def sliced__1(k, e, at):
    if ((size__45(e.args.of) != 2) or (size__34(e.types) != 0)):
        raise Error__(error__3(at, b'slice takes a pointer and a count'))
    v = some__1(value__1(k, at__65(e.args.of, 0)))
    count = given__1(k, value__1(k, at__65(e.args.of, 1)), int__1(6), at__65(e.args.of, 1).at)
    t = there__1(v.t)
    if ((t.kind != 6) or (to__1(t) is nothing__1())):
        raise Error__(error__5(v.at, b'a slice is of what a *T is to, not of a %', said__5(v.t)))
    made = asValue__49(VSliced__1(), slice___1(to__1(t), t.changes), at)
    return holding__1(with__1(with__1(made, v), count), v.holds)


# calls.sk:1067
def embedded__1(e, at):
    args = e.args.of
    if (((size__45(args) != 1) or (size__34(e.types) != 0)) or (not isString__1(at__65(args, 0)))):
        raise Error__(error__3(at, b"embed takes a file's name, a string"))
    name = string__2(at__65(args, 0).at)
    path = Vec__5()
    append__4(path, part__(all__2(at.path), 0, directory__1(all__2(at.path))))
    append__5(path, name)
    t__478 = string__1(path)
    try:
        got__477 = readFile__1(t__478)
    except Error__ as e__479:
        raise Error__(error__5(at__65(args, 0).at, b'there is no file %', name))
    of = got__477
    return asValue__50(VEmbed__1(bytes_=text__1(all__1(of))), slice___1(int__1(4), False), at)


# calls.sk:1097
def wrapsOf__1(k, e, at):
    if ((size__45(e.args.of) != 2) or (size__34(e.types) != 0)):
        raise Error__(error__5(at, b'% takes two numbers', e.name))
    op = orElse__1(wrapping__1(e.name), text__2(b'+'))
    two = peers__1(k, value__1(k, at__65(e.args.of, 0)), value__1(k, at__65(e.args.of, 1)), at)
    a = concrete__1(k, two.a)
    b = concrete__1(k, two.b)
    if (x := copy__2(a.known)) is not None:
        if (y := copy__2(b.known)) is not None:
            return constant__1(wrapped__1(a.t, folded__1(op, x.copy__(), y.copy__(), at, None)), a.t, at)
    return with__1(with__1(asValue__51(VWraps__1(op=op), a.t, at), a), b)


class VWrap__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VWrap__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


# program.sk:154
def asValue__38(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


class VTo__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VTo__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


# program.sk:154
def asValue__39(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# program.sk:1366
def makersOf__1(p, name):
    if (known_ := get__19(p.makes, name)) is not None:
        return known_
    record = record__1(p, name)
    letters = asLetters__1(record.types)
    of = Fns__1()
    if (fns := get__3(p.functions, text__2(b'construct'))) is not None:
        for f in each__8(fns.of):
            if same__2(to__1(at__4(f.params, 0).v).name, name):
                pushBack__8(of.of, f)
    types = Vec__1()
    for x in each__29(letters.types):
        if (t := x) is not None:
            pushBack__1(types, t)
    fields = Fn__1(name=name, at=record.at, result=nothing__1(), fields=True)
    append__7(fields.letters, all__8(record.types))
    pushBack__7(fields.names, None)
    pushBack__1(fields.params, pointer__1(compound__1(5, name, all__11(types)), True))
    for i in range(size__6(record.fields)):
        field = at__3(record.fields, i)
        pushBack__7(fields.names, field.name)
        pushBack__1(fields.params, typeOf__1(p, field, letters))
    right = (not record.foreign)
    if (layout := record.layout) is not None:
        right = layout.plain
    for f in each__8(of.of):
        if (takesAll__1(p, fields, f) and takesAll__1(p, f, fields)):
            right = False
    if right:
        pushBack__8(of.of, fields)
    put__21(p.makes, name, of)
    return of


# program.sk:154
def asValue__40(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# vec.sk:114
def at__78(v, i):
    return item__(all__89(v), i)


# program.sk:154
def asValue__41(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# program.sk:154
def asValue__42(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# vec.sk:11
def all__75(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:98
def append__15(v, items):
    count = (n__ if (n__ := v.count + items.n) <= 4294967295 else over__())
    if (count > room__26(v)):
        grow__35(v, count)
    copyThings__(part__(array__(v.items.a), v.count, items.n), items, Shape__1.copy__, 0)
    v.count = count


# vec.sk:18
def all__76(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__43(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__56(v, count):
    while True:
        gives__480 = max__1(room__43(v), 4)
        break
        break
    room_ = gives__480
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Which__1(), Which__1.copy__)


# calls.sk:171
def partAt__1(k, t, index, at):
    i = given__1(k, value__1(k, index), int__1(6), index.at)
    if (t.kind != 9):
        raise Error__(error__5(at, b'a % has no index', said__5(t)))
    if (n := copy__2(i.known)) is not None:
        if (n.size < t.count):
            return (n.size & 4294967295)
    raise Error__(error__5(at, b'which of the % is this? A number the compiler knows says', said__4(num__2(t.count))))


# vec.sk:117
def each__36(v):
    for i in range(size__60(v)):
        yield at__85(v, i).copy__()


# calls.sk:103
def said__7(w):
    if isNamed__2(w.copy__()):
        return w.name
    return filled__1(b'[%]', all__2(said__4(num__2(w.index))))


# check.sk:307
def lasts__2(k, held, depth_, at, what, t, count):
    made = Lasting__1(held=held, depth=depth_, at=at, what=what, t=t)
    for i in range(1, count):
        if (here := at__55(k.frames, i).v.here) is not None:
            pushBack__17(made.within, here)
    pushBack__52(k.checks, made)


# vec.sk:67
def pushBack__47(v, item):
    if (v.count == room__49(v)):
        grow__63(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__481 = item.copy__()
    (s__482 := array__(v.items.a)).a[s__482.o + (n__ if (n__ := v.count) < s__482.n else outside__(n__, s__482.n))].set__(t__481)
    v.count = ((v.count + 1) & 4294967295)


# map.sk:138
def each__37(m):
    for i in range(size__61(m)):
        yield (at__35(m.entries, i).key, at__35(m.entries, i).value)


# numbers.sk:177
def digit__1(b):
    if isDigit__1(b):
        return (n__ if 0 <= (n__ := b - 48) else over__())
    if ((b >= 97) and (b <= 102)):
        return (n__ if (n__ := (n__ if 0 <= (n__ := b - 97) else over__()) + 10) <= 255 else over__())
    if ((b >= 65) and (b <= 70)):
        return (n__ if (n__ := (n__ if 0 <= (n__ := b - 65) else over__()) + 10) <= 255 else over__())
    return 99


# numbers.sk:243
def hexed__1(n):
    digits = Vec__5()
    left = n
    while True:
        pushBack__4(digits, (s__483 := bytesOf__(b'0123456789abcdef')).a[s__483.o + (n__ if (n__ := ((left & 15) & 4294967295)) < s__483.n else outside__(n__, s__483.n))])
        left = (left >> 4)
        if not (left != 0):
            break
    made = Vec__5()
    append__2(made, b'0x')
    while (size__2(digits) != 0):
        got__484 = pop__8(digits)
        if got__484 is None:
            fatal__1(b'sk: no digit')
        digit_ = got__484
        pushBack__4(made, digit_)
    return text__1(all__1(made))


# numbers.sk:288
def escaped__1(at, letter):
    if (letter == 48):
        return 0
    of = bytesOf__(G__.escapes)
    i = 0
    while (i < of.n):
        if (of.a[of.o + (n__ if (n__ := i) < of.n else outside__(n__, of.n))] == letter):
            return of.a[of.o + (n__ if (n__ := (n__ if (n__ := i + 1) <= 4294967295 else over__())) < of.n else outside__(n__, of.n))]
        i = (n__ if (n__ := i + 2) <= 4294967295 else over__())
    raise Error__(error__5(at, b'no escape \\%', text__1(all__90(array__(bytearray([letter]))))))


# vec.sk:67
def pushBack__48(v, item):
    if (v.count == room__50(v)):
        grow__64(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__485 = item.copy__()
    (s__486 := array__(v.items.a)).a[s__486.o + (n__ if (n__ := v.count) < s__486.n else outside__(n__, s__486.n))].set__(t__485)
    v.count = ((v.count + 1) & 4294967295)


# vec.sk:63
def cut__3(v, count):
    v.count = part__(all__91(v), 0, count).n


# steps.sk:477
def goes__1(v, t):
    s = v.t
    if (s is t):
        return True
    if (t.kind == 7):
        if ((s.kind == 14) or goes__1(v, to__1(t))):
            return True
    if (s.kind == 13):
        return suits__1(v, t)
    if (((s.kind == 0) and (t.kind == 0)) and widens__1(s, t)):
        return True
    return ((s.kind != 14) and relaxed__1(s, t, Letters__1()))


# vec.sk:113
def at__79(v, i):
    return (s__487 := all__92(v)).a[s__487.o + (n__ if (n__ := i) < s__487.n else outside__(n__, s__487.n))]


# vec.sk:11
def all__77(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:11
def all__78(v):
    return part__(array__(v.items.a), 0, v.count)


# names.sk:392
def countOf__1(j):
    if (j.kind == 1):
        return count__1(j)
    return 0


# types.sk:205
def functionOfC__1(result, takes, any_):
    t = Type__1(kind=11, name=text__2(b'c.fn'), count=(1 if any_ else 0))
    pushBack__1(t.of, result)
    append__10(t.of, takes)
    return theOne__1(t)


class Vec__54(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__54(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# vec.sk:7
def size__56(v):
    return v.count


# vec.sk:113
def at__80(v, i):
    return (s__488 := all__93(v)).a[s__488.o + (n__ if (n__ := i) < s__488.n else outside__(n__, s__488.n))]


# calls.sk:515
def isNamedSo__1(k, name, of, letters):
    known_ = Letters__1()
    for i in range(size__5(letters.names)):
        if (t := at__28(letters.types, i).v) is not None:
            if (t.kind != 13):
                put__11(known_, at__11(letters.names, i).v, t)
    fits_ = None
    count = 0
    fns = orElse__4(get__3(k.p.functions, name), Fns__1())
    for f in each__8(fns.of):
        if ((not (size__5(f.letters) != 0)) and (not f.yields)):
            as__ = copied__2(known_)
            if unified__1(function__4(f.result, all__11(f.params), f.throws_), of, as__):
                fits_ = as__
                count = (n__ if -2147483648 <= (n__ := count + 1) <= 2147483647 else over__())
    if (count != 1):
        return False
    if (fit_ := fits_) is not None:
        for i in range(size__5(fit_.names)):
            put__11(letters, at__6(fit_.names, i).v, at__29(fit_.types, i).v)
    return True


# vec.sk:26
def room__44(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__57(v, count):
    while True:
        gives__489 = max__1(room__44(v), 4)
        break
        break
    room_ = gives__489
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Num__1(), Num__1.copy__)


# typed.sk:458
def asVSelect__1(u):
    return as__(u.is_, VSelect__1)


# typed.sk:626
def asVBlock__1(u):
    return as__(u.is_, VBlock__1)


# numbers.sk:23
def isLess__1(a, b):
    if (a.below != b.below):
        return a.below
    return ((b.size < a.size) if a.below else (a.size < b.size))


# vec.sk:11
def all__79(v):
    return part__(array__(v.items.a), 0, v.count)


# names.sk:30
def json__2(of):
    r = JsonReader__1(of, 0)
    return read__2(r)


# names.sk:134
def get__17(j, key):
    for i in range(size__5(j.keys)):
        if is__2(at__6(j.keys, i).v, key):
            return at__69(j.of, i).v
    return None


class Vec__55(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__55(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# vec.sk:11
def all__80(v):
    return part__(array__(v.items.a), 0, v.count)


# map.sk:79
def get__18(m, key):
    got__490 = which__10(m, key)
    if got__490 is None:
        return None
    i = got__490
    return at__23(m.entries, i).value


# vec.sk:18
def all__81(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__45(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__58(v, count):
    while True:
        gives__491 = max__1(room__45(v), 4)
        break
        break
    room_ = gives__491
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Keyed__12(), Keyed__12.copy__)


# vec.sk:18
def all__82(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__46(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__59(v, count):
    while True:
        gives__492 = max__1(room__46(v), 4)
        break
        break
    room_ = gives__492
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Keyed__13(), Keyed__13.copy__)


# vec.sk:11
def all__83(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:114
def at__81(v, i):
    return (s__493 := all__94(v)).a[s__493.o + (n__ if (n__ := i) < s__493.n else outside__(n__, s__493.n))]


# vec.sk:7
def size__57(v):
    return v.count


# map.sk:102
def grow__60(m):
    count = max__1((n__ if (n__ := size__3(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__3(m.slots, count)
    for i in range(size__57(m.entries)):
        slot__15(m, at__81(m.entries, i).hash_, i)


# map.sk:112
def slot__15(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__36(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__36(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())


# vec.sk:67
def pushBack__49(v, item):
    if (v.count == room__51(v)):
        grow__65(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__494 = item.copy__()
    (s__495 := array__(v.items.a)).a[s__495.o + (n__ if (n__ := v.count) < s__495.n else outside__(n__, s__495.n))].set__(t__494)
    v.count = ((v.count + 1) & 4294967295)


# steps.sk:133
def knows__1(k, e):
    if (of := asWithin__1(e)) is not None:
        return knows__1(k, of.of)
    if (of := asUnary__1(e)) is not None:
        if is__2(of.op, b'not'):
            return (not knows__1(k, of.of))
    if (of := asBinary__1(e)) is not None:
        if is__2(of.op, b'and'):
            return (knows__1(k, of.left) and knows__1(k, of.right))
        if is__2(of.op, b'or'):
            return (knows__1(k, of.left) or knows__1(k, of.right))
        if (isType__1(k, of.left) or isType__1(k, of.right)):
            if ((not is__2(of.op, b'==')) and (not is__2(of.op, b'!='))):
                raise Error__(error__3(e.at, b'of two types a when asks == or !='))
            is_ = (typeSaid__1(k, of.left) is typeSaid__1(k, of.right))
            return (is_ == is__2(of.op, b'=='))
    v = truth__1(value__1(k, e))
    got__496 = copy__2(v.known)
    if got__496 is None:
        raise Error__(error__2(e.at, array__([b'a when asks what the compiler knows: a flag, sk.gc, a ', b"const, the size of a number's type, or which type one is"])))
    n = got__496
    return (not isZero__1(n.copy__()))


# steps.sk:105
def pass__2(k, b, to_):
    for i in range(size__24(b.steps)):
        pass__1(k, at__24(b.steps, i), to_)


# typed.sk:1071
def asAct__13(is_, at):
    return Act__1(is_, at)


# vec.sk:7
def size__58(v):
    return v.count


# vec.sk:113
def at__82(v, i):
    return (s__497 := all__73(v)).a[s__497.o + (n__ if (n__ := i) < s__497.n else outside__(n__, s__497.n))]


# vec.sk:67
def pushBack__50(v, item):
    if (v.count == room__52(v)):
        grow__66(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__498 = item.copy__()
    (s__499 := array__(v.items.a)).a[s__499.o + (n__ if (n__ := v.count) < s__499.n else outside__(n__, s__499.n))].set__(t__498)
    v.count = ((v.count + 1) & 4294967295)


# vec.sk:113
def at__83(v, i):
    return item__(all__95(v), i)


# steps.sk:638
def returned__1(k, v, at):
    if (not isHolding__1(k.p, v.t)):
        return
    what = text__2(b'returned')
    if (here_ := frame__1(k).here) is not None:
        lasts__2(k, v.holds, (n__ if -2147483648 <= (n__ := here_.depth) <= 2147483647 else over__()), at, what, v.t, (n__ if 0 <= (n__ := size__49(k.frames) - 1) else over__()))
        add__13(here_.holds, v.holds)
    else:
        lasts__1(k, v.holds, 0, at, what, v.t)


# typed.sk:1135
def asAct__14(is_, at):
    return Act__1(is_, at)


# typed.sk:1143
def asAct__15(is_, at):
    return Act__1(is_, at)


# typed.sk:1151
def asAct__16(is_, at):
    return Act__1(is_, at)


# program.sk:530
def isVariable__1(p, name):
    if (g := get__6(p.globals_, name)) is not None:
        return (not g.fixed)
    return False


# steps.sk:815
def rootOf__1(e):
    if (field := asField__1(e)) is not None:
        return rootOf__1(field.of)
    if (index := asIndex__1(e)) is not None:
        return rootOf__1(index.of)
    if (within := asWithin__1(e)) is not None:
        return rootOf__1(within.of)
    if (name := asName__1(e)) is not None:
        return name.name
    return None


# typed.sk:466
def asVField__1(u):
    return as__(u.is_, VField__1)


# typed.sk:482
def asVIndex__1(u):
    return as__(u.is_, VIndex__1)


# typed.sk:490
def asVDeref__1(u):
    return as__(u.is_, VDeref__1)


# steps.sk:950
def isMaking__1(k, of):
    place = of
    while ((asVField__1(place.is_) is not None) or ((asVIndex__1(place.is_) is not None) and (at__46(place.of, 0).v.t.kind == 9))):
        place = at__46(place.of, 0).v
    if (x := k.of) is not None:
        if is__2(x.fn_.name, b'construct'):
            if (asVDeref__1(place.is_) is not None):
                if (local := asVLocal__1(at__46(place.of, 0).v.is_)) is not None:
                    return (local.of is at__33(x.vars_, 0).v)
    return False


# typed.sk:1167
def asAct__17(is_, at):
    return Act__1(is_, at)


# vec.sk:18
def all__84(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__47(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__61(v, count):
    while True:
        gives__500 = max__1(room__47(v), 4)
        break
        break
    room_ = gives__500
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Keyed__14(), Keyed__14.copy__)


# go.sk:380
def go__1(g, v):
    got__501 = copy__2(v.known)
    if got__501 is None:
        of = written__2(g, v.is_, v)
        if isMade__3(v):
            if (v.t.kind == 7):
                return filled__2(b'some__[%](%)', array__([goType__1(g, to__1(v.t)), of]))
        return of
    n = got__501
    if (v.t.kind == 2):
        return text__2((b'false' if isZero__1(n.copy__()) else b'true'))
    if (v.t.kind != 0):
        fatal__1(b'shiton: a number of no type, in Go')
    return filled__2(b'%(%)', array__([goType__1(g, v.t), said__4(n.copy__())]))


# go.sk:1246
def under__3(g, steps, vars_):
    fresh = Vec__35()
    swap__(fresh, g.fresh, 0)
    g.deep = (n__ if (n__ := g.deep + 1) <= 4294967295 else over__())
    ending__1(g, vars_, steps)
    g.deep = (n__ if 0 <= (n__ := g.deep - 1) else over__())
    swap__(fresh, g.fresh, 0)


# go.sk:1406
def otherwise__2(g, s):
    if (size__58(s.other) != 0):
        say__2(g, b'} else {')
        under__3(g, all__73(s.other), array__([]))
    say__2(g, b'}')


# go.sk:1235
def target__3(g, x):
    if is__2(x.name, b'_'):
        while True:
            if ends__3(g.p, x.t):
                gives__502 = named__3(g, b'unread')
                break
            else:
                gives__502 = text__2(b'_')
                break
            break
        x.called = gives__502
    return local__1(g, x)


# go.sk:328
def several__2(g, values):
    made = Texts__1()
    if (values.n == 1):
        pushBack__2(made.of, go__1(g, values.a[values.o + (n__ if (n__ := 0) < values.n else outside__(n__, values.n))]))
        return made
    pieces = Vec__57()
    for v in each__35(values):
        pushBack__53(pieces, piece__1(g, v))
    lined = values.n
    acts = values.n
    while ((lined != 0) and (not (size__5(at__86(pieces, (n__ if 0 <= (n__ := lined - 1) else over__())).v.lines) != 0))):
        lined = (n__ if 0 <= (n__ := lined - 1) else over__())
    while ((acts != 0) and isQuiet__1(values.a[values.o + (n__ if (n__ := (n__ if 0 <= (n__ := acts - 1) else over__())) < values.n else outside__(n__, values.n))])):
        acts = (n__ if 0 <= (n__ := acts - 1) else over__())
    before = Vec__58()
    resize__4(before, values.n)
    kept_ = False
    left = values.n
    while (left != 0):
        left = (n__ if 0 <= (n__ := left - 1) else over__())
        i = left
        v = values.a[values.o + (n__ if (n__ := i) < values.n else outside__(n__, values.n))]
        at__87(before, i).v = (((((n__ if (n__ := i + 1) <= 4294967295 else over__()) < lined) and (not isFixed__1(v))) or ((((n__ if (n__ := i + 1) <= 4294967295 else over__()) < acts) and (not isStill__1(v))) and (not isCall__1(v)))) or (kept_ and (not isQuiet__1(v))))
        kept_ = (kept_ or at__87(before, i).v)
    for i in range(values.n):
        append__7(g.lines, all__8(at__86(pieces, i).v.lines))
        if at__87(before, i).v:
            pushBack__2(made.of, kept__2(g, at__86(pieces, i).v.text))
        else:
            pushBack__2(made.of, at__86(pieces, i).v.text)
    return made


# out.sk:43
def isFixed__1(v):
    is_ = v.is_
    return ((((((((v.known is not None) or (asVNull__1(is_) is not None)) or (asVText__1(is_) is not None)) or (asVEmbed__1(is_) is not None)) or (asVFunction__1(is_) is not None)) or (asVSize__1(is_) is not None)) or (asVGot__1(is_) is not None)) or (asVBlock__1(is_) is not None))


# go.sk:557
def raised__2(g):
    if (not g.frame.throws_):
        g.frame.raises = True


# go.sk:310
def piece__1(g, v):
    made = GoPiece__1(text=text__2(b''))
    swap__(made.lines, g.lines, 0)
    made.text = go__1(g, v)
    swap__(made.lines, g.lines, 0)
    return made


class GoPiece__1(Thing__):
    __slots__ = ('text', 'lines',)
    things__ = {'lines': 0}

    def __init__(self, text=None, lines=None):
        self.text = text
        self.lines = Vec__2() if lines is None else lines

    def copy__(self):
        return GoPiece__1(self.text, self.lines.copy__())

    def set__(self, x):
        self.text = x.text
        self.lines.set__(x.lines)


# go.sk:1509
def blockOf__1(g, s):
    got__503 = s.label
    if got__503 is None:
        say__2(g, b'{')
        under__3(g, all__73(s.body), array__([]))
        say__2(g, b'}')
        return
    label = got__503
    name = named__3(g, b'out')
    label.called = name
    say__1(g, b'%:', name)
    say__2(g, b'switch {')
    say__2(g, b'default:')
    under__3(g, all__73(s.body), array__([]))
    say__2(g, b'}')


# go.sk:320
def kept__2(g, what):
    name = named__3(g, b't')
    say__4(g, b'% := %', array__([name, what]))
    return name


# out.sk:21
def isQuiet__1(v):
    is_ = v.is_
    if ((((((((asVCall__1(is_) is not None) or (asVCallOfC__1(is_) is not None)) or (asVThrough__1(is_) is not None)) or (asVConstruct__1(is_) is not None)) or (asVNewConstruct__1(is_) is not None)) or (asVBlock__1(is_) is not None)) or (asVRaise__1(is_) is not None)) or (asVLater__1(is_) is not None)):
        return (v.known is not None)
    for x in each__17(v.of):
        if (not isQuiet__1(x)):
            return False
    return True


# go.sk:242
def isStill__1(v):
    is_ = v.is_
    if ((isFixed__1(v) or (asVLambda__1(is_) is not None)) or (asVClosure__1(is_) is not None)):
        return True
    if (x := asVLocal__1(is_)) is not None:
        return (not x.of.shared)
    if ((asVAddress__1(is_) is not None) or (asVSlice__1(is_) is not None)):
        return isStillThere__1(at__46(v.of, 0).v)
    if (((asVGlobal__1(is_) is not None) or (asVDeref__1(is_) is not None)) or (not isQuiet__1(v))):
        return False
    if ((asVIndex__1(is_) is not None) and (at__46(v.of, 0).v.t.kind == 8)):
        return False
    for x in each__17(v.of):
        if (not isStill__1(x)):
            return False
    return True


# go.sk:267
def isStillThere__1(v):
    is_ = v.is_
    if ((asVLocal__1(is_) is not None) or (asVGlobal__1(is_) is not None)):
        return True
    if (asVField__1(is_) is not None):
        return isStillThere__1(at__46(v.of, 0).v)
    if (asVDeref__1(is_) is not None):
        return isStill__1(at__46(v.of, 0).v)
    if (asVIndex__1(is_) is not None):
        base = at__46(v.of, 0).v
        there_ = (isStill__1(base) if (base.t.kind == 8) else isStillThere__1(base))
        return (there_ and isStill__1(at__46(v.of, 1).v))
    return isStill__1(v)


# go.sk:675
def worked__2(g, op, t, a, b, by):
    if (t is boolean__1()):
        if is__2(op, b'^'):
            return filled__2(b'(% != %)', array__([a, b]))
        return filled__2((b'and__(%, %)' if is__2(op, b'&') else b'or__(%, %)'), array__([a, b]))
    if (is__2(op, b'<<') or is__2(op, b'>>')):
        if (n := copy__2(by.known)) is not None:
            return filled__2(b'(% % %)', array__([a, op, said__4(n.copy__())]))
        width_ = said__4(num__2(t.count))
        return filled__2(b'(% % by__(%, %))', array__([a, op, b, width_]))
    if ((is__2(op, b'&') or is__2(op, b'|')) or is__2(op, b'^')):
        return filled__2(b'(% % %)', array__([a, op, b]))
    while True:
        if is__2(op, b'+'):
            gives__504 = b'add'
            break
        elif is__2(op, b'-'):
            gives__504 = b'sub'
            break
        elif is__2(op, b'*'):
            gives__504 = b'mul'
            break
        elif is__2(op, b'/'):
            gives__504 = b'quotient'
            break
        else:
            gives__504 = b'rest'
            break
        break
    name = gives__504
    form = (b'%__(%, %)' if isSigned__1(t) else b'%U__(%, %)')
    return filled__2(form, array__([text__2(name), a, b]))


# go.sk:937
def called__4(g, v, args):
    if (asVThrough__1(v.is_) is not None):
        return filled__2(b'%(%)', array__([within__4(args.a[args.o + (n__ if (n__ := 0) < args.n else outside__(n__, args.n))]), listed__1(rest__8(args, 1))]))
    if (x := asVCallOfC__1(v.is_)) is not None:
        return filled__2(b'%(%)', array__([ofC__4(g, x.name, v.at), listed__1(args)]))
    if (x := asVCall__1(v.is_)) is not None:
        if x.of.fn_.foreign:
            return foreign__2(g, x.of, v, args)
        return filled__2(b'%(%)', array__([function__2(g, x.of), listed__1(args)]))
    if (x := asVConstruct__1(v.is_)) is not None:
        return constructed__2(g, x.of, v.t, v, args, b'made__(%)')
    if (x := asVNewConstruct__1(v.is_)) is not None:
        return constructed__2(g, x.of, to__1(v.t), v, args, b'madeNew__(%)')
    fatal__1(b'shiton: a call of nothing')


# go.sk:1622
def isNone__1(x):
    return (x is None)


# typed.sk:346
def asVLater__1(u):
    return as__(u.is_, VLater__1)


# python.sk:432
def several__3(y, values, looked):
    made = Texts__1()
    for i in range(values.n):
        was = Vec__2()
        swap__(was, y.lines, 0)
        v = values.a[values.o + (n__ if (n__ := i) < values.n else outside__(n__, values.n))]
        while True:
            if looked:
                gives__505 = py__1(y, v)
                break
            else:
                gives__505 = given__5(y, v)
                break
            break
        of = gives__505
        swap__(was, y.lines, 0)
        if (size__5(was) != 0):
            for j in range(i):
                if (not isSame__2(values.a[values.o + (n__ if (n__ := j) < values.n else outside__(n__, values.n))])):
                    at__11(made.of, j).v = kept__1(y, at__11(made.of, j).v, b't')
            append__7(y.lines, all__8(was))
        pushBack__2(made.of, of)
    return made


# vec.sk:67
def pushBack__51(v, item):
    if (v.count == room__53(v)):
        grow__67(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__506 := array__(v.items.a)).a[s__506.o + (n__ if (n__ := v.count) < s__506.n else outside__(n__, s__506.n))] = item
    v.count = ((v.count + 1) & 4294967295)


# python.sk:1573
def leaves__1(y, test):
    say__6(y, b'if not %:', py__1(y, test))
    say__7(y, b'    break')


# python.sk:1352
def within__2(y, steps, vars_):
    for x in each__25(vars_):
        boxes__1(y, x)
    ending__2(y, vars_, steps)


# vec.sk:86
def pop__7(v):
    if (not (v.count != 0)):
        return None
    v.count = (n__ if 0 <= (n__ := v.count - 1) else over__())
    return (s__507 := array__(v.items.a)).a[s__507.o + (n__ if (n__ := v.count) < s__507.n else outside__(n__, s__507.n))]


# typed.sk:638
def written__1(o, x, v):
    if (xx := asVConst__1(x)) is not None:
        return written__3(o, xx, v)
    if (xx := asVNull__1(x)) is not None:
        return written__4(o, xx, v)
    if (xx := asVText__1(x)) is not None:
        return written__5(o, xx, v)
    if (xx := asVEmbed__1(x)) is not None:
        return written__6(o, xx, v)
    if (xx := asVFunction__1(x)) is not None:
        return written__7(o, xx, v)
    if (xx := asVOfC__1(x)) is not None:
        return written__8(o, xx, v)
    if (xx := asVPlaceOfC__1(x)) is not None:
        return written__9(o, xx, v)
    if (xx := asVSize__1(x)) is not None:
        return written__10(o, xx, v)
    if (xx := asVLocal__1(x)) is not None:
        return written__11(o, xx, v)
    if (xx := asVGlobal__1(x)) is not None:
        return written__12(o, xx, v)
    if (xx := asVNamed__1(x)) is not None:
        return written__13(o, xx, v)
    if (xx := asVMade__1(x)) is not None:
        return written__14(o, xx, v)
    if (xx := asVUntyped__1(x)) is not None:
        return written__15(o, xx, v)
    if (xx := asVLambda__1(x)) is not None:
        return written__16(o, xx, v)
    if (xx := asVClosure__1(x)) is not None:
        return written__17(o, xx, v)
    if (xx := asVLater__1(x)) is not None:
        return written__18(o, xx, v)
    if (xx := asVRaise__1(x)) is not None:
        return written__19(o, xx, v)
    if (xx := asVAs__1(x)) is not None:
        return written__20(o, xx, v)
    if (xx := asVWiden__1(x)) is not None:
        return written__21(o, xx, v)
    if (xx := asVWrap__1(x)) is not None:
        return written__22(o, xx, v)
    if (xx := asVTo__1(x)) is not None:
        return written__23(o, xx, v)
    if (xx := asVCast__1(x)) is not None:
        return written__24(o, xx, v)
    if (xx := asVTruth__1(x)) is not None:
        return written__25(o, xx, v)
    if (xx := asVNot__1(x)) is not None:
        return written__26(o, xx, v)
    if (xx := asVLogic__1(x)) is not None:
        return written__27(o, xx, v)
    if (xx := asVCompare__1(x)) is not None:
        return written__28(o, xx, v)
    if (xx := asVBinary__1(x)) is not None:
        return written__29(o, xx, v)
    if (xx := asVWraps__1(x)) is not None:
        return written__30(o, xx, v)
    if (xx := asVFlip__1(x)) is not None:
        return written__31(o, xx, v)
    if (xx := asVSelect__1(x)) is not None:
        return written__32(o, xx, v)
    if (xx := asVField__1(x)) is not None:
        return written__33(o, xx, v)
    if (xx := asVBits__1(x)) is not None:
        return written__34(o, xx, v)
    if (xx := asVIndex__1(x)) is not None:
        return written__35(o, xx, v)
    if (xx := asVDeref__1(x)) is not None:
        return written__36(o, xx, v)
    if (xx := asVAddress__1(x)) is not None:
        return written__37(o, xx, v)
    if (xx := asVItems__1(x)) is not None:
        return written__38(o, xx, v)
    if (xx := asVCount__1(x)) is not None:
        return written__39(o, xx, v)
    if (xx := asVSlice__1(x)) is not None:
        return written__40(o, xx, v)
    if (xx := asVSliced__1(x)) is not None:
        return written__41(o, xx, v)
    if (xx := asVListed__1(x)) is not None:
        return written__42(o, xx, v)
    if (xx := asVList__1(x)) is not None:
        return written__43(o, xx, v)
    if (xx := asVTuple__1(x)) is not None:
        return written__44(o, xx, v)
    if (xx := asVWhole__1(x)) is not None:
        return written__45(o, xx, v)
    if (xx := asVNew__1(x)) is not None:
        return written__46(o, xx, v)
    if (xx := asVMake__1(x)) is not None:
        return written__47(o, xx, v)
    if (xx := asVConstruct__1(x)) is not None:
        return written__48(o, xx, v)
    if (xx := asVNewConstruct__1(x)) is not None:
        return written__49(o, xx, v)
    if (xx := asVCall__1(x)) is not None:
        return written__50(o, xx, v)
    if (xx := asVCallOfC__1(x)) is not None:
        return written__51(o, xx, v)
    if (xx := asVThrough__1(x)) is not None:
        return written__52(o, xx, v)
    if (xx := asVBlock__1(x)) is not None:
        return written__53(o, xx, v)
    if (xx := asVGot__1(x)) is not None:
        return written__54(o, xx, v)
    fatal__1(b'sk: a Kind of none')


# vec.sk:18
def all__85(v):
    return part__(array__(v.items.a), 0, v.count)


# typed.sk:394
def asVCast__1(u):
    return as__(u.is_, VCast__1)


# typed.sk:570
def asVNew__1(u):
    return as__(u.is_, VNew__1)


# typed.sk:530
def asVSliced__1(u):
    return as__(u.is_, VSliced__1)


# typed.sk:538
def asVListed__1(u):
    return as__(u.is_, VListed__1)


# typed.sk:274
def asVPlaceOfC__1(u):
    return as__(u.is_, VPlaceOfC__1)


# typed.sk:298
def asVGlobal__1(u):
    return as__(u.is_, VGlobal__1)


# python.sk:687
def within__3(at, v):
    if (at__46(v.of, 1).v.known is not None):
        return at
    count = said__4(num__2(at__46(v.of, 0).v.t.count))
    return filled__2(b'n__ if (n__ := %) < % else outside__(n__, %)', array__([at, count, count]))


# python.sk:468
def fits__1(t, of, low, high):
    least = num__1(0)
    most = num__5((18446744073709551615 >> by__((n__ if 0 <= (n__ := 64 - t.count) else over__()), 64)))
    if isSigned__1(t):
        half = ((1 << by__((n__ if 0 <= (n__ := t.count - 1) else over__()), 64)) & 18446744073709551615)
        least.set__(signed__1(True, half))
        most.set__(num__5((n__ if 0 <= (n__ := half - 1) else over__())))
    from_ = text__2(b'')
    upTo_ = text__2(b'')
    if low:
        from_ = filled__2(b'% <= ', array__([said__4(least.copy__())]))
    if high:
        upTo_ = filled__2(b' <= %', array__([said__4(most.copy__())]))
    return filled__2(b'(n__ if %(n__ := %)% else over__())', array__([from_, of, upTo_]))


# python.sk:800
def around__2(t, of):
    if isSigned__1(t):
        return filled__2(b'signed__(%, %)', array__([of, said__4(num__2(t.count))]))
    most = (18446744073709551615 >> by__((n__ if 0 <= (n__ := 64 - t.count) else over__()), 64))
    return filled__2(b'(% & %)', array__([of, said__4(num__5(most))]))


# core.sk:135
def rest__8(s, off):
    return part__(s, off, (n__ if 0 <= (n__ := s.n - off) else over__()))


# python.sk:556
def ofC__3(y, name, at):
    if (not has__11(y.cs, name)):
        raise Error__(noPython__1(at, b'has no c.%: bin/shiton/rt.py is where it would be', array__([name])))
    return filled__2(b'c__%', array__([name]))


# python.sk:1075
def foreign__1(y, of, args):
    name = of.fn_.name
    if is__2(name, b'any'):
        return args.a[args.o + (n__ if (n__ := 0) < args.n else outside__(n__, args.n))]
    if is__2(name, b'all'):
        return filled__2(b'array__(%.a)', array__([args.a[args.o + (n__ if (n__ := 0) < args.n else outside__(n__, args.n))]]))
    all_ = Vec__2()
    append__7(all_, args)
    if (is__2(name, b'part') or is__2(name, b'bytesOf')):
        return filled__2(b'%__(%)', array__([name, listed__1(args)]))
    got__508 = at__29(of.letters.types, 0).v
    if got__508 is None:
        fatal__1(b'shiton: a call of no type')
    t = got__508
    if is__2(name, b'as'):
        pushBack__2(all_, class__1(y, t))
        return filled__2(b'as__(%)', array__([listed__1(all__8(all_))]))
    deep = said__4(num__2(depth__1(t)))
    if is__2(name, b'copy'):
        if (not hasThings__1(t)):
            return filled__2(b'copy__(%)', array__([listed__1(args)]))
        pushBack__2(all_, copier__1(y, t))
        pushBack__2(all_, (deep if isThing__1(t) else text__2(b'None')))
        return filled__2(b'copyThings__(%)', array__([listed__1(all__8(all_))]))
    if is__2(name, b'resize'):
        if (not hasThings__1(t)):
            pushBack__2(all_, zero__1(y, t))
            return filled__2(b'resize__(%)', array__([listed__1(all__8(all_))]))
        pushBack__2(all_, filled__2(b'lambda: %', array__([zero__1(y, t)])))
        pushBack__2(all_, copier__1(y, t))
        return filled__2(b'resizeThings__(%)', array__([listed__1(all__8(all_))]))
    if is__2(name, b'swap'):
        if (not isThing__1(t)):
            return filled__2(b'swapValues__(%)', array__([listed__1(args)]))
        pushBack__2(all_, deep)
        return filled__2(b'swap__(%)', array__([listed__1(all__8(all_))]))
    pushBack__2(all_, zero__1(y, t))
    if (not isThing__1(t)):
        return filled__2(b'takenValue__(%)', array__([listed__1(all__8(all_))]))
    pushBack__2(all_, deep)
    return filled__2(b'taken__(%)', array__([listed__1(all__8(all_))]))


# python.sk:1051
def constructed__1(y, of, t, throws_, args):
    how = text__2(b'made__(%)')
    if (throws_ and ends__3(y.p, t)):
        how = filled__2(b'madeOrEnded__(%, %)', array__([ender__2(y, t), text__2(b'%')]))
    all_ = Vec__2()
    pushBack__2(all_, function__3(y, of))
    pushBack__2(all_, zero__1(y, t))
    append__7(all_, args)
    b = Vec__5()
    append__4(b, part__(all__2(how), 0, (n__ if 0 <= (n__ := all__2(how).n - 2) else over__())))
    append__5(b, listed__1(all__8(all_)))
    append__2(b, b')')
    return text__1(all__1(b))


# vec.sk:26
def room__48(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__62(v, count):
    while True:
        gives__509 = max__1(room__48(v), 4)
        break
        break
    room_ = gives__509
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Around__1(), Around__1.copy__)


# tree.sk:643
def asStep__16(is_, at, first):
    return Step__1(is_, at, first)


# vec.sk:18
def all__86(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:113
def at__84(v, i):
    return (s__510 := all__96(v)).a[s__510.o + (n__ if (n__ := i) < s__510.n else outside__(n__, s__510.n))]


# vec.sk:18
def all__87(v):
    return part__(array__(v.items.a), 0, v.count)


# numbers.sk:19
def same__6(a, b):
    return ((a.below == b.below) and (a.size == b.size))


# numbers.sk:78
def times__1(a, b):
    size = ((a.size * b.size) & 18446744073709551615)
    if ((a.size != 0) and ((size // some__(a.size)) != b.size)):
        return None
    return signed__1((a.below != b.below), size)


class VItems__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VItems__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


# program.sk:154
def asValue__43(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


class Vec__56(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__56(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# calls.sk:681
def fitting__1(k, fns, args, types, on, to_):
    for f in each__8(fns.of):
        if (args.n == size__11(f.params)):
            if (types.n <= size__5(f.letters)):
                if (one_ := fits__2(k, f, args, types, on)) is not None:
                    pushBack__54(to_, one_)


# vec.sk:7
def size__59(v):
    return v.count


# vec.sk:117
def each__38(v):
    for i in range(size__59(v)):
        yield at__88(v, i).v


# calls.sk:815
def unchosen__1(k, name, at, given_, on, typed_, fit, all_):
    fns = Vec__16()
    for one_ in each__38(fit):
        pushBack__8(fns, one_.f)
    if (not (size__15(fns) != 0)):
        append__16(fns, all__21(all_.of))
    if ((size__15(fns) == 1) and (not typed_)):
        misgiven__1(k, name, at, given_, on, at__78(fns, 0).v)
    b = Vec__5()
    for v in each__35(given_):
        if (not (asVMade__1(v.is_) is not None)):
            if (size__2(b) != 0):
                append__2(b, b', ')
            append__8(b, v.t)
    said_ = text__1(all__1(b))
    clear__3(b)
    for f in each__8(fns):
        append__2(b, b'\n    ')
        append__5(b, said__3(f))
    if (size__59(fit) != 0):
        raise Error__(error__6(at, b'each of these takes (%), and none is of less than the others%', array__([said_, text__1(all__1(b))])))
    raise Error__(error__6(at, b'none of these takes (%)%', array__([said_, text__1(all__1(b))])))


# check.sk:1626
def inferred__1(k, f, values, letters):
    for i in range(values.n):
        if (e := asVUntyped__1(values.a[values.o + (n__ if (n__ := i) < values.n else outside__(n__, values.n))].is_)) is not None:
            v = values.a[values.o + (n__ if (n__ := i) < values.n else outside__(n__, values.n))]
            of = there__1(at__26(f.params, i).v)
            if (of.kind == 11):
                params = Vec__1()
                for t in each__27(takes__3(of)):
                    pushBack__1(params, replaced__1(t, letters))
                for j in range(size__11(params)):
                    if isOpen__1(at__4(params, j).v):
                        if (name := at__25(e.of.head.params, j).name) is not None:
                            raise Error__(error__8(name, array__([b'what is %? Nothing that is given here says it: ', b'fn(%: T)']), array__([name.text, name.text])))
                if isOpen__1(replaced__1(to__1(of), letters)):
                    result = to__1(lambda__1(k, v, e.of, all__11(params), None, of.throws_).t)
                    if (not relaxed__1(result, to__1(of), letters)):
                        raise Error__(error__8(v.at, array__([b'this function gives a %, and a % is needed, by ', b'%']), array__([said__5(result), said__5(replaced__1(to__1(of), letters)), said__3(f)])))


# names.sk:323
def value__5(n, name, at):
    got_ = find__16(n, name, 0, 4, at)
    got__511 = copy__4(got_)
    if got__511 is None:
        return none__1(n, name, at)
    return got__511


# check.sk:1228
def isCallable__1(what, name, at):
    if has__13(what, b'twice'):
        raise Error__(error__5(at, b'% comes back twice: no function here does', name))
    if has__13(what, b'inline'):
        raise Error__(error__5(at, b"% is in a header of C's, and in no library", name))


# check.sk:1211
def takesOfC__1(what):
    all_ = Types__1()
    for param in each__30(must__1(what, b'params').of):
        pushBack__1(all_.of, typeOfC__1(at__69(param.of, 1).v))
    return all_


class Types__1(Thing__):
    __slots__ = ('of',)
    things__ = {'of': 0}

    def __init__(self, of=None):
        self.of = Vec__1() if of is None else of

    def copy__(self):
        return Types__1(self.of.copy__())

    def set__(self, x):
        self.of.set__(x.of)


# names.sk:146
def has__13(j, key):
    return (get__17(j, key) is not None)


# check.sk:1220
def symbolOf__1(what, name):
    if (of := get__17(what, b'symbol')) is not None:
        return of.text
    return name


# program.sk:154
def asValue__44(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


class VPlaceOfC__1(Thing__):
    __slots__ = ('name', 'of',)
    things__ = {}

    def __init__(self, name=None, of=None):
        self.name = name
        self.of = of

    def copy__(self):
        return VPlaceOfC__1(self.name, self.of)

    def set__(self, x):
        self.name = x.name
        self.of = x.of


# program.sk:154
def asValue__45(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# names.sk:154
def numeral__1(j):
    s = all__2(j.text)
    below = (s.a[s.o + (n__ if (n__ := 0) < s.n else outside__(n__, s.n))] == 45)
    n = 0
    for b in each__10(s):
        if (b != 45):
            n = (n__ if (n__ := (n__ if (n__ := n * 10) <= 18446744073709551615 else over__()) + digit__1(b)) <= 18446744073709551615 else over__())
    return signed__1(below, n)


class VCast__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VCast__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


# program.sk:154
def asValue__46(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# check.sk:1296
def anything__1(k, name, v):
    some__1(v)
    t = there__1(v.t)
    if (t.kind == 13):
        for name_ in split__1(bytesOf__(b'i32 u32 i64'), 32):
            if (of := get__20(G__.plain, name_)) is not None:
                if suits__1(v, of):
                    return given__1(k, v, of, v.at)
        return given__1(k, v, int__1(7), v.at)
    if ((t.kind == 14) or (t.kind == 6)):
        return given__1(k, v, maybe__1(pointer__1(nothing__1(), False)), v.at)
    if (((((t.kind != 0) and (t.kind != 2)) and (t.kind != 1)) and (t.kind != 4)) and (not isFnOfC__1(t))):
        raise Error__(error__6(v.at, b'% is given numbers and pointers, not %', array__([name, article__2(t)])))
    return v


# program.sk:154
def asValue__47(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


class VSelect__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VSelect__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


# program.sk:154
def asValue__48(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# core.sk:131
def all__88(s):
    return s


# calls.sk:978
def typeIn__1(k, e):
    if (size__34(e.types) != 1):
        return nothing__1()
    return typeOf__3(k.p, at__64(e.types, 0), k.letters)


# calls.sk:1000
def isAddress__1(s):
    t = there__1(s)
    return (((t.kind == 6) or (t.kind == 4)) or isFnOfC__1(t))


class VSliced__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VSliced__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


# program.sk:154
def asValue__49(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# calls.sk:1083
def isString__1(e):
    return ((asLiteral__1(e) is not None) and (e.at.kind == 3))


# calls.sk:1088
def directory__1(path):
    size = 0
    for i in range(path.n):
        if (path.a[path.o + (n__ if (n__ := i) < path.n else outside__(n__, path.n))] == 47):
            size = (n__ if (n__ := i + 1) <= 4294967295 else over__())
    return size


# program.sk:154
def asValue__50(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


class VWraps__1(Thing__):
    __slots__ = ('op',)
    things__ = {}

    def __init__(self, op=None):
        self.op = op

    def copy__(self):
        return VWraps__1(self.op)

    def set__(self, x):
        self.op = x.op


# program.sk:154
def asValue__51(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# map.sk:79
def get__19(m, key):
    got__512 = which__21(m, key)
    if got__512 is None:
        return None
    i = got__512
    return at__89(m.entries, i).value


# map.sk:131
def put__21(m, key, value):
    if (at := find__18(m, key)) is not None:
        at.v = value
    else:
        add__18(m, Keyed__16(key, value, hash__1(key)))


# vec.sk:18
def all__89(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:7
def size__60(v):
    return v.count


# vec.sk:113
def at__85(v, i):
    return (s__513 := all__97(v)).a[s__513.o + (n__ if (n__ := i) < s__513.n else outside__(n__, s__513.n))]


# calls.sk:100
def isNamed__2(w):
    return (all__2(w.name).n != 0)


# vec.sk:67
def pushBack__52(v, item):
    if (v.count == room__54(v)):
        grow__68(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__514 := array__(v.items.a)).a[s__514.o + (n__ if (n__ := v.count) < s__514.n else outside__(n__, s__514.n))] = item
    v.count = ((v.count + 1) & 4294967295)


# vec.sk:26
def room__49(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__63(v, count):
    while True:
        gives__515 = max__1(room__49(v), 4)
        break
        break
    room_ = gives__515
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Ending__1(), Ending__1.copy__)


# map.sk:53
def size__61(m):
    return size__21(m.entries)


# vec.sk:86
def pop__8(v):
    if (not (v.count != 0)):
        return None
    v.count = (n__ if 0 <= (n__ := v.count - 1) else over__())
    return (s__516 := array__(v.items.a)).a[s__516.o + (n__ if (n__ := v.count) < s__516.n else outside__(n__, s__516.n))]


# core.sk:131
def all__90(s):
    return s


# vec.sk:26
def room__50(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__64(v, count):
    while True:
        gives__517 = max__1(room__50(v), 4)
        break
        break
    room_ = gives__517
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Labelled__1(), Labelled__1.copy__)


# vec.sk:18
def all__91(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:11
def all__92(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:11
def all__93(v):
    return part__(array__(v.items.a), 0, v.count)


# types.sk:422
def copied__2(l):
    made = Letters__1()
    append__7(made.names, all__13(l.names))
    append__17(made.types, all__37(l.types))
    return made


class JsonReader__1(Thing__):
    __slots__ = ('of', 'at',)
    things__ = {}

    def __init__(self, of=None, at=0):
        self.of = of
        self.at = at

    def copy__(self):
        return JsonReader__1(self.of, self.at)

    def set__(self, x):
        self.of = x.of
        self.at = x.at


# names.sk:60
def read__2(r):
    j = Json__1(text=text__2(b''))
    if takes__5(r, 91):
        j.kind = 3
        while (not takes__5(r, 93)):
            pushBack__55(j.of, read__2(r))
            takes__5(r, 44)
    elif takes__5(r, 123):
        j.kind = 4
        while (not takes__5(r, 125)):
            pushBack__2(j.keys, string__3(r))
            need__2(r, 58)
            pushBack__55(j.of, read__2(r))
            takes__5(r, 44)
    elif (now__2(r) == 34):
        j.kind = 2
        j.text = string__3(r)
    else:
        s = rest__2(all__2(r.of), r.at)
        count = while___1(s, unnamed__3)
        if (not (count != 0)):
            fatal__1(b'shiton: a file of names that is no JSON')
        j.kind = (1 if (isDigit__1(s.a[s.o + (n__ if (n__ := 0) < s.n else outside__(n__, s.n))]) or (s.a[s.o + (n__ if (n__ := 0) < s.n else outside__(n__, s.n))] == 45)) else 0)
        j.text = text__1(part__(s, 0, count))
        r.at = (n__ if (n__ := r.at + count) <= 4294967295 else over__())
    return j


# vec.sk:18
def all__94(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__51(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__65(v, count):
    while True:
        gives__518 = max__1(room__51(v), 4)
        break
        break
    room_ = gives__518
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Keyed__15(), Keyed__15.copy__)


# steps.sk:167
def isType__1(k, e):
    got__519 = asName__1(e)
    if got__519 is None:
        return False
    of = got__519
    return (((has__12(k.letters, of.name) or has__7(G__.plain, of.name)) or has__6(k.p.records, of.name)) or has__8(k.p.aliases, of.name))


# steps.sk:179
def typeSaid__1(k, e):
    got__520 = asName__1(e)
    if got__520 is None:
        raise Error__(error__3(e.at, b'a when asks of a type that has a name'))
    of = got__520
    none = Vec__34()
    named_ = asShape__7(Named__1(name=of.name, args=taken__(none, Vec__34(), 0)), e.at)
    return typeOf__3(k.p, named_, k.letters)


# vec.sk:26
def room__52(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__66(v, count):
    while True:
        gives__521 = max__1(room__52(v), 4)
        break
        break
    room_ = gives__521
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Gives__1(), Gives__1.copy__)


# vec.sk:11
def all__95(v):
    return part__(array__(v.items.a), 0, v.count)


# typed.sk:638
def written__2(o, x, v):
    if (xx := asVConst__1(x)) is not None:
        return written__55(o, xx, v)
    if (xx := asVNull__1(x)) is not None:
        return written__56(o, xx, v)
    if (xx := asVText__1(x)) is not None:
        return written__57(o, xx, v)
    if (xx := asVEmbed__1(x)) is not None:
        return written__58(o, xx, v)
    if (xx := asVFunction__1(x)) is not None:
        return written__59(o, xx, v)
    if (xx := asVOfC__1(x)) is not None:
        return written__60(o, xx, v)
    if (xx := asVPlaceOfC__1(x)) is not None:
        return written__61(o, xx, v)
    if (xx := asVSize__1(x)) is not None:
        return written__62(o, xx, v)
    if (xx := asVLocal__1(x)) is not None:
        return written__63(o, xx, v)
    if (xx := asVGlobal__1(x)) is not None:
        return written__64(o, xx, v)
    if (xx := asVNamed__1(x)) is not None:
        return written__65(o, xx, v)
    if (xx := asVMade__1(x)) is not None:
        return written__66(o, xx, v)
    if (xx := asVUntyped__1(x)) is not None:
        return written__67(o, xx, v)
    if (xx := asVLambda__1(x)) is not None:
        return written__68(o, xx, v)
    if (xx := asVClosure__1(x)) is not None:
        return written__69(o, xx, v)
    if (xx := asVLater__1(x)) is not None:
        return written__70(o, xx, v)
    if (xx := asVRaise__1(x)) is not None:
        return written__71(o, xx, v)
    if (xx := asVAs__1(x)) is not None:
        return written__72(o, xx, v)
    if (xx := asVWiden__1(x)) is not None:
        return written__73(o, xx, v)
    if (xx := asVWrap__1(x)) is not None:
        return written__74(o, xx, v)
    if (xx := asVTo__1(x)) is not None:
        return written__75(o, xx, v)
    if (xx := asVCast__1(x)) is not None:
        return written__76(o, xx, v)
    if (xx := asVTruth__1(x)) is not None:
        return written__77(o, xx, v)
    if (xx := asVNot__1(x)) is not None:
        return written__78(o, xx, v)
    if (xx := asVLogic__1(x)) is not None:
        return written__79(o, xx, v)
    if (xx := asVCompare__1(x)) is not None:
        return written__80(o, xx, v)
    if (xx := asVBinary__1(x)) is not None:
        return written__81(o, xx, v)
    if (xx := asVWraps__1(x)) is not None:
        return written__82(o, xx, v)
    if (xx := asVFlip__1(x)) is not None:
        return written__83(o, xx, v)
    if (xx := asVSelect__1(x)) is not None:
        return written__84(o, xx, v)
    if (xx := asVField__1(x)) is not None:
        return written__85(o, xx, v)
    if (xx := asVBits__1(x)) is not None:
        return written__86(o, xx, v)
    if (xx := asVIndex__1(x)) is not None:
        return written__87(o, xx, v)
    if (xx := asVDeref__1(x)) is not None:
        return written__88(o, xx, v)
    if (xx := asVAddress__1(x)) is not None:
        return written__89(o, xx, v)
    if (xx := asVItems__1(x)) is not None:
        return written__90(o, xx, v)
    if (xx := asVCount__1(x)) is not None:
        return written__91(o, xx, v)
    if (xx := asVSlice__1(x)) is not None:
        return written__92(o, xx, v)
    if (xx := asVSliced__1(x)) is not None:
        return written__93(o, xx, v)
    if (xx := asVListed__1(x)) is not None:
        return written__94(o, xx, v)
    if (xx := asVList__1(x)) is not None:
        return written__95(o, xx, v)
    if (xx := asVTuple__1(x)) is not None:
        return written__96(o, xx, v)
    if (xx := asVWhole__1(x)) is not None:
        return written__97(o, xx, v)
    if (xx := asVNew__1(x)) is not None:
        return written__98(o, xx, v)
    if (xx := asVMake__1(x)) is not None:
        return written__99(o, xx, v)
    if (xx := asVConstruct__1(x)) is not None:
        return written__100(o, xx, v)
    if (xx := asVNewConstruct__1(x)) is not None:
        return written__101(o, xx, v)
    if (xx := asVCall__1(x)) is not None:
        return written__102(o, xx, v)
    if (xx := asVCallOfC__1(x)) is not None:
        return written__103(o, xx, v)
    if (xx := asVThrough__1(x)) is not None:
        return written__104(o, xx, v)
    if (xx := asVBlock__1(x)) is not None:
        return written__105(o, xx, v)
    if (xx := asVGot__1(x)) is not None:
        return written__106(o, xx, v)
    fatal__1(b'sk: a Kind of none')


# go.sk:399
def isMade__3(v):
    is_ = v.is_
    return (((((asVFunction__1(is_) is not None) or (asVLambda__1(is_) is not None)) or (asVOfC__1(is_) is not None)) or (asVClosure__1(is_) is not None)) or (asVLater__1(is_) is not None))


class Vec__57(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__57(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# vec.sk:67
def pushBack__53(v, item):
    if (v.count == room__55(v)):
        grow__69(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__522 := array__(v.items.a)).a[s__522.o + (n__ if (n__ := v.count) < s__522.n else outside__(n__, s__522.n))] = item
    v.count = ((v.count + 1) & 4294967295)


# vec.sk:114
def at__86(v, i):
    return item__(all__98(v), i)


class Vec__58(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__58(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# vec.sk:47
def resize__4(v, count):
    if (count > room__56(v)):
        grow__70(v, count)
    for i in range(v.count, count):
        zero = Box__(False)
        (s__523 := array__(v.items.a)).a[s__523.o + (n__ if (n__ := i) < s__523.n else outside__(n__, s__523.n))] = takenValue__(zero, False)
    v.count = count


# go.sk:292
def isCall__1(v):
    is_ = v.is_
    if (asVRaise__1(is_) is not None):
        return isCall__1(at__46(v.of, 0).v)
    if (call := asVCall__1(is_)) is not None:
        return ((not call.of.fn_.foreign) or is__2(call.of.fn_.name, b'take'))
    return (((((asVCallOfC__1(is_) is not None) or (asVThrough__1(is_) is not None)) or (asVConstruct__1(is_) is not None)) or (asVNewConstruct__1(is_) is not None)) or (asVLater__1(is_) is not None))


# vec.sk:114
def at__87(v, i):
    return item__(all__99(v), i)


# typed.sk:282
def asVSize__1(u):
    return as__(u.is_, VSize__1)


# typed.sk:522
def asVSlice__1(u):
    return as__(u.is_, VSlice__1)


# go.sk:411
def within__4(s):
    first = (s__524 := all__2(s)).a[s__524.o + (n__ if (n__ := 0) < s__524.n else outside__(n__, s__524.n))]
    if ((first == 40) or isWord__1(first)):
        return s
    return filled__2(b'(%)', array__([s]))


# go.sk:490
def ofC__4(g, name, at):
    if (not has__11(g.cs, name)):
        raise Error__(no__1(at, b'c.%: bin/shiton/rt.go is where it would be', name))
    return filled__2(b'c__%', array__([name]))


# go.sk:983
def foreign__2(g, of, v, args):
    name = of.fn_.name
    if is__2(name, b'all'):
        return behind__3(g, at__67(v.of, 0).v)
    if is__2(name, b'as'):
        got__525 = at__29(of.letters.types, 0).v
        if got__525 is None:
            fatal__1(b'shiton: as<T>() of no T')
        t = got__525
        return filled__2(b'as__[%](%)', array__([goType__1(g, t), args.a[args.o + (n__ if (n__ := 0) < args.n else outside__(n__, args.n))]]))
    if is__2(name, b'any'):
        return filled__2(b'any(%)', array__([args.a[args.o + (n__ if (n__ := 0) < args.n else outside__(n__, args.n))]]))
    return filled__2(b'%__(%)', array__([name, listed__1(args)]))


# go.sk:960
def constructed__2(g, of, t, v, args, form):
    all_ = Vec__2()
    pushBack__2(all_, text__2(b'x__'))
    append__7(all_, args)
    made = filled__2(b'func(x__ *%) { %(%) }', array__([goType__1(g, t), function__2(g, of), listed__1(all__8(all_))]))
    if (v.throws_ and ends__3(g.p, t)):
        return filled__2(b'madeOrEnded__(%, %)', array__([made, ender__1(g, t)]))
    return filled__2(form, array__([made]))


# vec.sk:26
def room__53(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__67(v, count):
    while True:
        gives__526 = max__1(room__53(v), 4)
        break
        break
    room_ = gives__526
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, None)


# typed.sk:226
def asVConst__1(u):
    return as__(u.is_, VConst__1)


# python.sk:489
def written__3(unread__527, unread__528, unread__529):
    fatal__1(b'shiton: a number nobody knows, in Python')


# python.sk:493
def written__4(unread__530, unread__531, unread__532):
    return text__2(b'None')


# python.sk:497
def written__5(unread__533, x, unread__534):
    return inPython__1(all__2(x.bytes_))


# python.sk:501
def written__6(unread__535, x, unread__536):
    return filled__2(b'bytesOf__(%)', array__([inPython__1(all__2(x.bytes_))]))


# python.sk:533
def written__7(y, x, v):
    notByHand__1(v)
    return function__3(y, x.of)


# python.sk:548
def written__8(y, x, v):
    return ofC__3(y, x.name, v.at)


# python.sk:552
def written__9(y, x, v):
    return ofC__3(y, x.name, v.at)


# python.sk:566
def written__10(unread__537, x, v):
    if (x.of.kind != 0):
        raise Error__(noPython__1(v.at, b'does not know how large a % is', array__([said__5(x.of)])))
    return said__4(num__2((x.of.count // 8)))


# python.sk:573
def written__11(y, x, unread__538):
    return local__2(y, x.of, False)


# python.sk:597
def written__12(y, x, unread__539):
    of = x.of
    if (name := of.called) is not None:
        return name
    name = filled__2(b'G__.%', array__([own__2(y, of.name)]))
    of.called = name
    t = knownGlobal__1(y.p, of)
    was = Vec__2()
    swap__(was, y.lines, 0)
    deep = y.deep
    frame = y.frame
    y.deep = 0
    y.frame = pyFrame__1(None, True, text__2(b'mine__'))
    while True:
        if (v := of.value) is not None:
            gives__540 = given__5(y, v)
            break
        else:
            gives__540 = zero__1(y, t)
            break
        break
    value = gives__540
    say__5(y, b'% = %', array__([name, value]))
    append__7(y.globals_, all__8(y.lines))
    y.deep = deep
    y.frame = frame
    swap__(was, y.lines, 0)
    return name


# python.sk:625
def written__13(unread__541, unread__542, unread__543):
    fatal__1(b'shiton: functions of a name, in Python')


# python.sk:629
def written__14(unread__544, unread__545, unread__546):
    fatal__1(b'shiton: what is to be made, in Python')


# python.sk:633
def written__15(unread__547, unread__548, unread__549):
    fatal__1(b'shiton: a function of no type, in Python')


# python.sk:1234
def written__16(y, x, v):
    notByHand__1(v)
    vars_ = Vec__38()
    for of in each__21(x.of.vars_):
        pushBack__18(vars_, of)
    return made__2(y, all__26(vars_), x.of.throws_, all__27(x.of.body))


# python.sk:1244
def written__17(y, x, unread__550):
    return filled__2(b'Iter__(%)', array__([made__2(y, array__([]), False, all__73(x.steps))]))


# python.sk:1250
def written__18(y, x, unread__551):
    call_ = x.of
    got__552 = asVCall__1(call_.is_)
    if got__552 is None:
        fatal__1(b'shiton: a call for later of nothing')
    of = got__552
    all_ = Vec__2()
    name = function__3(y, of.of)
    args = several__1(y, all__63(call_.of))
    if call_.throws_:
        y.frame.lands = True
        pushBack__2(all_, text__2(b'thrown__'))
        pushBack__2(all_, y.frame.mine)
    pushBack__2(all_, name)
    append__7(all_, all__8(args.of))
    return filled__2(b'Iter__(%)', array__([listed__1(all__8(all_))]))


# python.sk:1131
def written__19(y, unread__553, v):
    raised__1(y)
    return py__1(y, at__67(v.of, 0).v)


# python.sk:877
def written__20(y, unread__554, v):
    double = (isDouble__1(v.t) and (not isDouble__1(at__67(v.of, 0).v.t)))
    return filled__2((b'(%,)' if double else b'%'), array__([given__5(y, at__67(v.of, 0).v)]))


# typed.sk:370
def asVWiden__1(u):
    return as__(u.is_, VWiden__1)


# python.sk:867
def written__21(y, unread__555, v):
    return given__5(y, at__67(v.of, 0).v)


# typed.sk:378
def asVWrap__1(u):
    return as__(u.is_, VWrap__1)


# python.sk:886
def written__22(y, unread__556, v):
    of = py__1(y, at__67(v.of, 0).v)
    if (at__67(v.of, 0).v.t is boolean__1()):
        return filled__2(b'int(%)', array__([of]))
    return around__2(v.t, of)


# typed.sk:386
def asVTo__1(u):
    return as__(u.is_, VTo__1)


# python.sk:895
def written__23(y, unread__557, v):
    of = py__1(y, at__67(v.of, 0).v)
    if (at__67(v.of, 0).v.t is boolean__1()):
        return filled__2(b'int(%)', array__([of]))
    return fits__1(v.t, of, True, True)


# python.sk:908
def written__24(y, unread__558, v):
    s = there__1(at__67(v.of, 0).v.t)
    t = there__1(v.t)
    of = py__1(y, at__67(v.of, 0).v)
    if (s is t):
        return of
    if ((s.kind == 6) and (t.kind == 6)):
        if ((not isThing__1(to__1(s))) and (not isThing__1(to__1(t)))):
            return of
    if ((t.kind == 4) and isOfBytes__1(s)):
        return filled__2(b'text__(%)', array__([of]))
    if ((s.kind == 4) and isOfBytes__1(t)):
        return filled__2(b"Item__(% + b'\\0', 0)", array__([of]))
    raise Error__(noPython__1(v.at, b'has no cast of a % to a %', array__([said__5(at__67(v.of, 0).v.t), said__5(v.t)])))


# typed.sk:402
def asVTruth__1(u):
    return as__(u.is_, VTruth__1)


# python.sk:843
def written__25(y, unread__559, v):
    may = (at__67(v.of, 0).v.t.kind == 7)
    return filled__2((b'(% is not None)' if may else b'(% != 0)'), array__([py__1(y, at__67(v.of, 0).v)]))


# typed.sk:410
def asVNot__1(u):
    return as__(u.is_, VNot__1)


# python.sk:823
def written__26(y, unread__560, v):
    return filled__2(b'(not %)', array__([py__1(y, at__67(v.of, 0).v)]))


# typed.sk:418
def asVLogic__1(u):
    return as__(u.is_, VLogic__1)


# python.sk:828
def written__27(y, x, v):
    a = at__67(v.of, 0).v
    b = at__67(v.of, 1).v
    if (not hasSteps__1(b)):
        return filled__2(b'(% % %)', array__([py__1(y, a), x.op, py__1(y, b)]))
    got = kept__1(y, py__1(y, a), b't')
    say__6(y, (b'if %:' if is__2(x.op, b'and') else b'if not %:'), got)
    y.deep = (n__ if (n__ := y.deep + 1) <= 4294967295 else over__())
    say__5(y, b'% = %', array__([got, py__1(y, b)]))
    y.deep = (n__ if 0 <= (n__ := y.deep - 1) else over__())
    return got


# typed.sk:426
def asVCompare__1(u):
    return as__(u.is_, VCompare__1)


# python.sk:850
def written__28(y, x, v):
    a = at__67(v.of, 0).v
    b = at__67(v.of, 1).v
    two = several__3(y, all__63(v.of), True)
    t = there__1(a.t)
    op = x.op
    if (((asVNull__1(a.is_) is not None) or (asVNull__1(b.is_) is not None)) or ((t.kind == 6) and isThing__1(to__1(t)))):
        op = text__2((b'is' if is__2(op, b'==') else b'is not'))
    return filled__2(b'(% % %)', array__([at__11(two.of, 0).v, op, at__11(two.of, 1).v]))


# python.sk:761
def written__29(y, x, v):
    two = several__1(y, all__63(v.of))
    return operated__1(x.op, v.t, at__11(two.of, 0).v, at__11(two.of, 1).v, copy__2(at__67(v.of, 1).v.known))


# typed.sk:442
def asVWraps__1(u):
    return as__(u.is_, VWraps__1)


# python.sk:808
def written__30(y, x, v):
    two = several__1(y, all__63(v.of))
    return around__2(v.t, filled__2(b'(% % %)', array__([at__11(two.of, 0).v, x.op, at__11(two.of, 1).v])))


# typed.sk:450
def asVFlip__1(u):
    return as__(u.is_, VFlip__1)


# python.sk:813
def written__31(y, unread__561, v):
    of = py__1(y, at__67(v.of, 0).v)
    if isSigned__1(v.t):
        return filled__2(b'(~%)', array__([of]))
    most = (18446744073709551615 >> by__((n__ if 0 <= (n__ := 64 - v.t.count) else over__()), 64))
    return filled__2(b'(% ^ %)', array__([of, said__4(num__5(most))]))


# python.sk:932
def written__32(y, unread__562, v):
    if (hasSteps__1(at__67(v.of, 1).v) or hasSteps__1(at__67(v.of, 2).v)):
        raise Error__(error__3(v.at, b'the Python has no block in a select'))
    a = given__5(y, at__67(v.of, 1).v)
    test = py__1(y, at__67(v.of, 0).v)
    return filled__2(b'(% if % else %)', array__([a, test, given__5(y, at__67(v.of, 2).v)]))


# python.sk:637
def written__33(y, x, v):
    class__1(y, at__67(v.of, 0).v.t)
    return filled__2(b'%.%', array__([py__1(y, at__67(v.of, 0).v), own__2(y, x.name)]))


# python.sk:642
def written__34(unread__563, x, v):
    raise Error__(noPython__1(v.at, b'has no %, which is some bits', array__([x.name])))


# python.sk:708
def written__35(y, unread__564, v):
    two = several__3(y, all__63(v.of), True)
    of = at__11(two.of, 0).v
    at = at__11(two.of, 1).v
    if (at__67(v.of, 0).v.t.kind == 9):
        return filled__2(b'%[%]', array__([of, within__3(at, v)]))
    s = of
    first = of
    if (not isName__1(all__2(of))):
        s = named__4(y, b's')
        first = filled__2(b'(% := %)', array__([s, of]))
    return filled__2(b'%.a[%.o + (n__ if (n__ := %) < %.n else outside__(n__, %.n))]', array__([first, s, at, s, s]))


# python.sk:646
def written__36(y, unread__565, v):
    return filled__2((b'%' if isThing__1(v.t) else b'%.v'), array__([py__1(y, at__67(v.of, 0).v)]))


# python.sk:650
def written__37(y, unread__566, v):
    return whereIs__1(y, at__67(v.of, 0).v)


# typed.sk:506
def asVItems__1(u):
    return as__(u.is_, VItems__1)


# python.sk:754
def written__38(y, unread__567, v):
    of = at__67(v.of, 0).v
    ofNoThings__1(v, to__1(of.t))
    form = (b'items__(%)' if (of.t.kind == 8) else b'Item__(%, 0)')
    return filled__2(form, array__([py__1(y, of)]))


# typed.sk:514
def asVCount__1(u):
    return as__(u.is_, VCount__1)


# python.sk:750
def written__39(y, unread__568, v):
    return filled__2(b'%.n', array__([py__1(y, at__67(v.of, 0).v)]))


# python.sk:729
def written__40(y, unread__569, v):
    return filled__2(b'array__(%)', array__([py__1(y, at__67(v.of, 0).v)]))


# python.sk:738
def written__41(y, unread__570, v):
    ofNoThings__1(v, to__1(v.t))
    two = several__1(y, all__63(v.of))
    return filled__2(b'sliced__(%, %)', array__([at__11(two.of, 0).v, at__11(two.of, 1).v]))


# python.sk:734
def written__42(y, unread__571, v):
    return filled__2(b'array__(%)', array__([py__1(y, at__67(v.of, 0).v)]))


# python.sk:951
def written__43(y, unread__572, v):
    form = (b'bytearray([%])' if isByte__1(to__1(v.t)) else b'[%]')
    return filled__2(form, array__([listed__1(all__8(several__1(y, all__63(v.of)).of))]))


# typed.sk:554
def asVTuple__1(u):
    return as__(u.is_, VTuple__1)


# python.sk:947
def written__44(y, unread__573, v):
    return filled__2(b'(%)', array__([listed__1(all__8(several__1(y, all__63(v.of)).of))]))


# python.sk:956
def written__45(y, x, v):
    all_ = several__1(y, all__63(v.of))
    return whole__1(y, v.t, x.which, all__8(all_.of))


# python.sk:961
def written__46(y, x, v):
    all_ = several__1(y, all__63(v.of))
    return whole__1(y, to__1(v.t), x.which, all__8(all_.of))


# python.sk:941
def written__47(y, unread__574, v):
    class_ = class__1(y, v.t)
    all_ = several__1(y, all__63(v.of))
    return filled__2(b'%(%)', array__([class_, listed__1(all__8(all_.of))]))


# python.sk:1014
def written__48(y, unread__575, v):
    return call__1(y, v)


# python.sk:1018
def written__49(y, unread__576, v):
    return call__1(y, v)


# python.sk:1002
def written__50(y, unread__577, v):
    return call__1(y, v)


# python.sk:1006
def written__51(y, unread__578, v):
    return call__1(y, v)


# python.sk:1010
def written__52(y, unread__579, v):
    return call__1(y, v)


# python.sk:990
def written__53(y, x, v):
    got__580 = x.of.label
    if got__580 is None:
        fatal__1(b'shiton: a block that gives, and no label')
    label = got__580
    got = named__4(y, b'gives')
    label.into = got
    label.t = v.t
    does__8(y, x.of)
    return got


# python.sk:986
def written__54(unread__581, x, unread__582):
    got__583 = x.text
    if got__583 is None:
        fatal__1(b'shiton: what an else is of, and nothing is there')
    return got__583


# vec.sk:11
def all__96(v):
    return part__(array__(v.items.a), 0, v.count)


# calls.sk:695
def fits__2(k, f, args, types, on):
    values = Vec__32()
    append__13(values, args)
    if on:
        first_ = received__1(args.a[args.o + (n__ if (n__ := 0) < args.n else outside__(n__, args.n))], at__4(f.params, 0).v)
        got__584 = first_
        if got__584 is None:
            return None
        at__67(values, 0).v = got__584
    letters = Letters__1()
    names = Vec__2()
    for i in range(types.n):
        put__11(letters, at__11(f.letters, i).v, types.a[types.o + (n__ if (n__ := i) < types.n else outside__(n__, types.n))])
        pushBack__2(names, at__11(f.letters, i).v)
    for i in range(size__36(values)):
        of = at__4(f.params, i).v
        if ((of.kind == 6) or (of.kind == 8)):
            if (not (asVMade__1(at__67(values, i).v.is_) is not None)):
                for name in lettersOf__1(of):
                    pushBack__2(names, name)
    for i in range(size__36(values)):
        if (not matches__1(k, at__67(values, i).v, at__4(f.params, i).v, letters, names)):
            return None
    for t in each__29(letters.types):
        if (not (t is not None)):
            return None
    for name in each__3(f.letters):
        if (not has__12(letters, name)):
            said_ = False
            for i in range(size__36(values)):
                if (asVUntyped__1(at__67(values, i).v.is_) is not None):
                    said_ = (said_ or says__3(at__4(f.params, i).v, name))
            if (not said_):
                return None
    for i in range(size__30(letters.types)):
        if (t := at__28(letters.types, i).v) is not None:
            if (t.kind == 13):
                at__28(letters.types, i).v = int__1(2)
    return Choice__1(f=f, letters=letters, values=taken__(values, Vec__32(), 0))


# vec.sk:67
def pushBack__54(v, item):
    if (v.count == room__57(v)):
        grow__71(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__585 := array__(v.items.a)).a[s__585.o + (n__ if (n__ := v.count) < s__585.n else outside__(n__, s__585.n))] = item
    v.count = ((v.count + 1) & 4294967295)


# vec.sk:113
def at__88(v, i):
    return item__(all__100(v), i)


# vec.sk:98
def append__16(v, items):
    count = (n__ if (n__ := v.count + items.n) <= 4294967295 else over__())
    if (count > room__9(v)):
        grow__10(v, count)
    copy__(part__(array__(v.items.a), v.count, items.n), items)
    v.count = count


# calls.sk:861
def misgiven__1(k, name, at, given_, on, f):
    if (size__11(f.params) != given_.n):
        while True:
            if (given_.n != 0):
                if (asVMade__1(given_.a[given_.o + (n__ if (n__ := 0) < given_.n else outside__(n__, given_.n))].is_) is not None):
                    gives__586 = 1
                    break
            gives__586 = 0
            break
            break
        more = gives__586
        raise Error__(error__6(at, b'% takes %, not %: %', array__([name, said__4(orElse__3(plus__1(num__2(size__11(f.params)), minus__1(num__2(more))), num__1(0))), said__4(num__2((n__ if 0 <= (n__ := given_.n - more) else over__()))), said__3(f)])))
    letters = Letters__1()
    for i in range(given_.n):
        v = given_.a[given_.o + (n__ if (n__ := i) < given_.n else outside__(n__, given_.n))]
        of = at__26(f.params, i).v
        first = ((i == 0) and on)
        as__ = v
        if first:
            as_is = received__1(v, of)
            got__587 = as_is
            if got__587 is None:
                if v.place:
                    raise Error__(error__8(at, array__([b'% changes what it is of, and this is not to be ', b'changed: %']), array__([name, said__3(f)])))
                raise Error__(error__5(at, b'this is nowhere: name it, and then % it', name))
            as__ = got__587
        if ((first and (v.t.kind == 7)) and (of.kind != 7)):
            raise Error__(error__5(at, b'this is a %, which may be none: if x = ..., or an else', said__5(v.t)))
        if (not matches__1(k, as__, of, letters, None)):
            raise Error__(error__6(v.at, b'%, by %', array__([misfit__1(k, as__, replaced__1(of, letters)), said__3(f)])))


# vec.sk:150
def clear__3(v):
    resize__(v.items, 0, 0)
    v.count = 0


# map.sk:79
def get__20(m, key):
    got__588 = which__22(m, key)
    if got__588 is None:
        return None
    i = got__588
    return at__35(m.entries, i).value


# map.sk:57
def which__21(m, key):
    if (not (size__3(m.slots) != 0)):
        return None
    h = hash__1(key)
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__1(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__1(m.slots, at).v - 1) else over__())
        e = at__89(m.entries, i)
        if ((e.hash_ == h) and same__2(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


class Keyed__16(Thing__):
    __slots__ = ('key', 'value', 'hash_',)
    things__ = {}

    def __init__(self, key=None, value=None, hash_=0):
        self.key = key
        self.value = value
        self.hash_ = hash_

    def copy__(self):
        return Keyed__16(self.key, self.value, self.hash_)

    def set__(self, x):
        self.key = x.key
        self.value = x.value
        self.hash_ = x.hash_


# vec.sk:113
def at__89(v, i):
    return (s__589 := all__101(v)).a[s__589.o + (n__ if (n__ := i) < s__589.n else outside__(n__, s__589.n))]


# map.sk:94
def find__18(m, key):
    got__590 = which__21(m, key)
    if got__590 is None:
        return None
    i = got__590
    return Field__(at__90(m.entries, i), 'value')


# map.sk:123
def add__18(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__62(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__3(m.slots) * 3) <= 4294967295 else over__())):
        grow__72(m)
    slot__16(m, e.hash_, size__62(m.entries))
    pushBack__56(m.entries, e.copy__())


# vec.sk:11
def all__97(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__54(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__68(v, count):
    while True:
        gives__591 = max__1(room__54(v), 4)
        break
        break
    room_ = gives__591
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, None)


# vec.sk:98
def append__17(v, items):
    count = (n__ if (n__ := v.count + items.n) <= 4294967295 else over__())
    if (count > room__15(v)):
        grow__23(v, count)
    copy__(part__(array__(v.items.a), v.count, items.n), items)
    v.count = count


# names.sk:47
def takes__5(r, b):
    if (now__2(r) != b):
        return False
    r.at = (n__ if (n__ := r.at + 1) <= 4294967295 else over__())
    return True


# vec.sk:67
def pushBack__55(v, item):
    if (v.count == room__58(v)):
        grow__73(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__592 := array__(v.items.a)).a[s__592.o + (n__ if (n__ := v.count) < s__592.n else outside__(n__, s__592.n))] = item
    v.count = ((v.count + 1) & 4294967295)


# names.sk:95
def string__3(r):
    need__2(r, 34)
    s = rest__2(all__2(r.of), r.at)
    made = Vec__5()
    i = 0
    while (s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))] != 34):
        if (s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))] != 92):
            pushBack__4(made, s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))])
        else:
            i = (n__ if (n__ := i + 1) <= 4294967295 else over__())
            if (s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))] == 117):
                n = 0
                for b in each__10(part__(s, (n__ if (n__ := i + 1) <= 4294967295 else over__()), 4)):
                    n = (n__ if (n__ := (n__ if (n__ := n * 16) <= 4294967295 else over__()) + digit__1(b)) <= 4294967295 else over__())
                pushBack__4(made, (n__ if 0 <= (n__ := n) <= 255 else over__()))
                i = (n__ if (n__ := i + 4) <= 4294967295 else over__())
            else:
                pushBack__4(made, unescaped__1(s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))]))
        i = (n__ if (n__ := i + 1) <= 4294967295 else over__())
    r.at = (n__ if (n__ := r.at + (n__ if (n__ := i + 1) <= 4294967295 else over__())) <= 4294967295 else over__())
    return text__1(all__1(made))


# names.sk:55
def need__2(r, b):
    if (not takes__5(r, b)):
        fatal__1(b'shiton: a file of names that is no JSON')


# names.sk:35
def now__2(r):
    s = all__2(r.of)
    while ((r.at < s.n) and isSpace__1(s.a[s.o + (n__ if (n__ := r.at) < s.n else outside__(n__, s.n))])):
        r.at = (n__ if (n__ := r.at + 1) <= 4294967295 else over__())
    if (r.at == s.n):
        return 0
    return s.a[s.o + (n__ if (n__ := r.at) < s.n else outside__(n__, s.n))]


# names.sk:83
def unnamed__3(b):
    return (isWord__1(b) or has__4(bytesOf__(b'-+.'), b))


# go.sk:441
def written__55(unread__593, unread__594, unread__595):
    fatal__1(b'shiton: a number nobody knows, in Go')


# go.sk:445
def written__56(g, unread__596, v):
    t = goType__1(g, v.t)
    if isNil__1(v.t):
        return filled__2(b'(%)(nil)', array__([t]))
    return filled__2(b'(%{})', array__([t]))


# go.sk:454
def written__57(unread__597, x, unread__598):
    return inGo__1(all__2(x.bytes_))


# go.sk:458
def written__58(unread__599, x, unread__600):
    return filled__2(b'bytesOf__(%)', array__([inGo__1(all__2(x.bytes_))]))


# go.sk:482
def written__59(g, x, unread__601):
    return function__2(g, x.of)


# go.sk:486
def written__60(g, x, v):
    return ofC__4(g, x.name, v.at)


# go.sk:497
def written__61(unread__602, x, v):
    raise Error__(no__1(v.at, b'c.%', x.name))


# go.sk:501
def written__62(g, x, v):
    if (x.of.kind != 0):
        raise Error__(no__1(v.at, b'size of a %', said__5(x.of)))
    return filled__2(b'%(%)', array__([goType__1(g, v.t), said__4(num__2((x.of.count // 8)))]))


# go.sk:508
def written__63(g, x, unread__603):
    return local__1(g, x.of)


# go.sk:518
def written__64(g, x, unread__604):
    of = x.of
    if (name := of.called) is not None:
        return name
    name = filled__2(b'%__g', array__([of.name]))
    of.called = name
    t = knownGlobal__1(g.p, of)
    b = Vec__5()
    append__5(b, filled__2(b'var % %', array__([name, goType__1(g, t)])))
    if (v := of.value) is not None:
        append__2(b, b' = ')
        append__5(b, go__1(g, v))
    pushBack__2(g.globals_, text__1(all__1(b)))
    return name


# go.sk:538
def written__65(unread__605, unread__606, unread__607):
    fatal__1(b'shiton: functions of a name, in Go')


# go.sk:542
def written__66(unread__608, unread__609, unread__610):
    fatal__1(b'shiton: what is to be made, in Go')


# go.sk:546
def written__67(unread__611, unread__612, unread__613):
    fatal__1(b'shiton: a function of no type, in Go')


# go.sk:1126
def written__68(g, x, v):
    t = there__1(v.t)
    vars_ = Vec__38()
    for of in each__21(x.of.vars_):
        pushBack__18(vars_, of)
    head = filled__2(b'func(%)%', array__([heads__1(g, all__26(vars_), takes__3(t)), resulting__1(g, to__1(t))]))
    steps = all__27(x.of.body)
    return made__3(g, head, x.of.throws_, False, steps, to__1(t), all__24(x.of.vars_))


# go.sk:1141
def written__69(g, x, v):
    got__614 = iterated__1(v.t)
    if got__614 is None:
        fatal__1(b'shiton: a for that gives nothing')
    item = got__614
    head = filled__2(b'func(yield__ func(%) bool)', array__([goType__1(g, item)]))
    return made__3(g, head, False, True, all__73(x.steps), nothing__1(), array__([]))


# go.sk:1149
def written__70(g, x, unread__615):
    call_ = go__1(g, x.of)
    if (not x.of.throws_):
        return call_
    g.frame.lands = True
    return filled__2(b'later__(%, %)', array__([g.frame.mine, call_]))


# go.sk:550
def written__71(g, unread__616, v):
    raised__2(g)
    return go__1(g, at__67(v.of, 0).v)


# go.sk:563
def written__72(g, unread__617, v):
    s = at__67(v.of, 0).v.t
    t = v.t
    of = go__1(g, at__67(v.of, 0).v)
    if same__2(goType__1(g, s), goType__1(g, t)):
        return of
    if ((there__1(t).kind == 6) and (to__1(there__1(t)) is nothing__1())):
        return filled__2(b'unsafe.Pointer(%)', array__([of]))
    if (t.kind == 7):
        return filled__2(b'some__[%](%)', array__([goType__1(g, to__1(t)), of]))
    raise Error__(no__1(v.at, b'% of that', said__5(t)))


# go.sk:580
def written__73(g, unread__618, v):
    return filled__2(b'%(%)', array__([goType__1(g, v.t), go__1(g, at__67(v.of, 0).v)]))


# go.sk:584
def written__74(g, unread__619, v):
    form = (b'bit__[%](%)' if (at__67(v.of, 0).v.t is boolean__1()) else b'%(%)')
    return filled__2(form, array__([goType__1(g, v.t), go__1(g, at__67(v.of, 0).v)]))


# go.sk:589
def written__75(g, unread__620, v):
    form = (b'bit__[%](%)' if (at__67(v.of, 0).v.t is boolean__1()) else b'to__[%](%)')
    return filled__2(form, array__([goType__1(g, v.t), go__1(g, at__67(v.of, 0).v)]))


# go.sk:594
def written__76(g, unread__621, v):
    s = there__1(at__67(v.of, 0).v.t)
    t = there__1(v.t)
    of = go__1(g, at__67(v.of, 0).v)
    if same__2(goType__1(g, at__67(v.of, 0).v.t), goType__1(g, v.t)):
        return of
    if ((s.kind == 6) and (t.kind == 6)):
        if (to__1(t) is nothing__1()):
            return filled__2(b'unsafe.Pointer(%)', array__([of]))
        return filled__2(b'(%)(unsafe.Pointer(%))', array__([goType__1(g, t), of]))
    if ((v.t.kind == 4) and (s.kind == 6)):
        return filled__2(b'text__((*uint8)(unsafe.Pointer(%)))', array__([of]))
    if ((at__67(v.of, 0).v.t.kind == 4) and (t.kind == 6)):
        return filled__2(b'(%)(unsafe.Pointer(ofText__(%)))', array__([goType__1(g, t), of]))
    raise Error__(no__1(v.at, b'cast of % so', article__2(at__67(v.of, 0).v.t)))


# go.sk:618
def written__77(g, unread__622, v):
    of = at__67(v.of, 0).v
    if isNil__1(of.t):
        return filled__2(b'(% != nil)', array__([go__1(g, of)]))
    if (of.t.kind == 7):
        return filled__2(b'%.ok', array__([within__4(go__1(g, of))]))
    return filled__2(b'(% != 0)', array__([go__1(g, of)]))


# go.sk:630
def written__78(g, unread__623, v):
    return filled__2(b'!%', array__([go__1(g, at__67(v.of, 0).v)]))


# go.sk:635
def written__79(g, x, v):
    both_ = is__2(x.op, b'and')
    a = go__1(g, at__67(v.of, 0).v)
    b = piece__1(g, at__67(v.of, 1).v)
    if (not (size__5(b.lines) != 0)):
        return filled__2((b'(% && %)' if both_ else b'(% || %)'), array__([a, b.text]))
    got = kept__2(g, a)
    say__1(g, (b'if % {' if both_ else b'if !% {'), got)
    append__7(g.lines, all__8(b.lines))
    say__4(g, b'\t% = %', array__([got, b.text]))
    say__2(g, b'}')
    return got


# go.sk:651
def written__80(g, x, v):
    a = at__67(v.of, 0).v
    b = at__67(v.of, 1).v
    if ((asVNull__1(a.is_) is None) and (asVNull__1(b.is_) is None)):
        two = several__2(g, all__63(v.of))
        return filled__2(b'(% % %)', array__([at__11(two.of, 0).v, x.op, at__11(two.of, 1).v]))
    of = (a if (asVNull__1(a.is_) is None) else b)
    if isNil__1(of.t):
        return filled__2(b'(% % nil)', array__([go__1(g, of), x.op]))
    form = (b'!%.ok' if is__2(x.op, b'==') else b'%.ok')
    return filled__2(form, array__([within__4(go__1(g, of))]))


# go.sk:668
def written__81(g, x, v):
    two = several__2(g, all__63(v.of))
    return worked__2(g, x.op, v.t, at__11(two.of, 0).v, at__11(two.of, 1).v, at__67(v.of, 1).v)


# go.sk:714
def written__82(g, x, v):
    two = several__2(g, all__63(v.of))
    return filled__2(b'(% % %)', array__([at__11(two.of, 0).v, x.op, at__11(two.of, 1).v]))


# go.sk:719
def written__83(g, unread__624, v):
    return filled__2(b'(^%)', array__([go__1(g, at__67(v.of, 0).v)]))


# go.sk:737
def written__84(g, unread__625, v):
    test = go__1(g, at__67(v.of, 0).v)
    a = piece__1(g, at__67(v.of, 1).v)
    b = piece__1(g, at__67(v.of, 2).v)
    t = goType__1(g, v.t)
    if (isCheap__1(at__67(v.of, 1).v) and isCheap__1(at__67(v.of, 2).v)):
        if (not isQuiet__1(at__67(v.of, 0).v)):
            test = kept__2(g, test)
        return filled__2(b'choose__[%](%, %, %)', array__([t, test, a.text, b.text]))
    got = named__3(g, b't')
    say__4(g, b'var % %', array__([got, t]))
    say__1(g, b'if % {', test)
    append__7(g.lines, all__8(a.lines))
    say__4(g, b'\t% = %', array__([got, a.text]))
    say__2(g, b'} else {')
    append__7(g.lines, all__8(b.lines))
    say__4(g, b'\t% = %', array__([got, b.text]))
    say__2(g, b'}')
    return got


# go.sk:761
def written__85(g, x, v):
    goType__1(g, at__67(v.of, 0).v.t)
    return filled__2(b'%.%', array__([base__1(g, at__67(v.of, 0).v), own__1(g, x.name)]))


# go.sk:766
def written__86(unread__626, x, v):
    raise Error__(no__1(v.at, b'%, which is some bits', x.name))


# go.sk:770
def written__87(g, unread__627, v):
    of = at__67(v.of, 0).v
    at = at__67(v.of, 1).v
    if (of.t.kind == 8):
        two = several__2(g, all__63(v.of))
        return filled__2(b'(*at__(%, %))', array__([at__11(two.of, 0).v, at__11(two.of, 1).v]))
    index = piece__1(g, at)
    lined = (size__5(index.lines) != 0)
    base_ = base__1(g, of)
    if (lined or (not isQuiet__1(at))):
        if (of.place and (not isStillThere__1(of))):
            base_ = kept__2(g, filled__2(b'&%', array__([base_])))
        elif ((not of.place) and (not isStill__1(of))):
            base_ = kept__2(g, base_)
    append__7(g.lines, all__8(index.lines))
    if (n := copy__2(at.known)) is not None:
        return filled__2(b'%[%]', array__([base_, said__4(n.copy__())]))
    count = said__4(num__2(of.t.count))
    return filled__2(b'%[in__(%, %)]', array__([base_, index.text, count]))


# go.sk:798
def written__88(g, unread__628, v):
    return behind__3(g, at__67(v.of, 0).v)


# go.sk:802
def written__89(g, unread__629, v):
    of = at__67(v.of, 0).v
    if (asVDeref__1(of.is_) is not None):
        return go__1(g, at__67(of.of, 0).v)
    if ((asVIndex__1(of.is_) is not None) and (at__67(of.of, 0).v.t.kind == 8)):
        two = several__2(g, all__63(of.of))
        return filled__2(b'at__(%, %)', array__([at__11(two.of, 0).v, at__11(two.of, 1).v]))
    return filled__2(b'&%', array__([go__1(g, of)]))


# go.sk:815
def written__90(g, unread__630, v):
    of = at__67(v.of, 0).v
    if (of.t.kind == 8):
        return filled__2(b'items__(%)', array__([go__1(g, of)]))
    return filled__2(b'&%[0]', array__([base__1(g, of)]))


# go.sk:824
def written__91(g, unread__631, v):
    return filled__2(b'uint32(len(%))', array__([go__1(g, at__67(v.of, 0).v)]))


# go.sk:828
def written__92(g, unread__632, v):
    return filled__2(b'%[:]', array__([base__1(g, at__67(v.of, 0).v)]))


# go.sk:832
def written__93(g, unread__633, v):
    two = several__2(g, all__63(v.of))
    return filled__2(b'unsafe.Slice(%, %)', array__([at__11(two.of, 0).v, at__11(two.of, 1).v]))


# go.sk:838
def written__94(g, unread__634, v):
    all_ = several__2(g, all__63(at__67(v.of, 0).v.of))
    return filled__2(b'(%{%})', array__([goType__1(g, v.t), listed__1(all__8(all_.of))]))


# go.sk:843
def written__95(g, unread__635, v):
    all_ = several__2(g, all__63(v.of))
    return filled__2(b'(%{%})', array__([goType__1(g, v.t), listed__1(all__8(all_.of))]))


# go.sk:848
def written__96(g, unread__636, v):
    all_ = several__2(g, all__63(v.of))
    return filled__2(b'(%{%})', array__([goType__1(g, v.t), listed__1(all__8(all_.of))]))


# go.sk:886
def written__97(g, x, v):
    return filled__2(b'(%)', array__([whole__2(g, v.t, x.which, v)]))


# go.sk:890
def written__98(g, x, v):
    return filled__2(b'(&%)', array__([whole__2(g, to__1(v.t), x.which, v)]))


# go.sk:853
def written__99(g, unread__637, v):
    all_ = several__2(g, all__63(v.of))
    return filled__2(b'(%{%})', array__([goType__1(g, v.t), listed__1(all__8(all_.of))]))


# go.sk:923
def written__100(g, unread__638, v):
    return call__2(g, v)


# go.sk:927
def written__101(g, unread__639, v):
    return call__2(g, v)


# go.sk:911
def written__102(g, unread__640, v):
    return call__2(g, v)


# go.sk:915
def written__103(g, unread__641, v):
    return call__2(g, v)


# go.sk:919
def written__104(g, unread__642, v):
    return call__2(g, v)


# go.sk:898
def written__105(g, x, v):
    got__643 = x.of.label
    if got__643 is None:
        fatal__1(b'shiton: a block that gives, and no label')
    label = got__643
    got = named__3(g, b'gives')
    label.into = got
    label.t = v.t
    say__4(g, b'var % %', array__([got, goType__1(g, v.t)]))
    blockOf__1(g, x.of)
    return got


# go.sk:894
def written__106(unread__644, x, unread__645):
    got__646 = x.text
    if got__646 is None:
        fatal__1(b'shiton: what an else is of, and nothing is there')
    return got__646


# vec.sk:26
def room__55(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__69(v, count):
    while True:
        gives__647 = max__1(room__55(v), 4)
        break
        break
    room_ = gives__647
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, None)


# vec.sk:18
def all__98(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__56(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__70(v, count):
    while True:
        gives__648 = max__1(room__56(v), 4)
        break
        break
    room_ = gives__648
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, False)


# vec.sk:18
def all__99(v):
    return part__(array__(v.items.a), 0, v.count)


class VSlice__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VSlice__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


# go.sk:434
def behind__3(g, v):
    if (asVAddress__1(v.is_) is not None):
        return go__1(g, at__67(v.of, 0).v)
    return filled__2(b'(*%)', array__([go__1(g, v)]))


# python.sk:506
def inPython__1(s):
    quote = (34 if (has__4(s, 39) and (not has__4(s, 34))) else 39)
    b = Vec__5()
    pushBack__4(b, 98)
    pushBack__4(b, quote)
    for x in each__10(s):
        if ((x == quote) or (x == 92)):
            pushBack__4(b, 92)
            pushBack__4(b, x)
        elif (x == 10):
            append__2(b, b'\\n')
        elif (x == 13):
            append__2(b, b'\\r')
        elif (x == 9):
            append__2(b, b'\\t')
        elif ((x >= 32) and (x < 127)):
            pushBack__4(b, x)
        else:
            append__2(b, b'\\x')
            pushBack__4(b, (s__649 := bytesOf__(b'0123456789abcdef')).a[s__649.o + (n__ if (n__ := (x >> 4)) < s__649.n else outside__(n__, s__649.n))])
            pushBack__4(b, (s__650 := bytesOf__(b'0123456789abcdef')).a[s__650.o + (n__ if (n__ := (x & 15)) < s__650.n else outside__(n__, s__650.n))])
    pushBack__4(b, quote)
    return text__1(all__1(b))


# python.sk:538
def notByHand__1(v):
    if (iterated__1(there__1(v.t)) is not None):
        raise Error__(error__2(v.at, array__([b'the Python goes through what yields, and x for x in y: not ', b'through a function that is given put'])))


# python.sk:1147
def made__2(y, vars_, throws_, steps):
    name = named__4(y, b'make')
    was = Vec__2()
    fresh = Vec__35()
    swap__(was, y.lines, 0)
    swap__(fresh, y.fresh, 0)
    y.frame = pyFrame__1(y.frame, throws_, named__4(y, b'mine'))
    y.deep = (n__ if (n__ := y.deep + 1) <= 4294967295 else over__())
    heads_ = heads__2(y, vars_)
    steps__1(y, steps)
    framed__2(y)
    y.deep = (n__ if 0 <= (n__ := y.deep - 1) else over__())
    swap__(was, y.lines, 0)
    swap__(fresh, y.fresh, 0)
    got__651 = y.frame.around
    if got__651 is None:
        fatal__1(b'shiton: a function made in none')
    y.frame = got__651
    say__5(y, b'def %(%):', array__([name, heads_]))
    append__7(y.lines, all__8(was))
    return name


# python.sk:904
def isOfBytes__1(t):
    return ((t.kind == 6) and ((to__1(t) is nothing__1()) or isByte__1(to__1(t))))


# python.sk:698
def isName__1(s):
    if isDigit__1(s.a[s.o + (n__ if (n__ := 0) < s.n else outside__(n__, s.n))]):
        return False
    for x in each__10(s):
        if (not isWord__1(x)):
            return False
    return True


# python.sk:745
def ofNoThings__1(v, t):
    if isThing__1(t):
        raise Error__(noPython__1(v.at, b'has no pointer to several %', array__([said__5(t)])))


# python.sk:967
def whole__1(y, t, which, of):
    parts = Vec__2()
    while True:
        if (t.kind == 9):
            gives__652 = zero__1(y, t)
            break
        else:
            gives__652 = class__1(y, t)
            break
        break
    first = gives__652
    for i in range(size__60(which)):
        part_ = at__85(which, i).copy__()
        if (t.kind == 9):
            pushBack__2(parts, filled__2(b'(%, %)', array__([said__4(num__2(part_.index)), of.a[of.o + (n__ if (n__ := i) < of.n else outside__(n__, of.n))]])))
        else:
            pushBack__2(parts, filled__2(b'%=%', array__([own__2(y, part_.name), of.a[of.o + (n__ if (n__ := i) < of.n else outside__(n__, of.n))]])))
    form = (b'filled__(%, %)' if (t.kind == 9) else b'%(%)')
    return filled__2(form, array__([first, listed__1(all__8(parts))]))


# python.sk:1022
def call__1(y, v):
    all_ = several__1(y, all__63(v.of))
    return called__3(y, v, all__8(all_.of))


# calls.sk:550
def received__1(on, of):
    t = on.t
    if ((of.kind == 12) or (t.kind == 7)):
        return on
    if ((of.kind == 6) and (t.kind != 6)):
        if (on.place and (on.changes or (not of.changes))):
            return address__1(on, on.at)
        return None
    if ((of.kind == 8) and ((t.kind == 9) or (t.kind == 6))):
        while True:
            if (t.kind == 6):
                gives__653 = behind__2(on, on.at)
                break
            else:
                gives__653 = on
                break
            break
        array_ = gives__653
        if ((array_.t.kind != 9) or (not array_.place)):
            return None
        to_ = address__1(array_, on.at)
        s = slice___1(to__1(array_.t), array_.changes)
        return holding__1(with__1(asValue__52(VSlice__1(), s, on.at), array_), to_.holds)
    if (((t.kind == 6) and (of.kind != 6)) and (of.kind != 7)):
        return behind__2(on, on.at)
    return on


# vec.sk:26
def room__57(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__71(v, count):
    while True:
        gives__654 = max__1(room__57(v), 4)
        break
        break
    room_ = gives__654
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, None)


# vec.sk:11
def all__100(v):
    return part__(array__(v.items.a), 0, v.count)


# map.sk:57
def which__22(m, key):
    if (not (size__3(m.slots) != 0)):
        return None
    h = hash__3(key)
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__1(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__1(m.slots, at).v - 1) else over__())
        e = at__35(m.entries, i)
        if ((e.hash_ == h) and same__4(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


# vec.sk:11
def all__101(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:114
def at__90(v, i):
    return (s__655 := all__102(v)).a[s__655.o + (n__ if (n__ := i) < s__655.n else outside__(n__, s__655.n))]


# vec.sk:7
def size__62(v):
    return v.count


# map.sk:102
def grow__72(m):
    count = max__1((n__ if (n__ := size__3(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__3(m.slots, count)
    for i in range(size__62(m.entries)):
        slot__16(m, at__90(m.entries, i).hash_, i)


# map.sk:112
def slot__16(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__36(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__36(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())


# vec.sk:67
def pushBack__56(v, item):
    if (v.count == room__59(v)):
        grow__74(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__656 = item.copy__()
    (s__657 := array__(v.items.a)).a[s__657.o + (n__ if (n__ := v.count) < s__657.n else outside__(n__, s__657.n))].set__(t__656)
    v.count = ((v.count + 1) & 4294967295)


# vec.sk:26
def room__58(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__73(v, count):
    while True:
        gives__658 = max__1(room__58(v), 4)
        break
        break
    room_ = gives__658
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, None)


# names.sk:123
def unescaped__1(letter):
    of = bytesOf__(G__.escapes)
    i = 0
    while (i < of.n):
        if (of.a[of.o + (n__ if (n__ := i) < of.n else outside__(n__, of.n))] == letter):
            return of.a[of.o + (n__ if (n__ := (n__ if (n__ := i + 1) <= 4294967295 else over__())) < of.n else outside__(n__, of.n))]
        i = (n__ if (n__ := i + 2) <= 4294967295 else over__())
    return letter


# go.sk:463
def inGo__1(s):
    b = Vec__5()
    append__2(b, b'"')
    for x in each__10(s):
        if ((x == 34) or (x == 92)):
            pushBack__4(b, 92)
            pushBack__4(b, x)
        elif ((x >= 32) and (x < 127)):
            pushBack__4(b, x)
        else:
            append__2(b, b'\\x')
            pushBack__4(b, (s__659 := bytesOf__(b'0123456789abcdef')).a[s__659.o + (n__ if (n__ := (x >> 4)) < s__659.n else outside__(n__, s__659.n))])
            pushBack__4(b, (s__660 := bytesOf__(b'0123456789abcdef')).a[s__660.o + (n__ if (n__ := (x & 15)) < s__660.n else outside__(n__, s__660.n))])
    append__2(b, b'"')
    return text__1(all__1(b))


# go.sk:1044
def made__3(g, head, throws_, yields, steps, t, vars_):
    frame = goFrame__1(g.frame, throws_, named__3(g, b'mine'))
    frame.yields = yields
    was = Vec__2()
    fresh = Vec__35()
    swap__(was, g.lines, 0)
    swap__(fresh, g.fresh, 0)
    g.frame = frame
    g.deep = (n__ if (n__ := g.deep + 1) <= 4294967295 else over__())
    ending__1(g, vars_, steps)
    lastly__1(g, t)
    none = Vec__2()
    framed__1(g, frame, none)
    g.deep = (n__ if 0 <= (n__ := g.deep - 1) else over__())
    got__661 = frame.around
    if got__661 is None:
        fatal__1(b'shiton: a function made in none')
    g.frame = got__661
    swap__(fresh, g.fresh, 0)
    swap__(was, g.lines, 0)
    b = Vec__5()
    append__2(b, b'(')
    append__5(b, head)
    append__2(b, b' {\n')
    for line in each__3(was):
        append__5(b, line)
        append__2(b, b'\n')
    for unread__662 in range(g.deep):
        append__2(b, b'\t')
    append__2(b, b'})')
    return text__1(all__1(b))


# go.sk:725
def isCheap__1(v):
    is_ = v.is_
    if (((asVAs__1(is_) is not None) or (asVWiden__1(is_) is not None)) or (asVField__1(is_) is not None)):
        return isCheap__1(at__46(v.of, 0).v)
    if (asVDeref__1(is_) is not None):
        return (asVLocal__1(at__46(v.of, 0).v.is_) is not None)
    return ((isFixed__1(v) and (not (asVBlock__1(is_) is not None))) or (asVLocal__1(is_) is not None))


# go.sk:421
def base__1(g, v):
    if (asVDeref__1(v.is_) is not None):
        of = at__67(v.of, 0).v
        if (asVAddress__1(of.is_) is not None):
            return base__1(g, at__67(of.of, 0).v)
        return within__4(go__1(g, of))
    return within__4(go__1(g, v))


# go.sk:859
def whole__2(g, t, which, v):
    all_ = several__2(g, all__63(v.of))
    b = Vec__5()
    append__5(b, goType__1(g, t))
    append__2(b, b'{')
    for i in range(size__60(which)):
        part_ = at__85(which, i).copy__()
        append__2(b, (b'' if (i == 0) else b', '))
        if isNamed__2(part_.copy__()):
            append__5(b, own__1(g, part_.name))
        else:
            append__6(b, part_.index)
        append__2(b, b': ')
        append__5(b, at__11(all_.of, i).v)
    append__2(b, b'}')
    return text__1(all__1(b))


# go.sk:931
def call__2(g, v):
    all_ = several__2(g, all__63(v.of))
    return called__4(g, v, all__8(all_.of))


# program.sk:154
def asValue__52(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# vec.sk:18
def all__102(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__59(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__74(v, count):
    while True:
        gives__663 = max__1(room__59(v), 4)
        break
        break
    room_ = gives__663
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Keyed__16(), Keyed__16.copy__)


G__.usage = [b'usage: shiton --style FILE.sk...', b'       shiton --check [--gc] [--flag NAME]... [--c NAMES.json]...', b'           FILE.sk...', b'       shiton --name NAME --gc [--flag NAME]... [--c NAMES.json]...', b'           -o OUT.wasm|OUT.go|OUT.py FILE.sk...', b'       shiton --name NAME [--flag NAME]... [--c NAMES.json]...', b'           [--exports NAMES.json] -o OUT.o FILE.sk...']
G__.hostNames = bytesOf__(b'{\n"consts": {\n"EINVAL": ["i32", 22],\n"O_CLOEXEC": ["i32", 524288],\n"O_CREAT": ["i32", 64],\n"O_RDONLY": ["i32", 0],\n"O_TRUNC": ["i32", 512],\n"O_WRONLY": ["i32", 1],\n"STDERR_FILENO": ["i32", 2]\n},\n"values": {\n"errno": {"at": "__errno_location"}\n},\n"functions": {\n"__errno_location": {"params": [], "result": ["*mut", "i32"]},\n"abort": {"params": [], "result": "void", "never": true},\n"abs": {"params": [["x", "i32"]], "result": "i32"},\n"atoi": {"params": [["text", ["*", "char"]]], "result": "i32"},\n"close": {"params": [["fd", "i32"]], "result": "i32"},\n"dprintf": {"params": [["fd", "i32"], ["form", ["*", "char"]]], "result": "i32", "variadic": true},\n"exit": {"params": [["status", "i32"]], "result": "void", "never": true},\n"memchr": {"params": [["of", ["*", "void"]], ["byte", "i32"], ["count", "u32"]], "result": ["*mut", "void"]},\n"open": {"params": [["path", ["*", "char"]], ["flags", "i32"]], "result": "i32", "variadic": true},\n"read": {"params": [["fd", "i32"], ["to", ["*mut", "void"]], ["count", "u32"]], "result": "i32"},\n"snprintf": {"params": [["to", ["*mut", "char"]], ["count", "u32"], ["form", ["*", "char"]]], "result": "i32", "variadic": true},\n"strerror": {"params": [["error", "i32"]], "result": ["*mut", "char"]},\n"strlen": {"params": [["text", ["*", "char"]]], "result": "u32"},\n"write": {"params": [["fd", "i32"], ["of", ["*", "void"]], ["count", "u32"]], "result": "i32"}\n},\n"vars": {\n\n},\n"structs": {\n\n},\n"opaque": [\n\n],\n"types": {\n\n},\n"absent": {\n\n}\n}\n')
G__.KINDS = b'||bool|void|cstr|||||||||a number|null|a list|||never'
G__.basics = Vec__1()
G__.ints = Vec__1()
G__.plain = Map__1()
G__.known = Map__2()
G__.wrong = None
G__.formed = Map__3()
G__.flagsUp = Map__4()
G__.building = b'// sk:build'
G__.cGroups = b'functions consts values vars types structs opaque absent'
G__.goWords = [b'break case chan const continue default defer else for func go ', b'goto if import interface map package range return select ', b'struct switch type var any bool string true false nil iota len ', b'cap append copy make new min max clear close complex delete ', b'imag panic print println real recover int uint int8 int16 ', b'int32 int64 uint8 uint16 uint32 uint64 uintptr float32 float64 ', b'error byte rune comparable fallthrough bytes fmt os strings ', b'syscall unsafe main init']
G__.goRuntime = bytesOf__(b'//go:build go1.23\n\n// What a program of Shiton stands on, as Go: it is the first part of each file\n// bin/shiton/go.sk writes. What ends in __ or has c__ before it is ours: no name\n// of a program is so.\n//\n// A *T is a pointer of Go\'s, nil where a ?*T is none; what else may be none is\n// a maybe__. A []T is a slice, and so is an Array, whose room is all its own. An\n// error is a panic, for the first who has an else.\npackage main\n\nimport (\n\t"bytes"\n\t"fmt"\n\t"os"\n\t"runtime/debug"\n\t"strings"\n\t"syscall"\n\t"unsafe"\n)\n\ntype signed__ interface {\n\t~int8 | ~int16 | ~int32 | ~int64\n}\n\ntype unsigned__ interface {\n\t~uint8 | ~uint16 | ~uint32 | ~uint64\n}\n\ntype int__ interface{ signed__ | unsigned__ }\n\ntype maybe__[T any] struct {\n\tv  T\n\tok bool\n}\n\nfunc some__[T any](x T) maybe__[T] { return maybe__[T]{x, true} }\n\n// ---- the end of a program ---------------------------------------------------\n\n// Of what the language does not let be, as a wasm has it: status 134 is an\n// abort\'s.\nfunc stop__(text string) {\n\tos.Stderr.WriteString("sk: " + text + "\\n")\n\tos.Exit(134)\n}\n\nfunc over__() { stop__("a number does not fit") }\n\nfunc outside__(at, count int) { stop__(fmt.Sprintf("%d of %d", at, count)) }\n\n// ---- numbers ----------------------------------------------------------------\n\nfunc add__[T signed__](a, b T) T {\n\tc := a + b\n\tif (c < a) != (b < 0) {\n\t\tover__()\n\t}\n\treturn c\n}\n\nfunc addU__[T unsigned__](a, b T) T {\n\tc := a + b\n\tif c < a {\n\t\tover__()\n\t}\n\treturn c\n}\n\nfunc sub__[T signed__](a, b T) T {\n\tc := a - b\n\tif (c > a) != (b < 0) {\n\t\tover__()\n\t}\n\treturn c\n}\n\nfunc subU__[T unsigned__](a, b T) T {\n\tif b > a {\n\t\tover__()\n\t}\n\treturn a - b\n}\n\nfunc mul__[T signed__](a, b T) T {\n\tc := a * b\n\tif b != 0 && (c/b != a || b == -1 && a < 0 && c < 0) {\n\t\tover__()\n\t}\n\treturn c\n}\n\nfunc mulU__[T unsigned__](a, b T) T {\n\tc := a * b\n\tif b != 0 && c/b != a {\n\t\tover__()\n\t}\n\treturn c\n}\n\nfunc quotient__[T signed__](a, b T) T {\n\tif b == 0 {\n\t\tstop__("a division by 0")\n\t}\n\tif b == -1 && a < 0 && -a < 0 {\n\t\tover__()\n\t}\n\treturn a / b\n}\n\nfunc quotientU__[T unsigned__](a, b T) T {\n\tif b == 0 {\n\t\tstop__("a division by 0")\n\t}\n\treturn a / b\n}\n\nfunc rest__[T signed__](a, b T) T { return a - quotient__(a, b)*b }\n\nfunc restU__[T unsigned__](a, b T) T { return a - quotientU__(a, b)*b }\n\nfunc by__[T int__](x T, width uint64) uint64 {\n\tif x < 0 || uint64(x) >= width {\n\t\tstop__("a shift by more than there is")\n\t}\n\treturn uint64(x)\n}\n\nfunc to__[T, S int__](x S) T {\n\ty := T(x)\n\tif S(y) != x || (y < 0) != (x < 0) {\n\t\tover__()\n\t}\n\treturn y\n}\n\nfunc bit__[T int__](x bool) T {\n\tif x {\n\t\treturn 1\n\t}\n\treturn 0\n}\n\nfunc and__(a, b bool) bool { return a && b }\nfunc or__(a, b bool) bool  { return a || b }\n\nfunc choose__[T any](test bool, a, b T) T {\n\tif test {\n\t\treturn a\n\t}\n\treturn b\n}\n\n// ---- places -----------------------------------------------------------------\n\nfunc in__(at, count uint32) uint32 {\n\tif at >= count {\n\t\toutside__(int(at), int(count))\n\t}\n\treturn at\n}\n\nfunc at__[T any](s []T, at uint32) *T {\n\tif uint64(at) >= uint64(len(s)) {\n\t\toutside__(int(at), len(s))\n\t}\n\treturn &s[at]\n}\n\nfunc part__[T any](s []T, off, count uint32) []T {\n\tend := uint64(off) + uint64(count)\n\tif end > uint64(len(s)) {\n\t\toutside__(int(end), len(s))\n\t}\n\treturn s[off:end]\n}\n\n// Where the first is, or would be: of none of what there is room for, too.\nfunc items__[T any](s []T) *T { return unsafe.SliceData(s) }\n\nfunc copy__[T any](to, of []T) {\n\tif len(of) > len(to) {\n\t\toutside__(len(of), len(to))\n\t}\n\tcopy(to, of)\n}\n\n// A slice of what there was stays of that.\nfunc resize__[T any](a *[]T, count uint32) {\n\tmade := make([]T, count)\n\tcopy(made, *a)\n\t*a = made\n}\n\nfunc take__[T any](from *T) T {\n\tvar zero T\n\tx := *from\n\t*from = zero\n\treturn x\n}\n\nfunc swap__[T any](a, b *T) { *a, *b = *b, *a }\n\nfunc bytesOf__(text string) []byte { return unsafe.Slice(unsafe.StringData(text), len(text)) }\n\n// A string of C\'s from where its first byte is, and where that of one is.\nfunc text__(p *uint8) string {\n\tcount := 0\n\tfor *(*uint8)(unsafe.Add(unsafe.Pointer(p), count)) != 0 {\n\t\tcount++\n\t}\n\treturn string(unsafe.Slice(p, count))\n}\n\nfunc ofText__(text string) *uint8 { return &append([]byte(text), 0)[0] }\n\nfunc as__[T any](x any) *T {\n\tp, _ := x.(*T)\n\treturn p\n}\n\n// ---- what is made, and what ends --------------------------------------------\n\nfunc made__[T any](construct func(x *T)) T {\n\tvar x T\n\tconstruct(&x)\n\treturn x\n}\n\nfunc madeNew__[T any](construct func(x *T)) *T {\n\tx := new(T)\n\tconstruct(x)\n\treturn x\n}\n\nfunc madeOrEnded__[T any](construct func(x *T), end func(x *T)) T {\n\tvar x T\n\tright := false\n\tdefer func() {\n\t\tif !right {\n\t\t\tend(&x)\n\t\t}\n\t}()\n\tconstruct(&x)\n\tright = true\n\treturn x\n}\n\n// A for of one turn, whose steps are those of a block: whatever leaves it, the\n// end is come to.\nfunc ending__(end func()) func(func() bool) {\n\treturn func(steps func() bool) {\n\t\tdefer end()\n\t\tsteps()\n\t}\n}\n\n// ---- errors -----------------------------------------------------------------\n\n// One that a function throws, to who calls it.\ntype thrown__ struct{ error int32 }\n\n// One of what a function made and gave to another, which is thrown where it was\n// made: no else on the way is of it.\ntype flown__ struct {\n\terror int32\n\tof    *frame__\n}\n\n// A call of a function that makes others: where it is, is which.\ntype frame__ struct{ _ int8 }\n\nfunc try__[T any](call func() T) (got T, error int32, failed bool) {\n\tdefer func() {\n\t\tswitch x := recover().(type) {\n\t\tcase nil:\n\t\tcase thrown__:\n\t\t\terror, failed = x.error, true\n\t\tdefault:\n\t\t\tpanic(x)\n\t\t}\n\t}()\n\treturn call(), 0, false\n}\n\nfunc tryNothing__(call func()) (error int32, failed bool) {\n\t_, error, failed = try__(func() bool { call(); return true })\n\treturn\n}\n\n// What is done with an error that goes out of a function made in another, or of\n// one that makes others: x is what it is, mine is this call, when it made some,\n// and around is who has this one, when nobody who calls it knows that it throws.\n// raises says that this one is so. One that comes while away is of who goes\n// through what this yields.\nfunc lands__(x any, mine, around *frame__, raises bool, away *bool) {\n\tif x == nil {\n\t\treturn\n\t}\n\tif away == nil || !*away {\n\t\terror, right := int32(0), false\n\t\tswitch x := x.(type) {\n\t\tcase thrown__:\n\t\t\terror, right = x.error, raises\n\t\tcase flown__:\n\t\t\terror, right = x.error, x.of == mine\n\t\t}\n\t\tif right && around != nil {\n\t\t\tpanic(flown__{error, around})\n\t\t}\n\t\tif right {\n\t\t\tpanic(thrown__{error})\n\t\t}\n\t}\n\tpanic(x)\n}\n\nfunc away__[T any](away *bool, yield func(x T) bool) func(x T) bool {\n\treturn func(x T) bool {\n\t\t*away = true\n\t\ton := yield(x)\n\t\t*away = false\n\t\treturn on\n\t}\n}\n\n// What a function that throws yields, for one who does not know of it.\nfunc later__[T any](mine *frame__, each func(func(x T) bool)) func(func(x T) bool) {\n\treturn func(yield func(x T) bool) {\n\t\taway := false\n\t\tdefer func() { lands__(recover(), nil, mine, true, &away) }()\n\t\teach(away__(&away, yield))\n\t}\n}\n\n// ---- what is C\'s: as much as there is here ----------------------------------\n\nvar c__errno int32\n\nfunc c____errno_location() *int32 { return &c__errno }\n\n// What a call of the system\'s gives: -1 and why, when it does not.\nfunc tried__(call func() (int, error)) int32 {\n\tfor {\n\t\tgot, err := call()\n\t\tif err == syscall.EINTR {\n\t\t\tcontinue\n\t\t}\n\t\tif err != nil {\n\t\t\tc__errno = int32(err.(syscall.Errno))\n\t\t\treturn -1\n\t\t}\n\t\treturn int32(got)\n\t}\n}\n\n// What printf makes of a form: of numbers, strings and characters.\nfunc form__(form string, args []any) []byte {\n\tvar made []byte\n\tfor i := 0; i < len(form); i++ {\n\t\tif form[i] != \'%\' {\n\t\t\tmade = append(made, form[i])\n\t\t\tcontinue\n\t\t}\n\t\tfor i++; strings.IndexByte("lzh*", form[i]) >= 0; i++ {\n\t\t}\n\t\tif form[i] == \'%\' {\n\t\t\tmade = append(made, \'%\')\n\t\t\tcontinue\n\t\t}\n\t\tx := args[0]\n\t\targs = args[1:]\n\t\tif m, is := x.(maybe__[string]); is {\n\t\t\tx = m.v\n\t\t\tif !m.ok {\n\t\t\t\tx = "(null)"\n\t\t\t}\n\t\t}\n\t\tswitch form[i] {\n\t\tcase \'x\':\n\t\t\tmade = fmt.Appendf(made, "%x", x)\n\t\tcase \'c\':\n\t\t\tmade = append(made, fmt.Sprintf("%c", x)...)\n\t\tdefault:\n\t\t\tmade = fmt.Append(made, x)\n\t\t}\n\t}\n\treturn made\n}\n\nfunc c__dprintf(fd int32, form maybe__[string], args ...any) int32 {\n\treturn tried__(func() (int, error) { return syscall.Write(int(fd), form__(form.v, args)) })\n}\n\nfunc c__snprintf(to *uint8, count uint32, form maybe__[string], args ...any) int32 {\n\ttext := form__(form.v, args)\n\tif count != 0 {\n\t\tkept := text[:min(len(text), int(count)-1)]\n\t\tcopy(unsafe.Slice(to, count), kept)\n\t\tunsafe.Slice(to, count)[len(kept)] = 0\n\t}\n\treturn int32(len(text))\n}\n\nfunc c__exit(status int32) { os.Exit(int(status & 0xff)) }\nfunc c__abort()            { os.Exit(134) }\n\nfunc c__strlen(text maybe__[string]) uint32 { return uint32(len(text.v)) }\n\nfunc c__atoi(text maybe__[string]) int32 {\n\tvar n int32\n\tfmt.Sscanf(text.v, "%d", &n)\n\treturn n\n}\n\nfunc c__abs(x int32) int32 { return max(x, -x) }\n\nfunc c__strerror(error int32) *uint8 {\n\ttext := syscall.Errno(error).Error()\n\treturn ofText__(strings.ToUpper(text[:1]) + text[1:])\n}\n\nfunc c__memchr(of unsafe.Pointer, b int32, count uint32) unsafe.Pointer {\n\tat := bytes.IndexByte(unsafe.Slice((*byte)(of), count), byte(b))\n\tif at < 0 {\n\t\treturn nil\n\t}\n\treturn unsafe.Add(of, at)\n}\n\nfunc c__open(path maybe__[string], flags int32, mode ...any) int32 {\n\tbits := uint32(0)\n\tif len(mode) != 0 {\n\t\tfmt.Sscan(fmt.Sprint(mode[0]), &bits)\n\t}\n\treturn tried__(func() (int, error) { return syscall.Open(path.v, int(flags), bits) })\n}\n\nfunc c__close(fd int32) int32 {\n\treturn tried__(func() (int, error) { return 0, syscall.Close(int(fd)) })\n}\n\nfunc c__read(fd int32, to unsafe.Pointer, count uint32) int32 {\n\treturn tried__(func() (int, error) { return syscall.Read(int(fd), unsafe.Slice((*byte)(to), count)) })\n}\n\nfunc c__write(fd int32, of unsafe.Pointer, count uint32) int32 {\n\treturn tried__(func() (int, error) { return syscall.Write(int(fd), unsafe.Slice((*byte)(of), count)) })\n}\n\n// ---- the program ------------------------------------------------------------\n\n// A program is a compiler, mostly, which is done before it has filled the memory:\n// the collector may come later than Go has it, unless GOGC says when.\nfunc run__(main func(args []string) int32) {\n\tif os.Getenv("GOGC") == "" {\n\t\tdebug.SetGCPercent(400)\n\t}\n\tc__exit(main(os.Args))\n}\n')
G__.pyWords = [b'ArithmeticError AssertionError AttributeError BaseException', b'BaseExceptionGroup BlockingIOError BrokenPipeError BufferError', b'BytesWarning ChildProcessError ConnectionAbortedError', b'ConnectionError ConnectionRefusedError ConnectionResetError', b'DeprecationWarning EOFError Ellipsis EncodingWarning', b'EnvironmentError Exception ExceptionGroup False FileExistsError', b'FileNotFoundError FloatingPointError FutureWarning GeneratorExit', b'IOError ImportError ImportWarning IndentationError IndexError', b'InterruptedError IsADirectoryError KeyError KeyboardInterrupt', b'LookupError MemoryError ModuleNotFoundError NameError None', b'NotADirectoryError NotImplemented NotImplementedError OSError', b'OverflowError PendingDeprecationWarning PermissionError', b'ProcessLookupError PythonFinalizationError RecursionError', b'ReferenceError ResourceWarning RuntimeError RuntimeWarning', b'StopAsyncIteration StopIteration SyntaxError SyntaxWarning', b'SystemError SystemExit TabError TimeoutError True TypeError', b'UnboundLocalError UnicodeDecodeError UnicodeEncodeError', b'UnicodeError UnicodeTranslateError UnicodeWarning UserWarning', b'ValueError Warning ZeroDivisionError _ _IncompleteInputError', b'__build_class__ __debug__ __doc__ __import__ __loader__ __name__', b'__package__ __spec__ abs aiter all and anext any as ascii assert', b'async await bin bool break breakpoint bytearray bytes callable', b'case chr class classmethod compile complex continue copyright', b'credits def del delattr dict dir divmod elif else enumerate eval', b'except exec exit filter finally float for format from frozenset', b'getattr global globals hasattr hash help hex id if import in input', b'int is isinstance issubclass iter lambda len license list locals', b'map match max memoryview min next nonlocal not object oct open or', b'ord os pass pow print property quit raise range re repr return', b'reversed round set setattr slice sorted staticmethod str sum super', b'sys threading try tuple type vars while with yield zip']
G__.pyRuntime = bytesOf__(b'# What a program of Shiton stands on, as Python: it is the first part of each\n# file bin/shiton/python.sk writes. What ends in __ or has c__ before it is ours: no\n# name of a program is so.\n#\n# A number is an int, whose operators are looked at where they are written. A\n# struct, an [N]T and an Array are things that are changed where they are, so a\n# pointer to one is it; a pointer to anything else has where that is, and v is\n# what is there. What may be none is None, or itself.\nimport os\nimport re\nimport sys\nimport threading\n\n\n# ---- the end of a program ---------------------------------------------------\n\n\ndef ended__(status):\n    sys.stdout.flush()\n    sys.stderr.flush()\n    os._exit(status)\n\n\ndef stop__(text):\n    """Of what the language does not let be, as a wasm has it: status 134 is an\n    abort\'s."""\n    os.write(2, b"sk: " + text.encode() + b"\\n")\n    ended__(134)\n\n\ndef over__(*_):\n    stop__("a number does not fit")\n\n\ndef outside__(at, count):\n    stop__("%d of %d" % (at, count))\n\n\n# ---- numbers ----------------------------------------------------------------\n\n\ndef signed__(x, bits):\n    x &= (1 << bits) - 1\n    return x - (1 << bits) if x >> bits - 1 else x\n\n\ndef some__(x):\n    return x or stop__("a division by 0")\n\n\ndef by__(x, bits):\n    return x if 0 <= x < bits else stop__("a shift by more than there is")\n\n\ndef quotient__(a, b, bits):\n    if b == 0 or b == -1 and a == -1 << bits - 1:\n        stop__("a division by 0") if b == 0 else over__()\n\n    return a // b if (a < 0) == (b < 0) else -(-a // b)\n\n\ndef rest__(a, b, bits):\n    return a - quotient__(a, b, bits) * b\n\n\n# ---- pointers to what is changed by being another ---------------------------\n\n\nclass Box__:\n    """A local a pointer is to."""\n    __slots__ = ("v",)\n\n    def __init__(self, v):\n        self.v = v\n\n\nclass Field__:\n    __slots__ = ("of", "name")\n\n    def __init__(self, of, name):\n        self.of, self.name = of, name\n\n    @property\n    def v(self):\n        return getattr(self.of, self.name)\n\n    @v.setter\n    def v(self, value):\n        setattr(self.of, self.name, value)\n\n    def __eq__(self, other):\n        return isinstance(other, Field__) and self.of is other.of and self.name == other.name\n\n\nclass Item__:\n    __slots__ = ("of", "at")\n\n    def __init__(self, of, at):\n        self.of, self.at = of, at\n\n    @property\n    def v(self):\n        return self.of[self.at]\n\n    @v.setter\n    def v(self, value):\n        self.of[self.at] = value\n\n    def __eq__(self, other):\n        return isinstance(other, Item__) and self.of is other.of and self.at == other.at\n\n\n# ---- things ----------------------------------------------------------------\n#\n# How deep one is, is in how many [N] there are structs.\n\n\nclass Thing__:\n    """A struct: things__ are the names of its fields that are things, and how\n    deep each is."""\n    __slots__ = ()\n    things__ = {}\n\n\nclass Array__(Thing__):\n    """An Array<T>: another list as it is made larger."""\n    __slots__ = ("a",)\n\n    def __init__(self, a):\n        self.a = a\n\n    def copy__(self):\n        return Array__(self.a)\n\n    def set__(self, x):\n        self.a = x.a\n\n\ndef put__(to, x, deep):\n    """What a thing is, put in another."""\n    if deep:\n        for a, b in zip(to, x):\n            put__(a, b, deep - 1)\n    elif isinstance(to, Thing__):\n        to.set__(x)\n    else:\n        to[:] = x\n\n\ndef swap__(a, b, deep):\n    if a is b:\n        return\n\n    if deep:\n        for x, y in zip(a, b):\n            swap__(x, y, deep - 1)\n    elif isinstance(a, Thing__):\n        for name in a.__slots__:\n            x, y = getattr(a, name), getattr(b, name)\n\n            if name in a.things__:\n                swap__(x, y, a.things__[name])\n            else:\n                setattr(a, name, y)\n                setattr(b, name, x)\n    else:\n        a[:], b[:] = b[:], a[:]\n\n\ndef taken__(a, zero, deep):\n    swap__(a, zero, deep)\n    return zero\n\n\ndef swapValues__(a, b):\n    a.v, b.v = b.v, a.v\n\n\ndef takenValue__(a, zero):\n    was, a.v = a.v, zero\n    return was\n\n\ndef filled__(of, *parts):\n    for at, x in parts:\n        of[at] = x\n\n    return of\n\n\ndef all__(x):\n    return x[:]\n\n\ndef made__(construct, x, *args):\n    construct(x, *args)\n    return x\n\n\ndef madeOrEnded__(end, construct, x, *args):\n    try:\n        construct(x, *args)\n    except BaseException:\n        end(x)\n        raise\n\n    return x\n\n\n# ---- slices -----------------------------------------------------------------\n\n\nclass Slice__:\n    __slots__ = ("a", "o", "n")\n\n    def __init__(self, a, o, n):\n        self.a, self.o, self.n = a, o, n\n\n\nNONE__ = Slice__(b"", 0, 0)\n\n\ndef part__(s, off, count):\n    if off + count > s.n:\n        outside__(off + count, s.n)\n\n    return Slice__(s.a, s.o + off, count)\n\n\ndef item__(s, at):\n    """Where one is of what is no thing."""\n    return Item__(s.a, s.o + at) if at < s.n else outside__(at, s.n)\n\n\ndef items__(s):\n    return Item__(s.a, s.o) if s.a is not NONE__.a and len(s.a) else None\n\n\ndef sliced__(p, count):\n    return Slice__(p.of, p.at, count) if p is not None else Slice__(b"", 0, count)\n\n\ndef copy__(to, of):\n    if of.n > to.n:\n        outside__(of.n, to.n)\n\n    to.a[to.o:to.o + of.n] = of.a[of.o:of.o + of.n]\n\n\ndef copyThings__(to, of, copy, deep):\n    """A thing stays where it is, for who has a pointer to it; deep is None of\n    what only has some in it."""\n    if of.n > to.n:\n        outside__(of.n, to.n)\n\n    new = [copy(x) for x in of.a[of.o:of.o + of.n]]\n\n    if deep is None:\n        to.a[to.o:to.o + of.n] = new\n    else:\n        put__(to.a[to.o:to.o + of.n], new, deep + 1)\n\n\ndef array__(a):\n    return Slice__(a, 0, len(a))\n\n\ndef resize__(array, count, zero):\n    more = count - len(array.a)\n    array.a = array.a[:count]\n\n    if more > 0:\n        array.a.extend(bytes(more) if type(array.a) is bytearray else [zero] * more)\n\n\ndef resizeThings__(array, count, make, copy):\n    """What is there is another too: a slice may be of what there was."""\n    array.a = [copy(x) for x in array.a[:count]]\n    array.a.extend(make() for _ in range(count - len(array.a)))\n\n\ndef bytesOf__(text):\n    return Slice__(text, 0, len(text))\n\n\ndef text__(p):\n    """A string of C\'s from where its first byte is."""\n    return bytes(p.of[p.at:p.of.index(0, p.at)])\n\n\ndef as__(x, of):\n    return x if type(x) is of else None\n\n\n# ---- errors -----------------------------------------------------------------\n\n\nclass Error__(Exception):\n    """One that a function throws, to who calls it."""\n    def __init__(self, error):\n        self.error = error\n\n\nclass Flown__(Exception):\n    """One of what a function made and gave to another, which is thrown where it\n    was made: no else on the way is of it."""\n    def __init__(self, error, of):\n        self.error, self.of = error, of\n\n\n# ---- what a for goes through ------------------------------------------------\n\n\nclass Iter__:\n    """An Iter<T>: each for begins it anew."""\n    __slots__ = ("make", "args")\n\n    def __init__(self, make, *args):\n        self.make, self.args = make, args\n\n    def __iter__(self):\n        return self.make(*self.args)\n\n    def __call__(self, put):\n        for x in self:\n            if put(x):\n                return\n\n\ndef thrown__(maker, make, *args):\n    """What a function that throws yields, for one who does not know of it."""\n    try:\n        yield from make(*args)\n    except Error__ as e:\n        raise Flown__(e.error, maker) from None\n\n\n# ---- what is C\'s: as much as there is here ----------------------------------\n\n\nc__errno = Box__(0)\n\n\ndef c____errno_location():\n    return c__errno\n\n\ndef tried__(call, *args):\n    """A call of the system\'s: -1 and why, when it does not."""\n    try:\n        return call(*args)\n    except OSError as error:\n        c__errno.v = error.errno\n        return -1\n\n\ndef form__(form, args):\n    """What printf makes of a form: of numbers, strings and characters."""\n    args = iter(args)\n\n    def one(m):\n        if m[1] == b"%":\n            return b"%"\n\n        x = next(args)\n        return (b"(null)" if x is None else x) if m[1] == b"s" else bytes([x]) if m[1] == b"c" else b"%x" % x if m[1] == b"x" else b"%d" % x\n\n    return re.sub(rb"%[lzh]*([%scdux])", one, form)\n\n\ndef c__dprintf(fd, form, *args):\n    return tried__(os.write, fd, form__(form, args))\n\n\ndef c__snprintf(to, count, form, *args):\n    text = form__(form, args)\n\n    if count:\n        kept = text[:count - 1] + b"\\0"\n        to.of[to.at:to.at + len(kept)] = kept\n\n    return len(text)\n\n\ndef c__exit(status):\n    ended__(status & 0xff)\n\n\ndef c__abort():\n    ended__(134)\n\n\ndef c__strlen(text):\n    return len(text)\n\n\ndef c__atoi(text):\n    return int(text)\n\n\ndef c__abs(x):\n    return abs(x)\n\n\ndef c__strerror(error):\n    return Item__(bytearray(os.strerror(error).encode() + b"\\0"), 0)\n\n\ndef c__memchr(p, byte, count):\n    at = p.of.find(byte, p.at, p.at + count) if p else -1\n    return Item__(p.of, at) if at >= 0 else None\n\n\ndef c__open(path, flags, *mode):\n    return tried__(os.open, path, flags, *mode)\n\n\ndef c__close(fd):\n    return tried__(lambda: os.close(fd) or 0)\n\n\ndef c__read(fd, to, count):\n    got = tried__(os.read, fd, count)\n\n    if got == -1:\n        return got\n\n    if got:\n        to.of[to.at:to.at + len(got)] = got\n\n    return len(got)\n\n\ndef c__write(fd, of, count):\n    return tried__(os.write, fd, bytes(of.of[of.at:of.at + count]) if count else b"")\n\n\n# ---- the program ------------------------------------------------------------\n\n\nclass Globals__:\n    pass\n\n\nG__ = Globals__()\n\n\ndef run__(main):\n    """The program: what it calls may be deep in one another."""\n    def run():\n        try:\n            ended__(main(Slice__([os.fsencode(arg) for arg in sys.argv], 0, len(sys.argv))) & 0xff)\n        except BaseException:\n            sys.excepthook(*sys.exc_info())\n            ended__(70)\n\n    sys.setrecursionlimit(1 << 20)\n    threading.stack_size(1 << 28)\n    thread = threading.Thread(target=run)\n    thread.start()\n    thread.join()\n')
G__.flagsAsked = Map__4()
G__.marks = b'<<= >>= .. -> <= >= == != << += -= *= /= %= &= |= ^='
G__.headers = b'if when for while until loop do step block throw break'
G__.assigns = b'= += -= *= /= %= <<= >>= &= |= ^='
G__.escapes = b'a\x07b\x08f\x0cn\nr\rt\tv\x0b\\\\\'\'""'


if __name__ == "__main__":
    run__(main__1)
