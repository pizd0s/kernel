//@ compile-flags: -g -D_GNU_SOURCE
//@ stdout: "buffered writes: ok\n"

// A fully buffered stream's fwrite of more than its buffer is a write or
// a few, not one a buffer: of a stream that wrote nothing yet, one write
// of the whole buffers; then the buffer's bytes, the whole buffers of the
// rest in one write and the last of them at the flush, or all at once, as
// libcs do it: glibc fills its buffer first, musl writes everything in
// one writev, ours the whole buffers. FreeBSD's wrote one buffer a write.
// The writes are records of a socket of SOCK_SEQPACKET, one a write.

#include <assert.h>
#include <errno.h>
#include <stdio.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

namespace {
    char data[40000];

    // The writes of the stream since the last call: as many as there are
    // records, their bytes all of them.
    size_t writes(int fd, size_t* bytes) {
        static char record[65536];
        size_t n = 0;
        *bytes = 0;
        for (;;) {
            const ssize_t got = recv(fd, record, sizeof record, MSG_DONTWAIT);
            if (got < 0) {
                assert(errno == EAGAIN || errno == EWOULDBLOCK);
                return n;
            }
            ++n;
            *bytes += size_t(got);
        }
    }
}

int main() {
    int pair[2];
    assert(socketpair(AF_UNIX, SOCK_SEQPACKET, 0, pair) == 0);
    FILE* f = fdopen(pair[0], "w");
    static char buffer[4096];
    assert(f && setvbuf(f, buffer, _IOFBF, sizeof buffer) == 0);
    memset(data, 'x', sizeof data);
    size_t bytes;

    // 8 whole buffers of a stream that wrote nothing yet: one write.
    assert(fwrite(data, 1, 32768, f) == 32768);
    assert(writes(pair[1], &bytes) == 1 && bytes == 32768);

    // More, 9 whole buffers and a part: a few writes, all of it.
    assert(fwrite(data, 1, sizeof data, f) == sizeof data && fflush(f) == 0);
    assert(writes(pair[1], &bytes) <= 3 && bytes == sizeof data);

    // Behind 100 bytes in the buffer.
    assert(fwrite(data, 1, 100, f) == 100 && fwrite(data, 1, 32768, f) == 32768 && fflush(f) == 0);
    assert(writes(pair[1], &bytes) <= 3 && bytes == 32868);

    assert(fclose(f) == 0);
    puts("buffered writes: ok");
}
