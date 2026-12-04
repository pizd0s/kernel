//@ compile-flags: -g -D_GNU_SOURCE
//@ stdout: "file sending: ok\n"

// sendfile, Linux's: a regular file's bytes written to another file, from
// an offset given, which moves, and the file's position does not, or from
// its position, which moves; more than the kernel's 64 KB at once, all to
// a file; 0 at the end and of a count of 0. Into a socket of a pair, and
// into a TCP connection on the loopback, which a child reads; into a pipe
// that does not wait, what it has room for, then EAGAIN. A descriptor not
// open for it is EBADF; an out of O_APPEND, a negative offset, a pipe or a
// directory to send of are EINVAL, nothing sent.

#include <arpa/inet.h>
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <netinet/in.h>
#include <stdio.h>
#include <string.h>
#include <sys/sendfile.h>
#include <sys/socket.h>
#include <sys/wait.h>
#include <unistd.h>

namespace {
    char data[300000];
    char back[sizeof data];

    // The loopback's stack known to sockmgr: the system's starts with it,
    // sockmgr opening its stack a moment later.
    void up() {
#ifdef __wasm__
        for (int i = 0; i < 100; ++i) {
            char text[1024] = {};
            FILE* ctl = fopen("/dev/sockmgr/ctl", "r");
            if (ctl) {
                fread(text, 1, sizeof text - 1, ctl);
                fclose(ctl);
            }
            if (strstr(text, "\nstack lo ")) {
                return;
            }
            usleep(50000);
        }
        assert(!"the loopback's stack");
#endif
    }

    // n bytes of fd, to its end or n.
    size_t readAll(int fd, char* into, size_t n) {
        size_t got = 0;
        while (got < n) {
            const ssize_t r = read(fd, into + got, n - got);
            assert(r >= 0);
            if (r == 0) {
                break;
            }
            got += size_t(r);
        }
        return got;
    }

    // All of in through a TCP connection on the loopback, sendfile's,
    // which a child reads to its end and compares.
    void overTcp(int in) {
        up();
        const int listener = socket(AF_INET, SOCK_STREAM, 0);
        sockaddr_in at{};
        at.sin_family = AF_INET;
        at.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
        socklen_t length = sizeof at;
        assert(listener >= 0 && bind(listener, reinterpret_cast<sockaddr*>(&at), sizeof at) == 0);
        assert(listen(listener, 1) == 0 && getsockname(listener, reinterpret_cast<sockaddr*>(&at), &length) == 0);
        const pid_t child = fork();
        assert(child >= 0);
        if (child == 0) {
            const int c = socket(AF_INET, SOCK_STREAM, 0);
            if (c < 0 || connect(c, reinterpret_cast<sockaddr*>(&at), sizeof at) != 0) {
                _exit(1);
            }
            _exit(readAll(c, back, sizeof back) == sizeof data && memcmp(back, data, sizeof data) == 0 ? 0 : 2);
        }
        const int conn = accept(listener, nullptr, nullptr);
        assert(conn >= 0);
        off_t from = 0;
        while (from < off_t(sizeof data)) {
            assert(sendfile(conn, in, &from, sizeof data - size_t(from)) > 0);
        }
        assert(from == off_t(sizeof data) && close(conn) == 0 && close(listener) == 0);
        int status;
        assert(waitpid(child, &status, 0) == child && WIFEXITED(status) && WEXITSTATUS(status) == 0);
    }
}

int main() {
    for (size_t i = 0; i < sizeof data; ++i) {
        data[i] = char('a' + i % 23);
    }
    const int in = open("in", O_RDWR | O_CREAT | O_TRUNC, 0644);
    const int out = open("out", O_RDWR | O_CREAT | O_TRUNC, 0644);
    assert(in >= 0 && out >= 0 && write(in, data, sizeof data) == ssize_t(sizeof data));

    // From an offset given, which moves; in's position does not.
    assert(lseek(in, 7, SEEK_SET) == 7);
    off_t at = 100;
    assert(sendfile(out, in, &at, 1000) == 1000 && at == 1100);
    assert(lseek(in, 0, SEEK_CUR) == 7 && lseek(out, 0, SEEK_CUR) == 1000);
    assert(pread(out, back, 1000, 0) == 1000 && memcmp(back, data + 100, 1000) == 0);

    // From in's position, which moves: all the rest at once.
    const size_t rest = sizeof data - 7;
    assert(sendfile(out, in, nullptr, sizeof data) == ssize_t(rest));
    assert(lseek(in, 0, SEEK_CUR) == off_t(sizeof data) && lseek(out, 0, SEEK_CUR) == off_t(1000 + rest));
    assert(pread(out, back, rest, 1000) == ssize_t(rest) && memcmp(back, data + 7, rest) == 0);

    // At the end, and of a count of 0: 0, the offset where it was.
    assert(sendfile(out, in, nullptr, 10) == 0);
    at = 5;
    assert(sendfile(out, in, &at, 0) == 0 && at == 5);

    // Into a socket of a pair.
    int pair[2];
    assert(socketpair(AF_UNIX, SOCK_STREAM, 0, pair) == 0);
    at = 0;
    assert(sendfile(pair[0], in, &at, 5000) == 5000 && at == 5000);
    assert(readAll(pair[1], back, 5000) == 5000 && memcmp(back, data, 5000) == 0);

    // Into a pipe that does not wait: what it has room for, then EAGAIN.
    int pipes[2];
    assert(pipe(pipes) == 0 && fcntl(pipes[1], F_SETFL, O_NONBLOCK) == 0);
    at = 0;
    const ssize_t room = sendfile(pipes[1], in, &at, sizeof data);
    assert(room > 0 && room < ssize_t(sizeof data) && at == room);
    errno = 0;
    assert(sendfile(pipes[1], in, &at, sizeof data) == -1 && errno == EAGAIN && at == room);
    assert(close(pipes[1]) == 0 && readAll(pipes[0], back, sizeof back) == size_t(room));
    assert(memcmp(back, data, size_t(room)) == 0 && close(pipes[0]) == 0);

    overTcp(in);

    // Descriptors not open for it.
    const int writeOnly = open("in", O_WRONLY);
    const int readOnly = open("out", O_RDONLY);
    assert(writeOnly >= 0 && readOnly >= 0);
    errno = 0;
    assert(sendfile(-1, in, nullptr, 1) == -1 && errno == EBADF);
    errno = 0;
    assert(sendfile(out, -1, nullptr, 1) == -1 && errno == EBADF);
    errno = 0;
    assert(sendfile(out, writeOnly, nullptr, 1) == -1 && errno == EBADF);
    errno = 0;
    assert(sendfile(readOnly, in, nullptr, 1) == -1 && errno == EBADF);

    // What it does not do: nothing sent.
    const int appends = open("out", O_WRONLY | O_APPEND);
    assert(appends >= 0 && pipe(pipes) == 0 && write(pipes[1], "abc", 3) == 3);
    const int directory = open(".", O_RDONLY);
    assert(directory >= 0);
    at = 0;
    errno = 0;
    assert(sendfile(appends, in, &at, 1) == -1 && errno == EINVAL && at == 0);
    at = -1;
    errno = 0;
    assert(sendfile(out, in, &at, 1) == -1 && errno == EINVAL && at == -1);
    errno = 0;
    assert(sendfile(out, pipes[0], nullptr, 3) == -1 && errno == EINVAL);
    errno = 0;
    assert(sendfile(out, directory, nullptr, 1) == -1 && errno == EINVAL);
    assert(lseek(out, 0, SEEK_END) == off_t(1000 + rest));

    puts("file sending: ok");
}
