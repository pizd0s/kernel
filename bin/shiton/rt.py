# Runtime for Shiton compiled to Python (bin/shiton/python.sk), aimed at
# readable, idiomatic bootstrap code.
from dataclasses import dataclass, field as _field, fields as _fields
import os
import re
import sys
import threading


class Err(Exception):
    def __init__(self, why):
        self.why = why


def ended_(status):
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(status)


def signed_(x, bits):
    x &= (1 << bits) - 1
    return x - (1 << bits) if x >> (bits - 1) else x


def quot_(a, b):
    return a // b if (a < 0) == (b < 0) else -(-a // b)


def rem_(a, b):
    return a - quot_(a, b) * b


class Box_:
    __slots__ = ("v",)

    def __init__(self, v):
        self.v = v


class Field_:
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
        return isinstance(other, Field_) and self.of is other.of and self.name == other.name


class Item_:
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
        return isinstance(other, Item_) and self.of is other.of and self.at == other.at

    def __getitem__(self, s):
        if isinstance(s, slice):
            stop = None if s.stop is None else self.at + s.stop
            return self.of[self.at + (s.start or 0):stop:s.step]
        return self.of[self.at + s]


class Struct_:
    _vals = {}
    _names = None

    def __init_subclass__(cls):
        super().__init_subclass__()
        cls._names = None

    @classmethod
    def _field_names(cls):
        if cls._names is None:
            cls._names = tuple(f.name for f in _fields(cls))
        return cls._names

    def copy(self):
        out = self.__class__.__new__(self.__class__)
        vals = self._vals
        for name in self._field_names():
            v = getattr(self, name)
            setattr(out, name, copy_(v, vals[name]) if name in vals else v)
        return out

    def set(self, other):
        vals = self._vals
        for name in self._field_names():
            v = getattr(other, name)
            if name in vals:
                cur = getattr(self, name)
                if cur is None or v is None or isinstance(cur, tuple) or isinstance(v, tuple):
                    setattr(self, name, copy_(v, vals[name]))
                else:
                    set_(cur, v, vals[name])
            else:
                setattr(self, name, v)

    def swap(self, other):
        if self is other:
            return
        vals = self._vals
        for name in self._field_names():
            a, b = getattr(self, name), getattr(other, name)
            if name in vals and not (a is None or b is None or isinstance(a, tuple) or isinstance(b, tuple)):
                swap_(a, b, vals[name])
            else:
                setattr(self, name, b)
                setattr(other, name, a)


_UNSET = object()


class Union_:
    __slots__ = ("tag", "val")
    _tag0 = ""
    _val0 = staticmethod(lambda: None)
    _vals = {}

    def __init__(self, tag=None, val=_UNSET):
        if tag is None:
            self.tag = self._tag0
            self.val = self._val0()
        else:
            self.tag = tag
            self.val = self._val0() if val is _UNSET else val

    def get(self, tag):
        if self.tag != tag:
            return None
        if tag in self._vals:
            return copy_(self.val, self._vals[tag])
        return self.val

    def at(self, tag):
        return self.val if self.tag == tag else None

    def field(self, tag):
        return Field_(self, "val") if self.tag == tag else None

    def copy(self):
        v = copy_(self.val, self._vals[self.tag]) if self.tag in self._vals else self.val
        return self.__class__(self.tag, v)

    def set(self, other):
        self.tag = other.tag
        self.val = copy_(other.val, self._vals[other.tag]) if other.tag in self._vals else other.val

    def swap(self, other):
        self.tag, other.tag = other.tag, self.tag
        self.val, other.val = other.val, self.val


def copy_(x, deep=0):
    if deep:
        return [copy_(e, deep - 1) for e in x]
    if isinstance(x, (Struct_, Union_, bytearray, list)):
        return x.copy()
    if isinstance(x, tuple):
        return tuple(copy_(e) for e in x)
    return x


def set_(to, src, deep=0):
    if deep:
        for i, b in enumerate(src):
            a = to[i]
            if deep == 1 and (a is None or b is None or isinstance(a, tuple) or isinstance(b, tuple)):
                to[i] = copy_(b)
            else:
                set_(a, b, deep - 1)
    elif isinstance(to, (Struct_, Union_)):
        to.set(src)
    else:
        to[:] = src


def swap_(a, b, deep=0):
    if a is b:
        return
    if deep:
        for i in range(len(a)):
            x, y = a[i], b[i]
            if deep == 1 and (x is None or y is None or isinstance(x, tuple) or isinstance(y, tuple)):
                a[i], b[i] = y, x
            else:
                swap_(x, y, deep - 1)
    elif isinstance(a, (Struct_, Union_)):
        a.swap(b)
    else:
        a[:], b[:] = b[:], a[:]


def swap_box_(a, b):
    a.v, b.v = b.v, a.v


def filled_(of, *parts):
    for at, x in parts:
        of[at] = x
    return of


def len_vec_(b):
    v = b.v
    return 0 if v is None else len(v)


def vec_all_(b):
    v = b.v
    return [] if v is None else v


def buf_all_(b):
    v = b.v
    return bytearray() if v is None else v


def bytes_vec_(b):
    v = b.v
    return b"" if v is None else bytes(v)


def part_vec_(b, off, count):
    v = b.v
    return [] if v is None else v[off:off + count]


def part_buf_(b, off, count):
    v = b.v
    return bytearray() if v is None else v[off:off + count]


def part_bytes_(b, off, count):
    v = b.v
    return b"" if v is None else bytes(v[off:off + count])


def push_vec_(b, x):
    v = b.v
    if v is None:
        v = b.v = []
    v.append(x)


def push_buf_(b, x):
    v = b.v
    if v is None:
        v = b.v = bytearray()
    v.append(x)


def extend_vec_(b, items):
    v = b.v
    if v is None:
        v = b.v = []
    v.extend(items)


def extend_buf_(b, items):
    v = b.v
    if v is None:
        v = b.v = bytearray()
    v.extend(items)


def pop_vec_(b):
    v = b.v
    return v.pop() if v else None


def pop_double_(b):
    v = b.v
    return (v.pop(),) if v else None


def cut_vec_(b, n):
    v = b.v
    if v is not None:
        del v[n:]


def clear_vec_(b):
    v = b.v
    if v is not None:
        v.clear()


def resize_buf_(b, n):
    v = b.v
    if v is None:
        if not n:
            return
        v = b.v = bytearray()
    if n < len(v):
        del v[n:]
    elif n > len(v):
        v.extend(bytes(n - len(v)))


def resize_vec_(b, n, make):
    v = b.v
    if v is None:
        if not n:
            return
        v = b.v = []
    if n < len(v):
        del v[n:]
    elif n > len(v):
        v.extend(make() for _ in range(n - len(v)))


def added_(b, x):
    v = b.v
    if v is None:
        v = b.v = []
    v.append(x)
    return v[-1]


def added_box_(b, x):
    v = b.v
    if v is None:
        v = b.v = []
    v.append(x)
    return Item_(v, len(v) - 1)


def added_buf_(b):
    v = b.v
    if v is None:
        v = b.v = bytearray()
    v.append(0)
    return Item_(v, len(v) - 1)


def only_(b, pred):
    v = b.v
    if v is not None:
        v[:] = [x for x in v if pred(x)]


def only_box_(b, pred):
    v = b.v
    if v is not None:
        v[:] = [v[i] for i in range(len(v)) if pred(Item_(v, i))]


def vec_iter_(b):
    v = b.v
    return iter(() if v is None else v)


def has_map_(b, k):
    d = b.v
    return d is not None and k in d


def get_map_(b, k):
    d = b.v
    return None if d is None else d.get(k)


def get_double_(b, k):
    d = b.v
    return (d[k],) if d is not None and k in d else None


def find_map_(b, k):
    d = b.v
    return Item_(d, k) if d is not None and k in d else None


def put_map_(b, k, val):
    d = b.v
    if d is None:
        d = b.v = {}
    d[k] = val


def remove_map_(b, k):
    d = b.v
    if d is not None and k in d:
        del d[k]
        return True
    return False


def clear_map_(b):
    d = b.v
    if d is not None:
        d.clear()


def map_items_(b):
    d = b.v
    return [] if d is None else list(d.items())


def map_iter_(b):
    d = b.v
    return iter(() if d is None else list(d.items()))


def text_of_(p):
    if p is None:
        return b""
    if isinstance(p, Item_):
        i = p.of.find(0, p.at)
        return bytes(p.of[p.at:] if i < 0 else p.of[p.at:i])
    i = p.find(0)
    return bytes(p if i < 0 else p[:i])


class Any_:
    __slots__ = ("v", "t")

    def __init__(self, v, t):
        self.v, self.t = v, t


def as_type_(x, cls):
    return x if type(x) is cls else None


def as_any_(x, t):
    return x.v if isinstance(x, Any_) and x.t == t else None


class Iter_:
    __slots__ = ("make", "args")

    def __init__(self, make, *args):
        self.make, self.args = make, args

    def __iter__(self):
        return self.make(*self.args)

    def __call__(self, put):
        for x in self:
            if put(x):
                return


c__errno = Box_(0)


def c____errno_location():
    return c__errno


def tried_(call, *args):
    try:
        return call(*args)
    except OSError as error:
        c__errno.v = error.errno
        return -1


def form_(form, args):
    args = iter(args)

    def one(m):
        if m[1] == b"%":
            return b"%"
        x = next(args)
        return (b"(null)" if x is None else text_of_(x)) if m[1] == b"s" else bytes([x]) if m[1] == b"c" else b"%x" % x if m[1] == b"x" else b"%d" % x

    return re.sub(rb"%[lzh]*([%scdux])", one, form)


def c__dprintf(fd, form, *args):
    return tried_(os.write, fd, form_(text_of_(form), args))


def c__snprintf(to, count, form, *args):
    text = form_(text_of_(form), args)
    if count:
        kept = text[:count - 1] + b"\0"
        if isinstance(to, Item_):
            to.of[to.at:to.at + len(kept)] = kept
        else:
            to[:len(kept)] = kept
    return len(text)


def c__exit(status):
    ended_(status & 0xff)


def c__abort():
    ended_(134)


def c__strlen(text):
    return len(text_of_(text))


def c__atoi(text):
    return int(text_of_(text))


def c__abs(x):
    return abs(x)


def c__strerror(error):
    return os.strerror(error).encode() + b"\0"


def c__memchr(p, byte, count):
    if p is None:
        return None
    buf, off = (p.of, p.at) if isinstance(p, Item_) else (p, 0)
    at = buf.find(byte, off, off + count)
    return Item_(buf, at) if at >= 0 else None


def c__open(path, flags, *mode):
    return tried_(os.open, text_of_(path), flags, *mode)


def c__close(fd):
    return tried_(lambda: os.close(fd) or 0)


def c__read(fd, to, count):
    got = tried_(os.read, fd, count)
    if got == -1:
        return -1
    if got:
        if isinstance(to, Item_):
            to.of[to.at:to.at + len(got)] = got
        else:
            to[:len(got)] = got
    return len(got)


def c__write(fd, of, count):
    if not count:
        return tried_(os.write, fd, b"")
    data = of.of[of.at:of.at + count] if isinstance(of, Item_) else of[:count]
    return tried_(os.write, fd, bytes(data))


class G:
    pass


def run_(main):
    def go():
        try:
            ended_(main([os.fsencode(arg) for arg in sys.argv]) & 0xff)
        except BaseException:
            sys.excepthook(*sys.exc_info())
            ended_(70)

    sys.setrecursionlimit(1 << 20)
    threading.stack_size(1 << 28)
    t = threading.Thread(target=go)
    t.start()
    t.join()
