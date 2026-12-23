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


UNSET__ = object()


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
        return ()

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

    return ()


def taken__(a, zero, deep):
    swap__(a, zero, deep)
    return zero


def swapValues__(a, b):
    a.v, b.v = b.v, a.v
    return ()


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
    return ()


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

    return ()


def array__(a):
    return Slice__(a, 0, len(a))


def resize__(array, count, zero):
    more = count - len(array.a)
    array.a = array.a[:count]

    if more > 0:
        array.a.extend(bytes(more) if type(array.a) is bytearray else [zero] * more)

    return ()


def resizeThings__(array, count, make, copy):
    """What is there is another too: a slice may be of what there was."""
    array.a = [copy(x) for x in array.a[:count]]
    array.a.extend(make() for _ in range(count - len(array.a)))
    return ()


def bytesOf__(text):
    return Slice__(text, 0, len(text))


def text__(p):
    """A string of C's from where its first byte is."""
    return bytes(p.of[p.at:p.of.index(0, p.at)])


def as__(x, of):
    return x if type(x) is of else None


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


# main.sk:270
def main__1(args):
    status = 0
    if ((args.n > 2) and is__1(bytesOf__(args.a[args.o + (n__ if (n__ := 1) < args.n else outside__(n__, args.n))]), b'--style')):
        status
    if ((args.n > 2) and is__1(bytesOf__(args.a[args.o + (n__ if (n__ := 1) < args.n else outside__(n__, args.n))]), b'--check')):
        asked__3 = program__1(rest__1(args, 2))
        got__1 = value__1(asked__3)
        if got__1 is None:
            return 1
        return 0
    if ((args.n > 4) and is__1(bytesOf__(args.a[args.o + (n__ if (n__ := 1) < args.n else outside__(n__, args.n))]), b'--name')):
        asked__4 = program__1(rest__1(args, 1))
        got__2 = value__1(asked__4)
        if got__2 is None:
            return 1
        return 0
    for line in each__1(array__(G__.usage)):
        said__1(b'', line)
    return 2


# core.sk:177
def is__1(s, text):
    return same__1(s, bytesOf__(text))


# core.sk:157
def rest__1(s, off):
    return part__(s, off, (n__ if 0 <= (n__ := s.n - off) else over__()))


# main.sk:209
def program__1(args):
    knowTypes__1()
    o = Options__1(names=noNames__1())
    tried__832 = options__1(o, args)
    got__3 = value__1(tried__832)
    if got__3 is None:
        return Error__1(0, error__1(tried__832))
    asked__3 = raiseAll__1(o)
    got__4 = value__1(asked__3)
    if got__4 is None:
        e = error__1(asked__3)
        saidOf__1(b'shiton', e)
        return Error__1(0, e)
    for i in each__2(o.files):
        asked__6 = parsed__1(o, args.a[args.o + (n__ if (n__ := i) < args.n else outside__(n__, args.n))])
        got__5 = value__1(asked__6)
        if got__5 is None:
            e = error__1(asked__6)
            saidOf__1(args.a[args.o + (n__ if (n__ := i) < args.n else outside__(n__, args.n))], e)
            return Error__1(0, e)
    if (not o.given):
        add__1(o.names, text__1(G__.hostNames))
    asked__8 = checked__1(o.items, o.names, o.gc)
    got__6 = value__2(asked__8)
    if got__6 is None:
        e = error__2(asked__8)
        saidOf__1(b'shiton', e)
        return Error__1(0, e)
    p = got__6
    got__7 = o.to
    if got__7 is None:
        return Error__1(1, ())
    to_ = got__7
    asked__12 = unthrown__1(p)
    got__8 = value__1(asked__12)
    if got__8 is None:
        e = error__1(asked__12)
        saidOf__1(b'shiton', e)
        return Error__1(0, e)
    asked__14 = madeAs__1(p, orElse__1(o.name, text__2(b'program')), to_)
    got__9 = value__3(asked__14)
    if got__9 is None:
        e = error__3(asked__14)
        saidOf__1(b'shiton', e)
        return Error__1(0, e)
    made = got__9
    tried__833 = writeAs__1(to_, made)
    got__10 = value__1(tried__833)
    if got__10 is None:
        return Error__1(0, error__1(tried__833))
    return Error__1(1, ())


# core.sk:22
def value__1(e):
    u__11 = e
    got__12 = None
    if u__11.tag__ == 1:
        got__12 = u__11.v__
        u__11.set__(Error__1())
    return got__12


# core.sk:182
def each__1(s):
    for i in range(s.n):
        yield s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))]


# core.sk:65
def said__1(what, text):
    c__dprintf(2, b'%s%s\n', what, text)
    return ()


# core.sk:164
def same__1(a, b):
    if (a.n != b.n):
        return False
    for i in range(a.n):
        if (a.a[a.o + (n__ if (n__ := i) < a.n else outside__(n__, a.n))] != b.a[b.o + (n__ if (n__ := i) < b.n else outside__(n__, b.n))]):
            return False
    return True


# types.sk:122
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
    put__1(G__.plain, text__2(b'Unit'), nothing__1())
    put__1(G__.plain, text__2(b'Never'), basic__1(19))
    put__1(G__.plain, text__2(b'cstr'), basic__1(4))
    return ()


# names.sk:210
def noNames__1():
    n = NamesOfC__1()
    for unread__13 in range(8):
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
            asked__5 = readFile__1(args.a[args.o + (n__ if (n__ := i) < args.n else outside__(n__, args.n))])
            got__14 = value__4(asked__5)
            if got__14 is None:
                e = error__4(asked__5)
                saidOf__1(args.a[args.o + (n__ if (n__ := i) < args.n else outside__(n__, args.n))], e)
                return Error__1(0, e)
            of = got__14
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
    return Error__1(1, ())


# core.sk:26
def error__1(e):
    u__15 = e
    got__16 = (u__15.v__ if u__15.tag__ == 0 else None)
    if got__16 is None:
        return 0
    return got__16


class Error__1(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        return Error__1(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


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
            return Error__1(0, error__5(placeOf__1(to_, 0), b'what is made is a .go, .py, .o or, with a GC, .wasm, as its %', b'name ends'))
    if (o.gc and isRaised__1(bytesOf__(b'wasm'))):
        raise__1(text__2(own[5]))
    for flag in each__3(o.flags):
        for name in each__1(array__(own)):
            if is__2(flag, name):
                return Error__1(0, wrongFlag__1(flag, b'the compiler itself says it'))
        if (not isFlag__1(flag)):
            return Error__1(0, wrongFlag__1(flag, b'a flag is a name'))
        raise__1(flag)
    return Error__1(1, ())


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
    return ()


# vec.sk:113
def each__2(v):
    for i in range(size__3(v)):
        yield at__1(v, i).v


# main.sk:67
def parsed__1(o, path):
    while True:
        tried__827 = readFile__1(path)
        got__18 = value__4(tried__827)
        if got__18 is None:
            return Error__1(0, error__4(tried__827))
        gives__17 = got__18
        break
        break
    all_ = gives__17
    tried__828 = isBuilt__1(text__2(path), all__1(all_))
    got__19 = value__5(tried__828)
    if got__19 is None:
        return Error__1(0, error__6(tried__828))
    built = got__19
    if (not built):
        return Error__1(1, ())
    while True:
        made__829 = Parser__1()
        tried__830 = construct__1(made__829, text__2(path), all__1(all_))
        got__21 = value__1(tried__830)
        if got__21 is None:
            return Error__1(0, error__1(tried__830))
        gives__20 = taken__(made__829, Parser__1(), 0)
        break
        break
    p = gives__20
    while True:
        tried__831 = file__1(p)
        got__23 = value__6(tried__831)
        if got__23 is None:
            return Error__1(0, error__7(tried__831))
        gives__22 = got__23
        break
        break
    items = gives__22
    if built:
        append__3(o.items, all__3(items))
    return Error__1(1, ())


# gc.sk:42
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
    return ()


# program.sk:362
def checked__1(items, names, gc):
    p = Program__1(gc=gc, names=names)
    for item in each__4(items):
        u__24 = item.is_
        if ((u__24.v__ if u__24.tag__ == 0 else None) is not None):
            tried__999 = isNamed__1(item.at)
            got__25 = value__1(tried__999)
            if got__25 is None:
                return Error__2(0, error__1(tried__999))
        u__26 = item.is_
        if (struct_ := (u__26.v__ if u__26.tag__ == 1 else None)) is not None:
            for i in range(size__4(struct_.fields)):
                tried__1000 = isNamed__1(at__2(struct_.fields, i).name)
                got__27 = value__1(tried__1000)
                if got__27 is None:
                    return Error__2(0, error__1(tried__1000))
    for item in each__4(items):
        u__28 = item.is_
        if (enum_ := (u__28.v__ if u__28.tag__ == 2 else None)) is not None:
            tried__1001 = enumerated__1(p, enum_)
            got__29 = value__1(tried__1001)
            if got__29 is None:
                return Error__2(0, error__1(tried__1001))
        else:
            u__30 = item.is_
            if (not ((u__30.v__ if u__30.tag__ == 0 else None) is not None)):
                tried__1002 = named__2(p, item)
                got__31 = value__1(tried__1002)
                if got__31 is None:
                    return Error__2(0, error__1(tried__1002))
    if gc:
        for item in each__4(items):
            newIn__1(p, item)
    for item in each__4(items):
        u__32 = item.is_
        if (f := (u__32.v__ if u__32.tag__ == 0 else None)) is not None:
            tried__1003 = function__1(p, item.at, f)
            got__33 = value__1(tried__1003)
            if got__33 is None:
                return Error__2(0, error__1(tried__1003))
    tried__1004 = apart__1(p)
    got__34 = value__1(tried__1004)
    if got__34 is None:
        return Error__2(0, error__1(tried__1004))
    for unread__35, alias in each__5(p.aliases):
        letters = asLetters__1(alias.types)
        tried__1005 = aliased__1(p, alias, all__4(letters.types), alias.at)
        got__36 = value__7(tried__1005)
        if got__36 is None:
            return Error__2(0, error__8(tried__1005))
        got__36
    for unread__37, g in each__6(p.globals_):
        tried__1006 = knownGlobal__1(p, g)
        got__38 = value__7(tried__1006)
        if got__38 is None:
            return Error__2(0, error__8(tried__1006))
        got__38
    for unread__39, fns in each__7(p.functions):
        for f in each__8(fns.of):
            if (is__2(f.name, b'destroy') and (f.throws_ or (f.result is not nothing__1()))):
                return Error__2(0, error__9(f.at, array__([b'destroy gives nothing and throws nothing: nobody is ', b'there to take it'])))
            if ((not (size__5(f.letters) != 0)) and (not f.foreign)):
                instance__1(p, f, Letters__1(), None)
    for unread__40, record in each__9(p.records):
        if (not (size__5(record.types) != 0)):
            for i in range(size__6(record.fields)):
                field = at__3(record.fields, i)
                t__42 = p
                tried__1007 = typeOf__1(p, field, Letters__1())
                got__41 = value__7(tried__1007)
                if got__41 is None:
                    return Error__2(0, error__8(tried__1007))
                tried__1008 = sound__1(t__42, got__41, field.name)
                got__43 = value__1(tried__1008)
                if got__43 is None:
                    return Error__2(0, error__1(tried__1008))
    tried__1009 = checkAll__1(p)
    got__44 = value__1(tried__1009)
    if got__44 is None:
        return Error__2(0, error__1(tried__1009))
    return Error__2(1, p)


# core.sk:22
def value__2(e):
    u__45 = e
    got__46 = None
    if u__45.tag__ == 1:
        got__46 = u__45.v__
        u__45.set__(Error__2())
    return got__46


# core.sk:26
def error__2(e):
    u__47 = e
    got__48 = (u__47.v__ if u__47.tag__ == 0 else None)
    if got__48 is None:
        return 0
    return got__48


# errors.sk:72
def unthrown__1(p):
    e = Errors__1(p=p)
    tried__328 = fly__1(e)
    got__49 = value__1(tried__328)
    if got__49 is None:
        return Error__1(0, error__1(tried__328))
    i = 0
    while (i < size__7(p.all_)):
        while (i < size__7(p.all_)):
            tried__329 = function__2(e, at__4(p.all_, i).v)
            got__50 = value__1(tried__329)
            if got__50 is None:
                return Error__1(0, error__1(tried__329))
            i = (n__ if (n__ := i + 1) <= 4294967295 else over__())
        tried__330 = checkAll__1(p)
        got__51 = value__1(tried__330)
        if got__51 is None:
            return Error__1(0, error__1(tried__330))
    return Error__1(1, ())


# gc.sk:48
def text__2(of):
    return text__1(bytesOf__(of))


# source.sk:191
def orElse__1(x, other):
    got__52 = x
    if got__52 is None:
        return other
    return got__52


# main.sk:256
def madeAs__1(p, name, to_):
    if isRaised__1(bytesOf__(b'go')):
        return asGo__1(p, name)
    if isRaised__1(bytesOf__(b'python')):
        return asPython__1(p, name)
    return Error__3(0, error__10(placeOf__1(to_, 0), b'this compiler has no such output'))


# core.sk:22
def value__3(e):
    u__53 = e
    got__54 = None
    if u__53.tag__ == 1:
        got__54 = u__53.v__
        u__53.set__(Error__3())
    return got__54


# core.sk:26
def error__3(e):
    u__55 = e
    got__56 = (u__55.v__ if u__55.tag__ == 0 else None)
    if got__56 is None:
        return 0
    return got__56


# main.sk:199
def writeAs__1(path, of):
    b = Vec__5()
    append__5(b, path)
    asked__4 = writeFile__1(string__1(b), all__2(of))
    got__57 = value__1(asked__4)
    if got__57 is None:
        e = error__1(asked__4)
        saidOf__1(string__1(b), e)
        return Error__1(0, e)
    return Error__1(1, ())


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


# types.sk:149
def named__1(kind, name):
    t = Type__1(kind=kind, name=name)
    return theOne__1(t)


# vec.sk:67
def pushBack__1(v, item):
    if (v.count == room__1(v)):
        grow__1(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__58 := array__(v.items.a)).a[s__58.o + (n__ if (n__ := v.count) < s__58.n else outside__(n__, s__58.n))] = item
    v.count = ((v.count + 1) & 4294967295)
    return ()


# core.sk:157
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
    got__59 = x
    if got__59 is None:
        return other
    return got__59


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


# types.sk:83
def theOne__1(made):
    if (t := get__1(G__.formed, Form__1(made))) is not None:
        return t
    made.id_ = size__8(G__.formed)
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
    return ()


# types.sk:114
def int__1(which):
    return at__5(G__.ints, which).v


# types.sk:116
def boolean__1():
    return basic__1(2)


# types.sk:115
def nothing__1():
    return basic__1(3)


# types.sk:113
def basic__1(kind):
    return at__5(G__.basics, kind).v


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
    return at__6(v, (n__ if 0 <= (n__ := v.count - 1) else over__()))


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
    (s__60 := array__(v.items.a)).a[s__60.o + (n__ if (n__ := v.count) < s__60.n else outside__(n__, s__60.n))] = item
    v.count = ((v.count + 1) & 4294967295)
    return ()


# main.sk:39
def readFile__1(path):
    tried__823 = openFile__1(path, 524288, 0)
    got__61 = value__8(tried__823)
    if got__61 is None:
        return Error__4(0, error__11(tried__823))
    fd = got__61
    def make__62():
        c__close(fd)
        return ()
    unread__63 = Defer__1(make__62)
    try:
        while True:
            tried__824 = readAll__1(fd)
            got__65 = value__4(tried__824)
            if got__65 is None:
                return Error__4(0, error__4(tried__824))
            gives__64 = got__65
            break
            break
        all_ = gives__64
        return Error__4(1, taken__(all_, Vec__5(), 0))
    finally:
        end__1(unread__63)


# core.sk:22
def value__4(e):
    u__66 = e
    got__67 = None
    if u__66.tag__ == 1:
        got__67 = u__66.v__
        u__66.set__(Error__4())
    return got__67


# core.sk:26
def error__4(e):
    u__68 = e
    got__69 = (u__68.v__ if u__68.tag__ == 0 else None)
    if got__69 is None:
        return 0
    return got__69


# vec.sk:18
def all__1(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:67
def pushBack__3(v, item):
    if (v.count == room__3(v)):
        grow__3(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__70 := array__(v.items.a)).a[s__70.o + (n__ if (n__ := v.count) < s__70.n else outside__(n__, s__70.n))] = item
    v.count = ((v.count + 1) & 4294967295)
    return ()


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
    return size__9(m.entries)


# source.sk:254
def knowAll__1():
    know__1(b'fn extern struct union enum type const var new if when else for in', 0)
    know__1(b'while until loop do step block break return tail throw throws yield', 0)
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
    return ()


# flags.sk:13
def raise__1(flag):
    put__4(G__.flagsUp, flag, True)
    return ()


# gc.sk:49
def all__2(t):
    return all__5(t.bytes_)


# numbers.sk:239
def ends__1(s, with_):
    return ((s.n >= with_.n) and same__1(rest__2(s, (n__ if 0 <= (n__ := s.n - with_.n) else over__())), with_))


# source.sk:79
def placeOf__1(path, line):
    return Token__1(text=text__2(b''), path=path, line=line, column=1)


# source.sk:58
def error__5(at, what, more):
    return error__12(at, what, bytesOf__(more))


# flags.sk:14
def isRaised__1(flag):
    return has__1(G__.flagsUp, flag)


# vec.sk:113
def each__3(v):
    for i in range(size__5(v)):
        yield at__7(v, i).v


# gc.sk:50
def is__2(t, of):
    return is__1(all__2(t), of)


# main.sk:164
def wrongFlag__1(flag, what):
    return error__10(placeOf__1(filled__1(b'--flag %', all__2(flag)), 0), what)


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
    return ()


# text.sk:36
def append__2(b, text):
    append__4(b, bytesOf__(text))
    return ()


# text.sk:73
def words__1(e):
    got__71 = c__strerror(e)
    if got__71 is None:
        fatal__1(b'sk: an error of no words')
    text = got__71
    return text__(text)


# vec.sk:7
def size__2(v):
    return v.count


# vec.sk:7
def size__3(v):
    return v.count


# vec.sk:109
def at__1(v, i):
    return item__(all__6(v), i)


# flags.sk:18
def isBuilt__1(path, of):
    line = upTo__1(of, 10)
    count = bytesOf__(G__.building).n
    if (not begins__1(line, bytesOf__(G__.building))):
        return Error__5(1, True)
    asks = Vec__5()
    for unread__72 in range(count):
        pushBack__4(asks, 32)
    append__4(asks, rest__2(line, count))
    l = lexer__1(path, while___1(all__1(asks), unnamed__1))
    l.line = 1
    if ((size__2(asks) == count) or (at__8(asks, count).v != 32)):
        return Error__5(0, wrongAt__1(l, (n__ if (n__ := count + 1) <= 4294967295 else over__()), b'a flag is needed here, after a space'))
    tried__527 = read__1(l, all__1(asks))
    got__73 = value__1(tried__527)
    if got__73 is None:
        return Error__5(0, error__1(tried__527))
    put__5(l, 11, (n__ if (n__ := line.n + 1) <= 4294967295 else over__()))
    p = made__(construct__2, Parser__1(), l)
    tried__528 = expression__1(p)
    got__74 = value__9(tried__528)
    if got__74 is None:
        return Error__5(0, error__13(tried__528))
    e = got__74
    tried__529 = ends__2(p)
    got__75 = value__1(tried__529)
    if got__75 is None:
        return Error__5(0, error__1(tried__529))
    return isOf__1(e)


# core.sk:22
def value__5(e):
    u__76 = e
    got__77 = None
    if u__76.tag__ == 1:
        got__77 = u__76.v__
        u__76.set__(Error__5())
    return got__77


# core.sk:26
def error__6(e):
    u__78 = e
    got__79 = (u__78.v__ if u__78.tag__ == 0 else None)
    if got__79 is None:
        return 0
    return got__79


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


# parse.sk:80
def construct__1(p, path, of):
    t__81 = p
    tried__25 = lex__1(path, of)
    got__80 = value__10(tried__25)
    if got__80 is None:
        return Error__1(0, error__14(tried__25))
    takeOver__1(t__81, got__80)
    for x in each__11(p.comments):
        if (x.token.line > 1):
            if begins__1(all__2(x.token.text), bytesOf__(G__.building)):
                return Error__1(0, error__5(x.token, b'% is what a file begins with', G__.building))
    return Error__1(1, ())


# parse.sk:1192
def file__1(p):
    items = Vec__4()
    while (now__1(p).kind != 11):
        t__83 = items
        tried__961 = item__1(p)
        got__82 = value__11(tried__961)
        if got__82 is None:
            return Error__6(0, error__15(tried__961))
        pushBack__5(t__83, got__82)
    return Error__6(1, taken__(items, Vec__4(), 0))


# core.sk:22
def value__6(e):
    u__84 = e
    got__85 = None
    if u__84.tag__ == 1:
        got__85 = u__84.v__
        u__84.set__(Error__6())
    return got__85


# core.sk:26
def error__7(e):
    u__86 = e
    got__87 = (u__86.v__ if u__86.tag__ == 0 else None)
    if got__87 is None:
        return 0
    return got__87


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
    return ()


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
    return ()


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
    of = at__6(n.of, group)
    if (was := get__2(of, name)) is not None:
        if ((not same__1(said__2(was), said__2(e))) and (group != 7)):
            put__4(n.twice, text__1(name), True)
    put__6(of, text__1(name), e)
    return ()


class Program__1(Thing__):
    __slots__ = ('gc', 'names', 'records', 'aliases', 'globals_', 'functions', 'news', 'fielded', 'shorts', 'owners', 'ending', 'zeros', 'calls', 'makes', 'keeps', 'known', 'behind', 'within', 'heap', 'values', 'refs', 'closures', 'closed', 'all_', 'late', 'checked', 'count',)
    things__ = {'records': 0, 'aliases': 0, 'globals_': 0, 'functions': 0, 'news': 0, 'fielded': 0, 'shorts': 0, 'owners': 0, 'ending': 0, 'zeros': 0, 'calls': 0, 'makes': 0, 'keeps': 0, 'known': 0, 'behind': 0, 'within': 0, 'heap': 0, 'values': 0, 'refs': 0, 'closures': 0, 'closed': 0, 'all_': 0, 'late': 0}

    def __init__(self, gc=False, names=None, records=None, aliases=None, globals_=None, functions=None, news=None, fielded=None, shorts=None, owners=None, ending=None, zeros=None, calls=None, makes=None, keeps=None, known=None, behind=None, within=None, heap=None, values=None, refs=None, closures=None, closed=None, all_=None, late=None, checked=0, count=0):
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
        self.makes = Map__12() if makes is None else makes
        self.keeps = Map__13() if keeps is None else keeps
        self.known = Map__10() if known is None else known
        self.behind = Map__10() if behind is None else behind
        self.within = Vec__1() if within is None else within
        self.heap = Map__14() if heap is None else heap
        self.values = Map__14() if values is None else values
        self.refs = Map__14() if refs is None else refs
        self.closures = Map__14() if closures is None else closures
        self.closed = Vec__12() if closed is None else closed
        self.all_ = Vec__13() if all_ is None else all_
        self.late = Vec__14() if late is None else late
        self.checked = checked
        self.count = count

    def copy__(self):
        return Program__1(self.gc, self.names, self.records.copy__(), self.aliases.copy__(), self.globals_.copy__(), self.functions.copy__(), self.news.copy__(), self.fielded.copy__(), self.shorts.copy__(), self.owners.copy__(), self.ending.copy__(), self.zeros.copy__(), self.calls.copy__(), self.makes.copy__(), self.keeps.copy__(), self.known.copy__(), self.behind.copy__(), self.within.copy__(), self.heap.copy__(), self.values.copy__(), self.refs.copy__(), self.closures.copy__(), self.closed.copy__(), self.all_.copy__(), self.late.copy__(), self.checked, self.count)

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
        self.makes.set__(x.makes)
        self.keeps.set__(x.keeps)
        self.known.set__(x.known)
        self.behind.set__(x.behind)
        self.within.set__(x.within)
        self.heap.set__(x.heap)
        self.values.set__(x.values)
        self.refs.set__(x.refs)
        self.closures.set__(x.closures)
        self.closed.set__(x.closed)
        self.all_.set__(x.all_)
        self.late.set__(x.late)
        self.checked = x.checked
        self.count = x.count


# vec.sk:113
def each__4(v):
    for i in range(size__10(v)):
        yield at__9(v, i).copy__()


class ItemIs__1(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = None if v__ is UNSET__ else v__

    def copy__(self):
        return ItemIs__1(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


class Item__1(Thing__):
    __slots__ = ('at', 'first', 'is_',)
    things__ = {'is_': 0}

    def __init__(self, at=None, first=None, is_=None):
        self.at = at
        self.first = first
        self.is_ = ItemIs__1() if is_ is None else is_

    def copy__(self):
        return Item__1(self.at, self.first, self.is_.copy__())

    def set__(self, x):
        self.at = x.at
        self.first = x.first
        self.is_.set__(x.is_)


# program.sk:515
def isNamed__1(at):
    if is__2(at.text, b'_'):
        return Error__1(0, error__10(at, b'_ is a local or a parameter nobody reads: it names nothing here'))
    return Error__1(1, ())


class Error__2(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        return Error__2(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


class Struct__1(Thing__):
    __slots__ = ('types', 'fields', 'foreign', 'isUnion',)
    things__ = {'types': 0, 'fields': 0}

    def __init__(self, types=None, fields=None, foreign=False, isUnion=False):
        self.types = Vec__2() if types is None else types
        self.fields = Vec__15() if fields is None else fields
        self.foreign = foreign
        self.isUnion = isUnion

    def copy__(self):
        return Struct__1(self.types.copy__(), self.fields.copy__(), self.foreign, self.isUnion)

    def set__(self, x):
        self.types.set__(x.types)
        self.fields.set__(x.fields)
        self.foreign = x.foreign
        self.isUnion = x.isUnion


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


# vec.sk:110
def at__2(v, i):
    return (s__88 := all__7(v)).a[s__88.o + (n__ if (n__ := i) < s__88.n else outside__(n__, s__88.n))]


# program.sk:651
def enumerated__1(p, of):
    after = num__1(0)
    for i in range(size__11(of.members)):
        member = at__10(of.members, i)
        tried__1013 = free__1(p, member.name)
        got__89 = value__1(tried__1013)
        if got__89 is None:
            return Error__1(0, error__1(tried__1013))
        if (value := copy__1(member.value)) is not None:
            tried__1014 = value__12(nobody__1(p), value)
            got__90 = value__13(tried__1014)
            if got__90 is None:
                return Error__1(0, error__16(tried__1014))
            got = got__90
            while True:
                if (n := copy__2(got.known)) is not None:
                    if isNumeric__1(got.t):
                        gives__91 = n.copy__()
                        break
                return Error__1(0, error__10(value.at, b'a member of an enum is a number the compiler knows'))
                break
            after.set__(gives__91)
        g = Global___1(name=member.name.text, at=member.name, fixed=True, t=basic__1(14), value=constant__1(after.copy__(), basic__1(14), member.name))
        put__7(p.globals_, g.name, g)
        after.set__(orElse__3(plus__1(after.copy__(), num__1(1)), num__1(0)))
    return Error__1(1, ())


# program.sk:558
def named__2(p, item):
    at = item.at
    tried__533 = free__1(p, at)
    got__92 = value__1(tried__533)
    if got__92 is None:
        return Error__1(0, error__1(tried__533))
    u__93 = item.is_
    if (of := (u__93.v__ if u__93.tag__ == 1 else None)) is not None:
        if of.foreign:
            tried__534 = isMade__1(p, at, of)
            got__94 = value__1(tried__534)
            if got__94 is None:
                return Error__1(0, error__1(tried__534))
        record = Record__1(name=at.text, at=at, foreign=of.foreign, isUnion=of.isUnion)
        append__7(record.types, all__8(of.types))
        for i in range(size__4(of.fields)):
            field = at__2(of.fields, i)
            pushBack__6(record.fields, Column__1(field.name, field.of.copy__(), None))
        put__8(p.records, at.text, record)
    u__95 = item.is_
    if (of := (u__95.v__ if u__95.tag__ == 3 else None)) is not None:
        types = Vec__2()
        append__7(types, all__8(of.types))
        put__9(p.aliases, at.text, Aliased__1(name=at.text, at=at, types=taken__(types, Vec__2(), 0), of=of.of.copy__(), open_=False))
    u__96 = item.is_
    if (of := (u__96.v__ if u__96.tag__ == 4 else None)) is not None:
        g = Global___1(name=at.text, at=at, fixed=of.constant, said=copy__3(of.of), given=copy__1(of.value))
        put__7(p.globals_, at.text, g)
    return Error__1(1, ())


# program.sk:621
def newIn__1(p, item):
    def make__97(s, e):
        if (of := e) is not None:
            u__98 = of.is_
            if (new_ := (u__98.v__ if u__98.tag__ == 11 else None)) is not None:
                newOf__1(p, new_.of)
        return 0
    look = make__97
    u__99 = item.is_
    if (f := (u__99.v__ if u__99.tag__ == 0 else None)) is not None:
        if (body := f.body) is not None:
            walk__1(body, look)
    u__100 = item.is_
    if (g := (u__100.v__ if u__100.tag__ == 4 else None)) is not None:
        if (value := copy__1(g.value)) is not None:
            walk__2(value, look)
    return ()


# program.sk:791
def function__1(p, at, of):
    name = at.text
    if (isThere__1(p, name) or isOfLanguage__1(name)):
        return Error__1(0, error__17(at, b'% is there already', name))
    head = of.head
    letters = asLetters__1(of.types)
    auto = Vec__2()
    append__7(auto, all__8(of.types))
    f = Fn__1(name=name, at=at, of=of, result=nothing__1(), throws_=head.throws_, foreign=of.foreign)
    for param in each__12(head.params):
        pushBack__7(f.names, param.name)
        if (shape := copy__3(param.of)) is not None:
            t__102 = f.params
            tried__346 = typeOf__2(p, shape, letters, auto)
            got__101 = value__7(tried__346)
            if got__101 is None:
                return Error__1(0, error__8(tried__346))
            pushBack__1(t__102, got__101)
    if (shape := copy__3(head.result)) is not None:
        tried__347 = typeOf__2(p, shape, letters, auto)
        got__103 = value__7(tried__347)
        if got__103 is None:
            return Error__1(0, error__8(tried__347))
        f.result = got__103
    append__7(f.letters, all__8(auto))
    while True:
        if (body := of.body) is not None:
            gives__104 = yielding__1(body)
            break
        else:
            gives__104 = None
            break
        break
    gives = gives__104
    f.yields = (gives is not None)
    if f.foreign:
        tried__348 = isMade__2(p, f)
        got__105 = value__1(tried__348)
        if got__105 is None:
            return Error__1(0, error__1(tried__348))
    if (yields := gives) is not None:
        if ((f.result is nothing__1()) or (f.result is basic__1(19))):
            return Error__1(0, error__18(yields, b'% says what it yields: fn %(...) -> T', array__([name, name])))
        if ((of.said.exported is not None) or is__2(name, b'destroy')):
            return Error__1(0, error__17(yields, b'% is called, and is in no for: it yields nothing', name))
    if is__2(name, b'construct'):
        while True:
            if (size__12(f.params) != 0):
                if (at__5(f.params, 0).v.kind == 7):
                    to_ = at__5(f.params, 0).v
                    gives__106 = (((to_.changes and isRecord__1(to__1(to_))) and (f.result is nothing__1())) and (gives is None))
                    break
            gives__106 = False
            break
            break
        right = gives__106
        if (not right):
            return Error__1(0, error__9(at, array__([b'construct makes what is behind its first parameter: fn ', b'construct(x: *mut T, ...), and gives nothing'])))
    for each in each__13(f.names):
        if (param := each) is not None:
            if shadows__1(p, param):
                return Error__1(0, error__17(param, b"% is a global's name", param.text))
    all_ = orElse__4(get__3(p.functions, name), Fns__1())
    for other in each__8(all_.of):
        if (takesAll__1(p, f, other) and takesAll__1(p, other, f)):
            return Error__1(0, error__18(at, b'% is there already, at %:%', array__([said__3(f), other.at.path, said__4(num__2(other.at.line))])))
    pushBack__8(all_.of, f)
    put__10(p.functions, name, all_)
    return Error__1(1, ())


# program.sk:924
def apart__1(p):
    for name, record in each__9(p.records):
        for i in range(size__6(record.fields)):
            part = at__3(record.fields, i).name
            fns = orElse__4(get__3(p.functions, part.text), Fns__1())
            for f in each__8(fns.of):
                if (size__12(f.params) != 0):
                    to_ = behind__1(at__5(f.params, 0).v)
                    if (isRecord__1(to_) and same__2(to_.name, name)):
                        return Error__1(0, error__18(f.at, b'% is a field of %: x.% would be two things', array__([part.text, name, part.text])))
    return Error__1(1, ())


# map.sk:138
def each__5(m):
    for i in range(size__13(m)):
        yield (at__11(m.entries, i).key, at__11(m.entries, i).value)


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


# program.sk:679
def asLetters__1(types):
    l = Letters__1()
    for name in each__3(types):
        put__11(l, name, named__1(13, name))
    return l


class Letters__1(Thing__):
    __slots__ = ('names', 'types',)
    things__ = {'names': 0, 'types': 0}

    def __init__(self, names=None, types=None):
        self.names = Vec__2() if names is None else names
        self.types = Vec__16() if types is None else types

    def copy__(self):
        return Letters__1(self.names.copy__(), self.types.copy__())

    def set__(self, x):
        self.names.set__(x.names)
        self.types.set__(x.types)


# vec.sk:18
def all__4(v):
    return part__(array__(v.items.a), 0, v.count)


# program.sk:1165
def aliased__1(p, of, args, at):
    l = Letters__1()
    for i in range(args.n):
        put__11(l, at__12(of.types, i).v, args.a[args.o + (n__ if (n__ := i) < args.n else outside__(n__, args.n))])
    if of.open_:
        return Error__7(0, error__17(at, b'% is of itself', of.name))
    of.open_ = True
    tried__1015 = typeOf__3(p, of.of, l)
    got__107 = value__7(tried__1015)
    if got__107 is None:
        return Error__7(0, error__8(tried__1015))
    t = got__107
    of.open_ = False
    return Error__7(1, t)


# core.sk:22
def value__7(e):
    u__108 = e
    got__109 = None
    if u__108.tag__ == 1:
        got__109 = u__108.v__
        u__108.set__(Error__7())
    return got__109


# core.sk:26
def error__8(e):
    u__110 = e
    got__111 = (u__110.v__ if u__110.tag__ == 0 else None)
    if got__111 is None:
        return 0
    return got__111


# map.sk:138
def each__6(m):
    for i in range(size__14(m)):
        yield (at__13(m.entries, i).key, at__13(m.entries, i).value)


# program.sk:1702
def knownGlobal__1(p, g):
    if (t := g.t) is not None:
        if ((g.value is not None) or (not (g.given is not None))):
            return Error__7(1, t)
    if g.open_:
        return Error__7(0, error__17(g.at, b'% is given a value that is of itself', g.name))
    g.open_ = True
    checker = nobody__1(p)
    if (shape := copy__3(g.said)) is not None:
        tried__1053 = typeOf__3(p, shape, Letters__1())
        got__112 = value__7(tried__1053)
        if got__112 is None:
            return Error__7(0, error__8(tried__1053))
        g.t = got__112
    if (value := copy__1(g.given)) is not None:
        tried__1054 = value__14(checker, value, g.t)
        got__113 = value__13(tried__1054)
        if got__113 is None:
            return Error__7(0, error__16(tried__1054))
        got = got__113
        t = orElse__5(g.t, got.t)
        tried__1055 = given__1(checker, got, t, value.at)
        got__114 = value__13(tried__1055)
        if got__114 is None:
            return Error__7(0, error__16(tried__1055))
        v = got__114
        g.value = v
        g.t = t
        if (not isConstant__1(v)):
            return Error__7(0, error__10(value.at, b"a global's value is one the compiler knows"))
    elif g.fixed:
        return Error__7(0, error__10(g.at, b'a const is given its value'))
    t = orElse__5(g.t, nothing__1())
    if (((t.kind == 15) or (t.kind == 16)) or (t.kind == 17)):
        return Error__7(0, error__18(g.at, b'% is given its type: %: T = ...', array__([g.name, g.name])))
    tried__1056 = isShort__1(p, t)
    got__115 = value__5(tried__1056)
    if got__115 is None:
        return Error__7(0, error__6(tried__1056))
    if ((got__115 and (t.kind != 4)) and (not g.fixed)):
        t__117 = g.at
        tried__1057 = why__1(p, t)
        got__116 = value__3(tried__1057)
        if got__116 is None:
            return Error__7(0, error__3(tried__1057))
        return Error__7(0, error__17(t__117, b'a global keeps no pointer: %', got__116))
    if (not (g.given is not None)):
        tried__1058 = zeroed__1(p, t, g.at, filled__1(b'% is given no value', all__2(g.name)))
        got__118 = value__1(tried__1058)
        if got__118 is None:
            return Error__7(0, error__1(tried__1058))
    tried__1059 = sound__1(p, t, g.at)
    got__119 = value__1(tried__1059)
    if got__119 is None:
        return Error__7(0, error__1(tried__1059))
    g.open_ = False
    return Error__7(1, t)


# map.sk:138
def each__7(m):
    for i in range(size__15(m)):
        yield (at__14(m.entries, i).key, at__14(m.entries, i).value)


class Fns__1(Thing__):
    __slots__ = ('of',)
    things__ = {'of': 0}

    def __init__(self, of=None):
        self.of = Vec__17() if of is None else of

    def copy__(self):
        return Fns__1(self.of.copy__())

    def set__(self, x):
        self.of.set__(x.of)


# vec.sk:113
def each__8(v):
    for i in range(size__16(v)):
        yield at__15(v, i).v


class Fn__1(Thing__):
    __slots__ = ('name', 'at', 'names', 'of', 'letters', 'params', 'result', 'throws_', 'yields', 'fields', 'foreign', 'instances',)
    things__ = {'names': 0, 'letters': 0, 'params': 0, 'instances': 0}

    def __init__(self, name=None, at=None, names=None, of=None, letters=None, params=None, result=None, throws_=False, yields=False, fields=False, foreign=False, instances=None):
        self.name = name
        self.at = at
        self.names = Vec__18() if names is None else names
        self.of = of
        self.letters = Vec__2() if letters is None else letters
        self.params = Vec__1() if params is None else params
        self.result = result
        self.throws_ = throws_
        self.yields = yields
        self.fields = fields
        self.foreign = foreign
        self.instances = Vec__13() if instances is None else instances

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
def error__9(at, what):
    return error__19(at, what, text__2(b''))


# vec.sk:7
def size__5(v):
    return v.count


# program.sk:941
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
    for i in range(size__17(m)):
        yield (at__16(m.entries, i).key, at__16(m.entries, i).value)


class Record__1(Thing__):
    __slots__ = ('name', 'at', 'types', 'fields', 'foreign', 'isUnion', 'layout',)
    things__ = {'types': 0, 'fields': 0}

    def __init__(self, name=None, at=None, types=None, fields=None, foreign=False, isUnion=False, layout=None):
        self.name = name
        self.at = at
        self.types = Vec__2() if types is None else types
        self.fields = Vec__19() if fields is None else fields
        self.foreign = foreign
        self.isUnion = isUnion
        self.layout = layout

    def copy__(self):
        return Record__1(self.name, self.at, self.types.copy__(), self.fields.copy__(), self.foreign, self.isUnion, self.layout)

    def set__(self, x):
        self.name = x.name
        self.at = x.at
        self.types.set__(x.types)
        self.fields.set__(x.fields)
        self.foreign = x.foreign
        self.isUnion = x.isUnion
        self.layout = x.layout


# vec.sk:7
def size__6(v):
    return v.count


# vec.sk:110
def at__3(v, i):
    return (s__120 := all__9(v)).a[s__120.o + (n__ if (n__ := i) < s__120.n else outside__(n__, s__120.n))]


# program.sk:1001
def typeOf__1(p, field, letters):
    if (t := field.of) is not None:
        return Error__7(1, t)
    got__121 = copy__3(field.said)
    if got__121 is None:
        fatal__1(b'shiton: a field of no type')
    shape = got__121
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


# program.sk:1514
def sound__1(p, t, at):
    tried__1038 = sound__2(p, t, at, False)
    got__122 = value__1(tried__1038)
    if got__122 is None:
        return Error__1(0, error__1(tried__1038))
    return Error__1(1, ())


# program.sk:424
def checkAll__1(p):
    while (p.checked < size__7(p.all_)):
        instance = at__4(p.all_, p.checked).v
        asked__3 = run__1(p, instance)
        got__123 = value__1(asked__3)
        if got__123 is None:
            return Error__1(0, blamed__1(instance))
        p.checked = (n__ if (n__ := p.checked + 1) <= 4294967295 else over__())
    tried__1010 = lately__1(p)
    got__124 = value__1(tried__1010)
    if got__124 is None:
        return Error__1(0, error__1(tried__1010))
    for t, at in each__16(p.values):
        if has__3(p.heap, t):
            return Error__1(0, error__20(at, array__([b'a % is made by new, and a ref may be of it: there is no ', b'value of it, only a *%']), array__([said__5(t), said__5(t)])))
    for t, at in each__16(p.refs):
        if (not has__3(p.heap, t)):
            return Error__1(0, error__17(at, b'a ref is of what new makes, and nothing makes a % so', said__5(t)))
    return Error__1(1, ())


class Errors__1(Thing__):
    __slots__ = ('p', 'asked', 'within', 'flying', 'flown', 'thrown', 'made', 'count',)
    things__ = {'asked': 0, 'within': 0, 'flying': 0, 'flown': 0, 'made': 0}

    def __init__(self, p=None, asked=None, within=None, flying=None, flown=None, thrown=None, made=None, count=0):
        self.p = p
        self.asked = Map__15() if asked is None else asked
        self.within = Vec__20() if within is None else within
        self.flying = Map__10() if flying is None else flying
        self.flown = Map__10() if flown is None else flown
        self.thrown = thrown
        self.made = Map__16() if made is None else made
        self.count = count

    def copy__(self):
        return Errors__1(self.p, self.asked.copy__(), self.within.copy__(), self.flying.copy__(), self.flown.copy__(), self.thrown, self.made.copy__(), self.count)

    def set__(self, x):
        self.p = x.p
        self.asked.set__(x.asked)
        self.within.set__(x.within)
        self.flying.set__(x.flying)
        self.flown.set__(x.flown)
        self.thrown = x.thrown
        self.made.set__(x.made)
        self.count = x.count


# errors.sk:89
def fly__1(e):
    more = True
    while more:
        more = False
        known_ = Map__10()
        swap__(e.flown, known_, 0)
        for x in each__17(e.p.closed):
            t = typeOf__4(x)
            t__125 = (not has__4(e.flying, t))
            if t__125:
                tried__331 = isFlying__1(e, x.here)
                got__126 = value__5(tried__331)
                if got__126 is None:
                    return Error__1(0, error__6(tried__331))
                t__125 = got__126
            if t__125:
                put__12(e.flying, t, True)
                more = True
    return Error__1(1, ())


# vec.sk:7
def size__7(v):
    return v.count


# vec.sk:110
def at__4(v, i):
    return item__(all__10(v), i)


# errors.sk:178
def function__2(e, x):
    f = x.fn_
    if (f.foreign or has__5(e.made, x.id_)):
        return Error__1(1, ())
    put__13(e.made, x.id_, True)
    w = Thrower__1(throws_=f.throws_, says=x.result, gives=x.result)
    if f.yields:
        w.says = nothing__1()
        w.gives = nothing__1()
        if f.throws_:
            why = local__1(e, b'why', pointer__1(int__1(2), True), f.at)
            w.why = why
            pushBack__1(x.params, why.t)
            pushBack__10(x.vars_, why)
            x.why = why
    elif f.throws_:
        w.gives = errorOf__1(x.result)
        x.result = w.gives
    tried__345 = under__1(e, w, x.body, x.leaves, f.at)
    got__127 = value__1(tried__345)
    if got__127 is None:
        return Error__1(0, error__1(tried__345))
    return Error__1(1, ())


# go.sk:1586
def asGo__1(p, name):
    g = Go__1(p=p)
    words__2(g.words, all__11(array__(G__.goWords)))
    for line in split__1(G__.goRuntime, 10):
        if (of := after__1(line, b'func c__')) is not None:
            put__4(g.cs, text__1(upTo__1(of, 40)), True)
    say__1(g, b'// ---- % ----', name)
    say__2(g, b'')
    t__130 = g
    t__129 = g
    tried__806 = wayIn__1(p, name)
    got__128 = value__15(tried__806)
    if got__128 is None:
        return Error__3(0, error__21(tried__806))
    say__1(t__130, b'func main() { run__(%) }', function__3(t__129, got__128))
    i = 0
    while (i < size__18(g.todo)):
        of = at__17(g.todo, i).copy__()
        say__2(g, b'')
        if (x := of.of) is not None:
            tried__807 = body__1(g, x, of.name)
            got__131 = value__1(tried__807)
            if got__131 is None:
                return Error__3(0, error__1(tried__807))
        elif (t := of.struct_) is not None:
            tried__808 = structOf__1(g, t, of.name)
            got__132 = value__1(tried__808)
            if got__132 is None:
                return Error__3(0, error__1(tried__808))
        elif (t := of.end) is not None:
            tried__809 = endOf__1(g, t, of.name)
            got__133 = value__1(tried__809)
            if got__133 is None:
                return Error__3(0, error__1(tried__809))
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
    return Error__3(1, text__1(all__1(b)))


# python.sk:1731
def asPython__1(p, name):
    y = Py__1(p=p, frame=PyFrame__1())
    words__2(y.words, all__11(array__(G__.pyWords)))
    for line in split__1(G__.pyRuntime, 10):
        if (of := after__1(line, b'def c__')) is not None:
            put__4(y.cs, text__1(upTo__1(of, 40)), True)
    b = Vec__5()
    append__4(b, G__.pyRuntime)
    part__1(b, array__([filled__2(b'# ---- % ----', array__([name]))]))
    t__135 = y
    tried__1080 = wayIn__1(p, name)
    got__134 = value__15(tried__1080)
    if got__134 is None:
        return Error__3(0, error__21(tried__1080))
    main_ = function__4(t__135, got__134)
    i = 0
    while (i < size__19(y.todo)):
        of = at__18(y.todo, i).copy__()
        clear__1(y.lines)
        if (x := of.of) is not None:
            tried__1081 = body__2(y, x, of.name)
            got__136 = value__1(tried__1081)
            if got__136 is None:
                return Error__3(0, error__1(tried__1081))
        elif (t := of.class_) is not None:
            tried__1082 = classOf__1(y, t, of.name)
            got__137 = value__1(tried__1082)
            if got__137 is None:
                return Error__3(0, error__1(tried__1082))
        elif (t := of.copy) is not None:
            tried__1083 = copyOf__1(y, t, of.name)
            got__138 = value__1(tried__1083)
            if got__138 is None:
                return Error__3(0, error__1(tried__1083))
        elif (t := of.end) is not None:
            tried__1084 = endOf__2(y, t, of.name)
            got__139 = value__1(tried__1084)
            if got__139 is None:
                return Error__3(0, error__1(tried__1084))
        part__1(b, all__8(y.lines))
        i = (n__ if (n__ := i + 1) <= 4294967295 else over__())
    part__1(b, all__8(y.globals_))
    part__1(b, array__([text__2(b'if __name__ == "__main__":'), filled__2(b'    run__(%)', array__([main_]))]))
    return Error__3(1, text__1(all__1(b)))


# source.sk:54
def error__10(at, what):
    return error__22(at, text__2(what))


class Error__3(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        return Error__3(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


# types.sk:325
def append__5(b, t):
    append__4(b, all__2(t))
    return ()


# text.sk:64
def string__1(b):
    count = size__2(b)
    pushBack__4(b, 0)
    resize__2(b, count)
    got__140 = items__(part__2(b, 0, 0))
    if got__140 is None:
        fatal__1(b'sk: a string of no bytes')
    at = got__140
    return text__(at)


# main.sk:46
def writeFile__1(path, of):
    flags = 524865
    tried__825 = openFile__1(path, flags, 438)
    got__141 = value__8(tried__825)
    if got__141 is None:
        return Error__1(0, error__11(tried__825))
    fd = got__141
    def make__142():
        c__close(fd)
        return ()
    unread__143 = Defer__1(make__142)
    try:
        tried__826 = writeAll__1(fd, of)
        got__144 = value__1(tried__826)
        if got__144 is None:
            return Error__1(0, error__1(tried__826))
        return Error__1(1, ())
    finally:
        end__1(unread__143)


# vec.sk:26
def room__1(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__1(v, count):
    while True:
        gives__145 = max__1(room__1(v), 4)
        break
        break
    room_ = gives__145
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, None)
    return ()


# core.sk:182
def each__10(s):
    for i in range(s.n):
        yield s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))]


class Map__3(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__21() if entries is None else entries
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
    got__146 = which__1(m, key.copy__())
    if got__146 is None:
        return None
    i = got__146
    return at__19(m.entries, i).value


# map.sk:53
def size__8(m):
    return size__20(m.entries)


# map.sk:131
def put__3(m, key, value):
    if (at := find__2(m, key.copy__())) is not None:
        at.v = value
    else:
        add__3(m, Keyed__6(key.copy__(), value, hash__2(key.copy__())))
    return ()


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
    got__147 = which__2(m, key)
    if got__147 is None:
        return None
    i = got__147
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


# gc.sk:51
def hash__1(t):
    return hash__3(all__2(t))


# map.sk:123
def add__2(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__21(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__3(m.slots) * 3) <= 4294967295 else over__())):
        grow__6(m)
    slot__1(m, e.hash_, size__21(m.entries))
    pushBack__11(m.entries, e.copy__())
    return ()


# vec.sk:110
def at__5(v, i):
    return item__(all__12(v), i)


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
        self.entries = Vec__22() if entries is None else entries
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
        zero = Map__17()
        t__148 = taken__(zero, Map__17(), 0)
        (s__149 := array__(v.items.a)).a[s__149.o + (n__ if (n__ := i) < s__149.n else outside__(n__, s__149.n))].set__(t__148)
    v.count = count
    return ()


# vec.sk:110
def at__6(v, i):
    return (s__150 := all__13(v)).a[s__150.o + (n__ if (n__ := i) < s__150.n else outside__(n__, s__150.n))]


# vec.sk:26
def room__2(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__2(v, count):
    while True:
        gives__151 = max__1(room__2(v), 4)
        break
        break
    room_ = gives__151
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, None)
    return ()


# file.sk:8
def openFile__1(path, flags, bits):
    fd = c__open(path, flags, bits)
    if (fd < 0):
        return Error__8(0, c____errno_location().v)
    return Error__8(1, fd)


# core.sk:22
def value__8(e):
    u__152 = e
    got__153 = None
    if u__152.tag__ == 1:
        got__153 = u__152.v__
        u__152.set__(Error__8())
    return got__153


# core.sk:26
def error__11(e):
    u__154 = e
    got__155 = (u__154.v__ if u__154.tag__ == 0 else None)
    if got__155 is None:
        return 0
    return got__155


class Error__4(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        if self.tag__ == 1:
            return Error__4(1, self.v__.copy__())
        return Error__4(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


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
        n = c__read(fd, at__8(got, at), 65536)
        resize__2(got, (n__ if (n__ := at + (n__ if 0 <= (n__ := max__2(n, 0)) <= 4294967295 else over__())) <= 4294967295 else over__()))
        if (not (n != 0)):
            return Error__4(1, taken__(got, Vec__5(), 0))
        if ((n < 0) and (not isAgain__1())):
            return Error__4(0, c____errno_location().v)


# vec.sk:26
def room__3(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__3(v, count):
    while True:
        gives__156 = max__1(room__3(v), 4)
        break
        break
    room_ = gives__156
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, 0)
    return ()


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
def size__9(v):
    return v.count


# source.sk:249
def know__1(all_, binds):
    for word in split__1(bytesOf__(all_), 32):
        put__14(G__.known, text__1(word), binds)
    return ()


# map.sk:131
def put__4(m, key, value):
    if (at := find__3(m, key)) is not None:
        at.v = value
    else:
        add__4(m, Keyed__7(key, value, hash__1(key)))
    return ()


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
def error__12(at, what, a):
    return error__22(at, filled__3(what, a, a, a))


# map.sk:75
def has__1(m, key):
    return (which__3(m, key) is not None)


# vec.sk:109
def at__7(v, i):
    return item__(all__14(v), i)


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
    append__4(b, digitsIn__1(n, all__15(array__(room))))
    return ()


# vec.sk:67
def pushBack__4(v, item):
    if (v.count == room__5(v)):
        grow__5(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__157 := array__(v.items.a)).a[s__157.o + (n__ if (n__ := v.count) < s__157.n else outside__(n__, s__157.n))] = item
    v.count = ((v.count + 1) & 4294967295)
    return ()


# source.sk:183
def isVowel__1(first, second):
    if (first == 105):
        return isDigit__1(second)
    return (has__6(bytesOf__(b'AEIO'), first) and isWord__1(second))


# core.sk:32
def fatal__1(text):
    said__1(b'', text)
    leave__1(1)


# vec.sk:11
def all__6(v):
    return part__(array__(v.items.a), 0, v.count)


# source.sk:228
def begins__1(s, with_):
    return ((s.n >= with_.n) and same__1(part__(s, 0, with_.n), with_))


class Error__5(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        return Error__5(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


# flags.sk:32
def unnamed__1(b):
    return (b == 32)


# source.sk:329
def while___1(s, right):
    for i in range(s.n):
        if (not right(s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))])):
            return i
    return s.n


# source.sk:466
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


# vec.sk:110
def at__8(v, i):
    return item__(all__1(v), i)


# source.sk:367
def wrongAt__1(l, column, what):
    return wrongAt__2(l, column, what, bytesOf__(b''))


# source.sk:387
def read__1(l, line):
    at = while___1(line, unnamed__2)
    if (at == line.n):
        return Error__1(1, ())
    if begins__2(rest__2(line, at), b'//'):
        tried__834 = comment__1(l, token__1(l, 7, trimmed__1(rest__2(line, at)), (n__ if (n__ := at + 1) <= 4294967295 else over__())), True)
        got__158 = value__1(tried__834)
        if got__158 is None:
            return Error__1(0, error__1(tried__834))
        return Error__1(1, ())
    if (line.a[line.o + (n__ if (n__ := at) < line.n else outside__(n__, line.n))] == 9):
        return Error__1(0, wrongAt__1(l, (n__ if (n__ := at + 1) <= 4294967295 else over__()), b'a tab: a line is indented by spaces'))
    if (not (size__22(l.brackets) != 0)):
        tried__835 = indented__1(l, at)
        got__159 = value__1(tried__835)
        if got__159 is None:
            return Error__1(0, error__1(tried__835))
    more = 0
    while (at < line.n):
        s = rest__2(line, at)
        column = (n__ if 0 <= (n__ := (n__ if (n__ := at + 1) <= 4294967295 else over__()) - more) else over__())
        of = tokenOf__1(s)
        kind, count = (of.kind, of.count)
        if (s.a[s.o + (n__ if (n__ := 0) < s.n else outside__(n__, s.n))] == 35):
            return Error__1(0, wrongAt__1(l, column, b'a comment begins with //'))
        if (kind == 0):
            return Error__1(0, wrongAt__2(l, column, b'no token begins with %', part__(s, 0, count)))
        at = (n__ if (n__ := at + count) <= 4294967295 else over__())
        t = token__1(l, kind, trimmed__1(part__(s, 0, count)), column)
        if (kind == 7):
            tried__836 = comment__1(l, t, False)
            got__160 = value__1(tried__836)
            if got__160 is None:
                return Error__1(0, error__1(tried__836))
        elif (kind != 6):
            tried__837 = bracket__1(l, t)
            got__161 = value__1(tried__837)
            if got__161 is None:
                return Error__1(0, error__1(tried__837))
            pushBack__12(l.tokens, t)
        if ((kind == 3) or (kind == 4)):
            t__162 = (n__ if 0 <= (n__ := count - width__1(part__(s, 0, count))) else over__())
            more = (n__ if (n__ := more + t__162) <= 4294967295 else over__())
    if (not (size__22(l.brackets) != 0)):
        put__5(l, 10, (n__ if (n__ := line.n + 1) <= 4294967295 else over__()))
    return Error__1(1, ())


# source.sk:363
def put__5(l, kind, column):
    pushBack__12(l.tokens, token__1(l, kind, bytesOf__(b''), column))
    return ()


# parse.sk:88
def construct__2(p, l):
    takeOver__1(p, l)
    return ()


# parse.sk:372
def expression__1(p):
    return expression__2(p, 1, False)


# core.sk:22
def value__9(e):
    u__163 = e
    got__164 = None
    if u__163.tag__ == 1:
        got__164 = u__163.v__
        u__163.set__(Error__9())
    return got__164


# core.sk:26
def error__13(e):
    u__165 = e
    got__166 = (u__165.v__ if u__165.tag__ == 0 else None)
    if got__166 is None:
        return 0
    return got__166


# parse.sk:165
def ends__2(p):
    if (not over__1(p)):
        what = (b'what a function in brackets does' if (p.inside > 0) else b'a line')
        return Error__1(0, error__23(now__1(p), b'% ends here, not with %', bytesOf__(what), all__2(said__6(now__1(p)))))
    takes__1(p, 10)
    return Error__1(1, ())


# flags.sk:47
def isOf__1(e):
    u__167 = e.is_
    if (of := (u__167.v__ if u__167.tag__ == 2 else None)) is not None:
        return isOf__1(of.of)
    u__168 = e.is_
    if (of := (u__168.v__ if u__168.tag__ == 1 else None)) is not None:
        if is__2(of.op, b'not'):
            tried__530 = isOf__1(of.of)
            got__169 = value__5(tried__530)
            if got__169 is None:
                return Error__5(0, error__6(tried__530))
            return Error__5(1, (not got__169))
    u__170 = e.is_
    if (of := (u__170.v__ if u__170.tag__ == 0 else None)) is not None:
        if (is__2(of.op, b'and') or is__2(of.op, b'or')):
            tried__531 = isOf__1(of.left)
            got__171 = value__5(tried__531)
            if got__171 is None:
                return Error__5(0, error__6(tried__531))
            left = got__171
            tried__532 = isOf__1(of.right)
            got__172 = value__5(tried__532)
            if got__172 is None:
                return Error__5(0, error__6(tried__532))
            right = got__172
            return Error__5(1, ((left and right) if is__2(of.op, b'and') else (left or right)))
    u__173 = e.is_
    if (of := (u__173.v__ if u__173.tag__ == 13 else None)) is not None:
        if (not has__6(all__2(of.name), 46)):
            put__4(G__.flagsAsked, of.name, True)
            return Error__5(1, isRaised__1(all__2(of.name)))
    return Error__5(0, error__10(e.at, b'what a file is of are flags, with and, or, not and brackets'))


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


# source.sk:477
def lex__1(path, of):
    l = lexer__1(path, 0)
    for line in split__1(of, 10):
        l.line = (n__ if (n__ := l.line + 1) <= 4294967295 else over__())
        tried__1093 = read__1(l, line)
        got__174 = value__1(tried__1093)
        if got__174 is None:
            return Error__10(0, error__1(tried__1093))
    if (open_ := pop__1(l.brackets)) is not None:
        return Error__10(0, error__12(open_, b'% is not closed', all__2(quoted__1(all__2(open_.text)))))
    l.line = (n__ if (n__ := l.line + 1) <= 4294967295 else over__())
    for unread__175 in range(1, size__3(l.depths)):
        put__5(l, 9, 1)
    put__5(l, 11, 1)
    return Error__10(1, l)


# core.sk:22
def value__10(e):
    u__176 = e
    got__177 = None
    if u__176.tag__ == 1:
        got__177 = u__176.v__
        u__176.set__(Error__10())
    return got__177


# core.sk:26
def error__14(e):
    u__178 = e
    got__179 = (u__178.v__ if u__178.tag__ == 0 else None)
    if got__179 is None:
        return 0
    return got__179


# parse.sk:91
def takeOver__1(p, l):
    swap__(p.tokens, l.tokens, 0)
    swap__(p.comments, l.comments, 0)
    return ()


# vec.sk:113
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


# parse.sk:99
def now__1(p):
    return at__22(p.tokens, p.i).v


# parse.sk:1235
def item__1(p):
    first = now__1(p)
    attribute = Box__(None)
    tried__967 = attributes__1(p, attribute)
    got__180 = value__16(tried__967)
    if got__180 is None:
        return Error__11(0, error__24(tried__967))
    noted = got__180
    at = now__1(p)
    foreign = takes__2(p, b'extern')
    if takes__2(p, b'fn'):
        tried__968 = name__1(p)
        got__181 = value__17(tried__968)
        if got__181 is None:
            return Error__11(0, error__25(tried__968))
        name = got__181
        while True:
            tried__969 = letters__1(p)
            got__183 = value__18(tried__969)
            if got__183 is None:
                return Error__11(0, error__26(tried__969))
            gives__182 = got__183
            break
            break
        types = gives__182
        tried__970 = head__1(p, True, True)
        got__184 = value__19(tried__970)
        if got__184 is None:
            return Error__11(0, error__27(tried__970))
        head = got__184
        if (word := attribute.v) is not None:
            if foreign:
                return Error__11(0, error__12(at, b'@% is of a function that is written here', all__2(word)))
        if (noted.cold and noted.inline):
            return Error__11(0, error__5(at, b'@cold keeps a function out of who calls it, and %', b'@inline puts it there'))
        body = None
        if foreign:
            tried__971 = ends__2(p)
            got__185 = value__1(tried__971)
            if got__185 is None:
                return Error__11(0, error__1(tried__971))
        else:
            tried__972 = under__2(p, True, False)
            got__186 = value__20(tried__972)
            if got__186 is None:
                return Error__11(0, error__28(tried__972))
            body = got__186
        made = Function__1(types=taken__(types, Vec__2(), 0), head=head, body=body, foreign=foreign, said=noted.copy__())
        return Error__11(1, asItem__1(made, name, first))
    if (word := attribute.v) is not None:
        return Error__11(0, error__12(at, b'@% is of a function', all__2(word)))
    if takes__2(p, b'struct'):
        return struct___1(p, first, foreign, False)
    if foreign:
        return Error__11(0, error__10(at, b'extern is a function or a struct'))
    if takes__2(p, b'union'):
        return struct___1(p, first, False, True)
    if takes__2(p, b'enum'):
        members = Vec__23()
        tried__973 = need__1(p, b':')
        got__187 = value__17(tried__973)
        if got__187 is None:
            return Error__11(0, error__25(tried__973))
        got__187
        tried__974 = begins__3(p)
        got__188 = value__1(tried__974)
        if got__188 is None:
            return Error__11(0, error__1(tried__974))
        while (not takes__1(p, 9)):
            tried__975 = name__1(p)
            got__189 = value__17(tried__975)
            if got__189 is None:
                return Error__11(0, error__25(tried__975))
            name = got__189
            value = None
            if takes__2(p, b'='):
                tried__976 = expression__1(p)
                got__190 = value__9(tried__976)
                if got__190 is None:
                    return Error__11(0, error__13(tried__976))
                value = got__190
            pushBack__13(members, Member__1(name, copy__1(value)))
            tried__977 = ends__2(p)
            got__191 = value__1(tried__977)
            if got__191 is None:
                return Error__11(0, error__1(tried__977))
        return Error__11(1, asItem__2(Enum__1(members=taken__(members, Vec__23(), 0)), at, first))
    if takes__2(p, b'type'):
        tried__978 = name__1(p)
        got__192 = value__17(tried__978)
        if got__192 is None:
            return Error__11(0, error__25(tried__978))
        name = got__192
        while True:
            tried__979 = letters__1(p)
            got__194 = value__18(tried__979)
            if got__194 is None:
                return Error__11(0, error__26(tried__979))
            gives__193 = got__194
            break
            break
        types = gives__193
        tried__980 = need__1(p, b'=')
        got__195 = value__17(tried__980)
        if got__195 is None:
            return Error__11(0, error__25(tried__980))
        got__195
        tried__981 = shape__1(p)
        got__196 = value__21(tried__981)
        if got__196 is None:
            return Error__11(0, error__29(tried__981))
        of = got__196
        tried__982 = ends__2(p)
        got__197 = value__1(tried__982)
        if got__197 is None:
            return Error__11(0, error__1(tried__982))
        return Error__11(1, asItem__3(Alias__1(types=taken__(types, Vec__2(), 0), of=of.copy__()), name, first))
    if (takes__2(p, b'const') or takes__2(p, b'var')):
        tried__983 = name__1(p)
        got__198 = value__17(tried__983)
        if got__198 is None:
            return Error__11(0, error__25(tried__983))
        name = got__198
        global_ = Global__1(constant=says__1(at, b'const'), of=None, value=None)
        if takes__2(p, b':'):
            tried__984 = shape__1(p)
            got__199 = value__21(tried__984)
            if got__199 is None:
                return Error__11(0, error__29(tried__984))
            global_.of = got__199
        if takes__2(p, b'='):
            tried__985 = value__22(p)
            got__200 = value__9(tried__985)
            if got__200 is None:
                return Error__11(0, error__13(tried__985))
            global_.value = got__200
            tried__986 = end__2(p)
            got__201 = value__1(tried__986)
            if got__201 is None:
                return Error__11(0, error__1(tried__986))
        else:
            tried__987 = ends__2(p)
            got__202 = value__1(tried__987)
            if got__202 is None:
                return Error__11(0, error__1(tried__987))
        return Error__11(1, asItem__4(global_, name, first))
    if says__1(at, b'when'):
        return Error__11(0, error__5(at, b'a when is in a function: which files are of a program %', b'their first lines say, // sk:build'))
    return Error__11(0, error__19(at, array__([b'a file is of functions, structs, unions, enums, types, consts ', b'and vars, not %']), said__6(at)))


# core.sk:22
def value__11(e):
    u__203 = e
    got__204 = None
    if u__203.tag__ == 1:
        got__204 = u__203.v__
        u__203.set__(Error__11())
    return got__204


# core.sk:26
def error__15(e):
    u__205 = e
    got__206 = (u__205.v__ if u__205.tag__ == 0 else None)
    if got__206 is None:
        return 0
    return got__206


class Error__6(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        if self.tag__ == 1:
            return Error__6(1, self.v__.copy__())
        return Error__6(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


# vec.sk:67
def pushBack__5(v, item):
    if (v.count == room__4(v)):
        grow__4(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__207 = item.copy__()
    (s__208 := array__(v.items.a)).a[s__208.o + (n__ if (n__ := v.count) < s__208.n else outside__(n__, s__208.n))].set__(t__207)
    v.count = ((v.count + 1) & 4294967295)
    return ()


# vec.sk:26
def room__4(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__4(v, count):
    while True:
        gives__209 = max__1(room__4(v), 4)
        break
        break
    room_ = gives__209
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Item__1(), Item__1.copy__)
    return ()


# vec.sk:26
def room__5(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__5(v, count):
    while True:
        gives__210 = max__1(room__5(v), 4)
        break
        break
    room_ = gives__210
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, 0)
    return ()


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
    got__211 = which__5(m, key)
    if got__211 is None:
        return None
    i = got__211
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
    return ()


class Map__5(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__24() if entries is None else entries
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
        self.entries = Vec__25() if entries is None else entries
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
        self.entries = Vec__26() if entries is None else entries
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
        self.entries = Vec__27() if entries is None else entries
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
        self.entries = Vec__28() if entries is None else entries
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
        self.entries = Vec__29() if entries is None else entries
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
        self.entries = Vec__30() if entries is None else entries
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
        self.entries = Vec__31() if entries is None else entries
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
        self.entries = Vec__32() if entries is None else entries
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
        self.entries = Vec__33() if entries is None else entries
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


# vec.sk:7
def size__10(v):
    return v.count


# vec.sk:109
def at__9(v, i):
    return (s__212 := all__16(v)).a[s__212.o + (n__ if (n__ := i) < s__212.n else outside__(n__, s__212.n))]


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


class Shape__1(Thing__):
    __slots__ = ('at', 'is_',)
    things__ = {'is_': 0}

    def __init__(self, at=None, is_=None):
        self.at = at
        self.is_ = ShapeIs__1() if is_ is None else is_

    def copy__(self):
        return Shape__1(self.at, self.is_.copy__())

    def set__(self, x):
        self.at = x.at
        self.is_.set__(x.is_)


# vec.sk:18
def all__7(v):
    return part__(array__(v.items.a), 0, v.count)


# numbers.sk:10
def num__1(n):
    return Num__1(False, (n__ if 0 <= (n__ := n) <= 18446744073709551615 else over__()))


class Enum__1(Thing__):
    __slots__ = ('members',)
    things__ = {'members': 0}

    def __init__(self, members=None):
        self.members = Vec__23() if members is None else members

    def copy__(self):
        return Enum__1(self.members.copy__())

    def set__(self, x):
        self.members.set__(x.members)


# vec.sk:7
def size__11(v):
    return v.count


# vec.sk:109
def at__10(v, i):
    return (s__213 := all__17(v)).a[s__213.o + (n__ if (n__ := i) < s__213.n else outside__(n__, s__213.n))]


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


# program.sk:522
def free__1(p, at):
    tried__1012 = isNamed__1(at)
    got__214 = value__1(tried__1012)
    if got__214 is None:
        return Error__1(0, error__1(tried__1012))
    if (isThere__1(p, at.text) or has__7(p.functions, at.text)):
        return Error__1(0, error__17(at, b'% is there already', at.text))
    return Error__1(1, ())


def copy__1(x):
    return None if x is None else x.copy__()


# check.sk:59
def nobody__1(p):
    k = Checker__1(p=p, letters=Letters__1())
    first = frameOf__1(text__2(b'nothing here'), nothing__1(), False)
    first.named = True
    pushBack__14(k.frames, first)
    return k


# check.sk:514
def value__12(k, e):
    return value__23(k, e, None, 0)


# core.sk:22
def value__13(e):
    u__215 = e
    got__216 = None
    if u__215.tag__ == 1:
        got__216 = u__215.v__
        u__215.set__(Error__12())
    return got__216


# core.sk:26
def error__16(e):
    u__217 = e
    got__218 = (u__217.v__ if u__217.tag__ == 0 else None)
    if got__218 is None:
        return 0
    return got__218


class Value__1(Thing__):
    __slots__ = ('is_', 't', 'at', 'of', 'known', 'place', 'changes', 'root', 'holds', 'throws_',)
    things__ = {'is_': 0, 'of': 0}

    def __init__(self, is_=None, t=None, at=None, of=None, known=None, place=False, changes=False, root=None, holds=None, throws_=False):
        self.is_ = Kind__1() if is_ is None else is_
        self.t = t
        self.at = at
        self.of = Vec__34() if of is None else of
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


# types.sk:249
def isNumeric__1(t):
    return ((t.kind == 0) or (t.kind == 14))


class Expr__1(Thing__):
    __slots__ = ('at', 'is_',)
    things__ = {'is_': 0}

    def __init__(self, at=None, is_=None):
        self.at = at
        self.is_ = ExprIs__1() if is_ is None else is_

    def copy__(self):
        return Expr__1(self.at, self.is_.copy__())

    def set__(self, x):
        self.at = x.at
        self.is_.set__(x.is_)


# program.sk:181
def constant__1(n, t, at):
    v = asValue__1(kConst__1(), t, at)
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
    return ()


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
    got__219 = copy__2(x)
    if got__219 is None:
        return other.copy__()
    return got__219


# program.sk:600
def isMade__1(p, at, of):
    while True:
        if p.gc:
            gives__220 = ((is__2(at.text, b'Array') and (size__5(of.types) == 1)) or (is__2(at.text, b'Any') and (not (size__5(of.types) != 0))))
            break
        else:
            gives__220 = (is__2(at.text, b'Ref') and (size__5(of.types) == 1))
            break
        break
    right = gives__220
    if (not right):
        return Error__1(0, error__18(at, b'the compiler makes no %%: an extern struct is %', array__([at.text, text__2((b' with a GC' if p.gc else b'')), text__2((b'Array<T> or Any' if p.gc else b'Ref<T>'))])))
    return Error__1(1, ())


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
    return ()


# vec.sk:67
def pushBack__6(v, item):
    if (v.count == room__7(v)):
        grow__8(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__221 = item.copy__()
    (s__222 := array__(v.items.a)).a[s__222.o + (n__ if (n__ := v.count) < s__222.n else outside__(n__, s__222.n))].set__(t__221)
    v.count = ((v.count + 1) & 4294967295)
    return ()


# map.sk:131
def put__8(m, key, value):
    if (at := find__6(m, key)) is not None:
        at.v = value
    else:
        add__7(m, Keyed__5(key, value, hash__1(key)))
    return ()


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
    return ()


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


class ExprIs__1(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = None if v__ is UNSET__ else v__

    def copy__(self):
        if self.tag__ == 10:
            return ExprIs__1(10, self.v__.copy__())
        if self.tag__ == 12:
            return ExprIs__1(12, self.v__.copy__())
        if self.tag__ == 13:
            return ExprIs__1(13, self.v__.copy__())
        if self.tag__ == 14:
            return ExprIs__1(14, self.v__.copy__())
        if self.tag__ == 15:
            return ExprIs__1(15, self.v__.copy__())
        return ExprIs__1(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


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


# program.sk:637
def newOf__1(p, s):
    u__223 = s.is_
    if (named_ := (u__223.v__ if u__223.tag__ == 6 else None)) is not None:
        if (alias := get__5(p.aliases, named_.name)) is not None:
            newOf__1(p, alias.of)
        elif has__8(p.records, named_.name):
            put__4(p.news, named_.name, True)
    return ()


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


# program.sk:529
def isThere__1(p, name):
    return (((has__9(G__.plain, name) or has__8(p.records, name)) or has__10(p.aliases, name)) or has__11(p.globals_, name))


# program.sk:766
def isOfLanguage__1(name):
    return (((((is__2(name, b'select') or is__2(name, b'wrap')) or is__2(name, b'cast')) or is__2(name, b'slice')) or is__2(name, b'embed')) or (wrapping__1(name) is not None))


# source.sk:95
def error__17(at, what, of):
    return error__22(at, filled__4(array__([what]), array__([of])))


class Head__1(Thing__):
    __slots__ = ('params', 'throws_', 'result',)
    things__ = {'params': 0}

    def __init__(self, params=None, throws_=False, result=None):
        self.params = Vec__35() if params is None else params
        self.throws_ = throws_
        self.result = result

    def copy__(self):
        return Head__1(self.params.copy__(), self.throws_, copy__3(self.result))

    def set__(self, x):
        self.params.set__(x.params)
        self.throws_ = x.throws_
        self.result = x.result


# vec.sk:113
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
    (s__224 := array__(v.items.a)).a[s__224.o + (n__ if (n__ := v.count) < s__224.n else outside__(n__, s__224.n))] = item
    v.count = ((v.count + 1) & 4294967295)
    return ()


# program.sk:987
def typeOf__2(p, s, letters, auto):
    return typeOf__5(p, s, s.at, letters, auto)


# walk.sk:158
def yielding__1(b):
    found = None
    t__228 = b
    def make__225(s, e):
        nonlocal found
        if (step_ := s) is not None:
            u__226 = step_.is_
            if ((u__226.v__ if u__226.tag__ == 6 else None) is not None):
                found = step_.at
                return 2
        if (of := e) is not None:
            u__227 = of.is_
            if ((u__227.v__ if u__227.tag__ == 9 else None) is not None):
                return 1
        return 0
    walk__1(t__228, make__225)
    return found


# program.sk:880
def isMade__2(p, f):
    got__229 = madeAs__2(p, f.name)
    if got__229 is None:
        return Error__1(0, error__20(f.at, array__([b'the compiler makes no %%, which is what extern says: what C ', b'has is said by c.']), array__([f.name, text__2((b' with a GC' if p.gc else b''))])))
    made = got__229
    l = Letters__1()
    for name in each__3(f.letters):
        put__11(l, name, named__1(13, text__2(b'T')))
    said_ = said__5(replaced__1(function__5(f.result, all__18(f.params), f.throws_), l))
    if (not isOneOf__1(all__2(said_), bytesOf__(made))):
        return Error__1(0, error__18(f.at, b'% is %, as the compiler makes it, not %', array__([f.name, text__2(made), said_])))
    return Error__1(1, ())


# source.sk:99
def error__18(at, what, of):
    return error__22(at, filled__4(array__([what]), of))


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
def size__12(v):
    return v.count


# types.sk:229
def to__1(t):
    return at__26(t.of, 0).v


# types.sk:250
def isRecord__1(t):
    return ((t.kind == 5) or (t.kind == 6))


# vec.sk:113
def each__13(v):
    for i in range(size__26(v)):
        yield at__27(v, i).v


# program.sk:551
def shadows__1(p, at):
    if (g := get__6(p.globals_, at.text)) is not None:
        return ((not g.fixed) and same__2(g.at.path, at.path))
    return False


# map.sk:79
def get__3(m, key):
    got__230 = which__6(m, key)
    if got__230 is None:
        return None
    i = got__230
    return at__14(m.entries, i).value


# source.sk:191
def orElse__4(x, other):
    got__231 = x
    if got__231 is None:
        return other
    return got__231


# program.sk:905
def takesAll__1(p, f, g):
    if (size__12(f.params) != size__12(g.params)):
        return False
    opaque = Letters__1()
    for name in each__3(g.letters):
        put__11(opaque, name, named__1(5, filled__1(b'% of another', all__2(name))))
    letters = Letters__1()
    for i in range(size__12(f.params)):
        if (not relaxed__1(replaced__1(at__26(g.params, i).v, opaque), at__26(f.params, i).v, letters)):
            return False
    return True


# program.sk:271
def said__3(f):
    b = Vec__5()
    append__5(b, f.name)
    append__2(b, b'(')
    for i in range((1 if f.fields else 0), size__12(f.params)):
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
    (s__232 := array__(v.items.a)).a[s__232.o + (n__ if (n__ := v.count) < s__232.n else outside__(n__, s__232.n))] = item
    v.count = ((v.count + 1) & 4294967295)
    return ()


# map.sk:131
def put__10(m, key, value):
    if (at := find__8(m, key)) is not None:
        at.v = value
    else:
        add__9(m, Keyed__4(key, value, hash__1(key)))
    return ()


# types.sk:242
def behind__1(t):
    if (t.kind == 7):
        return to__1(t)
    return t


# gc.sk:52
def same__2(a, b):
    return ((a is b) or same__1(all__2(a), all__2(b)))


# map.sk:53
def size__13(m):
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


# vec.sk:109
def at__11(v, i):
    return (s__233 := all__19(v)).a[s__233.o + (n__ if (n__ := i) < s__233.n else outside__(n__, s__233.n))]


# types.sk:417
def put__11(l, name, t):
    if (i := which__7(l, name)) is not None:
        at__28(l.types, i).v = t
    else:
        pushBack__2(l.names, name)
        pushBack__15(l.types, t)
    return ()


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


# vec.sk:110
def at__12(v, i):
    return item__(all__8(v), i)


class Error__7(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        return Error__7(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


# program.sk:996
def typeOf__3(p, s, letters):
    return typeOf__5(p, s, s.at, letters, None)


# map.sk:53
def size__14(m):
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


# vec.sk:109
def at__13(v, i):
    return (s__234 := all__20(v)).a[s__234.o + (n__ if (n__ := i) < s__234.n else outside__(n__, s__234.n))]


# check.sk:518
def value__14(k, e, want):
    return value__23(k, e, want, 0)


# source.sk:191
def orElse__5(x, other):
    got__235 = x
    if got__235 is None:
        return other
    return got__235


# check.sk:823
def given__1(k, v, t, at):
    return given__2(k, v, t, at, True)


# program.sk:1744
def isConstant__1(v):
    is_ = v.is_
    t__236 = (v.known is not None)
    if not t__236:
        u__237 = is_
        t__236 = ((u__237.v__ if u__237.tag__ == 1 else None) is not None)
    t__238 = t__236
    if not t__238:
        u__239 = is_
        t__238 = ((u__239.v__ if u__239.tag__ == 2 else None) is not None)
    t__240 = t__238
    if not t__240:
        u__241 = is_
        t__240 = ((u__241.v__ if u__241.tag__ == 3 else None) is not None)
    t__242 = t__240
    if not t__242:
        u__243 = is_
        t__242 = ((u__243.v__ if u__243.tag__ == 4 else None) is not None)
    t__244 = t__242
    if not t__244:
        u__245 = is_
        t__244 = ((u__245.v__ if u__245.tag__ == 5 else None) is not None)
    t__246 = t__244
    if not t__246:
        u__247 = is_
        t__246 = ((u__247.v__ if u__247.tag__ == 6 else None) is not None)
    if t__246:
        return True
    u__248 = is_
    t__249 = ((u__248.v__ if u__248.tag__ == 47 else None) is None)
    if t__249:
        u__250 = is_
        t__249 = ((u__250.v__ if u__250.tag__ == 45 else None) is None)
    t__251 = t__249
    if t__251:
        u__252 = is_
        t__251 = ((u__252.v__ if u__252.tag__ == 49 else None) is None)
    t__253 = t__251
    if t__253:
        u__254 = is_
        t__253 = ((u__254.v__ if u__254.tag__ == 19 else None) is None)
    if t__253:
        return False
    for x in each__18(v.of):
        if (not isConstant__1(x)):
            return False
    return True


# program.sk:1269
def isShort__1(p, t):
    if ((t.kind == 9) or (t.kind == 4)):
        return Error__5(1, True)
    if (t.kind == 7):
        return Error__5(1, (not lives__1(p, to__1(t))))
    if isAround__1(t):
        t__256 = t.of
        def make__255(x):
            return isShort__1(p, x)
        return anyOf__1(t__256, make__255)
    if (not isRecord__1(t)):
        return Error__5(1, False)
    if (known_ := get__7(p.shorts, t)) is not None:
        return Error__5(1, known_)
    put__12(p.shorts, t, False)
    tried__1018 = fieldsOf__1(p, t)
    got__257 = value__24(tried__1018)
    if got__257 is None:
        return Error__5(0, error__30(tried__1018))
    t__259 = got__257.types
    def make__258(x):
        return isShort__1(p, x)
    tried__1019 = anyOf__1(t__259, make__258)
    got__260 = value__5(tried__1019)
    if got__260 is None:
        return Error__5(0, error__6(tried__1019))
    is_ = got__260
    put__12(p.shorts, t, is_)
    return Error__5(1, is_)


# program.sk:1432
def why__1(p, t):
    if isRecord__1(t):
        tried__1032 = fieldsOf__1(p, t)
        got__261 = value__24(tried__1032)
        if got__261 is None:
            return Error__3(0, error__30(tried__1032))
        fields = got__261
        for i in range(size__5(fields.names)):
            tried__1033 = isShort__1(p, at__26(fields.types, i).v)
            got__262 = value__5(tried__1033)
            if got__262 is None:
                return Error__3(0, error__6(tried__1033))
            if got__262:
                tried__1034 = why__1(p, at__26(fields.types, i).v)
                got__263 = value__3(tried__1034)
                if got__263 is None:
                    return Error__3(0, error__3(tried__1034))
                inner = got__263
                if isRecord__1(at__26(fields.types, i).v):
                    return Error__3(1, inner)
                return Error__3(1, filled__2(b'%.% is %', array__([t.name, at__7(fields.names, i).v, said__5(at__26(fields.types, i).v)])))
    if isAround__1(t):
        for x in each__15(t.of):
            tried__1035 = isShort__1(p, x)
            got__264 = value__5(tried__1035)
            if got__264 is None:
                return Error__3(0, error__6(tried__1035))
            if got__264:
                return why__1(p, x)
    return Error__3(1, filled__1(b'% is one', all__2(said__5(t))))


# program.sk:1334
def zeroed__1(p, t, at, what):
    tried__1023 = lacks__1(p, t)
    got__265 = value__25(tried__1023)
    if got__265 is None:
        return Error__1(0, error__31(tried__1023))
    if (why := got__265[0]) is not None:
        return Error__1(0, error__18(at, b'%: there is no % of zeros, %', array__([what, said__5(t), why])))
    return Error__1(1, ())


# map.sk:53
def size__15(m):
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


# vec.sk:109
def at__14(v, i):
    return (s__266 := all__21(v)).a[s__266.o + (n__ if (n__ := i) < s__266.n else outside__(n__, s__266.n))]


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


# vec.sk:7
def size__16(v):
    return v.count


# vec.sk:109
def at__15(v, i):
    return item__(all__22(v), i)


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


# source.sk:106
def error__19(at, what, of):
    return error__22(at, filled__4(what, array__([of])))


# types.sk:410
def get__4(l, name):
    got__267 = which__7(l, name)
    if got__267 is None:
        return None
    i = got__267
    return at__29(l.types, i).v


# vec.sk:113
def each__14(v):
    for i in range(size__7(v)):
        yield at__30(v, i).v


class Instance__1(Thing__):
    __slots__ = ('fn_', 'letters', 'params', 'result', 'vars_', 'body', 'leaves', 'why', 'at', 'near', 'after', 'id_', 'called',)
    things__ = {'params': 0, 'vars_': 0, 'body': 0, 'after': 0}

    def __init__(self, fn_=None, letters=None, params=None, result=None, vars_=None, body=None, leaves=False, why=None, at=None, near=False, after=None, id_=0, called=None):
        self.fn_ = fn_
        self.letters = letters
        self.params = Vec__1() if params is None else params
        self.result = result
        self.vars_ = Vec__36() if vars_ is None else vars_
        self.body = Vec__37() if body is None else body
        self.leaves = leaves
        self.why = why
        self.at = at
        self.near = near
        self.after = Vec__13() if after is None else after
        self.id_ = id_
        self.called = called

    def copy__(self):
        return Instance__1(self.fn_, self.letters, self.params.copy__(), self.result, self.vars_.copy__(), self.body.copy__(), self.leaves, self.why, self.at, self.near, self.after.copy__(), self.id_, self.called)

    def set__(self, x):
        self.fn_ = x.fn_
        self.letters = x.letters
        self.params.set__(x.params)
        self.result = x.result
        self.vars_.set__(x.vars_)
        self.body.set__(x.body)
        self.leaves = x.leaves
        self.why = x.why
        self.at = x.at
        self.near = x.near
        self.after.set__(x.after)
        self.id_ = x.id_
        self.called = x.called


# program.sk:974
def isSame__1(a, b):
    for i in range(size__30(a.types)):
        if (x := at__29(a.types, i).v) is not None:
            if (y := at__29(b.types, i).v) is not None:
                if (x is not y):
                    return False
    return True


# types.sk:433
def replaced__1(t, l):
    if (t.kind == 13):
        got__268 = get__4(l, t.name)
        if got__268 is None:
            return t
        return got__268
    if (not isOpen__1(t)):
        return t
    made = Type__1(kind=t.kind, name=t.name, changes=t.changes, throws_=t.throws_, count=t.count)
    for x in each__15(t.of):
        pushBack__1(made.of, replaced__1(x, l))
    return theOne__1(made)


# vec.sk:113
def each__15(v):
    for i in range(size__12(v)):
        yield at__26(v, i).v


# vec.sk:67
def pushBack__9(v, item):
    if (v.count == room__10(v)):
        grow__11(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__269 := array__(v.items.a)).a[s__269.o + (n__ if (n__ := v.count) < s__269.n else outside__(n__, s__269.n))] = item
    v.count = ((v.count + 1) & 4294967295)
    return ()


# map.sk:53
def size__17(m):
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


# vec.sk:109
def at__16(v, i):
    return (s__270 := all__23(v)).a[s__270.o + (n__ if (n__ := i) < s__270.n else outside__(n__, s__270.n))]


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


# vec.sk:18
def all__9(v):
    return part__(array__(v.items.a), 0, v.count)


# program.sk:1519
def sound__2(p, t, at, behind):
    if ((isRecord__1(t) and (not behind)) and (not has__3(p.values, t))):
        put__15(p.values, t, at)
    if (not behind):
        for x in each__15(p.within):
            if (x is t):
                return Error__1(0, error__18(at, b'a % has a % in it, which has no end: a Ref is of another', array__([said__5(t), said__5(t)])))
    while True:
        if behind:
            gives__271 = p.behind
            break
        else:
            gives__271 = p.known
            break
        break
    known_ = gives__271
    if has__4(known_, t):
        return Error__1(1, ())
    put__12(known_, t, True)
    if (layout := layout__1(p, t)) is not None:
        if (layout.opaque and (not behind)):
            return Error__1(0, error__17(at, b'C does not say what is in a %: it is only behind a pointer', said__5(t)))
        return Error__1(1, ())
    if (not isRecord__1(t)):
        if (t.kind == 12):
            tried__1039 = sound__2(p, at__26(t.of, 0).v, at, True)
            got__272 = value__1(tried__1039)
            if got__272 is None:
                return Error__1(0, error__1(tried__1039))
            for i in range(1, size__12(t.of)):
                if (at__26(t.of, i).v.kind == 19):
                    return Error__1(0, error__10(at, b'nothing is a Never'))
                tried__1040 = sound__2(p, at__26(t.of, i).v, at, False)
                got__273 = value__1(tried__1040)
                if got__273 is None:
                    return Error__1(0, error__1(tried__1040))
            return Error__1(1, ())
        inner = (t.kind == 7)
        for of in each__15(t.of):
            if (of.kind == 19):
                return Error__1(0, error__10(at, b'nothing is a Never'))
            tried__1041 = sound__2(p, of, at, inner)
            got__274 = value__1(tried__1041)
            if got__274 is None:
                return Error__1(0, error__1(tried__1041))
        return Error__1(1, ())
    if (size__12(t.of) != 0):
        tried__1042 = keepsSound__1(p, t, at)
        got__275 = value__1(tried__1042)
        if got__275 is None:
            return Error__1(0, error__1(tried__1042))
    around = Vec__1()
    swap__(around, p.within, 0)
    if (not behind):
        append__10(p.within, all__12(around))
    pushBack__1(p.within, t)
    tried__1043 = fieldsOf__1(p, t)
    got__276 = value__24(tried__1043)
    if got__276 is None:
        return Error__1(0, error__30(tried__1043))
    fields = got__276
    for of in each__15(fields.types):
        if (of.kind == 19):
            return Error__1(0, error__10(at, b'nothing is a Never'))
        tried__1044 = sound__1(p, of, at)
        got__277 = value__1(tried__1044)
        if got__277 is None:
            return Error__1(0, error__1(tried__1044))
    swap__(around, p.within, 0)
    if (f := destroyOf__1(p, t)) is not None:
        if (not isOpen__1(t)):
            letters = Letters__1()
            relaxed__1(pointer__1(t, True), at__5(f.params, 0).v, letters)
            instance__1(p, f, letters, at)
    return Error__1(1, ())


# check.sk:70
def run__1(p, x):
    f = x.fn_
    k = Checker__1(p=p, of=x, letters=x.letters)
    first = frameOf__1(f.name, x.result, f.throws_)
    first.named = True
    pushBack__14(k.frames, first)
    scope = Scope__1()
    pushBack__16(k.scopes, scope)
    got__278 = f.of
    if got__278 is None:
        return Error__1(1, ())
    of = got__278
    got__279 = of.body
    if got__279 is None:
        return Error__1(1, ())
    body = got__279
    constructs = is__2(f.name, b'construct')
    for i in range(size__12(x.params)):
        if (name := at__31(f.names, i).v) is not None:
            t = at__5(x.params, i).v
            tried__201 = sound__1(p, t, name)
            got__280 = value__1(tried__201)
            if got__280 is None:
                return Error__1(0, error__1(tried__201))
            tried__202 = isParameter__1(p, t, name)
            got__281 = value__1(tried__202)
            if got__281 is None:
                return Error__1(0, error__1(tried__202))
            tried__203 = declared__1(k, name, t)
            got__282 = value__26(tried__203)
            if got__282 is None:
                return Error__1(0, error__32(tried__203))
            var_ = got__282
            var_.param = True
            var_.fixed = (constructs and (i == 0))
    if constructs:
        tried__204 = wholeOf__1(k, to__1(at__5(x.params, 0).v), body)
        got__283 = value__1(tried__204)
        if got__283 is None:
            return Error__1(0, error__1(tried__204))
    tried__205 = sound__1(p, x.result, f.at)
    got__284 = value__1(tried__205)
    if got__284 is None:
        return Error__1(0, error__1(tried__205))
    append__11(x.vars_, all__24(scope.of))
    tried__206 = block___1(k, body, x.body)
    got__285 = value__5(tried__206)
    if got__285 is None:
        return Error__1(0, error__6(tried__206))
    leaves = got__285
    x.leaves = leaves
    if (((not leaves) and (x.result is not nothing__1())) and (not f.yields)):
        return Error__1(0, error__18(f.at, b'% ends without the % it gives', array__([f.name, said__5(x.result)])))
    for check in each__19(k.checks):
        tried__207 = outlives__1(k, check)
        got__286 = value__1(tried__207)
        if got__286 is None:
            return Error__1(0, error__1(tried__207))
    for call in each__20(k.calls):
        tried__208 = called__1(k, call)
        got__287 = value__1(tried__208)
        if got__287 is None:
            return Error__1(0, error__1(tried__208))
    return Error__1(1, ())


# program.sk:481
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
                    append__5(b, at__7(x.letters.names, i).v)
                    append__2(b, b' = ')
                    if (t := at__29(x.letters.types, i).v) is not None:
                        append__8(b, t)
                far = (not same__2(error.at.path, at.path))
                by = (error.at if far else at)
                where = filled__2(b'%:%:%', array__([by.path, said__4(num__2(by.line)), said__4(num__2(by.column))]))
                return error__18((at if far else error.at), b'%\n    in %, %', array__([error.what, text__1(all__1(b)), where]))
    return 22


# program.sk:450
def lately__1(p):
    todo = Vec__13()
    for x in each__14(p.all_):
        if x.near:
            pushBack__9(todo, x)
    while (size__7(todo) != 0):
        got__288 = pop__2(todo)
        if got__288 is None:
            return Error__1(1, ())
        x = got__288
        for after in each__14(x.after):
            if (not after.near):
                after.near = True
                pushBack__9(todo, after)
    for l in each__21(p.late):
        while True:
            if (of := l.turns) is not None:
                gives__289 = of.near
                break
            else:
                gives__289 = True
                break
            break
        near = gives__289
        t__290 = near
        if t__290:
            tried__1011 = nobodys__1(p, l.t)
            got__291 = value__5(tried__1011)
            if got__291 is None:
                return Error__1(0, error__6(tried__1011))
            t__290 = (not got__291)
        if t__290:
            e = error__22(l.at, l.what)
            if (of := l.of) is not None:
                return Error__1(0, blamed__1(of))
            return Error__1(0, e)
    return Error__1(1, ())


# map.sk:138
def each__16(m):
    for i in range(size__32(m)):
        yield (at__32(m.entries, i).key, at__32(m.entries, i).value)


# map.sk:75
def has__3(m, key):
    return (which__8(m, key) is not None)


# types.sk:316
def said__5(t):
    if (known_ := t.text) is not None:
        return known_
    b = Vec__5()
    append__8(b, t)
    return text__1(all__1(b))


# source.sk:110
def error__20(at, what, of):
    return error__22(at, filled__4(what, of))


class Map__15(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__38() if entries is None else entries
        self.slots = Vec__3() if slots is None else slots

    def copy__(self):
        return Map__15(self.entries.copy__(), self.slots.copy__())

    def set__(self, x):
        self.entries.set__(x.entries)
        self.slots.set__(x.slots)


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


class Map__16(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__39() if entries is None else entries
        self.slots = Vec__3() if slots is None else slots

    def copy__(self):
        return Map__16(self.entries.copy__(), self.slots.copy__())

    def set__(self, x):
        self.entries.set__(x.entries)
        self.slots.set__(x.slots)


# vec.sk:113
def each__17(v):
    for i in range(size__33(v)):
        yield at__33(v, i).v


# errors.sk:105
def typeOf__4(x):
    if (puts := x.puts) is not None:
        return iterOf__1(puts.value.t)
    return x.t


# map.sk:75
def has__4(m, key):
    return (which__9(m, key) is not None)


class Closed__1(Thing__):
    __slots__ = ('t', 'puts', 'here',)
    things__ = {}

    def __init__(self, t=None, puts=None, here=None):
        self.t = t
        self.puts = puts
        self.here = here

    def copy__(self):
        return Closed__1(self.t, self.puts, self.here)

    def set__(self, x):
        self.t = x.t
        self.puts = x.puts
        self.here = x.here


# errors.sk:112
def isFlying__1(e, here_):
    if here_.throws_:
        return Error__5(1, True)
    seen = Vec__40()
    todo = Vec__40()
    append__12(todo, all__25(here_.holds))
    while (size__34(todo) != 0):
        got__292 = pop__3(todo)
        if got__292 is None:
            return Error__5(1, False)
        h = got__292
        of = Hold__1(0, h.of)
        if (not contains__1(seen, of.copy__())):
            pushBack__17(seen, of.copy__())
            append__12(todo, all__25(h.of.holds))
            t__293 = h.of.throws_
            if not t__293:
                t__294 = h.of.param
                if t__294:
                    tried__344 = flies__1(e, h.of.t)
                    got__295 = value__5(tried__344)
                    if got__295 is None:
                        return Error__5(0, error__6(tried__344))
                    t__294 = got__295
                t__293 = t__294
            if t__293:
                return Error__5(1, True)
    return Error__5(1, False)


# map.sk:131
def put__12(m, key, value):
    if (at := find__9(m, key)) is not None:
        at.v = value
    else:
        add__10(m, Keyed__10(key, value, hash__4(key)))
    return ()


# vec.sk:18
def all__10(v):
    return part__(array__(v.items.a), 0, v.count)


# map.sk:75
def has__5(m, key):
    return (which__10(m, key) is not None)


# map.sk:131
def put__13(m, key, value):
    if (at := find__10(m, key)) is not None:
        at.v = value
    else:
        add__11(m, Keyed__11(key, value, hash__5(key)))
    return ()


class Thrower__1(Thing__):
    __slots__ = ('throws_', 'says', 'gives', 'why', 'mine',)
    things__ = {}

    def __init__(self, throws_=False, says=None, gives=None, why=None, mine=None):
        self.throws_ = throws_
        self.says = says
        self.gives = gives
        self.why = why
        self.mine = mine

    def copy__(self):
        return Thrower__1(self.throws_, self.says, self.gives, self.why, self.mine)

    def set__(self, x):
        self.throws_ = x.throws_
        self.says = x.says
        self.gives = x.gives
        self.why = x.why
        self.mine = x.mine


# types.sk:167
def pointer__1(to, changes):
    return one__1(7, to, changes)


# errors.sk:261
def local__1(e, name, t, at):
    e.count = (n__ if (n__ := e.count + 1) <= 4294967295 else over__())
    name_ = filled__2(b'%__%', array__([text__2(name), said__4(num__2(e.count))]))
    x = variable__1(name_, t, at, 0)
    x.changed = True
    x.shared = True
    return x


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
        self.holds = Vec__40() if holds is None else holds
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


# vec.sk:67
def pushBack__10(v, item):
    if (v.count == room__11(v)):
        grow__12(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__296 := array__(v.items.a)).a[s__296.o + (n__ if (n__ := v.count) < s__296.n else outside__(n__, s__296.n))] = item
    v.count = ((v.count + 1) & 4294967295)
    return ()


# errors.sk:56
def errorOf__1(says_):
    return compound__1(6, text__2(b'Error'), array__([says_]))


# errors.sk:209
def under__1(e, w, of, leaves, at):
    pushBack__18(e.within, w)
    tried__349 = steps__1(e, of)
    got__297 = value__1(tried__349)
    if got__297 is None:
        return Error__1(0, error__1(tried__349))
    pop__4(e.within)
    if ((not leaves) and (w.gives is not w.says)):
        pushBack__19(of, asAct__1(DoReturn__1(right__1(w.gives, None, at)), at))
    if (mine := w.mine) is not None:
        all_ = Vec__37()
        pushBack__19(all_, asAct__2(DoLocal__1(mine, number___1(0, at)), at))
        append__13(all_, all__26(of))
        swap__(of, all_, 0)
    return Error__1(1, ())


class Go__1(Thing__):
    __slots__ = ('p', 'words', 'cs', 'counts', 'types', 'enders', 'todo', 'globals_', 'lines', 'deep', 'count', 'fresh', 'at', 'yielding',)
    things__ = {'words': 0, 'cs': 0, 'counts': 0, 'types': 0, 'enders': 0, 'todo': 0, 'globals_': 0, 'lines': 0, 'fresh': 0}

    def __init__(self, p=None, words=None, cs=None, counts=None, types=None, enders=None, todo=None, globals_=None, lines=None, deep=0, count=0, fresh=None, at=None, yielding=False):
        self.p = p
        self.words = Map__4() if words is None else words
        self.cs = Map__4() if cs is None else cs
        self.counts = Map__2() if counts is None else counts
        self.types = Map__18() if types is None else types
        self.enders = Map__18() if enders is None else enders
        self.todo = Vec__41() if todo is None else todo
        self.globals_ = Vec__2() if globals_ is None else globals_
        self.lines = Vec__2() if lines is None else lines
        self.deep = deep
        self.count = count
        self.fresh = Vec__36() if fresh is None else fresh
        self.at = at
        self.yielding = yielding

    def copy__(self):
        return Go__1(self.p, self.words.copy__(), self.cs.copy__(), self.counts.copy__(), self.types.copy__(), self.enders.copy__(), self.todo.copy__(), self.globals_.copy__(), self.lines.copy__(), self.deep, self.count, self.fresh.copy__(), self.at, self.yielding)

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
        self.fresh.set__(x.fresh)
        self.at = x.at
        self.yielding = x.yielding


# core.sk:153
def all__11(s):
    return s


# out.sk:100
def words__2(of, all_):
    for line in each__1(all_):
        for word in split__1(bytesOf__(line), 32):
            put__4(of, text__1(word), True)
    return ()


# text.sk:29
def after__1(s, start):
    if (not begins__2(s, start)):
        return None
    return rest__2(s, c__strlen(start))


# go.sk:79
def say__1(g, what, of):
    say__3(g, filled__2(what, array__([of])))
    return ()


# go.sk:78
def say__2(g, what):
    say__3(g, text__2(what))
    return ()


# out.sk:106
def wayIn__1(p, name):
    for unread__298, fns in each__7(p.functions):
        for f in each__8(fns.of):
            if (of := f.of) is not None:
                if (by := of.said.exported) is not None:
                    if is__2(by, b'main'):
                        if (size__7(f.instances) != 0):
                            return Error__13(1, at__4(f.instances, 0).v)
    return Error__13(0, noWayIn__1(name))


# core.sk:22
def value__15(e):
    u__299 = e
    got__300 = None
    if u__299.tag__ == 1:
        got__300 = u__299.v__
        u__299.set__(Error__13())
    return got__300


# core.sk:26
def error__21(e):
    u__301 = e
    got__302 = (u__301.v__ if u__301.tag__ == 0 else None)
    if got__302 is None:
        return 0
    return got__302


# go.sk:1170
def function__3(g, of):
    if (name := of.called) is not None:
        return name
    name = once__1(g, of.fn_.name)
    of.called = name
    pushBack__20(g.todo, Todo__1(name, None, None, of))
    return name


# vec.sk:7
def size__18(v):
    return v.count


# vec.sk:110
def at__17(v, i):
    return (s__303 := all__27(v)).a[s__303.o + (n__ if (n__ := i) < s__303.n else outside__(n__, s__303.n))]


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


# go.sk:1180
def body__1(g, of, name):
    f = of.fn_
    g.at = f.at
    vars_ = Vec__42()
    named_ = Vec__36()
    for i in range(size__12(of.params)):
        x = given__3(of, i)
        if (y := x) is not None:
            pushBack__10(named_, y)
        pushBack__21(vars_, x)
    tried__709 = heads__1(g, all__28(vars_), all__12(of.params))
    got__304 = value__3(tried__709)
    if got__304 is None:
        return Error__1(0, error__3(tried__709))
    head = got__304
    while True:
        if f.yields:
            tried__710 = goType__1(g, of.result)
            got__306 = value__3(tried__710)
            if got__306 is None:
                return Error__1(0, error__3(tried__710))
            gives__305 = filled__2(b' func(func(%) bool)', array__([got__306]))
            break
        else:
            tried__711 = resulting__1(g, of.result)
            got__307 = value__3(tried__711)
            if got__307 is None:
                return Error__1(0, error__3(tried__711))
            gives__305 = got__307
            break
        break
    result = gives__305
    say__4(g, b'// %:%', array__([fileOf__1(f.at.path), said__4(num__2(f.at.line))]))
    say__4(g, b'func %(%)% {', array__([name, head, result]))
    g.deep = (n__ if (n__ := g.deep + 1) <= 4294967295 else over__())
    if f.yields:
        t__309 = g
        tried__712 = goType__1(g, of.result)
        got__308 = value__3(tried__712)
        if got__308 is None:
            return Error__1(0, error__3(tried__712))
        say__1(t__309, b'return func(yield__ func(%) bool) {', got__308)
        g.deep = (n__ if (n__ := g.deep + 1) <= 4294967295 else over__())
        for x in each__22(named_):
            if x.changed:
                say__4(g, b'% := %', array__([local__2(g, x), local__2(g, x)]))
    was = g.yielding
    g.yielding = f.yields
    tried__713 = ending__1(g, all__24(named_), all__26(of.body))
    got__310 = value__1(tried__713)
    if got__310 is None:
        return Error__1(0, error__1(tried__713))
    if (not f.yields):
        lastly__1(g, of.result)
    g.yielding = was
    if f.yields:
        g.deep = (n__ if 0 <= (n__ := g.deep - 1) else over__())
        say__2(g, b'}')
    g.deep = (n__ if 0 <= (n__ := g.deep - 1) else over__())
    say__2(g, b'}')
    return Error__1(1, ())


# go.sk:1628
def structOf__1(g, t, name):
    tried__810 = fieldsOf__1(g.p, t)
    got__311 = value__24(tried__810)
    if got__311 is None:
        return Error__1(0, error__30(tried__810))
    fields = got__311
    say__1(g, b'type % struct {', name)
    if (t.kind == 6):
        say__2(g, b'\ttag__ uint32')
    for i in range(size__5(fields.names)):
        tried__811 = goType__1(g, at__26(fields.types, i).v)
        got__312 = value__3(tried__811)
        if got__312 is None:
            return Error__1(0, error__3(tried__811))
        of = got__312
        say__4(g, b'\t% %', array__([own__1(g, at__7(fields.names, i).v), of]))
    say__2(g, b'}')
    return Error__1(1, ())


# go.sk:1643
def endOf__1(g, t, name):
    t__315 = g
    t__314 = name
    tried__812 = goType__1(g, t)
    got__313 = value__3(tried__812)
    if got__313 is None:
        return Error__1(0, error__3(tried__812))
    say__4(t__315, b'func %(x *%) {', array__([t__314, got__313]))
    g.deep = (n__ if (n__ := g.deep + 1) <= 4294967295 else over__())
    if (t.kind == 8):
        say__2(g, b'if x.ok {')
        say__1(g, b'\t%(&x.v)', ender__1(g, to__1(t)))
        say__2(g, b'}')
    elif (t.kind == 10):
        say__2(g, b'for i := range x {')
        say__1(g, b'\t%(&x[i])', ender__1(g, to__1(t)))
        say__2(g, b'}')
    elif (t.kind == 11):
        for i in range(size__12(t.of)):
            tried__813 = ends__3(g.p, at__26(t.of, i).v)
            got__316 = value__5(tried__813)
            if got__316 is None:
                return Error__1(0, error__6(tried__813))
            if got__316:
                say__4(g, b'%(&x.a%)', array__([ender__1(g, at__26(t.of, i).v), said__4(num__2(i))]))
    elif (t.kind == 6):
        if (f := destroyOf__1(g.p, t)) is not None:
            for x in each__14(f.instances):
                if (to__1(at__5(x.params, 0).v) is t):
                    say__1(g, b'%(x)', function__3(g, x))
        tried__814 = fieldsOf__1(g.p, t)
        got__317 = value__24(tried__814)
        if got__317 is None:
            return Error__1(0, error__30(tried__814))
        fields = got__317
        say__2(g, b'switch x.tag__ {')
        for i in range(size__5(fields.names)):
            tried__815 = ends__3(g.p, at__26(fields.types, i).v)
            got__318 = value__5(tried__815)
            if got__318 is None:
                return Error__1(0, error__6(tried__815))
            if got__318:
                say__1(g, b'case %:', said__4(num__2(i)))
                say__4(g, b'\t%(&x.%)', array__([ender__1(g, at__26(fields.types, i).v), own__1(g, at__7(fields.names, i).v)]))
        say__2(g, b'}')
    else:
        if (f := destroyOf__1(g.p, t)) is not None:
            for x in each__14(f.instances):
                if (to__1(at__5(x.params, 0).v) is t):
                    say__1(g, b'%(x)', function__3(g, x))
        tried__816 = fieldsOf__1(g.p, t)
        got__319 = value__24(tried__816)
        if got__319 is None:
            return Error__1(0, error__30(tried__816))
        fields = got__319
        for i in range(size__5(fields.names)):
            tried__817 = ends__3(g.p, at__26(fields.types, i).v)
            got__320 = value__5(tried__817)
            if got__320 is None:
                return Error__1(0, error__6(tried__817))
            if got__320:
                of = ender__1(g, at__26(fields.types, i).v)
                say__4(g, b'%(&x.%)', array__([of, own__1(g, at__7(fields.names, i).v)]))
    g.deep = (n__ if 0 <= (n__ := g.deep - 1) else over__())
    say__2(g, b'}')
    return Error__1(1, ())


class PyFrame__1(Thing__):
    __slots__ = ('around', 'levels', 'outer', 'yielding',)
    things__ = {'levels': 0, 'outer': 0}

    def __init__(self, around=None, levels=None, outer=None, yielding=False):
        self.around = around
        self.levels = Vec__43() if levels is None else levels
        self.outer = Vec__2() if outer is None else outer
        self.yielding = yielding

    def copy__(self):
        return PyFrame__1(self.around, self.levels.copy__(), self.outer.copy__(), self.yielding)

    def set__(self, x):
        self.around = x.around
        self.levels.set__(x.levels)
        self.outer.set__(x.outer)
        self.yielding = x.yielding


class Py__1(Thing__):
    __slots__ = ('p', 'words', 'cs', 'counts', 'classes', 'copiers', 'enders', 'todo', 'globals_', 'lines', 'deep', 'count', 'frame', 'fresh', 'at',)
    things__ = {'words': 0, 'cs': 0, 'counts': 0, 'classes': 0, 'copiers': 0, 'enders': 0, 'todo': 0, 'globals_': 0, 'lines': 0, 'fresh': 0}

    def __init__(self, p=None, words=None, cs=None, counts=None, classes=None, copiers=None, enders=None, todo=None, globals_=None, lines=None, deep=0, count=0, frame=None, fresh=None, at=None):
        self.p = p
        self.words = Map__4() if words is None else words
        self.cs = Map__4() if cs is None else cs
        self.counts = Map__2() if counts is None else counts
        self.classes = Map__18() if classes is None else classes
        self.copiers = Map__18() if copiers is None else copiers
        self.enders = Map__18() if enders is None else enders
        self.todo = Vec__44() if todo is None else todo
        self.globals_ = Vec__2() if globals_ is None else globals_
        self.lines = Vec__2() if lines is None else lines
        self.deep = deep
        self.count = count
        self.frame = frame
        self.fresh = Vec__36() if fresh is None else fresh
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


# python.sk:1719
def part__1(b, lines):
    if (not (lines.n != 0)):
        return ()
    append__2(b, b'\n\n')
    for line in each__23(lines):
        append__5(b, line)
        append__2(b, b'\n')
    return ()


# python.sk:1295
def function__4(y, of):
    if (name := of.called) is not None:
        return name
    name = once__2(y, of.fn_.name)
    of.called = name
    pushBack__22(y.todo, PyTodo__1(name, None, None, None, of))
    return name


# vec.sk:7
def size__19(v):
    return v.count


# vec.sk:110
def at__18(v, i):
    return (s__321 := all__29(v)).a[s__321.o + (n__ if (n__ := i) < s__321.n else outside__(n__, s__321.n))]


# vec.sk:146
def clear__1(v):
    resize__(v.items, 0, None)
    v.count = 0
    return ()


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


# python.sk:1305
def body__2(y, of, name):
    f = of.fn_
    y.at = f.at
    y.deep = 1
    y.frame = PyFrame__1(yielding=f.yields)
    box__1(y, all__26(of.body))
    vars_ = Vec__42()
    for i in range(size__12(of.params)):
        pushBack__21(vars_, given__3(of, i))
    heads_ = heads__2(y, all__28(vars_))
    tried__714 = steps__2(y, all__26(of.body))
    got__322 = value__1(tried__714)
    if got__322 is None:
        return Error__1(0, error__1(tried__714))
    if (((not f.yields) and (of.result is nothing__1())) and (not of.leaves)):
        say__5(y, b'return ()')
    framed__1(y)
    lines = Vec__2()
    swap__(lines, y.lines, 0)
    y.deep = 0
    say__6(y, b'# %:%', array__([fileOf__1(f.at.path), said__4(num__2(f.at.line))]))
    say__6(y, b'def %(%):', array__([name, heads_]))
    append__7(y.lines, all__8(lines))
    return Error__1(1, ())


# python.sk:1836
def classOf__1(y, t, name):
    tried__1088 = fieldsOf__1(y.p, t)
    got__323 = value__24(tried__1088)
    if got__323 is None:
        return Error__1(0, error__30(tried__1088))
    fields = got__323
    count = size__5(fields.names)
    if (t.kind == 6):
        y.deep = 0
        say__7(y, b'class %(Thing__):', name)
        say__5(y, b"    __slots__ = ('tag__', 'v__')")
        say__5(y, b'')
        say__5(y, b'    def __init__(self, tag__=0, v__=UNSET__):')
        say__5(y, b'        self.tag__ = tag__')
        tried__1089 = zero__1(y, at__26(fields.types, 0).v)
        got__324 = value__3(tried__1089)
        if got__324 is None:
            return Error__1(0, error__3(tried__1089))
        z = got__324
        say__7(y, b'        self.v__ = % if v__ is UNSET__ else v__', z)
        say__5(y, b'')
        say__5(y, b'    def copy__(self):')
        for i in range(count):
            if hasThings__1(at__26(fields.types, i).v):
                say__7(y, b'        if self.tag__ == %:', said__4(num__2(i)))
                tried__1090 = another__1(y, at__26(fields.types, i).v, text__2(b'self.v__'))
                got__325 = value__3(tried__1090)
                if got__325 is None:
                    return Error__1(0, error__3(tried__1090))
                cp = got__325
                say__6(y, b'            return %(%, %)', array__([name, said__4(num__2(i)), cp]))
        say__7(y, b'        return %(self.tag__, self.v__)', name)
        say__5(y, b'')
        say__5(y, b'    def set__(self, x):')
        say__5(y, b'        self.tag__ = x.tag__')
        say__5(y, b'        self.v__ = x.v__')
        return Error__1(1, ())
    names = Vec__2()
    zeros = Vec__2()
    params = Vec__2()
    slots = Vec__2()
    things = Vec__2()
    for i in range(count):
        of = at__26(fields.types, i).v
        field = own__2(y, at__7(fields.names, i).v)
        tried__1091 = zero__1(y, of)
        got__326 = value__3(tried__1091)
        if got__326 is None:
            return Error__1(0, error__3(tried__1091))
        zero_ = got__326
        pushBack__2(names, field)
        pushBack__2(zeros, zero_)
        pushBack__2(slots, filled__2(b"'%'", array__([field])))
        none = (text__2(b'None') if hasThings__1(of) else zero_)
        pushBack__2(params, filled__2(b'%=%', array__([field, none])))
        if isThing__1(of):
            pushBack__2(things, filled__2(b"'%': %", array__([field, said__4(num__2(depth__1(of)))])))
    y.deep = 0
    say__7(y, b'class %(Thing__):', name)
    say__7(y, b'    __slots__ = (%,)', listed__1(all__8(slots)))
    say__7(y, b'    things__ = {%}', listed__1(all__8(things)))
    say__5(y, b'')
    say__7(y, b'    def __init__(self, %):', listed__1(all__8(params)))
    for i in range(count):
        field = at__12(names, i).v
        value = field
        if (hasThings__1(at__26(fields.types, i).v) and (not is__2(at__12(zeros, i).v, b'None'))):
            value = filled__2(b'% if % is None else %', array__([at__12(zeros, i).v, field, field]))
        say__6(y, b'        self.% = %', array__([field, value]))
    copies = Vec__2()
    for i in range(count):
        of = filled__2(b'self.%', array__([at__12(names, i).v]))
        t__328 = copies
        tried__1092 = another__1(y, at__26(fields.types, i).v, of)
        got__327 = value__3(tried__1092)
        if got__327 is None:
            return Error__1(0, error__3(tried__1092))
        pushBack__2(t__328, got__327)
    say__5(y, b'')
    say__5(y, b'    def copy__(self):')
    say__6(y, b'        return %(%)', array__([name, listed__1(all__8(copies))]))
    say__5(y, b'')
    say__5(y, b'    def set__(self, x):')
    for i in range(count):
        of = at__26(fields.types, i).v
        field = at__12(names, i).v
        if (not isThing__1(of)):
            say__6(y, b'        self.% = x.%', array__([field, field]))
        elif isRecord__1(of):
            say__6(y, b'        self.%.set__(x.%)', array__([field, field]))
        else:
            say__6(y, b'        put__(self.%, x.%, %)', array__([field, field, said__4(num__2(depth__1(of)))]))
    return Error__1(1, ())


# python.sk:1812
def copyOf__1(y, t, name):
    while True:
        if (t.kind == 10):
            tried__1085 = another__1(y, to__1(t), text__2(b'y'))
            got__330 = value__3(tried__1085)
            if got__330 is None:
                return Error__1(0, error__3(tried__1085))
            gives__329 = filled__2(b'[% for y in x]', array__([got__330]))
            break
        elif (t.kind == 11):
            all_ = Vec__2()
            for i in range(size__12(t.of)):
                t__332 = all_
                tried__1086 = another__1(y, at__26(t.of, i).v, filled__2(b'x[%]', array__([said__4(num__2(i))])))
                got__331 = value__3(tried__1086)
                if got__331 is None:
                    return Error__1(0, error__3(tried__1086))
                pushBack__2(t__332, got__331)
            gives__329 = filled__2(b'(%)', array__([listed__1(all__8(all_))]))
            break
        else:
            form = (b'None if x is None else (%,)' if isDouble__1(t) else b'None if x is None else %')
            t__334 = form
            tried__1087 = another__1(y, to__1(t), whatIs__1(t, text__2(b'x')))
            got__333 = value__3(tried__1087)
            if got__333 is None:
                return Error__1(0, error__3(tried__1087))
            gives__329 = filled__2(t__334, array__([got__333]))
            break
        break
    of = gives__329
    y.deep = 0
    say__7(y, b'def %(x):', name)
    say__7(y, b'    return %', of)
    return Error__1(1, ())


# python.sk:1770
def endOf__2(y, t, name):
    y.deep = 0
    say__7(y, b'def %(x):', name)
    y.deep = 1
    if (t.kind == 8):
        say__5(y, b'if x is not None:')
        say__7(y, b'    %', ended__1(y, to__1(t), whatIs__1(t, text__2(b'x'))))
    elif (t.kind == 10):
        for i in range(t.count):
            say__8(y, ended__1(y, to__1(t), filled__2(b'x[%]', array__([said__4(num__2(i))]))))
    elif (t.kind == 11):
        for i in range(size__12(t.of)):
            tried__818 = ends__3(y.p, at__26(t.of, i).v)
            got__335 = value__5(tried__818)
            if got__335 is None:
                return Error__1(0, error__6(tried__818))
            if got__335:
                say__8(y, ended__1(y, at__26(t.of, i).v, filled__2(b'x[%]', array__([said__4(num__2(i))]))))
    elif (t.kind == 6):
        if (f := destroyOf__1(y.p, t)) is not None:
            for x in each__14(f.instances):
                if (to__1(at__5(x.params, 0).v) is t):
                    say__7(y, b'%(x)', function__4(y, x))
        tried__819 = fieldsOf__1(y.p, t)
        got__336 = value__24(tried__819)
        if got__336 is None:
            return Error__1(0, error__30(tried__819))
        fields = got__336
        any_ = False
        for i in range(size__5(fields.names)):
            tried__820 = ends__3(y.p, at__26(fields.types, i).v)
            got__337 = value__5(tried__820)
            if got__337 is None:
                return Error__1(0, error__6(tried__820))
            if got__337:
                any_ = True
                say__7(y, b'if x.tag__ == %:', said__4(num__2(i)))
                say__7(y, b'    %', ended__1(y, at__26(fields.types, i).v, text__2(b'x.v__')))
        if ((not any_) and (destroyOf__1(y.p, t) is None)):
            say__5(y, b'pass')
    else:
        if (f := destroyOf__1(y.p, t)) is not None:
            for x in each__14(f.instances):
                if (to__1(at__5(x.params, 0).v) is t):
                    say__7(y, b'%(x)', function__4(y, x))
        tried__821 = fieldsOf__1(y.p, t)
        got__338 = value__24(tried__821)
        if got__338 is None:
            return Error__1(0, error__30(tried__821))
        fields = got__338
        for i in range(size__5(fields.names)):
            tried__822 = ends__3(y.p, at__26(fields.types, i).v)
            got__339 = value__5(tried__822)
            if got__339 is None:
                return Error__1(0, error__6(tried__822))
            if got__339:
                of = filled__2(b'x.%', array__([own__2(y, at__7(fields.names, i).v)]))
                say__8(y, ended__1(y, at__26(fields.types, i).v, of))
    return Error__1(1, ())


# source.sk:49
def error__22(at, what):
    G__.wrong = Wrong__1(at=at, what=what)
    return 22


# vec.sk:47
def resize__2(v, count):
    if (count > room__5(v)):
        grow__5(v, count)
    for i in range(v.count, count):
        zero = Box__(0)
        (s__340 := array__(v.items.a)).a[s__340.o + (n__ if (n__ := i) < s__340.n else outside__(n__, s__340.n))] = takenValue__(zero, 0)
    v.count = count
    return ()


# vec.sk:122
def part__2(v, off, count):
    return part__(all__1(v), off, count)


# file.sk:37
def writeAll__1(fd, bytes_):
    left = bytes_
    while (left.n != 0):
        n = c__write(fd, items__(left), left.n)
        n
        if ((n < 0) and (not isAgain__1())):
            return Error__1(0, c____errno_location().v)
        left = rest__2(left, (n__ if 0 <= (n__ := max__2(n, 0)) <= 4294967295 else over__()))
    return Error__1(1, ())


# core.sk:105
def max__1(a, b):
    return (b if (a < b) else a)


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


# vec.sk:109
def at__19(v, i):
    return (s__341 := all__30(v)).a[s__341.o + (n__ if (n__ := i) < s__341.n else outside__(n__, s__341.n))]


# vec.sk:7
def size__20(v):
    return v.count


# map.sk:94
def find__2(m, key):
    got__342 = which__1(m, key.copy__())
    if got__342 is None:
        return None
    i = got__342
    return Field__(at__34(m.entries, i), 'value')


# types.sk:50
def hash__2(f):
    t = f.of
    h = (hash__1(t.name) ^ t.kind)
    for x in each__15(t.of):
        h = (((h ^ x.id_) * 16777619) & 4294967295)
    return ((h + (t.count & 4294967295)) & 4294967295)


# map.sk:123
def add__3(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__20(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__3(m.slots) * 3) <= 4294967295 else over__())):
        grow__13(m)
    slot__2(m, e.hash_, size__20(m.entries))
    pushBack__23(m.entries, e.copy__())
    return ()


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


# vec.sk:110
def at__20(v, i):
    return (s__343 := all__31(v)).a[s__343.o + (n__ if (n__ := i) < s__343.n else outside__(n__, s__343.n))]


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
    return ()


# map.sk:112
def slot__1(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__36(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__36(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())
    return ()


# vec.sk:67
def pushBack__11(v, item):
    if (v.count == room__12(v)):
        grow__14(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__344 = item.copy__()
    (s__345 := array__(v.items.a)).a[s__345.o + (n__ if (n__ := v.count) < s__345.n else outside__(n__, s__345.n))].set__(t__344)
    v.count = ((v.count + 1) & 4294967295)
    return ()


# vec.sk:18
def all__12(v):
    return part__(array__(v.items.a), 0, v.count)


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


# vec.sk:26
def room__6(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__7(v, count):
    while True:
        gives__346 = max__1(room__6(v), 4)
        break
        break
    room_ = gives__346
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Map__17(), Map__17.copy__)
    return ()


class Map__17(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__45() if entries is None else entries
        self.slots = Vec__3() if slots is None else slots

    def copy__(self):
        return Map__17(self.entries.copy__(), self.slots.copy__())

    def set__(self, x):
        self.entries.set__(x.entries)
        self.slots.set__(x.slots)


# vec.sk:18
def all__13(v):
    return part__(array__(v.items.a), 0, v.count)


class Error__8(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        return Error__8(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


# core.sk:195
def destroy__1(d):
    if (what := d.what) is not None:
        what()
    return ()


# core.sk:105
def max__2(a, b):
    return (b if (a < b) else a)


# file.sk:54
def isAgain__1():
    return False


# map.sk:131
def put__14(m, key, value):
    if (at := find__11(m, key)) is not None:
        at.v = value
    else:
        add__12(m, Keyed__12(key, value, hash__1(key)))
    return ()


# map.sk:94
def find__3(m, key):
    got__347 = which__11(m, key)
    if got__347 is None:
        return None
    i = got__347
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
    if ((n__ if (n__ := (n__ if (n__ := size__35(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__3(m.slots) * 3) <= 4294967295 else over__())):
        grow__15(m)
    slot__3(m, e.hash_, size__35(m.entries))
    pushBack__24(m.entries, e.copy__())
    return ()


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
def all__14(v):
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


# core.sk:154
def all__15(s):
    return s


# core.sk:80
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
def has__6(s, b):
    return ((s.n != 0) and (c__memchr(items__(s), b, s.n) is not None))


# core.sk:94
def leave__1(status):
    c__exit(status)


# source.sk:371
def wrongAt__2(l, column, what, s):
    return error__12(token__1(l, 0, s, column), what, all__2(quoted__1(s)))


# source.sk:388
def unnamed__2(b):
    return (b == 32)


# text.sk:23
def begins__2(s, with_):
    head = bytesOf__(with_)
    return ((s.n >= head.n) and same__1(part__(s, 0, head.n), head))


# source.sk:347
def token__1(l, kind, of, column):
    t = Token__1(kind=kind, text=text__1(of), path=l.path, line=l.line, column=column)
    if ((kind == 1) or (kind == 5)):
        if (binds := get__8(G__.known, of)) is not None:
            t.binds = binds
            t.word = (kind == 1)
    return t


# source.sk:375
def comment__1(l, t, own):
    pushBack__25(l.comments, Comment__1(t, own))
    if (size__22(l.brackets) != 0):
        return Error__1(0, error__5(t, b'a comment within brackets: it goes above the line, or %', b'after its end'))
    return Error__1(1, ())


# vec.sk:7
def size__22(v):
    return v.count


# source.sk:434
def indented__1(l, at):
    if (at > at__36(l.depths, (n__ if 0 <= (n__ := size__3(l.depths) - 1) else over__())).v):
        pushBack__3(l.depths, at)
        put__5(l, 8, 1)
    while (at < at__36(l.depths, (n__ if 0 <= (n__ := size__3(l.depths) - 1) else over__())).v):
        cut__1(l.depths, (n__ if 0 <= (n__ := size__3(l.depths) - 1) else over__()))
        put__5(l, 9, 1)
    if (at != at__36(l.depths, (n__ if 0 <= (n__ := size__3(l.depths) - 1) else over__())).v):
        return Error__1(0, wrongAt__1(l, (n__ if (n__ := at + 1) <= 4294967295 else over__()), b'a line as deep as none before it'))
    return Error__1(1, ())


# source.sk:294
def tokenOf__1(s):
    b = s.a[s.o + (n__ if (n__ := 0) < s.n else outside__(n__, s.n))]
    if isSpace__1(b):
        return Span__1(6, while___1(s, isSpace__1))
    if isDigit__1(b):
        return Span__1(2, while___1(s, isWord__1))
    if isWord__1(b):
        return Span__1(1, while___1(s, isWord__1))
    if ((b == 34) or (b == 39)):
        got__348 = quotedIn__1(s)
        if got__348 is None:
            return Span__1(0, 1)
        count = got__348
        return Span__1((3 if (b == 34) else 4), count)
    if begins__2(s, b'//'):
        return Span__1(7, s.n)
    if ((s.n > 1) and has__6(bytesOf__(b'=<>.'), s.a[s.o + (n__ if (n__ := 1) < s.n else outside__(n__, s.n))])):
        for mark in split__1(bytesOf__(G__.marks), 32):
            if begins__1(s, mark):
                return Span__1(5, mark.n)
    if has__6(bytesOf__(b'{}[]();,:?~!+*/%&|^<>=.@-'), b):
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


# source.sk:447
def bracket__1(l, t):
    if ((t.kind != 5) or (all__2(t.text).n != 1)):
        return Error__1(1, ())
    b = (s__349 := all__2(t.text)).a[s__349.o + (n__ if (n__ := 0) < s__349.n else outside__(n__, s__349.n))]
    if (((b == 40) or (b == 91)) or (b == 123)):
        pushBack__12(l.brackets, t)
    elif (((b == 41) or (b == 93)) or (b == 125)):
        opens = (b'(' if (b == 41) else (b'[' if (b == 93) else b'{'))
        if (open_ := pop__1(l.brackets)) is not None:
            if is__2(open_.text, opens):
                return Error__1(1, ())
        return Error__1(0, error__12(t, b'% closes nothing', all__2(quoted__1(all__2(t.text)))))
    return Error__1(1, ())


# vec.sk:67
def pushBack__12(v, item):
    if (v.count == room__13(v)):
        grow__16(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__350 := array__(v.items.a)).a[s__350.o + (n__ if (n__ := v.count) < s__350.n else outside__(n__, s__350.n))] = item
    v.count = ((v.count + 1) & 4294967295)
    return ()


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
            t__353 = at.text
            tried__868 = expression__2(p, 3, gives)
            got__352 = value__9(tried__868)
            if got__352 is None:
                return Error__9(0, error__13(tried__868))
            gives__351 = asExpr__1(Unary__1(op=t__353, of=got__352), at)
            break
        else:
            tried__869 = unary__1(p, gives)
            got__354 = value__9(tried__869)
            if got__354 is None:
                return Error__9(0, error__13(tried__869))
            gives__351 = got__354
            break
        break
    left = gives__351
    while True:
        if (gives and ended__2(p)):
            return Error__9(1, left.copy__())
        op = now__1(p)
        shifts = ((says__1(op, b'>') and says__1(ahead__1(p, 1), b'>')) and touch__1(op, ahead__1(p, 1)))
        binds = (8 if shifts else op.binds)
        if (binds < least):
            return Error__9(1, left.copy__())
        p.i = (n__ if (n__ := p.i + (2 if shifts else 1)) <= 4294967295 else over__())
        word = (text__2(b'>>') if shifts else op.text)
        t__356 = word
        t__357 = left.copy__()
        tried__870 = expression__2(p, (n__ if (n__ := binds + 1) <= 4294967295 else over__()), gives)
        got__355 = value__9(tried__870)
        if got__355 is None:
            return Error__9(0, error__13(tried__870))
        left.set__(asExpr__2(Binary__1(op=t__356, left=t__357, right=got__355), op))
        if ((binds == 4) and (now__1(p).binds == 4)):
            return Error__9(0, error__10(now__1(p), b'a comparison of a comparison: say which with and'))


class Error__9(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        if self.tag__ == 1:
            return Error__9(1, self.v__.copy__())
        return Error__9(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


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
def error__23(at, what, a, b):
    return error__22(at, filled__3(what, a, b, b))


# parse.sk:121
def takes__1(p, kind):
    if (now__1(p).kind != kind):
        return False
    p.i = (n__ if (n__ := p.i + 1) <= 4294967295 else over__())
    return True


class Within__1(Thing__):
    __slots__ = ('of',)
    things__ = {'of': 0}

    def __init__(self, of=None):
        self.of = Expr__1() if of is None else of

    def copy__(self):
        return Within__1(self.of.copy__())

    def set__(self, x):
        self.of.set__(x.of)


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


class Name__1(Thing__):
    __slots__ = ('name',)
    things__ = {}

    def __init__(self, name=None):
        self.name = name

    def copy__(self):
        return Name__1(self.name)

    def set__(self, x):
        self.name = x.name


class Error__10(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        return Error__10(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


# vec.sk:86
def pop__1(v):
    if (not (v.count != 0)):
        return None
    v.count = (n__ if 0 <= (n__ := v.count - 1) else over__())
    return (s__358 := array__(v.items.a)).a[s__358.o + (n__ if (n__ := v.count) < s__358.n else outside__(n__, s__358.n))]


# source.sk:146
def quoted__1(s):
    by = (b'"' if (has__6(s, 39) and (not has__6(s, 34))) else b"'")
    made = Vec__5()
    append__2(made, by)
    append__4(made, s)
    append__2(made, by)
    return text__1(all__1(made))


# vec.sk:7
def size__23(v):
    return v.count


# vec.sk:109
def at__21(v, i):
    return (s__359 := all__32(v)).a[s__359.o + (n__ if (n__ := i) < s__359.n else outside__(n__, s__359.n))]


# vec.sk:109
def at__22(v, i):
    return item__(all__33(v), i)


# parse.sk:1202
def attributes__1(p, last):
    noted = Said__1()
    while takes__2(p, b'@'):
        tried__962 = name__1(p)
        got__360 = value__17(tried__962)
        if got__360 is None:
            return Error__14(0, error__25(tried__962))
        what = got__360
        name = what.text
        if (((is__2(name, b'export_c') and (noted.exported is not None)) or (is__2(name, b'cold') and noted.cold)) or (is__2(name, b'inline') and noted.inline)):
            return Error__14(0, error__12(what, b'@% is said twice', all__2(name)))
        if is__2(name, b'export_c'):
            tried__963 = need__1(p, b'(')
            got__361 = value__17(tried__963)
            if got__361 is None:
                return Error__14(0, error__25(tried__963))
            got__361
            tried__964 = name__1(p)
            got__362 = value__17(tried__964)
            if got__362 is None:
                return Error__14(0, error__25(tried__964))
            noted.exported = got__362.text
            tried__965 = need__1(p, b')')
            got__363 = value__17(tried__965)
            if got__363 is None:
                return Error__14(0, error__25(tried__965))
            got__363
        elif is__2(name, b'cold'):
            noted.cold = True
        elif is__2(name, b'inline'):
            noted.inline = True
        else:
            return Error__14(0, error__12(what, b'no attribute %', all__2(name)))
        if (not (last.v is not None)):
            last.v = name
        tried__966 = ends__2(p)
        got__364 = value__1(tried__966)
        if got__364 is None:
            return Error__14(0, error__1(tried__966))
    return Error__14(1, noted.copy__())


# core.sk:22
def value__16(e):
    u__365 = e
    got__366 = None
    if u__365.tag__ == 1:
        got__366 = u__365.v__
        u__365.set__(Error__14())
    return got__366


# core.sk:26
def error__24(e):
    u__367 = e
    got__368 = (u__367.v__ if u__367.tag__ == 0 else None)
    if got__368 is None:
        return 0
    return got__368


class Error__11(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        if self.tag__ == 1:
            return Error__11(1, self.v__.copy__())
        return Error__11(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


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
        return Error__15(0, error__5(t, b"c is what all of C's is said by, c.open: another name is %", b'needed here'))
    if ((t.kind != 1) or t.word):
        return Error__15(0, error__12(t, b'a name is needed here, not %', all__2(said__6(t))))
    p.i = (n__ if (n__ := p.i + 1) <= 4294967295 else over__())
    return Error__15(1, t)


# core.sk:22
def value__17(e):
    u__369 = e
    got__370 = None
    if u__369.tag__ == 1:
        got__370 = u__369.v__
        u__369.set__(Error__15())
    return got__370


# core.sk:26
def error__25(e):
    u__371 = e
    got__372 = (u__371.v__ if u__371.tag__ == 0 else None)
    if got__372 is None:
        return 0
    return got__372


# parse.sk:1364
def letters__1(p):
    types = Vec__2()
    if (not takes__2(p, b'<')):
        return Error__16(1, taken__(types, Vec__2(), 0))
    while True:
        tried__997 = name__1(p)
        got__373 = value__17(tried__997)
        if got__373 is None:
            return Error__16(0, error__25(tried__997))
        name = got__373
        letter = all__2(name.text)
        if (((letter.n != 1) or (letter.a[letter.o + (n__ if (n__ := 0) < letter.n else outside__(n__, letter.n))] < 65)) or (letter.a[letter.o + (n__ if (n__ := 0) < letter.n else outside__(n__, letter.n))] > 90)):
            return Error__16(0, error__10(name, b'a type that something is of is one capital letter'))
        pushBack__2(types, name.text)
        if not takes__2(p, b','):
            break
    tried__998 = need__1(p, b'>')
    got__374 = value__17(tried__998)
    if got__374 is None:
        return Error__16(0, error__25(tried__998))
    got__374
    return Error__16(1, taken__(types, Vec__2(), 0))


# core.sk:22
def value__18(e):
    u__375 = e
    got__376 = None
    if u__375.tag__ == 1:
        got__376 = u__375.v__
        u__375.set__(Error__16())
    return got__376


# core.sk:26
def error__26(e):
    u__377 = e
    got__378 = (u__377.v__ if u__377.tag__ == 0 else None)
    if got__378 is None:
        return 0
    return got__378


# parse.sk:340
def head__1(p, named, typed):
    head = Head__1()
    tried__862 = need__1(p, b'(')
    got__379 = value__17(tried__862)
    if got__379 is None:
        return Error__17(0, error__25(tried__862))
    got__379
    while (not takes__2(p, b')')):
        param = Param__1()
        if (named or says__1(ahead__1(p, 1), b':')):
            tried__863 = name__1(p)
            got__380 = value__17(tried__863)
            if got__380 is None:
                return Error__17(0, error__25(tried__863))
            param.name = got__380
            if typed:
                tried__864 = need__1(p, b':')
                got__381 = value__17(tried__864)
                if got__381 is None:
                    return Error__17(0, error__25(tried__864))
                got__381
        if (typed or takes__2(p, b':')):
            tried__865 = shape__1(p)
            got__382 = value__21(tried__865)
            if got__382 is None:
                return Error__17(0, error__29(tried__865))
            param.of = got__382
        pushBack__26(head.params, param.copy__())
        if (not sees__1(p, b')')):
            tried__866 = need__1(p, b',')
            got__383 = value__17(tried__866)
            if got__383 is None:
                return Error__17(0, error__25(tried__866))
            got__383
    head.throws_ = takes__2(p, b'throws')
    if takes__2(p, b'->'):
        tried__867 = shape__1(p)
        got__384 = value__21(tried__867)
        if got__384 is None:
            return Error__17(0, error__29(tried__867))
        head.result = got__384
    return Error__17(1, head)


# core.sk:22
def value__19(e):
    u__385 = e
    got__386 = None
    if u__385.tag__ == 1:
        got__386 = u__385.v__
        u__385.set__(Error__17())
    return got__386


# core.sk:26
def error__27(e):
    u__387 = e
    got__388 = (u__387.v__ if u__387.tag__ == 0 else None)
    if got__388 is None:
        return 0
    return got__388


# parse.sk:887
def under__2(p, over, other):
    body = Body__1()
    tried__351 = fill__1(p, body, over, other)
    got__389 = value__1(tried__351)
    if got__389 is None:
        return Error__18(0, error__1(tried__351))
    return Error__18(1, body)


# core.sk:22
def value__20(e):
    u__390 = e
    got__391 = None
    if u__390.tag__ == 1:
        got__391 = u__390.v__
        u__390.set__(Error__18())
    return got__391


# core.sk:26
def error__28(e):
    u__392 = e
    got__393 = (u__392.v__ if u__392.tag__ == 0 else None)
    if got__393 is None:
        return 0
    return got__393


# tree.sk:895
def asItem__1(of, at, first):
    return Item__1(at, first, ItemIs__1(0, of))


# parse.sk:1337
def struct___1(p, first, foreign, isUnion):
    tried__988 = name__1(p)
    got__394 = value__17(tried__988)
    if got__394 is None:
        return Error__11(0, error__25(tried__988))
    name = got__394
    while True:
        tried__989 = letters__1(p)
        got__396 = value__18(tried__989)
        if got__396 is None:
            return Error__11(0, error__26(tried__989))
        gives__395 = got__396
        break
        break
    types = gives__395
    fields = Vec__15()
    if foreign:
        tried__990 = ends__2(p)
        got__397 = value__1(tried__990)
        if got__397 is None:
            return Error__11(0, error__1(tried__990))
    else:
        tried__991 = need__1(p, b':')
        got__398 = value__17(tried__991)
        if got__398 is None:
            return Error__11(0, error__25(tried__991))
        got__398
        tried__992 = begins__3(p)
        got__399 = value__1(tried__992)
        if got__399 is None:
            return Error__11(0, error__1(tried__992))
        while (not takes__1(p, 9)):
            tried__993 = name__1(p)
            got__400 = value__17(tried__993)
            if got__400 is None:
                return Error__11(0, error__25(tried__993))
            part = got__400
            tried__994 = need__1(p, b':')
            got__401 = value__17(tried__994)
            if got__401 is None:
                return Error__11(0, error__25(tried__994))
            got__401
            t__404 = fields
            t__403 = part
            tried__995 = shape__1(p)
            got__402 = value__21(tried__995)
            if got__402 is None:
                return Error__11(0, error__29(tried__995))
            pushBack__27(t__404, Slot__1(t__403, got__402))
            tried__996 = ends__2(p)
            got__405 = value__1(tried__996)
            if got__405 is None:
                return Error__11(0, error__1(tried__996))
    made = Struct__1(types=taken__(types, Vec__2(), 0), fields=taken__(fields, Vec__15(), 0), foreign=foreign, isUnion=isUnion)
    return Error__11(1, asItem__5(made, name, first))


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


# parse.sk:129
def need__1(p, what):
    t = now__1(p)
    if (not takes__2(p, what)):
        return Error__15(0, error__23(t, b'% is needed here, not %', all__2(quoted__1(bytesOf__(what))), all__2(said__6(t))))
    return Error__15(1, t)


# parse.sk:143
def begins__3(p):
    if (p.inside != 0):
        return Error__1(0, error__5(now__1(p), b'no block is in brackets: what a function does there goes on %', b'from it, fn(x) return x, or it is under the call, f fn(x):'))
    if (not takes__1(p, 10)):
        return Error__1(0, error__10(now__1(p), b'a block begins on the next line'))
    if (not takes__1(p, 8)):
        return Error__1(0, error__10(now__1(p), b'a block is needed here, deeper than what it is of'))
    return Error__1(1, ())


# vec.sk:67
def pushBack__13(v, item):
    if (v.count == room__14(v)):
        grow__17(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__406 = item.copy__()
    (s__407 := array__(v.items.a)).a[s__407.o + (n__ if (n__ := v.count) < s__407.n else outside__(n__, s__407.n))].set__(t__406)
    v.count = ((v.count + 1) & 4294967295)
    return ()


# tree.sk:907
def asItem__2(of, at, first):
    return Item__1(at, first, ItemIs__1(2, of))


# parse.sk:255
def shape__1(p):
    at = now__1(p)
    if takes__2(p, b'?'):
        tried__845 = shape__1(p)
        got__408 = value__21(tried__845)
        if got__408 is None:
            return Error__19(0, error__29(tried__845))
        return Error__19(1, asShape__1(MaybeOf__1(of=got__408), at))
    if takes__2(p, b'*'):
        changes = takes__2(p, b'mut')
        t__410 = changes
        tried__846 = shape__1(p)
        got__409 = value__21(tried__846)
        if got__409 is None:
            return Error__19(0, error__29(tried__846))
        return Error__19(1, asShape__2(PointerTo__1(changes=t__410, of=got__409), at))
    if takes__2(p, b'('):
        items = Vec__46()
        t__412 = items
        tried__847 = shape__1(p)
        got__411 = value__21(tried__847)
        if got__411 is None:
            return Error__19(0, error__29(tried__847))
        pushBack__28(t__412, got__411)
        while takes__2(p, b','):
            t__414 = items
            tried__848 = shape__1(p)
            got__413 = value__21(tried__848)
            if got__413 is None:
                return Error__19(0, error__29(tried__848))
            pushBack__28(t__414, got__413)
        tried__849 = need__1(p, b')')
        got__415 = value__17(tried__849)
        if got__415 is None:
            return Error__19(0, error__25(tried__849))
        got__415
        if (size__36(items) == 1):
            return Error__19(1, at__40(items, 0).copy__())
        return Error__19(1, asShape__3(TupleOf__1(items=taken__(items, Vec__46(), 0)), at))
    if takes__2(p, b'['):
        if takes__2(p, b']'):
            changes = takes__2(p, b'mut')
            t__417 = changes
            tried__850 = shape__1(p)
            got__416 = value__21(tried__850)
            if got__416 is None:
                return Error__19(0, error__29(tried__850))
            return Error__19(1, asShape__4(SliceOf__1(changes=t__417, of=got__416), at))
        tried__851 = expression__1(p)
        got__418 = value__9(tried__851)
        if got__418 is None:
            return Error__19(0, error__13(tried__851))
        count = got__418
        tried__852 = need__1(p, b']')
        got__419 = value__17(tried__852)
        if got__419 is None:
            return Error__19(0, error__25(tried__852))
        got__419
        t__421 = count.copy__()
        tried__853 = shape__1(p)
        got__420 = value__21(tried__853)
        if got__420 is None:
            return Error__19(0, error__29(tried__853))
        return Error__19(1, asShape__5(ArrayOf__1(count=t__421, of=got__420), at))
    if takes__2(p, b'fn'):
        tried__854 = head__1(p, False, True)
        got__422 = value__19(tried__854)
        if got__422 is None:
            return Error__19(0, error__27(tried__854))
        return Error__19(1, asShape__6(FnOf__1(got__422), at))
    args = Vec__46()
    if sees__1(p, b'c'):
        tried__855 = ofC__1(p)
        got__423 = value__3(tried__855)
        if got__423 is None:
            return Error__19(0, error__3(tried__855))
        name = got__423
        while takes__2(p, b'.'):
            t__425 = all__2(name)
            tried__856 = member__1(p)
            got__424 = value__17(tried__856)
            if got__424 is None:
                return Error__19(0, error__25(tried__856))
            name = filled__5(b'%.%', t__425, all__2(got__424.text))
        return Error__19(1, asShape__7(Named__1(name=name, args=taken__(args, Vec__46(), 0)), at))
    tried__857 = name__1(p)
    got__426 = value__17(tried__857)
    if got__426 is None:
        return Error__19(0, error__25(tried__857))
    name = got__426
    if takes__2(p, b'<'):
        while True:
            tried__858 = shapes__1(p)
            got__428 = value__27(tried__858)
            if got__428 is None:
                return Error__19(0, error__33(tried__858))
            gives__427 = got__428
            break
            break
        args.set__(gives__427)
    return Error__19(1, asShape__7(Named__1(name=name.text, args=taken__(args, Vec__46(), 0)), at))


# core.sk:22
def value__21(e):
    u__429 = e
    got__430 = None
    if u__429.tag__ == 1:
        got__430 = u__429.v__
        u__429.set__(Error__19())
    return got__430


# core.sk:26
def error__29(e):
    u__431 = e
    got__432 = (u__431.v__ if u__431.tag__ == 0 else None)
    if got__432 is None:
        return 0
    return got__432


# tree.sk:913
def asItem__3(of, at, first):
    return Item__1(at, first, ItemIs__1(3, of))


# parse.sk:106
def says__1(t, what):
    return (((t.kind == 1) or (t.kind == 5)) and is__2(t.text, what))


# parse.sk:673
def value__22(p):
    if sees__1(p, b'fn'):
        return made__1(p)
    at = now__1(p)
    i = p.i
    heap = takes__2(p, b'new')
    of = None
    t__435 = p
    def make__433():
        nonlocal of
        tried__9 = shape__1(p)
        got__434 = value__21(tried__9)
        if got__434 is None:
            return Error__5(0, error__29(tried__9))
        of = got__434
        return Error__5(1, (sees__1(p, b':') and fields__1(p)))
    right = tried__1(t__435, make__433)
    if (shape := copy__3(of)) is not None:
        if right:
            tried__10 = need__1(p, b':')
            got__436 = value__17(tried__10)
            if got__436 is None:
                return Error__9(0, error__25(tried__10))
            got__436
            tried__11 = begins__3(p)
            got__437 = value__1(tried__11)
            if got__437 is None:
                return Error__9(0, error__1(tried__11))
            tried__12 = parts__1(p)
            got__438 = value__28(tried__12)
            if got__438 is None:
                return Error__9(0, error__34(tried__12))
            parts = got__438
            if heap:
                return Error__9(1, asExpr__3(New__1(of=shape.copy__(), args=None, parts=parts), at))
            return Error__9(1, asExpr__4(Whole__1(shape.copy__(), parts), at))
    p.i = i
    t__440 = p
    tried__13 = expression__2(p, 1, True)
    got__439 = value__9(tried__13)
    if got__439 is None:
        return Error__9(0, error__13(tried__13))
    return given__4(t__440, got__439)


# parse.sk:815
def end__2(p):
    if (not ended__2(p)):
        tried__907 = ends__2(p)
        got__441 = value__1(tried__907)
        if got__441 is None:
            return Error__1(0, error__1(tried__907))
    return Error__1(1, ())


# tree.sk:919
def asItem__4(of, at, first):
    return Item__1(at, first, ItemIs__1(4, of))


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


# vec.sk:109
def at__23(v, i):
    return (s__442 := all__34(v)).a[s__442.o + (n__ if (n__ := i) < s__442.n else outside__(n__, s__442.n))]


# names.sk:273
def part__3(t, off, count):
    return part__(all__2(t), off, count)


# map.sk:94
def find__4(m, key):
    got__443 = which__12(m, key)
    if got__443 is None:
        return None
    i = got__443
    return Field__(at__41(m.entries, i), 'value')


# map.sk:123
def add__5(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__37(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__3(m.slots) * 3) <= 4294967295 else over__())):
        grow__18(m)
    slot__4(m, e.hash_, size__37(m.entries))
    pushBack__29(m.entries, e.copy__())
    return ()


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


# vec.sk:11
def all__16(v):
    return part__(array__(v.items.a), 0, v.count)


class ShapeIs__1(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = None if v__ is UNSET__ else v__

    def copy__(self):
        if self.tag__ == 5:
            return ShapeIs__1(5, self.v__.copy__())
        return ShapeIs__1(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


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
def all__17(v):
    return part__(array__(v.items.a), 0, v.count)


# map.sk:75
def has__7(m, key):
    return (which__6(m, key) is not None)


class Checker__1(Thing__):
    __slots__ = ('p', 'of', 'letters', 'scopes', 'labels', 'checks', 'calls', 'ahead', 'count', 'frames', 'within',)
    things__ = {'scopes': 0, 'labels': 0, 'checks': 0, 'calls': 0, 'ahead': 0, 'frames': 0}

    def __init__(self, p=None, of=None, letters=None, scopes=None, labels=None, checks=None, calls=None, ahead=None, count=0, frames=None, within=0):
        self.p = p
        self.of = of
        self.letters = letters
        self.scopes = Vec__47() if scopes is None else scopes
        self.labels = Vec__48() if labels is None else labels
        self.checks = Vec__49() if checks is None else checks
        self.calls = Vec__50() if calls is None else calls
        self.ahead = Vec__37() if ahead is None else ahead
        self.count = count
        self.frames = Vec__51() if frames is None else frames
        self.within = within

    def copy__(self):
        return Checker__1(self.p, self.of, self.letters, self.scopes.copy__(), self.labels.copy__(), self.checks.copy__(), self.calls.copy__(), self.ahead.copy__(), self.count, self.frames.copy__(), self.within)

    def set__(self, x):
        self.p = x.p
        self.of = x.of
        self.letters = x.letters
        self.scopes.set__(x.scopes)
        self.labels.set__(x.labels)
        self.checks.set__(x.checks)
        self.calls.set__(x.calls)
        self.ahead.set__(x.ahead)
        self.count = x.count
        self.frames.set__(x.frames)
        self.within = x.within


# check.sk:51
def frameOf__1(name, result, throws_):
    return Frame__1(name=name, result=result, throws_=throws_)


class Frame__1(Thing__):
    __slots__ = ('name', 'result', 'throws_', 'here', 'near', 'named', 'vars_', 'body', 'leaves', 'puts',)
    things__ = {'vars_': 0, 'body': 0}

    def __init__(self, name=None, result=None, throws_=False, here=None, near=False, named=False, vars_=None, body=None, leaves=False, puts=None):
        self.name = name
        self.result = result
        self.throws_ = throws_
        self.here = here
        self.near = near
        self.named = named
        self.vars_ = Vec__36() if vars_ is None else vars_
        self.body = Vec__37() if body is None else body
        self.leaves = leaves
        self.puts = puts

    def copy__(self):
        return Frame__1(self.name, self.result, self.throws_, self.here, self.near, self.named, self.vars_.copy__(), self.body.copy__(), self.leaves, self.puts)

    def set__(self, x):
        self.name = x.name
        self.result = x.result
        self.throws_ = x.throws_
        self.here = x.here
        self.near = x.near
        self.named = x.named
        self.vars_.set__(x.vars_)
        self.body.set__(x.body)
        self.leaves = x.leaves
        self.puts = x.puts


# vec.sk:67
def pushBack__14(v, item):
    if (v.count == room__15(v)):
        grow__19(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__444 := array__(v.items.a)).a[s__444.o + (n__ if (n__ := v.count) < s__444.n else outside__(n__, s__444.n))] = item
    v.count = ((v.count + 1) & 4294967295)
    return ()


# check.sk:524
def value__23(k, e, want, by):
    tried__1 = valued__1(k, e, e.at, want)
    got__445 = value__13(tried__1)
    if got__445 is None:
        return Error__12(0, error__16(tried__1))
    v = got__445
    if isYielding__1(v):
        if (by == 2):
            return Error__12(1, v)
        return later__1(k, v)
    if (v.throws_ and (by != 1)):
        tried__2 = passes__1(k, v)
        got__446 = value__1(tried__2)
        if got__446 is None:
            return Error__12(0, error__1(tried__2))
        return Error__12(1, holding__1(with__1(asValue__1(kRaise__1(), v.t, v.at), v), v.holds))
    return Error__12(1, v)


class Error__12(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        return Error__12(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


class Kind__1(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = () if v__ is UNSET__ else v__

    def copy__(self):
        if self.tag__ == 6:
            return Kind__1(6, self.v__.copy__())
        if self.tag__ == 7:
            return Kind__1(7, self.v__.copy__())
        if self.tag__ == 12:
            return Kind__1(12, self.v__.copy__())
        if self.tag__ == 53:
            return Kind__1(53, self.v__.copy__())
        if self.tag__ == 56:
            return Kind__1(56, self.v__.copy__())
        return Kind__1(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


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


# typed.sk:100
def kConst__1():
    return Kind__1(0, ())


# program.sk:164
def asValue__1(is_, t, at):
    return Value__1(is_=is_.copy__(), t=t, at=at)


# map.sk:94
def find__5(m, key):
    got__447 = which__13(m, key)
    if got__447 is None:
        return None
    i = got__447
    return Field__(at__42(m.entries, i), 'value')


# map.sk:123
def add__6(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__28(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__3(m.slots) * 3) <= 4294967295 else over__())):
        grow__20(m)
    slot__5(m, e.hash_, size__28(m.entries))
    pushBack__30(m.entries, e.copy__())
    return ()


# numbers.sk:15
def signed__1(below, size):
    return Num__1((below and (size != 0)), size)


# vec.sk:26
def room__7(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__8(v, count):
    while True:
        gives__448 = max__1(room__7(v), 4)
        break
        break
    room_ = gives__448
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Column__1(), Column__1.copy__)
    return ()


# map.sk:94
def find__6(m, key):
    got__449 = which__14(m, key)
    if got__449 is None:
        return None
    i = got__449
    return Field__(at__43(m.entries, i), 'value')


# map.sk:123
def add__7(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__31(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__3(m.slots) * 3) <= 4294967295 else over__())):
        grow__21(m)
    slot__6(m, e.hash_, size__31(m.entries))
    pushBack__31(m.entries, e.copy__())
    return ()


# map.sk:94
def find__7(m, key):
    got__450 = which__15(m, key)
    if got__450 is None:
        return None
    i = got__450
    return Field__(at__44(m.entries, i), 'value')


# map.sk:123
def add__8(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__27(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__3(m.slots) * 3) <= 4294967295 else over__())):
        grow__22(m)
    slot__7(m, e.hash_, size__27(m.entries))
    pushBack__32(m.entries, e.copy__())
    return ()


class Named__1(Thing__):
    __slots__ = ('name', 'args',)
    things__ = {'args': 0}

    def __init__(self, name=None, args=None):
        self.name = name
        self.args = Vec__46() if args is None else args

    def copy__(self):
        return Named__1(self.name, self.args.copy__())

    def set__(self, x):
        self.name = x.name
        self.args.set__(x.args)


# map.sk:79
def get__5(m, key):
    got__451 = which__15(m, key)
    if got__451 is None:
        return None
    i = got__451
    return at__11(m.entries, i).value


# map.sk:75
def has__8(m, key):
    return (which__14(m, key) is not None)


class Body__1(Thing__):
    __slots__ = ('steps', 'chains',)
    things__ = {'steps': 0}

    def __init__(self, steps=None, chains=False):
        self.steps = Vec__52() if steps is None else steps
        self.chains = chains

    def copy__(self):
        return Body__1(self.steps.copy__(), self.chains)

    def set__(self, x):
        self.steps.set__(x.steps)
        self.chains = x.chains


# vec.sk:7
def size__24(v):
    return v.count


# vec.sk:109
def at__24(v, i):
    return (s__452 := all__35(v)).a[s__452.o + (n__ if (n__ := i) < s__452.n else outside__(n__, s__452.n))]


# walk.sk:22
def walk__3(s, look):
    what = look(s, None)
    return ((what == 2) or ((what == 0) and inner__2(s, look)))


# tree.sk:387
def inner__1(e, look):
    u__453 = e.is_
    if (x := (u__453.v__ if u__453.tag__ == 0 else None)) is not None:
        return inner__3(x, look)
    u__454 = e.is_
    if (x := (u__454.v__ if u__454.tag__ == 1 else None)) is not None:
        return inner__4(x, look)
    u__455 = e.is_
    if (x := (u__455.v__ if u__455.tag__ == 2 else None)) is not None:
        return inner__5(x, look)
    u__456 = e.is_
    if (x := (u__456.v__ if u__456.tag__ == 3 else None)) is not None:
        return inner__6(x, look)
    u__457 = e.is_
    if (x := (u__457.v__ if u__457.tag__ == 4 else None)) is not None:
        return inner__7(x, look)
    u__458 = e.is_
    if (x := (u__458.v__ if u__458.tag__ == 5 else None)) is not None:
        return inner__8(x, look)
    u__459 = e.is_
    if (x := (u__459.v__ if u__459.tag__ == 6 else None)) is not None:
        return inner__9(x, look)
    u__460 = e.is_
    if (x := (u__460.v__ if u__460.tag__ == 7 else None)) is not None:
        return inner__10(x, look)
    u__461 = e.is_
    if (x := (u__461.v__ if u__461.tag__ == 8 else None)) is not None:
        return inner__11(x, look)
    u__462 = e.is_
    if (x := (u__462.v__ if u__462.tag__ == 9 else None)) is not None:
        return inner__12(x, look)
    u__463 = e.is_
    if (x := (u__463.v__ if u__463.tag__ == 10 else None)) is not None:
        return inner__13(x, look)
    u__464 = e.is_
    if (x := (u__464.v__ if u__464.tag__ == 11 else None)) is not None:
        return inner__14(x, look)
    u__465 = e.is_
    if (x := (u__465.v__ if u__465.tag__ == 12 else None)) is not None:
        return inner__15(x, look)
    u__466 = e.is_
    if (x := (u__466.v__ if u__466.tag__ == 13 else None)) is not None:
        return inner__16(x, look)
    u__467 = e.is_
    if (x := (u__467.v__ if u__467.tag__ == 14 else None)) is not None:
        return inner__17(x, look)
    u__468 = e.is_
    if (x := (u__468.v__ if u__468.tag__ == 15 else None)) is not None:
        return inner__18(x, look)
    fatal__1(b'sk: an Expr of none')


# map.sk:75
def has__9(m, key):
    return (which__2(m, key) is not None)


# map.sk:75
def has__10(m, key):
    return (which__15(m, key) is not None)


# map.sk:75
def has__11(m, key):
    return (which__13(m, key) is not None)


# program.sk:778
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


# vec.sk:7
def size__25(v):
    return v.count


# vec.sk:109
def at__25(v, i):
    return (s__469 := all__36(v)).a[s__469.o + (n__ if (n__ := i) < s__469.n else outside__(n__, s__469.n))]


# vec.sk:26
def room__8(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__9(v, count):
    while True:
        gives__470 = max__1(room__8(v), 4)
        break
        break
    room_ = gives__470
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, None)
    return ()


# tree.sk:116
def typeOf__5(p, s, at, letters, auto):
    u__471 = s.is_
    if (x := (u__471.v__ if u__471.tag__ == 0 else None)) is not None:
        return typeOf__6(p, x, at, letters, auto)
    u__472 = s.is_
    if (x := (u__472.v__ if u__472.tag__ == 1 else None)) is not None:
        return typeOf__7(p, x, at, letters, auto)
    u__473 = s.is_
    if (x := (u__473.v__ if u__473.tag__ == 2 else None)) is not None:
        return typeOf__8(p, x, at, letters, auto)
    u__474 = s.is_
    if (x := (u__474.v__ if u__474.tag__ == 3 else None)) is not None:
        return typeOf__9(p, x, at, letters, auto)
    u__475 = s.is_
    if (x := (u__475.v__ if u__475.tag__ == 4 else None)) is not None:
        return typeOf__10(p, x, at, letters, auto)
    u__476 = s.is_
    if (x := (u__476.v__ if u__476.tag__ == 5 else None)) is not None:
        return typeOf__11(p, x, at, letters, auto)
    u__477 = s.is_
    if (x := (u__477.v__ if u__477.tag__ == 6 else None)) is not None:
        return typeOf__12(p, x, at, letters, auto)
    fatal__1(b'sk: a Shape of none')


class StepIs__1(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = None if v__ is UNSET__ else v__

    def copy__(self):
        if self.tag__ == 4:
            return StepIs__1(4, self.v__.copy__())
        if self.tag__ == 5:
            return StepIs__1(5, self.v__.copy__())
        if self.tag__ == 6:
            return StepIs__1(6, self.v__.copy__())
        if self.tag__ == 7:
            return StepIs__1(7, self.v__.copy__())
        if self.tag__ == 8:
            return StepIs__1(8, self.v__.copy__())
        if self.tag__ == 9:
            return StepIs__1(9, self.v__.copy__())
        if self.tag__ == 13:
            return StepIs__1(13, self.v__.copy__())
        if self.tag__ == 15:
            return StepIs__1(15, self.v__.copy__())
        return StepIs__1(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


class Step__1(Thing__):
    __slots__ = ('at', 'first', 'is_',)
    things__ = {'is_': 0}

    def __init__(self, at=None, first=None, is_=None):
        self.at = at
        self.first = first
        self.is_ = StepIs__1() if is_ is None else is_

    def copy__(self):
        return Step__1(self.at, self.first, self.is_.copy__())

    def set__(self, x):
        self.at = x.at
        self.first = x.first
        self.is_.set__(x.is_)


# program.sk:693
def madeAs__2(p, name):
    if is__2(name, b'swap'):
        return b'fn(*mut T, *mut T)'
    if is__2(name, b'take'):
        return b'fn(*mut T) -> T'
    if is__2(name, b'copy'):
        return b'fn([]mut T, []T)'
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
def all__18(v):
    return part__(array__(v.items.a), 0, v.count)


# types.sk:195
def function__5(result, takes, throws_):
    t = Type__1(kind=12, name=text__2(b''), throws_=throws_)
    pushBack__1(t.of, result)
    append__10(t.of, takes)
    return theOne__1(t)


# program.sk:750
def isOneOf__1(words_, all_):
    if same__1(all_, words_):
        return True
    joint = bytesOf__(b' or ')
    if (all_.n < (n__ if (n__ := words_.n + joint.n) <= 4294967295 else over__())):
        return False
    return ((begins__1(all_, words_) and begins__1(rest__2(all_, words_.n), joint)) or ends__1(all_, words_))


# vec.sk:109
def at__26(v, i):
    return item__(all__18(v), i)


# vec.sk:7
def size__26(v):
    return v.count


# vec.sk:109
def at__27(v, i):
    return item__(all__37(v), i)


# map.sk:79
def get__6(m, key):
    got__478 = which__13(m, key)
    if got__478 is None:
        return None
    i = got__478
    return at__13(m.entries, i).value


# map.sk:57
def which__6(m, key):
    if (not (size__3(m.slots) != 0)):
        return None
    h = hash__1(key)
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__1(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__1(m.slots, at).v - 1) else over__())
        e = at__14(m.entries, i)
        if ((e.hash_ == h) and same__2(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


# types.sk:456
def relaxed__1(t, of, l):
    if ((of.kind == 8) and (t.kind != 8)):
        return relaxed__1(t, to__1(of), l)
    if (of.kind == 8):
        return relaxed__1(to__1(t), to__1(of), l)
    if ((of.kind == t.kind) and ((t.kind == 7) or (t.kind == 9))):
        if (of.changes and (not t.changes)):
            return False
        return unified__1(to__1(t), to__1(of), l)
    return unified__1(t, of, l)


# types.sk:329
def append__8(b, t):
    if (t.kind == 7):
        append__2(b, (b'*mut ' if t.changes else b'*'))
        append__8(b, to__1(t))
    elif (t.kind == 9):
        append__2(b, (b'[]mut ' if t.changes else b'[]'))
        append__8(b, to__1(t))
    elif (t.kind == 10):
        append__2(b, b'[')
        append__6(b, t.count)
        append__2(b, b']')
        append__8(b, to__1(t))
    elif (t.kind == 8):
        append__2(b, b'?')
        append__8(b, to__1(t))
    elif (t.kind == 11):
        append__2(b, b'(')
        listed__2(b, all__18(t.of))
        append__2(b, b')')
    elif (item := iterated__1(t)) is not None:
        append__2(b, b'Iter<')
        append__8(b, item)
        append__2(b, b'>')
    elif (t.kind == 12):
        append__2(b, (b'c.fn(' if isFnOfC__1(t) else b'fn('))
        listed__2(b, takes__3(t))
        if (t.count != 0):
            append__2(b, (b', ...' if (size__12(t.of) > 1) else b'...'))
        append__2(b, (b') throws' if t.throws_ else b')'))
        if (to__1(t) is not nothing__1()):
            append__2(b, b' -> ')
            append__8(b, to__1(t))
    elif (t.kind == 18):
        append__2(b, b'a function')
    else:
        append__5(b, t.name)
        if (size__12(t.of) != 0):
            append__2(b, b'<')
            listed__2(b, all__18(t.of))
            append__2(b, b'>')
    return ()


# numbers.sk:30
def append__9(b, n):
    if (n > 9):
        append__9(b, (n // 10))
    pushBack__4(b, (n__ if (n__ := 48 + (n__ if 0 <= (n__ := (n % 10)) <= 255 else over__())) <= 255 else over__()))
    return ()


# vec.sk:26
def room__9(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__10(v, count):
    while True:
        gives__479 = max__1(room__9(v), 4)
        break
        break
    room_ = gives__479
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, None)
    return ()


# map.sk:94
def find__8(m, key):
    got__480 = which__6(m, key)
    if got__480 is None:
        return None
    i = got__480
    return Field__(at__45(m.entries, i), 'value')


# map.sk:123
def add__9(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__29(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__3(m.slots) * 3) <= 4294967295 else over__())):
        grow__23(m)
    slot__8(m, e.hash_, size__29(m.entries))
    pushBack__33(m.entries, e.copy__())
    return ()


# vec.sk:7
def size__27(v):
    return v.count


# vec.sk:11
def all__19(v):
    return part__(array__(v.items.a), 0, v.count)


# types.sk:400
def which__7(l, name):
    for i in range(size__5(l.names)):
        if same__2(at__7(l.names, i).v, name):
            return i
    return None


# vec.sk:110
def at__28(v, i):
    return item__(all__4(v), i)


# vec.sk:67
def pushBack__15(v, item):
    if (v.count == room__16(v)):
        grow__24(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__481 := array__(v.items.a)).a[s__481.o + (n__ if (n__ := v.count) < s__481.n else outside__(n__, s__481.n))] = item
    v.count = ((v.count + 1) & 4294967295)
    return ()


# vec.sk:7
def size__28(v):
    return v.count


# vec.sk:11
def all__20(v):
    return part__(array__(v.items.a), 0, v.count)


# check.sk:832
def given__2(k, v, t, at, widen):
    tried__248 = some__1(v)
    got__482 = value__13(tried__248)
    if got__482 is None:
        return Error__12(0, error__16(tried__248))
    got__482
    tried__249 = fitted__1(k, v, t, widen)
    got__483 = value__29(tried__249)
    if got__483 is None:
        return Error__12(0, error__35(tried__249))
    got_ = got__483[0]
    got__484 = got_
    if got__484 is None:
        t__486 = at
        tried__250 = misfit__1(k, v, t)
        got__485 = value__3(tried__250)
        if got__485 is None:
            return Error__12(0, error__3(tried__250))
        return Error__12(0, error__22(t__486, got__485))
    return Error__12(1, got__484)


# vec.sk:113
def each__18(v):
    for i in range(size__38(v)):
        yield at__46(v, i).v


# program.sk:647
def lives__1(p, t):
    return (isRecord__1(t) and has__12(p.news, t.name))


# program.sk:1264
def isAround__1(t):
    return (((t.kind == 8) or (t.kind == 10)) or (t.kind == 11))


# program.sk:1256
def anyOf__1(all_, right):
    for t in each__15(all_):
        tried__1017 = right(t)
        got__487 = value__5(tried__1017)
        if got__487 is None:
            return Error__5(0, error__6(tried__1017))
        if got__487:
            return Error__5(1, True)
    return Error__5(1, False)


# map.sk:79
def get__7(m, key):
    got__488 = which__9(m, key)
    if got__488 is None:
        return None
    i = got__488
    return at__47(m.entries, i).value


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


# program.sk:1228
def fieldsOf__1(p, t):
    if (known_ := get__9(p.fielded, t)) is not None:
        return Error__20(1, known_)
    record = record__1(p, t.name)
    letters = Letters__1()
    for i in range(size__5(record.types)):
        put__11(letters, at__12(record.types, i).v, at__26(t.of, i).v)
    made = Fields__1()
    put__16(p.fielded, t, made)
    found = Fields__1()
    for i in range(size__6(record.fields)):
        field = at__3(record.fields, i)
        name = field.name.text
        if (get__10(found, name) is not None):
            return Error__20(0, error__18(field.name, b'% has a % already', array__([t.name, name])))
        pushBack__2(found.names, name)
        t__490 = found.types
        tried__1016 = typeOf__1(p, field, letters)
        got__489 = value__7(tried__1016)
        if got__489 is None:
            return Error__20(0, error__8(tried__1016))
        pushBack__1(t__490, got__489)
    put__16(p.fielded, t, found)
    return Error__20(1, found)


# core.sk:22
def value__24(e):
    u__491 = e
    got__492 = None
    if u__491.tag__ == 1:
        got__492 = u__491.v__
        u__491.set__(Error__20())
    return got__492


# core.sk:26
def error__30(e):
    u__493 = e
    got__494 = (u__493.v__ if u__493.tag__ == 0 else None)
    if got__494 is None:
        return 0
    return got__494


# program.sk:1293
def lacks__1(p, t):
    if (t.kind == 19):
        return Error__21(1, text__2(b'Never has none'))
    if (((t.kind == 7) or (t.kind == 12)) or (t.kind == 4)):
        return Error__21(1, filled__1(b'% is one', all__2(said__5(t))))
    if ((t.kind == 10) or (t.kind == 11)):
        for x in each__15(t.of):
            tried__1020 = lacks__1(p, x)
            got__495 = value__25(tried__1020)
            if got__495 is None:
                return Error__21(0, error__31(tried__1020))
            if (why := got__495[0]) is not None:
                return Error__21(1, why)
    if (not isRecord__1(t)):
        return Error__21(1, None)
    got__496 = get__11(p.zeros, t)
    if got__496 is not None:
        known_ = got__496[0]
        return Error__21(1, known_)
    put__17(p.zeros, t, None)
    tried__1021 = fieldsOf__1(p, t)
    got__497 = value__24(tried__1021)
    if got__497 is None:
        return Error__21(0, error__30(tried__1021))
    fields = got__497
    count = (min__1(size__5(fields.names), 1) if (t.kind == 6) else size__5(fields.names))
    for i in range(count):
        of = at__26(fields.types, i).v
        tried__1022 = lacks__1(p, of)
        got__498 = value__25(tried__1022)
        if got__498 is None:
            return Error__21(0, error__31(tried__1022))
        if (why := got__498[0]) is not None:
            while True:
                if isRecord__1(of):
                    gives__499 = why
                    break
                else:
                    gives__499 = filled__2(b'%.% is %', array__([t.name, at__7(fields.names, i).v, said__5(of)]))
                    break
                break
            all_ = gives__499
            put__17(p.zeros, t, all_)
            return Error__21(1, all_)
    return Error__21(1, None)


# core.sk:22
def value__25(e):
    u__500 = e
    got__501 = None
    if u__500.tag__ == 1:
        got__501 = (u__500.v__,)
        u__500.set__(Error__21())
    return got__501


# core.sk:26
def error__31(e):
    u__502 = e
    got__503 = (u__502.v__ if u__502.tag__ == 0 else None)
    if got__503 is None:
        return 0
    return got__503


# vec.sk:7
def size__29(v):
    return v.count


# vec.sk:11
def all__21(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:11
def all__22(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:109
def at__29(v, i):
    return item__(all__38(v), i)


# vec.sk:109
def at__30(v, i):
    return item__(all__39(v), i)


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


# vec.sk:7
def size__30(v):
    return v.count


# types.sk:293
def isOpen__1(t):
    if (t.kind == 13):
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
        gives__504 = max__1(room__10(v), 4)
        break
        break
    room_ = gives__504
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, None)
    return ()


# vec.sk:7
def size__31(v):
    return v.count


# vec.sk:11
def all__23(v):
    return part__(array__(v.items.a), 0, v.count)


# map.sk:131
def put__15(m, key, value):
    if (at := find__12(m, key)) is not None:
        at.v = value
    else:
        add__13(m, Keyed__9(key, value, hash__4(key)))
    return ()


# program.sk:1213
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


# program.sk:1620
def keepsSound__1(p, t, at):
    record = record__1(p, t.name)
    tried__1045 = keptBy__1(p, record)
    got__505 = value__30(tried__1045)
    if got__505 is None:
        return Error__1(0, error__36(tried__1045))
    kept = got__505
    for i in range(size__12(t.of)):
        if has__13(kept, at__12(record.types, i).v):
            of = at__26(t.of, i).v
            tried__1046 = isShort__1(p, of)
            got__506 = value__5(tried__1046)
            if got__506 is None:
                return Error__1(0, error__6(tried__1046))
            if (got__506 and (not (is__2(t.name, b'CPtr') and (layout__1(p, of) is not None)))):
                t__510 = at
                t__511 = array__([b"a % keeps no %: a pointer is a parameter's or a local's, ", b'and %'])
                t__508 = keeperOf__1(p, t, of)
                t__509 = said__5(of)
                tried__1047 = why__1(p, of)
                got__507 = value__3(tried__1047)
                if got__507 is None:
                    return Error__1(0, error__3(tried__1047))
                return Error__1(0, error__20(t__510, t__511, array__([t__508, t__509, got__507])))
            while True:
                if p.gc:
                    tried__1048 = ends__3(p, of)
                    got__513 = value__5(tried__1048)
                    if got__513 is None:
                        return Error__1(0, error__6(tried__1048))
                    gives__512 = got__513
                    break
                else:
                    tried__1049 = isOwner__1(p, of)
                    got__514 = value__5(tried__1049)
                    if got__514 is None:
                        return Error__1(0, error__6(tried__1049))
                    gives__512 = got__514
                    break
                break
            ends_ = gives__512
            if (ends_ and (not is__2(t.name, b'Ref'))):
                name = keeperOf__1(p, t, of)
                return Error__1(0, error__20(at, array__([b'a % destroys none of what is in it: no % of %, which is ', b'an owner']), array__([name, name, said__5(of)])))
            tried__1050 = sound__2(p, of, at, isBehind__1(t.name))
            got__515 = value__1(tried__1050)
            if got__515 is None:
                return Error__1(0, error__1(tried__1050))
    return Error__1(1, ())


# vec.sk:98
def append__10(v, items):
    count = (n__ if (n__ := v.count + items.n) <= 4294967295 else over__())
    if (count > room__1(v)):
        grow__1(v, count)
    copy__(part__(array__(v.items.a), v.count, items.n), items)
    v.count = count
    return ()


# program.sk:1496
def destroyOf__1(p, t):
    got__516 = get__3(p.functions, text__2(b'destroy'))
    if got__516 is None:
        return None
    fns = got__516
    for f in each__8(fns.of):
        if (size__12(f.params) == 1):
            to_ = at__5(f.params, 0).v
            if (((to_.kind == 7) and to_.changes) and isRecord__1(to__1(to_))):
                if same__2(to__1(to_).name, t.name):
                    return f
    return None


class Scope__1(Thing__):
    __slots__ = ('of',)
    things__ = {'of': 0}

    def __init__(self, of=None):
        self.of = Vec__36() if of is None else of

    def copy__(self):
        return Scope__1(self.of.copy__())

    def set__(self, x):
        self.of.set__(x.of)


# vec.sk:67
def pushBack__16(v, item):
    if (v.count == room__17(v)):
        grow__25(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__517 := array__(v.items.a)).a[s__517.o + (n__ if (n__ := v.count) < s__517.n else outside__(n__, s__517.n))] = item
    v.count = ((v.count + 1) & 4294967295)
    return ()


# vec.sk:110
def at__31(v, i):
    return item__(all__40(v), i)


# check.sk:120
def isParameter__1(p, t, name):
    tried__209 = isOwner__1(p, t)
    got__518 = value__5(tried__209)
    if got__518 is None:
        return Error__1(0, error__6(tried__209))
    if got__518:
        return Error__1(0, error__17(name, b'a % is not copied: a parameter is a pointer to it', said__5(t)))
    return Error__1(1, ())


# check.sk:213
def declared__1(k, at, given_):
    name = at.text
    if is__2(name, b'_'):
        tried__214 = sound__1(k.p, given_, at)
        got__519 = value__1(tried__214)
        if got__519 is None:
            return Error__22(0, error__1(tried__214))
        unread = variable__1(name, given_, at, depth__2(k))
        unread.read = True
        return Error__22(1, unread)
    if (find__13(k, name) is not None):
        return Error__22(0, error__17(at, b'% is there already', name))
    if shadows__1(k.p, at):
        return Error__22(0, error__17(at, b"% is a global's name", name))
    if (labelOf__1(k, name) is not None):
        return Error__22(0, error__17(at, b'% is the name of a block around this', name))
    if ((given_.kind == 15) or (given_.kind == 16)):
        return Error__22(0, error__18(at, b'% is given its type: %: T = ...', array__([name, name])))
    if (given_.kind == 19):
        return Error__22(0, error__17(at, b'this gives nothing to name %', name))
    t = (int__1(2) if (given_.kind == 14) else given_)
    tried__215 = sound__1(k.p, t, at)
    got__520 = value__1(tried__215)
    if got__520 is None:
        return Error__22(0, error__1(tried__215))
    k.count = (n__ if (n__ := k.count + 1) <= 4294967295 else over__())
    made = variable__1(name, t, at, depth__2(k))
    made.number = k.count
    pushBack__10(at__48(k.scopes, (n__ if 0 <= (n__ := size__39(k.scopes) - 1) else over__())).v.of, made)
    return Error__22(1, made)


# core.sk:22
def value__26(e):
    u__521 = e
    got__522 = None
    if u__521.tag__ == 1:
        got__522 = u__521.v__
        u__521.set__(Error__22())
    return got__522


# core.sk:26
def error__32(e):
    u__523 = e
    got__524 = (u__523.v__ if u__523.tag__ == 0 else None)
    if got__524 is None:
        return 0
    return got__524


# check.sk:131
def wholeOf__1(k, t, body):
    got__525 = k.of
    if got__525 is None:
        return Error__1(1, ())
    x = got__525
    f = x.fn_
    got__526 = at__31(f.names, 0).v
    if got__526 is None:
        return Error__1(1, ())
    first = got__526
    name = first.text
    tried__210 = fieldsOf__1(k.p, t)
    got__527 = value__24(tried__210)
    if got__527 is None:
        return Error__1(0, error__30(tried__210))
    fields = got__527
    left = Vec__2()
    for i in range(size__5(fields.names)):
        tried__211 = lacks__1(k.p, at__26(fields.types, i).v)
        got__528 = value__25(tried__211)
        if got__528 is None:
            return Error__1(0, error__31(tried__211))
        if (got__528[0] is not None):
            pushBack__2(left, at__7(fields.names, i).v)
    if (not (size__5(left) != 0)):
        return Error__1(1, ())
    t__529 = f.throws_
    if t__529:
        tried__212 = ends__3(k.p, t)
        got__530 = value__5(tried__212)
        if got__530 is None:
            return Error__1(0, error__6(tried__212))
        t__529 = got__530
    if t__529:
        return Error__1(0, error__20(f.at, array__([b'a construct of a % throws nothing: what is half made would ', b'end, and % is none yet']), array__([said__5(t), at__12(left, 0).v])))
    tried__213 = lacks__1(k.p, t)
    got__531 = value__25(tried__213)
    if got__531 is None:
        return Error__1(0, error__31(tried__213))
    lacks_ = orElse__1(got__531[0], text__2(b''))
    for i in range(size__24(body.steps)):
        if (size__5(left) != 0):
            s = at__24(body.steps, i)
            while True:
                u__532 = s.is_
                if (of := (u__532.v__ if u__532.tag__ == 12 else None)) is not None:
                    if is__2(of.op, b'='):
                        u__533 = of.to.is_
                        if (field := (u__533.v__ if u__533.tag__ == 6 else None)) is not None:
                            u__534 = field.of.is_
                            if (to_ := (u__534.v__ if u__534.tag__ == 13 else None)) is not None:
                                if same__2(to_.name, name):
                                    if (not mentions__1(of.value, name)):
                                        t__536 = left
                                        def make__535(y):
                                            return (not same__2(y.v, field.name))
                                        only__1(t__536, make__535)
                                        break
                if (mentions__2(s, name) or mentions__2(s, None)):
                    return Error__1(0, error__20(s.first, array__([b'%.% is said before this: it is of zeros, and % has ', b'none']), array__([name, at__12(left, 0).v, lacks_])))
                break
    if (size__5(left) != 0):
        return Error__1(0, error__18(f.at, b'this construct never says %.%, which there are no zeros of: %', array__([name, at__12(left, 0).v, lacks_])))
    return Error__1(1, ())


# vec.sk:18
def all__24(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:98
def append__11(v, items):
    count = (n__ if (n__ := v.count + items.n) <= 4294967295 else over__())
    if (count > room__11(v)):
        grow__12(v, count)
    copy__(part__(array__(v.items.a), v.count, items.n), items)
    v.count = count
    return ()


# steps.sk:11
def block___1(k, b, to_):
    enter__1(k)
    leaves = False
    chosen_ = False
    for i in range(size__24(b.steps)):
        s = at__24(b.steps, i)
        if chosen_:
            tried__1094 = pass__1(k, s, to_)
            got__537 = value__1(tried__1094)
            if got__537 is None:
                return Error__5(0, error__1(tried__1094))
        elif leaves:
            return Error__5(0, error__10(s.first, b'nothing comes here'))
        else:
            tried__1095 = step___1(k, s, s.at)
            got__538 = value__31(tried__1095)
            if got__538 is None:
                return Error__5(0, error__37(tried__1095))
            done = got__538
            append__13(to_, all__26(k.ahead))
            clear__3(k.ahead)
            pushBack__19(to_, done.act.copy__())
            leaves = done.leaves
            chosen_ = (leaves and isWhen__1(s))
    tried__1096 = leave__2(k)
    got__539 = value__1(tried__1096)
    if got__539 is None:
        return Error__5(0, error__1(tried__1096))
    return Error__5(1, leaves)


# vec.sk:113
def each__19(v):
    for i in range(size__40(v)):
        yield at__49(v, i).v


# check.sk:335
def outlives__1(k, x):
    tried__219 = isFunctional__1(k.p, x.t)
    got__540 = value__5(tried__219)
    if got__540 is None:
        return Error__1(0, error__6(tried__219))
    calls = got__540
    seen = Vec__40()
    todo = Vec__40()
    add__14(todo, x.held)
    got__541 = k.of
    if got__541 is None:
        return Error__1(1, ())
    of = got__541
    yielded = ((x.depth == 0) and is__2(x.what, b'yielded'))
    t__542 = calls
    if t__542:
        tried__220 = isShort__1(k.p, x.t)
        got__543 = value__5(tried__220)
        if got__543 is None:
            return Error__1(0, error__6(tried__220))
        t__542 = (not got__543)
    what = filled__1((b'a function %' if t__542 else b'a pointer %'), all__2(x.what))
    while (size__34(todo) != 0):
        got__544 = pop__3(todo)
        if got__544 is None:
            return Error__1(1, ())
        h = got__544
        deep = h.of.depth
        while True:
            if contains__1(seen, h.copy__()):
                break
            pushBack__17(seen, h.copy__())
            if ((h.how == 0) and ((n__ if -2147483648 <= (n__ := deep) <= 2147483647 else over__()) > x.depth)):
                if (yielded and of.fn_.yields):
                    of.near = True
                else:
                    pushBack__34(k.p.late, Late__1(x.t, None, of, x.at, filled__2(b'%: it may be to %, which ends before that', array__([what, h.of.name]))))
            if ((h.how == 3) and ((n__ if -2147483648 <= (n__ := deep) <= 2147483647 else over__()) > x.depth)):
                if (by := h.of.turns) is not None:
                    if yielded:
                        pushBack__9(by.after, of)
                    else:
                        turn__1(k, by, x.at, what, x.t)
            if (h.how == 2):
                if (calls and ((n__ if -2147483648 <= (n__ := deep) <= 2147483647 else over__()) > x.depth)):
                    return Error__1(0, error__19(x.at, array__([b'%: it goes through what is of this block, which ', b'ends before that']), what))
                append__12(todo, all__25(h.of.holds))
            if (h.how == 1):
                kept = (h.of.param and (((x.depth < 0) and (not isTrusted__1(k, h.of))) or ((x.depth < (n__ if -2147483648 <= (n__ := deep) <= 2147483647 else over__())) and isWithin__1(x, h.of))))
                if kept:
                    return Error__1(0, error__20(x.at, array__([b'%: it is one that % was given with, and is not ', b'kept past the call']), array__([what, h.of.name])))
                append__12(todo, all__25(h.of.holds))
            break
    return Error__1(1, ())


# vec.sk:113
def each__20(v):
    for i in range(size__41(v)):
        yield at__50(v, i).copy__()


# check.sk:478
def called__1(k, x):
    seen = Vec__40()
    todo = Vec__40()
    add__14(todo, x.held)
    while (size__34(todo) != 0):
        got__545 = pop__3(todo)
        if got__545 is None:
            return Error__1(1, ())
        h = got__545
        of = Hold__1(0, h.of)
        if (not contains__1(seen, of.copy__())):
            pushBack__17(seen, of.copy__())
            append__12(todo, all__25(h.of.holds))
            t__546 = h.of.throws_
            if not t__546:
                t__547 = h.of.param
                if t__547:
                    tried__224 = isFunctional__1(k.p, h.of.t)
                    got__548 = value__5(tried__224)
                    if got__548 is None:
                        return Error__1(0, error__6(tried__224))
                    t__547 = got__548
                t__546 = t__547
            if t__546:
                return Error__1(0, error__19(x.at, array__([b'a % may call this as it ends, and it may throw: ', b'nobody is there to take an error']), said__5(x.t)))
    return Error__1(1, ())


# vec.sk:86
def pop__2(v):
    if (not (v.count != 0)):
        return None
    v.count = (n__ if 0 <= (n__ := v.count - 1) else over__())
    return (s__549 := array__(v.items.a)).a[s__549.o + (n__ if (n__ := v.count) < s__549.n else outside__(n__, s__549.n))]


# vec.sk:113
def each__21(v):
    for i in range(size__42(v)):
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


# program.sk:1366
def nobodys__1(p, t):
    if (t.kind == 7):
        return Error__5(1, has__3(p.heap, to__1(t)))
    if (((t.kind == 9) or (t.kind == 4)) or (t.kind == 12)):
        return Error__5(1, False)
    while True:
        if isRecord__1(t):
            tried__1028 = fieldsOf__1(p, t)
            got__551 = value__24(tried__1028)
            if got__551 is None:
                return Error__5(0, error__30(tried__1028))
            gives__550 = got__551.types
            break
        else:
            gives__550 = t.of
            break
        break
    all_ = gives__550
    t__554 = all_
    def make__552(x):
        tried__1029 = nobodys__1(p, x)
        got__553 = value__5(tried__1029)
        if got__553 is None:
            return Error__5(0, error__6(tried__1029))
        return Error__5(1, (not got__553))
    tried__1030 = anyOf__1(t__554, make__552)
    got__555 = value__5(tried__1030)
    if got__555 is None:
        return Error__5(0, error__6(tried__1030))
    return Error__5(1, (not got__555))


# map.sk:53
def size__32(m):
    return size__43(m.entries)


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


# vec.sk:109
def at__32(v, i):
    return (s__556 := all__41(v)).a[s__556.o + (n__ if (n__ := i) < s__556.n else outside__(n__, s__556.n))]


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


# vec.sk:7
def size__33(v):
    return v.count


# vec.sk:109
def at__33(v, i):
    return item__(all__42(v), i)


class DoYield__1(Thing__):
    __slots__ = ('value',)
    things__ = {}

    def __init__(self, value=None):
        self.value = value

    def copy__(self):
        return DoYield__1(self.value)

    def set__(self, x):
        self.value = x.value


# types.sk:220
def iterOf__1(item):
    put = function__5(boolean__1(), array__([item]), False)
    return function__5(nothing__1(), array__([put]), False)


# map.sk:57
def which__9(m, key):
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


# vec.sk:18
def all__25(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:98
def append__12(v, items):
    count = (n__ if (n__ := v.count + items.n) <= 4294967295 else over__())
    if (count > room__18(v)):
        grow__26(v, count)
    copyThings__(part__(array__(v.items.a), v.count, items.n), items, Hold__1.copy__, 0)
    v.count = count
    return ()


# vec.sk:7
def size__34(v):
    return v.count


# vec.sk:86
def pop__3(v):
    if (not (v.count != 0)):
        return None
    v.count = (n__ if 0 <= (n__ := v.count - 1) else over__())
    return (s__557 := array__(v.items.a)).a[s__557.o + (n__ if (n__ := v.count) < s__557.n else outside__(n__, s__557.n))].copy__()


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
def pushBack__17(v, item):
    if (v.count == room__18(v)):
        grow__26(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__558 = item.copy__()
    (s__559 := array__(v.items.a)).a[s__559.o + (n__ if (n__ := v.count) < s__559.n else outside__(n__, s__559.n))].set__(t__558)
    v.count = ((v.count + 1) & 4294967295)
    return ()


# errors.sk:138
def flies__1(e, t):
    if (not (size__44(e.flying) != 0)):
        return Error__5(1, False)
    if (known_ := get__7(e.flown, t)) is not None:
        return Error__5(1, known_)
    seen = Map__10()
    todo = Vec__1()
    put__12(seen, t, True)
    pushBack__1(todo, t)
    is_ = False
    while ((size__12(todo) != 0) and (not is_)):
        got__560 = pop__5(todo)
        if got__560 is None:
            fatal__1(b'shiton: nothing to look at')
        of_ = got__560
        is_ = has__4(e.flying, of_)
        while True:
            if isRecord__1(of_):
                tried__234 = fieldsOf__1(e.p, of_)
                got__562 = value__24(tried__234)
                if got__562 is None:
                    return Error__5(0, error__30(tried__234))
                gives__561 = got__562.types
                break
            else:
                gives__561 = of_.of
                break
            break
        more = gives__561
        if (of_.kind != 12):
            for x in each__15(more):
                if (not has__4(seen, x)):
                    put__12(seen, x, True)
                    pushBack__1(todo, x)
    put__12(e.flown, t, is_)
    return Error__5(1, is_)


# map.sk:94
def find__9(m, key):
    got__563 = which__9(m, key)
    if got__563 is None:
        return None
    i = got__563
    return Field__(at__52(m.entries, i), 'value')


class Keyed__10(Thing__):
    __slots__ = ('key', 'value', 'hash_',)
    things__ = {}

    def __init__(self, key=None, value=False, hash_=0):
        self.key = key
        self.value = value
        self.hash_ = hash_

    def copy__(self):
        return Keyed__10(self.key, self.value, self.hash_)

    def set__(self, x):
        self.key = x.key
        self.value = x.value
        self.hash_ = x.hash_


# types.sk:47
def hash__4(t):
    return hash__5(t.id_)


# map.sk:123
def add__10(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__45(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__3(m.slots) * 3) <= 4294967295 else over__())):
        grow__27(m)
    slot__9(m, e.hash_, size__45(m.entries))
    pushBack__35(m.entries, e.copy__())
    return ()


# map.sk:57
def which__10(m, key):
    if (not (size__3(m.slots) != 0)):
        return None
    h = hash__5(key)
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__1(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__1(m.slots, at).v - 1) else over__())
        e = at__53(m.entries, i)
        if ((e.hash_ == h) and same__6(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


# map.sk:94
def find__10(m, key):
    got__564 = which__10(m, key)
    if got__564 is None:
        return None
    i = got__564
    return Field__(at__54(m.entries, i), 'value')


class Keyed__11(Thing__):
    __slots__ = ('key', 'value', 'hash_',)
    things__ = {}

    def __init__(self, key=0, value=False, hash_=0):
        self.key = key
        self.value = value
        self.hash_ = hash_

    def copy__(self):
        return Keyed__11(self.key, self.value, self.hash_)

    def set__(self, x):
        self.key = x.key
        self.value = x.value
        self.hash_ = x.hash_


# map.sk:18
def hash__5(n):
    h = (((n ^ (n >> 16)) * 2654435761) & 4294967295)
    return (h ^ (h >> 15))


# map.sk:123
def add__11(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__46(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__3(m.slots) * 3) <= 4294967295 else over__())):
        grow__28(m)
    slot__10(m, e.hash_, size__46(m.entries))
    pushBack__36(m.entries, e.copy__())
    return ()


# types.sk:157
def one__1(kind, of, changes):
    t = Type__1(kind=kind, name=text__2(b''), changes=changes)
    pushBack__1(t.of, of)
    return theOne__1(t)


# check.sk:205
def variable__1(name, t, at, depth_):
    return Var__1(name=name, t=t, at=at, depth=depth_)


# vec.sk:26
def room__11(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__12(v, count):
    while True:
        gives__565 = max__1(room__11(v), 4)
        break
        break
    room_ = gives__565
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, None)
    return ()


# types.sk:186
def compound__1(kind, name, of):
    t = Type__1(kind=kind, name=name)
    append__10(t.of, of)
    return theOne__1(t)


# vec.sk:67
def pushBack__18(v, item):
    if (v.count == room__19(v)):
        grow__29(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__566 := array__(v.items.a)).a[s__566.o + (n__ if (n__ := v.count) < s__566.n else outside__(n__, s__566.n))] = item
    v.count = ((v.count + 1) & 4294967295)
    return ()


# errors.sk:724
def steps__1(e, all_):
    was = Vec__37()
    swap__(was, all_, 0)
    for i in range(size__47(was)):
        tried__391 = step___2(e, at__55(was, i), at__55(was, i).at, all_)
        got__567 = value__1(tried__391)
        if got__567 is None:
            return Error__1(0, error__1(tried__391))
    return Error__1(1, ())


# vec.sk:86
def pop__4(v):
    if (not (v.count != 0)):
        return None
    v.count = (n__ if 0 <= (n__ := v.count - 1) else over__())
    return (s__568 := array__(v.items.a)).a[s__568.o + (n__ if (n__ := v.count) < s__568.n else outside__(n__, s__568.n))]


class DoReturn__1(Thing__):
    __slots__ = ('value',)
    things__ = {}

    def __init__(self, value=None):
        self.value = value

    def copy__(self):
        return DoReturn__1(self.value)

    def set__(self, x):
        self.value = x.value


# errors.sk:291
def right__1(t, v, at):
    of_ = orElse__6(v, asValue__1(kUnit__1(), nothing__1(), at))
    made = VWhole__1()
    pushBack__37(made.which, Which__1(text__2(b'got'), 1))
    return with__1(asValue__1(kWhole__1(made), t, at), of_)


# typed.sk:905
def asAct__1(of, at):
    return Act__1(at, Do__1(8, of.copy__()))


# vec.sk:67
def pushBack__19(v, item):
    if (v.count == room__20(v)):
        grow__30(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__569 = item.copy__()
    (s__570 := array__(v.items.a)).a[s__570.o + (n__ if (n__ := v.count) < s__570.n else outside__(n__, s__570.n))].set__(t__569)
    v.count = ((v.count + 1) & 4294967295)
    return ()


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


# errors.sk:256
def number___1(n, at):
    return constant__1(num__1(n), int__1(2), at)


# typed.sk:923
def asAct__2(of, at):
    return Act__1(at, Do__1(11, of.copy__()))


# vec.sk:18
def all__26(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:98
def append__13(v, items):
    count = (n__ if (n__ := v.count + items.n) <= 4294967295 else over__())
    if (count > room__20(v)):
        grow__30(v, count)
    copyThings__(part__(array__(v.items.a), v.count, items.n), items, Act__1.copy__, 0)
    v.count = count
    return ()


class Map__18(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__53() if entries is None else entries
        self.slots = Vec__3() if slots is None else slots

    def copy__(self):
        return Map__18(self.entries.copy__(), self.slots.copy__())

    def set__(self, x):
        self.entries.set__(x.entries)
        self.slots.set__(x.slots)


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


# go.sk:68
def say__3(g, what):
    b = Vec__5()
    for unread__571 in range(g.deep):
        pushBack__4(b, 9)
    append__5(b, what)
    pushBack__2(g.lines, text__1(all__1(b)))
    return ()


class Error__13(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        return Error__13(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


# out.sk:114
def noWayIn__1(name):
    return error__10(placeOf__1(name, 1), b'no way in: a program has an @export_c(main) before its main')


# go.sk:90
def once__1(g, name):
    count = (n__ if (n__ := orElse__2(get__12(g.counts, name), 0) + 1) <= 4294967295 else over__())
    put__14(g.counts, name, count)
    return filled__2(b'%__%', array__([name, said__4(num__2(count))]))


# vec.sk:67
def pushBack__20(v, item):
    if (v.count == room__21(v)):
        grow__31(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__572 = item.copy__()
    (s__573 := array__(v.items.a)).a[s__573.o + (n__ if (n__ := v.count) < s__573.n else outside__(n__, s__573.n))].set__(t__572)
    v.count = ((v.count + 1) & 4294967295)
    return ()


# vec.sk:18
def all__27(v):
    return part__(array__(v.items.a), 0, v.count)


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


# out.sk:137
def given__3(of, i):
    names = of.fn_.names
    if (not (size__26(names) != 0)):
        return at__56(of.vars_, i).v
    if (i == size__26(names)):
        return of.why
    if (at := at__31(names, i).v) is not None:
        for x in each__22(of.vars_):
            if same__2(x.name, at.text):
                return x
    return None


# vec.sk:67
def pushBack__21(v, item):
    if (v.count == room__22(v)):
        grow__32(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__574 := array__(v.items.a)).a[s__574.o + (n__ if (n__ := v.count) < s__574.n else outside__(n__, s__574.n))] = item
    v.count = ((v.count + 1) & 4294967295)
    return ()


# vec.sk:18
def all__28(v):
    return part__(array__(v.items.a), 0, v.count)


# go.sk:1107
def heads__1(g, vars_, types):
    b = Vec__5()
    for i in range(types.n):
        append__2(b, (b'' if (i == 0) else b', '))
        name = text__2(b'_')
        if (x := vars_.a[vars_.o + (n__ if (n__ := i) < vars_.n else outside__(n__, vars_.n))]) is not None:
            name = local__2(g, x)
        append__5(b, name)
        append__2(b, b' ')
        t__576 = b
        tried__699 = goType__1(g, types.a[types.o + (n__ if (n__ := i) < types.n else outside__(n__, types.n))])
        got__575 = value__3(tried__699)
        if got__575 is None:
            return Error__3(0, error__3(tried__699))
        append__5(t__576, got__575)
    return Error__3(1, text__1(all__1(b)))


# go.sk:106
def goType__1(g, t):
    if (known_ := get__13(g.types, t)) is not None:
        return Error__3(1, known_)
    tried__535 = typeAs__1(g, t)
    got__577 = value__3(tried__535)
    if got__577 is None:
        return Error__3(0, error__3(tried__535))
    made = got__577
    put__18(g.types, t, made)
    return Error__3(1, made)


# go.sk:1125
def resulting__1(g, t):
    if (t.kind == 19):
        return Error__3(1, text__2(b''))
    tried__700 = goType__1(g, t)
    got__578 = value__3(tried__700)
    if got__578 is None:
        return Error__3(0, error__3(tried__700))
    return Error__3(1, filled__2(b' %', array__([got__578])))


# out.sk:90
def fileOf__1(path):
    name = NONE__
    for part_ in split__1(all__2(path), 47):
        name = part_
    return text__1(name)


# go.sk:80
def say__4(g, what, of):
    say__3(g, filled__2(what, of))
    return ()


# vec.sk:113
def each__22(v):
    for i in range(size__48(v)):
        yield at__56(v, i).v


# go.sk:493
def local__2(g, x):
    got__579 = x.called
    if got__579 is None:
        return own__1(g, x.name)
    return got__579


# go.sk:1268
def ending__1(g, vars_, all_):
    b = Vec__5()
    i = vars_.n
    while (i != 0):
        i = (n__ if 0 <= (n__ := i - 1) else over__())
        tried__718 = ends__3(g.p, vars_.a[vars_.o + (n__ if (n__ := i) < vars_.n else outside__(n__, vars_.n))].t)
        got__580 = value__5(tried__718)
        if got__580 is None:
            return Error__1(0, error__6(tried__718))
        if got__580:
            append__2(b, (b'' if (size__2(b) == 0) else b'; '))
            name = local__2(g, vars_.a[vars_.o + (n__ if (n__ := i) < vars_.n else outside__(n__, vars_.n))])
            append__5(b, filled__2(b'%(&%)', array__([ender__1(g, vars_.a[vars_.o + (n__ if (n__ := i) < vars_.n else outside__(n__, vars_.n))].t), name])))
    if (not (size__2(b) != 0)):
        tried__719 = steps__3(g, all_)
        got__581 = value__1(tried__719)
        if got__581 is None:
            return Error__1(0, error__1(tried__719))
        return Error__1(1, ())
    say__1(g, b'for range ending__(func() { % }) {', text__1(all__1(b)))
    g.deep = (n__ if (n__ := g.deep + 1) <= 4294967295 else over__())
    tried__720 = steps__3(g, all_)
    got__582 = value__1(tried__720)
    if got__582 is None:
        return Error__1(0, error__1(tried__720))
    g.deep = (n__ if 0 <= (n__ := g.deep - 1) else over__())
    say__2(g, b'}')
    return Error__1(1, ())


# go.sk:1088
def lastly__1(g, t):
    if (t.kind == 19):
        return ()
    if (size__5(g.lines) != 0):
        last = all__2(at__12(g.lines, (n__ if 0 <= (n__ := size__5(g.lines) - 1) else over__())).v)
        if begins__2(rest__2(last, min__1(g.deep, last.n)), b'return '):
            return ()
    if (t is nothing__1()):
        say__2(g, b'return struct{}{}')
        return ()
    say__2(g, b'panic("nothing comes here")')
    return ()


# go.sk:96
def own__1(g, name):
    if has__12(g.words, name):
        return filled__2(b'%__', array__([name]))
    return name


# go.sk:211
def ender__1(g, t):
    if (known_ := get__13(g.enders, t)) is not None:
        return known_
    name = once__1(g, text__2(b'end'))
    put__18(g.enders, t, name)
    pushBack__20(g.todo, Todo__1(name, None, t, None))
    return name


# program.sk:1477
def ends__3(p, t):
    if isAround__1(t):
        t__584 = t.of
        def make__583(x):
            return ends__3(p, x)
        return anyOf__1(t__584, make__583)
    if (not isRecord__1(t)):
        return Error__5(1, False)
    if (known_ := get__7(p.ending, t)) is not None:
        return Error__5(1, known_)
    put__12(p.ending, t, False)
    t__585 = (destroyOf__1(p, t) is not None)
    if not t__585:
        tried__841 = fieldsOf__1(p, t)
        got__586 = value__24(tried__841)
        if got__586 is None:
            return Error__5(0, error__30(tried__841))
        t__588 = got__586.types
        def make__587(x):
            return ends__3(p, x)
        tried__842 = anyOf__1(t__588, make__587)
        got__589 = value__5(tried__842)
        if got__589 is None:
            return Error__5(0, error__6(tried__842))
        t__585 = got__589
    is_ = t__585
    put__12(p.ending, t, is_)
    return Error__5(1, is_)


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


# core.sk:182
def each__23(s):
    for i in range(s.n):
        yield s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))]


# python.sk:127
def once__2(y, name):
    count = (n__ if (n__ := orElse__2(get__12(y.counts, name), 0) + 1) <= 4294967295 else over__())
    put__14(y.counts, name, count)
    return filled__2(b'%__%', array__([name, said__4(num__2(count))]))


# vec.sk:67
def pushBack__22(v, item):
    if (v.count == room__23(v)):
        grow__33(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__590 = item.copy__()
    (s__591 := array__(v.items.a)).a[s__591.o + (n__ if (n__ := v.count) < s__591.n else outside__(n__, s__591.n))].set__(t__590)
    v.count = ((v.count + 1) & 4294967295)
    return ()


# vec.sk:18
def all__29(v):
    return part__(array__(v.items.a), 0, v.count)


# python.sk:349
def box__1(y, steps):
    for i in range(steps.n):
        box__2(y, steps.a[steps.o + (n__ if (n__ := i) < steps.n else outside__(n__, steps.n))])
    return ()


# python.sk:1229
def heads__2(y, vars_):
    names = Vec__2()
    for i in range(vars_.n):
        if (x := vars_.a[vars_.o + (n__ if (n__ := i) < vars_.n else outside__(n__, vars_.n))]) is not None:
            pushBack__2(names, target__1(y, x))
        else:
            pushBack__2(names, named__3(y, b'unread'))
    for i in range(vars_.n):
        if (x := vars_.a[vars_.o + (n__ if (n__ := i) < vars_.n else outside__(n__, vars_.n))]) is not None:
            boxes__1(y, x)
    return listed__1(all__8(names))


# python.sk:1374
def steps__2(y, all_):
    for i in range(all_.n):
        around = Vec__36()
        swap__(around, y.fresh, 0)
        y.at = all_.a[all_.o + (n__ if (n__ := i) < all_.n else outside__(n__, all_.n))].at
        tried__395 = does__1(y, all_.a[all_.o + (n__ if (n__ := i) < all_.n else outside__(n__, all_.n))])
        got__592 = value__1(tried__395)
        if got__592 is None:
            return Error__1(0, error__1(tried__395))
        swap__(around, y.fresh, 0)
        for x in each__22(around):
            tried__396 = ends__3(y.p, x.t)
            got__593 = value__5(tried__396)
            if got__593 is None:
                return Error__1(0, error__6(tried__396))
            if got__593:
                tried__397 = ending__2(y, all__24(around), rest__4(all_, (n__ if (n__ := i + 1) <= 4294967295 else over__())))
                got__594 = value__1(tried__397)
                if got__594 is None:
                    return Error__1(0, error__1(tried__397))
                return Error__1(1, ())
    return Error__1(1, ())


# python.sk:115
def say__5(y, what):
    say__8(y, text__2(what))
    return ()


# python.sk:1246
def framed__1(y):
    lines = Vec__2()
    swap__(lines, y.lines, 0)
    if (size__5(y.frame.outer) != 0):
        say__7(y, b'nonlocal %', listed__1(all__8(y.frame.outer)))
    append__7(y.lines, all__8(lines))
    if (not (size__5(lines) != 0)):
        say__5(y, b'pass')
    return ()


# python.sk:117
def say__6(y, what, of):
    say__8(y, filled__2(what, of))
    return ()


# python.sk:116
def say__7(y, what, of):
    say__8(y, filled__2(what, array__([of])))
    return ()


# python.sk:196
def zero__1(y, t):
    kind = t.kind
    if (kind == 2):
        return Error__3(1, text__2(b'False'))
    if (kind == 3):
        return Error__3(1, text__2(b'()'))
    if (kind == 0):
        return Error__3(1, text__2(b'0'))
    if (kind == 9):
        return Error__3(1, text__2(b'NONE__'))
    if (kind == 11):
        all_ = Vec__2()
        for x in each__15(t.of):
            t__596 = all_
            tried__1060 = zero__1(y, x)
            got__595 = value__3(tried__1060)
            if got__595 is None:
                return Error__3(0, error__3(tried__1060))
            pushBack__2(t__596, got__595)
        return Error__3(1, filled__2(b'(%)', array__([listed__1(all__8(all_))])))
    if (kind == 10):
        count = said__4(num__2(t.count))
        if isByte__1(to__1(t)):
            return Error__3(1, filled__2(b'bytearray(%)', array__([count])))
        form = (b'[% for _ in range(%)]' if hasThings__1(to__1(t)) else b'[%] * %')
        t__598 = form
        tried__1061 = zero__1(y, to__1(t))
        got__597 = value__3(tried__1061)
        if got__597 is None:
            return Error__3(0, error__3(tried__1061))
        return Error__3(1, filled__2(t__598, array__([got__597, count])))
    if ((kind == 5) and is__2(t.name, b'Array')):
        return Error__3(1, text__2((b'Array__(bytearray())' if isByte__1(to__1(t)) else b'Array__([])')))
    if isThing__1(t):
        tried__1062 = class__1(y, t)
        got__599 = value__3(tried__1062)
        if got__599 is None:
            return Error__3(0, error__3(tried__1062))
        return Error__3(1, filled__2(b'%()', array__([got__599])))
    return Error__3(1, text__2(b'None'))


# python.sk:153
def hasThings__1(t):
    if isThing__1(t):
        return True
    if ((t.kind != 8) and (t.kind != 11)):
        return False
    for x in each__15(t.of):
        if hasThings__1(x):
            return True
    return False


# python.sk:240
def another__1(y, t, of):
    if (not hasThings__1(t)):
        return Error__3(1, of)
    if isRecord__1(t):
        return Error__3(1, filled__2(b'%.copy__()', array__([of])))
    tried__1063 = copier__1(y, t)
    got__600 = value__3(tried__1063)
    if got__600 is None:
        return Error__3(0, error__3(tried__1063))
    return Error__3(1, filled__2(b'%(%)', array__([got__600, of])))


# python.sk:133
def own__2(y, name):
    if has__12(y.words, name):
        return filled__2(b'%_', array__([name]))
    return name


# python.sk:144
def isThing__1(t):
    return (((t.kind == 10) or (t.kind == 6)) or ((t.kind == 5) and (not is__2(t.name, b'Any'))))


# python.sk:167
def depth__1(t):
    if ((t.kind == 10) and isThing__1(to__1(t))):
        return (n__ if (n__ := 1 + depth__1(to__1(t))) <= 4294967295 else over__())
    return 0


# out.sk:9
def listed__1(all_):
    b = Vec__5()
    for i in range(all_.n):
        append__2(b, (b'' if (i == 0) else b', '))
        append__5(b, all_.a[all_.o + (n__ if (n__ := i) < all_.n else outside__(n__, all_.n))])
    return text__1(all__1(b))


# python.sk:920
def isDouble__1(t):
    return ((t.kind == 8) and (to__1(t).kind == 8))


# python.sk:930
def whatIs__1(t, of):
    return filled__2((b'%[0]' if isDouble__1(t) else b'%'), array__([of]))


# python.sk:266
def ended__1(y, t, of):
    return filled__2(b'%(%)', array__([ender__2(y, t), of]))


# python.sk:105
def say__8(y, what):
    b = Vec__5()
    for unread__601 in range((y.deep if (all__2(what).n != 0) else 0)):
        append__2(b, b'    ')
    append__5(b, what)
    pushBack__2(y.lines, text__1(all__1(b)))
    return ()


# types.sk:60
def same__3(a, b):
    s = a.of
    t = b.of
    if ((((((s.kind != t.kind) or (s.changes != t.changes)) or (s.throws_ != t.throws_)) or (s.count != t.count)) or (size__12(s.of) != size__12(t.of))) or (not same__2(s.name, t.name))):
        return False
    for i in range(size__12(s.of)):
        if (at__26(s.of, i).v is not at__26(t.of, i).v):
            return False
    return True


# vec.sk:11
def all__30(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:110
def at__34(v, i):
    return (s__602 := all__43(v)).a[s__602.o + (n__ if (n__ := i) < s__602.n else outside__(n__, s__602.n))]


# map.sk:102
def grow__13(m):
    count = max__1((n__ if (n__ := size__3(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__3(m.slots, count)
    for i in range(size__20(m.entries)):
        slot__2(m, at__34(m.entries, i).hash_, i)
    return ()


# map.sk:112
def slot__2(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__36(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__36(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())
    return ()


# vec.sk:67
def pushBack__23(v, item):
    if (v.count == room__24(v)):
        grow__34(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__603 = item.copy__()
    (s__604 := array__(v.items.a)).a[s__604.o + (n__ if (n__ := v.count) < s__604.n else outside__(n__, s__604.n))].set__(t__603)
    v.count = ((v.count + 1) & 4294967295)
    return ()


# vec.sk:109
def at__35(v, i):
    return (s__605 := all__44(v)).a[s__605.o + (n__ if (n__ := i) < s__605.n else outside__(n__, s__605.n))]


# vec.sk:18
def all__31(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:146
def clear__2(v):
    resize__(v.items, 0, 0)
    v.count = 0
    return ()


# vec.sk:47
def resize__3(v, count):
    if (count > room__3(v)):
        grow__3(v, count)
    for i in range(v.count, count):
        zero = Box__(0)
        (s__606 := array__(v.items.a)).a[s__606.o + (n__ if (n__ := i) < s__606.n else outside__(n__, s__606.n))] = takenValue__(zero, 0)
    v.count = count
    return ()


# vec.sk:110
def at__36(v, i):
    return item__(all__45(v), i)


# vec.sk:26
def room__12(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__14(v, count):
    while True:
        gives__607 = max__1(room__12(v), 4)
        break
        break
    room_ = gives__607
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Keyed__1(), Keyed__1.copy__)
    return ()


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


# map.sk:94
def find__11(m, key):
    got__608 = which__4(m, key)
    if got__608 is None:
        return None
    i = got__608
    return Field__(at__57(m.entries, i), 'value')


class Keyed__12(Thing__):
    __slots__ = ('key', 'value', 'hash_',)
    things__ = {}

    def __init__(self, key=None, value=0, hash_=0):
        self.key = key
        self.value = value
        self.hash_ = hash_

    def copy__(self):
        return Keyed__12(self.key, self.value, self.hash_)

    def set__(self, x):
        self.key = x.key
        self.value = x.value
        self.hash_ = x.hash_


# map.sk:123
def add__12(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__9(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__3(m.slots) * 3) <= 4294967295 else over__())):
        grow__35(m)
    slot__11(m, e.hash_, size__9(m.entries))
    pushBack__38(m.entries, e.copy__())
    return ()


# map.sk:57
def which__11(m, key):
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


# vec.sk:110
def at__37(v, i):
    return (s__609 := all__46(v)).a[s__609.o + (n__ if (n__ := i) < s__609.n else outside__(n__, s__609.n))]


# vec.sk:7
def size__35(v):
    return v.count


# map.sk:102
def grow__15(m):
    count = max__1((n__ if (n__ := size__3(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__3(m.slots, count)
    for i in range(size__35(m.entries)):
        slot__3(m, at__37(m.entries, i).hash_, i)
    return ()


# map.sk:112
def slot__3(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__36(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__36(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())
    return ()


# vec.sk:67
def pushBack__24(v, item):
    if (v.count == room__25(v)):
        grow__36(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__610 = item.copy__()
    (s__611 := array__(v.items.a)).a[s__611.o + (n__ if (n__ := v.count) < s__611.n else outside__(n__, s__611.n))].set__(t__610)
    v.count = ((v.count + 1) & 4294967295)
    return ()


# vec.sk:109
def at__38(v, i):
    return (s__612 := all__47(v)).a[s__612.o + (n__ if (n__ := i) < s__612.n else outside__(n__, s__612.n))]


# gc.sk:53
def same__4(a, b):
    return same__1(all__2(a), b)


# vec.sk:109
def at__39(v, i):
    return (s__613 := all__48(v)).a[s__613.o + (n__ if (n__ := i) < s__613.n else outside__(n__, s__613.n))]


# core.sk:160
def rest__3(s, off):
    return part__(s, off, (n__ if 0 <= (n__ := s.n - off) else over__()))


# map.sk:79
def get__8(m, key):
    got__614 = which__16(m, key)
    if got__614 is None:
        return None
    i = got__614
    return at__39(m.entries, i).value


# vec.sk:67
def pushBack__25(v, item):
    if (v.count == room__26(v)):
        grow__37(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__615 = item.copy__()
    (s__616 := array__(v.items.a)).a[s__616.o + (n__ if (n__ := v.count) < s__616.n else outside__(n__, s__616.n))].set__(t__615)
    v.count = ((v.count + 1) & 4294967295)
    return ()


# vec.sk:63
def cut__1(v, count):
    v.count = part__(all__45(v), 0, count).n
    return ()


# source.sk:337
def quotedIn__1(s):
    i = 1
    while (i < s.n):
        if (s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))] == s.a[s.o + (n__ if (n__ := 0) < s.n else outside__(n__, s.n))]):
            return (n__ if (n__ := i + 1) <= 4294967295 else over__())
        i = (n__ if (n__ := i + (2 if (s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))] == 92) else 1)) <= 4294967295 else over__())
    return None


# vec.sk:26
def room__13(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__16(v, count):
    while True:
        gives__617 = max__1(room__13(v), 4)
        break
        break
    room_ = gives__617
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, None)
    return ()


# tree.sk:260
def asExpr__1(of, at):
    return Expr__1(at, ExprIs__1(1, of))


# parse.sk:414
def unary__1(p, gives):
    at = now__1(p)
    if (((takes__2(p, b'-') or takes__2(p, b'~')) or takes__2(p, b'*')) or takes__2(p, b'&')):
        t__619 = at.text
        tried__871 = unary__1(p, gives)
        got__618 = value__9(tried__871)
        if got__618 is None:
            return Error__9(0, error__13(tried__871))
        return Error__9(1, asExpr__1(Unary__1(op=t__619, of=got__618), at))
    if takes__2(p, b'block'):
        if (not gives):
            return Error__9(0, error__5(at, b'no block is here: one that gives a value is the last %', b'of what something is given, x = a + block:'))
        return giving__1(p, at)
    t__621 = p
    tried__872 = primary__1(p)
    got__620 = value__9(tried__872)
    if got__620 is None:
        return Error__9(0, error__13(tried__872))
    return postfix__1(t__621, got__620)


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


# tree.sk:254
def asExpr__2(of, at):
    return Expr__1(at, ExprIs__1(0, of))


# parse.sk:110
def sees__1(p, what):
    return says__1(now__1(p), what)


# vec.sk:11
def all__32(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:11
def all__33(v):
    return part__(array__(v.items.a), 0, v.count)


class Error__14(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        if self.tag__ == 1:
            return Error__14(1, self.v__.copy__())
        return Error__14(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


class Error__15(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        return Error__15(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


class Error__16(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        if self.tag__ == 1:
            return Error__16(1, self.v__.copy__())
        return Error__16(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


class Error__17(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        return Error__17(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


# vec.sk:67
def pushBack__26(v, item):
    if (v.count == room__27(v)):
        grow__38(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__622 = item.copy__()
    (s__623 := array__(v.items.a)).a[s__623.o + (n__ if (n__ := v.count) < s__623.n else outside__(n__, s__623.n))].set__(t__622)
    v.count = ((v.count + 1) & 4294967295)
    return ()


# parse.sk:862
def fill__1(p, body, over, other):
    if takes__2(p, b':'):
        tried__908 = begins__3(p)
        got__624 = value__1(tried__908)
        if got__624 is None:
            return Error__1(0, error__1(tried__908))
        while (not takes__1(p, 9)):
            t__626 = body.steps
            tried__909 = statement__1(p, False)
            got__625 = value__32(tried__909)
            if got__625 is None:
                return Error__1(0, error__38(tried__909))
            pushBack__39(t__626, got__625)
        return Error__1(1, ())
    if (over__1(p) or ((not over) and (not isHeader__1(now__1(p))))):
        return Error__1(0, error__23(now__1(p), b"':' is needed here, not %%", all__2(said__6(now__1(p))), bytesOf__((b'' if over__1(p) else b': what goes on from this begins with a word, as block _ is'))))
    body.chains = True
    chained = ((not other) or ((not sees__1(p, b'if')) and (not sees__1(p, b'when'))))
    t__628 = body.steps
    tried__910 = statement__1(p, chained)
    got__627 = value__32(tried__910)
    if got__627 is None:
        return Error__1(0, error__38(tried__910))
    pushBack__39(t__628, got__627)
    return Error__1(1, ())


class Error__18(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        return Error__18(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


# vec.sk:67
def pushBack__27(v, item):
    if (v.count == room__28(v)):
        grow__39(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__629 = item.copy__()
    (s__630 := array__(v.items.a)).a[s__630.o + (n__ if (n__ := v.count) < s__630.n else outside__(n__, s__630.n))].set__(t__629)
    v.count = ((v.count + 1) & 4294967295)
    return ()


# tree.sk:901
def asItem__5(of, at, first):
    return Item__1(at, first, ItemIs__1(1, of))


# vec.sk:26
def room__14(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__17(v, count):
    while True:
        gives__631 = max__1(room__14(v), 4)
        break
        break
    room_ = gives__631
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Member__1(), Member__1.copy__)
    return ()


class Error__19(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        if self.tag__ == 1:
            return Error__19(1, self.v__.copy__())
        return Error__19(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


class MaybeOf__1(Thing__):
    __slots__ = ('of',)
    things__ = {'of': 0}

    def __init__(self, of=None):
        self.of = Shape__1() if of is None else of

    def copy__(self):
        return MaybeOf__1(self.of.copy__())

    def set__(self, x):
        self.of.set__(x.of)


# tree.sk:55
def asShape__1(of, at):
    return Shape__1(at, ShapeIs__1(0, of))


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


# tree.sk:61
def asShape__2(of, at):
    return Shape__1(at, ShapeIs__1(1, of))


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


# vec.sk:67
def pushBack__28(v, item):
    if (v.count == room__29(v)):
        grow__40(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__632 = item.copy__()
    (s__633 := array__(v.items.a)).a[s__633.o + (n__ if (n__ := v.count) < s__633.n else outside__(n__, s__633.n))].set__(t__632)
    v.count = ((v.count + 1) & 4294967295)
    return ()


# vec.sk:7
def size__36(v):
    return v.count


# vec.sk:110
def at__40(v, i):
    return (s__634 := all__49(v)).a[s__634.o + (n__ if (n__ := i) < s__634.n else outside__(n__, s__634.n))]


class TupleOf__1(Thing__):
    __slots__ = ('items',)
    things__ = {'items': 0}

    def __init__(self, items=None):
        self.items = Vec__46() if items is None else items

    def copy__(self):
        return TupleOf__1(self.items.copy__())

    def set__(self, x):
        self.items.set__(x.items)


# tree.sk:79
def asShape__3(of, at):
    return Shape__1(at, ShapeIs__1(4, of))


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


# tree.sk:67
def asShape__4(of, at):
    return Shape__1(at, ShapeIs__1(2, of))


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


# tree.sk:73
def asShape__5(of, at):
    return Shape__1(at, ShapeIs__1(3, of))


class FnOf__1(Thing__):
    __slots__ = ('head',)
    things__ = {}

    def __init__(self, head=None):
        self.head = head

    def copy__(self):
        return FnOf__1(self.head)

    def set__(self, x):
        self.head = x.head


# tree.sk:85
def asShape__6(of, at):
    return Shape__1(at, ShapeIs__1(5, of.copy__()))


# parse.sk:231
def ofC__1(p):
    if (not says__1(ahead__1(p, 1), b'.')):
        tried__272 = name__1(p)
        got__635 = value__17(tried__272)
        if got__635 is None:
            return Error__3(0, error__25(tried__272))
        got__635
    p.i = (n__ if (n__ := p.i + 2) <= 4294967295 else over__())
    tried__273 = member__1(p)
    got__636 = value__17(tried__273)
    if got__636 is None:
        return Error__3(0, error__25(tried__273))
    return Error__3(1, filled__1(b'c.%', all__2(got__636.text)))


# parse.sk:222
def member__1(p):
    if (now__1(p).kind != 1):
        return name__1(p)
    p.i = (n__ if (n__ := p.i + 1) <= 4294967295 else over__())
    return Error__15(1, at__58(p.tokens, (n__ if 0 <= (n__ := p.i - 1) else over__())).v)


# source.sk:90
def filled__5(what, a, b):
    return filled__3(what, a, b, b)


# tree.sk:91
def asShape__7(of, at):
    return Shape__1(at, ShapeIs__1(6, of))


# parse.sk:311
def shapes__1(p):
    all_ = Vec__46()
    t__638 = all_
    tried__859 = shape__1(p)
    got__637 = value__21(tried__859)
    if got__637 is None:
        return Error__23(0, error__29(tried__859))
    pushBack__28(t__638, got__637)
    while takes__2(p, b','):
        t__640 = all_
        tried__860 = shape__1(p)
        got__639 = value__21(tried__860)
        if got__639 is None:
            return Error__23(0, error__29(tried__860))
        pushBack__28(t__640, got__639)
    tried__861 = need__1(p, b'>')
    got__641 = value__17(tried__861)
    if got__641 is None:
        return Error__23(0, error__25(tried__861))
    got__641
    return Error__23(1, taken__(all_, Vec__46(), 0))


# core.sk:22
def value__27(e):
    u__642 = e
    got__643 = None
    if u__642.tag__ == 1:
        got__643 = u__642.v__
        u__642.set__(Error__23())
    return got__643


# core.sk:26
def error__33(e):
    u__644 = e
    got__645 = (u__644.v__ if u__644.tag__ == 0 else None)
    if got__645 is None:
        return 0
    return got__645


# parse.sk:640
def made__1(p):
    tried__695 = need__1(p, b'fn')
    got__646 = value__17(tried__695)
    if got__646 is None:
        return Error__9(0, error__25(tried__695))
    at = got__646
    tried__696 = head__1(p, True, False)
    got__647 = value__19(tried__696)
    if got__647 is None:
        return Error__9(0, error__27(tried__696))
    head = got__647
    others = p.others
    p.others = size__49(p.blocks)
    tried__697 = under__2(p, True, False)
    got__648 = value__20(tried__697)
    if got__648 is None:
        return Error__9(0, error__28(tried__697))
    body = got__648
    p.others = others
    return Error__9(1, asExpr__5(Lambda__1(head=head, body=body), at))


# parse.sk:702
def fields__1(p):
    if ((ahead__1(p, 1).kind != 10) or (ahead__1(p, 2).kind != 8)):
        return True
    i = 3
    deep = 0
    if says__1(ahead__1(p, i), b'['):
        out__651 = False
        while True:
            while (ahead__1(p, i).kind != 10):
                t__649 = (1 if says__1(ahead__1(p, i), b'[') else 0)
                deep = (n__ if -2147483648 <= (n__ := deep + t__649) <= 2147483647 else over__())
                t__650 = (1 if says__1(ahead__1(p, i), b']') else 0)
                deep = (n__ if -2147483648 <= (n__ := deep - t__650) <= 2147483647 else over__())
                if (deep == 0):
                    out__651 = True
                    break
                i = (n__ if (n__ := i + 1) <= 4294967295 else over__())
            if out__651:
                break
            break
    return says__1(ahead__1(p, (n__ if (n__ := i + 1) <= 4294967295 else over__())), b'=')


# parse.sk:323
def tried__1(p, rule):
    i = p.i
    inside = p.inside
    asked__5 = rule()
    got__652 = value__5(asked__5)
    if got__652 is None:
        G__.wrong = None
        p.i = i
        p.inside = inside
        return False
    right = got__652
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
            tried__365 = expression__1(p)
            got__653 = value__9(tried__365)
            if got__653 is None:
                return Error__24(0, error__13(tried__365))
            index = got__653
            tried__366 = need__1(p, b']')
            got__654 = value__17(tried__366)
            if got__654 is None:
                return Error__24(0, error__25(tried__366))
            got__654
        else:
            tried__367 = member__1(p)
            got__655 = value__17(tried__367)
            if got__655 is None:
                return Error__24(0, error__25(tried__367))
            name = got__655.text
        tried__368 = need__1(p, b'=')
        got__656 = value__17(tried__368)
        if got__656 is None:
            return Error__24(0, error__25(tried__368))
        got__656
        t__661 = parts.of
        t__658 = first
        t__659 = name
        t__660 = copy__1(index)
        tried__369 = value__22(p)
        got__657 = value__9(tried__369)
        if got__657 is None:
            return Error__24(0, error__13(tried__369))
        pushBack__40(t__661, Part__1(t__658, t__659, t__660, got__657))
        tried__370 = end__2(p)
        got__662 = value__1(tried__370)
        if got__662 is None:
            return Error__24(0, error__1(tried__370))
    return Error__24(1, parts)


# core.sk:22
def value__28(e):
    u__663 = e
    got__664 = None
    if u__663.tag__ == 1:
        got__664 = u__663.v__
        u__663.set__(Error__24())
    return got__664


# core.sk:26
def error__34(e):
    u__665 = e
    got__666 = (u__665.v__ if u__665.tag__ == 0 else None)
    if got__666 is None:
        return 0
    return got__666


# tree.sk:320
def asExpr__3(of, at):
    return Expr__1(at, ExprIs__1(11, of))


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


# tree.sk:326
def asExpr__4(of, at):
    return Expr__1(at, ExprIs__1(12, of.copy__()))


# parse.sk:722
def given__4(p, call):
    chains = (sees__1(p, b'fn') or sees__1(p, b'new'))
    if ((not chains) and (not sees__1(p, b':'))):
        return Error__9(1, call.copy__())
    made = call.copy__()
    types = Vec__46()
    while True:
        u__668 = call.is_
        if (name := (u__668.v__ if u__668.tag__ == 13 else None)) is not None:
            args = Args__1()
            made.set__(asExpr__6(Call__1(on=None, name=name.name, types=taken__(types, Vec__46(), 0), args=args), call.at))
            gives__667 = args
            break
        else:
            u__669 = call.is_
            if (field := (u__669.v__ if u__669.tag__ == 6 else None)) is not None:
                args = Args__1()
                on = field.of.copy__()
                made.set__(asExpr__6(Call__1(on=on.copy__(), name=field.name, types=taken__(types, Vec__46(), 0), args=args), call.at))
                gives__667 = args
                break
            else:
                u__670 = call.is_
                if (other := (u__670.v__ if u__670.tag__ == 8 else None)) is not None:
                    gives__667 = other.args
                    break
                else:
                    u__671 = call.is_
                    if (heap := (u__671.v__ if u__671.tag__ == 11 else None)) is not None:
                        while True:
                            if (some := heap.args) is not None:
                                gives__672 = some
                                break
                            else:
                                gives__672 = Args__1()
                                break
                            break
                        args = gives__672
                        heap.args = args
                        gives__667 = args
                        break
                    else:
                        return Error__9(1, call.copy__())
        break
    args = gives__667
    was = size__50(args.of)
    if chains:
        t__674 = args.of
        tried__251 = value__22(p)
        got__673 = value__9(tried__251)
        if got__673 is None:
            return Error__9(0, error__13(tried__251))
        pushBack__41(t__674, got__673)
    else:
        tried__252 = need__1(p, b':')
        got__675 = value__17(tried__252)
        if got__675 is None:
            return Error__9(0, error__25(tried__252))
        got__675
        tried__253 = begins__3(p)
        got__676 = value__1(tried__253)
        if got__676 is None:
            return Error__9(0, error__1(tried__253))
        while (not takes__1(p, 9)):
            t__678 = args.of
            tried__254 = value__22(p)
            got__677 = value__9(tried__254)
            if got__677 is None:
                return Error__9(0, error__13(tried__254))
            pushBack__41(t__678, got__677)
            tried__255 = end__2(p)
            got__679 = value__1(tried__255)
            if got__679 is None:
                return Error__9(0, error__1(tried__255))
    args.under = (n__ if 0 <= (n__ := size__50(args.of) - was) else over__())
    args.chains = chains
    return Error__9(1, made.copy__())


# vec.sk:11
def all__34(v):
    return part__(array__(v.items.a), 0, v.count)


# map.sk:57
def which__12(m, key):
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


# vec.sk:110
def at__41(v, i):
    return (s__680 := all__50(v)).a[s__680.o + (n__ if (n__ := i) < s__680.n else outside__(n__, s__680.n))]


# vec.sk:7
def size__37(v):
    return v.count


# map.sk:102
def grow__18(m):
    count = max__1((n__ if (n__ := size__3(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__3(m.slots, count)
    for i in range(size__37(m.entries)):
        slot__4(m, at__41(m.entries, i).hash_, i)
    return ()


# map.sk:112
def slot__4(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__36(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__36(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())
    return ()


# vec.sk:67
def pushBack__29(v, item):
    if (v.count == room__30(v)):
        grow__41(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__681 = item.copy__()
    (s__682 := array__(v.items.a)).a[s__682.o + (n__ if (n__ := v.count) < s__682.n else outside__(n__, s__682.n))].set__(t__681)
    v.count = ((v.count + 1) & 4294967295)
    return ()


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
def room__15(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__19(v, count):
    while True:
        gives__683 = max__1(room__15(v), 4)
        break
        break
    room_ = gives__683
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, None)
    return ()


# tree.sk:439
def valued__1(k, e, at, want):
    u__684 = e.is_
    if (x := (u__684.v__ if u__684.tag__ == 0 else None)) is not None:
        return valued__2(k, x, at, want)
    u__685 = e.is_
    if (x := (u__685.v__ if u__685.tag__ == 1 else None)) is not None:
        return valued__3(k, x, at, want)
    u__686 = e.is_
    if (x := (u__686.v__ if u__686.tag__ == 2 else None)) is not None:
        return valued__4(k, x, at, want)
    u__687 = e.is_
    if (x := (u__687.v__ if u__687.tag__ == 3 else None)) is not None:
        return valued__5(k, x, at, want)
    u__688 = e.is_
    if (x := (u__688.v__ if u__688.tag__ == 4 else None)) is not None:
        return valued__6(k, x, at, want)
    u__689 = e.is_
    if (x := (u__689.v__ if u__689.tag__ == 5 else None)) is not None:
        return valued__7(k, x, at, want)
    u__690 = e.is_
    if (x := (u__690.v__ if u__690.tag__ == 6 else None)) is not None:
        return valued__8(k, x, at, want)
    u__691 = e.is_
    if (x := (u__691.v__ if u__691.tag__ == 7 else None)) is not None:
        return valued__9(k, x, at, want)
    u__692 = e.is_
    if (x := (u__692.v__ if u__692.tag__ == 8 else None)) is not None:
        return valued__10(k, x, at, want)
    u__693 = e.is_
    if (x := (u__693.v__ if u__693.tag__ == 9 else None)) is not None:
        return valued__11(k, x, at, want)
    u__694 = e.is_
    if (x := (u__694.v__ if u__694.tag__ == 10 else None)) is not None:
        return valued__12(k, x, at, want)
    u__695 = e.is_
    if (x := (u__695.v__ if u__695.tag__ == 11 else None)) is not None:
        return valued__13(k, x, at, want)
    u__696 = e.is_
    if (x := (u__696.v__ if u__696.tag__ == 12 else None)) is not None:
        return valued__14(k, x, at, want)
    u__697 = e.is_
    if (x := (u__697.v__ if u__697.tag__ == 13 else None)) is not None:
        return valued__15(k, x, at, want)
    u__698 = e.is_
    if (x := (u__698.v__ if u__698.tag__ == 14 else None)) is not None:
        return valued__16(k, x, at, want)
    u__699 = e.is_
    if (x := (u__699.v__ if u__699.tag__ == 15 else None)) is not None:
        return valued__17(k, x, at, want)
    fatal__1(b'sk: an Expr of none')


# check.sk:547
def isYielding__1(v):
    if (of := callOf__1(v)) is not None:
        return of.fn_.yields
    return False


# check.sk:561
def later__1(k, v):
    if v.throws_:
        tried__228 = passes__1(k, v)
        got__700 = value__1(tried__228)
        if got__700 is None:
            return Error__12(0, error__1(tried__228))
    here_ = here__1(k, v.at)
    add__14(here_.holds, v.holds)
    here_.throws_ = v.throws_
    item = iterOf__1(v.t)
    tried__229 = isHolding__1(k.p, v.t)
    got__701 = value__5(tried__229)
    if got__701 is None:
        return Error__12(0, error__6(tried__229))
    if got__701:
        if (of := callOf__1(v)) is not None:
            turn__1(k, of, v.at, filled__1(b'a pointer in an %', all__2(said__5(item))), v.t)
    pushBack__42(k.p.closed, Closed__1(t=item, puts=None, here=here_))
    return Error__12(1, holding__1(asValue__1(kLater__1(v), item, v.at), holding__2(2, here_)))


# check.sk:579
def passes__1(k, v):
    if (not flies__2(k)):
        return Error__1(0, error__18(v.at, b'% throws, and % does not say so: an else takes the error', array__([callee__1(v), at__59(k.frames, 0).v.name])))
    return Error__1(1, ())


# typed.sk:185
def kRaise__1():
    return Kind__1(17, ())


# program.sk:171
def with__1(v, part):
    pushBack__43(v.of, part)
    return v


# program.sk:176
def holding__1(v, holds):
    v.holds = holds
    return v


# map.sk:57
def which__13(m, key):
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


# vec.sk:110
def at__42(v, i):
    return (s__702 := all__51(v)).a[s__702.o + (n__ if (n__ := i) < s__702.n else outside__(n__, s__702.n))]


# map.sk:102
def grow__20(m):
    count = max__1((n__ if (n__ := size__3(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__3(m.slots, count)
    for i in range(size__28(m.entries)):
        slot__5(m, at__42(m.entries, i).hash_, i)
    return ()


# map.sk:112
def slot__5(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__36(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__36(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())
    return ()


# vec.sk:67
def pushBack__30(v, item):
    if (v.count == room__31(v)):
        grow__42(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__703 = item.copy__()
    (s__704 := array__(v.items.a)).a[s__704.o + (n__ if (n__ := v.count) < s__704.n else outside__(n__, s__704.n))].set__(t__703)
    v.count = ((v.count + 1) & 4294967295)
    return ()


# map.sk:57
def which__14(m, key):
    if (not (size__3(m.slots) != 0)):
        return None
    h = hash__1(key)
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__1(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__1(m.slots, at).v - 1) else over__())
        e = at__16(m.entries, i)
        if ((e.hash_ == h) and same__2(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


# vec.sk:110
def at__43(v, i):
    return (s__705 := all__52(v)).a[s__705.o + (n__ if (n__ := i) < s__705.n else outside__(n__, s__705.n))]


# map.sk:102
def grow__21(m):
    count = max__1((n__ if (n__ := size__3(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__3(m.slots, count)
    for i in range(size__31(m.entries)):
        slot__6(m, at__43(m.entries, i).hash_, i)
    return ()


# map.sk:112
def slot__6(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__36(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__36(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())
    return ()


# vec.sk:67
def pushBack__31(v, item):
    if (v.count == room__32(v)):
        grow__43(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__706 = item.copy__()
    (s__707 := array__(v.items.a)).a[s__707.o + (n__ if (n__ := v.count) < s__707.n else outside__(n__, s__707.n))].set__(t__706)
    v.count = ((v.count + 1) & 4294967295)
    return ()


# map.sk:57
def which__15(m, key):
    if (not (size__3(m.slots) != 0)):
        return None
    h = hash__1(key)
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__1(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__1(m.slots, at).v - 1) else over__())
        e = at__11(m.entries, i)
        if ((e.hash_ == h) and same__2(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


# vec.sk:110
def at__44(v, i):
    return (s__708 := all__53(v)).a[s__708.o + (n__ if (n__ := i) < s__708.n else outside__(n__, s__708.n))]


# map.sk:102
def grow__22(m):
    count = max__1((n__ if (n__ := size__3(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__3(m.slots, count)
    for i in range(size__27(m.entries)):
        slot__7(m, at__44(m.entries, i).hash_, i)
    return ()


# map.sk:112
def slot__7(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__36(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__36(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())
    return ()


# vec.sk:67
def pushBack__32(v, item):
    if (v.count == room__33(v)):
        grow__44(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__709 = item.copy__()
    (s__710 := array__(v.items.a)).a[s__710.o + (n__ if (n__ := v.count) < s__710.n else outside__(n__, s__710.n))].set__(t__709)
    v.count = ((v.count + 1) & 4294967295)
    return ()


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


# vec.sk:11
def all__35(v):
    return part__(array__(v.items.a), 0, v.count)


# tree.sk:743
def inner__2(s, look):
    u__711 = s.is_
    if (x := (u__711.v__ if u__711.tag__ == 0 else None)) is not None:
        return inner__19(x, look)
    u__712 = s.is_
    if (x := (u__712.v__ if u__712.tag__ == 1 else None)) is not None:
        return inner__20(x, look)
    u__713 = s.is_
    if (x := (u__713.v__ if u__713.tag__ == 2 else None)) is not None:
        return inner__21(x, look)
    u__714 = s.is_
    if (x := (u__714.v__ if u__714.tag__ == 3 else None)) is not None:
        return inner__22(x, look)
    u__715 = s.is_
    if (x := (u__715.v__ if u__715.tag__ == 4 else None)) is not None:
        return inner__23(x, look)
    u__716 = s.is_
    if (x := (u__716.v__ if u__716.tag__ == 5 else None)) is not None:
        return inner__24(x, look)
    u__717 = s.is_
    if (x := (u__717.v__ if u__717.tag__ == 6 else None)) is not None:
        return inner__25(x, look)
    u__718 = s.is_
    if (x := (u__718.v__ if u__718.tag__ == 7 else None)) is not None:
        return inner__26(x, look)
    u__719 = s.is_
    if (x := (u__719.v__ if u__719.tag__ == 8 else None)) is not None:
        return inner__27(x, look)
    u__720 = s.is_
    if (x := (u__720.v__ if u__720.tag__ == 9 else None)) is not None:
        return inner__28(x, look)
    u__721 = s.is_
    if (x := (u__721.v__ if u__721.tag__ == 10 else None)) is not None:
        return inner__29(x, look)
    u__722 = s.is_
    if (x := (u__722.v__ if u__722.tag__ == 11 else None)) is not None:
        return inner__30(x, look)
    u__723 = s.is_
    if (x := (u__723.v__ if u__723.tag__ == 12 else None)) is not None:
        return inner__31(x, look)
    u__724 = s.is_
    if (x := (u__724.v__ if u__724.tag__ == 13 else None)) is not None:
        return inner__32(x, look)
    u__725 = s.is_
    if (x := (u__725.v__ if u__725.tag__ == 14 else None)) is not None:
        return inner__33(x, look)
    u__726 = s.is_
    if (x := (u__726.v__ if u__726.tag__ == 15 else None)) is not None:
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


# walk.sk:62
def inner__6(e, look):
    return walk__4(e.items, look)


# walk.sk:63
def inner__7(e, look):
    return walk__4(e.items, look)


# walk.sk:66
def inner__8(e, look):
    if walk__2(e.item, look):
        return True
    return ((size__24(e.heads) != 0) and walk__3(at__24(e.heads, 0), look))


# walk.sk:73
def inner__9(e, look):
    return walk__2(e.of, look)


# walk.sk:76
def inner__10(e, look):
    return (walk__2(e.of, look) or walk__2(e.index, look))


# walk.sk:80
def inner__11(e, look):
    return (walk__5(copy__1(e.on), look) or walk__4(e.args.of, look))


# walk.sk:84
def inner__12(e, look):
    return walk__1(e.body, look)


# walk.sk:85
def inner__13(unread__727, unread__728):
    return False


# walk.sk:88
def inner__14(e, look):
    if (args := e.args) is not None:
        return walk__4(args.of, look)
    if (parts_ := e.parts) is not None:
        return walk__6(parts_, look)
    return False


# walk.sk:98
def inner__15(e, look):
    return walk__6(e.parts, look)


# walk.sk:99
def inner__16(unread__729, unread__730):
    return False


# walk.sk:100
def inner__17(unread__731, unread__732):
    return False


# walk.sk:101
def inner__18(e, look):
    return walk__1(e.body, look)


# vec.sk:11
def all__36(v):
    return part__(array__(v.items.a), 0, v.count)


# program.sk:1009
def typeOf__6(p, s, at, letters, auto):
    tried__333 = typeOf__2(p, s.of, letters, auto)
    got__733 = value__7(tried__333)
    if got__733 is None:
        return Error__7(0, error__8(tried__333))
    of = got__733
    if (of.kind == 19):
        return Error__7(0, error__10(at, b'a ? is of what may be there: nothing is a Never'))
    return Error__7(1, maybe__1(of))


# program.sk:1024
def typeOf__7(p, s, unread__734, letters, auto):
    tried__334 = typeOf__2(p, s.of, letters, auto)
    got__735 = value__7(tried__334)
    if got__735 is None:
        return Error__7(0, error__8(tried__334))
    return Error__7(1, pointer__1(got__735, s.changes))


# program.sk:1034
def typeOf__8(p, s, unread__736, letters, auto):
    tried__335 = typeOf__2(p, s.of, letters, auto)
    got__737 = value__7(tried__335)
    if got__737 is None:
        return Error__7(0, error__8(tried__335))
    return Error__7(1, slice___1(got__737, s.changes))


# program.sk:1044
def typeOf__9(p, s, at, letters, auto):
    tried__336 = typeOf__2(p, s.of, letters, auto)
    got__738 = value__7(tried__336)
    if got__738 is None:
        return Error__7(0, error__8(tried__336))
    of = got__738
    tried__337 = value__12(nobody__1(p), s.count)
    got__739 = value__13(tried__337)
    if got__739 is None:
        return Error__7(0, error__16(tried__337))
    count = got__739
    if (n := copy__2(count.known)) is not None:
        if isNumeric__1(count.t):
            if (((not n.below) and (n.size != 0)) and (n.size < 2147483648)):
                return Error__7(1, array__1(of, (n.size & 4294967295)))
    return Error__7(0, error__10(at, b'an array is of a number the compiler knows'))


# program.sk:1061
def typeOf__10(p, s, unread__740, letters, auto):
    of = Vec__1()
    for x in each__25(s.items):
        t__742 = of
        tried__338 = typeOf__2(p, x, letters, auto)
        got__741 = value__7(tried__338)
        if got__741 is None:
            return Error__7(0, error__8(tried__338))
        pushBack__1(t__742, got__741)
    return Error__7(1, compound__1(11, text__2(b''), all__12(of)))


# program.sk:1076
def typeOf__11(p, s, unread__743, letters, auto):
    while True:
        if (shape := copy__3(s.head.result)) is not None:
            tried__339 = typeOf__2(p, shape, letters, auto)
            got__745 = value__7(tried__339)
            if got__745 is None:
                return Error__7(0, error__8(tried__339))
            gives__744 = got__745
            break
        else:
            gives__744 = nothing__1()
            break
        break
    result = gives__744
    takes_ = Vec__1()
    for param in each__12(s.head.params):
        if (shape := copy__3(param.of)) is not None:
            t__747 = takes_
            tried__340 = typeOf__2(p, shape, letters, auto)
            got__746 = value__7(tried__340)
            if got__746 is None:
                return Error__7(0, error__8(tried__340))
            pushBack__1(t__747, got__746)
    return Error__7(1, function__5(result, all__12(takes_), s.head.throws_))


# program.sk:1096
def typeOf__12(p, s, at, letters, auto):
    name = s.name
    if begins__2(all__2(name), b'c.'):
        return typeNamed__1(p.names, name, at)
    if (t := get__4(letters, name)) is not None:
        return Error__7(1, t)
    if (new_ := auto) is not None:
        if (says__2(new_, name) or isLetter__1(p, name)):
            if (not says__2(new_, name)):
                pushBack__2(new_, name)
            return Error__7(1, named__1(13, name))
    args = Vec__1()
    for x in each__25(s.args):
        t__749 = args
        tried__341 = typeOf__2(p, x, letters, auto)
        got__748 = value__7(tried__341)
        if got__748 is None:
            return Error__7(0, error__8(tried__341))
        pushBack__1(t__749, got__748)
    if (t := get__14(G__.plain, name)) is not None:
        if (not (size__12(args) != 0)):
            return Error__7(1, t)
    if (record := get__15(p.records, name)) is not None:
        tried__342 = areAll__1(at, name, size__5(record.types), size__12(args))
        got__750 = value__1(tried__342)
        if got__750 is None:
            return Error__7(0, error__1(tried__342))
        kind_ = (6 if record.isUnion else 5)
        return Error__7(1, compound__1(kind_, name, all__12(args)))
    if (alias := get__5(p.aliases, name)) is not None:
        tried__343 = areAll__1(at, name, size__5(alias.types), size__12(args))
        got__751 = value__1(tried__343)
        if got__751 is None:
            return Error__7(0, error__1(tried__343))
        return aliased__2(p, alias, all__12(args), at)
    return Error__7(0, error__17(at, b'no type is named %', name))


# program.sk:727
def madeWithGC__1(name):
    if is__2(name, b'resize'):
        return b'fn(*mut Array<T>, u32)'
    if is__2(name, b'all'):
        return b'fn(*Array<T>) -> []T or fn(*mut Array<T>) -> []mut T'
    if is__2(name, b'part'):
        return b'fn([]T, u32, u32) -> []T or fn([]mut T, u32, u32) -> []mut T'
    if is__2(name, b'bytesOf'):
        return b'fn(cstr) -> []u8'
    if is__2(name, b'any'):
        return b'fn(*mut T) -> Any'
    if is__2(name, b'as'):
        return b'fn(Any) -> ?*mut T'
    return None


# vec.sk:11
def all__37(v):
    return part__(array__(v.items.a), 0, v.count)


# types.sk:472
def unified__1(t, of, l):
    if (of.kind == 13):
        if (was := get__4(l, of.name)) is not None:
            return (was is t)
        put__11(l, of.name, t)
        return True
    if (t is of):
        return True
    if (((((((not (size__12(of.of) != 0)) or (t.kind != of.kind)) or (t.changes != of.changes)) or (t.throws_ != of.throws_)) or (t.count != of.count)) or (size__12(t.of) != size__12(of.of))) or (not same__2(t.name, of.name))):
        return False
    for i in range(size__12(t.of)):
        if (not unified__1(at__26(t.of, i).v, at__26(of.of, i).v, l)):
            return False
    return True


# types.sk:375
def listed__2(b, all_):
    for i in range(all_.n):
        if (i != 0):
            append__2(b, b', ')
        append__8(b, all_.a[all_.o + (n__ if (n__ := i) < all_.n else outside__(n__, all_.n))])
    return ()


# types.sk:256
def iterated__1(t):
    if (((t.kind != 12) or t.throws_) or (size__12(t.of) != 2)):
        return None
    put = at__26(t.of, 1).v
    if (((((((to__1(t) is not nothing__1()) or (put.kind != 12)) or put.throws_) or (size__12(put.of) != 2)) or (to__1(put) is not boolean__1())) or isFnOfC__1(t)) or isFnOfC__1(put)):
        return None
    return at__26(put.of, 1).v


# types.sk:252
def isFnOfC__1(t):
    return ((t.kind == 12) and is__2(t.name, b'c.fn'))


# types.sk:231
def takes__3(t):
    return rest__5(all__18(t.of), 1)


# vec.sk:110
def at__45(v, i):
    return (s__752 := all__54(v)).a[s__752.o + (n__ if (n__ := i) < s__752.n else outside__(n__, s__752.n))]


# map.sk:102
def grow__23(m):
    count = max__1((n__ if (n__ := size__3(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__3(m.slots, count)
    for i in range(size__29(m.entries)):
        slot__8(m, at__45(m.entries, i).hash_, i)
    return ()


# map.sk:112
def slot__8(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__36(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__36(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())
    return ()


# vec.sk:67
def pushBack__33(v, item):
    if (v.count == room__34(v)):
        grow__45(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__753 = item.copy__()
    (s__754 := array__(v.items.a)).a[s__754.o + (n__ if (n__ := v.count) < s__754.n else outside__(n__, s__754.n))].set__(t__753)
    v.count = ((v.count + 1) & 4294967295)
    return ()


# vec.sk:26
def room__16(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__24(v, count):
    while True:
        gives__755 = max__1(room__16(v), 4)
        break
        break
    room_ = gives__755
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, None)
    return ()


# check.sk:626
def some__1(v):
    if (v.t.kind == 19):
        return Error__12(0, error__10(v.at, b'this gives nothing'))
    return Error__12(1, v)


# check.sk:655
def fitted__1(k, v, t, widen):
    s = v.t
    if (s is t):
        tried__237 = taken__1(k, v)
        got__756 = value__13(tried__237)
        if got__756 is None:
            return Error__25(0, error__16(tried__237))
        return Error__25(1, got__756)
    u__757 = v.is_
    if ((u__757.v__ if u__757.tag__ == 12 else None) is not None):
        return Error__25(1, v)
    if ((((t.kind == 8) and (s.kind != 8)) and (s.kind != 15)) and (s.kind != 17)):
        tried__238 = fitted__1(k, v, to__1(t), widen)
        got__758 = value__29(tried__238)
        if got__758 is None:
            return Error__25(0, error__35(tried__238))
        got_ = got__758[0]
        got__759 = got_
        if got__759 is None:
            return Error__25(1, None)
        got = got__759
        return Error__25(1, as___1(got, t))
    u__760 = v.is_
    if (of := (u__760.v__ if u__760.tag__ == 15 else None)) is not None:
        if (item := iterated__1(t)) is not None:
            tried__239 = fitted__1(k, of.puts.value, item, widen)
            got__761 = value__29(tried__239)
            if got__761 is None:
                return Error__25(0, error__35(tried__239))
            got_ = got__761[0]
            got__762 = got_
            if got__762 is None:
                return Error__25(1, None)
            got = got__762
            of.puts.value = got
            made = copied__1(v)
            made.t = t
            return Error__25(1, made)
    if (s.kind == 14):
        tried__240 = suits__1(v, t)
        got__763 = value__5(tried__240)
        if got__763 is None:
            return Error__25(0, error__6(tried__240))
        if got__763:
            return Error__25(1, numbered__1(v, t))
        return Error__25(1, None)
    if (s.kind == 15):
        if (t.kind == 8):
            return Error__25(1, asValue__1(kNull__1(), t, v.at))
        return Error__25(1, None)
    if (s.kind == 16):
        return listFitted__1(k, v, t, widen)
    u__764 = v.is_
    if (of := (u__764.v__ if u__764.tag__ == 13 else None)) is not None:
        to_ = there__1(t)
        if isFnOfC__1(to_):
            return Error__25(0, error__10(v.at, b'C is given a function of a name'))
        t__765 = isOpen__1(to_)
        if not t__765:
            tried__241 = takes__4(k, v, of, to_, Letters__1())
            got__766 = value__5(tried__241)
            if got__766 is None:
                return Error__25(0, error__6(tried__241))
            t__765 = (not got__766)
        if t__765:
            return Error__25(1, None)
        tried__242 = lasting__1(k, to_, v.at)
        got__767 = value__1(tried__242)
        if got__767 is None:
            return Error__25(0, error__1(tried__242))
        tried__243 = lambda__1(k, v, of, takes__3(to_), to__1(to_), to_.throws_)
        got__768 = value__13(tried__243)
        if got__768 is None:
            return Error__25(0, error__16(tried__243))
        got = got__768
        u__769 = got.is_
        if ((u__769.v__ if u__769.tag__ == 14 else None) is not None):
            if (t is not to_):
                return Error__25(1, as___1(got, t))
        made = copied__1(got)
        made.t = t
        return Error__25(1, made)
    u__770 = v.is_
    if (of := (u__770.v__ if u__770.tag__ == 11 else None)) is not None:
        return nameFitted__1(k, v, of, t)
    u__771 = v.is_
    if ((u__771.v__ if u__771.tag__ == 6 else None) is not None):
        if ((not (s.count != 0)) and (function__5(to__1(s), takes__3(s), False) is there__1(t))):
            made = copied__1(v)
            made.t = t
            return Error__25(1, made)
    if ((s.kind == 0) and (t.kind == 0)):
        if ((not widen) or (not widens__1(s, t))):
            return Error__25(1, None)
        if (n := copy__2(v.known)) is not None:
            return Error__25(1, constant__1(n.copy__(), t, v.at))
        return Error__25(1, with__1(asValue__1(kWiden__1(), t, v.at), v))
    if relaxed__1(s, t, Letters__1()):
        return Error__25(1, as___1(v, t))
    return Error__25(1, None)


# core.sk:22
def value__29(e):
    u__772 = e
    got__773 = None
    if u__772.tag__ == 1:
        got__773 = (u__772.v__,)
        u__772.set__(Error__25())
    return got__773


# core.sk:26
def error__35(e):
    u__774 = e
    got__775 = (u__774.v__ if u__774.tag__ == 0 else None)
    if got__775 is None:
        return 0
    return got__775


# check.sk:847
def misfit__1(k, v, t):
    s = v.t
    if ((s.kind == 14) and (t.kind == 0)):
        tried__257 = numbers__1(v)
        got__776 = value__33(tried__257)
        if got__776 is None:
            return Error__3(0, error__39(tried__257))
        return Error__3(1, filled__2(b'% is no %', array__([said__4(leastOut__1(got__776, t)), said__5(t)])))
    if ((s.kind == 0) and (t.kind == 0)):
        return Error__3(1, filled__2(b'this is a %, and a % is needed: say %(...)', array__([said__5(s), said__5(t), said__5(t)])))
    if ((s.kind == 8) and (t is to__1(s))):
        return Error__3(1, filled__4(array__([b'this is a %, which may be none, and a % is needed: if x = ', b'..., or an else']), array__([said__5(s), said__5(t)])))
    u__777 = v.is_
    if (of := (u__777.v__ if u__777.tag__ == 13 else None)) is not None:
        tried__258 = saidOf__2(k, of)
        got__778 = value__3(tried__258)
        if got__778 is None:
            return Error__3(0, error__3(tried__258))
        return Error__3(1, filled__2(b'this is %, and a % is needed', array__([got__778, said__5(t)])))
    return Error__3(1, filled__2(b'this is %, and a % is needed', array__([article__1(t, s), said__5(t)])))


# vec.sk:7
def size__38(v):
    return v.count


# vec.sk:109
def at__46(v, i):
    return item__(all__55(v), i)


# map.sk:75
def has__12(m, key):
    return (which__11(m, key) is not None)


# vec.sk:109
def at__47(v, i):
    return (s__779 := all__56(v)).a[s__779.o + (n__ if (n__ := i) < s__779.n else outside__(n__, s__779.n))]


# map.sk:79
def get__9(m, key):
    got__780 = which__17(m, key)
    if got__780 is None:
        return None
    i = got__780
    return at__60(m.entries, i).value


class Error__20(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        return Error__20(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


# program.sk:1203
def record__1(p, name):
    if (record := get__15(p.records, name)) is not None:
        return record
    made = record__2(p.names, name)
    put__8(p.records, name, made)
    return made


# map.sk:131
def put__16(m, key, value):
    if (at := find__14(m, key)) is not None:
        at.v = value
    else:
        add__15(m, Keyed__13(key, value, hash__4(key)))
    return ()


# program.sk:321
def get__10(f, name):
    got__781 = which__18(f, name)
    if got__781 is None:
        return None
    i = got__781
    return at__26(f.types, i).v


class Error__21(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        return Error__21(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


# map.sk:79
def get__11(m, key):
    got__782 = which__19(m, key)
    if got__782 is None:
        return None
    i = got__782
    return (at__61(m.entries, i).value,)


# map.sk:131
def put__17(m, key, value):
    if (at := find__15(m, key)) is not None:
        at.v = value
    else:
        add__16(m, Keyed__14(key, value, hash__4(key)))
    return ()


# core.sk:101
def min__1(a, b):
    return (b if (b < a) else a)


# vec.sk:11
def all__38(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:11
def all__39(v):
    return part__(array__(v.items.a), 0, v.count)


# map.sk:94
def find__12(m, key):
    got__783 = which__8(m, key)
    if got__783 is None:
        return None
    i = got__783
    return Field__(at__62(m.entries, i), 'value')


# map.sk:123
def add__13(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__43(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__3(m.slots) * 3) <= 4294967295 else over__())):
        grow__46(m)
    slot__12(m, e.hash_, size__43(m.entries))
    pushBack__44(m.entries, e.copy__())
    return ()


# program.sk:1656
def keptBy__1(p, of):
    if (known_ := get__16(p.keeps, of.name)) is not None:
        return Error__26(1, known_)
    letters = asLetters__1(of.types)
    kept = Letters__1()
    for name in each__3(of.types):
        said_ = False
        for i in range(size__6(of.fields)):
            t__784 = said_
            if not t__784:
                tried__1051 = typeOf__1(p, at__3(of.fields, i), letters)
                got__785 = value__7(tried__1051)
                if got__785 is None:
                    return Error__26(0, error__8(tried__1051))
                t__784 = says__3(got__785, name)
            said_ = t__784
        if (not said_):
            put__11(kept, name, None)
    put__19(p.keeps, of.name, kept)
    return Error__26(1, kept)


# core.sk:22
def value__30(e):
    u__786 = e
    got__787 = None
    if u__786.tag__ == 1:
        got__787 = u__786.v__
        u__786.set__(Error__26())
    return got__787


# core.sk:26
def error__36(e):
    u__788 = e
    got__789 = (u__788.v__ if u__788.tag__ == 0 else None)
    if got__789 is None:
        return 0
    return got__789


# types.sk:407
def has__13(l, name):
    return (which__7(l, name) is not None)


# program.sk:1600
def keeperOf__1(p, t, of):
    name = t.name
    i = size__12(p.within)
    out__790 = False
    while True:
        while (i != 0):
            around = at__26(p.within, (n__ if 0 <= (n__ := i - 1) else over__())).v
            has_ = False
            for x in each__15(around.of):
                has_ = (has_ or (x is of))
            if (not has_):
                out__790 = True
                break
            name = around.name
            i = (n__ if 0 <= (n__ := i - 1) else over__())
        if out__790:
            break
        break
    return name


# program.sk:1456
def isOwner__1(p, t):
    if isAround__1(t):
        t__792 = t.of
        def make__791(x):
            return isOwner__1(p, x)
        return anyOf__1(t__792, make__791)
    if (not isRecord__1(t)):
        return Error__5(1, False)
    if (known_ := get__7(p.owners, t)) is not None:
        return Error__5(1, known_)
    put__12(p.owners, t, False)
    t__793 = ((destroyOf__1(p, t) is not None) or (p.gc and is__2(t.name, b'Array')))
    if not t__793:
        tried__1036 = fieldsOf__1(p, t)
        got__794 = value__24(tried__1036)
        if got__794 is None:
            return Error__5(0, error__30(tried__1036))
        t__796 = got__794.types
        def make__795(x):
            return isOwner__1(p, x)
        tried__1037 = anyOf__1(t__796, make__795)
        got__797 = value__5(tried__1037)
        if got__797 is None:
            return Error__5(0, error__6(tried__1037))
        t__793 = got__797
    is_ = t__793
    put__12(p.owners, t, is_)
    return Error__5(1, is_)


# program.sk:1512
def isBehind__1(name):
    return (is__2(name, b'Ref') or is__2(name, b'CPtr'))


# vec.sk:26
def room__17(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__25(v, count):
    while True:
        gives__798 = max__1(room__17(v), 4)
        break
        break
    room_ = gives__798
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, None)
    return ()


# vec.sk:18
def all__40(v):
    return part__(array__(v.items.a), 0, v.count)


class Error__22(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        return Error__22(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


# check.sk:202
def depth__2(k):
    return size__39(k.scopes)


# check.sk:189
def find__13(k, name):
    i = size__39(k.scopes)
    while (i != 0):
        i = (n__ if 0 <= (n__ := i - 1) else over__())
        for x in each__22(at__63(k.scopes, i).v.of):
            if same__2(x.name, name):
                return x
    return None


# check.sk:283
def labelOf__1(k, name):
    i = size__51(k.labels)
    while (i != 0):
        i = (n__ if 0 <= (n__ := i - 1) else over__())
        if same__2(at__64(k.labels, i).name, name):
            return at__64(k.labels, i).label
    return None


# vec.sk:7
def size__39(v):
    return v.count


# vec.sk:110
def at__48(v, i):
    return item__(all__57(v), i)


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
    t__800 = of
    def make__799(s, e):
        return isMention__1(s, e, name)
    return walk__2(t__800, make__799)


# vec.sk:136
def only__1(v, right):
    count = 0
    for i in range(size__5(v)):
        if right(at__12(v, i)):
            at__12(v, count).v = at__12(v, i).v
            count = (n__ if (n__ := count + 1) <= 4294967295 else over__())
    cut__2(v, count)
    return ()


# walk.sk:186
def mentions__2(of, name):
    t__802 = of
    def make__801(s, e):
        return isMention__1(s, e, name)
    return walk__3(t__802, make__801)


# check.sk:246
def enter__1(k):
    pushBack__16(k.scopes, Scope__1())
    return ()


# steps.sk:112
def pass__1(k, step_, to_):
    unread = Vec__36()
    t__806 = step_
    def make__803(s, e):
        if (of := e) is not None:
            u__804 = of.is_
            if (name := (u__804.v__ if u__804.tag__ == 13 else None)) is not None:
                if (x := find__13(k, name.name)) is not None:
                    if (not x.read):
                        pushBack__10(unread, x)
                    x.read = True
        if (of := s) is not None:
            u__805 = of.is_
            if (left := (u__805.v__ if u__805.tag__ == 5 else None)) is not None:
                if (label := labelOf__1(k, left.name)) is not None:
                    label.passed = True
        return 0
    walk__3(t__806, make__803)
    at = step_.at
    for x in each__22(unread):
        t__807 = (not x.param)
        if t__807:
            tried__1098 = isOwner__1(k.p, x.t)
            got__808 = value__5(tried__1098)
            if got__808 is None:
                return Error__1(0, error__6(tried__1098))
            t__807 = (not got__808)
        if t__807:
            pushBack__19(to_, asAct__3(DoSay__1(asValue__1(kLocal__1(x), x.t, at)), at))
    return Error__1(1, ())


# tree.sk:795
def step___1(k, s, at):
    u__809 = s.is_
    if (x := (u__809.v__ if u__809.tag__ == 0 else None)) is not None:
        return step___3(k, x, at)
    u__810 = s.is_
    if (x := (u__810.v__ if u__810.tag__ == 1 else None)) is not None:
        return step___4(k, x, at)
    u__811 = s.is_
    if (x := (u__811.v__ if u__811.tag__ == 2 else None)) is not None:
        return step___5(k, x, at)
    u__812 = s.is_
    if (x := (u__812.v__ if u__812.tag__ == 3 else None)) is not None:
        return step___6(k, x, at)
    u__813 = s.is_
    if (x := (u__813.v__ if u__813.tag__ == 4 else None)) is not None:
        return step___7(k, x, at)
    u__814 = s.is_
    if (x := (u__814.v__ if u__814.tag__ == 5 else None)) is not None:
        return step___8(k, x, at)
    u__815 = s.is_
    if (x := (u__815.v__ if u__815.tag__ == 6 else None)) is not None:
        return step___9(k, x, at)
    u__816 = s.is_
    if (x := (u__816.v__ if u__816.tag__ == 7 else None)) is not None:
        return step___10(k, x, at)
    u__817 = s.is_
    if (x := (u__817.v__ if u__817.tag__ == 8 else None)) is not None:
        return step___11(k, x, at)
    u__818 = s.is_
    if (x := (u__818.v__ if u__818.tag__ == 9 else None)) is not None:
        return step___12(k, x, at)
    u__819 = s.is_
    if (x := (u__819.v__ if u__819.tag__ == 10 else None)) is not None:
        return step___13(k, x, at)
    u__820 = s.is_
    if (x := (u__820.v__ if u__820.tag__ == 11 else None)) is not None:
        return step___14(k, x, at)
    u__821 = s.is_
    if (x := (u__821.v__ if u__821.tag__ == 12 else None)) is not None:
        return step___15(k, x, at)
    u__822 = s.is_
    if (x := (u__822.v__ if u__822.tag__ == 13 else None)) is not None:
        return step___16(k, x, at)
    u__823 = s.is_
    if (x := (u__823.v__ if u__823.tag__ == 14 else None)) is not None:
        return step___17(k, x, at)
    u__824 = s.is_
    if (x := (u__824.v__ if u__824.tag__ == 15 else None)) is not None:
        return step___18(k, x, at)
    fatal__1(b'sk: a Step of none')


# core.sk:22
def value__31(e):
    u__825 = e
    got__826 = None
    if u__825.tag__ == 1:
        got__826 = u__825.v__
        u__825.set__(Error__27())
    return got__826


# core.sk:26
def error__37(e):
    u__827 = e
    got__828 = (u__827.v__ if u__827.tag__ == 0 else None)
    if got__828 is None:
        return 0
    return got__828


# vec.sk:146
def clear__3(v):
    resizeThings__(v.items, 0, lambda: Act__1(), Act__1.copy__)
    v.count = 0
    return ()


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


# steps.sk:76
def isWhen__1(s):
    u__829 = s.is_
    if (of := (u__829.v__ if u__829.tag__ == 0 else None)) is not None:
        return is__2(of.word, b'when')
    return False


# check.sk:249
def leave__2(k):
    got__830 = pop__6(k.scopes)
    if got__830 is None:
        return Error__1(1, ())
    scope = got__830
    for x in each__22(scope.of):
        if ((not x.read) and (not x.param)):
            return Error__1(0, error__17(x.at, b'% is never read', x.name))
    return Error__1(1, ())


# vec.sk:7
def size__40(v):
    return v.count


# vec.sk:109
def at__49(v, i):
    return item__(all__58(v), i)


class Lasting__1(Thing__):
    __slots__ = ('held', 'depth', 'at', 'what', 't', 'within',)
    things__ = {'within': 0}

    def __init__(self, held=None, depth=0, at=None, what=None, t=None, within=None):
        self.held = held
        self.depth = depth
        self.at = at
        self.what = what
        self.t = t
        self.within = Vec__36() if within is None else within

    def copy__(self):
        return Lasting__1(self.held, self.depth, self.at, self.what, self.t, self.within.copy__())

    def set__(self, x):
        self.held = x.held
        self.depth = x.depth
        self.at = x.at
        self.what = x.what
        self.t = x.t
        self.within.set__(x.within)


# program.sk:1340
def isFunctional__1(p, t):
    if (t.kind == 12):
        return Error__5(1, True)
    if isAround__1(t):
        t__832 = t.of
        def make__831(x):
            return isFunctional__1(p, x)
        return anyOf__1(t__832, make__831)
    if (not isRecord__1(t)):
        return Error__5(1, False)
    if (known_ := get__7(p.calls, t)) is not None:
        return Error__5(1, known_)
    put__12(p.calls, t, False)
    tried__1024 = fieldsOf__1(p, t)
    got__833 = value__24(tried__1024)
    if got__833 is None:
        return Error__5(0, error__30(tried__1024))
    t__835 = got__833.types
    def make__834(x):
        return isFunctional__1(p, x)
    tried__1025 = anyOf__1(t__835, make__834)
    got__836 = value__5(tried__1025)
    if got__836 is None:
        return Error__5(0, error__6(tried__1025))
    is_ = got__836
    put__12(p.calls, t, is_)
    return Error__5(1, is_)


# program.sk:59
def add__14(to_, of):
    if (all_ := of) is not None:
        for h in each__24(all_.of):
            if (not contains__1(to_, h.copy__())):
                pushBack__17(to_, h.copy__())
    return ()


# vec.sk:67
def pushBack__34(v, item):
    if (v.count == room__35(v)):
        grow__47(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__837 = item.copy__()
    (s__838 := array__(v.items.a)).a[s__838.o + (n__ if (n__ := v.count) < s__838.n else outside__(n__, s__838.n))].set__(t__837)
    v.count = ((v.count + 1) & 4294967295)
    return ()


# check.sk:428
def turn__1(k, by, at, what, t):
    pushBack__34(k.p.late, Late__1(t, by, k.of, at, filled__2(b'%: it may be to what % has for this turn of the for', array__([what, by.fn_.name]))))
    return ()


# check.sk:454
def isTrusted__1(k, x):
    got__839 = k.of
    if got__839 is None:
        return False
    of = got__839
    f = of.fn_
    if (x.maker is not None):
        return False
    for i in range(size__12(f.params)):
        if (name := at__31(f.names, i).v) is not None:
            if same__2(name.text, x.name):
                for letter in lettersOf__1(at__5(f.params, i).v):
                    for t in each__15(f.params):
                        if mayChange__1(t, letter):
                            return True
    return False


# check.sk:418
def isWithin__1(x, of):
    if (maker := of.maker) is not None:
        for y in each__22(x.within):
            if (y is maker):
                return True
    return False


# vec.sk:7
def size__41(v):
    return v.count


# vec.sk:109
def at__50(v, i):
    return (s__840 := all__59(v)).a[s__840.o + (n__ if (n__ := i) < s__840.n else outside__(n__, s__840.n))]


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
def size__42(v):
    return v.count


# vec.sk:109
def at__51(v, i):
    return (s__841 := all__60(v)).a[s__841.o + (n__ if (n__ := i) < s__841.n else outside__(n__, s__841.n))]


# vec.sk:7
def size__43(v):
    return v.count


# vec.sk:11
def all__41(v):
    return part__(array__(v.items.a), 0, v.count)


# map.sk:35
def same__5(a, b):
    return (a is b)


# vec.sk:11
def all__42(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__18(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__26(v, count):
    while True:
        gives__842 = max__1(room__18(v), 4)
        break
        break
    room_ = gives__842
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Hold__1(), Hold__1.copy__)
    return ()


# vec.sk:113
def each__24(v):
    for i in range(size__34(v)):
        yield at__65(v, i).copy__()


# map.sk:53
def size__44(m):
    return size__45(m.entries)


# vec.sk:86
def pop__5(v):
    if (not (v.count != 0)):
        return None
    v.count = (n__ if 0 <= (n__ := v.count - 1) else over__())
    return (s__843 := array__(v.items.a)).a[s__843.o + (n__ if (n__ := v.count) < s__843.n else outside__(n__, s__843.n))]


# vec.sk:110
def at__52(v, i):
    return (s__844 := all__61(v)).a[s__844.o + (n__ if (n__ := i) < s__844.n else outside__(n__, s__844.n))]


# vec.sk:7
def size__45(v):
    return v.count


# map.sk:102
def grow__27(m):
    count = max__1((n__ if (n__ := size__3(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__3(m.slots, count)
    for i in range(size__45(m.entries)):
        slot__9(m, at__52(m.entries, i).hash_, i)
    return ()


# map.sk:112
def slot__9(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__36(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__36(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())
    return ()


# vec.sk:67
def pushBack__35(v, item):
    if (v.count == room__36(v)):
        grow__48(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__845 = item.copy__()
    (s__846 := array__(v.items.a)).a[s__846.o + (n__ if (n__ := v.count) < s__846.n else outside__(n__, s__846.n))].set__(t__845)
    v.count = ((v.count + 1) & 4294967295)
    return ()


# vec.sk:109
def at__53(v, i):
    return (s__847 := all__62(v)).a[s__847.o + (n__ if (n__ := i) < s__847.n else outside__(n__, s__847.n))]


# map.sk:35
def same__6(a, b):
    return (a == b)


# vec.sk:110
def at__54(v, i):
    return (s__848 := all__63(v)).a[s__848.o + (n__ if (n__ := i) < s__848.n else outside__(n__, s__848.n))]


# vec.sk:7
def size__46(v):
    return v.count


# map.sk:102
def grow__28(m):
    count = max__1((n__ if (n__ := size__3(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__3(m.slots, count)
    for i in range(size__46(m.entries)):
        slot__10(m, at__54(m.entries, i).hash_, i)
    return ()


# map.sk:112
def slot__10(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__36(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__36(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())
    return ()


# vec.sk:67
def pushBack__36(v, item):
    if (v.count == room__37(v)):
        grow__49(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__849 = item.copy__()
    (s__850 := array__(v.items.a)).a[s__850.o + (n__ if (n__ := v.count) < s__850.n else outside__(n__, s__850.n))].set__(t__849)
    v.count = ((v.count + 1) & 4294967295)
    return ()


# vec.sk:26
def room__19(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__29(v, count):
    while True:
        gives__851 = max__1(room__19(v), 4)
        break
        break
    room_ = gives__851
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, None)
    return ()


# vec.sk:7
def size__47(v):
    return v.count


# vec.sk:110
def at__55(v, i):
    return (s__852 := all__26(v)).a[s__852.o + (n__ if (n__ := i) < s__852.n else outside__(n__, s__852.n))]


class Act__1(Thing__):
    __slots__ = ('at', 'is_',)
    things__ = {'is_': 0}

    def __init__(self, at=None, is_=None):
        self.at = at
        self.is_ = Do__1() if is_ is None else is_

    def copy__(self):
        return Act__1(self.at, self.is_.copy__())

    def set__(self, x):
        self.at = x.at
        self.is_.set__(x.is_)


# typed.sk:1076
def step___2(e, s, at, to_):
    u__853 = s.is_
    if (x := (u__853.v__ if u__853.tag__ == 0 else None)) is not None:
        tried__510 = step___19(e, x, at, to_)
        got__854 = value__1(tried__510)
        if got__854 is None:
            return Error__1(0, error__1(tried__510))
    else:
        u__855 = s.is_
        if (x := (u__855.v__ if u__855.tag__ == 1 else None)) is not None:
            tried__511 = step___20(e, x, at, to_)
            got__856 = value__1(tried__511)
            if got__856 is None:
                return Error__1(0, error__1(tried__511))
        else:
            u__857 = s.is_
            if (x := (u__857.v__ if u__857.tag__ == 2 else None)) is not None:
                tried__512 = step___21(e, x, at, to_)
                got__858 = value__1(tried__512)
                if got__858 is None:
                    return Error__1(0, error__1(tried__512))
            else:
                u__859 = s.is_
                if (x := (u__859.v__ if u__859.tag__ == 3 else None)) is not None:
                    tried__513 = step___22(e, x, at, to_)
                    got__860 = value__1(tried__513)
                    if got__860 is None:
                        return Error__1(0, error__1(tried__513))
                else:
                    u__861 = s.is_
                    if (x := (u__861.v__ if u__861.tag__ == 4 else None)) is not None:
                        tried__514 = step___23(e, x, at, to_)
                        got__862 = value__1(tried__514)
                        if got__862 is None:
                            return Error__1(0, error__1(tried__514))
                    else:
                        u__863 = s.is_
                        if (x := (u__863.v__ if u__863.tag__ == 5 else None)) is not None:
                            tried__515 = step___24(e, x, at, to_)
                            got__864 = value__1(tried__515)
                            if got__864 is None:
                                return Error__1(0, error__1(tried__515))
                        else:
                            u__865 = s.is_
                            if (x := (u__865.v__ if u__865.tag__ == 6 else None)) is not None:
                                tried__516 = step___25(e, x, at, to_)
                                got__866 = value__1(tried__516)
                                if got__866 is None:
                                    return Error__1(0, error__1(tried__516))
                            else:
                                u__867 = s.is_
                                if (x := (u__867.v__ if u__867.tag__ == 7 else None)) is not None:
                                    tried__517 = step___26(e, x, at, to_)
                                    got__868 = value__1(tried__517)
                                    if got__868 is None:
                                        return Error__1(0, error__1(tried__517))
                                else:
                                    u__869 = s.is_
                                    if (x := (u__869.v__ if u__869.tag__ == 8 else None)) is not None:
                                        tried__518 = step___27(e, x, at, to_)
                                        got__870 = value__1(tried__518)
                                        if got__870 is None:
                                            return Error__1(0, error__1(tried__518))
                                    else:
                                        u__871 = s.is_
                                        if (x := (u__871.v__ if u__871.tag__ == 9 else None)) is not None:
                                            tried__519 = step___28(e, x, at, to_)
                                            got__872 = value__1(tried__519)
                                            if got__872 is None:
                                                return Error__1(0, error__1(tried__519))
                                        else:
                                            u__873 = s.is_
                                            if (x := (u__873.v__ if u__873.tag__ == 10 else None)) is not None:
                                                tried__520 = step___29(e, x, at, to_)
                                                got__874 = value__1(tried__520)
                                                if got__874 is None:
                                                    return Error__1(0, error__1(tried__520))
                                            else:
                                                u__875 = s.is_
                                                if (x := (u__875.v__ if u__875.tag__ == 11 else None)) is not None:
                                                    tried__521 = step___30(e, x, at, to_)
                                                    got__876 = value__1(tried__521)
                                                    if got__876 is None:
                                                        return Error__1(0, error__1(tried__521))
                                                else:
                                                    u__877 = s.is_
                                                    if (x := (u__877.v__ if u__877.tag__ == 12 else None)) is not None:
                                                        tried__522 = step___31(e, x, at, to_)
                                                        got__878 = value__1(tried__522)
                                                        if got__878 is None:
                                                            return Error__1(0, error__1(tried__522))
                                                    else:
                                                        u__879 = s.is_
                                                        if (x := (u__879.v__ if u__879.tag__ == 13 else None)) is not None:
                                                            tried__523 = step___32(e, x, at, to_)
                                                            got__880 = value__1(tried__523)
                                                            if got__880 is None:
                                                                return Error__1(0, error__1(tried__523))
                                                        else:
                                                            u__881 = s.is_
                                                            if (x := (u__881.v__ if u__881.tag__ == 14 else None)) is not None:
                                                                tried__524 = step___33(e, x, at, to_)
                                                                got__882 = value__1(tried__524)
                                                                if got__882 is None:
                                                                    return Error__1(0, error__1(tried__524))
                                                            else:
                                                                u__883 = s.is_
                                                                if (x := (u__883.v__ if u__883.tag__ == 15 else None)) is not None:
                                                                    tried__525 = step___34(e, x, at, to_)
                                                                    got__884 = value__1(tried__525)
                                                                    if got__884 is None:
                                                                        return Error__1(0, error__1(tried__525))
                                                                else:
                                                                    u__885 = s.is_
                                                                    if (x := (u__885.v__ if u__885.tag__ == 16 else None)) is not None:
                                                                        tried__526 = step___35(e, x, at, to_)
                                                                        got__886 = value__1(tried__526)
                                                                        if got__886 is None:
                                                                            return Error__1(0, error__1(tried__526))
                                                                    else:
                                                                        fatal__1(b'sk: an Act of none')
    return Error__1(1, ())


# typed.sk:105
def kUnit__1():
    return Kind__1(1, ())


# source.sk:191
def orElse__6(x, other):
    got__887 = x
    if got__887 is None:
        return other
    return got__887


class VWhole__1(Thing__):
    __slots__ = ('which',)
    things__ = {'which': 0}

    def __init__(self, which=None):
        self.which = Vec__54() if which is None else which

    def copy__(self):
        return VWhole__1(self.which.copy__())

    def set__(self, x):
        self.which.set__(x.which)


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
def pushBack__37(v, item):
    if (v.count == room__38(v)):
        grow__50(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__888 = item.copy__()
    (s__889 := array__(v.items.a)).a[s__889.o + (n__ if (n__ := v.count) < s__889.n else outside__(n__, s__889.n))].set__(t__888)
    v.count = ((v.count + 1) & 4294967295)
    return ()


# typed.sk:335
def kWhole__1(of):
    return Kind__1(47, of)


class Do__1(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = None if v__ is UNSET__ else v__

    def copy__(self):
        if self.tag__ == 8:
            return Do__1(8, self.v__.copy__())
        if self.tag__ == 9:
            return Do__1(9, self.v__.copy__())
        if self.tag__ == 10:
            return Do__1(10, self.v__.copy__())
        if self.tag__ == 11:
            return Do__1(11, self.v__.copy__())
        if self.tag__ == 13:
            return Do__1(13, self.v__.copy__())
        if self.tag__ == 14:
            return Do__1(14, self.v__.copy__())
        if self.tag__ == 15:
            return Do__1(15, self.v__.copy__())
        return Do__1(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


# vec.sk:26
def room__20(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__30(v, count):
    while True:
        gives__890 = max__1(room__20(v), 4)
        break
        break
    room_ = gives__890
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Act__1(), Act__1.copy__)
    return ()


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


# map.sk:79
def get__12(m, key):
    got__891 = which__4(m, key)
    if got__891 is None:
        return None
    i = got__891
    return at__39(m.entries, i).value


# vec.sk:26
def room__21(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__31(v, count):
    while True:
        gives__892 = max__1(room__21(v), 4)
        break
        break
    room_ = gives__892
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Todo__1(), Todo__1.copy__)
    return ()


# vec.sk:109
def at__56(v, i):
    return item__(all__64(v), i)


# vec.sk:26
def room__22(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__32(v, count):
    while True:
        gives__893 = max__1(room__22(v), 4)
        break
        break
    room_ = gives__893
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, None)
    return ()


# map.sk:79
def get__13(m, key):
    got__894 = which__20(m, key)
    if got__894 is None:
        return None
    i = got__894
    return at__66(m.entries, i).value


# go.sk:115
def typeAs__1(g, t):
    kind = t.kind
    if (kind == 0):
        return Error__3(1, filled__2((b'int%' if isSigned__1(t) else b'uint%'), array__([said__4(num__2(t.count))])))
    if (kind == 1):
        return Error__3(1, filled__1(b'float%', rest__2(all__2(t.name), 1)))
    if (kind == 2):
        return Error__3(1, text__2(b'bool'))
    if (kind == 4):
        return Error__3(1, text__2(b'string'))
    if (kind == 3):
        return Error__3(1, text__2(b'struct{}'))
    if (kind == 19):
        return Error__3(1, text__2(b''))
    if (kind == 7):
        tried__536 = goType__1(g, to__1(t))
        got__895 = value__3(tried__536)
        if got__895 is None:
            return Error__3(0, error__3(tried__536))
        return Error__3(1, filled__2(b'*%', array__([got__895])))
    if (kind == 8):
        tried__537 = goType__1(g, to__1(t))
        got__896 = value__3(tried__537)
        if got__896 is None:
            return Error__3(0, error__3(tried__537))
        of = got__896
        return Error__3(1, (of if isNil__1(t) else filled__2(b'maybe__[%]', array__([of]))))
    if (kind == 9):
        tried__538 = goType__1(g, to__1(t))
        got__897 = value__3(tried__538)
        if got__897 is None:
            return Error__3(0, error__3(tried__538))
        return Error__3(1, filled__2(b'[]%', array__([got__897])))
    if (kind == 10):
        t__899 = said__4(num__2(t.count))
        tried__539 = goType__1(g, to__1(t))
        got__898 = value__3(tried__539)
        if got__898 is None:
            return Error__3(0, error__3(tried__539))
        return Error__3(1, filled__2(b'[%]%', array__([t__899, got__898])))
    if (kind == 11):
        b = Vec__5()
        append__2(b, b'struct{')
        for i in range(size__12(t.of)):
            append__2(b, (b'a' if (i == 0) else b'; a'))
            append__6(b, i)
            append__2(b, b' ')
            t__901 = b
            tried__540 = goType__1(g, at__26(t.of, i).v)
            got__900 = value__3(tried__540)
            if got__900 is None:
                return Error__3(0, error__3(tried__540))
            append__5(t__901, got__900)
        append__2(b, b'}')
        return Error__3(1, text__1(all__1(b)))
    if (kind == 12):
        if (item := iterated__1(t)) is not None:
            tried__541 = goType__1(g, item)
            got__902 = value__3(tried__541)
            if got__902 is None:
                return Error__3(0, error__3(tried__541))
            return Error__3(1, filled__2(b'func(func(%) bool)', array__([got__902])))
        b = Vec__5()
        append__2(b, b'func(')
        takes_ = takes__3(t)
        for i in range(takes_.n):
            append__2(b, (b'' if (i == 0) else b', '))
            t__904 = b
            tried__542 = goType__1(g, takes_.a[takes_.o + (n__ if (n__ := i) < takes_.n else outside__(n__, takes_.n))])
            got__903 = value__3(tried__542)
            if got__903 is None:
                return Error__3(0, error__3(tried__542))
            append__5(t__904, got__903)
        append__2(b, b') ')
        t__906 = b
        tried__543 = goType__1(g, gives__1(t))
        got__905 = value__3(tried__543)
        if got__905 is None:
            return Error__3(0, error__3(tried__543))
        append__5(t__906, got__905)
        return Error__3(1, text__1(trimmed__1(all__2(text__1(all__1(b))))))
    if isRecord__1(t):
        return structAs__1(g, t)
    fatal__1(b'shiton: a type Go is not to come to')


# map.sk:131
def put__18(m, key, value):
    if (at := find__16(m, key)) is not None:
        at.v = value
    else:
        add__17(m, Keyed__15(key, value, hash__4(key)))
    return ()


# vec.sk:7
def size__48(v):
    return v.count


# go.sk:1254
def steps__3(g, all_):
    for i in range(all_.n):
        around = Vec__36()
        swap__(around, g.fresh, 0)
        g.at = all_.a[all_.o + (n__ if (n__ := i) < all_.n else outside__(n__, all_.n))].at
        tried__392 = does__2(g, all_.a[all_.o + (n__ if (n__ := i) < all_.n else outside__(n__, all_.n))])
        got__907 = value__1(tried__392)
        if got__907 is None:
            return Error__1(0, error__1(tried__392))
        swap__(around, g.fresh, 0)
        for x in each__22(around):
            tried__393 = ends__3(g.p, x.t)
            got__908 = value__5(tried__393)
            if got__908 is None:
                return Error__1(0, error__6(tried__393))
            if got__908:
                tried__394 = ending__1(g, all__24(around), rest__4(all_, (n__ if (n__ := i + 1) <= 4294967295 else over__())))
                got__909 = value__1(tried__394)
                if got__909 is None:
                    return Error__1(0, error__1(tried__394))
                return Error__1(1, ())
    return Error__1(1, ())


# vec.sk:26
def room__23(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__33(v, count):
    while True:
        gives__910 = max__1(room__23(v), 4)
        break
        break
    room_ = gives__910
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: PyTodo__1(), PyTodo__1.copy__)
    return ()


# typed.sk:1037
def box__2(o, s):
    u__911 = s.is_
    if (x := (u__911.v__ if u__911.tag__ == 0 else None)) is not None:
        box__3(o, x)
    else:
        u__912 = s.is_
        if (x := (u__912.v__ if u__912.tag__ == 1 else None)) is not None:
            box__4(o, x)
        else:
            u__913 = s.is_
            if (x := (u__913.v__ if u__913.tag__ == 2 else None)) is not None:
                box__5(o, x)
            else:
                u__914 = s.is_
                if (x := (u__914.v__ if u__914.tag__ == 3 else None)) is not None:
                    box__6(o, x)
                else:
                    u__915 = s.is_
                    if (x := (u__915.v__ if u__915.tag__ == 4 else None)) is not None:
                        box__7(o, x)
                    else:
                        u__916 = s.is_
                        if (x := (u__916.v__ if u__916.tag__ == 5 else None)) is not None:
                            box__8(o, x)
                        else:
                            u__917 = s.is_
                            if (x := (u__917.v__ if u__917.tag__ == 6 else None)) is not None:
                                box__9(o, x)
                            else:
                                u__918 = s.is_
                                if (x := (u__918.v__ if u__918.tag__ == 7 else None)) is not None:
                                    box__10(o, x)
                                else:
                                    u__919 = s.is_
                                    if (x := (u__919.v__ if u__919.tag__ == 8 else None)) is not None:
                                        box__11(o, x)
                                    else:
                                        u__920 = s.is_
                                        if (x := (u__920.v__ if u__920.tag__ == 9 else None)) is not None:
                                            box__12(o, x)
                                        else:
                                            u__921 = s.is_
                                            if (x := (u__921.v__ if u__921.tag__ == 10 else None)) is not None:
                                                box__13(o, x)
                                            else:
                                                u__922 = s.is_
                                                if (x := (u__922.v__ if u__922.tag__ == 11 else None)) is not None:
                                                    box__14(o, x)
                                                else:
                                                    u__923 = s.is_
                                                    if (x := (u__923.v__ if u__923.tag__ == 12 else None)) is not None:
                                                        box__15(o, x)
                                                    else:
                                                        u__924 = s.is_
                                                        if (x := (u__924.v__ if u__924.tag__ == 13 else None)) is not None:
                                                            box__16(o, x)
                                                        else:
                                                            u__925 = s.is_
                                                            if (x := (u__925.v__ if u__925.tag__ == 14 else None)) is not None:
                                                                box__17(o, x)
                                                            else:
                                                                u__926 = s.is_
                                                                if (x := (u__926.v__ if u__926.tag__ == 15 else None)) is not None:
                                                                    box__18(o, x)
                                                                else:
                                                                    u__927 = s.is_
                                                                    if (x := (u__927.v__ if u__927.tag__ == 16 else None)) is not None:
                                                                        box__19(o, x)
                                                                    else:
                                                                        fatal__1(b'sk: an Act of none')
    return ()


# python.sk:1337
def target__1(y, x):
    if (not is__2(x.name, b'_')):
        return own__2(y, x.name)
    name = named__3(y, b'unread')
    x.called = name
    return name


# python.sk:121
def named__3(y, name):
    y.count = (n__ if (n__ := y.count + 1) <= 4294967295 else over__())
    return filled__2(b'%__%', array__([text__2(name), said__4(num__2(y.count))]))


# python.sk:1347
def boxes__1(y, x):
    x.home = y.frame
    if x.boxed:
        name = own__2(y, x.name)
        say__6(y, b'% = Box__(%)', array__([name, name]))
    return ()


# typed.sk:959
def does__1(o, s):
    u__928 = s.is_
    if (x := (u__928.v__ if u__928.tag__ == 0 else None)) is not None:
        tried__1157 = does__3(o, x)
        got__929 = value__1(tried__1157)
        if got__929 is None:
            return Error__1(0, error__1(tried__1157))
    else:
        u__930 = s.is_
        if (x := (u__930.v__ if u__930.tag__ == 1 else None)) is not None:
            tried__1158 = does__4(o, x)
            got__931 = value__1(tried__1158)
            if got__931 is None:
                return Error__1(0, error__1(tried__1158))
        else:
            u__932 = s.is_
            if (x := (u__932.v__ if u__932.tag__ == 2 else None)) is not None:
                tried__1159 = does__5(o, x)
                got__933 = value__1(tried__1159)
                if got__933 is None:
                    return Error__1(0, error__1(tried__1159))
            else:
                u__934 = s.is_
                if (x := (u__934.v__ if u__934.tag__ == 3 else None)) is not None:
                    tried__1160 = does__6(o, x)
                    got__935 = value__1(tried__1160)
                    if got__935 is None:
                        return Error__1(0, error__1(tried__1160))
                else:
                    u__936 = s.is_
                    if (x := (u__936.v__ if u__936.tag__ == 4 else None)) is not None:
                        tried__1161 = does__7(o, x)
                        got__937 = value__1(tried__1161)
                        if got__937 is None:
                            return Error__1(0, error__1(tried__1161))
                    else:
                        u__938 = s.is_
                        if (x := (u__938.v__ if u__938.tag__ == 5 else None)) is not None:
                            tried__1162 = does__8(o, x)
                            got__939 = value__1(tried__1162)
                            if got__939 is None:
                                return Error__1(0, error__1(tried__1162))
                        else:
                            u__940 = s.is_
                            if (x := (u__940.v__ if u__940.tag__ == 6 else None)) is not None:
                                tried__1163 = does__9(o, x)
                                got__941 = value__1(tried__1163)
                                if got__941 is None:
                                    return Error__1(0, error__1(tried__1163))
                            else:
                                u__942 = s.is_
                                if (x := (u__942.v__ if u__942.tag__ == 7 else None)) is not None:
                                    tried__1164 = does__10(o, x)
                                    got__943 = value__1(tried__1164)
                                    if got__943 is None:
                                        return Error__1(0, error__1(tried__1164))
                                else:
                                    u__944 = s.is_
                                    if (x := (u__944.v__ if u__944.tag__ == 8 else None)) is not None:
                                        tried__1165 = does__11(o, x)
                                        got__945 = value__1(tried__1165)
                                        if got__945 is None:
                                            return Error__1(0, error__1(tried__1165))
                                    else:
                                        u__946 = s.is_
                                        if (x := (u__946.v__ if u__946.tag__ == 9 else None)) is not None:
                                            tried__1166 = does__12(o, x)
                                            got__947 = value__1(tried__1166)
                                            if got__947 is None:
                                                return Error__1(0, error__1(tried__1166))
                                        else:
                                            u__948 = s.is_
                                            if (x := (u__948.v__ if u__948.tag__ == 10 else None)) is not None:
                                                tried__1167 = does__13(o, x)
                                                got__949 = value__1(tried__1167)
                                                if got__949 is None:
                                                    return Error__1(0, error__1(tried__1167))
                                            else:
                                                u__950 = s.is_
                                                if (x := (u__950.v__ if u__950.tag__ == 11 else None)) is not None:
                                                    tried__1168 = does__14(o, x)
                                                    got__951 = value__1(tried__1168)
                                                    if got__951 is None:
                                                        return Error__1(0, error__1(tried__1168))
                                                else:
                                                    u__952 = s.is_
                                                    if (x := (u__952.v__ if u__952.tag__ == 12 else None)) is not None:
                                                        tried__1169 = does__15(o, x)
                                                        got__953 = value__1(tried__1169)
                                                        if got__953 is None:
                                                            return Error__1(0, error__1(tried__1169))
                                                    else:
                                                        u__954 = s.is_
                                                        if (x := (u__954.v__ if u__954.tag__ == 13 else None)) is not None:
                                                            tried__1170 = does__16(o, x)
                                                            got__955 = value__1(tried__1170)
                                                            if got__955 is None:
                                                                return Error__1(0, error__1(tried__1170))
                                                        else:
                                                            u__956 = s.is_
                                                            if (x := (u__956.v__ if u__956.tag__ == 14 else None)) is not None:
                                                                tried__1171 = does__17(o, x)
                                                                got__957 = value__1(tried__1171)
                                                                if got__957 is None:
                                                                    return Error__1(0, error__1(tried__1171))
                                                            else:
                                                                u__958 = s.is_
                                                                if (x := (u__958.v__ if u__958.tag__ == 15 else None)) is not None:
                                                                    tried__1172 = does__18(o, x)
                                                                    got__959 = value__1(tried__1172)
                                                                    if got__959 is None:
                                                                        return Error__1(0, error__1(tried__1172))
                                                                else:
                                                                    u__960 = s.is_
                                                                    if (x := (u__960.v__ if u__960.tag__ == 16 else None)) is not None:
                                                                        tried__1173 = does__19(o, x)
                                                                        got__961 = value__1(tried__1173)
                                                                        if got__961 is None:
                                                                            return Error__1(0, error__1(tried__1173))
                                                                    else:
                                                                        fatal__1(b'sk: an Act of none')
    return Error__1(1, ())


# core.sk:157
def rest__4(s, off):
    return part__(s, off, (n__ if 0 <= (n__ := s.n - off) else over__()))


# python.sk:1388
def ending__2(y, vars_, all_):
    ends_ = Vec__2()
    for x in each__26(vars_):
        tried__721 = ends__3(y.p, x.t)
        got__962 = value__5(tried__721)
        if got__962 is None:
            return Error__1(0, error__6(tried__721))
        if got__962:
            pushBack__2(ends_, ended__1(y, x.t, local__3(y, x, False)))
    if (not (size__5(ends_) != 0)):
        tried__722 = steps__2(y, all_)
        got__963 = value__1(tried__722)
        if got__963 is None:
            return Error__1(0, error__1(tried__722))
        return Error__1(1, ())
    say__5(y, b'try:')
    y.deep = (n__ if (n__ := y.deep + 1) <= 4294967295 else over__())
    before = size__5(y.lines)
    tried__723 = steps__2(y, all_)
    got__964 = value__1(tried__723)
    if got__964 is None:
        return Error__1(0, error__1(tried__723))
    if (size__5(y.lines) == before):
        say__5(y, b'pass')
    y.deep = (n__ if 0 <= (n__ := y.deep - 1) else over__())
    say__5(y, b'finally:')
    i = size__5(ends_)
    while (i != 0):
        i = (n__ if 0 <= (n__ := i - 1) else over__())
        say__7(y, b'    %', at__12(ends_, i).v)
    return Error__1(1, ())


# python.sk:174
def isByte__1(t):
    return (t is int__1(4))


# python.sk:178
def class__1(y, t):
    if is__2(t.name, b'Array'):
        return Error__3(1, text__2(b'Array__'))
    if (layout__1(y.p, t) is not None):
        got__965 = y.at
        if got__965 is None:
            fatal__1(b"shiton: a struct of C's, nowhere")
        at = got__965
        return Error__3(0, noPython__1(at, b"has no %, a struct of C's", array__([said__5(t)])))
    if (known_ := get__13(y.classes, t)) is not None:
        return Error__3(1, known_)
    name = once__2(y, t.name)
    put__18(y.classes, t, name)
    pushBack__22(y.todo, PyTodo__1(name, t, None, None, None))
    return Error__3(1, name)


# python.sk:250
def copier__1(y, t):
    if isRecord__1(t):
        tried__1064 = class__1(y, t)
        got__966 = value__3(tried__1064)
        if got__966 is None:
            return Error__3(0, error__3(tried__1064))
        return Error__3(1, filled__2(b'%.copy__', array__([got__966])))
    if ((t.kind == 10) and (not hasThings__1(to__1(t)))):
        return Error__3(1, text__2(b'all__'))
    if (known_ := get__13(y.copiers, t)) is not None:
        return Error__3(1, known_)
    name = once__2(y, text__2(b'copy'))
    put__18(y.copiers, t, name)
    pushBack__22(y.todo, PyTodo__1(name, None, t, None, None))
    return Error__3(1, name)


# python.sk:270
def ender__2(y, t):
    if (known_ := get__13(y.enders, t)) is not None:
        return known_
    name = once__2(y, text__2(b'end'))
    put__18(y.enders, t, name)
    pushBack__22(y.todo, PyTodo__1(name, None, None, t, None))
    return name


# vec.sk:18
def all__43(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__24(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__34(v, count):
    while True:
        gives__967 = max__1(room__24(v), 4)
        break
        break
    room_ = gives__967
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Keyed__6(), Keyed__6.copy__)
    return ()


# vec.sk:11
def all__44(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:18
def all__45(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:110
def at__57(v, i):
    return (s__968 := all__65(v)).a[s__968.o + (n__ if (n__ := i) < s__968.n else outside__(n__, s__968.n))]


# map.sk:102
def grow__35(m):
    count = max__1((n__ if (n__ := size__3(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__3(m.slots, count)
    for i in range(size__9(m.entries)):
        slot__11(m, at__57(m.entries, i).hash_, i)
    return ()


# map.sk:112
def slot__11(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__36(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__36(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())
    return ()


# vec.sk:67
def pushBack__38(v, item):
    if (v.count == room__39(v)):
        grow__51(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__969 = item.copy__()
    (s__970 := array__(v.items.a)).a[s__970.o + (n__ if (n__ := v.count) < s__970.n else outside__(n__, s__970.n))].set__(t__969)
    v.count = ((v.count + 1) & 4294967295)
    return ()


# vec.sk:18
def all__46(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__25(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__36(v, count):
    while True:
        gives__971 = max__1(room__25(v), 4)
        break
        break
    room_ = gives__971
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Keyed__7(), Keyed__7.copy__)
    return ()


# vec.sk:11
def all__47(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:11
def all__48(v):
    return part__(array__(v.items.a), 0, v.count)


# map.sk:57
def which__16(m, key):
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
def room__26(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__37(v, count):
    while True:
        gives__972 = max__1(room__26(v), 4)
        break
        break
    room_ = gives__972
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Comment__1(), Comment__1.copy__)
    return ()


# parse.sk:771
def giving__1(p, at):
    while True:
        if (sees__1(p, b':') or isHeader__1(now__1(p))):
            gives__973 = text__2(b'')
            break
        else:
            tried__903 = name__1(p)
            got__974 = value__17(tried__903)
            if got__974 is None:
                return Error__9(0, error__25(tried__903))
            gives__973 = got__974.text
            break
        break
    name = gives__973
    t__976 = at
    t__977 = name
    tried__904 = within__1(p, name, True)
    got__975 = value__20(tried__904)
    if got__975 is None:
        return Error__9(0, error__28(tried__904))
    return Error__9(1, asExpr__7(Giving__1(t__976, t__977, got__975), at))


# parse.sk:432
def primary__1(p):
    at = now__1(p)
    if ((((((at.kind == 2) or (at.kind == 4)) or (at.kind == 3)) or says__1(at, b'true')) or says__1(at, b'false')) or says__1(at, b'null')):
        p.i = (n__ if (n__ := p.i + 1) <= 4294967295 else over__())
        return Error__9(1, asExpr__8(Literal__1(at.text), at))
    if takes__2(p, b'sizeof'):
        tried__873 = need__1(p, b'(')
        got__978 = value__17(tried__873)
        if got__978 is None:
            return Error__9(0, error__25(tried__873))
        got__978
        tried__874 = shape__1(p)
        got__979 = value__21(tried__874)
        if got__979 is None:
            return Error__9(0, error__29(tried__874))
        of = got__979
        tried__875 = need__1(p, b')')
        got__980 = value__17(tried__875)
        if got__980 is None:
            return Error__9(0, error__25(tried__875))
        got__980
        return Error__9(1, asExpr__9(SizeOf__1(of.copy__()), at))
    if takes__2(p, b'new'):
        tried__876 = shape__1(p)
        got__981 = value__21(tried__876)
        if got__981 is None:
            return Error__9(0, error__29(tried__876))
        made = New__1(of=got__981, args=None, parts=None)
        if sees__1(p, b'('):
            tried__877 = args__1(p)
            got__982 = value__34(tried__877)
            if got__982 is None:
                return Error__9(0, error__40(tried__877))
            made.args = got__982
        return Error__9(1, asExpr__3(made, at))
    if takes__2(p, b'('):
        tried__878 = argument__1(p)
        got__983 = value__9(tried__878)
        if got__983 is None:
            return Error__9(0, error__13(tried__878))
        first = got__983
        if sees__1(p, b'for'):
            tried__879 = gathered__1(p, first.copy__())
            got__984 = value__9(tried__879)
            if got__984 is None:
                return Error__9(0, error__13(tried__879))
            gathered = got__984
            tried__880 = need__1(p, b')')
            got__985 = value__17(tried__880)
            if got__985 is None:
                return Error__9(0, error__25(tried__880))
            got__985
            return Error__9(1, gathered.copy__())
        if takes__2(p, b')'):
            return Error__9(1, asExpr__10(Within__1(of=first.copy__()), at))
        several = Several__1()
        pushBack__41(several.items, first.copy__())
        while takes__2(p, b','):
            t__987 = several.items
            tried__881 = argument__1(p)
            got__986 = value__9(tried__881)
            if got__986 is None:
                return Error__9(0, error__13(tried__881))
            pushBack__41(t__987, got__986)
        tried__882 = need__1(p, b')')
        got__988 = value__17(tried__882)
        if got__988 is None:
            return Error__9(0, error__25(tried__882))
        got__988
        return Error__9(1, asExpr__11(several, at))
    if takes__2(p, b'['):
        list_ = Listed__1()
        while (not takes__2(p, b']')):
            t__990 = list_.items
            tried__883 = argument__1(p)
            got__989 = value__9(tried__883)
            if got__989 is None:
                return Error__9(0, error__13(tried__883))
            pushBack__41(t__990, got__989)
            if sees__1(p, b'for'):
                return Error__9(0, error__5(now__1(p), b'[a, b] is an array of so many: what comes of a for %', b'is made a list of by its type, Vec(x for x in y)'))
            if (not sees__1(p, b']')):
                tried__884 = need__1(p, b',')
                got__991 = value__17(tried__884)
                if got__991 is None:
                    return Error__9(0, error__25(tried__884))
                got__991
        return Error__9(1, asExpr__12(list_, at))
    if sees__1(p, b'c'):
        tried__885 = ofC__1(p)
        got__992 = value__3(tried__885)
        if got__992 is None:
            return Error__9(0, error__3(tried__885))
        return Error__9(1, asExpr__13(Name__1(got__992), at))
    if sees__1(p, b'sk'):
        tried__886 = flag__1(p)
        got__993 = value__3(tried__886)
        if got__993 is None:
            return Error__9(0, error__3(tried__886))
        return Error__9(1, asExpr__13(Name__1(got__993), at))
    if sees__1(p, b'{'):
        return Error__9(0, error__10(at, b'a value has no braces: T(a, b), or T: and its fields under it'))
    tried__887 = name__1(p)
    got__994 = value__17(tried__887)
    if got__994 is None:
        return Error__9(0, error__25(tried__887))
    return Error__9(1, asExpr__13(Name__1(got__994.text), at))


# parse.sk:548
def postfix__1(p, first):
    left = first.copy__()
    while True:
        at = now__1(p)
        if takes__2(p, b'.'):
            tried__890 = member__1(p)
            got__995 = value__17(tried__890)
            if got__995 is None:
                return Error__9(0, error__25(tried__890))
            name = got__995
            types = Vec__46()
            if (explicit__1(p, types) or sees__1(p, b'(')):
                tried__891 = called__2(p, left.copy__(), name.text, types, name)
                got__996 = value__9(tried__891)
                if got__996 is None:
                    return Error__9(0, error__13(tried__891))
                left.set__(got__996)
            else:
                left.set__(asExpr__14(Field__1(of=left.copy__(), name=name.text), name))
        elif takes__2(p, b'['):
            tried__892 = expression__1(p)
            got__997 = value__9(tried__892)
            if got__997 is None:
                return Error__9(0, error__13(tried__892))
            index = got__997
            tried__893 = need__1(p, b']')
            got__998 = value__17(tried__893)
            if got__998 is None:
                return Error__9(0, error__25(tried__893))
            got__998
            left.set__(asExpr__15(Index__1(of=left.copy__(), index=index.copy__()), at))
        else:
            u__999 = left.is_
            if (name := (u__999.v__ if u__999.tag__ == 13 else None)) is not None:
                types = Vec__46()
                if ((not explicit__1(p, types)) and (not sees__1(p, b'('))):
                    return Error__9(1, left.copy__())
                tried__894 = called__2(p, None, name.name, types, left.at)
                got__1000 = value__9(tried__894)
                if got__1000 is None:
                    return Error__9(0, error__13(tried__894))
                left.set__(got__1000)
            else:
                return Error__9(1, left.copy__())


# vec.sk:26
def room__27(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__38(v, count):
    while True:
        gives__1001 = max__1(room__27(v), 4)
        break
        break
    room_ = gives__1001
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Param__1(), Param__1.copy__)
    return ()


# parse.sk:926
def statement__1(p, chained):
    at = now__1(p)
    if (takes__2(p, b'if') or takes__2(p, b'when')):
        return condition__1(p, at, chained)
    if takes__2(p, b'for'):
        body = Body__1()
        tried__913 = through__1(p, body)
        got__1002 = value__32(tried__913)
        if got__1002 is None:
            return Error__28(0, error__38(tried__913))
        head_ = got__1002
        tried__914 = fill__1(p, body, False, False)
        got__1003 = value__1(tried__914)
        if got__1003 is None:
            return Error__28(0, error__1(tried__914))
        return Error__28(1, head_.copy__())
    if (takes__2(p, b'while') or takes__2(p, b'until')):
        tried__915 = expression__1(p)
        got__1004 = value__9(tried__915)
        if got__1004 is None:
            return Error__28(0, error__13(tried__915))
        test = got__1004
        t__1006 = at.text
        t__1007 = test.copy__()
        tried__916 = under__2(p, False, False)
        got__1005 = value__20(tried__916)
        if got__1005 is None:
            return Error__28(0, error__28(tried__916))
        loop_ = Loop__1(word=t__1006, test=t__1007, body=got__1005, close=None)
        return Error__28(1, asStep__1(loop_, at, at))
    if takes__2(p, b'loop'):
        tried__917 = under__2(p, True, False)
        got__1008 = value__20(tried__917)
        if got__1008 is None:
            return Error__28(0, error__28(tried__917))
        body = got__1008
        return Error__28(1, asStep__1(Loop__1(word=at.text, test=None, body=body, close=None), at, at))
    if takes__2(p, b'do'):
        tried__918 = under__2(p, True, False)
        got__1009 = value__20(tried__918)
        if got__1009 is None:
            return Error__28(0, error__28(tried__918))
        body = got__1009
        tried__919 = need__1(p, b'while')
        got__1010 = value__17(tried__919)
        if got__1010 is None:
            return Error__28(0, error__25(tried__919))
        close = got__1010
        tried__920 = expression__1(p)
        got__1011 = value__9(tried__920)
        if got__1011 is None:
            return Error__28(0, error__13(tried__920))
        test = got__1011
        tried__921 = ends__2(p)
        got__1012 = value__1(tried__921)
        if got__1012 is None:
            return Error__28(0, error__1(tried__921))
        return Error__28(1, asStep__1(Loop__1(word=at.text, test=test.copy__(), body=body, close=close), at, at))
    if takes__2(p, b'step'):
        while True:
            tried__922 = stepping__1(p)
            got__1014 = value__35(tried__922)
            if got__1014 is None:
                return Error__28(0, error__41(tried__922))
            gives__1013 = got__1014
            break
            break
        steps = gives__1013
        tried__923 = under__2(p, False, False)
        got__1015 = value__20(tried__923)
        if got__1015 is None:
            return Error__28(0, error__28(tried__923))
        body = got__1015
        return Error__28(1, asStep__2(Stepping__1(steps=taken__(steps, Vec__52(), 0), body=body), at, at))
    if takes__2(p, b'block'):
        tried__924 = name__1(p)
        got__1016 = value__17(tried__924)
        if got__1016 is None:
            return Error__28(0, error__25(tried__924))
        name = got__1016.text
        t__1018 = name
        tried__925 = within__1(p, name, False)
        got__1017 = value__20(tried__925)
        if got__1017 is None:
            return Error__28(0, error__28(tried__925))
        return Error__28(1, asStep__3(Block__1(t__1018, got__1017), at, at))
    if takes__2(p, b'break'):
        return leaving__1(p, at)
    if takes__2(p, b'yield'):
        t__1020 = p
        tried__926 = apart__2(p, at)
        got__1019 = value__9(tried__926)
        if got__1019 is None:
            return Error__28(0, error__13(tried__926))
        return otherwise__1(t__1020, asStep__4(Yield__1(got__1019), at, at), True)
    if takes__2(p, b'return'):
        of = None
        if (not over__1(p)):
            tried__927 = apart__2(p, at)
            got__1021 = value__9(tried__927)
            if got__1021 is None:
                return Error__28(0, error__13(tried__927))
            of = got__1021
        return otherwise__1(p, asStep__5(Return__1(copy__1(of)), at, at), (of is not None))
    if takes__2(p, b'tail'):
        tried__928 = expression__1(p)
        got__1022 = value__9(tried__928)
        if got__1022 is None:
            return Error__28(0, error__13(tried__928))
        of = got__1022
        tried__929 = ends__2(p)
        got__1023 = value__1(tried__929)
        if got__1023 is None:
            return Error__28(0, error__1(tried__929))
        u__1024 = of.is_
        if (not ((u__1024.v__ if u__1024.tag__ == 8 else None) is not None)):
            return Error__28(0, error__10(at, b'tail is of a call'))
        return Error__28(1, asStep__6(Tail__1(of.copy__()), at, at))
    if takes__2(p, b'throw'):
        t__1026 = p
        tried__930 = apart__2(p, at)
        got__1025 = value__9(tried__930)
        if got__1025 is None:
            return Error__28(0, error__13(tried__930))
        return otherwise__1(t__1026, asStep__7(Throw__1(got__1025), at, at), True)
    if (((at.kind == 1) and says__1(ahead__1(p, 1), b':')) and (ahead__1(p, 2).kind != 10)):
        tried__931 = name__1(p)
        got__1027 = value__17(tried__931)
        if got__1027 is None:
            return Error__28(0, error__25(tried__931))
        name = got__1027
        tried__932 = need__1(p, b':')
        got__1028 = value__17(tried__932)
        if got__1028 is None:
            return Error__28(0, error__25(tried__932))
        got__1028
        tried__933 = shape__1(p)
        got__1029 = value__21(tried__933)
        if got__1029 is None:
            return Error__28(0, error__29(tried__933))
        of = got__1029
        value = None
        if takes__2(p, b'='):
            tried__934 = value__22(p)
            got__1030 = value__9(tried__934)
            if got__1030 is None:
                return Error__28(0, error__13(tried__934))
            value = got__1030
        return otherwise__1(p, asStep__8(Local__1(name=name, of=of.copy__(), value=copy__1(value)), name, at), (value is not None))
    t__1032 = p
    tried__935 = expression__1(p)
    got__1031 = value__9(tried__935)
    if got__1031 is None:
        return Error__28(0, error__13(tried__935))
    tried__936 = given__4(t__1032, got__1031)
    got__1033 = value__9(tried__936)
    if got__1033 is None:
        return Error__28(0, error__13(tried__936))
    left = got__1033
    if (sees__1(p, b',') and (not (p.inside != 0))):
        return names__1(p, left.copy__(), at)
    op = now__1(p)
    if (ended__2(p) or (not isAssign__1(op))):
        return otherwise__1(p, asStep__9(Say__1(left.copy__()), at, at), True)
    p.i = (n__ if (n__ := p.i + 1) <= 4294967295 else over__())
    while True:
        if is__2(op.text, b'='):
            tried__937 = value__22(p)
            got__1035 = value__9(tried__937)
            if got__1035 is None:
                return Error__28(0, error__13(tried__937))
            gives__1034 = got__1035
            break
        else:
            tried__938 = expression__2(p, 1, True)
            got__1036 = value__9(tried__938)
            if got__1036 is None:
                return Error__28(0, error__13(tried__938))
            gives__1034 = got__1036
            break
        break
    of = gives__1034
    return otherwise__1(p, asStep__10(Assign__1(op=op.text, to=left.copy__(), value=of.copy__()), op, at), True)


# core.sk:22
def value__32(e):
    u__1037 = e
    got__1038 = None
    if u__1037.tag__ == 1:
        got__1038 = u__1037.v__
        u__1037.set__(Error__28())
    return got__1038


# core.sk:26
def error__38(e):
    u__1039 = e
    got__1040 = (u__1039.v__ if u__1039.tag__ == 0 else None)
    if got__1040 is None:
        return 0
    return got__1040


# vec.sk:67
def pushBack__39(v, item):
    if (v.count == room__40(v)):
        grow__52(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__1041 = item.copy__()
    (s__1042 := array__(v.items.a)).a[s__1042.o + (n__ if (n__ := v.count) < s__1042.n else outside__(n__, s__1042.n))].set__(t__1041)
    v.count = ((v.count + 1) & 4294967295)
    return ()


# parse.sk:845
def isHeader__1(t):
    if ((t.kind != 1) or (not t.word)):
        return False
    for word in split__1(bytesOf__(G__.headers), 32):
        if same__4(t.text, word):
            return True
    return ((is__2(t.text, b'return') or is__2(t.text, b'yield')) or is__2(t.text, b'tail'))


# vec.sk:26
def room__28(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__39(v, count):
    while True:
        gives__1043 = max__1(room__28(v), 4)
        break
        break
    room_ = gives__1043
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Slot__1(), Slot__1.copy__)
    return ()


# vec.sk:26
def room__29(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__40(v, count):
    while True:
        gives__1044 = max__1(room__29(v), 4)
        break
        break
    room_ = gives__1044
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Shape__1(), Shape__1.copy__)
    return ()


# vec.sk:18
def all__49(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:110
def at__58(v, i):
    return item__(all__66(v), i)


class Error__23(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        if self.tag__ == 1:
            return Error__23(1, self.v__.copy__())
        return Error__23(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


# vec.sk:7
def size__49(v):
    return v.count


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


# tree.sk:308
def asExpr__5(of, at):
    return Expr__1(at, ExprIs__1(9, of))


class Parts__1(Thing__):
    __slots__ = ('of',)
    things__ = {'of': 0}

    def __init__(self, of=None):
        self.of = Vec__55() if of is None else of

    def copy__(self):
        return Parts__1(self.of.copy__())

    def set__(self, x):
        self.of.set__(x.of)


class Error__24(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        return Error__24(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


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
def pushBack__40(v, item):
    if (v.count == room__41(v)):
        grow__53(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__1045 = item.copy__()
    (s__1046 := array__(v.items.a)).a[s__1046.o + (n__ if (n__ := v.count) < s__1046.n else outside__(n__, s__1046.n))].set__(t__1045)
    v.count = ((v.count + 1) & 4294967295)
    return ()


class Args__1(Thing__):
    __slots__ = ('of', 'under', 'chains',)
    things__ = {'of': 0}

    def __init__(self, of=None, under=0, chains=False):
        self.of = Vec__56() if of is None else of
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
        self.types = Vec__46() if types is None else types
        self.args = args

    def copy__(self):
        return Call__1(copy__1(self.on), self.name, self.types.copy__(), self.args)

    def set__(self, x):
        self.on = x.on
        self.name = x.name
        self.types.set__(x.types)
        self.args = x.args


# tree.sk:302
def asExpr__6(of, at):
    return Expr__1(at, ExprIs__1(8, of))


# vec.sk:7
def size__50(v):
    return v.count


# vec.sk:67
def pushBack__41(v, item):
    if (v.count == room__42(v)):
        grow__54(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__1047 = item.copy__()
    (s__1048 := array__(v.items.a)).a[s__1048.o + (n__ if (n__ := v.count) < s__1048.n else outside__(n__, s__1048.n))].set__(t__1047)
    v.count = ((v.count + 1) & 4294967295)
    return ()


# vec.sk:18
def all__50(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__30(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__41(v, count):
    while True:
        gives__1049 = max__1(room__30(v), 4)
        break
        break
    room_ = gives__1049
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Keyed__8(), Keyed__8.copy__)
    return ()


# check.sk:2017
def valued__2(k, e, at, unread__1050):
    op = e.op
    if (is__2(op, b'and') or is__2(op, b'or')):
        tried__81 = value__12(k, e.left)
        got__1051 = value__13(tried__81)
        if got__1051 is None:
            return Error__12(0, error__16(tried__81))
        tried__82 = truth__1(got__1051)
        got__1052 = value__13(tried__82)
        if got__1052 is None:
            return Error__12(0, error__16(tried__82))
        a = got__1052
        tried__83 = value__12(k, e.right)
        got__1053 = value__13(tried__83)
        if got__1053 is None:
            return Error__12(0, error__16(tried__83))
        tried__84 = truth__1(got__1053)
        got__1054 = value__13(tried__84)
        if got__1054 is None:
            return Error__12(0, error__16(tried__84))
        b = got__1054
        return Error__12(1, with__1(with__1(asValue__1(kLogic__1(op), boolean__1(), at), a), b))
    tried__85 = value__12(k, e.left)
    got__1055 = value__13(tried__85)
    if got__1055 is None:
        return Error__12(0, error__16(tried__85))
    tried__86 = some__1(got__1055)
    got__1056 = value__13(tried__86)
    if got__1056 is None:
        return Error__12(0, error__16(tried__86))
    a = got__1056
    tried__87 = value__12(k, e.right)
    got__1057 = value__13(tried__87)
    if got__1057 is None:
        return Error__12(0, error__16(tried__87))
    tried__88 = some__1(got__1057)
    got__1058 = value__13(tried__88)
    if got__1058 is None:
        return Error__12(0, error__16(tried__88))
    b = got__1058
    if (bindsOf__1(op) == 4):
        return comparison__1(k, op, a, b, at)
    if ((a.t is boolean__1()) and (b.t is boolean__1())):
        if ((is__2(op, b'&') or is__2(op, b'|')) or is__2(op, b'^')):
            return Error__12(1, with__1(with__1(asValue__1(kBinary__1(op), boolean__1(), at), a), b))
    if (is__2(op, b'<<') or is__2(op, b'>>')):
        t__1060 = k
        t__1061 = op
        tried__89 = numeric__1(a, at)
        got__1059 = value__13(tried__89)
        if got__1059 is None:
            return Error__12(0, error__16(tried__89))
        t__1063 = t__1060
        t__1064 = t__1061
        t__1065 = got__1059
        tried__90 = numeric__1(b, at)
        got__1062 = value__13(tried__90)
        if got__1062 is None:
            return Error__12(0, error__16(tried__90))
        return shift__1(t__1063, t__1064, t__1065, got__1062, at)
    tried__91 = peers__1(k, a, b, at)
    got__1066 = value__36(tried__91)
    if got__1066 is None:
        return Error__12(0, error__42(tried__91))
    two = got__1066
    if (x := copy__2(two.a.known)) is not None:
        if (y := copy__2(two.b.known)) is not None:
            t__1068 = at
            t__1069 = two.a.t
            tried__92 = folded__1(op, x.copy__(), y.copy__(), at, typeKnown__1(two.a.t))
            got__1067 = value__37(tried__92)
            if got__1067 is None:
                return Error__12(0, error__43(tried__92))
            return worked__1(t__1068, t__1069, got__1067)
    if (is__2(op, b'/') or is__2(op, b'%')):
        if (y := copy__2(two.b.known)) is not None:
            if isZero__1(y.copy__()):
                return Error__12(0, error__10(at, b'a division by 0'))
        t__1071 = k
        tried__93 = settled__1(k, two.a)
        got__1070 = value__13(tried__93)
        if got__1070 is None:
            return Error__12(0, error__16(tried__93))
        t__1073 = t__1071
        t__1074 = got__1070
        tried__94 = settled__1(k, two.b)
        got__1072 = value__13(tried__94)
        if got__1072 is None:
            return Error__12(0, error__16(tried__94))
        tried__95 = peers__1(t__1073, t__1074, got__1072, at)
        got__1075 = value__36(tried__95)
        if got__1075 is None:
            return Error__12(0, error__42(tried__95))
        two.set__(got__1075)
    return Error__12(1, with__1(with__1(asValue__1(kBinary__1(op), two.a.t, at), two.a), two.b))


# check.sk:1895
def valued__3(k, e, at, unread__1076):
    if is__2(e.op, b'*'):
        tried__72 = value__12(k, e.of)
        got__1077 = value__13(tried__72)
        if got__1077 is None:
            return Error__12(0, error__16(tried__72))
        tried__73 = some__1(got__1077)
        got__1078 = value__13(tried__73)
        if got__1078 is None:
            return Error__12(0, error__16(tried__73))
        return behind__2(got__1078, at)
    if is__2(e.op, b'&'):
        u__1079 = e.of.is_
        if (field := (u__1079.v__ if u__1079.tag__ == 6 else None)) is not None:
            return variantOrAddress__1(k, field, e.of.at, at)
        tried__74 = value__12(k, e.of)
        got__1080 = value__13(tried__74)
        if got__1080 is None:
            return Error__12(0, error__16(tried__74))
        tried__75 = some__1(got__1080)
        got__1081 = value__13(tried__75)
        if got__1081 is None:
            return Error__12(0, error__16(tried__75))
        return address__1(got__1081, at)
    if is__2(e.op, b'not'):
        tried__76 = value__12(k, e.of)
        got__1082 = value__13(tried__76)
        if got__1082 is None:
            return Error__12(0, error__16(tried__76))
        tried__77 = truth__1(got__1082)
        got__1083 = value__13(tried__77)
        if got__1083 is None:
            return Error__12(0, error__16(tried__77))
        v = got__1083
        made = with__1(asValue__1(kNot__1(), boolean__1(), at), v)
        if (n := copy__2(v.known)) is not None:
            made.known = num__3(isZero__1(n.copy__()))
        return Error__12(1, made)
    t__1086 = k
    tried__78 = value__12(k, e.of)
    got__1084 = value__13(tried__78)
    if got__1084 is None:
        return Error__12(0, error__16(tried__78))
    tried__79 = numeric__1(got__1084, at)
    got__1085 = value__13(tried__79)
    if got__1085 is None:
        return Error__12(0, error__16(tried__79))
    tried__80 = settled__1(t__1086, got__1085)
    got__1087 = value__13(tried__80)
    if got__1087 is None:
        return Error__12(0, error__16(tried__80))
    v = got__1087
    if is__2(e.op, b'-'):
        if ((not isNumber__1(v)) and (not isSigned__1(v.t))):
            return Error__12(0, error__17(at, b'a % has no sign', said__5(v.t)))
        if (n := copy__2(v.known)) is not None:
            return worked__1(at, v.t, minus__1(n.copy__()))
        zero = constant__1(num__1(0), v.t, at)
        return Error__12(1, with__1(with__1(asValue__1(kBinary__1(text__2(b'-')), v.t, at), zero), v))
    if (n := copy__2(v.known)) is not None:
        all_ = orElse__3(plus__1(signed__1(True, 1), minus__1(n.copy__())), num__1(0))
        if isNumber__1(v):
            return Error__12(1, constant__1(all_.copy__(), v.t, at))
        return Error__12(1, constant__1(wrapped__1(v.t, all_.copy__()), v.t, at))
    return Error__12(1, with__1(asValue__1(kFlip__1(), v.t, at), v))


# check.sk:1032
def valued__4(k, e, unread__1088, want):
    return value__23(k, e.of, want, 1)


# check.sk:1342
def valued__5(k, e, at, unread__1089):
    types = Vec__1()
    items = Vec__34()
    for i in range(size__50(e.items)):
        t__1093 = k
        t__1091 = k
        tried__59 = value__12(k, at__67(e.items, i))
        got__1090 = value__13(tried__59)
        if got__1090 is None:
            return Error__12(0, error__16(tried__59))
        tried__60 = taken__1(t__1091, got__1090)
        got__1092 = value__13(tried__60)
        if got__1092 is None:
            return Error__12(0, error__16(tried__60))
        tried__61 = concrete__1(t__1093, got__1092)
        got__1094 = value__13(tried__61)
        if got__1094 is None:
            return Error__12(0, error__16(tried__61))
        v = got__1094
        pushBack__43(items, v)
        pushBack__1(types, v.t)
    made = asValue__1(kTuple__1(), compound__1(11, text__2(b''), all__12(types)), at)
    made.holds = heldBy__1(all__67(items))
    append__14(made.of, all__67(items))
    return Error__12(1, made)


# check.sk:1381
def valued__6(k, e, at, want):
    item = None
    if (t := want) is not None:
        if (t.kind == 10):
            item = to__1(t)
    made = asValue__1(kList__1(), basic__1(16), at)
    for i in range(size__50(e.items)):
        t__1096 = made.of
        tried__62 = value__14(k, at__67(e.items, i), item)
        got__1095 = value__13(tried__62)
        if got__1095 is None:
            return Error__12(0, error__16(tried__62))
        pushBack__43(t__1096, got__1095)
    made.holds = heldBy__1(all__67(made.of))
    return Error__12(1, made)


# check.sk:1402
def valued__7(k, e, at, unread__1097):
    here_ = here__1(k, at)
    frame = frameOf__1(text__2(b'what a for gives'), nothing__1(), False)
    frame.here = here_
    pushBack__14(k.frames, frame)
    steps = Vec__37()
    body = Body__1()
    pushBack__39(body.steps, at__24(e.heads, 0).copy__())
    tried__63 = block___1(k, body, steps)
    got__1098 = value__5(tried__63)
    if got__1098 is None:
        return Error__12(0, error__6(tried__63))
    got__1098
    pop__7(k.frames)
    got__1099 = frame.puts
    if got__1099 is None:
        fatal__1(b'shiton: a for that gives nothing')
    puts = got__1099
    t = iterOf__1(puts.value.t)
    of = VClosure__1(steps=taken__(steps, Vec__37(), 0), puts=puts)
    pushBack__42(k.p.closed, Closed__1(t=t, puts=puts, here=here_))
    return Error__12(1, holding__1(asValue__1(kClosure__1(of), t, at), holding__2(2, here_)))


# check.sk:1720
def valued__8(k, e, at, unread__1100):
    t__1102 = k
    tried__64 = value__12(k, e.of)
    got__1101 = value__13(tried__64)
    if got__1101 is None:
        return Error__12(0, error__16(tried__64))
    return fieldOf__1(t__1102, got__1101, e.name, at)


# check.sk:1829
def valued__9(k, e, at, unread__1103):
    tried__65 = value__12(k, e.of)
    got__1104 = value__13(tried__65)
    if got__1104 is None:
        return Error__12(0, error__16(tried__65))
    tried__66 = some__1(got__1104)
    got__1105 = value__13(tried__66)
    if got__1105 is None:
        return Error__12(0, error__16(tried__66))
    v = got__1105
    tried__67 = value__12(k, e.index)
    got__1106 = value__13(tried__67)
    if got__1106 is None:
        return Error__12(0, error__16(tried__67))
    index = got__1106
    t = v.t
    if (t.kind == 10):
        tried__68 = given__1(k, index, int__1(6), e.index.at)
        got__1107 = value__13(tried__68)
        if got__1107 is None:
            return Error__12(0, error__16(tried__68))
        i = got__1107
        if (n := copy__2(i.known)) is not None:
            if (n.size >= t.count):
                return Error__12(0, error__18(e.index.at, b'% of %', array__([said__4(n.copy__()), said__4(num__2(t.count))])))
        made = with__1(with__1(asValue__1(kIndex__1(), to__1(t), at), v), i)
        made.place = v.place
        made.changes = v.changes
        made.root = v.root
        made.holds = v.holds
        return Error__12(1, made)
    if (t.kind == 9):
        tried__69 = given__1(k, index, int__1(6), e.index.at)
        got__1108 = value__13(tried__69)
        if got__1108 is None:
            return Error__12(0, error__16(tried__69))
        i = got__1108
        made = with__1(with__1(asValue__1(kIndex__1(), to__1(t), at), v), i)
        made.place = True
        made.changes = t.changes
        made.holds = v.holds
        return Error__12(1, made)
    to_ = behind__1(there__1(t))
    if (t.kind == 8):
        to_ = to__1(t)
    if ((not isRecord__1(to_)) or (not has__7(k.p.functions, text__2(b'at')))):
        if (t.kind == 7):
            return Error__12(0, error__9(at, array__([b'a *T is to one T: an index is of an array, a slice or ', b'what has an at()'])))
        return Error__12(0, error__17(at, b'a % has no index', said__5(t)))
    if isNumeric__1(index.t):
        tried__70 = given__1(k, index, int__1(6), e.index.at)
        got__1109 = value__13(tried__70)
        if got__1109 is None:
            return Error__12(0, error__16(tried__70))
        index = got__1109
    tried__71 = chosen__1(k, text__2(b'at'), at, array__([index]), v, array__([]))
    got__1110 = value__13(tried__71)
    if got__1110 is None:
        return Error__12(0, error__16(tried__71))
    got = got__1110
    if (isYielding__1(got) or got.throws_):
        return Error__12(0, error__9(at, array__([b'an at() of an index gives a pointer: it yields nothing and ', b'throws nothing'])))
    return behind__2(got, at)


# calls.sk:308
def valued__10(k, e, at, unread__1111):
    name = e.name
    p = k.p
    on = None
    if (of := copy__1(e.on)) is not None:
        tried__44 = value__12(k, of)
        got__1112 = value__13(tried__44)
        if got__1112 is None:
            return Error__12(0, error__16(tried__44))
        tried__45 = some__1(got__1112)
        got__1113 = value__13(tried__45)
        if got__1113 is None:
            return Error__12(0, error__16(tried__45))
        v = got__1113
        on = v
        while True:
            if ((v.t.kind == 7) or (v.t.kind == 8)):
                gives__1114 = to__1(v.t)
                break
            else:
                gives__1114 = v.t
                break
            break
        t = gives__1114
        if (t.kind == 5):
            tried__46 = fieldsOf__1(p, t)
            got__1115 = value__24(tried__46)
            if got__1115 is None:
                return Error__12(0, error__30(tried__46))
            if (get__10(got__1115, name) is not None):
                t__1117 = k
                tried__47 = fieldOf__1(k, v, name, at)
                got__1116 = value__13(tried__47)
                if got__1116 is None:
                    return Error__12(0, error__16(tried__47))
                return through__2(t__1117, got__1116, e, at)
    elif begins__2(all__2(name), b'c.'):
        return callIn__1(k, e, at)
    else:
        if ((find__13(k, name) is not None) or has__11(p.globals_, name)):
            t__1119 = k
            tried__48 = nameOf__1(k, name, at)
            got__1118 = value__13(tried__48)
            if got__1118 is None:
                return Error__12(0, error__16(tried__48))
            return through__2(t__1119, got__1118, e, at)
        if isOfLanguage__1(name):
            return ofLanguage__1(k, e, at)
        if (t := get__14(G__.plain, name)) is not None:
            return casting__1(k, e, t, at)
        if (has__8(p.records, name) or has__10(p.aliases, name)):
            if (record := get__15(p.records, name)) is not None:
                if ((size__5(record.types) != 0) and (not (size__36(e.types) != 0))):
                    return madeOf__1(k, name, None, e.args, at, False)
            tried__49 = saidIn__1(k, e, at)
            got__1120 = value__7(tried__49)
            if got__1120 is None:
                return Error__12(0, error__8(tried__49))
            t = got__1120
            if (not isRecord__1(t)):
                return Error__12(0, error__17(at, b'no % is made so', said__5(t)))
            return madeOf__1(k, t.name, t, e.args, at, False)
    if (not has__7(p.functions, name)):
        return Error__12(0, error__17(at, b'no function is named %', name))
    types = Vec__1()
    for i in range(size__36(e.types)):
        t__1122 = types
        tried__50 = typeOf__3(p, at__68(e.types, i), k.letters)
        got__1121 = value__7(tried__50)
        if got__1121 is None:
            return Error__12(0, error__8(tried__50))
        pushBack__1(t__1122, got__1121)
    args = Vec__34()
    for i in range(size__50(e.args.of)):
        t__1125 = args
        tried__51 = value__12(k, at__69(e.args.of, i))
        got__1123 = value__13(tried__51)
        if got__1123 is None:
            return Error__12(0, error__16(tried__51))
        tried__52 = some__1(got__1123)
        got__1124 = value__13(tried__52)
        if got__1124 is None:
            return Error__12(0, error__16(tried__52))
        pushBack__43(t__1125, got__1124)
    if (((is__2(name, b'take') and (on is None)) and (not (size__12(types) != 0))) and (size__38(args) == 1)):
        u__1126 = at__70(args, 0).v.is_
        if (var_ := (u__1126.v__ if u__1126.tag__ == 34 else None)) is not None:
            u = at__70(at__70(args, 0).v.of, 0).v
            if (not to__1(at__70(args, 0).v.t).changes):
                return Error__12(0, error__10(at__70(args, 0).v.at, b'take changes what it is of, and this is not to be changed'))
            tried__53 = zeroed__1(p, u.t, at, text__2(b'take leaves zeros'))
            got__1127 = value__1(tried__53)
            if got__1127 is None:
                return Error__12(0, error__1(tried__53))
            to_ = maybe__1(to__1(to__1(at__70(args, 0).v.t)))
            made_ = with__1(asValue__1(kTakeVariant__1(var_), to_, at), u)
            return Error__12(1, holding__1(made_, u.holds))
    return chosen__1(k, name, at, all__67(args), on, all__12(types))


# check.sk:1427
def valued__11(unread__1128, e, at, unread__1129):
    return Error__12(1, asValue__1(kUntyped__1(e), basic__1(18), at))


# check.sk:1075
def valued__12(k, e, at, unread__1130):
    tried__57 = typeOf__3(k.p, e.of, k.letters)
    got__1131 = value__7(tried__57)
    if got__1131 is None:
        return Error__12(0, error__8(tried__57))
    t = got__1131
    tried__58 = sound__2(k.p, t, at, True)
    got__1132 = value__1(tried__58)
    if got__1132 is None:
        return Error__12(0, error__1(tried__58))
    if (isOpaque__1(k.p, t) or (t.kind == 19)):
        return Error__12(0, error__17(at, b'nobody says how large a % is', said__5(t)))
    made = asValue__1(kSize__1(t), int__1(6), at)
    if (t is nothing__1()):
        made.known = num__1(0)
    elif (t.kind == 0):
        made.known = num__2((t.count // 8))
    return Error__12(1, made)


# calls.sk:28
def valued__13(k, e, at, unread__1133):
    p = k.p
    tried__34 = typeOf__3(p, e.of, k.letters)
    got__1134 = value__7(tried__34)
    if got__1134 is None:
        return Error__12(0, error__8(tried__34))
    t = got__1134
    if (not isRecord__1(t)):
        return Error__12(0, error__17(at, b'new makes a struct or a union, not a %', said__5(t)))
    tried__35 = isShort__1(p, t)
    got__1135 = value__5(tried__35)
    if got__1135 is None:
        return Error__12(0, error__6(tried__35))
    if got__1135:
        t__1138 = at
        t__1137 = said__5(t)
        tried__36 = why__1(p, t)
        got__1136 = value__3(tried__36)
        if got__1136 is None:
            return Error__12(0, error__3(tried__36))
        return Error__12(0, error__18(t__1138, b'new makes no %, which would be kept: %', array__([t__1137, got__1136])))
    if (p.gc and (not lives__1(p, t))):
        return Error__12(0, error__19(at, array__([b'new makes a struct by its name with a GC: which is a % here ', b'is known too late']), said__5(t)))
    t__1139 = p.gc
    if t__1139:
        tried__37 = ends__3(p, t)
        got__1140 = value__5(tried__37)
        if got__1140 is None:
            return Error__12(0, error__6(tried__37))
        t__1139 = got__1140
    if t__1139:
        return Error__12(0, error__19(at, array__([b'new makes no %: a GC ends nothing it keeps, and a destroy is ', b'called for that']), said__5(t)))
    tried__38 = sound__2(p, t, at, True)
    got__1141 = value__1(tried__38)
    if got__1141 is None:
        return Error__12(0, error__1(tried__38))
    tried__39 = fieldsOf__1(p, t)
    got__1142 = value__24(tried__39)
    if got__1142 is None:
        return Error__12(0, error__30(tried__39))
    fields = got__1142
    for of in each__15(fields.types):
        tried__40 = sound__1(p, of, at)
        got__1143 = value__1(tried__40)
        if got__1143 is None:
            return Error__12(0, error__1(tried__40))
    if (not has__3(p.heap, t)):
        put__15(p.heap, t, at)
    of = VNew__1()
    parts = Vec__34()
    if (args := e.args) is not None:
        tried__41 = madeOf__1(k, t.name, t, args, at, True)
        got__1144 = value__13(tried__41)
        if got__1144 is None:
            return Error__12(0, error__16(tried__41))
        made = got__1144
        u__1145 = made.is_
        if (x := (u__1145.v__ if u__1145.tag__ == 50 else None)) is not None:
            got = asValue__1(kNewConstruct__1(x), pointer__1(t, True), at)
            append__14(got.of, all__67(made.of))
            got.throws_ = made.throws_
            return Error__12(1, got)
        append__14(parts, all__67(made.of))
        for name in each__3(fields.names):
            pushBack__37(of.which, Which__1(name, 0))
    else:
        while True:
            if (under := e.parts) is not None:
                gives__1146 = under
                break
            else:
                gives__1146 = Parts__1()
                break
            break
        said_ = gives__1146
        tried__42 = partsOf__1(k, said_, t, at, of.which, parts)
        got__1147 = value__1(tried__42)
        if got__1147 is None:
            return Error__12(0, error__1(tried__42))
    for v in each__18(parts):
        tried__43 = isFunctional__1(p, v.t)
        got__1148 = value__5(tried__43)
        if got__1148 is None:
            return Error__12(0, error__6(tried__43))
        if got__1148:
            lasts__1(k, v.holds, -1, v.at, text__2(b'kept in what new makes'), v.t)
    made = asValue__1(kNew__1(of), pointer__1(t, True), at)
    append__14(made.of, all__67(parts))
    return Error__12(1, made)


# calls.sk:8
def valued__14(k, e, at, unread__1149):
    tried__31 = typeOf__3(k.p, e.of, k.letters)
    got__1150 = value__7(tried__31)
    if got__1150 is None:
        return Error__12(0, error__8(tried__31))
    t = got__1150
    of = VWhole__1()
    parts = Vec__34()
    tried__32 = partsOf__1(k, e.parts, t, at, of.which, parts)
    got__1151 = value__1(tried__32)
    if got__1151 is None:
        return Error__12(0, error__1(tried__32))
    for v in each__18(parts):
        tried__33 = ended__3(k, t, v, v.at)
        got__1152 = value__1(tried__33)
        if got__1152 is None:
            return Error__12(0, error__1(tried__33))
    made = asValue__1(kWhole__1(of), t, at)
    append__14(made.of, all__67(parts))
    made.holds = heldBy__1(all__67(parts))
    return Error__12(1, made)


# check.sk:1097
def valued__15(k, e, at, unread__1153):
    return nameOf__1(k, e.name, at)


# check.sk:1041
def valued__16(unread__1154, unread__1155, at, unread__1156):
    if (at.kind == 2):
        tried__54 = number__2(at)
        got__1157 = value__38(tried__54)
        if got__1157 is None:
            return Error__12(0, error__44(tried__54))
        n = got__1157
        if (t := n.of) is not None:
            if (not holds__1(t, n.value.copy__())):
                return Error__12(0, error__18(at, b'% is no %', array__([said__4(n.value.copy__()), said__5(t)])))
            return Error__12(1, constant__1(n.value.copy__(), t, at))
        return Error__12(1, constant__1(n.value.copy__(), basic__1(14), at))
    if (at.kind == 4):
        tried__55 = literal__1(at)
        got__1158 = value__3(tried__55)
        if got__1158 is None:
            return Error__12(0, error__3(tried__55))
        s = got__1158
        if (all__2(s).n != 1):
            return Error__12(0, error__10(at, b'a character is one byte'))
        return Error__12(1, constant__1(num__4((s__1159 := all__2(s)).a[s__1159.o + (n__ if (n__ := 0) < s__1159.n else outside__(n__, s__1159.n))]), basic__1(14), at))
    if (at.kind == 3):
        tried__56 = string__2(at)
        got__1160 = value__3(tried__56)
        if got__1160 is None:
            return Error__12(0, error__3(tried__56))
        return Error__12(1, asValue__1(kText__1(got__1160), basic__1(4), at))
    if is__2(at.text, b'null'):
        return Error__12(1, asValue__1(kNull__1(), basic__1(15), at))
    return Error__12(1, constant__1(num__3(is__2(at.text, b'true')), boolean__1(), at))


# steps.sk:424
def valued__17(k, e, unread__1161, want):
    at = e.word
    if is__2(e.name, b'_'):
        return Error__12(0, error__9(at, array__([b'a block that gives a value is left by a break: it is of no ', b'name, or of one'])))
    label = Label__1(giving=True, want=want, depth=depth__2(k))
    body = Vec__37()
    tried__96 = labelled__1(k, e.name, e.body, at, label, body)
    got__1162 = value__5(tried__96)
    if got__1162 is None:
        return Error__12(0, error__6(tried__96))
    leaves = got__1162
    if (not (size__52(label.gives) != 0)):
        return Error__12(0, error__10(at, b"no break gives this block's value"))
    if (not leaves):
        return Error__12(0, error__5(at, b'this block has a way with no value: each ends with a break, or %', b'leaves'))
    while True:
        if (of := want) is not None:
            gives__1163 = of
            break
        else:
            tried__97 = agreed__1(k, at, label)
            got__1164 = value__7(tried__97)
            if got__1164 is None:
                return Error__12(0, error__8(tried__97))
            gives__1163 = got__1164
            break
        break
    t = gives__1163
    held = None
    for x in each__27(label.gives):
        if (v := x.by.value) is not None:
            while True:
                if (t.kind == 14):
                    gives__1165 = v
                    break
                else:
                    tried__98 = given__1(k, v, t, v.at)
                    got__1166 = value__13(tried__98)
                    if got__1166 is None:
                        return Error__12(0, error__16(tried__98))
                    gives__1165 = got__1166
                    break
                break
            got = gives__1165
            x.by.value = got
            held = both__1(held, got.holds)
            tried__99 = isHolding__1(k.p, t)
            got__1167 = value__5(tried__99)
            if got__1167 is None:
                return Error__12(0, error__6(tried__99))
            if got__1167:
                what = text__2(b'given by this block')
                lasts__1(k, got.holds, (n__ if -2147483648 <= (n__ := label.depth) <= 2147483647 else over__()), x.at, what, t)
    name = (e.name if (all__2(e.name).n != 0) else text__2(b'block'))
    made = DoBlock__1(name=name, label=label, body=taken__(body, Vec__37(), 0))
    return Error__12(1, holding__1(asValue__1(kBlock__1(made), t, at), held))


# check.sk:540
def callOf__1(v):
    u__1168 = v.is_
    if (call := (u__1168.v__ if u__1168.tag__ == 52 else None)) is not None:
        return call
    return None


# check.sk:555
def here__1(k, at):
    return variable__1(text__2(b'what is here'), nothing__1(), at, depth__2(k))


# program.sk:1360
def isHolding__1(p, t):
    tried__1026 = isShort__1(p, t)
    got__1169 = value__5(tried__1026)
    if got__1169 is None:
        return Error__5(0, error__6(tried__1026))
    t__1170 = got__1169
    if not t__1170:
        tried__1027 = isFunctional__1(p, t)
        got__1171 = value__5(tried__1027)
        if got__1171 is None:
            return Error__5(0, error__6(tried__1027))
        t__1170 = got__1171
    return Error__5(1, t__1170)


# vec.sk:67
def pushBack__42(v, item):
    if (v.count == room__43(v)):
        grow__55(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__1172 := array__(v.items.a)).a[s__1172.o + (n__ if (n__ := v.count) < s__1172.n else outside__(n__, s__1172.n))] = item
    v.count = ((v.count + 1) & 4294967295)
    return ()


# typed.sk:180
def kLater__1(of):
    return Kind__1(16, of)


# program.sk:41
def holding__2(how, of):
    all_ = Holds__1()
    pushBack__17(all_.of, Hold__1(how, of))
    return all_


# check.sk:609
def flies__2(k):
    i = size__53(k.frames)
    while (i != 0):
        i = (n__ if 0 <= (n__ := i - 1) else over__())
        frame = at__59(k.frames, i).v
        if frame.throws_:
            return True
        if (here_ := frame.here) is not None:
            here_.throws_ = True
    return False


# check.sk:588
def callee__1(v):
    u__1173 = v.is_
    if ((u__1173.v__ if u__1173.tag__ == 50 else None) is not None):
        return v.t.name
    u__1174 = v.is_
    if ((u__1174.v__ if u__1174.tag__ == 51 else None) is not None):
        return to__1(v.t).name
    if (of := callOf__1(v)) is not None:
        return of.fn_.name
    u__1175 = v.is_
    if (of := (u__1175.v__ if u__1175.tag__ == 54 else None)) is not None:
        return of
    u__1176 = v.is_
    if (of := (u__1176.v__ if u__1176.tag__ == 53 else None)) is not None:
        return of.name
    return text__2(b'')


# vec.sk:110
def at__59(v, i):
    return item__(all__68(v), i)


# vec.sk:67
def pushBack__43(v, item):
    if (v.count == room__44(v)):
        grow__56(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__1177 := array__(v.items.a)).a[s__1177.o + (n__ if (n__ := v.count) < s__1177.n else outside__(n__, s__1177.n))] = item
    v.count = ((v.count + 1) & 4294967295)
    return ()


# vec.sk:18
def all__51(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__31(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__42(v, count):
    while True:
        gives__1178 = max__1(room__31(v), 4)
        break
        break
    room_ = gives__1178
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Keyed__3(), Keyed__3.copy__)
    return ()


# vec.sk:18
def all__52(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__32(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__43(v, count):
    while True:
        gives__1179 = max__1(room__32(v), 4)
        break
        break
    room_ = gives__1179
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Keyed__5(), Keyed__5.copy__)
    return ()


# vec.sk:18
def all__53(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__33(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__44(v, count):
    while True:
        gives__1180 = max__1(room__33(v), 4)
        break
        break
    room_ = gives__1180
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Keyed__2(), Keyed__2.copy__)
    return ()


# walk.sk:104
def inner__19(s, look):
    if (walk__2(s.test, look) or walk__1(s.body, look)):
        return True
    if (other := s.otherwise) is not None:
        return walk__1(other, look)
    return False


# walk.sk:114
def inner__20(s, look):
    return ((walk__2(s.of, look) or walk__5(copy__1(s.high), look)) or walk__1(s.body, look))


# walk.sk:118
def inner__21(s, look):
    return (walk__5(copy__1(s.test), look) or walk__1(s.body, look))


# walk.sk:122
def inner__22(s, look):
    for i in range(size__24(s.steps)):
        if walk__3(at__24(s.steps, i), look):
            return True
    return walk__1(s.body, look)


# walk.sk:129
def inner__23(s, look):
    return walk__1(s.body, look)


# walk.sk:130
def inner__24(s, look):
    return walk__5(copy__1(s.value), look)


# walk.sk:131
def inner__25(s, look):
    return walk__2(s.value, look)


# walk.sk:132
def inner__26(s, look):
    return walk__5(copy__1(s.value), look)


# walk.sk:133
def inner__27(s, look):
    return walk__2(s.value, look)


# walk.sk:134
def inner__28(s, look):
    return walk__2(s.value, look)


# walk.sk:135
def inner__29(s, look):
    return walk__5(copy__1(s.value), look)


# walk.sk:136
def inner__30(s, look):
    return walk__2(s.value, look)


# walk.sk:139
def inner__31(s, look):
    return (walk__2(s.to, look) or walk__2(s.value, look))


# walk.sk:143
def inner__32(s, look):
    return walk__2(s.value, look)


# walk.sk:146
def inner__33(s, look):
    return (walk__3(s.of, look) or walk__1(s.body, look))


# walk.sk:150
def inner__34(s, look):
    return walk__2(s.value, look)


class Several__1(Thing__):
    __slots__ = ('items',)
    things__ = {'items': 0}

    def __init__(self, items=None):
        self.items = Vec__56() if items is None else items

    def copy__(self):
        return Several__1(self.items.copy__())

    def set__(self, x):
        self.items.set__(x.items)


# walk.sk:34
def walk__4(all_, look):
    for i in range(size__50(all_)):
        if walk__2(at__67(all_, i), look):
            return True
    return False


class Listed__1(Thing__):
    __slots__ = ('items',)
    things__ = {'items': 0}

    def __init__(self, items=None):
        self.items = Vec__56() if items is None else items

    def copy__(self):
        return Listed__1(self.items.copy__())

    def set__(self, x):
        self.items.set__(x.items)


class Gather__1(Thing__):
    __slots__ = ('item', 'heads',)
    things__ = {'item': 0, 'heads': 0}

    def __init__(self, item=None, heads=None):
        self.item = Expr__1() if item is None else item
        self.heads = Vec__52() if heads is None else heads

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


# walk.sk:48
def walk__6(p, look):
    for i in range(size__54(p.of)):
        if (walk__5(copy__1(at__71(p.of, i).index), look) or walk__2(at__71(p.of, i).value, look)):
            return True
    return False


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


# types.sk:172
def maybe__1(of):
    return one__1(8, of, False)


# types.sk:171
def slice___1(of, changes):
    return one__1(9, of, changes)


# types.sk:175
def array__1(of, count):
    t = Type__1(kind=10, name=text__2(b''), count=count)
    pushBack__1(t.of, of)
    return theOne__1(t)


# vec.sk:113
def each__25(v):
    for i in range(size__36(v)):
        yield at__68(v, i).copy__()


# names.sk:338
def typeNamed__1(n, name, at):
    tried__838 = find__17(n, name, 4, 7, at)
    got__1181 = value__39(tried__838)
    if got__1181 is None:
        return Error__7(0, error__45(tried__838))
    got_ = got__1181[0]
    got__1182 = copy__4(got_)
    if got__1182 is None:
        tried__839 = none__1(n, name, at)
        got__1183 = value__40(tried__839)
        if got__1183 is None:
            return Error__7(0, error__46(tried__839))
        return Error__7(1, typeOfC__1(got__1183.of))
    got = got__1182
    if (got.group == 4):
        return Error__7(1, typeOfC__1(got.of))
    return Error__7(1, structOfC__1(text__1(rest__2(all__2(name), 2))))


# program.sk:1146
def says__2(all_, name):
    for x in each__3(all_):
        if same__2(x, name):
            return True
    return False


# program.sk:1153
def isLetter__1(p, name):
    s = all__2(name)
    return (((((s.n == 1) and (s.a[s.o + (n__ if (n__ := 0) < s.n else outside__(n__, s.n))] >= 65)) and (s.a[s.o + (n__ if (n__ := 0) < s.n else outside__(n__, s.n))] <= 90)) and (not has__8(p.records, name))) and (not has__10(p.aliases, name)))


# map.sk:79
def get__14(m, key):
    got__1184 = which__2(m, key)
    if got__1184 is None:
        return None
    i = got__1184
    return at__35(m.entries, i).value


# map.sk:79
def get__15(m, key):
    got__1185 = which__14(m, key)
    if got__1185 is None:
        return None
    i = got__1185
    return at__16(m.entries, i).value


# program.sk:1138
def areAll__1(at, name, count, given_):
    if (count != given_):
        return Error__1(0, error__18(at, b'% is of % types, not of %', array__([name, said__4(num__2(count)), said__4(num__2(given_))])))
    return Error__1(1, ())


# program.sk:1185
def aliased__2(p, of, args, at):
    all_ = Vec__16()
    for t in each__28(args):
        pushBack__15(all_, t)
    return aliased__1(p, of, all__4(all_), at)


# core.sk:157
def rest__5(s, off):
    return part__(s, off, (n__ if 0 <= (n__ := s.n - off) else over__()))


# vec.sk:18
def all__54(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__34(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__45(v, count):
    while True:
        gives__1186 = max__1(room__34(v), 4)
        break
        break
    room_ = gives__1186
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Keyed__4(), Keyed__4.copy__)
    return ()


# check.sk:634
def taken__1(k, v):
    tried__235 = some__1(v)
    got__1187 = value__13(tried__235)
    if got__1187 is None:
        return Error__12(0, error__16(tried__235))
    got__1187
    t__1188 = v.place
    if t__1188:
        tried__236 = isOwner__1(k.p, v.t)
        got__1189 = value__5(tried__236)
        if got__1189 is None:
            return Error__12(0, error__6(tried__236))
        t__1188 = got__1189
    if t__1188:
        return Error__12(0, error__19(v.at, array__([b'a % is not copied: say where it is, &x, or take it from ', b'there, take(&x)']), said__5(v.t)))
    return Error__12(1, v)


class Error__25(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        return Error__25(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


# check.sk:650
def as___1(v, t):
    return holding__1(with__1(asValue__1(kAs__1(), t, v.at), v), v.holds)


class VClosure__1(Thing__):
    __slots__ = ('steps', 'puts',)
    things__ = {'steps': 0}

    def __init__(self, steps=None, puts=None):
        self.steps = Vec__37() if steps is None else steps
        self.puts = puts

    def copy__(self):
        return VClosure__1(self.steps.copy__(), self.puts)

    def set__(self, x):
        self.steps.set__(x.steps)
        self.puts = x.puts


# program.sk:187
def copied__1(v):
    made = Value__1(is_=v.is_.copy__(), t=v.t, at=v.at, known=copy__2(v.known), place=v.place, changes=v.changes, root=v.root, holds=v.holds, throws_=v.throws_)
    append__14(made.of, all__55(v.of))
    return made


# check.sk:987
def suits__1(v, t):
    if (t.kind != 0):
        return Error__5(1, False)
    tried__264 = numbers__1(v)
    got__1190 = value__33(tried__264)
    if got__1190 is None:
        return Error__5(0, error__39(tried__264))
    all_ = got__1190
    for n in each__29(all_.of):
        if (not holds__1(t, n.copy__())):
            return Error__5(1, False)
    u__1191 = v.is_
    if ((u__1191.v__ if u__1191.tag__ == 28 else None) is not None):
        if (not (v.known is not None)):
            tried__265 = suits__1(at__46(v.of, 0).v, t)
            got__1192 = value__5(tried__265)
            if got__1192 is None:
                return Error__5(0, error__6(tried__265))
            t__1193 = got__1192
            if t__1193:
                tried__266 = suits__1(at__46(v.of, 1).v, t)
                got__1194 = value__5(tried__266)
                if got__1194 is None:
                    return Error__5(0, error__6(tried__266))
                t__1193 = got__1194
            return Error__5(1, t__1193)
    return Error__5(1, True)


# check.sk:1004
def numbered__1(v, t):
    if (n := copy__2(v.known)) is not None:
        return constant__1(n.copy__(), t, v.at)
    made = copied__1(v)
    made.t = t
    for i in range(size__38(made.of)):
        if (at__70(made.of, i).v.t.kind == 14):
            at__70(made.of, i).v = numbered__1(at__70(made.of, i).v, t)
    return made


# typed.sk:110
def kNull__1():
    return Kind__1(2, ())


# check.sk:751
def listFitted__1(k, v, t, widen):
    if ((t.kind == 9) and (not t.changes)):
        tried__244 = fitted__1(k, v, array__1(to__1(t), size__38(v.of)), widen)
        got__1195 = value__29(tried__244)
        if got__1195 is None:
            return Error__25(0, error__35(tried__244))
        of_ = got__1195[0]
        got__1196 = of_
        if got__1196 is None:
            return Error__25(1, None)
        of = got__1196
        return Error__25(1, holding__1(with__1(asValue__1(kListed__1(), t, v.at), of), both__1(v.holds, holding__2(0, here__1(k, v.at)))))
    if ((t.kind != 10) or (t.count != size__38(v.of))):
        return Error__25(1, None)
    made = holding__1(asValue__1(kList__1(), t, v.at), v.holds)
    for item in each__18(v.of):
        tried__245 = fitted__1(k, item, to__1(t), widen)
        got__1197 = value__29(tried__245)
        if got__1197 is None:
            return Error__25(0, error__35(tried__245))
        got_ = got__1197[0]
        got__1198 = got_
        if got__1198 is None:
            return Error__25(1, None)
        got = got__1198
        pushBack__43(made.of, got)
    return Error__25(1, made)


# types.sk:235
def there__1(t):
    if (t.kind == 8):
        return to__1(t)
    return t


# check.sk:1559
def takes__4(k, v, e, to_, letters):
    of = there__1(to_)
    tried__294 = saysOf__1(k, e)
    got__1199 = value__41(tried__294)
    if got__1199 is None:
        return Error__5(0, error__47(tried__294))
    says_ = got__1199
    count = size__30(says_.types)
    if (of.kind == 13):
        if (t := get__4(letters, of.name)) is not None:
            if (t.kind != 14):
                return takes__4(k, v, e, t, letters)
        all_ = Vec__1()
        for x in each__30(says_.types):
            if (t := x) is not None:
                pushBack__1(all_, t)
        if (size__12(all_) < count):
            return Error__5(1, False)
        t = function__5(at__5(all_, 0).v, rest__6(all__12(all_), 1), e.head.throws_)
        as__ = asValue__1(kAs__1(), t, v.at)
        return matches__1(k, as__, of, letters, None)
    if (((of.kind != 12) or (count != size__12(of.of))) or (e.head.throws_ and (not of.throws_))):
        return Error__5(1, False)
    for i in range(count):
        if (t := at__28(says_.types, i).v) is not None:
            if (not unified__1(t, at__26(of.of, i).v, letters)):
                return Error__5(1, False)
    return Error__5(1, True)


# check.sk:811
def lasting__1(k, t, at):
    if (item := iterated__1(t)) is not None:
        tried__247 = isShort__1(k.p, item)
        got__1200 = value__5(tried__247)
        if got__1200 is None:
            return Error__1(0, error__6(tried__247))
        if got__1200:
            return Error__1(0, error__19(at, array__([b'a for keeps no % of this: only what yields, or x for x in y, ', b'gives what is there after it']), said__5(item)))
    return Error__1(1, ())


# check.sk:1484
def lambda__1(k, v, e, params, says_, throws_):
    here_ = here__1(k, v.at)
    frame = frameOf__1(text__2(b'this function'), says_, throws_)
    frame.here = here_
    pushBack__14(k.frames, frame)
    labels = Vec__48()
    swap__(labels, k.labels, 0)
    within = k.within
    k.within = 0
    enter__1(k)
    for i in range(params.n):
        if (name := at__25(e.head.params, i).name) is not None:
            tried__288 = sound__1(k.p, params.a[params.o + (n__ if (n__ := i) < params.n else outside__(n__, params.n))], name)
            got__1201 = value__1(tried__288)
            if got__1201 is None:
                return Error__12(0, error__1(tried__288))
            tried__289 = isParameter__1(k.p, params.a[params.o + (n__ if (n__ := i) < params.n else outside__(n__, params.n))], name)
            got__1202 = value__1(tried__289)
            if got__1202 is None:
                return Error__12(0, error__1(tried__289))
            tried__290 = declared__1(k, name, params.a[params.o + (n__ if (n__ := i) < params.n else outside__(n__, params.n))])
            got__1203 = value__26(tried__290)
            if got__1203 is None:
                return Error__12(0, error__32(tried__290))
            x = got__1203
            x.param = True
            x.maker = here_
            pushBack__10(frame.vars_, x)
    tried__291 = block___1(k, e.body, frame.body)
    got__1204 = value__5(tried__291)
    if got__1204 is None:
        return Error__12(0, error__6(tried__291))
    leaves = got__1204
    tried__292 = leave__2(k)
    got__1205 = value__1(tried__292)
    if got__1205 is None:
        return Error__12(0, error__1(tried__292))
    swap__(labels, k.labels, 0)
    k.within = within
    pop__7(k.frames)
    result = orElse__5(frame.result, nothing__1())
    if ((not leaves) and (result is not nothing__1())):
        return Error__12(0, error__17(v.at, b'this function ends without the % it gives', said__5(result)))
    tried__293 = sound__1(k.p, result, v.at)
    got__1206 = value__1(tried__293)
    if got__1206 is None:
        return Error__12(0, error__1(tried__293))
    t = function__5(result, params, throws_)
    if (frame.near or here_.throws_):
        frame.result = result
        frame.leaves = leaves
        pushBack__42(k.p.closed, Closed__1(t=t, puts=None, here=here_))
        if (not has__3(k.p.closures, t)):
            put__15(k.p.closures, t, v.at)
        return Error__12(1, holding__1(asValue__1(kLambda__1(frame), t, v.at), holding__2(2, here_)))
    f = Fn__1(name=text__2(b'unnamed'), at=v.at, result=result, throws_=throws_)
    k.p.count = (n__ if (n__ := k.p.count + 1) <= 4294967295 else over__())
    made = Instance__1(fn_=f, letters=Letters__1(), result=result, id_=k.p.count)
    append__10(f.params, params)
    append__10(made.params, params)
    append__11(made.vars_, all__24(frame.vars_))
    made.leaves = leaves
    swap__(made.body, frame.body, 0)
    return Error__12(1, asValue__1(kFunction__1(made), t, v.at))


# check.sk:785
def nameFitted__1(k, v, name, t):
    to_ = there__1(t)
    if (to_.kind != 12):
        return Error__25(1, None)
    tried__246 = lasting__1(k, to_, v.at)
    got__1207 = value__1(tried__246)
    if got__1207 is None:
        return Error__25(0, error__1(tried__246))
    as__ = function__5(to__1(to_), takes__3(to_), to_.throws_)
    got__1208 = get__3(k.p.functions, name)
    if got__1208 is None:
        return Error__25(1, None)
    fns = got__1208
    for f in each__8(fns.of):
        if ((not (size__5(f.letters) != 0)) and (not f.yields)):
            if (function__5(f.result, all__12(f.params), f.throws_) is as__):
                of = instance__1(k.p, f, Letters__1(), None)
                return Error__25(1, asValue__1(kFunction__1(of), t, v.at))
    return Error__25(1, None)


# types.sk:277
def widens__1(s, t):
    if (isSigned__1(s) == isSigned__1(t)):
        return (s.count <= t.count)
    return (isSigned__1(t) and (s.count < t.count))


# typed.sk:200
def kWiden__1():
    return Kind__1(20, ())


# check.sk:928
def numbers__1(v):
    all_ = Vec___1()
    if (n := copy__2(v.known)) is not None:
        pushBack__45(all_.of, n.copy__())
        return Error__29(1, all_)
    u__1209 = v.is_
    if (of := (u__1209.v__ if u__1209.tag__ == 28 else None)) is not None:
        tried__260 = numbers__1(at__46(v.of, 0).v)
        got__1210 = value__33(tried__260)
        if got__1210 is None:
            return Error__29(0, error__39(tried__260))
        a = got__1210
        tried__261 = numbers__1(at__46(v.of, 1).v)
        got__1211 = value__33(tried__261)
        if got__1211 is None:
            return Error__29(0, error__39(tried__261))
        b = got__1211
        for x in each__29(a.of):
            for y in each__29(b.of):
                t__1213 = all_.of
                tried__262 = folded__1(of, x.copy__(), y.copy__(), v.at, None)
                got__1212 = value__37(tried__262)
                if got__1212 is None:
                    return Error__29(0, error__43(tried__262))
                pushBack__45(t__1213, got__1212)
        return Error__29(1, all_)
    for x in ways__1(v):
        tried__263 = numbers__1(x)
        got__1214 = value__33(tried__263)
        if got__1214 is None:
            return Error__29(0, error__39(tried__263))
        got = got__1214
        append__15(all_.of, all__69(got.of))
    return Error__29(1, all_)


# core.sk:22
def value__33(e):
    u__1215 = e
    got__1216 = None
    if u__1215.tag__ == 1:
        got__1216 = u__1215.v__
        u__1215.set__(Error__29())
    return got__1216


# core.sk:26
def error__39(e):
    u__1217 = e
    got__1218 = (u__1217.v__ if u__1217.tag__ == 0 else None)
    if got__1218 is None:
        return 0
    return got__1218


# check.sk:966
def leastOut__1(all_, t):
    found = None
    any_ = None
    for n in each__29(all_.of):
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
            t__1220 = b
            tried__14 = typeOf__3(k.p, shape, k.letters)
            got__1219 = value__7(tried__14)
            if got__1219 is None:
                return Error__3(0, error__8(tried__14))
            append__8(t__1220, got__1219)
    append__2(b, (b') throws' if of.head.throws_ else b')'))
    if (shape := copy__3(of.head.result)) is not None:
        append__2(b, b' -> ')
        t__1222 = b
        tried__15 = typeOf__3(k.p, shape, k.letters)
        got__1221 = value__7(tried__15)
        if got__1221 is None:
            return Error__3(0, error__8(tried__15))
        append__8(t__1222, got__1221)
    return Error__3(1, text__1(all__1(b)))


# check.sk:875
def article__1(unread__1223, s):
    return article__2(s)


# vec.sk:11
def all__55(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:11
def all__56(v):
    return part__(array__(v.items.a), 0, v.count)


# map.sk:57
def which__17(m, key):
    if (not (size__3(m.slots) != 0)):
        return None
    h = hash__4(key)
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__1(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__1(m.slots, at).v - 1) else over__())
        e = at__60(m.entries, i)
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


# vec.sk:109
def at__60(v, i):
    return (s__1224 := all__70(v)).a[s__1224.o + (n__ if (n__ := i) < s__1224.n else outside__(n__, s__1224.n))]


# names.sk:472
def record__2(n, name):
    made = Record__1(name=name, at=nowhere__1(name))
    layout = Layout__1(align=1, opaque=True)
    made.layout = layout
    got__1225 = get__2(at__72(n.of, 5), rest__2(all__2(name), 2))
    if got__1225 is None:
        return made
    e = got__1225
    of = json__1(e)
    fields = must__1(of, b'fields')
    for field in each__31(fields.of):
        if (room__45(n, at__73(field.of, 1).v) is None):
            return made
    size = count__1(must__1(of, b'size'))
    end = 0
    most = 1
    for field in each__31(fields.of):
        got__1226 = room__45(n, at__73(field.of, 1).v)
        if got__1226 is None:
            return made
        room = got__1226
        pushBack__6(made.fields, Column__1(nowhere__1(at__73(field.of, 0).v.text), None, typeOfC__1(at__73(field.of, 1).v)))
        some = (size__55(field.of) == 4)
        pushBack__3(layout.at, count__1(at__73(field.of, 2).v))
        while True:
            if some:
                gives__1227 = count__1(at__73(field.of, 3).v)
                break
            else:
                gives__1227 = 0
                break
            break
        wide = gives__1227
        pushBack__3(layout.wide, wide)
        if some:
            pushBack__2(layout.bits, at__73(field.of, 0).v.text)
        most = max__1(most, room.align)
        end = (n__ if (n__ := ((n__ if 0 <= (n__ := (n__ if (n__ := end + room.align) <= 4294967295 else over__()) - 1) else over__()) // some__(room.align)) * room.align) <= 4294967295 else over__())
        fits = ((end == count__1(at__73(field.of, 2).v)) and (room.size != 0))
        end = ((n__ if (n__ := end + room.size) <= 4294967295 else over__()) if fits else (n__ if (n__ := size + 1) <= 4294967295 else over__()))
    layout.size = size
    layout.align = count__1(must__1(of, b'align'))
    layout.opaque = False
    layout.plain = (((not (size__5(layout.bits) != 0)) and (most == layout.align)) and ((n__ if (n__ := ((n__ if 0 <= (n__ := (n__ if (n__ := end + most) <= 4294967295 else over__()) - 1) else over__()) // some__(most)) * most) <= 4294967295 else over__()) == size))
    return made


# map.sk:94
def find__14(m, key):
    got__1228 = which__17(m, key)
    if got__1228 is None:
        return None
    i = got__1228
    return Field__(at__74(m.entries, i), 'value')


# map.sk:123
def add__15(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__56(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__3(m.slots) * 3) <= 4294967295 else over__())):
        grow__57(m)
    slot__13(m, e.hash_, size__56(m.entries))
    pushBack__46(m.entries, e.copy__())
    return ()


# program.sk:314
def which__18(f, name):
    for i in range(size__5(f.names)):
        if same__2(at__7(f.names, i).v, name):
            return i
    return None


# map.sk:57
def which__19(m, key):
    if (not (size__3(m.slots) != 0)):
        return None
    h = hash__4(key)
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__1(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__1(m.slots, at).v - 1) else over__())
        e = at__61(m.entries, i)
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


# vec.sk:109
def at__61(v, i):
    return (s__1229 := all__71(v)).a[s__1229.o + (n__ if (n__ := i) < s__1229.n else outside__(n__, s__1229.n))]


# map.sk:94
def find__15(m, key):
    got__1230 = which__19(m, key)
    if got__1230 is None:
        return None
    i = got__1230
    return Field__(at__75(m.entries, i), 'value')


# map.sk:123
def add__16(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__57(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__3(m.slots) * 3) <= 4294967295 else over__())):
        grow__58(m)
    slot__14(m, e.hash_, size__57(m.entries))
    pushBack__47(m.entries, e.copy__())
    return ()


# vec.sk:110
def at__62(v, i):
    return (s__1231 := all__72(v)).a[s__1231.o + (n__ if (n__ := i) < s__1231.n else outside__(n__, s__1231.n))]


# map.sk:102
def grow__46(m):
    count = max__1((n__ if (n__ := size__3(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__3(m.slots, count)
    for i in range(size__43(m.entries)):
        slot__12(m, at__62(m.entries, i).hash_, i)
    return ()


# map.sk:112
def slot__12(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__36(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__36(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())
    return ()


# vec.sk:67
def pushBack__44(v, item):
    if (v.count == room__46(v)):
        grow__59(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__1232 = item.copy__()
    (s__1233 := array__(v.items.a)).a[s__1233.o + (n__ if (n__ := v.count) < s__1233.n else outside__(n__, s__1233.n))].set__(t__1232)
    v.count = ((v.count + 1) & 4294967295)
    return ()


# map.sk:79
def get__16(m, key):
    got__1234 = which__21(m, key)
    if got__1234 is None:
        return None
    i = got__1234
    return at__76(m.entries, i).value


class Error__26(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        return Error__26(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


# types.sk:303
def says__3(t, letter):
    if (t.kind == 13):
        return same__2(t.name, letter)
    for x in each__15(t.of):
        if says__3(x, letter):
            return True
    return False


# map.sk:131
def put__19(m, key, value):
    if (at := find__18(m, key)) is not None:
        at.v = value
    else:
        add__18(m, Keyed__16(key, value, hash__1(key)))
    return ()


# vec.sk:109
def at__63(v, i):
    return item__(all__73(v), i)


# vec.sk:7
def size__51(v):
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


# vec.sk:109
def at__64(v, i):
    return (s__1235 := all__74(v)).a[s__1235.o + (n__ if (n__ := i) < s__1235.n else outside__(n__, s__1235.n))]


# vec.sk:18
def all__57(v):
    return part__(array__(v.items.a), 0, v.count)


# walk.sk:175
def isMention__1(s, e, name):
    if (of := name) is not None:
        if (x := e) is not None:
            u__1236 = x.is_
            if (named_ := (u__1236.v__ if u__1236.tag__ == 13 else None)) is not None:
                if same__2(named_.name, of):
                    return 2
    elif (step_ := s) is not None:
        u__1237 = step_.is_
        if ((u__1237.v__ if u__1237.tag__ == 7 else None) is not None):
            return 2
    return 0


# vec.sk:63
def cut__2(v, count):
    v.count = part__(all__8(v), 0, count).n
    return ()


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
    __slots__ = ('used', 'last', 'passed', 'giving', 'gives', 'want', 'depth', 'called', 'into', 't', 'home',)
    things__ = {'gives': 0}

    def __init__(self, used=False, last=False, passed=False, giving=False, gives=None, want=None, depth=0, called=None, into=None, t=None, home=None):
        self.used = used
        self.last = last
        self.passed = passed
        self.giving = giving
        self.gives = Vec__57() if gives is None else gives
        self.want = want
        self.depth = depth
        self.called = called
        self.into = into
        self.t = t
        self.home = home

    def copy__(self):
        return Label__1(self.used, self.last, self.passed, self.giving, self.gives.copy__(), self.want, self.depth, self.called, self.into, self.t, self.home)

    def set__(self, x):
        self.used = x.used
        self.last = x.last
        self.passed = x.passed
        self.giving = x.giving
        self.gives.set__(x.gives)
        self.want = x.want
        self.depth = x.depth
        self.called = x.called
        self.into = x.into
        self.t = x.t
        self.home = x.home


class DoSay__1(Thing__):
    __slots__ = ('value',)
    things__ = {}

    def __init__(self, value=None):
        self.value = value

    def copy__(self):
        return DoSay__1(self.value)

    def set__(self, x):
        self.value = x.value


# typed.sk:145
def kLocal__1(of):
    return Kind__1(9, of)


# typed.sk:947
def asAct__3(of, at):
    return Act__1(at, Do__1(15, of.copy__()))


# steps.sk:39
def step___3(k, s, at):
    if is__2(s.word, b'when'):
        return choice__1(k, s, at)
    named_ = None
    then = Vec__37()
    other = Vec__37()
    tried__439 = value__12(k, s.test)
    got__1238 = value__13(tried__439)
    if got__1238 is None:
        return Error__27(0, error__16(tried__439))
    test = got__1238
    while True:
        if (name := s.name) is not None:
            tried__440 = taken__1(k, test)
            got__1240 = value__13(tried__440)
            if got__1240 is None:
                return Error__27(0, error__16(tried__440))
            v = got__1240
            if (v.t.kind != 8):
                return Error__27(0, error__18(name, b'an if names what may be none: this is a %. Is it % == ...?', array__([said__5(v.t), name.text])))
            tried__441 = fresh__1(k, name, to__1(v.t))
            got__1241 = value__26(tried__441)
            if got__1241 is None:
                return Error__27(0, error__32(tried__441))
            x = got__1241
            add__14(x.holds, v.holds)
            named_ = x
            tried__442 = bound__1(k, array__([x]), s.body, then)
            got__1242 = value__5(tried__442)
            if got__1242 is None:
                return Error__27(0, error__6(tried__442))
            gives__1239 = got__1242
            break
        else:
            tried__443 = truth__1(test)
            got__1243 = value__13(tried__443)
            if got__1243 is None:
                return Error__27(0, error__16(tried__443))
            test = got__1243
            tried__444 = block___1(k, s.body, then)
            got__1244 = value__5(tried__444)
            if got__1244 is None:
                return Error__27(0, error__6(tried__444))
            gives__1239 = got__1244
            break
        break
    leaves = gives__1239
    while True:
        if (body := s.otherwise) is not None:
            tried__445 = block___1(k, body, other)
            got__1246 = value__5(tried__445)
            if got__1246 is None:
                return Error__27(0, error__6(tried__445))
            gives__1245 = got__1246
            break
        else:
            gives__1245 = False
            break
        break
    others = gives__1245
    made = DoIf__1(named=named_, test=test, then=taken__(then, Vec__37(), 0), other=taken__(other, Vec__37(), 0), cold=False)
    return Error__27(1, Done__1(asAct__4(made, at), (leaves and others)))


# steps.sk:193
def step___4(k, s, at):
    got__1247 = copy__1(s.high)
    if got__1247 is None:
        tried__446 = each__32(k, s, at)
        got__1248 = value__42(tried__446)
        if got__1248 is None:
            return Error__27(0, error__48(tried__446))
        return Error__27(1, done__1(got__1248))
    end = got__1247
    t__1250 = k
    tried__447 = value__12(k, s.of)
    got__1249 = value__13(tried__447)
    if got__1249 is None:
        return Error__27(0, error__16(tried__447))
    t__1252 = t__1250
    t__1253 = got__1249
    tried__448 = value__12(k, end)
    got__1251 = value__13(tried__448)
    if got__1251 is None:
        return Error__27(0, error__16(tried__448))
    tried__449 = peers__1(t__1252, t__1253, got__1251, at)
    got__1254 = value__36(tried__449)
    if got__1254 is None:
        return Error__27(0, error__42(tried__449))
    two = got__1254
    if (x := copy__2(two.a.known)) is not None:
        if (y := copy__2(two.b.known)) is not None:
            if isNumber__1(two.a):
                fits_ = (holds__1(int__1(6), x.copy__()) and holds__1(int__1(6), y.copy__()))
                t = (int__1(6) if fits_ else int__1(2))
                tried__450 = given__1(k, two.a, t, two.a.at)
                got__1255 = value__13(tried__450)
                if got__1255 is None:
                    return Error__27(0, error__16(tried__450))
                t__1257 = got__1255
                tried__451 = given__1(k, two.b, t, two.b.at)
                got__1256 = value__13(tried__451)
                if got__1256 is None:
                    return Error__27(0, error__16(tried__451))
                two.set__(Pair__1(t__1257, got__1256))
    tried__452 = fresh__1(k, at__22(s.names, 0).v, two.a.t)
    got__1258 = value__26(tried__452)
    if got__1258 is None:
        return Error__27(0, error__32(tried__452))
    x = got__1258
    x.fixed = True
    body = Vec__37()
    tried__453 = bound__1(k, array__([x]), s.body, body)
    got__1259 = value__5(tried__453)
    if got__1259 is None:
        return Error__27(0, error__6(tried__453))
    got__1259
    return Error__27(1, done__1(asAct__5(DoFor__1(named=x, low=two.a, high=two.b, body=taken__(body, Vec__37(), 0)), at)))


# steps.sk:361
def step___5(k, s, at):
    test = None
    if (e := copy__1(s.test)) is not None:
        tried__461 = value__12(k, e)
        got__1260 = value__13(tried__461)
        if got__1260 is None:
            return Error__27(0, error__16(tried__461))
        tried__462 = truth__1(got__1260)
        got__1261 = value__13(tried__462)
        if got__1261 is None:
            return Error__27(0, error__16(tried__462))
        v = got__1261
        if is__2(s.word, b'until'):
            v = with__1(asValue__1(kNot__1(), boolean__1(), at), v)
        test = v
    body = Vec__37()
    tried__463 = block___1(k, s.body, body)
    got__1262 = value__5(tried__463)
    if got__1262 is None:
        return Error__27(0, error__6(tried__463))
    leaves = got__1262
    never = (leaves if is__2(s.word, b'do') else (test is None))
    return Error__27(1, Done__1(asAct__6(DoLoop__1(word=s.word, test=test, body=taken__(body, Vec__37(), 0)), at), never))


# steps.sk:214
def step___6(k, s, at):
    body = Vec__37()
    steps = Vec__37()
    tried__454 = block___1(k, s.body, body)
    got__1263 = value__5(tried__454)
    if got__1263 is None:
        return Error__27(0, error__6(tried__454))
    if got__1263:
        return Error__27(0, error__10(at, b'this step is never done: what is under it always leaves'))
    for i in range(size__24(s.steps)):
        one_ = at__24(s.steps, i)
        tried__455 = step___1(k, one_, one_.at)
        got__1264 = value__31(tried__455)
        if got__1264 is None:
            return Error__27(0, error__37(tried__455))
        done = got__1264
        append__13(steps, all__26(k.ahead))
        clear__3(k.ahead)
        u__1265 = done.act.is_
        if (x := (u__1265.v__ if u__1265.tag__ == 11 else None)) is not None:
            return Error__27(0, error__17(x.named.at, b'a step names nothing: % is to be there before it', x.named.at.text))
        pushBack__19(steps, done.act.copy__())
    return Error__27(1, done__1(asAct__7(DoStep__1(body=taken__(body, Vec__37(), 0), steps=taken__(steps, Vec__37(), 0)), at)))


# steps.sk:378
def step___7(k, s, at):
    body = Vec__37()
    if is__2(s.name, b'_'):
        tried__464 = block___1(k, s.body, body)
        got__1266 = value__5(tried__464)
        if got__1266 is None:
            return Error__27(0, error__6(tried__464))
        leaves = got__1266
        return Error__27(1, Done__1(asAct__8(DoBlock__1(name=s.name, label=None, body=taken__(body, Vec__37(), 0)), at), leaves))
    label = Label__1()
    tried__465 = labelled__1(k, s.name, s.body, at, label, body)
    got__1267 = value__5(tried__465)
    if got__1267 is None:
        return Error__27(0, error__6(tried__465))
    leaves = got__1267
    if label.used:
        return Error__27(1, done__1(asAct__8(DoBlock__1(name=s.name, label=label, body=taken__(body, Vec__37(), 0)), at)))
    if (not label.passed):
        return Error__27(0, error__17(at, b'no break is of %', s.name))
    made = DoBlock__1(name=s.name, label=None, body=taken__(body, Vec__37(), 0))
    return Error__27(1, Done__1(asAct__8(made, at), leaves))


# steps.sk:563
def step___8(k, s, at):
    tried__466 = left__1(k, s, at)
    got__1268 = value__43(tried__466)
    if got__1268 is None:
        return Error__27(0, error__49(tried__466))
    label = got__1268
    if (e := copy__1(s.value)) is not None:
        t__1270 = k
        t__1271 = label
        tried__467 = value__14(k, e, label.want)
        got__1269 = value__13(tried__467)
        if got__1269 is None:
            return Error__27(0, error__16(tried__467))
        return give__1(t__1270, t__1271, got__1269, at)
    label.used = True
    return Error__27(1, Done__1(asAct__9(DoBreak__1(label=label, value=None), at), True))


# steps.sk:342
def step___9(k, s, at):
    got__1272 = k.of
    if got__1272 is None:
        fatal__1(b'shiton: a yield of nobody')
    x = got__1272
    t__1274 = k
    tried__460 = value__14(k, s.value, x.result)
    got__1273 = value__13(tried__460)
    if got__1273 is None:
        return Error__27(0, error__16(tried__460))
    return yields__1(t__1274, got__1273, at)


# steps.sk:594
def step___10(k, s, at):
    frame = frame__1(k)
    got__1275 = copy__1(s.value)
    if got__1275 is None:
        if (t := frame.result) is not None:
            if ((t is not nothing__1()) and (not isYielding__2(k))):
                return Error__27(0, error__18(at, b'% gives a %', array__([frame.name, said__5(t)])))
        if (not (frame.result is not None)):
            frame.result = nothing__1()
        return Error__27(1, Done__1(asAct__1(DoReturn__1(None), at), True))
    e = got__1275
    tried__468 = gives__2(k, at)
    got__1276 = value__1(tried__468)
    if got__1276 is None:
        return Error__27(0, error__1(tried__468))
    t__1278 = k
    tried__469 = value__14(k, e, frame.result)
    got__1277 = value__13(tried__469)
    if got__1277 is None:
        return Error__27(0, error__16(tried__469))
    return returns__1(t__1278, got__1277, at)


# steps.sk:658
def step___11(k, s, at):
    got__1279 = k.of
    if got__1279 is None:
        fatal__1(b'shiton: a tail of nobody')
    x = got__1279
    f = x.fn_
    if (not frame__1(k).named):
        return Error__27(0, error__10(at, b'this function has no name: no call is the last'))
    if f.yields:
        return Error__27(0, error__17(at, b'% yields: no call is the last', f.name))
    if (k.within != 0):
        return Error__27(0, error__9(at, array__([b'what this for goes through is not at its end: no call is the ', b'last'])))
    tried__470 = value__23(k, s.value, None, 1)
    got__1280 = value__13(tried__470)
    if got__1280 is None:
        return Error__27(0, error__16(tried__470))
    v = got__1280
    if ((v.t is not x.result) or (v.throws_ and (not f.throws_))):
        return Error__27(0, error__18(at, b'a tail call gives what % does, a %: this is a %', array__([f.name, said__5(x.result), said__5(v.t)])))
    if (f.throws_ and (not v.throws_)):
        return Error__27(0, error__17(at, b'% throws, and what it calls last does not', f.name))
    for arg in each__18(v.of):
        tried__471 = isHolding__1(k.p, arg.t)
        got__1281 = value__5(tried__471)
        if got__1281 is None:
            return Error__27(0, error__6(tried__471))
        if got__1281:
            lasts__1(k, arg.holds, 0, at, text__2(b'given to a tail call'), arg.t)
    for scope in each__33(k.scopes):
        for y in each__22(scope.of):
            tried__472 = isOwner__1(k.p, y.t)
            got__1282 = value__5(tried__472)
            if got__1282 is None:
                return Error__27(0, error__6(tried__472))
            if got__1282:
                return Error__27(0, error__17(at, b'% is destroyed after this call: it is not the last', y.name))
    return Error__27(1, Done__1(asAct__10(DoTail__1(v), at), True))


# steps.sk:699
def step___12(k, s, at):
    t__1284 = k
    tried__473 = value__12(k, s.value)
    got__1283 = value__13(tried__473)
    if got__1283 is None:
        return Error__27(0, error__16(tried__473))
    return throws___1(t__1284, got__1283, at)


# steps.sk:711
def step___13(k, s, at):
    tried__474 = typeOf__3(k.p, s.of, k.letters)
    got__1285 = value__7(tried__474)
    if got__1285 is None:
        return Error__27(0, error__8(tried__474))
    t = got__1285
    if (e := copy__1(s.value)) is not None:
        t__1289 = k
        t__1290 = at
        t__1291 = t
        t__1287 = k
        tried__475 = value__14(k, e, t)
        got__1286 = value__13(tried__475)
        if got__1286 is None:
            return Error__27(0, error__16(tried__475))
        tried__476 = given__1(t__1287, got__1286, t, e.at)
        got__1288 = value__13(tried__476)
        if got__1288 is None:
            return Error__27(0, error__16(tried__476))
        tried__477 = new___1(t__1289, t__1290, t__1291, got__1288)
        got__1292 = value__42(tried__477)
        if got__1292 is None:
            return Error__27(0, error__48(tried__477))
        return Error__27(1, done__1(got__1292))
    tried__478 = zeroed__1(k.p, t, at, filled__1(b'% is given no value', all__2(at.text)))
    got__1293 = value__1(tried__478)
    if got__1293 is None:
        return Error__27(0, error__1(tried__478))
    tried__479 = new___1(k, at, t, None)
    got__1294 = value__42(tried__479)
    if got__1294 is None:
        return Error__27(0, error__48(tried__479))
    return Error__27(1, done__1(got__1294))


# steps.sk:738
def step___14(k, s, at):
    t__1297 = k
    t__1298 = s
    t__1299 = at
    tried__480 = value__12(k, s.value)
    got__1295 = value__13(tried__480)
    if got__1295 is None:
        return Error__27(0, error__16(tried__480))
    tried__481 = some__1(got__1295)
    got__1296 = value__13(tried__481)
    if got__1296 is None:
        return Error__27(0, error__16(tried__481))
    tried__482 = apart__3(t__1297, t__1298, t__1299, got__1296)
    got__1300 = value__42(tried__482)
    if got__1300 is None:
        return Error__27(0, error__48(tried__482))
    return Error__27(1, done__1(got__1300))


# steps.sk:845
def step___15(k, s, at):
    e = s.value
    if is__2(s.op, b'='):
        u__1301 = s.to.is_
        if (name := (u__1301.v__ if u__1301.tag__ == 13 else None)) is not None:
            if isNew__1(k, name.name):
                t__1303 = k
                tried__483 = value__12(k, e)
                got__1302 = value__13(tried__483)
                if got__1302 is None:
                    return Error__27(0, error__16(tried__483))
                tried__484 = taken__1(t__1303, got__1302)
                got__1304 = value__13(tried__484)
                if got__1304 is None:
                    return Error__27(0, error__16(tried__484))
                v = got__1304
                while True:
                    if (v.t.kind == 17):
                        tried__485 = functionOf__1(k, v)
                        got__1306 = value__13(tried__485)
                        if got__1306 is None:
                            return Error__27(0, error__16(tried__485))
                        gives__1305 = got__1306
                        break
                    else:
                        tried__486 = concrete__1(k, v)
                        got__1307 = value__13(tried__486)
                        if got__1307 is None:
                            return Error__27(0, error__16(tried__486))
                        gives__1305 = got__1307
                        break
                    break
                v = gives__1305
                tried__487 = new___1(k, s.to.at, v.t, v)
                got__1308 = value__42(tried__487)
                if got__1308 is None:
                    return Error__27(0, error__48(tried__487))
                return Error__27(1, done__1(got__1308))
            if is__2(name.name, b'_'):
                t__1313 = k
                t__1311 = k
                tried__488 = value__12(k, e)
                got__1309 = value__13(tried__488)
                if got__1309 is None:
                    return Error__27(0, error__16(tried__488))
                tried__489 = some__1(got__1309)
                got__1310 = value__13(tried__489)
                if got__1310 is None:
                    return Error__27(0, error__16(tried__489))
                tried__490 = taken__1(t__1311, got__1310)
                got__1312 = value__13(tried__490)
                if got__1312 is None:
                    return Error__27(0, error__16(tried__490))
                tried__491 = concrete__1(t__1313, got__1312)
                got__1314 = value__13(tried__491)
                if got__1314 is None:
                    return Error__27(0, error__16(tried__491))
                v = got__1314
                tried__492 = new___1(k, s.to.at, v.t, v)
                got__1315 = value__42(tried__492)
                if got__1315 is None:
                    return Error__27(0, error__48(tried__492))
                return Error__27(1, done__1(got__1315))
    tried__493 = target__2(k, s.to)
    got__1316 = value__13(tried__493)
    if got__1316 is None:
        return Error__27(0, error__16(tried__493))
    place = got__1316
    t = place.t
    if is__2(s.op, b'='):
        t__1318 = k
        tried__494 = value__14(k, e, t)
        got__1317 = value__13(tried__494)
        if got__1317 is None:
            return Error__27(0, error__16(tried__494))
        tried__495 = given__1(t__1318, got__1317, t, e.at)
        got__1319 = value__13(tried__495)
        if got__1319 is None:
            return Error__27(0, error__16(tried__495))
        v = got__1319
        tried__496 = put__20(k, place, v, at)
        got__1320 = value__1(tried__496)
        if got__1320 is None:
            return Error__27(0, error__1(tried__496))
        return Error__27(1, done__1(asAct__11(DoAssign__1(place, v), at)))
    want = None
    if ((not is__2(s.op, b'<<=')) and (not is__2(s.op, b'>>='))):
        want = t
    t__1322 = k
    t__1323 = place
    t__1324 = s.op
    tried__497 = value__14(k, e, want)
    got__1321 = value__13(tried__497)
    if got__1321 is None:
        return Error__27(0, error__16(tried__497))
    tried__498 = change__1(t__1322, t__1323, t__1324, got__1321, at)
    got__1325 = value__42(tried__498)
    if got__1325 is None:
        return Error__27(0, error__48(tried__498))
    return Error__27(1, done__1(got__1325))


# steps.sk:976
def step___16(k, s, at):
    tried__499 = value__12(k, s.value)
    got__1326 = value__13(tried__499)
    if got__1326 is None:
        return Error__27(0, error__16(tried__499))
    v = got__1326
    u__1327 = v.is_
    t__1328 = (not ((u__1327.v__ if u__1327.tag__ == 52 else None) is not None))
    if t__1328:
        u__1329 = v.is_
        t__1328 = (not ((u__1329.v__ if u__1329.tag__ == 53 else None) is not None))
    t__1330 = t__1328
    if t__1330:
        u__1331 = v.is_
        t__1330 = (not ((u__1331.v__ if u__1331.tag__ == 54 else None) is not None))
    t__1332 = t__1330
    if t__1332:
        u__1333 = v.is_
        t__1332 = (not ((u__1333.v__ if u__1333.tag__ == 17 else None) is not None))
    if t__1332:
        return Error__27(0, error__10(at, b'this says nothing by itself'))
    return Error__27(1, Done__1(asAct__3(DoSay__1(v), at), (v.t.kind == 19)))


# steps.sk:993
def step___17(k, s, unread__1334):
    got__1335 = valueOf__1(s.of)
    if got__1335 is None:
        fatal__1(b'shiton: an else of nothing')
    e = got__1335
    at = s.of.at
    tried__500 = value__23(k, e, None, 1)
    got__1336 = value__13(tried__500)
    if got__1336 is None:
        return Error__27(0, error__16(tried__500))
    v = got__1336
    throws_ = v.throws_
    may = ((not throws_) and (v.t.kind == 8))
    ahead = Vec__37()
    while True:
        if may:
            tried__501 = taken__1(k, v)
            got__1338 = value__13(tried__501)
            if got__1338 is None:
                return Error__27(0, error__16(tried__501))
            gives__1337 = got__1338
            break
        else:
            tried__502 = aside__1(k, v, ahead)
            got__1339 = value__13(tried__502)
            if got__1339 is None:
                return Error__27(0, error__16(tried__502))
            gives__1337 = got__1339
            break
        break
    asked = gives__1337
    while True:
        if may:
            gives__1340 = asked
            break
        else:
            tried__503 = valueOf__2(k, asked, e.at)
            got__1341 = value__13(tried__503)
            if got__1341 is None:
                return Error__27(0, error__16(tried__503))
            gives__1340 = got__1341
            break
        break
    test = gives__1340
    t = (v.t if throws_ else there__1(test.t))
    made = DoOtherwise__1(value=test, got=asValue__1(kGot__1(), t, v.at), cold=throws_)
    made.got.holds = (v.holds if throws_ else test.holds)
    tried__504 = leaving__2(k, s.of, made.got, at)
    got__1342 = value__44(tried__504)
    if got__1342 is None:
        return Error__27(0, error__50(tried__504))
    then = got__1342[0]
    while True:
        if (name := s.error) is not None:
            if may:
                return Error__27(0, error__10(name, b'null says nothing of why it is'))
            tried__505 = fresh__1(k, name, int__1(2))
            got__1344 = value__26(tried__505)
            if got__1344 is None:
                return Error__27(0, error__32(tried__505))
            x = got__1344
            tried__506 = errorOf__2(k, asked, name)
            got__1345 = value__13(tried__506)
            if got__1345 is None:
                return Error__27(0, error__16(tried__506))
            why = got__1345
            pushBack__19(made.body, asAct__2(DoLocal__1(x, why), name))
            tried__507 = bound__1(k, array__([x]), s.body, made.body)
            got__1346 = value__5(tried__507)
            if got__1346 is None:
                return Error__27(0, error__6(tried__507))
            gives__1343 = got__1346
            break
        else:
            tried__508 = block___1(k, s.body, made.body)
            got__1347 = value__5(tried__508)
            if got__1347 is None:
                return Error__27(0, error__6(tried__508))
            gives__1343 = got__1347
            break
        break
    leaves = gives__1343
    t__1348 = (not leaves)
    if t__1348:
        u__1349 = s.of.is_
        t__1348 = (not ((u__1349.v__ if u__1349.tag__ == 13 else None) is not None))
    if t__1348:
        return Error__27(0, error__19(s.of.first, array__([b'this else goes on, and there is no % then: it returns, ', b'throws or breaks']), nameIn__1(s.of)))
    append__13(k.ahead, all__26(ahead))
    if (of := copy__5(then)) is not None:
        made.then = of.act.copy__()
        return Error__27(1, Done__1(asAct__12(made, at), of.leaves))
    tried__509 = afterElse__1(k, s, made)
    got__1350 = value__1(tried__509)
    if got__1350 is None:
        return Error__27(0, error__1(tried__509))
    return Error__27(1, done__1(asAct__12(made, at)))


# steps.sk:324
def step___18(k, s, at):
    frame = frame__1(k)
    t__1352 = k
    tried__456 = value__12(k, s.value)
    got__1351 = value__13(tried__456)
    if got__1351 is None:
        return Error__27(0, error__16(tried__456))
    tried__457 = taken__1(t__1352, got__1351)
    got__1353 = value__13(tried__457)
    if got__1353 is None:
        return Error__27(0, error__16(tried__457))
    v = got__1353
    if (not isNumber__1(v)):
        tried__458 = concrete__1(k, v)
        got__1354 = value__13(tried__458)
        if got__1354 is None:
            return Error__27(0, error__16(tried__458))
        v = got__1354
    if (here_ := frame.here) is not None:
        add__14(here_.holds, v.holds)
        tried__459 = isHolding__1(k.p, v.t)
        got__1355 = value__5(tried__459)
        if got__1355 is None:
            return Error__27(0, error__6(tried__459))
        if got__1355:
            lasts__1(k, v.holds, (n__ if -2147483648 <= (n__ := here_.depth) <= 2147483647 else over__()), at, text__2(b'given by a for'), v.t)
    made = DoYield__1(value=v)
    frame.puts = made
    return Error__27(1, done__1(asAct__13(made, at)))


class Error__27(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        if self.tag__ == 1:
            return Error__27(1, self.v__.copy__())
        return Error__27(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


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
def pop__6(v):
    if (not (v.count != 0)):
        return None
    v.count = (n__ if 0 <= (n__ := v.count - 1) else over__())
    return (s__1356 := array__(v.items.a)).a[s__1356.o + (n__ if (n__ := v.count) < s__1356.n else outside__(n__, s__1356.n))]


# vec.sk:11
def all__58(v):
    return part__(array__(v.items.a), 0, v.count)


class Holds__1(Thing__):
    __slots__ = ('of',)
    things__ = {'of': 0}

    def __init__(self, of=None):
        self.of = Vec__40() if of is None else of

    def copy__(self):
        return Holds__1(self.of.copy__())

    def set__(self, x):
        self.of.set__(x.of)


# vec.sk:26
def room__35(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__47(v, count):
    while True:
        gives__1357 = max__1(room__35(v), 4)
        break
        break
    room_ = gives__1357
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Late__1(), Late__1.copy__)
    return ()


# types.sk:285
def lettersOf__1(t):
    if (t.kind == 13):
        yield t.name
    for x in each__15(t.of):
        for name in lettersOf__1(x):
            yield name


# check.sk:445
def mayChange__1(t, name):
    if ((t.kind != 7) and (t.kind != 9)):
        return False
    return (t.changes and says__3(t, name))


# vec.sk:11
def all__59(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:11
def all__60(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:109
def at__65(v, i):
    return (s__1358 := all__75(v)).a[s__1358.o + (n__ if (n__ := i) < s__1358.n else outside__(n__, s__1358.n))]


# vec.sk:18
def all__61(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__36(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__48(v, count):
    while True:
        gives__1359 = max__1(room__36(v), 4)
        break
        break
    room_ = gives__1359
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Keyed__10(), Keyed__10.copy__)
    return ()


# vec.sk:11
def all__62(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:18
def all__63(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__37(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__49(v, count):
    while True:
        gives__1360 = max__1(room__37(v), 4)
        break
        break
    room_ = gives__1360
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Keyed__11(), Keyed__11.copy__)
    return ()


# errors.sk:743
def step___19(e, s, at, to_):
    tried__399 = value__45(e, s.test)
    got__1361 = value__13(tried__399)
    if got__1361 is None:
        return Error__1(0, error__16(tried__399))
    s.test = got__1361
    tried__400 = steps__1(e, s.then)
    got__1362 = value__1(tried__400)
    if got__1362 is None:
        return Error__1(0, error__1(tried__400))
    tried__401 = steps__1(e, s.other)
    got__1363 = value__1(tried__401)
    if got__1363 is None:
        return Error__1(0, error__1(tried__401))
    pushBack__19(to_, asAct__4(s, at))
    return Error__1(1, ())


# errors.sk:750
def step___20(e, s, at, to_):
    tried__402 = value__45(e, s.low)
    got__1364 = value__13(tried__402)
    if got__1364 is None:
        return Error__1(0, error__16(tried__402))
    s.low = got__1364
    tried__403 = value__45(e, s.high)
    got__1365 = value__13(tried__403)
    if got__1365 is None:
        return Error__1(0, error__16(tried__403))
    s.high = got__1365
    tried__404 = steps__1(e, s.body)
    got__1366 = value__1(tried__404)
    if got__1366 is None:
        return Error__1(0, error__1(tried__404))
    pushBack__19(to_, asAct__5(s, at))
    return Error__1(1, ())


# errors.sk:759
def step___21(e, s, at, to_):
    was = None
    why = None
    iterated_ = (iterated__1(s.of.t) is not None)
    tried__405 = fly__2(e, all__67(s.of.of))
    got__1367 = value__5(tried__405)
    if got__1367 is None:
        return Error__1(0, error__6(tried__405))
    t__1368 = got__1367
    if not t__1368:
        t__1369 = iterated_
        if t__1369:
            tried__406 = flies__1(e, s.of.t)
            got__1370 = value__5(tried__406)
            if got__1370 is None:
                return Error__1(0, error__6(tried__406))
            t__1369 = got__1370
        t__1368 = t__1369
    if t__1368:
        was = before__1(e, to_, at)
    if s.of.throws_:
        x = local__1(e, b'why', int__1(2), at)
        pushBack__19(to_, asAct__2(DoLocal__1(x, number___1(0, at)), at))
        why = x
    if iterated_:
        tried__407 = value__45(e, s.of)
        got__1371 = value__13(tried__407)
        if got__1371 is None:
            return Error__1(0, error__16(tried__407))
        s.of = got__1371
    else:
        tried__408 = parts__2(e, s.of)
        got__1372 = value__1(tried__408)
        if got__1372 is None:
            return Error__1(0, error__1(tried__408))
    if (x := why) is not None:
        pushBack__43(s.of.of, there__2(x, at))
        s.of.throws_ = False
    tried__409 = steps__1(e, s.body)
    got__1373 = value__1(tried__409)
    if got__1373 is None:
        return Error__1(0, error__1(tried__409))
    pushBack__19(to_, asAct__14(s, at))
    if (x := was) is not None:
        first = Vec__37()
        tried__410 = after__2(e, x, first, to_, at)
        got__1374 = value__1(tried__410)
        if got__1374 is None:
            return Error__1(0, error__1(tried__410))
    if (x := why) is not None:
        then = Vec__37()
        tried__411 = throws___2(e, of__1(x, at), then, at)
        got__1375 = value__1(tried__411)
        if got__1375 is None:
            return Error__1(0, error__1(tried__411))
        pushBack__19(to_, when___1(differs__1(of__1(x, at), number___1(0, at)), then, at))
    return Error__1(1, ())


# errors.sk:794
def step___22(e, s, at, to_):
    if (test := s.test) is not None:
        tried__412 = value__45(e, test)
        got__1376 = value__13(tried__412)
        if got__1376 is None:
            return Error__1(0, error__16(tried__412))
        s.test = got__1376
    tried__413 = steps__1(e, s.body)
    got__1377 = value__1(tried__413)
    if got__1377 is None:
        return Error__1(0, error__1(tried__413))
    pushBack__19(to_, asAct__6(s, at))
    return Error__1(1, ())


# errors.sk:802
def step___23(e, s, at, to_):
    tried__414 = steps__1(e, s.body)
    got__1378 = value__1(tried__414)
    if got__1378 is None:
        return Error__1(0, error__1(tried__414))
    tried__415 = steps__1(e, s.steps)
    got__1379 = value__1(tried__415)
    if got__1379 is None:
        return Error__1(0, error__1(tried__415))
    pushBack__19(to_, asAct__7(s, at))
    return Error__1(1, ())


# errors.sk:808
def step___24(e, s, at, to_):
    tried__416 = steps__1(e, s.body)
    got__1380 = value__1(tried__416)
    if got__1380 is None:
        return Error__1(0, error__1(tried__416))
    pushBack__19(to_, asAct__8(s, at))
    return Error__1(1, ())


# errors.sk:818
def step___25(e, s, at, to_):
    if (v := s.value) is not None:
        tried__417 = value__45(e, v)
        got__1381 = value__13(tried__417)
        if got__1381 is None:
            return Error__1(0, error__16(tried__417))
        s.value = got__1381
    pushBack__19(to_, asAct__9(s, at))
    return Error__1(1, ())


# errors.sk:830
def step___26(e, s, at, to_):
    tried__418 = value__45(e, s.value)
    got__1382 = value__13(tried__418)
    if got__1382 is None:
        return Error__1(0, error__16(tried__418))
    s.value = got__1382
    pushBack__19(to_, asAct__13(s, at))
    return Error__1(1, ())


# errors.sk:841
def step___27(e, s, at, to_):
    w = frame__2(e)
    more = (w.gives is not w.says)
    got__1383 = s.value
    if got__1383 is None:
        if more:
            s.value = right__1(w.gives, None, at)
        pushBack__19(to_, asAct__1(s.copy__(), at))
        return Error__1(1, ())
    v = got__1383
    if (not more):
        tried__419 = value__45(e, v)
        got__1384 = value__13(tried__419)
        if got__1384 is None:
            return Error__1(0, error__16(tried__419))
        s.value = got__1384
    else:
        u__1385 = v.is_
        if ((((u__1385.v__ if u__1385.tag__ == 17 else None) is not None) and isPlain__1(at__70(v.of, 0).v)) and (v.t is w.says)):
            tried__420 = caught__1(e, with__1(asValue__1(kCaught__1(), w.gives, v.at), at__70(v.of, 0).v))
            got__1386 = value__13(tried__420)
            if got__1386 is None:
                return Error__1(0, error__16(tried__420))
            s.value = got__1386
        else:
            t__1388 = w.gives
            tried__421 = value__45(e, v)
            got__1387 = value__13(tried__421)
            if got__1387 is None:
                return Error__1(0, error__16(tried__421))
            s.value = right__1(t__1388, got__1387, at)
    pushBack__19(to_, asAct__1(s.copy__(), at))
    return Error__1(1, ())


# errors.sk:873
def step___28(e, s, at, to_):
    v = s.value
    tried__422 = parts__2(e, v)
    got__1389 = value__1(tried__422)
    if got__1389 is None:
        return Error__1(0, error__1(tried__422))
    if v.throws_:
        v.t = errorOf__1(v.t)
        v.throws_ = False
    pushBack__19(to_, asAct__10(s.copy__(), at))
    return Error__1(1, ())


# errors.sk:884
def step___29(e, s, at, to_):
    t__1391 = e
    tried__423 = value__45(e, s.value)
    got__1390 = value__13(tried__423)
    if got__1390 is None:
        return Error__1(0, error__16(tried__423))
    tried__424 = throws___2(t__1391, got__1390, to_, at)
    got__1392 = value__1(tried__424)
    if got__1392 is None:
        return Error__1(0, error__1(tried__424))
    return Error__1(1, ())


# errors.sk:893
def step___30(e, s, at, to_):
    if (v := s.value) is not None:
        tried__425 = value__45(e, v)
        got__1393 = value__13(tried__425)
        if got__1393 is None:
            return Error__1(0, error__16(tried__425))
        s.value = got__1393
    pushBack__19(to_, asAct__2(s.copy__(), at))
    return Error__1(1, ())


# errors.sk:905
def step___31(e, s, at, to_):
    tried__426 = value__45(e, s.value)
    got__1394 = value__13(tried__426)
    if got__1394 is None:
        return Error__1(0, error__16(tried__426))
    s.value = got__1394
    pushBack__19(to_, asAct__15(s, at))
    return Error__1(1, ())


# errors.sk:915
def step___32(e, s, at, to_):
    tried__427 = value__45(e, s.value)
    got__1395 = value__13(tried__427)
    if got__1395 is None:
        return Error__1(0, error__16(tried__427))
    s.value = got__1395
    tried__428 = value__45(e, s.to)
    got__1396 = value__13(tried__428)
    if got__1396 is None:
        return Error__1(0, error__16(tried__428))
    s.to = got__1396
    pushBack__19(to_, asAct__11(s.copy__(), at))
    return Error__1(1, ())


# errors.sk:926
def step___33(e, s, at, to_):
    tried__429 = value__45(e, s.value)
    got__1397 = value__13(tried__429)
    if got__1397 is None:
        return Error__1(0, error__16(tried__429))
    s.value = got__1397
    tried__430 = value__45(e, s.to)
    got__1398 = value__13(tried__430)
    if got__1398 is None:
        return Error__1(0, error__16(tried__430))
    s.to = got__1398
    pushBack__19(to_, asAct__16(s.copy__(), at))
    return Error__1(1, ())


# errors.sk:938
def step___34(e, s, at, to_):
    v = s.value
    none = ((v.t is nothing__1()) or (v.t.kind == 19))
    of_ = begun__1(at)
    t__1399 = none
    if t__1399:
        u__1400 = v.is_
        t__1399 = ((u__1400.v__ if u__1400.tag__ == 17 else None) is not None)
    if t__1399:
        tried__431 = raised__1(e, at__70(v.of, 0).v, None, of_)
        got__1401 = value__13(tried__431)
        if got__1401 is None:
            return Error__1(0, error__16(tried__431))
        unread__1402 = got__1401
    else:
        t__1403 = none
        if t__1403:
            tried__432 = isFlown__1(e, v)
            got__1404 = value__5(tried__432)
            if got__1404 is None:
                return Error__1(0, error__6(tried__432))
            t__1403 = got__1404
        if t__1403:
            tried__433 = parts__2(e, v)
            got__1405 = value__1(tried__433)
            if got__1405 is None:
                return Error__1(0, error__1(tried__433))
            tried__434 = done__2(e, v, None, None, of_)
            got__1406 = value__1(tried__434)
            if got__1406 is None:
                return Error__1(0, error__1(tried__434))
        else:
            tried__435 = value__45(e, v)
            got__1407 = value__13(tried__435)
            if got__1407 is None:
                return Error__1(0, error__16(tried__435))
            s.value = got__1407
            pushBack__19(to_, asAct__3(s.copy__(), at))
            return Error__1(1, ())
    made = DoBlock__1(name=text__2(b'_'), label=None, body=taken__(of_.of, Vec__37(), 0))
    pushBack__19(to_, asAct__8(made, at))
    return Error__1(1, ())


# errors.sk:957
def step___35(e, s, at, to_):
    tried__436 = value__45(e, s.value)
    got__1408 = value__13(tried__436)
    if got__1408 is None:
        return Error__1(0, error__16(tried__436))
    s.value = got__1408
    tried__437 = steps__1(e, s.body)
    got__1409 = value__1(tried__437)
    if got__1409 is None:
        return Error__1(0, error__1(tried__437))
    if (then := copy__6(s.then)) is not None:
        tried__438 = alone__1(e, then)
        got__1410 = value__42(tried__438)
        if got__1410 is None:
            return Error__1(0, error__48(tried__438))
        s.then = got__1410
    pushBack__19(to_, asAct__12(s, at))
    return Error__1(1, ())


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


# vec.sk:26
def room__38(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__50(v, count):
    while True:
        gives__1411 = max__1(room__38(v), 4)
        break
        break
    room_ = gives__1411
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Which__1(), Which__1.copy__)
    return ()


# vec.sk:11
def all__64(v):
    return part__(array__(v.items.a), 0, v.count)


# map.sk:57
def which__20(m, key):
    if (not (size__3(m.slots) != 0)):
        return None
    h = hash__4(key)
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__1(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__1(m.slots, at).v - 1) else over__())
        e = at__66(m.entries, i)
        if ((e.hash_ == h) and same__5(e.key, key)):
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


# vec.sk:109
def at__66(v, i):
    return (s__1412 := all__76(v)).a[s__1412.o + (n__ if (n__ := i) < s__1412.n else outside__(n__, s__1412.n))]


# types.sk:251
def isSigned__1(t):
    return ((s__1413 := all__2(t.name)).a[s__1413.o + (n__ if (n__ := 0) < s__1413.n else outside__(n__, s__1413.n))] == 105)


# go.sk:206
def isNil__1(t):
    return ((t.kind == 8) and (to__1(t).kind == 7))


# errors.sk:61
def gives__1(t):
    if t.throws_:
        return errorOf__1(to__1(t))
    return to__1(t)


# go.sk:187
def structAs__1(g, t):
    if is__2(t.name, b'Any'):
        return Error__3(1, text__2(b'any'))
    if is__2(t.name, b'Array'):
        tried__544 = goType__1(g, to__1(t))
        got__1414 = value__3(tried__544)
        if got__1414 is None:
            return Error__3(0, error__3(tried__544))
        return Error__3(1, filled__2(b'[]%', array__([got__1414])))
    if (layout__1(g.p, t) is not None):
        got__1415 = g.at
        if got__1415 is None:
            fatal__1(b"shiton: a struct of C's, nowhere")
        at = got__1415
        return Error__3(0, no__1(at, b"%, a struct of C's", said__5(t)))
    name = once__1(g, t.name)
    pushBack__20(g.todo, Todo__1(name, t, None, None))
    put__18(g.types, t, name)
    return Error__3(1, name)


# map.sk:94
def find__16(m, key):
    got__1416 = which__20(m, key)
    if got__1416 is None:
        return None
    i = got__1416
    return Field__(at__77(m.entries, i), 'value')


# map.sk:123
def add__17(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__58(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__3(m.slots) * 3) <= 4294967295 else over__())):
        grow__60(m)
    slot__15(m, e.hash_, size__58(m.entries))
    pushBack__48(m.entries, e.copy__())
    return ()


# typed.sk:959
def does__2(o, s):
    u__1417 = s.is_
    if (x := (u__1417.v__ if u__1417.tag__ == 0 else None)) is not None:
        tried__1140 = does__20(o, x)
        got__1418 = value__1(tried__1140)
        if got__1418 is None:
            return Error__1(0, error__1(tried__1140))
    else:
        u__1419 = s.is_
        if (x := (u__1419.v__ if u__1419.tag__ == 1 else None)) is not None:
            tried__1141 = does__21(o, x)
            got__1420 = value__1(tried__1141)
            if got__1420 is None:
                return Error__1(0, error__1(tried__1141))
        else:
            u__1421 = s.is_
            if (x := (u__1421.v__ if u__1421.tag__ == 2 else None)) is not None:
                tried__1142 = does__22(o, x)
                got__1422 = value__1(tried__1142)
                if got__1422 is None:
                    return Error__1(0, error__1(tried__1142))
            else:
                u__1423 = s.is_
                if (x := (u__1423.v__ if u__1423.tag__ == 3 else None)) is not None:
                    tried__1143 = does__23(o, x)
                    got__1424 = value__1(tried__1143)
                    if got__1424 is None:
                        return Error__1(0, error__1(tried__1143))
                else:
                    u__1425 = s.is_
                    if (x := (u__1425.v__ if u__1425.tag__ == 4 else None)) is not None:
                        tried__1144 = does__24(o, x)
                        got__1426 = value__1(tried__1144)
                        if got__1426 is None:
                            return Error__1(0, error__1(tried__1144))
                    else:
                        u__1427 = s.is_
                        if (x := (u__1427.v__ if u__1427.tag__ == 5 else None)) is not None:
                            tried__1145 = does__25(o, x)
                            got__1428 = value__1(tried__1145)
                            if got__1428 is None:
                                return Error__1(0, error__1(tried__1145))
                        else:
                            u__1429 = s.is_
                            if (x := (u__1429.v__ if u__1429.tag__ == 6 else None)) is not None:
                                tried__1146 = does__26(o, x)
                                got__1430 = value__1(tried__1146)
                                if got__1430 is None:
                                    return Error__1(0, error__1(tried__1146))
                            else:
                                u__1431 = s.is_
                                if (x := (u__1431.v__ if u__1431.tag__ == 7 else None)) is not None:
                                    tried__1147 = does__27(o, x)
                                    got__1432 = value__1(tried__1147)
                                    if got__1432 is None:
                                        return Error__1(0, error__1(tried__1147))
                                else:
                                    u__1433 = s.is_
                                    if (x := (u__1433.v__ if u__1433.tag__ == 8 else None)) is not None:
                                        tried__1148 = does__28(o, x)
                                        got__1434 = value__1(tried__1148)
                                        if got__1434 is None:
                                            return Error__1(0, error__1(tried__1148))
                                    else:
                                        u__1435 = s.is_
                                        if (x := (u__1435.v__ if u__1435.tag__ == 9 else None)) is not None:
                                            tried__1149 = does__29(o, x)
                                            got__1436 = value__1(tried__1149)
                                            if got__1436 is None:
                                                return Error__1(0, error__1(tried__1149))
                                        else:
                                            u__1437 = s.is_
                                            if (x := (u__1437.v__ if u__1437.tag__ == 10 else None)) is not None:
                                                tried__1150 = does__30(o, x)
                                                got__1438 = value__1(tried__1150)
                                                if got__1438 is None:
                                                    return Error__1(0, error__1(tried__1150))
                                            else:
                                                u__1439 = s.is_
                                                if (x := (u__1439.v__ if u__1439.tag__ == 11 else None)) is not None:
                                                    tried__1151 = does__31(o, x)
                                                    got__1440 = value__1(tried__1151)
                                                    if got__1440 is None:
                                                        return Error__1(0, error__1(tried__1151))
                                                else:
                                                    u__1441 = s.is_
                                                    if (x := (u__1441.v__ if u__1441.tag__ == 12 else None)) is not None:
                                                        tried__1152 = does__32(o, x)
                                                        got__1442 = value__1(tried__1152)
                                                        if got__1442 is None:
                                                            return Error__1(0, error__1(tried__1152))
                                                    else:
                                                        u__1443 = s.is_
                                                        if (x := (u__1443.v__ if u__1443.tag__ == 13 else None)) is not None:
                                                            tried__1153 = does__33(o, x)
                                                            got__1444 = value__1(tried__1153)
                                                            if got__1444 is None:
                                                                return Error__1(0, error__1(tried__1153))
                                                        else:
                                                            u__1445 = s.is_
                                                            if (x := (u__1445.v__ if u__1445.tag__ == 14 else None)) is not None:
                                                                tried__1154 = does__34(o, x)
                                                                got__1446 = value__1(tried__1154)
                                                                if got__1446 is None:
                                                                    return Error__1(0, error__1(tried__1154))
                                                            else:
                                                                u__1447 = s.is_
                                                                if (x := (u__1447.v__ if u__1447.tag__ == 15 else None)) is not None:
                                                                    tried__1155 = does__35(o, x)
                                                                    got__1448 = value__1(tried__1155)
                                                                    if got__1448 is None:
                                                                        return Error__1(0, error__1(tried__1155))
                                                                else:
                                                                    u__1449 = s.is_
                                                                    if (x := (u__1449.v__ if u__1449.tag__ == 16 else None)) is not None:
                                                                        tried__1156 = does__36(o, x)
                                                                        got__1450 = value__1(tried__1156)
                                                                        if got__1450 is None:
                                                                            return Error__1(0, error__1(tried__1156))
                                                                    else:
                                                                        fatal__1(b'sk: an Act of none')
    return Error__1(1, ())


# python.sk:354
def box__3(y, s):
    box__20(y, s.test)
    box__1(y, all__77(s.then))
    box__1(y, all__77(s.other))
    return ()


# python.sk:360
def box__4(y, s):
    box__20(y, s.low)
    box__20(y, s.high)
    box__1(y, all__77(s.body))
    return ()


# python.sk:366
def box__5(y, s):
    box__20(y, s.of)
    box__1(y, all__77(s.body))
    return ()


# python.sk:371
def box__6(y, s):
    box__21(y, s.test)
    box__1(y, all__77(s.body))
    return ()


# python.sk:376
def box__7(y, s):
    box__1(y, all__77(s.body))
    box__1(y, all__77(s.steps))
    return ()


# python.sk:399
def box__8(y, s):
    box__1(y, all__77(s.body))
    return ()


# python.sk:400
def box__9(y, s):
    box__21(y, s.value)
    return ()


# python.sk:401
def box__10(y, s):
    box__20(y, s.value)
    return ()


# python.sk:402
def box__11(y, s):
    box__21(y, s.value)
    return ()


# python.sk:403
def box__12(y, s):
    box__20(y, s.value)
    return ()


# python.sk:404
def box__13(y, s):
    box__20(y, s.value)
    return ()


# python.sk:405
def box__14(y, s):
    box__21(y, s.value)
    return ()


# python.sk:406
def box__15(y, s):
    box__20(y, s.value)
    return ()


# python.sk:389
def box__16(y, s):
    box__20(y, s.to)
    box__20(y, s.value)
    return ()


# python.sk:394
def box__17(y, s):
    box__20(y, s.to)
    box__20(y, s.value)
    return ()


# python.sk:407
def box__18(y, s):
    box__20(y, s.value)
    return ()


# python.sk:381
def box__19(y, s):
    box__20(y, s.value)
    box__1(y, all__77(s.body))
    if (then := copy__6(s.then)) is not None:
        box__2(y, then)
    return ()


# python.sk:1503
def does__3(y, s):
    tried__780 = conditional__1(y, s, b'if')
    got__1451 = value__1(tried__780)
    if got__1451 is None:
        return Error__1(0, error__1(tried__780))
    return Error__1(1, ())


# python.sk:1593
def does__4(y, s):
    tried__781 = several__1(y, array__([s.low, s.high]))
    got__1452 = value__46(tried__781)
    if got__1452 is None:
        return Error__1(0, error__51(tried__781))
    two = got__1452
    from_ = filled__2(b'%, ', array__([at__12(two.of, 0).v]))
    if is__2(at__12(two.of, 0).v, b'0'):
        from_ = text__2(b'')
    head = filled__2(b'for % in range(%%):', array__([target__1(y, s.named), from_, at__12(two.of, 1).v]))
    tried__782 = level__1(y, head, None, all__77(s.body), array__([s.named]), None, None)
    got__1453 = value__1(tried__782)
    if got__1453 is None:
        return Error__1(0, error__1(tried__782))
    return Error__1(1, ())


# python.sk:1604
def does__5(y, s):
    tried__783 = py__1(y, s.of)
    got__1454 = value__3(tried__783)
    if got__1454 is None:
        return Error__1(0, error__3(tried__783))
    of = got__1454
    names = Vec__2()
    for x in each__22(s.named):
        pushBack__2(names, target__1(y, x))
    head = filled__2(b'for % in %:', array__([listed__1(all__8(names)), of]))
    tried__784 = level__1(y, head, None, all__77(s.body), all__64(s.named), None, None)
    got__1455 = value__1(tried__784)
    if got__1455 is None:
        return Error__1(0, error__1(tried__784))
    return Error__1(1, ())


# python.sk:1616
def does__6(y, s):
    always = text__2(b'while True:')
    if is__2(s.word, b'do'):
        tried__785 = level__1(y, always, None, all__77(s.body), array__([]), None, s.test)
        got__1456 = value__1(tried__785)
        if got__1456 is None:
            return Error__1(0, error__1(tried__785))
        return Error__1(1, ())
    head = always
    first = None
    if (test := s.test) is not None:
        if hasSteps__1(test):
            first = test
        else:
            tried__786 = py__1(y, test)
            got__1457 = value__3(tried__786)
            if got__1457 is None:
                return Error__1(0, error__3(tried__786))
            head = filled__2(b'while %:', array__([got__1457]))
    tried__787 = level__1(y, head, None, all__77(s.body), array__([]), first, None)
    got__1458 = value__1(tried__787)
    if got__1458 is None:
        return Error__1(0, error__1(tried__787))
    return Error__1(1, ())


# python.sk:1635
def does__7(y, s):
    tried__788 = steps__2(y, all__77(s.body))
    got__1459 = value__1(tried__788)
    if got__1459 is None:
        return Error__1(0, error__1(tried__788))
    tried__789 = steps__2(y, all__77(s.steps))
    got__1460 = value__1(tried__789)
    if got__1460 is None:
        return Error__1(0, error__1(tried__789))
    return Error__1(1, ())


# python.sk:1640
def does__8(y, s):
    if (s.label is None):
        tried__790 = steps__2(y, all__77(s.body))
        got__1461 = value__1(tried__790)
        if got__1461 is None:
            return Error__1(0, error__1(tried__790))
        return Error__1(1, ())
    tried__791 = level__1(y, text__2(b'while True:'), s.label, all__77(s.body), array__([]), None, None)
    got__1462 = value__1(tried__791)
    if got__1462 is None:
        return Error__1(0, error__1(tried__791))
    return Error__1(1, ())


# python.sk:1648
def does__9(y, s):
    label = s.label
    if (v := s.value) is not None:
        if (into := label.into) is not None:
            if (t := label.t) is not None:
                while True:
                    if isNumber__1(v):
                        gives__1463 = numbered__1(v, t)
                        break
                    else:
                        gives__1463 = v
                        break
                    break
                of = gives__1463
                t__1466 = y
                t__1465 = into
                tried__792 = given__5(y, of)
                got__1464 = value__3(tried__792)
                if got__1464 is None:
                    return Error__1(0, error__3(tried__792))
                say__6(t__1466, b'% = %', array__([t__1465, got__1464]))
    levels = y.frame.levels
    last = (n__ if 0 <= (n__ := size__59(levels) - 1) else over__())
    at = last
    while (at__78(levels, at).v.label is not label):
        at = (n__ if 0 <= (n__ := at - 1) else over__())
    if (at < last):
        to_ = at__78(levels, at).v
        if (to_.out is None):
            to_.out = named__3(y, b'out')
        got__1467 = to_.out
        if got__1467 is None:
            fatal__1(b'shiton: a loop that is left, and no name')
        out = got__1467
        say__7(y, b'% = True', out)
        for i in range((n__ if (n__ := at + 1) <= 4294967295 else over__()), size__59(levels)):
            put__21(at__78(levels, i).v.through, out)
    say__5(y, b'break')
    return Error__1(1, ())


# python.sk:1681
def does__10(y, s):
    t__1469 = y
    tried__793 = given__5(y, s.value)
    got__1468 = value__3(tried__793)
    if got__1468 is None:
        return Error__1(0, error__3(tried__793))
    say__7(t__1469, b'yield %', got__1468)
    return Error__1(1, ())


# python.sk:1684
def does__11(y, s):
    if (v := s.value) is not None:
        t__1471 = y
        tried__794 = given__5(y, v)
        got__1470 = value__3(tried__794)
        if got__1470 is None:
            return Error__1(0, error__3(tried__794))
        say__7(t__1471, b'return %', got__1470)
    elif y.frame.yielding:
        say__5(y, b'return')
    else:
        say__5(y, b'return ()')
    return Error__1(1, ())


# python.sk:1693
def does__12(y, s):
    t__1473 = y
    tried__795 = given__5(y, s.value)
    got__1472 = value__3(tried__795)
    if got__1472 is None:
        return Error__1(0, error__3(tried__795))
    say__7(t__1473, b'return %', got__1472)
    return Error__1(1, ())


# python.sk:1696
def does__13(unread__1474, unread__1475):
    fatal__1(b'shiton: a throw, in Python')


# python.sk:1415
def does__14(y, s):
    x = s.named
    while True:
        if (v := s.value) is not None:
            tried__769 = given__5(y, v)
            got__1477 = value__3(tried__769)
            if got__1477 is None:
                return Error__1(0, error__3(tried__769))
            gives__1476 = got__1477
            break
        else:
            tried__770 = zero__1(y, x.t)
            got__1478 = value__3(tried__770)
            if got__1478 is None:
                return Error__1(0, error__3(tried__770))
            gives__1476 = got__1478
            break
        break
    value = gives__1476
    form = (b'% = Box__(%)' if x.boxed else b'% = %')
    say__6(y, form, array__([target__1(y, x), value]))
    x.home = y.frame
    pushBack__10(y.fresh, x)
    return Error__1(1, ())


# python.sk:1428
def does__15(y, s):
    tried__771 = given__5(y, s.value)
    got__1479 = value__3(tried__771)
    if got__1479 is None:
        return Error__1(0, error__3(tried__771))
    value = got__1479
    names = Vec__2()
    for x in each__22(s.named):
        pushBack__2(names, target__1(y, x))
    say__6(y, b'% = %', array__([listed__1(all__8(names)), value]))
    for x in each__22(s.named):
        boxes__1(y, x)
    append__11(y.fresh, all__64(s.named))
    return Error__1(1, ())


# python.sk:1444
def does__16(y, s):
    place = s.to
    thing = isThing__1(place.t)
    tried__772 = ends__3(y.p, place.t)
    got__1480 = value__5(tried__772)
    if got__1480 is None:
        return Error__1(0, error__6(tried__772))
    ends_ = got__1480
    tried__773 = given__5(y, s.value)
    got__1481 = value__3(tried__773)
    if got__1481 is None:
        return Error__1(0, error__3(tried__773))
    v = got__1481
    u__1482 = place.is_
    local_ = (u__1482.v__ if u__1482.tag__ == 9 else None)
    if ((ends_ or hasSteps__1(place)) or ((thing and (local_ is None)) and (not (isIdle__1(place) and isIdle__1(s.value))))):
        v = kept__1(y, v, b't')
    while True:
        if (x := local_) is not None:
            gives__1483 = local__3(y, x, (not thing))
            break
        else:
            tried__774 = py__1(y, place)
            got__1484 = value__3(tried__774)
            if got__1484 is None:
                return Error__1(0, error__3(tried__774))
            gives__1483 = got__1484
            break
        break
    to_ = gives__1483
    if ends_:
        say__8(y, ended__1(y, place.t, to_))
    if (not thing):
        say__6(y, b'% = %', array__([to_, v]))
    elif isRecord__1(place.t):
        say__6(y, b'%.set__(%)', array__([to_, v]))
    else:
        say__6(y, b'put__(%, %, %)', array__([to_, v, said__4(num__2(depth__1(place.t)))]))
    return Error__1(1, ())


# python.sk:1476
def does__17(y, s):
    place = s.to
    tried__775 = py__1(y, s.value)
    got__1485 = value__3(tried__775)
    if got__1485 is None:
        return Error__1(0, error__3(tried__775))
    by = got__1485
    if (not isIdle__1(s.value)):
        by = kept__1(y, by, b't')
    while True:
        u__1487 = place.is_
        if (x := (u__1487.v__ if u__1487.tag__ == 9 else None)) is not None:
            gives__1486 = local__3(y, x, True)
            break
        elif (isIdle__1(place) and (not hasIndex__1(place))):
            tried__776 = py__1(y, place)
            got__1488 = value__3(tried__776)
            if got__1488 is None:
                return Error__1(0, error__3(tried__776))
            gives__1486 = got__1488
            break
        else:
            t__1490 = y
            tried__777 = whereIs__1(y, place)
            got__1489 = value__3(tried__777)
            if got__1489 is None:
                return Error__1(0, error__3(tried__777))
            gives__1486 = filled__2(b'%.v', array__([kept__1(t__1490, got__1489, b'p')]))
            break
        break
    to_ = gives__1486
    say__6(y, b'% = %', array__([to_, operated__1(s.op, place.t, to_, by, copy__2(s.value.known))]))
    return Error__1(1, ())


# python.sk:1493
def does__18(y, s):
    t = s.value.t
    tried__778 = py__1(y, s.value)
    got__1491 = value__3(tried__778)
    if got__1491 is None:
        return Error__1(0, error__3(tried__778))
    of = got__1491
    t__1492 = ((t is not nothing__1()) and (t.kind != 19))
    if t__1492:
        tried__779 = ends__3(y.p, t)
        got__1493 = value__5(tried__779)
        if got__1493 is None:
            return Error__1(0, error__6(tried__779))
        t__1492 = got__1493
    if t__1492:
        say__8(y, ended__1(y, t, of))
    else:
        say__8(y, of)
    return Error__1(1, ())


# python.sk:1701
def does__19(y, s):
    t = s.value.t
    t__1495 = y
    tried__796 = given__5(y, s.value)
    got__1494 = value__3(tried__796)
    if got__1494 is None:
        return Error__1(0, error__3(tried__796))
    got = kept__1(t__1495, got__1494, b'got')
    u__1496 = s.got.is_
    got__1497 = (u__1496.v__ if u__1496.tag__ == 56 else None)
    if got__1497 is None:
        fatal__1(b'shiton: an else of nothing')
    told = got__1497
    told.text = whatIs__1(t, got)
    say__7(y, b'if % is None:', got)
    tried__797 = under__3(y, all__77(s.body), array__([]))
    got__1498 = value__1(tried__797)
    if got__1498 is None:
        return Error__1(0, error__1(tried__797))
    if (then := copy__6(s.then)) is not None:
        tried__798 = does__1(y, then)
        got__1499 = value__1(tried__798)
        if got__1499 is None:
            return Error__1(0, error__1(tried__798))
    else:
        tried__799 = ends__3(y.p, t)
        got__1500 = value__5(tried__799)
        if got__1500 is None:
            return Error__1(0, error__6(tried__799))
        if got__1500:
            say__5(y, b'else:')
            say__7(y, b'    %', ended__1(y, t, got))
    return Error__1(1, ())


# core.sk:182
def each__26(s):
    for i in range(s.n):
        yield s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))]


# python.sk:583
def local__3(y, x, changed):
    name = orElse__1(x.called, own__2(y, x.name))
    if x.boxed:
        return filled__2(b'%.v', array__([name]))
    if (changed and (as__(x.home, PyFrame__1) is not y.frame)):
        put__21(y.frame.outer, name)
    return name


# python.sk:101
def noPython__1(at, what, of):
    return error__17(at, b'the Python %', filled__2(what, of))


# vec.sk:18
def all__65(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__39(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__51(v, count):
    while True:
        gives__1501 = max__1(room__39(v), 4)
        break
        break
    room_ = gives__1501
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Keyed__12(), Keyed__12.copy__)
    return ()


# parse.sk:781
def within__1(p, name, gives):
    pushBack__49(p.blocks, Around__1(name, gives))
    tried__553 = under__2(p, True, gives)
    got__1502 = value__20(tried__553)
    if got__1502 is None:
        return Error__18(0, error__28(tried__553))
    body = got__1502
    pop__8(p.blocks)
    return Error__18(1, body)


# tree.sk:344
def asExpr__7(of, at):
    return Expr__1(at, ExprIs__1(15, of.copy__()))


class Literal__1(Thing__):
    __slots__ = ('text',)
    things__ = {}

    def __init__(self, text=None):
        self.text = text

    def copy__(self):
        return Literal__1(self.text)

    def set__(self, x):
        self.text = x.text


# tree.sk:338
def asExpr__8(of, at):
    return Expr__1(at, ExprIs__1(14, of.copy__()))


class SizeOf__1(Thing__):
    __slots__ = ('of',)
    things__ = {'of': 0}

    def __init__(self, of=None):
        self.of = Shape__1() if of is None else of

    def copy__(self):
        return SizeOf__1(self.of.copy__())

    def set__(self, x):
        self.of.set__(x.of)


# tree.sk:314
def asExpr__9(of, at):
    return Expr__1(at, ExprIs__1(10, of.copy__()))


# parse.sk:604
def args__1(p):
    args = Args__1()
    tried__897 = need__1(p, b'(')
    got__1503 = value__17(tried__897)
    if got__1503 is None:
        return Error__30(0, error__25(tried__897))
    got__1503
    while (not takes__2(p, b')')):
        t__1505 = args.of
        tried__898 = argument__1(p)
        got__1504 = value__9(tried__898)
        if got__1504 is None:
            return Error__30(0, error__13(tried__898))
        pushBack__41(t__1505, got__1504)
        if sees__1(p, b'for'):
            if (size__50(args.of) > 1):
                return Error__30(0, error__5(now__1(p), b'what a for gives is in brackets of its own when it %', b'is not all that is given: f(a, (x for x in y))'))
            tried__899 = gathered__1(p, at__69(args.of, 0).copy__())
            got__1506 = value__9(tried__899)
            if got__1506 is None:
                return Error__30(0, error__13(tried__899))
            t__1507 = got__1506
            at__69(args.of, 0).set__(t__1507)
            tried__900 = need__1(p, b')')
            got__1508 = value__17(tried__900)
            if got__1508 is None:
                return Error__30(0, error__25(tried__900))
            got__1508
            return Error__30(1, args)
        if (not sees__1(p, b')')):
            tried__901 = need__1(p, b',')
            got__1509 = value__17(tried__901)
            if got__1509 is None:
                return Error__30(0, error__25(tried__901))
            got__1509
    return Error__30(1, args)


# core.sk:22
def value__34(e):
    u__1510 = e
    got__1511 = None
    if u__1510.tag__ == 1:
        got__1511 = u__1510.v__
        u__1510.set__(Error__30())
    return got__1511


# core.sk:26
def error__40(e):
    u__1512 = e
    got__1513 = (u__1512.v__ if u__1512.tag__ == 0 else None)
    if got__1513 is None:
        return 0
    return got__1513


# parse.sk:629
def argument__1(p):
    if (not sees__1(p, b'fn')):
        return expression__1(p)
    p.inside = (n__ if (n__ := p.inside + 1) <= 4294967295 else over__())
    tried__902 = made__1(p)
    got__1514 = value__9(tried__902)
    if got__1514 is None:
        return Error__9(0, error__13(tried__902))
    made = got__1514
    p.inside = (n__ if 0 <= (n__ := p.inside - 1) else over__())
    return Error__9(1, made.copy__())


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
                tried__888 = through__1(p, body)
                got__1516 = value__32(tried__888)
                if got__1516 is None:
                    return Error__9(0, error__38(tried__888))
                gives__1515 = got__1516
                break
            elif takes__2(p, b'if'):
                tried__889 = tested__1(p, body)
                got__1517 = value__32(tried__889)
                if got__1517 is None:
                    return Error__9(0, error__38(tried__889))
                gives__1515 = got__1517
                break
            else:
                return Error__9(0, error__52(head, b'what a for gives goes on with a for or an if, or ends: % %', b"')' is needed here, not", all__2(said__6(head))))
            break
        head_ = gives__1515
        pushBack__39(all_.heads, head_.copy__())
        if (around := under) is not None:
            pushBack__39(around.steps, head_.copy__())
            around.chains = True
        under = body
    if (last := under) is not None:
        pushBack__39(last.steps, asStep__11(Put__1(item.copy__()), token, token))
    return Error__9(1, asExpr__16(all_, token))


# tree.sk:266
def asExpr__10(of, at):
    return Expr__1(at, ExprIs__1(2, of))


# tree.sk:272
def asExpr__11(of, at):
    return Expr__1(at, ExprIs__1(3, of))


# tree.sk:278
def asExpr__12(of, at):
    return Expr__1(at, ExprIs__1(4, of))


# tree.sk:332
def asExpr__13(of, at):
    return Expr__1(at, ExprIs__1(13, of.copy__()))


# parse.sk:240
def flag__1(p):
    if (not says__1(ahead__1(p, 1), b'.')):
        return Error__3(0, error__10(now__1(p), b'sk is what the flags of the compiler are said by, sk.gc'))
    p.i = (n__ if (n__ := p.i + 2) <= 4294967295 else over__())
    tried__844 = name__1(p)
    got__1518 = value__17(tried__844)
    if got__1518 is None:
        return Error__3(0, error__25(tried__844))
    name = got__1518.text
    put__4(G__.flagsAsked, name, True)
    return Error__3(1, filled__1(b'sk.%', all__2(name)))


# parse.sk:593
def explicit__1(p, types):
    if (not sees__1(p, b'<')):
        return False
    t__1523 = p
    def make__1519():
        tried__895 = need__1(p, b'<')
        got__1520 = value__17(tried__895)
        if got__1520 is None:
            return Error__5(0, error__25(tried__895))
        got__1520
        while True:
            tried__896 = shapes__1(p)
            got__1522 = value__27(tried__896)
            if got__1522 is None:
                return Error__5(0, error__33(tried__896))
            gives__1521 = got__1522
            break
            break
        all_ = gives__1521
        swap__(types, all_, 0)
        return Error__5(1, (((sees__1(p, b'(') or sees__1(p, b':')) or sees__1(p, b'fn')) or sees__1(p, b'new')))
    return tried__1(t__1523, make__1519)


# parse.sk:577
def called__2(p, on, name, types, at):
    while True:
        if sees__1(p, b'('):
            tried__226 = args__1(p)
            got__1525 = value__34(tried__226)
            if got__1525 is None:
                return Error__9(0, error__40(tried__226))
            gives__1524 = got__1525
            break
        else:
            gives__1524 = Args__1()
            break
        break
    args = gives__1524
    return Error__9(1, asExpr__6(Call__1(on=copy__1(on), name=name, types=taken__(types, Vec__46(), 0), args=args), at))


# tree.sk:290
def asExpr__14(of, at):
    return Expr__1(at, ExprIs__1(6, of))


# tree.sk:296
def asExpr__15(of, at):
    return Expr__1(at, ExprIs__1(7, of))


# parse.sk:1154
def condition__1(p, at, chained):
    body = Body__1()
    tried__958 = tested__1(p, body)
    got__1526 = value__32(tried__958)
    if got__1526 is None:
        return Error__28(0, error__38(tried__958))
    head_ = got__1526
    tried__959 = fill__1(p, body, False, False)
    got__1527 = value__1(tried__959)
    if got__1527 is None:
        return Error__28(0, error__1(tried__959))
    other = now__1(p)
    if (not says__1(other, b'else')):
        return Error__28(1, head_.copy__())
    if (chained or (body.chains and hasBody__1(at__79(body.steps, 0)))):
        return Error__28(0, error__5(other, b'an else after headers in a row: of which? Give the if a %', b'block of its own'))
    p.i = (n__ if (n__ := p.i + 1) <= 4294967295 else over__())
    u__1528 = head_.is_
    if (if_ := (u__1528.v__ if u__1528.tag__ == 0 else None)) is not None:
        if_.other = other
        tried__960 = under__2(p, True, True)
        got__1529 = value__20(tried__960)
        if got__1529 is None:
            return Error__28(0, error__28(tried__960))
        if_.otherwise = got__1529
    return Error__28(1, head_.copy__())


# parse.sk:1112
def through__1(p, body):
    at = at__58(p.tokens, (n__ if 0 <= (n__ := p.i - 1) else over__())).v
    names = Vec__9()
    t__1531 = names
    tried__130 = name__1(p)
    got__1530 = value__17(tried__130)
    if got__1530 is None:
        return Error__28(0, error__25(tried__130))
    pushBack__12(t__1531, got__1530)
    while takes__2(p, b','):
        t__1533 = names
        tried__131 = name__1(p)
        got__1532 = value__17(tried__131)
        if got__1532 is None:
            return Error__28(0, error__25(tried__131))
        pushBack__12(t__1533, got__1532)
    tried__132 = need__1(p, b'in')
    got__1534 = value__17(tried__132)
    if got__1534 is None:
        return Error__28(0, error__25(tried__132))
    got__1534
    tried__133 = expression__1(p)
    got__1535 = value__9(tried__133)
    if got__1535 is None:
        return Error__28(0, error__13(tried__133))
    of = got__1535
    high = None
    if takes__2(p, b'..'):
        if (size__22(names) > 1):
            return Error__28(0, error__10(at__58(names, 1).v, b'a range gives one number at a time'))
        tried__134 = expression__1(p)
        got__1536 = value__9(tried__134)
        if got__1536 is None:
            return Error__28(0, error__13(tried__134))
        high = got__1536
    return Error__28(1, asStep__12(For__1(names=taken__(names, Vec__9(), 0), of=of.copy__(), high=copy__1(high), body=body), at, at))


class Error__28(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        if self.tag__ == 1:
            return Error__28(1, self.v__.copy__())
        return Error__28(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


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


# tree.sk:622
def asStep__1(of, at, first):
    return Step__1(at, first, StepIs__1(2, of))


# parse.sk:907
def stepping__1(p):
    steps = Vec__52()
    while ((not (size__24(steps) != 0)) or takes__2(p, b',')):
        first = now__1(p)
        tried__911 = expression__1(p)
        got__1537 = value__9(tried__911)
        if got__1537 is None:
            return Error__31(0, error__13(tried__911))
        of = got__1537
        op = now__1(p)
        if isAssign__1(op):
            p.i = (n__ if (n__ := p.i + 1) <= 4294967295 else over__())
            t__1539 = op.text
            t__1540 = of.copy__()
            tried__912 = expression__1(p)
            got__1538 = value__9(tried__912)
            if got__1538 is None:
                return Error__31(0, error__13(tried__912))
            given = Assign__1(op=t__1539, to=t__1540, value=got__1538)
            pushBack__39(steps, asStep__10(given, op, first))
        else:
            pushBack__39(steps, asStep__9(Say__1(of.copy__()), first, first))
    return Error__31(1, taken__(steps, Vec__52(), 0))


# core.sk:22
def value__35(e):
    u__1541 = e
    got__1542 = None
    if u__1541.tag__ == 1:
        got__1542 = u__1541.v__
        u__1541.set__(Error__31())
    return got__1542


# core.sk:26
def error__41(e):
    u__1543 = e
    got__1544 = (u__1543.v__ if u__1543.tag__ == 0 else None)
    if got__1544 is None:
        return 0
    return got__1544


class Stepping__1(Thing__):
    __slots__ = ('steps', 'body',)
    things__ = {'steps': 0}

    def __init__(self, steps=None, body=None):
        self.steps = Vec__52() if steps is None else steps
        self.body = body

    def copy__(self):
        return Stepping__1(self.steps.copy__(), self.body)

    def set__(self, x):
        self.steps.set__(x.steps)
        self.body = x.body


# tree.sk:628
def asStep__2(of, at, first):
    return Step__1(at, first, StepIs__1(3, of))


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


# tree.sk:634
def asStep__3(of, at, first):
    return Step__1(at, first, StepIs__1(4, of.copy__()))


# parse.sk:1055
def leaving__1(p, at):
    named = ((now__1(p).kind == 1) and (around__1(p, all__2(now__1(p).text)) is not None))
    nameless = (around__1(p, bytesOf__(b'')) is not None)
    i = size__49(p.blocks)
    while (((i > p.others) and (not named)) and (not nameless)):
        i = (n__ if 0 <= (n__ := i - 1) else over__())
        if at__80(p.blocks, i).gives:
            return Error__28(0, error__23(at, b'this block has a name, and its break says it: break %, %', all__2(at__80(p.blocks, i).name), bytesOf__(b'and what it gives')))
    while True:
        if (named or (not nameless)):
            tried__942 = name__1(p)
            got__1546 = value__17(tried__942)
            if got__1546 is None:
                return Error__28(0, error__25(tried__942))
            gives__1545 = got__1546.text
            break
        else:
            gives__1545 = text__2(b'')
            break
        break
    name = gives__1545
    while True:
        if (of := around__1(p, all__2(name))) is not None:
            gives__1547 = of.gives
            break
        else:
            gives__1547 = False
            break
        break
    gives = gives__1547
    if (not gives):
        tried__943 = ends__2(p)
        got__1548 = value__1(tried__943)
        if got__1548 is None:
            return Error__28(0, error__1(tried__943))
        return Error__28(1, asStep__13(Break__1(name, None), at, at))
    if over__1(p):
        return Error__28(0, error__10(at, b'this break gives no value, and its block is one'))
    t__1551 = p
    t__1550 = name
    tried__944 = apart__2(p, at)
    got__1549 = value__9(tried__944)
    if got__1549 is None:
        return Error__28(0, error__13(tried__944))
    return otherwise__1(t__1551, asStep__13(Break__1(t__1550, got__1549), at, at), True)


class Yield__1(Thing__):
    __slots__ = ('value',)
    things__ = {'value': 0}

    def __init__(self, value=None):
        self.value = Expr__1() if value is None else value

    def copy__(self):
        return Yield__1(self.value.copy__())

    def set__(self, x):
        self.value.set__(x.value)


# parse.sk:801
def apart__2(p, at):
    tried__905 = value__22(p)
    got__1552 = value__9(tried__905)
    if got__1552 is None:
        return Error__9(0, error__13(tried__905))
    of = got__1552
    if (last := ending__3(of)) is not None:
        return Error__9(0, error__23(last.word, b'each way of a block may % by itself: there is no value %', all__2(at.text), bytesOf__(b'for it to give')))
    return Error__9(1, of.copy__())


# tree.sk:646
def asStep__4(of, at, first):
    return Step__1(at, first, StepIs__1(6, of.copy__()))


# parse.sk:1091
def otherwise__1(p, of, says):
    if (((not says) or ended__2(p)) or (not takes__2(p, b'else'))):
        tried__801 = end__2(p)
        got__1553 = value__1(tried__801)
        if got__1553 is None:
            return Error__28(0, error__1(tried__801))
        return Error__28(1, of.copy__())
    error = None
    then = ahead__1(p, 1)
    if (((now__1(p).kind == 1) and (not now__1(p).word)) and (says__1(then, b':') or ((then.kind == 1) and (not (then.binds != 0))))):
        tried__802 = name__1(p)
        got__1554 = value__17(tried__802)
        if got__1554 is None:
            return Error__28(0, error__25(tried__802))
        error = got__1554
    tried__803 = under__2(p, True, False)
    got__1555 = value__20(tried__803)
    if got__1555 is None:
        return Error__28(0, error__28(tried__803))
    body = got__1555
    return Error__28(1, asStep__14(Otherwise__1(of=of.copy__(), error=error, body=body), of.first, of.first))


class Return__1(Thing__):
    __slots__ = ('value',)
    things__ = {}

    def __init__(self, value=None):
        self.value = value

    def copy__(self):
        return Return__1(copy__1(self.value))

    def set__(self, x):
        self.value = x.value


# tree.sk:652
def asStep__5(of, at, first):
    return Step__1(at, first, StepIs__1(7, of.copy__()))


class Tail__1(Thing__):
    __slots__ = ('value',)
    things__ = {'value': 0}

    def __init__(self, value=None):
        self.value = Expr__1() if value is None else value

    def copy__(self):
        return Tail__1(self.value.copy__())

    def set__(self, x):
        self.value.set__(x.value)


# tree.sk:658
def asStep__6(of, at, first):
    return Step__1(at, first, StepIs__1(8, of.copy__()))


class Throw__1(Thing__):
    __slots__ = ('value',)
    things__ = {'value': 0}

    def __init__(self, value=None):
        self.value = Expr__1() if value is None else value

    def copy__(self):
        return Throw__1(self.value.copy__())

    def set__(self, x):
        self.value.set__(x.value)


# tree.sk:664
def asStep__7(of, at, first):
    return Step__1(at, first, StepIs__1(9, of.copy__()))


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


# tree.sk:670
def asStep__8(of, at, first):
    return Step__1(at, first, StepIs__1(10, of))


# parse.sk:1023
def names__1(p, left, at):
    all_ = Vec__56()
    pushBack__41(all_, left.copy__())
    while takes__2(p, b','):
        t__1557 = all_
        tried__939 = expression__1(p)
        got__1556 = value__9(tried__939)
        if got__1556 is None:
            return Error__28(0, error__13(tried__939))
        pushBack__41(t__1557, got__1556)
    names = Vec__9()
    for e in each__34(all_):
        u__1558 = e.is_
        if (not ((u__1558.v__ if u__1558.tag__ == 13 else None) is not None)):
            return Error__28(0, error__10(e.at, b'a value of several is given to names'))
        pushBack__12(names, e.at)
    tried__940 = need__1(p, b'=')
    got__1559 = value__17(tried__940)
    if got__1559 is None:
        return Error__28(0, error__25(tried__940))
    got__1559
    t__1562 = p
    t__1561 = taken__(names, Vec__9(), 0)
    tried__941 = value__22(p)
    got__1560 = value__9(tried__941)
    if got__1560 is None:
        return Error__28(0, error__13(tried__941))
    return otherwise__1(t__1562, asStep__15(Names__1(names=t__1561, value=got__1560), at, at), True)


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


# tree.sk:688
def asStep__9(of, at, first):
    return Step__1(at, first, StepIs__1(13, of.copy__()))


# tree.sk:682
def asStep__10(of, at, first):
    return Step__1(at, first, StepIs__1(12, of))


# vec.sk:26
def room__40(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__52(v, count):
    while True:
        gives__1563 = max__1(room__40(v), 4)
        break
        break
    room_ = gives__1563
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Step__1(), Step__1.copy__)
    return ()


# vec.sk:18
def all__66(v):
    return part__(array__(v.items.a), 0, v.count)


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


# vec.sk:26
def room__41(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__53(v, count):
    while True:
        gives__1564 = max__1(room__41(v), 4)
        break
        break
    room_ = gives__1564
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Part__1(), Part__1.copy__)
    return ()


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


# vec.sk:26
def room__42(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__54(v, count):
    while True:
        gives__1565 = max__1(room__42(v), 4)
        break
        break
    room_ = gives__1565
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Expr__1(), Expr__1.copy__)
    return ()


# check.sk:904
def truth__1(v):
    tried__259 = some__1(v)
    got__1566 = value__13(tried__259)
    if got__1566 is None:
        return Error__12(0, error__16(tried__259))
    got__1566
    if (v.t is boolean__1()):
        return Error__12(1, v)
    if ((v.t.kind == 0) or (v.t.kind == 8)):
        made = with__1(asValue__1(kTruth__1(), boolean__1(), v.at), v)
        if (n := copy__2(v.known)) is not None:
            made.known = num__3((not isZero__1(n.copy__())))
        return Error__12(1, made)
    return Error__12(0, error__17(v.at, b'a condition is a bool, a number or what may be none, not %', article__2(v.t)))


# typed.sk:230
def kLogic__1(op):
    return Kind__1(26, op)


# source.sk:244
def bindsOf__1(op):
    got__1567 = get__12(G__.known, op)
    if got__1567 is None:
        return 0
    return got__1567


# check.sk:2076
def comparison__1(k, op, a, b, at):
    if (isNumeric__1(a.t) and isNumeric__1(b.t)):
        tried__324 = peers__1(k, a, b, at)
        got__1568 = value__36(tried__324)
        if got__1568 is None:
            return Error__12(0, error__42(tried__324))
        two = got__1568
        if (x := copy__2(two.a.known)) is not None:
            if (y := copy__2(two.b.known)) is not None:
                return Error__12(1, constant__1(num__3(isRight__1(op, x.copy__(), y.copy__())), boolean__1(), at))
        made = asValue__1(kCompare__1(op), boolean__1(), at)
        t__1570 = made
        tried__325 = concrete__1(k, two.a)
        got__1569 = value__13(tried__325)
        if got__1569 is None:
            return Error__12(0, error__16(tried__325))
        t__1572 = with__1(t__1570, got__1569)
        tried__326 = concrete__1(k, two.b)
        got__1571 = value__13(tried__326)
        if got__1571 is None:
            return Error__12(0, error__16(tried__326))
        return Error__12(1, with__1(t__1572, got__1571))
    if (is__2(op, b'==') or is__2(op, b'!=')):
        s = there__1(a.t)
        t = there__1(b.t)
        nulls = (((((s.kind == 15) or (t.kind == 15)) and (s is not t)) and ((a.t.kind == 8) or (a.t.kind == 15))) and ((b.t.kind == 8) or (b.t.kind == 15)))
        pointers = (((s.kind == 7) and (t.kind == 7)) and (to__1(s) is to__1(t)))
        if (((pointers or nulls) or ((s is t) and isFnOfC__1(s))) or ((a.t is boolean__1()) and (b.t is boolean__1()))):
            return Error__12(1, with__1(with__1(asValue__1(kCompare__1(op), boolean__1(), at), a), b))
    return Error__12(0, error__18(at, b'no % of % and %', array__([op, article__2(a.t), article__2(b.t)])))


# typed.sk:240
def kBinary__1(op):
    return Kind__1(28, op)


# check.sk:1943
def numeric__1(v, at):
    tried__313 = some__1(v)
    got__1573 = value__13(tried__313)
    if got__1573 is None:
        return Error__12(0, error__16(tried__313))
    got__1573
    if (not isNumeric__1(v.t)):
        return Error__12(0, error__17(at, b'this is of numbers, not of %', article__2(v.t)))
    return Error__12(1, v)


# check.sk:2057
def shift__1(k, op, a, b, at):
    if (x := copy__2(a.known)) is not None:
        if (y := copy__2(b.known)) is not None:
            t__1575 = at
            t__1576 = a.t
            tried__322 = folded__1(op, x.copy__(), y.copy__(), at, typeKnown__1(a.t))
            got__1574 = value__37(tried__322)
            if got__1574 is None:
                return Error__12(0, error__43(tried__322))
            return worked__1(t__1575, t__1576, got__1574)
    if isNumber__1(a):
        return Error__12(0, error__10(a.at, b'which type is shifted? Say it, u32(...)'))
    if (y := copy__2(b.known)) is not None:
        if (y.below or (y.size >= a.t.count)):
            return Error__12(0, error__18(at, b'a shift by % of a %', array__([said__4(y.copy__()), said__5(a.t)])))
    t__1578 = with__1(asValue__1(kBinary__1(op), a.t, at), a)
    tried__323 = concrete__1(k, b)
    got__1577 = value__13(tried__323)
    if got__1577 is None:
        return Error__12(0, error__16(tried__323))
    return Error__12(1, with__1(t__1578, got__1577))


# check.sk:1975
def peers__1(k, a, b, at):
    tried__314 = numeric__1(a, at)
    got__1579 = value__13(tried__314)
    if got__1579 is None:
        return Error__32(0, error__16(tried__314))
    got__1579
    tried__315 = numeric__1(b, at)
    got__1580 = value__13(tried__315)
    if got__1580 is None:
        return Error__32(0, error__16(tried__315))
    got__1580
    s = a.t
    t = b.t
    if (s is t):
        return Error__32(1, Pair__1(a, b))
    t__1581 = isNumber__1(a)
    if t__1581:
        tried__316 = suits__1(a, t)
        got__1582 = value__5(tried__316)
        if got__1582 is None:
            return Error__32(0, error__6(tried__316))
        t__1581 = (not got__1582)
    if t__1581:
        t__1584 = a.at
        tried__317 = misfit__1(k, a, t)
        got__1583 = value__3(tried__317)
        if got__1583 is None:
            return Error__32(0, error__3(tried__317))
        return Error__32(0, error__17(t__1584, b'%, which it is with here', got__1583))
    t__1585 = isNumber__1(b)
    if t__1585:
        tried__318 = suits__1(b, s)
        got__1586 = value__5(tried__318)
        if got__1586 is None:
            return Error__32(0, error__6(tried__318))
        t__1585 = (not got__1586)
    if t__1585:
        t__1588 = b.at
        tried__319 = misfit__1(k, b, s)
        got__1587 = value__3(tried__319)
        if got__1587 is None:
            return Error__32(0, error__3(tried__319))
        return Error__32(0, error__17(t__1588, b'%, which it is with here', got__1587))
    to_ = (t if (isNumber__1(a) or ((not isNumber__1(b)) and widens__1(s, t))) else s)
    if ((not isNumber__1(a)) and (not isNumber__1(b))):
        if ((not widens__1(s, to_)) or (not widens__1(t, to_))):
            return Error__32(0, error__20(at, array__([b'a % and a %: neither has every value of the other. Say ', b'which it is, %(...)']), array__([said__5(s), said__5(t), said__5(s)])))
    tried__320 = given__1(k, a, to_, a.at)
    got__1589 = value__13(tried__320)
    if got__1589 is None:
        return Error__32(0, error__16(tried__320))
    t__1591 = got__1589
    tried__321 = given__1(k, b, to_, b.at)
    got__1590 = value__13(tried__321)
    if got__1590 is None:
        return Error__32(0, error__16(tried__321))
    return Error__32(1, Pair__1(t__1591, got__1590))


# core.sk:22
def value__36(e):
    u__1592 = e
    got__1593 = None
    if u__1592.tag__ == 1:
        got__1593 = u__1592.v__
        u__1592.set__(Error__32())
    return got__1593


# core.sk:26
def error__42(e):
    u__1594 = e
    got__1595 = (u__1594.v__ if u__1594.tag__ == 0 else None)
    if got__1595 is None:
        return 0
    return got__1595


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


# check.sk:2010
def typeKnown__1(t):
    if (t.kind == 14):
        return None
    return t


# numbers.sk:106
def folded__1(op, a, b, at, t):
    tried__840 = foldedIn__1(op, a.copy__(), b.copy__(), at, t)
    got__1596 = value__47(tried__840)
    if got__1596 is None:
        return Error__33(0, error__53(tried__840))
    got_ = got__1596[0]
    got__1597 = copy__2(got_)
    if got__1597 is None:
        return Error__33(0, error__10(at, b'a number too large for the compiler'))
    return Error__33(1, got__1597)


# core.sk:22
def value__37(e):
    u__1598 = e
    got__1599 = None
    if u__1598.tag__ == 1:
        got__1599 = u__1598.v__
        u__1598.set__(Error__33())
    return got__1599


# core.sk:26
def error__43(e):
    u__1600 = e
    got__1601 = (u__1600.v__ if u__1600.tag__ == 0 else None)
    if got__1601 is None:
        return 0
    return got__1601


# check.sk:1962
def worked__1(at, t, n):
    if ((t.kind == 0) and (not holds__1(t, n.copy__()))):
        return Error__12(0, error__18(at, b'% is no %', array__([said__4(n.copy__()), said__5(t)])))
    return Error__12(1, constant__1(n.copy__(), t, at))


# numbers.sk:12
def isZero__1(n):
    return (n.size == 0)


# check.sk:1954
def settled__1(k, v):
    if (isNumber__1(v) and (not (v.known is not None))):
        return concrete__1(k, v)
    return Error__12(1, v)


# check.sk:1642
def behind__2(v, at):
    if (v.t.kind == 8):
        return Error__12(0, error__17(at, b'this is a %, which may be none: if x = ..., or an else', said__5(v.t)))
    if (v.t.kind != 7):
        return Error__12(0, error__17(at, b'a * is of a pointer, not of a %', said__5(v.t)))
    made = holding__1(with__1(asValue__1(kDeref__1(), to__1(v.t), at), v), v.holds)
    made.place = True
    made.changes = v.t.changes
    return Error__12(1, made)


# check.sk:1680
def variantOrAddress__1(k, field, fieldAt, at):
    tried__297 = value__12(k, field.of)
    got__1602 = value__13(tried__297)
    if got__1602 is None:
        return Error__12(0, error__16(tried__297))
    tried__298 = some__1(got__1602)
    got__1603 = value__13(tried__298)
    if got__1603 is None:
        return Error__12(0, error__16(tried__298))
    of = got__1603
    if ((of.t.kind == 6) or ((of.t.kind == 7) and (to__1(of.t).kind == 6))):
        while True:
            if (of.t.kind == 7):
                tried__299 = behind__2(of, at)
                got__1605 = value__13(tried__299)
                if got__1605 is None:
                    return Error__12(0, error__16(tried__299))
                gives__1604 = got__1605
                break
            else:
                gives__1604 = of
                break
            break
        v = gives__1604
        if (not v.place):
            return Error__12(0, error__10(at, b'this is nowhere: name it, and then say where it is'))
        tried__300 = fieldsOf__1(k.p, v.t)
        got__1606 = value__24(tried__300)
        if got__1606 is None:
            return Error__12(0, error__30(tried__300))
        fields = got__1606
        got__1607 = which__18(fields, field.name)
        if got__1607 is None:
            return Error__12(0, error__18(fieldAt, b'a % has no %', array__([said__5(v.t), field.name])))
        i = got__1607
        if (x := v.root) is not None:
            x.changed = True
            x.shared = True
        while True:
            if (root := v.root) is not None:
                gives__1608 = both__1(v.holds, holding__2(0, root))
                break
            else:
                gives__1608 = v.holds
                break
            break
        holds = gives__1608
        t__1609 = v.changes
        if t__1609:
            tried__301 = isClosed__1(k.p, v.t, at)
            got__1610 = value__5(tried__301)
            if got__1610 is None:
                return Error__12(0, error__6(tried__301))
            t__1609 = (not got__1610)
        changes = t__1609
        to_ = maybe__1(pointer__1(at__26(fields.types, i).v, changes))
        return Error__12(1, holding__1(with__1(asValue__1(kVariantAt__1(i), to_, at), v), holds))
    tried__302 = fieldOf__1(k, of, field.name, fieldAt)
    got__1611 = value__13(tried__302)
    if got__1611 is None:
        return Error__12(0, error__16(tried__302))
    tried__303 = some__1(got__1611)
    got__1612 = value__13(tried__303)
    if got__1612 is None:
        return Error__12(0, error__16(tried__303))
    return address__1(got__1612, at)


# check.sk:1658
def address__1(v, at):
    if (not v.place):
        return Error__12(0, error__10(at, b'this is nowhere: name it, and then say where it is'))
    u__1613 = v.is_
    if (bits := (u__1613.v__ if u__1613.tag__ == 36 else None)) is not None:
        return Error__12(0, error__17(at, b'% is some bits: no pointer is to them', bits))
    made = with__1(asValue__1(kAddress__1(), pointer__1(v.t, v.changes), at), v)
    if (x := v.root) is not None:
        x.changed = True
        x.shared = True
    while True:
        if (root := v.root) is not None:
            gives__1614 = both__1(v.holds, holding__2(0, root))
            break
        else:
            gives__1614 = v.holds
            break
        break
    made.holds = gives__1614
    return Error__12(1, made)


# typed.sk:225
def kNot__1():
    return Kind__1(25, ())


# numbers.sk:11
def num__3(is_):
    return Num__1(False, (1 if is_ else 0))


# check.sk:1017
def isNumber__1(v):
    return (v.t.kind == 14)


# numbers.sk:75
def minus__1(n):
    return signed__1((not n.below), n.size)


# numbers.sk:96
def wrapped__1(t, n):
    bits = (bitsOf__1(n.copy__()) & (18446744073709551615 >> by__((n__ if 0 <= (n__ := 64 - t.count) else over__()), 64)))
    if ((not isSigned__1(t)) or ((bits >> by__((n__ if 0 <= (n__ := t.count - 1) else over__()), 64)) == 0)):
        return num__5(bits)
    return ofBits__1(True, (bits | ((18446744073709551614 << by__((n__ if 0 <= (n__ := t.count - 1) else over__()), 64)) & 18446744073709551615)))


# typed.sk:250
def kFlip__1():
    return Kind__1(30, ())


# vec.sk:109
def at__67(v, i):
    return (s__1615 := all__78(v)).a[s__1615.o + (n__ if (n__ := i) < s__1615.n else outside__(n__, s__1615.n))]


# check.sk:1363
def concrete__1(k, v):
    if isNumber__1(v):
        return given__1(k, v, int__1(2), v.at)
    if (item := iterated__1(v.t)) is not None:
        if (item.kind == 14):
            return given__1(k, v, iterOf__1(int__1(2)), v.at)
    u__1616 = v.is_
    if (of := (u__1616.v__ if u__1616.tag__ == 13 else None)) is not None:
        return unplaced__1(k, v, of)
    if (((v.t.kind == 15) or (v.t.kind == 16)) or (v.t.kind == 17)):
        return Error__12(0, error__10(v.at, b'which type is this of? Name it, x: T = ..., before it is given'))
    return Error__12(1, v)


# typed.sk:330
def kTuple__1():
    return Kind__1(46, ())


# vec.sk:18
def all__67(v):
    return part__(array__(v.items.a), 0, v.count)


# program.sk:203
def heldBy__1(all_):
    got = None
    for v in each__35(all_):
        if (v.holds is not None):
            got = both__1(got, v.holds)
    return got


# vec.sk:98
def append__14(v, items):
    count = (n__ if (n__ := v.count + items.n) <= 4294967295 else over__())
    if (count > room__44(v)):
        grow__56(v, count)
    copy__(part__(array__(v.items.a), v.count, items.n), items)
    v.count = count
    return ()


# typed.sk:325
def kList__1():
    return Kind__1(45, ())


# vec.sk:86
def pop__7(v):
    if (not (v.count != 0)):
        return None
    v.count = (n__ if 0 <= (n__ := v.count - 1) else over__())
    return (s__1617 := array__(v.items.a)).a[s__1617.o + (n__ if (n__ := v.count) < s__1617.n else outside__(n__, s__1617.n))]


# typed.sk:175
def kClosure__1(of):
    return Kind__1(15, of)


# check.sk:1729
def fieldOf__1(k, of, name, at):
    tried__304 = some__1(of)
    got__1618 = value__13(tried__304)
    if got__1618 is None:
        return Error__12(0, error__16(tried__304))
    got__1618
    while True:
        if ((of.t.kind == 7) or (of.t.kind == 8)):
            tried__305 = behind__2(of, at)
            got__1620 = value__13(tried__305)
            if got__1620 is None:
                return Error__12(0, error__16(tried__305))
            gives__1619 = got__1620
            break
        else:
            gives__1619 = of
            break
        break
    v = gives__1619
    t = v.t
    if (is__2(name, b'count') and (t.kind == 9)):
        return Error__12(1, with__1(asValue__1(kCount__1(), int__1(6), at), v))
    if (is__2(name, b'count') and (t.kind == 10)):
        return Error__12(1, constant__1(num__2(t.count), int__1(6), at))
    if (is__2(name, b'items') and ((t.kind == 9) or ((t.kind == 10) and v.place))):
        return items__1(v, at)
    if (t.kind == 6):
        tried__306 = fieldsOf__1(k.p, t)
        got__1621 = value__24(tried__306)
        if got__1621 is None:
            return Error__12(0, error__30(tried__306))
        fields = got__1621
        got__1622 = which__18(fields, name)
        if got__1622 is None:
            return Error__12(0, error__18(at, b'a % has no %', array__([said__5(t), name])))
        i = got__1622
        to_ = at__26(fields.types, i).v
        t__1623 = (not v.place)
        if t__1623:
            tried__307 = isOwner__1(k.p, t)
            got__1624 = value__5(tried__307)
            if got__1624 is None:
                return Error__12(0, error__6(tried__307))
            t__1623 = got__1624
        if t__1623:
            return Error__12(0, error__17(at, b'a % is named before it is looked into: it is to be destroyed', said__5(t)))
        tried__308 = isOwner__1(k.p, to_)
        got__1625 = value__5(tried__308)
        if got__1625 is None:
            return Error__12(0, error__6(tried__308))
        if got__1625:
            return Error__12(0, error__20(at, array__([b'a % is not copied: say where it is, &x.%, or take it ', b'from there, take(&x.%)']), array__([said__5(to_), name, name])))
        got = with__1(asValue__1(kVariant__1(i), maybe__1(to_), at), v)
        got.holds = v.holds
        return Error__12(1, got)
    while True:
        if (t.kind == 5):
            tried__309 = fieldsOf__1(k.p, t)
            got__1627 = value__24(tried__309)
            if got__1627 is None:
                return Error__12(0, error__30(tried__309))
            gives__1626 = got__1627
            break
        else:
            gives__1626 = Fields__1()
            break
        break
    fields = gives__1626
    got__1628 = get__10(fields, name)
    if got__1628 is None:
        return Error__12(0, error__18(at, b'a % has no %', array__([said__5(t), name])))
    to_ = got__1628
    t__1629 = (not v.place)
    if t__1629:
        tried__310 = isOwner__1(k.p, t)
        got__1630 = value__5(tried__310)
        if got__1630 is None:
            return Error__12(0, error__6(tried__310))
        t__1629 = got__1630
    if t__1629:
        return Error__12(0, error__17(at, b'a % is named before it is looked into: it is to be destroyed', said__5(t)))
    while True:
        if (layout := layout__1(k.p, t)) is not None:
            gives__1631 = hasBits__1(layout, name)
            break
        else:
            gives__1631 = False
            break
        break
    isBits = gives__1631
    while True:
        if isBits:
            gives__1632 = asValue__1(kBits__1(name), to_, at)
            break
        else:
            gives__1632 = asValue__1(kField__1(name), to_, at)
            break
        break
    got = gives__1632
    pushBack__43(got.of, v)
    got.place = v.place
    got.root = v.root
    got.holds = v.holds
    t__1633 = v.changes
    if t__1633:
        tried__311 = isClosed__1(k.p, t, at)
        got__1634 = value__5(tried__311)
        if got__1634 is None:
            return Error__12(0, error__6(tried__311))
        t__1633 = (not got__1634)
    got.changes = t__1633
    if (((to_.kind == 10) and (not (to_.count != 0))) and v.place):
        return items__1(got, at)
    return Error__12(1, got)


# typed.sk:285
def kIndex__1():
    return Kind__1(37, ())


# calls.sk:626
def chosen__1(k, name, at, args, on, types):
    fns = orElse__4(get__3(k.p.functions, name), Fns__1())
    tried__141 = choice__2(k, name, at, fns, args, on, types)
    got__1635 = value__48(tried__141)
    if got__1635 is None:
        return Error__12(0, error__54(tried__141))
    one_ = got__1635
    f = one_.f
    tried__142 = sure__1(k, f, one_.letters, all__67(one_.values), at)
    got__1636 = value__1(tried__142)
    if got__1636 is None:
        return Error__12(0, error__1(tried__142))
    instance = instance__1(k.p, f, one_.letters, at)
    tried__143 = sound__1(k.p, instance.result, at)
    got__1637 = value__1(tried__143)
    if got__1637 is None:
        return Error__12(0, error__1(tried__143))
    if is__2(name, b'construct'):
        first = at__70(one_.values, 0).v
        while True:
            u__1639 = first.is_
            if ((u__1639.v__ if u__1639.tag__ == 39 else None) is not None):
                gives__1638 = at__70(first.of, 0).v
                break
            else:
                gives__1638 = derefed__1(first, at)
                break
            break
        to_ = gives__1638
        tried__144 = heldIn__1(k, rest__7(all__67(one_.values), 1))
        got__1640 = value__49(tried__144)
        if got__1640 is None:
            return Error__12(0, error__55(tried__144))
        held = got__1640[0]
        tried__145 = put__20(k, to_, holding__1(asValue__1(kGot__1(), nothing__1(), at), held), at)
        got__1641 = value__1(tried__145)
        if got__1641 is None:
            return Error__12(0, error__1(tried__145))
    made = asValue__1(kCall__1(instance), instance.result, at)
    append__14(made.of, all__67(one_.values))
    made.throws_ = f.throws_
    tried__146 = heldIn__1(k, all__67(one_.values))
    got__1642 = value__49(tried__146)
    if got__1642 is None:
        return Error__12(0, error__55(tried__146))
    made.holds = got__1642[0]
    return Error__12(1, made)


# calls.sk:419
def through__2(k, v, e, at):
    if (v.t.kind == 8):
        return Error__12(0, error__18(at, b'% may be none: if f = %, or an else', array__([e.name, e.name])))
    if (v.t.kind != 12):
        return Error__12(0, error__17(at, b'a % is not called', said__5(v.t)))
    if (v.t.count != 0):
        return Error__12(0, error__19(at, array__([b"% takes any arguments: only a function of C's by its name is ", b'called so']), e.name))
    takes_ = takes__3(v.t)
    count = size__50(e.args.of)
    if (takes_.n != count):
        return Error__12(0, error__18(at, b'% takes %, not %', array__([e.name, said__4(num__2(takes_.n)), said__4(num__2(count))])))
    made = with__1(asValue__1(kThrough__1(e.name), to__1(v.t), at), v)
    for i in range(count):
        arg = at__69(e.args.of, i)
        t__1646 = made.of
        t__1644 = k
        tried__127 = value__12(k, arg)
        got__1643 = value__13(tried__127)
        if got__1643 is None:
            return Error__12(0, error__16(tried__127))
        tried__128 = given__2(t__1644, got__1643, takes_.a[takes_.o + (n__ if (n__ := i) < takes_.n else outside__(n__, takes_.n))], arg.at, False)
        got__1645 = value__13(tried__128)
        if got__1645 is None:
            return Error__12(0, error__16(tried__128))
        pushBack__43(t__1646, got__1645)
    tried__129 = heldIn__1(k, all__67(made.of))
    got__1647 = value__49(tried__129)
    if got__1647 is None:
        return Error__12(0, error__55(tried__129))
    made.holds = got__1647[0]
    made.throws_ = v.t.throws_
    return Error__12(1, made)


# calls.sk:391
def callIn__1(k, e, at):
    name = e.name
    if (size__36(e.types) != 0):
        return Error__12(0, error__10(at, b"what is C's is of no types"))
    tried__122 = find__17(k.p.names, name, 0, 4, at)
    got__1648 = value__39(tried__122)
    if got__1648 is None:
        return Error__12(0, error__45(tried__122))
    if (got__1648[0] is not None):
        tried__123 = ofC__2(k, name, at)
        got__1649 = value__13(tried__123)
        if got__1649 is None:
            return Error__12(0, error__16(tried__123))
        v = got__1649
        u__1650 = v.is_
        if (not ((u__1650.v__ if u__1650.tag__ == 6 else None) is not None)):
            return through__2(k, v, e, at)
        args = Vec__34()
        for i in range(size__50(e.args.of)):
            t__1653 = args
            tried__124 = value__12(k, at__69(e.args.of, i))
            got__1651 = value__13(tried__124)
            if got__1651 is None:
                return Error__12(0, error__16(tried__124))
            tried__125 = some__1(got__1651)
            got__1652 = value__13(tried__125)
            if got__1652 is None:
                return Error__12(0, error__16(tried__125))
            pushBack__43(t__1653, got__1652)
        return callOfC__1(k, name, all__67(args), at)
    tried__126 = saidIn__1(k, e, at)
    got__1654 = value__7(tried__126)
    if got__1654 is None:
        return Error__12(0, error__8(tried__126))
    t = got__1654
    if (t.kind != 5):
        return Error__12(0, error__17(at, b'no % is made so', said__5(t)))
    return madeOf__1(k, t.name, t, e.args, at, False)


# check.sk:1106
def nameOf__1(k, name, at):
    if begins__2(all__2(name), b'c.'):
        return ofC__2(k, name, at)
    if begins__2(all__2(name), b'sk.'):
        return Error__12(1, constant__1(num__3(isRaised__1(rest__2(all__2(name), 3))), boolean__1(), at))
    if (x := find__13(k, name)) is not None:
        x.read = True
        for i in range(1, size__53(k.frames)):
            if (here_ := at__59(k.frames, i).v.here) is not None:
                if (x.depth <= here_.depth):
                    at__59(k.frames, i).v.near = True
                    tried__267 = isFunctional__1(k.p, x.t)
                    got__1655 = value__5(tried__267)
                    if got__1655 is None:
                        return Error__12(0, error__6(tried__267))
                    if got__1655:
                        add__14(here_.holds, holding__2(1, x))
        v = holding__1(asValue__1(kLocal__1(x), x.t, at), holding__2(1, x))
        v.place = True
        v.changes = (not x.fixed)
        v.root = x
        return Error__12(1, v)
    if (g := get__6(k.p.globals_, name)) is not None:
        tried__268 = knownGlobal__1(k.p, g)
        got__1656 = value__7(tried__268)
        if got__1656 is None:
            return Error__12(0, error__8(tried__268))
        t = got__1656
        if (value := g.value) is not None:
            if g.fixed:
                if (n := copy__2(value.known)) is not None:
                    return Error__12(1, constant__1(n.copy__(), t, at))
        v = asValue__1(kGlobal__1(g), t, at)
        v.place = True
        v.changes = (not g.fixed)
        return Error__12(1, v)
    if has__7(k.p.functions, name):
        return Error__12(1, asValue__1(kNamed__1(name), named__1(17, name), at))
    return Error__12(0, error__17(at, b'nothing is named %', name))


# calls.sk:969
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


# calls.sk:1155
def casting__1(k, e, t, at):
    if (t is nothing__1()):
        if ((size__50(e.args.of) != 0) or (size__36(e.types) != 0)):
            return Error__12(0, error__10(at, b'Unit() takes nothing'))
        return Error__12(1, asValue__1(kUnit__1(), nothing__1(), at))
    if (((size__50(e.args.of) != 1) or (size__36(e.types) != 0)) or ((t.kind != 0) and (t.kind != 2))):
        return Error__12(0, error__17(at, b'no % is made so', said__5(t)))
    tried__198 = value__12(k, at__69(e.args.of, 0))
    got__1657 = value__13(tried__198)
    if got__1657 is None:
        return Error__12(0, error__16(tried__198))
    tried__199 = some__1(got__1657)
    got__1658 = value__13(tried__199)
    if got__1658 is None:
        return Error__12(0, error__16(tried__199))
    v = got__1658
    if (t is boolean__1()):
        return truth__1(v)
    if (v.t is boolean__1()):
        return Error__12(1, with__1(asValue__1(kWrap__1(), t, at), v))
    tried__200 = numeric__1(v, at)
    got__1659 = value__13(tried__200)
    if got__1659 is None:
        return Error__12(0, error__16(tried__200))
    got__1659
    if isNumber__1(v):
        return given__1(k, v, t, at)
    if (n := copy__2(v.known)) is not None:
        return worked__1(at, t, n.copy__())
    if widens__1(v.t, t):
        return Error__12(1, with__1(asValue__1(kWiden__1(), t, at), v))
    return Error__12(1, with__1(asValue__1(kTo__1(), t, at), v))


# calls.sk:214
def madeOf__1(k, name, said_, args, at, heap):
    record = record__1(k.p, name)
    kind_ = (6 if record.isUnion else 5)
    plain_ = compound__1(kind_, name, array__([]))
    tried__111 = isClosed__1(k.p, plain_, at)
    got__1660 = value__5(tried__111)
    if got__1660 is None:
        return Error__12(0, error__6(tried__111))
    closed = got__1660
    tried__112 = makersOf__1(k.p, name)
    got__1661 = value__50(tried__112)
    if got__1661 is None:
        return Error__12(0, error__56(tried__112))
    makers = got__1661
    fns = Fns__1()
    for f in each__8(makers.of):
        if ((not f.fields) or (not closed)):
            pushBack__8(fns.of, f)
    given_ = Vec__34()
    pushBack__43(given_, asValue__1(kMade__1(said_), pointer__1(orElse__5(said_, plain_), True), at))
    for i in range(size__50(args.of)):
        t__1664 = given_
        tried__113 = value__12(k, at__67(args.of, i))
        got__1662 = value__13(tried__113)
        if got__1662 is None:
            return Error__12(0, error__16(tried__113))
        tried__114 = some__1(got__1662)
        got__1663 = value__13(tried__114)
        if got__1663 is None:
            return Error__12(0, error__16(tried__114))
        pushBack__43(t__1664, got__1663)
    count = size__50(args.of)
    if (not (size__16(fns.of) != 0)):
        return Error__12(0, error__18(at, b'%(...) is of a construct(x: *mut %, ...), and there is none', array__([name, name])))
    first = at__81(fns.of, 0).v
    alone = ((size__16(fns.of) == 1) and first.fields)
    if (alone and (count != (n__ if 0 <= (n__ := size__12(first.params) - 1) else over__()))):
        return Error__12(0, error__18(at, b'% has % fields, not %', array__([name, said__4(num__2((n__ if 0 <= (n__ := size__12(first.params) - 1) else over__()))), said__4(num__2(count))])))
    values = Vec__34()
    letters = Letters__1()
    f = first
    of = None
    if (alone and ((said_ is not None) or (not (size__5(first.letters) != 0)))):
        t = orElse__5(said_, plain_)
        of = t
        tried__115 = fieldsOf__1(k.p, t)
        got__1665 = value__24(tried__115)
        if got__1665 is None:
            return Error__12(0, error__30(tried__115))
        fields = got__1665
        for i in range(count):
            v = at__70(given_, (n__ if (n__ := i + 1) <= 4294967295 else over__())).v
            t__1667 = values
            tried__116 = given__1(k, v, at__26(fields.types, i).v, v.at)
            got__1666 = value__13(tried__116)
            if got__1666 is None:
                return Error__12(0, error__16(tried__116))
            pushBack__43(t__1667, got__1666)
    else:
        tried__117 = choice__2(k, name, at, fns, all__67(given_), None, array__([]))
        got__1668 = value__48(tried__117)
        if got__1668 is None:
            return Error__12(0, error__54(tried__117))
        one_ = got__1668
        f = one_.f
        letters = one_.letters
        append__14(values, rest__7(all__67(one_.values), 1))
    made = orElse__5(said_, orElse__5(of, replaced__1(to__1(at__5(f.params, 0).v), letters)))
    for v in each__18(values):
        tried__118 = ended__3(k, made, v, v.at)
        got__1669 = value__1(tried__118)
        if got__1669 is None:
            return Error__12(0, error__1(tried__118))
    if (not heap):
        tried__119 = sound__1(k.p, made, at)
        got__1670 = value__1(tried__119)
        if got__1670 is None:
            return Error__12(0, error__1(tried__119))
    if f.fields:
        got = holding__1(asValue__1(kMake__1(), made, at), heldBy__1(all__67(values)))
        append__14(got.of, all__67(values))
        return Error__12(1, got)
    got = asValue__1(kConstruct__1(instance__1(k.p, f, letters, at)), made, at)
    append__14(got.of, all__67(values))
    got.throws_ = f.throws_
    tried__120 = heldIn__1(k, all__67(values))
    got__1671 = value__49(tried__120)
    if got__1671 is None:
        return Error__12(0, error__55(tried__120))
    got.holds = got__1671[0]
    return Error__12(1, got)


# calls.sk:383
def saidIn__1(k, e, at):
    args = Vec__46()
    append__16(args, all__79(e.types))
    shape = asShape__7(Named__1(name=e.name, args=taken__(args, Vec__46(), 0)), at)
    return typeOf__3(k.p, shape, k.letters)


# vec.sk:109
def at__68(v, i):
    return (s__1672 := all__79(v)).a[s__1672.o + (n__ if (n__ := i) < s__1672.n else outside__(n__, s__1672.n))]


# vec.sk:110
def at__69(v, i):
    return (s__1673 := all__80(v)).a[s__1673.o + (n__ if (n__ := i) < s__1673.n else outside__(n__, s__1673.n))]


# vec.sk:110
def at__70(v, i):
    return item__(all__67(v), i)


# typed.sk:275
def kTakeVariant__1(tag):
    return Kind__1(35, tag)


# typed.sk:165
def kUntyped__1(of):
    return Kind__1(13, of)


# program.sk:1220
def isOpaque__1(p, t):
    if (layout := layout__1(p, t)) is not None:
        return layout.opaque
    return False


# typed.sk:140
def kSize__1(of):
    return Kind__1(8, of)


class VNew__1(Thing__):
    __slots__ = ('which',)
    things__ = {'which': 0}

    def __init__(self, which=None):
        self.which = Vec__54() if which is None else which

    def copy__(self):
        return VNew__1(self.which.copy__())

    def set__(self, x):
        self.which.set__(x.which)


# typed.sk:355
def kNewConstruct__1(of):
    return Kind__1(51, of)


# calls.sk:111
def partsOf__1(k, parts, t, at, which, values):
    if ((not isRecord__1(t)) and (t.kind != 10)):
        return Error__1(0, error__17(at, b'a % has no parts', said__5(t)))
    tried__100 = isClosed__1(k.p, t, at)
    got__1674 = value__5(tried__100)
    if got__1674 is None:
        return Error__1(0, error__6(tried__100))
    if got__1674:
        return Error__1(0, error__17(at, b'a % is what its file makes: nobody else knows of its memory', said__5(t)))
    while True:
        if isRecord__1(t):
            tried__101 = fieldsOf__1(k.p, t)
            got__1676 = value__24(tried__101)
            if got__1676 is None:
                return Error__1(0, error__30(tried__101))
            gives__1675 = got__1676
            break
        else:
            gives__1675 = Fields__1()
            break
        break
    fields = gives__1675
    if (t.kind == 6):
        if (not (size__54(parts.of) != 0)):
            tried__102 = zeroed__1(k.p, t, at, text__2(b'this is given no variant'))
            got__1677 = value__1(tried__102)
            if got__1677 is None:
                return Error__1(0, error__1(tried__102))
            return Error__1(1, ())
        if (size__54(parts.of) > 1):
            return Error__1(0, error__17(at__71(parts.of, 1).first, b'a union % has one variant at a time', said__5(t)))
        part = at__71(parts.of, 0)
        if (part.index is not None):
            return Error__1(0, error__17(part.first, b'a % has no index', said__5(t)))
        got__1678 = which__18(fields, part.name)
        if got__1678 is None:
            return Error__1(0, error__18(part.first, b'a % has no %', array__([said__5(t), part.name])))
        i = got__1678
        to_ = at__26(fields.types, i).v
        pushBack__37(which, Which__1(part.name, i))
        tried__103 = value__14(k, part.value, to_)
        got__1679 = value__13(tried__103)
        if got__1679 is None:
            return Error__1(0, error__16(tried__103))
        v = got__1679
        t__1681 = values
        tried__104 = given__1(k, v, to_, part.value.at)
        got__1680 = value__13(tried__104)
        if got__1680 is None:
            return Error__1(0, error__16(tried__104))
        pushBack__43(t__1681, got__1680)
        return Error__1(1, ())
    for i in range(size__54(parts.of)):
        part = at__71(parts.of, i)
        one_ = Which__1(part.name, 0)
        while True:
            if (index := copy__1(part.index)) is not None:
                tried__105 = partAt__1(k, t, index, part.first)
                got__1683 = value__51(tried__105)
                if got__1683 is None:
                    return Error__1(0, error__57(tried__105))
                n = got__1683
                one_.index = n
                gives__1682 = to__1(t)
                break
            else:
                got__1684 = get__10(fields, part.name)
                if got__1684 is None:
                    return Error__1(0, error__18(part.first, b'a % has no %', array__([said__5(t), part.name])))
                gives__1682 = got__1684
                break
            break
        to_ = gives__1682
        for x in each__36(which):
            if (same__2(x.name, one_.name) and (x.index == one_.index)):
                return Error__1(0, error__17(part.first, b'% is said twice', said__7(one_.copy__())))
        pushBack__37(which, one_.copy__())
        tried__106 = value__14(k, part.value, to_)
        got__1685 = value__13(tried__106)
        if got__1685 is None:
            return Error__1(0, error__16(tried__106))
        v = got__1685
        t__1687 = values
        tried__107 = given__1(k, v, to_, part.value.at)
        got__1686 = value__13(tried__107)
        if got__1686 is None:
            return Error__1(0, error__16(tried__107))
        pushBack__43(t__1687, got__1686)
    for i in range((size__5(fields.names) if (t.kind == 5) else t.count)):
        while True:
            if (t.kind == 5):
                gives__1688 = Which__1(at__7(fields.names, i).v, 0)
                break
            else:
                gives__1688 = Which__1(text__2(b''), i)
                break
            break
        one_ = gives__1688
        out__1689 = False
        while True:
            for x in each__36(which):
                if (same__2(x.name, one_.name) and (x.index == one_.index)):
                    out__1689 = True
                    break
            if out__1689:
                break
            while True:
                if (t.kind == 5):
                    gives__1690 = at__26(fields.types, i).v
                    break
                else:
                    gives__1690 = to__1(t)
                    break
                break
            of = gives__1690
            tried__108 = zeroed__1(k.p, of, at, filled__1(b'% is not said', all__2(said__7(one_.copy__()))))
            got__1691 = value__1(tried__108)
            if got__1691 is None:
                return Error__1(0, error__1(tried__108))
            break
    return Error__1(1, ())


# check.sk:298
def lasts__1(k, held, depth_, at, what, t):
    lasts__2(k, held, depth_, at, what, t, size__53(k.frames))
    return ()


# typed.sk:340
def kNew__1(of):
    return Kind__1(48, of)


# check.sk:472
def ended__3(k, t, v, at):
    tried__221 = isOwner__1(k.p, t)
    got__1692 = value__5(tried__221)
    if got__1692 is None:
        return Error__1(0, error__6(tried__221))
    t__1693 = got__1692
    if t__1693:
        tried__222 = isFunctional__1(k.p, t)
        got__1694 = value__5(tried__222)
        if got__1694 is None:
            return Error__1(0, error__6(tried__222))
        t__1693 = got__1694
    t__1695 = t__1693
    if t__1695:
        tried__223 = isFunctional__1(k.p, v.t)
        got__1696 = value__5(tried__223)
        if got__1696 is None:
            return Error__1(0, error__6(tried__223))
        t__1695 = got__1696
    if t__1695:
        pushBack__50(k.calls, Ending__1(t, v.holds, at))
    return Error__1(1, ())


# numbers.sk:190
def number__2(at):
    s = all__2(at.text)
    of = None
    out__1697 = False
    while True:
        for name, t in each__37(G__.plain):
            if ((s.n > all__2(name).n) and ends__1(s, all__2(name))):
                of = t
                s = part__(s, 0, (n__ if 0 <= (n__ := s.n - all__2(name).n) else over__()))
                out__1697 = True
                break
        if out__1697:
            break
        break
    base = 10
    if ((s.n > 2) and (s.a[s.o + (n__ if (n__ := 0) < s.n else outside__(n__, s.n))] == 48)):
        while True:
            if ((s.a[s.o + (n__ if (n__ := 1) < s.n else outside__(n__, s.n))] == 120) or (s.a[s.o + (n__ if (n__ := 1) < s.n else outside__(n__, s.n))] == 88)):
                gives__1698 = 16
                break
            elif ((s.a[s.o + (n__ if (n__ := 1) < s.n else outside__(n__, s.n))] == 98) or (s.a[s.o + (n__ if (n__ := 1) < s.n else outside__(n__, s.n))] == 66)):
                gives__1698 = 2
                break
            else:
                gives__1698 = 10
                break
            break
        base = gives__1698
    digits = rest__2(s, (0 if (base == 10) else 2))
    n = 0
    octal = 0
    count = 0
    isOctal = True
    for b in each__10(digits):
        if (b != 95):
            x = digit__1(b)
            if (x >= base):
                return Error__34(0, error__17(at, b'% is no number', at.text))
            if (n > ((n__ if 0 <= (n__ := 18446744073709551615 - x) else over__()) // some__(base))):
                return Error__34(0, error__10(at, b'a number too large for the compiler'))
            n = (n__ if (n__ := (n__ if (n__ := n * base) <= 18446744073709551615 else over__()) + x) <= 18446744073709551615 else over__())
            octal = ((((octal * 8) & 18446744073709551615) + x) & 18446744073709551615)
            isOctal = (isOctal and (x < 8))
            count = (n__ if -2147483648 <= (n__ := count + 1) <= 2147483647 else over__())
    if (((s.a[s.o + (n__ if (n__ := 0) < s.n else outside__(n__, s.n))] == 48) and (base == 10)) and (count > 1)):
        if (not isOctal):
            return Error__34(0, error__10(at, b'a number begins with no 0'))
        return Error__34(0, error__17(at, b'a number of base 8 is written in hex: %', hexed__1(octal)))
    return Error__34(1, Numeral__1(num__5(n), of))


# core.sk:22
def value__38(e):
    u__1699 = e
    got__1700 = None
    if u__1699.tag__ == 1:
        got__1700 = u__1699.v__
        u__1699.set__(Error__34())
    return got__1700


# core.sk:26
def error__44(e):
    u__1701 = e
    got__1702 = (u__1701.v__ if u__1701.tag__ == 0 else None)
    if got__1702 is None:
        return 0
    return got__1702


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
                return Error__3(0, error__10(at, b'\\x takes two digits of hex'))
            pushBack__4(made, (n__ if 0 <= (n__ := (n__ if (n__ := (n__ if (n__ := digit__1(s.a[s.o + (n__ if (n__ := (n__ if (n__ := i + 2) <= 4294967295 else over__())) < s.n else outside__(n__, s.n))]) * 16) <= 4294967295 else over__()) + digit__1(s.a[s.o + (n__ if (n__ := (n__ if (n__ := i + 3) <= 4294967295 else over__())) < s.n else outside__(n__, s.n))])) <= 4294967295 else over__())) <= 255 else over__()))
            i = (n__ if (n__ := i + 4) <= 4294967295 else over__())
        else:
            t__1704 = made
            tried__843 = escaped__1(at, s.a[s.o + (n__ if (n__ := (n__ if (n__ := i + 1) <= 4294967295 else over__())) < s.n else outside__(n__, s.n))])
            got__1703 = value__52(tried__843)
            if got__1703 is None:
                return Error__3(0, error__58(tried__843))
            pushBack__4(t__1704, got__1703)
            i = (n__ if (n__ := i + 2) <= 4294967295 else over__())
    return Error__3(1, text__1(all__1(made)))


# numbers.sk:10
def num__4(n):
    return Num__1(False, n)


# check.sk:1023
def string__2(at):
    tried__30 = literal__1(at)
    got__1705 = value__3(tried__30)
    if got__1705 is None:
        return Error__3(0, error__3(tried__30))
    s = got__1705
    for b in each__10(all__2(s)):
        if (not (b != 0)):
            return Error__3(0, error__10(at, b'a string ends with its first 0: none is in it'))
    return Error__3(1, s)


# typed.sk:115
def kText__1(bytes_):
    return Kind__1(3, bytes_)


# steps.sk:399
def labelled__1(k, name, b, at, label, to_):
    if (all__2(name).n != 0):
        if (labelOf__1(k, name) is not None):
            return Error__5(0, error__17(at, b'a block % is around this one', name))
        if (find__13(k, name) is not None):
            return Error__5(0, error__17(at, b"% is there already: a block's name is of nothing else", name))
    pushBack__51(k.labels, Labelled__1(name, label))
    tried__1110 = block___1(k, b, to_)
    got__1706 = value__5(tried__1110)
    if got__1706 is None:
        return Error__5(0, error__6(tried__1110))
    leaves = got__1706
    cut__3(k.labels, (n__ if 0 <= (n__ := size__51(k.labels) - 1) else over__()))
    return Error__5(1, leaves)


# vec.sk:7
def size__52(v):
    return v.count


# steps.sk:504
def agreed__1(unread__1707, at, label):
    types = Vec__1()
    values = Vec__34()
    for x in each__27(label.gives):
        if (v := x.by.value) is not None:
            pushBack__43(values, v)
            there_ = False
            for t in each__15(types):
                there_ = (there_ or (t is v.t))
            if (not there_):
                pushBack__1(types, v.t)
    if ((size__12(types) == 1) and (at__5(types, 0).v.kind == 14)):
        return Error__7(1, at__5(types, 0).v)
    ways_ = Vec__1()
    for t in each__15(types):
        if ((t.kind != 14) and (t.kind != 15)):
            pushBack__1(ways_, t)
    count = size__12(ways_)
    for i in range(count):
        if (at__5(ways_, i).v.kind != 8):
            pushBack__1(ways_, maybe__1(at__5(ways_, i).v))
    for t in each__15(ways_):
        right = True
        for v in each__18(values):
            t__1708 = right
            if t__1708:
                tried__1112 = goes__1(v, t)
                got__1709 = value__5(tried__1112)
                if got__1709 is None:
                    return Error__7(0, error__6(tried__1112))
                t__1708 = got__1709
            right = t__1708
        if right:
            return Error__7(1, t)
    if (not (count != 0)):
        return Error__7(0, error__10(at, b'which type is null of here? Say it: x: ?T = block'))
    b = Vec__5()
    for i in range(size__12(types)):
        if (i != 0):
            append__2(b, b' and ')
        append__5(b, article__2(at__5(types, i).v))
    return Error__7(0, error__17(at, b'this block gives %: of which type is it? Say it, x: T = block', text__1(all__1(b))))


# vec.sk:113
def each__27(v):
    for i in range(size__52(v)):
        yield at__82(v, i).copy__()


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
            append__12(made.of, all__75(x.of))
            add__14(made.of, y)
            return made
    got__1710 = a
    if got__1710 is None:
        return b
    return got__1710


class DoBlock__1(Thing__):
    __slots__ = ('name', 'label', 'body',)
    things__ = {'body': 0}

    def __init__(self, name=None, label=None, body=None):
        self.name = name
        self.label = label
        self.body = Vec__37() if body is None else body

    def copy__(self):
        return DoBlock__1(self.name, self.label, self.body.copy__())

    def set__(self, x):
        self.name = x.name
        self.label = x.label
        self.body.set__(x.body)


# typed.sk:375
def kBlock__1(of):
    return Kind__1(55, of)


# vec.sk:26
def room__43(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__55(v, count):
    while True:
        gives__1711 = max__1(room__43(v), 4)
        break
        break
    room_ = gives__1711
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, None)
    return ()


# vec.sk:7
def size__53(v):
    return v.count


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


# vec.sk:18
def all__68(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__44(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__56(v, count):
    while True:
        gives__1712 = max__1(room__44(v), 4)
        break
        break
    room_ = gives__1712
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, None)
    return ()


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
def size__54(v):
    return v.count


# vec.sk:109
def at__71(v, i):
    return (s__1713 := all__81(v)).a[s__1713.o + (n__ if (n__ := i) < s__1713.n else outside__(n__, s__1713.n))]


# names.sk:283
def find__17(n, name, from_, until_, at):
    s = rest__2(all__2(name), 2)
    for group in range(from_, until_):
        if (e := get__2(at__72(n.of, group), s)) is not None:
            if has__1(n.twice, s):
                return Error__35(0, error__17(at, b'two libraries have a c.%, and each its own', text__1(s)))
            return Error__35(1, Found__1(group, json__1(e)))
    return Error__35(1, None)


# core.sk:22
def value__39(e):
    u__1714 = e
    got__1715 = None
    if u__1714.tag__ == 1:
        got__1715 = (u__1714.v__,)
        u__1714.set__(Error__35())
    return got__1715


# core.sk:26
def error__45(e):
    u__1716 = e
    got__1717 = (u__1716.v__ if u__1716.tag__ == 0 else None)
    if got__1717 is None:
        return 0
    return got__1717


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
    if (e := get__2(at__72(n.of, 7), rest__2(all__2(name), 2))) is not None:
        return Error__36(0, error__18(at, b'% is %', array__([name, json__1(e).text])))
    return Error__36(0, error__17(at, b'C has no %', name))


# core.sk:22
def value__40(e):
    u__1718 = e
    got__1719 = None
    if u__1718.tag__ == 1:
        got__1719 = u__1718.v__
        u__1718.set__(Error__36())
    return got__1719


# core.sk:26
def error__46(e):
    u__1720 = e
    got__1721 = (u__1720.v__ if u__1720.tag__ == 0 else None)
    if got__1721 is None:
        return 0
    return got__1721


# names.sk:351
def typeOfC__1(j):
    if (j.kind == 2):
        s = j.text
        if is__2(s, b'char'):
            return int__1(4)
        if is__2(s, b'void'):
            return nothing__1()
        if (is__2(s, b'f32') or is__2(s, b'f64')):
            return named__1(1, s)
        got__1722 = get__14(G__.plain, s)
        if got__1722 is None:
            fatal__1(b"shiton: a type of C's nobody knows")
        return got__1722
    kind = at__73(j.of, 0).v.text
    of = at__73(j.of, 1).v
    if is__2(kind, b'struct'):
        return structOfC__1(of.text)
    if is__2(kind, b'[]'):
        return array__1(typeOfC__1(at__73(j.of, 2).v), countOf__1(of))
    if is__2(kind, b'fn'):
        takes_ = Vec__1()
        for x in each__31(of.of):
            pushBack__1(takes_, typeOfC__1(x))
        return functionOfC__1(typeOfC__1(at__73(j.of, 2).v), all__12(takes_), (size__55(j.of) > 3))
    if (is__2(kind, b'*') and is__2(of.text, b'char')):
        return maybe__1(basic__1(4))
    to_ = typeOfC__1(of)
    if (to_.kind == 12):
        return maybe__1(to_)
    return maybe__1(pointer__1(to_, is__2(kind, b'*mut')))


# names.sk:333
def structOfC__1(name):
    return compound__1(5, filled__1(b'c.%', all__2(name)), array__([]))


# core.sk:182
def each__28(s):
    for i in range(s.n):
        yield s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))]


# typed.sk:195
def kAs__1():
    return Kind__1(19, ())


class Vec___1(Thing__):
    __slots__ = ('of',)
    things__ = {'of': 0}

    def __init__(self, of=None):
        self.of = Vec__58() if of is None else of

    def copy__(self):
        return Vec___1(self.of.copy__())

    def set__(self, x):
        self.of.set__(x.of)


# vec.sk:113
def each__29(v):
    for i in range(size__60(v)):
        yield at__83(v, i).copy__()


# typed.sk:320
def kListed__1():
    return Kind__1(44, ())


# check.sk:1438
def saysOf__1(k, e):
    all_ = Letters__1()
    result = None
    if (shape := copy__3(e.head.result)) is not None:
        tried__284 = typeOf__3(k.p, shape, k.letters)
        got__1723 = value__7(tried__284)
        if got__1723 is None:
            return Error__37(0, error__8(tried__284))
        result = got__1723
    pushBack__15(all_.types, result)
    for param in each__12(e.head.params):
        t = None
        if (shape := copy__3(param.of)) is not None:
            tried__285 = typeOf__3(k.p, shape, k.letters)
            got__1724 = value__7(tried__285)
            if got__1724 is None:
                return Error__37(0, error__8(tried__285))
            t = got__1724
        pushBack__15(all_.types, t)
    return Error__37(1, all_)


# core.sk:22
def value__41(e):
    u__1725 = e
    got__1726 = None
    if u__1725.tag__ == 1:
        got__1726 = u__1725.v__
        u__1725.set__(Error__37())
    return got__1726


# core.sk:26
def error__47(e):
    u__1727 = e
    got__1728 = (u__1727.v__ if u__1727.tag__ == 0 else None)
    if got__1728 is None:
        return 0
    return got__1728


# vec.sk:113
def each__30(v):
    for i in range(size__30(v)):
        yield at__29(v, i).v


# core.sk:160
def rest__6(s, off):
    return part__(s, off, (n__ if 0 <= (n__ := s.n - off) else over__()))


# calls.sk:463
def matches__1(k, v, of, letters, said_):
    t = v.t
    u__1729 = v.is_
    if (made := (u__1729.v__ if u__1729.tag__ == 12 else None)) is not None:
        if (x := made.of) is not None:
            return Error__5(1, unified__1(x, to__1(of), letters))
        return Error__5(1, True)
    u__1730 = v.is_
    if (e := (u__1730.v__ if u__1730.tag__ == 13 else None)) is not None:
        return takes__4(k, v, e, of, letters)
    u__1731 = v.is_
    if (closure := (u__1731.v__ if u__1731.tag__ == 15 else None)) is not None:
        if (item := iterated__1(t)) is not None:
            if (item.kind == 14):
                got__1732 = iterated__1(of)
                if got__1732 is None:
                    return Error__5(1, False)
                to_ = got__1732
                return matches__1(k, closure.puts.value, to_, letters, None)
    if ((of.kind == 8) and ((t.kind == 14) or (t.kind == 16))):
        return matches__1(k, v, to__1(of), letters, None)
    if (of.kind == 13):
        was = get__4(letters, of.name)
        while True:
            if (x := was) is not None:
                gives__1733 = (x.kind != 14)
                break
            else:
                gives__1733 = False
                break
            break
        settled = gives__1733
        if ((((t.kind == 14) or (t.kind == 15)) or (t.kind == 16)) or (t.kind == 17)):
            if (x := was) is not None:
                if settled:
                    tried__135 = fitted__1(k, v, x, False)
                    got__1734 = value__29(tried__135)
                    if got__1734 is None:
                        return Error__5(0, error__35(tried__135))
                    return Error__5(1, (got__1734[0] is not None))
            is_ = ((t.kind == 14) and ((was is not None) or (not has__13(letters, of.name))))
            put__11(letters, of.name, None)
            if is_:
                put__11(letters, of.name, t)
            return Error__5(1, True)
        if ((not settled) and ((was is not None) or (not has__13(letters, of.name)))):
            put__11(letters, of.name, t)
            return Error__5(1, True)
        if (was is None):
            put__11(letters, of.name, t)
            return Error__5(1, True)
        if (x := was) is not None:
            if (names := said_) is not None:
                if says__2(names, of.name):
                    return Error__5(1, relaxed__1(t, x, Letters__1()))
    if (t.kind == 14):
        return suits__1(v, of)
    if (t.kind == 15):
        return Error__5(1, (of.kind == 8))
    if (t.kind == 16):
        array_ = ((of.kind == 10) and (of.count == size__38(v.of)))
        if ((not array_) and ((of.kind != 9) or of.changes)):
            return Error__5(1, False)
        for item in each__18(v.of):
            tried__136 = matches__1(k, item, to__1(of), letters, None)
            got__1735 = value__5(tried__136)
            if got__1735 is None:
                return Error__5(0, error__6(tried__136))
            if (not got__1735):
                return Error__5(1, False)
        return Error__5(1, True)
    u__1736 = v.is_
    if (named_ := (u__1736.v__ if u__1736.tag__ == 11 else None)) is not None:
        return isNamedSo__1(k, named_, there__1(of), letters)
    return Error__5(1, relaxed__1(t, of, letters))


# typed.sk:170
def kLambda__1(of):
    return Kind__1(14, of)


# typed.sk:125
def kFunction__1(of):
    return Kind__1(5, of)


# vec.sk:67
def pushBack__45(v, item):
    if (v.count == room__47(v)):
        grow__61(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__1737 = item.copy__()
    (s__1738 := array__(v.items.a)).a[s__1738.o + (n__ if (n__ := v.count) < s__1738.n else outside__(n__, s__1738.n))].set__(t__1737)
    v.count = ((v.count + 1) & 4294967295)
    return ()


class Error__29(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        return Error__29(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


# check.sk:956
def ways__1(v):
    u__1739 = v.is_
    if ((u__1739.v__ if u__1739.tag__ == 31 else None) is not None):
        yield at__46(v.of, 1).v
        yield at__46(v.of, 2).v
    else:
        u__1740 = v.is_
        if (of := (u__1740.v__ if u__1740.tag__ == 55 else None)) is not None:
            if (label := of.label) is not None:
                for x in each__27(label.gives):
                    if (value := x.by.value) is not None:
                        yield value


# vec.sk:18
def all__69(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:98
def append__15(v, items):
    count = (n__ if (n__ := v.count + items.n) <= 4294967295 else over__())
    if (count > room__47(v)):
        grow__61(v, count)
    copyThings__(part__(array__(v.items.a), v.count, items.n), items, Num__1.copy__, 0)
    v.count = count
    return ()


# check.sk:979
def lesser__1(a, b):
    if (x := copy__2(a)) is not None:
        if isLess__1(x.copy__(), b.copy__()):
            return x.copy__()
    return b.copy__()


# types.sk:384
def article__2(t):
    if ((t.kind < 14) or (t.kind == 19)):
        return filled__1(b'a %', all__2(said__5(t)))
    return said__5(t)


# vec.sk:11
def all__70(v):
    return part__(array__(v.items.a), 0, v.count)


# names.sk:461
def nowhere__1(name):
    return Token__1(kind=1, text=name, path=text__2(b'<none>'), line=1, column=1)


# vec.sk:109
def at__72(v, i):
    return (s__1741 := all__82(v)).a[s__1741.o + (n__ if (n__ := i) < s__1741.n else outside__(n__, s__1741.n))]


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
    got__1742 = get__17(j, key)
    if got__1742 is None:
        fatal__1(key)
    return got__1742


class Json__1(Thing__):
    __slots__ = ('kind', 'text', 'keys', 'of',)
    things__ = {'keys': 0, 'of': 0}

    def __init__(self, kind=0, text=None, keys=None, of=None):
        self.kind = kind
        self.text = text
        self.keys = Vec__2() if keys is None else keys
        self.of = Vec__59() if of is None else of

    def copy__(self):
        return Json__1(self.kind, self.text, self.keys.copy__(), self.of.copy__())

    def set__(self, x):
        self.kind = x.kind
        self.text = x.text
        self.keys.set__(x.keys)
        self.of.set__(x.of)


# vec.sk:113
def each__31(v):
    for i in range(size__55(v)):
        yield at__73(v, i).v


# vec.sk:109
def at__73(v, i):
    return item__(all__83(v), i)


# names.sk:409
def room__45(n, j):
    if (j.kind == 2):
        t = typeOfC__1(j)
        while True:
            if (t.kind == 0):
                gives__1743 = (t.count // 8)
                break
            elif is__2(t.name, b'f32'):
                gives__1743 = 4
                break
            elif is__2(t.name, b'f64'):
                gives__1743 = 8
                break
            else:
                gives__1743 = 1
                break
            break
        size = gives__1743
        return Room__1(size, size)
    if is__2(at__73(j.of, 0).v.text, b'struct'):
        got__1744 = get__18(at__72(n.of, 5), at__73(j.of, 1).v.text)
        if got__1744 is None:
            return None
        e = got__1744
        of = json__1(e)
        return Room__1(count__1(must__1(of, b'size')), count__1(must__1(of, b'align')))
    if is__2(at__73(j.of, 0).v.text, b'[]'):
        got__1745 = room__45(n, at__73(j.of, 2).v)
        if got__1745 is None:
            return None
        of = got__1745
        return Room__1((n__ if (n__ := of.size * countOf__1(at__73(j.of, 1).v)) <= 4294967295 else over__()), of.align)
    return Room__1(4, 4)


# names.sk:149
def count__1(j):
    got__1746 = number__1(all__2(j.text))
    if got__1746 is None:
        fatal__1(b'shiton: a size that is no number')
    return got__1746


# vec.sk:7
def size__55(v):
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


# vec.sk:110
def at__74(v, i):
    return (s__1747 := all__84(v)).a[s__1747.o + (n__ if (n__ := i) < s__1747.n else outside__(n__, s__1747.n))]


# vec.sk:7
def size__56(v):
    return v.count


# map.sk:102
def grow__57(m):
    count = max__1((n__ if (n__ := size__3(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__3(m.slots, count)
    for i in range(size__56(m.entries)):
        slot__13(m, at__74(m.entries, i).hash_, i)
    return ()


# map.sk:112
def slot__13(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__36(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__36(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())
    return ()


# vec.sk:67
def pushBack__46(v, item):
    if (v.count == room__48(v)):
        grow__62(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__1748 = item.copy__()
    (s__1749 := array__(v.items.a)).a[s__1749.o + (n__ if (n__ := v.count) < s__1749.n else outside__(n__, s__1749.n))].set__(t__1748)
    v.count = ((v.count + 1) & 4294967295)
    return ()


# vec.sk:11
def all__71(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:110
def at__75(v, i):
    return (s__1750 := all__85(v)).a[s__1750.o + (n__ if (n__ := i) < s__1750.n else outside__(n__, s__1750.n))]


# vec.sk:7
def size__57(v):
    return v.count


# map.sk:102
def grow__58(m):
    count = max__1((n__ if (n__ := size__3(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__3(m.slots, count)
    for i in range(size__57(m.entries)):
        slot__14(m, at__75(m.entries, i).hash_, i)
    return ()


# map.sk:112
def slot__14(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__36(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__36(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())
    return ()


# vec.sk:67
def pushBack__47(v, item):
    if (v.count == room__49(v)):
        grow__63(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__1751 = item.copy__()
    (s__1752 := array__(v.items.a)).a[s__1752.o + (n__ if (n__ := v.count) < s__1752.n else outside__(n__, s__1752.n))].set__(t__1751)
    v.count = ((v.count + 1) & 4294967295)
    return ()


# vec.sk:18
def all__72(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__46(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__59(v, count):
    while True:
        gives__1753 = max__1(room__46(v), 4)
        break
        break
    room_ = gives__1753
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Keyed__9(), Keyed__9.copy__)
    return ()


# map.sk:57
def which__21(m, key):
    if (not (size__3(m.slots) != 0)):
        return None
    h = hash__1(key)
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__1(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__1(m.slots, at).v - 1) else over__())
        e = at__76(m.entries, i)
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


# vec.sk:109
def at__76(v, i):
    return (s__1754 := all__86(v)).a[s__1754.o + (n__ if (n__ := i) < s__1754.n else outside__(n__, s__1754.n))]


# map.sk:94
def find__18(m, key):
    got__1755 = which__21(m, key)
    if got__1755 is None:
        return None
    i = got__1755
    return Field__(at__84(m.entries, i), 'value')


# map.sk:123
def add__18(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__61(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__3(m.slots) * 3) <= 4294967295 else over__())):
        grow__64(m)
    slot__16(m, e.hash_, size__61(m.entries))
    pushBack__52(m.entries, e.copy__())
    return ()


# vec.sk:11
def all__73(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:11
def all__74(v):
    return part__(array__(v.items.a), 0, v.count)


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


# steps.sk:84
def choice__1(k, s, at):
    body = Vec__37()
    tried__152 = knows__1(k, s.test)
    got__1756 = value__5(tried__152)
    if got__1756 is None:
        return Error__27(0, error__6(tried__152))
    right = got__1756
    while True:
        if right:
            tried__153 = block___1(k, s.body, body)
            got__1758 = value__5(tried__153)
            if got__1758 is None:
                return Error__27(0, error__6(tried__153))
            gives__1757 = got__1758
            break
        else:
            tried__154 = pass__2(k, s.body, body)
            got__1759 = value__1(tried__154)
            if got__1759 is None:
                return Error__27(0, error__1(tried__154))
            gives__1757 = False
            break
        break
    leaves = gives__1757
    if (other := s.otherwise) is not None:
        if right:
            tried__155 = pass__2(k, other, body)
            got__1760 = value__1(tried__155)
            if got__1760 is None:
                return Error__27(0, error__1(tried__155))
        else:
            tried__156 = block___1(k, other, body)
            got__1761 = value__5(tried__156)
            if got__1761 is None:
                return Error__27(0, error__6(tried__156))
            leaves = got__1761
    made = DoBlock__1(name=text__2(b'_'), label=None, body=taken__(body, Vec__37(), 0))
    return Error__27(1, Done__1(asAct__8(made, at), leaves))


# check.sk:258
def fresh__1(k, at, t):
    enter__1(k)
    tried__216 = declared__1(k, at, t)
    got__1762 = value__26(tried__216)
    if got__1762 is None:
        return Error__22(0, error__32(tried__216))
    made = got__1762
    pop__6(k.scopes)
    return Error__22(1, made)


# check.sk:266
def bound__1(k, vars_, body, to_):
    enter__1(k)
    scope = at__48(k.scopes, (n__ if 0 <= (n__ := size__39(k.scopes) - 1) else over__())).v
    for x in each__26(vars_):
        if (not is__2(x.name, b'_')):
            pushBack__10(scope.of, x)
    tried__217 = block___1(k, body, to_)
    got__1763 = value__5(tried__217)
    if got__1763 is None:
        return Error__5(0, error__6(tried__217))
    leaves = got__1763
    tried__218 = leave__2(k)
    got__1764 = value__1(tried__218)
    if got__1764 is None:
        return Error__5(0, error__1(tried__218))
    return Error__5(1, leaves)


class DoIf__1(Thing__):
    __slots__ = ('named', 'test', 'then', 'other', 'cold',)
    things__ = {'then': 0, 'other': 0}

    def __init__(self, named=None, test=None, then=None, other=None, cold=False):
        self.named = named
        self.test = test
        self.then = Vec__37() if then is None else then
        self.other = Vec__37() if other is None else other
        self.cold = cold

    def copy__(self):
        return DoIf__1(self.named, self.test, self.then.copy__(), self.other.copy__(), self.cold)

    def set__(self, x):
        self.named = x.named
        self.test = x.test
        self.then.set__(x.then)
        self.other.set__(x.other)
        self.cold = x.cold


# typed.sk:857
def asAct__4(of, at):
    return Act__1(at, Do__1(0, of))


# steps.sk:243
def each__32(k, s, at):
    first = s.of.at
    tried__16 = value__23(k, s.of, None, 2)
    got__1765 = value__13(tried__16)
    if got__1765 is None:
        return Error__38(0, error__16(tried__16))
    tried__17 = some__1(got__1765)
    got__1766 = value__13(tried__17)
    if got__1766 is None:
        return Error__38(0, error__16(tried__17))
    of = got__1766
    if (of.t.kind == 16):
        for i in range(size__38(of.of)):
            tried__18 = concrete__1(k, at__70(of.of, i).v)
            got__1767 = value__13(tried__18)
            if got__1767 is None:
                return Error__38(0, error__16(tried__18))
            at__70(of.of, i).v = got__1767
    if (iterated__1(of.t) is not None):
        tried__19 = concrete__1(k, of)
        got__1768 = value__13(tried__19)
        if got__1768 is None:
            return Error__38(0, error__16(tried__19))
        of = got__1768
    elif (not isYielding__1(of)):
        kind = behind__1(of.t).kind
        if (((((not isRecord__1(behind__1(of.t))) and (kind != 10)) and (kind != 9)) and (kind != 16)) or (not has__7(k.p.functions, text__2(b'each')))):
            return Error__38(0, error__19(first, array__([b'a for goes through numbers, low..high, what a function ', b'yields, or what has an each(): not %']), article__2(of.t)))
        tried__20 = chosen__1(k, text__2(b'each'), first, array__([]), of, array__([]))
        got__1769 = value__13(tried__20)
        if got__1769 is None:
            return Error__38(0, error__16(tried__20))
        of = got__1769
        if (not isYielding__1(of)):
            while True:
                if (by := callOf__1(of)) is not None:
                    gives__1770 = said__3(by.fn_)
                    break
                else:
                    gives__1770 = text__2(b'')
                    break
                break
            what = gives__1770
            return Error__38(0, error__17(first, b'% yields nothing', what))
    if of.throws_:
        tried__21 = passes__1(k, of)
        got__1771 = value__1(tried__21)
        if got__1771 is None:
            return Error__38(0, error__1(tried__21))
    item = orElse__5(iterated__1(of.t), of.t)
    types = Vec__1()
    if (size__22(s.names) == 1):
        pushBack__1(types, item)
    elif (item.kind == 11):
        append__10(types, all__18(item.of))
    if (size__12(types) != size__22(s.names)):
        return Error__38(0, error__18(at__22(s.names, 0).v, b'a for is given a % here, not % values', array__([said__5(item), said__4(num__2(size__22(s.names)))])))
    for i in range(size__22(s.names)):
        if (not is__2(at__22(s.names, i).v.text, b'_')):
            for j in range(i):
                if same__2(at__22(s.names, i).v.text, at__22(s.names, j).v.text):
                    return Error__38(0, error__17(at__22(s.names, i).v, b'% is there already', at__22(s.names, i).v.text))
    made = DoEach__1(of=of)
    for i in range(size__22(s.names)):
        tried__22 = fresh__1(k, at__22(s.names, i).v, at__5(types, i).v)
        got__1772 = value__26(tried__22)
        if got__1772 is None:
            return Error__38(0, error__32(tried__22))
        x = got__1772
        tried__23 = isOwner__1(k.p, at__5(types, i).v)
        got__1773 = value__5(tried__23)
        if got__1773 is None:
            return Error__38(0, error__6(tried__23))
        x.fixed = (not got__1773)
        pushBack__10(made.named, x)
    for x in each__22(made.named):
        add__14(x.holds, of.holds)
        if (by := callOf__1(of)) is not None:
            turn_ = variable__1(text__2(b'a turn'), nothing__1(), at, x.depth)
            turn_.turns = by
            add__14(x.holds, holding__2(3, turn_))
    k.within = (n__ if (n__ := k.within + 1) <= 4294967295 else over__())
    tried__24 = bound__1(k, all__24(made.named), s.body, made.body)
    got__1774 = value__5(tried__24)
    if got__1774 is None:
        return Error__38(0, error__6(tried__24))
    got__1774
    k.within = (n__ if 0 <= (n__ := k.within - 1) else over__())
    return Error__38(1, asAct__14(made, at))


# core.sk:22
def value__42(e):
    u__1775 = e
    got__1776 = None
    if u__1775.tag__ == 1:
        got__1776 = u__1775.v__
        u__1775.set__(Error__38())
    return got__1776


# core.sk:26
def error__48(e):
    u__1777 = e
    got__1778 = (u__1777.v__ if u__1777.tag__ == 0 else None)
    if got__1778 is None:
        return 0
    return got__1778


# steps.sk:36
def done__1(act):
    return Done__1(act.copy__(), False)


class DoFor__1(Thing__):
    __slots__ = ('named', 'low', 'high', 'body',)
    things__ = {'body': 0}

    def __init__(self, named=None, low=None, high=None, body=None):
        self.named = named
        self.low = low
        self.high = high
        self.body = Vec__37() if body is None else body

    def copy__(self):
        return DoFor__1(self.named, self.low, self.high, self.body.copy__())

    def set__(self, x):
        self.named = x.named
        self.low = x.low
        self.high = x.high
        self.body.set__(x.body)


# typed.sk:863
def asAct__5(of, at):
    return Act__1(at, Do__1(1, of))


class DoLoop__1(Thing__):
    __slots__ = ('word', 'test', 'body',)
    things__ = {'body': 0}

    def __init__(self, word=None, test=None, body=None):
        self.word = word
        self.test = test
        self.body = Vec__37() if body is None else body

    def copy__(self):
        return DoLoop__1(self.word, self.test, self.body.copy__())

    def set__(self, x):
        self.word = x.word
        self.test = x.test
        self.body.set__(x.body)


# typed.sk:875
def asAct__6(of, at):
    return Act__1(at, Do__1(3, of))


class DoStep__1(Thing__):
    __slots__ = ('body', 'steps',)
    things__ = {'body': 0, 'steps': 0}

    def __init__(self, body=None, steps=None):
        self.body = Vec__37() if body is None else body
        self.steps = Vec__37() if steps is None else steps

    def copy__(self):
        return DoStep__1(self.body.copy__(), self.steps.copy__())

    def set__(self, x):
        self.body.set__(x.body)
        self.steps.set__(x.steps)


# typed.sk:881
def asAct__7(of, at):
    return Act__1(at, Do__1(4, of))


# typed.sk:887
def asAct__8(of, at):
    return Act__1(at, Do__1(5, of))


# steps.sk:558
def left__1(k, s, at):
    got__1779 = labelOf__1(k, s.name)
    if got__1779 is None:
        return Error__39(0, error__17(at, b'no block % is around this', s.name))
    return Error__39(1, got__1779)


# core.sk:22
def value__43(e):
    u__1780 = e
    got__1781 = None
    if u__1780.tag__ == 1:
        got__1781 = u__1780.v__
        u__1780.set__(Error__39())
    return got__1781


# core.sk:26
def error__49(e):
    u__1782 = e
    got__1783 = (u__1782.v__ if u__1782.tag__ == 0 else None)
    if got__1783 is None:
        return 0
    return got__1783


# steps.sk:573
def give__1(k, label, of, at):
    tried__1113 = taken__1(k, of)
    got__1784 = value__13(tried__1113)
    if got__1784 is None:
        return Error__27(0, error__16(tried__1113))
    v = got__1784
    if (t := label.want) is not None:
        tried__1114 = given__1(k, v, t, v.at)
        got__1785 = value__13(tried__1114)
        if got__1785 is None:
            return Error__27(0, error__16(tried__1114))
        v = got__1785
    elif (v.t.kind == 17):
        tried__1115 = functionOf__1(k, v)
        got__1786 = value__13(tried__1115)
        if got__1786 is None:
            return Error__27(0, error__16(tried__1115))
        v = got__1786
    elif ((v.t.kind != 14) and (v.t.kind != 15)):
        tried__1116 = concrete__1(k, v)
        got__1787 = value__13(tried__1116)
        if got__1787 is None:
            return Error__27(0, error__16(tried__1116))
        v = got__1787
    made = DoBreak__1(label=label, value=v)
    label.used = True
    pushBack__53(label.gives, Gives__1(at, made))
    return Error__27(1, Done__1(asAct__9(made, at), True))


# typed.sk:893
def asAct__9(of, at):
    return Act__1(at, Do__1(6, of))


# steps.sk:347
def yields__1(k, of, at):
    got__1788 = k.of
    if got__1788 is None:
        fatal__1(b'shiton: a yield of nobody')
    x = got__1788
    if (not frame__1(k).named):
        return Error__27(0, error__10(at, b'what yields has a name: fn f(...) -> T'))
    tried__1108 = given__1(k, of, x.result, of.at)
    got__1789 = value__13(tried__1108)
    if got__1789 is None:
        return Error__27(0, error__16(tried__1108))
    v = got__1789
    tried__1109 = isHolding__1(k.p, v.t)
    got__1790 = value__5(tried__1109)
    if got__1790 is None:
        return Error__27(0, error__6(tried__1109))
    if got__1790:
        lasts__1(k, v.holds, 0, at, text__2(b'yielded'), v.t)
    return Error__27(1, done__1(asAct__13(DoYield__1(value=v), at)))


# check.sk:201
def frame__1(k):
    return at__85(k.frames, (n__ if 0 <= (n__ := size__53(k.frames) - 1) else over__())).v


# steps.sk:611
def isYielding__2(k):
    if (x := k.of) is not None:
        return (x.fn_.yields and at__85(k.frames, (n__ if 0 <= (n__ := size__53(k.frames) - 1) else over__())).v.named)
    return False


# steps.sk:619
def gives__2(k, at):
    frame = frame__1(k)
    if isYielding__2(k):
        return Error__1(0, error__17(at, b'% yields what it gives: its return has no value', frame.name))
    if (t := frame.result) is not None:
        if (t.kind == 19):
            return Error__1(0, error__17(at, b'% gives nothing', frame.name))
    return Error__1(1, ())


# steps.sk:632
def returns__1(k, v, at):
    frame = frame__1(k)
    while True:
        if (t := frame.result) is not None:
            tried__1117 = given__1(k, v, t, v.at)
            got__1792 = value__13(tried__1117)
            if got__1792 is None:
                return Error__27(0, error__16(tried__1117))
            gives__1791 = got__1792
            break
        else:
            t__1794 = k
            tried__1118 = taken__1(k, v)
            got__1793 = value__13(tried__1118)
            if got__1793 is None:
                return Error__27(0, error__16(tried__1118))
            tried__1119 = concrete__1(t__1794, got__1793)
            got__1795 = value__13(tried__1119)
            if got__1795 is None:
                return Error__27(0, error__16(tried__1119))
            gives__1791 = got__1795
            break
        break
    got = gives__1791
    frame.result = got.t
    tried__1120 = returned__1(k, got, at)
    got__1796 = value__1(tried__1120)
    if got__1796 is None:
        return Error__27(0, error__1(tried__1120))
    return Error__27(1, Done__1(asAct__1(DoReturn__1(got), at), True))


# vec.sk:113
def each__33(v):
    for i in range(size__39(v)):
        yield at__63(v, i).v


class DoTail__1(Thing__):
    __slots__ = ('value',)
    things__ = {}

    def __init__(self, value=None):
        self.value = value

    def copy__(self):
        return DoTail__1(self.value)

    def set__(self, x):
        self.value = x.value


# typed.sk:911
def asAct__10(of, at):
    return Act__1(at, Do__1(9, of.copy__()))


# steps.sk:703
def throws___1(k, of, at):
    if (not flies__2(k)):
        return Error__27(0, error__17(at, b'% does not say it throws', at__59(k.frames, 0).v.name))
    tried__363 = given__1(k, of, int__1(2), of.at)
    got__1797 = value__13(tried__363)
    if got__1797 is None:
        return Error__27(0, error__16(tried__363))
    v = got__1797
    return Error__27(1, Done__1(asAct__17(DoThrow__1(v), at), True))


# steps.sk:722
def new___1(k, at, t, given_):
    tried__1122 = declared__1(k, at, t)
    got__1798 = value__26(tried__1122)
    if got__1798 is None:
        return Error__38(0, error__32(tried__1122))
    x = got__1798
    if (v := given_) is not None:
        tried__1123 = isHolding__1(k.p, x.t)
        got__1799 = value__5(tried__1123)
        if got__1799 is None:
            return Error__38(0, error__6(tried__1123))
        if got__1799:
            add__14(x.holds, v.holds)
            what = filled__1(b'in %', all__2(x.name))
            lasts__1(k, v.holds, (n__ if -2147483648 <= (n__ := x.depth) <= 2147483647 else over__()), at, what, x.t)
    return Error__38(1, asAct__2(DoLocal__1(x, given_), at))


# steps.sk:743
def apart__3(k, s, at, v):
    if ((v.t.kind != 11) or (size__12(v.t.of) != size__22(s.names))):
        return Error__38(0, error__18(at, b'this is a %, and is given to % names', array__([said__5(v.t), said__4(num__2(size__22(s.names)))])))
    made = DoNames__1(value=v)
    for i in range(size__22(s.names)):
        name = at__22(s.names, i).v
        if (find__13(k, name.text) is not None):
            return Error__38(0, error__17(name, b'% is there already: a value of several is given to new names', name.text))
        t = at__26(v.t.of, i).v
        got = holding__1(asValue__1(kGot__1(), t, name), v.holds)
        tried__906 = new___1(k, name, t, got)
        got__1800 = value__42(tried__906)
        if got__1800 is None:
            return Error__38(0, error__48(tried__906))
        act = got__1800
        u__1801 = act.is_
        if (local := (u__1801.v__ if u__1801.tag__ == 11 else None)) is not None:
            pushBack__10(made.named, local.named)
    return Error__38(1, asAct__15(made, at))


# steps.sk:913
def isNew__1(k, name):
    return ((((not is__2(name, b'_')) and (not begins__2(all__2(name), b'c.'))) and (not (find__13(k, name) is not None))) and (not isVariable__1(k.p, name)))


# steps.sk:922
def functionOf__1(k, v):
    u__1802 = v.is_
    got__1803 = (u__1802.v__ if u__1802.tag__ == 11 else None)
    if got__1803 is None:
        return Error__12(1, v)
    name = got__1803
    fns = orElse__4(get__3(k.p.functions, name), Fns__1())
    for f in each__8(fns.of):
        if f.yields:
            return Error__12(0, error__17(v.at, b'% yields: it is what a for goes through', name))
    if ((size__16(fns.of) != 1) or (size__5(at__81(fns.of, 0).v.letters) != 0)):
        return Error__12(0, error__18(v.at, b'which % is this? Name its type, f: fn(...) = %', array__([name, name])))
    f = at__81(fns.of, 0).v
    return given__1(k, v, function__5(f.result, all__12(f.params), f.throws_), v.at)


# steps.sk:773
def target__2(k, e):
    name = rootOf__1(e)
    while True:
        if (of := name) is not None:
            gives__1804 = find__13(k, of)
            break
        else:
            gives__1804 = None
            break
        break
    x = gives__1804
    while True:
        if (of := x) is not None:
            gives__1805 = of.read
            break
        else:
            gives__1805 = False
            break
        break
    was = gives__1805
    tried__716 = value__12(k, e)
    got__1806 = value__13(tried__716)
    if got__1806 is None:
        return Error__12(0, error__16(tried__716))
    place = got__1806
    while True:
        if (of := x) is not None:
            if (root := place.root) is not None:
                gives__1807 = (root is of)
                break
        gives__1807 = False
        break
        break
    own = gives__1807
    if (of := x) is not None:
        if own:
            of.read = was
    if (not place.place):
        u__1808 = place.is_
        if ((u__1808.v__ if u__1808.tag__ == 33 else None) is not None):
            return Error__12(0, error__10(e.at, b'a union is changed as a whole: u = U: variant = ...'))
        return Error__12(0, error__10(e.at, b'this is no place to put a value in'))
    if place.changes:
        if (of := place.root) is not None:
            of.changed = True
            for i in range(1, size__53(k.frames)):
                if (here_ := at__59(k.frames, i).v.here) is not None:
                    of.shared = (of.shared or (of.depth <= here_.depth))
        return Error__12(1, place)
    u__1809 = place.is_
    if (field := (u__1809.v__ if u__1809.tag__ == 32 else None)) is not None:
        tried__717 = isClosed__1(k.p, at__70(place.of, 0).v.t, e.at)
        got__1810 = value__5(tried__717)
        if got__1810 is None:
            return Error__12(0, error__6(tried__717))
        if got__1810:
            return Error__12(0, error__20(e.at, array__([b'% is what a % knows of its memory: only its file changes ', b'it']), array__([field, said__5(at__70(place.of, 0).v.t)])))
    while True:
        if (of := name) is not None:
            if (own or (not (x is not None))):
                gives__1811 = of
                break
        gives__1811 = text__2(b'what is behind a *T, with no mut,')
        break
        break
    what = gives__1811
    return Error__12(0, error__17(e.at, b'% is not to be changed', what))


# steps.sk:941
def put__20(k, place, v, at):
    tried__26 = isHolding__1(k.p, place.t)
    got__1812 = value__5(tried__26)
    if got__1812 is None:
        return Error__1(0, error__6(tried__26))
    if (not got__1812):
        return Error__1(1, ())
    of = place
    while True:
        u__1813 = of.is_
        t__1814 = ((u__1813.v__ if u__1813.tag__ == 32 else None) is not None)
        if not t__1814:
            u__1815 = of.is_
            t__1814 = ((u__1815.v__ if u__1815.tag__ == 37 else None) is not None)
        t__1816 = t__1814
        if not t__1816:
            u__1817 = of.is_
            t__1816 = ((u__1817.v__ if u__1817.tag__ == 38 else None) is not None)
        if not t__1816:
            break
        of = at__46(of.of, 0).v
        tried__27 = ended__3(k, of.t, v, at)
        got__1818 = value__1(tried__27)
        if got__1818 is None:
            return Error__1(0, error__1(tried__27))
    if (root := place.root) is not None:
        add__14(root.holds, v.holds)
        what = filled__1(b'in %', all__2(root.name))
        lasts__1(k, v.holds, (n__ if -2147483648 <= (n__ := root.depth) <= 2147483647 else over__()), at, what, place.t)
    elif isMaking__1(k, place):
        lasts__1(k, v.holds, 0, at, text__2(b'in what construct makes'), place.t)
    else:
        lasts__1(k, v.holds, -1, at, text__2(b'kept behind a pointer'), place.t)
    return Error__1(1, ())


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


# typed.sk:935
def asAct__11(of, at):
    return Act__1(at, Do__1(13, of.copy__()))


# steps.sk:879
def change__1(k, place, op_, of, at):
    u__1819 = place.is_
    if (bits := (u__1819.v__ if u__1819.tag__ == 36 else None)) is not None:
        return Error__38(0, error__17(at, b'% is some bits: it is given what it is by =', bits))
    tried__1124 = numeric__1(place, at)
    got__1820 = value__13(tried__1124)
    if got__1820 is None:
        return Error__38(0, error__16(tried__1124))
    got__1820
    t = place.t
    op = text__1(part__(all__2(op_), 0, (n__ if 0 <= (n__ := all__2(op_).n - 1) else over__())))
    shifts = (is__2(op, b'<<') or is__2(op, b'>>'))
    tried__1125 = numeric__1(of, at)
    got__1821 = value__13(tried__1125)
    if got__1821 is None:
        return Error__38(0, error__16(tried__1125))
    v = got__1821
    while True:
        if shifts:
            tried__1126 = concrete__1(k, v)
            got__1823 = value__13(tried__1126)
            if got__1823 is None:
                return Error__38(0, error__16(tried__1126))
            gives__1822 = got__1823
            break
        else:
            tried__1127 = given__1(k, v, t, v.at)
            got__1824 = value__13(tried__1127)
            if got__1824 is None:
                return Error__38(0, error__16(tried__1127))
            gives__1822 = got__1824
            break
        break
    v = gives__1822
    if (n := copy__2(v.known)) is not None:
        wrong_ = ((n.below or (n.size >= t.count)) if shifts else (isZero__1(n.copy__()) and (is__2(op, b'/') or is__2(op, b'%'))))
        if wrong_:
            return Error__38(0, error__18(at, b'% % of a %', array__([op_, said__4(n.copy__()), said__5(t)])))
    return Error__38(1, asAct__16(DoChange__1(place, v, op), at))


# walk.sk:196
def valueOf__1(s):
    u__1825 = s.is_
    if (return_ := (u__1825.v__ if u__1825.tag__ == 7 else None)) is not None:
        return copy__1(return_.value)
    u__1826 = s.is_
    if (break_ := (u__1826.v__ if u__1826.tag__ == 5 else None)) is not None:
        return copy__1(break_.value)
    u__1827 = s.is_
    if (local := (u__1827.v__ if u__1827.tag__ == 10 else None)) is not None:
        return copy__1(local.value)
    u__1828 = s.is_
    if (yield_ := (u__1828.v__ if u__1828.tag__ == 6 else None)) is not None:
        return yield_.value.copy__()
    u__1829 = s.is_
    if (throw_ := (u__1829.v__ if u__1829.tag__ == 9 else None)) is not None:
        return throw_.value.copy__()
    u__1830 = s.is_
    if (names := (u__1830.v__ if u__1830.tag__ == 11 else None)) is not None:
        return names.value.copy__()
    u__1831 = s.is_
    if (assign := (u__1831.v__ if u__1831.tag__ == 12 else None)) is not None:
        return assign.value.copy__()
    u__1832 = s.is_
    if (say := (u__1832.v__ if u__1832.tag__ == 13 else None)) is not None:
        return say.value.copy__()
    return None


# steps.sk:1053
def aside__1(k, v, ahead):
    while True:
        if v.throws_:
            t = errorOf__1(v.t)
            tried__388 = sound__1(k.p, t, v.at)
            got__1834 = value__1(tried__388)
            if got__1834 is None:
                return Error__12(0, error__1(tried__388))
            gives__1833 = holding__1(with__1(asValue__1(kCaught__1(), t, v.at), v), v.holds)
            break
        else:
            u__1835 = v.is_
            if ((u__1835.v__ if u__1835.tag__ == 9 else None) is not None):
                return Error__12(1, v)
            elif v.place:
                tried__389 = address__1(v, v.at)
                got__1836 = value__13(tried__389)
                if got__1836 is None:
                    return Error__12(0, error__16(tried__389))
                gives__1833 = got__1836
                break
            else:
                gives__1833 = v
                break
        break
    of = gives__1833
    if (not isRecord__1(behind__1(of.t))):
        return Error__12(0, error__10(v.at, b'this neither throws nor may be none: there is no else'))
    k.count = (n__ if (n__ := k.count + 1) <= 4294967295 else over__())
    name = filled__1(b'asked__%', all__2(said__4(num__2(k.count))))
    x = variable__1(name, of.t, v.at, depth__2(k))
    x.number = k.count
    add__14(x.holds, of.holds)
    pushBack__19(ahead, asAct__2(DoLocal__1(x, of), v.at))
    got = holding__1(asValue__1(kLocal__1(x), x.t, v.at), holding__2(1, x))
    got.place = True
    got.changes = True
    got.root = x
    return Error__12(1, got)


# steps.sk:1103
def valueOf__2(k, x, at):
    tried__1128 = asks__1(k, b'value', x)
    got__1837 = value__29(tried__1128)
    if got__1837 is None:
        return Error__12(0, error__35(tried__1128))
    got_ = got__1837[0]
    got__1838 = got_
    if got__1838 is None:
        return Error__12(0, error__10(at, b'this neither throws nor may be none: there is no else'))
    got = got__1838
    if (((got.t.kind != 8) or got.throws_) or isYielding__1(got)):
        return Error__12(0, error__18(at, b'an else asks for a ?T, and this is a %: %', array__([said__5(got.t), said__3(callee___1(got).fn_)])))
    return Error__12(1, got)


# typed.sk:380
def kGot__1():
    got = VGot__1()
    return Kind__1(56, got.copy__())


class DoOtherwise__1(Thing__):
    __slots__ = ('value', 'body', 'then', 'got', 'cold',)
    things__ = {'body': 0}

    def __init__(self, value=None, body=None, then=None, got=None, cold=False):
        self.value = value
        self.body = Vec__37() if body is None else body
        self.then = then
        self.got = got
        self.cold = cold

    def copy__(self):
        return DoOtherwise__1(self.value, self.body.copy__(), copy__6(self.then), self.got, self.cold)

    def set__(self, x):
        self.value = x.value
        self.body.set__(x.body)
        self.then = x.then
        self.got = x.got
        self.cold = x.cold


# steps.sk:1141
def leaving__2(k, s, v, at):
    u__1839 = s.is_
    if (of := (u__1839.v__ if u__1839.tag__ == 5 else None)) is not None:
        t__1841 = k
        tried__945 = left__1(k, of, at)
        got__1840 = value__43(tried__945)
        if got__1840 is None:
            return Error__40(0, error__49(tried__945))
        t__1843 = t__1841
        t__1844 = got__1840
        tried__946 = some__1(v)
        got__1842 = value__13(tried__946)
        if got__1842 is None:
            return Error__40(0, error__16(tried__946))
        tried__947 = give__1(t__1843, t__1844, got__1842, at)
        got__1845 = value__31(tried__947)
        if got__1845 is None:
            return Error__40(0, error__37(tried__947))
        return Error__40(1, got__1845)
    u__1846 = s.is_
    if ((u__1846.v__ if u__1846.tag__ == 7 else None) is not None):
        tried__948 = gives__2(k, at)
        got__1847 = value__1(tried__948)
        if got__1847 is None:
            return Error__40(0, error__1(tried__948))
        t__1849 = k
        tried__949 = some__1(v)
        got__1848 = value__13(tried__949)
        if got__1848 is None:
            return Error__40(0, error__16(tried__949))
        tried__950 = returns__1(t__1849, got__1848, at)
        got__1850 = value__31(tried__950)
        if got__1850 is None:
            return Error__40(0, error__37(tried__950))
        return Error__40(1, got__1850)
    u__1851 = s.is_
    if ((u__1851.v__ if u__1851.tag__ == 6 else None) is not None):
        t__1853 = k
        tried__951 = some__1(v)
        got__1852 = value__13(tried__951)
        if got__1852 is None:
            return Error__40(0, error__16(tried__951))
        tried__952 = yields__1(t__1853, got__1852, at)
        got__1854 = value__31(tried__952)
        if got__1854 is None:
            return Error__40(0, error__37(tried__952))
        return Error__40(1, got__1854)
    u__1855 = s.is_
    if ((u__1855.v__ if u__1855.tag__ == 9 else None) is not None):
        t__1857 = k
        tried__953 = some__1(v)
        got__1856 = value__13(tried__953)
        if got__1856 is None:
            return Error__40(0, error__16(tried__953))
        tried__954 = throws___1(t__1857, got__1856, at)
        got__1858 = value__31(tried__954)
        if got__1858 is None:
            return Error__40(0, error__37(tried__954))
        return Error__40(1, got__1858)
    return Error__40(1, None)


# core.sk:22
def value__44(e):
    u__1859 = e
    got__1860 = None
    if u__1859.tag__ == 1:
        got__1860 = (u__1859.v__,)
        u__1859.set__(Error__40())
    return got__1860


# core.sk:26
def error__50(e):
    u__1861 = e
    got__1862 = (u__1861.v__ if u__1861.tag__ == 0 else None)
    if got__1862 is None:
        return 0
    return got__1862


# steps.sk:1118
def errorOf__2(k, x, at):
    tried__327 = asks__1(k, b'error', x)
    got__1863 = value__29(tried__327)
    if got__1863 is None:
        return Error__12(0, error__35(tried__327))
    got_ = got__1863[0]
    got__1864 = got_
    if got__1864 is None:
        return Error__12(0, error__17(at, b'a % says nothing of why there is none: it has no error()', said__5(behind__1(x.t))))
    got = got__1864
    if (got.throws_ or isYielding__1(got)):
        return Error__12(0, error__17(at, b'an else asks for an i32, and this is a %', said__3(callee___1(got).fn_)))
    return given__1(k, got, int__1(2), at)


# steps.sk:1197
def nameIn__1(s):
    u__1865 = s.is_
    if (names := (u__1865.v__ if u__1865.tag__ == 11 else None)) is not None:
        return at__22(names.names, 0).v.text
    u__1866 = s.is_
    if (local := (u__1866.v__ if u__1866.tag__ == 10 else None)) is not None:
        return local.name.text
    u__1867 = s.is_
    if (assign := (u__1867.v__ if u__1867.tag__ == 12 else None)) is not None:
        if is__2(assign.op, b'='):
            u__1868 = assign.to.is_
            if (name := (u__1868.v__ if u__1868.tag__ == 13 else None)) is not None:
                return name.name
    return text__2(b'value')


def copy__5(x):
    return None if x is None else x.copy__()


# typed.sk:953
def asAct__12(of, at):
    return Act__1(at, Do__1(16, of))


# steps.sk:1164
def afterElse__1(k, s, made):
    of = s.of
    at = of.first
    got = made.got
    u__1869 = of.is_
    if ((u__1869.v__ if u__1869.tag__ == 13 else None) is not None):
        return Error__1(1, ())
    tried__1129 = some__1(got)
    got__1870 = value__13(tried__1129)
    if got__1870 is None:
        return Error__1(0, error__16(tried__1129))
    got__1870
    u__1871 = of.is_
    if (names := (u__1871.v__ if u__1871.tag__ == 11 else None)) is not None:
        tried__1130 = apart__3(k, names, of.at, got)
        got__1872 = value__42(tried__1130)
        if got__1872 is None:
            return Error__1(0, error__48(tried__1130))
        made.then = got__1872
    u__1873 = of.is_
    if (local := (u__1873.v__ if u__1873.tag__ == 10 else None)) is not None:
        tried__1131 = typeOf__3(k.p, local.of, k.letters)
        got__1874 = value__7(tried__1131)
        if got__1874 is None:
            return Error__1(0, error__8(tried__1131))
        t = got__1874
        t__1876 = k
        t__1877 = of.at
        t__1878 = t
        tried__1132 = given__1(k, got, t, at)
        got__1875 = value__13(tried__1132)
        if got__1875 is None:
            return Error__1(0, error__16(tried__1132))
        tried__1133 = new___1(t__1876, t__1877, t__1878, got__1875)
        got__1879 = value__42(tried__1133)
        if got__1879 is None:
            return Error__1(0, error__48(tried__1133))
        made.then = got__1879
    u__1880 = of.is_
    if (x := (u__1880.v__ if u__1880.tag__ == 12 else None)) is not None:
        if (not is__2(x.op, b'=')):
            t__1882 = k
            tried__1134 = target__2(k, x.to)
            got__1881 = value__13(tried__1134)
            if got__1881 is None:
                return Error__1(0, error__16(tried__1134))
            tried__1135 = change__1(t__1882, got__1881, x.op, got, of.at)
            got__1883 = value__42(tried__1135)
            if got__1883 is None:
                return Error__1(0, error__48(tried__1135))
            made.then = got__1883
            return Error__1(1, ())
        u__1884 = x.to.is_
        if (name := (u__1884.v__ if u__1884.tag__ == 13 else None)) is not None:
            if (is__2(name.name, b'_') or isNew__1(k, name.name)):
                tried__1136 = new___1(k, x.to.at, got.t, got)
                got__1885 = value__42(tried__1136)
                if got__1885 is None:
                    return Error__1(0, error__48(tried__1136))
                made.then = got__1885
                return Error__1(1, ())
        tried__1137 = target__2(k, x.to)
        got__1886 = value__13(tried__1137)
        if got__1886 is None:
            return Error__1(0, error__16(tried__1137))
        place = got__1886
        tried__1138 = put__20(k, place, got, at)
        got__1887 = value__1(tried__1138)
        if got__1887 is None:
            return Error__1(0, error__1(tried__1138))
        tried__1139 = given__1(k, got, place.t, at)
        got__1888 = value__13(tried__1139)
        if got__1888 is None:
            return Error__1(0, error__16(tried__1139))
        v = got__1888
        made.then = asAct__11(DoAssign__1(place, v), at)
    return Error__1(1, ())


# typed.sk:899
def asAct__13(of, at):
    return Act__1(at, Do__1(7, of))


# vec.sk:11
def all__75(v):
    return part__(array__(v.items.a), 0, v.count)


# errors.sk:655
def value__45(e, v):
    is_ = v.is_
    u__1889 = is_
    if ((u__1889.v__ if u__1889.tag__ == 17 else None) is not None):
        return raised__1(e, at__70(v.of, 0).v, None, begun__1(v.at))
    u__1890 = is_
    if ((u__1890.v__ if u__1890.tag__ == 18 else None) is not None):
        return caught__1(e, v)
    u__1891 = is_
    if (x := (u__1891.v__ if u__1891.tag__ == 16 else None)) is not None:
        return later__2(e, x, v)
    tried__3 = parts__2(e, v)
    got__1892 = value__1(tried__3)
    if got__1892 is None:
        return Error__12(0, error__1(tried__3))
    u__1893 = is_
    if (x := (u__1893.v__ if u__1893.tag__ == 55 else None)) is not None:
        tried__4 = steps__1(e, x.body)
        got__1894 = value__1(tried__4)
        if got__1894 is None:
            return Error__12(0, error__1(tried__4))
    u__1895 = is_
    if (x := (u__1895.v__ if u__1895.tag__ == 5 else None)) is not None:
        if (not (x.fn_.of is not None)):
            tried__5 = function__2(e, x)
            got__1896 = value__1(tried__5)
            if got__1896 is None:
                return Error__12(0, error__1(tried__5))
    u__1897 = is_
    if (of_ := (u__1897.v__ if u__1897.tag__ == 14 else None)) is not None:
        says_ = orElse__5(of_.result, nothing__1())
        w = Thrower__1(throws_=of_.throws_, says=says_, gives=(errorOf__1(says_) if of_.throws_ else says_))
        of_.result = w.gives
        tried__6 = under__1(e, w, of_.body, of_.leaves, v.at)
        got__1898 = value__1(tried__6)
        if got__1898 is None:
            return Error__12(0, error__1(tried__6))
    u__1899 = is_
    if (x := (u__1899.v__ if u__1899.tag__ == 15 else None)) is not None:
        w = Thrower__1(says=nothing__1(), gives=nothing__1())
        tried__7 = under__1(e, w, x.steps, False, v.at)
        got__1900 = value__1(tried__7)
        if got__1900 is None:
            return Error__12(0, error__1(tried__7))
    return passed__1(e, v)


class DoEach__1(Thing__):
    __slots__ = ('named', 'of', 'body',)
    things__ = {'named': 0, 'body': 0}

    def __init__(self, named=None, of=None, body=None):
        self.named = Vec__36() if named is None else named
        self.of = of
        self.body = Vec__37() if body is None else body

    def copy__(self):
        return DoEach__1(self.named.copy__(), self.of, self.body.copy__())

    def set__(self, x):
        self.named.set__(x.named)
        self.of = x.of
        self.body.set__(x.body)


# errors.sk:168
def fly__2(e, values):
    for v in each__35(values):
        u__1901 = v.is_
        t__1902 = (not ((u__1901.v__ if u__1901.tag__ == 5 else None) is not None))
        if t__1902:
            tried__332 = flies__1(e, v.t)
            got__1903 = value__5(tried__332)
            if got__1903 is None:
                return Error__5(0, error__6(tried__332))
            t__1902 = got__1903
        if t__1902:
            return Error__5(1, True)
    return Error__5(1, False)


# errors.sk:440
def before__1(e, to_, at):
    was = local__1(e, b'was', int__1(6), at)
    pushBack__19(to_, asAct__2(DoLocal__1(was, counted__1(e, at)), at))
    return was


# errors.sk:480
def parts__2(e, v):
    for i in range(size__38(v.of)):
        tried__364 = value__45(e, at__70(v.of, i).v)
        got__1904 = value__13(tried__364)
        if got__1904 is None:
            return Error__1(0, error__16(tried__364))
        at__70(v.of, i).v = got__1904
    return Error__1(1, ())


# errors.sk:279
def there__2(x, at):
    return with__1(asValue__1(kAddress__1(), pointer__1(x.t, True), at), of__1(x, at))


# typed.sk:869
def asAct__14(of, at):
    return Act__1(at, Do__1(2, of))


# errors.sk:448
def after__2(e, was, first, to_, at):
    then = Vec__37()
    swap__(then, first, 0)
    if (mine := frame__2(e).mine) is not None:
        here_ = Vec__37()
        pushBack__19(here_, asAct__11(DoAssign__1(counted__1(e, at), of__1(was, at)), at))
        tried__28 = throws___2(e, of__1(mine, at), here_, at)
        got__1905 = value__1(tried__28)
        if got__1905 is None:
            return Error__1(0, error__1(tried__28))
        pushBack__19(then, when___1(differs__1(of__1(mine, at), number___1(0, at)), here_, at))
    tried__29 = zeros__1(e, then, at)
    got__1906 = value__1(tried__29)
    if got__1906 is None:
        return Error__1(0, error__1(tried__29))
    pushBack__19(to_, when___1(differs__1(counted__1(e, at), of__1(was, at)), then, at))
    return Error__1(1, ())


# errors.sk:270
def of__1(x, at):
    v = asValue__1(kLocal__1(x), x.t, at)
    v.place = True
    v.changes = True
    v.root = x
    return v


# errors.sk:413
def throws___2(e, why, to_, at):
    w = frame__2(e)
    if w.throws_:
        if (place := w.why) is not None:
            pushBack__19(to_, asAct__11(DoAssign__1(behind___1(place, at), why), at))
            pushBack__19(to_, asAct__1(DoReturn__1(None), at))
        else:
            pushBack__19(to_, asAct__1(DoReturn__1(wrong___1(w.gives, why, at)), at))
        return Error__1(1, ())
    mine = lands__1(e, at)
    pushBack__19(to_, asAct__11(DoAssign__1(of__1(mine, at), why), at))
    next_ = with__1(with__1(asValue__1(kWraps__1(text__2(b'+')), int__1(6), at), counted__1(e, at)), constant__1(num__1(1), int__1(6), at))
    pushBack__19(to_, asAct__11(DoAssign__1(counted__1(e, at), next_), at))
    tried__362 = zeros__1(e, to_, at)
    got__1907 = value__1(tried__362)
    if got__1907 is None:
        return Error__1(0, error__1(tried__362))
    return Error__1(1, ())


# errors.sk:347
def differs__1(a, b):
    return with__1(with__1(asValue__1(kCompare__1(text__2(b'!=')), boolean__1(), a.at), a), b)


# errors.sk:468
def when___1(test, then, at):
    made = DoIf__1(test=test, cold=True)
    swap__(made.then, then, 0)
    return asAct__4(made, at)


# errors.sk:230
def frame__2(e):
    return at__86(e.within, (n__ if 0 <= (n__ := size__62(e.within) - 1) else over__())).v


# errors.sk:867
def isPlain__1(v):
    u__1908 = v.is_
    t__1909 = ((u__1908.v__ if u__1908.tag__ == 52 else None) is not None)
    if not t__1909:
        u__1910 = v.is_
        t__1909 = ((u__1910.v__ if u__1910.tag__ == 54 else None) is not None)
    return t__1909


# typed.sk:190
def kCaught__1():
    return Kind__1(18, ())


# errors.sk:640
def caught__1(e, v):
    of_ = at__70(v.of, 0).v
    u__1911 = of_.is_
    t__1912 = ((u__1911.v__ if u__1911.tag__ == 50 else None) is not None)
    if not t__1912:
        u__1913 = of_.is_
        t__1912 = ((u__1913.v__ if u__1913.tag__ == 51 else None) is not None)
    if t__1912:
        return raised__1(e, of_, v.t, begun__1(v.at))
    tried__390 = parts__2(e, of_)
    got__1914 = value__1(tried__390)
    if got__1914 is None:
        return Error__12(0, error__1(tried__390))
    of_.t = v.t
    of_.throws_ = False
    return passed__1(e, of_)


class DoThrow__1(Thing__):
    __slots__ = ('value',)
    things__ = {}

    def __init__(self, value=None):
        self.value = value

    def copy__(self):
        return DoThrow__1(self.value)

    def set__(self, x):
        self.value = x.value


class DoNames__1(Thing__):
    __slots__ = ('named', 'value',)
    things__ = {'named': 0}

    def __init__(self, named=None, value=None):
        self.named = Vec__36() if named is None else named
        self.value = value

    def copy__(self):
        return DoNames__1(self.named.copy__(), self.value)

    def set__(self, x):
        self.named.set__(x.named)
        self.value = x.value


# typed.sk:929
def asAct__15(of, at):
    return Act__1(at, Do__1(12, of))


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


# typed.sk:941
def asAct__16(of, at):
    return Act__1(at, Do__1(14, of.copy__()))


# errors.sk:373
def begun__1(at):
    label = Label__1(used=True, giving=True)
    return Steps__1(at=at, label=label)


# errors.sk:552
def raised__1(e, v, caught_, s):
    tried__381 = parts__2(e, v)
    got__1915 = value__1(tried__381)
    if got__1915 is None:
        return Error__12(0, error__1(tried__381))
    says_ = v.t
    tried__382 = isOwner__1(e.p, says_)
    got__1916 = value__5(tried__382)
    if got__1916 is None:
        return Error__12(0, error__6(tried__382))
    owner = got__1916
    made = None
    held = None
    tried = v
    u__1917 = v.is_
    if (of_ := (u__1917.v__ if u__1917.tag__ == 50 else None)) is not None:
        x = local__1(e, b'made', says_, s.at)
        put__22(s, DoLocal__1(x, None))
        made = x
        tried = constructs__1(of_, there__2(x, s.at), v)
    u__1918 = v.is_
    if (of_ := (u__1918.v__ if u__1918.tag__ == 51 else None)) is not None:
        for i in range(size__38(v.of)):
            if (not isFixed__1(at__70(v.of, i).v)):
                at__70(v.of, i).v = of__1(aside__2(e, b'given', at__70(v.of, i).v, s), s.at)
        x = aside__2(e, b'made', asValue__1(kNew__1(VNew__1()), says_, s.at), s)
        made = x
        held = x
        tried = constructs__1(of_, of__1(x, s.at), v)
    tried.t = errorOf__1(tried.t)
    tried.throws_ = False
    of_ = local__1(e, b'tried', tried.t, s.at)
    tried__383 = done__2(e, tried, of_, held, s)
    got__1919 = value__1(tried__383)
    if got__1919 is None:
        return Error__12(0, error__1(tried__383))
    got = asValue__1(kGot__1(), says_, s.at)
    tried__384 = asks__2(e, of_, s.at)
    got__1920 = value__53(tried__384)
    if got__1920 is None:
        return Error__12(0, error__59(tried__384))
    asked = got__1920
    to_ = DoOtherwise__1(value=call__1(asked.value, there__2(of_, s.at)), got=got, cold=True)
    put__23(s, to_)
    if (x := held) is not None:
        tried__385 = deleted__1(e, x, to_.body, s.at)
        got__1921 = value__1(tried__385)
        if got__1921 is None:
            return Error__12(0, error__1(tried__385))
    why = call__1(asked.error, there__2(of_, s.at))
    if (t := caught_) is not None:
        none = asAct__9(DoBreak__1(label=s.label, value=wrong___1(t, why, s.at)), s.at)
        pushBack__19(to_.body, none.copy__())
    else:
        tried__386 = throws___2(e, why, to_.body, s.at)
        got__1922 = value__1(tried__386)
        if got__1922 is None:
            return Error__12(0, error__1(tried__386))
    if (x := made) is not None:
        tried__387 = moved__1(e, x, s.at)
        got__1923 = value__13(tried__387)
        if got__1923 is None:
            return Error__12(0, error__16(tried__387))
        gives_ = got__1923
        if (t := caught_) is not None:
            return Error__12(1, gives__3(s, right__1(t, gives_, s.at), False))
        return Error__12(1, gives__3(s, gives_, (not owner)))
    if (says_ is nothing__1()):
        return Error__12(1, v)
    if owner:
        to_.then = asAct__9(DoBreak__1(label=s.label, value=got), s.at)
        return Error__12(1, asValue__2(s, says_, False))
    return Error__12(1, gives__3(s, got, True))


# errors.sk:486
def isFlown__1(e, v):
    is_ = v.is_
    u__1924 = is_
    if (x := (u__1924.v__ if u__1924.tag__ == 52 else None)) is not None:
        t__1925 = (not x.fn_.foreign)
        if t__1925:
            tried__371 = fly__2(e, all__55(v.of))
            got__1926 = value__5(tried__371)
            if got__1926 is None:
                return Error__5(0, error__6(tried__371))
            t__1925 = got__1926
        return Error__5(1, t__1925)
    u__1927 = is_
    t__1928 = ((u__1927.v__ if u__1927.tag__ == 54 else None) is not None)
    if not t__1928:
        u__1929 = is_
        t__1928 = ((u__1929.v__ if u__1929.tag__ == 50 else None) is not None)
    t__1930 = t__1928
    if not t__1930:
        u__1931 = is_
        t__1930 = ((u__1931.v__ if u__1931.tag__ == 51 else None) is not None)
    if t__1930:
        return fly__2(e, all__55(v.of))
    return Error__5(1, False)


# errors.sk:500
def done__2(e, v, got, held, s):
    was = None
    tried__372 = isFlown__1(e, v)
    got__1932 = value__5(tried__372)
    if got__1932 is None:
        return Error__1(0, error__6(tried__372))
    if got__1932:
        was = before__1(e, s.of, s.at)
    if (x := got) is not None:
        put__22(s, DoLocal__1(x, v))
    else:
        put__24(s, DoSay__1(v))
    if (x := was) is not None:
        first = Vec__37()
        if (y := held) is not None:
            tried__373 = deleted__1(e, y, first, s.at)
            got__1933 = value__1(tried__373)
            if got__1933 is None:
                return Error__1(0, error__1(tried__373))
        if (y := got) is not None:
            u__1934 = v.is_
            if ((u__1934.v__ if u__1934.tag__ == 51 else None) is not None):
                tried__374 = deleted__1(e, y, first, s.at)
                got__1935 = value__1(tried__374)
                if got__1935 is None:
                    return Error__1(0, error__1(tried__374))
        tried__375 = after__2(e, x, first, s.of, s.at)
        got__1936 = value__1(tried__375)
        if got__1936 is None:
            return Error__1(0, error__1(tried__375))
    return Error__1(1, ())


class Steps__1(Thing__):
    __slots__ = ('at', 'label', 'of',)
    things__ = {'of': 0}

    def __init__(self, at=None, label=None, of=None):
        self.at = at
        self.label = label
        self.of = Vec__37() if of is None else of

    def copy__(self):
        return Steps__1(self.at, self.label, self.of.copy__())

    def set__(self, x):
        self.at = x.at
        self.label = x.label
        self.of.set__(x.of)


def copy__6(x):
    return None if x is None else x.copy__()


# errors.sk:733
def alone__1(e, s):
    all_ = Vec__37()
    tried__398 = step___2(e, s, s.at, all_)
    got__1937 = value__1(tried__398)
    if got__1937 is None:
        return Error__38(0, error__1(tried__398))
    if (size__47(all_) == 1):
        return Error__38(1, at__55(all_, 0).copy__())
    return Error__38(1, asAct__8(DoBlock__1(name=text__2(b'_'), label=None, body=taken__(all_, Vec__37(), 0)), s.at))


# vec.sk:11
def all__76(v):
    return part__(array__(v.items.a), 0, v.count)


# go.sk:64
def no__1(at, what, of):
    return error__22(at, filled__1(b'the Go has no %', all__2(filled__2(what, array__([of])))))


# vec.sk:110
def at__77(v, i):
    return (s__1938 := all__87(v)).a[s__1938.o + (n__ if (n__ := i) < s__1938.n else outside__(n__, s__1938.n))]


# vec.sk:7
def size__58(v):
    return v.count


# map.sk:102
def grow__60(m):
    count = max__1((n__ if (n__ := size__3(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__3(m.slots, count)
    for i in range(size__58(m.entries)):
        slot__15(m, at__77(m.entries, i).hash_, i)
    return ()


# map.sk:112
def slot__15(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__36(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__36(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())
    return ()


# vec.sk:67
def pushBack__48(v, item):
    if (v.count == room__50(v)):
        grow__65(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__1939 = item.copy__()
    (s__1940 := array__(v.items.a)).a[s__1940.o + (n__ if (n__ := v.count) < s__1940.n else outside__(n__, s__1940.n))].set__(t__1939)
    v.count = ((v.count + 1) & 4294967295)
    return ()


# go.sk:1379
def does__20(g, s):
    got__1941 = s.named
    if got__1941 is None:
        t__1943 = g
        tried__738 = go__1(g, s.test)
        got__1942 = value__3(tried__738)
        if got__1942 is None:
            return Error__1(0, error__3(tried__738))
        say__1(t__1943, b'if % {', got__1942)
        tried__739 = under__4(g, all__77(s.then), array__([]))
        got__1944 = value__1(tried__739)
        if got__1944 is None:
            return Error__1(0, error__1(tried__739))
        tried__740 = otherwise__2(g, s)
        got__1945 = value__1(tried__740)
        if got__1945 is None:
            return Error__1(0, error__1(tried__740))
        return Error__1(1, ())
    x = got__1941
    tried__741 = go__1(g, s.test)
    got__1946 = value__3(tried__741)
    if got__1946 is None:
        return Error__1(0, error__3(tried__741))
    of = got__1946
    tried__742 = target__3(g, x)
    got__1947 = value__3(tried__742)
    if got__1947 is None:
        return Error__1(0, error__3(tried__742))
    name = got__1947
    if (isNil__1(s.test.t) and (not is__2(name, b'_'))):
        say__4(g, b'if % := %; % != nil {', array__([name, of, name]))
    else:
        got = named__4(g, b'got')
        form = (b'if % := %; % != nil {' if isNil__1(s.test.t) else b'if % := %; %.ok {')
        say__4(g, form, array__([got, of, got]))
        form = (b'\t% = %.v' if is__2(name, b'_') else b'\t% := %.v')
        if (not isNil__1(s.test.t)):
            say__4(g, form, array__([name, got]))
    tried__743 = under__4(g, all__77(s.then), array__([x]))
    got__1948 = value__1(tried__743)
    if got__1948 is None:
        return Error__1(0, error__1(tried__743))
    tried__744 = otherwise__2(g, s)
    got__1949 = value__1(tried__744)
    if got__1949 is None:
        return Error__1(0, error__1(tried__744))
    return Error__1(1, ())


# go.sk:1416
def does__21(g, s):
    tried__745 = several__2(g, array__([s.low, s.high]))
    got__1950 = value__46(tried__745)
    if got__1950 is None:
        return Error__1(0, error__51(tried__745))
    two = got__1950
    tried__746 = target__3(g, s.named)
    got__1951 = value__3(tried__746)
    if got__1951 is None:
        return Error__1(0, error__3(tried__746))
    name = got__1951
    if is__2(name, b'_'):
        name = named__4(g, b'i')
    high = at__12(two.of, 1).v
    if (not isFixed__1(s.high)):
        end = named__4(g, b'end')
        say__4(g, b'for %, % := %, %; % < %; %++ {', array__([name, end, at__12(two.of, 0).v, high, name, end, name]))
    else:
        say__4(g, b'for % := %; % < %; %++ {', array__([name, at__12(two.of, 0).v, name, high, name]))
    tried__747 = under__4(g, all__77(s.body), array__([s.named]))
    got__1952 = value__1(tried__747)
    if got__1952 is None:
        return Error__1(0, error__1(tried__747))
    say__2(g, b'}')
    return Error__1(1, ())


# go.sk:1438
def does__22(g, s):
    tried__748 = go__1(g, s.of)
    got__1953 = value__3(tried__748)
    if got__1953 is None:
        return Error__1(0, error__3(tried__748))
    of = got__1953
    if (size__48(s.named) == 1):
        tried__749 = target__3(g, at__56(s.named, 0).v)
        got__1954 = value__3(tried__749)
        if got__1954 is None:
            return Error__1(0, error__3(tried__749))
        name = got__1954
        if is__2(name, b'_'):
            say__1(g, b'for range % {', of)
        else:
            say__4(g, b'for % := range % {', array__([name, of]))
    else:
        got = named__4(g, b'got')
        say__4(g, b'for % := range % {', array__([got, of]))
        say__1(g, b'\t_ = %', got)
        for i in range(size__48(s.named)):
            tried__750 = target__3(g, at__56(s.named, i).v)
            got__1955 = value__3(tried__750)
            if got__1955 is None:
                return Error__1(0, error__3(tried__750))
            name = got__1955
            if (not is__2(name, b'_')):
                say__4(g, b'\t% := %.a%', array__([name, got, said__4(num__2(i))]))
    tried__751 = under__4(g, all__77(s.body), all__64(s.named))
    got__1956 = value__1(tried__751)
    if got__1956 is None:
        return Error__1(0, error__1(tried__751))
    say__2(g, b'}')
    return Error__1(1, ())


# go.sk:1463
def does__23(g, s):
    got__1957 = s.test
    if got__1957 is None:
        say__2(g, b'for {')
        tried__752 = under__4(g, all__77(s.body), array__([]))
        got__1958 = value__1(tried__752)
        if got__1958 is None:
            return Error__1(0, error__1(tried__752))
        say__2(g, b'}')
        return Error__1(1, ())
    test = got__1957
    g.deep = (n__ if (n__ := g.deep + 1) <= 4294967295 else over__())
    tried__753 = piece__1(g, test)
    got__1959 = value__54(tried__753)
    if got__1959 is None:
        return Error__1(0, error__60(tried__753))
    of = got__1959
    g.deep = (n__ if 0 <= (n__ := g.deep - 1) else over__())
    last = is__2(s.word, b'do')
    if ((not last) and (not (size__5(of.lines) != 0))):
        say__1(g, b'for % {', of.text)
        tried__754 = under__4(g, all__77(s.body), array__([]))
        got__1960 = value__1(tried__754)
        if got__1960 is None:
            return Error__1(0, error__1(tried__754))
        say__2(g, b'}')
        return Error__1(1, ())
    say__2(g, b'for {')
    if last:
        tried__755 = under__4(g, all__77(s.body), array__([]))
        got__1961 = value__1(tried__755)
        if got__1961 is None:
            return Error__1(0, error__1(tried__755))
    append__7(g.lines, all__8(of.lines))
    say__1(g, b'\tif !% {', of.text)
    say__2(g, b'\t\tbreak')
    say__2(g, b'\t}')
    if (not last):
        tried__756 = under__4(g, all__77(s.body), array__([]))
        got__1962 = value__1(tried__756)
        if got__1962 is None:
            return Error__1(0, error__1(tried__756))
    say__2(g, b'}')
    return Error__1(1, ())


# go.sk:1497
def does__24(g, s):
    say__2(g, b'{')
    tried__757 = under__4(g, all__77(s.body), array__([]))
    got__1963 = value__1(tried__757)
    if got__1963 is None:
        return Error__1(0, error__1(tried__757))
    say__2(g, b'}')
    tried__758 = steps__3(g, all__77(s.steps))
    got__1964 = value__1(tried__758)
    if got__1964 is None:
        return Error__1(0, error__1(tried__758))
    return Error__1(1, ())


# go.sk:1504
def does__25(g, s):
    tried__759 = blockOf__1(g, s)
    got__1965 = value__1(tried__759)
    if got__1965 is None:
        return Error__1(0, error__1(tried__759))
    return Error__1(1, ())


# go.sk:1524
def does__26(g, s):
    label = s.label
    if (v := s.value) is not None:
        if (into := label.into) is not None:
            if (t := label.t) is not None:
                while True:
                    if isNumber__1(v):
                        gives__1966 = numbered__1(v, t)
                        break
                    else:
                        gives__1966 = v
                        break
                    break
                of = gives__1966
                t__1969 = g
                t__1968 = into
                tried__760 = go__1(g, of)
                got__1967 = value__3(tried__760)
                if got__1967 is None:
                    return Error__1(0, error__3(tried__760))
                say__4(t__1969, b'% = %', array__([t__1968, got__1967]))
    got__1970 = label.called
    if got__1970 is None:
        fatal__1(b'shiton: a break of no block')
    name = got__1970
    say__1(g, b'break %', name)
    return Error__1(1, ())


# go.sk:1539
def does__27(g, s):
    t__1972 = g
    tried__761 = go__1(g, s.value)
    got__1971 = value__3(tried__761)
    if got__1971 is None:
        return Error__1(0, error__3(tried__761))
    say__1(t__1972, b'if !yield__(%) {', got__1971)
    say__2(g, b'\treturn')
    say__2(g, b'}')
    return Error__1(1, ())


# go.sk:1545
def does__28(g, s):
    if (v := s.value) is not None:
        t__1974 = g
        tried__762 = go__1(g, v)
        got__1973 = value__3(tried__762)
        if got__1973 is None:
            return Error__1(0, error__3(tried__762))
        say__1(t__1974, b'return %', got__1973)
    elif g.yielding:
        say__2(g, b'return')
    else:
        say__2(g, b'return struct{}{}')
    return Error__1(1, ())


# go.sk:1554
def does__29(g, s):
    if (s.value.t.kind == 19):
        t__1976 = g
        tried__763 = go__1(g, s.value)
        got__1975 = value__3(tried__763)
        if got__1975 is None:
            return Error__1(0, error__3(tried__763))
        say__3(t__1976, got__1975)
        say__2(g, b'return')
    else:
        t__1978 = g
        tried__764 = go__1(g, s.value)
        got__1977 = value__3(tried__764)
        if got__1977 is None:
            return Error__1(0, error__3(tried__764))
        say__1(t__1978, b'return %', got__1977)
    return Error__1(1, ())


# go.sk:1562
def does__30(unread__1979, unread__1980):
    fatal__1(b'shiton: a throw, in Go')


# go.sk:1291
def does__31(g, s):
    x = s.named
    pushBack__10(g.fresh, x)
    if (v := s.value) is not None:
        tried__724 = go__1(g, v)
        got__1981 = value__3(tried__724)
        if got__1981 is None:
            return Error__1(0, error__3(tried__724))
        of = got__1981
        tried__725 = target__3(g, x)
        got__1982 = value__3(tried__725)
        if got__1982 is None:
            return Error__1(0, error__3(tried__725))
        name = got__1982
        say__4(g, (b'% = %' if is__2(name, b'_') else b'% := %'), array__([name, of]))
    else:
        t__1986 = g
        tried__726 = target__3(g, x)
        got__1983 = value__3(tried__726)
        if got__1983 is None:
            return Error__1(0, error__3(tried__726))
        t__1985 = got__1983
        tried__727 = goType__1(g, x.t)
        got__1984 = value__3(tried__727)
        if got__1984 is None:
            return Error__1(0, error__3(tried__727))
        say__4(t__1986, b'var % %', array__([t__1985, got__1984]))
    if (x.t.kind == 10):
        say__1(g, b'_ = %', local__2(g, x))
    return Error__1(1, ())


# go.sk:1307
def does__32(g, s):
    t__1988 = g
    tried__728 = go__1(g, s.value)
    got__1987 = value__3(tried__728)
    if got__1987 is None:
        return Error__1(0, error__3(tried__728))
    got = kept__2(t__1988, got__1987)
    for i in range(size__48(s.named)):
        x = at__56(s.named, i).v
        tried__729 = target__3(g, x)
        got__1989 = value__3(tried__729)
        if got__1989 is None:
            return Error__1(0, error__3(tried__729))
        name = got__1989
        if (not is__2(name, b'_')):
            say__4(g, b'% := %.a%', array__([name, got, said__4(num__2(i))]))
        pushBack__10(g.fresh, x)
    return Error__1(1, ())


# go.sk:1321
def does__33(g, s):
    place = s.to
    tried__730 = ends__3(g.p, place.t)
    got__1990 = value__5(tried__730)
    if got__1990 is None:
        return Error__1(0, error__6(tried__730))
    ends_ = got__1990
    tried__731 = go__1(g, s.value)
    got__1991 = value__3(tried__731)
    if got__1991 is None:
        return Error__1(0, error__3(tried__731))
    v = got__1991
    tried__732 = piece__1(g, place)
    got__1992 = value__54(tried__732)
    if got__1992 is None:
        return Error__1(0, error__60(tried__732))
    to_ = got__1992
    if (((ends_ or ((size__5(to_.lines) != 0) and (not isFixed__1(s.value)))) or ((not isQuiet__1(place)) and (not isStill__1(s.value)))) or ((not isQuiet__1(s.value)) and (not isStillThere__1(place)))):
        v = kept__2(g, v)
    append__7(g.lines, all__8(to_.lines))
    if ends_:
        say__4(g, b'%(&%)', array__([ender__1(g, place.t), to_.text]))
    say__4(g, b'% = %', array__([to_.text, v]))
    return Error__1(1, ())


# go.sk:1343
def does__34(g, s):
    place = s.to
    tried__733 = go__1(g, s.value)
    got__1993 = value__3(tried__733)
    if got__1993 is None:
        return Error__1(0, error__3(tried__733))
    by = got__1993
    if (not isQuiet__1(s.value)):
        by = kept__2(g, by)
    tried__734 = piece__1(g, place)
    got__1994 = value__54(tried__734)
    if got__1994 is None:
        return Error__1(0, error__60(tried__734))
    to_ = got__1994
    if ((size__5(to_.lines) != 0) and (not isFixed__1(s.value))):
        by = kept__2(g, by)
    append__7(g.lines, all__8(to_.lines))
    name = to_.text
    t__1995 = (not isQuiet__1(place))
    if not t__1995:
        u__1996 = place.is_
        t__1995 = ((u__1996.v__ if u__1996.tag__ == 37 else None) is not None)
    if t__1995:
        name = filled__2(b'(*%)', array__([kept__2(g, filled__2(b'&%', array__([name])))]))
    t__1999 = g
    t__1998 = name
    tried__735 = worked__2(g, s.op, place.t, name, by, s.value)
    got__1997 = value__3(tried__735)
    if got__1997 is None:
        return Error__1(0, error__3(tried__735))
    say__4(t__1999, b'% = %', array__([t__1998, got__1997]))
    return Error__1(1, ())


# go.sk:1364
def does__35(g, s):
    t = s.value.t
    tried__736 = go__1(g, s.value)
    got__2000 = value__3(tried__736)
    if got__2000 is None:
        return Error__1(0, error__3(tried__736))
    of = got__2000
    t__2001 = (t.kind == 19)
    if not t__2001:
        u__2002 = s.value.is_
        t__2001 = (((u__2002.v__ if u__2002.tag__ == 54 else None) is not None) and (iterated__1(at__70(s.value.of, 0).v.t) is not None))
    if t__2001:
        say__3(g, of)
    else:
        tried__737 = ends__3(g.p, t)
        got__2003 = value__5(tried__737)
        if got__2003 is None:
            return Error__1(0, error__6(tried__737))
        if got__2003:
            say__4(g, b'%(&%)', array__([ender__1(g, t), kept__2(g, of)]))
        else:
            say__1(g, b'_ = %', of)
    return Error__1(1, ())


# go.sk:1567
def does__36(g, s):
    t = s.value.t
    t__2005 = g
    tried__765 = go__1(g, s.value)
    got__2004 = value__3(tried__765)
    if got__2004 is None:
        return Error__1(0, error__3(tried__765))
    got = kept__2(t__2005, got__2004)
    u__2006 = s.got.is_
    got__2007 = (u__2006.v__ if u__2006.tag__ == 56 else None)
    if got__2007 is None:
        fatal__1(b'shiton: an else of nothing')
    told = got__2007
    told.text = (got if isNil__1(t) else filled__2(b'%.v', array__([got])))
    say__1(g, (b'if % == nil {' if isNil__1(t) else b'if !%.ok {'), got)
    tried__766 = under__4(g, all__77(s.body), array__([]))
    got__2008 = value__1(tried__766)
    if got__2008 is None:
        return Error__1(0, error__1(tried__766))
    say__2(g, b'}')
    if (then := copy__6(s.then)) is not None:
        tried__767 = does__2(g, then)
        got__2009 = value__1(tried__767)
        if got__2009 is None:
            return Error__1(0, error__1(tried__767))
    else:
        tried__768 = ends__3(g.p, t)
        got__2010 = value__5(tried__768)
        if got__2010 is None:
            return Error__1(0, error__6(tried__768))
        if got__2010:
            say__4(g, b'%(&%)', array__([ender__1(g, t), got]))
    return Error__1(1, ())


# python.sk:322
def box__20(y, v):
    is_ = v.is_
    u__2011 = is_
    if ((u__2011.v__ if u__2011.tag__ == 39 else None) is not None):
        u__2012 = at__70(v.of, 0).v.is_
        if (x := (u__2012.v__ if u__2012.tag__ == 9 else None)) is not None:
            if (not isThing__1(x.t)):
                x.boxed = True
    for x in each__18(v.of):
        box__20(y, x)
    u__2013 = is_
    if (x := (u__2013.v__ if u__2013.tag__ == 14 else None)) is not None:
        box__1(y, all__26(x.body))
    u__2014 = is_
    if (x := (u__2014.v__ if u__2014.tag__ == 15 else None)) is not None:
        box__1(y, all__26(x.steps))
    u__2015 = is_
    if (x := (u__2015.v__ if u__2015.tag__ == 55 else None)) is not None:
        box__1(y, all__26(x.body))
    u__2016 = is_
    if (x := (u__2016.v__ if u__2016.tag__ == 16 else None)) is not None:
        box__20(y, x)
    return ()


# vec.sk:11
def all__77(v):
    return part__(array__(v.items.a), 0, v.count)


# python.sk:344
def box__21(y, v):
    if (x := v) is not None:
        box__20(y, x)
    return ()


# python.sk:1506
def conditional__1(y, s, word):
    t = s.test.t
    if (x := s.named) is not None:
        if isDouble__1(t):
            t__2018 = y
            tried__1069 = given__5(y, s.test)
            got__2017 = value__3(tried__1069)
            if got__2017 is None:
                return Error__1(0, error__3(tried__1069))
            got = kept__1(t__2018, got__2017, b'got')
            say__7(y, b'if % is not None:', got)
            say__6(y, b'    % = %[0]', array__([target__1(y, x), got]))
        else:
            tried__1070 = given__5(y, s.test)
            got__2019 = value__3(tried__1070)
            if got__2019 is None:
                return Error__1(0, error__3(tried__1070))
            of = got__2019
            say__6(y, b'% (% := %) is not None:', array__([text__2(word), target__1(y, x), of]))
        tried__1071 = under__3(y, all__77(s.then), array__([x]))
        got__2020 = value__1(tried__1071)
        if got__2020 is None:
            return Error__1(0, error__1(tried__1071))
    else:
        t__2023 = y
        t__2022 = text__2(word)
        tried__1072 = py__1(y, s.test)
        got__2021 = value__3(tried__1072)
        if got__2021 is None:
            return Error__1(0, error__3(tried__1072))
        say__6(t__2023, b'% %:', array__([t__2022, got__2021]))
        tried__1073 = under__3(y, all__77(s.then), array__([]))
        got__2024 = value__1(tried__1073)
        if got__2024 is None:
            return Error__1(0, error__1(tried__1073))
    if (not (size__47(s.other) != 0)):
        return Error__1(1, ())
    if (size__47(s.other) == 1):
        u__2025 = at__87(s.other, 0).is_
        if (other := (u__2025.v__ if u__2025.tag__ == 0 else None)) is not None:
            if (not hasSteps__1(other.test)):
                if ((other.named is None) or (not isDouble__1(other.test.t))):
                    tried__1074 = conditional__1(y, other, b'elif')
                    got__2026 = value__1(tried__1074)
                    if got__2026 is None:
                        return Error__1(0, error__1(tried__1074))
                    return Error__1(1, ())
    say__5(y, b'else:')
    tried__1075 = under__3(y, all__77(s.other), array__([]))
    got__2027 = value__1(tried__1075)
    if got__2027 is None:
        return Error__1(0, error__1(tried__1075))
    return Error__1(1, ())


# python.sk:459
def several__1(y, values):
    return several__3(y, values, False)


# core.sk:22
def value__46(e):
    u__2028 = e
    got__2029 = None
    if u__2028.tag__ == 1:
        got__2029 = u__2028.v__
        u__2028.set__(Error__41())
    return got__2029


# core.sk:26
def error__51(e):
    u__2030 = e
    got__2031 = (u__2030.v__ if u__2030.tag__ == 0 else None)
    if got__2031 is None:
        return 0
    return got__2031


class Texts__1(Thing__):
    __slots__ = ('of',)
    things__ = {'of': 0}

    def __init__(self, of=None):
        self.of = Vec__2() if of is None else of

    def copy__(self):
        return Texts__1(self.of.copy__())

    def set__(self, x):
        self.of.set__(x.of)


# python.sk:1541
def level__1(y, head, label, steps, vars_, first, last):
    level_ = Level__1(label=label)
    was = Vec__2()
    swap__(was, y.lines, 0)
    say__8(y, head)
    pushBack__54(y.frame.levels, level_)
    y.deep = (n__ if (n__ := y.deep + 1) <= 4294967295 else over__())
    before = size__5(y.lines)
    if (test := first) is not None:
        tried__1076 = leaves__1(y, test)
        got__2032 = value__1(tried__1076)
        if got__2032 is None:
            return Error__1(0, error__1(tried__1076))
    tried__1077 = within__2(y, steps, vars_)
    got__2033 = value__1(tried__1077)
    if got__2033 is None:
        return Error__1(0, error__1(tried__1077))
    if (test := last) is not None:
        tried__1078 = leaves__1(y, test)
        got__2034 = value__1(tried__1078)
        if got__2034 is None:
            return Error__1(0, error__1(tried__1078))
    if (label is not None):
        say__5(y, b'break')
    if (size__5(y.lines) == before):
        say__5(y, b'pass')
    y.deep = (n__ if 0 <= (n__ := y.deep - 1) else over__())
    pop__9(y.frame.levels)
    swap__(was, y.lines, 0)
    if (out := level_.out) is not None:
        say__7(y, b'% = False', out)
    append__7(y.lines, all__8(was))
    for name in each__3(level_.through):
        say__7(y, b'if %:', name)
        say__5(y, b'    break')
    return Error__1(1, ())


# python.sk:413
def py__1(y, v):
    got__2035 = copy__2(v.known)
    if got__2035 is None:
        return written__1(y, v.is_, v)
    n = got__2035
    if (v.t.kind == 2):
        return Error__3(1, text__2((b'False' if isZero__1(n.copy__()) else b'True')))
    return Error__3(1, said__4(n.copy__()))


# python.sk:284
def hasSteps__1(v):
    is_ = v.is_
    u__2036 = is_
    t__2037 = ((u__2036.v__ if u__2036.tag__ == 14 else None) is not None)
    if not t__2037:
        u__2038 = is_
        t__2037 = ((u__2038.v__ if u__2038.tag__ == 15 else None) is not None)
    t__2039 = t__2037
    if not t__2039:
        u__2040 = is_
        t__2039 = ((u__2040.v__ if u__2040.tag__ == 55 else None) is not None)
    t__2041 = t__2039
    if not t__2041:
        u__2042 = is_
        t__2041 = ((u__2042.v__ if u__2042.tag__ == 33 else None) is not None)
    t__2043 = t__2041
    if not t__2043:
        u__2044 = is_
        t__2043 = ((u__2044.v__ if u__2044.tag__ == 34 else None) is not None)
    t__2045 = t__2043
    if not t__2045:
        u__2046 = is_
        t__2045 = ((u__2046.v__ if u__2046.tag__ == 35 else None) is not None)
    if t__2045:
        return True
    u__2047 = is_
    if (x := (u__2047.v__ if u__2047.tag__ == 16 else None)) is not None:
        return hasSteps__1(x)
    for x in each__18(v.of):
        if hasSteps__1(x):
            return True
    return False


# python.sk:423
def given__5(y, v):
    tried__256 = py__1(y, v)
    got__2048 = value__3(tried__256)
    if got__2048 is None:
        return Error__3(0, error__3(tried__256))
    of = got__2048
    if v.place:
        return another__1(y, v.t, of)
    return Error__3(1, of)


# vec.sk:7
def size__59(v):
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


# vec.sk:110
def at__78(v, i):
    return item__(all__88(v), i)


# python.sk:595
def put__21(all_, name):
    for x in each__3(all_):
        if same__2(x, name):
            return ()
    pushBack__2(all_, name)
    return ()


# out.sk:59
def isIdle__1(v):
    is_ = v.is_
    u__2049 = is_
    t__2050 = ((u__2049.v__ if u__2049.tag__ == 23 else None) is not None)
    if not t__2050:
        u__2051 = is_
        t__2050 = ((u__2051.v__ if u__2051.tag__ == 47 else None) is not None)
    t__2052 = t__2050
    if not t__2052:
        u__2053 = is_
        t__2052 = ((u__2053.v__ if u__2053.tag__ == 48 else None) is not None)
    t__2054 = t__2052
    if not t__2054:
        u__2055 = is_
        t__2054 = ((u__2055.v__ if u__2055.tag__ == 43 else None) is not None)
    t__2056 = t__2054
    if not t__2056:
        u__2057 = is_
        t__2056 = ((u__2057.v__ if u__2057.tag__ == 44 else None) is not None)
    t__2058 = t__2056
    if not t__2058:
        u__2059 = is_
        t__2058 = ((u__2059.v__ if u__2059.tag__ == 14 else None) is not None)
    t__2060 = t__2058
    if not t__2060:
        u__2061 = is_
        t__2060 = ((u__2061.v__ if u__2061.tag__ == 15 else None) is not None)
    t__2062 = t__2060
    if not t__2062:
        u__2063 = is_
        t__2062 = ((u__2063.v__ if u__2063.tag__ == 7 else None) is not None)
    t__2064 = t__2062
    if not t__2064:
        u__2065 = is_
        t__2064 = ((u__2065.v__ if u__2065.tag__ == 36 else None) is not None)
    if t__2064:
        return False
    if (not isQuiet__1(v)):
        return False
    return areIdle__1(all__55(v.of))


# python.sk:463
def kept__1(y, what, name):
    name_ = named__3(y, name)
    say__6(y, b'% = %', array__([name_, what]))
    return name_


# python.sk:306
def hasIndex__1(v):
    u__2066 = v.is_
    if ((u__2066.v__ if u__2066.tag__ == 37 else None) is not None):
        return True
    for x in each__18(v.of):
        if hasIndex__1(x):
            return True
    return False


# python.sk:703
def whereIs__1(y, of):
    is_ = of.is_
    if isThing__1(of.t):
        return py__1(y, of)
    u__2067 = is_
    if (x := (u__2067.v__ if u__2067.tag__ == 9 else None)) is not None:
        return Error__3(1, own__2(y, x.name))
    u__2068 = is_
    if (x := (u__2068.v__ if u__2068.tag__ == 10 else None)) is not None:
        tried__1065 = py__1(y, of)
        got__2069 = value__3(tried__1065)
        if got__2069 is None:
            return Error__3(0, error__3(tried__1065))
        got__2069
        return Error__3(1, filled__2(b"Field__(G__, '%')", array__([own__2(y, x.name)])))
    u__2070 = is_
    if (x := (u__2070.v__ if u__2070.tag__ == 32 else None)) is not None:
        tried__1066 = class__1(y, at__70(of.of, 0).v.t)
        got__2071 = value__3(tried__1066)
        if got__2071 is None:
            return Error__3(0, error__3(tried__1066))
        got__2071
        tried__1067 = py__1(y, at__70(of.of, 0).v)
        got__2072 = value__3(tried__1067)
        if got__2072 is None:
            return Error__3(0, error__3(tried__1067))
        return Error__3(1, filled__2(b"Field__(%, '%')", array__([got__2072, own__2(y, x)])))
    u__2073 = is_
    if ((u__2073.v__ if u__2073.tag__ == 38 else None) is not None):
        return py__1(y, at__70(of.of, 0).v)
    u__2074 = is_
    if ((u__2074.v__ if u__2074.tag__ == 37 else None) is not None):
        tried__1068 = several__3(y, all__67(of.of), True)
        got__2075 = value__46(tried__1068)
        if got__2075 is None:
            return Error__3(0, error__51(tried__1068))
        two = got__2075
        if (at__70(of.of, 0).v.t.kind == 9):
            return Error__3(1, filled__2(b'item__(%, %)', array__([at__12(two.of, 0).v, at__12(two.of, 1).v])))
        return Error__3(1, filled__2(b'Item__(%, %)', array__([at__12(two.of, 0).v, within__3(at__12(two.of, 1).v, of)])))
    return Error__3(0, error__10(of.at, b'the Python has no pointer to that'))


# python.sk:815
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


# python.sk:1356
def under__3(y, steps, vars_):
    y.deep = (n__ if (n__ := y.deep + 1) <= 4294967295 else over__())
    before = size__5(y.lines)
    tried__352 = within__2(y, steps, vars_)
    got__2076 = value__1(tried__352)
    if got__2076 is None:
        return Error__1(0, error__1(tried__352))
    if (size__5(y.lines) == before):
        say__5(y, b'pass')
    y.deep = (n__ if 0 <= (n__ := y.deep - 1) else over__())
    return Error__1(1, ())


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
def pushBack__49(v, item):
    if (v.count == room__51(v)):
        grow__66(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__2077 = item.copy__()
    (s__2078 := array__(v.items.a)).a[s__2078.o + (n__ if (n__ := v.count) < s__2078.n else outside__(n__, s__2078.n))].set__(t__2077)
    v.count = ((v.count + 1) & 4294967295)
    return ()


# vec.sk:86
def pop__8(v):
    if (not (v.count != 0)):
        return None
    v.count = (n__ if 0 <= (n__ := v.count - 1) else over__())
    return (s__2079 := array__(v.items.a)).a[s__2079.o + (n__ if (n__ := v.count) < s__2079.n else outside__(n__, s__2079.n))].copy__()


class Error__30(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        return Error__30(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


# parse.sk:1134
def tested__1(p, body):
    at = at__58(p.tokens, (n__ if 0 <= (n__ := p.i - 1) else over__())).v
    name = None
    if ((now__1(p).kind == 1) and says__1(ahead__1(p, 1), b'=')):
        tried__955 = name__1(p)
        got__2080 = value__17(tried__955)
        if got__2080 is None:
            return Error__28(0, error__25(tried__955))
        name = got__2080
        tried__956 = need__1(p, b'=')
        got__2081 = value__17(tried__956)
        if got__2081 is None:
            return Error__28(0, error__25(tried__956))
        got__2081
        if says__1(at, b'when'):
            return Error__28(0, error__10(at, b'a when names nothing: what it asks the compiler knows'))
    t__2083 = at.text
    t__2084 = name
    tried__957 = expression__1(p)
    got__2082 = value__9(tried__957)
    if got__2082 is None:
        return Error__28(0, error__13(tried__957))
    return Error__28(1, asStep__16(If__1(word=t__2083, name=t__2084, test=got__2082, body=body, other=None, otherwise=None), at, at))


# source.sk:62
def error__52(at, what, more, a):
    return error__23(at, what, bytesOf__(more), a)


# tree.sk:700
def asStep__11(of, at, first):
    return Step__1(at, first, StepIs__1(15, of.copy__()))


# tree.sk:284
def asExpr__16(of, at):
    return Expr__1(at, ExprIs__1(5, of))


# vec.sk:110
def at__79(v, i):
    return (s__2085 := all__89(v)).a[s__2085.o + (n__ if (n__ := i) < s__2085.n else outside__(n__, s__2085.n))]


# parse.sk:1178
def hasBody__1(s):
    u__2086 = s.is_
    t__2087 = ((u__2086.v__ if u__2086.tag__ == 0 else None) is not None)
    if not t__2087:
        u__2088 = s.is_
        t__2087 = ((u__2088.v__ if u__2088.tag__ == 1 else None) is not None)
    t__2089 = t__2087
    if not t__2089:
        u__2090 = s.is_
        t__2089 = ((u__2090.v__ if u__2090.tag__ == 2 else None) is not None)
    t__2091 = t__2089
    if not t__2091:
        u__2092 = s.is_
        t__2091 = ((u__2092.v__ if u__2092.tag__ == 3 else None) is not None)
    t__2093 = t__2091
    if not t__2093:
        u__2094 = s.is_
        t__2093 = ((u__2094.v__ if u__2094.tag__ == 4 else None) is not None)
    t__2095 = t__2093
    if not t__2095:
        u__2096 = s.is_
        t__2095 = ((u__2096.v__ if u__2096.tag__ == 14 else None) is not None)
    return t__2095


# tree.sk:616
def asStep__12(of, at, first):
    return Step__1(at, first, StepIs__1(1, of))


class Error__31(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        if self.tag__ == 1:
            return Error__31(1, self.v__.copy__())
        return Error__31(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


# parse.sk:1043
def around__1(p, name):
    i = size__49(p.blocks)
    while (i > p.others):
        i = (n__ if 0 <= (n__ := i - 1) else over__())
        if same__4(at__88(p.blocks, i).name, name):
            return at__88(p.blocks, i).copy__()
    return None


# vec.sk:110
def at__80(v, i):
    return (s__2097 := all__90(v)).a[s__2097.o + (n__ if (n__ := i) < s__2097.n else outside__(n__, s__2097.n))]


# tree.sk:640
def asStep__13(of, at, first):
    return Step__1(at, first, StepIs__1(5, of.copy__()))


# parse.sk:789
def ending__3(e):
    u__2098 = e.is_
    if (binary := (u__2098.v__ if u__2098.tag__ == 0 else None)) is not None:
        return ending__3(binary.right)
    u__2099 = e.is_
    if (unary := (u__2099.v__ if u__2099.tag__ == 1 else None)) is not None:
        return ending__3(unary.of)
    u__2100 = e.is_
    return (u__2100.v__ if u__2100.tag__ == 15 else None)


# tree.sk:694
def asStep__14(of, at, first):
    return Step__1(at, first, StepIs__1(14, of))


# vec.sk:113
def each__34(v):
    for i in range(size__50(v)):
        yield at__67(v, i).copy__()


# tree.sk:676
def asStep__15(of, at, first):
    return Step__1(at, first, StepIs__1(11, of))


# typed.sk:220
def kTruth__1():
    return Kind__1(24, ())


# check.sk:2116
def isRight__1(op, a, b):
    if is__2(op, b'=='):
        return same__7(a.copy__(), b.copy__())
    if is__2(op, b'!='):
        return (not same__7(a.copy__(), b.copy__()))
    if is__2(op, b'<'):
        return isLess__1(a.copy__(), b.copy__())
    if is__2(op, b'>'):
        return isLess__1(b.copy__(), a.copy__())
    if is__2(op, b'<='):
        return (not isLess__1(b.copy__(), a.copy__()))
    return (not isLess__1(a.copy__(), b.copy__()))


# typed.sk:235
def kCompare__1(op):
    return Kind__1(27, op)


class Error__32(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        if self.tag__ == 1:
            return Error__32(1, self.v__.copy__())
        return Error__32(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


# numbers.sk:113
def foldedIn__1(op, a, b, at, t):
    if is__2(op, b'+'):
        return Error__42(1, plus__1(a.copy__(), b.copy__()))
    if is__2(op, b'-'):
        return Error__42(1, plus__1(a.copy__(), minus__1(b.copy__())))
    if is__2(op, b'*'):
        return Error__42(1, times__1(a.copy__(), b.copy__()))
    if (is__2(op, b'/') or is__2(op, b'%')):
        if isZero__1(b.copy__()):
            return Error__42(0, error__10(at, b'a division by 0'))
        if is__2(op, b'/'):
            return Error__42(1, signed__1((a.below != b.below), (a.size // some__(b.size))))
        return Error__42(1, signed__1(a.below, (a.size % some__(b.size))))
    if (is__2(op, b'<<') or is__2(op, b'>>')):
        while True:
            if (of := t) is not None:
                gives__2101 = of.count
                break
            else:
                gives__2101 = 64
                break
            break
        width_ = gives__2101
        if (b.below or (b.size >= width_)):
            while True:
                if (of := t) is not None:
                    gives__2102 = said__5(of)
                    break
                else:
                    gives__2102 = text__2(b'number')
                    break
                break
            what = gives__2102
            return Error__42(0, error__18(at, b'a shift by % of a %', array__([said__4(b.copy__()), what])))
        by = (b.size & 4294967295)
        if is__2(op, b'<<'):
            return Error__42(1, times__1(a.copy__(), num__5(((1 << by__(by, 64)) & 18446744073709551615))))
        if a.below:
            return Error__42(1, signed__1(True, (n__ if (n__ := ((n__ if 0 <= (n__ := a.size - 1) else over__()) >> by__(by, 64)) + 1) <= 18446744073709551615 else over__())))
        return Error__42(1, num__5((a.size >> by__(by, 64))))
    x = bitsOf__1(a.copy__())
    y = bitsOf__1(b.copy__())
    if is__2(op, b'&'):
        return Error__42(1, ofBits__1((a.below and b.below), (x & y)))
    if is__2(op, b'|'):
        return Error__42(1, ofBits__1((a.below or b.below), (x | y)))
    return Error__42(1, ofBits__1((a.below != b.below), (x ^ y)))


# core.sk:22
def value__47(e):
    u__2103 = e
    got__2104 = None
    if u__2103.tag__ == 1:
        got__2104 = (u__2103.v__,)
        u__2103.set__(Error__42())
    return got__2104


# core.sk:26
def error__53(e):
    u__2105 = e
    got__2106 = (u__2105.v__ if u__2105.tag__ == 0 else None)
    if got__2106 is None:
        return 0
    return got__2106


class Error__33(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        if self.tag__ == 1:
            return Error__33(1, self.v__.copy__())
        return Error__33(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


# typed.sk:290
def kDeref__1():
    return Kind__1(38, ())


# program.sk:1678
def isClosed__1(p, t, at):
    if (not isRecord__1(t)):
        return Error__5(1, False)
    record = record__1(p, t.name)
    if same__2(record.at.path, at.path):
        return Error__5(1, False)
    tried__1052 = keptBy__1(p, record)
    got__2107 = value__30(tried__1052)
    if got__2107 is None:
        return Error__5(0, error__36(tried__1052))
    if (size__5(got__2107.names) != 0):
        return Error__5(1, True)
    for i in range(size__6(record.fields)):
        if (shape := copy__3(at__3(record.fields, i).said)) is not None:
            u__2108 = shape.is_
            if (named_ := (u__2108.v__ if u__2108.tag__ == 6 else None)) is not None:
                if is__2(named_.name, b'Array'):
                    return Error__5(1, True)
    return Error__5(1, False)


# typed.sk:270
def kVariantAt__1(tag):
    return Kind__1(34, tag)


# typed.sk:295
def kAddress__1():
    return Kind__1(39, ())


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
def all__78(v):
    return part__(array__(v.items.a), 0, v.count)


# check.sk:1459
def unplaced__1(k, v, e):
    tried__286 = saysOf__1(k, e)
    got__2109 = value__41(tried__286)
    if got__2109 is None:
        return Error__12(0, error__47(tried__286))
    says_ = got__2109
    params = Vec__1()
    for i in range(size__25(e.head.params)):
        if (name := at__25(e.head.params, i).name) is not None:
            got__2110 = at__28(says_.types, (n__ if (n__ := i + 1) <= 4294967295 else over__())).v
            if got__2110 is None:
                return Error__12(0, error__18(name, b'what is %? Nothing says it here: fn(%: T)', array__([name.text, name.text])))
            t = got__2110
            pushBack__1(params, t)
    throws_ = e.head.throws_
    while True:
        if (t := at__28(says_.types, 0).v) is not None:
            gives__2111 = t
            break
        else:
            tried__287 = lambda__1(k, v, e, all__12(params), None, throws_)
            got__2112 = value__13(tried__287)
            if got__2112 is None:
                return Error__12(0, error__16(tried__287))
            gives__2111 = to__1(got__2112.t)
            break
        break
    result = gives__2111
    return lambda__1(k, v, e, all__12(params), result, throws_)


# core.sk:182
def each__35(s):
    for i in range(s.n):
        yield s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))]


# typed.sk:305
def kCount__1():
    return Kind__1(41, ())


# check.sk:1820
def items__1(v, at):
    if (v.t.kind == 9):
        t = maybe__1(pointer__1(to__1(v.t), v.t.changes))
        return Error__12(1, holding__1(with__1(asValue__1(kItems__1(), t, at), v), v.holds))
    t = pointer__1(to__1(v.t), v.changes)
    t__2114 = with__1(asValue__1(kItems__1(), t, at), v)
    tried__312 = address__1(v, at)
    got__2113 = value__13(tried__312)
    if got__2113 is None:
        return Error__12(0, error__16(tried__312))
    return Error__12(1, holding__1(t__2114, got__2113.holds))


# typed.sk:265
def kVariant__1(tag):
    return Kind__1(33, tag)


# names.sk:532
def hasBits__1(l, name):
    for x in each__3(l.bits):
        if same__2(x, name):
            return True
    return False


# typed.sk:280
def kBits__1(name):
    return Kind__1(36, name)


# typed.sk:260
def kField__1(name):
    return Kind__1(32, name)


# calls.sk:670
def choice__2(k, name, at, fns, args, on, types):
    all_ = Vec__34()
    if (first := on) is not None:
        pushBack__43(all_, first)
    append__14(all_, args)
    fit = Vec__60()
    tried__147 = fitting__1(k, fns, all__67(all_), types, False, fit)
    got__2115 = value__1(tried__147)
    if got__2115 is None:
        return Error__43(0, error__1(tried__147))
    if ((on is not None) and (not (size__63(fit) != 0))):
        tried__148 = fitting__1(k, fns, all__67(all_), types, True, fit)
        got__2116 = value__1(tried__148)
        if got__2116 is None:
            return Error__43(0, error__1(tried__148))
    best = None
    count = 0
    for one_ in each__38(fit):
        least_ = True
        if (size__63(fit) > 1):
            for other in each__38(fit):
                if (not takesAll__1(k.p, other.f, one_.f)):
                    least_ = False
        if least_:
            best = one_
            count = (n__ if -2147483648 <= (n__ := count + 1) <= 2147483647 else over__())
    if (count != 1):
        tried__149 = unchosen__1(k, name, at, all__67(all_), (on is not None), (types.n != 0), fit, fns)
        got__2117 = value__1(tried__149)
        if got__2117 is None:
            return Error__43(0, error__1(tried__149))
    got__2118 = best
    if got__2118 is None:
        fatal__1(b'shiton: no function was chosen')
    got = got__2118
    tried__150 = inferred__1(k, got.f, all__67(got.values), got.letters)
    got__2119 = value__1(tried__150)
    if got__2119 is None:
        return Error__43(0, error__1(tried__150))
    given_ = Vec__34()
    for i in range(size__38(got.values)):
        v = at__70(got.values, i).v
        t = replaced__1(at__5(got.f.params, i).v, got.letters)
        t__2121 = given_
        tried__151 = given__2(k, v, t, v.at, got.f.fields)
        got__2120 = value__13(tried__151)
        if got__2120 is None:
            return Error__43(0, error__16(tried__151))
        pushBack__43(t__2121, got__2120)
    return Error__43(1, Choice__1(f=got.f, letters=got.letters, values=taken__(given_, Vec__34(), 0)))


# core.sk:22
def value__48(e):
    u__2122 = e
    got__2123 = None
    if u__2122.tag__ == 1:
        got__2123 = u__2122.v__
        u__2122.set__(Error__43())
    return got__2123


# core.sk:26
def error__54(e):
    u__2124 = e
    got__2125 = (u__2124.v__ if u__2124.tag__ == 0 else None)
    if got__2125 is None:
        return 0
    return got__2125


class Choice__1(Thing__):
    __slots__ = ('f', 'letters', 'values',)
    things__ = {'values': 0}

    def __init__(self, f=None, letters=None, values=None):
        self.f = f
        self.letters = letters
        self.values = Vec__34() if values is None else values

    def copy__(self):
        return Choice__1(self.f, self.letters, self.values.copy__())

    def set__(self, x):
        self.f = x.f
        self.letters = x.letters
        self.values.set__(x.values)


# calls.sk:792
def sure__1(k, f, letters, values, at):
    p = k.p
    for i in range(size__5(letters.names)):
        if (t := at__29(letters.types, i).v) is not None:
            name = at__7(letters.names, i).v
            into = 0
            for of in each__15(f.params):
                if mayChange__1(of, name):
                    into = (n__ if -2147483648 <= (n__ := into + 1) <= 2147483647 else over__())
            tried__160 = isFunctional__1(p, t)
            got__2126 = value__5(tried__160)
            if got__2126 is None:
                return Error__1(0, error__6(tried__160))
            if (got__2126 and (into != 0)):
                for j in range(values.n):
                    if says__3(at__26(f.params, j).v, name):
                        if ((into > 1) or (not mayChange__1(at__26(f.params, j).v, name))):
                            what = filled__1(b'kept by %', all__2(f.name))
                            lasts__1(k, values.a[values.o + (n__ if (n__ := j) < values.n else outside__(n__, values.n))].holds, -1, at, what, t)
    if (not f.foreign):
        return Error__1(1, ())
    for i in range(size__5(letters.names)):
        if (t := at__29(letters.types, i).v) is not None:
            name = at__7(letters.names, i).v
            writes = False
            for of in each__15(f.params):
                writes = (writes or mayChange__1(of, name))
            t__2127 = writes
            if t__2127:
                tried__161 = isShort__1(p, t)
                got__2128 = value__5(tried__161)
                if got__2128 is None:
                    return Error__1(0, error__6(tried__161))
                t__2127 = got__2128
            if (t__2127 and (not is__2(f.name, b'take'))):
                t__2132 = at
                t__2133 = array__([b"% would keep a %: a pointer is a parameter's or a ", b"local's, and %"])
                t__2130 = f.name
                t__2131 = said__5(t)
                tried__162 = why__1(p, t)
                got__2129 = value__3(tried__162)
                if got__2129 is None:
                    return Error__1(0, error__3(tried__162))
                return Error__1(0, error__20(t__2132, t__2133, array__([t__2130, t__2131, got__2129])))
            if (is__2(f.name, b'ref') or is__2(f.name, b'delete')):
                if (not has__3(p.refs, t)):
                    put__15(p.refs, t, at)
            if ((is__2(f.name, b'any') or is__2(f.name, b'as')) and (not lives__1(p, t))):
                return Error__1(0, error__17(at, b'an Any is of what new makes, and nothing makes % so', filled__1(b'a %', all__2(said__5(t)))))
            t__2134 = is__2(f.name, b'copy')
            if t__2134:
                tried__163 = isOwner__1(p, t)
                got__2135 = value__5(tried__163)
                if got__2135 is None:
                    return Error__1(0, error__6(tried__163))
                t__2134 = got__2135
            if t__2134:
                return Error__1(0, error__19(at, array__([b'a % is not copied: say where it is, &x, or take it from ', b'there, take(&x)']), said__5(t)))
            if is__2(f.name, b'take'):
                tried__164 = zeroed__1(p, t, at, text__2(b'take leaves zeros'))
                got__2136 = value__1(tried__164)
                if got__2136 is None:
                    return Error__1(0, error__1(tried__164))
    return Error__1(1, ())


# calls.sk:658
def derefed__1(v, at):
    return with__1(asValue__1(kDeref__1(), to__1(v.t), at), v)


# core.sk:160
def rest__7(s, off):
    return part__(s, off, (n__ if 0 <= (n__ := s.n - off) else over__()))


# calls.sk:296
def heldIn__1(k, all_):
    some_ = Vec__34()
    for v in each__35(all_):
        tried__121 = isHolding__1(k.p, v.t)
        got__2137 = value__5(tried__121)
        if got__2137 is None:
            return Error__44(0, error__6(tried__121))
        if got__2137:
            pushBack__43(some_, v)
    return Error__44(1, heldBy__1(all__67(some_)))


# core.sk:22
def value__49(e):
    u__2138 = e
    got__2139 = None
    if u__2138.tag__ == 1:
        got__2139 = (u__2138.v__,)
        u__2138.set__(Error__44())
    return got__2139


# core.sk:26
def error__55(e):
    u__2140 = e
    got__2141 = (u__2140.v__ if u__2140.tag__ == 0 else None)
    if got__2141 is None:
        return 0
    return got__2141


# typed.sk:360
def kCall__1(of):
    return Kind__1(52, of)


# typed.sk:370
def kThrough__1(name):
    return Kind__1(54, name)


# check.sk:1150
def ofC__2(k, name, at):
    names = k.p.names
    tried__269 = value__55(names, name, at)
    got__2142 = value__40(tried__269)
    if got__2142 is None:
        return Error__12(0, error__46(tried__269))
    got = got__2142
    short_ = text__1(rest__2(all__2(name), 2))
    what = got.of
    if (got.group == 0):
        tried__270 = isCallable__1(what, name, at)
        got__2143 = value__1(tried__270)
        if got__2143 is None:
            return Error__12(0, error__1(tried__270))
        takes_ = takesOfC__1(what)
        t = functionOfC__1(typeOfC__1(must__1(what, b'result')), all__18(takes_.of), has__14(what, b'variadic'))
        return Error__12(1, asValue__1(kOfC__1(symbolOf__1(what, short_), what), t, at))
    if (got.group == 3):
        v = asValue__1(kPlaceOfC__1(short_, what), typeOfC__1(what), at)
        v.place = True
        v.changes = True
        return Error__12(1, v)
    if (got.group == 2):
        how = at__7(what.keys, 0).v
        of = filled__1(b'c.%', all__2(at__73(what.of, 0).v.text))
        if is__2(how, b'is'):
            return ofC__2(k, of, at)
        tried__271 = callOfC__1(k, of, array__([]), at)
        got__2144 = value__13(tried__271)
        if got__2144 is None:
            return Error__12(0, error__16(tried__271))
        v = got__2144
        if is__2(how, b'call'):
            return Error__12(1, v)
        return behind__2(as___1(v, to__1(v.t)), at)
    t = typeOfC__1(at__73(what.of, 0).v)
    value = at__73(what.of, 1).v
    if (t.kind == 1):
        return Error__12(0, error__18(at, b'% is a %, and there are none in the language', array__([name, said__5(t)])))
    if (t is boolean__1()):
        return Error__12(1, constant__1(num__3((is__2(value.text, b'true') or is__2(value.text, b'1'))), t, at))
    if (t.kind == 0):
        return Error__12(1, constant__1(numeral__1(value), basic__1(14), at))
    if (value.kind == 2):
        return Error__12(1, asValue__1(kText__1(value.text), basic__1(4), at))
    return Error__12(1, with__1(asValue__1(kCast__1(), t, at), constant__1(numeral__1(value), int__1(6), at)))


# check.sk:1238
def callOfC__1(k, name, args, at):
    names = k.p.names
    tried__274 = find__17(names, name, 0, 1, at)
    got__2145 = value__39(tried__274)
    if got__2145 is None:
        return Error__12(0, error__45(tried__274))
    got_ = got__2145[0]
    got__2146 = copy__4(got_)
    if got__2146 is None:
        tried__275 = none__1(names, name, at)
        got__2147 = value__40(tried__275)
        if got__2147 is None:
            return Error__12(0, error__46(tried__275))
        got__2147
        return Error__12(1, constant__1(num__1(0), nothing__1(), at))
    got = got__2146
    what = got.of
    tried__276 = isCallable__1(what, name, at)
    got__2148 = value__1(tried__276)
    if got__2148 is None:
        return Error__12(0, error__1(tried__276))
    params = takesOfC__1(what)
    count = size__12(params.of)
    any_ = has__14(what, b'variadic')
    if ((args.n != count) and ((not any_) or (args.n < count))):
        return Error__12(0, error__18(at, b'% takes %%, not %', array__([name, text__2((b'at least ' if any_ else b'')), said__4(num__2(count)), said__4(num__2(args.n))])))
    given_ = Vec__34()
    for i in range(args.n):
        v = args.a[args.o + (n__ if (n__ := i) < args.n else outside__(n__, args.n))]
        if (i < count):
            t__2150 = given_
            tried__277 = given__1(k, v, at__26(params.of, i).v, v.at)
            got__2149 = value__13(tried__277)
            if got__2149 is None:
                return Error__12(0, error__16(tried__277))
            pushBack__43(t__2150, got__2149)
        else:
            t__2152 = given_
            tried__278 = anything__1(k, name, v)
            got__2151 = value__13(tried__278)
            if got__2151 is None:
                return Error__12(0, error__16(tried__278))
            pushBack__43(t__2152, got__2151)
    while True:
        if has__14(what, b'never'):
            gives__2153 = basic__1(19)
            break
        else:
            gives__2153 = typeOfC__1(must__1(what, b'result'))
            break
        break
    t = gives__2153
    tried__279 = sound__1(k.p, t, at)
    got__2154 = value__1(tried__279)
    if got__2154 is None:
        return Error__12(0, error__1(tried__279))
    symbol = symbolOf__1(what, text__1(rest__2(all__2(name), 2)))
    made = asValue__1(kCallOfC__1(symbol, what), t, at)
    append__14(made.of, all__67(given_))
    tried__280 = isHolding__1(k.p, t)
    got__2155 = value__5(tried__280)
    if got__2155 is None:
        return Error__12(0, error__6(tried__280))
    if got__2155:
        tried__281 = heldIn__1(k, all__67(given_))
        got__2156 = value__49(tried__281)
        if got__2156 is None:
            return Error__12(0, error__55(tried__281))
        made.holds = got__2156[0]
    return Error__12(1, made)


# typed.sk:150
def kGlobal__1(of):
    return Kind__1(10, of)


# typed.sk:155
def kNamed__1(name):
    return Kind__1(11, name)


# calls.sk:989
def selected__1(k, e, at):
    args = e.args.of
    if ((size__50(args) != 3) or (size__36(e.types) != 0)):
        return Error__12(0, error__10(at, b'select takes a condition and two values'))
    tried__169 = value__12(k, at__69(args, 0))
    got__2157 = value__13(tried__169)
    if got__2157 is None:
        return Error__12(0, error__16(tried__169))
    tried__170 = truth__1(got__2157)
    got__2158 = value__13(tried__170)
    if got__2158 is None:
        return Error__12(0, error__16(tried__170))
    test = got__2158
    t__2160 = k
    tried__171 = value__12(k, at__69(args, 1))
    got__2159 = value__13(tried__171)
    if got__2159 is None:
        return Error__12(0, error__16(tried__171))
    tried__172 = taken__1(t__2160, got__2159)
    got__2161 = value__13(tried__172)
    if got__2161 is None:
        return Error__12(0, error__16(tried__172))
    t__2165 = got__2161
    t__2163 = k
    tried__173 = value__12(k, at__69(args, 2))
    got__2162 = value__13(tried__173)
    if got__2162 is None:
        return Error__12(0, error__16(tried__173))
    tried__174 = taken__1(t__2163, got__2162)
    got__2164 = value__13(tried__174)
    if got__2164 is None:
        return Error__12(0, error__16(tried__174))
    two = Pair__1(t__2165, got__2164)
    s = two.a.t
    t = two.b.t
    if (isNumeric__1(s) and isNumeric__1(t)):
        tried__175 = peers__1(k, two.a, two.b, at)
        got__2166 = value__36(tried__175)
        if got__2166 is None:
            return Error__12(0, error__42(tried__175))
        two.set__(got__2166)
    elif (s is not t):
        tried__176 = fitted__1(k, two.b, s, False)
        got__2167 = value__29(tried__176)
        if got__2167 is None:
            return Error__12(0, error__35(tried__176))
        if (v := got__2167[0]) is not None:
            two.b = v
        else:
            tried__177 = fitted__1(k, two.a, t, False)
            got__2168 = value__29(tried__177)
            if got__2168 is None:
                return Error__12(0, error__35(tried__177))
            if (v := got__2168[0]) is not None:
                two.a = v
            else:
                return Error__12(0, error__18(at, b'select is of a % or a %: of which?', array__([said__5(s), said__5(t)])))
    made = asValue__1(kSelect__1(), two.a.t, at)
    append__14(made.of, all__91(array__([test, two.a, two.b])))
    made.holds = both__1(two.a.holds, two.b.holds)
    return Error__12(1, made)


# calls.sk:1028
def wrapOf__1(k, e, at):
    tried__178 = typeIn__1(k, e)
    got__2169 = value__7(tried__178)
    if got__2169 is None:
        return Error__12(0, error__8(tried__178))
    t = got__2169
    if ((t.kind != 0) or (size__50(e.args.of) != 1)):
        return Error__12(0, error__10(at, b'wrap<T>(x) is the bits of a number that a T has'))
    t__2172 = k
    tried__179 = value__12(k, at__69(e.args.of, 0))
    got__2170 = value__13(tried__179)
    if got__2170 is None:
        return Error__12(0, error__16(tried__179))
    tried__180 = numeric__1(got__2170, at)
    got__2171 = value__13(tried__180)
    if got__2171 is None:
        return Error__12(0, error__16(tried__180))
    tried__181 = settled__1(t__2172, got__2171)
    got__2173 = value__13(tried__181)
    if got__2173 is None:
        return Error__12(0, error__16(tried__181))
    v = got__2173
    if (n := copy__2(v.known)) is not None:
        return Error__12(1, constant__1(wrapped__1(t, n.copy__()), t, at))
    return Error__12(1, with__1(asValue__1(kWrap__1(), t, at), v))


# calls.sk:1049
def pointed__1(k, e, at):
    tried__182 = typeIn__1(k, e)
    got__2174 = value__7(tried__182)
    if got__2174 is None:
        return Error__12(0, error__8(tried__182))
    t = got__2174
    size = int__1(6)
    if (((not isAddress__1(t)) and (t is not size)) or (size__50(e.args.of) != 1)):
        return Error__12(0, error__9(at, array__([b'cast<*T>(p) is of a pointer, and cast<usize>(p) is where it ', b'is to'])))
    tried__183 = value__12(k, at__69(e.args.of, 0))
    got__2175 = value__13(tried__183)
    if got__2175 is None:
        return Error__12(0, error__16(tried__183))
    tried__184 = some__1(got__2175)
    got__2176 = value__13(tried__184)
    if got__2176 is None:
        return Error__12(0, error__16(tried__184))
    v = got__2176
    if isNumber__1(v):
        tried__185 = given__1(k, v, size, v.at)
        got__2177 = value__13(tried__185)
        if got__2177 is None:
            return Error__12(0, error__16(tried__185))
        v = got__2177
    if ((not isAddress__1(v.t)) and ((v.t is not size) or (t is size))):
        return Error__12(0, error__18(v.at, b'no % is made of % so', array__([said__5(t), article__2(v.t)])))
    if (((v.t.kind == 8) and (t.kind != 8)) and (t is not size)):
        return Error__12(0, error__17(v.at, b'this is a %, which may be none: if x = ..., or an else', said__5(v.t)))
    for x in each__28(array__([there__1(t), there__1(v.t)])):
        if (x.kind == 7):
            if lives__1(k.p, to__1(x)):
                return Error__12(0, error__17(at, b'no cast is of a %: a GC has it, and moves it', said__5(x)))
    tried__186 = sound__1(k.p, t, at)
    got__2178 = value__1(tried__186)
    if got__2178 is None:
        return Error__12(0, error__1(tried__186))
    made = with__1(asValue__1(kCast__1(), t, at), v)
    if (t is not size):
        made.holds = v.holds
    return Error__12(1, made)


# calls.sk:1093
def sliced__1(k, e, at):
    if ((size__50(e.args.of) != 2) or (size__36(e.types) != 0)):
        return Error__12(0, error__10(at, b'slice takes a pointer and a count'))
    tried__187 = value__12(k, at__69(e.args.of, 0))
    got__2179 = value__13(tried__187)
    if got__2179 is None:
        return Error__12(0, error__16(tried__187))
    tried__188 = some__1(got__2179)
    got__2180 = value__13(tried__188)
    if got__2180 is None:
        return Error__12(0, error__16(tried__188))
    v = got__2180
    t__2182 = k
    tried__189 = value__12(k, at__69(e.args.of, 1))
    got__2181 = value__13(tried__189)
    if got__2181 is None:
        return Error__12(0, error__16(tried__189))
    tried__190 = given__1(t__2182, got__2181, int__1(6), at__69(e.args.of, 1).at)
    got__2183 = value__13(tried__190)
    if got__2183 is None:
        return Error__12(0, error__16(tried__190))
    count = got__2183
    t = there__1(v.t)
    if (t.kind != 7):
        return Error__12(0, error__17(v.at, b'a slice is of what a *T is to, not of a %', said__5(v.t)))
    made = asValue__1(kSliced__1(), slice___1(to__1(t), t.changes), at)
    return Error__12(1, holding__1(with__1(with__1(made, v), count), v.holds))


# calls.sk:1109
def embedded__1(e, at):
    args = e.args.of
    if (((size__50(args) != 1) or (size__36(e.types) != 0)) or (not isString__1(at__69(args, 0)))):
        return Error__12(0, error__10(at, b"embed takes a file's name, a string"))
    tried__191 = string__2(at__69(args, 0).at)
    got__2184 = value__3(tried__191)
    if got__2184 is None:
        return Error__12(0, error__3(tried__191))
    name = got__2184
    path = Vec__5()
    append__4(path, part__(all__2(at.path), 0, directory__1(all__2(at.path))))
    append__5(path, name)
    asked__6 = readFile__1(string__1(path))
    got__2185 = value__4(asked__6)
    if got__2185 is None:
        return Error__12(0, error__17(at__69(args, 0).at, b'there is no file %', name))
    of = got__2185
    return Error__12(1, asValue__1(kEmbed__1(text__1(all__1(of))), slice___1(int__1(4), False), at))


# calls.sk:1139
def wrapsOf__1(k, e, at):
    if ((size__50(e.args.of) != 2) or (size__36(e.types) != 0)):
        return Error__12(0, error__17(at, b'% takes two numbers', e.name))
    op = orElse__1(wrapping__1(e.name), text__2(b'+'))
    t__2187 = k
    tried__192 = value__12(k, at__69(e.args.of, 0))
    got__2186 = value__13(tried__192)
    if got__2186 is None:
        return Error__12(0, error__16(tried__192))
    t__2189 = t__2187
    t__2190 = got__2186
    tried__193 = value__12(k, at__69(e.args.of, 1))
    got__2188 = value__13(tried__193)
    if got__2188 is None:
        return Error__12(0, error__16(tried__193))
    tried__194 = peers__1(t__2189, t__2190, got__2188, at)
    got__2191 = value__36(tried__194)
    if got__2191 is None:
        return Error__12(0, error__42(tried__194))
    two = got__2191
    tried__195 = concrete__1(k, two.a)
    got__2192 = value__13(tried__195)
    if got__2192 is None:
        return Error__12(0, error__16(tried__195))
    a = got__2192
    tried__196 = concrete__1(k, two.b)
    got__2193 = value__13(tried__196)
    if got__2193 is None:
        return Error__12(0, error__16(tried__196))
    b = got__2193
    if (x := copy__2(a.known)) is not None:
        if (y := copy__2(b.known)) is not None:
            t__2195 = a.t
            tried__197 = folded__1(op, x.copy__(), y.copy__(), at, None)
            got__2194 = value__37(tried__197)
            if got__2194 is None:
                return Error__12(0, error__43(tried__197))
            return Error__12(1, constant__1(wrapped__1(t__2195, got__2194), a.t, at))
    return Error__12(1, with__1(with__1(asValue__1(kWraps__1(op), a.t, at), a), b))


# typed.sk:205
def kWrap__1():
    return Kind__1(21, ())


# typed.sk:210
def kTo__1():
    return Kind__1(22, ())


# program.sk:1383
def makersOf__1(p, name):
    if (known_ := get__19(p.makes, name)) is not None:
        return Error__45(1, known_)
    record = record__1(p, name)
    letters = asLetters__1(record.types)
    of = Fns__1()
    if (fns := get__3(p.functions, text__2(b'construct'))) is not None:
        for f in each__8(fns.of):
            if same__2(to__1(at__5(f.params, 0).v).name, name):
                pushBack__8(of.of, f)
    types = Vec__1()
    for x in each__30(letters.types):
        if (t := x) is not None:
            pushBack__1(types, t)
    fields = Fn__1(name=name, at=record.at, result=nothing__1(), fields=True)
    append__7(fields.letters, all__8(record.types))
    pushBack__7(fields.names, None)
    kind_ = (6 if record.isUnion else 5)
    pushBack__1(fields.params, pointer__1(compound__1(kind_, name, all__12(types)), True))
    for i in range(size__6(record.fields)):
        field = at__3(record.fields, i)
        pushBack__7(fields.names, field.name)
        t__2197 = fields.params
        tried__1031 = typeOf__1(p, field, letters)
        got__2196 = value__7(tried__1031)
        if got__2196 is None:
            return Error__45(0, error__8(tried__1031))
        pushBack__1(t__2197, got__2196)
    right = ((not record.foreign) and (not record.isUnion))
    if (layout := record.layout) is not None:
        right = layout.plain
    for f in each__8(of.of):
        if (takesAll__1(p, fields, f) and takesAll__1(p, f, fields)):
            right = False
    if right:
        pushBack__8(of.of, fields)
    put__25(p.makes, name, of)
    return Error__45(1, of)


# core.sk:22
def value__50(e):
    u__2198 = e
    got__2199 = None
    if u__2198.tag__ == 1:
        got__2199 = u__2198.v__
        u__2198.set__(Error__45())
    return got__2199


# core.sk:26
def error__56(e):
    u__2200 = e
    got__2201 = (u__2200.v__ if u__2200.tag__ == 0 else None)
    if got__2201 is None:
        return 0
    return got__2201


# typed.sk:160
def kMade__1(of):
    return Kind__1(12, VMade__1(of))


# vec.sk:110
def at__81(v, i):
    return item__(all__92(v), i)


# typed.sk:345
def kMake__1():
    return Kind__1(49, ())


# typed.sk:350
def kConstruct__1(of):
    return Kind__1(50, of)


# vec.sk:11
def all__79(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:98
def append__16(v, items):
    count = (n__ if (n__ := v.count + items.n) <= 4294967295 else over__())
    if (count > room__29(v)):
        grow__40(v, count)
    copyThings__(part__(array__(v.items.a), v.count, items.n), items, Shape__1.copy__, 0)
    v.count = count
    return ()


# vec.sk:18
def all__80(v):
    return part__(array__(v.items.a), 0, v.count)


# calls.sk:196
def partAt__1(k, t, index, at):
    t__2203 = k
    tried__109 = value__12(k, index)
    got__2202 = value__13(tried__109)
    if got__2202 is None:
        return Error__46(0, error__16(tried__109))
    tried__110 = given__1(t__2203, got__2202, int__1(6), index.at)
    got__2204 = value__13(tried__110)
    if got__2204 is None:
        return Error__46(0, error__16(tried__110))
    i = got__2204
    if (t.kind != 10):
        return Error__46(0, error__17(at, b'a % has no index', said__5(t)))
    if (n := copy__2(i.known)) is not None:
        if (n.size < t.count):
            return Error__46(1, (n.size & 4294967295))
    return Error__46(0, error__17(at, b'which of the % is this? A number the compiler knows says', said__4(num__2(t.count))))


# core.sk:22
def value__51(e):
    u__2205 = e
    got__2206 = None
    if u__2205.tag__ == 1:
        got__2206 = u__2205.v__
        u__2205.set__(Error__46())
    return got__2206


# core.sk:26
def error__57(e):
    u__2207 = e
    got__2208 = (u__2207.v__ if u__2207.tag__ == 0 else None)
    if got__2208 is None:
        return 0
    return got__2208


# vec.sk:113
def each__36(v):
    for i in range(size__64(v)):
        yield at__89(v, i).copy__()


# calls.sk:103
def said__7(w):
    if isNamed__2(w.copy__()):
        return w.name
    return filled__1(b'[%]', all__2(said__4(num__2(w.index))))


# check.sk:310
def lasts__2(k, held, depth_, at, what, t, count):
    made = Lasting__1(held=held, depth=depth_, at=at, what=what, t=t)
    for i in range(1, count):
        if (here := at__59(k.frames, i).v.here) is not None:
            pushBack__10(made.within, here)
    pushBack__55(k.checks, made)
    return ()


# vec.sk:67
def pushBack__50(v, item):
    if (v.count == room__52(v)):
        grow__67(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__2209 = item.copy__()
    (s__2210 := array__(v.items.a)).a[s__2210.o + (n__ if (n__ := v.count) < s__2210.n else outside__(n__, s__2210.n))].set__(t__2209)
    v.count = ((v.count + 1) & 4294967295)
    return ()


# map.sk:138
def each__37(m):
    for i in range(size__65(m)):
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


class Error__34(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        if self.tag__ == 1:
            return Error__34(1, self.v__.copy__())
        return Error__34(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


# numbers.sk:243
def hexed__1(n):
    digits = Vec__5()
    left = n
    while True:
        pushBack__4(digits, (s__2211 := bytesOf__(b'0123456789abcdef')).a[s__2211.o + (n__ if (n__ := ((left & 15) & 4294967295)) < s__2211.n else outside__(n__, s__2211.n))])
        left = (left >> 4)
        if not (left != 0):
            break
    made = Vec__5()
    append__2(made, b'0x')
    while (size__2(digits) != 0):
        got__2212 = pop__10(digits)
        if got__2212 is None:
            fatal__1(b'sk: no digit')
        digit_ = got__2212
        pushBack__4(made, digit_)
    return text__1(all__1(made))


# numbers.sk:288
def escaped__1(at, letter):
    if (letter == 48):
        return Error__47(1, 0)
    of = bytesOf__(G__.escapes)
    i = 0
    while (i < of.n):
        if (of.a[of.o + (n__ if (n__ := i) < of.n else outside__(n__, of.n))] == letter):
            return Error__47(1, of.a[of.o + (n__ if (n__ := (n__ if (n__ := i + 1) <= 4294967295 else over__())) < of.n else outside__(n__, of.n))])
        i = (n__ if (n__ := i + 2) <= 4294967295 else over__())
    return Error__47(0, error__17(at, b'no escape \\%', text__1(all__93(array__(bytearray([letter]))))))


# core.sk:22
def value__52(e):
    u__2213 = e
    got__2214 = None
    if u__2213.tag__ == 1:
        got__2214 = u__2213.v__
        u__2213.set__(Error__47())
    return got__2214


# core.sk:26
def error__58(e):
    u__2215 = e
    got__2216 = (u__2215.v__ if u__2215.tag__ == 0 else None)
    if got__2216 is None:
        return 0
    return got__2216


# vec.sk:67
def pushBack__51(v, item):
    if (v.count == room__53(v)):
        grow__68(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__2217 = item.copy__()
    (s__2218 := array__(v.items.a)).a[s__2218.o + (n__ if (n__ := v.count) < s__2218.n else outside__(n__, s__2218.n))].set__(t__2217)
    v.count = ((v.count + 1) & 4294967295)
    return ()


# vec.sk:63
def cut__3(v, count):
    v.count = part__(all__94(v), 0, count).n
    return ()


# steps.sk:483
def goes__1(v, t):
    s = v.t
    if (s is t):
        return Error__5(1, True)
    if (t.kind == 8):
        t__2219 = (s.kind == 15)
        if not t__2219:
            tried__1111 = goes__1(v, to__1(t))
            got__2220 = value__5(tried__1111)
            if got__2220 is None:
                return Error__5(0, error__6(tried__1111))
            t__2219 = got__2220
        if t__2219:
            return Error__5(1, True)
    if (s.kind == 14):
        return suits__1(v, t)
    if (((s.kind == 0) and (t.kind == 0)) and widens__1(s, t)):
        return Error__5(1, True)
    return Error__5(1, ((s.kind != 15) and relaxed__1(s, t, Letters__1())))


# vec.sk:109
def at__82(v, i):
    return (s__2221 := all__95(v)).a[s__2221.o + (n__ if (n__ := i) < s__2221.n else outside__(n__, s__2221.n))]


# vec.sk:11
def all__81(v):
    return part__(array__(v.items.a), 0, v.count)


class Error__35(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        if self.tag__ == 1:
            return Error__35(1, copy__4(self.v__))
        return Error__35(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


class Error__36(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        if self.tag__ == 1:
            return Error__36(1, self.v__.copy__())
        return Error__36(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


# names.sk:395
def countOf__1(j):
    if (j.kind == 1):
        return count__1(j)
    return 0


# types.sk:207
def functionOfC__1(result, takes, any_):
    t = Type__1(kind=12, name=text__2(b'c.fn'), count=(1 if any_ else 0))
    pushBack__1(t.of, result)
    append__10(t.of, takes)
    return theOne__1(t)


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


# vec.sk:7
def size__60(v):
    return v.count


# vec.sk:109
def at__83(v, i):
    return (s__2222 := all__96(v)).a[s__2222.o + (n__ if (n__ := i) < s__2222.n else outside__(n__, s__2222.n))]


class Error__37(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        return Error__37(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


class VMade__1(Thing__):
    __slots__ = ('of',)
    things__ = {}

    def __init__(self, of=None):
        self.of = of

    def copy__(self):
        return VMade__1(self.of)

    def set__(self, x):
        self.of = x.of


# calls.sk:556
def isNamedSo__1(k, name, of, letters):
    known_ = Letters__1()
    for i in range(size__5(letters.names)):
        if (t := at__28(letters.types, i).v) is not None:
            if (t.kind != 14):
                put__11(known_, at__12(letters.names, i).v, t)
    fits_ = None
    count = 0
    fns = orElse__4(get__3(k.p.functions, name), Fns__1())
    for f in each__8(fns.of):
        if ((not (size__5(f.letters) != 0)) and (not f.yields)):
            as__ = copied__2(known_)
            if unified__1(function__5(f.result, all__12(f.params), f.throws_), of, as__):
                fits_ = as__
                count = (n__ if -2147483648 <= (n__ := count + 1) <= 2147483647 else over__())
    if (count != 1):
        return Error__5(1, False)
    if (fit_ := fits_) is not None:
        for i in range(size__5(fit_.names)):
            put__11(letters, at__7(fit_.names, i).v, at__29(fit_.types, i).v)
    return Error__5(1, True)


# vec.sk:26
def room__47(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__61(v, count):
    while True:
        gives__2223 = max__1(room__47(v), 4)
        break
        break
    room_ = gives__2223
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Num__1(), Num__1.copy__)
    return ()


# numbers.sk:23
def isLess__1(a, b):
    if (a.below != b.below):
        return a.below
    return ((b.size < a.size) if a.below else (a.size < b.size))


# vec.sk:11
def all__82(v):
    return part__(array__(v.items.a), 0, v.count)


# names.sk:30
def json__2(of):
    r = JsonReader__1(of, 0)
    return read__2(r)


# names.sk:134
def get__17(j, key):
    for i in range(size__5(j.keys)):
        if is__2(at__7(j.keys, i).v, key):
            return at__73(j.of, i).v
    return None


class Vec__59(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__59(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# vec.sk:11
def all__83(v):
    return part__(array__(v.items.a), 0, v.count)


# map.sk:79
def get__18(m, key):
    got__2224 = which__12(m, key)
    if got__2224 is None:
        return None
    i = got__2224
    return at__23(m.entries, i).value


# vec.sk:18
def all__84(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__48(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__62(v, count):
    while True:
        gives__2225 = max__1(room__48(v), 4)
        break
        break
    room_ = gives__2225
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Keyed__13(), Keyed__13.copy__)
    return ()


# vec.sk:18
def all__85(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__49(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__63(v, count):
    while True:
        gives__2226 = max__1(room__49(v), 4)
        break
        break
    room_ = gives__2226
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Keyed__14(), Keyed__14.copy__)
    return ()


# vec.sk:11
def all__86(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:110
def at__84(v, i):
    return (s__2227 := all__97(v)).a[s__2227.o + (n__ if (n__ := i) < s__2227.n else outside__(n__, s__2227.n))]


# vec.sk:7
def size__61(v):
    return v.count


# map.sk:102
def grow__64(m):
    count = max__1((n__ if (n__ := size__3(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__3(m.slots, count)
    for i in range(size__61(m.entries)):
        slot__16(m, at__84(m.entries, i).hash_, i)
    return ()


# map.sk:112
def slot__16(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__36(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__36(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())
    return ()


# vec.sk:67
def pushBack__52(v, item):
    if (v.count == room__54(v)):
        grow__69(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__2228 = item.copy__()
    (s__2229 := array__(v.items.a)).a[s__2229.o + (n__ if (n__ := v.count) < s__2229.n else outside__(n__, s__2229.n))].set__(t__2228)
    v.count = ((v.count + 1) & 4294967295)
    return ()


# steps.sk:135
def knows__1(k, e):
    u__2230 = e.is_
    if (of := (u__2230.v__ if u__2230.tag__ == 2 else None)) is not None:
        return knows__1(k, of.of)
    u__2231 = e.is_
    if (of := (u__2231.v__ if u__2231.tag__ == 1 else None)) is not None:
        if is__2(of.op, b'not'):
            tried__1099 = knows__1(k, of.of)
            got__2232 = value__5(tried__1099)
            if got__2232 is None:
                return Error__5(0, error__6(tried__1099))
            return Error__5(1, (not got__2232))
    u__2233 = e.is_
    if (of := (u__2233.v__ if u__2233.tag__ == 0 else None)) is not None:
        if is__2(of.op, b'and'):
            tried__1100 = knows__1(k, of.left)
            got__2234 = value__5(tried__1100)
            if got__2234 is None:
                return Error__5(0, error__6(tried__1100))
            t__2235 = got__2234
            if t__2235:
                tried__1101 = knows__1(k, of.right)
                got__2236 = value__5(tried__1101)
                if got__2236 is None:
                    return Error__5(0, error__6(tried__1101))
                t__2235 = got__2236
            return Error__5(1, t__2235)
        if is__2(of.op, b'or'):
            tried__1102 = knows__1(k, of.left)
            got__2237 = value__5(tried__1102)
            if got__2237 is None:
                return Error__5(0, error__6(tried__1102))
            t__2238 = got__2237
            if not t__2238:
                tried__1103 = knows__1(k, of.right)
                got__2239 = value__5(tried__1103)
                if got__2239 is None:
                    return Error__5(0, error__6(tried__1103))
                t__2238 = got__2239
            return Error__5(1, t__2238)
        if (isType__1(k, of.left) or isType__1(k, of.right)):
            if ((not is__2(of.op, b'==')) and (not is__2(of.op, b'!='))):
                return Error__5(0, error__10(e.at, b'of two types a when asks == or !='))
            tried__1104 = typeSaid__1(k, of.left)
            got__2240 = value__7(tried__1104)
            if got__2240 is None:
                return Error__5(0, error__8(tried__1104))
            t__2242 = got__2240
            tried__1105 = typeSaid__1(k, of.right)
            got__2241 = value__7(tried__1105)
            if got__2241 is None:
                return Error__5(0, error__8(tried__1105))
            is_ = (t__2242 is got__2241)
            return Error__5(1, (is_ == is__2(of.op, b'==')))
    tried__1106 = value__12(k, e)
    got__2243 = value__13(tried__1106)
    if got__2243 is None:
        return Error__5(0, error__16(tried__1106))
    tried__1107 = truth__1(got__2243)
    got__2244 = value__13(tried__1107)
    if got__2244 is None:
        return Error__5(0, error__16(tried__1107))
    v = got__2244
    got__2245 = copy__2(v.known)
    if got__2245 is None:
        return Error__5(0, error__9(e.at, array__([b'a when asks what the compiler knows: a flag, sk.gc, a ', b"const, the size of a number's type, or which type one is"])))
    n = got__2245
    return Error__5(1, (not isZero__1(n.copy__())))


# steps.sk:107
def pass__2(k, b, to_):
    for i in range(size__24(b.steps)):
        tried__1097 = pass__1(k, at__24(b.steps, i), to_)
        got__2246 = value__1(tried__1097)
        if got__2246 is None:
            return Error__1(0, error__1(tried__1097))
    return Error__1(1, ())


class Error__38(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        if self.tag__ == 1:
            return Error__38(1, self.v__.copy__())
        return Error__38(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


class Error__39(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        return Error__39(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


# vec.sk:67
def pushBack__53(v, item):
    if (v.count == room__55(v)):
        grow__70(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__2247 = item.copy__()
    (s__2248 := array__(v.items.a)).a[s__2248.o + (n__ if (n__ := v.count) < s__2248.n else outside__(n__, s__2248.n))].set__(t__2247)
    v.count = ((v.count + 1) & 4294967295)
    return ()


# vec.sk:109
def at__85(v, i):
    return item__(all__98(v), i)


# steps.sk:644
def returned__1(k, v, at):
    tried__1121 = isHolding__1(k.p, v.t)
    got__2249 = value__5(tried__1121)
    if got__2249 is None:
        return Error__1(0, error__6(tried__1121))
    if (not got__2249):
        return Error__1(1, ())
    what = text__2(b'returned')
    if (here_ := frame__1(k).here) is not None:
        lasts__2(k, v.holds, (n__ if -2147483648 <= (n__ := here_.depth) <= 2147483647 else over__()), at, what, v.t, (n__ if 0 <= (n__ := size__53(k.frames) - 1) else over__()))
        add__14(here_.holds, v.holds)
    else:
        lasts__1(k, v.holds, 0, at, what, v.t)
    return Error__1(1, ())


# typed.sk:917
def asAct__17(of, at):
    return Act__1(at, Do__1(10, of.copy__()))


# program.sk:541
def isVariable__1(p, name):
    if (g := get__6(p.globals_, name)) is not None:
        return (not g.fixed)
    return False


# steps.sk:829
def rootOf__1(e):
    u__2250 = e.is_
    if (field := (u__2250.v__ if u__2250.tag__ == 6 else None)) is not None:
        return rootOf__1(field.of)
    u__2251 = e.is_
    if (index := (u__2251.v__ if u__2251.tag__ == 7 else None)) is not None:
        return rootOf__1(index.of)
    u__2252 = e.is_
    if (within := (u__2252.v__ if u__2252.tag__ == 2 else None)) is not None:
        return rootOf__1(within.of)
    u__2253 = e.is_
    if (name := (u__2253.v__ if u__2253.tag__ == 13 else None)) is not None:
        return name.name
    return None


# steps.sk:963
def isMaking__1(k, of):
    place = of
    while True:
        u__2254 = place.is_
        t__2255 = ((u__2254.v__ if u__2254.tag__ == 32 else None) is not None)
        if not t__2255:
            u__2256 = place.is_
            t__2255 = (((u__2256.v__ if u__2256.tag__ == 37 else None) is not None) and (at__46(place.of, 0).v.t.kind == 10))
        if not t__2255:
            break
        place = at__46(place.of, 0).v
    if (x := k.of) is not None:
        if is__2(x.fn_.name, b'construct'):
            u__2257 = place.is_
            if ((u__2257.v__ if u__2257.tag__ == 38 else None) is not None):
                u__2258 = at__46(place.of, 0).v.is_
                if (local := (u__2258.v__ if u__2258.tag__ == 9 else None)) is not None:
                    return (local is at__90(x.vars_, 0).v)
    return False


# steps.sk:1089
def asks__1(k, name, x):
    got__2259 = get__3(k.p.functions, text__2(name))
    if got__2259 is None:
        return Error__25(1, None)
    fns = got__2259
    fit = Vec__60()
    tried__358 = fitting__1(k, fns, array__([x]), array__([]), False, fit)
    got__2260 = value__1(tried__358)
    if got__2260 is None:
        return Error__25(0, error__1(tried__358))
    tried__359 = fitting__1(k, fns, array__([x]), array__([]), True, fit)
    got__2261 = value__1(tried__359)
    if got__2261 is None:
        return Error__25(0, error__1(tried__359))
    if (not (size__63(fit) != 0)):
        return Error__25(1, None)
    tried__360 = chosen__1(k, text__2(name), x.at, array__([]), x, array__([]))
    got__2262 = value__13(tried__360)
    if got__2262 is None:
        return Error__25(0, error__16(tried__360))
    return Error__25(1, got__2262)


# steps.sk:1136
def callee___1(v):
    got__2263 = callOf__1(v)
    if got__2263 is None:
        fatal__1(b'shiton: a call of no function')
    return got__2263


class Error__40(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        if self.tag__ == 1:
            return Error__40(1, copy__5(self.v__))
        return Error__40(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


# errors.sk:698
def later__2(e, of_, v):
    if (not of_.throws_):
        tried__230 = parts__2(e, of_)
        got__2264 = value__1(tried__230)
        if got__2264 is None:
            return Error__12(0, error__1(tried__230))
        return Error__12(1, v)
    s = begun__1(v.at)
    for i in range(size__38(of_.of)):
        if (not isFixed__1(at__70(of_.of, i).v)):
            t__2266 = e
            tried__231 = value__45(e, at__70(of_.of, i).v)
            got__2265 = value__13(tried__231)
            if got__2265 is None:
                return Error__12(0, error__16(tried__231))
            at__70(of_.of, i).v = of__1(aside__2(t__2266, b'given', got__2265, s), v.at)
    item = local__1(e, b'item', of_.t, v.at)
    tried__232 = moved__1(e, item, v.at)
    got__2267 = value__13(tried__232)
    if got__2267 is None:
        return Error__12(0, error__16(tried__232))
    puts = DoYield__1(value=got__2267)
    each_ = DoEach__1(of=of_)
    pushBack__10(each_.named, item)
    pushBack__19(each_.body, asAct__13(puts, v.at))
    steps_ = Vec__37()
    pushBack__19(steps_, asAct__14(each_, v.at))
    made = asValue__1(kClosure__1(VClosure__1(steps=taken__(steps_, Vec__37(), 0), puts=puts)), v.t, v.at)
    t__2269 = s
    tried__233 = value__45(e, made)
    got__2268 = value__13(tried__233)
    if got__2268 is None:
        return Error__12(0, error__16(tried__233))
    return Error__12(1, gives__3(t__2269, got__2268, True))


# errors.sk:539
def passed__1(e, v):
    tried__377 = isFlown__1(e, v)
    got__2270 = value__5(tried__377)
    if got__2270 is None:
        return Error__12(0, error__6(tried__377))
    if (not got__2270):
        return Error__12(1, v)
    s = begun__1(v.at)
    x = local__1(e, b'tried', v.t, v.at)
    tried__378 = done__2(e, v, x, None, s)
    got__2271 = value__1(tried__378)
    if got__2271 is None:
        return Error__12(0, error__1(tried__378))
    t__2273 = s
    tried__379 = moved__1(e, x, v.at)
    got__2272 = value__13(tried__379)
    if got__2272 is None:
        return Error__12(0, error__16(tried__379))
    t__2275 = t__2273
    t__2276 = got__2272
    tried__380 = isOwner__1(e.p, v.t)
    got__2274 = value__5(tried__380)
    if got__2274 is None:
        return Error__12(0, error__6(tried__380))
    return Error__12(1, gives__3(t__2275, t__2276, (not got__2274)))


# errors.sk:351
def counted__1(e, at):
    while True:
        if (g := e.thrown) is not None:
            gives__2277 = g
            break
        else:
            g = Global___1(name=text__2(b'thrown__'), at=at, t=int__1(6), value=constant__1(num__1(0), int__1(6), at))
            e.thrown = g
            gives__2277 = g
            break
        break
    of_ = gives__2277
    v = asValue__1(kGlobal__1(of_), int__1(6), at)
    v.place = True
    v.changes = True
    return v


# errors.sk:400
def zeros__1(e, to_, at):
    t = frame__2(e).gives
    if (t is nothing__1()):
        pushBack__19(to_, asAct__1(DoReturn__1(None), at))
        return Error__1(1, ())
    x = local__1(e, b'zeros', t, at)
    pushBack__19(to_, asAct__2(DoLocal__1(x, None), at))
    t__2279 = to_
    tried__361 = moved__1(e, x, at)
    got__2278 = value__13(tried__361)
    if got__2278 is None:
        return Error__1(0, error__16(tried__361))
    pushBack__19(t__2279, asAct__1(DoReturn__1(got__2278), at))
    return Error__1(1, ())


# errors.sk:283
def behind___1(x, at):
    v = with__1(asValue__1(kDeref__1(), to__1(x.t), at), of__1(x, at))
    v.place = True
    v.changes = True
    return v


# errors.sk:299
def wrong___1(t, why, at):
    made = VWhole__1()
    pushBack__37(made.which, Which__1(text__2(b'why'), 0))
    return with__1(asValue__1(kWhole__1(made), t, at), why)


# errors.sk:235
def lands__1(e, at):
    i = size__62(e.within)
    while (i != 0):
        i = (n__ if 0 <= (n__ := i - 1) else over__())
        w = at__91(e.within, i).v
        if w.throws_:
            if (mine := w.mine) is not None:
                return mine
            made_ = local__1(e, b'mine', int__1(2), at)
            w.mine = made_
            return made_
    fatal__1(b'shiton: an error nobody throws')


# typed.sk:245
def kWraps__1(op):
    return Kind__1(29, op)


# vec.sk:7
def size__62(v):
    return v.count


# vec.sk:109
def at__86(v, i):
    return item__(all__99(v), i)


# errors.sk:383
def put__22(s, of_):
    pushBack__19(s.of, asAct__2(of_.copy__(), s.at))
    return ()


# errors.sk:633
def constructs__1(of_, x, v):
    made = with__1(asValue__1(kCall__1(of_), nothing__1(), v.at), x)
    append__14(made.of, all__67(v.of))
    return made


# out.sk:43
def isFixed__1(v):
    is_ = v.is_
    t__2280 = (v.known is not None)
    if not t__2280:
        u__2281 = is_
        t__2280 = ((u__2281.v__ if u__2281.tag__ == 1 else None) is not None)
    t__2282 = t__2280
    if not t__2282:
        u__2283 = is_
        t__2282 = ((u__2283.v__ if u__2283.tag__ == 2 else None) is not None)
    t__2284 = t__2282
    if not t__2284:
        u__2285 = is_
        t__2284 = ((u__2285.v__ if u__2285.tag__ == 3 else None) is not None)
    t__2286 = t__2284
    if not t__2286:
        u__2287 = is_
        t__2286 = ((u__2287.v__ if u__2287.tag__ == 4 else None) is not None)
    t__2288 = t__2286
    if not t__2288:
        u__2289 = is_
        t__2288 = ((u__2289.v__ if u__2289.tag__ == 5 else None) is not None)
    t__2290 = t__2288
    if not t__2290:
        u__2291 = is_
        t__2290 = ((u__2291.v__ if u__2291.tag__ == 8 else None) is not None)
    t__2292 = t__2290
    if not t__2292:
        u__2293 = is_
        t__2292 = ((u__2293.v__ if u__2293.tag__ == 56 else None) is not None)
    t__2294 = t__2292
    if not t__2294:
        u__2295 = is_
        t__2294 = ((u__2295.v__ if u__2295.tag__ == 55 else None) is not None)
    return t__2294


# errors.sk:626
def aside__2(e, name, v, s):
    x = local__1(e, name, v.t, s.at)
    put__22(s, DoLocal__1(x, v))
    return x


# errors.sk:335
def asks__2(e, x, at):
    if (known_ := get__20(e.asked, x.t)) is not None:
        return Error__48(1, known_)
    k = nobody__1(e.p)
    tried__356 = valueOf__2(k, of__1(x, at), at)
    got__2296 = value__13(tried__356)
    if got__2296 is None:
        return Error__48(0, error__16(tried__356))
    value_ = got__2296
    tried__357 = errorOf__2(k, of__1(x, at), at)
    got__2297 = value__13(tried__357)
    if got__2297 is None:
        return Error__48(0, error__16(tried__357))
    error_ = got__2297
    made = Asks__1(value=callee___1(value_), error=callee___1(error_))
    put__26(e.asked, x.t, made)
    return Error__48(1, made)


# core.sk:22
def value__53(e):
    u__2298 = e
    got__2299 = None
    if u__2298.tag__ == 1:
        got__2299 = u__2298.v__
        u__2298.set__(Error__48())
    return got__2299


# core.sk:26
def error__59(e):
    u__2300 = e
    got__2301 = (u__2300.v__ if u__2300.tag__ == 0 else None)
    if got__2301 is None:
        return 0
    return got__2301


class Asks__1(Thing__):
    __slots__ = ('value', 'error',)
    things__ = {}

    def __init__(self, value=None, error=None):
        self.value = value
        self.error = error

    def copy__(self):
        return Asks__1(self.value, self.error)

    def set__(self, x):
        self.value = x.value
        self.error = x.error


# errors.sk:305
def call__1(of_, x):
    return with__1(asValue__1(kCall__1(of_), of_.result, x.at), x)


# errors.sk:383
def put__23(s, of_):
    pushBack__19(s.of, asAct__12(of_, s.at))
    return ()


# errors.sk:530
def deleted__1(e, x, to_, at):
    if e.p.gc:
        return Error__1(1, ())
    tried__376 = ofLibrary__1(e, b'delete', to__1(x.t), of__1(x, at))
    got__2302 = value__13(tried__376)
    if got__2302 is None:
        return Error__1(0, error__16(tried__376))
    gone_ = got__2302
    pushBack__19(to_, asAct__3(DoSay__1(gone_), at))
    return Error__1(1, ())


# errors.sk:326
def moved__1(e, x, at):
    tried__355 = isOwner__1(e.p, x.t)
    got__2303 = value__5(tried__355)
    if got__2303 is None:
        return Error__12(0, error__6(tried__355))
    if got__2303:
        return ofLibrary__1(e, b'take', x.t, there__2(x, at))
    v = of__1(x, at)
    v.place = False
    return Error__12(1, v)


# errors.sk:388
def gives__3(s, v, last):
    put__27(s, DoBreak__1(label=s.label, value=v))
    return asValue__2(s, v.t, last)


# errors.sk:393
def asValue__2(s, t, last):
    s.label.last = last
    made = DoBlock__1(name=text__2(b'block'), label=s.label, body=taken__(s.of, Vec__37(), 0))
    return asValue__1(kBlock__1(made), t, s.at)


# errors.sk:383
def put__24(s, of_):
    pushBack__19(s.of, asAct__3(of_.copy__(), s.at))
    return ()


# vec.sk:18
def all__87(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__50(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__65(v, count):
    while True:
        gives__2304 = max__1(room__50(v), 4)
        break
        break
    room_ = gives__2304
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Keyed__15(), Keyed__15.copy__)
    return ()


# go.sk:361
def go__1(g, v):
    got__2305 = copy__2(v.known)
    if got__2305 is None:
        tried__550 = written__2(g, v.is_, v)
        got__2306 = value__3(tried__550)
        if got__2306 is None:
            return Error__3(0, error__3(tried__550))
        of = got__2306
        if isMade__3(v):
            if (v.t.kind == 8):
                tried__551 = goType__1(g, to__1(v.t))
                got__2307 = value__3(tried__551)
                if got__2307 is None:
                    return Error__3(0, error__3(tried__551))
                return Error__3(1, filled__2(b'some__[%](%)', array__([got__2307, of])))
        return Error__3(1, of)
    n = got__2305
    if (v.t.kind == 2):
        return Error__3(1, text__2((b'false' if isZero__1(n.copy__()) else b'true')))
    if (v.t.kind != 0):
        fatal__1(b'shiton: a number of no type, in Go')
    tried__552 = goType__1(g, v.t)
    got__2308 = value__3(tried__552)
    if got__2308 is None:
        return Error__3(0, error__3(tried__552))
    return Error__3(1, filled__2(b'%(%)', array__([got__2308, said__4(n.copy__())])))


# go.sk:1245
def under__4(g, steps, vars_):
    fresh = Vec__36()
    swap__(fresh, g.fresh, 0)
    g.deep = (n__ if (n__ := g.deep + 1) <= 4294967295 else over__())
    tried__350 = ending__1(g, vars_, steps)
    got__2309 = value__1(tried__350)
    if got__2309 is None:
        return Error__1(0, error__1(tried__350))
    g.deep = (n__ if 0 <= (n__ := g.deep - 1) else over__())
    swap__(fresh, g.fresh, 0)
    return Error__1(1, ())


# go.sk:1408
def otherwise__2(g, s):
    if (size__47(s.other) != 0):
        say__2(g, b'} else {')
        tried__800 = under__4(g, all__77(s.other), array__([]))
        got__2310 = value__1(tried__800)
        if got__2310 is None:
            return Error__1(0, error__1(tried__800))
    say__2(g, b'}')
    return Error__1(1, ())


# go.sk:1234
def target__3(g, x):
    if is__2(x.name, b'_'):
        while True:
            tried__715 = ends__3(g.p, x.t)
            got__2312 = value__5(tried__715)
            if got__2312 is None:
                return Error__3(0, error__6(tried__715))
            if got__2312:
                gives__2311 = named__4(g, b'unread')
                break
            else:
                gives__2311 = text__2(b'_')
                break
            break
        x.called = gives__2311
    return Error__3(1, local__2(g, x))


# go.sk:84
def named__4(g, name):
    g.count = (n__ if (n__ := g.count + 1) <= 4294967295 else over__())
    return filled__2(b'%__%', array__([text__2(name), said__4(num__2(g.count))]))


# go.sk:309
def several__2(g, values):
    made = Texts__1()
    if (values.n == 1):
        t__2314 = made.of
        tried__546 = go__1(g, values.a[values.o + (n__ if (n__ := 0) < values.n else outside__(n__, values.n))])
        got__2313 = value__3(tried__546)
        if got__2313 is None:
            return Error__41(0, error__3(tried__546))
        pushBack__2(t__2314, got__2313)
        return Error__41(1, made)
    pieces = Vec__61()
    for v in each__35(values):
        t__2316 = pieces
        tried__547 = piece__1(g, v)
        got__2315 = value__54(tried__547)
        if got__2315 is None:
            return Error__41(0, error__60(tried__547))
        pushBack__56(t__2316, got__2315)
    lined = values.n
    acts = values.n
    while ((lined != 0) and (not (size__5(at__92(pieces, (n__ if 0 <= (n__ := lined - 1) else over__())).v.lines) != 0))):
        lined = (n__ if 0 <= (n__ := lined - 1) else over__())
    while ((acts != 0) and isQuiet__1(values.a[values.o + (n__ if (n__ := (n__ if 0 <= (n__ := acts - 1) else over__())) < values.n else outside__(n__, values.n))])):
        acts = (n__ if 0 <= (n__ := acts - 1) else over__())
    before = Vec__62()
    resize__4(before, values.n)
    kept_ = False
    left = values.n
    while (left != 0):
        left = (n__ if 0 <= (n__ := left - 1) else over__())
        i = left
        v = values.a[values.o + (n__ if (n__ := i) < values.n else outside__(n__, values.n))]
        at__93(before, i).v = (((((n__ if (n__ := i + 1) <= 4294967295 else over__()) < lined) and (not isFixed__1(v))) or ((((n__ if (n__ := i + 1) <= 4294967295 else over__()) < acts) and (not isStill__1(v))) and (not isCall__1(v)))) or (kept_ and (not isQuiet__1(v))))
        kept_ = (kept_ or at__93(before, i).v)
    for i in range(values.n):
        append__7(g.lines, all__8(at__92(pieces, i).v.lines))
        if at__93(before, i).v:
            pushBack__2(made.of, kept__2(g, at__92(pieces, i).v.text))
        else:
            pushBack__2(made.of, at__92(pieces, i).v.text)
    return Error__41(1, made)


# go.sk:291
def piece__1(g, v):
    made = GoPiece__1(text=text__2(b''))
    swap__(made.lines, g.lines, 0)
    tried__545 = go__1(g, v)
    got__2317 = value__3(tried__545)
    if got__2317 is None:
        return Error__49(0, error__3(tried__545))
    made.text = got__2317
    swap__(made.lines, g.lines, 0)
    return Error__49(1, made)


# core.sk:22
def value__54(e):
    u__2318 = e
    got__2319 = None
    if u__2318.tag__ == 1:
        got__2319 = u__2318.v__
        u__2318.set__(Error__49())
    return got__2319


# core.sk:26
def error__60(e):
    u__2320 = e
    got__2321 = (u__2320.v__ if u__2320.tag__ == 0 else None)
    if got__2321 is None:
        return 0
    return got__2321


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


# go.sk:1508
def blockOf__1(g, s):
    got__2322 = s.label
    if got__2322 is None:
        say__2(g, b'{')
        tried__804 = under__4(g, all__77(s.body), array__([]))
        got__2323 = value__1(tried__804)
        if got__2323 is None:
            return Error__1(0, error__1(tried__804))
        say__2(g, b'}')
        return Error__1(1, ())
    label = got__2322
    name = named__4(g, b'out')
    label.called = name
    say__1(g, b'%:', name)
    say__2(g, b'switch {')
    say__2(g, b'default:')
    tried__805 = under__4(g, all__77(s.body), array__([]))
    got__2324 = value__1(tried__805)
    if got__2324 is None:
        return Error__1(0, error__1(tried__805))
    say__2(g, b'}')
    return Error__1(1, ())


# go.sk:301
def kept__2(g, what):
    name = named__4(g, b't')
    say__4(g, b'% := %', array__([name, what]))
    return name


# out.sk:21
def isQuiet__1(v):
    is_ = v.is_
    u__2325 = is_
    t__2326 = ((u__2325.v__ if u__2325.tag__ == 52 else None) is not None)
    if not t__2326:
        u__2327 = is_
        t__2326 = ((u__2327.v__ if u__2327.tag__ == 53 else None) is not None)
    t__2328 = t__2326
    if not t__2328:
        u__2329 = is_
        t__2328 = ((u__2329.v__ if u__2329.tag__ == 54 else None) is not None)
    t__2330 = t__2328
    if not t__2330:
        u__2331 = is_
        t__2330 = ((u__2331.v__ if u__2331.tag__ == 50 else None) is not None)
    t__2332 = t__2330
    if not t__2332:
        u__2333 = is_
        t__2332 = ((u__2333.v__ if u__2333.tag__ == 51 else None) is not None)
    t__2334 = t__2332
    if not t__2334:
        u__2335 = is_
        t__2334 = ((u__2335.v__ if u__2335.tag__ == 55 else None) is not None)
    t__2336 = t__2334
    if not t__2336:
        u__2337 = is_
        t__2336 = ((u__2337.v__ if u__2337.tag__ == 16 else None) is not None)
    t__2338 = t__2336
    if not t__2338:
        u__2339 = is_
        t__2338 = ((u__2339.v__ if u__2339.tag__ == 35 else None) is not None)
    if t__2338:
        return (v.known is not None)
    for x in each__18(v.of):
        if (not isQuiet__1(x)):
            return False
    return True


# go.sk:225
def isStill__1(v):
    is_ = v.is_
    t__2340 = isFixed__1(v)
    if not t__2340:
        u__2341 = is_
        t__2340 = ((u__2341.v__ if u__2341.tag__ == 14 else None) is not None)
    t__2342 = t__2340
    if not t__2342:
        u__2343 = is_
        t__2342 = ((u__2343.v__ if u__2343.tag__ == 15 else None) is not None)
    if t__2342:
        return True
    u__2344 = is_
    if (x := (u__2344.v__ if u__2344.tag__ == 9 else None)) is not None:
        return (not x.shared)
    u__2345 = is_
    t__2346 = ((u__2345.v__ if u__2345.tag__ == 39 else None) is not None)
    if not t__2346:
        u__2347 = is_
        t__2346 = ((u__2347.v__ if u__2347.tag__ == 42 else None) is not None)
    if t__2346:
        return isStillThere__1(at__46(v.of, 0).v)
    u__2348 = is_
    t__2349 = ((u__2348.v__ if u__2348.tag__ == 10 else None) is not None)
    if not t__2349:
        u__2350 = is_
        t__2349 = ((u__2350.v__ if u__2350.tag__ == 38 else None) is not None)
    if (t__2349 or (not isQuiet__1(v))):
        return False
    u__2351 = is_
    if (((u__2351.v__ if u__2351.tag__ == 37 else None) is not None) and (at__46(v.of, 0).v.t.kind == 9)):
        return False
    for x in each__18(v.of):
        if (not isStill__1(x)):
            return False
    return True


# go.sk:250
def isStillThere__1(v):
    is_ = v.is_
    u__2352 = is_
    t__2353 = ((u__2352.v__ if u__2352.tag__ == 9 else None) is not None)
    if not t__2353:
        u__2354 = is_
        t__2353 = ((u__2354.v__ if u__2354.tag__ == 10 else None) is not None)
    if t__2353:
        return True
    u__2355 = is_
    if ((u__2355.v__ if u__2355.tag__ == 32 else None) is not None):
        return isStillThere__1(at__46(v.of, 0).v)
    u__2356 = is_
    if ((u__2356.v__ if u__2356.tag__ == 38 else None) is not None):
        return isStill__1(at__46(v.of, 0).v)
    u__2357 = is_
    if ((u__2357.v__ if u__2357.tag__ == 37 else None) is not None):
        base = at__46(v.of, 0).v
        there_ = (isStill__1(base) if (base.t.kind == 9) else isStillThere__1(base))
        return (there_ and isStill__1(at__46(v.of, 1).v))
    return isStill__1(v)


# go.sk:646
def worked__2(g, op, t, a, b, by):
    if (t is boolean__1()):
        if is__2(op, b'^'):
            return Error__3(1, filled__2(b'(% != %)', array__([a, b])))
        return Error__3(1, filled__2((b'and__(%, %)' if is__2(op, b'&') else b'or__(%, %)'), array__([a, b])))
    if (is__2(op, b'<<') or is__2(op, b'>>')):
        if (n := copy__2(by.known)) is not None:
            return Error__3(1, filled__2(b'(% % %)', array__([a, op, said__4(n.copy__())])))
        width_ = said__4(num__2(t.count))
        return Error__3(1, filled__2(b'(% % by__(%, %))', array__([a, op, b, width_])))
    if ((is__2(op, b'&') or is__2(op, b'|')) or is__2(op, b'^')):
        return Error__3(1, filled__2(b'(% % %)', array__([a, op, b])))
    while True:
        if is__2(op, b'+'):
            gives__2358 = b'add'
            break
        elif is__2(op, b'-'):
            gives__2358 = b'sub'
            break
        elif is__2(op, b'*'):
            gives__2358 = b'mul'
            break
        elif is__2(op, b'/'):
            gives__2358 = b'quotient'
            break
        else:
            gives__2358 = b'rest'
            break
        break
    name = gives__2358
    form = (b'%__(%, %)' if isSigned__1(t) else b'%U__(%, %)')
    return Error__3(1, filled__2(form, array__([text__2(name), a, b])))


# vec.sk:109
def at__87(v, i):
    return (s__2359 := all__77(v)).a[s__2359.o + (n__ if (n__ := i) < s__2359.n else outside__(n__, s__2359.n))]


# python.sk:434
def several__3(y, values, looked):
    made = Texts__1()
    for i in range(values.n):
        was = Vec__2()
        swap__(was, y.lines, 0)
        v = values.a[values.o + (n__ if (n__ := i) < values.n else outside__(n__, values.n))]
        while True:
            if looked:
                tried__548 = py__1(y, v)
                got__2361 = value__3(tried__548)
                if got__2361 is None:
                    return Error__41(0, error__3(tried__548))
                gives__2360 = got__2361
                break
            else:
                tried__549 = given__5(y, v)
                got__2362 = value__3(tried__549)
                if got__2362 is None:
                    return Error__41(0, error__3(tried__549))
                gives__2360 = got__2362
                break
            break
        of = gives__2360
        swap__(was, y.lines, 0)
        if (size__5(was) != 0):
            for j in range(i):
                if (not isSame__2(values.a[values.o + (n__ if (n__ := j) < values.n else outside__(n__, values.n))])):
                    at__12(made.of, j).v = kept__1(y, at__12(made.of, j).v, b't')
            append__7(y.lines, all__8(was))
        pushBack__2(made.of, of)
    return Error__41(1, made)


class Error__41(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        return Error__41(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


# vec.sk:67
def pushBack__54(v, item):
    if (v.count == room__56(v)):
        grow__71(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__2363 := array__(v.items.a)).a[s__2363.o + (n__ if (n__ := v.count) < s__2363.n else outside__(n__, s__2363.n))] = item
    v.count = ((v.count + 1) & 4294967295)
    return ()


# python.sk:1588
def leaves__1(y, test):
    t__2365 = y
    tried__1079 = py__1(y, test)
    got__2364 = value__3(tried__1079)
    if got__2364 is None:
        return Error__1(0, error__3(tried__1079))
    say__7(t__2365, b'if not %:', got__2364)
    say__5(y, b'    break')
    return Error__1(1, ())


# python.sk:1367
def within__2(y, steps, vars_):
    for x in each__26(vars_):
        boxes__1(y, x)
    tried__554 = ending__2(y, vars_, steps)
    got__2366 = value__1(tried__554)
    if got__2366 is None:
        return Error__1(0, error__1(tried__554))
    return Error__1(1, ())


# vec.sk:86
def pop__9(v):
    if (not (v.count != 0)):
        return None
    v.count = (n__ if 0 <= (n__ := v.count - 1) else over__())
    return (s__2367 := array__(v.items.a)).a[s__2367.o + (n__ if (n__ := v.count) < s__2367.n else outside__(n__, s__2367.n))]


# typed.sk:386
def written__1(o, x, v):
    u__2368 = x
    if ((u__2368.v__ if u__2368.tag__ == 0 else None) is not None):
        return onConst__1(o, v)
    u__2369 = x
    if ((u__2369.v__ if u__2369.tag__ == 1 else None) is not None):
        return onUnit__1(o, v)
    u__2370 = x
    if ((u__2370.v__ if u__2370.tag__ == 2 else None) is not None):
        return onNull__1(o, v)
    u__2371 = x
    if (y := (u__2371.v__ if u__2371.tag__ == 3 else None)) is not None:
        return onText__1(o, y, v)
    u__2372 = x
    if (y := (u__2372.v__ if u__2372.tag__ == 4 else None)) is not None:
        return onEmbed__1(o, y, v)
    u__2373 = x
    if (y := (u__2373.v__ if u__2373.tag__ == 5 else None)) is not None:
        return onFunction__1(o, y, v)
    u__2374 = x
    if (y := (u__2374.v__ if u__2374.tag__ == 6 else None)) is not None:
        return onOfC__1(o, y, v)
    u__2375 = x
    if (y := (u__2375.v__ if u__2375.tag__ == 7 else None)) is not None:
        return onPlaceOfC__1(o, y, v)
    u__2376 = x
    if (y := (u__2376.v__ if u__2376.tag__ == 8 else None)) is not None:
        return onSize__1(o, y, v)
    u__2377 = x
    if (y := (u__2377.v__ if u__2377.tag__ == 9 else None)) is not None:
        return onLocal__1(o, y, v)
    u__2378 = x
    if (y := (u__2378.v__ if u__2378.tag__ == 10 else None)) is not None:
        return onGlobal__1(o, y, v)
    u__2379 = x
    if (y := (u__2379.v__ if u__2379.tag__ == 11 else None)) is not None:
        return onNamed__1(o, y, v)
    u__2380 = x
    if (y := (u__2380.v__ if u__2380.tag__ == 12 else None)) is not None:
        return onMade__1(o, y, v)
    u__2381 = x
    if (y := (u__2381.v__ if u__2381.tag__ == 13 else None)) is not None:
        return onUntyped__1(o, y, v)
    u__2382 = x
    if (y := (u__2382.v__ if u__2382.tag__ == 14 else None)) is not None:
        return onLambda__1(o, y, v)
    u__2383 = x
    if (y := (u__2383.v__ if u__2383.tag__ == 15 else None)) is not None:
        return onClosure__1(o, y, v)
    u__2384 = x
    if (y := (u__2384.v__ if u__2384.tag__ == 16 else None)) is not None:
        return onLater__1(o, y, v)
    u__2385 = x
    if ((u__2385.v__ if u__2385.tag__ == 17 else None) is not None):
        return onRaise__1(o, v)
    u__2386 = x
    if ((u__2386.v__ if u__2386.tag__ == 18 else None) is not None):
        return onCaught__1(o, v)
    u__2387 = x
    if ((u__2387.v__ if u__2387.tag__ == 19 else None) is not None):
        return onAs__1(o, v)
    u__2388 = x
    if ((u__2388.v__ if u__2388.tag__ == 20 else None) is not None):
        return onWiden__1(o, v)
    u__2389 = x
    if ((u__2389.v__ if u__2389.tag__ == 21 else None) is not None):
        return onWrap__1(o, v)
    u__2390 = x
    if ((u__2390.v__ if u__2390.tag__ == 22 else None) is not None):
        return onTo__1(o, v)
    u__2391 = x
    if ((u__2391.v__ if u__2391.tag__ == 23 else None) is not None):
        return onCast__1(o, v)
    u__2392 = x
    if ((u__2392.v__ if u__2392.tag__ == 24 else None) is not None):
        return onTruth__1(o, v)
    u__2393 = x
    if ((u__2393.v__ if u__2393.tag__ == 25 else None) is not None):
        return onNot__1(o, v)
    u__2394 = x
    if (y := (u__2394.v__ if u__2394.tag__ == 26 else None)) is not None:
        return onLogic__1(o, y, v)
    u__2395 = x
    if (y := (u__2395.v__ if u__2395.tag__ == 27 else None)) is not None:
        return onCompare__1(o, y, v)
    u__2396 = x
    if (y := (u__2396.v__ if u__2396.tag__ == 28 else None)) is not None:
        return onBinary__1(o, y, v)
    u__2397 = x
    if (y := (u__2397.v__ if u__2397.tag__ == 29 else None)) is not None:
        return onWraps__1(o, y, v)
    u__2398 = x
    if ((u__2398.v__ if u__2398.tag__ == 30 else None) is not None):
        return onFlip__1(o, v)
    u__2399 = x
    if ((u__2399.v__ if u__2399.tag__ == 31 else None) is not None):
        return onSelect__1(o, v)
    u__2400 = x
    if (y := (u__2400.v__ if u__2400.tag__ == 32 else None)) is not None:
        return onField__1(o, y, v)
    u__2401 = x
    if (y := (u__2401.v__ if u__2401.tag__ == 33 else None)) is not None:
        return onVariant__1(o, y, v)
    u__2402 = x
    if (y := (u__2402.v__ if u__2402.tag__ == 34 else None)) is not None:
        return onVariantAt__1(o, y, v)
    u__2403 = x
    if (y := (u__2403.v__ if u__2403.tag__ == 35 else None)) is not None:
        return onTakeVariant__1(o, y, v)
    u__2404 = x
    if (y := (u__2404.v__ if u__2404.tag__ == 36 else None)) is not None:
        return onBits__1(o, y, v)
    u__2405 = x
    if ((u__2405.v__ if u__2405.tag__ == 37 else None) is not None):
        return onIndex__1(o, v)
    u__2406 = x
    if ((u__2406.v__ if u__2406.tag__ == 38 else None) is not None):
        return onDeref__1(o, v)
    u__2407 = x
    if ((u__2407.v__ if u__2407.tag__ == 39 else None) is not None):
        return onAddress__1(o, v)
    u__2408 = x
    if ((u__2408.v__ if u__2408.tag__ == 40 else None) is not None):
        return onItems__1(o, v)
    u__2409 = x
    if ((u__2409.v__ if u__2409.tag__ == 41 else None) is not None):
        return onCount__1(o, v)
    u__2410 = x
    if ((u__2410.v__ if u__2410.tag__ == 42 else None) is not None):
        return onSlice__1(o, v)
    u__2411 = x
    if ((u__2411.v__ if u__2411.tag__ == 43 else None) is not None):
        return onSliced__1(o, v)
    u__2412 = x
    if ((u__2412.v__ if u__2412.tag__ == 44 else None) is not None):
        return onListed__1(o, v)
    u__2413 = x
    if ((u__2413.v__ if u__2413.tag__ == 45 else None) is not None):
        return onList__1(o, v)
    u__2414 = x
    if ((u__2414.v__ if u__2414.tag__ == 46 else None) is not None):
        return onTuple__1(o, v)
    u__2415 = x
    if (y := (u__2415.v__ if u__2415.tag__ == 47 else None)) is not None:
        return onWhole__1(o, y, v)
    u__2416 = x
    if (y := (u__2416.v__ if u__2416.tag__ == 48 else None)) is not None:
        return onNew__1(o, y, v)
    u__2417 = x
    if ((u__2417.v__ if u__2417.tag__ == 49 else None) is not None):
        return onMake__1(o, v)
    u__2418 = x
    if (y := (u__2418.v__ if u__2418.tag__ == 50 else None)) is not None:
        return onConstruct__1(o, y, v)
    u__2419 = x
    if (y := (u__2419.v__ if u__2419.tag__ == 51 else None)) is not None:
        return onNewConstruct__1(o, y, v)
    u__2420 = x
    if (y := (u__2420.v__ if u__2420.tag__ == 52 else None)) is not None:
        return onCall__1(o, y, v)
    u__2421 = x
    if (y := (u__2421.v__ if u__2421.tag__ == 53 else None)) is not None:
        return onCallOfC__1(o, y, v)
    u__2422 = x
    if (y := (u__2422.v__ if u__2422.tag__ == 54 else None)) is not None:
        return onThrough__1(o, y, v)
    u__2423 = x
    if (y := (u__2423.v__ if u__2423.tag__ == 55 else None)) is not None:
        return onBlock__1(o, y, v)
    u__2424 = x
    if (y := (u__2424.v__ if u__2424.tag__ == 56 else None)) is not None:
        return onGot__1(o, y, v)
    fatal__1(b'sk: a Kind of none')


# vec.sk:18
def all__88(v):
    return part__(array__(v.items.a), 0, v.count)


# out.sk:81
def areIdle__1(all_):
    for v in each__35(all_):
        if (not isIdle__1(v)):
            return False
    return True


# python.sk:735
def within__3(at, v):
    if (at__46(v.of, 1).v.known is not None):
        return at
    count = said__4(num__2(at__46(v.of, 0).v.t.count))
    return filled__2(b'n__ if (n__ := %) < % else outside__(n__, %)', array__([at, count, count]))


# python.sk:470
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


# python.sk:848
def around__2(t, of):
    if isSigned__1(t):
        return filled__2(b'signed__(%, %)', array__([of, said__4(num__2(t.count))]))
    most = (18446744073709551615 >> by__((n__ if 0 <= (n__ := 64 - t.count) else over__()), 64))
    return filled__2(b'(% & %)', array__([of, said__4(num__5(most))]))


# vec.sk:26
def room__51(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__66(v, count):
    while True:
        gives__2425 = max__1(room__51(v), 4)
        break
        break
    room_ = gives__2425
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Around__1(), Around__1.copy__)
    return ()


# tree.sk:610
def asStep__16(of, at, first):
    return Step__1(at, first, StepIs__1(0, of))


# vec.sk:18
def all__89(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:109
def at__88(v, i):
    return (s__2426 := all__100(v)).a[s__2426.o + (n__ if (n__ := i) < s__2426.n else outside__(n__, s__2426.n))]


# vec.sk:18
def all__90(v):
    return part__(array__(v.items.a), 0, v.count)


# numbers.sk:19
def same__7(a, b):
    return ((a.below == b.below) and (a.size == b.size))


class Error__42(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        if self.tag__ == 1:
            return Error__42(1, copy__2(self.v__))
        return Error__42(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


# numbers.sk:78
def times__1(a, b):
    size = ((a.size * b.size) & 18446744073709551615)
    if ((a.size != 0) and ((size // some__(a.size)) != b.size)):
        return None
    return signed__1((a.below != b.below), size)


# typed.sk:300
def kItems__1():
    return Kind__1(40, ())


class Vec__60(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__60(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# calls.sk:722
def fitting__1(k, fns, args, types, on, to_):
    for f in each__8(fns.of):
        if (args.n == size__12(f.params)):
            if (types.n <= size__5(f.letters)):
                tried__157 = fits__2(k, f, args, types, on)
                got__2427 = value__56(tried__157)
                if got__2427 is None:
                    return Error__1(0, error__61(tried__157))
                if (one_ := got__2427[0]) is not None:
                    pushBack__57(to_, one_)
    return Error__1(1, ())


class Error__43(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        return Error__43(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


# vec.sk:7
def size__63(v):
    return v.count


# vec.sk:113
def each__38(v):
    for i in range(size__63(v)):
        yield at__94(v, i).v


# calls.sk:857
def unchosen__1(k, name, at, given_, on, typed_, fit, all_):
    fns = Vec__17()
    for one_ in each__38(fit):
        pushBack__8(fns, one_.f)
    if (not (size__16(fns) != 0)):
        append__17(fns, all__22(all_.of))
    if ((size__16(fns) == 1) and (not typed_)):
        tried__165 = misgiven__1(k, name, at, given_, on, at__81(fns, 0).v)
        got__2428 = value__1(tried__165)
        if got__2428 is None:
            return Error__1(0, error__1(tried__165))
    b = Vec__5()
    for v in each__35(given_):
        u__2429 = v.is_
        if (not ((u__2429.v__ if u__2429.tag__ == 12 else None) is not None)):
            if (size__2(b) != 0):
                append__2(b, b', ')
            append__8(b, v.t)
    said_ = text__1(all__1(b))
    clear__4(b)
    for f in each__8(fns):
        append__2(b, b'\n    ')
        append__5(b, said__3(f))
    if (size__63(fit) != 0):
        return Error__1(0, error__18(at, b'each of these takes (%), and none is of less than the others%', array__([said_, text__1(all__1(b))])))
    return Error__1(0, error__18(at, b'none of these takes (%)%', array__([said_, text__1(all__1(b))])))


# check.sk:1600
def inferred__1(k, f, values, letters):
    for i in range(values.n):
        u__2430 = values.a[values.o + (n__ if (n__ := i) < values.n else outside__(n__, values.n))].is_
        if (e := (u__2430.v__ if u__2430.tag__ == 13 else None)) is not None:
            v = values.a[values.o + (n__ if (n__ := i) < values.n else outside__(n__, values.n))]
            of = there__1(at__26(f.params, i).v)
            if (of.kind == 12):
                params = Vec__1()
                for t in each__28(takes__3(of)):
                    pushBack__1(params, replaced__1(t, letters))
                for j in range(size__12(params)):
                    if isOpen__1(at__5(params, j).v):
                        if (name := at__25(e.head.params, j).name) is not None:
                            return Error__1(0, error__20(name, array__([b'what is %? Nothing that is given here says it: ', b'fn(%: T)']), array__([name.text, name.text])))
                if isOpen__1(replaced__1(to__1(of), letters)):
                    tried__295 = lambda__1(k, v, e, all__12(params), None, of.throws_)
                    got__2431 = value__13(tried__295)
                    if got__2431 is None:
                        return Error__1(0, error__16(tried__295))
                    result = to__1(got__2431.t)
                    if (not relaxed__1(result, to__1(of), letters)):
                        return Error__1(0, error__20(v.at, array__([b'this function gives a %, and a % is needed, by ', b'%']), array__([said__5(result), said__5(replaced__1(to__1(of), letters)), said__3(f)])))
    return Error__1(1, ())


class Error__44(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        return Error__44(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


# names.sk:323
def value__55(n, name, at):
    tried__8 = find__17(n, name, 0, 4, at)
    got__2432 = value__39(tried__8)
    if got__2432 is None:
        return Error__36(0, error__45(tried__8))
    got_ = got__2432[0]
    got__2433 = copy__4(got_)
    if got__2433 is None:
        return none__1(n, name, at)
    return Error__36(1, got__2433)


# check.sk:1228
def isCallable__1(what, name, at):
    if has__14(what, b'twice'):
        return Error__1(0, error__17(at, b'% comes back twice: no function here does', name))
    if has__14(what, b'inline'):
        return Error__1(0, error__17(at, b"% is in a header of C's, and in no library", name))
    return Error__1(1, ())


# check.sk:1211
def takesOfC__1(what):
    all_ = Types__1()
    for param in each__31(must__1(what, b'params').of):
        pushBack__1(all_.of, typeOfC__1(at__73(param.of, 1).v))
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
def has__14(j, key):
    return (get__17(j, key) is not None)


# check.sk:1220
def symbolOf__1(what, name):
    if (of := get__17(what, b'symbol')) is not None:
        return of.text
    return name


# typed.sk:130
def kOfC__1(name, of):
    return Kind__1(6, VOfC__1(name, of))


# typed.sk:135
def kPlaceOfC__1(name, of):
    return Kind__1(7, VOfC__1(name, of))


# names.sk:154
def numeral__1(j):
    s = all__2(j.text)
    below = (s.a[s.o + (n__ if (n__ := 0) < s.n else outside__(n__, s.n))] == 45)
    n = 0
    for b in each__10(s):
        if (b != 45):
            n = (n__ if (n__ := (n__ if (n__ := n * 10) <= 18446744073709551615 else over__()) + digit__1(b)) <= 18446744073709551615 else over__())
    return signed__1(below, n)


# typed.sk:215
def kCast__1():
    return Kind__1(23, ())


# check.sk:1296
def anything__1(k, name, v):
    tried__282 = some__1(v)
    got__2434 = value__13(tried__282)
    if got__2434 is None:
        return Error__12(0, error__16(tried__282))
    got__2434
    t = there__1(v.t)
    if (t.kind == 14):
        for name_ in split__1(bytesOf__(b'i32 u32 i64'), 32):
            if (of := get__21(G__.plain, name_)) is not None:
                tried__283 = suits__1(v, of)
                got__2435 = value__5(tried__283)
                if got__2435 is None:
                    return Error__12(0, error__6(tried__283))
                if got__2435:
                    return given__1(k, v, of, v.at)
        return given__1(k, v, int__1(7), v.at)
    if (t.kind == 15):
        return given__1(k, v, maybe__1(pointer__1(int__1(4), False)), v.at)
    if (t.kind == 7):
        while True:
            if (to__1(t).kind == 10):
                gives__2436 = to__1(to__1(t))
                break
            else:
                gives__2436 = to__1(t)
                break
            break
        of = gives__2436
        if lives__1(k.p, of):
            return Error__12(0, error__18(v.at, b'C is given no % as a %: a GC has it, and moves it', array__([said__5(t), said__5(pointer__1(int__1(4), False))])))
        return Error__12(1, with__1(asValue__1(kCast__1(), maybe__1(pointer__1(int__1(4), False)), v.at), v))
    if (((((t.kind != 0) and (t.kind != 2)) and (t.kind != 1)) and (t.kind != 4)) and (not isFnOfC__1(t))):
        return Error__12(0, error__18(v.at, b'% is given numbers and pointers, not %', array__([name, article__2(t)])))
    return Error__12(1, v)


# typed.sk:365
def kCallOfC__1(name, of):
    return Kind__1(53, VOfC__1(name, of))


# typed.sk:255
def kSelect__1():
    return Kind__1(31, ())


# core.sk:153
def all__91(s):
    return s


# calls.sk:1020
def typeIn__1(k, e):
    if (size__36(e.types) != 1):
        return Error__7(1, nothing__1())
    return typeOf__3(k.p, at__68(e.types, 0), k.letters)


# calls.sk:1042
def isAddress__1(s):
    t = there__1(s)
    return (((t.kind == 7) or (t.kind == 4)) or isFnOfC__1(t))


# typed.sk:315
def kSliced__1():
    return Kind__1(43, ())


# calls.sk:1125
def isString__1(e):
    u__2437 = e.is_
    return (((u__2437.v__ if u__2437.tag__ == 14 else None) is not None) and (e.at.kind == 3))


# calls.sk:1130
def directory__1(path):
    size = 0
    for i in range(path.n):
        if (path.a[path.o + (n__ if (n__ := i) < path.n else outside__(n__, path.n))] == 47):
            size = (n__ if (n__ := i + 1) <= 4294967295 else over__())
    return size


# typed.sk:120
def kEmbed__1(bytes_):
    return Kind__1(4, bytes_)


# map.sk:79
def get__19(m, key):
    got__2438 = which__22(m, key)
    if got__2438 is None:
        return None
    i = got__2438
    return at__95(m.entries, i).value


class Error__45(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        return Error__45(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


# map.sk:131
def put__25(m, key, value):
    if (at := find__19(m, key)) is not None:
        at.v = value
    else:
        add__19(m, Keyed__17(key, value, hash__1(key)))
    return ()


# vec.sk:18
def all__92(v):
    return part__(array__(v.items.a), 0, v.count)


class Error__46(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        return Error__46(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


# vec.sk:7
def size__64(v):
    return v.count


# vec.sk:109
def at__89(v, i):
    return (s__2439 := all__101(v)).a[s__2439.o + (n__ if (n__ := i) < s__2439.n else outside__(n__, s__2439.n))]


# calls.sk:100
def isNamed__2(w):
    return (all__2(w.name).n != 0)


# vec.sk:67
def pushBack__55(v, item):
    if (v.count == room__57(v)):
        grow__72(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__2440 := array__(v.items.a)).a[s__2440.o + (n__ if (n__ := v.count) < s__2440.n else outside__(n__, s__2440.n))] = item
    v.count = ((v.count + 1) & 4294967295)
    return ()


# vec.sk:26
def room__52(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__67(v, count):
    while True:
        gives__2441 = max__1(room__52(v), 4)
        break
        break
    room_ = gives__2441
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Ending__1(), Ending__1.copy__)
    return ()


# map.sk:53
def size__65(m):
    return size__21(m.entries)


# vec.sk:86
def pop__10(v):
    if (not (v.count != 0)):
        return None
    v.count = (n__ if 0 <= (n__ := v.count - 1) else over__())
    return (s__2442 := array__(v.items.a)).a[s__2442.o + (n__ if (n__ := v.count) < s__2442.n else outside__(n__, s__2442.n))]


class Error__47(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        return Error__47(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


# core.sk:153
def all__93(s):
    return s


# vec.sk:26
def room__53(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__68(v, count):
    while True:
        gives__2443 = max__1(room__53(v), 4)
        break
        break
    room_ = gives__2443
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Labelled__1(), Labelled__1.copy__)
    return ()


# vec.sk:18
def all__94(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:11
def all__95(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:11
def all__96(v):
    return part__(array__(v.items.a), 0, v.count)


# types.sk:425
def copied__2(l):
    made = Letters__1()
    append__7(made.names, all__14(l.names))
    append__18(made.types, all__38(l.types))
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
            pushBack__58(j.of, read__2(r))
            takes__5(r, 44)
    elif takes__5(r, 123):
        j.kind = 4
        while (not takes__5(r, 125)):
            pushBack__2(j.keys, string__3(r))
            need__2(r, 58)
            pushBack__58(j.of, read__2(r))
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
def all__97(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__54(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__69(v, count):
    while True:
        gives__2444 = max__1(room__54(v), 4)
        break
        break
    room_ = gives__2444
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Keyed__16(), Keyed__16.copy__)
    return ()


# steps.sk:169
def isType__1(k, e):
    u__2445 = e.is_
    got__2446 = (u__2445.v__ if u__2445.tag__ == 13 else None)
    if got__2446 is None:
        return False
    of = got__2446
    return (((has__13(k.letters, of.name) or has__9(G__.plain, of.name)) or has__8(k.p.records, of.name)) or has__10(k.p.aliases, of.name))


# steps.sk:181
def typeSaid__1(k, e):
    u__2447 = e.is_
    got__2448 = (u__2447.v__ if u__2447.tag__ == 13 else None)
    if got__2448 is None:
        return Error__7(0, error__10(e.at, b'a when asks of a type that has a name'))
    of = got__2448
    none = Vec__46()
    named_ = asShape__7(Named__1(name=of.name, args=taken__(none, Vec__46(), 0)), e.at)
    return typeOf__3(k.p, named_, k.letters)


# vec.sk:26
def room__55(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__70(v, count):
    while True:
        gives__2449 = max__1(room__55(v), 4)
        break
        break
    room_ = gives__2449
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Gives__1(), Gives__1.copy__)
    return ()


# vec.sk:11
def all__98(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:110
def at__90(v, i):
    return item__(all__24(v), i)


# vec.sk:110
def at__91(v, i):
    return item__(all__102(v), i)


# vec.sk:11
def all__99(v):
    return part__(array__(v.items.a), 0, v.count)


# map.sk:79
def get__20(m, key):
    got__2450 = which__23(m, key)
    if got__2450 is None:
        return None
    i = got__2450
    return at__96(m.entries, i).value


class Error__48(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        return Error__48(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


# map.sk:131
def put__26(m, key, value):
    if (at := find__20(m, key)) is not None:
        at.v = value
    else:
        add__20(m, Keyed__18(key, value, hash__4(key)))
    return ()


# errors.sk:310
def ofLibrary__1(e, name, t, x):
    got__2451 = get__3(e.p.functions, text__2(name))
    if got__2451 is None:
        return Error__12(0, error__17(x.at, b'the library has no %', text__2(name)))
    fns = got__2451
    f = at__81(fns.of, 0).v
    letters = Letters__1()
    put__11(letters, at__12(f.letters, 0).v, t)
    return Error__12(1, call__1(instance__1(e.p, f, letters, x.at), x))


# errors.sk:383
def put__27(s, of_):
    pushBack__19(s.of, asAct__9(of_, s.at))
    return ()


# typed.sk:386
def written__2(o, x, v):
    u__2452 = x
    if ((u__2452.v__ if u__2452.tag__ == 0 else None) is not None):
        return onConst__2(o, v)
    u__2453 = x
    if ((u__2453.v__ if u__2453.tag__ == 1 else None) is not None):
        return onUnit__2(o, v)
    u__2454 = x
    if ((u__2454.v__ if u__2454.tag__ == 2 else None) is not None):
        return onNull__2(o, v)
    u__2455 = x
    if (y := (u__2455.v__ if u__2455.tag__ == 3 else None)) is not None:
        return onText__2(o, y, v)
    u__2456 = x
    if (y := (u__2456.v__ if u__2456.tag__ == 4 else None)) is not None:
        return onEmbed__2(o, y, v)
    u__2457 = x
    if (y := (u__2457.v__ if u__2457.tag__ == 5 else None)) is not None:
        return onFunction__2(o, y, v)
    u__2458 = x
    if (y := (u__2458.v__ if u__2458.tag__ == 6 else None)) is not None:
        return onOfC__2(o, y, v)
    u__2459 = x
    if (y := (u__2459.v__ if u__2459.tag__ == 7 else None)) is not None:
        return onPlaceOfC__2(o, y, v)
    u__2460 = x
    if (y := (u__2460.v__ if u__2460.tag__ == 8 else None)) is not None:
        return onSize__2(o, y, v)
    u__2461 = x
    if (y := (u__2461.v__ if u__2461.tag__ == 9 else None)) is not None:
        return onLocal__2(o, y, v)
    u__2462 = x
    if (y := (u__2462.v__ if u__2462.tag__ == 10 else None)) is not None:
        return onGlobal__2(o, y, v)
    u__2463 = x
    if (y := (u__2463.v__ if u__2463.tag__ == 11 else None)) is not None:
        return onNamed__2(o, y, v)
    u__2464 = x
    if (y := (u__2464.v__ if u__2464.tag__ == 12 else None)) is not None:
        return onMade__2(o, y, v)
    u__2465 = x
    if (y := (u__2465.v__ if u__2465.tag__ == 13 else None)) is not None:
        return onUntyped__2(o, y, v)
    u__2466 = x
    if (y := (u__2466.v__ if u__2466.tag__ == 14 else None)) is not None:
        return onLambda__2(o, y, v)
    u__2467 = x
    if (y := (u__2467.v__ if u__2467.tag__ == 15 else None)) is not None:
        return onClosure__2(o, y, v)
    u__2468 = x
    if (y := (u__2468.v__ if u__2468.tag__ == 16 else None)) is not None:
        return onLater__2(o, y, v)
    u__2469 = x
    if ((u__2469.v__ if u__2469.tag__ == 17 else None) is not None):
        return onRaise__2(o, v)
    u__2470 = x
    if ((u__2470.v__ if u__2470.tag__ == 18 else None) is not None):
        return onCaught__2(o, v)
    u__2471 = x
    if ((u__2471.v__ if u__2471.tag__ == 19 else None) is not None):
        return onAs__2(o, v)
    u__2472 = x
    if ((u__2472.v__ if u__2472.tag__ == 20 else None) is not None):
        return onWiden__2(o, v)
    u__2473 = x
    if ((u__2473.v__ if u__2473.tag__ == 21 else None) is not None):
        return onWrap__2(o, v)
    u__2474 = x
    if ((u__2474.v__ if u__2474.tag__ == 22 else None) is not None):
        return onTo__2(o, v)
    u__2475 = x
    if ((u__2475.v__ if u__2475.tag__ == 23 else None) is not None):
        return onCast__2(o, v)
    u__2476 = x
    if ((u__2476.v__ if u__2476.tag__ == 24 else None) is not None):
        return onTruth__2(o, v)
    u__2477 = x
    if ((u__2477.v__ if u__2477.tag__ == 25 else None) is not None):
        return onNot__2(o, v)
    u__2478 = x
    if (y := (u__2478.v__ if u__2478.tag__ == 26 else None)) is not None:
        return onLogic__2(o, y, v)
    u__2479 = x
    if (y := (u__2479.v__ if u__2479.tag__ == 27 else None)) is not None:
        return onCompare__2(o, y, v)
    u__2480 = x
    if (y := (u__2480.v__ if u__2480.tag__ == 28 else None)) is not None:
        return onBinary__2(o, y, v)
    u__2481 = x
    if (y := (u__2481.v__ if u__2481.tag__ == 29 else None)) is not None:
        return onWraps__2(o, y, v)
    u__2482 = x
    if ((u__2482.v__ if u__2482.tag__ == 30 else None) is not None):
        return onFlip__2(o, v)
    u__2483 = x
    if ((u__2483.v__ if u__2483.tag__ == 31 else None) is not None):
        return onSelect__2(o, v)
    u__2484 = x
    if (y := (u__2484.v__ if u__2484.tag__ == 32 else None)) is not None:
        return onField__2(o, y, v)
    u__2485 = x
    if (y := (u__2485.v__ if u__2485.tag__ == 33 else None)) is not None:
        return onVariant__2(o, y, v)
    u__2486 = x
    if (y := (u__2486.v__ if u__2486.tag__ == 34 else None)) is not None:
        return onVariantAt__2(o, y, v)
    u__2487 = x
    if (y := (u__2487.v__ if u__2487.tag__ == 35 else None)) is not None:
        return onTakeVariant__2(o, y, v)
    u__2488 = x
    if (y := (u__2488.v__ if u__2488.tag__ == 36 else None)) is not None:
        return onBits__2(o, y, v)
    u__2489 = x
    if ((u__2489.v__ if u__2489.tag__ == 37 else None) is not None):
        return onIndex__2(o, v)
    u__2490 = x
    if ((u__2490.v__ if u__2490.tag__ == 38 else None) is not None):
        return onDeref__2(o, v)
    u__2491 = x
    if ((u__2491.v__ if u__2491.tag__ == 39 else None) is not None):
        return onAddress__2(o, v)
    u__2492 = x
    if ((u__2492.v__ if u__2492.tag__ == 40 else None) is not None):
        return onItems__2(o, v)
    u__2493 = x
    if ((u__2493.v__ if u__2493.tag__ == 41 else None) is not None):
        return onCount__2(o, v)
    u__2494 = x
    if ((u__2494.v__ if u__2494.tag__ == 42 else None) is not None):
        return onSlice__2(o, v)
    u__2495 = x
    if ((u__2495.v__ if u__2495.tag__ == 43 else None) is not None):
        return onSliced__2(o, v)
    u__2496 = x
    if ((u__2496.v__ if u__2496.tag__ == 44 else None) is not None):
        return onListed__2(o, v)
    u__2497 = x
    if ((u__2497.v__ if u__2497.tag__ == 45 else None) is not None):
        return onList__2(o, v)
    u__2498 = x
    if ((u__2498.v__ if u__2498.tag__ == 46 else None) is not None):
        return onTuple__2(o, v)
    u__2499 = x
    if (y := (u__2499.v__ if u__2499.tag__ == 47 else None)) is not None:
        return onWhole__2(o, y, v)
    u__2500 = x
    if (y := (u__2500.v__ if u__2500.tag__ == 48 else None)) is not None:
        return onNew__2(o, y, v)
    u__2501 = x
    if ((u__2501.v__ if u__2501.tag__ == 49 else None) is not None):
        return onMake__2(o, v)
    u__2502 = x
    if (y := (u__2502.v__ if u__2502.tag__ == 50 else None)) is not None:
        return onConstruct__2(o, y, v)
    u__2503 = x
    if (y := (u__2503.v__ if u__2503.tag__ == 51 else None)) is not None:
        return onNewConstruct__2(o, y, v)
    u__2504 = x
    if (y := (u__2504.v__ if u__2504.tag__ == 52 else None)) is not None:
        return onCall__2(o, y, v)
    u__2505 = x
    if (y := (u__2505.v__ if u__2505.tag__ == 53 else None)) is not None:
        return onCallOfC__2(o, y, v)
    u__2506 = x
    if (y := (u__2506.v__ if u__2506.tag__ == 54 else None)) is not None:
        return onThrough__2(o, y, v)
    u__2507 = x
    if (y := (u__2507.v__ if u__2507.tag__ == 55 else None)) is not None:
        return onBlock__2(o, y, v)
    u__2508 = x
    if (y := (u__2508.v__ if u__2508.tag__ == 56 else None)) is not None:
        return onGot__2(o, y, v)
    fatal__1(b'sk: a Kind of none')


# go.sk:380
def isMade__3(v):
    is_ = v.is_
    u__2509 = is_
    t__2510 = ((u__2509.v__ if u__2509.tag__ == 5 else None) is not None)
    if not t__2510:
        u__2511 = is_
        t__2510 = ((u__2511.v__ if u__2511.tag__ == 14 else None) is not None)
    t__2512 = t__2510
    if not t__2512:
        u__2513 = is_
        t__2512 = ((u__2513.v__ if u__2513.tag__ == 6 else None) is not None)
    t__2514 = t__2512
    if not t__2514:
        u__2515 = is_
        t__2514 = ((u__2515.v__ if u__2515.tag__ == 15 else None) is not None)
    t__2516 = t__2514
    if not t__2516:
        u__2517 = is_
        t__2516 = ((u__2517.v__ if u__2517.tag__ == 16 else None) is not None)
    return t__2516


class Vec__61(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__61(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# vec.sk:67
def pushBack__56(v, item):
    if (v.count == room__58(v)):
        grow__73(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__2518 := array__(v.items.a)).a[s__2518.o + (n__ if (n__ := v.count) < s__2518.n else outside__(n__, s__2518.n))] = item
    v.count = ((v.count + 1) & 4294967295)
    return ()


# vec.sk:110
def at__92(v, i):
    return item__(all__103(v), i)


class Vec__62(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__62(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# vec.sk:47
def resize__4(v, count):
    if (count > room__59(v)):
        grow__74(v, count)
    for i in range(v.count, count):
        zero = Box__(False)
        (s__2519 := array__(v.items.a)).a[s__2519.o + (n__ if (n__ := i) < s__2519.n else outside__(n__, s__2519.n))] = takenValue__(zero, False)
    v.count = count
    return ()


# go.sk:275
def isCall__1(v):
    is_ = v.is_
    u__2520 = is_
    if (call := (u__2520.v__ if u__2520.tag__ == 52 else None)) is not None:
        return ((not call.fn_.foreign) or is__2(call.fn_.name, b'take'))
    u__2521 = is_
    t__2522 = ((u__2521.v__ if u__2521.tag__ == 53 else None) is not None)
    if not t__2522:
        u__2523 = is_
        t__2522 = ((u__2523.v__ if u__2523.tag__ == 54 else None) is not None)
    t__2524 = t__2522
    if not t__2524:
        u__2525 = is_
        t__2524 = ((u__2525.v__ if u__2525.tag__ == 50 else None) is not None)
    t__2526 = t__2524
    if not t__2526:
        u__2527 = is_
        t__2526 = ((u__2527.v__ if u__2527.tag__ == 51 else None) is not None)
    t__2528 = t__2526
    if not t__2528:
        u__2529 = is_
        t__2528 = ((u__2529.v__ if u__2529.tag__ == 16 else None) is not None)
    t__2530 = t__2528
    if not t__2530:
        u__2531 = is_
        t__2530 = ((u__2531.v__ if u__2531.tag__ == 35 else None) is not None)
    return t__2530


# vec.sk:110
def at__93(v, i):
    return item__(all__104(v), i)


class Error__49(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        return Error__49(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


# python.sk:317
def isSame__2(v):
    t__2532 = isFixed__1(v)
    if t__2532:
        u__2533 = v.is_
        t__2532 = (not ((u__2533.v__ if u__2533.tag__ == 56 else None) is not None))
    t__2534 = t__2532
    if t__2534:
        u__2535 = v.is_
        t__2534 = (not ((u__2535.v__ if u__2535.tag__ == 55 else None) is not None))
    return t__2534


# vec.sk:26
def room__56(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__71(v, count):
    while True:
        gives__2536 = max__1(room__56(v), 4)
        break
        break
    room_ = gives__2536
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, None)
    return ()


# python.sk:491
def onConst__1(unread__2537, unread__2538):
    fatal__1(b'shiton: a number nobody knows, in Python')


# python.sk:495
def onUnit__1(unread__2539, unread__2540):
    return Error__3(1, text__2(b'()'))


# python.sk:499
def onNull__1(unread__2541, unread__2542):
    return Error__3(1, text__2(b'None'))


# python.sk:503
def onText__1(unread__2543, x, unread__2544):
    return Error__3(1, inPython__1(all__2(x)))


# python.sk:507
def onEmbed__1(unread__2545, x, unread__2546):
    return Error__3(1, filled__2(b'bytesOf__(%)', array__([inPython__1(all__2(x))])))


# python.sk:539
def onFunction__1(y, x, v):
    tried__558 = notByHand__1(v)
    got__2547 = value__1(tried__558)
    if got__2547 is None:
        return Error__3(0, error__1(tried__558))
    return Error__3(1, function__4(y, x))


# python.sk:554
def onOfC__1(y, x, v):
    return ofC__3(y, x.name, v.at)


# python.sk:558
def onPlaceOfC__1(y, x, v):
    return ofC__3(y, x.name, v.at)


# python.sk:572
def onSize__1(unread__2548, x, v):
    if (x.kind != 0):
        return Error__3(0, noPython__1(v.at, b'does not know how large a % is', array__([said__5(x)])))
    return Error__3(1, said__4(num__2((x.count // 8))))


# python.sk:579
def onLocal__1(y, x, unread__2549):
    return Error__3(1, local__3(y, x, False))


# python.sk:603
def onGlobal__1(y, x, unread__2550):
    of = x
    if (name := of.called) is not None:
        return Error__3(1, name)
    name = filled__2(b'G__.%', array__([own__2(y, of.name)]))
    of.called = name
    tried__563 = knownGlobal__1(y.p, of)
    got__2551 = value__7(tried__563)
    if got__2551 is None:
        return Error__3(0, error__8(tried__563))
    t = got__2551
    was = Vec__2()
    swap__(was, y.lines, 0)
    deep = y.deep
    frame = y.frame
    y.deep = 0
    y.frame = PyFrame__1()
    while True:
        if (v := of.value) is not None:
            tried__564 = given__5(y, v)
            got__2553 = value__3(tried__564)
            if got__2553 is None:
                return Error__3(0, error__3(tried__564))
            gives__2552 = got__2553
            break
        else:
            tried__565 = zero__1(y, t)
            got__2554 = value__3(tried__565)
            if got__2554 is None:
                return Error__3(0, error__3(tried__565))
            gives__2552 = got__2554
            break
        break
    value = gives__2552
    say__6(y, b'% = %', array__([name, value]))
    append__7(y.globals_, all__8(y.lines))
    y.deep = deep
    y.frame = frame
    swap__(was, y.lines, 0)
    return Error__3(1, name)


# python.sk:631
def onNamed__1(unread__2555, unread__2556, unread__2557):
    fatal__1(b'shiton: functions of a name, in Python')


# python.sk:635
def onMade__1(unread__2558, unread__2559, unread__2560):
    fatal__1(b'shiton: what is to be made, in Python')


# python.sk:639
def onUntyped__1(unread__2561, unread__2562, unread__2563):
    fatal__1(b'shiton: a function of no type, in Python')


# python.sk:1259
def onLambda__1(y, x, v):
    tried__704 = notByHand__1(v)
    got__2564 = value__1(tried__704)
    if got__2564 is None:
        return Error__3(0, error__1(tried__704))
    vars_ = Vec__42()
    for of in each__22(x.vars_):
        pushBack__21(vars_, of)
    result = orElse__5(x.result, nothing__1())
    return made__2(y, all__28(vars_), all__26(x.body), False, ((result is nothing__1()) and (not x.leaves)))


# python.sk:1275
def onClosure__1(y, x, unread__2565):
    tried__707 = made__2(y, array__([]), all__77(x.steps), True, False)
    got__2566 = value__3(tried__707)
    if got__2566 is None:
        return Error__3(0, error__3(tried__707))
    return Error__3(1, filled__2(b'Iter__(%)', array__([got__2566])))


# python.sk:1281
def onLater__1(y, x, unread__2567):
    call_ = x
    u__2568 = call_.is_
    got__2569 = (u__2568.v__ if u__2568.tag__ == 52 else None)
    if got__2569 is None:
        fatal__1(b'shiton: a call for later of nothing')
    of = got__2569
    all_ = Vec__2()
    name = function__4(y, of)
    tried__708 = several__1(y, all__67(call_.of))
    got__2570 = value__46(tried__708)
    if got__2570 is None:
        return Error__3(0, error__51(tried__708))
    args = got__2570
    pushBack__2(all_, name)
    append__7(all_, all__8(args.of))
    return Error__3(1, filled__2(b'Iter__(%)', array__([listed__1(all__8(all_))])))


# python.sk:1183
def onRaise__1(unread__2571, unread__2572):
    fatal__1(b'shiton: a call that throws, in Python')


# python.sk:1187
def onCaught__1(unread__2573, unread__2574):
    fatal__1(b'shiton: a call that throws, in Python')


# python.sk:925
def onAs__1(y, v):
    double = (isDouble__1(v.t) and (not isDouble__1(at__70(v.of, 0).v.t)))
    t__2576 = (b'(%,)' if double else b'%')
    tried__570 = given__5(y, at__70(v.of, 0).v)
    got__2575 = value__3(tried__570)
    if got__2575 is None:
        return Error__3(0, error__3(tried__570))
    return Error__3(1, filled__2(t__2576, array__([got__2575])))


# python.sk:915
def onWiden__1(y, v):
    return given__5(y, at__70(v.of, 0).v)


# python.sk:934
def onWrap__1(y, v):
    tried__575 = py__1(y, at__70(v.of, 0).v)
    got__2577 = value__3(tried__575)
    if got__2577 is None:
        return Error__3(0, error__3(tried__575))
    of = got__2577
    if (at__70(v.of, 0).v.t is boolean__1()):
        return Error__3(1, filled__2(b'int(%)', array__([of])))
    return Error__3(1, around__2(v.t, of))


# python.sk:943
def onTo__1(y, v):
    tried__578 = py__1(y, at__70(v.of, 0).v)
    got__2578 = value__3(tried__578)
    if got__2578 is None:
        return Error__3(0, error__3(tried__578))
    of = got__2578
    if (at__70(v.of, 0).v.t is boolean__1()):
        return Error__3(1, filled__2(b'int(%)', array__([of])))
    return Error__3(1, fits__1(v.t, of, True, True))


# python.sk:956
def onCast__1(y, v):
    s = there__1(at__70(v.of, 0).v.t)
    t = there__1(v.t)
    tried__584 = py__1(y, at__70(v.of, 0).v)
    got__2579 = value__3(tried__584)
    if got__2579 is None:
        return Error__3(0, error__3(tried__584))
    of = got__2579
    if (s is t):
        return Error__3(1, of)
    if ((s.kind == 7) and (t.kind == 7)):
        if ((not isThing__1(to__1(s))) and (not isThing__1(to__1(t)))):
            return Error__3(1, of)
    if ((t.kind == 4) and isOfBytes__1(s)):
        return Error__3(1, filled__2(b'text__(%)', array__([of])))
    if ((s.kind == 4) and isOfBytes__1(t)):
        return Error__3(1, filled__2(b"Item__(% + b'\\0', 0)", array__([of])))
    return Error__3(0, noPython__1(v.at, b'has no cast of a % to a %', array__([said__5(at__70(v.of, 0).v.t), said__5(v.t)])))


# python.sk:891
def onTruth__1(y, v):
    may = (at__70(v.of, 0).v.t.kind == 8)
    t__2581 = (b'(% is not None)' if may else b'(% != 0)')
    tried__588 = py__1(y, at__70(v.of, 0).v)
    got__2580 = value__3(tried__588)
    if got__2580 is None:
        return Error__3(0, error__3(tried__588))
    return Error__3(1, filled__2(t__2581, array__([got__2580])))


# python.sk:871
def onNot__1(y, v):
    tried__590 = py__1(y, at__70(v.of, 0).v)
    got__2582 = value__3(tried__590)
    if got__2582 is None:
        return Error__3(0, error__3(tried__590))
    return Error__3(1, filled__2(b'(not %)', array__([got__2582])))


# python.sk:876
def onLogic__1(y, x, v):
    a = at__70(v.of, 0).v
    b = at__70(v.of, 1).v
    if (not hasSteps__1(b)):
        tried__593 = py__1(y, a)
        got__2583 = value__3(tried__593)
        if got__2583 is None:
            return Error__3(0, error__3(tried__593))
        t__2585 = got__2583
        t__2586 = x
        tried__594 = py__1(y, b)
        got__2584 = value__3(tried__594)
        if got__2584 is None:
            return Error__3(0, error__3(tried__594))
        return Error__3(1, filled__2(b'(% % %)', array__([t__2585, t__2586, got__2584])))
    t__2588 = y
    tried__595 = py__1(y, a)
    got__2587 = value__3(tried__595)
    if got__2587 is None:
        return Error__3(0, error__3(tried__595))
    got = kept__1(t__2588, got__2587, b't')
    say__7(y, (b'if %:' if is__2(x, b'and') else b'if not %:'), got)
    y.deep = (n__ if (n__ := y.deep + 1) <= 4294967295 else over__())
    t__2591 = y
    t__2590 = got
    tried__596 = py__1(y, b)
    got__2589 = value__3(tried__596)
    if got__2589 is None:
        return Error__3(0, error__3(tried__596))
    say__6(t__2591, b'% = %', array__([t__2590, got__2589]))
    y.deep = (n__ if 0 <= (n__ := y.deep - 1) else over__())
    return Error__3(1, got)


# python.sk:898
def onCompare__1(y, x, v):
    a = at__70(v.of, 0).v
    b = at__70(v.of, 1).v
    tried__600 = several__3(y, all__67(v.of), True)
    got__2592 = value__46(tried__600)
    if got__2592 is None:
        return Error__3(0, error__51(tried__600))
    two = got__2592
    t = there__1(a.t)
    op = x
    u__2593 = a.is_
    t__2594 = ((u__2593.v__ if u__2593.tag__ == 2 else None) is not None)
    if not t__2594:
        u__2595 = b.is_
        t__2594 = ((u__2595.v__ if u__2595.tag__ == 2 else None) is not None)
    if (t__2594 or ((t.kind == 7) and isThing__1(to__1(t)))):
        op = text__2((b'is' if is__2(op, b'==') else b'is not'))
    return Error__3(1, filled__2(b'(% % %)', array__([at__12(two.of, 0).v, op, at__12(two.of, 1).v])))


# python.sk:809
def onBinary__1(y, x, v):
    tried__602 = several__1(y, all__67(v.of))
    got__2596 = value__46(tried__602)
    if got__2596 is None:
        return Error__3(0, error__51(tried__602))
    two = got__2596
    return Error__3(1, operated__1(x, v.t, at__12(two.of, 0).v, at__12(two.of, 1).v, copy__2(at__70(v.of, 1).v.known)))


# python.sk:856
def onWraps__1(y, x, v):
    tried__604 = several__1(y, all__67(v.of))
    got__2597 = value__46(tried__604)
    if got__2597 is None:
        return Error__3(0, error__51(tried__604))
    two = got__2597
    return Error__3(1, around__2(v.t, filled__2(b'(% % %)', array__([at__12(two.of, 0).v, x, at__12(two.of, 1).v]))))


# python.sk:861
def onFlip__1(y, v):
    tried__606 = py__1(y, at__70(v.of, 0).v)
    got__2598 = value__3(tried__606)
    if got__2598 is None:
        return Error__3(0, error__3(tried__606))
    of = got__2598
    if isSigned__1(v.t):
        return Error__3(1, filled__2(b'(~%)', array__([of])))
    most = (18446744073709551615 >> by__((n__ if 0 <= (n__ := 64 - v.t.count) else over__()), 64))
    return Error__3(1, filled__2(b'(% ^ %)', array__([of, said__4(num__5(most))])))


# python.sk:980
def onSelect__1(y, v):
    if (hasSteps__1(at__70(v.of, 1).v) or hasSteps__1(at__70(v.of, 2).v)):
        tried__611 = several__1(y, all__67(v.of))
        got__2599 = value__46(tried__611)
        if got__2599 is None:
            return Error__3(0, error__51(tried__611))
        all_ = got__2599
        return Error__3(1, filled__2(b'(% if % else %)', array__([at__12(all_.of, 1).v, at__12(all_.of, 0).v, at__12(all_.of, 2).v])))
    tried__612 = given__5(y, at__70(v.of, 1).v)
    got__2600 = value__3(tried__612)
    if got__2600 is None:
        return Error__3(0, error__3(tried__612))
    a = got__2600
    tried__613 = py__1(y, at__70(v.of, 0).v)
    got__2601 = value__3(tried__613)
    if got__2601 is None:
        return Error__3(0, error__3(tried__613))
    test = got__2601
    t__2603 = a
    t__2604 = test
    tried__614 = given__5(y, at__70(v.of, 2).v)
    got__2602 = value__3(tried__614)
    if got__2602 is None:
        return Error__3(0, error__3(tried__614))
    return Error__3(1, filled__2(b'(% if % else %)', array__([t__2603, t__2604, got__2602])))


# python.sk:643
def onField__1(y, x, v):
    tried__617 = class__1(y, at__70(v.of, 0).v.t)
    got__2605 = value__3(tried__617)
    if got__2605 is None:
        return Error__3(0, error__3(tried__617))
    got__2605
    tried__618 = py__1(y, at__70(v.of, 0).v)
    got__2606 = value__3(tried__618)
    if got__2606 is None:
        return Error__3(0, error__3(tried__618))
    return Error__3(1, filled__2(b'%.%', array__([got__2606, own__2(y, x)])))


# python.sk:648
def onVariant__1(y, x, v):
    of = at__70(v.of, 0).v
    tried__625 = class__1(y, of.t)
    got__2607 = value__3(tried__625)
    if got__2607 is None:
        return Error__3(0, error__3(tried__625))
    got__2607
    t__2609 = y
    tried__626 = py__1(y, of)
    got__2608 = value__3(tried__626)
    if got__2608 is None:
        return Error__3(0, error__3(tried__626))
    u = kept__1(t__2609, got__2608, b'u')
    tried__627 = another__1(y, to__1(v.t), filled__2(b'%.v__', array__([u])))
    got__2610 = value__3(tried__627)
    if got__2610 is None:
        return Error__3(0, error__3(tried__627))
    val = got__2610
    if isDouble__1(v.t):
        val = filled__2(b'(%,)', array__([val]))
    return Error__3(1, filled__2(b'(% if %.tag__ == % else None)', array__([val, u, said__4(num__2(x))])))


# python.sk:660
def onVariantAt__1(y, x, v):
    of = at__70(v.of, 0).v
    tried__632 = class__1(y, of.t)
    got__2611 = value__3(tried__632)
    if got__2611 is None:
        return Error__3(0, error__3(tried__632))
    got__2611
    t__2613 = y
    tried__633 = py__1(y, of)
    got__2612 = value__3(tried__633)
    if got__2612 is None:
        return Error__3(0, error__3(tried__633))
    u = kept__1(t__2613, got__2612, b'u')
    tv = to__1(to__1(v.t))
    ptr = (filled__2(b'%.v__', array__([u])) if isThing__1(tv) else filled__2(b"Field__(%, 'v__')", array__([u])))
    return Error__3(1, filled__2(b'(% if %.tag__ == % else None)', array__([ptr, u, said__4(num__2(x))])))


# python.sk:673
def onTakeVariant__1(y, x, v):
    of = at__70(v.of, 0).v
    tried__638 = class__1(y, of.t)
    got__2614 = value__3(tried__638)
    if got__2614 is None:
        return Error__3(0, error__3(tried__638))
    class_ = got__2614
    t__2616 = y
    tried__639 = py__1(y, of)
    got__2615 = value__3(tried__639)
    if got__2615 is None:
        return Error__3(0, error__3(tried__639))
    u = kept__1(t__2616, got__2615, b'u')
    got = named__3(y, b'got')
    say__7(y, b'% = None', got)
    say__6(y, b'if %.tag__ == %:', array__([u, said__4(num__2(x))]))
    val = filled__2(b'%.v__', array__([u]))
    if isDouble__1(v.t):
        val = filled__2(b'(%,)', array__([val]))
    say__6(y, b'    % = %', array__([got, val]))
    say__6(y, b'    %.set__(%())', array__([u, class_]))
    return Error__3(1, got)


# python.sk:690
def onBits__1(unread__2617, x, v):
    return Error__3(0, noPython__1(v.at, b'has no %, which is some bits', array__([x])))


# python.sk:756
def onIndex__1(y, v):
    tried__643 = several__3(y, all__67(v.of), True)
    got__2618 = value__46(tried__643)
    if got__2618 is None:
        return Error__3(0, error__51(tried__643))
    two = got__2618
    of = at__12(two.of, 0).v
    at = at__12(two.of, 1).v
    if (at__70(v.of, 0).v.t.kind == 10):
        return Error__3(1, filled__2(b'%[%]', array__([of, within__3(at, v)])))
    s = of
    first = of
    if (not isName__1(all__2(of))):
        s = named__3(y, b's')
        first = filled__2(b'(% := %)', array__([s, of]))
    return Error__3(1, filled__2(b'%.a[%.o + (n__ if (n__ := %) < %.n else outside__(n__, %.n))]', array__([first, s, at, s, s])))


# python.sk:694
def onDeref__1(y, v):
    t__2620 = (b'%' if isThing__1(v.t) else b'%.v')
    tried__644 = py__1(y, at__70(v.of, 0).v)
    got__2619 = value__3(tried__644)
    if got__2619 is None:
        return Error__3(0, error__3(tried__644))
    return Error__3(1, filled__2(t__2620, array__([got__2619])))


# python.sk:698
def onAddress__1(y, v):
    return whereIs__1(y, at__70(v.of, 0).v)


# python.sk:802
def onItems__1(y, v):
    of = at__70(v.of, 0).v
    tried__649 = ofNoThings__1(v, to__1(of.t))
    got__2621 = value__1(tried__649)
    if got__2621 is None:
        return Error__3(0, error__1(tried__649))
    form = (b'items__(%)' if (of.t.kind == 9) else b'Item__(%, 0)')
    t__2623 = form
    tried__650 = py__1(y, of)
    got__2622 = value__3(tried__650)
    if got__2622 is None:
        return Error__3(0, error__3(tried__650))
    return Error__3(1, filled__2(t__2623, array__([got__2622])))


# python.sk:798
def onCount__1(y, v):
    tried__652 = py__1(y, at__70(v.of, 0).v)
    got__2624 = value__3(tried__652)
    if got__2624 is None:
        return Error__3(0, error__3(tried__652))
    return Error__3(1, filled__2(b'%.n', array__([got__2624])))


# python.sk:777
def onSlice__1(y, v):
    tried__654 = py__1(y, at__70(v.of, 0).v)
    got__2625 = value__3(tried__654)
    if got__2625 is None:
        return Error__3(0, error__3(tried__654))
    return Error__3(1, filled__2(b'array__(%)', array__([got__2625])))


# python.sk:786
def onSliced__1(y, v):
    tried__656 = ofNoThings__1(v, to__1(v.t))
    got__2626 = value__1(tried__656)
    if got__2626 is None:
        return Error__3(0, error__1(tried__656))
    tried__657 = several__1(y, all__67(v.of))
    got__2627 = value__46(tried__657)
    if got__2627 is None:
        return Error__3(0, error__51(tried__657))
    two = got__2627
    return Error__3(1, filled__2(b'sliced__(%, %)', array__([at__12(two.of, 0).v, at__12(two.of, 1).v])))


# python.sk:782
def onListed__1(y, v):
    tried__660 = py__1(y, at__70(v.of, 0).v)
    got__2628 = value__3(tried__660)
    if got__2628 is None:
        return Error__3(0, error__3(tried__660))
    return Error__3(1, filled__2(b'array__(%)', array__([got__2628])))


# python.sk:1000
def onList__1(y, v):
    form = (b'bytearray([%])' if isByte__1(to__1(v.t)) else b'[%]')
    t__2630 = form
    tried__663 = several__1(y, all__67(v.of))
    got__2629 = value__46(tried__663)
    if got__2629 is None:
        return Error__3(0, error__51(tried__663))
    return Error__3(1, filled__2(t__2630, array__([listed__1(all__8(got__2629.of))])))


# python.sk:996
def onTuple__1(y, v):
    tried__666 = several__1(y, all__67(v.of))
    got__2631 = value__46(tried__666)
    if got__2631 is None:
        return Error__3(0, error__51(tried__666))
    return Error__3(1, filled__2(b'(%)', array__([listed__1(all__8(got__2631.of))])))


# python.sk:1005
def onWhole__1(y, x, v):
    tried__677 = several__1(y, all__67(v.of))
    got__2632 = value__46(tried__677)
    if got__2632 is None:
        return Error__3(0, error__51(tried__677))
    all_ = got__2632
    return whole__1(y, v.t, x.which, all__8(all_.of))


# python.sk:1010
def onNew__1(y, x, v):
    tried__679 = several__1(y, all__67(v.of))
    got__2633 = value__46(tried__679)
    if got__2633 is None:
        return Error__3(0, error__51(tried__679))
    all_ = got__2633
    return whole__1(y, to__1(v.t), x.which, all__8(all_.of))


# python.sk:990
def onMake__1(y, v):
    tried__669 = class__1(y, v.t)
    got__2634 = value__3(tried__669)
    if got__2634 is None:
        return Error__3(0, error__3(tried__669))
    class_ = got__2634
    tried__670 = several__1(y, all__67(v.of))
    got__2635 = value__46(tried__670)
    if got__2635 is None:
        return Error__3(0, error__51(tried__670))
    all_ = got__2635
    return Error__3(1, filled__2(b'%(%)', array__([class_, listed__1(all__8(all_.of))])))


# python.sk:1076
def onConstruct__1(y, unread__2636, v):
    return call__2(y, v)


# python.sk:1080
def onNewConstruct__1(y, unread__2637, v):
    return call__2(y, v)


# python.sk:1064
def onCall__1(y, unread__2638, v):
    return call__2(y, v)


# python.sk:1068
def onCallOfC__1(y, unread__2639, v):
    return call__2(y, v)


# python.sk:1072
def onThrough__1(y, unread__2640, v):
    return call__2(y, v)


# python.sk:1047
def onBlock__1(y, x, v):
    got__2641 = x.label
    if got__2641 is None:
        fatal__1(b'shiton: a block that gives, and no label')
    label = got__2641
    if label.last:
        tried__683 = steps__2(y, allButLast__1(x))
        got__2642 = value__1(tried__683)
        if got__2642 is None:
            return Error__3(0, error__1(tried__683))
        return py__1(y, lastOf__1(x))
    got = named__3(y, b'gives')
    label.into = got
    label.t = v.t
    tried__684 = does__8(y, x)
    got__2643 = value__1(tried__684)
    if got__2643 is None:
        return Error__3(0, error__1(tried__684))
    return Error__3(1, got)


# python.sk:1043
def onGot__1(unread__2644, x, unread__2645):
    got__2646 = x.text
    if got__2646 is None:
        fatal__1(b'shiton: what an else is of, and nothing is there')
    return Error__3(1, got__2646)


# vec.sk:11
def all__100(v):
    return part__(array__(v.items.a), 0, v.count)


# calls.sk:736
def fits__2(k, f, args, types, on):
    values = Vec__34()
    append__14(values, args)
    if on:
        tried__158 = received__1(args.a[args.o + (n__ if (n__ := 0) < args.n else outside__(n__, args.n))], at__5(f.params, 0).v)
        got__2647 = value__29(tried__158)
        if got__2647 is None:
            return Error__50(0, error__35(tried__158))
        first_ = got__2647[0]
        got__2648 = first_
        if got__2648 is None:
            return Error__50(1, None)
        at__70(values, 0).v = got__2648
    letters = Letters__1()
    names = Vec__2()
    for i in range(types.n):
        put__11(letters, at__12(f.letters, i).v, types.a[types.o + (n__ if (n__ := i) < types.n else outside__(n__, types.n))])
        pushBack__2(names, at__12(f.letters, i).v)
    for i in range(size__38(values)):
        of = at__5(f.params, i).v
        if ((of.kind == 7) or (of.kind == 9)):
            u__2649 = at__70(values, i).v.is_
            if (not ((u__2649.v__ if u__2649.tag__ == 12 else None) is not None)):
                for name in lettersOf__1(of):
                    pushBack__2(names, name)
    for i in range(size__38(values)):
        tried__159 = matches__1(k, at__70(values, i).v, at__5(f.params, i).v, letters, names)
        got__2650 = value__5(tried__159)
        if got__2650 is None:
            return Error__50(0, error__6(tried__159))
        if (not got__2650):
            return Error__50(1, None)
    for t in each__30(letters.types):
        if (not (t is not None)):
            return Error__50(1, None)
    for name in each__3(f.letters):
        if (not has__13(letters, name)):
            said_ = False
            for i in range(size__38(values)):
                u__2651 = at__70(values, i).v.is_
                if ((u__2651.v__ if u__2651.tag__ == 13 else None) is not None):
                    said_ = (said_ or says__3(at__5(f.params, i).v, name))
            if (not said_):
                return Error__50(1, None)
    for i in range(size__30(letters.types)):
        if (t := at__28(letters.types, i).v) is not None:
            if (t.kind == 14):
                at__28(letters.types, i).v = int__1(2)
    return Error__50(1, Choice__1(f=f, letters=letters, values=taken__(values, Vec__34(), 0)))


# core.sk:22
def value__56(e):
    u__2652 = e
    got__2653 = None
    if u__2652.tag__ == 1:
        got__2653 = (u__2652.v__,)
        u__2652.set__(Error__50())
    return got__2653


# core.sk:26
def error__61(e):
    u__2654 = e
    got__2655 = (u__2654.v__ if u__2654.tag__ == 0 else None)
    if got__2655 is None:
        return 0
    return got__2655


# vec.sk:67
def pushBack__57(v, item):
    if (v.count == room__60(v)):
        grow__75(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__2656 := array__(v.items.a)).a[s__2656.o + (n__ if (n__ := v.count) < s__2656.n else outside__(n__, s__2656.n))] = item
    v.count = ((v.count + 1) & 4294967295)
    return ()


# vec.sk:109
def at__94(v, i):
    return item__(all__105(v), i)


# vec.sk:98
def append__17(v, items):
    count = (n__ if (n__ := v.count + items.n) <= 4294967295 else over__())
    if (count > room__9(v)):
        grow__10(v, count)
    copy__(part__(array__(v.items.a), v.count, items.n), items)
    v.count = count
    return ()


# calls.sk:903
def misgiven__1(k, name, at, given_, on, f):
    if (size__12(f.params) != given_.n):
        while True:
            if (given_.n != 0):
                u__2658 = given_.a[given_.o + (n__ if (n__ := 0) < given_.n else outside__(n__, given_.n))].is_
                if ((u__2658.v__ if u__2658.tag__ == 12 else None) is not None):
                    gives__2657 = 1
                    break
            gives__2657 = 0
            break
            break
        more = gives__2657
        return Error__1(0, error__18(at, b'% takes %, not %: %', array__([name, said__4(orElse__3(plus__1(num__2(size__12(f.params)), minus__1(num__2(more))), num__1(0))), said__4(num__2((n__ if 0 <= (n__ := given_.n - more) else over__()))), said__3(f)])))
    letters = Letters__1()
    for i in range(given_.n):
        v = given_.a[given_.o + (n__ if (n__ := i) < given_.n else outside__(n__, given_.n))]
        of = at__26(f.params, i).v
        first = ((i == 0) and on)
        as__ = v
        if first:
            tried__166 = received__1(v, of)
            got__2659 = value__29(tried__166)
            if got__2659 is None:
                return Error__1(0, error__35(tried__166))
            as_is = got__2659[0]
            got__2660 = as_is
            if got__2660 is None:
                if v.place:
                    return Error__1(0, error__20(at, array__([b'% changes what it is of, and this is not to be ', b'changed: %']), array__([name, said__3(f)])))
                return Error__1(0, error__17(at, b'this is nowhere: name it, and then % it', name))
            as__ = got__2660
        if ((first and (v.t.kind == 8)) and (of.kind != 8)):
            return Error__1(0, error__17(at, b'this is a %, which may be none: if x = ..., or an else', said__5(v.t)))
        tried__167 = matches__1(k, as__, of, letters, None)
        got__2661 = value__5(tried__167)
        if got__2661 is None:
            return Error__1(0, error__6(tried__167))
        if (not got__2661):
            t__2663 = v.at
            tried__168 = misfit__1(k, as__, replaced__1(of, letters))
            got__2662 = value__3(tried__168)
            if got__2662 is None:
                return Error__1(0, error__3(tried__168))
            return Error__1(0, error__18(t__2663, b'%, by %', array__([got__2662, said__3(f)])))
    return Error__1(1, ())


# vec.sk:146
def clear__4(v):
    resize__(v.items, 0, 0)
    v.count = 0
    return ()


# map.sk:79
def get__21(m, key):
    got__2664 = which__24(m, key)
    if got__2664 is None:
        return None
    i = got__2664
    return at__35(m.entries, i).value


# map.sk:57
def which__22(m, key):
    if (not (size__3(m.slots) != 0)):
        return None
    h = hash__1(key)
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__1(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__1(m.slots, at).v - 1) else over__())
        e = at__95(m.entries, i)
        if ((e.hash_ == h) and same__2(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


class Keyed__17(Thing__):
    __slots__ = ('key', 'value', 'hash_',)
    things__ = {}

    def __init__(self, key=None, value=None, hash_=0):
        self.key = key
        self.value = value
        self.hash_ = hash_

    def copy__(self):
        return Keyed__17(self.key, self.value, self.hash_)

    def set__(self, x):
        self.key = x.key
        self.value = x.value
        self.hash_ = x.hash_


# vec.sk:109
def at__95(v, i):
    return (s__2665 := all__106(v)).a[s__2665.o + (n__ if (n__ := i) < s__2665.n else outside__(n__, s__2665.n))]


# map.sk:94
def find__19(m, key):
    got__2666 = which__22(m, key)
    if got__2666 is None:
        return None
    i = got__2666
    return Field__(at__97(m.entries, i), 'value')


# map.sk:123
def add__19(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__66(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__3(m.slots) * 3) <= 4294967295 else over__())):
        grow__76(m)
    slot__17(m, e.hash_, size__66(m.entries))
    pushBack__59(m.entries, e.copy__())
    return ()


# vec.sk:11
def all__101(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__57(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__72(v, count):
    while True:
        gives__2667 = max__1(room__57(v), 4)
        break
        break
    room_ = gives__2667
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, None)
    return ()


# vec.sk:98
def append__18(v, items):
    count = (n__ if (n__ := v.count + items.n) <= 4294967295 else over__())
    if (count > room__16(v)):
        grow__24(v, count)
    copy__(part__(array__(v.items.a), v.count, items.n), items)
    v.count = count
    return ()


# names.sk:47
def takes__5(r, b):
    if (now__2(r) != b):
        return False
    r.at = (n__ if (n__ := r.at + 1) <= 4294967295 else over__())
    return True


# vec.sk:67
def pushBack__58(v, item):
    if (v.count == room__61(v)):
        grow__77(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__2668 := array__(v.items.a)).a[s__2668.o + (n__ if (n__ := v.count) < s__2668.n else outside__(n__, s__2668.n))] = item
    v.count = ((v.count + 1) & 4294967295)
    return ()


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
    return ()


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
    return (isWord__1(b) or has__6(bytesOf__(b'-+.'), b))


# vec.sk:18
def all__102(v):
    return part__(array__(v.items.a), 0, v.count)


# map.sk:57
def which__23(m, key):
    if (not (size__3(m.slots) != 0)):
        return None
    h = hash__4(key)
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__1(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__1(m.slots, at).v - 1) else over__())
        e = at__96(m.entries, i)
        if ((e.hash_ == h) and same__5(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


class Keyed__18(Thing__):
    __slots__ = ('key', 'value', 'hash_',)
    things__ = {}

    def __init__(self, key=None, value=None, hash_=0):
        self.key = key
        self.value = value
        self.hash_ = hash_

    def copy__(self):
        return Keyed__18(self.key, self.value, self.hash_)

    def set__(self, x):
        self.key = x.key
        self.value = x.value
        self.hash_ = x.hash_


# vec.sk:109
def at__96(v, i):
    return (s__2669 := all__107(v)).a[s__2669.o + (n__ if (n__ := i) < s__2669.n else outside__(n__, s__2669.n))]


# map.sk:94
def find__20(m, key):
    got__2670 = which__23(m, key)
    if got__2670 is None:
        return None
    i = got__2670
    return Field__(at__98(m.entries, i), 'value')


# map.sk:123
def add__20(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__67(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__3(m.slots) * 3) <= 4294967295 else over__())):
        grow__78(m)
    slot__18(m, e.hash_, size__67(m.entries))
    pushBack__60(m.entries, e.copy__())
    return ()


# go.sk:422
def onConst__2(unread__2671, unread__2672):
    fatal__1(b'shiton: a number nobody knows, in Go')


# go.sk:737
def onUnit__2(unread__2673, unread__2674):
    return Error__3(1, text__2(b'struct{}{}'))


# go.sk:426
def onNull__2(g, v):
    tried__557 = goType__1(g, v.t)
    got__2675 = value__3(tried__557)
    if got__2675 is None:
        return Error__3(0, error__3(tried__557))
    t = got__2675
    if isNil__1(v.t):
        return Error__3(1, filled__2(b'(%)(nil)', array__([t])))
    return Error__3(1, filled__2(b'(%{})', array__([t])))


# go.sk:435
def onText__2(unread__2676, x, unread__2677):
    return Error__3(1, inGo__1(all__2(x)))


# go.sk:439
def onEmbed__2(unread__2678, x, unread__2679):
    return Error__3(1, filled__2(b'bytesOf__(%)', array__([inGo__1(all__2(x))])))


# go.sk:463
def onFunction__2(g, x, unread__2680):
    return Error__3(1, function__3(g, x))


# go.sk:467
def onOfC__2(g, x, v):
    return ofC__4(g, x.name, v.at)


# go.sk:478
def onPlaceOfC__2(unread__2681, x, v):
    return Error__3(0, no__1(v.at, b'c.%', x.name))


# go.sk:482
def onSize__2(g, x, v):
    if (x.kind != 0):
        return Error__3(0, no__1(v.at, b'size of a %', said__5(x)))
    tried__559 = goType__1(g, v.t)
    got__2682 = value__3(tried__559)
    if got__2682 is None:
        return Error__3(0, error__3(tried__559))
    return Error__3(1, filled__2(b'%(%)', array__([got__2682, said__4(num__2((x.count // 8)))])))


# go.sk:489
def onLocal__2(g, x, unread__2683):
    return Error__3(1, local__2(g, x))


# go.sk:499
def onGlobal__2(g, x, unread__2684):
    of = x
    if (name := of.called) is not None:
        return Error__3(1, name)
    name = filled__2(b'%__g', array__([of.name]))
    of.called = name
    tried__560 = knownGlobal__1(g.p, of)
    got__2685 = value__7(tried__560)
    if got__2685 is None:
        return Error__3(0, error__8(tried__560))
    t = got__2685
    b = Vec__5()
    t__2688 = b
    t__2687 = name
    tried__561 = goType__1(g, t)
    got__2686 = value__3(tried__561)
    if got__2686 is None:
        return Error__3(0, error__3(tried__561))
    append__5(t__2688, filled__2(b'var % %', array__([t__2687, got__2686])))
    if (v := of.value) is not None:
        append__2(b, b' = ')
        t__2690 = b
        tried__562 = go__1(g, v)
        got__2689 = value__3(tried__562)
        if got__2689 is None:
            return Error__3(0, error__3(tried__562))
        append__5(t__2690, got__2689)
    pushBack__2(g.globals_, text__1(all__1(b)))
    return Error__3(1, name)


# go.sk:519
def onNamed__2(unread__2691, unread__2692, unread__2693):
    fatal__1(b'shiton: functions of a name, in Go')


# go.sk:523
def onMade__2(unread__2694, unread__2695, unread__2696):
    fatal__1(b'shiton: what is to be made, in Go')


# go.sk:527
def onUntyped__2(unread__2697, unread__2698, unread__2699):
    fatal__1(b'shiton: a function of no type, in Go')


# go.sk:1132
def onLambda__2(g, x, v):
    t = there__1(v.t)
    result = orElse__5(x.result, nothing__1())
    vars_ = Vec__42()
    for of in each__22(x.vars_):
        pushBack__21(vars_, of)
    tried__701 = heads__1(g, all__28(vars_), takes__3(t))
    got__2700 = value__3(tried__701)
    if got__2700 is None:
        return Error__3(0, error__3(tried__701))
    t__2702 = got__2700
    tried__702 = resulting__1(g, result)
    got__2701 = value__3(tried__702)
    if got__2701 is None:
        return Error__3(0, error__3(tried__702))
    head = filled__2(b'func(%)%', array__([t__2702, got__2701]))
    was = g.yielding
    g.yielding = False
    tried__703 = made__3(g, head, all__26(x.body), result, all__24(x.vars_))
    got__2703 = value__3(tried__703)
    if got__2703 is None:
        return Error__3(0, error__3(tried__703))
    got = got__2703
    g.yielding = was
    return Error__3(1, got)


# go.sk:1151
def onClosure__2(g, x, v):
    got__2704 = iterated__1(v.t)
    if got__2704 is None:
        fatal__1(b'shiton: a for that gives nothing')
    item = got__2704
    tried__705 = goType__1(g, item)
    got__2705 = value__3(tried__705)
    if got__2705 is None:
        return Error__3(0, error__3(tried__705))
    head = filled__2(b'func(yield__ func(%) bool)', array__([got__2705]))
    was = g.yielding
    g.yielding = True
    tried__706 = made__3(g, head, all__77(x.steps), basic__1(19), array__([]))
    got__2706 = value__3(tried__706)
    if got__2706 is None:
        return Error__3(0, error__3(tried__706))
    got = got__2706
    g.yielding = was
    return Error__3(1, got)


# go.sk:1163
def onLater__2(g, x, unread__2707):
    return go__1(g, x)


# go.sk:531
def onRaise__2(unread__2708, unread__2709):
    fatal__1(b'shiton: a call that throws, in Go')


# go.sk:535
def onCaught__2(unread__2710, unread__2711):
    fatal__1(b'shiton: a call that throws, in Go')


# go.sk:540
def onAs__2(g, v):
    s = at__70(v.of, 0).v.t
    t = v.t
    tried__566 = go__1(g, at__70(v.of, 0).v)
    got__2712 = value__3(tried__566)
    if got__2712 is None:
        return Error__3(0, error__3(tried__566))
    of = got__2712
    tried__567 = goType__1(g, s)
    got__2713 = value__3(tried__567)
    if got__2713 is None:
        return Error__3(0, error__3(tried__567))
    t__2715 = got__2713
    tried__568 = goType__1(g, t)
    got__2714 = value__3(tried__568)
    if got__2714 is None:
        return Error__3(0, error__3(tried__568))
    if same__2(t__2715, got__2714):
        return Error__3(1, of)
    if (t.kind == 8):
        tried__569 = goType__1(g, to__1(t))
        got__2716 = value__3(tried__569)
        if got__2716 is None:
            return Error__3(0, error__3(tried__569))
        return Error__3(1, filled__2(b'some__[%](%)', array__([got__2716, of])))
    return Error__3(0, no__1(v.at, b'% of that', said__5(t)))


# go.sk:554
def onWiden__2(g, v):
    tried__571 = goType__1(g, v.t)
    got__2717 = value__3(tried__571)
    if got__2717 is None:
        return Error__3(0, error__3(tried__571))
    t__2719 = got__2717
    tried__572 = go__1(g, at__70(v.of, 0).v)
    got__2718 = value__3(tried__572)
    if got__2718 is None:
        return Error__3(0, error__3(tried__572))
    return Error__3(1, filled__2(b'%(%)', array__([t__2719, got__2718])))


# go.sk:558
def onWrap__2(g, v):
    form = (b'bit__[%](%)' if (at__70(v.of, 0).v.t is boolean__1()) else b'%(%)')
    t__2723 = form
    tried__573 = goType__1(g, v.t)
    got__2720 = value__3(tried__573)
    if got__2720 is None:
        return Error__3(0, error__3(tried__573))
    t__2722 = got__2720
    tried__574 = go__1(g, at__70(v.of, 0).v)
    got__2721 = value__3(tried__574)
    if got__2721 is None:
        return Error__3(0, error__3(tried__574))
    return Error__3(1, filled__2(t__2723, array__([t__2722, got__2721])))


# go.sk:563
def onTo__2(g, v):
    form = (b'bit__[%](%)' if (at__70(v.of, 0).v.t is boolean__1()) else b'to__[%](%)')
    t__2727 = form
    tried__576 = goType__1(g, v.t)
    got__2724 = value__3(tried__576)
    if got__2724 is None:
        return Error__3(0, error__3(tried__576))
    t__2726 = got__2724
    tried__577 = go__1(g, at__70(v.of, 0).v)
    got__2725 = value__3(tried__577)
    if got__2725 is None:
        return Error__3(0, error__3(tried__577))
    return Error__3(1, filled__2(t__2727, array__([t__2726, got__2725])))


# go.sk:568
def onCast__2(g, v):
    s = there__1(at__70(v.of, 0).v.t)
    t = there__1(v.t)
    tried__579 = go__1(g, at__70(v.of, 0).v)
    got__2728 = value__3(tried__579)
    if got__2728 is None:
        return Error__3(0, error__3(tried__579))
    of = got__2728
    tried__580 = goType__1(g, at__70(v.of, 0).v.t)
    got__2729 = value__3(tried__580)
    if got__2729 is None:
        return Error__3(0, error__3(tried__580))
    t__2731 = got__2729
    tried__581 = goType__1(g, v.t)
    got__2730 = value__3(tried__581)
    if got__2730 is None:
        return Error__3(0, error__3(tried__581))
    if same__2(t__2731, got__2730):
        return Error__3(1, of)
    if ((s.kind == 7) and (t.kind == 7)):
        tried__582 = goType__1(g, t)
        got__2732 = value__3(tried__582)
        if got__2732 is None:
            return Error__3(0, error__3(tried__582))
        return Error__3(1, filled__2(b'(%)(unsafe.Pointer(%))', array__([got__2732, of])))
    if ((v.t.kind == 4) and (s.kind == 7)):
        return Error__3(1, filled__2(b'text__((*uint8)(unsafe.Pointer(%)))', array__([of])))
    if ((at__70(v.of, 0).v.t.kind == 4) and (t.kind == 7)):
        tried__583 = goType__1(g, t)
        got__2733 = value__3(tried__583)
        if got__2733 is None:
            return Error__3(0, error__3(tried__583))
        return Error__3(1, filled__2(b'(%)(unsafe.Pointer(ofText__(%)))', array__([got__2733, of])))
    return Error__3(0, no__1(v.at, b'cast of % so', article__2(at__70(v.of, 0).v.t)))


# go.sk:589
def onTruth__2(g, v):
    of = at__70(v.of, 0).v
    if isNil__1(of.t):
        tried__585 = go__1(g, of)
        got__2734 = value__3(tried__585)
        if got__2734 is None:
            return Error__3(0, error__3(tried__585))
        return Error__3(1, filled__2(b'(% != nil)', array__([got__2734])))
    if (of.t.kind == 8):
        tried__586 = go__1(g, of)
        got__2735 = value__3(tried__586)
        if got__2735 is None:
            return Error__3(0, error__3(tried__586))
        return Error__3(1, filled__2(b'%.ok', array__([within__4(got__2735)])))
    tried__587 = go__1(g, of)
    got__2736 = value__3(tried__587)
    if got__2736 is None:
        return Error__3(0, error__3(tried__587))
    return Error__3(1, filled__2(b'(% != 0)', array__([got__2736])))


# go.sk:601
def onNot__2(g, v):
    tried__589 = go__1(g, at__70(v.of, 0).v)
    got__2737 = value__3(tried__589)
    if got__2737 is None:
        return Error__3(0, error__3(tried__589))
    return Error__3(1, filled__2(b'!%', array__([got__2737])))


# go.sk:606
def onLogic__2(g, x, v):
    both_ = is__2(x, b'and')
    tried__591 = go__1(g, at__70(v.of, 0).v)
    got__2738 = value__3(tried__591)
    if got__2738 is None:
        return Error__3(0, error__3(tried__591))
    a = got__2738
    tried__592 = piece__1(g, at__70(v.of, 1).v)
    got__2739 = value__54(tried__592)
    if got__2739 is None:
        return Error__3(0, error__60(tried__592))
    b = got__2739
    if (not (size__5(b.lines) != 0)):
        return Error__3(1, filled__2((b'(% && %)' if both_ else b'(% || %)'), array__([a, b.text])))
    got = kept__2(g, a)
    say__1(g, (b'if % {' if both_ else b'if !% {'), got)
    append__7(g.lines, all__8(b.lines))
    say__4(g, b'\t% = %', array__([got, b.text]))
    say__2(g, b'}')
    return Error__3(1, got)


# go.sk:622
def onCompare__2(g, x, v):
    a = at__70(v.of, 0).v
    b = at__70(v.of, 1).v
    u__2740 = a.is_
    t__2741 = ((u__2740.v__ if u__2740.tag__ == 2 else None) is None)
    if t__2741:
        u__2742 = b.is_
        t__2741 = ((u__2742.v__ if u__2742.tag__ == 2 else None) is None)
    if t__2741:
        tried__597 = several__2(g, all__67(v.of))
        got__2743 = value__46(tried__597)
        if got__2743 is None:
            return Error__3(0, error__51(tried__597))
        two = got__2743
        return Error__3(1, filled__2(b'(% % %)', array__([at__12(two.of, 0).v, x, at__12(two.of, 1).v])))
    u__2744 = a.is_
    of = (a if ((u__2744.v__ if u__2744.tag__ == 2 else None) is None) else b)
    if isNil__1(of.t):
        tried__598 = go__1(g, of)
        got__2745 = value__3(tried__598)
        if got__2745 is None:
            return Error__3(0, error__3(tried__598))
        return Error__3(1, filled__2(b'(% % nil)', array__([got__2745, x])))
    form = (b'!%.ok' if is__2(x, b'==') else b'%.ok')
    t__2747 = form
    tried__599 = go__1(g, of)
    got__2746 = value__3(tried__599)
    if got__2746 is None:
        return Error__3(0, error__3(tried__599))
    return Error__3(1, filled__2(t__2747, array__([within__4(got__2746)])))


# go.sk:639
def onBinary__2(g, x, v):
    tried__601 = several__2(g, all__67(v.of))
    got__2748 = value__46(tried__601)
    if got__2748 is None:
        return Error__3(0, error__51(tried__601))
    two = got__2748
    return worked__2(g, x, v.t, at__12(two.of, 0).v, at__12(two.of, 1).v, at__70(v.of, 1).v)


# go.sk:685
def onWraps__2(g, x, v):
    tried__603 = several__2(g, all__67(v.of))
    got__2749 = value__46(tried__603)
    if got__2749 is None:
        return Error__3(0, error__51(tried__603))
    two = got__2749
    return Error__3(1, filled__2(b'(% % %)', array__([at__12(two.of, 0).v, x, at__12(two.of, 1).v])))


# go.sk:690
def onFlip__2(g, v):
    tried__605 = go__1(g, at__70(v.of, 0).v)
    got__2750 = value__3(tried__605)
    if got__2750 is None:
        return Error__3(0, error__3(tried__605))
    return Error__3(1, filled__2(b'(^%)', array__([got__2750])))


# go.sk:708
def onSelect__2(g, v):
    tried__607 = go__1(g, at__70(v.of, 0).v)
    got__2751 = value__3(tried__607)
    if got__2751 is None:
        return Error__3(0, error__3(tried__607))
    test = got__2751
    tried__608 = piece__1(g, at__70(v.of, 1).v)
    got__2752 = value__54(tried__608)
    if got__2752 is None:
        return Error__3(0, error__60(tried__608))
    a = got__2752
    tried__609 = piece__1(g, at__70(v.of, 2).v)
    got__2753 = value__54(tried__609)
    if got__2753 is None:
        return Error__3(0, error__60(tried__609))
    b = got__2753
    tried__610 = goType__1(g, v.t)
    got__2754 = value__3(tried__610)
    if got__2754 is None:
        return Error__3(0, error__3(tried__610))
    t = got__2754
    if (isCheap__1(at__70(v.of, 1).v) and isCheap__1(at__70(v.of, 2).v)):
        if (not isQuiet__1(at__70(v.of, 0).v)):
            test = kept__2(g, test)
        return Error__3(1, filled__2(b'choose__[%](%, %, %)', array__([t, test, a.text, b.text])))
    got = named__4(g, b't')
    say__4(g, b'var % %', array__([got, t]))
    say__1(g, b'if % {', test)
    append__7(g.lines, all__8(a.lines))
    say__4(g, b'\t% = %', array__([got, a.text]))
    say__2(g, b'} else {')
    append__7(g.lines, all__8(b.lines))
    say__4(g, b'\t% = %', array__([got, b.text]))
    say__2(g, b'}')
    return Error__3(1, got)


# go.sk:732
def onField__2(g, x, v):
    tried__615 = goType__1(g, at__70(v.of, 0).v.t)
    got__2755 = value__3(tried__615)
    if got__2755 is None:
        return Error__3(0, error__3(tried__615))
    got__2755
    tried__616 = base__1(g, at__70(v.of, 0).v)
    got__2756 = value__3(tried__616)
    if got__2756 is None:
        return Error__3(0, error__3(tried__616))
    return Error__3(1, filled__2(b'%.%', array__([got__2756, own__1(g, x)])))


# go.sk:752
def onVariant__2(g, x, v):
    of = at__70(v.of, 0).v
    tried__621 = goType__1(g, of.t)
    got__2757 = value__3(tried__621)
    if got__2757 is None:
        return Error__3(0, error__3(tried__621))
    got__2757
    tried__622 = fieldsOf__1(g.p, of.t)
    got__2758 = value__24(tried__622)
    if got__2758 is None:
        return Error__3(0, error__30(tried__622))
    fields = got__2758
    fname = own__1(g, at__7(fields.names, x).v)
    t__2760 = g
    tried__623 = go__1(g, of)
    got__2759 = value__3(tried__623)
    if got__2759 is None:
        return Error__3(0, error__3(tried__623))
    u = kept__2(t__2760, got__2759)
    got = named__4(g, b't')
    t__2763 = g
    t__2762 = got
    tried__624 = goType__1(g, v.t)
    got__2761 = value__3(tried__624)
    if got__2761 is None:
        return Error__3(0, error__3(tried__624))
    say__4(t__2763, b'var % %', array__([t__2762, got__2761]))
    say__4(g, b'if %.tag__ == % {', array__([u, said__4(num__2(x))]))
    val = filled__2(b'%.%', array__([u, fname]))
    of_ = (val if isNil__1(v.t) else filled__2(b'some__(%)', array__([val])))
    say__4(g, b'\t% = %', array__([got, of_]))
    say__2(g, b'}')
    return Error__3(1, got)


# go.sk:768
def onVariantAt__2(g, x, v):
    of = at__70(v.of, 0).v
    tried__628 = goType__1(g, of.t)
    got__2764 = value__3(tried__628)
    if got__2764 is None:
        return Error__3(0, error__3(tried__628))
    got__2764
    tried__629 = fieldsOf__1(g.p, of.t)
    got__2765 = value__24(tried__629)
    if got__2765 is None:
        return Error__3(0, error__30(tried__629))
    fields = got__2765
    fname = own__1(g, at__7(fields.names, x).v)
    t__2767 = g
    tried__630 = placeOf__2(g, of)
    got__2766 = value__3(tried__630)
    if got__2766 is None:
        return Error__3(0, error__3(tried__630))
    p = kept__2(t__2767, got__2766)
    got = named__4(g, b't')
    t__2770 = g
    t__2769 = got
    tried__631 = goType__1(g, v.t)
    got__2768 = value__3(tried__631)
    if got__2768 is None:
        return Error__3(0, error__3(tried__631))
    say__4(t__2770, b'var % %', array__([t__2769, got__2768]))
    say__4(g, b'if %.tag__ == % {', array__([p, said__4(num__2(x))]))
    say__4(g, b'\t% = &%.%', array__([got, p, fname]))
    say__2(g, b'}')
    return Error__3(1, got)


# go.sk:782
def onTakeVariant__2(g, x, v):
    of = at__70(v.of, 0).v
    tried__634 = goType__1(g, of.t)
    got__2771 = value__3(tried__634)
    if got__2771 is None:
        return Error__3(0, error__3(tried__634))
    ut = got__2771
    tried__635 = fieldsOf__1(g.p, of.t)
    got__2772 = value__24(tried__635)
    if got__2772 is None:
        return Error__3(0, error__30(tried__635))
    fields = got__2772
    fname = own__1(g, at__7(fields.names, x).v)
    t__2774 = g
    tried__636 = placeOf__2(g, of)
    got__2773 = value__3(tried__636)
    if got__2773 is None:
        return Error__3(0, error__3(tried__636))
    p = kept__2(t__2774, got__2773)
    got = named__4(g, b't')
    t__2777 = g
    t__2776 = got
    tried__637 = goType__1(g, v.t)
    got__2775 = value__3(tried__637)
    if got__2775 is None:
        return Error__3(0, error__3(tried__637))
    say__4(t__2777, b'var % %', array__([t__2776, got__2775]))
    say__4(g, b'if %.tag__ == % {', array__([p, said__4(num__2(x))]))
    val = filled__2(b'%.%', array__([p, fname]))
    of_ = (val if isNil__1(v.t) else filled__2(b'some__(%)', array__([val])))
    say__4(g, b'\t% = %', array__([got, of_]))
    say__4(g, b'\t*% = %{}', array__([p, ut]))
    say__2(g, b'}')
    return Error__3(1, got)


# go.sk:799
def onBits__2(unread__2778, x, v):
    return Error__3(0, no__1(v.at, b'%, which is some bits', x))


# go.sk:803
def onIndex__2(g, v):
    of = at__70(v.of, 0).v
    at = at__70(v.of, 1).v
    if (of.t.kind == 9):
        tried__640 = several__2(g, all__67(v.of))
        got__2779 = value__46(tried__640)
        if got__2779 is None:
            return Error__3(0, error__51(tried__640))
        two = got__2779
        return Error__3(1, filled__2(b'(*at__(%, %))', array__([at__12(two.of, 0).v, at__12(two.of, 1).v])))
    tried__641 = piece__1(g, at)
    got__2780 = value__54(tried__641)
    if got__2780 is None:
        return Error__3(0, error__60(tried__641))
    index = got__2780
    lined = (size__5(index.lines) != 0)
    tried__642 = base__1(g, of)
    got__2781 = value__3(tried__642)
    if got__2781 is None:
        return Error__3(0, error__3(tried__642))
    base_ = got__2781
    if (lined or (not isQuiet__1(at))):
        if (of.place and (not isStillThere__1(of))):
            base_ = kept__2(g, filled__2(b'&%', array__([base_])))
        elif ((not of.place) and (not isStill__1(of))):
            base_ = kept__2(g, base_)
    append__7(g.lines, all__8(index.lines))
    if (n := copy__2(at.known)) is not None:
        return Error__3(1, filled__2(b'%[%]', array__([base_, said__4(n.copy__())])))
    count = said__4(num__2(of.t.count))
    return Error__3(1, filled__2(b'%[in__(%, %)]', array__([base_, index.text, count])))


# go.sk:831
def onDeref__2(g, v):
    return behind__3(g, at__70(v.of, 0).v)


# go.sk:835
def onAddress__2(g, v):
    of = at__70(v.of, 0).v
    u__2782 = of.is_
    if ((u__2782.v__ if u__2782.tag__ == 38 else None) is not None):
        return go__1(g, at__70(of.of, 0).v)
    u__2783 = of.is_
    if (((u__2783.v__ if u__2783.tag__ == 37 else None) is not None) and (at__70(of.of, 0).v.t.kind == 9)):
        tried__645 = several__2(g, all__67(of.of))
        got__2784 = value__46(tried__645)
        if got__2784 is None:
            return Error__3(0, error__51(tried__645))
        two = got__2784
        return Error__3(1, filled__2(b'at__(%, %)', array__([at__12(two.of, 0).v, at__12(two.of, 1).v])))
    tried__646 = go__1(g, of)
    got__2785 = value__3(tried__646)
    if got__2785 is None:
        return Error__3(0, error__3(tried__646))
    return Error__3(1, filled__2(b'&%', array__([got__2785])))


# go.sk:848
def onItems__2(g, v):
    of = at__70(v.of, 0).v
    if (of.t.kind == 9):
        tried__647 = go__1(g, of)
        got__2786 = value__3(tried__647)
        if got__2786 is None:
            return Error__3(0, error__3(tried__647))
        return Error__3(1, filled__2(b'items__(%)', array__([got__2786])))
    tried__648 = base__1(g, of)
    got__2787 = value__3(tried__648)
    if got__2787 is None:
        return Error__3(0, error__3(tried__648))
    return Error__3(1, filled__2(b'&%[0]', array__([got__2787])))


# go.sk:857
def onCount__2(g, v):
    tried__651 = go__1(g, at__70(v.of, 0).v)
    got__2788 = value__3(tried__651)
    if got__2788 is None:
        return Error__3(0, error__3(tried__651))
    return Error__3(1, filled__2(b'uint32(len(%))', array__([got__2788])))


# go.sk:861
def onSlice__2(g, v):
    tried__653 = base__1(g, at__70(v.of, 0).v)
    got__2789 = value__3(tried__653)
    if got__2789 is None:
        return Error__3(0, error__3(tried__653))
    return Error__3(1, filled__2(b'%[:]', array__([got__2789])))


# go.sk:865
def onSliced__2(g, v):
    tried__655 = several__2(g, all__67(v.of))
    got__2790 = value__46(tried__655)
    if got__2790 is None:
        return Error__3(0, error__51(tried__655))
    two = got__2790
    return Error__3(1, filled__2(b'unsafe.Slice(%, %)', array__([at__12(two.of, 0).v, at__12(two.of, 1).v])))


# go.sk:871
def onListed__2(g, v):
    tried__658 = several__2(g, all__67(at__70(v.of, 0).v.of))
    got__2791 = value__46(tried__658)
    if got__2791 is None:
        return Error__3(0, error__51(tried__658))
    all_ = got__2791
    tried__659 = goType__1(g, v.t)
    got__2792 = value__3(tried__659)
    if got__2792 is None:
        return Error__3(0, error__3(tried__659))
    return Error__3(1, filled__2(b'(%{%})', array__([got__2792, listed__1(all__8(all_.of))])))


# go.sk:876
def onList__2(g, v):
    tried__661 = several__2(g, all__67(v.of))
    got__2793 = value__46(tried__661)
    if got__2793 is None:
        return Error__3(0, error__51(tried__661))
    all_ = got__2793
    tried__662 = goType__1(g, v.t)
    got__2794 = value__3(tried__662)
    if got__2794 is None:
        return Error__3(0, error__3(tried__662))
    return Error__3(1, filled__2(b'(%{%})', array__([got__2794, listed__1(all__8(all_.of))])))


# go.sk:881
def onTuple__2(g, v):
    tried__664 = several__2(g, all__67(v.of))
    got__2795 = value__46(tried__664)
    if got__2795 is None:
        return Error__3(0, error__51(tried__664))
    all_ = got__2795
    tried__665 = goType__1(g, v.t)
    got__2796 = value__3(tried__665)
    if got__2796 is None:
        return Error__3(0, error__3(tried__665))
    return Error__3(1, filled__2(b'(%{%})', array__([got__2796, listed__1(all__8(all_.of))])))


# go.sk:931
def onWhole__2(g, x, v):
    tried__676 = whole__2(g, v.t, x.which, v)
    got__2797 = value__3(tried__676)
    if got__2797 is None:
        return Error__3(0, error__3(tried__676))
    return Error__3(1, filled__2(b'(%)', array__([got__2797])))


# go.sk:935
def onNew__2(g, x, v):
    tried__678 = whole__2(g, to__1(v.t), x.which, v)
    got__2798 = value__3(tried__678)
    if got__2798 is None:
        return Error__3(0, error__3(tried__678))
    return Error__3(1, filled__2(b'(&%)', array__([got__2798])))


# go.sk:886
def onMake__2(g, v):
    tried__667 = several__2(g, all__67(v.of))
    got__2799 = value__46(tried__667)
    if got__2799 is None:
        return Error__3(0, error__51(tried__667))
    all_ = got__2799
    tried__668 = goType__1(g, v.t)
    got__2800 = value__3(tried__668)
    if got__2800 is None:
        return Error__3(0, error__3(tried__668))
    return Error__3(1, filled__2(b'(%{%})', array__([got__2800, listed__1(all__8(all_.of))])))


# go.sk:973
def onConstruct__2(g, unread__2801, v):
    return call__3(g, v)


# go.sk:977
def onNewConstruct__2(g, unread__2802, v):
    return call__3(g, v)


# go.sk:961
def onCall__2(g, unread__2803, v):
    return call__3(g, v)


# go.sk:965
def onCallOfC__2(g, unread__2804, v):
    return call__3(g, v)


# go.sk:969
def onThrough__2(g, unread__2805, v):
    return call__3(g, v)


# go.sk:943
def onBlock__2(g, x, v):
    got__2806 = x.label
    if got__2806 is None:
        fatal__1(b'shiton: a block that gives, and no label')
    label = got__2806
    if label.last:
        tried__680 = steps__3(g, allButLast__1(x))
        got__2807 = value__1(tried__680)
        if got__2807 is None:
            return Error__3(0, error__1(tried__680))
        return go__1(g, lastOf__1(x))
    got = named__4(g, b'gives')
    label.into = got
    label.t = v.t
    t__2810 = g
    t__2809 = got
    tried__681 = goType__1(g, v.t)
    got__2808 = value__3(tried__681)
    if got__2808 is None:
        return Error__3(0, error__3(tried__681))
    say__4(t__2810, b'var % %', array__([t__2809, got__2808]))
    tried__682 = blockOf__1(g, x)
    got__2811 = value__1(tried__682)
    if got__2811 is None:
        return Error__3(0, error__1(tried__682))
    return Error__3(1, got)


# go.sk:939
def onGot__2(unread__2812, x, unread__2813):
    got__2814 = x.text
    if got__2814 is None:
        fatal__1(b'shiton: what an else is of, and nothing is there')
    return Error__3(1, got__2814)


# vec.sk:26
def room__58(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__73(v, count):
    while True:
        gives__2815 = max__1(room__58(v), 4)
        break
        break
    room_ = gives__2815
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, None)
    return ()


# vec.sk:18
def all__103(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__59(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__74(v, count):
    while True:
        gives__2816 = max__1(room__59(v), 4)
        break
        break
    room_ = gives__2816
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, False)
    return ()


# vec.sk:18
def all__104(v):
    return part__(array__(v.items.a), 0, v.count)


# python.sk:512
def inPython__1(s):
    quote = (34 if (has__6(s, 39) and (not has__6(s, 34))) else 39)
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
            pushBack__4(b, (s__2817 := bytesOf__(b'0123456789abcdef')).a[s__2817.o + (n__ if (n__ := (x >> 4)) < s__2817.n else outside__(n__, s__2817.n))])
            pushBack__4(b, (s__2818 := bytesOf__(b'0123456789abcdef')).a[s__2818.o + (n__ if (n__ := (x & 15)) < s__2818.n else outside__(n__, s__2818.n))])
    pushBack__4(b, quote)
    return text__1(all__1(b))


# python.sk:544
def notByHand__1(v):
    if (iterated__1(there__1(v.t)) is not None):
        return Error__1(0, error__9(v.at, array__([b'the Python goes through what yields, and x for x in y: not ', b'through a function that is given put'])))
    return Error__1(1, ())


# python.sk:562
def ofC__3(y, name, at):
    if (not has__12(y.cs, name)):
        return Error__3(0, noPython__1(at, b'has no c.%: bin/shiton/rt.py is where it would be', array__([name])))
    return Error__3(1, filled__2(b'c__%', array__([name])))


# python.sk:1195
def made__2(y, vars_, steps, yielding, givesUnit):
    name = named__3(y, b'make')
    was = Vec__2()
    fresh = Vec__36()
    swap__(was, y.lines, 0)
    swap__(fresh, y.fresh, 0)
    y.frame = PyFrame__1(around=y.frame, yielding=yielding)
    y.deep = (n__ if (n__ := y.deep + 1) <= 4294967295 else over__())
    heads_ = heads__2(y, vars_)
    tried__698 = steps__2(y, steps)
    got__2819 = value__1(tried__698)
    if got__2819 is None:
        return Error__3(0, error__1(tried__698))
    if givesUnit:
        say__5(y, b'return ()')
    framed__1(y)
    y.deep = (n__ if 0 <= (n__ := y.deep - 1) else over__())
    swap__(was, y.lines, 0)
    swap__(fresh, y.fresh, 0)
    got__2820 = y.frame.around
    if got__2820 is None:
        fatal__1(b'shiton: a function made in none')
    y.frame = got__2820
    say__6(y, b'def %(%):', array__([name, heads_]))
    append__7(y.lines, all__8(was))
    return Error__3(1, name)


# python.sk:952
def isOfBytes__1(t):
    return ((t.kind == 7) and isByte__1(to__1(t)))


# python.sk:746
def isName__1(s):
    if isDigit__1(s.a[s.o + (n__ if (n__ := 0) < s.n else outside__(n__, s.n))]):
        return False
    for x in each__10(s):
        if (not isWord__1(x)):
            return False
    return True


# python.sk:793
def ofNoThings__1(v, t):
    if isThing__1(t):
        return Error__1(0, noPython__1(v.at, b'has no pointer to several %', array__([said__5(t)])))
    return Error__1(1, ())


# python.sk:1016
def whole__1(y, t, which, of):
    if (t.kind == 6):
        tried__673 = class__1(y, t)
        got__2821 = value__3(tried__673)
        if got__2821 is None:
            return Error__3(0, error__3(tried__673))
        class_ = got__2821
        if (size__64(which) != 0):
            return Error__3(1, filled__2(b'%(%, %)', array__([class_, said__4(num__2(at__89(which, 0).index)), of.a[of.o + (n__ if (n__ := 0) < of.n else outside__(n__, of.n))]])))
        return Error__3(1, filled__2(b'%()', array__([class_])))
    parts = Vec__2()
    while True:
        if (t.kind == 10):
            tried__674 = zero__1(y, t)
            got__2823 = value__3(tried__674)
            if got__2823 is None:
                return Error__3(0, error__3(tried__674))
            gives__2822 = got__2823
            break
        else:
            tried__675 = class__1(y, t)
            got__2824 = value__3(tried__675)
            if got__2824 is None:
                return Error__3(0, error__3(tried__675))
            gives__2822 = got__2824
            break
        break
    first = gives__2822
    for i in range(size__64(which)):
        part_ = at__89(which, i).copy__()
        if (t.kind == 10):
            pushBack__2(parts, filled__2(b'(%, %)', array__([said__4(num__2(part_.index)), of.a[of.o + (n__ if (n__ := i) < of.n else outside__(n__, of.n))]])))
        else:
            pushBack__2(parts, filled__2(b'%=%', array__([own__2(y, part_.name), of.a[of.o + (n__ if (n__ := i) < of.n else outside__(n__, of.n))]])))
    form = (b'filled__(%, %)' if (t.kind == 10) else b'%(%)')
    return Error__3(1, filled__2(form, array__([first, listed__1(all__8(parts))])))


# python.sk:1084
def call__2(y, v):
    tried__354 = several__1(y, all__67(v.of))
    got__2825 = value__46(tried__354)
    if got__2825 is None:
        return Error__3(0, error__51(tried__354))
    all_ = got__2825
    return called__3(y, v, all__8(all_.of))


# out.sk:161
def allButLast__1(s):
    return part__(all__77(s.body), 0, (n__ if 0 <= (n__ := size__47(s.body) - 1) else over__()))


# out.sk:154
def lastOf__1(s):
    u__2826 = at__87(s.body, (n__ if 0 <= (n__ := size__47(s.body) - 1) else over__())).is_
    got__2827 = (u__2826.v__ if u__2826.tag__ == 6 else None)
    if got__2827 is None:
        fatal__1(b'shiton: a block whose last step does not leave it')
    left = got__2827
    got__2828 = left.value
    if got__2828 is None:
        fatal__1(b'shiton: a block that is left with nothing')
    return got__2828


# calls.sk:591
def received__1(on, of):
    t = on.t
    if ((of.kind == 13) or (t.kind == 8)):
        return Error__25(1, on)
    if ((of.kind == 7) and (t.kind != 7)):
        if (on.place and (on.changes or (not of.changes))):
            tried__137 = address__1(on, on.at)
            got__2829 = value__13(tried__137)
            if got__2829 is None:
                return Error__25(0, error__16(tried__137))
            return Error__25(1, got__2829)
        return Error__25(1, None)
    if ((of.kind == 9) and ((t.kind == 10) or (t.kind == 7))):
        while True:
            if (t.kind == 7):
                tried__138 = behind__2(on, on.at)
                got__2831 = value__13(tried__138)
                if got__2831 is None:
                    return Error__25(0, error__16(tried__138))
                gives__2830 = got__2831
                break
            else:
                gives__2830 = on
                break
            break
        array_ = gives__2830
        if ((array_.t.kind != 10) or (not array_.place)):
            return Error__25(1, None)
        tried__139 = address__1(array_, on.at)
        got__2832 = value__13(tried__139)
        if got__2832 is None:
            return Error__25(0, error__16(tried__139))
        to_ = got__2832
        s = slice___1(to__1(array_.t), array_.changes)
        return Error__25(1, holding__1(with__1(asValue__1(kSlice__1(), s, on.at), array_), to_.holds))
    if (((t.kind == 7) and (of.kind != 7)) and (of.kind != 8)):
        tried__140 = behind__2(on, on.at)
        got__2833 = value__13(tried__140)
        if got__2833 is None:
            return Error__25(0, error__16(tried__140))
        return Error__25(1, got__2833)
    return Error__25(1, on)


class Error__50(Thing__):
    __slots__ = ('tag__', 'v__')

    def __init__(self, tag__=0, v__=UNSET__):
        self.tag__ = tag__
        self.v__ = 0 if v__ is UNSET__ else v__

    def copy__(self):
        return Error__50(self.tag__, self.v__)

    def set__(self, x):
        self.tag__ = x.tag__
        self.v__ = x.v__


# vec.sk:26
def room__60(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__75(v, count):
    while True:
        gives__2834 = max__1(room__60(v), 4)
        break
        break
    room_ = gives__2834
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, None)
    return ()


# vec.sk:11
def all__105(v):
    return part__(array__(v.items.a), 0, v.count)


# map.sk:57
def which__24(m, key):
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
def all__106(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:110
def at__97(v, i):
    return (s__2835 := all__108(v)).a[s__2835.o + (n__ if (n__ := i) < s__2835.n else outside__(n__, s__2835.n))]


# vec.sk:7
def size__66(v):
    return v.count


# map.sk:102
def grow__76(m):
    count = max__1((n__ if (n__ := size__3(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__3(m.slots, count)
    for i in range(size__66(m.entries)):
        slot__17(m, at__97(m.entries, i).hash_, i)
    return ()


# map.sk:112
def slot__17(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__36(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__36(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())
    return ()


# vec.sk:67
def pushBack__59(v, item):
    if (v.count == room__62(v)):
        grow__79(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__2836 = item.copy__()
    (s__2837 := array__(v.items.a)).a[s__2837.o + (n__ if (n__ := v.count) < s__2837.n else outside__(n__, s__2837.n))].set__(t__2836)
    v.count = ((v.count + 1) & 4294967295)
    return ()


# vec.sk:26
def room__61(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__77(v, count):
    while True:
        gives__2838 = max__1(room__61(v), 4)
        break
        break
    room_ = gives__2838
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resize__(v.items, room_, None)
    return ()


# names.sk:123
def unescaped__1(letter):
    of = bytesOf__(G__.escapes)
    i = 0
    while (i < of.n):
        if (of.a[of.o + (n__ if (n__ := i) < of.n else outside__(n__, of.n))] == letter):
            return of.a[of.o + (n__ if (n__ := (n__ if (n__ := i + 1) <= 4294967295 else over__())) < of.n else outside__(n__, of.n))]
        i = (n__ if (n__ := i + 2) <= 4294967295 else over__())
    return letter


# vec.sk:11
def all__107(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:110
def at__98(v, i):
    return (s__2839 := all__109(v)).a[s__2839.o + (n__ if (n__ := i) < s__2839.n else outside__(n__, s__2839.n))]


# vec.sk:7
def size__67(v):
    return v.count


# map.sk:102
def grow__78(m):
    count = max__1((n__ if (n__ := size__3(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__3(m.slots, count)
    for i in range(size__67(m.entries)):
        slot__18(m, at__98(m.entries, i).hash_, i)
    return ()


# map.sk:112
def slot__18(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__3(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__36(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__36(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())
    return ()


# vec.sk:67
def pushBack__60(v, item):
    if (v.count == room__63(v)):
        grow__80(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__2840 = item.copy__()
    (s__2841 := array__(v.items.a)).a[s__2841.o + (n__ if (n__ := v.count) < s__2841.n else outside__(n__, s__2841.n))].set__(t__2840)
    v.count = ((v.count + 1) & 4294967295)
    return ()


# go.sk:444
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
            pushBack__4(b, (s__2842 := bytesOf__(b'0123456789abcdef')).a[s__2842.o + (n__ if (n__ := (x >> 4)) < s__2842.n else outside__(n__, s__2842.n))])
            pushBack__4(b, (s__2843 := bytesOf__(b'0123456789abcdef')).a[s__2843.o + (n__ if (n__ := (x & 15)) < s__2843.n else outside__(n__, s__2843.n))])
    append__2(b, b'"')
    return text__1(all__1(b))


# go.sk:471
def ofC__4(g, name, at):
    if (not has__12(g.cs, name)):
        return Error__3(0, no__1(at, b'c.%: bin/shiton/rt.go is where it would be', name))
    return Error__3(1, filled__2(b'c__%', array__([name])))


# go.sk:1054
def made__3(g, head, steps, t, vars_):
    was = Vec__2()
    fresh = Vec__36()
    swap__(was, g.lines, 0)
    swap__(fresh, g.fresh, 0)
    g.deep = (n__ if (n__ := g.deep + 1) <= 4294967295 else over__())
    tried__694 = ending__1(g, vars_, steps)
    got__2844 = value__1(tried__694)
    if got__2844 is None:
        return Error__3(0, error__1(tried__694))
    lastly__1(g, t)
    g.deep = (n__ if 0 <= (n__ := g.deep - 1) else over__())
    swap__(fresh, g.fresh, 0)
    swap__(was, g.lines, 0)
    b = Vec__5()
    append__2(b, b'(')
    append__5(b, head)
    append__2(b, b' {\n')
    for line in each__3(was):
        append__5(b, line)
        append__2(b, b'\n')
    for unread__2845 in range(g.deep):
        append__2(b, b'\t')
    append__2(b, b'})')
    return Error__3(1, text__1(all__1(b)))


# go.sk:392
def within__4(s):
    first = (s__2846 := all__2(s)).a[s__2846.o + (n__ if (n__ := 0) < s__2846.n else outside__(n__, s__2846.n))]
    if ((first == 40) or isWord__1(first)):
        return s
    return filled__2(b'(%)', array__([s]))


# go.sk:696
def isCheap__1(v):
    is_ = v.is_
    u__2847 = is_
    t__2848 = ((u__2847.v__ if u__2847.tag__ == 19 else None) is not None)
    if not t__2848:
        u__2849 = is_
        t__2848 = ((u__2849.v__ if u__2849.tag__ == 20 else None) is not None)
    t__2850 = t__2848
    if not t__2850:
        u__2851 = is_
        t__2850 = ((u__2851.v__ if u__2851.tag__ == 32 else None) is not None)
    if t__2850:
        return isCheap__1(at__46(v.of, 0).v)
    u__2852 = is_
    if ((u__2852.v__ if u__2852.tag__ == 38 else None) is not None):
        u__2853 = at__46(v.of, 0).v.is_
        return ((u__2853.v__ if u__2853.tag__ == 9 else None) is not None)
    t__2854 = isFixed__1(v)
    if t__2854:
        u__2855 = is_
        t__2854 = (not ((u__2855.v__ if u__2855.tag__ == 55 else None) is not None))
    t__2856 = t__2854
    if not t__2856:
        u__2857 = is_
        t__2856 = ((u__2857.v__ if u__2857.tag__ == 9 else None) is not None)
    return t__2856


# go.sk:402
def base__1(g, v):
    u__2858 = v.is_
    if ((u__2858.v__ if u__2858.tag__ == 38 else None) is not None):
        of = at__70(v.of, 0).v
        u__2859 = of.is_
        if ((u__2859.v__ if u__2859.tag__ == 39 else None) is not None):
            return base__1(g, at__70(of.of, 0).v)
        tried__555 = go__1(g, of)
        got__2860 = value__3(tried__555)
        if got__2860 is None:
            return Error__3(0, error__3(tried__555))
        return Error__3(1, within__4(got__2860))
    tried__556 = go__1(g, v)
    got__2861 = value__3(tried__556)
    if got__2861 is None:
        return Error__3(0, error__3(tried__556))
    return Error__3(1, within__4(got__2861))


# go.sk:741
def placeOf__2(g, of):
    u__2862 = of.is_
    if ((u__2862.v__ if u__2862.tag__ == 38 else None) is not None):
        return go__1(g, at__70(of.of, 0).v)
    u__2863 = of.is_
    if (((u__2863.v__ if u__2863.tag__ == 37 else None) is not None) and (at__70(of.of, 0).v.t.kind == 9)):
        tried__619 = several__2(g, all__67(of.of))
        got__2864 = value__46(tried__619)
        if got__2864 is None:
            return Error__3(0, error__51(tried__619))
        two = got__2864
        return Error__3(1, filled__2(b'at__(%, %)', array__([at__12(two.of, 0).v, at__12(two.of, 1).v])))
    tried__620 = go__1(g, of)
    got__2865 = value__3(tried__620)
    if got__2865 is None:
        return Error__3(0, error__3(tried__620))
    return Error__3(1, filled__2(b'&%', array__([got__2865])))


# go.sk:415
def behind__3(g, v):
    u__2866 = v.is_
    if ((u__2866.v__ if u__2866.tag__ == 39 else None) is not None):
        return go__1(g, at__70(v.of, 0).v)
    tried__296 = go__1(g, v)
    got__2867 = value__3(tried__296)
    if got__2867 is None:
        return Error__3(0, error__3(tried__296))
    return Error__3(1, filled__2(b'(*%)', array__([got__2867])))


# go.sk:892
def whole__2(g, t, which, v):
    tried__671 = several__2(g, all__67(v.of))
    got__2868 = value__46(tried__671)
    if got__2868 is None:
        return Error__3(0, error__51(tried__671))
    all_ = got__2868
    b = Vec__5()
    t__2870 = b
    tried__672 = goType__1(g, t)
    got__2869 = value__3(tried__672)
    if got__2869 is None:
        return Error__3(0, error__3(tried__672))
    append__5(t__2870, got__2869)
    append__2(b, b'{')
    if (t.kind == 6):
        if (size__64(which) != 0):
            append__2(b, b'tag__: ')
            append__6(b, at__89(which, 0).index)
            append__2(b, b', ')
            append__5(b, own__1(g, at__89(which, 0).name))
            append__2(b, b': ')
            append__5(b, at__12(all_.of, 0).v)
        append__2(b, b'}')
        return Error__3(1, text__1(all__1(b)))
    for i in range(size__64(which)):
        part_ = at__89(which, i).copy__()
        append__2(b, (b'' if (i == 0) else b', '))
        if isNamed__2(part_.copy__()):
            append__5(b, own__1(g, part_.name))
        else:
            append__6(b, part_.index)
        append__2(b, b': ')
        append__5(b, at__12(all_.of, i).v)
    append__2(b, b'}')
    return Error__3(1, text__1(all__1(b)))


# go.sk:981
def call__3(g, v):
    tried__353 = several__2(g, all__67(v.of))
    got__2871 = value__46(tried__353)
    if got__2871 is None:
        return Error__3(0, error__51(tried__353))
    all_ = got__2871
    return called__4(g, v, all__8(all_.of))


# python.sk:1090
def called__3(y, v, args):
    u__2872 = v.is_
    if ((u__2872.v__ if u__2872.tag__ == 54 else None) is not None):
        return Error__3(1, filled__2(b'%(%)', array__([args.a[args.o + (n__ if (n__ := 0) < args.n else outside__(n__, args.n))], listed__1(rest__8(args, 1))])))
    u__2873 = v.is_
    if (x := (u__2873.v__ if u__2873.tag__ == 53 else None)) is not None:
        tried__227 = ofC__3(y, x.name, v.at)
        got__2874 = value__3(tried__227)
        if got__2874 is None:
            return Error__3(0, error__3(tried__227))
        return Error__3(1, filled__2(b'%(%)', array__([got__2874, listed__1(args)])))
    u__2875 = v.is_
    if (x := (u__2875.v__ if u__2875.tag__ == 52 else None)) is not None:
        if x.fn_.foreign:
            return foreign__1(y, x, args)
        return Error__3(1, filled__2(b'%(%)', array__([function__4(y, x), listed__1(args)])))
    u__2876 = v.is_
    if (x := (u__2876.v__ if u__2876.tag__ == 50 else None)) is not None:
        return constructed__1(y, x, v.t, args)
    u__2877 = v.is_
    if (x := (u__2877.v__ if u__2877.tag__ == 51 else None)) is not None:
        return constructed__1(y, x, to__1(v.t), args)
    fatal__1(b'shiton: a call of nothing')


# typed.sk:310
def kSlice__1():
    return Kind__1(42, ())


# vec.sk:18
def all__108(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__62(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__79(v, count):
    while True:
        gives__2878 = max__1(room__62(v), 4)
        break
        break
    room_ = gives__2878
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Keyed__17(), Keyed__17.copy__)
    return ()


# vec.sk:18
def all__109(v):
    return part__(array__(v.items.a), 0, v.count)


# vec.sk:26
def room__63(v):
    return array__(v.items.a).n


# vec.sk:35
def grow__80(v, count):
    while True:
        gives__2879 = max__1(room__63(v), 4)
        break
        break
    room_ = gives__2879
    while (room_ < count):
        room_ = (n__ if (n__ := room_ * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room_, lambda: Keyed__18(), Keyed__18.copy__)
    return ()


# go.sk:987
def called__4(g, v, args):
    u__2880 = v.is_
    if ((u__2880.v__ if u__2880.tag__ == 54 else None) is not None):
        return Error__3(1, filled__2(b'%(%)', array__([within__4(args.a[args.o + (n__ if (n__ := 0) < args.n else outside__(n__, args.n))]), listed__1(rest__8(args, 1))])))
    u__2881 = v.is_
    if (x := (u__2881.v__ if u__2881.tag__ == 53 else None)) is not None:
        tried__225 = ofC__4(g, x.name, v.at)
        got__2882 = value__3(tried__225)
        if got__2882 is None:
            return Error__3(0, error__3(tried__225))
        return Error__3(1, filled__2(b'%(%)', array__([got__2882, listed__1(args)])))
    u__2883 = v.is_
    if (x := (u__2883.v__ if u__2883.tag__ == 52 else None)) is not None:
        if x.fn_.foreign:
            return foreign__2(g, x, v, args)
        return Error__3(1, filled__2(b'%(%)', array__([function__3(g, x), listed__1(args)])))
    u__2884 = v.is_
    if (x := (u__2884.v__ if u__2884.tag__ == 50 else None)) is not None:
        return constructed__2(g, x, v.t, args, b'made__(%)')
    u__2885 = v.is_
    if (x := (u__2885.v__ if u__2885.tag__ == 51 else None)) is not None:
        return constructed__2(g, x, to__1(v.t), args, b'madeNew__(%)')
    fatal__1(b'shiton: a call of nothing')


# core.sk:157
def rest__8(s, off):
    return part__(s, off, (n__ if 0 <= (n__ := s.n - off) else over__()))


# python.sk:1127
def foreign__1(y, of, args):
    name = of.fn_.name
    if is__2(name, b'any'):
        return Error__3(1, args.a[args.o + (n__ if (n__ := 0) < args.n else outside__(n__, args.n))])
    if is__2(name, b'all'):
        return Error__3(1, filled__2(b'array__(%.a)', array__([args.a[args.o + (n__ if (n__ := 0) < args.n else outside__(n__, args.n))]])))
    all_ = Vec__2()
    append__7(all_, args)
    if (is__2(name, b'part') or is__2(name, b'bytesOf')):
        return Error__3(1, filled__2(b'%__(%)', array__([name, listed__1(args)])))
    got__2886 = at__29(of.letters.types, 0).v
    if got__2886 is None:
        fatal__1(b'shiton: a call of no type')
    t = got__2886
    if is__2(name, b'as'):
        t__2888 = all_
        tried__688 = class__1(y, t)
        got__2887 = value__3(tried__688)
        if got__2887 is None:
            return Error__3(0, error__3(tried__688))
        pushBack__2(t__2888, got__2887)
        return Error__3(1, filled__2(b'as__(%)', array__([listed__1(all__8(all_))])))
    deep = said__4(num__2(depth__1(t)))
    if is__2(name, b'copy'):
        if (not hasThings__1(t)):
            return Error__3(1, filled__2(b'copy__(%)', array__([listed__1(args)])))
        t__2890 = all_
        tried__689 = copier__1(y, t)
        got__2889 = value__3(tried__689)
        if got__2889 is None:
            return Error__3(0, error__3(tried__689))
        pushBack__2(t__2890, got__2889)
        pushBack__2(all_, (deep if isThing__1(t) else text__2(b'None')))
        return Error__3(1, filled__2(b'copyThings__(%)', array__([listed__1(all__8(all_))])))
    if is__2(name, b'resize'):
        if (not hasThings__1(t)):
            t__2892 = all_
            tried__690 = zero__1(y, t)
            got__2891 = value__3(tried__690)
            if got__2891 is None:
                return Error__3(0, error__3(tried__690))
            pushBack__2(t__2892, got__2891)
            return Error__3(1, filled__2(b'resize__(%)', array__([listed__1(all__8(all_))])))
        t__2894 = all_
        tried__691 = zero__1(y, t)
        got__2893 = value__3(tried__691)
        if got__2893 is None:
            return Error__3(0, error__3(tried__691))
        pushBack__2(t__2894, filled__2(b'lambda: %', array__([got__2893])))
        t__2896 = all_
        tried__692 = copier__1(y, t)
        got__2895 = value__3(tried__692)
        if got__2895 is None:
            return Error__3(0, error__3(tried__692))
        pushBack__2(t__2896, got__2895)
        return Error__3(1, filled__2(b'resizeThings__(%)', array__([listed__1(all__8(all_))])))
    if is__2(name, b'swap'):
        if (not isThing__1(t)):
            return Error__3(1, filled__2(b'swapValues__(%)', array__([listed__1(args)])))
        pushBack__2(all_, deep)
        return Error__3(1, filled__2(b'swap__(%)', array__([listed__1(all__8(all_))])))
    t__2898 = all_
    tried__693 = zero__1(y, t)
    got__2897 = value__3(tried__693)
    if got__2897 is None:
        return Error__3(0, error__3(tried__693))
    pushBack__2(t__2898, got__2897)
    if (not isThing__1(t)):
        return Error__3(1, filled__2(b'takenValue__(%)', array__([listed__1(all__8(all_))])))
    pushBack__2(all_, deep)
    return Error__3(1, filled__2(b'taken__(%)', array__([listed__1(all__8(all_))])))


# python.sk:1113
def constructed__1(y, of, t, args):
    all_ = Vec__2()
    pushBack__2(all_, function__4(y, of))
    t__2900 = all_
    tried__686 = zero__1(y, t)
    got__2899 = value__3(tried__686)
    if got__2899 is None:
        return Error__3(0, error__3(tried__686))
    pushBack__2(t__2900, got__2899)
    append__7(all_, args)
    return Error__3(1, filled__2(b'made__(%)', array__([listed__1(all__8(all_))])))


# go.sk:1029
def foreign__2(g, of, v, args):
    name = of.fn_.name
    if is__2(name, b'all'):
        return behind__3(g, at__70(v.of, 0).v)
    if is__2(name, b'as'):
        got__2901 = at__29(of.letters.types, 0).v
        if got__2901 is None:
            fatal__1(b'shiton: as<T>() of no T')
        t = got__2901
        tried__687 = goType__1(g, t)
        got__2902 = value__3(tried__687)
        if got__2902 is None:
            return Error__3(0, error__3(tried__687))
        return Error__3(1, filled__2(b'as__[%](%)', array__([got__2902, args.a[args.o + (n__ if (n__ := 0) < args.n else outside__(n__, args.n))]])))
    if is__2(name, b'any'):
        return Error__3(1, filled__2(b'any(%)', array__([args.a[args.o + (n__ if (n__ := 0) < args.n else outside__(n__, args.n))]])))
    return Error__3(1, filled__2(b'%__(%)', array__([name, listed__1(args)])))


# go.sk:1010
def constructed__2(g, of, t, args, form):
    all_ = Vec__2()
    pushBack__2(all_, text__2(b'x__'))
    append__7(all_, args)
    tried__685 = goType__1(g, t)
    got__2903 = value__3(tried__685)
    if got__2903 is None:
        return Error__3(0, error__3(tried__685))
    made = filled__2(b'func(x__ *%) { %(%) }', array__([got__2903, function__3(g, of), listed__1(all__8(all_))]))
    return Error__3(1, filled__2(form, array__([made])))


G__.usage = [b'usage: shiton --style FILE.sk...', b'       shiton --check [--gc] [--flag NAME]... [--c NAMES.json]...', b'           FILE.sk...', b'       shiton --name NAME --gc [--flag NAME]... [--c NAMES.json]...', b'           -o OUT.wasm|OUT.go|OUT.py FILE.sk...', b'       shiton --name NAME [--flag NAME]... [--c NAMES.json]...', b'           [--exports NAMES.json] -o OUT.o FILE.sk...']
G__.hostNames = bytesOf__(b'{\n"consts": {\n"EINVAL": ["i32", 22],\n"O_CLOEXEC": ["i32", 524288],\n"O_CREAT": ["i32", 64],\n"O_RDONLY": ["i32", 0],\n"O_TRUNC": ["i32", 512],\n"O_WRONLY": ["i32", 1],\n"STDERR_FILENO": ["i32", 2]\n},\n"values": {\n"errno": {"at": "__errno_location"}\n},\n"functions": {\n"__errno_location": {"params": [], "result": ["*mut", "i32"]},\n"abort": {"params": [], "result": "void", "never": true},\n"abs": {"params": [["x", "i32"]], "result": "i32"},\n"atoi": {"params": [["text", ["*", "char"]]], "result": "i32"},\n"close": {"params": [["fd", "i32"]], "result": "i32"},\n"dprintf": {"params": [["fd", "i32"], ["form", ["*", "char"]]], "result": "i32", "variadic": true},\n"exit": {"params": [["status", "i32"]], "result": "void", "never": true},\n"memchr": {"params": [["of", ["*", "u8"]], ["byte", "i32"], ["count", "u32"]], "result": ["*mut", "u8"]},\n"open": {"params": [["path", ["*", "char"]], ["flags", "i32"]], "result": "i32", "variadic": true},\n"read": {"params": [["fd", "i32"], ["to", ["*mut", "u8"]], ["count", "u32"]], "result": "i32"},\n"snprintf": {"params": [["to", ["*mut", "char"]], ["count", "u32"], ["form", ["*", "char"]]], "result": "i32", "variadic": true},\n"strerror": {"params": [["error", "i32"]], "result": ["*mut", "char"]},\n"strlen": {"params": [["text", ["*", "char"]]], "result": "u32"},\n"write": {"params": [["fd", "i32"], ["of", ["*", "u8"]], ["count", "u32"]], "result": "i32"}\n},\n"vars": {\n\n},\n"structs": {\n\n},\n"opaque": [\n\n],\n"types": {\n\n},\n"absent": {\n\n}\n}\n')
G__.KINDS = b'||bool|Unit|cstr||||||||||a number|null|a list|||Never'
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
G__.goRuntime = bytesOf__(b'//go:build go1.23\n\n// What a program of Shiton stands on, as Go: it is the first part of each file\n// bin/shiton/go.sk writes. What ends in __ or has c__ before it is ours: no name\n// of a program is so.\n//\n// A *T is a pointer of Go\'s, nil where a ?*T is none; what else may be none is\n// a maybe__. A []T is a slice, and so is an Array, whose room is all its own. An\n// error is a panic, for the first who has an else.\npackage main\n\nimport (\n\t"bytes"\n\t"fmt"\n\t"os"\n\t"runtime/debug"\n\t"strings"\n\t"syscall"\n\t"unsafe"\n)\n\ntype signed__ interface {\n\t~int8 | ~int16 | ~int32 | ~int64\n}\n\ntype unsigned__ interface {\n\t~uint8 | ~uint16 | ~uint32 | ~uint64\n}\n\ntype int__ interface{ signed__ | unsigned__ }\n\ntype maybe__[T any] struct {\n\tv  T\n\tok bool\n}\n\nfunc some__[T any](x T) maybe__[T] { return maybe__[T]{x, true} }\n\n// ---- the end of a program ---------------------------------------------------\n\n// Of what the language does not let be, as a wasm has it: status 134 is an\n// abort\'s.\nfunc stop__(text string) {\n\tos.Stderr.WriteString("sk: " + text + "\\n")\n\tos.Exit(134)\n}\n\nfunc over__() { stop__("a number does not fit") }\n\nfunc outside__(at, count int) { stop__(fmt.Sprintf("%d of %d", at, count)) }\n\n// ---- numbers ----------------------------------------------------------------\n\nfunc add__[T signed__](a, b T) T {\n\tc := a + b\n\tif (c < a) != (b < 0) {\n\t\tover__()\n\t}\n\treturn c\n}\n\nfunc addU__[T unsigned__](a, b T) T {\n\tc := a + b\n\tif c < a {\n\t\tover__()\n\t}\n\treturn c\n}\n\nfunc sub__[T signed__](a, b T) T {\n\tc := a - b\n\tif (c > a) != (b < 0) {\n\t\tover__()\n\t}\n\treturn c\n}\n\nfunc subU__[T unsigned__](a, b T) T {\n\tif b > a {\n\t\tover__()\n\t}\n\treturn a - b\n}\n\nfunc mul__[T signed__](a, b T) T {\n\tc := a * b\n\tif b != 0 && (c/b != a || b == -1 && a < 0 && c < 0) {\n\t\tover__()\n\t}\n\treturn c\n}\n\nfunc mulU__[T unsigned__](a, b T) T {\n\tc := a * b\n\tif b != 0 && c/b != a {\n\t\tover__()\n\t}\n\treturn c\n}\n\nfunc quotient__[T signed__](a, b T) T {\n\tif b == 0 {\n\t\tstop__("a division by 0")\n\t}\n\tif b == -1 && a < 0 && -a < 0 {\n\t\tover__()\n\t}\n\treturn a / b\n}\n\nfunc quotientU__[T unsigned__](a, b T) T {\n\tif b == 0 {\n\t\tstop__("a division by 0")\n\t}\n\treturn a / b\n}\n\nfunc rest__[T signed__](a, b T) T { return a - quotient__(a, b)*b }\n\nfunc restU__[T unsigned__](a, b T) T { return a - quotientU__(a, b)*b }\n\nfunc by__[T int__](x T, width uint64) uint64 {\n\tif x < 0 || uint64(x) >= width {\n\t\tstop__("a shift by more than there is")\n\t}\n\treturn uint64(x)\n}\n\nfunc to__[T, S int__](x S) T {\n\ty := T(x)\n\tif S(y) != x || (y < 0) != (x < 0) {\n\t\tover__()\n\t}\n\treturn y\n}\n\nfunc bit__[T int__](x bool) T {\n\tif x {\n\t\treturn 1\n\t}\n\treturn 0\n}\n\nfunc and__(a, b bool) bool { return a && b }\nfunc or__(a, b bool) bool  { return a || b }\n\nfunc choose__[T any](test bool, a, b T) T {\n\tif test {\n\t\treturn a\n\t}\n\treturn b\n}\n\n// ---- places -----------------------------------------------------------------\n\nfunc in__(at, count uint32) uint32 {\n\tif at >= count {\n\t\toutside__(int(at), int(count))\n\t}\n\treturn at\n}\n\nfunc at__[T any](s []T, at uint32) *T {\n\tif uint64(at) >= uint64(len(s)) {\n\t\toutside__(int(at), len(s))\n\t}\n\treturn &s[at]\n}\n\nfunc part__[T any](s []T, off, count uint32) []T {\n\tend := uint64(off) + uint64(count)\n\tif end > uint64(len(s)) {\n\t\toutside__(int(end), len(s))\n\t}\n\treturn s[off:end]\n}\n\n// Where the first is, or would be: of none of what there is room for, too.\nfunc items__[T any](s []T) *T { return unsafe.SliceData(s) }\n\nfunc copy__[T any](to, of []T) struct{} {\n\tif len(of) > len(to) {\n\t\toutside__(len(of), len(to))\n\t}\n\tcopy(to, of)\n\treturn struct{}{}\n}\n\n// A slice of what there was stays of that.\nfunc resize__[T any](a *[]T, count uint32) struct{} {\n\tmade := make([]T, count)\n\tcopy(made, *a)\n\t*a = made\n\treturn struct{}{}\n}\n\nfunc take__[T any](from *T) T {\n\tvar zero T\n\tx := *from\n\t*from = zero\n\treturn x\n}\n\nfunc swap__[T any](a, b *T) struct{} { *a, *b = *b, *a; return struct{}{} }\n\nfunc bytesOf__(text string) []byte { return unsafe.Slice(unsafe.StringData(text), len(text)) }\n\n// A string of C\'s from where its first byte is, and where that of one is.\nfunc text__(p *uint8) string {\n\tcount := 0\n\tfor *(*uint8)(unsafe.Add(unsafe.Pointer(p), count)) != 0 {\n\t\tcount++\n\t}\n\treturn string(unsafe.Slice(p, count))\n}\n\nfunc ofText__(text string) *uint8 { return &append([]byte(text), 0)[0] }\n\nfunc as__[T any](x any) *T {\n\tp, _ := x.(*T)\n\treturn p\n}\n\n// ---- what is made, and what ends --------------------------------------------\n\nfunc made__[T any](construct func(x *T)) T {\n\tvar x T\n\tconstruct(&x)\n\treturn x\n}\n\nfunc madeNew__[T any](construct func(x *T)) *T {\n\tx := new(T)\n\tconstruct(x)\n\treturn x\n}\n\n// A for of one turn, whose steps are those of a block: whatever leaves it, the\n// end is come to.\nfunc ending__(end func()) func(func() bool) {\n\treturn func(steps func() bool) {\n\t\tdefer end()\n\t\tsteps()\n\t}\n}\n\n// ---- what is C\'s: as much as there is here ----------------------------------\n\nvar c__errno int32\n\nfunc c____errno_location() *int32 { return &c__errno }\n\n// What a call of the system\'s gives: -1 and why, when it does not.\nfunc tried__(call func() (int, error)) int32 {\n\tfor {\n\t\tgot, err := call()\n\t\tif err == syscall.EINTR {\n\t\t\tcontinue\n\t\t}\n\t\tif err != nil {\n\t\t\tc__errno = int32(err.(syscall.Errno))\n\t\t\treturn -1\n\t\t}\n\t\treturn int32(got)\n\t}\n}\n\n// What printf makes of a form: of numbers, strings and characters.\nfunc form__(form string, args []any) []byte {\n\tvar made []byte\n\tfor i := 0; i < len(form); i++ {\n\t\tif form[i] != \'%\' {\n\t\t\tmade = append(made, form[i])\n\t\t\tcontinue\n\t\t}\n\t\tfor i++; strings.IndexByte("lzh*", form[i]) >= 0; i++ {\n\t\t}\n\t\tif form[i] == \'%\' {\n\t\t\tmade = append(made, \'%\')\n\t\t\tcontinue\n\t\t}\n\t\tx := args[0]\n\t\targs = args[1:]\n\t\tif m, is := x.(maybe__[string]); is {\n\t\t\tx = m.v\n\t\t\tif !m.ok {\n\t\t\t\tx = "(null)"\n\t\t\t}\n\t\t}\n\t\tswitch form[i] {\n\t\tcase \'x\':\n\t\t\tmade = fmt.Appendf(made, "%x", x)\n\t\tcase \'c\':\n\t\t\tmade = append(made, fmt.Sprintf("%c", x)...)\n\t\tdefault:\n\t\t\tmade = fmt.Append(made, x)\n\t\t}\n\t}\n\treturn made\n}\n\nfunc c__dprintf(fd int32, form maybe__[string], args ...any) int32 {\n\treturn tried__(func() (int, error) { return syscall.Write(int(fd), form__(form.v, args)) })\n}\n\nfunc c__snprintf(to *uint8, count uint32, form maybe__[string], args ...any) int32 {\n\ttext := form__(form.v, args)\n\tif count != 0 {\n\t\tkept := text[:min(len(text), int(count)-1)]\n\t\tcopy(unsafe.Slice(to, count), kept)\n\t\tunsafe.Slice(to, count)[len(kept)] = 0\n\t}\n\treturn int32(len(text))\n}\n\nfunc c__exit(status int32) { os.Exit(int(status & 0xff)) }\nfunc c__abort()            { os.Exit(134) }\n\nfunc c__strlen(text maybe__[string]) uint32 { return uint32(len(text.v)) }\n\nfunc c__atoi(text maybe__[string]) int32 {\n\tvar n int32\n\tfmt.Sscanf(text.v, "%d", &n)\n\treturn n\n}\n\nfunc c__abs(x int32) int32 { return max(x, -x) }\n\nfunc c__strerror(error int32) *uint8 {\n\ttext := syscall.Errno(error).Error()\n\treturn ofText__(strings.ToUpper(text[:1]) + text[1:])\n}\n\nfunc c__memchr(of *uint8, b int32, count uint32) *uint8 {\n\tat := bytes.IndexByte(unsafe.Slice(of, count), byte(b))\n\tif at < 0 {\n\t\treturn nil\n\t}\n\treturn (*uint8)(unsafe.Add(unsafe.Pointer(of), at))\n}\n\nfunc c__open(path maybe__[string], flags int32, mode ...any) int32 {\n\tbits := uint32(0)\n\tif len(mode) != 0 {\n\t\tfmt.Sscan(fmt.Sprint(mode[0]), &bits)\n\t}\n\treturn tried__(func() (int, error) { return syscall.Open(path.v, int(flags), bits) })\n}\n\nfunc c__close(fd int32) int32 {\n\treturn tried__(func() (int, error) { return 0, syscall.Close(int(fd)) })\n}\n\nfunc c__read(fd int32, to *uint8, count uint32) int32 {\n\treturn tried__(func() (int, error) { return syscall.Read(int(fd), unsafe.Slice(to, count)) })\n}\n\nfunc c__write(fd int32, of *uint8, count uint32) int32 {\n\treturn tried__(func() (int, error) { return syscall.Write(int(fd), unsafe.Slice(of, count)) })\n}\n\n// ---- the program ------------------------------------------------------------\n\n// A program is a compiler, mostly, which is done before it has filled the memory:\n// the collector may come later than Go has it, unless GOGC says when.\nfunc run__(main func(args []string) int32) {\n\tif os.Getenv("GOGC") == "" {\n\t\tdebug.SetGCPercent(400)\n\t}\n\tc__exit(main(os.Args))\n}\n')
G__.pyWords = [b'ArithmeticError AssertionError AttributeError BaseException', b'BaseExceptionGroup BlockingIOError BrokenPipeError BufferError', b'BytesWarning ChildProcessError ConnectionAbortedError', b'ConnectionError ConnectionRefusedError ConnectionResetError', b'DeprecationWarning EOFError Ellipsis EncodingWarning', b'EnvironmentError Exception ExceptionGroup False FileExistsError', b'FileNotFoundError FloatingPointError FutureWarning GeneratorExit', b'IOError ImportError ImportWarning IndentationError IndexError', b'InterruptedError IsADirectoryError KeyError KeyboardInterrupt', b'LookupError MemoryError ModuleNotFoundError NameError None', b'NotADirectoryError NotImplemented NotImplementedError OSError', b'OverflowError PendingDeprecationWarning PermissionError', b'ProcessLookupError PythonFinalizationError RecursionError', b'ReferenceError ResourceWarning RuntimeError RuntimeWarning', b'StopAsyncIteration StopIteration SyntaxError SyntaxWarning', b'SystemError SystemExit TabError TimeoutError True TypeError', b'UnboundLocalError UnicodeDecodeError UnicodeEncodeError', b'UnicodeError UnicodeTranslateError UnicodeWarning UserWarning', b'ValueError Warning ZeroDivisionError _ _IncompleteInputError', b'__build_class__ __debug__ __doc__ __import__ __loader__ __name__', b'__package__ __spec__ abs aiter all and anext any as ascii assert', b'async await bin bool break breakpoint bytearray bytes callable', b'case chr class classmethod compile complex continue copyright', b'credits def del delattr dict dir divmod elif else enumerate eval', b'except exec exit filter finally float for format from frozenset', b'getattr global globals hasattr hash help hex id if import in input', b'int is isinstance issubclass iter lambda len license list locals', b'map match max memoryview min next nonlocal not object oct open or', b'ord os pass pow print property quit raise range re repr return', b'reversed round set setattr slice sorted staticmethod str sum super', b'sys threading try tuple type vars while with yield zip']
G__.pyRuntime = bytesOf__(b'# What a program of Shiton stands on, as Python: it is the first part of each\n# file bin/shiton/python.sk writes. What ends in __ or has c__ before it is ours: no\n# name of a program is so.\n#\n# A number is an int, whose operators are looked at where they are written. A\n# struct, an [N]T and an Array are things that are changed where they are, so a\n# pointer to one is it; a pointer to anything else has where that is, and v is\n# what is there. What may be none is None, or itself.\nimport os\nimport re\nimport sys\nimport threading\n\n\n# ---- the end of a program ---------------------------------------------------\n\n\ndef ended__(status):\n    sys.stdout.flush()\n    sys.stderr.flush()\n    os._exit(status)\n\n\ndef stop__(text):\n    """Of what the language does not let be, as a wasm has it: status 134 is an\n    abort\'s."""\n    os.write(2, b"sk: " + text.encode() + b"\\n")\n    ended__(134)\n\n\ndef over__(*_):\n    stop__("a number does not fit")\n\n\ndef outside__(at, count):\n    stop__("%d of %d" % (at, count))\n\n\n# ---- numbers ----------------------------------------------------------------\n\n\ndef signed__(x, bits):\n    x &= (1 << bits) - 1\n    return x - (1 << bits) if x >> bits - 1 else x\n\n\ndef some__(x):\n    return x or stop__("a division by 0")\n\n\ndef by__(x, bits):\n    return x if 0 <= x < bits else stop__("a shift by more than there is")\n\n\ndef quotient__(a, b, bits):\n    if b == 0 or b == -1 and a == -1 << bits - 1:\n        stop__("a division by 0") if b == 0 else over__()\n\n    return a // b if (a < 0) == (b < 0) else -(-a // b)\n\n\ndef rest__(a, b, bits):\n    return a - quotient__(a, b, bits) * b\n\n\n# ---- pointers to what is changed by being another ---------------------------\n\n\nclass Box__:\n    """A local a pointer is to."""\n    __slots__ = ("v",)\n\n    def __init__(self, v):\n        self.v = v\n\n\nclass Field__:\n    __slots__ = ("of", "name")\n\n    def __init__(self, of, name):\n        self.of, self.name = of, name\n\n    @property\n    def v(self):\n        return getattr(self.of, self.name)\n\n    @v.setter\n    def v(self, value):\n        setattr(self.of, self.name, value)\n\n    def __eq__(self, other):\n        return isinstance(other, Field__) and self.of is other.of and self.name == other.name\n\n\nclass Item__:\n    __slots__ = ("of", "at")\n\n    def __init__(self, of, at):\n        self.of, self.at = of, at\n\n    @property\n    def v(self):\n        return self.of[self.at]\n\n    @v.setter\n    def v(self, value):\n        self.of[self.at] = value\n\n    def __eq__(self, other):\n        return isinstance(other, Item__) and self.of is other.of and self.at == other.at\n\n\n# ---- things ----------------------------------------------------------------\n#\n# How deep one is, is in how many [N] there are structs.\n\n\nclass Thing__:\n    """A struct: things__ are the names of its fields that are things, and how\n    deep each is."""\n    __slots__ = ()\n    things__ = {}\n\n\nUNSET__ = object()\n\n\nclass Array__(Thing__):\n    """An Array<T>: another list as it is made larger."""\n    __slots__ = ("a",)\n\n    def __init__(self, a):\n        self.a = a\n\n    def copy__(self):\n        return Array__(self.a)\n\n    def set__(self, x):\n        self.a = x.a\n\n\ndef put__(to, x, deep):\n    """What a thing is, put in another."""\n    if deep:\n        for a, b in zip(to, x):\n            put__(a, b, deep - 1)\n    elif isinstance(to, Thing__):\n        to.set__(x)\n    else:\n        to[:] = x\n\n\ndef swap__(a, b, deep):\n    if a is b:\n        return ()\n\n    if deep:\n        for x, y in zip(a, b):\n            swap__(x, y, deep - 1)\n    elif isinstance(a, Thing__):\n        for name in a.__slots__:\n            x, y = getattr(a, name), getattr(b, name)\n\n            if name in a.things__:\n                swap__(x, y, a.things__[name])\n            else:\n                setattr(a, name, y)\n                setattr(b, name, x)\n    else:\n        a[:], b[:] = b[:], a[:]\n\n    return ()\n\n\ndef taken__(a, zero, deep):\n    swap__(a, zero, deep)\n    return zero\n\n\ndef swapValues__(a, b):\n    a.v, b.v = b.v, a.v\n    return ()\n\n\ndef takenValue__(a, zero):\n    was, a.v = a.v, zero\n    return was\n\n\ndef filled__(of, *parts):\n    for at, x in parts:\n        of[at] = x\n\n    return of\n\n\ndef all__(x):\n    return x[:]\n\n\ndef made__(construct, x, *args):\n    construct(x, *args)\n    return x\n\n\n# ---- slices -----------------------------------------------------------------\n\n\nclass Slice__:\n    __slots__ = ("a", "o", "n")\n\n    def __init__(self, a, o, n):\n        self.a, self.o, self.n = a, o, n\n\n\nNONE__ = Slice__(b"", 0, 0)\n\n\ndef part__(s, off, count):\n    if off + count > s.n:\n        outside__(off + count, s.n)\n\n    return Slice__(s.a, s.o + off, count)\n\n\ndef item__(s, at):\n    """Where one is of what is no thing."""\n    return Item__(s.a, s.o + at) if at < s.n else outside__(at, s.n)\n\n\ndef items__(s):\n    return Item__(s.a, s.o) if s.a is not NONE__.a and len(s.a) else None\n\n\ndef sliced__(p, count):\n    return Slice__(p.of, p.at, count) if p is not None else Slice__(b"", 0, count)\n\n\ndef copy__(to, of):\n    if of.n > to.n:\n        outside__(of.n, to.n)\n\n    to.a[to.o:to.o + of.n] = of.a[of.o:of.o + of.n]\n    return ()\n\n\ndef copyThings__(to, of, copy, deep):\n    """A thing stays where it is, for who has a pointer to it; deep is None of\n    what only has some in it."""\n    if of.n > to.n:\n        outside__(of.n, to.n)\n\n    new = [copy(x) for x in of.a[of.o:of.o + of.n]]\n\n    if deep is None:\n        to.a[to.o:to.o + of.n] = new\n    else:\n        put__(to.a[to.o:to.o + of.n], new, deep + 1)\n\n    return ()\n\n\ndef array__(a):\n    return Slice__(a, 0, len(a))\n\n\ndef resize__(array, count, zero):\n    more = count - len(array.a)\n    array.a = array.a[:count]\n\n    if more > 0:\n        array.a.extend(bytes(more) if type(array.a) is bytearray else [zero] * more)\n\n    return ()\n\n\ndef resizeThings__(array, count, make, copy):\n    """What is there is another too: a slice may be of what there was."""\n    array.a = [copy(x) for x in array.a[:count]]\n    array.a.extend(make() for _ in range(count - len(array.a)))\n    return ()\n\n\ndef bytesOf__(text):\n    return Slice__(text, 0, len(text))\n\n\ndef text__(p):\n    """A string of C\'s from where its first byte is."""\n    return bytes(p.of[p.at:p.of.index(0, p.at)])\n\n\ndef as__(x, of):\n    return x if type(x) is of else None\n\n\n# ---- what a for goes through ------------------------------------------------\n\n\nclass Iter__:\n    """An Iter<T>: each for begins it anew."""\n    __slots__ = ("make", "args")\n\n    def __init__(self, make, *args):\n        self.make, self.args = make, args\n\n    def __iter__(self):\n        return self.make(*self.args)\n\n    def __call__(self, put):\n        for x in self:\n            if put(x):\n                return\n\n\n# ---- what is C\'s: as much as there is here ----------------------------------\n\n\nc__errno = Box__(0)\n\n\ndef c____errno_location():\n    return c__errno\n\n\ndef tried__(call, *args):\n    """A call of the system\'s: -1 and why, when it does not."""\n    try:\n        return call(*args)\n    except OSError as error:\n        c__errno.v = error.errno\n        return -1\n\n\ndef form__(form, args):\n    """What printf makes of a form: of numbers, strings and characters."""\n    args = iter(args)\n\n    def one(m):\n        if m[1] == b"%":\n            return b"%"\n\n        x = next(args)\n        return (b"(null)" if x is None else x) if m[1] == b"s" else bytes([x]) if m[1] == b"c" else b"%x" % x if m[1] == b"x" else b"%d" % x\n\n    return re.sub(rb"%[lzh]*([%scdux])", one, form)\n\n\ndef c__dprintf(fd, form, *args):\n    return tried__(os.write, fd, form__(form, args))\n\n\ndef c__snprintf(to, count, form, *args):\n    text = form__(form, args)\n\n    if count:\n        kept = text[:count - 1] + b"\\0"\n        to.of[to.at:to.at + len(kept)] = kept\n\n    return len(text)\n\n\ndef c__exit(status):\n    ended__(status & 0xff)\n\n\ndef c__abort():\n    ended__(134)\n\n\ndef c__strlen(text):\n    return len(text)\n\n\ndef c__atoi(text):\n    return int(text)\n\n\ndef c__abs(x):\n    return abs(x)\n\n\ndef c__strerror(error):\n    return Item__(bytearray(os.strerror(error).encode() + b"\\0"), 0)\n\n\ndef c__memchr(p, byte, count):\n    at = p.of.find(byte, p.at, p.at + count) if p else -1\n    return Item__(p.of, at) if at >= 0 else None\n\n\ndef c__open(path, flags, *mode):\n    return tried__(os.open, path, flags, *mode)\n\n\ndef c__close(fd):\n    return tried__(lambda: os.close(fd) or 0)\n\n\ndef c__read(fd, to, count):\n    got = tried__(os.read, fd, count)\n\n    if got == -1:\n        return got\n\n    if got:\n        to.of[to.at:to.at + len(got)] = got\n\n    return len(got)\n\n\ndef c__write(fd, of, count):\n    return tried__(os.write, fd, bytes(of.of[of.at:of.at + count]) if count else b"")\n\n\n# ---- the program ------------------------------------------------------------\n\n\nclass Globals__:\n    pass\n\n\nG__ = Globals__()\n\n\ndef run__(main):\n    """The program: what it calls may be deep in one another."""\n    def run():\n        try:\n            ended__(main(Slice__([os.fsencode(arg) for arg in sys.argv], 0, len(sys.argv))) & 0xff)\n        except BaseException:\n            sys.excepthook(*sys.exc_info())\n            ended__(70)\n\n    sys.setrecursionlimit(1 << 20)\n    threading.stack_size(1 << 28)\n    thread = threading.Thread(target=run)\n    thread.start()\n    thread.join()\n')
G__.flagsAsked = Map__4()
G__.marks = b'<<= >>= .. -> <= >= == != << += -= *= /= %= &= |= ^='
G__.headers = b'if when for while until loop do step block throw break'
G__.assigns = b'= += -= *= /= %= <<= >>= &= |= ^='
G__.escapes = b'a\x07b\x08f\x0cn\nr\rt\tv\x0b\\\\\'\'""'


if __name__ == "__main__":
    run__(main__1)
