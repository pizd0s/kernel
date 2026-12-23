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
