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
    """Of what the language does not let be, as rt.h has it: status 134 is an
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


# main.sk:205
def main__1(args):
    status = 0
    if ((args.n > 2) and is__1(bytesOf__(args.a[args.o + (n__ if (n__ := 1) < args.n else outside__(n__, args.n))]), b'--style')):
        for path in each__1(rest__1(args, 2)):
            try:
                got__1 = style__1(path)
            except Error__ as e__2:
                e = e__2.error
                saidOf__1(path, e)
                status = 1
        return status
    if ((args.n > 2) and is__1(bytesOf__(args.a[args.o + (n__ if (n__ := 1) < args.n else outside__(n__, args.n))]), b'--check')):
        t__4 = rest__1(args, 2)
        try:
            got__3 = program__1(t__4)
        except Error__ as e__5:
            return 1
        return 0
    if ((args.n > 4) and is__1(bytesOf__(args.a[args.o + (n__ if (n__ := 1) < args.n else outside__(n__, args.n))]), b'--name')):
        t__7 = rest__1(args, 1)
        try:
            got__6 = program__1(t__7)
        except Error__ as e__8:
            return 1
        return 0
    for line in each__1(array__(G__.usage)):
        c__dprintf(2, b'%s\n', line)
    return 2


# core.sk:91
def is__1(s, text):
    return same__1(s, bytesOf__(text))


# core.sk:84
def rest__1(s, off):
    return part__(s, off, (n__ if 0 <= (n__ := s.n - off) else over__()))


# core.sk:96
def each__1(s):
    for i in range(s.n):
        yield s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))]


# main.sk:76
def style__1(path):
    was = readAll__1(path)
    now = styled__1(text__1(path), all__1(was))
    if (not same__1(all__2(now), all__1(was))):
        writeAll__1(path, all__2(now))


# main.sk:144
def saidOf__1(path, e):
    said_ = Vec__1()
    if (error := G__.wrong) is not None:
        append__1(said_, error)
    else:
        append__2(said_, path)
        append__2(said_, b': ')
        append__2(said_, words__1(e))
    append__2(said_, b'\n')
    c__write(2, items__(all__1(said_)), size__1(said_))
    G__.wrong = None


# main.sk:169
def program__1(args):
    knowTypes__1()
    o = Options__1(names=noNames__1())
    options__1(o, args)
    if (not o.given):
        add__1(o.names, text__2(G__.hostNames))
    try:
        got__9 = checked__1(o.items, o.names, o.gc)
    except Error__ as e__10:
        e = e__10.error
        saidOf__1(b'shiton', e)
        raise Error__(e)
    p = got__9
    got__11 = o.to
    if got__11 is None:
        return
    to_ = got__11
    name = orElse__1(o.name, text__1(b'program'))
    while True:
        if ends__1(all__2(to_), bytesOf__(b'.py')):
            gives__12 = asPython__1
            break
        elif ends__1(all__2(to_), bytesOf__(b'.cpp')):
            gives__12 = asCpp__1
            break
        else:
            gives__12 = asGo__1
            break
        break
    form = gives__12
    try:
        got__13 = form(p, name)
    except Error__ as e__14:
        e = e__14.error
        saidOf__1(b'shiton', e)
        raise Error__(e)
    made = got__13
    writeAs__1(to_, made)
    if (exports := o.exports) is not None:
        writeAs__1(exports, namesOf__1(p))


# memory.sk:33
def same__1(a, b):
    if (a.n != b.n):
        return False
    for i in range(a.n):
        if (a.a[a.o + (n__ if (n__ := i) < a.n else outside__(n__, a.n))] != b.a[b.o + (n__ if (n__ := i) < b.n else outside__(n__, b.n))]):
            return False
    return True


# main.sk:33
def readAll__1(path):
    fd = c__open(path, 524288)
    if (fd < 0):
        raise Error__(c____errno_location().v)
    def make__15():
        c__close(fd)
    unread__17 = Defer__1(make__15)
    try:
        all_ = Vec__1()
        room = Vec__1()
        resize__1(room, 8192)
        while True:
            got = c__read(fd, items__(all__1(room)), size__1(room))
            if (got < 0):
                raise Error__(c____errno_location().v)
            if (got == 0):
                return taken__(all_, Vec__1(), 0)
            append__3(all_, part__1(room, 0, (n__ if 0 <= (n__ := got) <= 4294967295 else over__())))
    finally:
        end__1(unread__17)


# map.sk:20
def text__1(of):
    return text__2(bytesOf__(of))


# memory.sk:54
def all__1(v):
    return part__(array__(v.items.a), 0, v.count)


# style.sk:1679
def styled__1(path, of):
    first = made__(construct__1, Styler__1(), path, of)
    out = file__1(first)
    second = made__(construct__1, Styler__1(), path, all__2(out))
    again = file__1(second)
    if ((not same__1(all__2(again), all__2(out))) or (not sameWords__1(path, of, all__2(out)))):
        fatal__1(b'sk: a style that is not one, or of another program: a bug of ours')
    return out


# map.sk:21
def all__2(t):
    return all__3(t.bytes_)


# main.sk:56
def writeAll__1(path, of):
    flags = 524865
    fd = c__open(path, flags, 438)
    if (fd < 0):
        raise Error__(c____errno_location().v)
    def make__18():
        c__close(fd)
    unread__20 = Defer__1(make__18)
    try:
        at = 0
        while (at < of.n):
            s = rest__2(of, at)
            put = c__write(fd, items__(s), s.n)
            if (put < 0):
                raise Error__(c____errno_location().v)
            at = (n__ if (n__ := at + (n__ if 0 <= (n__ := put) <= 4294967295 else over__())) <= 4294967295 else over__())
    finally:
        end__1(unread__20)


class Vec__1(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__(bytearray()) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__1(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# source.sk:148
def append__1(b, w):
    append__3(b, all__2(w.at.path))
    append__2(b, b':')
    append__4(b, w.at.line)
    append__2(b, b':')
    append__4(b, w.at.column)
    append__2(b, b': ')
    s = all__2(w.what)
    for i in range(s.n):
        pushBack__1(b, s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))])
        if (((((s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))] == 97) and ((i == 0) or (not isWord__1(s.a[s.o + (n__ if (n__ := (n__ if 0 <= (n__ := i - 1) else over__())) < s.n else outside__(n__, s.n))])))) and ((n__ if (n__ := i + 3) <= 4294967295 else over__()) < s.n)) and (s.a[s.o + (n__ if (n__ := (n__ if (n__ := i + 1) <= 4294967295 else over__())) < s.n else outside__(n__, s.n))] == 32)) and isVowel__1(s.a[s.o + (n__ if (n__ := (n__ if (n__ := i + 2) <= 4294967295 else over__())) < s.n else outside__(n__, s.n))], s.a[s.o + (n__ if (n__ := (n__ if (n__ := i + 3) <= 4294967295 else over__())) < s.n else outside__(n__, s.n))])):
            pushBack__1(b, 110)


# text.sk:36
def append__2(b, text):
    append__3(b, bytesOf__(text))


# text.sk:74
def words__1(e):
    got__21 = c__strerror(e)
    if got__21 is None:
        fatal__1(b'sk: an error of no words')
    text = got__21
    return text__(text)


# memory.sk:52
def size__1(v):
    return v.count


# types.sk:121
def knowTypes__1():
    kind_ = 0
    for name in split__1(bytesOf__(G__.KINDS), 124):
        pushBack__2(G__.basics, named__1(kind_, text__2(name)))
        kind_ = (n__ if (n__ := kind_ + 1) <= 4294967295 else over__())
    for name in split__1(bytesOf__(b'i8 i16 i32 i64 u8 u16 u32 u64'), 32):
        t = Type__1(kind=0, name=text__2(name), count=orElse__2(number__1(rest__2(name, 1)), 0))
        pushBack__2(G__.ints, theOne__1(t))
        put__1(G__.plain, t.name, theOne__1(t))
    put__1(G__.plain, text__1(b'usize'), int__1(6))
    put__1(G__.plain, text__1(b'isize'), int__1(2))
    put__1(G__.plain, text__1(b'bool'), boolean__1())
    put__1(G__.plain, text__1(b'void'), nothing__1())
    put__1(G__.plain, text__1(b'cstr'), basic__1(4))


# names.sk:214
def noNames__1():
    n = NamesOfC__1()
    for unread__22 in range(8):
        added__1(n.of)
    return n


class Options__1(Thing__):
    __slots__ = ('gc', 'unstyled', 'names', 'given', 'items', 'name', 'to', 'exports',)
    things__ = {'items': 0}

    def __init__(self, gc=False, unstyled=False, names=None, given=False, items=None, name=None, to=None, exports=None):
        self.gc = gc
        self.unstyled = unstyled
        self.names = names
        self.given = given
        self.items = Vec__3() if items is None else items
        self.name = name
        self.to = to
        self.exports = exports

    def copy__(self):
        return Options__1(self.gc, self.unstyled, self.names, self.given, self.items.copy__(), self.name, self.to, self.exports)

    def set__(self, x):
        self.gc = x.gc
        self.unstyled = x.unstyled
        self.names = x.names
        self.given = x.given
        self.items.set__(x.items)
        self.name = x.name
        self.to = x.to
        self.exports = x.exports


# main.sk:110
def options__1(o, args):
    i = 0
    while (i < args.n):
        arg = bytesOf__(args.a[args.o + (n__ if (n__ := i) < args.n else outside__(n__, args.n))])
        if is__1(arg, b'--gc'):
            o.gc = True
        elif is__1(arg, b'--unstyled'):
            o.unstyled = True
        elif (is__1(arg, b'--c') and ((n__ if (n__ := i + 1) <= 4294967295 else over__()) < args.n)):
            i = (n__ if (n__ := i + 1) <= 4294967295 else over__())
            try:
                got__23 = readAll__1(args.a[args.o + (n__ if (n__ := i) < args.n else outside__(n__, args.n))])
            except Error__ as e__24:
                e = e__24.error
                saidOf__1(args.a[args.o + (n__ if (n__ := i) < args.n else outside__(n__, args.n))], e)
                raise Error__(e)
            of = got__23
            add__1(o.names, text__2(all__1(of)))
            o.given = True
        elif (is__1(arg, b'--name') and ((n__ if (n__ := i + 1) <= 4294967295 else over__()) < args.n)):
            i = (n__ if (n__ := i + 1) <= 4294967295 else over__())
            o.name = text__1(args.a[args.o + (n__ if (n__ := i) < args.n else outside__(n__, args.n))])
        elif (is__1(arg, b'--exports') and ((n__ if (n__ := i + 1) <= 4294967295 else over__()) < args.n)):
            i = (n__ if (n__ := i + 1) <= 4294967295 else over__())
            o.exports = text__1(args.a[args.o + (n__ if (n__ := i) < args.n else outside__(n__, args.n))])
        elif (is__1(arg, b'-o') and ((n__ if (n__ := i + 1) <= 4294967295 else over__()) < args.n)):
            i = (n__ if (n__ := i + 1) <= 4294967295 else over__())
            o.to = text__1(args.a[args.o + (n__ if (n__ := i) < args.n else outside__(n__, args.n))])
        else:
            try:
                got__25 = parsed__1(o, args.a[args.o + (n__ if (n__ := i) < args.n else outside__(n__, args.n))])
            except Error__ as e__26:
                e = e__26.error
                saidOf__1(args.a[args.o + (n__ if (n__ := i) < args.n else outside__(n__, args.n))], e)
                raise Error__(e)
        i = (n__ if (n__ := i + 1) <= 4294967295 else over__())


# map.sk:14
def text__2(bytes_):
    made = Text__1()
    append__3(made.bytes_, bytes_)
    return made


# names.sk:224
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


# program.sk:353
def checked__1(items, names, gc):
    p = Program__1(gc=gc, names=names)
    for item in each__2(items):
        if (asFunction__1(item) is not None):
            isNamed__1(item.at)
        if (struct_ := asStruct__1(item)) is not None:
            for i in range(size__2(struct_.fields)):
                isNamed__1(at__1(struct_.fields, i).name)
    for item in each__2(items):
        if (enum_ := asEnum__1(item)) is not None:
            enumerated__1(p, enum_)
        elif (not (asFunction__1(item) is not None)):
            named__2(p, item)
    if gc:
        for item in each__2(items):
            newIn__1(p, item)
    for item in each__2(items):
        if (f := asFunction__1(item)) is not None:
            function__1(p, item.at, f)
    apart__1(p)
    for unread__27, alias in each__3(p.aliases):
        letters = asLetters__1(alias.types)
        aliased__1(p, alias, all__4(letters.types), alias.at)
    for unread__28, g in each__4(p.globals_):
        knownGlobal__1(p, g)
    for unread__29, fns in each__5(p.functions):
        for f in each__6(fns.of):
            if (is__2(f.name, b'destroy') and (f.throws_ or (f.result is not nothing__1()))):
                raise Error__(error__1(f.at, array__([b'destroy gives nothing and throws nothing: nobody is ', b'there to take it'])))
            if ((not (size__3(f.letters) != 0)) and (not f.foreign)):
                instance__1(p, f, Letters__1(), None)
    for unread__30, record in each__7(p.records):
        if (not (size__3(record.types) != 0)):
            for i in range(size__4(record.fields)):
                field = at__2(record.fields, i)
                sound__1(p, typeOf__1(p, field, Letters__1()), field.name)
    checkAll__1(p)
    return p


# source.sk:178
def orElse__1(x, other):
    if (there_ := x) is not None:
        return there_
    return other


# numbers.sk:241
def ends__1(s, with_):
    return ((s.n >= with_.n) and same__1(rest__2(s, (n__ if 0 <= (n__ := s.n - with_.n) else over__())), with_))


# python.sk:1768
def asPython__1(p, name):
    y = Py__1(p=p, frame=pyFrame__1(None, True, text__1(b'mine__')))
    words__2(y.words, all__5(array__(G__.pyWords)))
    for line in split__1(G__.pyRuntime, 10):
        if (of := after__1(line, b'def c__')) is not None:
            put__3(y.cs, text__2(upTo__1(of, 40)), True)
    b = Vec__1()
    append__3(b, G__.pyRuntime)
    part__2(b, array__([filled__1(b'# ---- % ----', array__([name]))]))
    main_ = function__2(y, wayIn__1(p, name))
    i = 0
    while (i < size__5(y.todo)):
        of = at__3(y.todo, i).copy__()
        clear__1(y.lines)
        if (x := of.of) is not None:
            body__1(y, x, of.name)
        elif (t := of.class_) is not None:
            classOf__1(y, t, of.name)
        elif (t := of.copy) is not None:
            copyOf__1(y, t, of.name)
        elif (t := of.end) is not None:
            endOf__1(y, t, of.name)
        part__2(b, all__6(y.lines))
        i = (n__ if (n__ := i + 1) <= 4294967295 else over__())
    part__2(b, all__6(y.globals_))
    part__2(b, array__([text__1(b'if __name__ == "__main__":'), filled__1(b'    run__(%)', array__([main_]))]))
    return text__2(all__1(b))


# cpp.sk:1776
def asCpp__1(p, name):
    w = Cpp__1(p=p, name=name, frame=cppFrame__1(0, nothing__1(), False))
    words__2(w.words, all__5(array__(G__.cppWords)))
    out = Vec__4()
    for by, f in exported__1(p):
        for of in each__8(f.instances):
            function__3(w, of)
            pushBack__3(out, way__1(w, by, of))
    if (not (size__3(out) != 0)):
        raise Error__(noWayIn__1(name))
    bodies = Vec__5()
    globals_ = Vec__6()
    while ((size__6(bodies) < size__7(w.used)) or (size__8(globals_) < size__9(w.had))):
        if (size__8(globals_) < size__9(w.had)):
            of = at__4(w.had, size__8(globals_)).v
            t = knownGlobal__1(p, of)
            value = None
            w.still = True
            t_ = typed__1(w, t)
            if (v := of.value) is not None:
                value = cpp__1(w, v)
            w.still = False
            pushBack__4(globals_, CppGlobal__1(of, t_, value))
        else:
            pushBack__5(bodies, bodyOf__1(w, at__5(w.used, size__6(bodies)).v))
            destroys__1(w)
    b = Vec__1()
    if p.gc:
        append__2(b, b'#define SK_GC\n')
    append__3(b, G__.cppRuntime)
    append__2(b, b'\n')
    for warning in each__1(array__([b'parentheses-equality', b'unused-parameter'])):
        append__2(b, b'#pragma clang diagnostic ignored "-W')
        append__2(b, warning)
        append__2(b, b'"\n')
    lines = Vec__4()
    for of in each__8(w.used):
        pushBack__3(lines, filled__1(b'%;', array__([head__1(w, of)])))
    enders__1(w, lines)
    line__1(b, filled__1(b'\nnamespace sk::% {\n', array__([name])))
    line__1(b, text__1(b'[[maybe_unused]] static u32 thrown__;\n'))
    all_ = Vec__2()
    append__5(all_, all__7(w.order))
    for t in each__9(w.behind):
        put__4(all_, t)
    for t in each__9(all_):
        if (not isForeign__1(w, t)):
            line__1(b, filled__1(b'struct %;', array__([word__1(w, t)])))
    laid = Laid__1()
    for t in each__9(w.order):
        lay__1(w, laid, t)
    for t in each__9(laid.of):
        structIn__1(w, b, t)
    line__1(b, text__1(b''))
    for unread__31, line in each__10(w.cs):
        line__1(b, line)
    line__1(b, text__1(b''))
    for line in each__11(lines):
        line__1(b, line)
    line__1(b, text__1(b''))
    for i in range(size__3(w.embedded)):
        line__1(b, filled__1(b'static constexpr u8 embed%__[] = %;', array__([said__1(num__1((n__ if (n__ := i + 1) <= 4294967295 else over__()))), inCpp__1(all__2(at__6(w.embedded, i).v))])))
    for unread__32, of in each__4(p.globals_):
        for g in each__12(globals_):
            if (g.of is of):
                while True:
                    if (v := g.value) is not None:
                        gives__33 = filled__1(b' = %', array__([v]))
                        break
                    else:
                        gives__33 = text__1(b'{}')
                        break
                    break
                value = gives__33
                form = (b'static constexpr % %%;' if of.fixed else b'static % %%;')
                line__1(b, filled__1(form, array__([g.t, own__1(w, of.name), value])))
    line__1(b, text__1(b''))
    for x in each__13(bodies):
        line__1(b, at__6(x.lines, 0).v)
        line__1(b, filled__1(b'% {', array__([head__1(w, x.of)])))
        for line in each__14(rest__3(all__6(x.lines), 1)):
            line__1(b, line)
        append__2(b, b'}\n\n')
    append__2(b, b'}\n\n')
    for line in each__11(out):
        line__1(b, line)
    return text__2(all__1(b))


# go.sk:1717
def asGo__1(p, name):
    g = Go__1(p=p, frame=goFrame__1(None, True, text__1(b'mine__')))
    words__2(g.words, all__5(array__(G__.goWords)))
    for line in split__1(G__.goRuntime, 10):
        if (of := after__1(line, b'func c__')) is not None:
            put__3(g.cs, text__2(upTo__1(of, 40)), True)
    say__1(g, b'// ---- % ----', name)
    say__2(g, b'')
    say__1(g, b'func main() { run__(%) }', function__4(g, wayIn__1(p, name)))
    i = 0
    while (i < size__10(g.todo)):
        of = at__7(g.todo, i).copy__()
        say__2(g, b'')
        if (x := of.of) is not None:
            body__2(g, x, of.name)
        elif (t := of.struct_) is not None:
            structOf__1(g, t, of.name)
        elif (t := of.end) is not None:
            endOf__2(g, t, of.name)
        i = (n__ if (n__ := i + 1) <= 4294967295 else over__())
    b = Vec__1()
    append__3(b, G__.goRuntime)
    append__2(b, b'\n')
    for line in each__11(g.lines):
        append__6(b, line)
        append__2(b, b'\n')
    append__2(b, b'\n')
    for line in each__11(g.globals_):
        append__6(b, line)
        append__2(b, b'\n')
    return text__2(all__1(b))


# main.sk:159
def writeAs__1(path, of):
    b = Vec__1()
    append__6(b, path)
    t__35 = string__1(b)
    t__36 = all__2(of)
    try:
        got__34 = writeAll__1(t__35, t__36)
    except Error__ as e__37:
        e = e__37.error
        saidOf__1(string__1(b), e)
        raise Error__(e)


# cpp.sk:2111
def namesOf__1(p):
    b = Vec__1()
    append__2(b, b'{\n')
    for group in split__1(bytesOf__(G__.cGroups), 32):
        is_ = is__1(group, b'functions')
        append__2(b, (b'"' if (size__1(b) == 2) else b',\n"'))
        append__3(b, group)
        append__2(b, (b'": [\n' if is__1(group, b'opaque') else b'": {\n'))
        if is_:
            first = True
            for by, unread__38 in exported__1(p):
                append__2(b, (b'' if first else b',\n'))
                first = False
                append__6(b, filled__2(array__([b'"%": {"params": [["argc", "i32"], ', b'["argv", ["*", ["*", "char"]]]], ', b'"result": "i32"}']), array__([by])))
        append__2(b, (b'\n]' if is__1(group, b'opaque') else b'\n}'))
    append__2(b, b'\n}\n')
    return text__2(all__1(b))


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


# memory.sk:71
def resize__1(v, count):
    grow__1(v, count)
    for i in range(v.count, count):
        zero = Box__(0)
        (s__39 := array__(v.items.a)).a[s__39.o + (n__ if (n__ := i) < s__39.n else outside__(n__, s__39.n))] = takenValue__(zero, 0)
    v.count = count


# memory.sk:126
def part__1(v, off, count):
    return part__(all__1(v), off, count)


# memory.sk:107
def append__3(v, items):
    grow__1(v, (n__ if (n__ := v.count + items.n) <= 4294967295 else over__()))
    copy__(part__(array__(v.items.a), v.count, items.n), items)
    v.count = (n__ if (n__ := v.count + items.n) <= 4294967295 else over__())


# style.sk:820
def construct__1(y, path, of):
    p = made__(construct__2, Parser__1(), path, of)
    count = (n__ if (n__ := at__8(p.tokens, (n__ if 0 <= (n__ := size__11(p.tokens) - 1) else over__())).v.line + 1) <= 4294967295 else over__())
    resize__2(y.ends, count)
    resize__2(y.begins, count)
    resize__3(y.full, count)
    first = 0
    for t in each__15(p.tokens):
        if (t.kind == 10):
            at__9(y.ends, first).v = t.line
            for line in range(first, (n__ if (n__ := t.line + 1) <= 4294967295 else over__())):
                at__10(y.full, line).v = True
                at__9(y.begins, line).v = first
            first = 0
        elif (((first == 0) and (t.kind != 8)) and (t.kind != 9)):
            first = t.line
    for comment in each__16(p.comments):
        at__10(y.full, comment.token.line).v = True
    t__40 = file__2(p)
    y.items.set__(t__40)
    swap__(y.comments, p.comments, 0)


class Styler__1(Thing__):
    __slots__ = ('comments', 'next_', 'items', 'rows', 'ends', 'begins', 'full',)
    things__ = {'comments': 0, 'items': 0, 'rows': 0, 'ends': 0, 'begins': 0, 'full': 0}

    def __init__(self, comments=None, next_=0, items=None, rows=None, ends=None, begins=None, full=None):
        self.comments = Vec__7() if comments is None else comments
        self.next_ = next_
        self.items = Vec__3() if items is None else items
        self.rows = Vec__8() if rows is None else rows
        self.ends = Vec__9() if ends is None else ends
        self.begins = Vec__9() if begins is None else begins
        self.full = Vec__10() if full is None else full

    def copy__(self):
        return Styler__1(self.comments.copy__(), self.next_, self.items.copy__(), self.rows.copy__(), self.ends.copy__(), self.begins.copy__(), self.full.copy__())

    def set__(self, x):
        self.comments.set__(x.comments)
        self.next_ = x.next_
        self.items.set__(x.items)
        self.rows.set__(x.rows)
        self.ends.set__(x.ends)
        self.begins.set__(x.begins)
        self.full.set__(x.full)


# style.sk:1234
def file__1(y):
    large = Box__(None)
    for i in range(size__12(y.items)):
        item = at__11(y.items, i).copy__()
        line = item.first.line
        group = groups__1(y, line, large, (not isEmpty__1(y, line)))
        while True:
            if (group.from_ < group.to):
                gives__41 = at__12(y.comments, group.from_).token.line
                break
            else:
                gives__41 = line
                break
            break
        at = gives__41
        was = large.v
        now = isLarge__1(item)
        if (before := was) is not None:
            gap__1(y, (2 if (before or now) else (1 if isEmpty__1(y, at) else 0)))
        large.v = now
        said__2(y, group.copy__())
        item__1(y, item)
    groups__1(y, 2147483647, large, False)
    return styled__2(y)


# style.sk:1694
def sameWords__1(path, a, b):
    mine__ = object()
    try:
        def make__42():
            try:
                for t in wordsOf__1(lex__1(path, a)):
                    yield t
            except Error__ as e__:
                raise Flown__(e__.error, mine__) from None
        one = made__(construct__3, Vec__4(), Iter__(make__42))
        def make__44():
            try:
                for t in wordsOf__1(lex__1(path, b)):
                    yield t
            except Error__ as e__:
                raise Flown__(e__.error, mine__) from None
        other = made__(construct__3, Vec__4(), Iter__(make__44))
        if (size__3(one) != size__3(other)):
            return False
        for i in range(size__3(one)):
            if (not same__2(at__6(one, i).v, at__6(other, i).v)):
                return False
        return True
    except Flown__ as e__:
        if e__.of is not mine__:
            raise

        raise Error__(e__.error) from None


# core.sk:13
def fatal__1(text):
    c__dprintf(2, b'%s\n', text)
    c__exit(1)


class Text__1(Thing__):
    __slots__ = ('bytes_',)
    things__ = {'bytes_': 0}

    def __init__(self, bytes_=None):
        self.bytes_ = Vec__1() if bytes_ is None else bytes_

    def copy__(self):
        return Text__1(self.bytes_.copy__())

    def set__(self, x):
        self.bytes_.set__(x.bytes_)


# memory.sk:53
def all__3(v):
    return part__(array__(v.items.a), 0, v.count)


# core.sk:84
def rest__2(s, off):
    return part__(s, off, (n__ if 0 <= (n__ := s.n - off) else over__()))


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
def append__4(b, n):
    digits = bytearray(16)
    count = c__snprintf(Item__(digits, 0), 16, b'%u', n)
    append__3(b, part__(array__(digits), 0, (n__ if 0 <= (n__ := count) <= 4294967295 else over__())))


# memory.sk:86
def pushBack__1(v, item):
    grow__1(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__46 := array__(v.items.a)).a[s__46.o + (n__ if (n__ := v.count) < s__46.n else outside__(n__, s__46.n))] = item
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# source.sk:191
def isWord__1(b):
    return (((((b >= 97) and (b <= 122)) or ((b >= 65) and (b <= 90))) or (b == 95)) or isDigit__1(b))


# source.sk:170
def isVowel__1(first, second):
    if (first == 105):
        return isDigit__1(second)
    return (has__1(bytesOf__(b'AEIO'), first) and isWord__1(second))


# text.sk:14
def split__1(s, by):
    at = 0
    while (at < s.n):
        item = upTo__1(rest__2(s, at), by)
        yield item
        at = (n__ if (n__ := at + (n__ if (n__ := item.n + 1) <= 4294967295 else over__())) <= 4294967295 else over__())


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


# types.sk:147
def named__1(kind, name):
    t = Type__1(kind=kind, name=name)
    return theOne__1(t)


# memory.sk:86
def pushBack__2(v, item):
    grow__2(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__47 := array__(v.items.a)).a[s__47.o + (n__ if (n__ := v.count) < s__47.n else outside__(n__, s__47.n))] = item
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# text.sk:48
def number__1(s):
    n = 0
    for b in each__17(s):
        if (((b < 48) or (b > 57)) or (n > 4294967295)):
            return None
        n = (n__ if (n__ := (n__ if (n__ := n * 10) <= 18446744073709551615 else over__()) + (n__ if 0 <= (n__ := b - 48) else over__())) <= 18446744073709551615 else over__())
    if ((not (s.n != 0)) or (n > 4294967295)):
        return None
    return (n__ if 0 <= (n__ := n) <= 4294967295 else over__())


# source.sk:178
def orElse__2(x, other):
    if (there_ := x) is not None:
        return there_
    return other


class Type__1(Thing__):
    __slots__ = ('kind', 'name', 'of', 'changes', 'throws_', 'count', 'id_', 'text',)
    things__ = {'of': 0}

    def __init__(self, kind=0, name=None, of=None, changes=False, throws_=False, count=0, id_=0, text=None):
        self.kind = kind
        self.name = name
        self.of = Vec__2() if of is None else of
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
    made.id_ = size__13(G__.formed)
    put__5(G__.formed, Form__1(made), made)
    return made


class Map__1(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__11() if entries is None else entries
        self.slots = Vec__9() if slots is None else slots

    def copy__(self):
        return Map__1(self.entries.copy__(), self.slots.copy__())

    def set__(self, x):
        self.entries.set__(x.entries)
        self.slots.set__(x.slots)


# map.sk:147
def put__1(m, key, value):
    if (at := find__1(m, key)) is not None:
        at.v = value
    else:
        add__2(m, Keyed__1(key, value, hash__1(key)))


# types.sk:113
def int__1(which):
    return at__13(G__.ints, which).v


# types.sk:115
def boolean__1():
    return basic__1(2)


# types.sk:114
def nothing__1():
    return basic__1(3)


# types.sk:112
def basic__1(kind):
    return at__13(G__.basics, kind).v


class NamesOfC__1(Thing__):
    __slots__ = ('of', 'twice',)
    things__ = {'of': 0, 'twice': 0}

    def __init__(self, of=None, twice=None):
        self.of = Vec__12() if of is None else of
        self.twice = Map__3() if twice is None else twice

    def copy__(self):
        return NamesOfC__1(self.of.copy__(), self.twice.copy__())

    def set__(self, x):
        self.of.set__(x.of)
        self.twice.set__(x.twice)


# memory.sk:93
def added__1(v):
    resize__4(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    return at__14(v, (n__ if 0 <= (n__ := v.count - 1) else over__()))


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


# main.sk:98
def parsed__1(o, path):
    all_ = readAll__1(path)
    if ((o.to is not None) and (not o.unstyled)):
        inStyle__1(text__1(path), all__1(all_))
    p = made__(construct__2, Parser__1(), text__1(path), all__1(all_))
    items = file__2(p)
    append__7(o.items, all__8(items))


# source.sk:209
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


# names.sk:246
def groupOf__1(name):
    i = 0
    for word in split__1(bytesOf__(G__.cGroups), 32):
        if same__1(word, name):
            return i
        i = (n__ if (n__ := i + 1) <= 4294967295 else over__())
    return None


# names.sk:256
def put__2(n, group, name, file, from_, count):
    e = Entry__1(of=file, from_=from_, count=count, read=None)
    of = at__14(n.of, group)
    if (was := get__2(of, name)) is not None:
        if ((not same__1(said__3(was), said__3(e))) and (group != 7)):
            put__3(n.twice, text__2(name), True)
    put__6(of, text__2(name), e)


class Program__1(Thing__):
    __slots__ = ('gc', 'names', 'records', 'aliases', 'globals_', 'functions', 'news', 'fielded', 'shorts', 'owners', 'ending', 'zeros', 'calls', 'reached', 'makes', 'keeps', 'known', 'behind', 'within', 'heap', 'values', 'refs', 'closures', 'all_', 'late', 'count',)
    things__ = {'records': 0, 'aliases': 0, 'globals_': 0, 'functions': 0, 'news': 0, 'fielded': 0, 'shorts': 0, 'owners': 0, 'ending': 0, 'zeros': 0, 'calls': 0, 'reached': 0, 'makes': 0, 'keeps': 0, 'known': 0, 'behind': 0, 'within': 0, 'heap': 0, 'values': 0, 'refs': 0, 'closures': 0, 'all_': 0, 'late': 0}

    def __init__(self, gc=False, names=None, records=None, aliases=None, globals_=None, functions=None, news=None, fielded=None, shorts=None, owners=None, ending=None, zeros=None, calls=None, reached=None, makes=None, keeps=None, known=None, behind=None, within=None, heap=None, values=None, refs=None, closures=None, all_=None, late=None, count=0):
        self.gc = gc
        self.names = names
        self.records = Map__4() if records is None else records
        self.aliases = Map__5() if aliases is None else aliases
        self.globals_ = Map__6() if globals_ is None else globals_
        self.functions = Map__7() if functions is None else functions
        self.news = Map__3() if news is None else news
        self.fielded = Map__8() if fielded is None else fielded
        self.shorts = Map__9() if shorts is None else shorts
        self.owners = Map__9() if owners is None else owners
        self.ending = Map__9() if ending is None else ending
        self.zeros = Map__10() if zeros is None else zeros
        self.calls = Map__9() if calls is None else calls
        self.reached = Map__9() if reached is None else reached
        self.makes = Map__11() if makes is None else makes
        self.keeps = Map__12() if keeps is None else keeps
        self.known = Map__9() if known is None else known
        self.behind = Map__9() if behind is None else behind
        self.within = Vec__2() if within is None else within
        self.heap = Map__13() if heap is None else heap
        self.values = Map__13() if values is None else values
        self.refs = Map__13() if refs is None else refs
        self.closures = Map__13() if closures is None else closures
        self.all_ = Vec__13() if all_ is None else all_
        self.late = Vec__14() if late is None else late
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


# memory.sk:117
def each__2(v):
    for i in range(size__12(v)):
        yield at__15(v, i).copy__()


# tree.sk:982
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


# program.sk:508
def isNamed__1(at):
    if is__2(at.text, b'_'):
        raise Error__(error__2(at, b'_ is a local or a parameter nobody reads: it names nothing here'))


# tree.sk:990
def asStruct__1(u):
    return as__(u.is_, Struct__1)


class Struct__1(Thing__):
    __slots__ = ('types', 'fields', 'foreign',)
    things__ = {'types': 0, 'fields': 0}

    def __init__(self, types=None, fields=None, foreign=False):
        self.types = Vec__4() if types is None else types
        self.fields = Vec__15() if fields is None else fields
        self.foreign = foreign

    def copy__(self):
        return Struct__1(self.types.copy__(), self.fields.copy__(), self.foreign)

    def set__(self, x):
        self.types.set__(x.types)
        self.fields.set__(x.fields)
        self.foreign = x.foreign


# memory.sk:52
def size__2(v):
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


# memory.sk:114
def at__1(v, i):
    return (s__48 := all__9(v)).a[s__48.o + (n__ if (n__ := i) < s__48.n else outside__(n__, s__48.n))]


# tree.sk:998
def asEnum__1(u):
    return as__(u.is_, Enum__1)


# program.sk:643
def enumerated__1(p, of):
    after = num__2(0)
    for i in range(size__14(of.members)):
        member = at__16(of.members, i)
        free__1(p, member.name)
        if (value := copy__1(member.value)) is not None:
            got = value__1(nobody__1(p), value)
            while True:
                if (n := copy__2(got.known)) is not None:
                    if isNumeric__1(got.t):
                        gives__49 = n.copy__()
                        break
                raise Error__(error__2(value.at, b'a member of an enum is a number the compiler knows'))
                break
            after.set__(gives__49)
        g = Global___1(name=member.name.text, at=member.name, fixed=True, t=basic__1(13), value=constant__1(after.copy__(), basic__1(13), member.name))
        put__7(p.globals_, g.name, g)
        after.set__(orElse__3(plus__1(after.copy__(), num__2(1)), num__2(0)))


# program.sk:551
def named__2(p, item):
    at = item.at
    free__1(p, at)
    if (of := asStruct__1(item)) is not None:
        if of.foreign:
            isMade__1(p, at, of)
        record = Record__1(name=at.text, at=at, foreign=of.foreign)
        append__8(record.types, all__6(of.types))
        for i in range(size__2(of.fields)):
            field = at__1(of.fields, i)
            pushBack__6(record.fields, Column__1(field.name, field.of.copy__(), None))
        put__8(p.records, at.text, record)
    if (of := asAlias__1(item)) is not None:
        types = Vec__4()
        append__8(types, all__6(of.types))
        put__9(p.aliases, at.text, Aliased__1(name=at.text, at=at, types=taken__(types, Vec__4(), 0), of=of.of.copy__(), open_=False))
    if (of := asGlobal__1(item)) is not None:
        g = Global___1(name=at.text, at=at, fixed=of.constant, said=copy__3(of.of), given=copy__1(of.value))
        put__7(p.globals_, at.text, g)


# program.sk:613
def newIn__1(p, item):
    def make__50(s, e):
        if (of := e) is not None:
            if (new_ := asNew__1(of)) is not None:
                newOf__1(p, new_.of)
        return 0
    look = make__50
    if (f := asFunction__1(item)) is not None:
        if (body := f.body) is not None:
            walk__1(body, look)
    if (g := asGlobal__1(item)) is not None:
        if (value := copy__1(g.value)) is not None:
            walk__2(value, look)


# program.sk:783
def function__1(p, at, of):
    name = at.text
    if (isThere__1(p, name) or isOfLanguage__1(name)):
        raise Error__(error__3(at, b'% is there already', name))
    head = of.head
    letters = asLetters__1(of.types)
    auto = Vec__4()
    append__8(auto, all__6(of.types))
    f = Fn__1(name=name, at=at, of=of, result=nothing__1(), throws_=head.throws_, foreign=of.foreign)
    for param in each__18(head.params):
        pushBack__7(f.names, param.name)
        if (shape := copy__3(param.of)) is not None:
            pushBack__2(f.params, typeOf__2(p, shape, letters, auto))
    if (shape := copy__3(head.result)) is not None:
        while True:
            if (named_ := asNamed__1(shape)) is not None:
                if is__2(named_.name, b'never'):
                    gives__52 = basic__1(18)
                    break
            gives__52 = typeOf__2(p, shape, letters, auto)
            break
            break
        f.result = gives__52
    append__8(f.letters, all__6(auto))
    while True:
        if (body := of.body) is not None:
            gives__53 = yielding__1(body)
            break
        else:
            gives__53 = None
            break
        break
    gives = gives__53
    f.yields = (gives is not None)
    if f.foreign:
        isMade__2(p, f)
    if (yields := gives) is not None:
        if ((f.result is nothing__1()) or (f.result is basic__1(18))):
            raise Error__(error__4(yields, b'% says what it yields: fn %(...) -> T', array__([name, name])))
        if ((of.said.exported is not None) or is__2(name, b'destroy')):
            raise Error__(error__3(yields, b'% is called, and is in no for: it yields nothing', name))
    if is__2(name, b'construct'):
        while True:
            if (size__15(f.params) != 0):
                if (at__13(f.params, 0).v.kind == 6):
                    to_ = at__13(f.params, 0).v
                    gives__54 = (((to_.changes and (to__1(to_).kind == 5)) and (f.result is nothing__1())) and (gives is None))
                    break
            gives__54 = False
            break
            break
        right = gives__54
        if (not right):
            raise Error__(error__1(at, array__([b'construct makes what is behind its first parameter: fn ', b'construct(x: *mut T, ...), and gives nothing'])))
    for each in each__19(f.names):
        if (param := each) is not None:
            if shadows__1(p, param):
                raise Error__(error__3(param, b"% is a global's name", param.text))
    all_ = orElse__4(get__3(p.functions, name), Fns__1())
    for other in each__6(all_.of):
        if (takesAll__1(p, f, other) and takesAll__1(p, other, f)):
            raise Error__(error__4(at, b'% is there already, at %:%', array__([said__4(f), other.at.path, said__1(num__1(other.at.line))])))
    pushBack__8(all_.of, f)
    put__10(p.functions, name, all_)


# program.sk:920
def apart__1(p):
    for name, record in each__7(p.records):
        for i in range(size__4(record.fields)):
            part = at__2(record.fields, i).name
            fns = orElse__4(get__3(p.functions, part.text), Fns__1())
            for f in each__6(fns.of):
                if (size__15(f.params) != 0):
                    to_ = behind__1(at__13(f.params, 0).v)
                    if ((to_.kind == 5) and same__2(to_.name, name)):
                        raise Error__(error__4(f.at, b'% is a field of %: x.% would be two things', array__([part.text, name, part.text])))


# map.sk:154
def each__3(m):
    for i in range(size__16(m)):
        yield (at__17(m.entries, i).key, at__17(m.entries, i).value)


class Aliased__1(Thing__):
    __slots__ = ('name', 'at', 'types', 'of', 'open_',)
    things__ = {'types': 0, 'of': 0}

    def __init__(self, name=None, at=None, types=None, of=None, open_=False):
        self.name = name
        self.at = at
        self.types = Vec__4() if types is None else types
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


# program.sk:671
def asLetters__1(types):
    l = Letters__1()
    for name in each__11(types):
        put__11(l, name, named__1(12, name))
    return l


class Letters__1(Thing__):
    __slots__ = ('names', 'types',)
    things__ = {'names': 0, 'types': 0}

    def __init__(self, names=None, types=None):
        self.names = Vec__4() if names is None else names
        self.types = Vec__16() if types is None else types

    def copy__(self):
        return Letters__1(self.names.copy__(), self.types.copy__())

    def set__(self, x):
        self.names.set__(x.names)
        self.types.set__(x.types)


# memory.sk:54
def all__4(v):
    return part__(array__(v.items.a), 0, v.count)


# program.sk:1160
def aliased__1(p, of, args, at):
    l = Letters__1()
    for i in range(args.n):
        put__11(l, at__6(of.types, i).v, args.a[args.o + (n__ if (n__ := i) < args.n else outside__(n__, args.n))])
    if of.open_:
        raise Error__(error__3(at, b'% is of itself', of.name))
    of.open_ = True
    t = typeOf__3(p, of.of, l)
    of.open_ = False
    return t


# map.sk:154
def each__4(m):
    for i in range(size__17(m)):
        yield (at__18(m.entries, i).key, at__18(m.entries, i).value)


# program.sk:1655
def knownGlobal__1(p, g):
    if (t := g.t) is not None:
        if ((g.value is not None) or (not (g.given is not None))):
            return t
    if g.open_:
        raise Error__(error__3(g.at, b'% is given a value that is of itself', g.name))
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
            raise Error__(error__2(value.at, b"a global's value is one the compiler knows"))
    elif g.fixed:
        raise Error__(error__2(g.at, b'a const is given its value'))
    t = orElse__5(g.t, nothing__1())
    if (((t.kind == 14) or (t.kind == 15)) or (t.kind == 16)):
        raise Error__(error__4(g.at, b'% is given its type: %: T = ...', array__([g.name, g.name])))
    if ((isShort__1(p, t) and (t.kind != 4)) and (not g.fixed)):
        raise Error__(error__3(g.at, b'a global keeps no pointer: %', why__1(p, t)))
    if (not (g.given is not None)):
        zeroed__1(p, t, g.at, filled__3(b'% is given no value', all__2(g.name)))
    sound__1(p, t, g.at)
    g.open_ = False
    return t


# map.sk:154
def each__5(m):
    for i in range(size__18(m)):
        yield (at__19(m.entries, i).key, at__19(m.entries, i).value)


class Fns__1(Thing__):
    __slots__ = ('of',)
    things__ = {'of': 0}

    def __init__(self, of=None):
        self.of = Vec__17() if of is None else of

    def copy__(self):
        return Fns__1(self.of.copy__())

    def set__(self, x):
        self.of.set__(x.of)


# memory.sk:117
def each__6(v):
    for i in range(size__19(v)):
        yield at__20(v, i).v


class Fn__1(Thing__):
    __slots__ = ('name', 'at', 'names', 'of', 'letters', 'params', 'result', 'throws_', 'yields', 'fields', 'foreign', 'instances',)
    things__ = {'names': 0, 'letters': 0, 'params': 0, 'instances': 0}

    def __init__(self, name=None, at=None, names=None, of=None, letters=None, params=None, result=None, throws_=False, yields=False, fields=False, foreign=False, instances=None):
        self.name = name
        self.at = at
        self.names = Vec__18() if names is None else names
        self.of = of
        self.letters = Vec__4() if letters is None else letters
        self.params = Vec__2() if params is None else params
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


# map.sk:22
def is__2(t, of):
    return is__1(all__2(t), of)


# source.sk:94
def error__1(at, what):
    return error__5(at, what, text__1(b''))


# memory.sk:52
def size__3(v):
    return v.count


# program.sk:937
def instance__1(p, f, letters, at):
    own = Letters__1()
    for name in each__11(f.letters):
        put__11(own, name, get__4(letters, name))
    for x in each__8(f.instances):
        if isSame__1(x.letters, own):
            return x
    p.count = (n__ if (n__ := p.count + 1) <= 4294967295 else over__())
    made = Instance__1(fn_=f, letters=own, result=replaced__1(f.result, own), at=at, id_=p.count)
    for t in each__9(f.params):
        pushBack__2(made.params, replaced__1(t, own))
    pushBack__9(f.instances, made)
    if (not f.foreign):
        pushBack__9(p.all_, made)
    return made


# map.sk:154
def each__7(m):
    for i in range(size__20(m)):
        yield (at__21(m.entries, i).key, at__21(m.entries, i).value)


class Record__1(Thing__):
    __slots__ = ('name', 'at', 'types', 'fields', 'foreign', 'layout',)
    things__ = {'types': 0, 'fields': 0}

    def __init__(self, name=None, at=None, types=None, fields=None, foreign=False, layout=None):
        self.name = name
        self.at = at
        self.types = Vec__4() if types is None else types
        self.fields = Vec__19() if fields is None else fields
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


# memory.sk:52
def size__4(v):
    return v.count


# memory.sk:114
def at__2(v, i):
    return (s__55 := all__10(v)).a[s__55.o + (n__ if (n__ := i) < s__55.n else outside__(n__, s__55.n))]


# program.sk:997
def typeOf__1(p, field, letters):
    if (t := field.of) is not None:
        return t
    got__56 = copy__3(field.said)
    if got__56 is None:
        fatal__1(b'shiton: a field of no type')
    shape = got__56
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


# program.sk:1506
def sound__1(p, t, at):
    sound__2(p, t, at, False)


# program.sk:415
def checkAll__1(p):
    i = 0
    while (i < size__7(p.all_)):
        instance = at__5(p.all_, i).v
        try:
            got__57 = run__1(p, instance)
        except Error__ as e__58:
            raise Error__(blamed__1(instance))
        i = (n__ if (n__ := i + 1) <= 4294967295 else over__())
    lately__1(p)
    for t, at in each__20(p.values):
        if has__2(p.heap, t):
            raise Error__(error__6(at, array__([b'a % is made by new, and a ref may be of it: there is no ', b'value of it, only a *%']), array__([said__5(t), said__5(t)])))
    for t, at in each__20(p.refs):
        if (not has__2(p.heap, t)):
            raise Error__(error__3(at, b'a ref is of what new makes, and nothing makes a % so', said__5(t)))


# python.sk:103
def pyFrame__1(around, throws_, mine):
    return PyFrame__1(around=around, throws_=throws_, mine=mine)


class Py__1(Thing__):
    __slots__ = ('p', 'words', 'cs', 'counts', 'classes', 'copiers', 'enders', 'todo', 'globals_', 'lines', 'deep', 'count', 'frame', 'fresh', 'at',)
    things__ = {'words': 0, 'cs': 0, 'counts': 0, 'classes': 0, 'copiers': 0, 'enders': 0, 'todo': 0, 'globals_': 0, 'lines': 0, 'fresh': 0}

    def __init__(self, p=None, words=None, cs=None, counts=None, classes=None, copiers=None, enders=None, todo=None, globals_=None, lines=None, deep=0, count=0, frame=None, fresh=None, at=None):
        self.p = p
        self.words = Map__3() if words is None else words
        self.cs = Map__3() if cs is None else cs
        self.counts = Map__14() if counts is None else counts
        self.classes = Map__15() if classes is None else classes
        self.copiers = Map__15() if copiers is None else copiers
        self.enders = Map__15() if enders is None else enders
        self.todo = Vec__20() if todo is None else todo
        self.globals_ = Vec__4() if globals_ is None else globals_
        self.lines = Vec__4() if lines is None else lines
        self.deep = deep
        self.count = count
        self.frame = frame
        self.fresh = Vec__21() if fresh is None else fresh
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


# core.sk:80
def all__5(s):
    return s


# go.sk:1690
def words__2(of, all_):
    for line in each__1(all_):
        for word in split__1(bytesOf__(line), 32):
            put__3(of, text__2(word), True)


# text.sk:29
def after__1(s, start):
    if (not begins__1(s, start)):
        return None
    return rest__2(s, c__strlen(start))


# map.sk:147
def put__3(m, key, value):
    if (at := find__2(m, key)) is not None:
        at.v = value
    else:
        add__3(m, Keyed__6(key, value, hash__1(key)))


# source.sk:105
def filled__1(what, of):
    return filled__2(array__([what]), of)


# python.sk:1756
def part__2(b, lines):
    if (not (lines.n != 0)):
        return
    append__2(b, b'\n\n')
    for line in each__14(lines):
        append__6(b, line)
        append__2(b, b'\n')


# go.sk:1696
def wayIn__1(p, name):
    for unread__59, fns in each__5(p.functions):
        for f in each__6(fns.of):
            if (of := f.of) is not None:
                if (by := of.said.exported) is not None:
                    if is__2(by, b'main'):
                        if (size__7(f.instances) != 0):
                            return at__5(f.instances, 0).v
    raise Error__(noWayIn__1(name))


# python.sk:1297
def function__2(y, of):
    if (name := of.called) is not None:
        return name
    name = once__1(y, of.fn_.name)
    of.called = name
    pushBack__10(y.todo, PyTodo__1(name, None, None, None, of))
    return name


# memory.sk:52
def size__5(v):
    return v.count


# memory.sk:114
def at__3(v, i):
    return (s__60 := all__11(v)).a[s__60.o + (n__ if (n__ := i) < s__60.n else outside__(n__, s__60.n))]


# memory.sk:150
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


# python.sk:1307
def body__1(y, of, name):
    f = of.fn_
    y.at = f.at
    y.deep = 1
    y.frame = pyFrame__1(None, True, text__1(b'mine__'))
    box__1(all__12(of.body))
    vars_ = Vec__22()
    for i in range(size__15(of.params)):
        pushBack__11(vars_, given__2(of, i))
    heads_ = heads__1(y, all__13(vars_))
    steps__1(y, all__12(of.body))
    framed__1(y)
    lines = Vec__4()
    swap__(lines, y.lines, 0)
    y.deep = 0
    say__3(y, b'# %:%', array__([fileOf__1(f.at.path), said__1(num__1(f.at.line))]))
    say__3(y, b'def %(%):', array__([name, heads_]))
    append__8(y.lines, all__6(lines))


# python.sk:1858
def classOf__1(y, t, name):
    fields = fieldsOf__1(y.p, t)
    count = size__3(fields.names)
    names = Vec__4()
    zeros = Vec__4()
    params = Vec__4()
    slots = Vec__4()
    things = Vec__4()
    for i in range(count):
        of = at__22(fields.types, i).v
        field = own__2(y, at__23(fields.names, i).v)
        zero_ = zero__1(y, of)
        pushBack__3(names, field)
        pushBack__3(zeros, zero_)
        pushBack__3(slots, filled__1(b"'%'", array__([field])))
        none = (text__1(b'None') if hasThings__1(of) else zero_)
        pushBack__3(params, filled__1(b'%=%', array__([field, none])))
        if isThing__1(of):
            pushBack__3(things, filled__1(b"'%': %", array__([field, said__1(num__1(depth__1(of)))])))
    y.deep = 0
    say__4(y, b'class %(Thing__):', name)
    say__4(y, b'    __slots__ = (%,)', listed__1(all__6(slots)))
    say__4(y, b'    things__ = {%}', listed__1(all__6(things)))
    say__5(y, b'')
    say__4(y, b'    def __init__(self, %):', listed__1(all__6(params)))
    for i in range(count):
        field = at__6(names, i).v
        value = field
        if (hasThings__1(at__22(fields.types, i).v) and (not is__2(at__6(zeros, i).v, b'None'))):
            value = filled__1(b'% if % is None else %', array__([at__6(zeros, i).v, field, field]))
        say__3(y, b'        self.% = %', array__([field, value]))
    copies = Vec__4()
    for i in range(count):
        of = filled__1(b'self.%', array__([at__6(names, i).v]))
        pushBack__3(copies, another__1(y, at__22(fields.types, i).v, of))
    say__5(y, b'')
    say__5(y, b'    def copy__(self):')
    say__3(y, b'        return %(%)', array__([name, listed__1(all__6(copies))]))
    say__5(y, b'')
    say__5(y, b'    def set__(self, x):')
    for i in range(count):
        of = at__22(fields.types, i).v
        field = at__6(names, i).v
        if (not isThing__1(of)):
            say__3(y, b'        self.% = x.%', array__([field, field]))
        elif (of.kind == 5):
            say__3(y, b'        self.%.set__(x.%)', array__([field, field]))
        else:
            say__3(y, b'        put__(self.%, x.%, %)', array__([field, field, said__1(num__1(depth__1(of)))]))


# python.sk:1834
def copyOf__1(y, t, name):
    while True:
        if (t.kind == 9):
            gives__61 = filled__1(b'[% for y in x]', array__([another__1(y, to__1(t), text__1(b'y'))]))
            break
        elif (t.kind == 10):
            all_ = Vec__4()
            for i in range(size__15(t.of)):
                pushBack__3(all_, another__1(y, at__22(t.of, i).v, filled__1(b'x[%]', array__([said__1(num__1(i))]))))
            gives__61 = filled__1(b'(%)', array__([listed__1(all__6(all_))]))
            break
        else:
            form = (b'None if x is None else (%,)' if isDouble__1(t) else b'None if x is None else %')
            gives__61 = filled__1(form, array__([another__1(y, to__1(t), whatIs__1(t, text__1(b'x')))]))
            break
        break
    of = gives__61
    y.deep = 0
    say__4(y, b'def %(x):', name)
    say__4(y, b'    return %', of)


# python.sk:1807
def endOf__1(y, t, name):
    y.deep = 0
    say__4(y, b'def %(x):', name)
    y.deep = 1
    if (t.kind == 7):
        say__5(y, b'if x is not None:')
        say__4(y, b'    %', ended__1(y, to__1(t), whatIs__1(t, text__1(b'x'))))
    elif (t.kind == 9):
        for i in range(t.count):
            say__6(y, ended__1(y, to__1(t), filled__1(b'x[%]', array__([said__1(num__1(i))]))))
    elif (t.kind == 10):
        for i in range(size__15(t.of)):
            if ends__2(y.p, at__22(t.of, i).v):
                say__6(y, ended__1(y, at__22(t.of, i).v, filled__1(b'x[%]', array__([said__1(num__1(i))]))))
    else:
        if (f := destroyOf__1(y.p, t)) is not None:
            for x in each__8(f.instances):
                if (to__1(at__13(x.params, 0).v) is t):
                    say__4(y, b'%(x)', function__2(y, x))
        fields = fieldsOf__1(y.p, t)
        for i in range(size__3(fields.names)):
            if ends__2(y.p, at__22(fields.types, i).v):
                of = filled__1(b'x.%', array__([own__2(y, at__23(fields.names, i).v)]))
                say__6(y, ended__1(y, at__22(fields.types, i).v, of))


# memory.sk:54
def all__6(v):
    return part__(array__(v.items.a), 0, v.count)


# cpp.sk:98
def cppFrame__1(kind, result, throws_):
    return CppFrame__1(kind=kind, out=text__1(b''), put=text__1(b'put__'), mine=text__1(b'mine__'), result=result, throws_=throws_)


class Cpp__1(Thing__):
    __slots__ = ('p', 'name', 'words', 'structs', 'order', 'behind', 'cs', 'used', 'had', 'embedded', 'taken', 'lines', 'deep', 'count', 'still', 'frame', 'now',)
    things__ = {'words': 0, 'structs': 0, 'order': 0, 'behind': 0, 'cs': 0, 'used': 0, 'had': 0, 'embedded': 0, 'taken': 0, 'lines': 0}

    def __init__(self, p=None, name=None, words=None, structs=None, order=None, behind=None, cs=None, used=None, had=None, embedded=None, taken=None, lines=None, deep=0, count=0, still=False, frame=None, now=None):
        self.p = p
        self.name = name
        self.words = Map__3() if words is None else words
        self.structs = Map__9() if structs is None else structs
        self.order = Vec__2() if order is None else order
        self.behind = Vec__2() if behind is None else behind
        self.cs = Map__16() if cs is None else cs
        self.used = Vec__13() if used is None else used
        self.had = Vec__23() if had is None else had
        self.embedded = Vec__4() if embedded is None else embedded
        self.taken = Map__3() if taken is None else taken
        self.lines = Vec__4() if lines is None else lines
        self.deep = deep
        self.count = count
        self.still = still
        self.frame = frame
        self.now = now

    def copy__(self):
        return Cpp__1(self.p, self.name, self.words.copy__(), self.structs.copy__(), self.order.copy__(), self.behind.copy__(), self.cs.copy__(), self.used.copy__(), self.had.copy__(), self.embedded.copy__(), self.taken.copy__(), self.lines.copy__(), self.deep, self.count, self.still, self.frame, self.now)

    def set__(self, x):
        self.p = x.p
        self.name = x.name
        self.words.set__(x.words)
        self.structs.set__(x.structs)
        self.order.set__(x.order)
        self.behind.set__(x.behind)
        self.cs.set__(x.cs)
        self.used.set__(x.used)
        self.had.set__(x.had)
        self.embedded.set__(x.embedded)
        self.taken.set__(x.taken)
        self.lines.set__(x.lines)
        self.deep = x.deep
        self.count = x.count
        self.still = x.still
        self.frame = x.frame
        self.now = x.now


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


# cpp.sk:1769
def exported__1(p):
    for unread__62, fns in each__5(p.functions):
        for f in each__6(fns.of):
            if (of := f.of) is not None:
                if (by := of.said.exported) is not None:
                    yield (by, f)


# memory.sk:117
def each__8(v):
    for i in range(size__7(v)):
        yield at__24(v, i).v


# cpp.sk:1226
def function__3(w, of):
    f = of.fn_
    if (now := w.now) is not None:
        pushBack__9(now.calls, of)
    if f.foreign:
        got__63 = f.of
        if got__63 is None:
            fatal__1(b"shiton: a function of C++'s nobody wrote")
        item = got__63
        types_ = Vec__4()
        for name in each__11(item.types):
            got__64 = get__4(of.letters, name)
            if got__64 is None:
                fatal__1(b'shiton: a letter of no type')
            t = got__64
            pushBack__3(types_, typed__1(w, t))
        form = (b'sk::%<%>' if (size__3(types_) != 0) else b'sk::%%')
        return filled__1(form, array__([own__1(w, f.name), listed__1(all__6(types_))]))
    if (not (of.called is not None)):
        of.called = nameOf__1(w, of)
        pushBack__9(w.used, of)
    got__65 = of.called
    if got__65 is None:
        fatal__1(b'shiton: a function of no name')
    name = got__65
    return filled__1(b'sk::%::%', array__([w.name, name]))


# cpp.sk:2089
def way__1(w, by, of):
    f = of.fn_
    args = slice___1(basic__1(4), False)
    if ((((size__15(of.params) != 1) or (at__13(of.params, 0).v is not args)) or (of.result is not int__1(2))) or f.throws_):
        raise Error__(error__2(f.at, b'@export_c is of a main(args: []cstr) -> i32'))
    return filled__2(array__([b'%int %(int argc, char** argv) {\n', b'    return %({argv, sk::u32(argc)});\n}']), array__([text__1((b'' if is__2(by, b'main') else b'extern "C" ')), by, function__3(w, of)]))


# memory.sk:86
def pushBack__3(v, item):
    grow__3(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__66 := array__(v.items.a)).a[s__66.o + (n__ if (n__ := v.count) < s__66.n else outside__(n__, s__66.n))] = item
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# go.sk:1704
def noWayIn__1(name):
    at_ = Token__1(text=name, path=name, line=1, column=1)
    return error__2(at_, b'no way in: a program has an @export_c(main) before its main')


class Vec__5(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__5(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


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


# memory.sk:52
def size__6(v):
    return v.count


# memory.sk:52
def size__7(v):
    return v.count


# memory.sk:52
def size__8(v):
    return v.count


# memory.sk:52
def size__9(v):
    return v.count


# memory.sk:114
def at__4(v, i):
    return item__(all__14(v), i)


# cpp.sk:161
def typed__1(w, t):
    kind = t.kind
    if ((((kind == 0) or (kind == 3)) or (kind == 2)) or (kind == 4)):
        return said__5(t)
    if (kind == 18):
        return text__1(b'void')
    if (kind == 1):
        return text__1((b'float' if is__2(t.name, b'f32') else b'double'))
    if (kind == 6):
        to_ = to__1(t)
        if (layout__1(w.p, to_) is not None):
            put__4(w.behind, to_)
            return filled__1((b'%*' if t.changes else b'const %*'), array__([word__1(w, to_)]))
        if isBefore__1(to_):
            return filled__1((b'%*' if t.changes else b'% const*'), array__([typed__1(w, to_)]))
        return filled__1((b'%*' if t.changes else b'const %*'), array__([typed__1(w, to_)]))
    if (kind == 7):
        form = (b'%' if isNullable__1(to__1(t)) else b'Maybe<%>')
        return filled__1(form, array__([typed__1(w, to__1(t))]))
    if (kind == 8):
        while True:
            if t.changes:
                gives__67 = b'Slice<%>'
                break
            elif isBefore__1(to__1(t)):
                gives__67 = b'Slice<% const>'
                break
            else:
                gives__67 = b'Slice<const %>'
                break
            break
        form = gives__67
        return filled__1(form, array__([typed__1(w, to__1(t))]))
    if (kind == 9):
        return filled__1(b'Array<%, %>', array__([typed__1(w, to__1(t)), said__1(num__1(t.count))]))
    if (kind == 11):
        all_ = Vec__4()
        pushBack__3(all_, resultOf__1(w, to__1(t), t.throws_))
        for x in each__21(takes__1(t)):
            pushBack__3(all_, typed__1(w, x))
        while True:
            if (t.count != 0):
                gives__68 = b'Variadic<%>'
                break
            elif closes__1(w.p, t):
                gives__68 = b'Fn<%>'
                break
            else:
                gives__68 = b'Bare<%>'
                break
            break
        how = gives__68
        return filled__1(how, array__([listed__1(all__6(all_))]))
    needs__1(w, t)
    if (not isForeign__1(w, t)):
        return word__1(w, t)
    name = (text__1(b'Items') if is__2(t.name, b'Array') else t.name)
    if (not (size__15(t.of) != 0)):
        return name
    of = Vec__4()
    for x in each__9(t.of):
        pushBack__3(of, typed__1(w, x))
    return filled__1(b'%<%>', array__([name, listed__1(all__6(of))]))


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


# cpp.sk:395
def cpp__1(w, v):
    return cppOf__1(w, v.is_, v)


class CppGlobal__1(Thing__):
    __slots__ = ('of', 't', 'value',)
    things__ = {}

    def __init__(self, of=None, t=None, value=None):
        self.of = of
        self.t = t
        self.value = value

    def copy__(self):
        return CppGlobal__1(self.of, self.t, self.value)

    def set__(self, x):
        self.of = x.of
        self.t = x.t
        self.value = x.value


# memory.sk:86
def pushBack__4(v, item):
    grow__4(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__69 = item.copy__()
    (s__70 := array__(v.items.a)).a[s__70.o + (n__ if (n__ := v.count) < s__70.n else outside__(n__, s__70.n))].set__(t__69)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# memory.sk:114
def at__5(v, i):
    return item__(all__15(v), i)


# cpp.sk:2072
def bodyOf__1(w, of):
    f = of.fn_
    made = CppBody__1(of=of)
    w.now = of
    clear__1(w.lines)
    result = (nothing__1() if f.yields else of.result)
    w.frame = cppFrame__1(0, result, f.throws_)
    at__25(w, f.at)
    steps__2(w, all__12(of.body))
    framed__2(w, 1)
    swap__(made.lines, w.lines, 0)
    return made


# memory.sk:86
def pushBack__5(v, item):
    grow__5(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__71 := array__(v.items.a)).a[s__71.o + (n__ if (n__ := v.count) < s__71.n else outside__(n__, s__71.n))] = item
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# cpp.sk:2032
def destroys__1(w):
    for i in range(size__15(w.order)):
        t = at__13(w.order, i).v
        if (((t.kind == 5) and (not isForeign__1(w, t))) and isOwner__1(w.p, t)):
            if (x := destroyer__1(w.p, t)) is not None:
                function__3(w, x)


# cpp.sk:1279
def head__1(w, of):
    f = of.fn_
    params = Vec__4()
    functional = False
    for i in range(size__15(of.params)):
        t = at__13(of.params, i).v
        while True:
            if (not (size__21(f.names) != 0)):
                gives__72 = at__26(of.vars_, i).v.name
                break
            elif (at := at__27(f.names, i).v) is not None:
                gives__72 = at.text
                break
            else:
                gives__72 = text__1(b'_')
                break
            break
        name = gives__72
        said_ = typed__1(w, t)
        if (not is__2(name, b'_')):
            said_ = filled__1(b'% %', array__([said_, own__1(w, name)]))
        pushBack__3(params, said_)
        functional = (functional or isFunctional__1(w.p, t))
    if f.yields:
        pushBack__3(params, filled__1(b'Fn<bool, %> put__', array__([typed__1(w, of.result)])))
    never = (of.result.kind == 18)
    cold = never
    inline = False
    if (item := f.of) is not None:
        cold = (cold or item.said.cold)
        inline = item.said.inline
    if (f.yields or ((not of.pointed) and functional)):
        inline = (inline or (not isAgain__1(of)))
    while True:
        if cold:
            gives__73 = b'[[gnu::cold, gnu::noinline]] '
            break
        else:
            gives__73 = (b'[[gnu::always_inline]] inline ' if inline else b'')
            break
        break
    how = gives__73
    result = resultOf__1(w, (nothing__1() if f.yields else of.result), f.throws_)
    got__74 = of.called
    if got__74 is None:
        fatal__1(b'shiton: a function of no name')
    name = got__74
    return filled__1(b'%%static % %(%)', array__([text__1((b'[[noreturn]] ' if never else b'')), text__1(how), result, name, listed__1(all__6(params))]))


# cpp.sk:2041
def enders__1(w, lines):
    bodies = Vec__4()
    for i in range(size__15(w.order)):
        t = at__13(w.order, i).v
        if ((not isForeign__1(w, t)) and isOwner__1(w.p, t)):
            head_ = filled__1(b'[[maybe_unused]] static void end_(%* x)', array__([typed__1(w, t)]))
            calls = Vec__4()
            if (x := destroyer__1(w.p, t)) is not None:
                pushBack__3(calls, filled__1(b'%(x);', array__([function__3(w, x)])))
            parts_ = parts__1(w, t)
            for j in range(size__3(parts_.names)):
                if isOwner__1(w.p, at__22(parts_.types, j).v):
                    pushBack__3(calls, filled__1(b'end_(&x->%);', array__([at__23(parts_.names, j).v])))
            pushBack__3(lines, filled__1(b'%;', array__([head_])))
            pushBack__3(bodies, filled__1(b'% { % }', array__([head_, joined__1(all__6(calls), b' ')])))
    append__8(lines, all__6(bodies))


# cpp.sk:1898
def line__1(b, of):
    append__6(b, of)
    append__2(b, b'\n')


# memory.sk:54
def all__7(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:107
def append__5(v, items):
    grow__2(v, (n__ if (n__ := v.count + items.n) <= 4294967295 else over__()))
    copy__(part__(array__(v.items.a), v.count, items.n), items)
    v.count = (n__ if (n__ := v.count + items.n) <= 4294967295 else over__())


# memory.sk:117
def each__9(v):
    for i in range(size__15(v)):
        yield at__22(v, i).v


# cpp.sk:247
def put__4(all_, t):
    for x in each__9(all_):
        if (x is t):
            return
    pushBack__2(all_, t)


# cpp.sk:254
def isForeign__1(w, t):
    return ((t.kind == 5) and record__1(w.p, t.name).foreign)


# cpp.sk:259
def word__1(w, t):
    kind = t.kind
    if (kind == 6):
        return filled__1((b'mut_%' if t.changes else b'to_%'), array__([word__1(w, to__1(t))]))
    if (kind == 8):
        return filled__1((b'muts_%' if t.changes else b'slice_%'), array__([word__1(w, to__1(t))]))
    if (kind == 9):
        return filled__1(b'%_%', array__([said__1(num__1(t.count)), word__1(w, to__1(t))]))
    while True:
        if (kind == 11):
            gives__75 = text__1(b'function')
            break
        elif (kind == 7):
            gives__75 = text__1(b'maybe')
            break
        elif (kind == 10):
            gives__75 = text__1(b'Tuple')
            break
        elif begins__1(all__2(t.name), b'c.'):
            gives__75 = wordOfC__1(t.name)
            break
        else:
            gives__75 = own__1(w, t.name)
            break
        break
    first = gives__75
    all_ = Vec__4()
    pushBack__3(all_, first)
    for x in each__9(t.of):
        pushBack__3(all_, word__1(w, x))
    return joined__1(all__6(all_), b'_')


class Laid__1(Thing__):
    __slots__ = ('done', 'of',)
    things__ = {'done': 0, 'of': 0}

    def __init__(self, done=None, of=None):
        self.done = Map__9() if done is None else done
        self.of = Vec__2() if of is None else of

    def copy__(self):
        return Laid__1(self.done.copy__(), self.of.copy__())

    def set__(self, x):
        self.done.set__(x.done)
        self.of.set__(x.of)


# cpp.sk:1909
def lay__1(w, laid, t):
    if has__3(laid.done, t):
        return
    if ((t.kind == 5) or (t.kind == 10)):
        put__12(laid.done, t, True)
        if (not isForeign__1(w, t)):
            for x in each__9(parts__1(w, t).types):
                lay__1(w, laid, x)
    elif ((t.kind == 9) or (t.kind == 7)):
        lay__1(w, laid, to__1(t))
    if has__3(w.structs, t):
        pushBack__2(laid.of, t)


# cpp.sk:1926
def structIn__1(w, b, t):
    if (layout := layout__1(w.p, t)) is not None:
        structOfC__1(w, b, t, layout)
        return
    if isForeign__1(w, t):
        return
    parts_ = parts__1(w, t)
    line__1(b, filled__1(b'\nstruct % {', array__([typed__1(w, t)])))
    for i in range(size__3(parts_.names)):
        t_ = typed__1(w, at__22(parts_.types, i).v)
        line__1(b, filled__1(b'    % %;', array__([t_, at__23(parts_.names, i).v])))
    append__2(b, b'};\n')


# map.sk:154
def each__10(m):
    for i in range(size__22(m)):
        yield (at__28(m.entries, i).key, at__28(m.entries, i).value)


# memory.sk:117
def each__11(v):
    for i in range(size__3(v)):
        yield at__23(v, i).v


# numbers.sk:10
def num__1(n):
    return Num__1(False, n)


# numbers.sk:37
def said__1(n):
    b = Vec__1()
    if n.below:
        append__2(b, b'-')
    append__9(b, n.size)
    return text__2(all__1(b))


# memory.sk:114
def at__6(v, i):
    return item__(all__6(v), i)


# cpp.sk:447
def inCpp__1(s):
    b = Vec__1()
    append__2(b, b'"')
    for x in each__17(s):
        if (((((x >= 32) and (x < 127)) and (x != 34)) and (x != 92)) and (x != 63)):
            pushBack__1(b, x)
        else:
            append__2(b, b'\\')
            pushBack__1(b, (n__ if (n__ := 48 + (x >> 6)) <= 255 else over__()))
            pushBack__1(b, (n__ if (n__ := 48 + ((x >> 3) & 7)) <= 255 else over__()))
            pushBack__1(b, (n__ if (n__ := 48 + (x & 7)) <= 255 else over__()))
    append__2(b, b'"')
    return text__2(all__1(b))


# memory.sk:117
def each__12(v):
    for i in range(size__8(v)):
        yield at__29(v, i).copy__()


# cpp.sk:141
def own__1(w, name):
    if has__4(w.words, name):
        return filled__1(b'%_', array__([name]))
    return name


# memory.sk:117
def each__13(v):
    for i in range(size__6(v)):
        yield at__30(v, i).v


class CppBody__1(Thing__):
    __slots__ = ('of', 'lines',)
    things__ = {'lines': 0}

    def __init__(self, of=None, lines=None):
        self.of = of
        self.lines = Vec__4() if lines is None else lines

    def copy__(self):
        return CppBody__1(self.of, self.lines.copy__())

    def set__(self, x):
        self.of = x.of
        self.lines.set__(x.lines)


# core.sk:87
def rest__3(s, off):
    return part__(s, off, (n__ if 0 <= (n__ := s.n - off) else over__()))


# core.sk:96
def each__14(s):
    for i in range(s.n):
        yield s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))]


# go.sk:74
def goFrame__1(around, throws_, mine):
    return GoFrame__1(around=around, throws_=throws_, mine=mine)


class Go__1(Thing__):
    __slots__ = ('p', 'words', 'cs', 'counts', 'types', 'enders', 'todo', 'globals_', 'lines', 'deep', 'count', 'frame', 'fresh', 'at',)
    things__ = {'words': 0, 'cs': 0, 'counts': 0, 'types': 0, 'enders': 0, 'todo': 0, 'globals_': 0, 'lines': 0, 'fresh': 0}

    def __init__(self, p=None, words=None, cs=None, counts=None, types=None, enders=None, todo=None, globals_=None, lines=None, deep=0, count=0, frame=None, fresh=None, at=None):
        self.p = p
        self.words = Map__3() if words is None else words
        self.cs = Map__3() if cs is None else cs
        self.counts = Map__14() if counts is None else counts
        self.types = Map__15() if types is None else types
        self.enders = Map__15() if enders is None else enders
        self.todo = Vec__24() if todo is None else todo
        self.globals_ = Vec__4() if globals_ is None else globals_
        self.lines = Vec__4() if lines is None else lines
        self.deep = deep
        self.count = count
        self.frame = frame
        self.fresh = Vec__21() if fresh is None else fresh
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


# go.sk:96
def say__1(g, what, of):
    say__7(g, filled__1(what, array__([of])))


# go.sk:95
def say__2(g, what):
    say__7(g, text__1(what))


# go.sk:1213
def function__4(g, of):
    if (name := of.called) is not None:
        return name
    name = once__2(g, of.fn_.name)
    of.called = name
    pushBack__12(g.todo, Todo__1(name, None, None, of))
    return name


# memory.sk:52
def size__10(v):
    return v.count


# memory.sk:114
def at__7(v, i):
    return (s__76 := all__16(v)).a[s__76.o + (n__ if (n__ := i) < s__76.n else outside__(n__, s__76.n))]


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


# go.sk:1234
def body__2(g, of, name):
    f = of.fn_
    g.at = f.at
    vars_ = Vec__22()
    named_ = Vec__21()
    for i in range(size__15(of.params)):
        x = None
        if (not (size__21(f.names) != 0)):
            x = at__26(of.vars_, i).v
        elif (at := at__27(f.names, i).v) is not None:
            for y in each__22(of.vars_):
                if same__2(y.name, at.text):
                    x = y
        if (y := x) is not None:
            pushBack__13(named_, y)
        pushBack__11(vars_, x)
    frame = goFrame__1(None, True, named__3(g, b'mine'))
    frame.yields = f.yields
    g.frame = frame
    head = heads__2(g, all__13(vars_), all__7(of.params))
    while True:
        if f.yields:
            gives__77 = filled__1(b' func(func(%) bool)', array__([goType__1(g, of.result)]))
            break
        else:
            gives__77 = resulting__1(g, of.result)
            break
        break
    result = gives__77
    say__8(g, b'// %:%', array__([fileOf__1(f.at.path), said__1(num__1(f.at.line))]))
    say__8(g, b'func %(%)% {', array__([name, head, result]))
    g.deep = (n__ if (n__ := g.deep + 1) <= 4294967295 else over__())
    if f.yields:
        say__1(g, b'return func(yield__ func(%) bool) {', goType__1(g, of.result))
        g.deep = (n__ if (n__ := g.deep + 1) <= 4294967295 else over__())
        for x in each__22(named_):
            if x.changed:
                say__8(g, b'% := %', array__([local__1(g, x), local__1(g, x)]))
    was = Vec__4()
    swap__(was, g.lines, 0)
    ending__1(g, all__17(named_), all__12(of.body))
    if (not f.yields):
        lastly__1(g, of.result)
    framed__3(g, frame, was)
    if f.yields:
        g.deep = (n__ if 0 <= (n__ := g.deep - 1) else over__())
        say__2(g, b'}')
    g.deep = (n__ if 0 <= (n__ := g.deep - 1) else over__())
    say__2(g, b'}')


# go.sk:1760
def structOf__1(g, t, name):
    fields = fieldsOf__1(g.p, t)
    say__1(g, b'type % struct {', name)
    for i in range(size__3(fields.names)):
        of = goType__1(g, at__22(fields.types, i).v)
        say__8(g, b'\t% %', array__([own__3(g, at__23(fields.names, i).v), of]))
    say__2(g, b'}')


# go.sk:1772
def endOf__2(g, t, name):
    say__8(g, b'func %(x *%) {', array__([name, goType__1(g, t)]))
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
        for i in range(size__15(t.of)):
            if ends__2(g.p, at__22(t.of, i).v):
                say__8(g, b'%(&x.a%)', array__([ender__1(g, at__22(t.of, i).v), said__1(num__1(i))]))
    else:
        if (f := destroyOf__1(g.p, t)) is not None:
            for x in each__8(f.instances):
                if (to__1(at__13(x.params, 0).v) is t):
                    say__1(g, b'%(x)', function__4(g, x))
        fields = fieldsOf__1(g.p, t)
        for i in range(size__3(fields.names)):
            if ends__2(g.p, at__22(fields.types, i).v):
                of = ender__1(g, at__22(fields.types, i).v)
                say__8(g, b'%(&x.%)', array__([of, own__3(g, at__23(fields.names, i).v)]))
    g.deep = (n__ if 0 <= (n__ := g.deep - 1) else over__())
    say__2(g, b'}')


# types.sk:322
def append__6(b, t):
    append__3(b, all__2(t))


# text.sk:65
def string__1(b):
    count = size__1(b)
    pushBack__1(b, 0)
    resize__1(b, count)
    got__78 = items__(part__1(b, 0, 0))
    if got__78 is None:
        fatal__1(b'sk: a string of no bytes')
    at = got__78
    return text__(at)


# source.sk:108
def filled__2(what, of):
    made = Vec__1()
    at = 0
    for part in each__1(what):
        for letter in each__17(bytesOf__(part)):
            if (letter != 37):
                pushBack__1(made, letter)
            else:
                append__3(made, all__2(of.a[of.o + (n__ if (n__ := at) < of.n else outside__(n__, of.n))]))
                at = (n__ if (n__ := at + 1) <= 4294967295 else over__())
    return text__2(all__1(made))


# core.sk:109
def destroy__1(d):
    if (what := d.what) is not None:
        what()


# memory.sk:58
def grow__1(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resize__(v.items, room, 0)


# parse.sk:80
def construct__2(p, path, of):
    l = lex__1(path, of)
    swap__(p.tokens, l.tokens, 0)
    swap__(p.comments, l.comments, 0)


class Parser__1(Thing__):
    __slots__ = ('tokens', 'comments', 'i', 'inside', 'blocks', 'others',)
    things__ = {'tokens': 0, 'comments': 0, 'blocks': 0}

    def __init__(self, tokens=None, comments=None, i=0, inside=0, blocks=None, others=0):
        self.tokens = Vec__25() if tokens is None else tokens
        self.comments = Vec__7() if comments is None else comments
        self.i = i
        self.inside = inside
        self.blocks = Vec__26() if blocks is None else blocks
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


# memory.sk:52
def size__11(v):
    return v.count


# memory.sk:114
def at__8(v, i):
    return item__(all__18(v), i)


# memory.sk:71
def resize__2(v, count):
    grow__6(v, count)
    for i in range(v.count, count):
        zero = Box__(0)
        (s__79 := array__(v.items.a)).a[s__79.o + (n__ if (n__ := i) < s__79.n else outside__(n__, s__79.n))] = takenValue__(zero, 0)
    v.count = count


# memory.sk:71
def resize__3(v, count):
    grow__7(v, count)
    for i in range(v.count, count):
        zero = Box__(False)
        (s__80 := array__(v.items.a)).a[s__80.o + (n__ if (n__ := i) < s__80.n else outside__(n__, s__80.n))] = takenValue__(zero, False)
    v.count = count


# memory.sk:117
def each__15(v):
    for i in range(size__11(v)):
        yield at__31(v, i).v


# memory.sk:114
def at__9(v, i):
    return item__(all__19(v), i)


# memory.sk:114
def at__10(v, i):
    return item__(all__20(v), i)


# memory.sk:117
def each__16(v):
    for i in range(size__23(v)):
        yield at__32(v, i).copy__()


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


# parse.sk:1161
def file__2(p):
    items = Vec__3()
    while (now__1(p).kind != 11):
        pushBack__14(items, item__2(p))
    return taken__(items, Vec__3(), 0)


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


# memory.sk:52
def size__12(v):
    return v.count


# memory.sk:114
def at__11(v, i):
    return (s__81 := all__8(v)).a[s__81.o + (n__ if (n__ := i) < s__81.n else outside__(n__, s__81.n))]


# style.sk:884
def isEmpty__1(y, line):
    return ((line > 1) and (not at__33(y.full, (n__ if 0 <= (n__ := line - 1) else over__())).v))


# style.sk:1264
def groups__1(y, line, large, of):
    group = Range__1(y.next_, y.next_)
    for comment in waiting__1(y, line, 0):
        if (not comment.own):
            return group.copy__()
        if ((group.from_ < group.to) and isEmpty__1(y, comment.token.line)):
            gap__1(y, 2)
            said__2(y, group.copy__())
            large.v = True
            group.from_ = group.to
        group.to = (n__ if (n__ := y.next_ + 1) <= 4294967295 else over__())
    if ((group.from_ < group.to) and (not of)):
        gap__1(y, 2)
        said__2(y, group.copy__())
        large.v = True
        group.from_ = group.to
    return group.copy__()


class Range__1(Thing__):
    __slots__ = ('from_', 'to',)
    things__ = {}

    def __init__(self, from_=0, to=0):
        self.from_ = from_
        self.to = to

    def copy__(self):
        return Range__1(self.from_, self.to)

    def set__(self, x):
        self.from_ = x.from_
        self.to = x.to


# memory.sk:114
def at__12(v, i):
    return (s__82 := all__21(v)).a[s__82.o + (n__ if (n__ := i) < s__82.n else outside__(n__, s__82.n))]


# style.sk:1294
def isLarge__1(item):
    if (fn_ := asFunction__1(item)) is not None:
        if (body := fn_.body) is not None:
            for unread__83 in attributes__1(fn_):
                return True
            all_ = Vec__27()
            o = Vec__28()
            named__4(o, item, fn_)
            goes__1(all_, o, body, True, None, False)
            return isUnder__1(at__34(all_, (n__ if 0 <= (n__ := fit__1(all_, 0) - 1) else over__())).v)
        return False
    if (struct_ := asStruct__1(item)) is not None:
        return (size__2(struct_.fields) > 0)
    if (global_ := asGlobal__1(item)) is not None:
        if (value := copy__1(global_.value)) is not None:
            return (asWhole__1(value) is not None)
    return (asEnum__1(item) is not None)


# style.sk:945
def gap__1(y, count):
    while ((size__24(y.rows) != 0) and (at__35(y.rows, (n__ if 0 <= (n__ := size__24(y.rows) - 1) else over__())).v is None)):
        cut__1(y.rows, (n__ if 0 <= (n__ := size__24(y.rows) - 1) else over__()))
    if (size__24(y.rows) != 0):
        for unread__84 in range(count):
            pushBack__15(y.rows, None)


# style.sk:1288
def said__2(y, group):
    of = part__3(y.comments, group.from_, (n__ if 0 <= (n__ := group.to - group.from_) else over__()))
    def make__85():
        for comment in each__23(of):
            yield saidBy__1(comment.token)
    lines = made__(construct__3, Vec__4(), Iter__(make__85))
    addLines__1(y.rows, lines, 0)


# style.sk:1351
def item__1(y, item):
    line = item.first.line
    o = Vec__28()
    if (f := asFunction__1(item)) is not None:
        for attribute in attributes__1(f):
            add__4(o, attribute)
            line__2(y, line, o)
            line = after__2(y, line)
        named__4(o, item, f)
        if (body := f.body) is not None:
            all_ = Vec__27()
            goes__1(all_, o, body, True, None, False)
            linked__1(y, all_, 0, line)
        else:
            line__2(y, line, o)
    if (s := asStruct__1(item)) is not None:
        add__5(o, (b'extern struct ' if s.foreign else b'struct '))
        add__4(o, item.at.text)
        lettered__1(o, s.types)
        add__5(o, (b':' if (size__2(s.fields) > 0) else b''))
        line__2(y, line, o)
        for i in range(size__2(s.fields)):
            slot = at__1(s.fields, i).copy__()
            add__4(o, typed__2(slot.of))
            column__1(y, slot.name, filled__3(b'%:', all__2(slot.name.text)), o, (i == 0))
        if (size__2(s.fields) != 0):
            columned__1(y, at__1(s.fields, (n__ if 0 <= (n__ := size__2(s.fields) - 1) else over__())).name)
    if (e := asEnum__1(item)) is not None:
        add__5(o, b'enum:')
        line__2(y, line, o)
        for i in range(size__14(e.members)):
            member = at__36(e.members, i).copy__()
            key = text__1(b'')
            if (value := copy__1(member.value)) is not None:
                key = member.name.text
                add__5(o, b'= ')
                whole__1(o, value)
            else:
                add__4(o, member.name.text)
            column__1(y, member.name, key, o, (i == 0))
        if (size__14(e.members) != 0):
            columned__1(y, at__36(e.members, (n__ if 0 <= (n__ := size__14(e.members) - 1) else over__())).name)
    if (alias := asAlias__1(item)) is not None:
        add__5(o, b'type ')
        add__4(o, item.at.text)
        lettered__1(o, alias.types)
        add__5(o, b' = ')
        add__4(o, typed__2(alias.of))
        line__2(y, line, o)
    if (global_ := asGlobal__1(item)) is not None:
        add__5(o, (b'const ' if global_.constant else b'var '))
        add__4(o, item.at.text)
        if (of := copy__3(global_.of)) is not None:
            add__5(o, b': ')
            add__4(o, typed__2(of))
        if (value := copy__1(global_.value)) is not None:
            add__5(o, b' = ')
            all_ = Vec__27()
            links__1(all_, value, False)
            begin__1(all_, 0, o)
            linked__1(y, all_, 0, line)
        else:
            line__2(y, line, o)


# style.sk:1448
def styled__2(y):
    if (comment := comment__1(y)) is not None:
        raise Error__(error__2(comment.token, b'a comment here is of nothing'))
    made = Vec__1()
    while True:
        got__87 = spread__1(y, made)
        if got__87 is None:
            return text__2(all__1(made))
        long = got__87
        got__88 = at__35(y.rows, long).v
        if got__88 is None:
            return text__1(b'')
        r = got__88
        lines = Vec__4()
        pushBack__3(lines, r.comment)
        r.comment = text__1(b'')
        rows = Vec__8()
        addLines__1(rows, lines, (n__ if (n__ := r.depth + (4 if (r.inside or r.closes) else 0)) <= 4294967295 else over__()))
        insert__1(y, (n__ if (n__ := long + (1 if r.inside else 0)) <= 4294967295 else over__()), rows)


# source.sk:443
def lex__1(path, of):
    if (not (size__25(G__.known) != 0)):
        knowAll__1()
    l = Lexer__1(path=path)
    pushBack__16(l.depths, 0)
    for line in split__1(of, 10):
        l.line = (n__ if (n__ := l.line + 1) <= 4294967295 else over__())
        read__1(l, line)
    if (open_ := pop__1(l.brackets)) is not None:
        raise Error__(error__7(open_, b'% is not closed', all__2(quoted__1(all__2(open_.text)))))
    l.line = (n__ if (n__ := l.line + 1) <= 4294967295 else over__())
    for unread__89 in range(1, size__26(l.depths)):
        put__13(l, 9, 1)
    put__13(l, 11, 1)
    return l


# style.sk:1709
def wordsOf__1(l):
    said = False
    for t in each__15(l.tokens):
        if ((t.kind <= 5) or (t.kind == 10)):
            said = ((said or says__1(t, b'@')) and (t.kind != 10))
            if ((((((not said) and (t.kind != 10)) and (not says__1(t, b'('))) and (not says__1(t, b')'))) and (not says__1(t, b':'))) and (not says__1(t, b','))):
                yield t.text


# memory.sk:134
def construct__3(v, items):
    for x in items:
        pushBack__3(v, x)


# map.sk:50
def same__2(a, b):
    return ((a is b) or same__1(all__2(a), all__2(b)))


# source.sk:188
def isDigit__1(b):
    return ((b >= 48) and (b <= 57))


# text.sk:84
def has__1(s, b):
    return ((s.n != 0) and (c__memchr(items__(s), b, s.n) is not None))


# memory.sk:58
def grow__2(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resize__(v.items, room, None)


# core.sk:96
def each__17(s):
    for i in range(s.n):
        yield s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))]


class Map__2(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__29() if entries is None else entries
        self.slots = Vec__9() if slots is None else slots

    def copy__(self):
        return Map__2(self.entries.copy__(), self.slots.copy__())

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


# map.sk:95
def get__1(m, key):
    got__90 = which__1(m, key.copy__())
    if got__90 is None:
        return None
    i = got__90
    return at__37(m.entries, i).value


# map.sk:69
def size__13(m):
    return size__27(m.entries)


# map.sk:147
def put__5(m, key, value):
    if (at := find__3(m, key.copy__())) is not None:
        at.v = value
    else:
        add__6(m, Keyed__8(key.copy__(), value, hash__2(key.copy__())))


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


# map.sk:110
def find__1(m, key):
    got__91 = which__2(m, key)
    if got__91 is None:
        return None
    i = got__91
    return Field__(at__38(m.entries, i), 'value')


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


# map.sk:37
def hash__1(t):
    return hash__3(all__2(t))


# map.sk:139
def add__2(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__28(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__26(m.slots) * 3) <= 4294967295 else over__())):
        grow__8(m)
    slot__1(m, e.hash_, size__28(m.entries))
    pushBack__17(m.entries, e.copy__())


# memory.sk:114
def at__13(v, i):
    return item__(all__7(v), i)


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


class Map__3(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__30() if entries is None else entries
        self.slots = Vec__9() if slots is None else slots

    def copy__(self):
        return Map__3(self.entries.copy__(), self.slots.copy__())

    def set__(self, x):
        self.entries.set__(x.entries)
        self.slots.set__(x.slots)


# memory.sk:71
def resize__4(v, count):
    grow__9(v, count)
    for i in range(v.count, count):
        zero = Map__17()
        t__92 = taken__(zero, Map__17(), 0)
        (s__93 := array__(v.items.a)).a[s__93.o + (n__ if (n__ := i) < s__93.n else outside__(n__, s__93.n))].set__(t__92)
    v.count = count


# memory.sk:114
def at__14(v, i):
    return (s__94 := all__22(v)).a[s__94.o + (n__ if (n__ := i) < s__94.n else outside__(n__, s__94.n))]


# style.sk:1727
def inStyle__1(path, was):
    made = styled__1(path, was)
    want = all__2(made)
    number = 0
    at = 0
    if same__1(want, was):
        return
    for line in split__1(was, 10):
        number = (n__ if (n__ := number + 1) <= 4294967295 else over__())
        there_ = (at < want.n)
        if ((not there_) or (not same__1(line, upTo__1(rest__2(want, at), 10)))):
            raise Error__(notInStyle__1(path, number, rest__2(want, min__1(at, want.n))))
        at = (n__ if (n__ := at + (n__ if (n__ := line.n + 1) <= 4294967295 else over__())) <= 4294967295 else over__())
    if (at < want.n):
        raise Error__(notInStyle__1(path, (n__ if (n__ := number + 1) <= 4294967295 else over__()), rest__2(want, at)))
    raise Error__(error__2(placeOf__1(path, (n__ if (n__ := number + 1) <= 4294967295 else over__())), b'a file ends with the end of a line, and no empty one'))


# memory.sk:54
def all__8(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:107
def append__7(v, items):
    grow__10(v, (n__ if (n__ := v.count + items.n) <= 4294967295 else over__()))
    copyThings__(part__(array__(v.items.a), v.count, items.n), items, Item__1.copy__, 0)
    v.count = (n__ if (n__ := v.count + items.n) <= 4294967295 else over__())


# source.sk:197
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


# map.sk:95
def get__2(m, key):
    got__95 = which__3(m, key)
    if got__95 is None:
        return None
    i = got__95
    return at__39(m.entries, i).value


# names.sk:274
def said__3(e):
    return part__4(e.of, e.from_, e.count)


# map.sk:147
def put__6(m, key, value):
    if (at := find__4(m, key)) is not None:
        at.v = value
    else:
        add__7(m, Keyed__9(key, value, hash__1(key)))


class Map__4(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__31() if entries is None else entries
        self.slots = Vec__9() if slots is None else slots

    def copy__(self):
        return Map__4(self.entries.copy__(), self.slots.copy__())

    def set__(self, x):
        self.entries.set__(x.entries)
        self.slots.set__(x.slots)


class Map__5(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__32() if entries is None else entries
        self.slots = Vec__9() if slots is None else slots

    def copy__(self):
        return Map__5(self.entries.copy__(), self.slots.copy__())

    def set__(self, x):
        self.entries.set__(x.entries)
        self.slots.set__(x.slots)


class Map__6(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__33() if entries is None else entries
        self.slots = Vec__9() if slots is None else slots

    def copy__(self):
        return Map__6(self.entries.copy__(), self.slots.copy__())

    def set__(self, x):
        self.entries.set__(x.entries)
        self.slots.set__(x.slots)


class Map__7(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__34() if entries is None else entries
        self.slots = Vec__9() if slots is None else slots

    def copy__(self):
        return Map__7(self.entries.copy__(), self.slots.copy__())

    def set__(self, x):
        self.entries.set__(x.entries)
        self.slots.set__(x.slots)


class Map__8(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__35() if entries is None else entries
        self.slots = Vec__9() if slots is None else slots

    def copy__(self):
        return Map__8(self.entries.copy__(), self.slots.copy__())

    def set__(self, x):
        self.entries.set__(x.entries)
        self.slots.set__(x.slots)


class Map__9(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__36() if entries is None else entries
        self.slots = Vec__9() if slots is None else slots

    def copy__(self):
        return Map__9(self.entries.copy__(), self.slots.copy__())

    def set__(self, x):
        self.entries.set__(x.entries)
        self.slots.set__(x.slots)


class Map__10(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__37() if entries is None else entries
        self.slots = Vec__9() if slots is None else slots

    def copy__(self):
        return Map__10(self.entries.copy__(), self.slots.copy__())

    def set__(self, x):
        self.entries.set__(x.entries)
        self.slots.set__(x.slots)


class Map__11(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__38() if entries is None else entries
        self.slots = Vec__9() if slots is None else slots

    def copy__(self):
        return Map__11(self.entries.copy__(), self.slots.copy__())

    def set__(self, x):
        self.entries.set__(x.entries)
        self.slots.set__(x.slots)


class Map__12(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__39() if entries is None else entries
        self.slots = Vec__9() if slots is None else slots

    def copy__(self):
        return Map__12(self.entries.copy__(), self.slots.copy__())

    def set__(self, x):
        self.entries.set__(x.entries)
        self.slots.set__(x.slots)


class Map__13(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__40() if entries is None else entries
        self.slots = Vec__9() if slots is None else slots

    def copy__(self):
        return Map__13(self.entries.copy__(), self.slots.copy__())

    def set__(self, x):
        self.entries.set__(x.entries)
        self.slots.set__(x.slots)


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


# memory.sk:113
def at__15(v, i):
    return (s__96 := all__23(v)).a[s__96.o + (n__ if (n__ := i) < s__96.n else outside__(n__, s__96.n))]


class Function__1(Thing__):
    __slots__ = ('types', 'head', 'body', 'foreign', 'said',)
    things__ = {'types': 0, 'said': 0}

    def __init__(self, types=None, head=None, body=None, foreign=False, said=None):
        self.types = Vec__4() if types is None else types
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


# source.sk:54
def error__2(at, what):
    return error__8(at, text__1(what))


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


# memory.sk:54
def all__9(v):
    return part__(array__(v.items.a), 0, v.count)


class Enum__1(Thing__):
    __slots__ = ('members',)
    things__ = {'members': 0}

    def __init__(self, members=None):
        self.members = Vec__41() if members is None else members

    def copy__(self):
        return Enum__1(self.members.copy__())

    def set__(self, x):
        self.members.set__(x.members)


# numbers.sk:10
def num__2(n):
    return Num__1(False, (n__ if 0 <= (n__ := n) <= 18446744073709551615 else over__()))


# memory.sk:52
def size__14(v):
    return v.count


# memory.sk:113
def at__16(v, i):
    return (s__97 := all__24(v)).a[s__97.o + (n__ if (n__ := i) < s__97.n else outside__(n__, s__97.n))]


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


# program.sk:515
def free__1(p, at):
    isNamed__1(at)
    if (isThere__1(p, at.text) or has__5(p.functions, at.text)):
        raise Error__(error__3(at, b'% is there already', at.text))


def copy__1(x):
    return None if x is None else x.copy__()


# check.sk:57
def nobody__1(p):
    k = Checker__1(p=p, letters=Letters__1())
    first = frameOf__1(text__1(b'nothing here'), nothing__1(), False)
    first.named = True
    pushBack__18(k.frames, first)
    return k


# check.sk:517
def value__1(k, e):
    return value__3(k, e, None, 0)


class Value__1(Thing__):
    __slots__ = ('is_', 't', 'at', 'of', 'known', 'place', 'changes', 'root', 'holds', 'throws_',)
    things__ = {'is_': 0, 'of': 0}

    def __init__(self, is_=None, t=None, at=None, of=None, known=None, place=False, changes=False, root=None, holds=None, throws_=False):
        self.is_ = Kind__1() if is_ is None else is_
        self.t = t
        self.at = at
        self.of = Vec__42() if of is None else of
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


# program.sk:172
def constant__1(n, t, at):
    v = asValue__1(VConst__1(), t, at)
    v.known = n.copy__()
    return v


# map.sk:147
def put__7(m, key, value):
    if (at := find__5(m, key)) is not None:
        at.v = value
    else:
        add__8(m, Keyed__3(key, value, hash__1(key)))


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


# source.sk:178
def orElse__3(x, other):
    if (there_ := copy__2(x)) is not None:
        return there_.copy__()
    return other.copy__()


# program.sk:592
def isMade__1(p, at, of):
    while True:
        if p.gc:
            gives__98 = ((is__2(at.text, b'Array') and (size__3(of.types) == 1)) or (is__2(at.text, b'Any') and (not (size__3(of.types) != 0))))
            break
        else:
            gives__98 = (is__2(at.text, b'Ref') and (size__3(of.types) == 1))
            break
        break
    right = gives__98
    if (not right):
        raise Error__(error__4(at, b'the compiler makes no %%: an extern struct is %', array__([at.text, text__1((b' with a GC' if p.gc else b'')), text__1((b'Array<T> or Any' if p.gc else b'Ref<T>'))])))


# memory.sk:107
def append__8(v, items):
    grow__3(v, (n__ if (n__ := v.count + items.n) <= 4294967295 else over__()))
    copy__(part__(array__(v.items.a), v.count, items.n), items)
    v.count = (n__ if (n__ := v.count + items.n) <= 4294967295 else over__())


# memory.sk:86
def pushBack__6(v, item):
    grow__11(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__99 = item.copy__()
    (s__100 := array__(v.items.a)).a[s__100.o + (n__ if (n__ := v.count) < s__100.n else outside__(n__, s__100.n))].set__(t__99)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# map.sk:147
def put__8(m, key, value):
    if (at := find__6(m, key)) is not None:
        at.v = value
    else:
        add__9(m, Keyed__5(key, value, hash__1(key)))


# tree.sk:1006
def asAlias__1(u):
    return as__(u.is_, Alias__1)


class Alias__1(Thing__):
    __slots__ = ('types', 'of',)
    things__ = {'types': 0, 'of': 0}

    def __init__(self, types=None, of=None):
        self.types = Vec__4() if types is None else types
        self.of = Shape__1() if of is None else of

    def copy__(self):
        return Alias__1(self.types.copy__(), self.of.copy__())

    def set__(self, x):
        self.types.set__(x.types)
        self.of.set__(x.of)


# map.sk:147
def put__9(m, key, value):
    if (at := find__7(m, key)) is not None:
        at.v = value
    else:
        add__10(m, Keyed__2(key, value, hash__1(key)))


# tree.sk:1014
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


# program.sk:629
def newOf__1(p, s):
    if (named_ := asNamed__1(s)) is not None:
        if (alias := get__5(p.aliases, named_.name)) is not None:
            newOf__1(p, alias.of)
        elif has__6(p.records, named_.name):
            put__3(p.news, named_.name, True)


# walk.sk:27
def walk__1(b, look):
    for i in range(size__29(b.steps)):
        if walk__3(at__40(b.steps, i), look):
            return True
    return False


# walk.sk:17
def walk__2(e, look):
    what = look(None, e)
    return ((what == 2) or ((what == 0) and inner__1(e, look)))


# program.sk:522
def isThere__1(p, name):
    return (((has__7(G__.plain, name) or has__6(p.records, name)) or has__8(p.aliases, name)) or has__9(p.globals_, name))


# program.sk:758
def isOfLanguage__1(name):
    return (((((is__2(name, b'select') or is__2(name, b'wrap')) or is__2(name, b'cast')) or is__2(name, b'slice')) or is__2(name, b'embed')) or (wrapping__1(name) is not None))


# source.sk:86
def error__3(at, what, of):
    return error__8(at, filled__2(array__([what]), array__([of])))


class Head__1(Thing__):
    __slots__ = ('params', 'throws_', 'result',)
    things__ = {'params': 0}

    def __init__(self, params=None, throws_=False, result=None):
        self.params = Vec__43() if params is None else params
        self.throws_ = throws_
        self.result = result

    def copy__(self):
        return Head__1(self.params.copy__(), self.throws_, copy__3(self.result))

    def set__(self, x):
        self.params.set__(x.params)
        self.throws_ = x.throws_
        self.result = x.result


# memory.sk:117
def each__18(v):
    for i in range(size__30(v)):
        yield at__41(v, i).copy__()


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


# memory.sk:86
def pushBack__7(v, item):
    grow__12(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__101 := array__(v.items.a)).a[s__101.o + (n__ if (n__ := v.count) < s__101.n else outside__(n__, s__101.n))] = item
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# program.sk:983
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
        self.args = Vec__44() if args is None else args

    def copy__(self):
        return Named__1(self.name, self.args.copy__())

    def set__(self, x):
        self.name = x.name
        self.args.set__(x.args)


# walk.sk:158
def yielding__1(b):
    found = None
    t__104 = b
    def make__102(s, e):
        nonlocal found
        if (step_ := s) is not None:
            if (asYield__1(step_) is not None):
                found = step_.at
                return 2
        if (of := e) is not None:
            if (asLambda__1(of) is not None):
                return 1
        return 0
    walk__1(t__104, make__102)
    return found


# program.sk:876
def isMade__2(p, f):
    got__105 = madeAs__1(p, f.name)
    if got__105 is None:
        raise Error__(error__6(f.at, array__([b'the compiler makes no %%, which is what extern says: what C ', b'has is said by c.']), array__([f.name, text__1((b' with a GC' if p.gc else b''))])))
    made = got__105
    l = Letters__1()
    for name in each__11(f.letters):
        put__11(l, name, named__1(12, text__1(b'T')))
    said_ = said__5(replaced__1(function__5(f.result, all__25(f.params), f.throws_), l))
    if (not isOneOf__1(all__2(said_), bytesOf__(made))):
        raise Error__(error__4(f.at, b'% is %, as the compiler makes it, not %', array__([f.name, text__1(made), said_])))


# source.sk:90
def error__4(at, what, of):
    return error__8(at, filled__2(array__([what]), of))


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


# memory.sk:52
def size__15(v):
    return v.count


# types.sk:227
def to__1(t):
    return at__22(t.of, 0).v


# memory.sk:117
def each__19(v):
    for i in range(size__21(v)):
        yield at__42(v, i).v


# program.sk:544
def shadows__1(p, at):
    if (g := get__6(p.globals_, at.text)) is not None:
        return ((not g.fixed) and same__2(g.at.path, at.path))
    return False


# map.sk:95
def get__3(m, key):
    got__106 = which__4(m, key)
    if got__106 is None:
        return None
    i = got__106
    return at__19(m.entries, i).value


# source.sk:178
def orElse__4(x, other):
    if (there_ := x) is not None:
        return there_
    return other


# program.sk:901
def takesAll__1(p, f, g):
    if (size__15(f.params) != size__15(g.params)):
        return False
    opaque = Letters__1()
    for name in each__11(g.letters):
        put__11(opaque, name, named__1(5, filled__3(b'% of another', all__2(name))))
    letters = Letters__1()
    for i in range(size__15(f.params)):
        if (not relaxed__1(replaced__1(at__22(g.params, i).v, opaque), at__22(f.params, i).v, letters)):
            return False
    return True


# program.sk:263
def said__4(f):
    b = Vec__1()
    append__6(b, f.name)
    append__2(b, b'(')
    for i in range((1 if f.fields else 0), size__15(f.params)):
        if (i > (1 if f.fields else 0)):
            append__2(b, b', ')
        if (name := at__42(f.names, i).v) is not None:
            append__6(b, name.text)
        append__2(b, b': ')
        append__10(b, at__22(f.params, i).v)
    append__2(b, (b') throws' if f.throws_ else b')'))
    if (f.result is not nothing__1()):
        append__2(b, b' -> ')
        append__10(b, f.result)
    return text__2(all__1(b))


# memory.sk:86
def pushBack__8(v, item):
    grow__13(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__107 := array__(v.items.a)).a[s__107.o + (n__ if (n__ := v.count) < s__107.n else outside__(n__, s__107.n))] = item
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# map.sk:147
def put__10(m, key, value):
    if (at := find__8(m, key)) is not None:
        at.v = value
    else:
        add__11(m, Keyed__4(key, value, hash__1(key)))


# types.sk:240
def behind__1(t):
    if (t.kind == 6):
        return to__1(t)
    return t


# map.sk:69
def size__16(m):
    return size__31(m.entries)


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


# memory.sk:113
def at__17(v, i):
    return (s__108 := all__26(v)).a[s__108.o + (n__ if (n__ := i) < s__108.n else outside__(n__, s__108.n))]


# types.sk:414
def put__11(l, name, t):
    if (i := which__5(l, name)) is not None:
        at__43(l.types, i).v = t
    else:
        pushBack__3(l.names, name)
        pushBack__19(l.types, t)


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


# program.sk:992
def typeOf__3(p, s, letters):
    return typeOf__4(p, s, s.at, letters, None)


# map.sk:69
def size__17(m):
    return size__32(m.entries)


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


# memory.sk:113
def at__18(v, i):
    return (s__109 := all__27(v)).a[s__109.o + (n__ if (n__ := i) < s__109.n else outside__(n__, s__109.n))]


# check.sk:521
def value__2(k, e, want):
    return value__3(k, e, want, 0)


# source.sk:178
def orElse__5(x, other):
    if (there_ := x) is not None:
        return there_
    return other


# check.sk:826
def given__1(k, v, t, at):
    return given__3(k, v, t, at, True)


# program.sk:1697
def isConstant__1(v):
    is_ = v.is_
    if ((((((v.known is not None) or (asVNull__1(is_) is not None)) or (asVText__1(is_) is not None)) or (asVEmbed__1(is_) is not None)) or (asVFunction__1(is_) is not None)) or (asVOfC__1(is_) is not None)):
        return True
    if ((((asVWhole__1(is_) is None) and (asVList__1(is_) is None)) and (asVMake__1(is_) is None)) and (asVAs__1(is_) is None)):
        return False
    for x in each__24(v.of):
        if (not isConstant__1(x)):
            return False
    return True


# program.sk:1264
def isShort__1(p, t):
    if ((t.kind == 8) or (t.kind == 4)):
        return True
    if (t.kind == 6):
        return (not lives__1(p, to__1(t)))
    if isAround__1(t):
        t__112 = t.of
        def make__110(x):
            return isShort__1(p, x)
        return anyOf__1(t__112, make__110)
    if (t.kind != 5):
        return False
    if (known_ := get__7(p.shorts, t)) is not None:
        return known_
    put__12(p.shorts, t, False)
    t__115 = fieldsOf__1(p, t).types
    def make__113(x):
        return isShort__1(p, x)
    is_ = anyOf__1(t__115, make__113)
    put__12(p.shorts, t, is_)
    return is_


# program.sk:1420
def why__1(p, t):
    if (t.kind == 5):
        fields = fieldsOf__1(p, t)
        for i in range(size__3(fields.names)):
            if isShort__1(p, at__22(fields.types, i).v):
                inner = why__1(p, at__22(fields.types, i).v)
                if (at__22(fields.types, i).v.kind == 5):
                    return inner
                return filled__1(b'%.% is %', array__([t.name, at__23(fields.names, i).v, said__5(at__22(fields.types, i).v)]))
    if isAround__1(t):
        for x in each__9(t.of):
            if isShort__1(p, x):
                return why__1(p, x)
    return filled__3(b'% is one', all__2(said__5(t)))


# source.sk:78
def filled__3(what, a):
    return filled__4(what, a, a, a)


# program.sk:1321
def zeroed__1(p, t, at, what):
    if (why := lacks__1(p, t)) is not None:
        raise Error__(error__4(at, b'%: there is no % of zeros, %', array__([what, said__5(t), why])))


# map.sk:69
def size__18(m):
    return size__33(m.entries)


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


# memory.sk:113
def at__19(v, i):
    return (s__116 := all__28(v)).a[s__116.o + (n__ if (n__ := i) < s__116.n else outside__(n__, s__116.n))]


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


# memory.sk:52
def size__19(v):
    return v.count


# memory.sk:113
def at__20(v, i):
    return item__(all__29(v), i)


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


# source.sk:97
def error__5(at, what, of):
    return error__8(at, filled__2(what, array__([of])))


# types.sk:407
def get__4(l, name):
    got__117 = which__5(l, name)
    if got__117 is None:
        return None
    i = got__117
    return at__44(l.types, i).v


class Instance__1(Thing__):
    __slots__ = ('fn_', 'letters', 'params', 'result', 'vars_', 'body', 'at', 'near', 'after', 'id_', 'called', 'calls', 'pointed',)
    things__ = {'params': 0, 'vars_': 0, 'body': 0, 'after': 0, 'calls': 0}

    def __init__(self, fn_=None, letters=None, params=None, result=None, vars_=None, body=None, at=None, near=False, after=None, id_=0, called=None, calls=None, pointed=False):
        self.fn_ = fn_
        self.letters = letters
        self.params = Vec__2() if params is None else params
        self.result = result
        self.vars_ = Vec__21() if vars_ is None else vars_
        self.body = Vec__45() if body is None else body
        self.at = at
        self.near = near
        self.after = Vec__13() if after is None else after
        self.id_ = id_
        self.called = called
        self.calls = Vec__13() if calls is None else calls
        self.pointed = pointed

    def copy__(self):
        return Instance__1(self.fn_, self.letters, self.params.copy__(), self.result, self.vars_.copy__(), self.body.copy__(), self.at, self.near, self.after.copy__(), self.id_, self.called, self.calls.copy__(), self.pointed)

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
        self.calls.set__(x.calls)
        self.pointed = x.pointed


# program.sk:970
def isSame__1(a, b):
    for i in range(size__34(a.types)):
        if (x := at__44(a.types, i).v) is not None:
            if (y := at__44(b.types, i).v) is not None:
                if (x is not y):
                    return False
    return True


# types.sk:430
def replaced__1(t, l):
    if (t.kind == 12):
        if (of := get__4(l, t.name)) is not None:
            return of
        return t
    if (not isOpen__1(t)):
        return t
    made = Type__1(kind=t.kind, name=t.name, changes=t.changes, throws_=t.throws_, count=t.count)
    for x in each__9(t.of):
        pushBack__2(made.of, replaced__1(x, l))
    return theOne__1(made)


# memory.sk:86
def pushBack__9(v, item):
    grow__14(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__118 := array__(v.items.a)).a[s__118.o + (n__ if (n__ := v.count) < s__118.n else outside__(n__, s__118.n))] = item
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# map.sk:69
def size__20(m):
    return size__35(m.entries)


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


# memory.sk:113
def at__21(v, i):
    return (s__119 := all__30(v)).a[s__119.o + (n__ if (n__ := i) < s__119.n else outside__(n__, s__119.n))]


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


# memory.sk:54
def all__10(v):
    return part__(array__(v.items.a), 0, v.count)


# program.sk:1511
def sound__2(p, t, at, behind):
    if (((t.kind == 5) and (not behind)) and (not has__2(p.values, t))):
        put__14(p.values, t, at)
    if (not behind):
        for x in each__9(p.within):
            if (x is t):
                raise Error__(error__4(at, b'a % has a % in it, which has no end: a Ref is of another', array__([said__5(t), said__5(t)])))
    while True:
        if behind:
            gives__120 = p.behind
            break
        else:
            gives__120 = p.known
            break
        break
    known_ = gives__120
    if has__3(known_, t):
        return
    put__12(known_, t, True)
    if (layout := layout__1(p, t)) is not None:
        if (layout.opaque and (not behind)):
            raise Error__(error__3(at, b'C does not say what is in a %: it is only behind a pointer', said__5(t)))
        return
    if (t.kind != 5):
        inner = ((t.kind == 6) or (t.kind == 11))
        for of in each__9(t.of):
            sound__2(p, of, at, inner)
        return
    if (size__15(t.of) != 0):
        keepsSound__1(p, t, at)
    around = Vec__2()
    swap__(around, p.within, 0)
    if (not behind):
        append__5(p.within, all__7(around))
    pushBack__2(p.within, t)
    fields = fieldsOf__1(p, t)
    for of in each__9(fields.types):
        sound__1(p, of, at)
    swap__(around, p.within, 0)
    if (f := destroyOf__1(p, t)) is not None:
        if (not isOpen__1(t)):
            letters = Letters__1()
            relaxed__1(pointer__1(t, True), at__13(f.params, 0).v, letters)
            instance__1(p, f, letters, at)


# check.sk:68
def run__1(p, x):
    f = x.fn_
    k = Checker__1(p=p, of=x, letters=x.letters)
    first = frameOf__1(f.name, x.result, f.throws_)
    first.named = True
    pushBack__18(k.frames, first)
    scope = Scope__1()
    pushBack__20(k.scopes, scope)
    got__121 = f.of
    if got__121 is None:
        return
    of = got__121
    got__122 = of.body
    if got__122 is None:
        return
    body = got__122
    constructs = is__2(f.name, b'construct')
    for i in range(size__15(x.params)):
        if (name := at__27(f.names, i).v) is not None:
            t = at__13(x.params, i).v
            sound__1(p, t, name)
            isParameter__1(p, t, name)
            var_ = declared__1(k, name, t)
            var_.param = True
            var_.fixed = (constructs and (i == 0))
    if constructs:
        wholeOf__1(k, to__1(at__13(x.params, 0).v), body)
    sound__1(p, x.result, f.at)
    append__11(x.vars_, all__17(scope.of))
    leaves = block___1(k, body, x.body)
    if (((not leaves) and (x.result is not nothing__1())) and (not f.yields)):
        raise Error__(error__4(f.at, b'% ends without the % it gives', array__([f.name, said__5(x.result)])))
    for check in each__25(k.checks):
        outlives__1(k, check)
    for call in each__26(k.calls):
        called__1(k, call)


# program.sk:474
def blamed__1(x):
    if (at := x.at) is not None:
        if (error := G__.wrong) is not None:
            if (size__3(x.letters.names) != 0):
                b = Vec__1()
                append__6(b, x.fn_.name)
                append__2(b, b' of ')
                for i in range(size__3(x.letters.names)):
                    if (i != 0):
                        append__2(b, b', ')
                    append__6(b, at__23(x.letters.names, i).v)
                    append__2(b, b' = ')
                    if (t := at__44(x.letters.types, i).v) is not None:
                        append__10(b, t)
                far = (not same__2(error.at.path, at.path))
                by = (error.at if far else at)
                where = filled__1(b'%:%:%', array__([by.path, said__1(num__1(by.line)), said__1(num__1(by.column))]))
                return error__4((at if far else error.at), b'%\n    in %, %', array__([error.what, text__2(all__1(b)), where]))
    return 22


# program.sk:443
def lately__1(p):
    todo = Vec__13()
    for x in each__8(p.all_):
        if x.near:
            pushBack__9(todo, x)
    while (size__7(todo) != 0):
        got__123 = pop__2(todo)
        if got__123 is None:
            return
        x = got__123
        for after in each__8(x.after):
            if (not after.near):
                after.near = True
                pushBack__9(todo, after)
    for l in each__27(p.late):
        while True:
            if (of := l.turns) is not None:
                gives__124 = of.near
                break
            else:
                gives__124 = True
                break
            break
        near = gives__124
        if (near and (not nobodys__1(p, l.t))):
            e = error__8(l.at, l.what)
            if (of := l.of) is not None:
                raise Error__(blamed__1(of))
            raise Error__(e)


# map.sk:154
def each__20(m):
    for i in range(size__36(m)):
        yield (at__45(m.entries, i).key, at__45(m.entries, i).value)


# map.sk:91
def has__2(m, key):
    return (which__6(m, key) is not None)


# types.sk:313
def said__5(t):
    if (known_ := t.text) is not None:
        return known_
    b = Vec__1()
    append__10(b, t)
    return text__2(all__1(b))


# source.sk:101
def error__6(at, what, of):
    return error__8(at, filled__2(what, of))


class PyFrame__1(Thing__):
    __slots__ = ('around', 'throws_', 'mine', 'levels', 'lands', 'raises', 'outer',)
    things__ = {'levels': 0, 'outer': 0}

    def __init__(self, around=None, throws_=False, mine=None, levels=None, lands=False, raises=False, outer=None):
        self.around = around
        self.throws_ = throws_
        self.mine = mine
        self.levels = Vec__46() if levels is None else levels
        self.lands = lands
        self.raises = raises
        self.outer = Vec__4() if outer is None else outer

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


class Map__14(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__47() if entries is None else entries
        self.slots = Vec__9() if slots is None else slots

    def copy__(self):
        return Map__14(self.entries.copy__(), self.slots.copy__())

    def set__(self, x):
        self.entries.set__(x.entries)
        self.slots.set__(x.slots)


class Map__15(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__48() if entries is None else entries
        self.slots = Vec__9() if slots is None else slots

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


# text.sk:23
def begins__1(s, with_):
    head = bytesOf__(with_)
    return ((s.n >= head.n) and same__1(part__(s, 0, head.n), head))


# map.sk:110
def find__2(m, key):
    got__125 = which__7(m, key)
    if got__125 is None:
        return None
    i = got__125
    return Field__(at__46(m.entries, i), 'value')


class Keyed__6(Thing__):
    __slots__ = ('key', 'value', 'hash_',)
    things__ = {}

    def __init__(self, key=None, value=False, hash_=0):
        self.key = key
        self.value = value
        self.hash_ = hash_

    def copy__(self):
        return Keyed__6(self.key, self.value, self.hash_)

    def set__(self, x):
        self.key = x.key
        self.value = x.value
        self.hash_ = x.hash_


# map.sk:139
def add__3(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__37(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__26(m.slots) * 3) <= 4294967295 else over__())):
        grow__15(m)
    slot__2(m, e.hash_, size__37(m.entries))
    pushBack__21(m.entries, e.copy__())


# python.sk:136
def once__1(y, name):
    count = (n__ if (n__ := orElse__2(get__8(y.counts, name), 0) + 1) <= 4294967295 else over__())
    put__15(y.counts, name, count)
    return filled__1(b'%__%', array__([name, said__1(num__1(count))]))


# memory.sk:86
def pushBack__10(v, item):
    grow__16(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__126 = item.copy__()
    (s__127 := array__(v.items.a)).a[s__127.o + (n__ if (n__ := v.count) < s__127.n else outside__(n__, s__127.n))].set__(t__126)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# memory.sk:54
def all__11(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:54
def all__12(v):
    return part__(array__(v.items.a), 0, v.count)


# python.sk:374
def box__1(steps):
    for i in range(steps.n):
        box__2(steps.a[steps.o + (n__ if (n__ := i) < steps.n else outside__(n__, steps.n))])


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


# python.sk:1330
def given__2(of, i):
    names = of.fn_.names
    if (not (size__21(names) != 0)):
        return at__47(of.vars_, i).v
    got = None
    if (at := at__27(names, i).v) is not None:
        for x in each__22(of.vars_):
            if same__2(x.name, at.text):
                got = x
    return got


# memory.sk:86
def pushBack__11(v, item):
    grow__17(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__128 := array__(v.items.a)).a[s__128.o + (n__ if (n__ := v.count) < s__128.n else outside__(n__, s__128.n))] = item
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# memory.sk:54
def all__13(v):
    return part__(array__(v.items.a), 0, v.count)


# python.sk:1200
def heads__1(y, vars_):
    names = Vec__4()
    for i in range(vars_.n):
        if (x := vars_.a[vars_.o + (n__ if (n__ := i) < vars_.n else outside__(n__, vars_.n))]) is not None:
            pushBack__3(names, target__1(y, x))
        else:
            pushBack__3(names, named__5(y, b'unread'))
    for i in range(vars_.n):
        if (x := vars_.a[vars_.o + (n__ if (n__ := i) < vars_.n else outside__(n__, vars_.n))]) is not None:
            boxes__1(y, x)
    return listed__1(all__6(names))


# python.sk:1386
def steps__1(y, all_):
    for i in range(all_.n):
        around = Vec__21()
        swap__(around, y.fresh, 0)
        y.at = all_.a[all_.o + (n__ if (n__ := i) < all_.n else outside__(n__, all_.n))].at
        does__1(y, all_.a[all_.o + (n__ if (n__ := i) < all_.n else outside__(n__, all_.n))])
        swap__(around, y.fresh, 0)
        for x in each__22(around):
            if ends__2(y.p, x.t):
                ending__2(y, all__17(around), rest__4(all_, (n__ if (n__ := i + 1) <= 4294967295 else over__())))
                return


# python.sk:1219
def framed__1(y):
    frame = y.frame
    lines = Vec__4()
    swap__(lines, y.lines, 0)
    if (size__3(frame.outer) != 0):
        say__4(y, b'nonlocal %', listed__1(all__6(frame.outer)))
    if frame.lands:
        say__4(y, b'% = object()', frame.mine)
    if ((not frame.lands) and (not frame.raises)):
        append__8(y.lines, all__6(lines))
        if (not (size__3(lines) != 0)):
            say__5(y, b'pass')
        return
    say__5(y, b'try:')
    for line in each__11(lines):
        pushBack__3(y.lines, filled__1(b'    %', array__([line])))
    on = text__1(b'raise Error__(e__.error) from None')
    if (around := frame.around) is not None:
        if (not frame.throws_):
            on = filled__1(b'raise Flown__(e__.error, %) from None', array__([around.mine]))
            around.lands = True
    if frame.lands:
        say__5(y, b'except Flown__ as e__:')
        say__4(y, b'    if e__.of is not %:', frame.mine)
        say__5(y, b'        raise')
        say__5(y, b'')
        say__4(y, b'    %', on)
    if frame.raises:
        say__5(y, b'except Error__ as e__:')
        say__4(y, b'    %', on)


# go.sk:1225
def fileOf__1(path):
    name = NONE__
    for part_ in split__1(all__2(path), 47):
        name = part_
    return text__2(name)


# python.sk:126
def say__3(y, what, of):
    say__6(y, filled__1(what, of))


# program.sk:1223
def fieldsOf__1(p, t):
    if (known_ := get__9(p.fielded, t)) is not None:
        return known_
    record = record__1(p, t.name)
    letters = Letters__1()
    for i in range(size__3(record.types)):
        put__11(letters, at__6(record.types, i).v, at__22(t.of, i).v)
    made = Fields__1()
    put__16(p.fielded, t, made)
    found = Fields__1()
    for i in range(size__4(record.fields)):
        field = at__2(record.fields, i)
        name = field.name.text
        if (get__10(found, name) is not None):
            raise Error__(error__4(field.name, b'% has a % already', array__([t.name, name])))
        pushBack__3(found.names, name)
        pushBack__2(found.types, typeOf__1(p, field, letters))
    put__16(p.fielded, t, found)
    return found


class Fields__1(Thing__):
    __slots__ = ('names', 'types',)
    things__ = {'names': 0, 'types': 0}

    def __init__(self, names=None, types=None):
        self.names = Vec__4() if names is None else names
        self.types = Vec__2() if types is None else types

    def copy__(self):
        return Fields__1(self.names.copy__(), self.types.copy__())

    def set__(self, x):
        self.names.set__(x.names)
        self.types.set__(x.types)


# memory.sk:113
def at__22(v, i):
    return item__(all__25(v), i)


# memory.sk:113
def at__23(v, i):
    return item__(all__31(v), i)


# python.sk:142
def own__2(y, name):
    if has__4(y.words, name):
        return filled__1(b'%_', array__([name]))
    return name


# python.sk:201
def zero__1(y, t):
    kind = t.kind
    if (kind == 2):
        return text__1(b'False')
    if (kind == 0):
        return text__1(b'0')
    if (kind == 8):
        return text__1(b'NONE__')
    if (kind == 10):
        all_ = Vec__4()
        for x in each__9(t.of):
            pushBack__3(all_, zero__1(y, x))
        return filled__1(b'(%)', array__([listed__1(all__6(all_))]))
    if (kind == 9):
        count = said__1(num__1(t.count))
        if isByte__1(to__1(t)):
            return filled__1(b'bytearray(%)', array__([count]))
        form = (b'[% for _ in range(%)]' if hasThings__1(to__1(t)) else b'[%] * %')
        return filled__1(form, array__([zero__1(y, to__1(t)), count]))
    if ((kind == 5) and is__2(t.name, b'Array')):
        return text__1((b'Array__(bytearray())' if isByte__1(to__1(t)) else b'Array__([])'))
    if isThing__1(t):
        return filled__1(b'%()', array__([class__1(y, t)]))
    return text__1(b'None')


# python.sk:158
def hasThings__1(t):
    if isThing__1(t):
        return True
    if ((t.kind != 7) and (t.kind != 10)):
        return False
    for x in each__9(t.of):
        if hasThings__1(x):
            return True
    return False


# python.sk:153
def isThing__1(t):
    return ((t.kind == 9) or ((t.kind == 5) and (not is__2(t.name, b'Any'))))


# python.sk:172
def depth__1(t):
    if ((t.kind == 9) and isThing__1(to__1(t))):
        return (n__ if (n__ := 1 + depth__1(to__1(t))) <= 4294967295 else over__())
    return 0


# python.sk:125
def say__4(y, what, of):
    say__6(y, filled__1(what, array__([of])))


# go.sk:416
def listed__1(all_):
    b = Vec__1()
    for i in range(all_.n):
        append__2(b, (b'' if (i == 0) else b', '))
        append__6(b, all_.a[all_.o + (n__ if (n__ := i) < all_.n else outside__(n__, all_.n))])
    return text__2(all__1(b))


# python.sk:124
def say__5(y, what):
    say__6(y, text__1(what))


# python.sk:242
def another__1(y, t, of):
    if (not hasThings__1(t)):
        return of
    if (t.kind == 5):
        return filled__1(b'%.copy__()', array__([of]))
    return filled__1(b'%(%)', array__([copier__1(y, t), of]))


# python.sk:899
def isDouble__1(t):
    return ((t.kind == 7) and (to__1(t).kind == 7))


# python.sk:909
def whatIs__1(t, of):
    return filled__1((b'%[0]' if isDouble__1(t) else b'%'), array__([of]))


# python.sk:268
def ended__1(y, t, of):
    return filled__1(b'%(%)', array__([ender__2(y, t), of]))


# python.sk:114
def say__6(y, what):
    b = Vec__1()
    for unread__129 in range((y.deep if (all__2(what).n != 0) else 0)):
        append__2(b, b'    ')
    append__6(b, what)
    pushBack__3(y.lines, text__2(all__1(b)))


# program.sk:1465
def ends__2(p, t):
    if isAround__1(t):
        t__132 = t.of
        def make__130(x):
            return ends__2(p, x)
        return anyOf__1(t__132, make__130)
    if (t.kind != 5):
        return False
    if (known_ := get__7(p.ending, t)) is not None:
        return known_
    put__12(p.ending, t, False)
    t__133 = (destroyOf__1(p, t) is not None)
    if not t__133:
        t__136 = fieldsOf__1(p, t).types
        def make__134(x):
            return ends__2(p, x)
        t__133 = anyOf__1(t__136, make__134)
    is_ = t__133
    put__12(p.ending, t, is_)
    return is_


# program.sk:1484
def destroyOf__1(p, t):
    got__137 = get__3(p.functions, text__1(b'destroy'))
    if got__137 is None:
        return None
    fns = got__137
    for f in each__6(fns.of):
        if (size__15(f.params) == 1):
            to_ = at__13(f.params, 0).v
            if (((to_.kind == 6) and to_.changes) and (to__1(to_).kind == 5)):
                if same__2(to__1(to_).name, t.name):
                    return f
    return None


class CppFrame__1(Thing__):
    __slots__ = ('kind', 'around', 'out', 'put', 'mine', 'result', 'throws_', 'breaks', 'left', 'kept', 'lands',)
    things__ = {'breaks': 0}

    def __init__(self, kind=0, around=None, out=None, put=None, mine=None, result=None, throws_=False, breaks=None, left=False, kept=False, lands=False):
        self.kind = kind
        self.around = around
        self.out = out
        self.put = put
        self.mine = mine
        self.result = result
        self.throws_ = throws_
        self.breaks = Vec__49() if breaks is None else breaks
        self.left = left
        self.kept = kept
        self.lands = lands

    def copy__(self):
        return CppFrame__1(self.kind, self.around, self.out, self.put, self.mine, self.result, self.throws_, self.breaks.copy__(), self.left, self.kept, self.lands)

    def set__(self, x):
        self.kind = x.kind
        self.around = x.around
        self.out = x.out
        self.put = x.put
        self.mine = x.mine
        self.result = x.result
        self.throws_ = x.throws_
        self.breaks.set__(x.breaks)
        self.left = x.left
        self.kept = x.kept
        self.lands = x.lands


class Map__16(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__50() if entries is None else entries
        self.slots = Vec__9() if slots is None else slots

    def copy__(self):
        return Map__16(self.entries.copy__(), self.slots.copy__())

    def set__(self, x):
        self.entries.set__(x.entries)
        self.slots.set__(x.slots)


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


# memory.sk:113
def at__24(v, i):
    return item__(all__32(v), i)


# cpp.sk:1252
def nameOf__1(w, of):
    name = own__1(w, of.fn_.name)
    params = Vec__4()
    for t in each__9(of.params):
        pushBack__3(params, typed__1(w, t))
    more = Vec__1()
    for x in each__28(of.letters.types):
        got__138 = x
        if got__138 is None:
            fatal__1(b'shiton: a letter of no type')
        t = got__138
        append__2(more, b'_')
        append__6(more, word__1(w, t))
    if (not (size__1(more) != 0)):
        append__2(more, b'_')
    while True:
        key = filled__1(b'%(%)', array__([name, listed__1(all__6(params))]))
        if (not has__4(w.taken, key)):
            put__3(w.taken, key, True)
            return name
        name = filled__1(b'%%', array__([name, text__2(all__1(more))]))


# types.sk:169
def slice___1(of, changes):
    return one__1(8, of, changes)


# memory.sk:58
def grow__3(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resize__(v.items, room, None)


# memory.sk:54
def all__14(v):
    return part__(array__(v.items.a), 0, v.count)


# program.sk:1208
def layout__1(p, t):
    if (t.kind != 5):
        return None
    return record__1(p, t.name).layout


# cpp.sk:238
def isBefore__1(t):
    return (((t.kind == 6) or (t.kind == 4)) or (t.kind == 7))


# cpp.sk:243
def isNullable__1(t):
    return (((t.kind == 6) or (t.kind == 11)) or (t.kind == 4))


# cpp.sk:304
def resultOf__1(w, t, throws_):
    return filled__1((b'Error<%>' if throws_ else b'%'), array__([typed__1(w, t)]))


# types.sk:229
def takes__1(t):
    return rest__5(all__25(t.of), 1)


# core.sk:96
def each__21(s):
    for i in range(s.n):
        yield s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))]


# cpp.sk:354
def closes__1(p, t):
    if ((t.kind != 11) or isFnOfC__1(t)):
        return False
    if (has__2(p.closures, t) or (iterated__1(t) is not None)):
        return True
    return (iterated__1(function__5(nothing__1(), array__([t]), False)) is not None)


# cpp.sk:337
def needs__1(w, t):
    if has__3(w.structs, t):
        return
    put__12(w.structs, t, True)
    if isForeign__1(w, t):
        for x in each__9(t.of):
            typed__1(w, x)
    else:
        for x in each__9(parts__1(w, t).types):
            typed__1(w, x)
    pushBack__2(w.order, t)


# typed.sk:957
def cppOf__1(w, x, v):
    if (xx := asVConst__1(x)) is not None:
        return cppOf__2(w, xx, v)
    if (xx := asVNull__1(x)) is not None:
        return cppOf__3(w, xx, v)
    if (xx := asVText__1(x)) is not None:
        return cppOf__4(w, xx, v)
    if (xx := asVEmbed__1(x)) is not None:
        return cppOf__5(w, xx, v)
    if (xx := asVFunction__1(x)) is not None:
        return cppOf__6(w, xx, v)
    if (xx := asVOfC__1(x)) is not None:
        return cppOf__7(w, xx, v)
    if (xx := asVPlaceOfC__1(x)) is not None:
        return cppOf__8(w, xx, v)
    if (xx := asVSize__1(x)) is not None:
        return cppOf__9(w, xx, v)
    if (xx := asVLocal__1(x)) is not None:
        return cppOf__10(w, xx, v)
    if (xx := asVGlobal__1(x)) is not None:
        return cppOf__11(w, xx, v)
    if (xx := asVNamed__1(x)) is not None:
        return cppOf__12(w, xx, v)
    if (xx := asVMade__1(x)) is not None:
        return cppOf__13(w, xx, v)
    if (xx := asVUntyped__1(x)) is not None:
        return cppOf__14(w, xx, v)
    if (xx := asVLambda__1(x)) is not None:
        return cppOf__15(w, xx, v)
    if (xx := asVClosure__1(x)) is not None:
        return cppOf__16(w, xx, v)
    if (xx := asVLater__1(x)) is not None:
        return cppOf__17(w, xx, v)
    if (xx := asVRaise__1(x)) is not None:
        return cppOf__18(w, xx, v)
    if (xx := asVAs__1(x)) is not None:
        return cppOf__19(w, xx, v)
    if (xx := asVWiden__1(x)) is not None:
        return cppOf__20(w, xx, v)
    if (xx := asVWrap__1(x)) is not None:
        return cppOf__21(w, xx, v)
    if (xx := asVTo__1(x)) is not None:
        return cppOf__22(w, xx, v)
    if (xx := asVCast__1(x)) is not None:
        return cppOf__23(w, xx, v)
    if (xx := asVTruth__1(x)) is not None:
        return cppOf__24(w, xx, v)
    if (xx := asVNot__1(x)) is not None:
        return cppOf__25(w, xx, v)
    if (xx := asVLogic__1(x)) is not None:
        return cppOf__26(w, xx, v)
    if (xx := asVCompare__1(x)) is not None:
        return cppOf__27(w, xx, v)
    if (xx := asVBinary__1(x)) is not None:
        return cppOf__28(w, xx, v)
    if (xx := asVWraps__1(x)) is not None:
        return cppOf__29(w, xx, v)
    if (xx := asVFlip__1(x)) is not None:
        return cppOf__30(w, xx, v)
    if (xx := asVSelect__1(x)) is not None:
        return cppOf__31(w, xx, v)
    if (xx := asVField__1(x)) is not None:
        return cppOf__32(w, xx, v)
    if (xx := asVBits__1(x)) is not None:
        return cppOf__33(w, xx, v)
    if (xx := asVIndex__1(x)) is not None:
        return cppOf__34(w, xx, v)
    if (xx := asVDeref__1(x)) is not None:
        return cppOf__35(w, xx, v)
    if (xx := asVAddress__1(x)) is not None:
        return cppOf__36(w, xx, v)
    if (xx := asVItems__1(x)) is not None:
        return cppOf__37(w, xx, v)
    if (xx := asVCount__1(x)) is not None:
        return cppOf__38(w, xx, v)
    if (xx := asVSlice__1(x)) is not None:
        return cppOf__39(w, xx, v)
    if (xx := asVSliced__1(x)) is not None:
        return cppOf__40(w, xx, v)
    if (xx := asVListed__1(x)) is not None:
        return cppOf__41(w, xx, v)
    if (xx := asVList__1(x)) is not None:
        return cppOf__42(w, xx, v)
    if (xx := asVTuple__1(x)) is not None:
        return cppOf__43(w, xx, v)
    if (xx := asVWhole__1(x)) is not None:
        return cppOf__44(w, xx, v)
    if (xx := asVNew__1(x)) is not None:
        return cppOf__45(w, xx, v)
    if (xx := asVMake__1(x)) is not None:
        return cppOf__46(w, xx, v)
    if (xx := asVConstruct__1(x)) is not None:
        return cppOf__47(w, xx, v)
    if (xx := asVNewConstruct__1(x)) is not None:
        return cppOf__48(w, xx, v)
    if (xx := asVCall__1(x)) is not None:
        return cppOf__49(w, xx, v)
    if (xx := asVCallOfC__1(x)) is not None:
        return cppOf__50(w, xx, v)
    if (xx := asVThrough__1(x)) is not None:
        return cppOf__51(w, xx, v)
    if (xx := asVBlock__1(x)) is not None:
        return cppOf__52(w, xx, v)
    if (xx := asVGot__1(x)) is not None:
        return cppOf__53(w, xx, v)
    fatal__1(b'sk: a Kind of none')


# memory.sk:58
def grow__4(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: CppGlobal__1(), CppGlobal__1.copy__)


# memory.sk:54
def all__15(v):
    return part__(array__(v.items.a), 0, v.count)


# cpp.sk:1368
def at__25(w, of):
    pushBack__3(w.lines, filled__1(b'#line % "%"', array__([said__1(num__1(of.line)), fileOf__1(of.path)])))


# cpp.sk:1357
def steps__2(w, all_):
    w.deep = (n__ if (n__ := w.deep + 1) <= 4294967295 else over__())
    for i in range(all_.n):
        at__25(w, all_.a[all_.o + (n__ if (n__ := i) < all_.n else outside__(n__, all_.n))].at)
        does__2(w, all_.a[all_.o + (n__ if (n__ := i) < all_.n else outside__(n__, all_.n))])
    w.deep = (n__ if 0 <= (n__ := w.deep - 1) else over__())


# cpp.sk:1019
def framed__2(w, first):
    frame = w.frame
    if frame.lands:
        insert__2(w.lines, first, filled__1(b'    i32 % = 0;', array__([frame.mine])))
    if frame.kept:
        t = resultOf__1(w, frame.result, frame.throws_)
        insert__2(w.lines, first, filled__1(b'    sk::Kept<%> ret__;', array__([t])))
    if (frame.throws_ and (frame.result is nothing__1())):
        pushBack__3(w.lines, text__1(b'    return Ok{};'))


# memory.sk:58
def grow__5(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resize__(v.items, room, None)


# program.sk:1444
def isOwner__1(p, t):
    if isAround__1(t):
        t__141 = t.of
        def make__139(x):
            return isOwner__1(p, x)
        return anyOf__1(t__141, make__139)
    if (t.kind != 5):
        return False
    if (known_ := get__7(p.owners, t)) is not None:
        return known_
    put__12(p.owners, t, False)
    t__142 = ((destroyOf__1(p, t) is not None) or (p.gc and is__2(t.name, b'Array')))
    if not t__142:
        t__145 = fieldsOf__1(p, t).types
        def make__143(x):
            return isOwner__1(p, x)
        t__142 = anyOf__1(t__145, make__143)
    is_ = t__142
    put__12(p.owners, t, is_)
    return is_


# cpp.sk:2023
def destroyer__1(p, t):
    if (t.kind == 5):
        if (f := destroyOf__1(p, t)) is not None:
            for x in each__8(f.instances):
                if (to__1(at__13(x.params, 0).v) is t):
                    return x
    return None


# memory.sk:52
def size__21(v):
    return v.count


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
        self.holds = Vec__51() if holds is None else holds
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


# memory.sk:114
def at__26(v, i):
    return item__(all__17(v), i)


# memory.sk:114
def at__27(v, i):
    return item__(all__33(v), i)


# program.sk:1327
def isFunctional__1(p, t):
    if (t.kind == 11):
        return True
    if isAround__1(t):
        t__148 = t.of
        def make__146(x):
            return isFunctional__1(p, x)
        return anyOf__1(t__148, make__146)
    if (t.kind != 5):
        return False
    if (known_ := get__7(p.calls, t)) is not None:
        return known_
    put__12(p.calls, t, False)
    t__151 = fieldsOf__1(p, t).types
    def make__149(x):
        return isFunctional__1(p, x)
    is_ = anyOf__1(t__151, make__149)
    put__12(p.calls, t, is_)
    return is_


# cpp.sk:1335
def isAgain__1(of):
    seen = Map__18()
    todo = Vec__13()
    pushBack__9(todo, of)
    while (size__7(todo) != 0):
        got__152 = pop__2(todo)
        if got__152 is None:
            fatal__1(b'shiton: nothing to look at')
        next_ = got__152
        for x in each__8(next_.calls):
            if (x is of):
                return True
            if (not has__10(seen, x.id_)):
                put__17(seen, x.id_, True)
                pushBack__9(todo, x)
    return False


# cpp.sk:309
def parts__1(w, t):
    made = Fields__1()
    if (t.kind == 10):
        for i in range(size__15(t.of)):
            pushBack__3(made.names, filled__1(b'_%', array__([said__1(num__1(i))])))
        append__5(made.types, all__25(t.of))
        return made
    fields = fieldsOf__1(w.p, t)
    for name in each__11(fields.names):
        pushBack__3(made.names, fieldIn__1(w, t, name))
    append__5(made.types, all__25(fields.types))
    return made


# cpp.sk:148
def joined__1(all_, by):
    b = Vec__1()
    for i in range(all_.n):
        append__2(b, (b'' if (i == 0) else by))
        append__6(b, all_.a[all_.o + (n__ if (n__ := i) < all_.n else outside__(n__, all_.n))])
    return text__2(all__1(b))


# program.sk:1198
def record__1(p, name):
    if (record := get__11(p.records, name)) is not None:
        return record
    made = record__2(p.names, name)
    put__8(p.records, name, made)
    return made


# cpp.sk:291
def wordOfC__1(name):
    b = Vec__1()
    append__2(b, b'C')
    for x in each__17(rest__2(all__2(name), 1)):
        if (x == 46):
            append__2(b, b'__')
        else:
            pushBack__1(b, x)
    return text__2(all__1(b))


# map.sk:91
def has__3(m, key):
    return (which__8(m, key) is not None)


# map.sk:147
def put__12(m, key, value):
    if (at := find__9(m, key)) is not None:
        at.v = value
    else:
        add__12(m, Keyed__11(key, value, hash__4(key)))


# cpp.sk:1946
def structOfC__1(w, b, t, layout):
    name = word__1(w, t)
    fields = fieldsOf__1(w.p, t)
    lines = Vec__1()
    places = Vec__1()
    packed = False
    size = said__1(num__1(layout.size))
    line__1(places, filled__1(b'static_assert(sizeof(%) == %);', array__([name, size])))
    if (not layout.plain):
        line__1(lines, filled__1(b'    union {\n        u8 all__[%];', array__([size])))
    for i in range(size__3(fields.names)):
        if (not (at__48(layout.wide, i).v != 0)):
            x = at__22(fields.types, i).v
            at_ = at__48(layout.at, i).v
            open_ = ((x.kind == 9) and (not (x.count != 0)))
            what = at__23(fields.names, i).v
            one = filled__1((b'% %__[];' if open_ else b'% %__;'), array__([typed__1(w, (at__22(x.of, 0).v if open_ else x)), what]))
            align = alignOf__1(w, x)
            packed = ((packed or ((at_ % some__(align)) != 0)) or (align > layout.align))
            from_ = said__1(num__1(at_))
            if layout.plain:
                line__1(lines, filled__1(b'    %', array__([one])))
            elif (at_ != 0):
                line__1(lines, filled__1(b'        struct { u8 to_%__[%]; % };', array__([what, from_, one])))
            else:
                line__1(lines, filled__1(b'        struct { % };', array__([one])))
            line__1(places, filled__1(b'static_assert(__builtin_offsetof(%, %__) == %);', array__([name, what, from_])))
    if (not layout.plain):
        append__2(lines, b'    };\n')
    line__1(b, filled__1(b'\nstruct %alignas(%) % {', array__([text__1((b'[[gnu::packed]] ' if packed else b'')), said__1(num__1(layout.align)), name])))
    append__3(b, all__1(lines))
    append__2(b, b'};\n')
    append__3(b, all__1(places))


# map.sk:69
def size__22(m):
    return size__38(m.entries)


class Keyed__7(Thing__):
    __slots__ = ('key', 'value', 'hash_',)
    things__ = {}

    def __init__(self, key=None, value=None, hash_=0):
        self.key = key
        self.value = value
        self.hash_ = hash_

    def copy__(self):
        return Keyed__7(self.key, self.value, self.hash_)

    def set__(self, x):
        self.key = x.key
        self.value = x.value
        self.hash_ = x.hash_


# memory.sk:113
def at__28(v, i):
    return (s__153 := all__34(v)).a[s__153.o + (n__ if (n__ := i) < s__153.n else outside__(n__, s__153.n))]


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


# numbers.sk:30
def append__9(b, n):
    if (n > 9):
        append__9(b, (n // 10))
    pushBack__1(b, (n__ if (n__ := 48 + (n__ if 0 <= (n__ := (n % 10)) <= 255 else over__())) <= 255 else over__()))


# memory.sk:113
def at__29(v, i):
    return (s__154 := all__35(v)).a[s__154.o + (n__ if (n__ := i) < s__154.n else outside__(n__, s__154.n))]


# map.sk:91
def has__4(m, key):
    return (which__7(m, key) is not None)


# memory.sk:113
def at__30(v, i):
    return item__(all__36(v), i)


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


# go.sk:85
def say__7(g, what):
    b = Vec__1()
    for unread__155 in range(g.deep):
        pushBack__1(b, 9)
    append__6(b, what)
    pushBack__3(g.lines, text__2(all__1(b)))


# go.sk:107
def once__2(g, name):
    count = (n__ if (n__ := orElse__2(get__8(g.counts, name), 0) + 1) <= 4294967295 else over__())
    put__15(g.counts, name, count)
    return filled__1(b'%__%', array__([name, said__1(num__1(count))]))


# memory.sk:86
def pushBack__12(v, item):
    grow__18(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__156 = item.copy__()
    (s__157 := array__(v.items.a)).a[s__157.o + (n__ if (n__ := v.count) < s__157.n else outside__(n__, s__157.n))].set__(t__156)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# memory.sk:54
def all__16(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:117
def each__22(v):
    for i in range(size__39(v)):
        yield at__47(v, i).v


# memory.sk:86
def pushBack__13(v, item):
    grow__19(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__158 := array__(v.items.a)).a[s__158.o + (n__ if (n__ := v.count) < s__158.n else outside__(n__, s__158.n))] = item
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# go.sk:101
def named__3(g, name):
    g.count = (n__ if (n__ := g.count + 1) <= 4294967295 else over__())
    return filled__1(b'%__%', array__([text__1(name), said__1(num__1(g.count))]))


# go.sk:1152
def heads__2(g, vars_, types):
    b = Vec__1()
    for i in range(types.n):
        append__2(b, (b'' if (i == 0) else b', '))
        name = text__1(b'_')
        if (x := vars_.a[vars_.o + (n__ if (n__ := i) < vars_.n else outside__(n__, vars_.n))]) is not None:
            name = local__1(g, x)
        append__6(b, name)
        append__2(b, b' ')
        append__6(b, goType__1(g, types.a[types.o + (n__ if (n__ := i) < types.n else outside__(n__, types.n))]))
    return text__2(all__1(b))


# go.sk:123
def goType__1(g, t):
    if (known_ := get__12(g.types, t)) is not None:
        return known_
    made = typeAs__1(g, t)
    put__18(g.types, t, made)
    return made


# go.sk:1170
def resulting__1(g, t):
    if ((t is nothing__1()) or (t.kind == 18)):
        return text__1(b'')
    return filled__1(b' %', array__([goType__1(g, t)]))


# go.sk:97
def say__8(g, what, of):
    say__7(g, filled__1(what, of))


# go.sk:561
def local__1(g, x):
    if (name := x.called) is not None:
        return name
    return own__3(g, x.name)


# memory.sk:54
def all__17(v):
    return part__(array__(v.items.a), 0, v.count)


# go.sk:1331
def ending__1(g, vars_, all_):
    b = Vec__1()
    i = vars_.n
    while (i != 0):
        i = (n__ if 0 <= (n__ := i - 1) else over__())
        if ends__2(g.p, vars_.a[vars_.o + (n__ if (n__ := i) < vars_.n else outside__(n__, vars_.n))].t):
            append__2(b, (b'' if (size__1(b) == 0) else b'; '))
            name = local__1(g, vars_.a[vars_.o + (n__ if (n__ := i) < vars_.n else outside__(n__, vars_.n))])
            append__6(b, filled__1(b'%(&%)', array__([ender__1(g, vars_.a[vars_.o + (n__ if (n__ := i) < vars_.n else outside__(n__, vars_.n))].t), name])))
    if (not (size__1(b) != 0)):
        steps__3(g, all_)
        return
    say__1(g, b'for range ending__(func() { % }) {', text__2(all__1(b)))
    g.deep = (n__ if (n__ := g.deep + 1) <= 4294967295 else over__())
    steps__3(g, all_)
    g.deep = (n__ if 0 <= (n__ := g.deep - 1) else over__())
    say__2(g, b'}')


# go.sk:1137
def lastly__1(g, t):
    if ((t is nothing__1()) or (t.kind == 18)):
        return
    if (size__3(g.lines) != 0):
        last = all__2(at__6(g.lines, (n__ if 0 <= (n__ := size__3(g.lines) - 1) else over__())).v)
        if begins__1(rest__2(last, min__1(g.deep, last.n)), b'return '):
            return
    say__2(g, b'panic("nothing comes here")')


# go.sk:1062
def framed__3(g, frame, was):
    lines = Vec__4()
    swap__(lines, g.lines, 0)
    swap__(g.lines, was, 0)
    if (frame.lands or frame.raises):
        around = text__1(b'nil')
        mine = text__1(b'nil')
        away = text__1(b'nil')
        if (of := frame.around) is not None:
            if (not frame.throws_):
                around = of.mine
                of.lands = True
        if frame.lands:
            mine = frame.mine
            say__1(g, b'% := new(frame__)', mine)
        if frame.yields:
            away = text__1(b'&away__1')
            say__2(g, b'away__1 := false')
            say__2(g, b'yield__ = away__(&away__1, yield__)')
        raises = text__1((b'true' if frame.raises else b'false'))
        say__8(g, b'defer func() { lands__(recover(), %, %, %, %) }()', array__([mine, around, raises, away]))
    append__8(g.lines, all__6(lines))


# go.sk:113
def own__3(g, name):
    if has__4(g.words, name):
        return filled__1(b'%__', array__([name]))
    return name


# go.sk:225
def ender__1(g, t):
    if (known_ := get__12(g.enders, t)) is not None:
        return known_
    name = once__2(g, text__1(b'end'))
    put__18(g.enders, t, name)
    pushBack__12(g.todo, Todo__1(name, None, t, None))
    return name


# core.sk:33
def max__1(a, b):
    return (b if (a < b) else a)


class Lexer__1(Thing__):
    __slots__ = ('path', 'tokens', 'comments', 'depths', 'brackets', 'line',)
    things__ = {'tokens': 0, 'comments': 0, 'depths': 0, 'brackets': 0}

    def __init__(self, path=None, tokens=None, comments=None, depths=None, brackets=None, line=0):
        self.path = path
        self.tokens = Vec__25() if tokens is None else tokens
        self.comments = Vec__7() if comments is None else comments
        self.depths = Vec__9() if depths is None else depths
        self.brackets = Vec__25() if brackets is None else brackets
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


# memory.sk:54
def all__18(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:58
def grow__6(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resize__(v.items, room, 0)


# memory.sk:58
def grow__7(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resize__(v.items, room, False)


# memory.sk:113
def at__31(v, i):
    return item__(all__37(v), i)


# memory.sk:54
def all__19(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:54
def all__20(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:52
def size__23(v):
    return v.count


# memory.sk:113
def at__32(v, i):
    return (s__159 := all__38(v)).a[s__159.o + (n__ if (n__ := i) < s__159.n else outside__(n__, s__159.n))]


# parse.sk:89
def now__1(p):
    return at__31(p.tokens, p.i).v


# parse.sk:1204
def item__2(p):
    first = now__1(p)
    attribute = Box__(None)
    noted = attributes__2(p, attribute)
    at = now__1(p)
    foreign = takes__2(p, b'extern')
    if takes__2(p, b'fn'):
        name = name__1(p)
        types = letters__1(p)
        head = head__2(p, True, True)
        if (word := attribute.v) is not None:
            if foreign:
                raise Error__(error__7(at, b'@% is of a function that is written here', all__2(word)))
        if (noted.cold and noted.inline):
            raise Error__(error__9(at, b'@cold keeps a function out of who calls it, and %', b'@inline puts it there'))
        body = None
        if foreign:
            ends__3(p)
        else:
            body = under__1(p, True, False)
        made = Function__1(types=taken__(types, Vec__4(), 0), head=head, body=body, foreign=foreign, said=noted.copy__())
        return asItem__1(made, name, first)
    if (word := attribute.v) is not None:
        raise Error__(error__7(at, b'@% is of a function', all__2(word)))
    if takes__2(p, b'struct'):
        return struct___1(p, first, foreign)
    if foreign:
        raise Error__(error__2(at, b'extern is a function or a struct'))
    if takes__2(p, b'enum'):
        members = Vec__41()
        need__1(p, b':')
        begins__2(p)
        while (not takes__3(p, 9)):
            name = name__1(p)
            value = None
            if takes__2(p, b'='):
                value = expression__1(p)
            pushBack__22(members, Member__1(name, copy__1(value)))
            ends__3(p)
        return asItem__2(Enum__1(members=taken__(members, Vec__41(), 0)), at, first)
    if takes__2(p, b'type'):
        name = name__1(p)
        types = letters__1(p)
        need__1(p, b'=')
        of = shape__1(p)
        ends__3(p)
        return asItem__3(Alias__1(types=taken__(types, Vec__4(), 0), of=of.copy__()), name, first)
    if (takes__2(p, b'const') or takes__2(p, b'var')):
        name = name__1(p)
        global_ = Global__1(constant=says__1(at, b'const'), of=None, value=None)
        if takes__2(p, b':'):
            global_.of = shape__1(p)
        if takes__2(p, b'='):
            global_.value = value__4(p)
            end__2(p)
        else:
            ends__3(p)
        return asItem__4(global_, name, first)
    raise Error__(error__7(at, b'a file is of functions, structs, enums, types, consts and vars, not %', all__2(said__6(at))))


# memory.sk:86
def pushBack__14(v, item):
    grow__10(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__160 = item.copy__()
    (s__161 := array__(v.items.a)).a[s__161.o + (n__ if (n__ := v.count) < s__161.n else outside__(n__, s__161.n))].set__(t__160)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# memory.sk:113
def at__33(v, i):
    return item__(all__39(v), i)


# style.sk:916
def waiting__1(y, line, column):
    while True:
        got__162 = comment__1(y)
        if got__162 is None:
            return
        comment = got__162
        if ((comment.token.line >= line) or (comment.token.column < column)):
            return
        yield comment.copy__()
        y.next_ = (n__ if (n__ := y.next_ + 1) <= 4294967295 else over__())


# memory.sk:54
def all__21(v):
    return part__(array__(v.items.a), 0, v.count)


# style.sk:1319
def attributes__1(f):
    if (name := f.said.exported) is not None:
        yield filled__3(b'@export_c(%)', all__2(name))
    if f.said.cold:
        yield text__1(b'@cold')
    if f.said.inline:
        yield text__1(b'@inline')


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


# style.sk:1331
def named__4(o, item, f):
    add__5(o, (b'extern fn ' if f.foreign else b'fn '))
    add__4(o, item.at.text)
    lettered__1(o, f.types)
    signed__2(o, f.head)


# style.sk:509
def goes__1(all_, o, body, function, open_, inside):
    l = link__1(all_, o)
    l.body = body
    l.open_ = copy__4(open_)
    if (body.chains and (inside or (not leaves__1(at__40(body.steps, 0), function)))):
        links__2(all_, at__40(body.steps, 0), inside)


# style.sk:1114
def fit__1(all_, depth):
    count = 1
    used = depth
    for i in range(size__40(all_)):
        t__163 = (n__ if (n__ := width__1(all__2(flat__1(at__49(all_, i).v.text))) + (0 if (i == 0) else 1)) <= 4294967295 else over__())
        used = (n__ if (n__ := used + t__163) <= 4294967295 else over__())
        if ((i != 0) and ((n__ if (n__ := used + (1 if isUnder__1(at__49(all_, i).v) else 0)) <= 4294967295 else over__()) <= 80)):
            count = (n__ if (n__ := i + 1) <= 4294967295 else over__())
    if isUnder__1(at__49(all_, (n__ if 0 <= (n__ := count - 1) else over__())).v):
        for i in range(1, count):
            if at__49(all_, i).v.leaves:
                return i
    return count


# memory.sk:114
def at__34(v, i):
    return item__(all__40(v), i)


# style.sk:472
def isUnder__1(l):
    return (((l.body is not None) or (l.parts is not None)) or (l.args is not None))


# tree.sk:346
def asWhole__1(u):
    return as__(u.is_, Whole__1)


# memory.sk:52
def size__24(v):
    return v.count


# memory.sk:114
def at__35(v, i):
    return item__(all__41(v), i)


# memory.sk:82
def cut__1(v, count):
    v.count = part__(all__41(v), 0, count).n


# memory.sk:86
def pushBack__15(v, item):
    grow__20(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__164 := array__(v.items.a)).a[s__164.o + (n__ if (n__ := v.count) < s__164.n else outside__(n__, s__164.n))] = item
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# memory.sk:126
def part__3(v, off, count):
    return part__(all__21(v), off, count)


# core.sk:96
def each__23(s):
    for i in range(s.n):
        yield s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))].copy__()


# style.sk:875
def saidBy__1(t):
    s = all__2(t.text)
    if ((s.n == 2) or (s.a[s.o + (n__ if (n__ := 2) < s.n else outside__(n__, s.n))] == 32)):
        return t.text
    return filled__3(b'// %', rest__2(s, 2))


# style.sk:896
def addLines__1(rows, lines, depth):
    filling = filledLines__1(lines, (n__ if 0 <= (n__ := 80 - depth) else over__()))
    for line in each__11(filling):
        r = row__1(depth)
        r.own = True
        add__4(r.rest, line)
        pushBack__15(rows, r)


# style.sk:43
def add__4(o, of):
    add__13(o, 0, of)


# style.sk:1344
def line__2(y, line, o):
    r = row__1(0)
    swap__(r.rest, o, 0)
    r.comment = beside__1(y, line)
    pushBack__15(y.rows, r)


# style.sk:858
def after__2(y, line):
    for i in range((n__ if (n__ := line + 1) <= 4294967295 else over__()), size__26(y.ends)):
        if (at__48(y.ends, i).v != 0):
            return i
    return 2147483647


# style.sk:1143
def linked__1(y, all_, depth, line):
    return linked__2(y, all_, depth, line, text__1(b''), 0, False)


# style.sk:44
def add__5(o, of):
    add__13(o, 0, text__1(of))


# style.sk:1338
def lettered__1(o, types):
    if (size__3(types) != 0):
        t__167 = o
        t__168 = size__3(types)
        def make__165(i):
            add__4(o, at__23(types, i).v)
        listed__2(t__167, b'<', t__168, b'>', make__165)


# style.sk:168
def typed__2(t):
    o = Vec__28()
    shape__2(o, t)
    return flat__1(o)


# style.sk:1432
def column__1(y, t, key, o, first):
    lead__1(y, t.line, 4, t.column, False, first)
    r = row__1(4)
    swap__(r.rest, o, 0)
    r.key = key
    r.comment = beside__1(y, t.line)
    pushBack__15(y.rows, r)


# style.sk:1441
def columned__1(y, t):
    rest__6(y, t.line, 4, t.column)


# memory.sk:114
def at__36(v, i):
    return (s__169 := all__42(v)).a[s__169.o + (n__ if (n__ := i) < s__169.n else outside__(n__, s__169.n))]


# style.sk:391
def whole__1(o, e):
    if (inner := asWithin__1(e)) is not None:
        whole__1(o, inner.of)
        return
    long = (asBinary__1(e) is not None)
    if (unary := asUnary__1(e)) is not None:
        if is__2(unary.op, b'not'):
            long = (asBinary__1(unary.of) is not None)
    if long:
        bracketed__1(o, e)
    else:
        express__1(o, e)


# style.sk:711
def links__1(all_, e, inside):
    o = Vec__28()
    if (lambda_ := asLambda__1(e)) is not None:
        add__5(o, b'fn')
        signed__2(o, lambda_.head)
        goes__1(all_, o, lambda_.body, True, None, inside)
        return
    if (giving := ending__3(e)) is not None:
        before__1(o, e)
        goes__1(all_, o, giving.body, False, None, inside)
        return
    if (value := asWhole__1(e)) is not None:
        add__4(o, typed__2(value.of))
        link__1(all_, o).parts = value.parts
        return
    args = None
    if (made := asNew__1(e)) is not None:
        if (parts := made.parts) is not None:
            add__5(o, b'new ')
            add__4(o, typed__2(made.of))
            link__1(all_, o).parts = parts
            return
        if (some := made.args) is not None:
            if (some.under != 0):
                args = some
                add__5(o, b'new ')
                add__4(o, typed__2(made.of))
                if (size__41(some.of) > some.under):
                    given__4(o, part__5(some.of, 0, (n__ if 0 <= (n__ := size__41(some.of) - some.under) else over__())))
    if (call := asCall__1(e)) is not None:
        if (call.args.under != 0):
            args = call.args
            first = (n__ if 0 <= (n__ := size__41(call.args.of) - call.args.under) else over__())
            if (first != 0):
                called__2(o, call, first)
            else:
                if (on := copy__1(call.on)) is not None:
                    express__1(o, on)
                    add__5(o, b'.')
                add__4(o, call.name)
                typesOf__1(o, call.types)
    if (some := args) is not None:
        link__1(all_, o).args = some
        if some.chains:
            links__1(all_, at__50(some.of, (n__ if 0 <= (n__ := size__41(some.of) - 1) else over__())), inside)
        return
    whole__1(o, e)
    link__1(all_, o)


# style.sk:494
def begin__1(all_, from_, o):
    append__12(o, all__43(at__49(all_, from_).v.text))
    swap__(at__49(all_, from_).v.text, o, 0)


# style.sk:850
def comment__1(y):
    if (y.next_ == size__23(y.comments)):
        return None
    return at__32(y.comments, y.next_).copy__()


# style.sk:1473
def spread__1(y, made):
    texts = Vec__52()
    resize__5(texts, size__24(y.rows))
    for run in runs__1(y, unnamed__1):
        align__1(y, texts, run.copy__())
    for i in range(size__24(y.rows)):
        if (r := at__35(y.rows, i).v) is not None:
            if (not (size__3(at__51(texts, i)) != 0)):
                t__170 = lines__1(r, 0)
                at__51(texts, i).set__(t__170)
    for i in range(size__24(y.rows)):
        if (r := at__35(y.rows, i).v) is not None:
            if ((all__2(r.comment).n != 0) and (size__3(at__51(texts, i)) > 1)):
                if (not beside__2(at__51(texts, i), r.comment, 0)):
                    return i
    t__173 = y
    def make__171(r, i):
        return ((all__2(r.comment).n > 0) and (size__3(at__51(texts, i)) == 1))
    alone = Iter__(runs__1, t__173, make__171)
    for run in alone:
        def make__174():
            for i in range(run.from_, run.to):
                yield width__1(all__2(at__6(at__51(texts, i), 0).v))
        column = most__1(Iter__(make__174))
        for i in range(run.from_, run.to):
            if (r := at__35(y.rows, i).v) is not None:
                if (not beside__2(at__51(texts, i), r.comment, column)):
                    return i
    for i in range(size__42(texts)):
        lines = at__51(texts, i)
        for line in each__11(lines):
            append__3(made, all__2(line))
            pushBack__1(made, 10)
        if (not (size__3(lines) != 0)):
            pushBack__1(made, 10)
    return None


class Row__1(Thing__):
    __slots__ = ('depth', 'rest', 'key', 'comment', 'own', 'inside', 'closes',)
    things__ = {'rest': 0}

    def __init__(self, depth=0, rest=None, key=None, comment=None, own=False, inside=False, closes=False):
        self.depth = depth
        self.rest = Vec__28() if rest is None else rest
        self.key = key
        self.comment = comment
        self.own = own
        self.inside = inside
        self.closes = closes

    def copy__(self):
        return Row__1(self.depth, self.rest.copy__(), self.key, self.comment, self.own, self.inside, self.closes)

    def set__(self, x):
        self.depth = x.depth
        self.rest.set__(x.rest)
        self.key = x.key
        self.comment = x.comment
        self.own = x.own
        self.inside = x.inside
        self.closes = x.closes


# style.sk:907
def insert__1(y, at, rows):
    old = made__(construct__4, Vec__8(), part__6(y.rows, at, (n__ if 0 <= (n__ := size__24(y.rows) - at) else over__())))
    cut__1(y.rows, at)
    append__13(y.rows, all__44(rows))
    append__13(y.rows, all__41(old))


# map.sk:69
def size__25(m):
    return size__43(m.entries)


# source.sk:238
def knowAll__1():
    know__1(b'fn extern struct enum type const var new if else for in while', 0)
    know__1(b'until loop do step block break return tail throw throws yield', 0)
    know__1(b'not mut true false null sizeof c', 0)
    know__1(b'or', 1)
    know__1(b'and', 2)
    know__1(b'== != < > <= >=', 4)
    know__1(b'|', 5)
    know__1(b'^', 6)
    know__1(b'&', 7)
    know__1(b'<< >>', 8)
    know__1(b'+ -', 9)
    know__1(b'* / %', 10)


# memory.sk:86
def pushBack__16(v, item):
    grow__6(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__176 := array__(v.items.a)).a[s__176.o + (n__ if (n__ := v.count) < s__176.n else outside__(n__, s__176.n))] = item
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# source.sk:365
def read__1(l, line):
    at = while___1(line, unnamed__2)
    if (at == line.n):
        return
    if begins__1(rest__2(line, at), b'//'):
        comment__2(l, token__1(l, 7, trimmed__1(rest__2(line, at)), (n__ if (n__ := at + 1) <= 4294967295 else over__())), True)
        return
    if (line.a[line.o + (n__ if (n__ := at) < line.n else outside__(n__, line.n))] == 9):
        raise Error__(wrongAt__1(l, (n__ if (n__ := at + 1) <= 4294967295 else over__()), b'a tab: a line is indented by spaces'))
    if (not (size__11(l.brackets) != 0)):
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
            comment__2(l, t, False)
        elif (kind != 6):
            bracket__1(l, t)
            pushBack__23(l.tokens, t)
        if ((kind == 3) or (kind == 4)):
            t__177 = (n__ if 0 <= (n__ := count - width__1(part__(s, 0, count))) else over__())
            more = (n__ if (n__ := more + t__177) <= 4294967295 else over__())
    if (not (size__11(l.brackets) != 0)):
        put__13(l, 10, (n__ if (n__ := line.n + 1) <= 4294967295 else over__()))


# memory.sk:99
def pop__1(v):
    if (not (v.count != 0)):
        return None
    v.count = (n__ if 0 <= (n__ := v.count - 1) else over__())
    return (s__178 := array__(v.items.a)).a[s__178.o + (n__ if (n__ := v.count) < s__178.n else outside__(n__, s__178.n))]


# source.sk:137
def quoted__1(s):
    by = (b'"' if (has__1(s, 39) and (not has__1(s, 34))) else b"'")
    made = Vec__1()
    append__2(made, by)
    append__3(made, s)
    append__2(made, by)
    return text__2(all__1(made))


# source.sk:66
def error__7(at, what, a):
    return error__8(at, filled__4(what, a, a, a))


# memory.sk:52
def size__26(v):
    return v.count


# source.sk:341
def put__13(l, kind, column):
    pushBack__23(l.tokens, token__1(l, kind, bytesOf__(b''), column))


# parse.sk:96
def says__1(t, what):
    return (((t.kind == 1) or (t.kind == 5)) and is__2(t.text, what))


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


# map.sk:73
def which__1(m, key):
    if (not (size__26(m.slots) != 0)):
        return None
    h = hash__2(key.copy__())
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__48(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__48(m.slots, at).v - 1) else over__())
        e = at__37(m.entries, i)
        if ((e.hash_ == h) and same__3(e.key.copy__(), key.copy__())):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


class Keyed__8(Thing__):
    __slots__ = ('key', 'value', 'hash_',)
    things__ = {'key': 0}

    def __init__(self, key=None, value=None, hash_=0):
        self.key = Form__1() if key is None else key
        self.value = value
        self.hash_ = hash_

    def copy__(self):
        return Keyed__8(self.key.copy__(), self.value, self.hash_)

    def set__(self, x):
        self.key.set__(x.key)
        self.value = x.value
        self.hash_ = x.hash_


# memory.sk:113
def at__37(v, i):
    return (s__179 := all__45(v)).a[s__179.o + (n__ if (n__ := i) < s__179.n else outside__(n__, s__179.n))]


# memory.sk:52
def size__27(v):
    return v.count


# map.sk:110
def find__3(m, key):
    got__180 = which__1(m, key.copy__())
    if got__180 is None:
        return None
    i = got__180
    return Field__(at__52(m.entries, i), 'value')


# types.sk:49
def hash__2(f):
    t = f.of
    h = (hash__1(t.name) ^ t.kind)
    for x in each__9(t.of):
        h = (((h ^ x.id_) * 16777619) & 4294967295)
    return ((h + (t.count & 4294967295)) & 4294967295)


# map.sk:139
def add__6(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__27(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__26(m.slots) * 3) <= 4294967295 else over__())):
        grow__21(m)
    slot__3(m, e.hash_, size__27(m.entries))
    pushBack__24(m.entries, e.copy__())


# map.sk:73
def which__2(m, key):
    if (not (size__26(m.slots) != 0)):
        return None
    h = hash__1(key)
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__48(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__48(m.slots, at).v - 1) else over__())
        e = at__53(m.entries, i)
        if ((e.hash_ == h) and same__2(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


# memory.sk:114
def at__38(v, i):
    return (s__181 := all__46(v)).a[s__181.o + (n__ if (n__ := i) < s__181.n else outside__(n__, s__181.n))]


# map.sk:28
def hash__3(bytes_):
    h = 2166136261
    for b in each__17(bytes_):
        h = (((h ^ b) * 16777619) & 4294967295)
    return h


# memory.sk:52
def size__28(v):
    return v.count


# map.sk:118
def grow__8(m):
    count = max__1((n__ if (n__ := size__26(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__2(m.slots, count)
    for i in range(size__28(m.entries)):
        slot__1(m, at__38(m.entries, i).hash_, i)


# map.sk:128
def slot__1(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__9(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__9(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())


# memory.sk:86
def pushBack__17(v, item):
    grow__22(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__182 = item.copy__()
    (s__183 := array__(v.items.a)).a[s__183.o + (n__ if (n__ := v.count) < s__183.n else outside__(n__, s__183.n))].set__(t__182)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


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


# memory.sk:58
def grow__9(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Map__17(), Map__17.copy__)


class Map__17(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__53() if entries is None else entries
        self.slots = Vec__9() if slots is None else slots

    def copy__(self):
        return Map__17(self.entries.copy__(), self.slots.copy__())

    def set__(self, x):
        self.entries.set__(x.entries)
        self.slots.set__(x.slots)


# memory.sk:54
def all__22(v):
    return part__(array__(v.items.a), 0, v.count)


# core.sk:29
def min__1(a, b):
    return (b if (b < a) else a)


# style.sk:1760
def notInStyle__1(path, number, want):
    line = upTo__1(want, 10)
    while True:
        if (line.n != 0):
            gives__184 = line
            break
        elif (want.n != 0):
            gives__184 = bytesOf__(b'an empty line')
            break
        else:
            gives__184 = bytesOf__(b'nothing')
            break
        break
    said_ = gives__184
    return error__7(placeOf__1(path, number), b'not in the style, which has here\n    %\nshiton --style writes it', said_)


# style.sk:1751
def placeOf__1(path, line):
    return Token__1(text=text__1(b''), path=path, line=line, column=1)


# memory.sk:58
def grow__10(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Item__1(), Item__1.copy__)


# map.sk:73
def which__3(m, key):
    if (not (size__26(m.slots) != 0)):
        return None
    h = hash__3(key)
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__48(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__48(m.slots, at).v - 1) else over__())
        e = at__39(m.entries, i)
        if ((e.hash_ == h) and same__4(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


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


# memory.sk:113
def at__39(v, i):
    return (s__185 := all__47(v)).a[s__185.o + (n__ if (n__ := i) < s__185.n else outside__(n__, s__185.n))]


# names.sk:277
def part__4(t, off, count):
    return part__(all__2(t), off, count)


# map.sk:110
def find__4(m, key):
    got__186 = which__9(m, key)
    if got__186 is None:
        return None
    i = got__186
    return Field__(at__54(m.entries, i), 'value')


# map.sk:139
def add__7(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__44(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__26(m.slots) * 3) <= 4294967295 else over__())):
        grow__23(m)
    slot__4(m, e.hash_, size__44(m.entries))
    pushBack__25(m.entries, e.copy__())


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


# memory.sk:53
def all__23(v):
    return part__(array__(v.items.a), 0, v.count)


# source.sk:49
def error__8(at, what):
    G__.wrong = Wrong__1(at=at, what=what)
    return 22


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


# memory.sk:53
def all__24(v):
    return part__(array__(v.items.a), 0, v.count)


# map.sk:91
def has__5(m, key):
    return (which__4(m, key) is not None)


class Checker__1(Thing__):
    __slots__ = ('p', 'of', 'letters', 'scopes', 'labels', 'checks', 'calls', 'count', 'frames', 'within',)
    things__ = {'scopes': 0, 'labels': 0, 'checks': 0, 'calls': 0, 'frames': 0}

    def __init__(self, p=None, of=None, letters=None, scopes=None, labels=None, checks=None, calls=None, count=0, frames=None, within=0):
        self.p = p
        self.of = of
        self.letters = letters
        self.scopes = Vec__54() if scopes is None else scopes
        self.labels = Vec__55() if labels is None else labels
        self.checks = Vec__56() if checks is None else checks
        self.calls = Vec__57() if calls is None else calls
        self.count = count
        self.frames = Vec__58() if frames is None else frames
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
        self.vars_ = Vec__21() if vars_ is None else vars_
        self.body = Vec__45() if body is None else body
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


# memory.sk:86
def pushBack__18(v, item):
    grow__24(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__187 := array__(v.items.a)).a[s__187.o + (n__ if (n__ := v.count) < s__187.n else outside__(n__, s__187.n))] = item
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# check.sk:527
def value__3(k, e, want, by):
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


class VConst__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VConst__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


# program.sk:155
def asValue__1(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# map.sk:110
def find__5(m, key):
    got__188 = which__10(m, key)
    if got__188 is None:
        return None
    i = got__188
    return Field__(at__55(m.entries, i), 'value')


# map.sk:139
def add__8(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__32(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__26(m.slots) * 3) <= 4294967295 else over__())):
        grow__25(m)
    slot__5(m, e.hash_, size__32(m.entries))
    pushBack__26(m.entries, e.copy__())


# numbers.sk:15
def signed__1(below, size):
    return Num__1((below and (size != 0)), size)


# memory.sk:58
def grow__11(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Column__1(), Column__1.copy__)


# map.sk:110
def find__6(m, key):
    got__189 = which__11(m, key)
    if got__189 is None:
        return None
    i = got__189
    return Field__(at__56(m.entries, i), 'value')


# map.sk:139
def add__9(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__35(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__26(m.slots) * 3) <= 4294967295 else over__())):
        grow__26(m)
    slot__6(m, e.hash_, size__35(m.entries))
    pushBack__27(m.entries, e.copy__())


# map.sk:110
def find__7(m, key):
    got__190 = which__12(m, key)
    if got__190 is None:
        return None
    i = got__190
    return Field__(at__57(m.entries, i), 'value')


# map.sk:139
def add__10(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__31(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__26(m.slots) * 3) <= 4294967295 else over__())):
        grow__27(m)
    slot__7(m, e.hash_, size__31(m.entries))
    pushBack__28(m.entries, e.copy__())


# map.sk:95
def get__5(m, key):
    got__191 = which__12(m, key)
    if got__191 is None:
        return None
    i = got__191
    return at__17(m.entries, i).value


# map.sk:91
def has__6(m, key):
    return (which__11(m, key) is not None)


class Body__1(Thing__):
    __slots__ = ('steps', 'chains',)
    things__ = {'steps': 0}

    def __init__(self, steps=None, chains=False):
        self.steps = Vec__59() if steps is None else steps
        self.chains = chains

    def copy__(self):
        return Body__1(self.steps.copy__(), self.chains)

    def set__(self, x):
        self.steps.set__(x.steps)
        self.chains = x.chains


# memory.sk:52
def size__29(v):
    return v.count


# memory.sk:113
def at__40(v, i):
    return (s__192 := all__48(v)).a[s__192.o + (n__ if (n__ := i) < s__192.n else outside__(n__, s__192.n))]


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


# map.sk:91
def has__7(m, key):
    return (which__2(m, key) is not None)


# map.sk:91
def has__8(m, key):
    return (which__12(m, key) is not None)


# map.sk:91
def has__9(m, key):
    return (which__10(m, key) is not None)


# program.sk:770
def wrapping__1(name):
    if is__2(name, b'wrapAdd'):
        return text__1(b'+')
    if is__2(name, b'wrapSub'):
        return text__1(b'-')
    if is__2(name, b'wrapMul'):
        return text__1(b'*')
    return None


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


# memory.sk:52
def size__30(v):
    return v.count


# memory.sk:113
def at__41(v, i):
    return (s__193 := all__49(v)).a[s__193.o + (n__ if (n__ := i) < s__193.n else outside__(n__, s__193.n))]


# memory.sk:58
def grow__12(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resize__(v.items, room, None)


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


# tree.sk:694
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


# program.sk:685
def madeAs__1(p, name):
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


# memory.sk:53
def all__25(v):
    return part__(array__(v.items.a), 0, v.count)


# types.sk:193
def function__5(result, takes, throws_):
    t = Type__1(kind=11, name=text__1(b''), throws_=throws_)
    pushBack__2(t.of, result)
    append__5(t.of, takes)
    return theOne__1(t)


# program.sk:742
def isOneOf__1(words_, all_):
    if same__1(all_, words_):
        return True
    joint = bytesOf__(b' or ')
    if (all_.n < (n__ if (n__ := words_.n + joint.n) <= 4294967295 else over__())):
        return False
    return ((begins__3(all_, words_) and begins__3(rest__2(all_, words_.n), joint)) or ends__1(all_, words_))


# memory.sk:113
def at__42(v, i):
    return item__(all__50(v), i)


# map.sk:95
def get__6(m, key):
    got__194 = which__10(m, key)
    if got__194 is None:
        return None
    i = got__194
    return at__18(m.entries, i).value


# map.sk:73
def which__4(m, key):
    if (not (size__26(m.slots) != 0)):
        return None
    h = hash__1(key)
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__48(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__48(m.slots, at).v - 1) else over__())
        e = at__19(m.entries, i)
        if ((e.hash_ == h) and same__2(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


# types.sk:455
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
def append__10(b, t):
    if (t.kind == 6):
        append__2(b, (b'*mut ' if t.changes else b'*'))
        append__10(b, to__1(t))
    elif (t.kind == 8):
        append__2(b, (b'[]mut ' if t.changes else b'[]'))
        append__10(b, to__1(t))
    elif (t.kind == 9):
        append__2(b, b'[')
        append__4(b, t.count)
        append__2(b, b']')
        append__10(b, to__1(t))
    elif (t.kind == 7):
        append__2(b, b'?')
        append__10(b, to__1(t))
    elif (t.kind == 10):
        append__2(b, b'(')
        listed__3(b, all__25(t.of))
        append__2(b, b')')
    elif (item := iterated__1(t)) is not None:
        append__2(b, b'Iter<')
        append__10(b, item)
        append__2(b, b'>')
    elif (t.kind == 11):
        append__2(b, (b'c.fn(' if isFnOfC__1(t) else b'fn('))
        listed__3(b, takes__1(t))
        if (t.count != 0):
            append__2(b, (b', ...' if (size__15(t.of) > 1) else b'...'))
        append__2(b, (b') throws' if t.throws_ else b')'))
        if (to__1(t) is not nothing__1()):
            append__2(b, b' -> ')
            append__10(b, to__1(t))
    elif (t.kind == 17):
        append__2(b, b'a function')
    else:
        append__6(b, t.name)
        if (size__15(t.of) != 0):
            append__2(b, b'<')
            listed__3(b, all__25(t.of))
            append__2(b, b'>')


# memory.sk:58
def grow__13(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resize__(v.items, room, None)


# map.sk:110
def find__8(m, key):
    got__195 = which__4(m, key)
    if got__195 is None:
        return None
    i = got__195
    return Field__(at__58(m.entries, i), 'value')


# map.sk:139
def add__11(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__33(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__26(m.slots) * 3) <= 4294967295 else over__())):
        grow__28(m)
    slot__8(m, e.hash_, size__33(m.entries))
    pushBack__29(m.entries, e.copy__())


# memory.sk:52
def size__31(v):
    return v.count


# memory.sk:53
def all__26(v):
    return part__(array__(v.items.a), 0, v.count)


# types.sk:397
def which__5(l, name):
    for i in range(size__3(l.names)):
        if same__2(at__23(l.names, i).v, name):
            return i
    return None


# memory.sk:114
def at__43(v, i):
    return item__(all__4(v), i)


# memory.sk:86
def pushBack__19(v, item):
    grow__29(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__196 := array__(v.items.a)).a[s__196.o + (n__ if (n__ := v.count) < s__196.n else outside__(n__, s__196.n))] = item
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# memory.sk:52
def size__32(v):
    return v.count


# memory.sk:53
def all__27(v):
    return part__(array__(v.items.a), 0, v.count)


# check.sk:835
def given__3(k, v, t, at, widen):
    some__1(v)
    got_ = fitted__1(k, v, t, widen)
    got__197 = got_
    if got__197 is None:
        raise Error__(error__8(at, misfit__1(k, v, t)))
    got = got__197
    return got


# typed.sk:233
def asVNull__1(u):
    return as__(u.is_, VNull__1)


# typed.sk:241
def asVText__1(u):
    return as__(u.is_, VText__1)


# typed.sk:249
def asVEmbed__1(u):
    return as__(u.is_, VEmbed__1)


# typed.sk:257
def asVFunction__1(u):
    return as__(u.is_, VFunction__1)


# typed.sk:265
def asVOfC__1(u):
    return as__(u.is_, VOfC__1)


# typed.sk:561
def asVWhole__1(u):
    return as__(u.is_, VWhole__1)


# typed.sk:545
def asVList__1(u):
    return as__(u.is_, VList__1)


# typed.sk:577
def asVMake__1(u):
    return as__(u.is_, VMake__1)


# typed.sk:361
def asVAs__1(u):
    return as__(u.is_, VAs__1)


# memory.sk:117
def each__24(v):
    for i in range(size__45(v)):
        yield at__59(v, i).v


# program.sk:639
def lives__1(p, t):
    return ((t.kind == 5) and has__4(p.news, t.name))


# program.sk:1259
def isAround__1(t):
    return (((t.kind == 7) or (t.kind == 9)) or (t.kind == 10))


# program.sk:1251
def anyOf__1(all_, right):
    for t in each__9(all_):
        if right(t):
            return True
    return False


# map.sk:95
def get__7(m, key):
    got__198 = which__8(m, key)
    if got__198 is None:
        return None
    i = got__198
    return at__60(m.entries, i).value


# source.sk:123
def filled__4(what, a, b, d):
    made = Vec__1()
    at = 0
    for letter in each__17(bytesOf__(what)):
        if (letter != 37):
            pushBack__1(made, letter)
        else:
            append__3(made, (a if (at == 0) else (b if (at == 1) else d)))
            at = (n__ if -2147483648 <= (n__ := at + 1) <= 2147483647 else over__())
    return text__2(all__1(made))


# program.sk:1288
def lacks__1(p, t):
    if (((t.kind == 6) or (t.kind == 11)) or (t.kind == 4)):
        return filled__3(b'% is one', all__2(said__5(t)))
    if ((t.kind == 9) or (t.kind == 10)):
        for x in each__9(t.of):
            if (why := lacks__1(p, x)) is not None:
                return why
    if (t.kind != 5):
        return None
    got__199 = get__13(p.zeros, t)
    if got__199 is not None:
        known_ = got__199[0]
        return known_
    put__19(p.zeros, t, None)
    fields = fieldsOf__1(p, t)
    for i in range(size__3(fields.names)):
        of = at__22(fields.types, i).v
        if (why := lacks__1(p, of)) is not None:
            while True:
                if (of.kind == 5):
                    gives__200 = why
                    break
                else:
                    gives__200 = filled__1(b'%.% is %', array__([t.name, at__23(fields.names, i).v, said__5(of)]))
                    break
                break
            all_ = gives__200
            put__19(p.zeros, t, all_)
            return all_
    return None


# memory.sk:52
def size__33(v):
    return v.count


# memory.sk:53
def all__28(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:53
def all__29(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:113
def at__44(v, i):
    return item__(all__51(v), i)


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


# memory.sk:52
def size__34(v):
    return v.count


# types.sk:290
def isOpen__1(t):
    if (t.kind == 12):
        return True
    for x in each__9(t.of):
        if isOpen__1(x):
            return True
    return False


# memory.sk:58
def grow__14(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resize__(v.items, room, None)


# memory.sk:52
def size__35(v):
    return v.count


# memory.sk:53
def all__30(v):
    return part__(array__(v.items.a), 0, v.count)


# map.sk:147
def put__14(m, key, value):
    if (at := find__10(m, key)) is not None:
        at.v = value
    else:
        add__14(m, Keyed__10(key, value, hash__4(key)))


class Layout__1(Thing__):
    __slots__ = ('size', 'align', 'bits', 'at', 'wide', 'plain', 'opaque',)
    things__ = {'bits': 0, 'at': 0, 'wide': 0}

    def __init__(self, size=0, align=0, bits=None, at=None, wide=None, plain=False, opaque=False):
        self.size = size
        self.align = align
        self.bits = Vec__4() if bits is None else bits
        self.at = Vec__9() if at is None else at
        self.wide = Vec__9() if wide is None else wide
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


# program.sk:1574
def keepsSound__1(p, t, at):
    record = record__1(p, t.name)
    kept = keptBy__1(p, record)
    for i in range(size__15(t.of)):
        if has__11(kept, at__6(record.types, i).v):
            of = at__22(t.of, i).v
            if (isShort__1(p, of) and (not (is__2(t.name, b'CPtr') and (layout__1(p, of) is not None)))):
                raise Error__(error__6(at, array__([b"a % keeps no %: a pointer is a parameter's or a local's, ", b'and %']), array__([t.name, said__5(of), why__1(p, of)])))
            while True:
                if p.gc:
                    gives__201 = ends__2(p, of)
                    break
                else:
                    gives__201 = isOwner__1(p, of)
                    break
                break
            ends_ = gives__201
            if (ends_ and (not is__2(t.name, b'Ref'))):
                raise Error__(error__6(at, array__([b'a % destroys none of what is in it: no % of %, which is ', b'an owner']), array__([t.name, t.name, said__5(of)])))
            sound__2(p, of, at, isBehind__1(t.name))


# types.sk:165
def pointer__1(to, changes):
    return one__1(6, to, changes)


class Scope__1(Thing__):
    __slots__ = ('of',)
    things__ = {'of': 0}

    def __init__(self, of=None):
        self.of = Vec__21() if of is None else of

    def copy__(self):
        return Scope__1(self.of.copy__())

    def set__(self, x):
        self.of.set__(x.of)


# memory.sk:86
def pushBack__20(v, item):
    grow__30(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__202 := array__(v.items.a)).a[s__202.o + (n__ if (n__ := v.count) < s__202.n else outside__(n__, s__202.n))] = item
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# check.sk:117
def isParameter__1(p, t, name):
    if isOwner__1(p, t):
        raise Error__(error__3(name, b'a % is not copied: a parameter is a pointer to it', said__5(t)))


# check.sk:210
def declared__1(k, at, given_):
    name = at.text
    if is__2(name, b'_'):
        sound__1(k.p, given_, at)
        unread = variable__1(name, given_, at, depth__2(k))
        unread.read = True
        return unread
    if (find__11(k, name) is not None):
        raise Error__(error__3(at, b'% is there already', name))
    if shadows__1(k.p, at):
        raise Error__(error__3(at, b"% is a global's name", name))
    if (labelOf__1(k, name) is not None):
        raise Error__(error__3(at, b'% is the name of a block around this', name))
    if ((given_.kind == 14) or (given_.kind == 15)):
        raise Error__(error__4(at, b'% is given its type: %: T = ...', array__([name, name])))
    if ((given_ is nothing__1()) or (given_.kind == 18)):
        raise Error__(error__3(at, b'this gives nothing to name %', name))
    t = (int__1(2) if (given_.kind == 13) else given_)
    sound__1(k.p, t, at)
    k.count = (n__ if (n__ := k.count + 1) <= 4294967295 else over__())
    made = variable__1(name, t, at, depth__2(k))
    made.number = k.count
    pushBack__13(at__61(k.scopes, (n__ if 0 <= (n__ := size__46(k.scopes) - 1) else over__())).v.of, made)
    return made


# check.sk:128
def wholeOf__1(k, t, body):
    got__203 = k.of
    if got__203 is None:
        return
    x = got__203
    f = x.fn_
    got__204 = at__27(f.names, 0).v
    if got__204 is None:
        return
    first = got__204
    name = first.text
    fields = fieldsOf__1(k.p, t)
    left = Vec__4()
    for i in range(size__3(fields.names)):
        if (lacks__1(k.p, at__22(fields.types, i).v) is not None):
            pushBack__3(left, at__23(fields.names, i).v)
    if (not (size__3(left) != 0)):
        return
    if (f.throws_ and ends__2(k.p, t)):
        raise Error__(error__6(f.at, array__([b'a construct of a % throws nothing: what is half made would ', b'end, and % is none yet']), array__([said__5(t), at__6(left, 0).v])))
    lacks_ = orElse__1(lacks__1(k.p, t), text__1(b''))
    for i in range(size__29(body.steps)):
        if (size__3(left) != 0):
            s = at__40(body.steps, i)
            while True:
                if (of := asAssign__1(s)) is not None:
                    if is__2(of.op, b'='):
                        if (field := asField__1(of.to)) is not None:
                            if (to_ := asName__1(field.of)) is not None:
                                if same__2(to_.name, name):
                                    if (not mentions__1(of.value, name)):
                                        t__207 = left
                                        def make__205(y):
                                            return (not same__2(y.v, field.name))
                                        only__1(t__207, make__205)
                                        break
                if (mentions__2(s, name) or mentions__2(s, None)):
                    raise Error__(error__6(s.first, array__([b'%.% is said before this: it is of zeros, and % has ', b'none']), array__([name, at__6(left, 0).v, lacks_])))
                break
    if (size__3(left) != 0):
        raise Error__(error__4(f.at, b'this construct never says %.%, which there are no zeros of: %', array__([name, at__6(left, 0).v, lacks_])))


# memory.sk:107
def append__11(v, items):
    grow__19(v, (n__ if (n__ := v.count + items.n) <= 4294967295 else over__()))
    copy__(part__(array__(v.items.a), v.count, items.n), items)
    v.count = (n__ if (n__ := v.count + items.n) <= 4294967295 else over__())


# steps.sk:11
def block___1(k, b, to_):
    enter__1(k)
    leaves = False
    for i in range(size__29(b.steps)):
        s = at__40(b.steps, i)
        if leaves:
            raise Error__(error__2(s.first, b'nothing comes here'))
        done = step___1(k, s, s.at)
        pushBack__30(to_, done.act.copy__())
        leaves = done.leaves
    leave__1(k)
    return leaves


# memory.sk:117
def each__25(v):
    for i in range(size__47(v)):
        yield at__62(v, i).v


# check.sk:338
def outlives__1(k, x):
    calls = isFunctional__1(k.p, x.t)
    seen = Vec__51()
    todo = Vec__51()
    add__15(todo, x.held)
    got__208 = k.of
    if got__208 is None:
        return
    of = got__208
    yielded = ((x.depth == 0) and is__2(x.what, b'yielded'))
    what = filled__3((b'a function %' if (calls and (not isShort__1(k.p, x.t))) else b'a pointer %'), all__2(x.what))
    while (size__48(todo) != 0):
        got__209 = pop__3(todo)
        if got__209 is None:
            return
        h = got__209
        deep = h.of.depth
        while True:
            if contains__1(seen, h.copy__()):
                break
            pushBack__31(seen, h.copy__())
            if ((h.how == 0) and ((n__ if -2147483648 <= (n__ := deep) <= 2147483647 else over__()) > x.depth)):
                if (yielded and of.fn_.yields):
                    of.near = True
                else:
                    pushBack__32(k.p.late, Late__1(x.t, None, of, x.at, filled__1(b'%: it may be to %, which ends before that', array__([what, h.of.name]))))
            if ((h.how == 3) and ((n__ if -2147483648 <= (n__ := deep) <= 2147483647 else over__()) > x.depth)):
                if (by := h.of.turns) is not None:
                    if yielded:
                        pushBack__9(by.after, of)
                    else:
                        turn__1(k, by, x.at, what, x.t)
            if (h.how == 2):
                if (calls and ((n__ if -2147483648 <= (n__ := deep) <= 2147483647 else over__()) > x.depth)):
                    raise Error__(error__5(x.at, array__([b'%: it goes through what is of this block, which ', b'ends before that']), what))
                append__14(todo, all__52(h.of.holds))
            if (h.how == 1):
                kept = (h.of.param and (((x.depth < 0) and (not isTrusted__1(k, h.of))) or ((x.depth < (n__ if -2147483648 <= (n__ := deep) <= 2147483647 else over__())) and isWithin__1(x, h.of))))
                if kept:
                    raise Error__(error__6(x.at, array__([b'%: it is one that % was given with, and is not ', b'kept past the call']), array__([what, h.of.name])))
                append__14(todo, all__52(h.of.holds))
            break


# memory.sk:117
def each__26(v):
    for i in range(size__49(v)):
        yield at__63(v, i).copy__()


# check.sk:481
def called__1(k, x):
    seen = Vec__51()
    todo = Vec__51()
    add__15(todo, x.held)
    while (size__48(todo) != 0):
        got__210 = pop__3(todo)
        if got__210 is None:
            return
        h = got__210
        of = Hold__1(0, h.of)
        if (not contains__1(seen, of.copy__())):
            pushBack__31(seen, of.copy__())
            append__14(todo, all__52(h.of.holds))
            if (h.of.throws_ or (h.of.param and isFunctional__1(k.p, h.of.t))):
                raise Error__(error__5(x.at, array__([b'a % may call this as it ends, and it may throw: ', b'nobody is there to take an error']), said__5(x.t)))


# memory.sk:99
def pop__2(v):
    if (not (v.count != 0)):
        return None
    v.count = (n__ if 0 <= (n__ := v.count - 1) else over__())
    return (s__211 := array__(v.items.a)).a[s__211.o + (n__ if (n__ := v.count) < s__211.n else outside__(n__, s__211.n))]


# memory.sk:117
def each__27(v):
    for i in range(size__50(v)):
        yield at__64(v, i).copy__()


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


# program.sk:1353
def nobodys__1(p, t):
    if (t.kind == 6):
        return has__2(p.heap, to__1(t))
    if (((t.kind == 8) or (t.kind == 4)) or (t.kind == 11)):
        return False
    while True:
        if (t.kind == 5):
            gives__212 = fieldsOf__1(p, t).types
            break
        else:
            gives__212 = t.of
            break
        break
    all_ = gives__212
    t__215 = all_
    def make__213(x):
        return (not nobodys__1(p, x))
    return (not anyOf__1(t__215, make__213))


# map.sk:69
def size__36(m):
    return size__51(m.entries)


class Keyed__10(Thing__):
    __slots__ = ('key', 'value', 'hash_',)
    things__ = {}

    def __init__(self, key=None, value=None, hash_=0):
        self.key = key
        self.value = value
        self.hash_ = hash_

    def copy__(self):
        return Keyed__10(self.key, self.value, self.hash_)

    def set__(self, x):
        self.key = x.key
        self.value = x.value
        self.hash_ = x.hash_


# memory.sk:113
def at__45(v, i):
    return (s__216 := all__53(v)).a[s__216.o + (n__ if (n__ := i) < s__216.n else outside__(n__, s__216.n))]


# map.sk:73
def which__6(m, key):
    if (not (size__26(m.slots) != 0)):
        return None
    h = hash__4(key)
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__48(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__48(m.slots, at).v - 1) else over__())
        e = at__45(m.entries, i)
        if ((e.hash_ == h) and same__5(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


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


# map.sk:73
def which__7(m, key):
    if (not (size__26(m.slots) != 0)):
        return None
    h = hash__1(key)
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__48(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__48(m.slots, at).v - 1) else over__())
        e = at__65(m.entries, i)
        if ((e.hash_ == h) and same__2(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


# memory.sk:114
def at__46(v, i):
    return (s__217 := all__54(v)).a[s__217.o + (n__ if (n__ := i) < s__217.n else outside__(n__, s__217.n))]


# memory.sk:52
def size__37(v):
    return v.count


# map.sk:118
def grow__15(m):
    count = max__1((n__ if (n__ := size__26(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__2(m.slots, count)
    for i in range(size__37(m.entries)):
        slot__2(m, at__46(m.entries, i).hash_, i)


# map.sk:128
def slot__2(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__9(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__9(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())


# memory.sk:86
def pushBack__21(v, item):
    grow__31(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__218 = item.copy__()
    (s__219 := array__(v.items.a)).a[s__219.o + (n__ if (n__ := v.count) < s__219.n else outside__(n__, s__219.n))].set__(t__218)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# map.sk:95
def get__8(m, key):
    got__220 = which__13(m, key)
    if got__220 is None:
        return None
    i = got__220
    return at__66(m.entries, i).value


# map.sk:147
def put__15(m, key, value):
    if (at := find__12(m, key)) is not None:
        at.v = value
    else:
        add__16(m, Keyed__12(key, value, hash__1(key)))


# memory.sk:58
def grow__16(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: PyTodo__1(), PyTodo__1.copy__)


# typed.sk:1566
def box__2(s):
    if (x := asDoIf__1(s)) is not None:
        box__3(x)
        return
    if (x := asDoFor__1(s)) is not None:
        box__4(x)
        return
    if (x := asDoEach__1(s)) is not None:
        box__5(x)
        return
    if (x := asDoLoop__1(s)) is not None:
        box__6(x)
        return
    if (x := asDoStep__1(s)) is not None:
        box__7(x)
        return
    if (x := asDoBlock__1(s)) is not None:
        box__8(x)
        return
    if (x := asDoBreak__1(s)) is not None:
        box__9(x)
        return
    if (x := asDoYield__1(s)) is not None:
        box__10(x)
        return
    if (x := asDoReturn__1(s)) is not None:
        box__11(x)
        return
    if (x := asDoTail__1(s)) is not None:
        box__12(x)
        return
    if (x := asDoThrow__1(s)) is not None:
        box__13(x)
        return
    if (x := asDoLocal__1(s)) is not None:
        box__14(x)
        return
    if (x := asDoNames__1(s)) is not None:
        box__15(x)
        return
    if (x := asDoAssign__1(s)) is not None:
        box__16(x)
        return
    if (x := asDoChange__1(s)) is not None:
        box__17(x)
        return
    if (x := asDoSay__1(s)) is not None:
        box__18(x)
        return
    if (x := asDoOtherwise__1(s)) is not None:
        box__19(x)
        return
    fatal__1(b'sk: a Act of none')


# memory.sk:113
def at__47(v, i):
    return item__(all__55(v), i)


# memory.sk:58
def grow__17(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resize__(v.items, room, None)


# python.sk:1349
def target__1(y, x):
    if (not is__2(x.name, b'_')):
        return own__2(y, x.name)
    name = named__5(y, b'unread')
    x.called = name
    return name


# python.sk:130
def named__5(y, name):
    y.count = (n__ if (n__ := y.count + 1) <= 4294967295 else over__())
    return filled__1(b'%__%', array__([text__1(name), said__1(num__1(y.count))]))


# python.sk:1359
def boxes__1(y, x):
    x.home = y.frame
    if x.boxed:
        name = own__2(y, x.name)
        say__3(y, b'% = Box__(%)', array__([name, name]))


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


# typed.sk:1422
def does__1(y, s):
    if (x := asDoIf__1(s)) is not None:
        does__3(y, x)
        return
    if (x := asDoFor__1(s)) is not None:
        does__4(y, x)
        return
    if (x := asDoEach__1(s)) is not None:
        does__5(y, x)
        return
    if (x := asDoLoop__1(s)) is not None:
        does__6(y, x)
        return
    if (x := asDoStep__1(s)) is not None:
        does__7(y, x)
        return
    if (x := asDoBlock__1(s)) is not None:
        does__8(y, x)
        return
    if (x := asDoBreak__1(s)) is not None:
        does__9(y, x)
        return
    if (x := asDoYield__1(s)) is not None:
        does__10(y, x)
        return
    if (x := asDoReturn__1(s)) is not None:
        does__11(y, x)
        return
    if (x := asDoTail__1(s)) is not None:
        does__12(y, x)
        return
    if (x := asDoThrow__1(s)) is not None:
        does__13(y, x)
        return
    if (x := asDoLocal__1(s)) is not None:
        does__14(y, x)
        return
    if (x := asDoNames__1(s)) is not None:
        does__15(y, x)
        return
    if (x := asDoAssign__1(s)) is not None:
        does__16(y, x)
        return
    if (x := asDoChange__1(s)) is not None:
        does__17(y, x)
        return
    if (x := asDoSay__1(s)) is not None:
        does__18(y, x)
        return
    if (x := asDoOtherwise__1(s)) is not None:
        does__19(y, x)
        return
    fatal__1(b'sk: a Act of none')


# core.sk:84
def rest__4(s, off):
    return part__(s, off, (n__ if 0 <= (n__ := s.n - off) else over__()))


# python.sk:1400
def ending__2(y, vars_, all_):
    ends_ = Vec__4()
    for x in each__29(vars_):
        if ends__2(y.p, x.t):
            pushBack__3(ends_, ended__1(y, x.t, local__2(y, x, False)))
    if (not (size__3(ends_) != 0)):
        steps__1(y, all_)
        return
    say__5(y, b'try:')
    y.deep = (n__ if (n__ := y.deep + 1) <= 4294967295 else over__())
    before = size__3(y.lines)
    steps__1(y, all_)
    if (size__3(y.lines) == before):
        say__5(y, b'pass')
    y.deep = (n__ if 0 <= (n__ := y.deep - 1) else over__())
    say__5(y, b'finally:')
    i = size__3(ends_)
    while (i != 0):
        i = (n__ if 0 <= (n__ := i - 1) else over__())
        say__4(y, b'    %', at__6(ends_, i).v)


# map.sk:95
def get__9(m, key):
    got__221 = which__14(m, key)
    if got__221 is None:
        return None
    i = got__221
    return at__67(m.entries, i).value


# map.sk:147
def put__16(m, key, value):
    if (at := find__13(m, key)) is not None:
        at.v = value
    else:
        add__17(m, Keyed__13(key, value, hash__4(key)))


# program.sk:313
def get__10(f, name):
    got__222 = which__15(f, name)
    if got__222 is None:
        return None
    i = got__222
    return at__22(f.types, i).v


# memory.sk:53
def all__31(v):
    return part__(array__(v.items.a), 0, v.count)


# python.sk:179
def isByte__1(t):
    return (t is int__1(4))


# python.sk:183
def class__1(y, t):
    if is__2(t.name, b'Array'):
        return text__1(b'Array__')
    if (layout__1(y.p, t) is not None):
        got__223 = y.at
        if got__223 is None:
            fatal__1(b"shiton: a struct of C's, nowhere")
        at = got__223
        raise Error__(noPython__1(at, b"has no %, a struct of C's", array__([said__5(t)])))
    if (known_ := get__12(y.classes, t)) is not None:
        return known_
    name = once__1(y, t.name)
    put__18(y.classes, t, name)
    pushBack__10(y.todo, PyTodo__1(name, t, None, None, None))
    return name


# python.sk:252
def copier__1(y, t):
    if (t.kind == 5):
        return filled__1(b'%.copy__', array__([class__1(y, t)]))
    if ((t.kind == 9) and (not hasThings__1(to__1(t)))):
        return text__1(b'all__')
    if (known_ := get__12(y.copiers, t)) is not None:
        return known_
    name = once__1(y, text__1(b'copy'))
    put__18(y.copiers, t, name)
    pushBack__10(y.todo, PyTodo__1(name, None, t, None, None))
    return name


# python.sk:272
def ender__2(y, t):
    if (known_ := get__12(y.enders, t)) is not None:
        return known_
    name = once__1(y, text__1(b'end'))
    put__18(y.enders, t, name)
    pushBack__10(y.todo, PyTodo__1(name, None, None, t, None))
    return name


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


# memory.sk:53
def all__32(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:117
def each__28(v):
    for i in range(size__34(v)):
        yield at__44(v, i).v


# types.sk:155
def one__1(kind, of, changes):
    t = Type__1(kind=kind, name=text__1(b''), changes=changes)
    pushBack__2(t.of, of)
    return theOne__1(t)


# core.sk:84
def rest__5(s, off):
    return part__(s, off, (n__ if 0 <= (n__ := s.n - off) else over__()))


# types.sk:249
def isFnOfC__1(t):
    return ((t.kind == 11) and is__2(t.name, b'c.fn'))


# types.sk:253
def iterated__1(t):
    if (((t.kind != 11) or t.throws_) or (size__15(t.of) != 2)):
        return None
    put = at__22(t.of, 1).v
    if (((((((to__1(t) is not nothing__1()) or (put.kind != 11)) or put.throws_) or (size__15(put.of) != 2)) or (to__1(put) is not boolean__1())) or isFnOfC__1(t)) or isFnOfC__1(put)):
        return None
    return at__22(put.of, 1).v


# typed.sk:225
def asVConst__1(u):
    return as__(u.is_, VConst__1)


# cpp.sk:411
def cppOf__2(unread__224, unread__225, v):
    got__226 = copy__2(v.known)
    if got__226 is None:
        fatal__1(b'shiton: a number nobody knows, in C++')
    n = got__226
    t = v.t
    if (t.kind == 2):
        return text__1((b'false' if isZero__1(n.copy__()) else b'true'))
    if (t.kind == 13):
        return filled__1(b'i32(%)', array__([said__1(n.copy__())]))
    if (t.count < 32):
        return filled__1(b'%(%)', array__([said__5(t), said__1(n.copy__())]))
    if (n.below and (n.size == ((1 << by__((n__ if 0 <= (n__ := t.count - 1) else over__()), 64)) & 18446744073709551615))):
        got__227 = plus__1(n.copy__(), num__2(1))
        if got__227 is None:
            fatal__1(b'shiton: the least number')
        less = got__227
        return filled__1(b'%(% - 1)', array__([said__5(t), said__1(less.copy__())]))
    while True:
        if isSigned__1(t):
            gives__228 = (b'%' if (t.count == 32) else b'%ll')
            break
        else:
            gives__228 = (b'%u' if (t.count == 32) else b'%ull')
            break
        break
    form = gives__228
    return filled__1(form, array__([said__1(n.copy__())]))


# cpp.sk:436
def cppOf__3(w, unread__229, v):
    if (v.t.kind == 14):
        return text__1(b'nullptr')
    return cast___1(w, v.t, text__1(b'nullptr'))


# cpp.sk:443
def cppOf__4(unread__230, x, unread__231):
    return inCpp__1(all__2(x.bytes_))


# cpp.sk:465
def cppOf__5(w, x, v):
    at = 0
    while ((at < size__3(w.embedded)) and (not same__2(at__6(w.embedded, at).v, x.bytes_))):
        at = (n__ if (n__ := at + 1) <= 4294967295 else over__())
    if (at == size__3(w.embedded)):
        pushBack__3(w.embedded, x.bytes_)
    return filled__1(b'%{embed%__, %u}', array__([typed__1(w, v.t), said__1(num__1((n__ if (n__ := at + 1) <= 4294967295 else over__()))), said__1(num__1(all__2(x.bytes_).n))]))


# cpp.sk:480
def cppOf__6(w, x, v):
    t = there__1(v.t)
    result = resultOf__1(w, to__1(t), t.throws_)
    name = function__3(w, x.of)
    x.of.pointed = True
    if (not closes__1(w.p, t)):
        return cast___1(w, v.t, filled__1(b'&%', array__([name])))
    return closing__1(w, t, result, name)


# cpp.sk:857
def cppOf__7(w, x, v):
    t = there__1(v.t)
    name = functionOfC__1(w, x.name, x.of)
    if closes__1(w.p, t):
        return closing__1(w, t, typed__1(w, to__1(t)), name)
    return filled__1(b'&%', array__([name]))


# typed.sk:273
def asVPlaceOfC__1(u):
    return as__(u.is_, VPlaceOfC__1)


# cpp.sk:867
def cppOf__8(w, x, unread__232):
    name = filled__1(b'c__%', array__([x.name]))
    if (not has__12(w.cs, x.name)):
        line = filled__1(b'extern % % __asm__("%");', array__([typed__1(w, typeOfC__1(x.of)), name, x.name]))
        put__20(w.cs, x.name, line)
    return name


# typed.sk:281
def asVSize__1(u):
    return as__(u.is_, VSize__1)


# cpp.sk:508
def cppOf__9(w, x, unread__233):
    return filled__1(b'u32(sizeof(%))', array__([typed__1(w, x.of)]))


# typed.sk:289
def asVLocal__1(u):
    return as__(u.is_, VLocal__1)


# cpp.sk:512
def cppOf__10(w, x, unread__234):
    return own__1(w, x.of.name)


# typed.sk:297
def asVGlobal__1(u):
    return as__(u.is_, VGlobal__1)


# cpp.sk:516
def cppOf__11(w, x, unread__235):
    of = x.of
    if (name := of.called) is not None:
        return name
    name = filled__1(b'sk::%::%', array__([w.name, own__1(w, of.name)]))
    of.called = name
    pushBack__33(w.had, of)
    return name


# typed.sk:305
def asVNamed__1(u):
    return as__(u.is_, VNamed__1)


# cpp.sk:528
def cppOf__12(unread__236, unread__237, unread__238):
    fatal__1(b'shiton: functions of a name, in C++')


# typed.sk:313
def asVMade__1(u):
    return as__(u.is_, VMade__1)


# cpp.sk:532
def cppOf__13(unread__239, unread__240, unread__241):
    fatal__1(b'shiton: what is to be made, in C++')


# typed.sk:321
def asVUntyped__1(u):
    return as__(u.is_, VUntyped__1)


# cpp.sk:536
def cppOf__14(unread__242, unread__243, unread__244):
    fatal__1(b'shiton: a function of no type, in C++')


# typed.sk:329
def asVLambda__1(u):
    return as__(u.is_, VLambda__1)


# cpp.sk:1047
def cppOf__15(w, x, v):
    of = x.of
    t = there__1(v.t)
    name = named__6(w, b'make')
    result = resultOf__1(w, to__1(t), of.throws_)
    frame = cppFrame__1(2, to__1(t), of.throws_)
    frame.mine = named__6(w, b'mine')
    params = Vec__4()
    for var_ in each__22(of.vars_):
        t_ = typed__1(w, var_.t)
        pushBack__3(params, filled__1(b'% %', array__([t_, nameOf__2(w, var_)])))
    head = filled__1(b'auto % = [&](%) -> % {', array__([name, listed__1(all__6(params)), result]))
    t__247 = w
    t__248 = frame
    t__249 = head
    def make__245():
        steps__2(w, all__12(of.body))
    inner__19(t__247, t__248, t__249, make__245)
    return filled__1(b'%::of(%)', array__([typed__1(w, v.t), name]))


# typed.sk:337
def asVClosure__1(u):
    return as__(u.is_, VClosure__1)


# cpp.sk:1079
def cppOf__16(w, x, unread__250):
    item = typed__1(w, x.puts.value.t)
    t__253 = w
    t__254 = item
    def make__251():
        steps__2(w, all__56(x.steps))
    return closure__1(t__253, t__254, make__251)


# typed.sk:345
def asVLater__1(u):
    return as__(u.is_, VLater__1)


# cpp.sk:1086
def cppOf__17(w, x, unread__255):
    call_ = x.of
    got__256 = asVCall__1(call_.is_)
    if got__256 is None:
        fatal__1(b'shiton: a call for later of nothing')
    of = got__256
    names = Vec__4()
    for unread__257 in each__24(call_.of):
        pushBack__3(names, named__6(w, b'arg'))
    for i in range(size__3(names)):
        say__9(w, b'% %{};', array__([typed__1(w, at__68(call_.of, i).v.t), at__6(names, i).v]))
    sets = Vec__1()
    for i in range(size__3(names)):
        append__6(sets, filled__1(b'% = %; ', array__([at__6(names, i).v, cpp__1(w, at__68(call_.of, i).v)])))
    t__260 = w
    t__261 = typed__1(w, call_.t)
    def make__258():
        all_ = Vec__4()
        name = function__3(w, of.of)
        append__8(all_, all__6(names))
        pushBack__3(all_, w.frame.put)
        said_ = filled__1(b'%(%)', array__([name, listed__1(all__6(all_))]))
        if (not call_.throws_):
            say__10(w, b'    %;', said_)
            return
        say__11(w, b'    const u32 was__ = thrown__;')
        say__10(w, b'    auto got__ = %;', said_)
        say__10(w, b'    if (thrown__ == was__ && got__.failed) %', raised__1(w, text__1(b'got__.failed')))
    made_ = closure__1(t__260, t__261, make__258)
    if (not (size__1(sets) != 0)):
        return made_
    return filled__1(b'({ %%; })', array__([text__2(all__1(sets)), made_]))


# typed.sk:353
def asVRaise__1(u):
    return as__(u.is_, VRaise__1)


# cpp.sk:1211
def cppOf__18(w, unread__262, v):
    of = cpp__1(w, at__68(v.of, 0).v)
    raised_ = raised__1(w, text__1(b'e__.failed'))
    nothing_ = ((v.t is nothing__1()) or (v.t.kind == 18))
    last = text__1((b'' if nothing_ else b' e__.ok;'))
    return filled__1(b'({ auto e__ = %; if (e__.failed) [[unlikely]] %% })', array__([of, raised_, last]))


# cpp.sk:716
def cppOf__19(w, unread__263, v):
    return cast___1(w, v.t, cpp__1(w, at__68(v.of, 0).v))


# typed.sk:369
def asVWiden__1(u):
    return as__(u.is_, VWiden__1)


# cpp.sk:712
def cppOf__20(w, unread__264, v):
    return cast___1(w, v.t, cpp__1(w, at__68(v.of, 0).v))


# typed.sk:377
def asVWrap__1(u):
    return as__(u.is_, VWrap__1)


# cpp.sk:720
def cppOf__21(w, unread__265, v):
    return cast___1(w, v.t, cpp__1(w, at__68(v.of, 0).v))


# typed.sk:385
def asVTo__1(u):
    return as__(u.is_, VTo__1)


# cpp.sk:732
def cppOf__22(w, unread__266, v):
    return filled__1(b'sk::to<%>(%)', array__([typed__1(w, v.t), cpp__1(w, at__68(v.of, 0).v)]))


# typed.sk:393
def asVCast__1(u):
    return as__(u.is_, VCast__1)


# cpp.sk:724
def cppOf__23(w, unread__267, v):
    if (v.t.kind == 0):
        form = b'u32(reinterpret_cast<uintptr_t>(%))'
        return filled__1(form, array__([cpp__1(w, at__68(v.of, 0).v)]))
    return filled__1(b'((%)(%))', array__([typed__1(w, v.t), cpp__1(w, at__68(v.of, 0).v)]))


# typed.sk:401
def asVTruth__1(u):
    return as__(u.is_, VTruth__1)


# cpp.sk:702
def cppOf__24(w, unread__268, v):
    of = at__68(v.of, 0).v
    form = (b'(% != nullptr)' if (of.t.kind == 7) else b'(% != 0)')
    return filled__1(form, array__([cpp__1(w, of)]))


# typed.sk:409
def asVNot__1(u):
    return as__(u.is_, VNot__1)


# cpp.sk:693
def cppOf__25(w, unread__269, v):
    return filled__1(b'(!%)', array__([cpp__1(w, at__68(v.of, 0).v)]))


# typed.sk:417
def asVLogic__1(u):
    return as__(u.is_, VLogic__1)


# cpp.sk:697
def cppOf__26(w, x, v):
    form = (b'(% && %)' if is__2(x.op, b'and') else b'(% || %)')
    return filled__1(form, array__([cpp__1(w, at__68(v.of, 0).v), cpp__1(w, at__68(v.of, 1).v)]))


# typed.sk:425
def asVCompare__1(u):
    return as__(u.is_, VCompare__1)


# cpp.sk:708
def cppOf__27(w, x, v):
    return filled__1(b'(% % %)', array__([cpp__1(w, at__68(v.of, 0).v), x.op, cpp__1(w, at__68(v.of, 1).v)]))


# typed.sk:433
def asVBinary__1(u):
    return as__(u.is_, VBinary__1)


# cpp.sk:663
def cppOf__28(w, x, v):
    a = cpp__1(w, at__68(v.of, 0).v)
    b = cpp__1(w, at__68(v.of, 1).v)
    if (name := checkedAs__1(x.op, at__68(v.of, 1).v)) is not None:
        return filled__1(b'sk::%<%>(%, %)', array__([text__1(name), typed__1(w, v.t), a, b]))
    of = filled__1(b'(% % %)', array__([a, x.op, b]))
    if ((v.t.kind == 2) or (v.t.count < 32)):
        return cast___1(w, v.t, of)
    return of


# typed.sk:441
def asVWraps__1(u):
    return as__(u.is_, VWraps__1)


# cpp.sk:678
def cppOf__29(w, x, v):
    while True:
        if is__2(x.op, b'+'):
            gives__270 = b'sk::wrapAdd<%>(%, %)'
            break
        elif is__2(x.op, b'-'):
            gives__270 = b'sk::wrapSub<%>(%, %)'
            break
        else:
            gives__270 = b'sk::wrapMul<%>(%, %)'
            break
        break
    form = gives__270
    return filled__1(form, array__([typed__1(w, v.t), cpp__1(w, at__68(v.of, 0).v), cpp__1(w, at__68(v.of, 1).v)]))


# typed.sk:449
def asVFlip__1(u):
    return as__(u.is_, VFlip__1)


# cpp.sk:689
def cppOf__30(w, unread__271, v):
    return cast___1(w, v.t, filled__1(b'~%', array__([cpp__1(w, at__68(v.of, 0).v)])))


# typed.sk:457
def asVSelect__1(u):
    return as__(u.is_, VSelect__1)


# cpp.sk:736
def cppOf__31(w, unread__272, v):
    return filled__1(b'(% ? % : %)', all__6(all__58(w, all__57(v.of)).of))


# typed.sk:465
def asVField__1(u):
    return as__(u.is_, VField__1)


# cpp.sk:540
def cppOf__32(w, x, v):
    of = at__68(v.of, 0).v
    typed__1(w, of.t)
    name = fieldIn__1(w, of.t, x.name)
    if (asVDeref__1(of.is_) is not None):
        return filled__1(b'%->%', array__([cpp__1(w, at__68(of.of, 0).v), name]))
    return filled__1(b'%.%', array__([cpp__1(w, of), name]))


# typed.sk:473
def asVBits__1(u):
    return as__(u.is_, VBits__1)


# cpp.sk:551
def cppOf__33(w, x, v):
    of = at__68(v.of, 0).v
    return filled__1(b'sk::bits%(&%)', array__([bitsIn__1(w, of.t, x.name), cpp__1(w, of)]))


# typed.sk:481
def asVIndex__1(u):
    return as__(u.is_, VIndex__1)


# cpp.sk:591
def cppOf__34(w, unread__273, v):
    of = at__68(v.of, 0).v
    base_ = cpp__1(w, of)
    at = cpp__1(w, at__68(v.of, 1).v)
    if (of.t.kind == 8):
        return filled__1(b'sk::item(%, %)', array__([base_, at]))
    if (at__68(v.of, 1).v.known is not None):
        return filled__1(b'%.v[%]', array__([base_, at]))
    count = said__1(num__1(of.t.count))
    return filled__1(b'%.v[sk::within(%, %u)]', array__([base_, at, count]))


# typed.sk:489
def asVDeref__1(u):
    return as__(u.is_, VDeref__1)


# cpp.sk:577
def cppOf__35(w, unread__274, v):
    typed__1(w, v.t)
    return filled__1(b'(*%)', array__([cpp__1(w, at__68(v.of, 0).v)]))


# typed.sk:497
def asVAddress__1(u):
    return as__(u.is_, VAddress__1)


# cpp.sk:582
def cppOf__36(w, unread__275, v):
    of = at__68(v.of, 0).v
    if (asVDeref__1(of.is_) is not None):
        return cpp__1(w, at__68(of.of, 0).v)
    return filled__1(b'(&%)', array__([cpp__1(w, of)]))


# typed.sk:505
def asVItems__1(u):
    return as__(u.is_, VItems__1)


# cpp.sk:623
def cppOf__37(w, unread__276, v):
    of = at__68(v.of, 0).v
    while True:
        if (of.t.kind != 9):
            gives__277 = b'%.items'
            break
        else:
            gives__277 = (b'%.v' if (of.t.count != 0) else b'%')
            break
        break
    form = gives__277
    return filled__1(form, array__([cpp__1(w, of)]))


# typed.sk:513
def asVCount__1(u):
    return as__(u.is_, VCount__1)


# cpp.sk:619
def cppOf__38(w, unread__278, v):
    return filled__1(b'%.count', array__([cpp__1(w, at__68(v.of, 0).v)]))


# typed.sk:521
def asVSlice__1(u):
    return as__(u.is_, VSlice__1)


# cpp.sk:606
def cppOf__39(w, unread__279, v):
    of = at__68(v.of, 0).v
    return filled__1(b'%{%.v, %u}', array__([typed__1(w, v.t), cpp__1(w, of), said__1(num__1(of.t.count))]))


# typed.sk:529
def asVSliced__1(u):
    return as__(u.is_, VSliced__1)


# cpp.sk:614
def cppOf__40(w, unread__280, v):
    typed__1(w, to__1(v.t))
    return filled__1(b'%{%, %}', array__([typed__1(w, v.t), cpp__1(w, at__68(v.of, 0).v), cpp__1(w, at__68(v.of, 1).v)]))


# typed.sk:537
def asVListed__1(u):
    return as__(u.is_, VListed__1)


# cpp.sk:1127
def cppOf__41(w, unread__281, v):
    of = at__68(v.of, 0).v
    t = typed__1(w, v.t)
    if (not (size__45(of.of) != 0)):
        return filled__1(b'%{}', array__([t]))
    name = named__6(w, b'list')
    say__9(w, b'% %{};', array__([typed__1(w, of.t), name]))
    return filled__1(b'({ % = %; %{%.v, %u}; })', array__([name, cpp__1(w, of), t, name, said__1(num__1(of.t.count))]))


# cpp.sk:748
def cppOf__42(w, unread__282, v):
    return filled__1(b'%{{%}}', array__([typed__1(w, v.t), listed__1(all__6(all__58(w, all__57(v.of)).of))]))


# typed.sk:553
def asVTuple__1(u):
    return as__(u.is_, VTuple__1)


# cpp.sk:744
def cppOf__43(w, unread__283, v):
    return filled__1(b'%{%}', array__([typed__1(w, v.t), listed__1(all__6(all__58(w, all__57(v.of)).of))]))


# cpp.sk:774
def cppOf__44(w, x, v):
    t = typed__1(w, v.t)
    sets = Vec__4()
    for i in range(size__45(v.of)):
        of = cpp__1(w, at__68(v.of, i).v)
        pushBack__3(sets, setting__1(w, b'r__', v.t, at__69(x.which, i), of))
    form = (b'[] { % r__{}; % return r__; }()' if w.still else b'({ % r__{}; % r__; })')
    return filled__1(form, array__([t, joined__1(all__6(sets), b' ')]))


# typed.sk:569
def asVNew__1(u):
    return as__(u.is_, VNew__1)


# cpp.sk:791
def cppOf__45(w, x, v):
    t = typed__1(w, to__1(v.t))
    first = before__2(w, v)
    sets = Vec__4()
    for i in range(size__45(v.of)):
        of = filled__1(b'a%__', array__([said__1(num__1(i))]))
        pushBack__3(sets, setting__1(w, b'(*p__)', to__1(v.t), at__69(x.which, i), of))
    return filled__1(b'({ % auto* p__ = sk::new_<%>(); % p__; })', array__([first, t, joined__1(all__6(sets), b' ')]))


# cpp.sk:740
def cppOf__46(w, unread__284, v):
    return filled__1(b'%{%}', array__([typed__1(w, v.t), listed__1(all__6(all__58(w, all__57(v.of)).of))]))


# typed.sk:585
def asVConstruct__1(u):
    return as__(u.is_, VConstruct__1)


# cpp.sk:1157
def cppOf__47(w, x, v):
    t = typed__1(w, v.t)
    owner = isOwner__1(w.p, v.t)
    function__3(w, x.of)
    args = Vec__4()
    pushBack__3(args, text__1(b'&x__'))
    append__8(args, all__6(all__58(w, all__57(v.of)).of))
    call_ = constructs__1(w, x.of, v, all__6(args))
    got = text__1((b'sk::take(&x__)' if owner else b'x__'))
    ends_ = text__1((b' sk::Ending ends__{x__};' if owner else b''))
    if (not v.throws_):
        return filled__1(b'({ % x__{};% %; %; })', array__([t, ends_, call_, got]))
    return filled__2(array__([b'({ % x__{};% auto done__ = %; done__.failed ? ', b'Error<%>(sk::Fail{done__.failed}) : Error<%>(%); })']), array__([t, ends_, call_, t, t, got]))


# typed.sk:593
def asVNewConstruct__1(u):
    return as__(u.is_, VNewConstruct__1)


# cpp.sk:1181
def cppOf__48(w, x, v):
    t = typed__1(w, to__1(v.t))
    first = before__2(w, v)
    args = Vec__4()
    pushBack__3(args, text__1(b'making__.p'))
    for i in range(size__45(v.of)):
        pushBack__3(args, filled__1(b'a%__', array__([said__1(num__1(i))])))
    call_ = constructs__1(w, x.of, v, all__6(args))
    if (not v.throws_):
        return filled__2(array__([b'({ % sk::Making making__{sk::new_<%>()}; %; ', b'making__.done(); })']), array__([first, t, call_]))
    return filled__2(array__([b'({ % sk::Making making__{sk::new_<%>()}; auto done__ = %; ', b'done__.failed ? Error<%*>(sk::Fail{done__.failed}) : ', b'Error<%*>(making__.done()); })']), array__([first, t, call_, t, t]))


# typed.sk:601
def asVCall__1(u):
    return as__(u.is_, VCall__1)


# cpp.sk:841
def cppOf__49(w, x, v):
    name = function__3(w, x.of)
    args = all__58(w, all__57(v.of))
    call_ = filled__1(b'%(%)', array__([name, listed__1(all__6(args.of))]))
    if flies__1(w, all__57(v.of)):
        return flown__1(w, call_, v.t)
    return call_


# typed.sk:609
def asVCallOfC__1(u):
    return as__(u.is_, VCallOfC__1)


# cpp.sk:852
def cppOf__50(w, x, v):
    name = functionOfC__1(w, x.name, x.of)
    return filled__1(b'%(%)', array__([name, listed__1(all__6(all__58(w, all__57(v.of)).of))]))


# typed.sk:617
def asVThrough__1(u):
    return as__(u.is_, VThrough__1)


# cpp.sk:909
def cppOf__51(w, unread__285, v):
    first = cpp__1(w, at__68(v.of, 0).v)
    args = all__58(w, rest__7(all__57(v.of), 1))
    call_ = filled__1(b'%(%)', array__([first, listed__1(all__6(args.of))]))
    if (closes__1(w.p, at__68(v.of, 0).v.t) or flies__1(w, rest__7(all__57(v.of), 1))):
        return flown__1(w, call_, v.t)
    return call_


# typed.sk:625
def asVBlock__1(u):
    return as__(u.is_, VBlock__1)


# cpp.sk:824
def cppOf__52(w, x, v):
    got__286 = x.of.label
    if got__286 is None:
        fatal__1(b'shiton: a block that gives, and no label')
    label = got__286
    got = named__6(w, b'gives')
    lines = Vec__4()
    swap__(lines, w.lines, 0)
    label.into = got
    label.t = v.t
    say__9(w, b'% %{};', array__([typed__1(w, v.t), got]))
    does__20(w, x.of)
    swap__(lines, w.lines, 0)
    form = (b'({\n%\nsk::take(&%); })' if isOwner__1(w.p, v.t) else b'({\n%\n%; })')
    return filled__1(form, array__([joined__1(all__6(lines), b'\n'), got]))


# typed.sk:633
def asVGot__1(u):
    return as__(u.is_, VGot__1)


# cpp.sk:817
def cppOf__53(unread__287, x, unread__288):
    got__289 = x.text
    if got__289 is None:
        fatal__1(b'shiton: what an else is of, and nothing is there')
    got = got__289
    return got


# typed.sk:1494
def does__2(w, s):
    if (x := asDoIf__1(s)) is not None:
        does__21(w, x)
        return
    if (x := asDoFor__1(s)) is not None:
        does__22(w, x)
        return
    if (x := asDoEach__1(s)) is not None:
        does__23(w, x)
        return
    if (x := asDoLoop__1(s)) is not None:
        does__24(w, x)
        return
    if (x := asDoStep__1(s)) is not None:
        does__25(w, x)
        return
    if (x := asDoBlock__1(s)) is not None:
        does__20(w, x)
        return
    if (x := asDoBreak__1(s)) is not None:
        does__26(w, x)
        return
    if (x := asDoYield__1(s)) is not None:
        does__27(w, x)
        return
    if (x := asDoReturn__1(s)) is not None:
        does__28(w, x)
        return
    if (x := asDoTail__1(s)) is not None:
        does__29(w, x)
        return
    if (x := asDoThrow__1(s)) is not None:
        does__30(w, x)
        return
    if (x := asDoLocal__1(s)) is not None:
        does__31(w, x)
        return
    if (x := asDoNames__1(s)) is not None:
        does__32(w, x)
        return
    if (x := asDoAssign__1(s)) is not None:
        does__33(w, x)
        return
    if (x := asDoChange__1(s)) is not None:
        does__34(w, x)
        return
    if (x := asDoSay__1(s)) is not None:
        does__35(w, x)
        return
    if (x := asDoOtherwise__1(s)) is not None:
        does__36(w, x)
        return
    fatal__1(b'sk: a Act of none')


# cpp.sk:124
def insert__2(lines, at, line):
    pushBack__3(lines, line)
    i = (n__ if 0 <= (n__ := size__3(lines) - 1) else over__())
    while (i > at):
        swapValues__(at__6(lines, i), at__6(lines, (n__ if 0 <= (n__ := i - 1) else over__())))
        i = (n__ if 0 <= (n__ := i - 1) else over__())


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


# memory.sk:54
def all__33(v):
    return part__(array__(v.items.a), 0, v.count)


class Map__18(Thing__):
    __slots__ = ('entries', 'slots',)
    things__ = {'entries': 0, 'slots': 0}

    def __init__(self, entries=None, slots=None):
        self.entries = Vec__60() if entries is None else entries
        self.slots = Vec__9() if slots is None else slots

    def copy__(self):
        return Map__18(self.entries.copy__(), self.slots.copy__())

    def set__(self, x):
        self.entries.set__(x.entries)
        self.slots.set__(x.slots)


# map.sk:91
def has__10(m, key):
    return (which__16(m, key) is not None)


# map.sk:147
def put__17(m, key, value):
    if (at := find__14(m, key)) is not None:
        at.v = value
    else:
        add__18(m, Keyed__14(key, value, hash__5(key)))


# cpp.sk:329
def fieldIn__1(w, t, name):
    if (layout__1(w.p, t) is not None):
        return filled__1(b'%__', array__([name]))
    return own__1(w, name)


# map.sk:95
def get__11(m, key):
    got__290 = which__11(m, key)
    if got__290 is None:
        return None
    i = got__290
    return at__21(m.entries, i).value


# names.sk:475
def record__2(n, name):
    made = Record__1(name=name, at=nowhere__1(name))
    layout = Layout__1(align=1, opaque=True)
    made.layout = layout
    got__291 = get__2(at__70(n.of, 5), rest__2(all__2(name), 2))
    if got__291 is None:
        return made
    e = got__291
    of = json__1(e)
    fields = must__1(of, b'fields')
    for field in each__30(fields.of):
        if (room__1(n, at__71(field.of, 1).v) is None):
            return made
    size = count__1(must__1(of, b'size'))
    end = 0
    most = 1
    for field in each__30(fields.of):
        got__292 = room__1(n, at__71(field.of, 1).v)
        if got__292 is None:
            return made
        room = got__292
        pushBack__6(made.fields, Column__1(nowhere__1(at__71(field.of, 0).v.text), None, typeOfC__1(at__71(field.of, 1).v)))
        some = (size__52(field.of) == 4)
        pushBack__16(layout.at, count__1(at__71(field.of, 2).v))
        while True:
            if some:
                gives__293 = count__1(at__71(field.of, 3).v)
                break
            else:
                gives__293 = 0
                break
            break
        wide = gives__293
        pushBack__16(layout.wide, wide)
        if some:
            pushBack__3(layout.bits, at__71(field.of, 0).v.text)
        most = max__1(most, room.align)
        end = (n__ if (n__ := ((n__ if 0 <= (n__ := (n__ if (n__ := end + room.align) <= 4294967295 else over__()) - 1) else over__()) // some__(room.align)) * room.align) <= 4294967295 else over__())
        fits = ((end == count__1(at__71(field.of, 2).v)) and (room.size != 0))
        end = ((n__ if (n__ := end + room.size) <= 4294967295 else over__()) if fits else (n__ if (n__ := size + 1) <= 4294967295 else over__()))
    layout.size = size
    layout.align = count__1(must__1(of, b'align'))
    layout.opaque = False
    layout.plain = (((not (size__3(layout.bits) != 0)) and (most == layout.align)) and ((n__ if (n__ := ((n__ if 0 <= (n__ := (n__ if (n__ := end + most) <= 4294967295 else over__()) - 1) else over__()) // some__(most)) * most) <= 4294967295 else over__()) == size))
    return made


# map.sk:73
def which__8(m, key):
    if (not (size__26(m.slots) != 0)):
        return None
    h = hash__4(key)
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__48(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__48(m.slots, at).v - 1) else over__())
        e = at__60(m.entries, i)
        if ((e.hash_ == h) and same__5(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


# map.sk:110
def find__9(m, key):
    got__294 = which__8(m, key)
    if got__294 is None:
        return None
    i = got__294
    return Field__(at__72(m.entries, i), 'value')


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


# types.sk:46
def hash__4(t):
    return hash__5(t.id_)


# map.sk:139
def add__12(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__53(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__26(m.slots) * 3) <= 4294967295 else over__())):
        grow__32(m)
    slot__9(m, e.hash_, size__53(m.entries))
    pushBack__34(m.entries, e.copy__())


# memory.sk:113
def at__48(v, i):
    return item__(all__59(v), i)


# cpp.sk:2006
def alignOf__1(w, t):
    if (layout := layout__1(w.p, t)) is not None:
        return layout.align
    if (t.kind == 9):
        return alignOf__1(w, to__1(t))
    if (t.kind == 0):
        return (t.count // 8)
    if (t.kind == 2):
        return 1
    return (8 if is__2(t.name, b'f64') else 4)


# memory.sk:52
def size__38(v):
    return v.count


# memory.sk:53
def all__34(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:53
def all__35(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:53
def all__36(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:58
def grow__18(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Todo__1(), Todo__1.copy__)


# memory.sk:52
def size__39(v):
    return v.count


# memory.sk:58
def grow__19(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resize__(v.items, room, None)


# map.sk:95
def get__12(m, key):
    got__295 = which__17(m, key)
    if got__295 is None:
        return None
    i = got__295
    return at__73(m.entries, i).value


# go.sk:132
def typeAs__1(g, t):
    kind = t.kind
    if (kind == 0):
        return filled__1((b'int%' if isSigned__1(t) else b'uint%'), array__([said__1(num__1(t.count))]))
    if (kind == 1):
        return filled__3(b'float%', rest__2(all__2(t.name), 1))
    if (kind == 2):
        return text__1(b'bool')
    if (kind == 4):
        return text__1(b'string')
    if ((kind == 3) or (kind == 18)):
        return text__1(b'')
    if (kind == 6):
        if (to__1(t) is nothing__1()):
            return text__1(b'unsafe.Pointer')
        return filled__1(b'*%', array__([goType__1(g, to__1(t))]))
    if (kind == 7):
        of = goType__1(g, to__1(t))
        return (of if isNil__1(t) else filled__1(b'maybe__[%]', array__([of])))
    if (kind == 8):
        return filled__1(b'[]%', array__([goType__1(g, to__1(t))]))
    if (kind == 9):
        return filled__1(b'[%]%', array__([said__1(num__1(t.count)), goType__1(g, to__1(t))]))
    if (kind == 10):
        b = Vec__1()
        append__2(b, b'struct{')
        for i in range(size__15(t.of)):
            append__2(b, (b'a' if (i == 0) else b'; a'))
            append__4(b, i)
            append__2(b, b' ')
            append__6(b, goType__1(g, at__22(t.of, i).v))
        append__2(b, b'}')
        return text__2(all__1(b))
    if (kind == 11):
        b = Vec__1()
        append__2(b, b'func(')
        takes_ = takes__1(t)
        for i in range(takes_.n):
            append__2(b, (b'' if (i == 0) else b', '))
            append__6(b, goType__1(g, takes_.a[takes_.o + (n__ if (n__ := i) < takes_.n else outside__(n__, takes_.n))]))
        append__2(b, b') ')
        append__6(b, goType__1(g, to__1(t)))
        return text__2(trimmed__1(all__2(text__2(all__1(b)))))
    if (kind == 5):
        return structAs__1(g, t)
    fatal__1(b'shiton: a type Go is not to come to')


# map.sk:147
def put__18(m, key, value):
    if (at := find__15(m, key)) is not None:
        at.v = value
    else:
        add__19(m, Keyed__15(key, value, hash__4(key)))


# go.sk:1317
def steps__3(g, all_):
    for i in range(all_.n):
        around = Vec__21()
        swap__(around, g.fresh, 0)
        g.at = all_.a[all_.o + (n__ if (n__ := i) < all_.n else outside__(n__, all_.n))].at
        does__37(g, all_.a[all_.o + (n__ if (n__ := i) < all_.n else outside__(n__, all_.n))])
        swap__(around, g.fresh, 0)
        for x in each__22(around):
            if ends__2(g.p, x.t):
                ending__1(g, all__17(around), rest__4(all_, (n__ if (n__ := i + 1) <= 4294967295 else over__())))
                return


# memory.sk:53
def all__37(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:53
def all__38(v):
    return part__(array__(v.items.a), 0, v.count)


# parse.sk:1171
def attributes__2(p, last):
    noted = Said__1()
    while takes__2(p, b'@'):
        what = name__1(p)
        name = what.text
        if (((is__2(name, b'export_c') and (noted.exported is not None)) or (is__2(name, b'cold') and noted.cold)) or (is__2(name, b'inline') and noted.inline)):
            raise Error__(error__7(what, b'@% is said twice', all__2(name)))
        if is__2(name, b'export_c'):
            need__1(p, b'(')
            noted.exported = name__1(p).text
            need__1(p, b')')
        elif is__2(name, b'cold'):
            noted.cold = True
        elif is__2(name, b'inline'):
            noted.inline = True
        else:
            raise Error__(error__7(what, b'no attribute %', all__2(name)))
        if (not (last.v is not None)):
            last.v = name
        ends__3(p)
    return noted.copy__()


# parse.sk:103
def takes__2(p, what):
    if (not sees__1(p, what)):
        return False
    p.i = (n__ if (n__ := p.i + 1) <= 4294967295 else over__())
    return True


# parse.sk:194
def name__1(p):
    t = now__1(p)
    if says__1(t, b'c'):
        raise Error__(error__9(t, b"c is what all of C's is said by, c.open: another name is %", b'needed here'))
    if ((t.kind != 1) or t.word):
        raise Error__(error__7(t, b'a name is needed here, not %', all__2(said__6(t))))
    p.i = (n__ if (n__ := p.i + 1) <= 4294967295 else over__())
    return t


# parse.sk:1315
def letters__1(p):
    types = Vec__4()
    if (not takes__2(p, b'<')):
        return taken__(types, Vec__4(), 0)
    while True:
        name = name__1(p)
        letter = all__2(name.text)
        if (((letter.n != 1) or (letter.a[letter.o + (n__ if (n__ := 0) < letter.n else outside__(n__, letter.n))] < 65)) or (letter.a[letter.o + (n__ if (n__ := 0) < letter.n else outside__(n__, letter.n))] > 90)):
            raise Error__(error__2(name, b'a type that something is of is one capital letter'))
        pushBack__3(types, name.text)
        if not takes__2(p, b','):
            break
    need__1(p, b'>')
    return taken__(types, Vec__4(), 0)


# parse.sk:317
def head__2(p, named, typed):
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
        pushBack__35(head.params, param.copy__())
        if (not sees__1(p, b')')):
            need__1(p, b',')
    head.throws_ = takes__2(p, b'throws')
    if takes__2(p, b'->'):
        head.result = shape__1(p)
    return head


# source.sk:58
def error__9(at, what, more):
    return error__7(at, what, bytesOf__(more))


# parse.sk:155
def ends__3(p):
    if (not over__1(p)):
        what = (b'what a function in brackets does' if (p.inside > 0) else b'a line')
        raise Error__(error__10(now__1(p), b'% ends here, not with %', bytesOf__(what), all__2(said__6(now__1(p)))))
    takes__3(p, 10)


# parse.sk:861
def under__1(p, over, other):
    body = Body__1()
    fill__1(p, body, over, other)
    return body


# tree.sk:978
def asItem__1(is_, at, first):
    return Item__1(is_, at, first)


# parse.sk:1294
def struct___1(p, first, foreign):
    name = name__1(p)
    types = letters__1(p)
    fields = Vec__15()
    if foreign:
        ends__3(p)
    else:
        need__1(p, b':')
        begins__2(p)
        while (not takes__3(p, 9)):
            part = name__1(p)
            need__1(p, b':')
            pushBack__36(fields, Slot__1(part, shape__1(p)))
            ends__3(p)
    return asItem__5(Struct__1(types=taken__(types, Vec__4(), 0), fields=taken__(fields, Vec__15(), 0), foreign=foreign), name, first)


# parse.sk:119
def need__1(p, what):
    t = now__1(p)
    if (not takes__2(p, what)):
        raise Error__(error__10(t, b'% is needed here, not %', all__2(quoted__1(bytesOf__(what))), all__2(said__6(t))))
    return t


# parse.sk:133
def begins__2(p):
    if (p.inside != 0):
        raise Error__(error__9(now__1(p), b'no block is in brackets: what a function does there goes on %', b'from it, fn(x) return x, or it is under the call, f fn(x):'))
    if (not takes__3(p, 10)):
        raise Error__(error__2(now__1(p), b'a block begins on the next line'))
    if (not takes__3(p, 8)):
        raise Error__(error__2(now__1(p), b'a block is needed here, deeper than what it is of'))


# parse.sk:111
def takes__3(p, kind):
    if (now__1(p).kind != kind):
        return False
    p.i = (n__ if (n__ := p.i + 1) <= 4294967295 else over__())
    return True


# parse.sk:349
def expression__1(p):
    return expression__2(p, 1, False)


# memory.sk:86
def pushBack__22(v, item):
    grow__33(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__296 = item.copy__()
    (s__297 := array__(v.items.a)).a[s__297.o + (n__ if (n__ := v.count) < s__297.n else outside__(n__, s__297.n))].set__(t__296)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# tree.sk:994
def asItem__2(is_, at, first):
    return Item__1(is_, at, first)


# parse.sk:232
def shape__1(p):
    at = now__1(p)
    if takes__2(p, b'?'):
        return asShape__1(MaybeOf__1(of=shape__1(p)), at)
    if takes__2(p, b'*'):
        changes = takes__2(p, b'mut')
        return asShape__2(PointerTo__1(changes=changes, of=shape__1(p)), at)
    if takes__2(p, b'('):
        items = Vec__44()
        pushBack__37(items, shape__1(p))
        while takes__2(p, b','):
            pushBack__37(items, shape__1(p))
        need__1(p, b')')
        if (size__54(items) == 1):
            return at__74(items, 0).copy__()
        return asShape__3(TupleOf__1(items=taken__(items, Vec__44(), 0)), at)
    if takes__2(p, b'['):
        if takes__2(p, b']'):
            changes = takes__2(p, b'mut')
            return asShape__4(SliceOf__1(changes=changes, of=shape__1(p)), at)
        count = expression__1(p)
        need__1(p, b']')
        return asShape__5(ArrayOf__1(count=count.copy__(), of=shape__1(p)), at)
    if takes__2(p, b'fn'):
        return asShape__6(FnOf__1(head=head__2(p, False, True)), at)
    args = Vec__44()
    if sees__1(p, b'c'):
        name = ofC__1(p)
        while takes__2(p, b'.'):
            name = filled__5(b'%.%', all__2(name), all__2(member__1(p).text))
        return asShape__7(Named__1(name=name, args=taken__(args, Vec__44(), 0)), at)
    name = name__1(p)
    if takes__2(p, b'<'):
        args.set__(shapes__1(p))
    return asShape__7(Named__1(name=name.text, args=taken__(args, Vec__44(), 0)), at)


# tree.sk:1002
def asItem__3(is_, at, first):
    return Item__1(is_, at, first)


# parse.sk:647
def value__4(p):
    if sees__1(p, b'fn'):
        return made__1(p)
    at = now__1(p)
    i = p.i
    heap = takes__2(p, b'new')
    of = None
    t__300 = p
    def make__298():
        nonlocal of
        of = shape__1(p)
        return (sees__1(p, b':') and fields__1(p))
    right = tried__1(t__300, make__298)
    if (shape := copy__3(of)) is not None:
        if right:
            need__1(p, b':')
            begins__2(p)
            parts = parts__2(p)
            if heap:
                return asExpr__1(New__1(of=shape.copy__(), args=None, parts=parts), at)
            return asExpr__2(Whole__1(of=shape.copy__(), parts=parts), at)
    p.i = i
    return given__5(p, expression__2(p, 1, True))


# parse.sk:790
def end__2(p):
    if (not ended__2(p)):
        ends__3(p)


# tree.sk:1010
def asItem__4(is_, at, first):
    return Item__1(is_, at, first)


# parse.sk:178
def said__6(t):
    if (t.kind == 10):
        return text__1(b'the end of a line')
    if (t.kind == 8):
        return text__1(b'a deeper line')
    if (t.kind == 9):
        return text__1(b'the end of a block')
    if (t.kind == 11):
        return text__1(b'the end')
    return quoted__1(all__2(t.text))


# memory.sk:53
def all__39(v):
    return part__(array__(v.items.a), 0, v.count)


# style.sk:215
def signed__2(o, h):
    t__303 = o
    t__304 = size__30(h.params)
    def make__301(i):
        param = at__41(h.params, i).copy__()
        if (name := param.name) is not None:
            add__4(o, name.text)
        if (of := copy__3(param.of)) is not None:
            add__5(o, (b'' if (param.name is None) else b': '))
            add__4(o, typed__2(of))
    listed__2(t__303, b'(', t__304, b')', make__301)
    if h.throws_:
        add__5(o, b' throws')
    if (result := copy__3(h.result)) is not None:
        add__5(o, b' -> ')
        add__4(o, typed__2(result))


# style.sk:479
def link__1(all_, o):
    l = Link__1()
    swap__(l.text, o, 0)
    pushBack__38(all_, l)
    return l


class Link__1(Thing__):
    __slots__ = ('text', 'body', 'parts', 'args', 'leaves', 'open_',)
    things__ = {'text': 0}

    def __init__(self, text=None, body=None, parts=None, args=None, leaves=False, open_=None):
        self.text = Vec__28() if text is None else text
        self.body = body
        self.parts = parts
        self.args = args
        self.leaves = leaves
        self.open_ = open_

    def copy__(self):
        return Link__1(self.text.copy__(), self.body, self.parts, self.args, self.leaves, copy__4(self.open_))

    def set__(self, x):
        self.text.set__(x.text)
        self.body = x.body
        self.parts = x.parts
        self.args = x.args
        self.leaves = x.leaves
        self.open_ = x.open_


def copy__4(x):
    return None if x is None else x.copy__()


# style.sk:501
def leaves__1(s, function):
    if (((asReturn__1(s) is not None) or (asYield__1(s) is not None)) or (asTail__1(s) is not None)):
        return (not function)
    return ((asBreak__1(s) is not None) or (asThrow__1(s) is not None))


# style.sk:665
def links__2(all_, s, inside):
    o = Vec__28()
    if (body := bodyOf__2(s)) is not None:
        header__1(o, s)
        open_ = None
        if isOpen__2(s):
            open_ = s.copy__()
        goes__1(all_, o, body, False, copy__4(open_), inside)
    elif (other := asOtherwise__1(s)) is not None:
        simple__1(o, other.of)
        if (value := valueOf__1(other.of)) is not None:
            if (asSay__1(other.of) is not None):
                express__1(o, value)
            else:
                whole__1(o, value)
        add__5(o, b' else')
        if (error := other.error) is not None:
            add__5(o, b' ')
            add__4(o, error.text)
        goes__1(all_, o, other.body, False, None, inside)
    else:
        simple__1(o, s)
        if (value := valueOf__1(s)) is not None:
            from_ = size__40(all_)
            links__1(all_, value, inside)
            if ((asSay__1(s) is not None) and (not isUnder__1(at__34(all_, from_).v))):
                clear__3(at__34(all_, from_).v.text)
                express__1(at__34(all_, from_).v.text, value)
            begin__1(all_, from_, o)
            at__34(all_, from_).v.leaves = leaves__1(s, False)
        else:
            link__1(all_, o).leaves = leaves__1(s, False)


# memory.sk:52
def size__40(v):
    return v.count


# memory.sk:113
def at__49(v, i):
    return item__(all__60(v), i)


# style.sk:155
def flat__1(o):
    line = Vec__1()
    for i in range(size__55(o)):
        if ((at__75(o, i).kind == 0) or (at__75(o, i).kind == 1)):
            append__3(line, all__2(at__75(o, i).text))
    return text__2(all__1(line))


# source.sk:201
def width__1(s):
    count = 0
    for b in each__17(s):
        if ((b & 192) != 128):
            count = (n__ if (n__ := count + 1) <= 4294967295 else over__())
    return count


# memory.sk:54
def all__40(v):
    return part__(array__(v.items.a), 0, v.count)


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


# memory.sk:54
def all__41(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:58
def grow__20(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resize__(v.items, room, None)


# style.sk:1601
def filledLines__1(lines, most):
    out = Vec__4()
    prose = Vec__4()
    for line in each__11(lines):
        s = all__2(line)
        if (title := titleOf__1(s)) is not None:
            prosed__1(out, prose, most)
            ruler = Vec__1()
            append__2(ruler, b'// ---- ')
            append__3(ruler, title)
            append__2(ruler, b' ')
            while (width__1(all__1(ruler)) < most):
                pushBack__1(ruler, 45)
            pushBack__3(out, text__2(all__1(ruler)))
        elif ((s.n == 2) or begins__1(s, b'//  ')):
            prosed__1(out, prose, most)
            pushBack__3(out, line)
        else:
            pushBack__3(prose, line)
    prosed__1(out, prose, most)
    return taken__(out, Vec__4(), 0)


# style.sk:888
def row__1(depth):
    return Row__1(depth=depth, key=text__1(b''), comment=text__1(b''))


# style.sk:38
def add__13(o, kind, of):
    pushBack__39(o, Piece__1(kind, of))


# style.sk:866
def beside__1(y, line):
    if (comment := comment__1(y)) is not None:
        if ((not comment.own) and (comment.token.line == at__9(y.ends, at__9(y.begins, line).v).v)):
            y.next_ = (n__ if (n__ := y.next_ + 1) <= 4294967295 else over__())
            return saidBy__1(comment.token)
    return text__1(b'')


# style.sk:1147
def linked__2(y, all_, depth, line, key, room, inside):
    count = fit__1(all_, (n__ if (n__ := depth + room) <= 4294967295 else over__()))
    last = at__49(all_, (n__ if 0 <= (n__ := count - 1) else over__())).v
    r = row__1(depth)
    joined__2(r.rest, all_, count)
    add__5(r.rest, (b':' if isUnder__1(last) else b''))
    r.key = key
    r.inside = inside
    r.comment = beside__1(y, line)
    pushBack__15(y.rows, r)
    if (body := last.body) is not None:
        blockOf__1(y, body, (n__ if (n__ := depth + 4) <= 4294967295 else over__()))
    if (parts := last.parts) is not None:
        partsOf__1(y, parts, (n__ if (n__ := depth + 4) <= 4294967295 else over__()))
    if (args := last.args) is not None:
        argsOf__1(y, args, (n__ if (n__ := depth + 4) <= 4294967295 else over__()))
    opened = False
    i = count
    while (i > 0):
        i = (n__ if 0 <= (n__ := i - 1) else over__())
        if (open_ := copy__4(at__49(all_, i).v.open_)) is not None:
            closed__1(y, open_, depth)
            opened = True
    return (isUnder__1(last) or opened)


# style.sk:49
def listed__2(o, left, count, right, one):
    if (not (count != 0)):
        add__5(o, left)
        add__5(o, right)
        return
    mark__1(o, 5)
    add__5(o, left)
    mark__1(o, 3)
    mark__1(o, 1)
    for i in range(count):
        if (i != 0):
            add__5(o, b',')
            space__1(o)
        one(i)
    mark__1(o, 4)
    mark__1(o, 1)
    add__5(o, right)
    mark__1(o, 6)


# tree.sk:98
def shape__2(o, t):
    if (x := asMaybeOf__1(t)) is not None:
        shape__3(o, x)
        return
    if (x := asPointerTo__1(t)) is not None:
        shape__4(o, x)
        return
    if (x := asSliceOf__1(t)) is not None:
        shape__5(o, x)
        return
    if (x := asArrayOf__1(t)) is not None:
        shape__6(o, x)
        return
    if (x := asTupleOf__1(t)) is not None:
        shape__7(o, x)
        return
    if (x := asFnOf__1(t)) is not None:
        shape__8(o, x)
        return
    if (x := asNamed__1(t)) is not None:
        shape__9(o, x)
        return
    fatal__1(b'sk: a Shape of none')


# style.sk:956
def lead__1(y, line, depth, column, wants, first):
    gap__1(y, 0)
    base = size__24(y.rows)
    from_ = line
    if (comment := comment__1(y)) is not None:
        if ((comment.token.line < line) and (comment.token.column >= column)):
            from_ = comment.token.line
    above__1(y, line, depth, column)
    if (((not first) and (wants or isEmpty__1(y, from_))) and (base != 0)):
        empty = Vec__8()
        pushBack__15(empty, None)
        insert__1(y, base, empty)
    if ((from_ != line) and isEmpty__1(y, line)):
        gap__1(y, 1)


# style.sk:984
def rest__6(y, line, depth, column):
    base = size__24(y.rows)
    while True:
        if (comment := comment__1(y)) is not None:
            gives__305 = isEmpty__1(y, comment.token.line)
            break
        else:
            gives__305 = False
            break
        break
    apart = gives__305
    above__1(y, after__2(y, line), depth, column)
    if (apart and (size__24(y.rows) > base)):
        empty = Vec__8()
        pushBack__15(empty, None)
        insert__1(y, base, empty)


# memory.sk:54
def all__42(v):
    return part__(array__(v.items.a), 0, v.count)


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


# tree.sk:250
def asBinary__1(u):
    return as__(u.is_, Binary__1)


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


# style.sk:377
def bracketed__1(o, e):
    mark__1(o, 5)
    add__13(o, 2, text__1(b'('))
    mark__1(o, 3)
    mark__1(o, 1)
    operand__1(o, e)
    mark__1(o, 4)
    mark__1(o, 1)
    add__13(o, 2, text__1(b')'))
    mark__1(o, 6)


# tree.sk:374
def express__1(o, e):
    if (x := asBinary__1(e)) is not None:
        express__2(o, x)
        return
    if (x := asUnary__1(e)) is not None:
        express__3(o, x)
        return
    if (x := asWithin__1(e)) is not None:
        express__4(o, x)
        return
    if (x := asSeveral__1(e)) is not None:
        express__5(o, x)
        return
    if (x := asListed__1(e)) is not None:
        express__6(o, x)
        return
    if (x := asGather__1(e)) is not None:
        express__7(o, x)
        return
    if (x := asField__1(e)) is not None:
        express__8(o, x)
        return
    if (x := asIndex__1(e)) is not None:
        express__9(o, x)
        return
    if (x := asCall__1(e)) is not None:
        express__10(o, x)
        return
    if (x := asLambda__1(e)) is not None:
        express__11(o, x)
        return
    if (x := asSizeOf__1(e)) is not None:
        express__12(o, x)
        return
    if (x := asNew__1(e)) is not None:
        express__13(o, x)
        return
    if (x := asWhole__1(e)) is not None:
        express__14(o, x)
        return
    if (x := asName__1(e)) is not None:
        express__15(o, x)
        return
    if (x := asLiteral__1(e)) is not None:
        express__16(o, x)
        return
    if (x := asGiving__1(e)) is not None:
        express__17(o, x)
        return
    fatal__1(b'sk: a Expr of none')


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


# parse.sk:763
def ending__3(e):
    if (binary := asBinary__1(e)) is not None:
        return ending__3(binary.right)
    if (unary := asUnary__1(e)) is not None:
        return ending__3(unary.of)
    return asGiving__1(e)


# style.sk:527
def before__1(o, e):
    if (binary := asBinary__1(e)) is not None:
        if (asBinary__1(binary.left) is not None):
            bracketed__1(o, binary.left)
        else:
            operand__1(o, binary.left)
        add__5(o, b' ')
        add__4(o, binary.op)
        add__5(o, b' ')
        before__1(o, binary.right)
    elif (unary := asUnary__1(e)) is not None:
        add__4(o, unary.op)
        add__5(o, (b' ' if is__2(unary.op, b'not') else b''))
        before__1(o, unary.of)
    else:
        express__1(o, e)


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


class Args__1(Thing__):
    __slots__ = ('of', 'under', 'chains',)
    things__ = {'of': 0}

    def __init__(self, of=None, under=0, chains=False):
        self.of = Vec__61() if of is None else of
        self.under = under
        self.chains = chains

    def copy__(self):
        return Args__1(self.of.copy__(), self.under, self.chains)

    def set__(self, x):
        self.of.set__(x.of)
        self.under = x.under
        self.chains = x.chains


# memory.sk:52
def size__41(v):
    return v.count


# memory.sk:126
def part__5(v, off, count):
    return part__(all__61(v), off, count)


# style.sk:317
def given__4(o, args):
    if (args.n == 1):
        if (asGather__1(args.a[args.o + (n__ if (n__ := 0) < args.n else outside__(n__, args.n))]) is not None):
            express__1(o, args.a[args.o + (n__ if (n__ := 0) < args.n else outside__(n__, args.n))])
            return
    t__308 = o
    t__309 = args.n
    def make__306(i):
        operand__1(o, args.a[args.o + (n__ if (n__ := i) < args.n else outside__(n__, args.n))])
    listed__2(t__308, b'(', t__309, b')', make__306)


# tree.sk:314
def asCall__1(u):
    return as__(u.is_, Call__1)


class Call__1(Thing__):
    __slots__ = ('on', 'name', 'types', 'args',)
    things__ = {'types': 0}

    def __init__(self, on=None, name=None, types=None, args=None):
        self.on = on
        self.name = name
        self.types = Vec__44() if types is None else types
        self.args = args

    def copy__(self):
        return Call__1(copy__1(self.on), self.name, self.types.copy__(), self.args)

    def set__(self, x):
        self.on = x.on
        self.name = x.name
        self.types.set__(x.types)
        self.args = x.args


# style.sk:305
def called__2(o, e, count):
    if (on := copy__1(e.on)) is not None:
        express__1(o, on)
        add__5(o, b'.')
    add__4(o, e.name)
    typesOf__1(o, e.types)
    given__4(o, part__5(e.args.of, 0, count))


# style.sk:210
def typesOf__1(o, types):
    if (size__54(types) != 0):
        t__312 = o
        t__313 = size__54(types)
        def make__310(i):
            add__4(o, typed__2(at__76(types, i)))
        listed__2(t__312, b'<', t__313, b'>', make__310)


# memory.sk:113
def at__50(v, i):
    return (s__314 := all__62(v)).a[s__314.o + (n__ if (n__ := i) < s__314.n else outside__(n__, s__314.n))]


# memory.sk:54
def all__43(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:107
def append__12(v, items):
    grow__34(v, (n__ if (n__ := v.count + items.n) <= 4294967295 else over__()))
    copyThings__(part__(array__(v.items.a), v.count, items.n), items, Piece__1.copy__, 0)
    v.count = (n__ if (n__ := v.count + items.n) <= 4294967295 else over__())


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


# memory.sk:71
def resize__5(v, count):
    grow__35(v, count)
    for i in range(v.count, count):
        zero = Vec__4()
        t__315 = taken__(zero, Vec__4(), 0)
        (s__316 := array__(v.items.a)).a[s__316.o + (n__ if (n__ := i) < s__316.n else outside__(n__, s__316.n))].set__(t__315)
    v.count = count


# style.sk:1477
def unnamed__1(r, unread__317):
    return (all__2(r.key).n > 0)


# style.sk:1539
def runs__1(y, has_):
    start = None
    depth = 0
    for i in range((n__ if (n__ := size__24(y.rows) + 1) <= 4294967295 else over__())):
        goes = False
        if (i < size__24(y.rows)):
            if (r := at__77(y.rows, i).v) is not None:
                goes = ((not r.own) and has_(r, i))
                if (from_ := start) is not None:
                    if ((not goes) or (r.depth != depth)):
                        yield Range__1(from_, i)
                        start = None
                if (goes and (start is None)):
                    start = i
                    depth = r.depth
        if (from_ := start) is not None:
            if (not goes):
                yield Range__1(from_, i)
                start = None


# style.sk:1565
def align__1(y, texts, run):
    start = run.from_
    while (start < run.to):
        width_ = 0
        stop = start
        out__319 = False
        while True:
            while (stop < run.to):
                got__318 = at__77(y.rows, stop).v
                if got__318 is None:
                    return
                r = got__318
                wide = max__1(width_, width__1(all__2(r.key)))
                for i in range(start, (n__ if (n__ := stop + 1) <= 4294967295 else over__())):
                    if (one := at__77(y.rows, i).v) is not None:
                        lines = lines__1(one, wide)
                        if (size__3(lines) > 1):
                            out__319 = True
                            break
                if out__319:
                    break
                width_ = wide
                stop = (n__ if (n__ := stop + 1) <= 4294967295 else over__())
            if out__319:
                break
            break
        stop = max__1(stop, (n__ if (n__ := start + 1) <= 4294967295 else over__()))
        for i in range(start, stop):
            if (r := at__77(y.rows, i).v) is not None:
                t__320 = lines__1(r, width_)
                at__51(texts, i).set__(t__320)
        start = stop


# memory.sk:114
def at__51(v, i):
    return (s__321 := all__63(v)).a[s__321.o + (n__ if (n__ := i) < s__321.n else outside__(n__, s__321.n))]


# style.sk:788
def lines__1(r, width_):
    before = Vec__1()
    key = all__2(r.key)
    if (key.n != 0):
        append__3(before, key)
        spaces__1(before, (n__ if (n__ := (n__ if 0 <= (n__ := max__1(width_, width__1(key)) - width__1(key)) else over__()) + 1) <= 4294967295 else over__()))
    return laid__1(r.rest, r.depth, all__1(before))


# style.sk:1523
def beside__2(lines, comment, column):
    at = (n__ if 0 <= (n__ := size__3(lines) - 1) else over__())
    line = Vec__1()
    append__3(line, all__2(at__6(lines, at).v))
    used = width__1(all__1(line))
    spaces__1(line, (n__ if (n__ := (n__ if 0 <= (n__ := max__1(used, column) - used) else over__()) + 1) <= 4294967295 else over__()))
    append__3(line, all__2(comment))
    if (width__1(all__1(line)) > 80):
        return False
    at__6(lines, at).v = text__2(all__1(line))
    return True


# style.sk:1514
def most__1(all_):
    found = 0
    for x in all_:
        found = max__1(found, x)
    return found


# memory.sk:52
def size__42(v):
    return v.count


# memory.sk:126
def part__6(v, off, count):
    return part__(all__41(v), off, count)


# memory.sk:130
def construct__4(v, items):
    append__13(v, items)


# memory.sk:53
def all__44(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:107
def append__13(v, items):
    grow__20(v, (n__ if (n__ := v.count + items.n) <= 4294967295 else over__()))
    copy__(part__(array__(v.items.a), v.count, items.n), items)
    v.count = (n__ if (n__ := v.count + items.n) <= 4294967295 else over__())


# memory.sk:52
def size__43(v):
    return v.count


# source.sk:233
def know__1(all_, binds):
    for word in split__1(bytesOf__(all_), 32):
        put__15(G__.known, text__2(word), binds)


# source.sk:366
def unnamed__2(b):
    return (b == 32)


# source.sk:307
def while___1(s, right):
    for i in range(s.n):
        if (not right(s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))])):
            return i
    return s.n


# source.sk:325
def token__1(l, kind, of, column):
    t = Token__1(kind=kind, text=text__2(of), path=l.path, line=l.line, column=column)
    if ((kind == 1) or (kind == 5)):
        if (binds := get__14(G__.known, of)) is not None:
            t.binds = binds
            t.word = (kind == 1)
    return t


# source.sk:353
def comment__2(l, t, own):
    pushBack__40(l.comments, Comment__1(t, own))
    if (size__11(l.brackets) != 0):
        raise Error__(error__9(t, b'a comment within brackets: it goes above the line, or %', b'after its end'))


# source.sk:345
def wrongAt__1(l, column, what):
    return wrongAt__2(l, column, what, bytesOf__(b''))


# source.sk:412
def indented__1(l, at):
    if (at > at__9(l.depths, (n__ if 0 <= (n__ := size__26(l.depths) - 1) else over__())).v):
        pushBack__16(l.depths, at)
        put__13(l, 8, 1)
    while (at < at__9(l.depths, (n__ if 0 <= (n__ := size__26(l.depths) - 1) else over__())).v):
        cut__2(l.depths, (n__ if 0 <= (n__ := size__26(l.depths) - 1) else over__()))
        put__13(l, 9, 1)
    if (at != at__9(l.depths, (n__ if 0 <= (n__ := size__26(l.depths) - 1) else over__())).v):
        raise Error__(wrongAt__1(l, (n__ if (n__ := at + 1) <= 4294967295 else over__()), b'a line as deep as none before it'))


# source.sk:272
def tokenOf__1(s):
    b = s.a[s.o + (n__ if (n__ := 0) < s.n else outside__(n__, s.n))]
    if isSpace__1(b):
        return Span__1(6, while___1(s, isSpace__1))
    if isDigit__1(b):
        return Span__1(2, while___1(s, isWord__1))
    if isWord__1(b):
        return Span__1(1, while___1(s, isWord__1))
    if ((b == 34) or (b == 39)):
        got__322 = quotedIn__1(s)
        if got__322 is None:
            return Span__1(0, 1)
        count = got__322
        return Span__1((3 if (b == 34) else 4), count)
    if begins__1(s, b'//'):
        return Span__1(7, s.n)
    if ((s.n > 1) and has__1(bytesOf__(b'=<>.'), s.a[s.o + (n__ if (n__ := 1) < s.n else outside__(n__, s.n))])):
        for mark in split__1(bytesOf__(G__.marks), 32):
            if begins__3(s, mark):
                return Span__1(5, mark.n)
    if has__1(bytesOf__(b'{}[]();,:?~!+*/%&|^<>=.@-'), b):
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


# source.sk:349
def wrongAt__2(l, column, what, s):
    return error__7(token__1(l, 0, s, column), what, all__2(quoted__1(s)))


# source.sk:425
def bracket__1(l, t):
    if ((t.kind != 5) or (all__2(t.text).n != 1)):
        return
    b = (s__323 := all__2(t.text)).a[s__323.o + (n__ if (n__ := 0) < s__323.n else outside__(n__, s__323.n))]
    if (((b == 40) or (b == 91)) or (b == 123)):
        pushBack__23(l.brackets, t)
    elif (((b == 41) or (b == 93)) or (b == 125)):
        opens = (b'(' if (b == 41) else (b'[' if (b == 93) else b'{'))
        if (open_ := pop__1(l.brackets)) is not None:
            if is__2(open_.text, opens):
                return
        raise Error__(error__7(t, b'% closes nothing', all__2(quoted__1(all__2(t.text)))))


# memory.sk:86
def pushBack__23(v, item):
    grow__36(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__324 := array__(v.items.a)).a[s__324.o + (n__ if (n__ := v.count) < s__324.n else outside__(n__, s__324.n))] = item
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# types.sk:59
def same__3(a, b):
    s = a.of
    t = b.of
    if ((((((s.kind != t.kind) or (s.changes != t.changes)) or (s.throws_ != t.throws_)) or (s.count != t.count)) or (size__15(s.of) != size__15(t.of))) or (not same__2(s.name, t.name))):
        return False
    for i in range(size__15(s.of)):
        if (at__22(s.of, i).v is not at__22(t.of, i).v):
            return False
    return True


# memory.sk:53
def all__45(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:114
def at__52(v, i):
    return (s__325 := all__64(v)).a[s__325.o + (n__ if (n__ := i) < s__325.n else outside__(n__, s__325.n))]


# map.sk:118
def grow__21(m):
    count = max__1((n__ if (n__ := size__26(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__2(m.slots, count)
    for i in range(size__27(m.entries)):
        slot__3(m, at__52(m.entries, i).hash_, i)


# map.sk:128
def slot__3(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__9(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__9(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())


# memory.sk:86
def pushBack__24(v, item):
    grow__37(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__326 = item.copy__()
    (s__327 := array__(v.items.a)).a[s__327.o + (n__ if (n__ := v.count) < s__327.n else outside__(n__, s__327.n))].set__(t__326)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# memory.sk:113
def at__53(v, i):
    return (s__328 := all__65(v)).a[s__328.o + (n__ if (n__ := i) < s__328.n else outside__(n__, s__328.n))]


# memory.sk:54
def all__46(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:150
def clear__2(v):
    resize__(v.items, 0, 0)
    v.count = 0


# memory.sk:58
def grow__22(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Keyed__1(), Keyed__1.copy__)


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


# map.sk:51
def same__4(a, b):
    return same__1(all__2(a), b)


# memory.sk:53
def all__47(v):
    return part__(array__(v.items.a), 0, v.count)


# map.sk:73
def which__9(m, key):
    if (not (size__26(m.slots) != 0)):
        return None
    h = hash__1(key)
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__48(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__48(m.slots, at).v - 1) else over__())
        e = at__39(m.entries, i)
        if ((e.hash_ == h) and same__2(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


# memory.sk:114
def at__54(v, i):
    return (s__329 := all__66(v)).a[s__329.o + (n__ if (n__ := i) < s__329.n else outside__(n__, s__329.n))]


# memory.sk:52
def size__44(v):
    return v.count


# map.sk:118
def grow__23(m):
    count = max__1((n__ if (n__ := size__26(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__2(m.slots, count)
    for i in range(size__44(m.entries)):
        slot__4(m, at__54(m.entries, i).hash_, i)


# map.sk:128
def slot__4(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__9(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__9(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())


# memory.sk:86
def pushBack__25(v, item):
    grow__38(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__330 = item.copy__()
    (s__331 := array__(v.items.a)).a[s__331.o + (n__ if (n__ := v.count) < s__331.n else outside__(n__, s__331.n))].set__(t__330)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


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


# memory.sk:58
def grow__24(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resize__(v.items, room, None)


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


# check.sk:550
def isYielding__1(v):
    if (of := callOf__1(v)) is not None:
        return of.fn_.yields
    return False


# check.sk:564
def later__1(k, v):
    if v.throws_:
        passes__1(k, v)
    here_ = here__1(k, v.at)
    add__15(here_.holds, v.holds)
    here_.throws_ = v.throws_
    item = iterOf__1(v.t)
    if isHolding__1(k.p, v.t):
        if (of := callOf__1(v)) is not None:
            turn__1(k, of, v.at, filled__3(b'a pointer in an %', all__2(said__5(item))), v.t)
    return holding__1(asValue__3(VLater__1(of=v), item, v.at), holding__2(2, here_))


# check.sk:581
def passes__1(k, v):
    if (not flies__2(k)):
        raise Error__(error__4(v.at, b'% throws, and % does not say so: an else takes the error', array__([callee__1(v), at__78(k.frames, 0).v.name])))


class VRaise__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VRaise__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


# program.sk:155
def asValue__2(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# program.sk:162
def with__1(v, part):
    pushBack__41(v.of, part)
    return v


# program.sk:167
def holding__1(v, holds):
    v.holds = holds
    return v


# map.sk:73
def which__10(m, key):
    if (not (size__26(m.slots) != 0)):
        return None
    h = hash__1(key)
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__48(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__48(m.slots, at).v - 1) else over__())
        e = at__18(m.entries, i)
        if ((e.hash_ == h) and same__2(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


# memory.sk:114
def at__55(v, i):
    return (s__332 := all__67(v)).a[s__332.o + (n__ if (n__ := i) < s__332.n else outside__(n__, s__332.n))]


# map.sk:118
def grow__25(m):
    count = max__1((n__ if (n__ := size__26(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__2(m.slots, count)
    for i in range(size__32(m.entries)):
        slot__5(m, at__55(m.entries, i).hash_, i)


# map.sk:128
def slot__5(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__9(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__9(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())


# memory.sk:86
def pushBack__26(v, item):
    grow__39(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__333 = item.copy__()
    (s__334 := array__(v.items.a)).a[s__334.o + (n__ if (n__ := v.count) < s__334.n else outside__(n__, s__334.n))].set__(t__333)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# map.sk:73
def which__11(m, key):
    if (not (size__26(m.slots) != 0)):
        return None
    h = hash__1(key)
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__48(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__48(m.slots, at).v - 1) else over__())
        e = at__21(m.entries, i)
        if ((e.hash_ == h) and same__2(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


# memory.sk:114
def at__56(v, i):
    return (s__335 := all__68(v)).a[s__335.o + (n__ if (n__ := i) < s__335.n else outside__(n__, s__335.n))]


# map.sk:118
def grow__26(m):
    count = max__1((n__ if (n__ := size__26(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__2(m.slots, count)
    for i in range(size__35(m.entries)):
        slot__6(m, at__56(m.entries, i).hash_, i)


# map.sk:128
def slot__6(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__9(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__9(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())


# memory.sk:86
def pushBack__27(v, item):
    grow__40(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__336 = item.copy__()
    (s__337 := array__(v.items.a)).a[s__337.o + (n__ if (n__ := v.count) < s__337.n else outside__(n__, s__337.n))].set__(t__336)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# map.sk:73
def which__12(m, key):
    if (not (size__26(m.slots) != 0)):
        return None
    h = hash__1(key)
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__48(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__48(m.slots, at).v - 1) else over__())
        e = at__17(m.entries, i)
        if ((e.hash_ == h) and same__2(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


# memory.sk:114
def at__57(v, i):
    return (s__338 := all__69(v)).a[s__338.o + (n__ if (n__ := i) < s__338.n else outside__(n__, s__338.n))]


# map.sk:118
def grow__27(m):
    count = max__1((n__ if (n__ := size__26(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__2(m.slots, count)
    for i in range(size__31(m.entries)):
        slot__7(m, at__57(m.entries, i).hash_, i)


# map.sk:128
def slot__7(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__9(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__9(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())


# memory.sk:86
def pushBack__28(v, item):
    grow__41(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__339 = item.copy__()
    (s__340 := array__(v.items.a)).a[s__340.o + (n__ if (n__ := v.count) < s__340.n else outside__(n__, s__340.n))].set__(t__339)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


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


# memory.sk:53
def all__48(v):
    return part__(array__(v.items.a), 0, v.count)


# tree.sk:838
def inner__2(s, look):
    if (x := asIf__1(s)) is not None:
        return inner__20(x, look)
    if (x := asFor__1(s)) is not None:
        return inner__21(x, look)
    if (x := asLoop__1(s)) is not None:
        return inner__22(x, look)
    if (x := asStepping__1(s)) is not None:
        return inner__23(x, look)
    if (x := asBlock__1(s)) is not None:
        return inner__24(x, look)
    if (x := asBreak__1(s)) is not None:
        return inner__25(x, look)
    if (x := asYield__1(s)) is not None:
        return inner__26(x, look)
    if (x := asReturn__1(s)) is not None:
        return inner__27(x, look)
    if (x := asTail__1(s)) is not None:
        return inner__28(x, look)
    if (x := asThrow__1(s)) is not None:
        return inner__29(x, look)
    if (x := asLocal__1(s)) is not None:
        return inner__30(x, look)
    if (x := asNames__1(s)) is not None:
        return inner__31(x, look)
    if (x := asAssign__1(s)) is not None:
        return inner__32(x, look)
    if (x := asSay__1(s)) is not None:
        return inner__33(x, look)
    if (x := asOtherwise__1(s)) is not None:
        return inner__34(x, look)
    if (x := asPut__1(s)) is not None:
        return inner__35(x, look)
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
    return ((size__29(e.heads) != 0) and walk__3(at__40(e.heads, 0), look))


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
def inner__13(unread__341, unread__342):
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


# tree.sk:354
def asName__1(u):
    return as__(u.is_, Name__1)


# walk.sk:99
def inner__16(unread__343, unread__344):
    return False


# tree.sk:362
def asLiteral__1(u):
    return as__(u.is_, Literal__1)


# walk.sk:100
def inner__17(unread__345, unread__346):
    return False


# tree.sk:370
def asGiving__1(u):
    return as__(u.is_, Giving__1)


# walk.sk:101
def inner__18(e, look):
    return walk__1(e.body, look)


# memory.sk:53
def all__49(v):
    return part__(array__(v.items.a), 0, v.count)


# tree.sk:46
def asMaybeOf__1(u):
    return as__(u.is_, MaybeOf__1)


# program.sk:1005
def typeOf__5(p, s, at, letters, auto):
    of = typeOf__2(p, s.of, letters, auto)
    if (of is nothing__1()):
        raise Error__(error__2(at, b'a ? is of what may be there: nothing is a void'))
    return maybe__1(of)


# tree.sk:54
def asPointerTo__1(u):
    return as__(u.is_, PointerTo__1)


# program.sk:1020
def typeOf__6(p, s, unread__347, letters, auto):
    return pointer__1(typeOf__2(p, s.of, letters, auto), s.changes)


# tree.sk:62
def asSliceOf__1(u):
    return as__(u.is_, SliceOf__1)


# program.sk:1030
def typeOf__7(p, s, unread__348, letters, auto):
    return slice___1(typeOf__2(p, s.of, letters, auto), s.changes)


# tree.sk:70
def asArrayOf__1(u):
    return as__(u.is_, ArrayOf__1)


# program.sk:1040
def typeOf__8(p, s, at, letters, auto):
    of = typeOf__2(p, s.of, letters, auto)
    count = value__1(nobody__1(p), s.count)
    if (n := copy__2(count.known)) is not None:
        if isNumeric__1(count.t):
            if (((not n.below) and (n.size != 0)) and (n.size < 2147483648)):
                return array__1(of, (n.size & 4294967295))
    raise Error__(error__2(at, b'an array is of a number the compiler knows'))


# tree.sk:78
def asTupleOf__1(u):
    return as__(u.is_, TupleOf__1)


# program.sk:1057
def typeOf__9(p, s, unread__349, letters, auto):
    of = Vec__2()
    for x in each__31(s.items):
        pushBack__2(of, typeOf__2(p, x, letters, auto))
    return compound__1(10, text__1(b''), all__7(of))


# tree.sk:86
def asFnOf__1(u):
    return as__(u.is_, FnOf__1)


# program.sk:1072
def typeOf__10(p, s, unread__350, letters, auto):
    while True:
        if (shape := copy__3(s.head.result)) is not None:
            gives__351 = typeOf__2(p, shape, letters, auto)
            break
        else:
            gives__351 = nothing__1()
            break
        break
    result = gives__351
    takes_ = Vec__2()
    for param in each__18(s.head.params):
        if (shape := copy__3(param.of)) is not None:
            pushBack__2(takes_, typeOf__2(p, shape, letters, auto))
    return function__5(result, all__7(takes_), s.head.throws_)


# program.sk:1092
def typeOf__11(p, s, at, letters, auto):
    name = s.name
    if begins__1(all__2(name), b'c.'):
        return typeNamed__1(p.names, name, at)
    if (t := get__4(letters, name)) is not None:
        return t
    if (new_ := auto) is not None:
        if (says__2(new_, name) or isLetter__1(p, name)):
            if (not says__2(new_, name)):
                pushBack__3(new_, name)
            return named__1(12, name)
    args = Vec__2()
    for x in each__31(s.args):
        pushBack__2(args, typeOf__2(p, x, letters, auto))
    if (t := get__15(G__.plain, name)) is not None:
        if (not (size__15(args) != 0)):
            return t
    if (record := get__11(p.records, name)) is not None:
        areAll__1(at, name, size__3(record.types), size__15(args))
        return compound__1(5, name, all__7(args))
    if (alias := get__5(p.aliases, name)) is not None:
        areAll__1(at, name, size__3(alias.types), size__15(args))
        return aliased__2(p, alias, all__7(args), at)
    raise Error__(error__3(at, b'no type is named %', name))


class Yield__1(Thing__):
    __slots__ = ('value',)
    things__ = {'value': 0}

    def __init__(self, value=None):
        self.value = Expr__1() if value is None else value

    def copy__(self):
        return Yield__1(self.value.copy__())

    def set__(self, x):
        self.value.set__(x.value)


# program.sk:716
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


# source.sk:217
def begins__3(s, with_):
    return ((s.n >= with_.n) and same__1(part__(s, 0, with_.n), with_))


# memory.sk:53
def all__50(v):
    return part__(array__(v.items.a), 0, v.count)


# types.sk:475
def unified__1(t, of, l):
    if (of.kind == 12):
        if (was := get__4(l, of.name)) is not None:
            return (was is t)
        put__11(l, of.name, t)
        return True
    if (t is of):
        return True
    if (((((((not (size__15(of.of) != 0)) or (t.kind != of.kind)) or (t.changes != of.changes)) or (t.throws_ != of.throws_)) or (t.count != of.count)) or (size__15(t.of) != size__15(of.of))) or (not same__2(t.name, of.name))):
        return False
    for i in range(size__15(t.of)):
        if (not unified__1(at__22(t.of, i).v, at__22(of.of, i).v, l)):
            return False
    return True


# types.sk:372
def listed__3(b, all_):
    for i in range(all_.n):
        if (i != 0):
            append__2(b, b', ')
        append__10(b, all_.a[all_.o + (n__ if (n__ := i) < all_.n else outside__(n__, all_.n))])


# memory.sk:114
def at__58(v, i):
    return (s__352 := all__70(v)).a[s__352.o + (n__ if (n__ := i) < s__352.n else outside__(n__, s__352.n))]


# map.sk:118
def grow__28(m):
    count = max__1((n__ if (n__ := size__26(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__2(m.slots, count)
    for i in range(size__33(m.entries)):
        slot__8(m, at__58(m.entries, i).hash_, i)


# map.sk:128
def slot__8(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__9(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__9(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())


# memory.sk:86
def pushBack__29(v, item):
    grow__42(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__353 = item.copy__()
    (s__354 := array__(v.items.a)).a[s__354.o + (n__ if (n__ := v.count) < s__354.n else outside__(n__, s__354.n))].set__(t__353)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# memory.sk:58
def grow__29(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resize__(v.items, room, None)


# check.sk:628
def some__1(v):
    if ((v.t is nothing__1()) or (v.t.kind == 18)):
        raise Error__(error__2(v.at, b'this gives nothing'))
    return v


# check.sk:657
def fitted__1(k, v, t, widen):
    s = v.t
    if (s is t):
        return taken__1(k, v)
    if (asVMade__1(v.is_) is not None):
        return v
    if ((((t.kind == 7) and (s.kind != 7)) and (s.kind != 14)) and (s.kind != 16)):
        got_ = fitted__1(k, v, to__1(t), widen)
        got__355 = got_
        if got__355 is None:
            return None
        got = got__355
        return as___1(got, t)
    if (of := asVClosure__1(v.is_)) is not None:
        if (item := iterated__1(t)) is not None:
            got_ = fitted__1(k, of.puts.value, item, widen)
            got__356 = got_
            if got__356 is None:
                return None
            got = got__356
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
            raise Error__(error__2(v.at, b'C is given a function of a name'))
        if (isOpen__1(to_) or (not takes__4(k, v, of.of, to_, Letters__1()))):
            return None
        lasting__1(k, to_, v.at)
        got = lambda__1(k, v, of.of, takes__1(to_), to__1(to_), to_.throws_)
        if (asVLambda__1(got.is_) is not None):
            if (t is not to_):
                return as___1(got, t)
        made = copied__1(got)
        made.t = t
        return made
    if (of := asVNamed__1(v.is_)) is not None:
        return nameFitted__1(k, v, of.name, t)
    if (asVOfC__1(v.is_) is not None):
        if ((not (s.count != 0)) and (function__5(to__1(s), takes__1(s), False) is there__1(t))):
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


# check.sk:852
def misfit__1(k, v, t):
    s = v.t
    if ((s.kind == 13) and (t.kind == 0)):
        return filled__1(b'% is no %', array__([said__1(leastOut__1(numbers__1(v), t)), said__5(t)]))
    if ((s.kind == 0) and (t.kind == 0)):
        return filled__1(b'this is a %, and a % is needed: say %(...)', array__([said__5(s), said__5(t), said__5(t)]))
    if ((s.kind == 7) and (t is to__1(s))):
        return filled__2(array__([b'this is a %, which may be none, and a % is needed: if x = ', b'..., or an else']), array__([said__5(s), said__5(t)]))
    if (of := asVUntyped__1(v.is_)) is not None:
        return filled__1(b'this is %, and a % is needed', array__([saidOf__2(k, of.of), said__5(t)]))
    return filled__1(b'this is %, and a % is needed', array__([article__1(t, s), said__5(t)]))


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
        self.which = Vec__62() if which is None else which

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


# memory.sk:52
def size__45(v):
    return v.count


# memory.sk:113
def at__59(v, i):
    return item__(all__71(v), i)


# memory.sk:113
def at__60(v, i):
    return (s__357 := all__72(v)).a[s__357.o + (n__ if (n__ := i) < s__357.n else outside__(n__, s__357.n))]


# map.sk:95
def get__13(m, key):
    got__358 = which__18(m, key)
    if got__358 is None:
        return None
    i = got__358
    return (at__79(m.entries, i).value,)


# map.sk:147
def put__19(m, key, value):
    if (at := find__16(m, key)) is not None:
        at.v = value
    else:
        add__20(m, Keyed__16(key, value, hash__4(key)))


# memory.sk:53
def all__51(v):
    return part__(array__(v.items.a), 0, v.count)


# map.sk:110
def find__10(m, key):
    got__359 = which__6(m, key)
    if got__359 is None:
        return None
    i = got__359
    return Field__(at__80(m.entries, i), 'value')


# map.sk:139
def add__14(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__51(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__26(m.slots) * 3) <= 4294967295 else over__())):
        grow__43(m)
    slot__10(m, e.hash_, size__51(m.entries))
    pushBack__42(m.entries, e.copy__())


# program.sk:1609
def keptBy__1(p, of):
    if (known_ := get__16(p.keeps, of.name)) is not None:
        return known_
    letters = asLetters__1(of.types)
    kept = Letters__1()
    for name in each__11(of.types):
        said_ = False
        for i in range(size__4(of.fields)):
            said_ = (said_ or says__3(typeOf__1(p, at__2(of.fields, i), letters), name))
        if (not said_):
            put__11(kept, name, None)
    put__21(p.keeps, of.name, kept)
    return kept


# types.sk:404
def has__11(l, name):
    return (which__5(l, name) is not None)


# program.sk:1504
def isBehind__1(name):
    return (is__2(name, b'Ref') or is__2(name, b'CPtr'))


# memory.sk:58
def grow__30(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resize__(v.items, room, None)


# check.sk:199
def depth__2(k):
    return size__46(k.scopes)


# check.sk:202
def variable__1(name, t, at, depth_):
    return Var__1(name=name, t=t, at=at, depth=depth_)


# check.sk:186
def find__11(k, name):
    i = size__46(k.scopes)
    while (i != 0):
        i = (n__ if 0 <= (n__ := i - 1) else over__())
        for x in each__22(at__81(k.scopes, i).v.of):
            if same__2(x.name, name):
                return x
    return None


# check.sk:280
def labelOf__1(k, name):
    i = size__56(k.labels)
    while (i != 0):
        i = (n__ if 0 <= (n__ := i - 1) else over__())
        if same__2(at__82(k.labels, i).name, name):
            return at__82(k.labels, i).label
    return None


# memory.sk:52
def size__46(v):
    return v.count


# memory.sk:114
def at__61(v, i):
    return item__(all__73(v), i)


# tree.sk:742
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


class Name__1(Thing__):
    __slots__ = ('name',)
    things__ = {}

    def __init__(self, name=None):
        self.name = name

    def copy__(self):
        return Name__1(self.name)

    def set__(self, x):
        self.name = x.name


# walk.sk:190
def mentions__1(of, name):
    t__362 = of
    def make__360(s, e):
        return isMention__1(s, e, name)
    return walk__2(t__362, make__360)


# memory.sk:140
def only__1(v, right):
    count = 0
    for i in range(size__3(v)):
        if right(at__6(v, i)):
            at__6(v, count).v = at__6(v, i).v
            count = (n__ if (n__ := count + 1) <= 4294967295 else over__())
    cut__3(v, count)


# walk.sk:186
def mentions__2(of, name):
    t__365 = of
    def make__363(s, e):
        return isMention__1(s, e, name)
    return walk__3(t__365, make__363)


# check.sk:243
def enter__1(k):
    pushBack__20(k.scopes, Scope__1())


# tree.sk:890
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


# memory.sk:86
def pushBack__30(v, item):
    grow__44(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__366 = item.copy__()
    (s__367 := array__(v.items.a)).a[s__367.o + (n__ if (n__ := v.count) < s__367.n else outside__(n__, s__367.n))].set__(t__366)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# check.sk:246
def leave__1(k):
    got__368 = pop__4(k.scopes)
    if got__368 is None:
        return
    scope = got__368
    for x in each__22(scope.of):
        if ((not x.read) and (not x.param)):
            raise Error__(error__3(x.at, b'% is never read', x.name))


# memory.sk:52
def size__47(v):
    return v.count


# memory.sk:113
def at__62(v, i):
    return item__(all__74(v), i)


class Lasting__1(Thing__):
    __slots__ = ('held', 'depth', 'at', 'what', 't', 'within',)
    things__ = {'within': 0}

    def __init__(self, held=None, depth=0, at=None, what=None, t=None, within=None):
        self.held = held
        self.depth = depth
        self.at = at
        self.what = what
        self.t = t
        self.within = Vec__21() if within is None else within

    def copy__(self):
        return Lasting__1(self.held, self.depth, self.at, self.what, self.t, self.within.copy__())

    def set__(self, x):
        self.held = x.held
        self.depth = x.depth
        self.at = x.at
        self.what = x.what
        self.t = x.t
        self.within.set__(x.within)


# program.sk:61
def add__15(to_, of):
    if (all_ := of) is not None:
        for h in each__32(all_.of):
            if (not contains__1(to_, h.copy__())):
                pushBack__31(to_, h.copy__())


# memory.sk:52
def size__48(v):
    return v.count


# memory.sk:99
def pop__3(v):
    if (not (v.count != 0)):
        return None
    v.count = (n__ if 0 <= (n__ := v.count - 1) else over__())
    return (s__369 := array__(v.items.a)).a[s__369.o + (n__ if (n__ := v.count) < s__369.n else outside__(n__, s__369.n))].copy__()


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


# program.sk:67
def contains__1(all_, h):
    for x in each__32(all_):
        if ((x.how == h.how) and (x.of is h.of)):
            return True
    return False


# memory.sk:86
def pushBack__31(v, item):
    grow__45(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__370 = item.copy__()
    (s__371 := array__(v.items.a)).a[s__371.o + (n__ if (n__ := v.count) < s__371.n else outside__(n__, s__371.n))].set__(t__370)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# memory.sk:86
def pushBack__32(v, item):
    grow__46(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__372 = item.copy__()
    (s__373 := array__(v.items.a)).a[s__373.o + (n__ if (n__ := v.count) < s__373.n else outside__(n__, s__373.n))].set__(t__372)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# check.sk:431
def turn__1(k, by, at, what, t):
    pushBack__32(k.p.late, Late__1(t, by, k.of, at, filled__1(b'%: it may be to what % has for this turn of the for', array__([what, by.fn_.name]))))


# memory.sk:54
def all__52(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:107
def append__14(v, items):
    grow__45(v, (n__ if (n__ := v.count + items.n) <= 4294967295 else over__()))
    copyThings__(part__(array__(v.items.a), v.count, items.n), items, Hold__1.copy__, 0)
    v.count = (n__ if (n__ := v.count + items.n) <= 4294967295 else over__())


# check.sk:457
def isTrusted__1(k, x):
    got__374 = k.of
    if got__374 is None:
        return False
    of = got__374
    f = of.fn_
    if (x.maker is not None):
        return False
    for i in range(size__15(f.params)):
        if (name := at__27(f.names, i).v) is not None:
            if same__2(name.text, x.name):
                for letter in lettersOf__1(at__13(f.params, i).v):
                    for t in each__9(f.params):
                        if mayChange__1(t, letter):
                            return True
    return False


# check.sk:421
def isWithin__1(x, of):
    if (maker := of.maker) is not None:
        for y in each__22(x.within):
            if (y is maker):
                return True
    return False


# memory.sk:52
def size__49(v):
    return v.count


# memory.sk:113
def at__63(v, i):
    return (s__375 := all__75(v)).a[s__375.o + (n__ if (n__ := i) < s__375.n else outside__(n__, s__375.n))]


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


# memory.sk:52
def size__50(v):
    return v.count


# memory.sk:113
def at__64(v, i):
    return (s__376 := all__76(v)).a[s__376.o + (n__ if (n__ := i) < s__376.n else outside__(n__, s__376.n))]


# memory.sk:52
def size__51(v):
    return v.count


# memory.sk:53
def all__53(v):
    return part__(array__(v.items.a), 0, v.count)


# map.sk:49
def same__5(a, b):
    return (a is b)


# memory.sk:113
def at__65(v, i):
    return (s__377 := all__77(v)).a[s__377.o + (n__ if (n__ := i) < s__377.n else outside__(n__, s__377.n))]


# memory.sk:54
def all__54(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:58
def grow__31(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Keyed__6(), Keyed__6.copy__)


# map.sk:73
def which__13(m, key):
    if (not (size__26(m.slots) != 0)):
        return None
    h = hash__1(key)
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__48(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__48(m.slots, at).v - 1) else over__())
        e = at__66(m.entries, i)
        if ((e.hash_ == h) and same__2(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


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


# memory.sk:113
def at__66(v, i):
    return (s__378 := all__78(v)).a[s__378.o + (n__ if (n__ := i) < s__378.n else outside__(n__, s__378.n))]


# map.sk:110
def find__12(m, key):
    got__379 = which__13(m, key)
    if got__379 is None:
        return None
    i = got__379
    return Field__(at__83(m.entries, i), 'value')


# map.sk:139
def add__16(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__43(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__26(m.slots) * 3) <= 4294967295 else over__())):
        grow__47(m)
    slot__11(m, e.hash_, size__43(m.entries))
    pushBack__43(m.entries, e.copy__())


# typed.sk:1218
def asDoIf__1(u):
    return as__(u.is_, DoIf__1)


# python.sk:379
def box__3(s):
    box__20(s.test)
    box__1(all__56(s.then))
    box__1(all__56(s.other))


# typed.sk:1226
def asDoFor__1(u):
    return as__(u.is_, DoFor__1)


# python.sk:385
def box__4(s):
    box__20(s.low)
    box__20(s.high)
    box__1(all__56(s.body))


# typed.sk:1234
def asDoEach__1(u):
    return as__(u.is_, DoEach__1)


# python.sk:391
def box__5(s):
    box__20(s.of)
    box__1(all__56(s.body))


# typed.sk:1242
def asDoLoop__1(u):
    return as__(u.is_, DoLoop__1)


# python.sk:396
def box__6(s):
    box__21(s.test)
    box__1(all__56(s.body))


# typed.sk:1250
def asDoStep__1(u):
    return as__(u.is_, DoStep__1)


# python.sk:401
def box__7(s):
    box__1(all__56(s.body))
    box__1(all__56(s.steps))


# typed.sk:1258
def asDoBlock__1(u):
    return as__(u.is_, DoBlock__1)


# python.sk:424
def box__8(s):
    box__1(all__56(s.body))


# typed.sk:1266
def asDoBreak__1(u):
    return as__(u.is_, DoBreak__1)


# python.sk:425
def box__9(s):
    box__21(s.value)


# typed.sk:1274
def asDoYield__1(u):
    return as__(u.is_, DoYield__1)


# python.sk:426
def box__10(s):
    box__20(s.value)


# typed.sk:1282
def asDoReturn__1(u):
    return as__(u.is_, DoReturn__1)


# python.sk:427
def box__11(s):
    box__21(s.value)


# typed.sk:1290
def asDoTail__1(u):
    return as__(u.is_, DoTail__1)


# python.sk:428
def box__12(s):
    box__20(s.value)


# typed.sk:1298
def asDoThrow__1(u):
    return as__(u.is_, DoThrow__1)


# python.sk:429
def box__13(s):
    box__20(s.value)


# typed.sk:1306
def asDoLocal__1(u):
    return as__(u.is_, DoLocal__1)


# python.sk:430
def box__14(s):
    box__21(s.value)


# typed.sk:1314
def asDoNames__1(u):
    return as__(u.is_, DoNames__1)


# python.sk:431
def box__15(s):
    box__20(s.value)


# typed.sk:1322
def asDoAssign__1(u):
    return as__(u.is_, DoAssign__1)


# python.sk:414
def box__16(s):
    box__20(s.to)
    box__20(s.value)


# typed.sk:1330
def asDoChange__1(u):
    return as__(u.is_, DoChange__1)


# python.sk:419
def box__17(s):
    box__20(s.to)
    box__20(s.value)


# typed.sk:1338
def asDoSay__1(u):
    return as__(u.is_, DoSay__1)


# python.sk:432
def box__18(s):
    box__20(s.value)


# typed.sk:1346
def asDoOtherwise__1(u):
    return as__(u.is_, DoOtherwise__1)


# python.sk:406
def box__19(s):
    box__20(s.value)
    box__1(all__56(s.body))
    if (then := copy__5(s.then)) is not None:
        box__2(then)


# memory.sk:53
def all__55(v):
    return part__(array__(v.items.a), 0, v.count)


# python.sk:1515
def does__3(y, s):
    conditional__1(y, s, b'if')


# python.sk:1605
def does__4(y, s):
    two = several__1(y, array__([s.low, s.high]))
    from_ = filled__1(b'%, ', array__([at__6(two.of, 0).v]))
    if is__2(at__6(two.of, 0).v, b'0'):
        from_ = text__1(b'')
    head = filled__1(b'for % in range(%%):', array__([target__1(y, s.named), from_, at__6(two.of, 1).v]))
    level__1(y, head, None, all__56(s.body), array__([s.named]), None, None)


# python.sk:1616
def does__5(y, s):
    of = py__1(y, s.of)
    if s.of.throws_:
        raised__2(y)
    names = Vec__4()
    for x in each__22(s.named):
        pushBack__3(names, target__1(y, x))
    head = filled__1(b'for % in %:', array__([listed__1(all__6(names)), of]))
    level__1(y, head, None, all__56(s.body), all__55(s.named), None, None)


# python.sk:1631
def does__6(y, s):
    always = text__1(b'while True:')
    if is__2(s.word, b'do'):
        level__1(y, always, None, all__56(s.body), array__([]), None, s.test)
        return
    head = always
    first = None
    if (test := s.test) is not None:
        if hasSteps__1(test):
            first = test
        else:
            head = filled__1(b'while %:', array__([py__1(y, test)]))
    level__1(y, head, None, all__56(s.body), array__([]), first, None)


# python.sk:1650
def does__7(y, s):
    steps__1(y, all__56(s.body))
    steps__1(y, all__56(s.steps))


# python.sk:1655
def does__8(y, s):
    if (s.label is None):
        steps__1(y, all__56(s.body))
        return
    level__1(y, text__1(b'while True:'), s.label, all__56(s.body), array__([]), None, None)


# python.sk:1663
def does__9(y, s):
    label = s.label
    if (v := s.value) is not None:
        if (into := label.into) is not None:
            if (t := label.t) is not None:
                while True:
                    if isNumber__1(v):
                        gives__380 = numbered__1(v, t)
                        break
                    else:
                        gives__380 = v
                        break
                    break
                of = gives__380
                say__3(y, b'% = %', array__([into, given__6(y, of)]))
    levels = y.frame.levels
    last = (n__ if 0 <= (n__ := size__57(levels) - 1) else over__())
    at = last
    while (at__84(levels, at).v.label is not label):
        at = (n__ if 0 <= (n__ := at - 1) else over__())
    if (at < last):
        to_ = at__84(levels, at).v
        if (to_.out is None):
            to_.out = named__5(y, b'out')
        got__381 = to_.out
        if got__381 is None:
            fatal__1(b'shiton: a loop that is left, and no name')
        out = got__381
        say__4(y, b'% = True', out)
        for i in range((n__ if (n__ := at + 1) <= 4294967295 else over__()), size__57(levels)):
            put__22(at__84(levels, i).v.through, out)
    say__5(y, b'break')


# python.sk:1696
def does__10(y, s):
    say__4(y, b'yield %', given__6(y, s.value))


# python.sk:1699
def does__11(y, s):
    if (v := s.value) is not None:
        say__4(y, b'return %', given__6(y, v))
    else:
        say__5(y, b'return')


# python.sk:1706
def does__12(y, s):
    say__4(y, b'return %', given__6(y, s.value))


# python.sk:1709
def does__13(y, s):
    raised__2(y)
    say__4(y, b'raise Error__(%)', py__1(y, s.value))


# python.sk:1427
def does__14(y, s):
    x = s.named
    while True:
        if (v := s.value) is not None:
            gives__382 = given__6(y, v)
            break
        else:
            gives__382 = zero__1(y, x.t)
            break
        break
    value = gives__382
    form = (b'% = Box__(%)' if x.boxed else b'% = %')
    say__3(y, form, array__([target__1(y, x), value]))
    x.home = y.frame
    pushBack__13(y.fresh, x)


# python.sk:1440
def does__15(y, s):
    value = given__6(y, s.value)
    names = Vec__4()
    for x in each__22(s.named):
        pushBack__3(names, target__1(y, x))
    say__3(y, b'% = %', array__([listed__1(all__6(names)), value]))
    for x in each__22(s.named):
        boxes__1(y, x)
    append__11(y.fresh, all__55(s.named))


# python.sk:1456
def does__16(y, s):
    place = s.to
    thing = isThing__1(place.t)
    ends_ = ends__2(y.p, place.t)
    v = given__6(y, s.value)
    local_ = asVLocal__1(place.is_)
    if ((ends_ or hasSteps__1(place)) or ((thing and (local_ is None)) and (not (isIdle__1(place) and isIdle__1(s.value))))):
        v = kept__1(y, v, b't')
    while True:
        if (x := local_) is not None:
            gives__383 = local__2(y, x.of, (not thing))
            break
        else:
            gives__383 = py__1(y, place)
            break
        break
    to_ = gives__383
    if ends_:
        say__6(y, ended__1(y, place.t, to_))
    if (not thing):
        say__3(y, b'% = %', array__([to_, v]))
    elif (place.t.kind == 5):
        say__3(y, b'%.set__(%)', array__([to_, v]))
    else:
        say__3(y, b'put__(%, %, %)', array__([to_, v, said__1(num__1(depth__1(place.t)))]))


# python.sk:1488
def does__17(y, s):
    place = s.to
    by = py__1(y, s.value)
    if (not isIdle__1(s.value)):
        by = kept__1(y, by, b't')
    while True:
        if (x := asVLocal__1(place.is_)) is not None:
            gives__384 = local__2(y, x.of, True)
            break
        elif (isIdle__1(place) and (not hasIndex__1(place))):
            gives__384 = py__1(y, place)
            break
        else:
            gives__384 = filled__1(b'%.v', array__([kept__1(y, whereIs__1(y, place), b'p')]))
            break
        break
    to_ = gives__384
    say__3(y, b'% = %', array__([to_, operated__1(s.op, place.t, to_, by, copy__2(s.value.known))]))


# python.sk:1505
def does__18(y, s):
    t = s.value.t
    of = py__1(y, s.value)
    if (((t is not nothing__1()) and (t.kind != 18)) and ends__2(y.p, t)):
        say__6(y, ended__1(y, t, of))
    else:
        say__6(y, of)


# python.sk:1715
def does__19(y, s):
    v = s.value
    got = named__5(y, b'got')
    got__385 = asVGot__1(s.got.is_)
    if got__385 is None:
        fatal__1(b'shiton: an else of nothing')
    told = got__385
    told.text = got
    vars_ = Vec__21()
    if v.throws_:
        all_ = several__1(y, all__57(v.of))
        idle = areIdle__1(all__57(v.of))
        for i in range(size__45(v.of)):
            if ((not idle) and (not isSame__2(at__68(v.of, i).v))):
                at__6(all_.of, i).v = kept__1(y, at__6(all_.of, i).v, b't')
        call_ = called__3(y, v, all__6(all_.of))
        error = named__5(y, b'e')
        say__5(y, b'try:')
        say__3(y, b'    % = %', array__([got, call_]))
        say__4(y, b'except Error__ as %:', error)
        if (x := s.error) is not None:
            say__3(y, b'    % = %.error', array__([target__1(y, x), error]))
            pushBack__13(vars_, x)
    else:
        say__3(y, b'% = %', array__([got, given__6(y, v)]))
        say__4(y, b'if % is None:', got)
        told.text = whatIs__1(v.t, got)
    under__2(y, all__56(s.body), all__17(vars_))
    if (then := copy__5(s.then)) is not None:
        does__1(y, then)
    elif ((v.t is not nothing__1()) and ends__2(y.p, v.t)):
        say__5(y, b'else:')
        say__4(y, b'    %', ended__1(y, v.t, py__1(y, s.got)))


# core.sk:96
def each__29(s):
    for i in range(s.n):
        yield s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))]


# python.sk:604
def local__2(y, x, changed):
    name = orElse__1(x.called, own__2(y, x.name))
    if x.boxed:
        return filled__1(b'%.v', array__([name]))
    if (changed and (x.home is not y.frame)):
        put__22(y.frame.outer, name)
    return name


# map.sk:73
def which__14(m, key):
    if (not (size__26(m.slots) != 0)):
        return None
    h = hash__4(key)
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__48(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__48(m.slots, at).v - 1) else over__())
        e = at__67(m.entries, i)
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


# memory.sk:113
def at__67(v, i):
    return (s__386 := all__79(v)).a[s__386.o + (n__ if (n__ := i) < s__386.n else outside__(n__, s__386.n))]


# map.sk:110
def find__13(m, key):
    got__387 = which__14(m, key)
    if got__387 is None:
        return None
    i = got__387
    return Field__(at__85(m.entries, i), 'value')


# map.sk:139
def add__17(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__58(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__26(m.slots) * 3) <= 4294967295 else over__())):
        grow__48(m)
    slot__12(m, e.hash_, size__58(m.entries))
    pushBack__44(m.entries, e.copy__())


# program.sk:306
def which__15(f, name):
    for i in range(size__3(f.names)):
        if same__2(at__23(f.names, i).v, name):
            return i
    return None


# python.sk:110
def noPython__1(at, what, of):
    return error__3(at, b'the Python %', filled__1(what, of))


# numbers.sk:12
def isZero__1(n):
    return (n.size == 0)


# types.sk:248
def isSigned__1(t):
    return ((s__388 := all__2(t.name)).a[s__388.o + (n__ if (n__ := 0) < s__388.n else outside__(n__, s__388.n))] == 105)


# cpp.sk:407
def cast___1(w, t, of):
    return filled__1(b'static_cast<%>(%)', array__([typed__1(w, t), of]))


# types.sk:233
def there__1(t):
    if (t.kind == 7):
        return to__1(t)
    return t


# cpp.sk:493
def closing__1(w, t, result, name):
    all_ = Vec__4()
    for x in each__21(takes__1(t)):
        pushBack__3(all_, typed__1(w, x))
    of = filled__1(b'static_cast<% (*)(%)>(&%)', array__([result, listed__1(all__6(all_)), name]))
    return filled__1(b'sk::named<%>(%)', array__([of, of]))


# cpp.sk:882
def functionOfC__1(w, name, of):
    own_ = filled__1(b'c__%', array__([name]))
    if has__12(w.cs, name):
        return own_
    params = Vec__4()
    for t in each__9(takesOfC__1(of).of):
        pushBack__3(params, typed__1(w, t))
    if has__13(of, b'variadic'):
        pushBack__3(params, text__1(b'...'))
    result = text__1(b'[[noreturn]] void')
    if (not has__13(of, b'never')):
        result = typed__1(w, typeOfC__1(must__1(of, b'result')))
    line = filled__1(b'% %(%) __asm__("%");', array__([result, own_, listed__1(all__6(params)), name]))
    put__20(w.cs, name, line)
    return own_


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


# map.sk:91
def has__12(m, key):
    return (which__19(m, key) is not None)


# names.sk:357
def typeOfC__1(j):
    if (j.kind == 2):
        s = j.text
        if is__2(s, b'char'):
            return int__1(4)
        if (is__2(s, b'f32') or is__2(s, b'f64')):
            return named__1(1, s)
        got__389 = get__15(G__.plain, s)
        if got__389 is None:
            fatal__1(b"shiton: a type of C's nobody knows")
        t = got__389
        return t
    kind = at__71(j.of, 0).v.text
    of = at__71(j.of, 1).v
    if is__2(kind, b'struct'):
        return structOfC__2(of.text)
    if is__2(kind, b'[]'):
        return array__1(typeOfC__1(at__71(j.of, 2).v), countOf__1(of))
    if is__2(kind, b'fn'):
        takes_ = Vec__2()
        for x in each__30(of.of):
            pushBack__2(takes_, typeOfC__1(x))
        return functionOfC__2(typeOfC__1(at__71(j.of, 2).v), all__7(takes_), (size__52(j.of) > 3))
    if (is__2(kind, b'*') and is__2(of.text, b'char')):
        return maybe__1(basic__1(4))
    to_ = typeOfC__1(of)
    if (to_.kind == 11):
        return maybe__1(to_)
    return maybe__1(pointer__1(to_, is__2(kind, b'*mut')))


# map.sk:147
def put__20(m, key, value):
    if (at := find__17(m, key)) is not None:
        at.v = value
    else:
        add__21(m, Keyed__7(key, value, hash__1(key)))


class VSize__1(Thing__):
    __slots__ = ('of',)
    things__ = {}

    def __init__(self, of=None):
        self.of = of

    def copy__(self):
        return VSize__1(self.of)

    def set__(self, x):
        self.of = x.of


class VLocal__1(Thing__):
    __slots__ = ('of',)
    things__ = {}

    def __init__(self, of=None):
        self.of = of

    def copy__(self):
        return VLocal__1(self.of)

    def set__(self, x):
        self.of = x.of


class VGlobal__1(Thing__):
    __slots__ = ('of',)
    things__ = {}

    def __init__(self, of=None):
        self.of = of

    def copy__(self):
        return VGlobal__1(self.of)

    def set__(self, x):
        self.of = x.of


# memory.sk:86
def pushBack__33(v, item):
    grow__49(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__390 := array__(v.items.a)).a[s__390.o + (n__ if (n__ := v.count) < s__390.n else outside__(n__, s__390.n))] = item
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


class VNamed__1(Thing__):
    __slots__ = ('name',)
    things__ = {}

    def __init__(self, name=None):
        self.name = name

    def copy__(self):
        return VNamed__1(self.name)

    def set__(self, x):
        self.name = x.name


class VMade__1(Thing__):
    __slots__ = ('of',)
    things__ = {}

    def __init__(self, of=None):
        self.of = of

    def copy__(self):
        return VMade__1(self.of)

    def set__(self, x):
        self.of = x.of


class VUntyped__1(Thing__):
    __slots__ = ('of',)
    things__ = {}

    def __init__(self, of=None):
        self.of = of

    def copy__(self):
        return VUntyped__1(self.of)

    def set__(self, x):
        self.of = x.of


class VLambda__1(Thing__):
    __slots__ = ('of',)
    things__ = {}

    def __init__(self, of=None):
        self.of = of

    def copy__(self):
        return VLambda__1(self.of)

    def set__(self, x):
        self.of = x.of


# cpp.sk:138
def named__6(w, name):
    return named__7(w, text__1(name))


# cpp.sk:1072
def nameOf__2(w, x):
    if is__2(x.name, b'_'):
        return named__6(w, b'unread')
    return own__1(w, x.name)


# cpp.sk:1002
def inner__19(w, frame, head, rule):
    frame.around = w.frame
    say__12(w, head)
    first = size__3(w.lines)
    w.frame = frame
    rule()
    framed__2(w, first)
    got__391 = frame.around
    if got__391 is None:
        fatal__1(b'shiton: a function made in none')
    w.frame = got__391
    say__11(w, b'};')


class VClosure__1(Thing__):
    __slots__ = ('steps', 'puts',)
    things__ = {'steps': 0}

    def __init__(self, steps=None, puts=None):
        self.steps = Vec__45() if steps is None else steps
        self.puts = puts

    def copy__(self):
        return VClosure__1(self.steps.copy__(), self.puts)

    def set__(self, x):
        self.steps.set__(x.steps)
        self.puts = x.puts


class DoYield__1(Thing__):
    __slots__ = ('value',)
    things__ = {}

    def __init__(self, value=None):
        self.value = value

    def copy__(self):
        return DoYield__1(self.value)

    def set__(self, x):
        self.value = x.value


# memory.sk:53
def all__56(v):
    return part__(array__(v.items.a), 0, v.count)


# cpp.sk:1034
def closure__1(w, item, rule):
    name = named__6(w, b'make')
    frame = cppFrame__1(2, nothing__1(), False)
    frame.put = named__6(w, b'put')
    frame.mine = named__6(w, b'mine')
    head = filled__1(b'auto % = [&](Fn<bool, %> %) -> void {', array__([name, item, frame.put]))
    inner__19(w, frame, head, rule)
    return filled__1(b'Fn<void, Fn<bool, %>>::of(%)', array__([item, name]))


class VLater__1(Thing__):
    __slots__ = ('of',)
    things__ = {}

    def __init__(self, of=None):
        self.of = of

    def copy__(self):
        return VLater__1(self.of)

    def set__(self, x):
        self.of = x.of


# memory.sk:114
def at__68(v, i):
    return item__(all__57(v), i)


# cpp.sk:120
def say__9(w, what, of):
    say__12(w, filled__1(what, of))


class VCall__1(Thing__):
    __slots__ = ('of',)
    things__ = {}

    def __init__(self, of=None):
        self.of = of

    def copy__(self):
        return VCall__1(self.of)

    def set__(self, x):
        self.of = x.of


# cpp.sk:119
def say__10(w, what, of):
    say__12(w, filled__1(what, array__([of])))


# cpp.sk:118
def say__11(w, what):
    say__12(w, text__1(what))


# cpp.sk:974
def raised__1(w, error):
    base_ = base__1(w.frame)
    if base_.throws_:
        return leaving__1(w, filled__1(b'sk::Fail{%}', array__([error])))
    got__392 = base_.around
    if got__392 is None:
        fatal__1(b'shiton: an error nobody throws')
    around = got__392
    maker = base__1(around)
    maker.lands = True
    return filled__1(b'{ % = %; ++thrown__; % }', array__([maker.mine, error, leaving__1(w, zeros__1(w))]))


class VWiden__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VWiden__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


class VWrap__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VWrap__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


class VTo__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VTo__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


class VCast__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VCast__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


class VTruth__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VTruth__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


class VNot__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VNot__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


class VLogic__1(Thing__):
    __slots__ = ('op',)
    things__ = {}

    def __init__(self, op=None):
        self.op = op

    def copy__(self):
        return VLogic__1(self.op)

    def set__(self, x):
        self.op = x.op


class VCompare__1(Thing__):
    __slots__ = ('op',)
    things__ = {}

    def __init__(self, op=None):
        self.op = op

    def copy__(self):
        return VCompare__1(self.op)

    def set__(self, x):
        self.op = x.op


class VBinary__1(Thing__):
    __slots__ = ('op',)
    things__ = {}

    def __init__(self, op=None):
        self.op = op

    def copy__(self):
        return VBinary__1(self.op)

    def set__(self, x):
        self.op = x.op


# cpp.sk:634
def checkedAs__1(op, by):
    if is__2(op, b'+'):
        return b'add'
    if is__2(op, b'-'):
        return b'sub'
    if is__2(op, b'*'):
        return b'mul'
    if (n := copy__2(by.known)) is not None:
        if (not (n.below and (n.size == 1))):
            return None
    if is__2(op, b'/'):
        return b'div'
    if is__2(op, b'%'):
        return b'mod'
    if is__2(op, b'<<'):
        return b'shl'
    if is__2(op, b'>>'):
        return b'shr'
    return None


class VWraps__1(Thing__):
    __slots__ = ('op',)
    things__ = {}

    def __init__(self, op=None):
        self.op = op

    def copy__(self):
        return VWraps__1(self.op)

    def set__(self, x):
        self.op = x.op


class VFlip__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VFlip__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


class VSelect__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VSelect__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


class Texts__1(Thing__):
    __slots__ = ('of',)
    things__ = {'of': 0}

    def __init__(self, of=None):
        self.of = Vec__4() if of is None else of

    def copy__(self):
        return Texts__1(self.of.copy__())

    def set__(self, x):
        self.of.set__(x.of)


# memory.sk:54
def all__57(v):
    return part__(array__(v.items.a), 0, v.count)


# cpp.sk:398
def all__58(w, of):
    made = Texts__1()
    for v in each__33(of):
        pushBack__3(made.of, cpp__1(w, v))
    return made


class VField__1(Thing__):
    __slots__ = ('name',)
    things__ = {}

    def __init__(self, name=None):
        self.name = name

    def copy__(self):
        return VField__1(self.name)

    def set__(self, x):
        self.name = x.name


class VBits__1(Thing__):
    __slots__ = ('name',)
    things__ = {}

    def __init__(self, name=None):
        self.name = name

    def copy__(self):
        return VBits__1(self.name)

    def set__(self, x):
        self.name = x.name


# cpp.sk:558
def bitsIn__1(w, t, name):
    typed__1(w, t)
    fields = fieldsOf__1(w.p, t)
    got__393 = which__15(fields, name)
    if got__393 is None:
        fatal__1(b'shiton: bits of no field')
    i = got__393
    got__394 = layout__1(w.p, t)
    if got__394 is None:
        fatal__1(b"shiton: bits of no struct of C's")
    layout = got__394
    of = at__22(fields.types, i).v
    size = (8 if (of.kind == 2) else of.count)
    at = at__48(layout.at, i).v
    return filled__1(b'<%, %u, %u, %u>', array__([typed__1(w, of), said__1(num__1(((n__ if (n__ := (at // some__(size)) * size) <= 4294967295 else over__()) // 8))), said__1(num__1((at % some__(size)))), said__1(num__1(at__48(layout.wide, i).v))]))


class VIndex__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VIndex__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


class VDeref__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VDeref__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


class VAddress__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VAddress__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


class VItems__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VItems__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


class VCount__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VCount__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


class VSlice__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VSlice__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


class VSliced__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VSliced__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


class VListed__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VListed__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


class VTuple__1(Thing__):
    __slots__ = ('nothing',)
    things__ = {}

    def __init__(self, nothing=False):
        self.nothing = nothing

    def copy__(self):
        return VTuple__1(self.nothing)

    def set__(self, x):
        self.nothing = x.nothing


# memory.sk:113
def at__69(v, i):
    return (s__395 := all__80(v)).a[s__395.o + (n__ if (n__ := i) < s__395.n else outside__(n__, s__395.n))]


# cpp.sk:753
def setting__1(w, to_, t, which_, of):
    place = text__1(to_)
    if (layout := layout__1(w.p, t)) is not None:
        if hasBits__1(layout, which_.name):
            return filled__1(b'sk::setBits%(&%, %);', array__([bitsIn__1(w, t, which_.name), place, of]))
    if (t.kind == 9):
        return filled__1(b'%.v[%u] = %;', array__([place, said__1(num__1(which_.index)), of]))
    return filled__1(b'%.% = %;', array__([place, fieldIn__1(w, t, which_.name), of]))


class VNew__1(Thing__):
    __slots__ = ('which',)
    things__ = {'which': 0}

    def __init__(self, which=None):
        self.which = Vec__62() if which is None else which

    def copy__(self):
        return VNew__1(self.which.copy__())

    def set__(self, x):
        self.which.set__(x.which)


# cpp.sk:807
def before__2(w, v):
    all_ = Vec__4()
    for i in range(size__45(v.of)):
        of = cpp__1(w, at__68(v.of, i).v)
        pushBack__3(all_, filled__1(b'auto a%__ = %;', array__([said__1(num__1(i)), of])))
    return joined__1(all__6(all_), b' ')


class VConstruct__1(Thing__):
    __slots__ = ('of',)
    things__ = {}

    def __init__(self, of=None):
        self.of = of

    def copy__(self):
        return VConstruct__1(self.of)

    def set__(self, x):
        self.of = x.of


# cpp.sk:1143
def constructs__1(w, of, v, args):
    call_ = filled__1(b'%(%)', array__([function__3(w, of), listed__1(args)]))
    if flies__1(w, all__57(v.of)):
        return flown__1(w, call_, (boolean__1() if v.throws_ else nothing__1()))
    return call_


class VNewConstruct__1(Thing__):
    __slots__ = ('of',)
    things__ = {}

    def __init__(self, of=None):
        self.of = of

    def copy__(self):
        return VNewConstruct__1(self.of)

    def set__(self, x):
        self.of = x.of


# cpp.sk:927
def flies__1(w, values):
    for v in each__33(values):
        if (reaches__1(w.p, v.t) and (not (asVFunction__1(v.is_) is not None))):
            return True
    return False


# cpp.sk:935
def flown__1(w, call_, t):
    if (t.kind == 18):
        return call_
    form = [b'({ const u32 was__ = thrown__; %; if (thrown__ != was__) ', b'[[unlikely]] % })']
    if (t is not nothing__1()):
        put__(form, [b'({ const u32 was__ = thrown__; auto got__ = %; if (thrown__ != ', b'was__) [[unlikely]] % got__; })'], 0)
    return filled__2(all__81(array__(form)), array__([call_, flight__1(w, text__1(b'was__'))]))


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


class VThrough__1(Thing__):
    __slots__ = ('name',)
    things__ = {}

    def __init__(self, name=None):
        self.name = name

    def copy__(self):
        return VThrough__1(self.name)

    def set__(self, x):
        self.name = x.name


# core.sk:87
def rest__7(s, off):
    return part__(s, off, (n__ if 0 <= (n__ := s.n - off) else over__()))


class VBlock__1(Thing__):
    __slots__ = ('of',)
    things__ = {}

    def __init__(self, of=None):
        self.of = of

    def copy__(self):
        return VBlock__1(self.of)

    def set__(self, x):
        self.of = x.of


class DoBlock__1(Thing__):
    __slots__ = ('name', 'label', 'body',)
    things__ = {'body': 0}

    def __init__(self, name=None, label=None, body=None):
        self.name = name
        self.label = label
        self.body = Vec__45() if body is None else body

    def copy__(self):
        return DoBlock__1(self.name, self.label, self.body.copy__())

    def set__(self, x):
        self.name = x.name
        self.label = x.label
        self.body.set__(x.body)


class Label__1(Thing__):
    __slots__ = ('used', 'giving', 'gives', 'want', 'depth', 'called', 'into', 't', 'home',)
    things__ = {'gives': 0}

    def __init__(self, used=False, giving=False, gives=None, want=None, depth=0, called=None, into=None, t=None, home=None):
        self.used = used
        self.giving = giving
        self.gives = Vec__63() if gives is None else gives
        self.want = want
        self.depth = depth
        self.called = called
        self.into = into
        self.t = t
        self.home = home

    def copy__(self):
        return Label__1(self.used, self.giving, self.gives.copy__(), self.want, self.depth, self.called, self.into, self.t, self.home)

    def set__(self, x):
        self.used = x.used
        self.giving = x.giving
        self.gives.set__(x.gives)
        self.want = x.want
        self.depth = x.depth
        self.called = x.called
        self.into = x.into
        self.t = x.t
        self.home = x.home


# cpp.sk:1672
def does__20(w, s):
    if (label := s.label) is not None:
        label.called = named__7(w, s.name)
        label.home = w.frame
    say__11(w, b'{')
    steps__2(w, all__56(s.body))
    say__11(w, b'}')
    if (label := s.label) is not None:
        if (name := label.called) is not None:
            say__10(w, b'%:;', name)


class VGot__1(Thing__):
    __slots__ = ('text',)
    things__ = {}

    def __init__(self, text=None):
        self.text = text

    def copy__(self):
        return VGot__1(self.text)

    def set__(self, x):
        self.text = x.text


# cpp.sk:1490
def does__21(w, s):
    if (x := s.named) is not None:
        got = named__6(w, b'got')
        say__9(w, b'if (auto % = %; %) {', array__([got, cpp__1(w, s.test), got]))
        w.deep = (n__ if (n__ := w.deep + 1) <= 4294967295 else over__())
        keep__1(w, x, valueOf__2(s.test.t, got))
        w.deep = (n__ if 0 <= (n__ := w.deep - 1) else over__())
    else:
        say__10(w, b'if (%) {', cpp__1(w, s.test))
    steps__2(w, all__56(s.then))
    if (size__59(s.other) != 0):
        say__11(w, b'} else {')
        steps__2(w, all__56(s.other))
    say__11(w, b'}')


# cpp.sk:1509
def does__22(w, s):
    while True:
        if is__2(s.named.name, b'_'):
            gives__396 = named__6(w, b'i')
            break
        else:
            gives__396 = own__1(w, s.named.name)
            break
        break
    name = gives__396
    end = named__6(w, b'end')
    say__9(w, b'for (% % = %, % = %; % < %; ++%) {', array__([typed__1(w, s.named.t), name, cpp__1(w, s.low), end, cpp__1(w, s.high), name, end, name]))
    steps__2(w, all__56(s.body))
    say__11(w, b'}')


# cpp.sk:1535
def does__23(w, s):
    of = s.of
    out = named__6(w, b'out')
    body_ = named__6(w, b'body')
    item = named__6(w, b'item')
    given_ = iterated__1(of.t)
    t = typed__1(w, orElse__5(given_, of.t))
    args = Texts__1()
    from_ = text__1(b'')
    if (given_ is not None):
        from_ = cpp__1(w, of)
    else:
        args = all__58(w, all__57(of.of))
    say__11(w, b'{')
    w.deep = (n__ if (n__ := w.deep + 1) <= 4294967295 else over__())
    first = size__3(w.lines)
    loop_ = cppFrame__1(1, nothing__1(), False)
    loop_.out = out
    head_ = filled__1(b'auto % = [&](% %) -> bool {', array__([body_, t, item]))
    t__400 = w
    t__401 = loop_
    t__402 = head_
    def make__397():
        w.deep = (n__ if (n__ := w.deep + 1) <= 4294967295 else over__())
        for i in range(size__39(s.named)):
            while True:
                if (size__39(s.named) == 1):
                    gives__399 = item
                    break
                else:
                    gives__399 = filled__1(b'%._%', array__([item, said__1(num__1(i))]))
                    break
                break
            one = gives__399
            keep__1(w, at__47(s.named, i).v, one)
        w.deep = (n__ if 0 <= (n__ := w.deep - 1) else over__())
        steps__2(w, all__56(s.body))
        say__11(w, b'    return false;')
    inner__19(t__400, t__401, t__402, make__397)
    if (loop_.left or (size__60(loop_.breaks) != 0)):
        say__10(w, b'u32 % = 0;', out)
        got__403 = pop__5(w.lines)
        if got__403 is None:
            fatal__1(b'shiton: a line that is not there')
        line = got__403
        insert__2(w.lines, first, line)
    was = named__6(w, b'was')
    got = named__6(w, b'got')
    flies_ = ((given_ is not None) or flies__1(w, all__57(of.of)))
    body_ = filled__1(b'Fn<bool, %>::of(%)', array__([t, body_]))
    pushBack__3(args.of, body_)
    if (not (given_ is not None)):
        got__404 = asVCall__1(of.is_)
        if got__404 is None:
            fatal__1(b'shiton: a for of what gives nothing')
        x = got__404
        from_ = function__3(w, x.of)
    call_ = filled__1(b'%(%)', array__([from_, listed__1(all__6(args.of))]))
    if flies_:
        say__10(w, b'const u32 % = thrown__;', was)
    if of.throws_:
        say__9(w, b'auto % = %;', array__([got, call_]))
    else:
        say__10(w, b'%;', call_)
    if loop_.left:
        say__9(w, b'if (% == 1) %', array__([out, over__2(w)]))
    for i in range(size__60(loop_.breaks)):
        number = said__1(num__1((n__ if (n__ := i + 2) <= 4294967295 else over__())))
        say__9(w, b'if (% == %) %', array__([out, number, off__1(w, at__86(loop_.breaks, i).v)]))
    if flies_:
        say__9(w, b'if (thrown__ != %) [[unlikely]] %', array__([was, flight__1(w, was)]))
    if of.throws_:
        failed = filled__1(b'%.failed', array__([got]))
        say__9(w, b'if (%) [[unlikely]] %', array__([failed, raised__1(w, failed)]))
    w.deep = (n__ if 0 <= (n__ := w.deep - 1) else over__())
    say__11(w, b'}')


# cpp.sk:1659
def does__24(w, s):
    test = text__1(b'')
    if (v := s.test) is not None:
        test = cpp__1(w, v)
    last = is__2(s.word, b'do')
    say__10(w, (b'do {' if last else b'for (; %;) {'), test)
    steps__2(w, all__56(s.body))
    say__10(w, (b'} while (%);' if last else b'}'), test)


# cpp.sk:1650
def does__25(w, s):
    say__11(w, b'{')
    steps__2(w, all__56(s.body))
    say__11(w, b'}')
    w.deep = (n__ if 0 <= (n__ := w.deep - 1) else over__())
    steps__2(w, all__56(s.steps))
    w.deep = (n__ if (n__ := w.deep + 1) <= 4294967295 else over__())


# cpp.sk:1685
def does__26(w, s):
    label = s.label
    if (v := s.value) is not None:
        if (into := label.into) is not None:
            if (t := label.t) is not None:
                if isNumber__1(v):
                    gives__1(w, into, numbered__1(v, t))
                else:
                    gives__1(w, into, v)
    say__12(w, off__1(w, label))


# cpp.sk:1645
def does__27(w, s):
    put_ = base__1(w.frame).put
    say__9(w, b'if (%(%)) %', array__([put_, cpp__1(w, s.value), done__1(w)]))


# cpp.sk:1697
def does__28(w, s):
    got__405 = s.value
    if got__405 is None:
        say__12(w, done__1(w))
        return
    v = got__405
    of = cpp__1(w, v)
    base_ = base__1(w.frame)
    if base_.throws_:
        of = filled__1(b'%(%)', array__([resultOf__1(w, base_.result, True), of]))
    say__12(w, leaving__1(w, of))


# cpp.sk:1711
def does__29(w, s):
    v = s.value
    base_ = base__1(w.frame)
    if (v.throws_ == base_.throws_):
        say__10(w, b'return %;', cpp__1(w, v))
    elif (v.t is nothing__1()):
        say__10(w, b'%;', cpp__1(w, v))
        say__11(w, b'return Ok{};')
    else:
        t = resultOf__1(w, base_.result, True)
        say__9(w, b'return %(%);', array__([t, cpp__1(w, v)]))


# cpp.sk:1725
def does__30(w, s):
    of = cpp__1(w, s.value)
    if base__1(w.frame).throws_:
        say__12(w, leaving__1(w, filled__1(b'Fail{%}', array__([of]))))
    else:
        say__12(w, raised__1(w, of))


# cpp.sk:1426
def does__31(w, s):
    value = None
    if (v := s.value) is not None:
        value = cpp__1(w, v)
    local__3(w, s.named, value)


# cpp.sk:1435
def does__32(w, s):
    got = named__6(w, b'got')
    say__9(w, b'auto % = %;', array__([got, cpp__1(w, s.value)]))
    for i in range(size__39(s.named)):
        keep__1(w, at__47(s.named, i).v, filled__1(b'%._%', array__([got, said__1(num__1(i))])))


# cpp.sk:1443
def does__33(w, s):
    if (x := asVBits__1(s.to.is_)) is not None:
        of = at__68(s.to.of, 0).v
        say__9(w, b'sk::setBits%(&%, %);', array__([bitsIn__1(w, of.t, x.name), cpp__1(w, of), cpp__1(w, s.value)]))
        return
    gives__1(w, cpp__1(w, s.to), s.value)


# cpp.sk:1465
def does__34(w, s):
    v = s.value
    got__406 = checkedAs__1(s.op, v)
    if got__406 is None:
        say__9(w, b'% %= %;', array__([cpp__1(w, s.to), s.op, cpp__1(w, v)]))
        return
    name = got__406
    if isIdle__1(v):
        say__9(w, b'sk::%To(%, %);', array__([text__1(name), cpp__1(w, s.to), cpp__1(w, v)]))
        return
    by = named__6(w, b'by')
    say__11(w, b'{')
    say__9(w, b'    % % = %;', array__([typed__1(w, v.t), by, cpp__1(w, v)]))
    say__9(w, b'    sk::%To(%, %);', array__([text__1(name), cpp__1(w, s.to), by]))
    say__11(w, b'}')


# cpp.sk:1484
def does__35(w, s):
    t = s.value.t
    owner = (((t is not nothing__1()) and (t.kind != 18)) and isOwner__1(w.p, t))
    say__10(w, (b'sk::end(%);' if owner else b'(void)%;'), cpp__1(w, s.value))


# cpp.sk:1735
def does__36(w, s):
    v = s.value
    got = named__6(w, b'got')
    got__407 = asVGot__1(s.got.is_)
    if got__407 is None:
        fatal__1(b'shiton: an else of nothing')
    told = got__407
    say__9(w, b'auto % = %;', array__([got, cpp__1(w, v)]))
    form = (b'if (%.failed) [[unlikely]] {' if v.throws_ else b'if (!%) [[unlikely]] {')
    say__10(w, form, got)
    if (x := s.error) is not None:
        say__9(w, b'    const i32 % = %.failed;', array__([own__1(w, x.name), got]))
    steps__2(w, all__56(s.body))
    say__11(w, b'}')
    while True:
        if v.throws_:
            gives__408 = filled__1(b'%.ok', array__([got]))
            break
        else:
            gives__408 = valueOf__2(v.t, got)
            break
        break
    of = gives__408
    told.text = of
    if (then := copy__5(s.then)) is not None:
        does__2(w, then)
    elif ((v.t is not nothing__1()) and isOwner__1(w.p, v.t)):
        say__10(w, b'sk::end(%);', of)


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


# map.sk:73
def which__16(m, key):
    if (not (size__26(m.slots) != 0)):
        return None
    h = hash__5(key)
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__48(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__48(m.slots, at).v - 1) else over__())
        e = at__87(m.entries, i)
        if ((e.hash_ == h) and same__6(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


# map.sk:110
def find__14(m, key):
    got__409 = which__16(m, key)
    if got__409 is None:
        return None
    i = got__409
    return Field__(at__88(m.entries, i), 'value')


class Keyed__14(Thing__):
    __slots__ = ('key', 'value', 'hash_',)
    things__ = {}

    def __init__(self, key=0, value=False, hash_=0):
        self.key = key
        self.value = value
        self.hash_ = hash_

    def copy__(self):
        return Keyed__14(self.key, self.value, self.hash_)

    def set__(self, x):
        self.key = x.key
        self.value = x.value
        self.hash_ = x.hash_


# map.sk:40
def hash__5(n):
    h = (((n ^ (n >> 16)) * 2654435761) & 4294967295)
    return (h ^ (h >> 15))


# map.sk:139
def add__18(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__61(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__26(m.slots) * 3) <= 4294967295 else over__())):
        grow__50(m)
    slot__13(m, e.hash_, size__61(m.entries))
    pushBack__45(m.entries, e.copy__())


# names.sk:464
def nowhere__1(name):
    return Token__1(kind=1, text=name, path=text__1(b'<none>'), line=1, column=1)


# memory.sk:113
def at__70(v, i):
    return (s__410 := all__82(v)).a[s__410.o + (n__ if (n__ := i) < s__410.n else outside__(n__, s__410.n))]


# names.sk:308
def json__1(e):
    if (of := e.read) is not None:
        return of
    s = said__3(e)
    of = json__2(text__2((rest__2(s, 1) if (s.n > 1) else bytesOf__(b'0'))))
    e.read = of
    return of


# names.sk:141
def must__1(j, key):
    got__411 = get__17(j, key)
    if got__411 is None:
        fatal__1(key)
    of = got__411
    return of


class Json__1(Thing__):
    __slots__ = ('kind', 'text', 'keys', 'of',)
    things__ = {'keys': 0, 'of': 0}

    def __init__(self, kind=0, text=None, keys=None, of=None):
        self.kind = kind
        self.text = text
        self.keys = Vec__4() if keys is None else keys
        self.of = Vec__64() if of is None else of

    def copy__(self):
        return Json__1(self.kind, self.text, self.keys.copy__(), self.of.copy__())

    def set__(self, x):
        self.kind = x.kind
        self.text = x.text
        self.keys.set__(x.keys)
        self.of.set__(x.of)


# memory.sk:117
def each__30(v):
    for i in range(size__52(v)):
        yield at__71(v, i).v


# memory.sk:113
def at__71(v, i):
    return item__(all__83(v), i)


# names.sk:413
def room__1(n, j):
    if (j.kind == 2):
        t = typeOfC__1(j)
        while True:
            if (t.kind == 0):
                gives__412 = (t.count // 8)
                break
            elif is__2(t.name, b'f32'):
                gives__412 = 4
                break
            elif is__2(t.name, b'f64'):
                gives__412 = 8
                break
            else:
                gives__412 = 1
                break
            break
        size = gives__412
        return Room__1(size, size)
    if is__2(at__71(j.of, 0).v.text, b'struct'):
        got__413 = get__18(at__70(n.of, 5), at__71(j.of, 1).v.text)
        if got__413 is None:
            return None
        e = got__413
        of = json__1(e)
        return Room__1(count__1(must__1(of, b'size')), count__1(must__1(of, b'align')))
    if is__2(at__71(j.of, 0).v.text, b'[]'):
        got__414 = room__1(n, at__71(j.of, 2).v)
        if got__414 is None:
            return None
        of = got__414
        return Room__1((n__ if (n__ := of.size * countOf__1(at__71(j.of, 1).v)) <= 4294967295 else over__()), of.align)
    return Room__1(4, 4)


# names.sk:151
def count__1(j):
    got__415 = number__1(all__2(j.text))
    if got__415 is None:
        fatal__1(b'shiton: a size that is no number')
    n = got__415
    return n


# memory.sk:52
def size__52(v):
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


# memory.sk:114
def at__72(v, i):
    return (s__416 := all__84(v)).a[s__416.o + (n__ if (n__ := i) < s__416.n else outside__(n__, s__416.n))]


# memory.sk:52
def size__53(v):
    return v.count


# map.sk:118
def grow__32(m):
    count = max__1((n__ if (n__ := size__26(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__2(m.slots, count)
    for i in range(size__53(m.entries)):
        slot__9(m, at__72(m.entries, i).hash_, i)


# map.sk:128
def slot__9(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__9(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__9(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())


# memory.sk:86
def pushBack__34(v, item):
    grow__51(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__417 = item.copy__()
    (s__418 := array__(v.items.a)).a[s__418.o + (n__ if (n__ := v.count) < s__418.n else outside__(n__, s__418.n))].set__(t__417)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# memory.sk:53
def all__59(v):
    return part__(array__(v.items.a), 0, v.count)


# map.sk:73
def which__17(m, key):
    if (not (size__26(m.slots) != 0)):
        return None
    h = hash__4(key)
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__48(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__48(m.slots, at).v - 1) else over__())
        e = at__73(m.entries, i)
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


# memory.sk:113
def at__73(v, i):
    return (s__419 := all__85(v)).a[s__419.o + (n__ if (n__ := i) < s__419.n else outside__(n__, s__419.n))]


# go.sk:220
def isNil__1(t):
    return ((t.kind == 7) and (to__1(t).kind == 6))


# go.sk:201
def structAs__1(g, t):
    if is__2(t.name, b'Any'):
        return text__1(b'any')
    if is__2(t.name, b'Array'):
        return filled__1(b'[]%', array__([goType__1(g, to__1(t))]))
    if (layout__1(g.p, t) is not None):
        got__420 = g.at
        if got__420 is None:
            fatal__1(b"shiton: a struct of C's, nowhere")
        at = got__420
        raise Error__(no__1(at, b"%, a struct of C's", said__5(t)))
    name = once__2(g, t.name)
    pushBack__12(g.todo, Todo__1(name, t, None, None))
    put__18(g.types, t, name)
    return name


# map.sk:110
def find__15(m, key):
    got__421 = which__17(m, key)
    if got__421 is None:
        return None
    i = got__421
    return Field__(at__89(m.entries, i), 'value')


# map.sk:139
def add__19(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__62(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__26(m.slots) * 3) <= 4294967295 else over__())):
        grow__52(m)
    slot__14(m, e.hash_, size__62(m.entries))
    pushBack__46(m.entries, e.copy__())


# typed.sk:1350
def does__37(g, s):
    if (x := asDoIf__1(s)) is not None:
        does__38(g, x)
        return
    if (x := asDoFor__1(s)) is not None:
        does__39(g, x)
        return
    if (x := asDoEach__1(s)) is not None:
        does__40(g, x)
        return
    if (x := asDoLoop__1(s)) is not None:
        does__41(g, x)
        return
    if (x := asDoStep__1(s)) is not None:
        does__42(g, x)
        return
    if (x := asDoBlock__1(s)) is not None:
        does__43(g, x)
        return
    if (x := asDoBreak__1(s)) is not None:
        does__44(g, x)
        return
    if (x := asDoYield__1(s)) is not None:
        does__45(g, x)
        return
    if (x := asDoReturn__1(s)) is not None:
        does__46(g, x)
        return
    if (x := asDoTail__1(s)) is not None:
        does__47(g, x)
        return
    if (x := asDoThrow__1(s)) is not None:
        does__48(g, x)
        return
    if (x := asDoLocal__1(s)) is not None:
        does__49(g, x)
        return
    if (x := asDoNames__1(s)) is not None:
        does__50(g, x)
        return
    if (x := asDoAssign__1(s)) is not None:
        does__51(g, x)
        return
    if (x := asDoChange__1(s)) is not None:
        does__52(g, x)
        return
    if (x := asDoSay__1(s)) is not None:
        does__53(g, x)
        return
    if (x := asDoOtherwise__1(s)) is not None:
        does__54(g, x)
        return
    fatal__1(b'sk: a Act of none')


# parse.sk:100
def sees__1(p, what):
    return says__1(now__1(p), what)


# parse.sk:92
def ahead__1(p, count):
    return at__31(p.tokens, min__1((n__ if (n__ := p.i + count) <= 4294967295 else over__()), (n__ if 0 <= (n__ := size__11(p.tokens) - 1) else over__()))).v


# memory.sk:86
def pushBack__35(v, item):
    grow__53(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__422 = item.copy__()
    (s__423 := array__(v.items.a)).a[s__423.o + (n__ if (n__ := v.count) < s__423.n else outside__(n__, s__423.n))].set__(t__422)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# parse.sk:148
def over__1(p):
    if (now__1(p).kind == 10):
        return True
    return ((p.inside > 0) and ((sees__1(p, b')') or sees__1(p, b']')) or sees__1(p, b',')))


# source.sk:70
def error__10(at, what, a, b):
    return error__8(at, filled__4(what, a, b, b))


# parse.sk:837
def fill__1(p, body, over, other):
    if takes__2(p, b':'):
        begins__2(p)
        while (not takes__3(p, 9)):
            pushBack__47(body.steps, statement__1(p, False))
        return
    if (over__1(p) or ((not over) and (not isHeader__1(now__1(p))))):
        raise Error__(error__10(now__1(p), b"':' is needed here, not %%", all__2(said__6(now__1(p))), bytesOf__((b'' if over__1(p) else b': what goes on from this begins with a word, as block _ is'))))
    body.chains = True
    pushBack__47(body.steps, statement__1(p, (not (other and sees__1(p, b'if')))))


# memory.sk:86
def pushBack__36(v, item):
    grow__54(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__424 = item.copy__()
    (s__425 := array__(v.items.a)).a[s__425.o + (n__ if (n__ := v.count) < s__425.n else outside__(n__, s__425.n))].set__(t__424)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# tree.sk:986
def asItem__5(is_, at, first):
    return Item__1(is_, at, first)


# parse.sk:354
def expression__2(p, least, gives):
    at = now__1(p)
    while True:
        if takes__2(p, b'not'):
            gives__426 = asExpr__3(Unary__1(op=at.text, of=expression__2(p, 3, gives)), at)
            break
        else:
            gives__426 = unary__1(p, gives)
            break
        break
    left = gives__426
    while True:
        if (gives and ended__2(p)):
            return left.copy__()
        op = now__1(p)
        shifts = ((says__1(op, b'>') and says__1(ahead__1(p, 1), b'>')) and touch__1(op, ahead__1(p, 1)))
        binds = (8 if shifts else op.binds)
        if (binds < least):
            return left.copy__()
        p.i = (n__ if (n__ := p.i + (2 if shifts else 1)) <= 4294967295 else over__())
        word = (text__1(b'>>') if shifts else op.text)
        left.set__(asExpr__4(Binary__1(op=word, left=left.copy__(), right=expression__2(p, (n__ if (n__ := binds + 1) <= 4294967295 else over__()), gives)), op))
        if ((binds == 4) and (now__1(p).binds == 4)):
            raise Error__(error__2(now__1(p), b'a comparison of a comparison: say which with and'))


# memory.sk:58
def grow__33(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Member__1(), Member__1.copy__)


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


# memory.sk:86
def pushBack__37(v, item):
    grow__55(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__427 = item.copy__()
    (s__428 := array__(v.items.a)).a[s__428.o + (n__ if (n__ := v.count) < s__428.n else outside__(n__, s__428.n))].set__(t__427)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# memory.sk:52
def size__54(v):
    return v.count


# memory.sk:114
def at__74(v, i):
    return (s__429 := all__86(v)).a[s__429.o + (n__ if (n__ := i) < s__429.n else outside__(n__, s__429.n))]


class TupleOf__1(Thing__):
    __slots__ = ('items',)
    things__ = {'items': 0}

    def __init__(self, items=None):
        self.items = Vec__44() if items is None else items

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


# parse.sk:221
def ofC__1(p):
    if (not says__1(ahead__1(p, 1), b'.')):
        name__1(p)
    p.i = (n__ if (n__ := p.i + 2) <= 4294967295 else over__())
    return filled__3(b'c.%', all__2(member__1(p).text))


# parse.sk:212
def member__1(p):
    if (now__1(p).kind != 1):
        return name__1(p)
    p.i = (n__ if (n__ := p.i + 1) <= 4294967295 else over__())
    return at__8(p.tokens, (n__ if 0 <= (n__ := p.i - 1) else over__())).v


# source.sk:81
def filled__5(what, a, b):
    return filled__4(what, a, b, b)


# tree.sk:90
def asShape__7(is_, at):
    return Shape__1(is_, at)


# parse.sk:288
def shapes__1(p):
    all_ = Vec__44()
    pushBack__37(all_, shape__1(p))
    while takes__2(p, b','):
        pushBack__37(all_, shape__1(p))
    need__1(p, b'>')
    return taken__(all_, Vec__44(), 0)


# parse.sk:614
def made__1(p):
    at = need__1(p, b'fn')
    head = head__2(p, True, False)
    others = p.others
    p.others = size__63(p.blocks)
    body = under__1(p, True, False)
    p.others = others
    return asExpr__5(Lambda__1(head=head, body=body), at)


# parse.sk:676
def fields__1(p):
    if ((ahead__1(p, 1).kind != 10) or (ahead__1(p, 2).kind != 8)):
        return True
    i = 3
    deep = 0
    if says__1(ahead__1(p, i), b'['):
        out__432 = False
        while True:
            while (ahead__1(p, i).kind != 10):
                t__430 = (1 if says__1(ahead__1(p, i), b'[') else 0)
                deep = (n__ if -2147483648 <= (n__ := deep + t__430) <= 2147483647 else over__())
                t__431 = (1 if says__1(ahead__1(p, i), b']') else 0)
                deep = (n__ if -2147483648 <= (n__ := deep - t__431) <= 2147483647 else over__())
                if (deep == 0):
                    out__432 = True
                    break
                i = (n__ if (n__ := i + 1) <= 4294967295 else over__())
            if out__432:
                break
            break
    return says__1(ahead__1(p, (n__ if (n__ := i + 1) <= 4294967295 else over__())), b'=')


# parse.sk:300
def tried__1(p, rule):
    i = p.i
    inside = p.inside
    try:
        got__433 = rule()
    except Error__ as e__434:
        G__.wrong = None
        p.i = i
        p.inside = inside
        return False
    right = got__433
    if (not right):
        p.i = i
    return right


# parse.sk:795
def parts__2(p):
    parts = Parts__1()
    while (not takes__3(p, 9)):
        first = now__1(p)
        name = text__1(b'')
        index = None
        if takes__2(p, b'['):
            index = expression__1(p)
            need__1(p, b']')
        else:
            name = member__1(p).text
        need__1(p, b'=')
        pushBack__48(parts.of, Part__1(first, name, copy__1(index), value__4(p)))
        end__2(p)
    return parts


# tree.sk:334
def asExpr__1(is_, at):
    return Expr__1(is_, at)


# tree.sk:342
def asExpr__2(is_, at):
    return Expr__1(is_, at)


# parse.sk:696
def given__5(p, call):
    chains = (sees__1(p, b'fn') or sees__1(p, b'new'))
    if ((not chains) and (not sees__1(p, b':'))):
        return call.copy__()
    made = call.copy__()
    types = Vec__44()
    while True:
        if (name := asName__1(call)) is not None:
            args = Args__1()
            made.set__(asExpr__6(Call__1(on=None, name=name.name, types=taken__(types, Vec__44(), 0), args=args), call.at))
            gives__435 = args
            break
        elif (field := asField__1(call)) is not None:
            args = Args__1()
            on = field.of.copy__()
            made.set__(asExpr__6(Call__1(on=on.copy__(), name=field.name, types=taken__(types, Vec__44(), 0), args=args), call.at))
            gives__435 = args
            break
        elif (other := asCall__1(call)) is not None:
            gives__435 = other.args
            break
        elif (heap := asNew__1(call)) is not None:
            while True:
                if (some := heap.args) is not None:
                    gives__436 = some
                    break
                else:
                    gives__436 = Args__1()
                    break
                break
            args = gives__436
            heap.args = args
            gives__435 = args
            break
        else:
            return call.copy__()
        break
    args = gives__435
    was = size__41(args.of)
    if chains:
        pushBack__49(args.of, value__4(p))
    else:
        need__1(p, b':')
        begins__2(p)
        while (not takes__3(p, 9)):
            pushBack__49(args.of, value__4(p))
            end__2(p)
    args.under = (n__ if 0 <= (n__ := size__41(args.of) - was) else over__())
    args.chains = chains
    return made.copy__()


# parse.sk:173
def ended__2(p):
    kind = at__31(p.tokens, (n__ if 0 <= (n__ := p.i - 1) else over__())).v.kind
    return ((kind == 10) or (kind == 9))


# memory.sk:86
def pushBack__38(v, item):
    grow__56(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__437 := array__(v.items.a)).a[s__437.o + (n__ if (n__ := v.count) < s__437.n else outside__(n__, s__437.n))] = item
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# tree.sk:702
def asReturn__1(u):
    return as__(u.is_, Return__1)


# tree.sk:710
def asTail__1(u):
    return as__(u.is_, Tail__1)


# tree.sk:686
def asBreak__1(u):
    return as__(u.is_, Break__1)


# tree.sk:718
def asThrow__1(u):
    return as__(u.is_, Throw__1)


# style.sk:634
def bodyOf__2(s):
    if (if_ := asIf__1(s)) is not None:
        return if_.body
    if (for_ := asFor__1(s)) is not None:
        return for_.body
    if (loop_ := asLoop__1(s)) is not None:
        return loop_.body
    if (stepping := asStepping__1(s)) is not None:
        return stepping.body
    if (block_ := asBlock__1(s)) is not None:
        return block_.body
    return None


# style.sk:408
def header__1(o, s):
    if (if_ := asIf__1(s)) is not None:
        add__5(o, b'if ')
        if (name := if_.name) is not None:
            add__4(o, name.text)
            add__5(o, b' = ')
        whole__1(o, if_.test)
    elif (for_ := asFor__1(s)) is not None:
        add__5(o, b'for ')
        names__1(o, for_.names)
        add__5(o, b' in ')
        whole__1(o, for_.of)
        if (high := copy__1(for_.high)) is not None:
            add__5(o, b'..')
            whole__1(o, high)
    elif (block_ := asBlock__1(s)) is not None:
        block___2(o, block_.name)
    elif (stepping := asStepping__1(s)) is not None:
        for i in range(size__29(stepping.steps)):
            add__5(o, (b'step ' if (i == 0) else b', '))
            stepped__1(o, at__90(stepping.steps, i))
    elif (loop_ := asLoop__1(s)) is not None:
        add__4(o, loop_.word)
        if (test := copy__1(loop_.test)) is not None:
            if (not is__2(loop_.word, b'do')):
                add__5(o, b' ')
                whole__1(o, test)


# style.sk:654
def isOpen__2(s):
    if (if_ := asIf__1(s)) is not None:
        return (if_.otherwise is not None)
    if (loop_ := asLoop__1(s)) is not None:
        return (loop_.close is not None)
    return False


# tree.sk:758
def asOtherwise__1(u):
    return as__(u.is_, Otherwise__1)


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


# tree.sk:770
def simple__1(o, s):
    if (x := asIf__1(s)) is not None:
        simple__2(o, x)
        return
    if (x := asFor__1(s)) is not None:
        simple__3(o, x)
        return
    if (x := asLoop__1(s)) is not None:
        simple__4(o, x)
        return
    if (x := asStepping__1(s)) is not None:
        simple__5(o, x)
        return
    if (x := asBlock__1(s)) is not None:
        simple__6(o, x)
        return
    if (x := asBreak__1(s)) is not None:
        simple__7(o, x)
        return
    if (x := asYield__1(s)) is not None:
        simple__8(o, x)
        return
    if (x := asReturn__1(s)) is not None:
        simple__9(o, x)
        return
    if (x := asTail__1(s)) is not None:
        simple__10(o, x)
        return
    if (x := asThrow__1(s)) is not None:
        simple__11(o, x)
        return
    if (x := asLocal__1(s)) is not None:
        simple__12(o, x)
        return
    if (x := asNames__1(s)) is not None:
        simple__13(o, x)
        return
    if (x := asAssign__1(s)) is not None:
        simple__14(o, x)
        return
    if (x := asSay__1(s)) is not None:
        simple__15(o, x)
        return
    if (x := asOtherwise__1(s)) is not None:
        simple__16(o, x)
        return
    if (x := asPut__1(s)) is not None:
        simple__17(o, x)
        return
    fatal__1(b'sk: a Step of none')


# style.sk:608
def valueOf__1(s):
    if (return_ := asReturn__1(s)) is not None:
        return copy__1(return_.value)
    if (break_ := asBreak__1(s)) is not None:
        return copy__1(break_.value)
    if (local := asLocal__1(s)) is not None:
        return copy__1(local.value)
    if (yield_ := asYield__1(s)) is not None:
        return yield_.value.copy__()
    if (names := asNames__1(s)) is not None:
        return names.value.copy__()
    if (assign := asAssign__1(s)) is not None:
        return assign.value.copy__()
    if (say := asSay__1(s)) is not None:
        return say.value.copy__()
    return None


# tree.sk:750
def asSay__1(u):
    return as__(u.is_, Say__1)


# memory.sk:150
def clear__3(v):
    resizeThings__(v.items, 0, lambda: Piece__1(), Piece__1.copy__)
    v.count = 0


# memory.sk:53
def all__60(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:52
def size__55(v):
    return v.count


class Piece__1(Thing__):
    __slots__ = ('kind', 'text',)
    things__ = {}

    def __init__(self, kind=0, text=None):
        self.kind = kind
        self.text = text

    def copy__(self):
        return Piece__1(self.kind, self.text)

    def set__(self, x):
        self.kind = x.kind
        self.text = x.text


# memory.sk:113
def at__75(v, i):
    return (s__438 := all__87(v)).a[s__438.o + (n__ if (n__ := i) < s__438.n else outside__(n__, s__438.n))]


# style.sk:1630
def titleOf__1(s):
    start = bytesOf__(b'// ---- ')
    count = s.n
    while ((count != 0) and (s.a[s.o + (n__ if (n__ := (n__ if 0 <= (n__ := count - 1) else over__())) < s.n else outside__(n__, s.n))] == 45)):
        count = (n__ if 0 <= (n__ := count - 1) else over__())
    if (((not begins__3(s, start)) or (count <= start.n)) or (s.n < (n__ if (n__ := count + 4) <= 4294967295 else over__()))):
        return None
    if (s.a[s.o + (n__ if (n__ := (n__ if 0 <= (n__ := count - 1) else over__())) < s.n else outside__(n__, s.n))] != 32):
        return None
    return part__(s, start.n, (n__ if 0 <= (n__ := (n__ if 0 <= (n__ := count - 1) else over__()) - start.n) else over__()))


# style.sk:1645
def prosed__1(out, prose, most):
    long = False
    for line in each__11(prose):
        long = (long or (width__1(all__2(line)) > most))
    if (not long):
        append__8(out, all__6(prose))
        clear__1(prose)
        return
    filling = Vec__1()
    append__2(filling, b'//')
    for line in each__11(prose):
        for word in split__1(rest__2(all__2(line), 3), 32):
            if (word.n != 0):
                used = width__1(all__1(filling))
                if (((n__ if (n__ := (n__ if (n__ := used + 1) <= 4294967295 else over__()) + width__1(word)) <= 4294967295 else over__()) > most) and (used > 2)):
                    pushBack__3(out, text__2(all__1(filling)))
                    clear__4(filling)
                    append__2(filling, b'//')
                append__2(filling, b' ')
                append__3(filling, word)
    pushBack__3(out, text__2(all__1(filling)))
    clear__1(prose)


# memory.sk:86
def pushBack__39(v, item):
    grow__34(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__439 = item.copy__()
    (s__440 := array__(v.items.a)).a[s__440.o + (n__ if (n__ := v.count) < s__440.n else outside__(n__, s__440.n))].set__(t__439)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# style.sk:487
def joined__2(o, all_, count):
    for i in range(count):
        add__5(o, (b'' if (i == 0) else b' '))
        append__12(o, all__43(at__49(all_, i).v.text))


# style.sk:1003
def blockOf__1(y, b, depth):
    column = at__40(b.steps, 0).first.column
    deep = False
    for i in range(size__29(b.steps)):
        s = at__40(b.steps, i).copy__()
        line = s.first.line
        lead__1(y, line, depth, column, (deep or isTall__1(s, depth)), (i == 0))
        all_ = Vec__27()
        links__2(all_, s, False)
        deep = linked__1(y, all_, depth, line)
    rest__6(y, lastLine__1(b), depth, column)


# style.sk:1066
def partsOf__1(y, p, depth):
    keys = Vec__4()
    room = 0
    for part in each__34(p.of):
        o = Vec__28()
        if (index := copy__1(part.index)) is not None:
            add__5(o, b'[')
            express__1(o, index)
            add__5(o, b']')
        else:
            add__4(o, part.name)
        pushBack__3(keys, flat__1(o))
        room = max__1(room, (n__ if (n__ := width__1(all__2(at__6(keys, (n__ if 0 <= (n__ := size__3(keys) - 1) else over__())).v)) + 1) <= 4294967295 else over__()))
    for i in range(size__64(p.of)):
        part = at__91(p.of, i).copy__()
        line = part.first.line
        lead__1(y, line, depth, part.first.column, False, (i == 0))
        all_ = Vec__27()
        links__1(all_, part.value, False)
        o = Vec__28()
        add__5(o, b'= ')
        begin__1(all_, 0, o)
        linked__2(y, all_, depth, line, at__6(keys, i).v, room, False)
    rest__6(y, lastLine__2(p), depth, at__91(p.of, (n__ if 0 <= (n__ := size__64(p.of) - 1) else over__())).first.column)


# style.sk:1097
def argsOf__1(y, a, depth):
    deep = False
    from_ = (n__ if 0 <= (n__ := size__41(a.of) - a.under) else over__())
    for i in range(from_, size__41(a.of)):
        e = at__50(a.of, i).copy__()
        t = first__1(e)
        lead__1(y, t.line, depth, t.column, deep, (i == from_))
        all_ = Vec__27()
        links__1(all_, e, False)
        deep = linked__1(y, all_, depth, t.line)
    rest__6(y, lastLine__3(a), depth, first__1(at__50(a.of, (n__ if 0 <= (n__ := size__41(a.of) - 1) else over__()))).column)


# style.sk:1190
def closed__1(y, s, depth):
    if (loop_ := asLoop__1(s)) is not None:
        got__441 = loop_.close
        if got__441 is None:
            return
        close = got__441
        got__442 = copy__1(loop_.test)
        if got__442 is None:
            return
        test = got__442
        above__1(y, close.line, (n__ if (n__ := depth + 4) <= 4294967295 else over__()), 0)
        r = row__1(depth)
        add__5(r.rest, b'while ')
        whole__1(r.rest, test)
        r.closes = True
        r.comment = beside__1(y, close.line)
        pushBack__15(y.rows, r)
    if (if_ := asIf__1(s)) is not None:
        got__443 = if_.other
        if got__443 is None:
            return
        other = got__443
        got__444 = if_.otherwise
        if got__444 is None:
            return
        body = got__444
        above__1(y, other.line, (n__ if (n__ := depth + 4) <= 4294967295 else over__()), 0)
        all_ = Vec__27()
        o = Vec__28()
        if (body.chains and (asIf__1(at__40(body.steps, 0)) is not None)):
            links__2(all_, at__40(body.steps, 0), False)
            add__5(o, b'else ')
            begin__1(all_, 0, o)
        else:
            add__5(o, b'else')
            goes__1(all_, o, body, False, None, False)
        linked__2(y, all_, depth, other.line, text__1(b''), 0, True)


# style.sk:42
def mark__1(o, kind):
    add__13(o, kind, text__1(b''))


# style.sk:45
def space__1(o):
    add__13(o, 1, text__1(b' '))


# style.sk:174
def shape__3(o, t):
    add__5(o, b'?')
    shape__2(o, t.of)


# style.sk:179
def shape__4(o, t):
    add__5(o, (b'*mut ' if t.changes else b'*'))
    shape__2(o, t.of)


# style.sk:184
def shape__5(o, t):
    add__5(o, (b'[]mut ' if t.changes else b'[]'))
    shape__2(o, t.of)


# style.sk:189
def shape__6(o, t):
    add__5(o, b'[')
    express__1(o, t.count)
    add__5(o, b']')
    shape__2(o, t.of)


# style.sk:196
def shape__7(o, t):
    t__447 = o
    t__448 = size__54(t.items)
    def make__445(i):
        shape__2(o, at__76(t.items, i))
    listed__2(t__447, b'(', t__448, b')', make__445)


# style.sk:200
def shape__8(o, t):
    add__5(o, b'fn')
    signed__2(o, t.head)


# style.sk:205
def shape__9(o, t):
    add__4(o, t.name)
    typesOf__1(o, t.args)


# style.sk:930
def above__1(y, line, depth, column):
    lines = Vec__4()
    for comment in waiting__1(y, line, column):
        if ((size__3(lines) != 0) and isEmpty__1(y, comment.token.line)):
            addLines__1(y.rows, lines, depth)
            pushBack__15(y.rows, None)
            clear__1(lines)
        pushBack__3(lines, saidBy__1(comment.token))
    addLines__1(y.rows, lines, depth)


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


# style.sk:366
def operand__1(o, e):
    if (not (asBinary__1(e) is not None)):
        express__1(o, e)
        return
    mark__1(o, 5)
    express__1(o, e)
    mark__1(o, 6)


# style.sk:235
def express__2(o, e):
    while True:
        if (left := asBinary__1(e.left)) is not None:
            gives__449 = (bindsOf__1(left.op) == bindsOf__1(e.op))
            break
        else:
            gives__449 = False
            break
        break
    alike = gives__449
    if alike:
        express__1(o, e.left)
    else:
        operand__1(o, e.left)
    space__1(o)
    add__4(o, e.op)
    add__5(o, b' ')
    operand__1(o, e.right)


# style.sk:259
def express__3(o, e):
    add__4(o, e.op)
    if is__2(e.op, b'not'):
        add__5(o, b' ')
        operand__1(o, e.of)
    else:
        express__1(o, e.of)


# style.sk:269
def express__4(o, e):
    t__453 = o
    def make__450(unread__452):
        express__1(o, e.of)
    listed__2(t__453, b'(', 1, b')', make__450)


# style.sk:273
def express__5(o, e):
    t__456 = o
    t__457 = size__41(e.items)
    def make__454(i):
        operand__1(o, at__50(e.items, i))
    listed__2(t__456, b'(', t__457, b')', make__454)


# style.sk:277
def express__6(o, e):
    t__460 = o
    t__461 = size__41(e.items)
    def make__458(i):
        operand__1(o, at__50(e.items, i))
    listed__2(t__460, b'[', t__461, b']', make__458)


# style.sk:281
def express__7(o, e):
    t__465 = o
    def make__462(unread__464):
        operand__1(o, e.item)
        for i in range(size__29(e.heads)):
            space__1(o)
            header__1(o, at__40(e.heads, i))
    listed__2(t__465, b'(', 1, b')', make__462)


# style.sk:290
def express__8(o, e):
    express__1(o, e.of)
    add__5(o, b'.')
    add__4(o, e.name)


# style.sk:296
def express__9(o, e):
    express__1(o, e.of)
    t__469 = o
    def make__466(unread__468):
        express__1(o, e.index)
    listed__2(t__469, b'[', 1, b']', make__466)


# style.sk:301
def express__10(o, e):
    called__2(o, e, size__41(e.args.of))


# style.sk:326
def express__11(o, e):
    all_ = Vec__27()
    o_ = Vec__28()
    add__5(o_, b'fn')
    signed__2(o_, e.head)
    goes__1(all_, o_, e.body, True, None, True)
    joined__2(o, all_, size__40(all_))


# style.sk:335
def express__12(o, e):
    add__5(o, b'sizeof(')
    add__4(o, typed__2(e.of))
    add__5(o, b')')


# style.sk:341
def express__13(o, e):
    add__5(o, b'new ')
    add__4(o, typed__2(e.of))
    if (args := e.args) is not None:
        given__4(o, all__61(args.of))


# style.sk:349
def express__14(unread__470, unread__471):
    fatal__1(b'sk: a value with its parts, in an expression')


# style.sk:353
def express__15(o, e):
    add__4(o, e.name)


# style.sk:354
def express__16(o, e):
    add__4(o, e.text)


# style.sk:355
def express__17(o, e):
    block___2(o, e.name)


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


# memory.sk:54
def all__61(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:113
def at__76(v, i):
    return (s__472 := all__88(v)).a[s__472.o + (n__ if (n__ := i) < s__472.n else outside__(n__, s__472.n))]


# memory.sk:53
def all__62(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:58
def grow__34(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Piece__1(), Piece__1.copy__)


# memory.sk:58
def grow__35(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Vec__4(), Vec__4.copy__)


# memory.sk:113
def at__77(v, i):
    return item__(all__44(v), i)


# memory.sk:54
def all__63(v):
    return part__(array__(v.items.a), 0, v.count)


# style.sk:107
def spaces__1(b, count):
    for unread__473 in range(count):
        pushBack__1(b, 32)


# style.sk:114
def laid__1(o, from_, before):
    lines = Vec__4()
    line = Vec__1()
    depth = from_
    spaces__1(line, depth)
    append__3(line, before)
    deep = 0
    flat = 0
    for i in range(size__55(o)):
        p = at__75(o, i).copy__()
        if ((p.kind == 0) or ((p.kind == 1) and (flat != 0))):
            append__3(line, all__2(p.text))
        elif ((p.kind == 2) and (not (flat != 0))):
            append__3(line, all__2(p.text))
        elif (p.kind == 3):
            depth = (n__ if (n__ := depth + 4) <= 4294967295 else over__())
        elif (p.kind == 4):
            depth = (n__ if 0 <= (n__ := depth - 4) else over__())
        elif (p.kind == 1):
            pushBack__3(lines, text__2(all__1(line)))
            clear__4(line)
            spaces__1(line, depth)
        elif (p.kind == 5):
            deep = (n__ if -2147483648 <= (n__ := deep + 1) <= 2147483647 else over__())
            used = width__1(all__1(line))
            if (((not (flat != 0)) and (used <= 80)) and fits__1(o, i, (n__ if 0 <= (n__ := 80 - used) else over__()))):
                flat = deep
        elif (p.kind == 6):
            flat = (0 if (flat == deep) else flat)
            deep = (n__ if -2147483648 <= (n__ := deep - 1) <= 2147483647 else over__())
    pushBack__3(lines, text__2(all__1(line)))
    return taken__(lines, Vec__4(), 0)


# map.sk:95
def get__14(m, key):
    got__474 = which__20(m, key)
    if got__474 is None:
        return None
    i = got__474
    return at__66(m.entries, i).value


# memory.sk:86
def pushBack__40(v, item):
    grow__57(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__475 = item.copy__()
    (s__476 := array__(v.items.a)).a[s__476.o + (n__ if (n__ := v.count) < s__476.n else outside__(n__, s__476.n))].set__(t__475)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# memory.sk:82
def cut__2(v, count):
    v.count = part__(all__19(v), 0, count).n


# source.sk:315
def quotedIn__1(s):
    i = 1
    while (i < s.n):
        if (s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))] == s.a[s.o + (n__ if (n__ := 0) < s.n else outside__(n__, s.n))]):
            return (n__ if (n__ := i + 1) <= 4294967295 else over__())
        i = (n__ if (n__ := i + (2 if (s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))] == 92) else 1)) <= 4294967295 else over__())
    return None


# memory.sk:58
def grow__36(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resize__(v.items, room, None)


# memory.sk:54
def all__64(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:58
def grow__37(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Keyed__8(), Keyed__8.copy__)


# memory.sk:53
def all__65(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:54
def all__66(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:58
def grow__38(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Keyed__9(), Keyed__9.copy__)


# check.sk:1985
def valued__2(k, e, at, unread__477):
    op = e.op
    if (is__2(op, b'and') or is__2(op, b'or')):
        a = truth__1(value__1(k, e.left))
        b = truth__1(value__1(k, e.right))
        return with__1(with__1(asValue__6(VLogic__1(op=op), boolean__1(), at), a), b)
    a = some__1(value__1(k, e.left))
    b = some__1(value__1(k, e.right))
    if (bindsOf__1(op) == 4):
        return comparison__1(k, op, a, b, at)
    if ((a.t is boolean__1()) and (b.t is boolean__1())):
        if ((is__2(op, b'&') or is__2(op, b'|')) or is__2(op, b'^')):
            return with__1(with__1(asValue__7(VBinary__1(op=op), boolean__1(), at), a), b)
    if (is__2(op, b'<<') or is__2(op, b'>>')):
        return shift__1(k, op, numeric__1(a, at), numeric__1(b, at), at)
    two = peers__1(k, a, b, at)
    if (x := copy__2(two.a.known)) is not None:
        if (y := copy__2(two.b.known)) is not None:
            return worked__1(at, two.a.t, folded__1(op, x.copy__(), y.copy__(), at, typeKnown__1(two.a.t)))
    if (is__2(op, b'/') or is__2(op, b'%')):
        if (y := copy__2(two.b.known)) is not None:
            if isZero__1(y.copy__()):
                raise Error__(error__2(at, b'a division by 0'))
        two.set__(peers__1(k, settled__1(k, two.a), settled__1(k, two.b), at))
    return with__1(with__1(asValue__7(VBinary__1(op=op), two.a.t, at), two.a), two.b)


# check.sk:1866
def valued__3(k, e, at, unread__478):
    if is__2(e.op, b'*'):
        return behind__2(some__1(value__1(k, e.of)), at)
    if is__2(e.op, b'&'):
        return address__1(some__1(value__1(k, e.of)), at)
    if is__2(e.op, b'not'):
        v = truth__1(value__1(k, e.of))
        made = with__1(asValue__8(VNot__1(), boolean__1(), at), v)
        if (n := copy__2(v.known)) is not None:
            made.known = num__3(isZero__1(n.copy__()))
        return made
    v = settled__1(k, numeric__1(value__1(k, e.of), at))
    if is__2(e.op, b'-'):
        if ((not isNumber__1(v)) and (not isSigned__1(v.t))):
            raise Error__(error__3(at, b'a % has no sign', said__5(v.t)))
        if (n := copy__2(v.known)) is not None:
            return worked__1(at, v.t, minus__1(n.copy__()))
        zero = constant__1(num__2(0), v.t, at)
        return with__1(with__1(asValue__7(VBinary__1(op=text__1(b'-')), v.t, at), zero), v)
    if (n := copy__2(v.known)) is not None:
        all_ = orElse__3(plus__1(signed__1(True, 1), minus__1(n.copy__())), num__2(0))
        if isNumber__1(v):
            return constant__1(all_.copy__(), v.t, at)
        return constant__1(wrapped__1(v.t, all_.copy__()), v.t, at)
    return with__1(asValue__9(VFlip__1(), v.t, at), v)


# check.sk:1040
def valued__4(k, e, unread__479, want):
    return value__3(k, e.of, want, 1)


# check.sk:1372
def valued__5(k, e, at, unread__480):
    types = Vec__2()
    items = Vec__42()
    for i in range(size__41(e.items)):
        v = concrete__1(k, taken__1(k, value__1(k, at__50(e.items, i))))
        pushBack__41(items, v)
        pushBack__2(types, v.t)
    made = asValue__10(VTuple__1(), compound__1(10, text__1(b''), all__7(types)), at)
    made.holds = heldBy__1(all__57(items))
    append__15(made.of, all__57(items))
    return made


# check.sk:1411
def valued__6(k, e, at, want):
    item = None
    if (t := want) is not None:
        if (t.kind == 9):
            item = to__1(t)
    made = asValue__11(VList__1(), basic__1(15), at)
    for i in range(size__41(e.items)):
        pushBack__41(made.of, value__2(k, at__50(e.items, i), item))
    made.holds = heldBy__1(all__57(made.of))
    return made


# check.sk:1432
def valued__7(k, e, at, unread__481):
    here_ = here__1(k, at)
    frame = frameOf__1(text__1(b'what a for gives'), nothing__1(), False)
    frame.here = here_
    pushBack__18(k.frames, frame)
    steps = Vec__45()
    body = Body__1()
    pushBack__47(body.steps, at__40(e.heads, 0).copy__())
    block___1(k, body, steps)
    pop__6(k.frames)
    got__482 = frame.puts
    if got__482 is None:
        fatal__1(b'shiton: a for that gives nothing')
    puts = got__482
    t = iterOf__1(puts.value.t)
    of = VClosure__1(steps=taken__(steps, Vec__45(), 0), puts=puts)
    return holding__1(asValue__12(of, t, at), holding__2(2, here_))


# check.sk:1717
def valued__8(k, e, at, unread__483):
    return fieldOf__1(k, value__1(k, e.of), e.name, at)


# check.sk:1800
def valued__9(k, e, at, unread__484):
    v = some__1(value__1(k, e.of))
    index = value__1(k, e.index)
    t = v.t
    if (t.kind == 9):
        i = given__1(k, index, int__1(6), e.index.at)
        if (n := copy__2(i.known)) is not None:
            if (n.size >= t.count):
                raise Error__(error__4(e.index.at, b'% of %', array__([said__1(n.copy__()), said__1(num__1(t.count))])))
        made = with__1(with__1(asValue__13(VIndex__1(), to__1(t), at), v), i)
        made.place = v.place
        made.changes = v.changes
        made.root = v.root
        made.holds = v.holds
        return made
    if (t.kind == 8):
        i = given__1(k, index, int__1(6), e.index.at)
        made = with__1(with__1(asValue__13(VIndex__1(), to__1(t), at), v), i)
        made.place = True
        made.changes = t.changes
        made.holds = v.holds
        return made
    to_ = behind__1(there__1(t))
    if (t.kind == 7):
        to_ = to__1(t)
    if ((to_.kind != 5) or (not has__5(k.p.functions, text__1(b'at')))):
        if (t.kind == 6):
            raise Error__(error__1(at, array__([b'a *T is to one T: an index is of an array, a slice or ', b'what has an at()'])))
        raise Error__(error__3(at, b'a % has no index', said__5(t)))
    if isNumeric__1(index.t):
        index = given__1(k, index, int__1(6), e.index.at)
    got = chosen__1(k, text__1(b'at'), at, array__([index]), v, array__([]))
    if (isYielding__1(got) or got.throws_):
        raise Error__(error__1(at, array__([b'an at() of an index gives a pointer: it yields nothing and ', b'throws nothing'])))
    return behind__2(got, at)


# calls.sk:283
def valued__10(k, e, at, unread__485):
    name = e.name
    p = k.p
    on = None
    if (of := copy__1(e.on)) is not None:
        v = some__1(value__1(k, of))
        on = v
        while True:
            if ((v.t.kind == 6) or (v.t.kind == 7)):
                gives__486 = to__1(v.t)
                break
            else:
                gives__486 = v.t
                break
            break
        t = gives__486
        if (t.kind == 5):
            if (get__10(fieldsOf__1(p, t), name) is not None):
                return through__1(k, fieldOf__1(k, v, name, at), e, at)
    elif begins__1(all__2(name), b'c.'):
        return callIn__1(k, e, at)
    else:
        if ((find__11(k, name) is not None) or has__9(p.globals_, name)):
            return through__1(k, nameOf__3(k, name, at), e, at)
        if isOfLanguage__1(name):
            return ofLanguage__1(k, e, at)
        if (t := get__15(G__.plain, name)) is not None:
            return casting__1(k, e, t, at)
        if (has__6(p.records, name) or has__8(p.aliases, name)):
            if (record := get__11(p.records, name)) is not None:
                if ((size__3(record.types) != 0) and (not (size__54(e.types) != 0))):
                    return madeOf__1(k, name, None, e.args, at, False)
            t = saidIn__1(k, e, at)
            if (t.kind != 5):
                raise Error__(error__3(at, b'no % is made so', said__5(t)))
            return madeOf__1(k, t.name, t, e.args, at, False)
    if (not has__5(p.functions, name)):
        raise Error__(error__3(at, b'no function is named %', name))
    types = Vec__2()
    for i in range(size__54(e.types)):
        pushBack__2(types, typeOf__3(p, at__76(e.types, i), k.letters))
    args = Vec__42()
    for i in range(size__41(e.args.of)):
        pushBack__41(args, some__1(value__1(k, at__92(e.args.of, i))))
    return chosen__1(k, name, at, all__57(args), on, all__7(types))


# check.sk:1456
def valued__11(unread__487, e, at, unread__488):
    return asValue__14(VUntyped__1(of=e), basic__1(17), at)


# check.sk:1083
def valued__12(k, e, at, unread__489):
    t = typeOf__3(k.p, e.of, k.letters)
    sound__2(k.p, t, at, True)
    if ((t is nothing__1()) or isOpaque__1(k.p, t)):
        raise Error__(error__3(at, b'nobody says how large a % is', said__5(t)))
    return asValue__15(VSize__1(of=t), int__1(6), at)


# calls.sk:28
def valued__13(k, e, at, unread__490):
    p = k.p
    t = typeOf__3(p, e.of, k.letters)
    if (t.kind != 5):
        raise Error__(error__3(at, b'new makes a struct, not a %', said__5(t)))
    if isShort__1(p, t):
        raise Error__(error__4(at, b'new makes no %, which would be kept: %', array__([said__5(t), why__1(p, t)])))
    if (p.gc and (not lives__1(p, t))):
        raise Error__(error__5(at, array__([b'new makes a struct by its name with a GC: which is a % here ', b'is known too late']), said__5(t)))
    if (p.gc and ends__2(p, t)):
        raise Error__(error__5(at, array__([b'new makes no %: a GC ends nothing it keeps, and a destroy is ', b'called for that']), said__5(t)))
    sound__2(p, t, at, True)
    fields = fieldsOf__1(p, t)
    for of in each__9(fields.types):
        sound__1(p, of, at)
    if (not has__2(p.heap, t)):
        put__14(p.heap, t, at)
    of = VNew__1()
    parts = Vec__42()
    if (args := e.args) is not None:
        made = madeOf__1(k, t.name, t, args, at, True)
        if (x := asVConstruct__1(made.is_)) is not None:
            got = asValue__16(VNewConstruct__1(of=x.of), pointer__1(t, True), at)
            append__15(got.of, all__57(made.of))
            got.throws_ = made.throws_
            return got
        append__15(parts, all__57(made.of))
        for name in each__11(fields.names):
            pushBack__50(of.which, Which__1(name, 0))
    else:
        while True:
            if (under := e.parts) is not None:
                gives__491 = under
                break
            else:
                gives__491 = Parts__1()
                break
            break
        said_ = gives__491
        partsOf__2(k, said_, t, at, of.which, parts)
    for v in each__24(parts):
        if isFunctional__1(p, v.t):
            lasts__1(k, v.holds, -1, v.at, text__1(b'kept in what new makes'), v.t)
    made = asValue__17(of, pointer__1(t, True), at)
    append__15(made.of, all__57(parts))
    return made


# calls.sk:8
def valued__14(k, e, at, unread__492):
    t = typeOf__3(k.p, e.of, k.letters)
    of = VWhole__1()
    parts = Vec__42()
    partsOf__2(k, e.parts, t, at, of.which, parts)
    for v in each__24(parts):
        ended__3(k, t, v, v.at)
    made = asValue__18(of, t, at)
    append__15(made.of, all__57(parts))
    made.holds = heldBy__1(all__57(parts))
    return made


# check.sk:1098
def valued__15(k, e, at, unread__493):
    return nameOf__3(k, e.name, at)


# check.sk:1049
def valued__16(unread__494, unread__495, at, unread__496):
    if (at.kind == 2):
        n = number__2(at)
        if (t := n.of) is not None:
            if (not holds__1(t, n.value.copy__())):
                raise Error__(error__4(at, b'% is no %', array__([said__1(n.value.copy__()), said__5(t)])))
            return constant__1(n.value.copy__(), t, at)
        return constant__1(n.value.copy__(), basic__1(13), at)
    if (at.kind == 4):
        s = literal__1(at)
        if (all__2(s).n != 1):
            raise Error__(error__2(at, b'a character is one byte'))
        return constant__1(num__4((s__497 := all__2(s)).a[s__497.o + (n__ if (n__ := 0) < s__497.n else outside__(n__, s__497.n))]), basic__1(13), at)
    if (at.kind == 3):
        return asValue__19(VText__1(bytes_=string__2(at)), basic__1(4), at)
    if is__2(at.text, b'null'):
        return asValue__4(VNull__1(), basic__1(14), at)
    return constant__1(num__3(is__2(at.text, b'true')), boolean__1(), at)


# steps.sk:281
def valued__17(k, e, unread__498, want):
    at = e.word
    if is__2(e.name, b'_'):
        raise Error__(error__1(at, array__([b'a block that gives a value is left by a break: it is of no ', b'name, or of one'])))
    label = Label__1(giving=True, want=want, depth=depth__2(k))
    body = Vec__45()
    leaves = labelled__1(k, e.name, e.body, at, label, body)
    if (not (size__65(label.gives) != 0)):
        raise Error__(error__2(at, b"no break gives this block's value"))
    if (not leaves):
        raise Error__(error__9(at, b'this block has a way with no value: each ends with a break, or %', b'leaves'))
    while True:
        if (of := want) is not None:
            gives__499 = of
            break
        else:
            gives__499 = agreed__1(k, at, label)
            break
        break
    t = gives__499
    held = None
    for x in each__35(label.gives):
        if (v := x.by.value) is not None:
            while True:
                if (t.kind == 13):
                    gives__500 = v
                    break
                else:
                    gives__500 = given__1(k, v, t, v.at)
                    break
                break
            got = gives__500
            x.by.value = got
            held = both__1(held, got.holds)
            if isHolding__1(k.p, t):
                what = text__1(b'given by this block')
                lasts__1(k, got.holds, (n__ if -2147483648 <= (n__ := label.depth) <= 2147483647 else over__()), x.at, what, t)
    name = (e.name if (all__2(e.name).n != 0) else text__1(b'block'))
    made = DoBlock__1(name=name, label=label, body=taken__(body, Vec__45(), 0))
    return holding__1(asValue__20(VBlock__1(of=made), t, at), held)


# check.sk:543
def callOf__1(v):
    if (call := asVCall__1(v.is_)) is not None:
        return call.of
    return None


# check.sk:558
def here__1(k, at):
    return variable__1(text__1(b'what is here'), nothing__1(), at, depth__2(k))


# types.sk:218
def iterOf__1(item):
    put = function__5(boolean__1(), array__([item]), False)
    return function__5(nothing__1(), array__([put]), False)


# program.sk:1347
def isHolding__1(p, t):
    return (isShort__1(p, t) or isFunctional__1(p, t))


# program.sk:155
def asValue__3(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# program.sk:41
def holding__2(how, of):
    all_ = Holds__1()
    pushBack__31(all_.of, Hold__1(how, of))
    return all_


# check.sk:611
def flies__2(k):
    i = size__66(k.frames)
    while (i != 0):
        i = (n__ if 0 <= (n__ := i - 1) else over__())
        frame = at__78(k.frames, i).v
        if frame.throws_:
            return True
        if (here_ := frame.here) is not None:
            here_.throws_ = True
    return False


# check.sk:590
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
    return text__1(b'')


# memory.sk:114
def at__78(v, i):
    return item__(all__89(v), i)


# memory.sk:86
def pushBack__41(v, item):
    grow__58(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__501 := array__(v.items.a)).a[s__501.o + (n__ if (n__ := v.count) < s__501.n else outside__(n__, s__501.n))] = item
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# memory.sk:54
def all__67(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:58
def grow__39(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Keyed__3(), Keyed__3.copy__)


# memory.sk:54
def all__68(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:58
def grow__40(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Keyed__5(), Keyed__5.copy__)


# memory.sk:54
def all__69(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:58
def grow__41(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Keyed__2(), Keyed__2.copy__)


# tree.sk:646
def asIf__1(u):
    return as__(u.is_, If__1)


# walk.sk:104
def inner__20(s, look):
    if (walk__2(s.test, look) or walk__1(s.body, look)):
        return True
    if (other := s.otherwise) is not None:
        return walk__1(other, look)
    return False


# tree.sk:654
def asFor__1(u):
    return as__(u.is_, For__1)


# walk.sk:114
def inner__21(s, look):
    return ((walk__2(s.of, look) or walk__5(copy__1(s.high), look)) or walk__1(s.body, look))


# tree.sk:662
def asLoop__1(u):
    return as__(u.is_, Loop__1)


# walk.sk:118
def inner__22(s, look):
    return (walk__5(copy__1(s.test), look) or walk__1(s.body, look))


# tree.sk:670
def asStepping__1(u):
    return as__(u.is_, Stepping__1)


# walk.sk:122
def inner__23(s, look):
    for i in range(size__29(s.steps)):
        if walk__3(at__40(s.steps, i), look):
            return True
    return walk__1(s.body, look)


# tree.sk:678
def asBlock__1(u):
    return as__(u.is_, Block__1)


# walk.sk:129
def inner__24(s, look):
    return walk__1(s.body, look)


# walk.sk:130
def inner__25(s, look):
    return walk__5(copy__1(s.value), look)


# walk.sk:131
def inner__26(s, look):
    return walk__2(s.value, look)


# walk.sk:132
def inner__27(s, look):
    return walk__5(copy__1(s.value), look)


# walk.sk:133
def inner__28(s, look):
    return walk__2(s.value, look)


# walk.sk:134
def inner__29(s, look):
    return walk__2(s.value, look)


# tree.sk:726
def asLocal__1(u):
    return as__(u.is_, Local__1)


# walk.sk:135
def inner__30(s, look):
    return walk__5(copy__1(s.value), look)


# tree.sk:734
def asNames__1(u):
    return as__(u.is_, Names__1)


# walk.sk:136
def inner__31(s, look):
    return walk__2(s.value, look)


# walk.sk:139
def inner__32(s, look):
    return (walk__2(s.to, look) or walk__2(s.value, look))


# walk.sk:143
def inner__33(s, look):
    return walk__2(s.value, look)


# walk.sk:146
def inner__34(s, look):
    return (walk__3(s.of, look) or walk__1(s.body, look))


# tree.sk:766
def asPut__1(u):
    return as__(u.is_, Put__1)


# walk.sk:150
def inner__35(s, look):
    return walk__2(s.value, look)


class Several__1(Thing__):
    __slots__ = ('items',)
    things__ = {'items': 0}

    def __init__(self, items=None):
        self.items = Vec__61() if items is None else items

    def copy__(self):
        return Several__1(self.items.copy__())

    def set__(self, x):
        self.items.set__(x.items)


# walk.sk:34
def walk__4(all_, look):
    for i in range(size__41(all_)):
        if walk__2(at__50(all_, i), look):
            return True
    return False


class Listed__1(Thing__):
    __slots__ = ('items',)
    things__ = {'items': 0}

    def __init__(self, items=None):
        self.items = Vec__61() if items is None else items

    def copy__(self):
        return Listed__1(self.items.copy__())

    def set__(self, x):
        self.items.set__(x.items)


class Gather__1(Thing__):
    __slots__ = ('item', 'heads',)
    things__ = {'item': 0, 'heads': 0}

    def __init__(self, item=None, heads=None):
        self.item = Expr__1() if item is None else item
        self.heads = Vec__59() if heads is None else heads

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
    for i in range(size__64(p.of)):
        if (walk__5(copy__1(at__91(p.of, i).index), look) or walk__2(at__91(p.of, i).value, look)):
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


# types.sk:170
def maybe__1(of):
    return one__1(7, of, False)


# types.sk:173
def array__1(of, count):
    t = Type__1(kind=9, name=text__1(b''), count=count)
    pushBack__2(t.of, of)
    return theOne__1(t)


# memory.sk:117
def each__31(v):
    for i in range(size__54(v)):
        yield at__76(v, i).copy__()


# types.sk:184
def compound__1(kind, name, of):
    t = Type__1(kind=kind, name=name)
    append__5(t.of, of)
    return theOne__1(t)


# names.sk:344
def typeNamed__1(n, name, at):
    got_ = find__18(n, name, 4, 7, at)
    got__502 = copy__6(got_)
    if got__502 is None:
        return typeOfC__1(none__1(n, name, at).of)
    got = got__502
    if (got.group == 4):
        return typeOfC__1(got.of)
    return structOfC__2(text__2(rest__2(all__2(name), 2)))


# program.sk:1141
def says__2(all_, name):
    for x in each__11(all_):
        if same__2(x, name):
            return True
    return False


# program.sk:1148
def isLetter__1(p, name):
    s = all__2(name)
    return (((((s.n == 1) and (s.a[s.o + (n__ if (n__ := 0) < s.n else outside__(n__, s.n))] >= 65)) and (s.a[s.o + (n__ if (n__ := 0) < s.n else outside__(n__, s.n))] <= 90)) and (not has__6(p.records, name))) and (not has__8(p.aliases, name)))


# map.sk:95
def get__15(m, key):
    got__503 = which__2(m, key)
    if got__503 is None:
        return None
    i = got__503
    return at__53(m.entries, i).value


# program.sk:1133
def areAll__1(at, name, count, given_):
    if (count != given_):
        raise Error__(error__4(at, b'% is of % types, not of %', array__([name, said__1(num__1(count)), said__1(num__1(given_))])))


# program.sk:1180
def aliased__2(p, of, args, at):
    all_ = Vec__16()
    for t in each__21(args):
        pushBack__19(all_, t)
    return aliased__1(p, of, all__4(all_), at)


# memory.sk:54
def all__70(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:58
def grow__42(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Keyed__4(), Keyed__4.copy__)


# check.sk:636
def taken__1(k, v):
    some__1(v)
    if (v.place and isOwner__1(k.p, v.t)):
        raise Error__(error__5(v.at, array__([b'a % is not copied: say where it is, &x, or take it from ', b'there, take(&x)']), said__5(v.t)))
    return v


# check.sk:652
def as___1(v, t):
    return holding__1(with__1(asValue__21(VAs__1(), t, v.at), v), v.holds)


# program.sk:178
def copied__1(v):
    made = Value__1(is_=v.is_.copy__(), t=v.t, at=v.at, known=copy__2(v.known), place=v.place, changes=v.changes, root=v.root, holds=v.holds, throws_=v.throws_)
    append__15(made.of, all__71(v.of))
    return made


# check.sk:995
def suits__1(v, t):
    if (t.kind != 0):
        return False
    all_ = numbers__1(v)
    for n in each__36(all_.of):
        if (not holds__1(t, n.copy__())):
            return False
    if (asVBinary__1(v.is_) is not None):
        if (not (v.known is not None)):
            return (suits__1(at__59(v.of, 0).v, t) and suits__1(at__59(v.of, 1).v, t))
    return True


# check.sk:1012
def numbered__1(v, t):
    if (n := copy__2(v.known)) is not None:
        return constant__1(n.copy__(), t, v.at)
    made = copied__1(v)
    made.t = t
    for i in range(size__45(made.of)):
        if (at__68(made.of, i).v.t.kind == 13):
            at__68(made.of, i).v = numbered__1(at__68(made.of, i).v, t)
    return made


# program.sk:155
def asValue__4(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# check.sk:754
def listFitted__1(k, v, t, widen):
    if ((t.kind == 8) and (not t.changes)):
        of_ = fitted__1(k, v, array__1(to__1(t), size__45(v.of)), widen)
        got__504 = of_
        if got__504 is None:
            return None
        of = got__504
        return holding__1(with__1(asValue__22(VListed__1(), t, v.at), of), both__1(v.holds, holding__2(0, here__1(k, v.at))))
    if ((t.kind != 9) or (t.count != size__45(v.of))):
        return None
    made = holding__1(asValue__11(VList__1(), t, v.at), v.holds)
    for item in each__24(v.of):
        got_ = fitted__1(k, item, to__1(t), widen)
        got__505 = got_
        if got__505 is None:
            return None
        got = got__505
        pushBack__41(made.of, got)
    return made


# check.sk:1585
def takes__4(k, v, e, to_, letters):
    of = there__1(to_)
    says_ = saysOf__1(k, e)
    count = size__34(says_.types)
    if (of.kind == 12):
        if (t := get__4(letters, of.name)) is not None:
            if (t.kind != 13):
                return takes__4(k, v, e, t, letters)
        all_ = Vec__2()
        for x in each__28(says_.types):
            if (t := x) is not None:
                pushBack__2(all_, t)
        if (size__15(all_) < count):
            return False
        t = function__5(at__13(all_, 0).v, rest__8(all__7(all_), 1), e.head.throws_)
        as__ = asValue__21(VAs__1(), t, v.at)
        return matches__1(k, as__, of, letters, None)
    if (((of.kind != 11) or (count != size__15(of.of))) or (e.head.throws_ and (not of.throws_))):
        return False
    for i in range(count):
        if (t := at__43(says_.types, i).v) is not None:
            if (not unified__1(t, at__22(of.of, i).v, letters)):
                return False
    return True


# check.sk:814
def lasting__1(k, t, at):
    if (item := iterated__1(t)) is not None:
        if isShort__1(k.p, item):
            raise Error__(error__5(at, array__([b'a for keeps no % of this: only what yields, or x for x in y, ', b'gives what is there after it']), said__5(item)))


# check.sk:1513
def lambda__1(k, v, e, params, says_, throws_):
    here_ = here__1(k, v.at)
    frame = frameOf__1(text__1(b'this function'), says_, throws_)
    frame.here = here_
    pushBack__18(k.frames, frame)
    labels = Vec__55()
    swap__(labels, k.labels, 0)
    within = k.within
    k.within = 0
    enter__1(k)
    for i in range(params.n):
        if (name := at__41(e.head.params, i).name) is not None:
            sound__1(k.p, params.a[params.o + (n__ if (n__ := i) < params.n else outside__(n__, params.n))], name)
            isParameter__1(k.p, params.a[params.o + (n__ if (n__ := i) < params.n else outside__(n__, params.n))], name)
            x = declared__1(k, name, params.a[params.o + (n__ if (n__ := i) < params.n else outside__(n__, params.n))])
            x.param = True
            x.maker = here_
            pushBack__13(frame.vars_, x)
    leaves = block___1(k, e.body, frame.body)
    leave__1(k)
    swap__(labels, k.labels, 0)
    k.within = within
    pop__6(k.frames)
    result = orElse__5(frame.result, nothing__1())
    if ((not leaves) and (result is not nothing__1())):
        raise Error__(error__3(v.at, b'this function ends without the % it gives', said__5(result)))
    sound__1(k.p, result, v.at)
    t = function__5(result, params, throws_)
    if (frame.near or here_.throws_):
        frame.result = result
        if (not has__2(k.p.closures, t)):
            put__14(k.p.closures, t, v.at)
        return holding__1(asValue__23(VLambda__1(of=frame), t, v.at), holding__2(2, here_))
    f = Fn__1(name=text__1(b'unnamed'), at=v.at, result=result, throws_=throws_)
    k.p.count = (n__ if (n__ := k.p.count + 1) <= 4294967295 else over__())
    made = Instance__1(fn_=f, letters=Letters__1(), result=result, id_=k.p.count)
    append__5(f.params, params)
    append__5(made.params, params)
    append__11(made.vars_, all__17(frame.vars_))
    swap__(made.body, frame.body, 0)
    return asValue__24(VFunction__1(of=made), t, v.at)


# check.sk:788
def nameFitted__1(k, v, name, t):
    to_ = there__1(t)
    if (to_.kind != 11):
        return None
    lasting__1(k, to_, v.at)
    as__ = function__5(to__1(to_), takes__1(to_), to_.throws_)
    got__506 = get__3(k.p.functions, name)
    if got__506 is None:
        return None
    fns = got__506
    for f in each__6(fns.of):
        if ((not (size__3(f.letters) != 0)) and (not f.yields)):
            if (function__5(f.result, all__7(f.params), f.throws_) is as__):
                of = instance__1(k.p, f, Letters__1(), None)
                return asValue__24(VFunction__1(of=of), t, v.at)
    return None


# types.sk:274
def widens__1(s, t):
    if (isSigned__1(s) == isSigned__1(t)):
        return (s.count <= t.count)
    return (isSigned__1(t) and (s.count < t.count))


# program.sk:155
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
            gives__507 = to__1(to__1(s))
            break
        else:
            gives__507 = to__1(s)
            break
        break
    of = gives__507
    if lives__1(k.p, of):
        raise Error__(error__4(v.at, b'C is given no % as a %: a GC has it, and moves it', array__([said__5(s), said__5(t)])))
    if isOwner__1(k.p, of):
        raise Error__(error__6(v.at, array__([b'a *void of a % is what makes two of it, and it is an owner: ', b'cast<%>(...) says it does not']), array__([said__5(of), said__5(t)])))
    if (isShort__1(k.p, of) and (layout__1(k.p, of) is None)):
        raise Error__(error__6(v.at, array__([b"a *void of a % is what keeps it: a pointer is a parameter's ", b"or a local's, and %; cast<%>(...) says it does not"]), array__([said__5(of), why__1(k.p, of), said__5(t)])))


# check.sk:936
def numbers__1(v):
    all_ = Vec___1()
    if (n := copy__2(v.known)) is not None:
        pushBack__51(all_.of, n.copy__())
        return all_
    if (of := asVBinary__1(v.is_)) is not None:
        a = numbers__1(at__59(v.of, 0).v)
        b = numbers__1(at__59(v.of, 1).v)
        for x in each__36(a.of):
            for y in each__36(b.of):
                pushBack__51(all_.of, folded__1(of.op, x.copy__(), y.copy__(), v.at, None))
        return all_
    for x in ways__1(v):
        got = numbers__1(x)
        append__16(all_.of, all__90(got.of))
    return all_


# check.sk:974
def leastOut__1(all_, t):
    found = None
    any_ = None
    for n in each__36(all_.of):
        any_ = lesser__1(copy__2(any_), n.copy__())
        if (not holds__1(t, n.copy__())):
            found = lesser__1(copy__2(found), n.copy__())
    return orElse__3(copy__2(found), orElse__3(copy__2(any_), num__2(0)))


# check.sk:887
def saidOf__2(k, of):
    b = Vec__1()
    append__2(b, b'fn(')
    for i in range(size__30(of.head.params)):
        if (i != 0):
            append__2(b, b', ')
        if (name := at__41(of.head.params, i).name) is not None:
            append__6(b, name.text)
        if (shape := copy__3(at__41(of.head.params, i).of)) is not None:
            append__2(b, b': ')
            append__10(b, typeOf__3(k.p, shape, k.letters))
    append__2(b, (b') throws' if of.head.throws_ else b')'))
    if (shape := copy__3(of.head.result)) is not None:
        append__2(b, b' -> ')
        append__10(b, typeOf__3(k.p, shape, k.letters))
    return text__2(all__1(b))


# check.sk:883
def article__1(unread__508, s):
    return article__2(s)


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


# memory.sk:53
def all__71(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:53
def all__72(v):
    return part__(array__(v.items.a), 0, v.count)


# map.sk:73
def which__18(m, key):
    if (not (size__26(m.slots) != 0)):
        return None
    h = hash__4(key)
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__48(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__48(m.slots, at).v - 1) else over__())
        e = at__79(m.entries, i)
        if ((e.hash_ == h) and same__5(e.key, key)):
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


# memory.sk:113
def at__79(v, i):
    return (s__509 := all__91(v)).a[s__509.o + (n__ if (n__ := i) < s__509.n else outside__(n__, s__509.n))]


# map.sk:110
def find__16(m, key):
    got__510 = which__18(m, key)
    if got__510 is None:
        return None
    i = got__510
    return Field__(at__93(m.entries, i), 'value')


# map.sk:139
def add__20(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__67(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__26(m.slots) * 3) <= 4294967295 else over__())):
        grow__59(m)
    slot__15(m, e.hash_, size__67(m.entries))
    pushBack__52(m.entries, e.copy__())


# memory.sk:114
def at__80(v, i):
    return (s__511 := all__92(v)).a[s__511.o + (n__ if (n__ := i) < s__511.n else outside__(n__, s__511.n))]


# map.sk:118
def grow__43(m):
    count = max__1((n__ if (n__ := size__26(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__2(m.slots, count)
    for i in range(size__51(m.entries)):
        slot__10(m, at__80(m.entries, i).hash_, i)


# map.sk:128
def slot__10(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__9(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__9(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())


# memory.sk:86
def pushBack__42(v, item):
    grow__60(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__512 = item.copy__()
    (s__513 := array__(v.items.a)).a[s__513.o + (n__ if (n__ := v.count) < s__513.n else outside__(n__, s__513.n))].set__(t__512)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# map.sk:95
def get__16(m, key):
    got__514 = which__21(m, key)
    if got__514 is None:
        return None
    i = got__514
    return at__94(m.entries, i).value


# types.sk:300
def says__3(t, letter):
    if (t.kind == 12):
        return same__2(t.name, letter)
    for x in each__9(t.of):
        if says__3(x, letter):
            return True
    return False


# map.sk:147
def put__21(m, key, value):
    if (at := find__19(m, key)) is not None:
        at.v = value
    else:
        add__22(m, Keyed__17(key, value, hash__1(key)))


# memory.sk:113
def at__81(v, i):
    return item__(all__93(v), i)


# memory.sk:52
def size__56(v):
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


# memory.sk:113
def at__82(v, i):
    return (s__515 := all__94(v)).a[s__515.o + (n__ if (n__ := i) < s__515.n else outside__(n__, s__515.n))]


# memory.sk:54
def all__73(v):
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


# memory.sk:82
def cut__3(v, count):
    v.count = part__(all__6(v), 0, count).n


# steps.sk:32
def step___2(k, s, at):
    named_ = None
    then = Vec__45()
    other = Vec__45()
    test = value__1(k, s.test)
    while True:
        if (name := s.name) is not None:
            v = taken__1(k, test)
            if (v.t.kind != 7):
                raise Error__(error__4(name, b'an if names what may be none: this is a %. Is it % == ...?', array__([said__5(v.t), name.text])))
            x = fresh__1(k, name, to__1(v.t))
            add__15(x.holds, v.holds)
            named_ = x
            gives__516 = bound__1(k, array__([x]), s.body, then)
            break
        else:
            test = truth__1(test)
            gives__516 = block___1(k, s.body, then)
            break
        break
    leaves = gives__516
    while True:
        if (body := s.otherwise) is not None:
            gives__517 = block___1(k, body, other)
            break
        else:
            gives__517 = False
            break
        break
    others = gives__517
    made = DoIf__1(named=named_, test=test, then=taken__(then, Vec__45(), 0), other=taken__(other, Vec__45(), 0))
    return Done__1(asAct__1(made, at), (leaves and others))


# steps.sk:63
def step___3(k, s, at):
    got__518 = copy__1(s.high)
    if got__518 is None:
        return done__2(each__37(k, s, at))
    end = got__518
    two = peers__1(k, value__1(k, s.of), value__1(k, end), at)
    if (x := copy__2(two.a.known)) is not None:
        if (y := copy__2(two.b.known)) is not None:
            if isNumber__1(two.a):
                fits_ = (holds__1(int__1(6), x.copy__()) and holds__1(int__1(6), y.copy__()))
                t = (int__1(6) if fits_ else int__1(2))
                two.set__(Pair__1(given__1(k, two.a, t, two.a.at), given__1(k, two.b, t, two.b.at)))
    x = fresh__1(k, at__31(s.names, 0).v, two.a.t)
    x.fixed = True
    body = Vec__45()
    bound__1(k, array__([x]), s.body, body)
    return done__2(asAct__2(DoFor__1(named=x, low=two.a, high=two.b, body=taken__(body, Vec__45(), 0)), at))


# steps.sk:222
def step___4(k, s, at):
    test = None
    if (e := copy__1(s.test)) is not None:
        v = truth__1(value__1(k, e))
        if is__2(s.word, b'until'):
            v = with__1(asValue__8(VNot__1(), boolean__1(), at), v)
        test = v
    body = Vec__45()
    leaves = block___1(k, s.body, body)
    never = (leaves if is__2(s.word, b'do') else (test is None))
    return Done__1(asAct__3(DoLoop__1(word=s.word, test=test, body=taken__(body, Vec__45(), 0)), at), never)


# steps.sk:84
def step___5(k, s, at):
    body = Vec__45()
    steps = Vec__45()
    if block___1(k, s.body, body):
        raise Error__(error__2(at, b'this step is never done: what is under it always leaves'))
    for i in range(size__29(s.steps)):
        one_ = at__40(s.steps, i)
        pushBack__30(steps, step___1(k, one_, one_.at).act)
    for x in each__38(steps):
        if (asDoLocal__1(x) is not None):
            raise Error__(error__3(x.at, b'a step names nothing: % is to be there before it', x.at.text))
    return done__2(asAct__4(DoStep__1(body=taken__(body, Vec__45(), 0), steps=taken__(steps, Vec__45(), 0)), at))


# steps.sk:239
def step___6(k, s, at):
    body = Vec__45()
    if is__2(s.name, b'_'):
        leaves = block___1(k, s.body, body)
        return Done__1(asAct__5(DoBlock__1(name=s.name, label=None, body=taken__(body, Vec__45(), 0)), at), leaves)
    label = Label__1()
    labelled__1(k, s.name, s.body, at, label, body)
    if (not label.used):
        raise Error__(error__3(at, b'no break is of %', s.name))
    return done__2(asAct__5(DoBlock__1(name=s.name, label=label, body=taken__(body, Vec__45(), 0)), at))


# steps.sk:414
def step___7(k, s, at):
    got__519 = labelOf__1(k, s.name)
    if got__519 is None:
        raise Error__(error__3(at, b'no block % is around this', s.name))
    label = got__519
    label.used = True
    made = DoBreak__1(label=label, value=None)
    if (e := copy__1(s.value)) is not None:
        v = taken__1(k, value__2(k, e, label.want))
        if (t := label.want) is not None:
            v = given__1(k, v, t, e.at)
        elif (v.t.kind == 16):
            v = functionOf__1(k, v)
        elif ((v.t.kind != 13) and (v.t.kind != 14)):
            v = concrete__1(k, v)
        made.value = v
        pushBack__53(label.gives, Gives__1(at, made))
    return Done__1(asAct__6(made, at), True)


# steps.sk:208
def step___8(k, s, at):
    got__520 = k.of
    if got__520 is None:
        fatal__1(b'shiton: a yield of nobody')
    x = got__520
    if (not frame__1(k).named):
        raise Error__(error__2(at, b'what yields has a name: fn f(...) -> T'))
    v = given__1(k, value__2(k, s.value, x.result), x.result, s.value.at)
    if isHolding__1(k.p, v.t):
        lasts__1(k, v.holds, 0, at, text__1(b'yielded'), v.t)
    return done__2(asAct__7(DoYield__1(value=v), at))


# steps.sk:437
def step___9(k, s, at):
    frame = frame__1(k)
    while True:
        if (x := k.of) is not None:
            gives__521 = (frame.named and x.fn_.yields)
            break
        else:
            gives__521 = False
            break
        break
    yields_ = gives__521
    got__522 = copy__1(s.value)
    if got__522 is None:
        if (t := frame.result) is not None:
            if ((t is not nothing__1()) and (not yields_)):
                raise Error__(error__4(at, b'% gives a %', array__([frame.name, said__5(t)])))
        if (not (frame.result is not None)):
            frame.result = nothing__1()
        return Done__1(asAct__8(DoReturn__1(value=None), at), True)
    e = got__522
    if yields_:
        raise Error__(error__3(at, b'% yields what it gives: its return has no value', frame.name))
    if (t := frame.result) is not None:
        if ((t is nothing__1()) or (t.kind == 18)):
            raise Error__(error__3(at, b'% gives nothing', frame.name))
    v = value__2(k, e, frame.result)
    while True:
        if (t := frame.result) is not None:
            gives__523 = given__1(k, v, t, e.at)
            break
        else:
            gives__523 = concrete__1(k, taken__1(k, v))
            break
        break
    got = gives__523
    frame.result = got.t
    returned__1(k, got, at)
    return Done__1(asAct__8(DoReturn__1(value=got), at), True)


# steps.sk:487
def step___10(k, s, at):
    got__524 = k.of
    if got__524 is None:
        fatal__1(b'shiton: a tail of nobody')
    x = got__524
    f = x.fn_
    if (not frame__1(k).named):
        raise Error__(error__2(at, b'this function has no name: no call is the last'))
    if f.yields:
        raise Error__(error__3(at, b'% yields: no call is the last', f.name))
    if (k.within != 0):
        raise Error__(error__1(at, array__([b'what this for goes through is not at its end: no call is the ', b'last'])))
    v = value__3(k, s.value, None, 1)
    if ((v.t is not x.result) or (v.throws_ and (not f.throws_))):
        raise Error__(error__4(at, b'a tail call gives what % does, a %: this is a %', array__([f.name, said__5(x.result), said__5(v.t)])))
    for arg in each__24(v.of):
        if isHolding__1(k.p, arg.t):
            lasts__1(k, arg.holds, 0, at, text__1(b'given to a tail call'), arg.t)
    for scope in each__39(k.scopes):
        for y in each__22(scope.of):
            if isOwner__1(k.p, y.t):
                raise Error__(error__3(at, b'% is destroyed after this call: it is not the last', y.name))
    return Done__1(asAct__9(DoTail__1(value=v), at), True)


# steps.sk:525
def step___11(k, s, at):
    if (not flies__2(k)):
        raise Error__(error__3(at, b'% does not say it throws', at__78(k.frames, 0).v.name))
    v = given__1(k, value__1(k, s.value), int__1(2), s.value.at)
    return Done__1(asAct__10(DoThrow__1(value=v), at), True)


# steps.sk:533
def step___12(k, s, at):
    t = typeOf__3(k.p, s.of, k.letters)
    if (e := copy__1(s.value)) is not None:
        return done__2(new___1(k, at, t, given__1(k, value__2(k, e, t), t, e.at)))
    zeroed__1(k.p, t, at, filled__3(b'% is given no value', all__2(at.text)))
    return done__2(new___1(k, at, t, None))


# steps.sk:560
def step___13(k, s, at):
    return done__2(apart__2(k, s, at, some__1(value__1(k, s.value))))


# steps.sk:662
def step___14(k, s, at):
    e = s.value
    if is__2(s.op, b'='):
        if (name := asName__1(s.to)) is not None:
            if isNew__1(k, name.name):
                v = taken__1(k, value__1(k, e))
                while True:
                    if (v.t.kind == 16):
                        gives__525 = functionOf__1(k, v)
                        break
                    else:
                        gives__525 = concrete__1(k, v)
                        break
                    break
                v = gives__525
                return done__2(new___1(k, s.to.at, v.t, v))
            if is__2(name.name, b'_'):
                v = concrete__1(k, taken__1(k, some__1(value__1(k, e))))
                return done__2(new___1(k, s.to.at, v.t, v))
    place = target__2(k, s.to)
    t = place.t
    if is__2(s.op, b'='):
        v = given__1(k, value__2(k, e, t), t, e.at)
        put__23(k, place, v, at)
        return done__2(asAct__11(DoAssign__1(to=place, value=v), at))
    if (bits := asVBits__1(place.is_)) is not None:
        raise Error__(error__3(at, b'% is some bits: it is given what it is by =', bits.name))
    numeric__1(place, at)
    op = text__2(part__(all__2(s.op), 0, (n__ if 0 <= (n__ := all__2(s.op).n - 1) else over__())))
    shifts = (is__2(op, b'<<') or is__2(op, b'>>'))
    want = None
    if (not shifts):
        want = t
    v = numeric__1(value__2(k, e, want), at)
    while True:
        if shifts:
            gives__526 = concrete__1(k, v)
            break
        else:
            gives__526 = given__1(k, v, t, e.at)
            break
        break
    v = gives__526
    if (n := copy__2(v.known)) is not None:
        wrong_ = ((n.below or (n.size >= t.count)) if shifts else (isZero__1(n.copy__()) and (is__2(op, b'/') or is__2(op, b'%'))))
        if wrong_:
            raise Error__(error__4(at, b'% % of a %', array__([s.op, said__1(n.copy__()), said__5(t)])))
    return done__2(asAct__12(DoChange__1(to=place, value=v, op=op), at))


# steps.sk:785
def step___15(k, s, at):
    v = value__1(k, s.value)
    if ((((not (asVCall__1(v.is_) is not None)) and (not (asVCallOfC__1(v.is_) is not None))) and (not (asVThrough__1(v.is_) is not None))) and (not (asVRaise__1(v.is_) is not None))):
        raise Error__(error__2(at, b'this says nothing by itself'))
    return Done__1(asAct__13(DoSay__1(value=v), at), (v.t.kind == 18))


# steps.sk:800
def step___16(k, s, unread__527):
    got__528 = valueOf__1(s.of)
    if got__528 is None:
        fatal__1(b'shiton: an else of nothing')
    e = got__528
    at = s.of.at
    v = value__3(k, e, None, 1)
    if ((not v.throws_) and (v.t.kind == 7)):
        v = taken__1(k, v)
    if ((not v.throws_) and (v.t.kind != 7)):
        raise Error__(error__2(e.at, b'this neither throws nor may be none: there is no else'))
    if (name := s.error) is not None:
        if (not v.throws_):
            raise Error__(error__2(name, b'null says nothing of why it is'))
    t = (v.t if v.throws_ else there__1(v.t))
    made = DoOtherwise__1(value=v, got=holding__1(asValue__25(VGot__1(), t, v.at), v.holds))
    while True:
        if (name := s.error) is not None:
            x = fresh__1(k, name, int__1(2))
            made.error = x
            gives__529 = bound__1(k, array__([x]), s.body, made.body)
            break
        else:
            gives__529 = block___1(k, s.body, made.body)
            break
        break
    leaves = gives__529
    afterElse__1(k, s, made, leaves)
    return done__2(asAct__14(made, at))


# steps.sk:190
def step___17(k, s, at):
    frame = frame__1(k)
    v = taken__1(k, value__1(k, s.value))
    if (not isNumber__1(v)):
        v = concrete__1(k, v)
    if (here_ := frame.here) is not None:
        add__15(here_.holds, v.holds)
        if isHolding__1(k.p, v.t):
            lasts__1(k, v.holds, (n__ if -2147483648 <= (n__ := here_.depth) <= 2147483647 else over__()), at, text__1(b'given by a for'), v.t)
    made = DoYield__1(value=v)
    frame.puts = made
    return done__2(asAct__7(made, at))


# memory.sk:58
def grow__44(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Act__1(), Act__1.copy__)


# memory.sk:99
def pop__4(v):
    if (not (v.count != 0)):
        return None
    v.count = (n__ if 0 <= (n__ := v.count - 1) else over__())
    return (s__530 := array__(v.items.a)).a[s__530.o + (n__ if (n__ := v.count) < s__530.n else outside__(n__, s__530.n))]


# memory.sk:53
def all__74(v):
    return part__(array__(v.items.a), 0, v.count)


class Holds__1(Thing__):
    __slots__ = ('of',)
    things__ = {'of': 0}

    def __init__(self, of=None):
        self.of = Vec__51() if of is None else of

    def copy__(self):
        return Holds__1(self.of.copy__())

    def set__(self, x):
        self.of.set__(x.of)


# memory.sk:117
def each__32(v):
    for i in range(size__48(v)):
        yield at__95(v, i).copy__()


# memory.sk:58
def grow__45(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Hold__1(), Hold__1.copy__)


# memory.sk:58
def grow__46(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Late__1(), Late__1.copy__)


# types.sk:282
def lettersOf__1(t):
    if (t.kind == 12):
        yield t.name
    for x in each__9(t.of):
        for name in lettersOf__1(x):
            yield name


# check.sk:448
def mayChange__1(t, name):
    if ((t.kind != 6) and (t.kind != 8)):
        return False
    return (t.changes and says__3(t, name))


# memory.sk:53
def all__75(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:53
def all__76(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:53
def all__77(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:53
def all__78(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:114
def at__83(v, i):
    return (s__531 := all__95(v)).a[s__531.o + (n__ if (n__ := i) < s__531.n else outside__(n__, s__531.n))]


# map.sk:118
def grow__47(m):
    count = max__1((n__ if (n__ := size__26(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__2(m.slots, count)
    for i in range(size__43(m.entries)):
        slot__11(m, at__83(m.entries, i).hash_, i)


# map.sk:128
def slot__11(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__9(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__9(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())


# memory.sk:86
def pushBack__43(v, item):
    grow__61(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__532 = item.copy__()
    (s__533 := array__(v.items.a)).a[s__533.o + (n__ if (n__ := v.count) < s__533.n else outside__(n__, s__533.n))].set__(t__532)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


class DoIf__1(Thing__):
    __slots__ = ('named', 'test', 'then', 'other',)
    things__ = {'then': 0, 'other': 0}

    def __init__(self, named=None, test=None, then=None, other=None):
        self.named = named
        self.test = test
        self.then = Vec__45() if then is None else then
        self.other = Vec__45() if other is None else other

    def copy__(self):
        return DoIf__1(self.named, self.test, self.then.copy__(), self.other.copy__())

    def set__(self, x):
        self.named = x.named
        self.test = x.test
        self.then.set__(x.then)
        self.other.set__(x.other)


# python.sk:347
def box__20(v):
    is_ = v.is_
    if (asVAddress__1(is_) is not None):
        if (x := asVLocal__1(at__68(v.of, 0).v.is_)) is not None:
            if (not isThing__1(x.of.t)):
                x.of.boxed = True
    for x in each__24(v.of):
        box__20(x)
    if (x := asVLambda__1(is_)) is not None:
        box__1(all__12(x.of.body))
    if (x := asVClosure__1(is_)) is not None:
        box__1(all__12(x.steps))
    if (x := asVBlock__1(is_)) is not None:
        box__1(all__12(x.of.body))
    if (x := asVLater__1(is_)) is not None:
        box__20(x.of)


class DoFor__1(Thing__):
    __slots__ = ('named', 'low', 'high', 'body',)
    things__ = {'body': 0}

    def __init__(self, named=None, low=None, high=None, body=None):
        self.named = named
        self.low = low
        self.high = high
        self.body = Vec__45() if body is None else body

    def copy__(self):
        return DoFor__1(self.named, self.low, self.high, self.body.copy__())

    def set__(self, x):
        self.named = x.named
        self.low = x.low
        self.high = x.high
        self.body.set__(x.body)


class DoEach__1(Thing__):
    __slots__ = ('named', 'of', 'body',)
    things__ = {'named': 0, 'body': 0}

    def __init__(self, named=None, of=None, body=None):
        self.named = Vec__21() if named is None else named
        self.of = of
        self.body = Vec__45() if body is None else body

    def copy__(self):
        return DoEach__1(self.named.copy__(), self.of, self.body.copy__())

    def set__(self, x):
        self.named.set__(x.named)
        self.of = x.of
        self.body.set__(x.body)


class DoLoop__1(Thing__):
    __slots__ = ('word', 'test', 'body',)
    things__ = {'body': 0}

    def __init__(self, word=None, test=None, body=None):
        self.word = word
        self.test = test
        self.body = Vec__45() if body is None else body

    def copy__(self):
        return DoLoop__1(self.word, self.test, self.body.copy__())

    def set__(self, x):
        self.word = x.word
        self.test = x.test
        self.body.set__(x.body)


# python.sk:369
def box__21(v):
    if (x := v) is not None:
        box__20(x)


class DoStep__1(Thing__):
    __slots__ = ('body', 'steps',)
    things__ = {'body': 0, 'steps': 0}

    def __init__(self, body=None, steps=None):
        self.body = Vec__45() if body is None else body
        self.steps = Vec__45() if steps is None else steps

    def copy__(self):
        return DoStep__1(self.body.copy__(), self.steps.copy__())

    def set__(self, x):
        self.body.set__(x.body)
        self.steps.set__(x.steps)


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


class DoReturn__1(Thing__):
    __slots__ = ('value',)
    things__ = {}

    def __init__(self, value=None):
        self.value = value

    def copy__(self):
        return DoReturn__1(self.value)

    def set__(self, x):
        self.value = x.value


class DoTail__1(Thing__):
    __slots__ = ('value',)
    things__ = {}

    def __init__(self, value=None):
        self.value = value

    def copy__(self):
        return DoTail__1(self.value)

    def set__(self, x):
        self.value = x.value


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
        self.named = Vec__21() if named is None else named
        self.value = value

    def copy__(self):
        return DoNames__1(self.named.copy__(), self.value)

    def set__(self, x):
        self.named.set__(x.named)
        self.value = x.value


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


class DoSay__1(Thing__):
    __slots__ = ('value',)
    things__ = {}

    def __init__(self, value=None):
        self.value = value

    def copy__(self):
        return DoSay__1(self.value)

    def set__(self, x):
        self.value = x.value


class DoOtherwise__1(Thing__):
    __slots__ = ('value', 'error', 'body', 'then', 'got',)
    things__ = {'body': 0}

    def __init__(self, value=None, error=None, body=None, then=None, got=None):
        self.value = value
        self.error = error
        self.body = Vec__45() if body is None else body
        self.then = then
        self.got = got

    def copy__(self):
        return DoOtherwise__1(self.value, self.error, self.body.copy__(), copy__5(self.then), self.got)

    def set__(self, x):
        self.value = x.value
        self.error = x.error
        self.body.set__(x.body)
        self.then = x.then
        self.got = x.got


def copy__5(x):
    return None if x is None else x.copy__()


# python.sk:1518
def conditional__1(y, s, word):
    t = s.test.t
    if (x := s.named) is not None:
        if isDouble__1(t):
            got = kept__1(y, given__6(y, s.test), b'got')
            say__4(y, b'if % is not None:', got)
            say__3(y, b'    % = %[0]', array__([target__1(y, x), got]))
        else:
            of = given__6(y, s.test)
            say__3(y, b'% (% := %) is not None:', array__([text__1(word), target__1(y, x), of]))
        under__2(y, all__56(s.then), array__([x]))
    else:
        say__3(y, b'% %:', array__([text__1(word), py__1(y, s.test)]))
        under__2(y, all__56(s.then), array__([]))
    if (not (size__59(s.other) != 0)):
        return
    if (size__59(s.other) == 1):
        if (other := asDoIf__1(at__96(s.other, 0))) is not None:
            if (not hasSteps__1(other.test)):
                if ((other.named is None) or (not isDouble__1(other.test.t))):
                    conditional__1(y, other, b'elif')
                    return
    say__5(y, b'else:')
    under__2(y, all__56(s.other), array__([]))


# python.sk:484
def several__1(y, values):
    return several__2(y, values, False)


# python.sk:1553
def level__1(y, head, label, steps, vars_, first, last):
    level_ = Level__1(label=label)
    was = Vec__4()
    swap__(was, y.lines, 0)
    say__6(y, head)
    pushBack__54(y.frame.levels, level_)
    y.deep = (n__ if (n__ := y.deep + 1) <= 4294967295 else over__())
    before = size__3(y.lines)
    if (test := first) is not None:
        leaves__2(y, test)
    within__1(y, steps, vars_)
    if (test := last) is not None:
        leaves__2(y, test)
    if (label is not None):
        say__5(y, b'break')
    if (size__3(y.lines) == before):
        say__5(y, b'pass')
    y.deep = (n__ if 0 <= (n__ := y.deep - 1) else over__())
    pop__7(y.frame.levels)
    swap__(was, y.lines, 0)
    if (out := level_.out) is not None:
        say__4(y, b'% = False', out)
    append__8(y.lines, all__6(was))
    for name in each__11(level_.through):
        say__4(y, b'if %:', name)
        say__5(y, b'    break')


# python.sk:438
def py__1(y, v):
    got__534 = copy__2(v.known)
    if got__534 is None:
        return pyOf__1(y, v.is_, v)
    n = got__534
    if (v.t.kind == 2):
        return text__1((b'False' if isZero__1(n.copy__()) else b'True'))
    return said__1(n.copy__())


# python.sk:1165
def raised__2(y):
    if (not y.frame.throws_):
        y.frame.raises = True


# python.sk:286
def hasSteps__1(v):
    is_ = v.is_
    if (((asVLambda__1(is_) is not None) or (asVClosure__1(is_) is not None)) or (asVBlock__1(is_) is not None)):
        return True
    if (x := asVLater__1(is_)) is not None:
        return hasSteps__1(x.of)
    for x in each__24(v.of):
        if hasSteps__1(x):
            return True
    return False


# check.sk:1025
def isNumber__1(v):
    return (v.t.kind == 13)


# python.sk:448
def given__6(y, v):
    of = py__1(y, v)
    if v.place:
        return another__1(y, v.t, of)
    return of


# memory.sk:52
def size__57(v):
    return v.count


class Level__1(Thing__):
    __slots__ = ('label', 'out', 'through',)
    things__ = {'through': 0}

    def __init__(self, label=None, out=None, through=None):
        self.label = label
        self.out = out
        self.through = Vec__4() if through is None else through

    def copy__(self):
        return Level__1(self.label, self.out, self.through.copy__())

    def set__(self, x):
        self.label = x.label
        self.out = x.out
        self.through.set__(x.through)


# memory.sk:114
def at__84(v, i):
    return item__(all__96(v), i)


# python.sk:616
def put__22(all_, name):
    for x in each__11(all_):
        if same__2(x, name):
            return
    pushBack__3(all_, name)


# python.sk:312
def isIdle__1(v):
    is_ = v.is_
    if (((((((((asVCast__1(is_) is not None) or (asVWhole__1(is_) is not None)) or (asVNew__1(is_) is not None)) or (asVSliced__1(is_) is not None)) or (asVListed__1(is_) is not None)) or (asVLambda__1(is_) is not None)) or (asVClosure__1(is_) is not None)) or (asVPlaceOfC__1(is_) is not None)) or (asVBits__1(is_) is not None)):
        return False
    if (not isQuiet__1(v)):
        return False
    return areIdle__1(all__71(v.of))


# python.sk:488
def kept__1(y, what, name):
    name_ = named__5(y, name)
    say__3(y, b'% = %', array__([name_, what]))
    return name_


# python.sk:301
def hasIndex__1(v):
    if (asVIndex__1(v.is_) is not None):
        return True
    for x in each__24(v.of):
        if hasIndex__1(x):
            return True
    return False


# python.sk:682
def whereIs__1(y, of):
    is_ = of.is_
    if isThing__1(of.t):
        return py__1(y, of)
    if (x := asVLocal__1(is_)) is not None:
        return own__2(y, x.of.name)
    if (x := asVGlobal__1(is_)) is not None:
        py__1(y, of)
        return filled__1(b"Field__(G__, '%')", array__([own__2(y, x.of.name)]))
    if (x := asVField__1(is_)) is not None:
        class__1(y, at__68(of.of, 0).v.t)
        return filled__1(b"Field__(%, '%')", array__([py__1(y, at__68(of.of, 0).v), own__2(y, x.name)]))
    if (asVDeref__1(is_) is not None):
        return py__1(y, at__68(of.of, 0).v)
    if (asVIndex__1(is_) is not None):
        two = several__2(y, all__57(of.of), True)
        if (at__68(of.of, 0).v.t.kind == 8):
            return filled__1(b'item__(%, %)', array__([at__6(two.of, 0).v, at__6(two.of, 1).v]))
        return filled__1(b'Item__(%, %)', array__([at__6(two.of, 0).v, within__2(at__6(two.of, 1).v, of)]))
    raise Error__(error__2(of.at, b'the Python has no pointer to that'))


# python.sk:794
def operated__1(op, t, a, b, known):
    if ((is__2(op, b'&') or is__2(op, b'|')) or is__2(op, b'^')):
        return filled__1(b'(% % %)', array__([a, op, b]))
    if ((is__2(op, b'+') or is__2(op, b'-')) or is__2(op, b'*')):
        of = filled__1(b'% % %', array__([a, op, b]))
        less = is__2(op, b'-')
        return fits__2(t, of, (isSigned__1(t) or less), (isSigned__1(t) or (not less)))
    width_ = said__1(num__1(t.count))
    if (is__2(op, b'<<') or is__2(op, b'>>')):
        by = (filled__1(b'by__(%, %)', array__([b, width_])) if (known is None) else b)
        of = filled__1(b'(% % %)', array__([a, op, by]))
        if is__2(op, b'<<'):
            return around__1(t, of)
        return of
    if isSigned__1(t):
        form = (b'quotient__(%, %, %)' if is__2(op, b'/') else b'rest__(%, %, %)')
        return filled__1(form, array__([a, b, width_]))
    by = filled__1(b'some__(%)', array__([b]))
    if (n := copy__2(known)) is not None:
        if (not isZero__1(n.copy__())):
            by = b
    return filled__1(b'(% % %)', array__([a, text__1((b'//' if is__2(op, b'/') else b'%')), by]))


# python.sk:334
def areIdle__1(all_):
    for v in each__33(all_):
        if (not isIdle__1(v)):
            return False
    return True


# python.sk:342
def isSame__2(v):
    return ((isFixed__1(v) and (not (asVGot__1(v.is_) is not None))) and (not (asVBlock__1(v.is_) is not None)))


# python.sk:1055
def called__3(y, v, args):
    if (asVThrough__1(v.is_) is not None):
        return filled__1(b'%(%)', array__([args.a[args.o + (n__ if (n__ := 0) < args.n else outside__(n__, args.n))], listed__1(rest__9(args, 1))]))
    if (x := asVCallOfC__1(v.is_)) is not None:
        return filled__1(b'%(%)', array__([ofC__2(y, x.name, v.at), listed__1(args)]))
    if (x := asVCall__1(v.is_)) is not None:
        if x.of.fn_.foreign:
            return foreign__1(y, x.of, args)
        return filled__1(b'%(%)', array__([function__2(y, x.of), listed__1(args)]))
    if (x := asVConstruct__1(v.is_)) is not None:
        return constructed__1(y, x.of, v.t, v.throws_, args)
    if (x := asVNewConstruct__1(v.is_)) is not None:
        return constructed__1(y, x.of, to__1(v.t), v.throws_, args)
    fatal__1(b'shiton: a call of nothing')


# python.sk:1368
def under__2(y, steps, vars_):
    y.deep = (n__ if (n__ := y.deep + 1) <= 4294967295 else over__())
    before = size__3(y.lines)
    within__1(y, steps, vars_)
    if (size__3(y.lines) == before):
        say__5(y, b'pass')
    y.deep = (n__ if 0 <= (n__ := y.deep - 1) else over__())


# memory.sk:53
def all__79(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:114
def at__85(v, i):
    return (s__535 := all__97(v)).a[s__535.o + (n__ if (n__ := i) < s__535.n else outside__(n__, s__535.n))]


# memory.sk:52
def size__58(v):
    return v.count


# map.sk:118
def grow__48(m):
    count = max__1((n__ if (n__ := size__26(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__2(m.slots, count)
    for i in range(size__58(m.entries)):
        slot__12(m, at__85(m.entries, i).hash_, i)


# map.sk:128
def slot__12(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__9(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__9(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())


# memory.sk:86
def pushBack__44(v, item):
    grow__62(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__536 = item.copy__()
    (s__537 := array__(v.items.a)).a[s__537.o + (n__ if (n__ := v.count) < s__537.n else outside__(n__, s__537.n))].set__(t__536)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


class Types__1(Thing__):
    __slots__ = ('of',)
    things__ = {'of': 0}

    def __init__(self, of=None):
        self.of = Vec__2() if of is None else of

    def copy__(self):
        return Types__1(self.of.copy__())

    def set__(self, x):
        self.of.set__(x.of)


# check.sk:1211
def takesOfC__1(what):
    all_ = Types__1()
    for param in each__30(must__1(what, b'params').of):
        pushBack__2(all_.of, typeOfC__1(at__71(param.of, 1).v))
    return all_


# names.sk:148
def has__13(j, key):
    return (get__17(j, key) is not None)


# map.sk:73
def which__19(m, key):
    if (not (size__26(m.slots) != 0)):
        return None
    h = hash__1(key)
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__48(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__48(m.slots, at).v - 1) else over__())
        e = at__28(m.entries, i)
        if ((e.hash_ == h) and same__2(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


# names.sk:339
def structOfC__2(name):
    return compound__1(5, filled__3(b'c.%', all__2(name)), array__([]))


# names.sk:399
def countOf__1(j):
    if (j.kind == 1):
        return count__1(j)
    return 0


# types.sk:205
def functionOfC__2(result, takes, any_):
    t = Type__1(kind=11, name=text__1(b'c.fn'), count=(1 if any_ else 0))
    pushBack__2(t.of, result)
    append__5(t.of, takes)
    return theOne__1(t)


# map.sk:110
def find__17(m, key):
    got__538 = which__19(m, key)
    if got__538 is None:
        return None
    i = got__538
    return Field__(at__97(m.entries, i), 'value')


# map.sk:139
def add__21(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__38(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__26(m.slots) * 3) <= 4294967295 else over__())):
        grow__63(m)
    slot__16(m, e.hash_, size__38(m.entries))
    pushBack__55(m.entries, e.copy__())


# memory.sk:58
def grow__49(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resize__(v.items, room, None)


# cpp.sk:133
def named__7(w, name):
    w.count = (n__ if (n__ := w.count + 1) <= 4294967295 else over__())
    return filled__1(b'%__%', array__([name, said__1(num__1(w.count))]))


# cpp.sk:108
def say__12(w, what):
    b = Vec__1()
    for unread__539 in range(w.deep):
        append__2(b, b'    ')
    append__6(b, what)
    pushBack__3(w.lines, text__2(all__1(b)))


# cpp.sk:90
def base__1(f):
    if (f.kind != 1):
        return f
    got__540 = f.around
    if got__540 is None:
        fatal__1(b'shiton: a loop in no function')
    around = got__540
    return base__1(around)


# cpp.sk:1376
def leaving__1(w, value):
    frame = w.frame
    base_ = base__1(frame)
    if (frame is base_):
        if (of := value) is not None:
            return filled__1(b'return %;', array__([of]))
        return text__1(b'return;')
    frame.left = True
    if (of := value) is not None:
        base_.kept = True
        return filled__1(b'{ ret__.put(%); % = 1; return true; }', array__([of, frame.out]))
    return filled__1(b'{ % = 1; return true; }', array__([frame.out]))


# cpp.sk:990
def zeros__1(w):
    result = base__1(w.frame).result
    if (result is nothing__1()):
        return None
    t = typed__1(w, result)
    form = (b'static_cast<%>(nullptr)' if ends__1(all__2(t), bytesOf__(b'*')) else b'%{}')
    return filled__1(form, array__([t]))


# core.sk:96
def each__33(s):
    for i in range(s.n):
        yield s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))]


# memory.sk:53
def all__80(v):
    return part__(array__(v.items.a), 0, v.count)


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


# names.sk:535
def hasBits__1(l, name):
    for x in each__11(l.bits):
        if same__2(x, name):
            return True
    return False


# cpp.sk:365
def reaches__1(p, t):
    if (known_ := get__7(p.reached, t)) is not None:
        return known_
    seen = Map__9()
    todo = Vec__2()
    put__12(seen, t, True)
    pushBack__2(todo, t)
    is_ = False
    while ((size__15(todo) != 0) and (not is_)):
        got__541 = pop__8(todo)
        if got__541 is None:
            fatal__1(b'shiton: nothing to look at')
        of = got__541
        is_ = closes__1(p, of)
        while True:
            if (of.kind == 5):
                gives__542 = fieldsOf__1(p, of).types
                break
            else:
                gives__542 = of.of
                break
            break
        more = gives__542
        if (of.kind != 11):
            for x in each__9(more):
                if (not has__3(seen, x)):
                    put__12(seen, x, True)
                    pushBack__2(todo, x)
    put__12(p.reached, t, is_)
    return is_


# core.sk:81
def all__81(s):
    return s


# cpp.sk:954
def flight__1(w, was):
    base_ = base__1(w.frame)
    while True:
        if base_.throws_:
            gives__543 = leaving__1(w, text__1(b'sk::Fail{1}'))
            break
        else:
            gives__543 = leaving__1(w, zeros__1(w))
            break
        break
    end = gives__543
    if (not base_.lands):
        return end
    mine = base_.mine
    thrown = raised__1(w, text__1(b'e__'))
    return filled__2(array__([b'{ if (%) { const i32 e__ = %; % = 0; thrown__ = %; % } % }']), array__([mine, mine, mine, was, thrown, end]))


class Vec__63(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__63(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# cpp.sk:504
def valueOf__2(t, of):
    return filled__1((b'%' if isNullable__1(to__1(t)) else b'%.value'), array__([of]))


# cpp.sk:1406
def keep__1(w, x, of):
    if ((not is__2(x.name, b'_')) or isOwner__1(w.p, x.t)):
        local__3(w, x, of)


# memory.sk:52
def size__59(v):
    return v.count


# memory.sk:52
def size__60(v):
    return v.count


# memory.sk:99
def pop__5(v):
    if (not (v.count != 0)):
        return None
    v.count = (n__ if 0 <= (n__ := v.count - 1) else over__())
    return (s__544 := array__(v.items.a)).a[s__544.o + (n__ if (n__ := v.count) < s__544.n else outside__(n__, s__544.n))]


# cpp.sk:1616
def over__2(w):
    frame = w.frame
    if (frame.kind == 1):
        frame.left = True
        return filled__1(b'{ % = 1; return true; }', array__([frame.out]))
    return text__1((b'return ret__.value;' if frame.kept else b'return;'))


# memory.sk:114
def at__86(v, i):
    return item__(all__98(v), i)


# cpp.sk:1627
def off__1(w, label):
    frame = w.frame
    if (label.home is frame):
        got__545 = label.called
        if got__545 is None:
            fatal__1(b'shiton: a break of no block')
        name = got__545
        return filled__1(b'goto %;', array__([name]))
    at = 0
    while ((at < size__60(frame.breaks)) and (at__86(frame.breaks, at).v is not label)):
        at = (n__ if (n__ := at + 1) <= 4294967295 else over__())
    if (at == size__60(frame.breaks)):
        pushBack__56(frame.breaks, label)
    return filled__1(b'{ % = %; return true; }', array__([frame.out, said__1(num__1((n__ if (n__ := at + 2) <= 4294967295 else over__())))]))


# cpp.sk:1456
def gives__1(w, to_, v):
    of = cpp__1(w, v)
    if isOwner__1(w.p, v.t):
        say__9(w, b'sk::give(%, &%);', array__([of, to_]))
    else:
        say__9(w, b'% = %;', array__([to_, of]))


# cpp.sk:1396
def done__1(w):
    ok = None
    if base__1(w.frame).throws_:
        ok = text__1(b'Ok{}')
    return leaving__1(w, ok)


# cpp.sk:1412
def local__3(w, x, of):
    name = nameOf__2(w, x)
    form = (b'[[maybe_unused]] % %%;' if is__2(x.name, b'_') else b'% %%;')
    while True:
        if (v := of) is not None:
            gives__546 = filled__1(b' = %', array__([v]))
            break
        else:
            gives__546 = text__1(b'{}')
            break
        break
    value = gives__546
    say__9(w, form, array__([typed__1(w, x.t), name, value]))
    if isOwner__1(w.p, x.t):
        say__9(w, b'sk::Ending %{%};', array__([named__6(w, b'ends'), name]))


# memory.sk:113
def at__87(v, i):
    return (s__547 := all__99(v)).a[s__547.o + (n__ if (n__ := i) < s__547.n else outside__(n__, s__547.n))]


# map.sk:49
def same__6(a, b):
    return (a == b)


# memory.sk:114
def at__88(v, i):
    return (s__548 := all__100(v)).a[s__548.o + (n__ if (n__ := i) < s__548.n else outside__(n__, s__548.n))]


# memory.sk:52
def size__61(v):
    return v.count


# map.sk:118
def grow__50(m):
    count = max__1((n__ if (n__ := size__26(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__2(m.slots, count)
    for i in range(size__61(m.entries)):
        slot__13(m, at__88(m.entries, i).hash_, i)


# map.sk:128
def slot__13(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__9(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__9(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())


# memory.sk:86
def pushBack__45(v, item):
    grow__64(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__549 = item.copy__()
    (s__550 := array__(v.items.a)).a[s__550.o + (n__ if (n__ := v.count) < s__550.n else outside__(n__, s__550.n))].set__(t__549)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# memory.sk:53
def all__82(v):
    return part__(array__(v.items.a), 0, v.count)


# names.sk:30
def json__2(of):
    r = JsonReader__1(of, 0)
    return read__2(r)


# names.sk:134
def get__17(j, key):
    for i in range(size__3(j.keys)):
        if is__2(at__23(j.keys, i).v, key):
            return at__71(j.of, i).v
    return None


class Vec__64(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__64(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# memory.sk:53
def all__83(v):
    return part__(array__(v.items.a), 0, v.count)


# map.sk:95
def get__18(m, key):
    got__551 = which__9(m, key)
    if got__551 is None:
        return None
    i = got__551
    return at__39(m.entries, i).value


# memory.sk:54
def all__84(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:58
def grow__51(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Keyed__11(), Keyed__11.copy__)


# memory.sk:53
def all__85(v):
    return part__(array__(v.items.a), 0, v.count)


# go.sk:81
def no__1(at, what, of):
    return error__8(at, filled__3(b'the Go has no %', all__2(filled__1(what, array__([of])))))


# memory.sk:114
def at__89(v, i):
    return (s__552 := all__101(v)).a[s__552.o + (n__ if (n__ := i) < s__552.n else outside__(n__, s__552.n))]


# memory.sk:52
def size__62(v):
    return v.count


# map.sk:118
def grow__52(m):
    count = max__1((n__ if (n__ := size__26(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__2(m.slots, count)
    for i in range(size__62(m.entries)):
        slot__14(m, at__89(m.entries, i).hash_, i)


# map.sk:128
def slot__14(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__9(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__9(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())


# memory.sk:86
def pushBack__46(v, item):
    grow__65(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__553 = item.copy__()
    (s__554 := array__(v.items.a)).a[s__554.o + (n__ if (n__ := v.count) < s__554.n else outside__(n__, s__554.n))].set__(t__553)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# go.sk:1439
def does__38(g, s):
    got__555 = s.named
    if got__555 is None:
        say__1(g, b'if % {', go__1(g, s.test))
        under__3(g, all__56(s.then), array__([]))
        otherwise__1(g, s)
        return
    x = got__555
    of = go__1(g, s.test)
    name = target__3(g, x)
    if (isNil__1(s.test.t) and (not is__2(name, b'_'))):
        say__8(g, b'if % := %; % != nil {', array__([name, of, name]))
    else:
        got = named__3(g, b'got')
        form = (b'if % := %; % != nil {' if isNil__1(s.test.t) else b'if % := %; %.ok {')
        say__8(g, form, array__([got, of, got]))
        form = (b'\t% = %.v' if is__2(name, b'_') else b'\t% := %.v')
        if (not isNil__1(s.test.t)):
            say__8(g, form, array__([name, got]))
    under__3(g, all__56(s.then), array__([x]))
    otherwise__1(g, s)


# go.sk:1476
def does__39(g, s):
    two = several__3(g, array__([s.low, s.high]))
    name = target__3(g, s.named)
    if is__2(name, b'_'):
        name = named__3(g, b'i')
    high = at__6(two.of, 1).v
    if (not isFixed__1(s.high)):
        end = named__3(g, b'end')
        say__8(g, b'for %, % := %, %; % < %; %++ {', array__([name, end, at__6(two.of, 0).v, high, name, end, name]))
    else:
        say__8(g, b'for % := %; % < %; %++ {', array__([name, at__6(two.of, 0).v, name, high, name]))
    under__3(g, all__56(s.body), array__([s.named]))
    say__2(g, b'}')


# go.sk:1498
def does__40(g, s):
    of = go__1(g, s.of)
    if s.of.throws_:
        raised__3(g)
    if (size__39(s.named) == 1):
        name = target__3(g, at__47(s.named, 0).v)
        if is__2(name, b'_'):
            say__1(g, b'for range % {', of)
        else:
            say__8(g, b'for % := range % {', array__([name, of]))
    else:
        got = named__3(g, b'got')
        say__8(g, b'for % := range % {', array__([got, of]))
        say__1(g, b'\t_ = %', got)
        for i in range(size__39(s.named)):
            name = target__3(g, at__47(s.named, i).v)
            if (not is__2(name, b'_')):
                say__8(g, b'\t% := %.a%', array__([name, got, said__1(num__1(i))]))
    under__3(g, all__56(s.body), all__55(s.named))
    say__2(g, b'}')


# go.sk:1526
def does__41(g, s):
    got__556 = s.test
    if got__556 is None:
        say__2(g, b'for {')
        under__3(g, all__56(s.body), array__([]))
        say__2(g, b'}')
        return
    test = got__556
    g.deep = (n__ if (n__ := g.deep + 1) <= 4294967295 else over__())
    of = piece__1(g, test)
    g.deep = (n__ if 0 <= (n__ := g.deep - 1) else over__())
    last = is__2(s.word, b'do')
    if ((not last) and (not (size__3(of.lines) != 0))):
        say__1(g, b'for % {', of.text)
        under__3(g, all__56(s.body), array__([]))
        say__2(g, b'}')
        return
    say__2(g, b'for {')
    if last:
        under__3(g, all__56(s.body), array__([]))
    append__8(g.lines, all__6(of.lines))
    say__1(g, b'\tif !% {', of.text)
    say__2(g, b'\t\tbreak')
    say__2(g, b'\t}')
    if (not last):
        under__3(g, all__56(s.body), array__([]))
    say__2(g, b'}')


# go.sk:1560
def does__42(g, s):
    say__2(g, b'{')
    under__3(g, all__56(s.body), array__([]))
    say__2(g, b'}')
    steps__3(g, all__56(s.steps))


# go.sk:1567
def does__43(g, s):
    blockOf__2(g, s)


# go.sk:1587
def does__44(g, s):
    label = s.label
    if (v := s.value) is not None:
        if (into := label.into) is not None:
            if (t := label.t) is not None:
                while True:
                    if isNumber__1(v):
                        gives__557 = numbered__1(v, t)
                        break
                    else:
                        gives__557 = v
                        break
                    break
                of = gives__557
                say__8(g, b'% = %', array__([into, go__1(g, of)]))
    got__558 = label.called
    if got__558 is None:
        fatal__1(b'shiton: a break of no block')
    name = got__558
    say__1(g, b'break %', name)


# go.sk:1602
def does__45(g, s):
    say__1(g, b'if !yield__(%) {', go__1(g, s.value))
    say__2(g, b'\treturn')
    say__2(g, b'}')


# go.sk:1608
def does__46(g, s):
    if (v := s.value) is not None:
        say__1(g, b'return %', go__1(g, v))
    else:
        say__2(g, b'return')


# go.sk:1615
def does__47(g, s):
    if ((s.value.t is nothing__1()) or (s.value.t.kind == 18)):
        say__7(g, go__1(g, s.value))
        say__2(g, b'return')
    else:
        say__1(g, b'return %', go__1(g, s.value))


# go.sk:1623
def does__48(g, s):
    raised__3(g)
    say__1(g, b'panic(thrown__{%})', go__1(g, s.value))


# go.sk:1354
def does__49(g, s):
    x = s.named
    pushBack__13(g.fresh, x)
    if (v := s.value) is not None:
        of = go__1(g, v)
        name = target__3(g, x)
        say__8(g, (b'% = %' if is__2(name, b'_') else b'% := %'), array__([name, of]))
    else:
        say__8(g, b'var % %', array__([target__3(g, x), goType__1(g, x.t)]))
    if (x.t.kind == 9):
        say__1(g, b'_ = %', local__1(g, x))


# go.sk:1370
def does__50(g, s):
    got = kept__2(g, go__1(g, s.value))
    for i in range(size__39(s.named)):
        x = at__47(s.named, i).v
        name = target__3(g, x)
        if (not is__2(name, b'_')):
            say__8(g, b'% := %.a%', array__([name, got, said__1(num__1(i))]))
        pushBack__13(g.fresh, x)


# go.sk:1384
def does__51(g, s):
    place = s.to
    ends_ = ends__2(g.p, place.t)
    v = go__1(g, s.value)
    to_ = piece__1(g, place)
    if (((ends_ or ((size__3(to_.lines) != 0) and (not isFixed__1(s.value)))) or ((not isQuiet__1(place)) and (not isStill__1(s.value)))) or ((not isQuiet__1(s.value)) and (not isStillThere__1(place)))):
        v = kept__2(g, v)
    append__8(g.lines, all__6(to_.lines))
    if ends_:
        say__8(g, b'%(&%)', array__([ender__1(g, place.t), to_.text]))
    say__8(g, b'% = %', array__([to_.text, v]))


# go.sk:1406
def does__52(g, s):
    place = s.to
    by = go__1(g, s.value)
    if (not isQuiet__1(s.value)):
        by = kept__2(g, by)
    to_ = piece__1(g, place)
    if ((size__3(to_.lines) != 0) and (not isFixed__1(s.value))):
        by = kept__2(g, by)
    append__8(g.lines, all__6(to_.lines))
    name = to_.text
    if ((not isQuiet__1(place)) or (asVIndex__1(place.is_) is not None)):
        name = filled__1(b'(*%)', array__([kept__2(g, filled__1(b'&%', array__([name])))]))
    say__8(g, b'% = %', array__([name, worked__2(g, s.op, place.t, name, by, s.value)]))


# go.sk:1427
def does__53(g, s):
    t = s.value.t
    of = go__1(g, s.value)
    if ((t is nothing__1()) or (t.kind == 18)):
        say__7(g, of)
    elif ends__2(g.p, t):
        say__8(g, b'%(&%)', array__([ender__1(g, t), kept__2(g, of)]))
    else:
        say__1(g, b'_ = %', of)


# go.sk:1629
def does__54(g, s):
    v = s.value
    got = named__3(g, b'got')
    got__559 = asVGot__1(s.got.is_)
    if got__559 is None:
        fatal__1(b'shiton: an else of nothing')
    told = got__559
    told.text = got
    vars_ = Vec__21()
    if (not v.throws_):
        say__8(g, b'% := %', array__([got, go__1(g, v)]))
        say__1(g, (b'if % == nil {' if isNil__1(v.t) else b'if !%.ok {'), got)
        if (not isNil__1(v.t)):
            told.text = filled__1(b'%.v', array__([got]))
    else:
        all_ = several__3(g, all__57(v.of))
        for i in range(size__45(v.of)):
            if (not isQuiet__1(at__68(v.of, i).v)):
                at__6(all_.of, i).v = kept__2(g, at__6(all_.of, i).v)
        error = text__1(b'_')
        if (x := s.error) is not None:
            error = target__3(g, x)
            pushBack__13(vars_, x)
        call_ = called__4(g, v, all__6(all_.of))
        failed = named__3(g, b'failed')
        if ((v.t is nothing__1()) or (v.t.kind == 18)):
            say__8(g, b'%, % := tryNothing__(func() { % })', array__([error, failed, call_]))
        else:
            unread = (isNone__1(copy__5(s.then)) and (not ends__2(g.p, v.t)))
            say__8(g, b'%, %, % := try__(func() % { return % })', array__([(text__1(b'_') if unread else got), error, failed, goType__1(g, v.t), call_]))
        say__1(g, b'if % {', failed)
    under__3(g, all__56(s.body), all__17(vars_))
    say__2(g, b'}')
    if (then := copy__5(s.then)) is not None:
        does__37(g, then)
    elif ends__2(g.p, v.t):
        say__8(g, b'%(&%)', array__([ender__1(g, v.t), got]))


# memory.sk:58
def grow__53(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Param__1(), Param__1.copy__)


# parse.sk:900
def statement__1(p, chained):
    at = now__1(p)
    if takes__2(p, b'if'):
        return condition__1(p, at, chained)
    if takes__2(p, b'for'):
        body = Body__1()
        head_ = through__2(p, body)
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
        ends__3(p)
        return asStep__1(Loop__1(word=at.text, test=test.copy__(), body=body, close=close), at, at)
    if takes__2(p, b'step'):
        steps = stepping__1(p)
        body = under__1(p, False, False)
        return asStep__2(Stepping__1(steps=taken__(steps, Vec__59(), 0), body=body), at, at)
    if takes__2(p, b'block'):
        name = name__1(p).text
        return asStep__3(Block__1(name=name, body=within__3(p, name, False)), at, at)
    if takes__2(p, b'break'):
        return leaving__2(p, at)
    if takes__2(p, b'yield'):
        return asStep__4(Yield__1(value=apart__3(p, at)), at, at)
    if takes__2(p, b'return'):
        of = None
        if over__1(p):
            ends__3(p)
        else:
            of = apart__3(p, at)
        return asStep__5(Return__1(value=copy__1(of)), at, at)
    if takes__2(p, b'tail'):
        of = expression__1(p)
        ends__3(p)
        if (not (asCall__1(of) is not None)):
            raise Error__(error__2(at, b'tail is of a call'))
        return asStep__6(Tail__1(value=of.copy__()), at, at)
    if takes__2(p, b'throw'):
        of = expression__1(p)
        ends__3(p)
        return asStep__7(Throw__1(value=of.copy__()), at, at)
    if (((at.kind == 1) and says__1(ahead__1(p, 1), b':')) and (ahead__1(p, 2).kind != 10)):
        name = name__1(p)
        need__1(p, b':')
        of = shape__1(p)
        value = None
        if takes__2(p, b'='):
            value = value__4(p)
        return otherwise__2(p, asStep__8(Local__1(name=name, of=of.copy__(), value=copy__1(value)), name, at), (value is not None))
    left = given__5(p, expression__1(p))
    if (sees__1(p, b',') and (not (p.inside != 0))):
        return names__2(p, left.copy__(), at)
    op = now__1(p)
    if (ended__2(p) or (not isAssign__1(op))):
        return otherwise__2(p, asStep__9(Say__1(value=left.copy__()), at, at), True)
    p.i = (n__ if (n__ := p.i + 1) <= 4294967295 else over__())
    while True:
        if is__2(op.text, b'='):
            gives__560 = value__4(p)
            break
        else:
            gives__560 = expression__2(p, 1, True)
            break
        break
    of = gives__560
    return otherwise__2(p, asStep__10(Assign__1(op=op.text, to=left.copy__(), value=of.copy__()), op, at), True)


# memory.sk:86
def pushBack__47(v, item):
    grow__66(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__561 = item.copy__()
    (s__562 := array__(v.items.a)).a[s__562.o + (n__ if (n__ := v.count) < s__562.n else outside__(n__, s__562.n))].set__(t__561)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# parse.sk:820
def isHeader__1(t):
    if ((t.kind != 1) or (not t.word)):
        return False
    for word in split__1(bytesOf__(G__.headers), 32):
        if same__4(t.text, word):
            return True
    return ((is__2(t.text, b'return') or is__2(t.text, b'yield')) or is__2(t.text, b'tail'))


# memory.sk:58
def grow__54(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Slot__1(), Slot__1.copy__)


# tree.sk:254
def asExpr__3(is_, at):
    return Expr__1(is_, at)


# parse.sk:391
def unary__1(p, gives):
    at = now__1(p)
    if (((takes__2(p, b'-') or takes__2(p, b'~')) or takes__2(p, b'*')) or takes__2(p, b'&')):
        return asExpr__3(Unary__1(op=at.text, of=unary__1(p, gives)), at)
    if takes__2(p, b'block'):
        if (not gives):
            raise Error__(error__9(at, b'no block is here: one that gives a value is the last %', b'of what something is given, x = a + block:'))
        return giving__1(p, at)
    return postfix__1(p, primary__1(p))


# parse.sk:387
def touch__1(a, b):
    return ((a.line == b.line) and ((n__ if (n__ := a.column + 1) <= 4294967295 else over__()) == b.column))


# tree.sk:246
def asExpr__4(is_, at):
    return Expr__1(is_, at)


# memory.sk:58
def grow__55(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Shape__1(), Shape__1.copy__)


# memory.sk:54
def all__86(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:52
def size__63(v):
    return v.count


# tree.sk:318
def asExpr__5(is_, at):
    return Expr__1(is_, at)


class Parts__1(Thing__):
    __slots__ = ('of',)
    things__ = {'of': 0}

    def __init__(self, of=None):
        self.of = Vec__65() if of is None else of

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


# memory.sk:86
def pushBack__48(v, item):
    grow__67(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__563 = item.copy__()
    (s__564 := array__(v.items.a)).a[s__564.o + (n__ if (n__ := v.count) < s__564.n else outside__(n__, s__564.n))].set__(t__563)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# tree.sk:310
def asExpr__6(is_, at):
    return Expr__1(is_, at)


# memory.sk:86
def pushBack__49(v, item):
    grow__68(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__565 = item.copy__()
    (s__566 := array__(v.items.a)).a[s__566.o + (n__ if (n__ := v.count) < s__566.n else outside__(n__, s__566.n))].set__(t__565)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# memory.sk:58
def grow__56(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resize__(v.items, room, None)


class Return__1(Thing__):
    __slots__ = ('value',)
    things__ = {}

    def __init__(self, value=None):
        self.value = value

    def copy__(self):
        return Return__1(copy__1(self.value))

    def set__(self, x):
        self.value = x.value


class Tail__1(Thing__):
    __slots__ = ('value',)
    things__ = {'value': 0}

    def __init__(self, value=None):
        self.value = Expr__1() if value is None else value

    def copy__(self):
        return Tail__1(self.value.copy__())

    def set__(self, x):
        self.value.set__(x.value)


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


class Throw__1(Thing__):
    __slots__ = ('value',)
    things__ = {'value': 0}

    def __init__(self, value=None):
        self.value = Expr__1() if value is None else value

    def copy__(self):
        return Throw__1(self.value.copy__())

    def set__(self, x):
        self.value.set__(x.value)


class If__1(Thing__):
    __slots__ = ('name', 'test', 'body', 'other', 'otherwise',)
    things__ = {'test': 0}

    def __init__(self, name=None, test=None, body=None, other=None, otherwise=None):
        self.name = name
        self.test = Expr__1() if test is None else test
        self.body = body
        self.other = other
        self.otherwise = otherwise

    def copy__(self):
        return If__1(self.name, self.test.copy__(), self.body, self.other, self.otherwise)

    def set__(self, x):
        self.name = x.name
        self.test.set__(x.test)
        self.body = x.body
        self.other = x.other
        self.otherwise = x.otherwise


class For__1(Thing__):
    __slots__ = ('names', 'of', 'high', 'body',)
    things__ = {'names': 0, 'of': 0}

    def __init__(self, names=None, of=None, high=None, body=None):
        self.names = Vec__25() if names is None else names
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


class Stepping__1(Thing__):
    __slots__ = ('steps', 'body',)
    things__ = {'steps': 0}

    def __init__(self, steps=None, body=None):
        self.steps = Vec__59() if steps is None else steps
        self.body = body

    def copy__(self):
        return Stepping__1(self.steps.copy__(), self.body)

    def set__(self, x):
        self.steps.set__(x.steps)
        self.body = x.body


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


# style.sk:447
def names__1(o, names):
    for i in range(size__11(names)):
        add__5(o, (b'' if (i == 0) else b', '))
        add__4(o, at__31(names, i).v.text)


# style.sk:358
def block___2(o, name):
    add__5(o, b'block')
    if (all__2(name).n != 0):
        add__5(o, b' ')
        add__4(o, name)


# memory.sk:114
def at__90(v, i):
    return (s__567 := all__102(v)).a[s__567.o + (n__ if (n__ := i) < s__567.n else outside__(n__, s__567.n))]


# style.sk:440
def stepped__1(o, s):
    simple__1(o, s)
    if (value := valueOf__1(s)) is not None:
        whole__1(o, value)


# style.sk:598
def simple__2(unread__568, unread__569):
    return


# style.sk:599
def simple__3(unread__570, unread__571):
    return


# style.sk:600
def simple__4(unread__572, unread__573):
    return


# style.sk:601
def simple__5(unread__574, unread__575):
    return


# style.sk:602
def simple__6(unread__576, unread__577):
    return


# style.sk:554
def simple__7(o, s):
    add__5(o, b'break')
    if (all__2(s.name).n != 0):
        add__5(o, b' ')
        add__4(o, s.name)
    if (s.value is not None):
        add__5(o, b' ')


# style.sk:551
def simple__8(o, unread__578):
    add__5(o, b'yield ')


# style.sk:547
def simple__9(o, s):
    add__5(o, (b'return' if (s.value is None) else b'return '))


# style.sk:565
def simple__10(o, s):
    add__5(o, b'tail ')
    whole__1(o, s.value)


# style.sk:570
def simple__11(o, s):
    add__5(o, b'throw ')
    whole__1(o, s.value)


# style.sk:575
def simple__12(o, s):
    add__4(o, s.name.text)
    add__5(o, b': ')
    add__4(o, typed__2(s.of))
    if (s.value is not None):
        add__5(o, b' = ')


# style.sk:584
def simple__13(o, s):
    names__1(o, s.names)
    add__5(o, b' = ')


# style.sk:589
def simple__14(o, s):
    express__1(o, s.to)
    add__5(o, b' ')
    add__4(o, s.op)
    add__5(o, b' ')


# style.sk:596
def simple__15(unread__579, unread__580):
    return


# style.sk:603
def simple__16(unread__581, unread__582):
    return


# style.sk:597
def simple__17(unread__583, unread__584):
    return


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


class Names__1(Thing__):
    __slots__ = ('names', 'value',)
    things__ = {'names': 0, 'value': 0}

    def __init__(self, names=None, value=None):
        self.names = Vec__25() if names is None else names
        self.value = Expr__1() if value is None else value

    def copy__(self):
        return Names__1(self.names.copy__(), self.value.copy__())

    def set__(self, x):
        self.names.set__(x.names)
        self.value.set__(x.value)


class Say__1(Thing__):
    __slots__ = ('value',)
    things__ = {'value': 0}

    def __init__(self, value=None):
        self.value = Expr__1() if value is None else value

    def copy__(self):
        return Say__1(self.value.copy__())

    def set__(self, x):
        self.value.set__(x.value)


# memory.sk:53
def all__87(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:150
def clear__4(v):
    resize__(v.items, 0, 0)
    v.count = 0


# style.sk:1132
def isTall__1(s, depth):
    if (bodyOf__2(s) is None):
        return False
    all_ = Vec__27()
    links__2(all_, s, False)
    return ((at__34(all_, 0).v.open_ is not None) or isUnder__1(at__34(all_, (n__ if 0 <= (n__ := fit__1(all_, depth) - 1) else over__())).v))


# style.sk:1020
def lastLine__1(b):
    s = at__40(b.steps, (n__ if 0 <= (n__ := size__29(b.steps) - 1) else over__())).copy__()
    all_ = Vec__27()
    links__2(all_, s, False)
    return lastLine__4(all_, s.first.line)


# memory.sk:117
def each__34(v):
    for i in range(size__64(v)):
        yield at__91(v, i).copy__()


# memory.sk:52
def size__64(v):
    return v.count


# memory.sk:113
def at__91(v, i):
    return (s__585 := all__103(v)).a[s__585.o + (n__ if (n__ := i) < s__585.n else outside__(n__, s__585.n))]


# style.sk:1027
def lastLine__2(p):
    part = at__91(p.of, (n__ if 0 <= (n__ := size__64(p.of) - 1) else over__())).copy__()
    all_ = Vec__27()
    links__1(all_, part.value, False)
    return lastLine__4(all_, part.first.line)


# parse.sk:625
def first__1(e):
    if (binary := asBinary__1(e)) is not None:
        return first__1(binary.left)
    if (field := asField__1(e)) is not None:
        return first__1(field.of)
    if (index := asIndex__1(e)) is not None:
        return first__1(index.of)
    if (call := asCall__1(e)) is not None:
        if (on := copy__1(call.on)) is not None:
            return first__1(on)
    return e.at


# style.sk:1034
def lastLine__3(a):
    e = at__50(a.of, (n__ if 0 <= (n__ := size__41(a.of) - 1) else over__())).copy__()
    all_ = Vec__27()
    links__1(all_, e, False)
    return lastLine__4(all_, first__1(e).line)


# style.sk:252
def bindsOf__1(op):
    got__586 = get__8(G__.known, op)
    if got__586 is None:
        return 0
    binds = got__586
    return binds


# memory.sk:53
def all__88(v):
    return part__(array__(v.items.a), 0, v.count)


# style.sk:81
def fits__1(o, from_, most):
    room = most
    deep = 0
    flat = True
    for i in range(from_, size__55(o)):
        p = at__75(o, i).copy__()
        if (p.kind == 5):
            deep = (n__ if -2147483648 <= (n__ := deep + 1) <= 2147483647 else over__())
        elif (p.kind == 6):
            deep = (n__ if -2147483648 <= (n__ := deep - (1 if flat else 0)) <= 2147483647 else over__())
            flat = (flat and (deep > 0))
        elif ((p.kind == 1) and (not flat)):
            return True
        elif ((not flat) or (p.kind != 2)):
            count = width__1(all__2(p.text))
            if (count > room):
                return False
            room = (n__ if 0 <= (n__ := room - count) else over__())
    return True


# map.sk:73
def which__20(m, key):
    if (not (size__26(m.slots) != 0)):
        return None
    h = hash__3(key)
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__48(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__48(m.slots, at).v - 1) else over__())
        e = at__66(m.entries, i)
        if ((e.hash_ == h) and same__4(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


# memory.sk:58
def grow__57(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Comment__1(), Comment__1.copy__)


# check.sk:912
def truth__1(v):
    some__1(v)
    if (v.t is boolean__1()):
        return v
    if ((v.t.kind == 0) or (v.t.kind == 7)):
        made = with__1(asValue__26(VTruth__1(), boolean__1(), v.at), v)
        if (n := copy__2(v.known)) is not None:
            made.known = num__3((not isZero__1(n.copy__())))
        return made
    raise Error__(error__3(v.at, b'a condition is a bool, a number or what may be none, not %', article__2(v.t)))


# program.sk:155
def asValue__6(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# check.sk:2044
def comparison__1(k, op, a, b, at):
    if (isNumeric__1(a.t) and isNumeric__1(b.t)):
        two = peers__1(k, a, b, at)
        if (x := copy__2(two.a.known)) is not None:
            if (y := copy__2(two.b.known)) is not None:
                return constant__1(num__3(isRight__1(op, x.copy__(), y.copy__())), boolean__1(), at)
        made = asValue__27(VCompare__1(op=op), boolean__1(), at)
        return with__1(with__1(made, concrete__1(k, two.a)), concrete__1(k, two.b))
    if (is__2(op, b'==') or is__2(op, b'!=')):
        s = there__1(a.t)
        t = there__1(b.t)
        nulls = (((((s.kind == 14) or (t.kind == 14)) and (s is not t)) and ((a.t.kind == 7) or (a.t.kind == 14))) and ((b.t.kind == 7) or (b.t.kind == 14)))
        pointers = (((s.kind == 6) and (t.kind == 6)) and (to__1(s) is to__1(t)))
        if (((pointers or nulls) or ((s is t) and isFnOfC__1(s))) or ((a.t is boolean__1()) and (b.t is boolean__1()))):
            return with__1(with__1(asValue__27(VCompare__1(op=op), boolean__1(), at), a), b)
    raise Error__(error__4(at, b'no % of % and %', array__([op, article__2(a.t), article__2(b.t)])))


# program.sk:155
def asValue__7(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# check.sk:1911
def numeric__1(v, at):
    some__1(v)
    if (not isNumeric__1(v.t)):
        raise Error__(error__3(at, b'this is of numbers, not of %', article__2(v.t)))
    return v


# check.sk:2025
def shift__1(k, op, a, b, at):
    if (x := copy__2(a.known)) is not None:
        if (y := copy__2(b.known)) is not None:
            return worked__1(at, a.t, folded__1(op, x.copy__(), y.copy__(), at, typeKnown__1(a.t)))
    if isNumber__1(a):
        raise Error__(error__2(a.at, b'which type is shifted? Say it, u32(...)'))
    if (y := copy__2(b.known)) is not None:
        if (y.below or (y.size >= a.t.count)):
            raise Error__(error__4(at, b'a shift by % of a %', array__([said__1(y.copy__()), said__5(a.t)])))
    return with__1(with__1(asValue__7(VBinary__1(op=op), a.t, at), a), concrete__1(k, b))


# check.sk:1943
def peers__1(k, a, b, at):
    numeric__1(a, at)
    numeric__1(b, at)
    s = a.t
    t = b.t
    if (s is t):
        return Pair__1(a, b)
    if (isNumber__1(a) and (not suits__1(a, t))):
        raise Error__(error__3(a.at, b'%, which it is with here', misfit__1(k, a, t)))
    if (isNumber__1(b) and (not suits__1(b, s))):
        raise Error__(error__3(b.at, b'%, which it is with here', misfit__1(k, b, s)))
    to_ = (t if (isNumber__1(a) or ((not isNumber__1(b)) and widens__1(s, t))) else s)
    if ((not isNumber__1(a)) and (not isNumber__1(b))):
        if ((not widens__1(s, to_)) or (not widens__1(t, to_))):
            raise Error__(error__6(at, array__([b'a % and a %: neither has every value of the other. Say ', b'which it is, %(...)']), array__([said__5(s), said__5(t), said__5(s)])))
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
    got__587 = copy__2(got_)
    if got__587 is None:
        raise Error__(error__2(at, b'a number too large for the compiler'))
    got = got__587
    return got.copy__()


# check.sk:1930
def worked__1(at, t, n):
    if ((t.kind == 0) and (not holds__1(t, n.copy__()))):
        raise Error__(error__4(at, b'% is no %', array__([said__1(n.copy__()), said__5(t)])))
    return constant__1(n.copy__(), t, at)


# check.sk:1922
def settled__1(k, v):
    if (isNumber__1(v) and (not (v.known is not None))):
        return concrete__1(k, v)
    return v


# check.sk:1674
def behind__2(v, at):
    if (v.t.kind == 7):
        raise Error__(error__3(at, b'this is a %, which may be none: if x = ..., or an else', said__5(v.t)))
    if (v.t.kind != 6):
        raise Error__(error__3(at, b'a * is of a pointer, not of a %', said__5(v.t)))
    if (to__1(v.t) is nothing__1()):
        raise Error__(error__3(at, b'a % is to nobody knows what: say cast<*T>(...)', said__5(v.t)))
    made = holding__1(with__1(asValue__28(VDeref__1(), to__1(v.t), at), v), v.holds)
    made.place = True
    made.changes = v.t.changes
    return made


# check.sk:1696
def address__1(v, at):
    if (not v.place):
        raise Error__(error__2(at, b'this is nowhere: name it, and then say where it is'))
    if (bits := asVBits__1(v.is_)) is not None:
        raise Error__(error__3(at, b'% is some bits: no pointer is to them', bits.name))
    made = with__1(asValue__29(VAddress__1(), pointer__1(v.t, v.changes), at), v)
    if (x := v.root) is not None:
        x.changed = True
        x.shared = True
    while True:
        if (root := v.root) is not None:
            gives__588 = both__1(v.holds, holding__2(0, root))
            break
        else:
            gives__588 = v.holds
            break
        break
    made.holds = gives__588
    return made


# program.sk:155
def asValue__8(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# numbers.sk:11
def num__3(is_):
    return Num__1(False, (1 if is_ else 0))


# numbers.sk:75
def minus__1(n):
    return signed__1((not n.below), n.size)


# numbers.sk:96
def wrapped__1(t, n):
    bits = (bitsOf__1(n.copy__()) & (18446744073709551615 >> by__((n__ if 0 <= (n__ := 64 - t.count) else over__()), 64)))
    if ((not isSigned__1(t)) or ((bits >> by__((n__ if 0 <= (n__ := t.count - 1) else over__()), 64)) == 0)):
        return num__5(bits)
    return ofBits__1(True, (bits | ((18446744073709551614 << by__((n__ if 0 <= (n__ := t.count - 1) else over__()), 64)) & 18446744073709551615)))


# program.sk:155
def asValue__9(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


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
        raise Error__(error__2(v.at, b'which type is this of? Name it, x: T = ..., before it is given'))
    return v


# program.sk:155
def asValue__10(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# program.sk:194
def heldBy__1(all_):
    got = None
    for v in each__33(all_):
        if (v.holds is not None):
            got = both__1(got, v.holds)
    return got


# memory.sk:107
def append__15(v, items):
    grow__58(v, (n__ if (n__ := v.count + items.n) <= 4294967295 else over__()))
    copy__(part__(array__(v.items.a), v.count, items.n), items)
    v.count = (n__ if (n__ := v.count + items.n) <= 4294967295 else over__())


# program.sk:155
def asValue__11(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# memory.sk:99
def pop__6(v):
    if (not (v.count != 0)):
        return None
    v.count = (n__ if 0 <= (n__ := v.count - 1) else over__())
    return (s__589 := array__(v.items.a)).a[s__589.o + (n__ if (n__ := v.count) < s__589.n else outside__(n__, s__589.n))]


# program.sk:155
def asValue__12(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# check.sk:1726
def fieldOf__1(k, of, name, at):
    some__1(of)
    while True:
        if ((of.t.kind == 6) or (of.t.kind == 7)):
            gives__590 = behind__2(of, at)
            break
        else:
            gives__590 = of
            break
        break
    v = gives__590
    t = v.t
    if (is__2(name, b'count') and (t.kind == 8)):
        return with__1(asValue__30(VCount__1(), int__1(6), at), v)
    if (is__2(name, b'count') and (t.kind == 9)):
        return constant__1(num__1(t.count), int__1(6), at)
    if (is__2(name, b'items') and ((t.kind == 8) or ((t.kind == 9) and v.place))):
        return items__1(v, at)
    while True:
        if (t.kind == 5):
            gives__591 = fieldsOf__1(k.p, t)
            break
        else:
            gives__591 = Fields__1()
            break
        break
    fields = gives__591
    got__592 = get__10(fields, name)
    if got__592 is None:
        raise Error__(error__4(at, b'a % has no %', array__([said__5(t), name])))
    to_ = got__592
    if ((not v.place) and isOwner__1(k.p, t)):
        raise Error__(error__3(at, b'a % is named before it is looked into: it is to be destroyed', said__5(t)))
    while True:
        if (layout := layout__1(k.p, t)) is not None:
            gives__593 = hasBits__1(layout, name)
            break
        else:
            gives__593 = False
            break
        break
    isBits = gives__593
    while True:
        if isBits:
            gives__594 = asValue__31(VBits__1(name=name), to_, at)
            break
        else:
            gives__594 = asValue__32(VField__1(name=name), to_, at)
            break
        break
    got = gives__594
    pushBack__41(got.of, v)
    got.place = v.place
    got.root = v.root
    got.holds = v.holds
    got.changes = (v.changes and (not isClosed__1(k.p, t, at)))
    if (((to_.kind == 9) and (not (to_.count != 0))) and v.place):
        return items__1(got, at)
    return got


# program.sk:155
def asValue__13(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# calls.sk:587
def chosen__1(k, name, at, args, on, types):
    fns = orElse__4(get__3(k.p.functions, name), Fns__1())
    one_ = choice__1(k, name, at, fns, args, on, types)
    f = one_.f
    sure__1(k, f, one_.letters, all__57(one_.values), at)
    instance = instance__1(k.p, f, one_.letters, at)
    sound__1(k.p, instance.result, at)
    if is__2(name, b'construct'):
        first = at__68(one_.values, 0).v
        while True:
            if (asVAddress__1(first.is_) is not None):
                gives__595 = at__68(first.of, 0).v
                break
            else:
                gives__595 = derefed__1(first, at)
                break
            break
        to_ = gives__595
        held = heldIn__1(k, rest__7(all__57(one_.values), 1))
        put__23(k, to_, holding__1(asValue__25(VGot__1(), nothing__1(), at), held), at)
    made = asValue__33(VCall__1(of=instance), instance.result, at)
    append__15(made.of, all__57(one_.values))
    made.throws_ = f.throws_
    made.holds = heldIn__1(k, all__57(one_.values))
    return made


# calls.sk:380
def through__1(k, v, e, at):
    if (v.t.kind == 7):
        raise Error__(error__4(at, b'% may be none: if f = %, or an else', array__([e.name, e.name])))
    if (v.t.kind != 11):
        raise Error__(error__3(at, b'a % is not called', said__5(v.t)))
    if (v.t.count != 0):
        raise Error__(error__5(at, array__([b"% takes any arguments: only a function of C's by its name is ", b'called so']), e.name))
    takes_ = takes__1(v.t)
    count = size__41(e.args.of)
    if (takes_.n != count):
        raise Error__(error__4(at, b'% takes %, not %', array__([e.name, said__1(num__1(takes_.n)), said__1(num__1(count))])))
    made = with__1(asValue__34(VThrough__1(name=e.name), to__1(v.t), at), v)
    for i in range(count):
        arg = at__92(e.args.of, i)
        pushBack__41(made.of, given__3(k, value__1(k, arg), takes_.a[takes_.o + (n__ if (n__ := i) < takes_.n else outside__(n__, takes_.n))], arg.at, False))
    made.holds = heldIn__1(k, all__57(made.of))
    made.throws_ = v.t.throws_
    return made


# calls.sk:352
def callIn__1(k, e, at):
    name = e.name
    if (size__54(e.types) != 0):
        raise Error__(error__2(at, b"what is C's is of no types"))
    if (find__18(k.p.names, name, 0, 4, at) is not None):
        v = ofC__3(k, name, at)
        if (not (asVOfC__1(v.is_) is not None)):
            return through__1(k, v, e, at)
        args = Vec__42()
        for i in range(size__41(e.args.of)):
            pushBack__41(args, some__1(value__1(k, at__92(e.args.of, i))))
        return callOfC__1(k, name, all__57(args), at)
    t = saidIn__1(k, e, at)
    if (t.kind != 5):
        raise Error__(error__3(at, b'no % is made so', said__5(t)))
    return madeOf__1(k, t.name, t, e.args, at, False)


# check.sk:1107
def nameOf__3(k, name, at):
    if begins__1(all__2(name), b'c.'):
        return ofC__3(k, name, at)
    if (x := find__11(k, name)) is not None:
        x.read = True
        for i in range(1, size__66(k.frames)):
            if (here_ := at__78(k.frames, i).v.here) is not None:
                if (x.depth <= here_.depth):
                    at__78(k.frames, i).v.near = True
                    if isFunctional__1(k.p, x.t):
                        add__15(here_.holds, holding__2(1, x))
        v = holding__1(asValue__35(VLocal__1(of=x), x.t, at), holding__2(1, x))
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
    raise Error__(error__3(at, b'nothing is named %', name))


# calls.sk:929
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


# calls.sk:1115
def casting__1(k, e, t, at):
    if (((size__41(e.args.of) != 1) or (size__54(e.types) != 0)) or ((t.kind != 0) and (t.kind != 2))):
        raise Error__(error__3(at, b'no % is made so', said__5(t)))
    v = some__1(value__1(k, at__92(e.args.of, 0)))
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


# calls.sk:191
def madeOf__1(k, name, said_, args, at, heap):
    plain_ = compound__1(5, name, array__([]))
    closed = isClosed__1(k.p, plain_, at)
    makers = makersOf__1(k.p, name)
    fns = Fns__1()
    for f in each__6(makers.of):
        if ((not f.fields) or (not closed)):
            pushBack__8(fns.of, f)
    given_ = Vec__42()
    pushBack__41(given_, asValue__40(VMade__1(of=said_), pointer__1(orElse__5(said_, plain_), True), at))
    for i in range(size__41(args.of)):
        pushBack__41(given_, some__1(value__1(k, at__50(args.of, i))))
    count = size__41(args.of)
    if (not (size__19(fns.of) != 0)):
        raise Error__(error__4(at, b'%(...) is of a construct(x: *mut %, ...), and there is none', array__([name, name])))
    first = at__98(fns.of, 0).v
    alone = ((size__19(fns.of) == 1) and first.fields)
    if (alone and (count != (n__ if 0 <= (n__ := size__15(first.params) - 1) else over__()))):
        raise Error__(error__4(at, b'% has % fields, not %', array__([name, said__1(num__1((n__ if 0 <= (n__ := size__15(first.params) - 1) else over__()))), said__1(num__1(count))])))
    values = Vec__42()
    letters = Letters__1()
    f = first
    of = None
    if (alone and ((said_ is not None) or (not (size__3(first.letters) != 0)))):
        t = orElse__5(said_, plain_)
        of = t
        fields = fieldsOf__1(k.p, t)
        for i in range(count):
            v = at__68(given_, (n__ if (n__ := i + 1) <= 4294967295 else over__())).v
            pushBack__41(values, given__1(k, v, at__22(fields.types, i).v, v.at))
    else:
        one_ = choice__1(k, name, at, fns, all__57(given_), None, array__([]))
        f = one_.f
        letters = one_.letters
        append__15(values, rest__7(all__57(one_.values), 1))
    made = orElse__5(said_, orElse__5(of, replaced__1(to__1(at__13(f.params, 0).v), letters)))
    for v in each__24(values):
        ended__3(k, made, v, v.at)
    if (not heap):
        sound__1(k.p, made, at)
    if f.fields:
        got = holding__1(asValue__41(VMake__1(), made, at), heldBy__1(all__57(values)))
        append__15(got.of, all__57(values))
        return got
    got = asValue__42(VConstruct__1(of=instance__1(k.p, f, letters, at)), made, at)
    append__15(got.of, all__57(values))
    got.throws_ = f.throws_
    got.holds = heldIn__1(k, all__57(values))
    return got


# calls.sk:344
def saidIn__1(k, e, at):
    args = Vec__44()
    append__17(args, all__88(e.types))
    shape = asShape__7(Named__1(name=e.name, args=taken__(args, Vec__44(), 0)), at)
    return typeOf__3(k.p, shape, k.letters)


# memory.sk:114
def at__92(v, i):
    return (s__596 := all__61(v)).a[s__596.o + (n__ if (n__ := i) < s__596.n else outside__(n__, s__596.n))]


# program.sk:155
def asValue__14(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# program.sk:1215
def isOpaque__1(p, t):
    if (layout := layout__1(p, t)) is not None:
        return layout.opaque
    return False


# program.sk:155
def asValue__15(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# program.sk:155
def asValue__16(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# memory.sk:86
def pushBack__50(v, item):
    grow__69(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__597 = item.copy__()
    (s__598 := array__(v.items.a)).a[s__598.o + (n__ if (n__ := v.count) < s__598.n else outside__(n__, s__598.n))].set__(t__597)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# calls.sk:111
def partsOf__2(k, parts, t, at, which, values):
    if ((t.kind != 5) and (t.kind != 9)):
        raise Error__(error__3(at, b'a % has no parts', said__5(t)))
    if isClosed__1(k.p, t, at):
        raise Error__(error__3(at, b'a % is what its file makes: nobody else knows of its memory', said__5(t)))
    while True:
        if (t.kind == 5):
            gives__599 = fieldsOf__1(k.p, t)
            break
        else:
            gives__599 = Fields__1()
            break
        break
    fields = gives__599
    for i in range(size__64(parts.of)):
        part = at__91(parts.of, i)
        one_ = Which__1(part.name, 0)
        while True:
            if (index := copy__1(part.index)) is not None:
                n = partAt__1(k, t, index, part.first)
                one_.index = n
                gives__600 = to__1(t)
                break
            else:
                got__601 = get__10(fields, part.name)
                if got__601 is None:
                    raise Error__(error__4(part.first, b'a % has no %', array__([said__5(t), part.name])))
                field = got__601
                gives__600 = field
                break
            break
        to_ = gives__600
        for x in each__40(which):
            if (same__2(x.name, one_.name) and (x.index == one_.index)):
                raise Error__(error__3(part.first, b'% is said twice', said__7(one_.copy__())))
        pushBack__50(which, one_.copy__())
        v = value__2(k, part.value, to_)
        pushBack__41(values, given__1(k, v, to_, part.value.at))
    for i in range((size__3(fields.names) if (t.kind == 5) else t.count)):
        while True:
            if (t.kind == 5):
                gives__602 = Which__1(at__23(fields.names, i).v, 0)
                break
            else:
                gives__602 = Which__1(text__1(b''), i)
                break
            break
        one_ = gives__602
        out__603 = False
        while True:
            for x in each__40(which):
                if (same__2(x.name, one_.name) and (x.index == one_.index)):
                    out__603 = True
                    break
            if out__603:
                break
            while True:
                if (t.kind == 5):
                    gives__604 = at__22(fields.types, i).v
                    break
                else:
                    gives__604 = to__1(t)
                    break
                break
            of = gives__604
            zeroed__1(k.p, of, at, filled__3(b'% is not said', all__2(said__7(one_.copy__()))))
            break


# check.sk:295
def lasts__1(k, held, depth_, at, what, t):
    lasts__2(k, held, depth_, at, what, t, size__66(k.frames))


# program.sk:155
def asValue__17(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# check.sk:475
def ended__3(k, t, v, at):
    if ((isOwner__1(k.p, t) and isFunctional__1(k.p, t)) and isFunctional__1(k.p, v.t)):
        pushBack__57(k.calls, Ending__1(t, v.holds, at))


# program.sk:155
def asValue__18(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# numbers.sk:192
def number__2(at):
    s = all__2(at.text)
    of = None
    out__605 = False
    while True:
        for name, t in each__41(G__.plain):
            if ((s.n > all__2(name).n) and ends__1(s, all__2(name))):
                of = t
                s = part__(s, 0, (n__ if 0 <= (n__ := s.n - all__2(name).n) else over__()))
                out__605 = True
                break
        if out__605:
            break
        break
    base = 10
    if ((s.n > 2) and (s.a[s.o + (n__ if (n__ := 0) < s.n else outside__(n__, s.n))] == 48)):
        while True:
            if ((s.a[s.o + (n__ if (n__ := 1) < s.n else outside__(n__, s.n))] == 120) or (s.a[s.o + (n__ if (n__ := 1) < s.n else outside__(n__, s.n))] == 88)):
                gives__606 = 16
                break
            elif ((s.a[s.o + (n__ if (n__ := 1) < s.n else outside__(n__, s.n))] == 98) or (s.a[s.o + (n__ if (n__ := 1) < s.n else outside__(n__, s.n))] == 66)):
                gives__606 = 2
                break
            else:
                gives__606 = 10
                break
            break
        base = gives__606
    digits = rest__2(s, (0 if (base == 10) else 2))
    n = 0
    octal = 0
    count = 0
    isOctal = True
    for b in each__17(digits):
        if (b != 95):
            x = digit__1(b)
            if (x >= base):
                raise Error__(error__3(at, b'% is no number', at.text))
            if (n > ((n__ if 0 <= (n__ := 18446744073709551615 - x) else over__()) // some__(base))):
                raise Error__(error__2(at, b'a number too large for the compiler'))
            n = (n__ if (n__ := (n__ if (n__ := n * base) <= 18446744073709551615 else over__()) + x) <= 18446744073709551615 else over__())
            octal = ((((octal * 8) & 18446744073709551615) + x) & 18446744073709551615)
            isOctal = (isOctal and (x < 8))
            count = (n__ if -2147483648 <= (n__ := count + 1) <= 2147483647 else over__())
    if (((s.a[s.o + (n__ if (n__ := 0) < s.n else outside__(n__, s.n))] == 48) and (base == 10)) and (count > 1)):
        if (not isOctal):
            raise Error__(error__2(at, b'a number begins with no 0'))
        raise Error__(error__3(at, b'a number of base 8 is written in hex: %', hexed__1(octal)))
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


# numbers.sk:268
def literal__1(at):
    s = part__(all__2(at.text), 1, (n__ if 0 <= (n__ := all__2(at.text).n - 2) else over__()))
    made = Vec__1()
    i = 0
    while (i < s.n):
        if (s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))] != 92):
            pushBack__1(made, s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))])
            i = (n__ if (n__ := i + 1) <= 4294967295 else over__())
        elif (s.a[s.o + (n__ if (n__ := (n__ if (n__ := i + 1) <= 4294967295 else over__())) < s.n else outside__(n__, s.n))] == 120):
            if ((((n__ if (n__ := i + 3) <= 4294967295 else over__()) >= s.n) or (digit__1(s.a[s.o + (n__ if (n__ := (n__ if (n__ := i + 2) <= 4294967295 else over__())) < s.n else outside__(n__, s.n))]) > 15)) or (digit__1(s.a[s.o + (n__ if (n__ := (n__ if (n__ := i + 3) <= 4294967295 else over__())) < s.n else outside__(n__, s.n))]) > 15)):
                raise Error__(error__2(at, b'\\x takes two digits of hex'))
            pushBack__1(made, (n__ if 0 <= (n__ := (n__ if (n__ := (n__ if (n__ := digit__1(s.a[s.o + (n__ if (n__ := (n__ if (n__ := i + 2) <= 4294967295 else over__())) < s.n else outside__(n__, s.n))]) * 16) <= 4294967295 else over__()) + digit__1(s.a[s.o + (n__ if (n__ := (n__ if (n__ := i + 3) <= 4294967295 else over__())) < s.n else outside__(n__, s.n))])) <= 4294967295 else over__())) <= 255 else over__()))
            i = (n__ if (n__ := i + 4) <= 4294967295 else over__())
        else:
            pushBack__1(made, escaped__1(at, s.a[s.o + (n__ if (n__ := (n__ if (n__ := i + 1) <= 4294967295 else over__())) < s.n else outside__(n__, s.n))]))
            i = (n__ if (n__ := i + 2) <= 4294967295 else over__())
    return text__2(all__1(made))


# numbers.sk:10
def num__4(n):
    return Num__1(False, n)


# check.sk:1031
def string__2(at):
    s = literal__1(at)
    for b in each__17(all__2(s)):
        if (not (b != 0)):
            raise Error__(error__2(at, b'a string ends with its first 0: none is in it'))
    return s


# program.sk:155
def asValue__19(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# steps.sk:256
def labelled__1(k, name, b, at, label, to_):
    if (all__2(name).n != 0):
        if (labelOf__1(k, name) is not None):
            raise Error__(error__3(at, b'a block % is around this one', name))
        if (find__11(k, name) is not None):
            raise Error__(error__3(at, b"% is there already: a block's name is of nothing else", name))
    pushBack__58(k.labels, Labelled__1(name, label))
    leaves = block___1(k, b, to_)
    cut__4(k.labels, (n__ if 0 <= (n__ := size__56(k.labels) - 1) else over__()))
    return leaves


# memory.sk:52
def size__65(v):
    return v.count


# steps.sk:361
def agreed__1(unread__607, at, label):
    types = Vec__2()
    values = Vec__42()
    for x in each__35(label.gives):
        if (v := x.by.value) is not None:
            pushBack__41(values, v)
            there_ = False
            for t in each__9(types):
                there_ = (there_ or (t is v.t))
            if (not there_):
                pushBack__2(types, v.t)
    if ((size__15(types) == 1) and (at__13(types, 0).v.kind == 13)):
        return at__13(types, 0).v
    ways_ = Vec__2()
    for t in each__9(types):
        if ((t.kind != 13) and (t.kind != 14)):
            pushBack__2(ways_, t)
    count = size__15(ways_)
    for i in range(count):
        if (at__13(ways_, i).v.kind != 7):
            pushBack__2(ways_, maybe__1(at__13(ways_, i).v))
    for t in each__9(ways_):
        right = True
        for v in each__24(values):
            right = (right and goes__2(v, t))
        if right:
            return t
    if (not (count != 0)):
        raise Error__(error__2(at, b'which type is null of here? Say it: x: ?T = block'))
    b = Vec__1()
    for i in range(size__15(types)):
        if (i != 0):
            append__2(b, b' and ')
        append__6(b, article__2(at__13(types, i).v))
    raise Error__(error__3(at, b'this block gives %: of which type is it? Say it, x: T = block', text__2(all__1(b))))


# memory.sk:117
def each__35(v):
    for i in range(size__65(v)):
        yield at__99(v, i).copy__()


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
            append__14(made.of, all__104(x.of))
            add__15(made.of, y)
            return made
    if (x := a) is not None:
        return x
    return b


# program.sk:155
def asValue__20(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# memory.sk:52
def size__66(v):
    return v.count


# memory.sk:54
def all__89(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:58
def grow__58(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resize__(v.items, room, None)


class Put__1(Thing__):
    __slots__ = ('value',)
    things__ = {'value': 0}

    def __init__(self, value=None):
        self.value = Expr__1() if value is None else value

    def copy__(self):
        return Put__1(self.value.copy__())

    def set__(self, x):
        self.value.set__(x.value)


# names.sk:287
def find__18(n, name, from_, until_, at):
    s = rest__2(all__2(name), 2)
    for group in range(from_, until_):
        if (e := get__2(at__70(n.of, group), s)) is not None:
            if has__14(n.twice, s):
                raise Error__(error__3(at, b'two libraries have a c.%, and each its own', text__2(s)))
            return Found__1(group, json__1(e))
    return None


def copy__6(x):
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


# names.sk:320
def none__1(n, name, at):
    if (e := get__2(at__70(n.of, 7), rest__2(all__2(name), 2))) is not None:
        raise Error__(error__4(at, b'% is %', array__([name, json__1(e).text])))
    raise Error__(error__3(at, b'C has no %', name))


# program.sk:155
def asValue__21(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


class Vec___1(Thing__):
    __slots__ = ('of',)
    things__ = {'of': 0}

    def __init__(self, of=None):
        self.of = Vec__66() if of is None else of

    def copy__(self):
        return Vec___1(self.of.copy__())

    def set__(self, x):
        self.of.set__(x.of)


# memory.sk:117
def each__36(v):
    for i in range(size__68(v)):
        yield at__100(v, i).copy__()


# program.sk:155
def asValue__22(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# check.sk:1467
def saysOf__1(k, e):
    all_ = Letters__1()
    result = None
    if (shape := copy__3(e.head.result)) is not None:
        result = typeOf__3(k.p, shape, k.letters)
    pushBack__19(all_.types, result)
    for param in each__18(e.head.params):
        t = None
        if (shape := copy__3(param.of)) is not None:
            t = typeOf__3(k.p, shape, k.letters)
        pushBack__19(all_.types, t)
    return all_


# core.sk:87
def rest__8(s, off):
    return part__(s, off, (n__ if 0 <= (n__ := s.n - off) else over__()))


# calls.sk:424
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
                got__608 = iterated__1(of)
                if got__608 is None:
                    return False
                to_ = got__608
                return matches__1(k, closure.puts.value, to_, letters, None)
    if ((of.kind == 7) and ((t.kind == 13) or (t.kind == 15))):
        return matches__1(k, v, to__1(of), letters, None)
    if (of.kind == 12):
        was = get__4(letters, of.name)
        while True:
            if (x := was) is not None:
                gives__609 = (x.kind != 13)
                break
            else:
                gives__609 = False
                break
            break
        settled = gives__609
        if ((((t.kind == 13) or (t.kind == 14)) or (t.kind == 15)) or (t.kind == 16)):
            if (x := was) is not None:
                if settled:
                    return (fitted__1(k, v, x, False) is not None)
            is_ = ((t.kind == 13) and ((was is not None) or (not has__11(letters, of.name))))
            put__11(letters, of.name, None)
            if is_:
                put__11(letters, of.name, t)
            return True
        if ((not settled) and ((was is not None) or (not has__11(letters, of.name)))):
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
        array_ = ((of.kind == 9) and (of.count == size__45(v.of)))
        if ((not array_) and ((of.kind != 8) or of.changes)):
            return False
        for item in each__24(v.of):
            if (not matches__1(k, item, to__1(of), letters, None)):
                return False
        return True
    if (named_ := asVNamed__1(v.is_)) is not None:
        return isNamedSo__1(k, named_.name, there__1(of), letters)
    return relaxed__1(t, of, letters)


# program.sk:155
def asValue__23(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# program.sk:155
def asValue__24(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# memory.sk:86
def pushBack__51(v, item):
    grow__70(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__610 = item.copy__()
    (s__611 := array__(v.items.a)).a[s__611.o + (n__ if (n__ := v.count) < s__611.n else outside__(n__, s__611.n))].set__(t__610)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# check.sk:964
def ways__1(v):
    if (asVSelect__1(v.is_) is not None):
        yield at__59(v.of, 1).v
        yield at__59(v.of, 2).v
    elif (of := asVBlock__1(v.is_)) is not None:
        if (label := of.of.label) is not None:
            for x in each__35(label.gives):
                if (value := x.by.value) is not None:
                    yield value


# memory.sk:54
def all__90(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:107
def append__16(v, items):
    grow__70(v, (n__ if (n__ := v.count + items.n) <= 4294967295 else over__()))
    copyThings__(part__(array__(v.items.a), v.count, items.n), items, Num__1.copy__, 0)
    v.count = (n__ if (n__ := v.count + items.n) <= 4294967295 else over__())


# check.sk:987
def lesser__1(a, b):
    if (x := copy__2(a)) is not None:
        if isLess__1(x.copy__(), b.copy__()):
            return x.copy__()
    return b.copy__()


# types.sk:381
def article__2(t):
    if ((t.kind < 13) or (t.kind == 18)):
        return filled__3(b'a %', all__2(said__5(t)))
    return said__5(t)


# memory.sk:53
def all__91(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:114
def at__93(v, i):
    return (s__612 := all__105(v)).a[s__612.o + (n__ if (n__ := i) < s__612.n else outside__(n__, s__612.n))]


# memory.sk:52
def size__67(v):
    return v.count


# map.sk:118
def grow__59(m):
    count = max__1((n__ if (n__ := size__26(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__2(m.slots, count)
    for i in range(size__67(m.entries)):
        slot__15(m, at__93(m.entries, i).hash_, i)


# map.sk:128
def slot__15(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__9(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__9(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())


# memory.sk:86
def pushBack__52(v, item):
    grow__71(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__613 = item.copy__()
    (s__614 := array__(v.items.a)).a[s__614.o + (n__ if (n__ := v.count) < s__614.n else outside__(n__, s__614.n))].set__(t__613)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# memory.sk:54
def all__92(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:58
def grow__60(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Keyed__10(), Keyed__10.copy__)


# map.sk:73
def which__21(m, key):
    if (not (size__26(m.slots) != 0)):
        return None
    h = hash__1(key)
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__48(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__48(m.slots, at).v - 1) else over__())
        e = at__94(m.entries, i)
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


# memory.sk:113
def at__94(v, i):
    return (s__615 := all__106(v)).a[s__615.o + (n__ if (n__ := i) < s__615.n else outside__(n__, s__615.n))]


# map.sk:110
def find__19(m, key):
    got__616 = which__21(m, key)
    if got__616 is None:
        return None
    i = got__616
    return Field__(at__101(m.entries, i), 'value')


# map.sk:139
def add__22(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__69(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__26(m.slots) * 3) <= 4294967295 else over__())):
        grow__72(m)
    slot__17(m, e.hash_, size__69(m.entries))
    pushBack__59(m.entries, e.copy__())


# memory.sk:53
def all__93(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:53
def all__94(v):
    return part__(array__(v.items.a), 0, v.count)


# check.sk:255
def fresh__1(k, at, t):
    enter__1(k)
    made = declared__1(k, at, t)
    pop__4(k.scopes)
    return made


# check.sk:263
def bound__1(k, vars_, body, to_):
    enter__1(k)
    scope = at__61(k.scopes, (n__ if 0 <= (n__ := size__46(k.scopes) - 1) else over__())).v
    for x in each__29(vars_):
        if (not is__2(x.name, b'_')):
            pushBack__13(scope.of, x)
    leaves = block___1(k, body, to_)
    leave__1(k)
    return leaves


# typed.sk:1214
def asAct__1(is_, at):
    return Act__1(is_, at)


# steps.sk:109
def each__37(k, s, at):
    first = s.of.at
    of = some__1(value__3(k, s.of, None, 2))
    if (of.t.kind == 15):
        for i in range(size__45(of.of)):
            at__68(of.of, i).v = concrete__1(k, at__68(of.of, i).v)
    if (iterated__1(of.t) is not None):
        of = concrete__1(k, of)
    elif (not isYielding__1(of)):
        kind = behind__1(of.t).kind
        if (((((kind != 5) and (kind != 9)) and (kind != 8)) and (kind != 15)) or (not has__5(k.p.functions, text__1(b'each')))):
            raise Error__(error__5(first, array__([b'a for goes through numbers, low..high, what a function ', b'yields, or what has an each(): not %']), article__2(of.t)))
        of = chosen__1(k, text__1(b'each'), first, array__([]), of, array__([]))
        if (not isYielding__1(of)):
            while True:
                if (by := callOf__1(of)) is not None:
                    gives__617 = said__4(by.fn_)
                    break
                else:
                    gives__617 = text__1(b'')
                    break
                break
            what = gives__617
            raise Error__(error__3(first, b'% yields nothing', what))
    if of.throws_:
        passes__1(k, of)
    item = orElse__5(iterated__1(of.t), of.t)
    types = Vec__2()
    if (size__11(s.names) == 1):
        pushBack__2(types, item)
    elif (item.kind == 10):
        append__5(types, all__25(item.of))
    if (size__15(types) != size__11(s.names)):
        raise Error__(error__4(at__31(s.names, 0).v, b'a for is given a % here, not % values', array__([said__5(item), said__1(num__1(size__11(s.names)))])))
    for i in range(size__11(s.names)):
        if (not is__2(at__31(s.names, i).v.text, b'_')):
            for j in range(i):
                if same__2(at__31(s.names, i).v.text, at__31(s.names, j).v.text):
                    raise Error__(error__3(at__31(s.names, i).v, b'% is there already', at__31(s.names, i).v.text))
    made = DoEach__1(of=of)
    for i in range(size__11(s.names)):
        x = fresh__1(k, at__31(s.names, i).v, at__13(types, i).v)
        x.fixed = (not isOwner__1(k.p, at__13(types, i).v))
        pushBack__13(made.named, x)
    for x in each__22(made.named):
        add__15(x.holds, of.holds)
        if (by := callOf__1(of)) is not None:
            turn_ = variable__1(text__1(b'a turn'), nothing__1(), at, x.depth)
            turn_.turns = by
            add__15(x.holds, holding__2(3, turn_))
    k.within = (n__ if (n__ := k.within + 1) <= 4294967295 else over__())
    bound__1(k, all__17(made.named), s.body, made.body)
    k.within = (n__ if 0 <= (n__ := k.within - 1) else over__())
    return asAct__15(made, at)


# steps.sk:29
def done__2(act):
    return Done__1(act.copy__(), False)


# typed.sk:1222
def asAct__2(is_, at):
    return Act__1(is_, at)


# typed.sk:1238
def asAct__3(is_, at):
    return Act__1(is_, at)


# memory.sk:117
def each__38(v):
    for i in range(size__59(v)):
        yield at__96(v, i).copy__()


# typed.sk:1246
def asAct__4(is_, at):
    return Act__1(is_, at)


# typed.sk:1254
def asAct__5(is_, at):
    return Act__1(is_, at)


# steps.sk:727
def functionOf__1(k, v):
    got__618 = asVNamed__1(v.is_)
    if got__618 is None:
        return v
    named_ = got__618
    name = named_.name
    fns = orElse__4(get__3(k.p.functions, name), Fns__1())
    for f in each__6(fns.of):
        if f.yields:
            raise Error__(error__3(v.at, b'% yields: it is what a for goes through', name))
    if ((size__19(fns.of) != 1) or (size__3(at__98(fns.of, 0).v.letters) != 0)):
        raise Error__(error__4(v.at, b'which % is this? Name its type, f: fn(...) = %', array__([name, name])))
    f = at__98(fns.of, 0).v
    return given__1(k, v, function__5(f.result, all__7(f.params), f.throws_), v.at)


# memory.sk:86
def pushBack__53(v, item):
    grow__73(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__619 = item.copy__()
    (s__620 := array__(v.items.a)).a[s__620.o + (n__ if (n__ := v.count) < s__620.n else outside__(n__, s__620.n))].set__(t__619)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# typed.sk:1262
def asAct__6(is_, at):
    return Act__1(is_, at)


# check.sk:198
def frame__1(k):
    return at__102(k.frames, (n__ if 0 <= (n__ := size__66(k.frames) - 1) else over__())).v


# typed.sk:1270
def asAct__7(is_, at):
    return Act__1(is_, at)


# typed.sk:1278
def asAct__8(is_, at):
    return Act__1(is_, at)


# steps.sk:473
def returned__1(k, v, at):
    if (not isHolding__1(k.p, v.t)):
        return
    what = text__1(b'returned')
    if (here_ := frame__1(k).here) is not None:
        lasts__2(k, v.holds, (n__ if -2147483648 <= (n__ := here_.depth) <= 2147483647 else over__()), at, what, v.t, (n__ if 0 <= (n__ := size__66(k.frames) - 1) else over__()))
        add__15(here_.holds, v.holds)
    else:
        lasts__1(k, v.holds, 0, at, what, v.t)


# memory.sk:117
def each__39(v):
    for i in range(size__46(v)):
        yield at__81(v, i).v


# typed.sk:1286
def asAct__9(is_, at):
    return Act__1(is_, at)


# typed.sk:1294
def asAct__10(is_, at):
    return Act__1(is_, at)


# steps.sk:544
def new___1(k, at, t, given_):
    x = declared__1(k, at, t)
    if (v := given_) is not None:
        if isHolding__1(k.p, x.t):
            add__15(x.holds, v.holds)
            what = filled__3(b'in %', all__2(x.name))
            lasts__1(k, v.holds, (n__ if -2147483648 <= (n__ := x.depth) <= 2147483647 else over__()), at, what, x.t)
    return asAct__16(DoLocal__1(named=x, value=given_), at)


# steps.sk:565
def apart__2(k, s, at, v):
    if ((v.t.kind != 10) or (size__15(v.t.of) != size__11(s.names))):
        raise Error__(error__4(at, b'this is a %, and is given to % names', array__([said__5(v.t), said__1(num__1(size__11(s.names)))])))
    made = DoNames__1(value=v)
    for i in range(size__11(s.names)):
        name = at__31(s.names, i).v
        if (find__11(k, name.text) is not None):
            raise Error__(error__3(name, b'% is there already: a value of several is given to new names', name.text))
        t = at__22(v.t.of, i).v
        got = holding__1(asValue__25(VGot__1(), t, name), v.holds)
        act = new___1(k, name, t, got)
        if (local := asDoLocal__1(act)) is not None:
            pushBack__13(made.named, local.named)
    return asAct__17(made, at)


# steps.sk:718
def isNew__1(k, name):
    return ((((not is__2(name, b'_')) and (not begins__1(all__2(name), b'c.'))) and (not (find__11(k, name) is not None))) and (not isVariable__1(k.p, name)))


# steps.sk:595
def target__2(k, e):
    name = rootOf__1(e)
    while True:
        if (of := name) is not None:
            gives__621 = find__11(k, of)
            break
        else:
            gives__621 = None
            break
        break
    x = gives__621
    while True:
        if (of := x) is not None:
            gives__622 = of.read
            break
        else:
            gives__622 = False
            break
        break
    was = gives__622
    place = value__1(k, e)
    while True:
        if (of := x) is not None:
            if (root := place.root) is not None:
                gives__623 = (root is of)
                break
        gives__623 = False
        break
        break
    own = gives__623
    if (of := x) is not None:
        if own:
            of.read = was
    if (not place.place):
        raise Error__(error__2(e.at, b'this is no place to put a value in'))
    if place.changes:
        if (of := place.root) is not None:
            of.changed = True
            for i in range(1, size__66(k.frames)):
                if (here_ := at__78(k.frames, i).v.here) is not None:
                    of.shared = (of.shared or (of.depth <= here_.depth))
        return place
    if (field := asVField__1(place.is_)) is not None:
        if isClosed__1(k.p, at__68(place.of, 0).v.t, e.at):
            raise Error__(error__6(e.at, array__([b'% is what a % knows of its memory: only its file changes ', b'it']), array__([field.name, said__5(at__68(place.of, 0).v.t)])))
    while True:
        if (of := name) is not None:
            if (own or (not (x is not None))):
                gives__624 = of
                break
        gives__624 = text__1(b'what is behind a *T, with no mut,')
        break
        break
    what = gives__624
    raise Error__(error__3(e.at, b'% is not to be changed', what))


# steps.sk:747
def put__23(k, place, v, at):
    if (not isHolding__1(k.p, place.t)):
        return
    of = place
    while (((asVField__1(of.is_) is not None) or (asVIndex__1(of.is_) is not None)) or (asVDeref__1(of.is_) is not None)):
        of = at__59(of.of, 0).v
        ended__3(k, of.t, v, at)
    if (root := place.root) is not None:
        add__15(root.holds, v.holds)
        what = filled__3(b'in %', all__2(root.name))
        lasts__1(k, v.holds, (n__ if -2147483648 <= (n__ := root.depth) <= 2147483647 else over__()), at, what, place.t)
    elif isMaking__1(k, place):
        lasts__1(k, v.holds, 0, at, text__1(b'in what construct makes'), place.t)
    else:
        lasts__1(k, v.holds, -1, at, text__1(b'kept behind a pointer'), place.t)


# typed.sk:1318
def asAct__11(is_, at):
    return Act__1(is_, at)


# typed.sk:1326
def asAct__12(is_, at):
    return Act__1(is_, at)


# typed.sk:1334
def asAct__13(is_, at):
    return Act__1(is_, at)


# program.sk:155
def asValue__25(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# steps.sk:833
def afterElse__1(k, s, made, leaves):
    of = s.of
    at = of.first
    got = made.got
    if (asSay__1(of) is not None):
        return
    assign = asAssign__1(of)
    if (x := assign) is not None:
        if (not is__2(x.op, b'=')):
            raise Error__(error__2(of.at, b'an else is of x = f(), or of f()'))
    if (not leaves):
        raise Error__(error__5(at, array__([b'this else goes on, and there is no % then: it returns, ', b'throws or breaks']), nameIn__1(of)))
    some__1(got)
    if (names := asNames__1(of)) is not None:
        made.then = apart__2(k, names, of.at, got)
    if (local := asLocal__1(of)) is not None:
        t = typeOf__3(k.p, local.of, k.letters)
        made.then = new___1(k, of.at, t, given__1(k, got, t, at))
    if (x := assign) is not None:
        if (name := asName__1(x.to)) is not None:
            if (is__2(name.name, b'_') or isNew__1(k, name.name)):
                made.then = new___1(k, x.to.at, got.t, got)
                return
        place = target__2(k, x.to)
        put__23(k, place, got, at)
        v = given__1(k, got, place.t, at)
        made.then = asAct__11(DoAssign__1(to=place, value=v), at)


# typed.sk:1342
def asAct__14(is_, at):
    return Act__1(is_, at)


# memory.sk:113
def at__95(v, i):
    return (s__625 := all__104(v)).a[s__625.o + (n__ if (n__ := i) < s__625.n else outside__(n__, s__625.n))]


# memory.sk:54
def all__95(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:58
def grow__61(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Keyed__12(), Keyed__12.copy__)


# memory.sk:113
def at__96(v, i):
    return (s__626 := all__56(v)).a[s__626.o + (n__ if (n__ := i) < s__626.n else outside__(n__, s__626.n))]


# python.sk:459
def several__2(y, values, looked):
    made = Texts__1()
    for i in range(values.n):
        was = Vec__4()
        swap__(was, y.lines, 0)
        v = values.a[values.o + (n__ if (n__ := i) < values.n else outside__(n__, values.n))]
        while True:
            if looked:
                gives__627 = py__1(y, v)
                break
            else:
                gives__627 = given__6(y, v)
                break
            break
        of = gives__627
        swap__(was, y.lines, 0)
        if (size__3(was) != 0):
            for j in range(i):
                if (not isSame__2(values.a[values.o + (n__ if (n__ := j) < values.n else outside__(n__, values.n))])):
                    at__6(made.of, j).v = kept__1(y, at__6(made.of, j).v, b't')
            append__8(y.lines, all__6(was))
        pushBack__3(made.of, of)
    return made


# memory.sk:86
def pushBack__54(v, item):
    grow__74(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__628 := array__(v.items.a)).a[s__628.o + (n__ if (n__ := v.count) < s__628.n else outside__(n__, s__628.n))] = item
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# python.sk:1600
def leaves__2(y, test):
    say__4(y, b'if not %:', py__1(y, test))
    say__5(y, b'    break')


# python.sk:1379
def within__1(y, steps, vars_):
    for x in each__29(vars_):
        boxes__1(y, x)
    ending__2(y, vars_, steps)


# memory.sk:99
def pop__7(v):
    if (not (v.count != 0)):
        return None
    v.count = (n__ if 0 <= (n__ := v.count - 1) else over__())
    return (s__629 := array__(v.items.a)).a[s__629.o + (n__ if (n__ := v.count) < s__629.n else outside__(n__, s__629.n))]


# typed.sk:797
def pyOf__1(y, x, v):
    if (xx := asVConst__1(x)) is not None:
        return pyOf__2(y, xx, v)
    if (xx := asVNull__1(x)) is not None:
        return pyOf__3(y, xx, v)
    if (xx := asVText__1(x)) is not None:
        return pyOf__4(y, xx, v)
    if (xx := asVEmbed__1(x)) is not None:
        return pyOf__5(y, xx, v)
    if (xx := asVFunction__1(x)) is not None:
        return pyOf__6(y, xx, v)
    if (xx := asVOfC__1(x)) is not None:
        return pyOf__7(y, xx, v)
    if (xx := asVPlaceOfC__1(x)) is not None:
        return pyOf__8(y, xx, v)
    if (xx := asVSize__1(x)) is not None:
        return pyOf__9(y, xx, v)
    if (xx := asVLocal__1(x)) is not None:
        return pyOf__10(y, xx, v)
    if (xx := asVGlobal__1(x)) is not None:
        return pyOf__11(y, xx, v)
    if (xx := asVNamed__1(x)) is not None:
        return pyOf__12(y, xx, v)
    if (xx := asVMade__1(x)) is not None:
        return pyOf__13(y, xx, v)
    if (xx := asVUntyped__1(x)) is not None:
        return pyOf__14(y, xx, v)
    if (xx := asVLambda__1(x)) is not None:
        return pyOf__15(y, xx, v)
    if (xx := asVClosure__1(x)) is not None:
        return pyOf__16(y, xx, v)
    if (xx := asVLater__1(x)) is not None:
        return pyOf__17(y, xx, v)
    if (xx := asVRaise__1(x)) is not None:
        return pyOf__18(y, xx, v)
    if (xx := asVAs__1(x)) is not None:
        return pyOf__19(y, xx, v)
    if (xx := asVWiden__1(x)) is not None:
        return pyOf__20(y, xx, v)
    if (xx := asVWrap__1(x)) is not None:
        return pyOf__21(y, xx, v)
    if (xx := asVTo__1(x)) is not None:
        return pyOf__22(y, xx, v)
    if (xx := asVCast__1(x)) is not None:
        return pyOf__23(y, xx, v)
    if (xx := asVTruth__1(x)) is not None:
        return pyOf__24(y, xx, v)
    if (xx := asVNot__1(x)) is not None:
        return pyOf__25(y, xx, v)
    if (xx := asVLogic__1(x)) is not None:
        return pyOf__26(y, xx, v)
    if (xx := asVCompare__1(x)) is not None:
        return pyOf__27(y, xx, v)
    if (xx := asVBinary__1(x)) is not None:
        return pyOf__28(y, xx, v)
    if (xx := asVWraps__1(x)) is not None:
        return pyOf__29(y, xx, v)
    if (xx := asVFlip__1(x)) is not None:
        return pyOf__30(y, xx, v)
    if (xx := asVSelect__1(x)) is not None:
        return pyOf__31(y, xx, v)
    if (xx := asVField__1(x)) is not None:
        return pyOf__32(y, xx, v)
    if (xx := asVBits__1(x)) is not None:
        return pyOf__33(y, xx, v)
    if (xx := asVIndex__1(x)) is not None:
        return pyOf__34(y, xx, v)
    if (xx := asVDeref__1(x)) is not None:
        return pyOf__35(y, xx, v)
    if (xx := asVAddress__1(x)) is not None:
        return pyOf__36(y, xx, v)
    if (xx := asVItems__1(x)) is not None:
        return pyOf__37(y, xx, v)
    if (xx := asVCount__1(x)) is not None:
        return pyOf__38(y, xx, v)
    if (xx := asVSlice__1(x)) is not None:
        return pyOf__39(y, xx, v)
    if (xx := asVSliced__1(x)) is not None:
        return pyOf__40(y, xx, v)
    if (xx := asVListed__1(x)) is not None:
        return pyOf__41(y, xx, v)
    if (xx := asVList__1(x)) is not None:
        return pyOf__42(y, xx, v)
    if (xx := asVTuple__1(x)) is not None:
        return pyOf__43(y, xx, v)
    if (xx := asVWhole__1(x)) is not None:
        return pyOf__44(y, xx, v)
    if (xx := asVNew__1(x)) is not None:
        return pyOf__45(y, xx, v)
    if (xx := asVMake__1(x)) is not None:
        return pyOf__46(y, xx, v)
    if (xx := asVConstruct__1(x)) is not None:
        return pyOf__47(y, xx, v)
    if (xx := asVNewConstruct__1(x)) is not None:
        return pyOf__48(y, xx, v)
    if (xx := asVCall__1(x)) is not None:
        return pyOf__49(y, xx, v)
    if (xx := asVCallOfC__1(x)) is not None:
        return pyOf__50(y, xx, v)
    if (xx := asVThrough__1(x)) is not None:
        return pyOf__51(y, xx, v)
    if (xx := asVBlock__1(x)) is not None:
        return pyOf__52(y, xx, v)
    if (xx := asVGot__1(x)) is not None:
        return pyOf__53(y, xx, v)
    fatal__1(b'sk: a Kind of none')


# memory.sk:54
def all__96(v):
    return part__(array__(v.items.a), 0, v.count)


# go.sk:240
def isQuiet__1(v):
    is_ = v.is_
    if ((((((((asVCall__1(is_) is not None) or (asVCallOfC__1(is_) is not None)) or (asVThrough__1(is_) is not None)) or (asVConstruct__1(is_) is not None)) or (asVNewConstruct__1(is_) is not None)) or (asVBlock__1(is_) is not None)) or (asVRaise__1(is_) is not None)) or (asVLater__1(is_) is not None)):
        return (v.known is not None)
    for x in each__24(v.of):
        if (not isQuiet__1(x)):
            return False
    return True


# python.sk:714
def within__2(at, v):
    if (at__59(v.of, 1).v.known is not None):
        return at
    count = said__1(num__1(at__59(v.of, 0).v.t.count))
    return filled__1(b'n__ if (n__ := %) < % else outside__(n__, %)', array__([at, count, count]))


# python.sk:495
def fits__2(t, of, low, high):
    least = num__2(0)
    most = num__5((18446744073709551615 >> by__((n__ if 0 <= (n__ := 64 - t.count) else over__()), 64)))
    if isSigned__1(t):
        half = ((1 << by__((n__ if 0 <= (n__ := t.count - 1) else over__()), 64)) & 18446744073709551615)
        least.set__(signed__1(True, half))
        most.set__(num__5((n__ if 0 <= (n__ := half - 1) else over__())))
    from_ = text__1(b'')
    upTo_ = text__1(b'')
    if low:
        from_ = filled__1(b'% <= ', array__([said__1(least.copy__())]))
    if high:
        upTo_ = filled__1(b' <= %', array__([said__1(most.copy__())]))
    return filled__1(b'(n__ if %(n__ := %)% else over__())', array__([from_, of, upTo_]))


# python.sk:827
def around__1(t, of):
    if isSigned__1(t):
        return filled__1(b'signed__(%, %)', array__([of, said__1(num__1(t.count))]))
    most = (18446744073709551615 >> by__((n__ if 0 <= (n__ := 64 - t.count) else over__()), 64))
    return filled__1(b'(% & %)', array__([of, said__1(num__5(most))]))


# go.sk:262
def isFixed__1(v):
    is_ = v.is_
    return ((((((((v.known is not None) or (asVNull__1(is_) is not None)) or (asVText__1(is_) is not None)) or (asVEmbed__1(is_) is not None)) or (asVFunction__1(is_) is not None)) or (asVSize__1(is_) is not None)) or (asVGot__1(is_) is not None)) or (asVBlock__1(is_) is not None))


# core.sk:84
def rest__9(s, off):
    return part__(s, off, (n__ if 0 <= (n__ := s.n - off) else over__()))


# python.sk:583
def ofC__2(y, name, at):
    if (not has__4(y.cs, name)):
        raise Error__(noPython__1(at, b'has no c.%: bin/shiton/rt.py is where it would be', array__([name])))
    return filled__1(b'c__%', array__([name]))


# python.sk:1102
def foreign__1(y, of, args):
    name = of.fn_.name
    if is__2(name, b'any'):
        return args.a[args.o + (n__ if (n__ := 0) < args.n else outside__(n__, args.n))]
    if is__2(name, b'all'):
        return filled__1(b'array__(%.a)', array__([args.a[args.o + (n__ if (n__ := 0) < args.n else outside__(n__, args.n))]]))
    all_ = Vec__4()
    append__8(all_, args)
    if (is__2(name, b'part') or is__2(name, b'bytesOf')):
        return filled__1(b'%__(%)', array__([name, listed__1(args)]))
    got__630 = at__44(of.letters.types, 0).v
    if got__630 is None:
        fatal__1(b'shiton: a call of no type')
    t = got__630
    if is__2(name, b'as'):
        pushBack__3(all_, class__1(y, t))
        return filled__1(b'as__(%)', array__([listed__1(all__6(all_))]))
    deep = said__1(num__1(depth__1(t)))
    if is__2(name, b'copy'):
        if (not hasThings__1(t)):
            return filled__1(b'copy__(%)', array__([listed__1(args)]))
        pushBack__3(all_, copier__1(y, t))
        pushBack__3(all_, (deep if isThing__1(t) else text__1(b'None')))
        return filled__1(b'copyThings__(%)', array__([listed__1(all__6(all_))]))
    if is__2(name, b'resize'):
        if (not hasThings__1(t)):
            pushBack__3(all_, zero__1(y, t))
            return filled__1(b'resize__(%)', array__([listed__1(all__6(all_))]))
        pushBack__3(all_, filled__1(b'lambda: %', array__([zero__1(y, t)])))
        pushBack__3(all_, copier__1(y, t))
        return filled__1(b'resizeThings__(%)', array__([listed__1(all__6(all_))]))
    if is__2(name, b'swap'):
        if (not isThing__1(t)):
            return filled__1(b'swapValues__(%)', array__([listed__1(args)]))
        pushBack__3(all_, deep)
        return filled__1(b'swap__(%)', array__([listed__1(all__6(all_))]))
    pushBack__3(all_, zero__1(y, t))
    if (not isThing__1(t)):
        return filled__1(b'takenValue__(%)', array__([listed__1(all__6(all_))]))
    pushBack__3(all_, deep)
    return filled__1(b'taken__(%)', array__([listed__1(all__6(all_))]))


# python.sk:1078
def constructed__1(y, of, t, throws_, args):
    how = text__1(b'made__(%)')
    if (throws_ and ends__2(y.p, t)):
        how = filled__1(b'madeOrEnded__(%, %)', array__([ender__2(y, t), text__1(b'%')]))
    all_ = Vec__4()
    pushBack__3(all_, function__2(y, of))
    pushBack__3(all_, zero__1(y, t))
    append__8(all_, args)
    b = Vec__1()
    append__3(b, part__(all__2(how), 0, (n__ if 0 <= (n__ := all__2(how).n - 2) else over__())))
    append__6(b, listed__1(all__6(all_)))
    append__2(b, b')')
    return text__2(all__1(b))


# memory.sk:54
def all__97(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:58
def grow__62(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Keyed__13(), Keyed__13.copy__)


# memory.sk:114
def at__97(v, i):
    return (s__631 := all__107(v)).a[s__631.o + (n__ if (n__ := i) < s__631.n else outside__(n__, s__631.n))]


# map.sk:118
def grow__63(m):
    count = max__1((n__ if (n__ := size__26(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__2(m.slots, count)
    for i in range(size__38(m.entries)):
        slot__16(m, at__97(m.entries, i).hash_, i)


# map.sk:128
def slot__16(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__9(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__9(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())


# memory.sk:86
def pushBack__55(v, item):
    grow__75(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__632 = item.copy__()
    (s__633 := array__(v.items.a)).a[s__633.o + (n__ if (n__ := v.count) < s__633.n else outside__(n__, s__633.n))].set__(t__632)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# memory.sk:99
def pop__8(v):
    if (not (v.count != 0)):
        return None
    v.count = (n__ if 0 <= (n__ := v.count - 1) else over__())
    return (s__634 := array__(v.items.a)).a[s__634.o + (n__ if (n__ := v.count) < s__634.n else outside__(n__, s__634.n))]


# memory.sk:54
def all__98(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:86
def pushBack__56(v, item):
    grow__76(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__635 := array__(v.items.a)).a[s__635.o + (n__ if (n__ := v.count) < s__635.n else outside__(n__, s__635.n))] = item
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# memory.sk:53
def all__99(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:54
def all__100(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:58
def grow__64(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Keyed__14(), Keyed__14.copy__)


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
    j = Json__1(text=text__1(b''))
    if takes__5(r, 91):
        j.kind = 3
        while (not takes__5(r, 93)):
            pushBack__60(j.of, read__2(r))
            takes__5(r, 44)
    elif takes__5(r, 123):
        j.kind = 4
        while (not takes__5(r, 125)):
            pushBack__3(j.keys, string__3(r))
            need__2(r, 58)
            pushBack__60(j.of, read__2(r))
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
        j.text = text__2(part__(s, 0, count))
        r.at = (n__ if (n__ := r.at + count) <= 4294967295 else over__())
    return j


# memory.sk:54
def all__101(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:58
def grow__65(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Keyed__15(), Keyed__15.copy__)


# go.sk:429
def go__1(g, v):
    got__636 = copy__2(v.known)
    if got__636 is None:
        of = goOf__1(g, v.is_, v)
        if isMade__3(v):
            if (v.t.kind == 7):
                return filled__1(b'some__[%](%)', array__([goType__1(g, to__1(v.t)), of]))
        return of
    n = got__636
    if (v.t.kind == 2):
        return text__1((b'false' if isZero__1(n.copy__()) else b'true'))
    if (v.t.kind != 0):
        fatal__1(b'shiton: a number of no type, in Go')
    return filled__1(b'%(%)', array__([goType__1(g, v.t), said__1(n.copy__())]))


# go.sk:1308
def under__3(g, steps, vars_):
    fresh = Vec__21()
    swap__(fresh, g.fresh, 0)
    g.deep = (n__ if (n__ := g.deep + 1) <= 4294967295 else over__())
    ending__1(g, vars_, steps)
    g.deep = (n__ if 0 <= (n__ := g.deep - 1) else over__())
    swap__(fresh, g.fresh, 0)


# go.sk:1468
def otherwise__1(g, s):
    if (size__59(s.other) != 0):
        say__2(g, b'} else {')
        under__3(g, all__56(s.other), array__([]))
    say__2(g, b'}')


# go.sk:1297
def target__3(g, x):
    if is__2(x.name, b'_'):
        while True:
            if ends__2(g.p, x.t):
                gives__637 = named__3(g, b'unread')
                break
            else:
                gives__637 = text__1(b'_')
                break
            break
        x.called = gives__637
    return local__1(g, x)


# go.sk:367
def several__3(g, values):
    made = Texts__1()
    if (values.n == 1):
        pushBack__3(made.of, go__1(g, values.a[values.o + (n__ if (n__ := 0) < values.n else outside__(n__, values.n))]))
        return made
    pieces = Vec__67()
    for v in each__33(values):
        pushBack__61(pieces, piece__1(g, v))
    lined = values.n
    acts = values.n
    while ((lined != 0) and (not (size__3(at__103(pieces, (n__ if 0 <= (n__ := lined - 1) else over__())).v.lines) != 0))):
        lined = (n__ if 0 <= (n__ := lined - 1) else over__())
    while ((acts != 0) and isQuiet__1(values.a[values.o + (n__ if (n__ := (n__ if 0 <= (n__ := acts - 1) else over__())) < values.n else outside__(n__, values.n))])):
        acts = (n__ if 0 <= (n__ := acts - 1) else over__())
    before = Vec__10()
    resize__3(before, values.n)
    kept_ = False
    left = values.n
    while (left != 0):
        left = (n__ if 0 <= (n__ := left - 1) else over__())
        i = left
        v = values.a[values.o + (n__ if (n__ := i) < values.n else outside__(n__, values.n))]
        at__10(before, i).v = (((((n__ if (n__ := i + 1) <= 4294967295 else over__()) < lined) and (not isFixed__1(v))) or ((((n__ if (n__ := i + 1) <= 4294967295 else over__()) < acts) and (not isStill__1(v))) and (not isCall__1(v)))) or (kept_ and (not isQuiet__1(v))))
        kept_ = (kept_ or at__10(before, i).v)
    for i in range(values.n):
        append__8(g.lines, all__6(at__103(pieces, i).v.lines))
        if at__10(before, i).v:
            pushBack__3(made.of, kept__2(g, at__103(pieces, i).v.text))
        else:
            pushBack__3(made.of, at__103(pieces, i).v.text)
    return made


# go.sk:608
def raised__3(g):
    if (not g.frame.throws_):
        g.frame.raises = True


# go.sk:345
def piece__1(g, v):
    made = GoPiece__1(text=text__1(b''))
    swap__(made.lines, g.lines, 0)
    made.text = go__1(g, v)
    swap__(made.lines, g.lines, 0)
    return made


class GoPiece__1(Thing__):
    __slots__ = ('text', 'lines',)
    things__ = {'lines': 0}

    def __init__(self, text=None, lines=None):
        self.text = text
        self.lines = Vec__4() if lines is None else lines

    def copy__(self):
        return GoPiece__1(self.text, self.lines.copy__())

    def set__(self, x):
        self.text = x.text
        self.lines.set__(x.lines)


# go.sk:1571
def blockOf__2(g, s):
    got__638 = s.label
    if got__638 is None:
        say__2(g, b'{')
        under__3(g, all__56(s.body), array__([]))
        say__2(g, b'}')
        return
    label = got__638
    name = named__3(g, b'out')
    label.called = name
    say__1(g, b'%:', name)
    say__2(g, b'switch {')
    say__2(g, b'default:')
    under__3(g, all__56(s.body), array__([]))
    say__2(g, b'}')


# go.sk:355
def kept__2(g, what):
    name = named__3(g, b't')
    say__8(g, b'% := %', array__([name, what]))
    return name


# go.sk:277
def isStill__1(v):
    is_ = v.is_
    if ((isFixed__1(v) or (asVLambda__1(is_) is not None)) or (asVClosure__1(is_) is not None)):
        return True
    if (x := asVLocal__1(is_)) is not None:
        return (not x.of.shared)
    if ((asVAddress__1(is_) is not None) or (asVSlice__1(is_) is not None)):
        return isStillThere__1(at__59(v.of, 0).v)
    if (((asVGlobal__1(is_) is not None) or (asVDeref__1(is_) is not None)) or (not isQuiet__1(v))):
        return False
    if ((asVIndex__1(is_) is not None) and (at__59(v.of, 0).v.t.kind == 8)):
        return False
    for x in each__24(v.of):
        if (not isStill__1(x)):
            return False
    return True


# go.sk:302
def isStillThere__1(v):
    is_ = v.is_
    if ((asVLocal__1(is_) is not None) or (asVGlobal__1(is_) is not None)):
        return True
    if (asVField__1(is_) is not None):
        return isStillThere__1(at__59(v.of, 0).v)
    if (asVDeref__1(is_) is not None):
        return isStill__1(at__59(v.of, 0).v)
    if (asVIndex__1(is_) is not None):
        base = at__59(v.of, 0).v
        there_ = (isStill__1(base) if (base.t.kind == 8) else isStillThere__1(base))
        return (there_ and isStill__1(at__59(v.of, 1).v))
    return isStill__1(v)


# go.sk:726
def worked__2(g, op, t, a, b, by):
    if (t is boolean__1()):
        if is__2(op, b'^'):
            return filled__1(b'(% != %)', array__([a, b]))
        return filled__1((b'and__(%, %)' if is__2(op, b'&') else b'or__(%, %)'), array__([a, b]))
    if (is__2(op, b'<<') or is__2(op, b'>>')):
        if (n := copy__2(by.known)) is not None:
            return filled__1(b'(% % %)', array__([a, op, said__1(n.copy__())]))
        width_ = said__1(num__1(t.count))
        return filled__1(b'(% % by__(%, %))', array__([a, op, b, width_]))
    if ((is__2(op, b'&') or is__2(op, b'|')) or is__2(op, b'^')):
        return filled__1(b'(% % %)', array__([a, op, b]))
    while True:
        if is__2(op, b'+'):
            gives__639 = b'add'
            break
        elif is__2(op, b'-'):
            gives__639 = b'sub'
            break
        elif is__2(op, b'*'):
            gives__639 = b'mul'
            break
        elif is__2(op, b'/'):
            gives__639 = b'quotient'
            break
        else:
            gives__639 = b'rest'
            break
        break
    name = gives__639
    form = (b'%__(%, %)' if isSigned__1(t) else b'%U__(%, %)')
    return filled__1(form, array__([text__1(name), a, b]))


# go.sk:988
def called__4(g, v, args):
    if (asVThrough__1(v.is_) is not None):
        return filled__1(b'%(%)', array__([within__4(args.a[args.o + (n__ if (n__ := 0) < args.n else outside__(n__, args.n))]), listed__1(rest__9(args, 1))]))
    if (x := asVCallOfC__1(v.is_)) is not None:
        return filled__1(b'%(%)', array__([ofC__4(g, x.name, v.at), listed__1(args)]))
    if (x := asVCall__1(v.is_)) is not None:
        if x.of.fn_.foreign:
            return foreign__2(g, x.of, v, args)
        return filled__1(b'%(%)', array__([function__4(g, x.of), listed__1(args)]))
    if (x := asVConstruct__1(v.is_)) is not None:
        return constructed__2(g, x.of, v.t, v, args, b'made__(%)')
    if (x := asVNewConstruct__1(v.is_)) is not None:
        return constructed__2(g, x.of, to__1(v.t), v, args, b'madeNew__(%)')
    fatal__1(b'shiton: a call of nothing')


# go.sk:1684
def isNone__1(x):
    return (x is None)


# parse.sk:1123
def condition__1(p, at, chained):
    body = Body__1()
    head_ = tested__1(p, body)
    fill__1(p, body, False, False)
    other = now__1(p)
    if (not says__1(other, b'else')):
        return head_.copy__()
    if (chained or (body.chains and hasBody__1(at__90(body.steps, 0)))):
        raise Error__(error__9(other, b'an else after headers in a row: of which? Give the if a %', b'block of its own'))
    p.i = (n__ if (n__ := p.i + 1) <= 4294967295 else over__())
    if (if_ := asIf__1(head_)) is not None:
        if_.other = other
        if_.otherwise = under__1(p, True, True)
    return head_.copy__()


# parse.sk:1090
def through__2(p, body):
    at = at__8(p.tokens, (n__ if 0 <= (n__ := p.i - 1) else over__())).v
    names = Vec__25()
    pushBack__23(names, name__1(p))
    while takes__2(p, b','):
        pushBack__23(names, name__1(p))
    need__1(p, b'in')
    of = expression__1(p)
    high = None
    if takes__2(p, b'..'):
        if (size__11(names) > 1):
            raise Error__(error__2(at__8(names, 1).v, b'a range gives one number at a time'))
        high = expression__1(p)
    return asStep__11(For__1(names=taken__(names, Vec__25(), 0), of=of.copy__(), high=copy__1(high), body=body), at, at)


# tree.sk:658
def asStep__1(is_, at, first):
    return Step__1(is_, at, first)


# parse.sk:881
def stepping__1(p):
    steps = Vec__59()
    while ((not (size__29(steps) != 0)) or takes__2(p, b',')):
        first = now__1(p)
        of = expression__1(p)
        op = now__1(p)
        if isAssign__1(op):
            p.i = (n__ if (n__ := p.i + 1) <= 4294967295 else over__())
            given = Assign__1(op=op.text, to=of.copy__(), value=expression__1(p))
            pushBack__47(steps, asStep__10(given, op, first))
        else:
            pushBack__47(steps, asStep__9(Say__1(value=of.copy__()), first, first))
    return taken__(steps, Vec__59(), 0)


# tree.sk:666
def asStep__2(is_, at, first):
    return Step__1(is_, at, first)


# parse.sk:755
def within__3(p, name, gives):
    pushBack__62(p.blocks, Around__1(name, gives))
    body = under__1(p, True, gives)
    pop__9(p.blocks)
    return body


# tree.sk:674
def asStep__3(is_, at, first):
    return Step__1(is_, at, first)


# parse.sk:1033
def leaving__2(p, at):
    named = ((now__1(p).kind == 1) and (around__2(p, all__2(now__1(p).text)) is not None))
    nameless = (around__2(p, bytesOf__(b'')) is not None)
    i = size__63(p.blocks)
    while (((i > p.others) and (not named)) and (not nameless)):
        i = (n__ if 0 <= (n__ := i - 1) else over__())
        if at__104(p.blocks, i).gives:
            raise Error__(error__10(at, b'this block has a name, and its break says it: break %, %', all__2(at__104(p.blocks, i).name), bytesOf__(b'and what it gives')))
    while True:
        if (named or (not nameless)):
            gives__640 = name__1(p).text
            break
        else:
            gives__640 = text__1(b'')
            break
        break
    name = gives__640
    while True:
        if (of := around__2(p, all__2(name))) is not None:
            gives__641 = of.gives
            break
        else:
            gives__641 = False
            break
        break
    gives = gives__641
    if (not gives):
        ends__3(p)
        return asStep__12(Break__1(name=name, value=None), at, at)
    if over__1(p):
        raise Error__(error__2(at, b'this break gives no value, and its block is one'))
    return asStep__12(Break__1(name=name, value=apart__3(p, at)), at, at)


# parse.sk:775
def apart__3(p, at):
    of = value__4(p)
    if (last := ending__3(of)) is not None:
        raise Error__(error__10(last.word, b'each way of a block may % by itself: there is no value %', all__2(at.text), bytesOf__(b'for it to give')))
    end__2(p)
    return of.copy__()


# tree.sk:690
def asStep__4(is_, at, first):
    return Step__1(is_, at, first)


# tree.sk:698
def asStep__5(is_, at, first):
    return Step__1(is_, at, first)


# tree.sk:706
def asStep__6(is_, at, first):
    return Step__1(is_, at, first)


# tree.sk:714
def asStep__7(is_, at, first):
    return Step__1(is_, at, first)


# tree.sk:722
def asStep__8(is_, at, first):
    return Step__1(is_, at, first)


# parse.sk:1069
def otherwise__2(p, of, says):
    if (((not says) or ended__2(p)) or (not takes__2(p, b'else'))):
        end__2(p)
        return of.copy__()
    error = None
    then = ahead__1(p, 1)
    if (((now__1(p).kind == 1) and (not now__1(p).word)) and (says__1(then, b':') or ((then.kind == 1) and (not (then.binds != 0))))):
        error = name__1(p)
    body = under__1(p, True, False)
    return asStep__13(Otherwise__1(of=of.copy__(), error=error, body=body), of.first, of.first)


# parse.sk:1001
def names__2(p, left, at):
    all_ = Vec__61()
    pushBack__49(all_, left.copy__())
    while takes__2(p, b','):
        pushBack__49(all_, expression__1(p))
    names = Vec__25()
    for e in each__42(all_):
        if (not (asName__1(e) is not None)):
            raise Error__(error__2(e.at, b'a value of several is given to names'))
        pushBack__23(names, e.at)
    need__1(p, b'=')
    return otherwise__2(p, asStep__14(Names__1(names=taken__(names, Vec__25(), 0), value=value__4(p)), at, at), True)


# parse.sk:867
def isAssign__1(t):
    if (t.kind != 5):
        return False
    for op in split__1(bytesOf__(G__.assigns), 32):
        if same__4(t.text, op):
            return True
    return False


# tree.sk:746
def asStep__9(is_, at, first):
    return Step__1(is_, at, first)


# tree.sk:738
def asStep__10(is_, at, first):
    return Step__1(is_, at, first)


# memory.sk:58
def grow__66(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Step__1(), Step__1.copy__)


# parse.sk:745
def giving__1(p, at):
    while True:
        if (sees__1(p, b':') or isHeader__1(now__1(p))):
            gives__642 = text__1(b'')
            break
        else:
            gives__642 = name__1(p).text
            break
        break
    name = gives__642
    return asExpr__7(Giving__1(word=at, name=name, body=within__3(p, name, True)), at)


# parse.sk:409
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
        return asExpr__1(made, at)
    if takes__2(p, b'('):
        first = argument__1(p)
        if sees__1(p, b'for'):
            gathered = gathered__1(p, first.copy__())
            need__1(p, b')')
            return gathered.copy__()
        if takes__2(p, b')'):
            return asExpr__10(Within__1(of=first.copy__()), at)
        several = Several__1()
        pushBack__49(several.items, first.copy__())
        while takes__2(p, b','):
            pushBack__49(several.items, argument__1(p))
        need__1(p, b')')
        return asExpr__11(several, at)
    if takes__2(p, b'['):
        list_ = Listed__1()
        while (not takes__2(p, b']')):
            pushBack__49(list_.items, argument__1(p))
            if sees__1(p, b'for'):
                raise Error__(error__9(now__1(p), b'[a, b] is an array of so many: what comes of a for %', b'is made a list of by its type, Vec(x for x in y)'))
            if (not sees__1(p, b']')):
                need__1(p, b',')
        return asExpr__12(list_, at)
    if sees__1(p, b'c'):
        return asExpr__13(Name__1(name=ofC__1(p)), at)
    if sees__1(p, b'{'):
        raise Error__(error__2(at, b'a value has no braces: T(a, b), or T: and its fields under it'))
    return asExpr__13(Name__1(name=name__1(p).text), at)


# parse.sk:522
def postfix__1(p, first):
    left = first.copy__()
    while True:
        at = now__1(p)
        if takes__2(p, b'.'):
            name = member__1(p)
            types = Vec__44()
            if (explicit__1(p, types) or sees__1(p, b'(')):
                left.set__(called__5(p, left.copy__(), name.text, types, name))
            else:
                left.set__(asExpr__14(Field__1(of=left.copy__(), name=name.text), name))
        elif takes__2(p, b'['):
            index = expression__1(p)
            need__1(p, b']')
            left.set__(asExpr__15(Index__1(of=left.copy__(), index=index.copy__()), at))
        elif (name := asName__1(left)) is not None:
            types = Vec__44()
            if ((not explicit__1(p, types)) and (not sees__1(p, b'('))):
                return left.copy__()
            left.set__(called__5(p, None, name.name, types, left.at))
        else:
            return left.copy__()


class Vec__65(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__65(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# memory.sk:58
def grow__67(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Part__1(), Part__1.copy__)


# memory.sk:58
def grow__68(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Expr__1(), Expr__1.copy__)


# memory.sk:54
def all__102(v):
    return part__(array__(v.items.a), 0, v.count)


# style.sk:1041
def lastLine__4(all_, line):
    for l in each__43(all_):
        if (open_ := copy__4(l.open_)) is not None:
            if (loop_ := asLoop__1(open_)) is not None:
                if (close := loop_.close) is not None:
                    return close.line
            if (if_ := asIf__1(open_)) is not None:
                if (otherwise := if_.otherwise) is not None:
                    return lastLine__1(otherwise)
    l = last__1(all_)
    if (body := l.body) is not None:
        return lastLine__1(body)
    if (parts := l.parts) is not None:
        return lastLine__2(parts)
    if (args := l.args) is not None:
        return lastLine__3(args)
    return line


# memory.sk:53
def all__103(v):
    return part__(array__(v.items.a), 0, v.count)


# program.sk:155
def asValue__26(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# check.sk:2084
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


# program.sk:155
def asValue__27(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# numbers.sk:115
def foldedIn__1(op, a, b, at, t):
    if is__2(op, b'+'):
        return plus__1(a.copy__(), b.copy__())
    if is__2(op, b'-'):
        return plus__1(a.copy__(), minus__1(b.copy__()))
    if is__2(op, b'*'):
        return times__1(a.copy__(), b.copy__())
    if (is__2(op, b'/') or is__2(op, b'%')):
        if isZero__1(b.copy__()):
            raise Error__(error__2(at, b'a division by 0'))
        if is__2(op, b'/'):
            return signed__1((a.below != b.below), (a.size // some__(b.size)))
        return signed__1(a.below, (a.size % some__(b.size)))
    if (is__2(op, b'<<') or is__2(op, b'>>')):
        while True:
            if (of := t) is not None:
                gives__643 = of.count
                break
            else:
                gives__643 = 64
                break
            break
        width_ = gives__643
        if (b.below or (b.size >= width_)):
            while True:
                if (of := t) is not None:
                    gives__644 = said__5(of)
                    break
                else:
                    gives__644 = text__1(b'number')
                    break
                break
            what = gives__644
            raise Error__(error__4(at, b'a shift by % of a %', array__([said__1(b.copy__()), what])))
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


# program.sk:155
def asValue__28(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# program.sk:155
def asValue__29(is_, t, at):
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


# check.sk:1488
def unplaced__1(k, v, e):
    says_ = saysOf__1(k, e)
    params = Vec__2()
    for i in range(size__30(e.head.params)):
        if (name := at__41(e.head.params, i).name) is not None:
            got__645 = at__43(says_.types, (n__ if (n__ := i + 1) <= 4294967295 else over__())).v
            if got__645 is None:
                raise Error__(error__4(name, b'what is %? Nothing says it here: fn(%: T)', array__([name.text, name.text])))
            t = got__645
            pushBack__2(params, t)
    throws_ = e.head.throws_
    while True:
        if (t := at__43(says_.types, 0).v) is not None:
            gives__646 = t
            break
        else:
            gives__646 = to__1(lambda__1(k, v, e, all__7(params), None, throws_).t)
            break
        break
    result = gives__646
    return lambda__1(k, v, e, all__7(params), result, throws_)


# program.sk:155
def asValue__30(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# check.sk:1791
def items__1(v, at):
    if (v.t.kind == 8):
        t = maybe__1(pointer__1(to__1(v.t), v.t.changes))
        return holding__1(with__1(asValue__43(VItems__1(), t, at), v), v.holds)
    t = pointer__1(to__1(v.t), v.changes)
    return holding__1(with__1(asValue__43(VItems__1(), t, at), v), address__1(v, at).holds)


# program.sk:155
def asValue__31(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# program.sk:155
def asValue__32(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# program.sk:1631
def isClosed__1(p, t, at):
    if (t.kind != 5):
        return False
    record = record__1(p, t.name)
    if same__2(record.at.path, at.path):
        return False
    if (size__3(keptBy__1(p, record).names) != 0):
        return True
    if p.gc:
        for i in range(size__4(record.fields)):
            if (shape := copy__3(at__2(record.fields, i).said)) is not None:
                if (named_ := asNamed__1(shape)) is not None:
                    if is__2(named_.name, b'Array'):
                        return True
    return False


# calls.sk:631
def choice__1(k, name, at, fns, args, on, types):
    all_ = Vec__42()
    if (first := on) is not None:
        pushBack__41(all_, first)
    append__15(all_, args)
    fit = Vec__68()
    fitting__1(k, fns, all__57(all_), types, False, fit)
    if ((on is not None) and (not (size__70(fit) != 0))):
        fitting__1(k, fns, all__57(all_), types, True, fit)
    best = None
    count = 0
    for one_ in each__44(fit):
        least_ = True
        if (size__70(fit) > 1):
            for other in each__44(fit):
                if (not takesAll__1(k.p, other.f, one_.f)):
                    least_ = False
        if least_:
            best = one_
            count = (n__ if -2147483648 <= (n__ := count + 1) <= 2147483647 else over__())
    if (count != 1):
        unchosen__1(k, name, at, all__57(all_), (on is not None), (types.n != 0), fit, fns)
    got__647 = best
    if got__647 is None:
        fatal__1(b'shiton: no function was chosen')
    got = got__647
    inferred__1(k, got.f, all__57(got.values), got.letters)
    given_ = Vec__42()
    for i in range(size__45(got.values)):
        v = at__68(got.values, i).v
        t = replaced__1(at__13(got.f.params, i).v, got.letters)
        pushBack__41(given_, given__3(k, v, t, v.at, got.f.fields))
    return Choice__1(f=got.f, letters=got.letters, values=taken__(given_, Vec__42(), 0))


class Choice__1(Thing__):
    __slots__ = ('f', 'letters', 'values',)
    things__ = {'values': 0}

    def __init__(self, f=None, letters=None, values=None):
        self.f = f
        self.letters = letters
        self.values = Vec__42() if values is None else values

    def copy__(self):
        return Choice__1(self.f, self.letters, self.values.copy__())

    def set__(self, x):
        self.f = x.f
        self.letters = x.letters
        self.values.set__(x.values)


# calls.sk:753
def sure__1(k, f, letters, values, at):
    p = k.p
    for i in range(size__3(letters.names)):
        if (t := at__44(letters.types, i).v) is not None:
            name = at__23(letters.names, i).v
            into = 0
            for of in each__9(f.params):
                if mayChange__1(of, name):
                    into = (n__ if -2147483648 <= (n__ := into + 1) <= 2147483647 else over__())
            if (isFunctional__1(p, t) and (into != 0)):
                for j in range(values.n):
                    if says__3(at__22(f.params, j).v, name):
                        if ((into > 1) or (not mayChange__1(at__22(f.params, j).v, name))):
                            what = filled__3(b'kept by %', all__2(f.name))
                            lasts__1(k, values.a[values.o + (n__ if (n__ := j) < values.n else outside__(n__, values.n))].holds, -1, at, what, t)
    if (not f.foreign):
        return
    for i in range(size__3(letters.names)):
        if (t := at__44(letters.types, i).v) is not None:
            name = at__23(letters.names, i).v
            writes = False
            for of in each__9(f.params):
                writes = (writes or mayChange__1(of, name))
            if (writes and isShort__1(p, t)):
                raise Error__(error__6(at, array__([b"% would keep a %: a pointer is a parameter's or a ", b"local's, and %"]), array__([f.name, said__5(t), why__1(p, t)])))
            if (is__2(f.name, b'ref') or is__2(f.name, b'delete')):
                if (not has__2(p.refs, t)):
                    put__14(p.refs, t, at)
            if ((is__2(f.name, b'any') or is__2(f.name, b'as')) and (not lives__1(p, t))):
                raise Error__(error__3(at, b'an Any is of what new makes, and nothing makes % so', filled__3(b'a %', all__2(said__5(t)))))
            if (is__2(f.name, b'copy') and isOwner__1(p, t)):
                raise Error__(error__5(at, array__([b'a % is not copied: say where it is, &x, or take it from ', b'there, take(&x)']), said__5(t)))
            if is__2(f.name, b'take'):
                zeroed__1(p, t, at, text__1(b'take leaves zeros'))


# calls.sk:619
def derefed__1(v, at):
    return with__1(asValue__28(VDeref__1(), to__1(v.t), at), v)


# calls.sk:271
def heldIn__1(k, all_):
    some_ = Vec__42()
    for v in each__33(all_):
        if isHolding__1(k.p, v.t):
            pushBack__41(some_, v)
    return heldBy__1(all__57(some_))


# program.sk:155
def asValue__33(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# program.sk:155
def asValue__34(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# check.sk:1148
def ofC__3(k, name, at):
    names = k.p.names
    got = value__5(names, name, at)
    short_ = text__2(rest__2(all__2(name), 2))
    what = got.of
    if (got.group == 0):
        isCallable__1(what, name, at)
        takes_ = takesOfC__1(what)
        t = functionOfC__2(typeOfC__1(must__1(what, b'result')), all__25(takes_.of), has__13(what, b'variadic'))
        return asValue__44(VOfC__1(name=symbolOf__1(what, short_), of=what), t, at)
    if (got.group == 3):
        v = asValue__45(VPlaceOfC__1(name=short_, of=what), typeOfC__1(what), at)
        v.place = True
        v.changes = True
        return v
    if (got.group == 2):
        how = at__23(what.keys, 0).v
        of = filled__3(b'c.%', all__2(at__71(what.of, 0).v.text))
        if is__2(how, b'is'):
            return ofC__3(k, of, at)
        v = callOfC__1(k, of, array__([]), at)
        if is__2(how, b'call'):
            return v
        return behind__2(as___1(v, to__1(v.t)), at)
    t = typeOfC__1(at__71(what.of, 0).v)
    value = at__71(what.of, 1).v
    if (t.kind == 1):
        raise Error__(error__4(at, b'% is a %, and there are none in the language', array__([name, said__5(t)])))
    if (t is boolean__1()):
        return constant__1(num__3((is__2(value.text, b'true') or is__2(value.text, b'1'))), t, at)
    if (t.kind == 0):
        return constant__1(numeral__1(value), basic__1(13), at)
    if (value.kind == 2):
        return asValue__19(VText__1(bytes_=value.text), basic__1(4), at)
    return with__1(asValue__46(VCast__1(), t, at), constant__1(numeral__1(value), int__1(6), at))


# check.sk:1238
def callOfC__1(k, name, args, at):
    names = k.p.names
    got_ = find__18(names, name, 0, 1, at)
    got__648 = copy__6(got_)
    if got__648 is None:
        none__1(names, name, at)
        return constant__1(num__2(0), nothing__1(), at)
    got = got__648
    what = got.of
    isCallable__1(what, name, at)
    params = takesOfC__1(what)
    count = size__15(params.of)
    any_ = has__13(what, b'variadic')
    if ((args.n != count) and ((not any_) or (args.n < count))):
        raise Error__(error__4(at, b'% takes %%, not %', array__([name, text__1((b'at least ' if any_ else b'')), said__1(num__1(count)), said__1(num__1(args.n))])))
    given_ = Vec__42()
    for i in range(args.n):
        v = args.a[args.o + (n__ if (n__ := i) < args.n else outside__(n__, args.n))]
        if (i < count):
            pushBack__41(given_, given__1(k, v, at__22(params.of, i).v, v.at))
        else:
            pushBack__41(given_, anything__1(k, name, v))
    while True:
        if has__13(what, b'never'):
            gives__649 = basic__1(18)
            break
        else:
            gives__649 = typeOfC__1(must__1(what, b'result'))
            break
        break
    t = gives__649
    sound__1(k.p, t, at)
    symbol = symbolOf__1(what, text__2(rest__2(all__2(name), 2)))
    made = asValue__47(VCallOfC__1(name=symbol, of=what), t, at)
    append__15(made.of, all__57(given_))
    if isHolding__1(k.p, t):
        made.holds = heldIn__1(k, all__57(given_))
    return made


# program.sk:155
def asValue__35(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# program.sk:155
def asValue__36(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# program.sk:155
def asValue__37(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# calls.sk:949
def selected__1(k, e, at):
    args = e.args.of
    if ((size__41(args) != 3) or (size__54(e.types) != 0)):
        raise Error__(error__2(at, b'select takes a condition and two values'))
    test = truth__1(value__1(k, at__92(args, 0)))
    two = Pair__1(taken__1(k, value__1(k, at__92(args, 1))), taken__1(k, value__1(k, at__92(args, 2))))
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
            raise Error__(error__4(at, b'select is of a % or a %: of which?', array__([said__5(s), said__5(t)])))
    made = asValue__48(VSelect__1(), two.a.t, at)
    append__15(made.of, all__108(array__([test, two.a, two.b])))
    made.holds = both__1(two.a.holds, two.b.holds)
    return made


# calls.sk:988
def wrapOf__1(k, e, at):
    t = typeIn__1(k, e)
    if ((t.kind != 0) or (size__41(e.args.of) != 1)):
        raise Error__(error__2(at, b'wrap<T>(x) is the bits of a number that a T has'))
    v = settled__1(k, numeric__1(value__1(k, at__92(e.args.of, 0)), at))
    if (n := copy__2(v.known)) is not None:
        return constant__1(wrapped__1(t, n.copy__()), t, at)
    return with__1(asValue__38(VWrap__1(), t, at), v)


# calls.sk:1009
def pointed__1(k, e, at):
    t = typeIn__1(k, e)
    size = int__1(6)
    if (((not isAddress__1(t)) and (t is not size)) or (size__41(e.args.of) != 1)):
        raise Error__(error__1(at, array__([b'cast<*T>(p) is of a pointer, and cast<usize>(p) is where it ', b'is to'])))
    v = some__1(value__1(k, at__92(e.args.of, 0)))
    if isNumber__1(v):
        v = given__1(k, v, size, v.at)
    if ((not isAddress__1(v.t)) and ((v.t is not size) or (t is size))):
        raise Error__(error__4(v.at, b'no % is made of % so', array__([said__5(t), article__2(v.t)])))
    if (((v.t.kind == 7) and (t.kind != 7)) and (t is not size)):
        raise Error__(error__3(v.at, b'this is a %, which may be none: if x = ..., or an else', said__5(v.t)))
    for x in each__21(array__([there__1(t), there__1(v.t)])):
        if (x.kind == 6):
            if lives__1(k.p, to__1(x)):
                raise Error__(error__3(at, b'no cast is of a %: a GC has it, and moves it', said__5(x)))
    sound__1(k.p, t, at)
    made = with__1(asValue__46(VCast__1(), t, at), v)
    if (t is not size):
        made.holds = v.holds
    return made


# calls.sk:1053
def sliced__1(k, e, at):
    if ((size__41(e.args.of) != 2) or (size__54(e.types) != 0)):
        raise Error__(error__2(at, b'slice takes a pointer and a count'))
    v = some__1(value__1(k, at__92(e.args.of, 0)))
    count = given__1(k, value__1(k, at__92(e.args.of, 1)), int__1(6), at__92(e.args.of, 1).at)
    t = there__1(v.t)
    if ((t.kind != 6) or (to__1(t) is nothing__1())):
        raise Error__(error__3(v.at, b'a slice is of what a *T is to, not of a %', said__5(v.t)))
    made = asValue__49(VSliced__1(), slice___1(to__1(t), t.changes), at)
    return holding__1(with__1(with__1(made, v), count), v.holds)


# calls.sk:1069
def embedded__1(e, at):
    args = e.args.of
    if (((size__41(args) != 1) or (size__54(e.types) != 0)) or (not isString__1(at__92(args, 0)))):
        raise Error__(error__2(at, b"embed takes a file's name, a string"))
    name = string__2(at__92(args, 0).at)
    path = Vec__1()
    append__3(path, part__(all__2(at.path), 0, directory__1(all__2(at.path))))
    append__6(path, name)
    t__651 = string__1(path)
    try:
        got__650 = readAll__1(t__651)
    except Error__ as e__652:
        raise Error__(error__3(at__92(args, 0).at, b'there is no file %', name))
    of = got__650
    return asValue__50(VEmbed__1(bytes_=text__2(all__1(of))), slice___1(int__1(4), False), at)


# calls.sk:1099
def wrapsOf__1(k, e, at):
    if ((size__41(e.args.of) != 2) or (size__54(e.types) != 0)):
        raise Error__(error__3(at, b'% takes two numbers', e.name))
    op = orElse__1(wrapping__1(e.name), text__1(b'+'))
    two = peers__1(k, value__1(k, at__92(e.args.of, 0)), value__1(k, at__92(e.args.of, 1)), at)
    a = concrete__1(k, two.a)
    b = concrete__1(k, two.b)
    if (x := copy__2(a.known)) is not None:
        if (y := copy__2(b.known)) is not None:
            return constant__1(wrapped__1(a.t, folded__1(op, x.copy__(), y.copy__(), at, None)), a.t, at)
    return with__1(with__1(asValue__51(VWraps__1(op=op), a.t, at), a), b)


# program.sk:155
def asValue__38(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# program.sk:155
def asValue__39(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# program.sk:1370
def makersOf__1(p, name):
    if (known_ := get__19(p.makes, name)) is not None:
        return known_
    record = record__1(p, name)
    letters = asLetters__1(record.types)
    of = Fns__1()
    if (fns := get__3(p.functions, text__1(b'construct'))) is not None:
        for f in each__6(fns.of):
            if same__2(to__1(at__13(f.params, 0).v).name, name):
                pushBack__8(of.of, f)
    types = Vec__2()
    for x in each__28(letters.types):
        if (t := x) is not None:
            pushBack__2(types, t)
    fields = Fn__1(name=name, at=record.at, result=nothing__1(), fields=True)
    append__8(fields.letters, all__6(record.types))
    pushBack__7(fields.names, None)
    pushBack__2(fields.params, pointer__1(compound__1(5, name, all__7(types)), True))
    for i in range(size__4(record.fields)):
        field = at__2(record.fields, i)
        pushBack__7(fields.names, field.name)
        pushBack__2(fields.params, typeOf__1(p, field, letters))
    right = (not record.foreign)
    if (layout := record.layout) is not None:
        right = layout.plain
    for f in each__6(of.of):
        if (takesAll__1(p, fields, f) and takesAll__1(p, f, fields)):
            right = False
    if right:
        pushBack__8(of.of, fields)
    put__24(p.makes, name, of)
    return of


# program.sk:155
def asValue__40(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# memory.sk:114
def at__98(v, i):
    return item__(all__109(v), i)


# program.sk:155
def asValue__41(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# program.sk:155
def asValue__42(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# memory.sk:107
def append__17(v, items):
    grow__55(v, (n__ if (n__ := v.count + items.n) <= 4294967295 else over__()))
    copyThings__(part__(array__(v.items.a), v.count, items.n), items, Shape__1.copy__, 0)
    v.count = (n__ if (n__ := v.count + items.n) <= 4294967295 else over__())


# memory.sk:58
def grow__69(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Which__1(), Which__1.copy__)


# calls.sk:173
def partAt__1(k, t, index, at):
    i = given__1(k, value__1(k, index), int__1(6), index.at)
    if (t.kind != 9):
        raise Error__(error__3(at, b'a % has no index', said__5(t)))
    if (n := copy__2(i.known)) is not None:
        if (n.size < t.count):
            return (n.size & 4294967295)
    raise Error__(error__3(at, b'which of the % is this? A number the compiler knows says', said__1(num__1(t.count))))


# memory.sk:117
def each__40(v):
    for i in range(size__71(v)):
        yield at__69(v, i).copy__()


# calls.sk:103
def said__7(w):
    if isNamed__2(w.copy__()):
        return w.name
    return filled__3(b'[%]', all__2(said__1(num__1(w.index))))


# check.sk:307
def lasts__2(k, held, depth_, at, what, t, count):
    made = Lasting__1(held=held, depth=depth_, at=at, what=what, t=t)
    for i in range(1, count):
        if (here := at__78(k.frames, i).v.here) is not None:
            pushBack__13(made.within, here)
    pushBack__63(k.checks, made)


# memory.sk:86
def pushBack__57(v, item):
    grow__77(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__653 = item.copy__()
    (s__654 := array__(v.items.a)).a[s__654.o + (n__ if (n__ := v.count) < s__654.n else outside__(n__, s__654.n))].set__(t__653)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# map.sk:154
def each__41(m):
    for i in range(size__72(m)):
        yield (at__53(m.entries, i).key, at__53(m.entries, i).value)


# numbers.sk:179
def digit__1(b):
    if isDigit__1(b):
        return (n__ if 0 <= (n__ := b - 48) else over__())
    if ((b >= 97) and (b <= 102)):
        return (n__ if (n__ := (n__ if 0 <= (n__ := b - 97) else over__()) + 10) <= 255 else over__())
    if ((b >= 65) and (b <= 70)):
        return (n__ if (n__ := (n__ if 0 <= (n__ := b - 65) else over__()) + 10) <= 255 else over__())
    return 99


# numbers.sk:245
def hexed__1(n):
    digits = Vec__1()
    left = n
    while True:
        pushBack__1(digits, (s__655 := bytesOf__(b'0123456789abcdef')).a[s__655.o + (n__ if (n__ := ((left & 15) & 4294967295)) < s__655.n else outside__(n__, s__655.n))])
        left = (left >> 4)
        if not (left != 0):
            break
    made = Vec__1()
    append__2(made, b'0x')
    while (size__1(digits) != 0):
        got__656 = pop__10(digits)
        if got__656 is None:
            fatal__1(b'sk: no digit')
        digit_ = got__656
        pushBack__1(made, digit_)
    return text__2(all__1(made))


# numbers.sk:290
def escaped__1(at, letter):
    if (letter == 48):
        return 0
    of = bytesOf__(G__.escapes)
    i = 0
    while (i < of.n):
        if (of.a[of.o + (n__ if (n__ := i) < of.n else outside__(n__, of.n))] == letter):
            return of.a[of.o + (n__ if (n__ := (n__ if (n__ := i + 1) <= 4294967295 else over__())) < of.n else outside__(n__, of.n))]
        i = (n__ if (n__ := i + 2) <= 4294967295 else over__())
    raise Error__(error__3(at, b'no escape \\%', text__2(all__110(array__(bytearray([letter]))))))


# memory.sk:86
def pushBack__58(v, item):
    grow__78(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__657 = item.copy__()
    (s__658 := array__(v.items.a)).a[s__658.o + (n__ if (n__ := v.count) < s__658.n else outside__(n__, s__658.n))].set__(t__657)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# memory.sk:82
def cut__4(v, count):
    v.count = part__(all__111(v), 0, count).n


# steps.sk:340
def goes__2(v, t):
    s = v.t
    if (s is t):
        return True
    if (t.kind == 7):
        if ((s.kind == 14) or goes__2(v, to__1(t))):
            return True
    if (s.kind == 13):
        return suits__1(v, t)
    if (((s.kind == 0) and (t.kind == 0)) and widens__1(s, t)):
        return True
    return ((s.kind != 14) and relaxed__1(s, t, Letters__1()))


# memory.sk:113
def at__99(v, i):
    return (s__659 := all__112(v)).a[s__659.o + (n__ if (n__ := i) < s__659.n else outside__(n__, s__659.n))]


# memory.sk:53
def all__104(v):
    return part__(array__(v.items.a), 0, v.count)


# map.sk:91
def has__14(m, key):
    return (which__22(m, key) is not None)


class Vec__66(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__66(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# memory.sk:52
def size__68(v):
    return v.count


# memory.sk:113
def at__100(v, i):
    return (s__660 := all__113(v)).a[s__660.o + (n__ if (n__ := i) < s__660.n else outside__(n__, s__660.n))]


# calls.sk:517
def isNamedSo__1(k, name, of, letters):
    known_ = Letters__1()
    for i in range(size__3(letters.names)):
        if (t := at__43(letters.types, i).v) is not None:
            if (t.kind != 13):
                put__11(known_, at__6(letters.names, i).v, t)
    fits_ = None
    count = 0
    fns = orElse__4(get__3(k.p.functions, name), Fns__1())
    for f in each__6(fns.of):
        if ((not (size__3(f.letters) != 0)) and (not f.yields)):
            as__ = copied__2(known_)
            if unified__1(function__5(f.result, all__7(f.params), f.throws_), of, as__):
                fits_ = as__
                count = (n__ if -2147483648 <= (n__ := count + 1) <= 2147483647 else over__())
    if (count != 1):
        return False
    if (fit_ := fits_) is not None:
        for i in range(size__3(fit_.names)):
            put__11(letters, at__23(fit_.names, i).v, at__44(fit_.types, i).v)
    return True


# memory.sk:58
def grow__70(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Num__1(), Num__1.copy__)


# numbers.sk:23
def isLess__1(a, b):
    if (a.below != b.below):
        return a.below
    return ((b.size < a.size) if a.below else (a.size < b.size))


# memory.sk:54
def all__105(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:58
def grow__71(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Keyed__16(), Keyed__16.copy__)


# memory.sk:53
def all__106(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:114
def at__101(v, i):
    return (s__661 := all__114(v)).a[s__661.o + (n__ if (n__ := i) < s__661.n else outside__(n__, s__661.n))]


# memory.sk:52
def size__69(v):
    return v.count


# map.sk:118
def grow__72(m):
    count = max__1((n__ if (n__ := size__26(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__2(m.slots, count)
    for i in range(size__69(m.entries)):
        slot__17(m, at__101(m.entries, i).hash_, i)


# map.sk:128
def slot__17(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__9(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__9(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())


# memory.sk:86
def pushBack__59(v, item):
    grow__79(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__662 = item.copy__()
    (s__663 := array__(v.items.a)).a[s__663.o + (n__ if (n__ := v.count) < s__663.n else outside__(n__, s__663.n))].set__(t__662)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# typed.sk:1230
def asAct__15(is_, at):
    return Act__1(is_, at)


# memory.sk:58
def grow__73(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Gives__1(), Gives__1.copy__)


# memory.sk:113
def at__102(v, i):
    return item__(all__115(v), i)


# typed.sk:1302
def asAct__16(is_, at):
    return Act__1(is_, at)


# typed.sk:1310
def asAct__17(is_, at):
    return Act__1(is_, at)


# program.sk:534
def isVariable__1(p, name):
    if (g := get__6(p.globals_, name)) is not None:
        return (not g.fixed)
    return False


# steps.sk:646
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


# steps.sk:769
def isMaking__1(k, of):
    place = of
    while ((asVField__1(place.is_) is not None) or ((asVIndex__1(place.is_) is not None) and (at__59(place.of, 0).v.t.kind == 9))):
        place = at__59(place.of, 0).v
    if (x := k.of) is not None:
        if is__2(x.fn_.name, b'construct'):
            if (asVDeref__1(place.is_) is not None):
                if (local := asVLocal__1(at__59(place.of, 0).v.is_)) is not None:
                    return (local.of is at__26(x.vars_, 0).v)
    return False


# steps.sk:881
def nameIn__1(s):
    if (names := asNames__1(s)) is not None:
        return at__8(names.names, 0).v.text
    if (local := asLocal__1(s)) is not None:
        return local.name.text
    if (assign := asAssign__1(s)) is not None:
        if (name := asName__1(assign.to)) is not None:
            return name.name
    return text__1(b'value')


# memory.sk:58
def grow__74(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resize__(v.items, room, None)


# python.sk:516
def pyOf__2(unread__664, unread__665, unread__666):
    fatal__1(b'shiton: a number nobody knows, in Python')


# python.sk:520
def pyOf__3(unread__667, unread__668, unread__669):
    return text__1(b'None')


# python.sk:524
def pyOf__4(unread__670, x, unread__671):
    return inPython__1(all__2(x.bytes_))


# python.sk:528
def pyOf__5(unread__672, x, unread__673):
    return filled__1(b'bytesOf__(%)', array__([inPython__1(all__2(x.bytes_))]))


# python.sk:560
def pyOf__6(y, x, v):
    notByHand__1(v)
    return function__2(y, x.of)


# python.sk:575
def pyOf__7(y, x, v):
    return ofC__2(y, x.name, v.at)


# python.sk:579
def pyOf__8(y, x, v):
    return ofC__2(y, x.name, v.at)


# python.sk:593
def pyOf__9(unread__674, x, v):
    if (x.of.kind != 0):
        raise Error__(noPython__1(v.at, b'does not know how large a % is', array__([said__5(x.of)])))
    return said__1(num__1((x.of.count // 8)))


# python.sk:600
def pyOf__10(y, x, unread__675):
    return local__2(y, x.of, False)


# python.sk:624
def pyOf__11(y, x, unread__676):
    of = x.of
    if (name := of.called) is not None:
        return name
    name = filled__1(b'G__.%', array__([own__2(y, of.name)]))
    of.called = name
    t = knownGlobal__1(y.p, of)
    was = Vec__4()
    swap__(was, y.lines, 0)
    deep = y.deep
    frame = y.frame
    y.deep = 0
    y.frame = pyFrame__1(None, True, text__1(b'mine__'))
    while True:
        if (v := of.value) is not None:
            gives__677 = given__6(y, v)
            break
        else:
            gives__677 = zero__1(y, t)
            break
        break
    value = gives__677
    say__3(y, b'% = %', array__([name, value]))
    append__8(y.globals_, all__6(y.lines))
    y.deep = deep
    y.frame = frame
    swap__(was, y.lines, 0)
    return name


# python.sk:652
def pyOf__12(unread__678, unread__679, unread__680):
    fatal__1(b'shiton: functions of a name, in Python')


# python.sk:656
def pyOf__13(unread__681, unread__682, unread__683):
    fatal__1(b'shiton: what is to be made, in Python')


# python.sk:660
def pyOf__14(unread__684, unread__685, unread__686):
    fatal__1(b'shiton: a function of no type, in Python')


# python.sk:1261
def pyOf__15(y, x, v):
    notByHand__1(v)
    vars_ = Vec__22()
    for of in each__22(x.of.vars_):
        pushBack__11(vars_, of)
    return made__2(y, all__13(vars_), x.of.throws_, all__12(x.of.body))


# python.sk:1271
def pyOf__16(y, x, unread__687):
    return filled__1(b'Iter__(%)', array__([made__2(y, array__([]), False, all__56(x.steps))]))


# python.sk:1277
def pyOf__17(y, x, unread__688):
    call_ = x.of
    got__689 = asVCall__1(call_.is_)
    if got__689 is None:
        fatal__1(b'shiton: a call for later of nothing')
    of = got__689
    all_ = Vec__4()
    name = function__2(y, of.of)
    args = several__1(y, all__57(call_.of))
    if call_.throws_:
        y.frame.lands = True
        pushBack__3(all_, text__1(b'thrown__'))
        pushBack__3(all_, y.frame.mine)
    pushBack__3(all_, name)
    append__8(all_, all__6(args.of))
    return filled__1(b'Iter__(%)', array__([listed__1(all__6(all_))]))


# python.sk:1158
def pyOf__18(y, unread__690, v):
    raised__2(y)
    return py__1(y, at__68(v.of, 0).v)


# python.sk:904
def pyOf__19(y, unread__691, v):
    double = (isDouble__1(v.t) and (not isDouble__1(at__68(v.of, 0).v.t)))
    return filled__1((b'(%,)' if double else b'%'), array__([given__6(y, at__68(v.of, 0).v)]))


# python.sk:894
def pyOf__20(y, unread__692, v):
    return given__6(y, at__68(v.of, 0).v)


# python.sk:913
def pyOf__21(y, unread__693, v):
    of = py__1(y, at__68(v.of, 0).v)
    if (at__68(v.of, 0).v.t is boolean__1()):
        return filled__1(b'int(%)', array__([of]))
    return around__1(v.t, of)


# python.sk:922
def pyOf__22(y, unread__694, v):
    of = py__1(y, at__68(v.of, 0).v)
    if (at__68(v.of, 0).v.t is boolean__1()):
        return filled__1(b'int(%)', array__([of]))
    return fits__2(v.t, of, True, True)


# python.sk:935
def pyOf__23(y, unread__695, v):
    s = there__1(at__68(v.of, 0).v.t)
    t = there__1(v.t)
    of = py__1(y, at__68(v.of, 0).v)
    if (s is t):
        return of
    if ((s.kind == 6) and (t.kind == 6)):
        if ((not isThing__1(to__1(s))) and (not isThing__1(to__1(t)))):
            return of
    if ((t.kind == 4) and isOfBytes__1(s)):
        return filled__1(b'text__(%)', array__([of]))
    if ((s.kind == 4) and isOfBytes__1(t)):
        return filled__1(b"Item__(% + b'\\0', 0)", array__([of]))
    raise Error__(noPython__1(v.at, b'has no cast of a % to a %', array__([said__5(at__68(v.of, 0).v.t), said__5(v.t)])))


# python.sk:870
def pyOf__24(y, unread__696, v):
    may = (at__68(v.of, 0).v.t.kind == 7)
    return filled__1((b'(% is not None)' if may else b'(% != 0)'), array__([py__1(y, at__68(v.of, 0).v)]))


# python.sk:850
def pyOf__25(y, unread__697, v):
    return filled__1(b'(not %)', array__([py__1(y, at__68(v.of, 0).v)]))


# python.sk:855
def pyOf__26(y, x, v):
    a = at__68(v.of, 0).v
    b = at__68(v.of, 1).v
    if (not hasSteps__1(b)):
        return filled__1(b'(% % %)', array__([py__1(y, a), x.op, py__1(y, b)]))
    got = kept__1(y, py__1(y, a), b't')
    say__4(y, (b'if %:' if is__2(x.op, b'and') else b'if not %:'), got)
    y.deep = (n__ if (n__ := y.deep + 1) <= 4294967295 else over__())
    say__3(y, b'% = %', array__([got, py__1(y, b)]))
    y.deep = (n__ if 0 <= (n__ := y.deep - 1) else over__())
    return got


# python.sk:877
def pyOf__27(y, x, v):
    a = at__68(v.of, 0).v
    b = at__68(v.of, 1).v
    two = several__2(y, all__57(v.of), True)
    t = there__1(a.t)
    op = x.op
    if (((asVNull__1(a.is_) is not None) or (asVNull__1(b.is_) is not None)) or ((t.kind == 6) and isThing__1(to__1(t)))):
        op = text__1((b'is' if is__2(op, b'==') else b'is not'))
    return filled__1(b'(% % %)', array__([at__6(two.of, 0).v, op, at__6(two.of, 1).v]))


# python.sk:788
def pyOf__28(y, x, v):
    two = several__1(y, all__57(v.of))
    return operated__1(x.op, v.t, at__6(two.of, 0).v, at__6(two.of, 1).v, copy__2(at__68(v.of, 1).v.known))


# python.sk:835
def pyOf__29(y, x, v):
    two = several__1(y, all__57(v.of))
    return around__1(v.t, filled__1(b'(% % %)', array__([at__6(two.of, 0).v, x.op, at__6(two.of, 1).v])))


# python.sk:840
def pyOf__30(y, unread__698, v):
    of = py__1(y, at__68(v.of, 0).v)
    if isSigned__1(v.t):
        return filled__1(b'(~%)', array__([of]))
    most = (18446744073709551615 >> by__((n__ if 0 <= (n__ := 64 - v.t.count) else over__()), 64))
    return filled__1(b'(% ^ %)', array__([of, said__1(num__5(most))]))


# python.sk:959
def pyOf__31(y, unread__699, v):
    if (hasSteps__1(at__68(v.of, 1).v) or hasSteps__1(at__68(v.of, 2).v)):
        raise Error__(error__2(v.at, b'the Python has no block in a select'))
    a = given__6(y, at__68(v.of, 1).v)
    test = py__1(y, at__68(v.of, 0).v)
    return filled__1(b'(% if % else %)', array__([a, test, given__6(y, at__68(v.of, 2).v)]))


# python.sk:664
def pyOf__32(y, x, v):
    class__1(y, at__68(v.of, 0).v.t)
    return filled__1(b'%.%', array__([py__1(y, at__68(v.of, 0).v), own__2(y, x.name)]))


# python.sk:669
def pyOf__33(unread__700, x, v):
    raise Error__(noPython__1(v.at, b'has no %, which is some bits', array__([x.name])))


# python.sk:735
def pyOf__34(y, unread__701, v):
    two = several__2(y, all__57(v.of), True)
    of = at__6(two.of, 0).v
    at = at__6(two.of, 1).v
    if (at__68(v.of, 0).v.t.kind == 9):
        return filled__1(b'%[%]', array__([of, within__2(at, v)]))
    s = of
    first = of
    if (not isName__1(all__2(of))):
        s = named__5(y, b's')
        first = filled__1(b'(% := %)', array__([s, of]))
    return filled__1(b'%.a[%.o + (n__ if (n__ := %) < %.n else outside__(n__, %.n))]', array__([first, s, at, s, s]))


# python.sk:673
def pyOf__35(y, unread__702, v):
    return filled__1((b'%' if isThing__1(v.t) else b'%.v'), array__([py__1(y, at__68(v.of, 0).v)]))


# python.sk:677
def pyOf__36(y, unread__703, v):
    return whereIs__1(y, at__68(v.of, 0).v)


# python.sk:781
def pyOf__37(y, unread__704, v):
    of = at__68(v.of, 0).v
    ofNoThings__1(v, to__1(of.t))
    form = (b'items__(%)' if (of.t.kind == 8) else b'Item__(%, 0)')
    return filled__1(form, array__([py__1(y, of)]))


# python.sk:777
def pyOf__38(y, unread__705, v):
    return filled__1(b'%.n', array__([py__1(y, at__68(v.of, 0).v)]))


# python.sk:756
def pyOf__39(y, unread__706, v):
    return filled__1(b'array__(%)', array__([py__1(y, at__68(v.of, 0).v)]))


# python.sk:765
def pyOf__40(y, unread__707, v):
    ofNoThings__1(v, to__1(v.t))
    two = several__1(y, all__57(v.of))
    return filled__1(b'sliced__(%, %)', array__([at__6(two.of, 0).v, at__6(two.of, 1).v]))


# python.sk:761
def pyOf__41(y, unread__708, v):
    return filled__1(b'array__(%)', array__([py__1(y, at__68(v.of, 0).v)]))


# python.sk:978
def pyOf__42(y, unread__709, v):
    form = (b'bytearray([%])' if isByte__1(to__1(v.t)) else b'[%]')
    return filled__1(form, array__([listed__1(all__6(several__1(y, all__57(v.of)).of))]))


# python.sk:974
def pyOf__43(y, unread__710, v):
    return filled__1(b'(%)', array__([listed__1(all__6(several__1(y, all__57(v.of)).of))]))


# python.sk:983
def pyOf__44(y, x, v):
    all_ = several__1(y, all__57(v.of))
    return whole__2(y, v.t, x.which, all__6(all_.of))


# python.sk:988
def pyOf__45(y, x, v):
    all_ = several__1(y, all__57(v.of))
    return whole__2(y, to__1(v.t), x.which, all__6(all_.of))


# python.sk:968
def pyOf__46(y, unread__711, v):
    class_ = class__1(y, v.t)
    all_ = several__1(y, all__57(v.of))
    return filled__1(b'%(%)', array__([class_, listed__1(all__6(all_.of))]))


# python.sk:1041
def pyOf__47(y, unread__712, v):
    return call__1(y, v)


# python.sk:1045
def pyOf__48(y, unread__713, v):
    return call__1(y, v)


# python.sk:1030
def pyOf__49(y, unread__714, v):
    return call__1(y, v)


# python.sk:1033
def pyOf__50(y, unread__715, v):
    return call__1(y, v)


# python.sk:1037
def pyOf__51(y, unread__716, v):
    return call__1(y, v)


# python.sk:1018
def pyOf__52(y, x, v):
    got__717 = x.of.label
    if got__717 is None:
        fatal__1(b'shiton: a block that gives, and no label')
    label = got__717
    got = named__5(y, b'gives')
    label.into = got
    label.t = v.t
    does__8(y, x.of)
    return got


# python.sk:1013
def pyOf__53(unread__718, x, unread__719):
    got__720 = x.text
    if got__720 is None:
        fatal__1(b'shiton: what an else is of, and nothing is there')
    got = got__720
    return got


# memory.sk:54
def all__107(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:58
def grow__75(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Keyed__7(), Keyed__7.copy__)


# memory.sk:58
def grow__76(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resize__(v.items, room, None)


# names.sk:47
def takes__5(r, b):
    if (now__2(r) != b):
        return False
    r.at = (n__ if (n__ := r.at + 1) <= 4294967295 else over__())
    return True


# memory.sk:86
def pushBack__60(v, item):
    grow__80(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__721 := array__(v.items.a)).a[s__721.o + (n__ if (n__ := v.count) < s__721.n else outside__(n__, s__721.n))] = item
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# names.sk:95
def string__3(r):
    need__2(r, 34)
    s = rest__2(all__2(r.of), r.at)
    made = Vec__1()
    i = 0
    while (s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))] != 34):
        if (s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))] != 92):
            pushBack__1(made, s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))])
        else:
            i = (n__ if (n__ := i + 1) <= 4294967295 else over__())
            if (s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))] == 117):
                n = 0
                for b in each__17(part__(s, (n__ if (n__ := i + 1) <= 4294967295 else over__()), 4)):
                    n = (n__ if (n__ := (n__ if (n__ := n * 16) <= 4294967295 else over__()) + digit__1(b)) <= 4294967295 else over__())
                pushBack__1(made, (n__ if 0 <= (n__ := n) <= 255 else over__()))
                i = (n__ if (n__ := i + 4) <= 4294967295 else over__())
            else:
                pushBack__1(made, unescaped__1(s.a[s.o + (n__ if (n__ := i) < s.n else outside__(n__, s.n))]))
        i = (n__ if (n__ := i + 1) <= 4294967295 else over__())
    r.at = (n__ if (n__ := r.at + (n__ if (n__ := i + 1) <= 4294967295 else over__())) <= 4294967295 else over__())
    return text__2(all__1(made))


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
    return (isWord__1(b) or has__1(bytesOf__(b'-+.'), b))


# typed.sk:637
def goOf__1(g, x, v):
    if (xx := asVConst__1(x)) is not None:
        return goOf__2(g, xx, v)
    if (xx := asVNull__1(x)) is not None:
        return goOf__3(g, xx, v)
    if (xx := asVText__1(x)) is not None:
        return goOf__4(g, xx, v)
    if (xx := asVEmbed__1(x)) is not None:
        return goOf__5(g, xx, v)
    if (xx := asVFunction__1(x)) is not None:
        return goOf__6(g, xx, v)
    if (xx := asVOfC__1(x)) is not None:
        return goOf__7(g, xx, v)
    if (xx := asVPlaceOfC__1(x)) is not None:
        return goOf__8(g, xx, v)
    if (xx := asVSize__1(x)) is not None:
        return goOf__9(g, xx, v)
    if (xx := asVLocal__1(x)) is not None:
        return goOf__10(g, xx, v)
    if (xx := asVGlobal__1(x)) is not None:
        return goOf__11(g, xx, v)
    if (xx := asVNamed__1(x)) is not None:
        return goOf__12(g, xx, v)
    if (xx := asVMade__1(x)) is not None:
        return goOf__13(g, xx, v)
    if (xx := asVUntyped__1(x)) is not None:
        return goOf__14(g, xx, v)
    if (xx := asVLambda__1(x)) is not None:
        return goOf__15(g, xx, v)
    if (xx := asVClosure__1(x)) is not None:
        return goOf__16(g, xx, v)
    if (xx := asVLater__1(x)) is not None:
        return goOf__17(g, xx, v)
    if (xx := asVRaise__1(x)) is not None:
        return goOf__18(g, xx, v)
    if (xx := asVAs__1(x)) is not None:
        return goOf__19(g, xx, v)
    if (xx := asVWiden__1(x)) is not None:
        return goOf__20(g, xx, v)
    if (xx := asVWrap__1(x)) is not None:
        return goOf__21(g, xx, v)
    if (xx := asVTo__1(x)) is not None:
        return goOf__22(g, xx, v)
    if (xx := asVCast__1(x)) is not None:
        return goOf__23(g, xx, v)
    if (xx := asVTruth__1(x)) is not None:
        return goOf__24(g, xx, v)
    if (xx := asVNot__1(x)) is not None:
        return goOf__25(g, xx, v)
    if (xx := asVLogic__1(x)) is not None:
        return goOf__26(g, xx, v)
    if (xx := asVCompare__1(x)) is not None:
        return goOf__27(g, xx, v)
    if (xx := asVBinary__1(x)) is not None:
        return goOf__28(g, xx, v)
    if (xx := asVWraps__1(x)) is not None:
        return goOf__29(g, xx, v)
    if (xx := asVFlip__1(x)) is not None:
        return goOf__30(g, xx, v)
    if (xx := asVSelect__1(x)) is not None:
        return goOf__31(g, xx, v)
    if (xx := asVField__1(x)) is not None:
        return goOf__32(g, xx, v)
    if (xx := asVBits__1(x)) is not None:
        return goOf__33(g, xx, v)
    if (xx := asVIndex__1(x)) is not None:
        return goOf__34(g, xx, v)
    if (xx := asVDeref__1(x)) is not None:
        return goOf__35(g, xx, v)
    if (xx := asVAddress__1(x)) is not None:
        return goOf__36(g, xx, v)
    if (xx := asVItems__1(x)) is not None:
        return goOf__37(g, xx, v)
    if (xx := asVCount__1(x)) is not None:
        return goOf__38(g, xx, v)
    if (xx := asVSlice__1(x)) is not None:
        return goOf__39(g, xx, v)
    if (xx := asVSliced__1(x)) is not None:
        return goOf__40(g, xx, v)
    if (xx := asVListed__1(x)) is not None:
        return goOf__41(g, xx, v)
    if (xx := asVList__1(x)) is not None:
        return goOf__42(g, xx, v)
    if (xx := asVTuple__1(x)) is not None:
        return goOf__43(g, xx, v)
    if (xx := asVWhole__1(x)) is not None:
        return goOf__44(g, xx, v)
    if (xx := asVNew__1(x)) is not None:
        return goOf__45(g, xx, v)
    if (xx := asVMake__1(x)) is not None:
        return goOf__46(g, xx, v)
    if (xx := asVConstruct__1(x)) is not None:
        return goOf__47(g, xx, v)
    if (xx := asVNewConstruct__1(x)) is not None:
        return goOf__48(g, xx, v)
    if (xx := asVCall__1(x)) is not None:
        return goOf__49(g, xx, v)
    if (xx := asVCallOfC__1(x)) is not None:
        return goOf__50(g, xx, v)
    if (xx := asVThrough__1(x)) is not None:
        return goOf__51(g, xx, v)
    if (xx := asVBlock__1(x)) is not None:
        return goOf__52(g, xx, v)
    if (xx := asVGot__1(x)) is not None:
        return goOf__53(g, xx, v)
    fatal__1(b'sk: a Kind of none')


# go.sk:448
def isMade__3(v):
    is_ = v.is_
    return (((((asVFunction__1(is_) is not None) or (asVLambda__1(is_) is not None)) or (asVOfC__1(is_) is not None)) or (asVClosure__1(is_) is not None)) or (asVLater__1(is_) is not None))


class Vec__67(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__67(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# memory.sk:86
def pushBack__61(v, item):
    grow__81(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__722 := array__(v.items.a)).a[s__722.o + (n__ if (n__ := v.count) < s__722.n else outside__(n__, s__722.n))] = item
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# memory.sk:114
def at__103(v, i):
    return item__(all__116(v), i)


# go.sk:327
def isCall__1(v):
    is_ = v.is_
    if (asVRaise__1(is_) is not None):
        return isCall__1(at__59(v.of, 0).v)
    if (call := asVCall__1(is_)) is not None:
        return ((not call.of.fn_.foreign) or is__2(call.of.fn_.name, b'take'))
    return (((((asVCallOfC__1(is_) is not None) or (asVThrough__1(is_) is not None)) or (asVConstruct__1(is_) is not None)) or (asVNewConstruct__1(is_) is not None)) or (asVLater__1(is_) is not None))


# go.sk:460
def within__4(s):
    first = (s__723 := all__2(s)).a[s__723.o + (n__ if (n__ := 0) < s__723.n else outside__(n__, s__723.n))]
    if ((first == 40) or isWord__1(first)):
        return s
    return filled__1(b'(%)', array__([s]))


# go.sk:539
def ofC__4(g, name, at):
    if (not has__4(g.cs, name)):
        raise Error__(no__1(at, b'c.%: bin/shiton/rt.go is where it would be', name))
    return filled__1(b'c__%', array__([name]))


# go.sk:1034
def foreign__2(g, of, v, args):
    name = of.fn_.name
    if is__2(name, b'all'):
        return behind__3(g, at__68(v.of, 0).v)
    if is__2(name, b'as'):
        got__724 = at__44(of.letters.types, 0).v
        if got__724 is None:
            fatal__1(b'shiton: as<T>() of no T')
        t = got__724
        return filled__1(b'as__[%](%)', array__([goType__1(g, t), args.a[args.o + (n__ if (n__ := 0) < args.n else outside__(n__, args.n))]]))
    if is__2(name, b'any'):
        return filled__1(b'any(%)', array__([args.a[args.o + (n__ if (n__ := 0) < args.n else outside__(n__, args.n))]]))
    return filled__1(b'%__(%)', array__([name, listed__1(args)]))


# go.sk:1011
def constructed__2(g, of, t, v, args, form):
    all_ = Vec__4()
    pushBack__3(all_, text__1(b'x__'))
    append__8(all_, args)
    made = filled__1(b'func(x__ *%) { %(%) }', array__([goType__1(g, t), function__4(g, of), listed__1(all__6(all_))]))
    if (v.throws_ and ends__2(g.p, t)):
        return filled__1(b'madeOrEnded__(%, %)', array__([made, ender__1(g, t)]))
    return filled__1(form, array__([made]))


# parse.sk:1112
def tested__1(p, body):
    at = at__8(p.tokens, (n__ if 0 <= (n__ := p.i - 1) else over__())).v
    name = None
    if ((now__1(p).kind == 1) and says__1(ahead__1(p, 1), b'=')):
        name = name__1(p)
        need__1(p, b'=')
    return asStep__15(If__1(name=name, test=expression__1(p), body=body, other=None, otherwise=None), at, at)


# parse.sk:1147
def hasBody__1(s):
    return ((((((asIf__1(s) is not None) or (asFor__1(s) is not None)) or (asLoop__1(s) is not None)) or (asStepping__1(s) is not None)) or (asBlock__1(s) is not None)) or (asOtherwise__1(s) is not None))


# tree.sk:650
def asStep__11(is_, at, first):
    return Step__1(is_, at, first)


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


# memory.sk:86
def pushBack__62(v, item):
    grow__82(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__725 = item.copy__()
    (s__726 := array__(v.items.a)).a[s__726.o + (n__ if (n__ := v.count) < s__726.n else outside__(n__, s__726.n))].set__(t__725)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# memory.sk:99
def pop__9(v):
    if (not (v.count != 0)):
        return None
    v.count = (n__ if 0 <= (n__ := v.count - 1) else over__())
    return (s__727 := array__(v.items.a)).a[s__727.o + (n__ if (n__ := v.count) < s__727.n else outside__(n__, s__727.n))].copy__()


# parse.sk:1021
def around__2(p, name):
    i = size__63(p.blocks)
    while (i > p.others):
        i = (n__ if 0 <= (n__ := i - 1) else over__())
        if same__4(at__105(p.blocks, i).name, name):
            return at__105(p.blocks, i).copy__()
    return None


# memory.sk:114
def at__104(v, i):
    return (s__728 := all__117(v)).a[s__728.o + (n__ if (n__ := i) < s__728.n else outside__(n__, s__728.n))]


# tree.sk:682
def asStep__12(is_, at, first):
    return Step__1(is_, at, first)


# tree.sk:754
def asStep__13(is_, at, first):
    return Step__1(is_, at, first)


# memory.sk:117
def each__42(v):
    for i in range(size__41(v)):
        yield at__50(v, i).copy__()


# tree.sk:730
def asStep__14(is_, at, first):
    return Step__1(is_, at, first)


# tree.sk:366
def asExpr__7(is_, at):
    return Expr__1(is_, at)


# tree.sk:358
def asExpr__8(is_, at):
    return Expr__1(is_, at)


# tree.sk:326
def asExpr__9(is_, at):
    return Expr__1(is_, at)


# parse.sk:578
def args__1(p):
    args = Args__1()
    need__1(p, b'(')
    while (not takes__2(p, b')')):
        pushBack__49(args.of, argument__1(p))
        if sees__1(p, b'for'):
            if (size__41(args.of) > 1):
                raise Error__(error__9(now__1(p), b'what a for gives is in brackets of its own when it %', b'is not all that is given: f(a, (x for x in y))'))
            t__729 = gathered__1(p, at__92(args.of, 0).copy__())
            at__92(args.of, 0).set__(t__729)
            need__1(p, b')')
            return args
        if (not sees__1(p, b')')):
            need__1(p, b',')
    return args


# parse.sk:603
def argument__1(p):
    if (not sees__1(p, b'fn')):
        return expression__1(p)
    p.inside = (n__ if (n__ := p.inside + 1) <= 4294967295 else over__())
    made = made__1(p)
    p.inside = (n__ if 0 <= (n__ := p.inside - 1) else over__())
    return made.copy__()


# parse.sk:487
def gathered__1(p, item):
    all_ = Gather__1(item=item.copy__())
    token = now__1(p)
    under = None
    while (not sees__1(p, b')')):
        head = now__1(p)
        body = Body__1()
        while True:
            if takes__2(p, b'for'):
                gives__730 = through__2(p, body)
                break
            elif takes__2(p, b'if'):
                gives__730 = tested__1(p, body)
                break
            else:
                raise Error__(error__11(head, b'what a for gives goes on with a for or an if, or ends: % %', b"')' is needed here, not", all__2(said__6(head))))
            break
        head_ = gives__730
        pushBack__47(all_.heads, head_.copy__())
        if (around := under) is not None:
            pushBack__47(around.steps, head_.copy__())
            around.chains = True
        under = body
    if (last := under) is not None:
        pushBack__47(last.steps, asStep__16(Put__1(value=item.copy__()), token, token))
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


# parse.sk:567
def explicit__1(p, types):
    if (not sees__1(p, b'<')):
        return False
    t__733 = p
    def make__731():
        need__1(p, b'<')
        all_ = shapes__1(p)
        swap__(types, all_, 0)
        return (((sees__1(p, b'(') or sees__1(p, b':')) or sees__1(p, b'fn')) or sees__1(p, b'new'))
    return tried__1(t__733, make__731)


# parse.sk:551
def called__5(p, on, name, types, at):
    while True:
        if sees__1(p, b'('):
            gives__734 = args__1(p)
            break
        else:
            gives__734 = Args__1()
            break
        break
    args = gives__734
    return asExpr__6(Call__1(on=copy__1(on), name=name, types=taken__(types, Vec__44(), 0), args=args), at)


# tree.sk:294
def asExpr__14(is_, at):
    return Expr__1(is_, at)


# tree.sk:302
def asExpr__15(is_, at):
    return Expr__1(is_, at)


# memory.sk:117
def each__43(v):
    for i in range(size__40(v)):
        yield at__49(v, i).v


# style.sk:476
def last__1(all_):
    return at__49(all_, (n__ if 0 <= (n__ := size__40(all_) - 1) else over__())).v


# numbers.sk:19
def same__7(a, b):
    return ((a.below == b.below) and (a.size == b.size))


# numbers.sk:78
def times__1(a, b):
    size = ((a.size * b.size) & 18446744073709551615)
    if ((a.size != 0) and ((size // some__(a.size)) != b.size)):
        return None
    return signed__1((a.below != b.below), size)


# program.sk:155
def asValue__43(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


class Vec__68(Thing__):
    __slots__ = ('items', 'count',)
    things__ = {'items': 0}

    def __init__(self, items=None, count=0):
        self.items = Array__([]) if items is None else items
        self.count = count

    def copy__(self):
        return Vec__68(self.items.copy__(), self.count)

    def set__(self, x):
        self.items.set__(x.items)
        self.count = x.count


# calls.sk:683
def fitting__1(k, fns, args, types, on, to_):
    for f in each__6(fns.of):
        if (args.n == size__15(f.params)):
            if (types.n <= size__3(f.letters)):
                if (one_ := fits__3(k, f, args, types, on)) is not None:
                    pushBack__64(to_, one_)


# memory.sk:52
def size__70(v):
    return v.count


# memory.sk:117
def each__44(v):
    for i in range(size__70(v)):
        yield at__106(v, i).v


# calls.sk:817
def unchosen__1(k, name, at, given_, on, typed_, fit, all_):
    fns = Vec__17()
    for one_ in each__44(fit):
        pushBack__8(fns, one_.f)
    if (not (size__19(fns) != 0)):
        append__18(fns, all__29(all_.of))
    if ((size__19(fns) == 1) and (not typed_)):
        misgiven__1(k, name, at, given_, on, at__98(fns, 0).v)
    b = Vec__1()
    for v in each__33(given_):
        if (not (asVMade__1(v.is_) is not None)):
            if (size__1(b) != 0):
                append__2(b, b', ')
            append__10(b, v.t)
    said_ = text__2(all__1(b))
    clear__4(b)
    for f in each__6(fns):
        append__2(b, b'\n    ')
        append__6(b, said__4(f))
    if (size__70(fit) != 0):
        raise Error__(error__4(at, b'each of these takes (%), and none is of less than the others%', array__([said_, text__2(all__1(b))])))
    raise Error__(error__4(at, b'none of these takes (%)%', array__([said_, text__2(all__1(b))])))


# check.sk:1626
def inferred__1(k, f, values, letters):
    for i in range(values.n):
        if (e := asVUntyped__1(values.a[values.o + (n__ if (n__ := i) < values.n else outside__(n__, values.n))].is_)) is not None:
            v = values.a[values.o + (n__ if (n__ := i) < values.n else outside__(n__, values.n))]
            of = there__1(at__22(f.params, i).v)
            if (of.kind == 11):
                params = Vec__2()
                for t in each__21(takes__1(of)):
                    pushBack__2(params, replaced__1(t, letters))
                for j in range(size__15(params)):
                    if isOpen__1(at__13(params, j).v):
                        if (name := at__41(e.of.head.params, j).name) is not None:
                            raise Error__(error__6(name, array__([b'what is %? Nothing that is given here says it: ', b'fn(%: T)']), array__([name.text, name.text])))
                if isOpen__1(replaced__1(to__1(of), letters)):
                    result = to__1(lambda__1(k, v, e.of, all__7(params), None, of.throws_).t)
                    if (not relaxed__1(result, to__1(of), letters)):
                        raise Error__(error__6(v.at, array__([b'this function gives a %, and a % is needed, by ', b'%']), array__([said__5(result), said__5(replaced__1(to__1(of), letters)), said__4(f)])))


# names.sk:327
def value__5(n, name, at):
    got_ = find__18(n, name, 0, 4, at)
    got__735 = copy__6(got_)
    if got__735 is None:
        return none__1(n, name, at)
    got = got__735
    return got.copy__()


# check.sk:1228
def isCallable__1(what, name, at):
    if has__13(what, b'twice'):
        raise Error__(error__3(at, b'% comes back twice: no function here does', name))
    if has__13(what, b'inline'):
        raise Error__(error__3(at, b"% is in a header of C's, and in no library", name))


# check.sk:1220
def symbolOf__1(what, name):
    if (of := get__17(what, b'symbol')) is not None:
        return of.text
    return name


# program.sk:155
def asValue__44(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# program.sk:155
def asValue__45(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# names.sk:158
def numeral__1(j):
    s = all__2(j.text)
    below = (s.a[s.o + (n__ if (n__ := 0) < s.n else outside__(n__, s.n))] == 45)
    n = 0
    for b in each__17(s):
        if (b != 45):
            n = (n__ if (n__ := (n__ if (n__ := n * 10) <= 18446744073709551615 else over__()) + digit__1(b)) <= 18446744073709551615 else over__())
    return signed__1(below, n)


# program.sk:155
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
        raise Error__(error__4(v.at, b'% is given numbers and pointers, not %', array__([name, article__2(t)])))
    return v


# program.sk:155
def asValue__47(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# program.sk:155
def asValue__48(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# core.sk:80
def all__108(s):
    return s


# calls.sk:980
def typeIn__1(k, e):
    if (size__54(e.types) != 1):
        return nothing__1()
    return typeOf__3(k.p, at__76(e.types, 0), k.letters)


# calls.sk:1002
def isAddress__1(s):
    t = there__1(s)
    return (((t.kind == 6) or (t.kind == 4)) or isFnOfC__1(t))


# program.sk:155
def asValue__49(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# calls.sk:1085
def isString__1(e):
    return ((asLiteral__1(e) is not None) and (e.at.kind == 3))


# calls.sk:1090
def directory__1(path):
    size = 0
    for i in range(path.n):
        if (path.a[path.o + (n__ if (n__ := i) < path.n else outside__(n__, path.n))] == 47):
            size = (n__ if (n__ := i + 1) <= 4294967295 else over__())
    return size


# program.sk:155
def asValue__50(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# program.sk:155
def asValue__51(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# map.sk:95
def get__19(m, key):
    got__736 = which__23(m, key)
    if got__736 is None:
        return None
    i = got__736
    return at__107(m.entries, i).value


# map.sk:147
def put__24(m, key, value):
    if (at := find__20(m, key)) is not None:
        at.v = value
    else:
        add__23(m, Keyed__18(key, value, hash__1(key)))


# memory.sk:54
def all__109(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:52
def size__71(v):
    return v.count


# calls.sk:100
def isNamed__2(w):
    return (all__2(w.name).n != 0)


# memory.sk:86
def pushBack__63(v, item):
    grow__83(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__737 := array__(v.items.a)).a[s__737.o + (n__ if (n__ := v.count) < s__737.n else outside__(n__, s__737.n))] = item
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# memory.sk:58
def grow__77(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Ending__1(), Ending__1.copy__)


# map.sk:69
def size__72(m):
    return size__28(m.entries)


# memory.sk:99
def pop__10(v):
    if (not (v.count != 0)):
        return None
    v.count = (n__ if 0 <= (n__ := v.count - 1) else over__())
    return (s__738 := array__(v.items.a)).a[s__738.o + (n__ if (n__ := v.count) < s__738.n else outside__(n__, s__738.n))]


# core.sk:80
def all__110(s):
    return s


# memory.sk:58
def grow__78(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Labelled__1(), Labelled__1.copy__)


# memory.sk:54
def all__111(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:53
def all__112(v):
    return part__(array__(v.items.a), 0, v.count)


# map.sk:73
def which__22(m, key):
    if (not (size__26(m.slots) != 0)):
        return None
    h = hash__3(key)
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__48(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__48(m.slots, at).v - 1) else over__())
        e = at__65(m.entries, i)
        if ((e.hash_ == h) and same__4(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


# memory.sk:53
def all__113(v):
    return part__(array__(v.items.a), 0, v.count)


# types.sk:422
def copied__2(l):
    made = Letters__1()
    append__8(made.names, all__31(l.names))
    append__19(made.types, all__51(l.types))
    return made


# memory.sk:54
def all__114(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:58
def grow__79(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Keyed__17(), Keyed__17.copy__)


# memory.sk:53
def all__115(v):
    return part__(array__(v.items.a), 0, v.count)


# python.sk:533
def inPython__1(s):
    quote = (34 if (has__1(s, 39) and (not has__1(s, 34))) else 39)
    b = Vec__1()
    pushBack__1(b, 98)
    pushBack__1(b, quote)
    for x in each__17(s):
        if ((x == quote) or (x == 92)):
            pushBack__1(b, 92)
            pushBack__1(b, x)
        elif (x == 10):
            append__2(b, b'\\n')
        elif (x == 13):
            append__2(b, b'\\r')
        elif (x == 9):
            append__2(b, b'\\t')
        elif ((x >= 32) and (x < 127)):
            pushBack__1(b, x)
        else:
            append__2(b, b'\\x')
            pushBack__1(b, (s__739 := bytesOf__(b'0123456789abcdef')).a[s__739.o + (n__ if (n__ := (x >> 4)) < s__739.n else outside__(n__, s__739.n))])
            pushBack__1(b, (s__740 := bytesOf__(b'0123456789abcdef')).a[s__740.o + (n__ if (n__ := (x & 15)) < s__740.n else outside__(n__, s__740.n))])
    pushBack__1(b, quote)
    return text__2(all__1(b))


# python.sk:565
def notByHand__1(v):
    if (iterated__1(there__1(v.t)) is not None):
        raise Error__(error__1(v.at, array__([b'the Python goes through what yields, and x for x in y: not ', b'through a function that is given put'])))


# python.sk:1174
def made__2(y, vars_, throws_, steps):
    name = named__5(y, b'make')
    was = Vec__4()
    fresh = Vec__21()
    swap__(was, y.lines, 0)
    swap__(fresh, y.fresh, 0)
    y.frame = pyFrame__1(y.frame, throws_, named__5(y, b'mine'))
    y.deep = (n__ if (n__ := y.deep + 1) <= 4294967295 else over__())
    heads_ = heads__1(y, vars_)
    steps__1(y, steps)
    framed__1(y)
    y.deep = (n__ if 0 <= (n__ := y.deep - 1) else over__())
    swap__(was, y.lines, 0)
    swap__(fresh, y.fresh, 0)
    got__741 = y.frame.around
    if got__741 is None:
        fatal__1(b'shiton: a function made in none')
    y.frame = got__741
    say__3(y, b'def %(%):', array__([name, heads_]))
    append__8(y.lines, all__6(was))
    return name


# python.sk:931
def isOfBytes__1(t):
    return ((t.kind == 6) and ((to__1(t) is nothing__1()) or isByte__1(to__1(t))))


# python.sk:725
def isName__1(s):
    if isDigit__1(s.a[s.o + (n__ if (n__ := 0) < s.n else outside__(n__, s.n))]):
        return False
    for x in each__17(s):
        if (not isWord__1(x)):
            return False
    return True


# python.sk:772
def ofNoThings__1(v, t):
    if isThing__1(t):
        raise Error__(noPython__1(v.at, b'has no pointer to several %', array__([said__5(t)])))


# python.sk:994
def whole__2(y, t, which, of):
    parts = Vec__4()
    while True:
        if (t.kind == 9):
            gives__742 = zero__1(y, t)
            break
        else:
            gives__742 = class__1(y, t)
            break
        break
    first = gives__742
    for i in range(size__71(which)):
        part_ = at__69(which, i).copy__()
        if (t.kind == 9):
            pushBack__3(parts, filled__1(b'(%, %)', array__([said__1(num__1(part_.index)), of.a[of.o + (n__ if (n__ := i) < of.n else outside__(n__, of.n))]])))
        else:
            pushBack__3(parts, filled__1(b'%=%', array__([own__2(y, part_.name), of.a[of.o + (n__ if (n__ := i) < of.n else outside__(n__, of.n))]])))
    form = (b'filled__(%, %)' if (t.kind == 9) else b'%(%)')
    return filled__1(form, array__([first, listed__1(all__6(parts))]))


# python.sk:1049
def call__1(y, v):
    all_ = several__1(y, all__57(v.of))
    return called__3(y, v, all__6(all_.of))


# memory.sk:58
def grow__80(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resize__(v.items, room, None)


# names.sk:123
def unescaped__1(letter):
    of = bytesOf__(G__.escapes)
    i = 0
    while (i < of.n):
        if (of.a[of.o + (n__ if (n__ := i) < of.n else outside__(n__, of.n))] == letter):
            return of.a[of.o + (n__ if (n__ := (n__ if (n__ := i + 1) <= 4294967295 else over__())) < of.n else outside__(n__, of.n))]
        i = (n__ if (n__ := i + 2) <= 4294967295 else over__())
    return letter


# go.sk:490
def goOf__2(unread__743, unread__744, unread__745):
    fatal__1(b'shiton: a number nobody knows, in Go')


# go.sk:494
def goOf__3(g, unread__746, v):
    t = goType__1(g, v.t)
    if isNil__1(v.t):
        return filled__1(b'(%)(nil)', array__([t]))
    return filled__1(b'(%{})', array__([t]))


# go.sk:503
def goOf__4(unread__747, x, unread__748):
    return inGo__1(all__2(x.bytes_))


# go.sk:507
def goOf__5(unread__749, x, unread__750):
    return filled__1(b'bytesOf__(%)', array__([inGo__1(all__2(x.bytes_))]))


# go.sk:531
def goOf__6(g, x, unread__751):
    return function__4(g, x.of)


# go.sk:535
def goOf__7(g, x, v):
    return ofC__4(g, x.name, v.at)


# go.sk:546
def goOf__8(unread__752, x, v):
    raise Error__(no__1(v.at, b'c.%', x.name))


# go.sk:550
def goOf__9(g, x, v):
    if (x.of.kind != 0):
        raise Error__(no__1(v.at, b'size of a %', said__5(x.of)))
    return filled__1(b'%(%)', array__([goType__1(g, v.t), said__1(num__1((x.of.count // 8)))]))


# go.sk:557
def goOf__10(g, x, unread__753):
    return local__1(g, x.of)


# go.sk:569
def goOf__11(g, x, unread__754):
    of = x.of
    if (name := of.called) is not None:
        return name
    name = filled__1(b'%__g', array__([of.name]))
    of.called = name
    t = knownGlobal__1(g.p, of)
    b = Vec__1()
    append__6(b, filled__1(b'var % %', array__([name, goType__1(g, t)])))
    if (v := of.value) is not None:
        append__2(b, b' = ')
        append__6(b, go__1(g, v))
    pushBack__3(g.globals_, text__2(all__1(b)))
    return name


# go.sk:589
def goOf__12(unread__755, unread__756, unread__757):
    fatal__1(b'shiton: functions of a name, in Go')


# go.sk:593
def goOf__13(unread__758, unread__759, unread__760):
    fatal__1(b'shiton: what is to be made, in Go')


# go.sk:597
def goOf__14(unread__761, unread__762, unread__763):
    fatal__1(b'shiton: a function of no type, in Go')


# go.sk:1177
def goOf__15(g, x, v):
    t = there__1(v.t)
    vars_ = Vec__22()
    for of in each__22(x.of.vars_):
        pushBack__11(vars_, of)
    head = filled__1(b'func(%)%', array__([heads__2(g, all__13(vars_), takes__1(t)), resulting__1(g, to__1(t))]))
    steps = all__12(x.of.body)
    return made__3(g, head, x.of.throws_, False, steps, to__1(t), all__17(x.of.vars_))


# go.sk:1192
def goOf__16(g, x, v):
    got__764 = iterated__1(v.t)
    if got__764 is None:
        fatal__1(b'shiton: a for that gives nothing')
    item = got__764
    head = filled__1(b'func(yield__ func(%) bool)', array__([goType__1(g, item)]))
    return made__3(g, head, False, True, all__56(x.steps), nothing__1(), array__([]))


# go.sk:1200
def goOf__17(g, x, unread__765):
    call_ = go__1(g, x.of)
    if (not x.of.throws_):
        return call_
    g.frame.lands = True
    return filled__1(b'later__(%, %)', array__([g.frame.mine, call_]))


# go.sk:601
def goOf__18(g, unread__766, v):
    raised__3(g)
    return go__1(g, at__68(v.of, 0).v)


# go.sk:614
def goOf__19(g, unread__767, v):
    s = at__68(v.of, 0).v.t
    t = v.t
    of = go__1(g, at__68(v.of, 0).v)
    if same__2(goType__1(g, s), goType__1(g, t)):
        return of
    if ((there__1(t).kind == 6) and (to__1(there__1(t)) is nothing__1())):
        return filled__1(b'unsafe.Pointer(%)', array__([of]))
    if (t.kind == 7):
        return filled__1(b'some__[%](%)', array__([goType__1(g, to__1(t)), of]))
    raise Error__(no__1(v.at, b'% of that', said__5(t)))


# go.sk:631
def goOf__20(g, unread__768, v):
    return filled__1(b'%(%)', array__([goType__1(g, v.t), go__1(g, at__68(v.of, 0).v)]))


# go.sk:635
def goOf__21(g, unread__769, v):
    form = (b'bit__[%](%)' if (at__68(v.of, 0).v.t is boolean__1()) else b'%(%)')
    return filled__1(form, array__([goType__1(g, v.t), go__1(g, at__68(v.of, 0).v)]))


# go.sk:640
def goOf__22(g, unread__770, v):
    form = (b'bit__[%](%)' if (at__68(v.of, 0).v.t is boolean__1()) else b'to__[%](%)')
    return filled__1(form, array__([goType__1(g, v.t), go__1(g, at__68(v.of, 0).v)]))


# go.sk:645
def goOf__23(g, unread__771, v):
    s = there__1(at__68(v.of, 0).v.t)
    t = there__1(v.t)
    of = go__1(g, at__68(v.of, 0).v)
    if same__2(goType__1(g, at__68(v.of, 0).v.t), goType__1(g, v.t)):
        return of
    if ((s.kind == 6) and (t.kind == 6)):
        if (to__1(t) is nothing__1()):
            return filled__1(b'unsafe.Pointer(%)', array__([of]))
        return filled__1(b'(%)(unsafe.Pointer(%))', array__([goType__1(g, t), of]))
    if ((v.t.kind == 4) and (s.kind == 6)):
        return filled__1(b'text__((*uint8)(unsafe.Pointer(%)))', array__([of]))
    if ((at__68(v.of, 0).v.t.kind == 4) and (t.kind == 6)):
        return filled__1(b'(%)(unsafe.Pointer(ofText__(%)))', array__([goType__1(g, t), of]))
    raise Error__(no__1(v.at, b'cast of % so', article__2(at__68(v.of, 0).v.t)))


# go.sk:669
def goOf__24(g, unread__772, v):
    of = at__68(v.of, 0).v
    if isNil__1(of.t):
        return filled__1(b'(% != nil)', array__([go__1(g, of)]))
    if (of.t.kind == 7):
        return filled__1(b'%.ok', array__([within__4(go__1(g, of))]))
    return filled__1(b'(% != 0)', array__([go__1(g, of)]))


# go.sk:681
def goOf__25(g, unread__773, v):
    return filled__1(b'!%', array__([go__1(g, at__68(v.of, 0).v)]))


# go.sk:686
def goOf__26(g, x, v):
    both_ = is__2(x.op, b'and')
    a = go__1(g, at__68(v.of, 0).v)
    b = piece__1(g, at__68(v.of, 1).v)
    if (not (size__3(b.lines) != 0)):
        return filled__1((b'(% && %)' if both_ else b'(% || %)'), array__([a, b.text]))
    got = kept__2(g, a)
    say__1(g, (b'if % {' if both_ else b'if !% {'), got)
    append__8(g.lines, all__6(b.lines))
    say__8(g, b'\t% = %', array__([got, b.text]))
    say__2(g, b'}')
    return got


# go.sk:702
def goOf__27(g, x, v):
    a = at__68(v.of, 0).v
    b = at__68(v.of, 1).v
    if ((asVNull__1(a.is_) is None) and (asVNull__1(b.is_) is None)):
        two = several__3(g, all__57(v.of))
        return filled__1(b'(% % %)', array__([at__6(two.of, 0).v, x.op, at__6(two.of, 1).v]))
    of = (a if (asVNull__1(a.is_) is None) else b)
    if isNil__1(of.t):
        return filled__1(b'(% % nil)', array__([go__1(g, of), x.op]))
    form = (b'!%.ok' if is__2(x.op, b'==') else b'%.ok')
    return filled__1(form, array__([within__4(go__1(g, of))]))


# go.sk:719
def goOf__28(g, x, v):
    two = several__3(g, all__57(v.of))
    return worked__2(g, x.op, v.t, at__6(two.of, 0).v, at__6(two.of, 1).v, at__68(v.of, 1).v)


# go.sk:765
def goOf__29(g, x, v):
    two = several__3(g, all__57(v.of))
    return filled__1(b'(% % %)', array__([at__6(two.of, 0).v, x.op, at__6(two.of, 1).v]))


# go.sk:770
def goOf__30(g, unread__774, v):
    return filled__1(b'(^%)', array__([go__1(g, at__68(v.of, 0).v)]))


# go.sk:788
def goOf__31(g, unread__775, v):
    test = go__1(g, at__68(v.of, 0).v)
    a = piece__1(g, at__68(v.of, 1).v)
    b = piece__1(g, at__68(v.of, 2).v)
    t = goType__1(g, v.t)
    if (isCheap__1(at__68(v.of, 1).v) and isCheap__1(at__68(v.of, 2).v)):
        if (not isQuiet__1(at__68(v.of, 0).v)):
            test = kept__2(g, test)
        return filled__1(b'choose__[%](%, %, %)', array__([t, test, a.text, b.text]))
    got = named__3(g, b't')
    say__8(g, b'var % %', array__([got, t]))
    say__1(g, b'if % {', test)
    append__8(g.lines, all__6(a.lines))
    say__8(g, b'\t% = %', array__([got, a.text]))
    say__2(g, b'} else {')
    append__8(g.lines, all__6(b.lines))
    say__8(g, b'\t% = %', array__([got, b.text]))
    say__2(g, b'}')
    return got


# go.sk:812
def goOf__32(g, x, v):
    goType__1(g, at__68(v.of, 0).v.t)
    return filled__1(b'%.%', array__([base__2(g, at__68(v.of, 0).v), own__3(g, x.name)]))


# go.sk:817
def goOf__33(unread__776, x, v):
    raise Error__(no__1(v.at, b'%, which is some bits', x.name))


# go.sk:821
def goOf__34(g, unread__777, v):
    of = at__68(v.of, 0).v
    at = at__68(v.of, 1).v
    if (of.t.kind == 8):
        two = several__3(g, all__57(v.of))
        return filled__1(b'(*at__(%, %))', array__([at__6(two.of, 0).v, at__6(two.of, 1).v]))
    index = piece__1(g, at)
    lined = (size__3(index.lines) != 0)
    base_ = base__2(g, of)
    if (lined or (not isQuiet__1(at))):
        if (of.place and (not isStillThere__1(of))):
            base_ = kept__2(g, filled__1(b'&%', array__([base_])))
        elif ((not of.place) and (not isStill__1(of))):
            base_ = kept__2(g, base_)
    append__8(g.lines, all__6(index.lines))
    if (n := copy__2(at.known)) is not None:
        return filled__1(b'%[%]', array__([base_, said__1(n.copy__())]))
    count = said__1(num__1(of.t.count))
    return filled__1(b'%[in__(%, %)]', array__([base_, index.text, count]))


# go.sk:849
def goOf__35(g, unread__778, v):
    return behind__3(g, at__68(v.of, 0).v)


# go.sk:853
def goOf__36(g, unread__779, v):
    of = at__68(v.of, 0).v
    if (asVDeref__1(of.is_) is not None):
        return go__1(g, at__68(of.of, 0).v)
    if ((asVIndex__1(of.is_) is not None) and (at__68(of.of, 0).v.t.kind == 8)):
        two = several__3(g, all__57(of.of))
        return filled__1(b'at__(%, %)', array__([at__6(two.of, 0).v, at__6(two.of, 1).v]))
    return filled__1(b'&%', array__([go__1(g, of)]))


# go.sk:866
def goOf__37(g, unread__780, v):
    of = at__68(v.of, 0).v
    if (of.t.kind == 8):
        return filled__1(b'items__(%)', array__([go__1(g, of)]))
    return filled__1(b'&%[0]', array__([base__2(g, of)]))


# go.sk:875
def goOf__38(g, unread__781, v):
    return filled__1(b'uint32(len(%))', array__([go__1(g, at__68(v.of, 0).v)]))


# go.sk:879
def goOf__39(g, unread__782, v):
    return filled__1(b'%[:]', array__([base__2(g, at__68(v.of, 0).v)]))


# go.sk:883
def goOf__40(g, unread__783, v):
    two = several__3(g, all__57(v.of))
    return filled__1(b'unsafe.Slice(%, %)', array__([at__6(two.of, 0).v, at__6(two.of, 1).v]))


# go.sk:889
def goOf__41(g, unread__784, v):
    all_ = several__3(g, all__57(at__68(v.of, 0).v.of))
    return filled__1(b'(%{%})', array__([goType__1(g, v.t), listed__1(all__6(all_.of))]))


# go.sk:894
def goOf__42(g, unread__785, v):
    all_ = several__3(g, all__57(v.of))
    return filled__1(b'(%{%})', array__([goType__1(g, v.t), listed__1(all__6(all_.of))]))


# go.sk:899
def goOf__43(g, unread__786, v):
    all_ = several__3(g, all__57(v.of))
    return filled__1(b'(%{%})', array__([goType__1(g, v.t), listed__1(all__6(all_.of))]))


# go.sk:937
def goOf__44(g, x, v):
    return filled__1(b'(%)', array__([whole__3(g, v.t, x.which, v)]))


# go.sk:941
def goOf__45(g, x, v):
    return filled__1(b'(&%)', array__([whole__3(g, to__1(v.t), x.which, v)]))


# go.sk:904
def goOf__46(g, unread__787, v):
    all_ = several__3(g, all__57(v.of))
    return filled__1(b'(%{%})', array__([goType__1(g, v.t), listed__1(all__6(all_.of))]))


# go.sk:974
def goOf__47(g, unread__788, v):
    return call__2(g, v)


# go.sk:978
def goOf__48(g, unread__789, v):
    return call__2(g, v)


# go.sk:963
def goOf__49(g, unread__790, v):
    return call__2(g, v)


# go.sk:966
def goOf__50(g, unread__791, v):
    return call__2(g, v)


# go.sk:970
def goOf__51(g, unread__792, v):
    return call__2(g, v)


# go.sk:950
def goOf__52(g, x, v):
    got__793 = x.of.label
    if got__793 is None:
        fatal__1(b'shiton: a block that gives, and no label')
    label = got__793
    got = named__3(g, b'gives')
    label.into = got
    label.t = v.t
    say__8(g, b'var % %', array__([got, goType__1(g, v.t)]))
    blockOf__2(g, x.of)
    return got


# go.sk:945
def goOf__53(unread__794, x, unread__795):
    got__796 = x.text
    if got__796 is None:
        fatal__1(b'shiton: what an else is of, and nothing is there')
    got = got__796
    return got


# memory.sk:58
def grow__81(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resize__(v.items, room, None)


# memory.sk:54
def all__116(v):
    return part__(array__(v.items.a), 0, v.count)


# go.sk:483
def behind__3(g, v):
    if (asVAddress__1(v.is_) is not None):
        return go__1(g, at__68(v.of, 0).v)
    return filled__1(b'(*%)', array__([go__1(g, v)]))


# tree.sk:642
def asStep__15(is_, at, first):
    return Step__1(is_, at, first)


# memory.sk:58
def grow__82(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Around__1(), Around__1.copy__)


# memory.sk:113
def at__105(v, i):
    return (s__797 := all__118(v)).a[s__797.o + (n__ if (n__ := i) < s__797.n else outside__(n__, s__797.n))]


# memory.sk:54
def all__117(v):
    return part__(array__(v.items.a), 0, v.count)


# source.sk:62
def error__11(at, what, more, a):
    return error__10(at, what, bytesOf__(more), a)


# tree.sk:762
def asStep__16(is_, at, first):
    return Step__1(is_, at, first)


# tree.sk:286
def asExpr__16(is_, at):
    return Expr__1(is_, at)


# calls.sk:697
def fits__3(k, f, args, types, on):
    values = Vec__42()
    append__15(values, args)
    if on:
        first_ = received__1(args.a[args.o + (n__ if (n__ := 0) < args.n else outside__(n__, args.n))], at__13(f.params, 0).v)
        got__798 = first_
        if got__798 is None:
            return None
        at__68(values, 0).v = got__798
    letters = Letters__1()
    names = Vec__4()
    for i in range(types.n):
        put__11(letters, at__6(f.letters, i).v, types.a[types.o + (n__ if (n__ := i) < types.n else outside__(n__, types.n))])
        pushBack__3(names, at__6(f.letters, i).v)
    for i in range(size__45(values)):
        of = at__13(f.params, i).v
        if ((of.kind == 6) or (of.kind == 8)):
            if (not (asVMade__1(at__68(values, i).v.is_) is not None)):
                for name in lettersOf__1(of):
                    pushBack__3(names, name)
    for i in range(size__45(values)):
        if (not matches__1(k, at__68(values, i).v, at__13(f.params, i).v, letters, names)):
            return None
    for t in each__28(letters.types):
        if (not (t is not None)):
            return None
    for name in each__11(f.letters):
        if (not has__11(letters, name)):
            said_ = False
            for i in range(size__45(values)):
                if (asVUntyped__1(at__68(values, i).v.is_) is not None):
                    said_ = (said_ or says__3(at__13(f.params, i).v, name))
            if (not said_):
                return None
    for i in range(size__34(letters.types)):
        if (t := at__43(letters.types, i).v) is not None:
            if (t.kind == 13):
                at__43(letters.types, i).v = int__1(2)
    return Choice__1(f=f, letters=letters, values=taken__(values, Vec__42(), 0))


# memory.sk:86
def pushBack__64(v, item):
    grow__84(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    (s__799 := array__(v.items.a)).a[s__799.o + (n__ if (n__ := v.count) < s__799.n else outside__(n__, s__799.n))] = item
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# memory.sk:113
def at__106(v, i):
    return item__(all__119(v), i)


# memory.sk:107
def append__18(v, items):
    grow__13(v, (n__ if (n__ := v.count + items.n) <= 4294967295 else over__()))
    copy__(part__(array__(v.items.a), v.count, items.n), items)
    v.count = (n__ if (n__ := v.count + items.n) <= 4294967295 else over__())


# calls.sk:863
def misgiven__1(k, name, at, given_, on, f):
    if (size__15(f.params) != given_.n):
        while True:
            if (given_.n != 0):
                if (asVMade__1(given_.a[given_.o + (n__ if (n__ := 0) < given_.n else outside__(n__, given_.n))].is_) is not None):
                    gives__800 = 1
                    break
            gives__800 = 0
            break
            break
        more = gives__800
        raise Error__(error__4(at, b'% takes %, not %: %', array__([name, said__1(orElse__3(plus__1(num__1(size__15(f.params)), minus__1(num__1(more))), num__2(0))), said__1(num__1((n__ if 0 <= (n__ := given_.n - more) else over__()))), said__4(f)])))
    letters = Letters__1()
    for i in range(given_.n):
        v = given_.a[given_.o + (n__ if (n__ := i) < given_.n else outside__(n__, given_.n))]
        of = at__22(f.params, i).v
        first = ((i == 0) and on)
        as__ = v
        if first:
            as_is = received__1(v, of)
            got__801 = as_is
            if got__801 is None:
                if v.place:
                    raise Error__(error__6(at, array__([b'% changes what it is of, and this is not to be ', b'changed: %']), array__([name, said__4(f)])))
                raise Error__(error__3(at, b'this is nowhere: name it, and then % it', name))
            as__ = got__801
        if ((first and (v.t.kind == 7)) and (of.kind != 7)):
            raise Error__(error__3(at, b'this is a %, which may be none: if x = ..., or an else', said__5(v.t)))
        if (not matches__1(k, as__, of, letters, None)):
            raise Error__(error__4(v.at, b'%, by %', array__([misfit__1(k, as__, replaced__1(of, letters)), said__4(f)])))


# map.sk:95
def get__20(m, key):
    got__802 = which__24(m, key)
    if got__802 is None:
        return None
    i = got__802
    return at__53(m.entries, i).value


# map.sk:73
def which__23(m, key):
    if (not (size__26(m.slots) != 0)):
        return None
    h = hash__1(key)
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__48(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__48(m.slots, at).v - 1) else over__())
        e = at__107(m.entries, i)
        if ((e.hash_ == h) and same__2(e.key, key)):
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


# memory.sk:113
def at__107(v, i):
    return (s__803 := all__120(v)).a[s__803.o + (n__ if (n__ := i) < s__803.n else outside__(n__, s__803.n))]


# map.sk:110
def find__20(m, key):
    got__804 = which__23(m, key)
    if got__804 is None:
        return None
    i = got__804
    return Field__(at__108(m.entries, i), 'value')


# map.sk:139
def add__23(m, e):
    if ((n__ if (n__ := (n__ if (n__ := size__73(m.entries) + 1) <= 4294967295 else over__()) * 4) <= 4294967295 else over__()) > (n__ if (n__ := size__26(m.slots) * 3) <= 4294967295 else over__())):
        grow__85(m)
    slot__18(m, e.hash_, size__73(m.entries))
    pushBack__65(m.entries, e.copy__())


# memory.sk:58
def grow__83(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resize__(v.items, room, None)


# memory.sk:107
def append__19(v, items):
    grow__29(v, (n__ if (n__ := v.count + items.n) <= 4294967295 else over__()))
    copy__(part__(array__(v.items.a), v.count, items.n), items)
    v.count = (n__ if (n__ := v.count + items.n) <= 4294967295 else over__())


# go.sk:512
def inGo__1(s):
    b = Vec__1()
    append__2(b, b'"')
    for x in each__17(s):
        if ((x == 34) or (x == 92)):
            pushBack__1(b, 92)
            pushBack__1(b, x)
        elif ((x >= 32) and (x < 127)):
            pushBack__1(b, x)
        else:
            append__2(b, b'\\x')
            pushBack__1(b, (s__805 := bytesOf__(b'0123456789abcdef')).a[s__805.o + (n__ if (n__ := (x >> 4)) < s__805.n else outside__(n__, s__805.n))])
            pushBack__1(b, (s__806 := bytesOf__(b'0123456789abcdef')).a[s__806.o + (n__ if (n__ := (x & 15)) < s__806.n else outside__(n__, s__806.n))])
    append__2(b, b'"')
    return text__2(all__1(b))


# go.sk:1095
def made__3(g, head, throws_, yields, steps, t, vars_):
    frame = goFrame__1(g.frame, throws_, named__3(g, b'mine'))
    frame.yields = yields
    was = Vec__4()
    fresh = Vec__21()
    swap__(was, g.lines, 0)
    swap__(fresh, g.fresh, 0)
    g.frame = frame
    g.deep = (n__ if (n__ := g.deep + 1) <= 4294967295 else over__())
    ending__1(g, vars_, steps)
    lastly__1(g, t)
    none = Vec__4()
    framed__3(g, frame, none)
    g.deep = (n__ if 0 <= (n__ := g.deep - 1) else over__())
    got__807 = frame.around
    if got__807 is None:
        fatal__1(b'shiton: a function made in none')
    g.frame = got__807
    swap__(fresh, g.fresh, 0)
    swap__(was, g.lines, 0)
    b = Vec__1()
    append__2(b, b'(')
    append__6(b, head)
    append__2(b, b' {\n')
    for line in each__11(was):
        append__6(b, line)
        append__2(b, b'\n')
    for unread__808 in range(g.deep):
        append__2(b, b'\t')
    append__2(b, b'})')
    return text__2(all__1(b))


# go.sk:776
def isCheap__1(v):
    is_ = v.is_
    if (((asVAs__1(is_) is not None) or (asVWiden__1(is_) is not None)) or (asVField__1(is_) is not None)):
        return isCheap__1(at__59(v.of, 0).v)
    if (asVDeref__1(is_) is not None):
        return (asVLocal__1(at__59(v.of, 0).v.is_) is not None)
    return ((isFixed__1(v) and (not (asVBlock__1(is_) is not None))) or (asVLocal__1(is_) is not None))


# go.sk:470
def base__2(g, v):
    if (asVDeref__1(v.is_) is not None):
        of = at__68(v.of, 0).v
        if (asVAddress__1(of.is_) is not None):
            return base__2(g, at__68(of.of, 0).v)
        return within__4(go__1(g, of))
    return within__4(go__1(g, v))


# go.sk:910
def whole__3(g, t, which, v):
    all_ = several__3(g, all__57(v.of))
    b = Vec__1()
    append__6(b, goType__1(g, t))
    append__2(b, b'{')
    for i in range(size__71(which)):
        part_ = at__69(which, i).copy__()
        append__2(b, (b'' if (i == 0) else b', '))
        if isNamed__2(part_.copy__()):
            append__6(b, own__3(g, part_.name))
        else:
            append__4(b, part_.index)
        append__2(b, b': ')
        append__6(b, at__6(all_.of, i).v)
    append__2(b, b'}')
    return text__2(all__1(b))


# go.sk:982
def call__2(g, v):
    all_ = several__3(g, all__57(v.of))
    return called__4(g, v, all__6(all_.of))


# memory.sk:53
def all__118(v):
    return part__(array__(v.items.a), 0, v.count)


# calls.sk:552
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
                gives__809 = behind__2(on, on.at)
                break
            else:
                gives__809 = on
                break
            break
        array_ = gives__809
        if ((array_.t.kind != 9) or (not array_.place)):
            return None
        to_ = address__1(array_, on.at)
        s = slice___1(to__1(array_.t), array_.changes)
        return holding__1(with__1(asValue__52(VSlice__1(), s, on.at), array_), to_.holds)
    if (((t.kind == 6) and (of.kind != 6)) and (of.kind != 7)):
        return behind__2(on, on.at)
    return on


# memory.sk:58
def grow__84(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resize__(v.items, room, None)


# memory.sk:53
def all__119(v):
    return part__(array__(v.items.a), 0, v.count)


# map.sk:73
def which__24(m, key):
    if (not (size__26(m.slots) != 0)):
        return None
    h = hash__3(key)
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (h & mask)
    while (at__48(m.slots, at).v != 0):
        i = (n__ if 0 <= (n__ := at__48(m.slots, at).v - 1) else over__())
        e = at__53(m.entries, i)
        if ((e.hash_ == h) and same__4(e.key, key)):
            return i
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    return None


# memory.sk:53
def all__120(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:114
def at__108(v, i):
    return (s__810 := all__121(v)).a[s__810.o + (n__ if (n__ := i) < s__810.n else outside__(n__, s__810.n))]


# memory.sk:52
def size__73(v):
    return v.count


# map.sk:118
def grow__85(m):
    count = max__1((n__ if (n__ := size__26(m.slots) * 2) <= 4294967295 else over__()), 8)
    clear__2(m.slots)
    resize__2(m.slots, count)
    for i in range(size__73(m.entries)):
        slot__18(m, at__108(m.entries, i).hash_, i)


# map.sk:128
def slot__18(m, hash_, i):
    mask = (n__ if 0 <= (n__ := size__26(m.slots) - 1) else over__())
    at = (hash_ & mask)
    while (at__9(m.slots, at).v != 0):
        at = ((n__ if (n__ := at + 1) <= 4294967295 else over__()) & mask)
    at__9(m.slots, at).v = (n__ if (n__ := i + 1) <= 4294967295 else over__())


# memory.sk:86
def pushBack__65(v, item):
    grow__86(v, (n__ if (n__ := v.count + 1) <= 4294967295 else over__()))
    t__811 = item.copy__()
    (s__812 := array__(v.items.a)).a[s__812.o + (n__ if (n__ := v.count) < s__812.n else outside__(n__, s__812.n))].set__(t__811)
    v.count = (n__ if (n__ := v.count + 1) <= 4294967295 else over__())


# program.sk:155
def asValue__52(is_, t, at):
    return Value__1(is_=Kind__1(is_), t=t, at=at)


# memory.sk:54
def all__121(v):
    return part__(array__(v.items.a), 0, v.count)


# memory.sk:58
def grow__86(v, count):
    room = max__1(array__(v.items.a).n, 4)
    if (count <= array__(v.items.a).n):
        return
    while (room < count):
        room = (n__ if (n__ := room * 2) <= 4294967295 else over__())
    resizeThings__(v.items, room, lambda: Keyed__18(), Keyed__18.copy__)


G__.usage = [b'usage: shiton --style FILE.sk...', b'       shiton --check [--gc] [--c NAMES.json]... FILE.sk...', b'       shiton --name NAME --gc [--c NAMES.json]... -o OUT.go FILE.sk...', b'       shiton --name NAME --gc [--c NAMES.json]... -o OUT.py FILE.sk...', b'       shiton --name NAME [--gc] [--c NAMES.json]...', b'           [--exports NAMES.json] -o OUT.cpp FILE.sk...']
G__.wrong = None
G__.hostNames = bytesOf__(b'{\n"consts": {\n"EINVAL": ["i32", 22],\n"O_CLOEXEC": ["i32", 524288],\n"O_CREAT": ["i32", 64],\n"O_RDONLY": ["i32", 0],\n"O_TRUNC": ["i32", 512],\n"O_WRONLY": ["i32", 1],\n"STDERR_FILENO": ["i32", 2]\n},\n"values": {\n"errno": {"at": "__errno_location"}\n},\n"functions": {\n"__errno_location": {"params": [], "result": ["*mut", "i32"]},\n"abort": {"params": [], "result": "void", "never": true},\n"abs": {"params": [["x", "i32"]], "result": "i32"},\n"atoi": {"params": [["text", ["*", "char"]]], "result": "i32"},\n"close": {"params": [["fd", "i32"]], "result": "i32"},\n"dprintf": {"params": [["fd", "i32"], ["form", ["*", "char"]]], "result": "i32", "variadic": true},\n"exit": {"params": [["status", "i32"]], "result": "void", "never": true},\n"memchr": {"params": [["of", ["*", "void"]], ["byte", "i32"], ["count", "u32"]], "result": ["*mut", "void"]},\n"open": {"params": [["path", ["*", "char"]], ["flags", "i32"]], "result": "i32", "variadic": true},\n"read": {"params": [["fd", "i32"], ["to", ["*mut", "void"]], ["count", "u32"]], "result": "i32"},\n"snprintf": {"params": [["to", ["*mut", "char"]], ["count", "u32"], ["form", ["*", "char"]]], "result": "i32", "variadic": true},\n"strerror": {"params": [["error", "i32"]], "result": ["*mut", "char"]},\n"strlen": {"params": [["text", ["*", "char"]]], "result": "u32"},\n"write": {"params": [["fd", "i32"], ["of", ["*", "void"]], ["count", "u32"]], "result": "i32"}\n},\n"vars": {\n\n},\n"structs": {\n\n},\n"opaque": [\n\n],\n"types": {\n\n},\n"absent": {\n\n}\n}\n')
G__.KINDS = b'||bool|void|cstr|||||||||a number|null|a list|||never'
G__.basics = Vec__2()
G__.ints = Vec__2()
G__.plain = Map__1()
G__.pyWords = [b'ArithmeticError AssertionError AttributeError BaseException', b'BaseExceptionGroup BlockingIOError BrokenPipeError BufferError', b'BytesWarning ChildProcessError ConnectionAbortedError', b'ConnectionError ConnectionRefusedError ConnectionResetError', b'DeprecationWarning EOFError Ellipsis EncodingWarning', b'EnvironmentError Exception ExceptionGroup False FileExistsError', b'FileNotFoundError FloatingPointError FutureWarning GeneratorExit', b'IOError ImportError ImportWarning IndentationError IndexError', b'InterruptedError IsADirectoryError KeyError KeyboardInterrupt', b'LookupError MemoryError ModuleNotFoundError NameError None', b'NotADirectoryError NotImplemented NotImplementedError OSError', b'OverflowError PendingDeprecationWarning PermissionError', b'ProcessLookupError PythonFinalizationError RecursionError', b'ReferenceError ResourceWarning RuntimeError RuntimeWarning', b'StopAsyncIteration StopIteration SyntaxError SyntaxWarning', b'SystemError SystemExit TabError TimeoutError True TypeError', b'UnboundLocalError UnicodeDecodeError UnicodeEncodeError', b'UnicodeError UnicodeTranslateError UnicodeWarning UserWarning', b'ValueError Warning ZeroDivisionError _ _IncompleteInputError', b'__build_class__ __debug__ __doc__ __import__ __loader__ __name__', b'__package__ __spec__ abs aiter all and anext any as ascii assert', b'async await bin bool break breakpoint bytearray bytes callable', b'case chr class classmethod compile complex continue copyright', b'credits def del delattr dict dir divmod elif else enumerate eval', b'except exec exit filter finally float for format from frozenset', b'getattr global globals hasattr hash help hex id if import in input', b'int is isinstance issubclass iter lambda len license list locals', b'map match max memoryview min next nonlocal not object oct open or', b'ord os pass pow print property quit raise range re repr return', b'reversed round set setattr slice sorted staticmethod str sum super', b'sys threading try tuple type vars while with yield zip']
G__.pyRuntime = bytesOf__(b'# What a program of Shiton stands on, as Python: it is the first part of each\n# file bin/shiton/python.sk writes. What ends in __ or has c__ before it is ours: no\n# name of a program is so.\n#\n# A number is an int, whose operators are looked at where they are written. A\n# struct, an [N]T and an Array are things that are changed where they are, so a\n# pointer to one is it; a pointer to anything else has where that is, and v is\n# what is there. What may be none is None, or itself.\nimport os\nimport re\nimport sys\nimport threading\n\n\n# ---- the end of a program ---------------------------------------------------\n\n\ndef ended__(status):\n    sys.stdout.flush()\n    sys.stderr.flush()\n    os._exit(status)\n\n\ndef stop__(text):\n    """Of what the language does not let be, as rt.h has it: status 134 is an\n    abort\'s."""\n    os.write(2, b"sk: " + text.encode() + b"\\n")\n    ended__(134)\n\n\ndef over__(*_):\n    stop__("a number does not fit")\n\n\ndef outside__(at, count):\n    stop__("%d of %d" % (at, count))\n\n\n# ---- numbers ----------------------------------------------------------------\n\n\ndef signed__(x, bits):\n    x &= (1 << bits) - 1\n    return x - (1 << bits) if x >> bits - 1 else x\n\n\ndef some__(x):\n    return x or stop__("a division by 0")\n\n\ndef by__(x, bits):\n    return x if 0 <= x < bits else stop__("a shift by more than there is")\n\n\ndef quotient__(a, b, bits):\n    if b == 0 or b == -1 and a == -1 << bits - 1:\n        stop__("a division by 0") if b == 0 else over__()\n\n    return a // b if (a < 0) == (b < 0) else -(-a // b)\n\n\ndef rest__(a, b, bits):\n    return a - quotient__(a, b, bits) * b\n\n\n# ---- pointers to what is changed by being another ---------------------------\n\n\nclass Box__:\n    """A local a pointer is to."""\n    __slots__ = ("v",)\n\n    def __init__(self, v):\n        self.v = v\n\n\nclass Field__:\n    __slots__ = ("of", "name")\n\n    def __init__(self, of, name):\n        self.of, self.name = of, name\n\n    @property\n    def v(self):\n        return getattr(self.of, self.name)\n\n    @v.setter\n    def v(self, value):\n        setattr(self.of, self.name, value)\n\n    def __eq__(self, other):\n        return isinstance(other, Field__) and self.of is other.of and self.name == other.name\n\n\nclass Item__:\n    __slots__ = ("of", "at")\n\n    def __init__(self, of, at):\n        self.of, self.at = of, at\n\n    @property\n    def v(self):\n        return self.of[self.at]\n\n    @v.setter\n    def v(self, value):\n        self.of[self.at] = value\n\n    def __eq__(self, other):\n        return isinstance(other, Item__) and self.of is other.of and self.at == other.at\n\n\n# ---- things ----------------------------------------------------------------\n#\n# How deep one is, is in how many [N] there are structs.\n\n\nclass Thing__:\n    """A struct: things__ are the names of its fields that are things, and how\n    deep each is."""\n    __slots__ = ()\n    things__ = {}\n\n\nclass Array__(Thing__):\n    """An Array<T>: another list as it is made larger."""\n    __slots__ = ("a",)\n\n    def __init__(self, a):\n        self.a = a\n\n    def copy__(self):\n        return Array__(self.a)\n\n    def set__(self, x):\n        self.a = x.a\n\n\ndef put__(to, x, deep):\n    """What a thing is, put in another."""\n    if deep:\n        for a, b in zip(to, x):\n            put__(a, b, deep - 1)\n    elif isinstance(to, Thing__):\n        to.set__(x)\n    else:\n        to[:] = x\n\n\ndef swap__(a, b, deep):\n    if a is b:\n        return\n\n    if deep:\n        for x, y in zip(a, b):\n            swap__(x, y, deep - 1)\n    elif isinstance(a, Thing__):\n        for name in a.__slots__:\n            x, y = getattr(a, name), getattr(b, name)\n\n            if name in a.things__:\n                swap__(x, y, a.things__[name])\n            else:\n                setattr(a, name, y)\n                setattr(b, name, x)\n    else:\n        a[:], b[:] = b[:], a[:]\n\n\ndef taken__(a, zero, deep):\n    swap__(a, zero, deep)\n    return zero\n\n\ndef swapValues__(a, b):\n    a.v, b.v = b.v, a.v\n\n\ndef takenValue__(a, zero):\n    was, a.v = a.v, zero\n    return was\n\n\ndef filled__(of, *parts):\n    for at, x in parts:\n        of[at] = x\n\n    return of\n\n\ndef all__(x):\n    return x[:]\n\n\ndef made__(construct, x, *args):\n    construct(x, *args)\n    return x\n\n\ndef madeOrEnded__(end, construct, x, *args):\n    try:\n        construct(x, *args)\n    except BaseException:\n        end(x)\n        raise\n\n    return x\n\n\n# ---- slices -----------------------------------------------------------------\n\n\nclass Slice__:\n    __slots__ = ("a", "o", "n")\n\n    def __init__(self, a, o, n):\n        self.a, self.o, self.n = a, o, n\n\n\nNONE__ = Slice__(b"", 0, 0)\n\n\ndef part__(s, off, count):\n    if off + count > s.n:\n        outside__(off + count, s.n)\n\n    return Slice__(s.a, s.o + off, count)\n\n\ndef item__(s, at):\n    """Where one is of what is no thing."""\n    return Item__(s.a, s.o + at) if at < s.n else outside__(at, s.n)\n\n\ndef items__(s):\n    return Item__(s.a, s.o) if s.a is not NONE__.a and len(s.a) else None\n\n\ndef sliced__(p, count):\n    return Slice__(p.of, p.at, count) if p is not None else Slice__(b"", 0, count)\n\n\ndef copy__(to, of):\n    if of.n > to.n:\n        outside__(of.n, to.n)\n\n    to.a[to.o:to.o + of.n] = of.a[of.o:of.o + of.n]\n\n\ndef copyThings__(to, of, copy, deep):\n    """A thing stays where it is, for who has a pointer to it; deep is None of\n    what only has some in it."""\n    if of.n > to.n:\n        outside__(of.n, to.n)\n\n    new = [copy(x) for x in of.a[of.o:of.o + of.n]]\n\n    if deep is None:\n        to.a[to.o:to.o + of.n] = new\n    else:\n        put__(to.a[to.o:to.o + of.n], new, deep + 1)\n\n\ndef array__(a):\n    return Slice__(a, 0, len(a))\n\n\ndef resize__(array, count, zero):\n    more = count - len(array.a)\n    array.a = array.a[:count]\n\n    if more > 0:\n        array.a.extend(bytes(more) if type(array.a) is bytearray else [zero] * more)\n\n\ndef resizeThings__(array, count, make, copy):\n    """What is there is another too: a slice may be of what there was."""\n    array.a = [copy(x) for x in array.a[:count]]\n    array.a.extend(make() for _ in range(count - len(array.a)))\n\n\ndef bytesOf__(text):\n    return Slice__(text, 0, len(text))\n\n\ndef text__(p):\n    """A string of C\'s from where its first byte is."""\n    return bytes(p.of[p.at:p.of.index(0, p.at)])\n\n\ndef as__(x, of):\n    return x if type(x) is of else None\n\n\n# ---- errors -----------------------------------------------------------------\n\n\nclass Error__(Exception):\n    """One that a function throws, to who calls it."""\n    def __init__(self, error):\n        self.error = error\n\n\nclass Flown__(Exception):\n    """One of what a function made and gave to another, which is thrown where it\n    was made: no else on the way is of it."""\n    def __init__(self, error, of):\n        self.error, self.of = error, of\n\n\n# ---- what a for goes through ------------------------------------------------\n\n\nclass Iter__:\n    """An Iter<T>: each for begins it anew."""\n    __slots__ = ("make", "args")\n\n    def __init__(self, make, *args):\n        self.make, self.args = make, args\n\n    def __iter__(self):\n        return self.make(*self.args)\n\n    def __call__(self, put):\n        for x in self:\n            if put(x):\n                return\n\n\ndef thrown__(maker, make, *args):\n    """What a function that throws yields, for one who does not know of it."""\n    try:\n        yield from make(*args)\n    except Error__ as e:\n        raise Flown__(e.error, maker) from None\n\n\n# ---- what is C\'s: as much as there is here ----------------------------------\n\n\nc__errno = Box__(0)\n\n\ndef c____errno_location():\n    return c__errno\n\n\ndef tried__(call, *args):\n    """A call of the system\'s: -1 and why, when it does not."""\n    try:\n        return call(*args)\n    except OSError as error:\n        c__errno.v = error.errno\n        return -1\n\n\ndef form__(form, args):\n    """What printf makes of a form: of numbers, strings and characters."""\n    args = iter(args)\n\n    def one(m):\n        if m[1] == b"%":\n            return b"%"\n\n        x = next(args)\n        return (b"(null)" if x is None else x) if m[1] == b"s" else bytes([x]) if m[1] == b"c" else b"%x" % x if m[1] == b"x" else b"%d" % x\n\n    return re.sub(rb"%[lzh]*([%scdux])", one, form)\n\n\ndef c__dprintf(fd, form, *args):\n    return tried__(os.write, fd, form__(form, args))\n\n\ndef c__snprintf(to, count, form, *args):\n    text = form__(form, args)\n\n    if count:\n        kept = text[:count - 1] + b"\\0"\n        to.of[to.at:to.at + len(kept)] = kept\n\n    return len(text)\n\n\ndef c__exit(status):\n    ended__(status & 0xff)\n\n\ndef c__abort():\n    ended__(134)\n\n\ndef c__strlen(text):\n    return len(text)\n\n\ndef c__atoi(text):\n    return int(text)\n\n\ndef c__abs(x):\n    return abs(x)\n\n\ndef c__strerror(error):\n    return Item__(bytearray(os.strerror(error).encode() + b"\\0"), 0)\n\n\ndef c__memchr(p, byte, count):\n    at = p.of.find(byte, p.at, p.at + count) if p else -1\n    return Item__(p.of, at) if at >= 0 else None\n\n\ndef c__open(path, flags, *mode):\n    return tried__(os.open, path, flags, *mode)\n\n\ndef c__close(fd):\n    return tried__(lambda: os.close(fd) or 0)\n\n\ndef c__read(fd, to, count):\n    got = tried__(os.read, fd, count)\n\n    if got == -1:\n        return got\n\n    if got:\n        to.of[to.at:to.at + len(got)] = got\n\n    return len(got)\n\n\ndef c__write(fd, of, count):\n    return tried__(os.write, fd, bytes(of.of[of.at:of.at + count]) if count else b"")\n\n\n# ---- the program ------------------------------------------------------------\n\n\nclass Globals__:\n    pass\n\n\nG__ = Globals__()\n\n\ndef run__(main):\n    """The program: what it calls may be deep in one another."""\n    def run():\n        try:\n            ended__(main(Slice__([os.fsencode(arg) for arg in sys.argv], 0, len(sys.argv))) & 0xff)\n        except BaseException:\n            sys.excepthook(*sys.exc_info())\n            ended__(70)\n\n    sys.setrecursionlimit(1 << 20)\n    threading.stack_size(1 << 28)\n    thread = threading.Thread(target=run)\n    thread.start()\n    thread.join()\n')
G__.cppWords = [b'alignas alignof asm auto bool break case catch char class concept ', b'const consteval constexpr constinit continue co_await co_return ', b'co_yield decltype default delete do double dynamic_cast else enum ', b'explicit export extern false float for friend goto if inline int ', b'long main mutable namespace new noexcept nullptr operator private ', b'protected public register reinterpret_cast requires return short ', b'signed sizeof static static_assert static_cast struct switch ', b'template this thread_local throw true try typedef typeid typename ', b'union unsigned using virtual void volatile wchar_t while errno ', b'stdin stdout stderr environ assert NULL EOF sk tools']
G__.cppRuntime = bytesOf__(b'// What a program of .sk stands on, as C++: the numbers that end it when they\n// do not fit, slices, what new makes and a Ref of it, and errors: what a\n// program calls extern is here.\n\n#include <stddef.h>\n#include <stdint.h>\n#include <stdio.h>\n#include <stdlib.h>\n#include <string.h>\n#include <unistd.h>\n\n// Placement new expressions are lowered directly by Clang; no runtime call uses\n// this overload.\nvoid* operator new(size_t, void*) noexcept;\n\nnamespace sk {\n    using i8 = int8_t;\n    using i16 = int16_t;\n    using i32 = int32_t;\n    using i64 = int64_t;\n    using u8 = uint8_t;\n    using u16 = uint16_t;\n    using u32 = uint32_t;\n    using u64 = uint64_t;\n    using cstr = const char*;\n\n    // ---- the end of a program\n\n    // Of what the language does not let be: a word of it, and an abort, of\n    // which the kernel says where it was.\n    [[noreturn, gnu::cold, gnu::noinline]] inline void stop(cstr text) {\n        dprintf(STDERR_FILENO, "sk: %s\\n", text);\n        abort();\n    }\n\n    [[noreturn, gnu::cold, gnu::noinline]] inline void overflowed() {\n        stop("a number does not fit");\n    }\n\n    [[noreturn, gnu::cold, gnu::noinline]] inline void outside(u32 at, u32 count) {\n        dprintf(STDERR_FILENO, "sk: %u of %u\\n", at, count);\n        abort();\n    }\n\n    // ---- numbers\n\n    template <typename T>\n    constexpr T add(T a, T b) {\n        T r{};\n        if (__builtin_add_overflow(a, b, &r)) [[unlikely]] {\n            overflowed();\n        }\n        return r;\n    }\n\n    template <typename T>\n    constexpr T sub(T a, T b) {\n        T r{};\n        if (__builtin_sub_overflow(a, b, &r)) [[unlikely]] {\n            overflowed();\n        }\n        return r;\n    }\n\n    template <typename T>\n    constexpr T mul(T a, T b) {\n        T r{};\n        if (__builtin_mul_overflow(a, b, &r)) [[unlikely]] {\n            overflowed();\n        }\n        return r;\n    }\n\n    // The least there is by -1 is one more than the most.\n    template <typename T>\n    constexpr bool divides(T a, T b) {\n        return b != 0 && (T(-1) > T(0) || b != T(-1) || sub(T(0), a) == T(-a));\n    }\n\n    template <typename T>\n    constexpr T div(T a, T b) {\n        if (!divides(a, b)) [[unlikely]] {\n            stop("a division by 0");\n        }\n        return a / b;\n    }\n\n    template <typename T>\n    constexpr T mod(T a, T b) {\n        if (!divides(a, b)) [[unlikely]] {\n            stop("a division by 0");\n        }\n        return a % b;\n    }\n\n    template <typename T, typename N>\n    constexpr T shl(T a, N by) {\n        if (u64(by) >= sizeof(T) * 8) [[unlikely]] {\n            stop("a shift by more than there is");\n        }\n        return T(a << by);\n    }\n\n    template <typename T, typename N>\n    constexpr T shr(T a, N by) {\n        if (u64(by) >= sizeof(T) * 8) [[unlikely]] {\n            stop("a shift by more than there is");\n        }\n        return T(a >> by);\n    }\n\n    template <typename T>\n    constexpr void addTo(T& to, T by) {\n        to = add<T>(to, by);\n    }\n\n    template <typename T>\n    constexpr void subTo(T& to, T by) {\n        to = sub<T>(to, by);\n    }\n\n    template <typename T>\n    constexpr void mulTo(T& to, T by) {\n        to = mul<T>(to, by);\n    }\n\n    template <typename T>\n    constexpr void divTo(T& to, T by) {\n        to = div<T>(to, by);\n    }\n\n    template <typename T>\n    constexpr void modTo(T& to, T by) {\n        to = mod<T>(to, by);\n    }\n\n    template <typename T, typename N>\n    constexpr void shlTo(T& to, N by) {\n        to = shl<T>(to, by);\n    }\n\n    template <typename T, typename N>\n    constexpr void shrTo(T& to, N by) {\n        to = shr<T>(to, by);\n    }\n\n    template <typename T>\n    constexpr T wrapAdd(T a, T b) {\n        T r{};\n        (void)__builtin_add_overflow(a, b, &r);\n        return r;\n    }\n\n    template <typename T>\n    constexpr T wrapSub(T a, T b) {\n        T r{};\n        (void)__builtin_sub_overflow(a, b, &r);\n        return r;\n    }\n\n    template <typename T>\n    constexpr T wrapMul(T a, T b) {\n        T r{};\n        (void)__builtin_mul_overflow(a, b, &r);\n        return r;\n    }\n\n    // The number a number is, of another type.\n    template <typename T, typename S>\n    constexpr T to(S x) {\n        T r{};\n        if (__builtin_add_overflow(x, S(0), &r)) [[unlikely]] {\n            overflowed();\n        }\n        return r;\n    }\n\n    // ---- some bits of a struct of C\'s: Width of them from From, of the number\n    // of a T\'s size that is At bytes in\n\n    template <u32 Size>\n    struct Bits;\n\n    template <>\n    struct Bits<1> {\n        using T = u8;\n    };\n\n    template <>\n    struct Bits<2> {\n        using T = u16;\n    };\n\n    template <>\n    struct Bits<4> {\n        using T = u32;\n    };\n\n    template <>\n    struct Bits<8> {\n        using T = u64;\n    };\n\n    template <typename T, u32 At, u32 From, u32 Width>\n    T bits(const void* of) {\n        const u64 all = *reinterpret_cast<const typename Bits<sizeof(T)>::T*>(static_cast<const u8*>(of) + At);\n        const u64 high = all << (64 - From - Width);\n        return T(-1) < T(0) ? T(i64(high) >> (64 - Width)) : T(high >> (64 - Width));\n    }\n\n    template <typename T, u32 At, u32 From, u32 Width>\n    void setBits(void* of, T x) {\n        auto* to = reinterpret_cast<typename Bits<sizeof(T)>::T*>(static_cast<u8*>(of) + At);\n        const u64 mask = (~u64(0) >> (64 - Width)) << From;\n        *to = (*to & ~mask) | ((u64(x) << From) & mask);\n        if (bits<T, At, From, Width>(of) != x) [[unlikely]] {\n            overflowed();\n        }\n    }\n\n    // ---- a value, or the errno there is none for\n\n    struct Ok {};\n\n    struct Fail {\n        i32 error;\n    };\n\n    template <typename T>\n    struct Error {\n        i32 failed = 0;\n        T ok{};\n\n        Error(T value)\n            : ok(value)\n        {\n        }\n\n        Error(Fail f)\n            : failed(f.error)\n        {\n        }\n    };\n\n    template <>\n    struct Error<void> {\n        i32 failed = 0;\n\n        Error(Ok) {\n        }\n\n        Error(Fail f)\n            : failed(f.error)\n        {\n        }\n    };\n\n    // ---- a function as a value\n\n    template <typename R, typename... A>\n    using Bare = R (*)(A...);\n\n    // One of C\'s, of these and any other arguments.\n    template <typename R, typename... A>\n    using Variadic = R (*)(A..., ...);\n\n    // One that may be made in a call: its code, and what that goes through.\n    template <typename R, typename... A>\n    struct Fn {\n        R (*code)(void* with, A...) = nullptr;\n        void* with = nullptr;\n\n        constexpr Fn() = default;\n\n        constexpr Fn(decltype(nullptr)) {\n        }\n\n        constexpr Fn(R (*c)(void*, A...), void* w)\n            : code(c)\n            , with(w)\n        {\n        }\n\n        // Of what is made in a call, and is there as long as that is.\n        template <typename F>\n        static Fn of(F& f) {\n            return {[](void* w, A... a) -> R { return (*static_cast<F*>(w))(a...); }, &f};\n        }\n\n        R operator()(A... a) const {\n            return code(with, a...);\n        }\n\n        explicit constexpr operator bool() const {\n            return code != nullptr;\n        }\n\n        friend constexpr bool operator==(Fn f, decltype(nullptr)) {\n            return !f;\n        }\n    };\n\n    template <auto F, typename R, typename... A>\n    R called(void*, A... a) {\n        return F(a...);\n    }\n\n    // Of a function of the program\'s.\n    template <auto F, typename R, typename... A>\n    constexpr Fn<R, A...> named(R (*)(A...)) {\n        return {&called<F, R, A...>, nullptr};\n    }\n\n    // ---- what may be there. Of a pointer and of a function it is that, or\n    // null; of another it is this.\n\n    template <typename T>\n    struct Maybe {\n        bool there = false;\n        T value{};\n\n        constexpr Maybe() = default;\n\n        constexpr Maybe(decltype(nullptr)) {\n        }\n\n        constexpr Maybe(T v)\n            : there(true)\n            , value(v)\n        {\n        }\n\n        explicit constexpr operator bool() const {\n            return there;\n        }\n\n        friend constexpr bool operator==(const Maybe& m, decltype(nullptr)) {\n            return !m.there;\n        }\n    };\n\n    // What a function returns from within a for: there once it is put there.\n    template <typename T>\n    union Kept {\n        T value;\n        char none;\n\n        Kept()\n            : none(0)\n        {\n        }\n\n        void put(T what) {\n            new (&value) T(what);\n        }\n    };\n\n    // ---- owners. A struct of a program\'s has an end_ the compiler writes.\n\n    template <typename T, u32 N>\n    struct Array {\n        T v[N];\n    };\n\n    template <typename T, u32 N>\n    void end_(Array<T, N>* a) {\n        for (T& item : a->v) {\n            end_(&item);\n        }\n    }\n\n    template <typename T>\n    void end_(Maybe<T>* m) {\n        if (m->there) {\n            end_(&m->value);\n        }\n    }\n\n    inline void end_(void*) {\n    }\n\n    // A value nobody named.\n    template <typename T>\n    void end(T value) {\n        end_(&value);\n    }\n\n    // A value given to where another was.\n    template <typename T>\n    void give(T value, T* to) {\n        end_(to);\n        *to = value;\n    }\n\n    template <typename T>\n    struct Ending {\n        T& value;\n\n        ~Ending() {\n            end_(&value);\n        }\n    };\n\n    template <typename T>\n    Ending(T&) -> Ending<T>;\n\n    template <typename T>\n    void swap(T* a, T* b) {\n        T was = *a;\n        *a = *b;\n        *b = was;\n    }\n\n    template <typename T>\n    T take(T* from) {\n        T was = *from;\n        *from = T{};\n        return was;\n    }\n\n    // ---- memory let go of, which is memory again after a drain: when what a\n    // program waited for is handled, and no pointer of the handling is left\n\n    struct Later {\n        void* what;\n        void (*give)(void*);\n    };\n\n    inline Later* later;\n    inline u32 laterCount, laterRoom;\n\n    inline void* allocated(void* p) {\n        if (!p) {\n            stop("out of memory");\n        }\n        return p;\n    }\n\n    [[gnu::noinline]] inline void moreLater() {\n        laterRoom = laterRoom ? mul<u32>(laterRoom, 2) : 64;\n        later = static_cast<Later*>(allocated(realloc(later, mul<u32>(laterRoom, sizeof(Later)))));\n    }\n\n    inline void afterwards(void* what, void (*give)(void*)) {\n        if (laterCount == laterRoom) {\n            moreLater();\n        }\n        later[laterCount++] = {what, give};\n    }\n\n    inline void letGo(u32 memory) {\n        if (memory) {\n            afterwards(reinterpret_cast<void*>(memory), free);\n        }\n    }\n\n    inline void drain() {\n        for (u32 i = 0; i < laterCount; ++i) {\n            later[i].give(later[i].what);\n        }\n        laterCount = 0;\n    }\n\n    // ---- where things are, and how many\n\n    template <typename T>\n    struct Slice {\n        T* items;\n        u32 count;\n\n        operator Slice<const T>() const {\n            return {items, count};\n        }\n    };\n\n    inline u32 within(u32 at, u32 count) {\n        if (at >= count) [[unlikely]] {\n            outside(at, count);\n        }\n        return at;\n    }\n\n    inline void inside(u32 off, u32 count, u32 of) {\n        if (off > of || count > of - off) [[unlikely]] {\n            outside(off + count, of);\n        }\n    }\n\n    template <typename T>\n    T& item(Slice<T> s, u32 at) {\n        return s.items[within(at, s.count)];\n    }\n\n#ifdef SK_GC\n    // ---- what new makes with a GC. There is none here yet: nothing it makes is\n    // ever let go of, which a program does not see but by how much it takes.\n\n    template <typename T>\n    T* kept(u32 count) {\n        return static_cast<T*>(allocated(calloc(count, sizeof(T))));\n    }\n\n    template <typename T>\n    T* new_() {\n        return new (kept<T>(1)) T{};\n    }\n\n    template <typename T>\n    struct Making {\n        T* p;\n\n        T* done() {\n            return p;\n        }\n    };\n\n    template <typename T>\n    Making(T*) -> Making<T>;\n\n    // Of an Array: so many items one after another.\n    template <typename T>\n    struct Items {\n        T* at;\n        u32 count;\n    };\n\n    template <typename T>\n    void resize(Items<T>* of, u32 count) {\n        T* more = count ? kept<T>(count) : nullptr;\n        for (u32 i = 0; i < count && i < of->count; ++i) {\n            more[i] = of->at[i];\n        }\n        *of = {more, count};\n    }\n\n    template <typename T>\n    Slice<const T> all(const Items<T>* of) {\n        return {of->at, of->count};\n    }\n\n    template <typename T>\n    Slice<T> all(Items<T>* of) {\n        return {of->at, of->count};\n    }\n\n    template <typename T>\n    Slice<T> part(Slice<T> s, u32 off, u32 count) {\n        inside(off, count, s.count);\n        return {s.items + off, count};\n    }\n\n    // Any of the items may be of both.\n    template <typename T>\n    void copy(Slice<T> to, Slice<const T> from) {\n        inside(0, from.count, to.count);\n        memmove(static_cast<void*>(to.items), from.items, from.count * sizeof(T));\n    }\n\n    inline Slice<const u8> bytesOf(cstr text) {\n        return {reinterpret_cast<const u8*>(text), strlen(text)};\n    }\n\n    // A pointer to what new made, of any type, and which that is.\n    struct Any {\n        void* p;\n        const void* type;\n    };\n\n    template <typename T>\n    inline char typeOf;\n\n    template <typename T>\n    Any any(T* p) {\n        return {p, &typeOf<T>};\n    }\n\n    template <typename T>\n    T* as(Any a) {\n        return a.type == &typeOf<T> ? static_cast<T*>(a.p) : nullptr;\n    }\n#else\n    // ---- what new makes, and a ref of it. The place of a T is one of a T for\n    // good; its time is odd while there is one in it, and is another for the\n    // next.\n\n    template <typename T>\n    struct Place {\n        u32 time;\n        Place* next;\n        alignas(T) unsigned char bytes[sizeof(T)];\n\n        static Place* of(const T* p) {\n            return reinterpret_cast<Place*>(reinterpret_cast<unsigned char*>(const_cast<T*>(p)) - __builtin_offsetof(Place, bytes));\n        }\n    };\n\n    template <typename T>\n    struct Ref {\n        T* p;\n        u32 time;\n    };\n\n    template <typename T>\n    inline Place<T>* places;\n\n    template <typename T>\n    [[gnu::noinline]] void morePlaces() {\n        constexpr u32 many = 4096 / sizeof(Place<T>) ? 4096 / sizeof(Place<T>) : 1;\n        auto* p = static_cast<Place<T>*>(allocated(calloc(many, sizeof(Place<T>))));\n        for (u32 i = many; i-- > 0;) {\n            p[i].next = places<T>;\n            places<T> = p + i;\n        }\n    }\n\n    template <typename T>\n    T* new_() {\n        if (!places<T>) {\n            morePlaces<T>();\n        }\n        Place<T>* place = places<T>;\n        places<T> = place->next;\n        ++place->time;\n        return new (place->bytes) T{};\n    }\n\n    template <typename T>\n    void delete_(T* p) {\n        Place<T>* place = Place<T>::of(p);\n        if (!(place->time & 1)) {\n            stop("deleted twice");\n        }\n        ++place->time;\n        end_(p);\n        // A place whose times are out is nobody\'s.\n        if (place->time == 0) {\n            return;\n        }\n        afterwards(place, [](void* what) {\n            auto* place = static_cast<Place<T>*>(what);\n            place->next = places<T>;\n            places<T> = place;\n        });\n    }\n\n    // What new makes and a construct has not done with: it is no more when that\n    // throws.\n    template <typename T>\n    struct Making {\n        T* p;\n\n        T* done() {\n            T* was = p;\n            p = nullptr;\n            return was;\n        }\n\n        ~Making() {\n            if (p) {\n                delete_(p);\n            }\n        }\n    };\n\n    template <typename T>\n    Making(T*) -> Making<T>;\n\n    // A ref of what is deleted is of nothing.\n    template <typename T>\n    Ref<T> ref(T* p) {\n        const u32 time = Place<T>::of(p)->time;\n        return {p, time & 1 ? time : 0};\n    }\n\n    template <typename T>\n    T* get(Ref<T> r) {\n        return r.p && Place<T>::of(r.p)->time == r.time ? r.p : nullptr;\n    }\n\n    template <typename T>\n    bool empty(Ref<T> r) {\n        return !r.p;\n    }\n#endif\n}\n')
G__.goWords = [b'break case chan const continue default defer else for func go ', b'goto if import interface map package range return select ', b'struct switch type var any bool string true false nil iota len ', b'cap append copy make new min max clear close complex delete ', b'imag panic print println real recover int uint int8 int16 ', b'int32 int64 uint8 uint16 uint32 uint64 uintptr float32 float64 ', b'error byte rune comparable fallthrough bytes fmt os strings ', b'syscall unsafe main init']
G__.goRuntime = bytesOf__(b'//go:build go1.23\n\n// What a program of Shiton stands on, as Go: it is the first part of each file\n// bin/shiton/go.sk writes. What ends in __ or has c__ before it is ours: no name\n// of a program is so.\n//\n// A *T is a pointer of Go\'s, nil where a ?*T is none; what else may be none is\n// a maybe__. A []T is a slice, and so is an Array, whose room is all its own. An\n// error is a panic, for the first who has an else.\npackage main\n\nimport (\n\t"bytes"\n\t"fmt"\n\t"os"\n\t"runtime/debug"\n\t"strings"\n\t"syscall"\n\t"unsafe"\n)\n\ntype signed__ interface {\n\t~int8 | ~int16 | ~int32 | ~int64\n}\n\ntype unsigned__ interface {\n\t~uint8 | ~uint16 | ~uint32 | ~uint64\n}\n\ntype int__ interface{ signed__ | unsigned__ }\n\ntype maybe__[T any] struct {\n\tv  T\n\tok bool\n}\n\nfunc some__[T any](x T) maybe__[T] { return maybe__[T]{x, true} }\n\n// ---- the end of a program ---------------------------------------------------\n\n// Of what the language does not let be, as rt.h has it: status 134 is an\n// abort\'s.\nfunc stop__(text string) {\n\tos.Stderr.WriteString("sk: " + text + "\\n")\n\tos.Exit(134)\n}\n\nfunc over__() { stop__("a number does not fit") }\n\nfunc outside__(at, count int) { stop__(fmt.Sprintf("%d of %d", at, count)) }\n\n// ---- numbers ----------------------------------------------------------------\n\nfunc add__[T signed__](a, b T) T {\n\tc := a + b\n\tif (c < a) != (b < 0) {\n\t\tover__()\n\t}\n\treturn c\n}\n\nfunc addU__[T unsigned__](a, b T) T {\n\tc := a + b\n\tif c < a {\n\t\tover__()\n\t}\n\treturn c\n}\n\nfunc sub__[T signed__](a, b T) T {\n\tc := a - b\n\tif (c > a) != (b < 0) {\n\t\tover__()\n\t}\n\treturn c\n}\n\nfunc subU__[T unsigned__](a, b T) T {\n\tif b > a {\n\t\tover__()\n\t}\n\treturn a - b\n}\n\nfunc mul__[T signed__](a, b T) T {\n\tc := a * b\n\tif b != 0 && (c/b != a || b == -1 && a < 0 && c < 0) {\n\t\tover__()\n\t}\n\treturn c\n}\n\nfunc mulU__[T unsigned__](a, b T) T {\n\tc := a * b\n\tif b != 0 && c/b != a {\n\t\tover__()\n\t}\n\treturn c\n}\n\nfunc quotient__[T signed__](a, b T) T {\n\tif b == 0 {\n\t\tstop__("a division by 0")\n\t}\n\tif b == -1 && a < 0 && -a < 0 {\n\t\tover__()\n\t}\n\treturn a / b\n}\n\nfunc quotientU__[T unsigned__](a, b T) T {\n\tif b == 0 {\n\t\tstop__("a division by 0")\n\t}\n\treturn a / b\n}\n\nfunc rest__[T signed__](a, b T) T { return a - quotient__(a, b)*b }\n\nfunc restU__[T unsigned__](a, b T) T { return a - quotientU__(a, b)*b }\n\nfunc by__[T int__](x T, width uint64) uint64 {\n\tif x < 0 || uint64(x) >= width {\n\t\tstop__("a shift by more than there is")\n\t}\n\treturn uint64(x)\n}\n\nfunc to__[T, S int__](x S) T {\n\ty := T(x)\n\tif S(y) != x || (y < 0) != (x < 0) {\n\t\tover__()\n\t}\n\treturn y\n}\n\nfunc bit__[T int__](x bool) T {\n\tif x {\n\t\treturn 1\n\t}\n\treturn 0\n}\n\nfunc and__(a, b bool) bool { return a && b }\nfunc or__(a, b bool) bool  { return a || b }\n\nfunc choose__[T any](test bool, a, b T) T {\n\tif test {\n\t\treturn a\n\t}\n\treturn b\n}\n\n// ---- places -----------------------------------------------------------------\n\nfunc in__(at, count uint32) uint32 {\n\tif at >= count {\n\t\toutside__(int(at), int(count))\n\t}\n\treturn at\n}\n\nfunc at__[T any](s []T, at uint32) *T {\n\tif uint64(at) >= uint64(len(s)) {\n\t\toutside__(int(at), len(s))\n\t}\n\treturn &s[at]\n}\n\nfunc part__[T any](s []T, off, count uint32) []T {\n\tend := uint64(off) + uint64(count)\n\tif end > uint64(len(s)) {\n\t\toutside__(int(end), len(s))\n\t}\n\treturn s[off:end]\n}\n\n// Where the first is, or would be: of none of what there is room for, too.\nfunc items__[T any](s []T) *T { return unsafe.SliceData(s) }\n\nfunc copy__[T any](to, of []T) {\n\tif len(of) > len(to) {\n\t\toutside__(len(of), len(to))\n\t}\n\tcopy(to, of)\n}\n\n// A slice of what there was stays of that.\nfunc resize__[T any](a *[]T, count uint32) {\n\tmade := make([]T, count)\n\tcopy(made, *a)\n\t*a = made\n}\n\nfunc take__[T any](from *T) T {\n\tvar zero T\n\tx := *from\n\t*from = zero\n\treturn x\n}\n\nfunc swap__[T any](a, b *T) { *a, *b = *b, *a }\n\nfunc bytesOf__(text string) []byte { return unsafe.Slice(unsafe.StringData(text), len(text)) }\n\n// A string of C\'s from where its first byte is, and where that of one is.\nfunc text__(p *uint8) string {\n\tcount := 0\n\tfor *(*uint8)(unsafe.Add(unsafe.Pointer(p), count)) != 0 {\n\t\tcount++\n\t}\n\treturn string(unsafe.Slice(p, count))\n}\n\nfunc ofText__(text string) *uint8 { return &append([]byte(text), 0)[0] }\n\nfunc as__[T any](x any) *T {\n\tp, _ := x.(*T)\n\treturn p\n}\n\n// ---- what is made, and what ends --------------------------------------------\n\nfunc made__[T any](construct func(x *T)) T {\n\tvar x T\n\tconstruct(&x)\n\treturn x\n}\n\nfunc madeNew__[T any](construct func(x *T)) *T {\n\tx := new(T)\n\tconstruct(x)\n\treturn x\n}\n\nfunc madeOrEnded__[T any](construct func(x *T), end func(x *T)) T {\n\tvar x T\n\tright := false\n\tdefer func() {\n\t\tif !right {\n\t\t\tend(&x)\n\t\t}\n\t}()\n\tconstruct(&x)\n\tright = true\n\treturn x\n}\n\n// A for of one turn, whose steps are those of a block: whatever leaves it, the\n// end is come to.\nfunc ending__(end func()) func(func() bool) {\n\treturn func(steps func() bool) {\n\t\tdefer end()\n\t\tsteps()\n\t}\n}\n\n// ---- errors -----------------------------------------------------------------\n\n// One that a function throws, to who calls it.\ntype thrown__ struct{ error int32 }\n\n// One of what a function made and gave to another, which is thrown where it was\n// made: no else on the way is of it.\ntype flown__ struct {\n\terror int32\n\tof    *frame__\n}\n\n// A call of a function that makes others: where it is, is which.\ntype frame__ struct{ _ int8 }\n\nfunc try__[T any](call func() T) (got T, error int32, failed bool) {\n\tdefer func() {\n\t\tswitch x := recover().(type) {\n\t\tcase nil:\n\t\tcase thrown__:\n\t\t\terror, failed = x.error, true\n\t\tdefault:\n\t\t\tpanic(x)\n\t\t}\n\t}()\n\treturn call(), 0, false\n}\n\nfunc tryNothing__(call func()) (error int32, failed bool) {\n\t_, error, failed = try__(func() bool { call(); return true })\n\treturn\n}\n\n// What is done with an error that goes out of a function made in another, or of\n// one that makes others: x is what it is, mine is this call, when it made some,\n// and around is who has this one, when nobody who calls it knows that it throws.\n// raises says that this one is so. One that comes while away is of who goes\n// through what this yields.\nfunc lands__(x any, mine, around *frame__, raises bool, away *bool) {\n\tif x == nil {\n\t\treturn\n\t}\n\tif away == nil || !*away {\n\t\terror, right := int32(0), false\n\t\tswitch x := x.(type) {\n\t\tcase thrown__:\n\t\t\terror, right = x.error, raises\n\t\tcase flown__:\n\t\t\terror, right = x.error, x.of == mine\n\t\t}\n\t\tif right && around != nil {\n\t\t\tpanic(flown__{error, around})\n\t\t}\n\t\tif right {\n\t\t\tpanic(thrown__{error})\n\t\t}\n\t}\n\tpanic(x)\n}\n\nfunc away__[T any](away *bool, yield func(x T) bool) func(x T) bool {\n\treturn func(x T) bool {\n\t\t*away = true\n\t\ton := yield(x)\n\t\t*away = false\n\t\treturn on\n\t}\n}\n\n// What a function that throws yields, for one who does not know of it.\nfunc later__[T any](mine *frame__, each func(func(x T) bool)) func(func(x T) bool) {\n\treturn func(yield func(x T) bool) {\n\t\taway := false\n\t\tdefer func() { lands__(recover(), nil, mine, true, &away) }()\n\t\teach(away__(&away, yield))\n\t}\n}\n\n// ---- what is C\'s: as much as there is here ----------------------------------\n\nvar c__errno int32\n\nfunc c____errno_location() *int32 { return &c__errno }\n\n// What a call of the system\'s gives: -1 and why, when it does not.\nfunc tried__(call func() (int, error)) int32 {\n\tfor {\n\t\tgot, err := call()\n\t\tif err == syscall.EINTR {\n\t\t\tcontinue\n\t\t}\n\t\tif err != nil {\n\t\t\tc__errno = int32(err.(syscall.Errno))\n\t\t\treturn -1\n\t\t}\n\t\treturn int32(got)\n\t}\n}\n\n// What printf makes of a form: of numbers, strings and characters.\nfunc form__(form string, args []any) []byte {\n\tvar made []byte\n\tfor i := 0; i < len(form); i++ {\n\t\tif form[i] != \'%\' {\n\t\t\tmade = append(made, form[i])\n\t\t\tcontinue\n\t\t}\n\t\tfor i++; strings.IndexByte("lzh*", form[i]) >= 0; i++ {\n\t\t}\n\t\tif form[i] == \'%\' {\n\t\t\tmade = append(made, \'%\')\n\t\t\tcontinue\n\t\t}\n\t\tx := args[0]\n\t\targs = args[1:]\n\t\tif m, is := x.(maybe__[string]); is {\n\t\t\tx = m.v\n\t\t\tif !m.ok {\n\t\t\t\tx = "(null)"\n\t\t\t}\n\t\t}\n\t\tswitch form[i] {\n\t\tcase \'x\':\n\t\t\tmade = fmt.Appendf(made, "%x", x)\n\t\tcase \'c\':\n\t\t\tmade = append(made, fmt.Sprintf("%c", x)...)\n\t\tdefault:\n\t\t\tmade = fmt.Append(made, x)\n\t\t}\n\t}\n\treturn made\n}\n\nfunc c__dprintf(fd int32, form maybe__[string], args ...any) int32 {\n\treturn tried__(func() (int, error) { return syscall.Write(int(fd), form__(form.v, args)) })\n}\n\nfunc c__snprintf(to *uint8, count uint32, form maybe__[string], args ...any) int32 {\n\ttext := form__(form.v, args)\n\tif count != 0 {\n\t\tkept := text[:min(len(text), int(count)-1)]\n\t\tcopy(unsafe.Slice(to, count), kept)\n\t\tunsafe.Slice(to, count)[len(kept)] = 0\n\t}\n\treturn int32(len(text))\n}\n\nfunc c__exit(status int32) { os.Exit(int(status & 0xff)) }\nfunc c__abort()            { os.Exit(134) }\n\nfunc c__strlen(text maybe__[string]) uint32 { return uint32(len(text.v)) }\n\nfunc c__atoi(text maybe__[string]) int32 {\n\tvar n int32\n\tfmt.Sscanf(text.v, "%d", &n)\n\treturn n\n}\n\nfunc c__abs(x int32) int32 { return max(x, -x) }\n\nfunc c__strerror(error int32) *uint8 {\n\ttext := syscall.Errno(error).Error()\n\treturn ofText__(strings.ToUpper(text[:1]) + text[1:])\n}\n\nfunc c__memchr(of unsafe.Pointer, b int32, count uint32) unsafe.Pointer {\n\tat := bytes.IndexByte(unsafe.Slice((*byte)(of), count), byte(b))\n\tif at < 0 {\n\t\treturn nil\n\t}\n\treturn unsafe.Add(of, at)\n}\n\nfunc c__open(path maybe__[string], flags int32, mode ...any) int32 {\n\tbits := uint32(0)\n\tif len(mode) != 0 {\n\t\tfmt.Sscan(fmt.Sprint(mode[0]), &bits)\n\t}\n\treturn tried__(func() (int, error) { return syscall.Open(path.v, int(flags), bits) })\n}\n\nfunc c__close(fd int32) int32 {\n\treturn tried__(func() (int, error) { return 0, syscall.Close(int(fd)) })\n}\n\nfunc c__read(fd int32, to unsafe.Pointer, count uint32) int32 {\n\treturn tried__(func() (int, error) { return syscall.Read(int(fd), unsafe.Slice((*byte)(to), count)) })\n}\n\nfunc c__write(fd int32, of unsafe.Pointer, count uint32) int32 {\n\treturn tried__(func() (int, error) { return syscall.Write(int(fd), unsafe.Slice((*byte)(of), count)) })\n}\n\n// ---- the program ------------------------------------------------------------\n\n// A program is a compiler, mostly, which is done before it has filled the memory:\n// the collector may come later than Go has it, unless GOGC says when.\nfunc run__(main func(args []string) int32) {\n\tif os.Getenv("GOGC") == "" {\n\t\tdebug.SetGCPercent(400)\n\t}\n\tc__exit(main(os.Args))\n}\n')
G__.cGroups = b'functions consts values vars types structs opaque absent'
G__.formed = Map__2()
G__.known = Map__14()
G__.marks = b'<<= >>= .. -> <= >= == != << += -= *= /= %= &= |= ^='
G__.headers = b'if for while until loop do step block throw break'
G__.assigns = b'= += -= *= /= %= <<= >>= &= |= ^='
G__.escapes = b'a\x07b\x08f\x0cn\nr\rt\tv\x0b\\\\\'\'""'


if __name__ == "__main__":
    run__(main__1)
