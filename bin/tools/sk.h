#pragma once

// bin/tools/lib.h and lib/protocol for a tool of .sk, as bin/tools/lib.sk says
// they are: a slice where they have a pointer and a length, an Error where they
// return an errno, a Ref where they keep a pointer.

#include <bin/sk/rt.h>
#include <bin/tools/lib.h>
#include <bin/tools/tools.h>
#include <lib/protocol/protocol.h>

#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <sys/stat.h>
#include <time.h>

namespace sk {
    using tools::Assembly;
    using tools::blockSize;
    using tools::Body;
    using tools::device;
    using tools::Endpoint;
    using tools::error;
    using tools::memfd;
    using ::atoi;
    using ::unserved;

    inline Slice<const u8> bytesOf(tools::Name name) {
        return {reinterpret_cast<const u8*>(name.at), name.length};
    }

    // ---- files

    inline i32 clock_gettime(i32 clock, timespec* now) {
        return ::clock_gettime(clock, now);
    }

    inline i32 fcntl(i32 fd, i32 op, i32 arg) {
        return ::fcntl(fd, op, arg);
    }

    inline void complain(cstr text) {
        dprintf(STDERR_FILENO, "%s\n", text);
    }

    inline i32 lastErrno() {
        return errno;
    }

    inline u32 direntRoom(u32 length) {
        return ::direntRoom(length);
    }

    // ---- a request

    inline u32 size(const Body* b) {
        return b->size();
    }

    template <typename T>
    T take(Body* b) {
        return b->take<T>();
    }

    inline Slice<const u8> string(Body* b) {
        return bytesOf(b->string());
    }

    inline Slice<const u8> rest(const Body* b) {
        return bytesOf(Body(*b).rest());
    }

    inline Error<void> checkName(Slice<const u8> name) {
        if (const i32 e = tools::badName({reinterpret_cast<const char*>(name.items), name.count})) {
            return Fail{e};
        }
        return Ok{};
    }

    inline Error<Io> ioFrom(Body body) {
        Io io;
        if (!tools::ioOf(body, io) || io.off > INT64_MAX) {
            return Fail{EINVAL};
        }
        return io;
    }

    inline Error<void> preadAll(i32 fd, Slice<u8> to) {
        if (to.count && pread(fd, to.items, to.count, 0) != ssize_t(to.count)) {
            return Fail{EIO};
        }
        return Ok{};
    }

    inline Error<void> pwriteAll(i32 fd, Slice<const u8> from) {
        if (from.count && pwrite(fd, from.items, from.count, 0) != ssize_t(from.count)) {
            return Fail{EIO};
        }
        return Ok{};
    }

    // ---- its answer

    inline void ok(i32 fd) {
        tools::ok(fd);
    }

    template <typename T>
    void ok(i32 fd, const T* what) {
        tools::ok(fd, what, sizeof *what);
    }

    inline void okBytes(i32 fd, Slice<const u8> bytes) {
        tools::ok(fd, bytes.items, bytes.count);
    }

    inline void okOpened(i32 fd, const Opened* opened) {
        const iovec said = tools::part(opened, sizeof *opened);
        tools::reply(fd, opOk, 1, &said, 1);
    }

    inline void readCount(i32 fd, u32 count) {
        tools::readCount(fd, count);
    }

    inline auto& out = reinterpret_cast<Array<u8, sizeof tools::out>&>(tools::out);

    inline bool fits(const Assembly* a, u32 count) {
        return a->fits(count);
    }

    inline void addBytes(Assembly* a, Slice<const u8> bytes) {
        inside(a->size, bytes.count, sizeof tools::out);
        a->add(bytes.items, bytes.count);
    }

    template <typename T>
    void add(Assembly* a, T what) {
        inside(a->size, sizeof what, sizeof tools::out);
        a->add(what);
    }

    // ---- open files, and the loop

    template <typename T>
    Endpoint* openFile(i32 fd, u32 flags, Ref<T> node, u64 dev, u64 ino, bool reads, bool writes, bool made) {
        Endpoint* ep = tools::openFile(fd, flags, node.p, dev, ino, reads, writes, made);
        if (ep) {
            ep->time = node.time;
        }
        return ep;
    }

    template <typename T>
    Ref<T> nodeOf(const Endpoint* ep) {
        return {static_cast<T*>(ep->node), ep->time};
    }

    inline u64 ioOffset(const Endpoint* ep, const Io* io, bool write, u64 size) {
        return tools::ioOffset(ep, *io, write, size);
    }

    inline Error<u64> seek(Endpoint* ep, const Header* h, Body body, u64 size) {
        u64 pos;
        if (const i32 e = tools::seekTo(ep, *h, body, size, pos)) {
            return Fail{e};
        }
        return pos;
    }

    inline void listenChannel(i32 fd) {
        tools::listen(fd, tools::Role::Channel, nullptr, true, true);
    }

    inline void (*onNode)(const Header*, Body, i32);
    inline void (*onFile)(Endpoint*, const Header*, Body, i32);
    inline void (*onClose)(Endpoint*);

    inline void serve(void (*node)(const Header*, Body, i32), void (*file)(Endpoint*, const Header*, Body, i32), void (*close)(Endpoint*)) {
        onNode = node;
        onFile = file;
        onClose = close;
        tools::serve(
            [](const Header& h, Body body, int fd) {
                onNode(&h, body, fd);
                drain();
            },
            [](Endpoint* ep, const Header& h, Body body, int fd) {
                onFile(ep, &h, body, fd);
                drain();
            },
            [](Endpoint* ep) {
                onClose(ep);
                drain();
            }
        );
    }
}
