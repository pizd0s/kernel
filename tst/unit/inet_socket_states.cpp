//@ host: false
//@ compile-flags: -g -D_GNU_SOURCE
//@ stdout: "inet socket states: ok\n"

// What POSIX has the calls of a socket of the network's do that is not as
// they want it: of another family or protocol, bound twice or where another
// is, of a kind that has no such call, unconnected, listening. accept: as
// many as wait for a connection get one each, and one that is not to wait
// is EAGAIN with none left, whenever O_NONBLOCK was set; poll finds a
// socket that listens readable while there is a connection.

#include <arpa/inet.h>
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <netinet/in.h>
#include <poll.h>
#include <stdio.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <sys/wait.h>
#include <unistd.h>

namespace {
    sockaddr_in at(uint16_t port, uint32_t address = INADDR_LOOPBACK) {
        sockaddr_in a{};
        a.sin_family = AF_INET;
        a.sin_port = htons(port);
        a.sin_addr.s_addr = htonl(address);
        return a;
    }

    const sockaddr* of(const sockaddr_in& a) {
        return reinterpret_cast<const sockaddr*>(&a);
    }

    int bound(int s, const sockaddr_in& a) {
        return bind(s, of(a), sizeof a) == 0 ? 0 : errno;
    }

    int connected(int s, const sockaddr_in& a) {
        return connect(s, of(a), sizeof a) == 0 ? 0 : errno;
    }

    // The errno of a call that is to fail.
    template <typename T>
    int why(T result) {
        assert(result == T(-1));
        return errno;
    }

    int stream() {
        const int s = socket(AF_INET, SOCK_STREAM, 0);
        assert(s >= 0);
        return s;
    }

    int datagram() {
        const int s = socket(AF_INET, SOCK_DGRAM, 0);
        assert(s >= 0);
        return s;
    }

    sockaddr_in nameOf(int s) {
        sockaddr_in a{};
        socklen_t length = sizeof a;
        assert(getsockname(s, reinterpret_cast<sockaddr*>(&a), &length) == 0 && length == sizeof a);
        return a;
    }

    void on(int s, int name) {
        const int one = 1;
        assert(setsockopt(s, SOL_SOCKET, name, &one, sizeof one) == 0);
    }

    // The loopback's stack known to sockmgr.
    void up() {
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
    }

    void making() {
        assert(why(socket(AF_INET, SOCK_STREAM, IPPROTO_UDP)) == EPROTOTYPE);
        assert(why(socket(AF_INET, SOCK_DGRAM, IPPROTO_TCP)) == EPROTOTYPE);
        assert(why(socket(AF_INET, SOCK_STREAM, 200)) == EPROTONOSUPPORT);
        const int s = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
        assert(s >= 0);
        close(s);
    }

    void binding() {
        const int a = stream();
        const int b = stream();
        sockaddr_in other = at(7001);
        other.sin_family = AF_INET6;
        assert(bound(a, other) == EAFNOSUPPORT);
        assert(why(bind(a, of(other), 1)) == EINVAL);
        const sockaddr_in here = at(7001);
        assert(why(bind(a, of(here), 8)) == EINVAL);
        assert(bound(a, at(7001, 0x0a010203)) == EADDRNOTAVAIL);
        assert(bound(a, here) == 0);
        assert(bound(a, at(7002)) == EINVAL);
        assert(bound(b, here) == EADDRINUSE);
        assert(bound(b, at(7001, INADDR_ANY)) == EADDRINUSE);
        on(b, SO_REUSEADDR);
        assert(bound(b, here) == EADDRINUSE);
        assert(bound(b, at(7001, INADDR_ANY)) == 0);
        // One that is gone holds nothing.
        close(a);
        close(b);
        const int c = stream();
        assert(bound(c, here) == 0 && listen(c, 1) == 0);
        close(c);
        // A port nobody asked for is one of nobody's.
        const int d = stream();
        const int e = stream();
        assert(bound(d, at(0)) == 0 && bound(e, at(0)) == 0);
        assert(nameOf(d).sin_port != 0 && nameOf(d).sin_port != nameOf(e).sin_port);
        close(d);
        close(e);
    }

    void unconnected() {
        const int s = stream();
        const int d = datagram();
        const sockaddr_in there = at(7003);
        char b;
        assert(why(accept(s, nullptr, nullptr)) == EINVAL);
        assert(why(accept(d, nullptr, nullptr)) == EOPNOTSUPP);
        assert(why(listen(d, 1)) == EOPNOTSUPP);
        assert(why(send(s, "x", 1, MSG_NOSIGNAL)) == ENOTCONN);
        assert(why(sendto(s, "x", 1, MSG_NOSIGNAL, of(there), sizeof there)) == ENOTCONN);
        assert(why(recv(s, &b, 1, 0)) == ENOTCONN);
        assert(why(shutdown(s, SHUT_RDWR)) == ENOTCONN);
        assert(why(send(d, "x", 1, 0)) == EDESTADDRREQ);
        assert(why(write(d, "x", 1)) == EDESTADDRREQ);
        sockaddr_in other = there;
        other.sin_family = AF_INET6;
        assert(why(sendto(d, "x", 1, 0, of(other), sizeof other)) == EAFNOSUPPORT);
        assert(connected(s, other) == EAFNOSUPPORT && connected(d, other) == EAFNOSUPPORT);
        // A datagram socket has no peer after this, as before it.
        other.sin_family = AF_UNSPEC;
        assert(connected(d, other) == 0);
        // Nothing comes to one that has no address.
        assert(why(recv(d, &b, 1, MSG_DONTWAIT)) == EAGAIN);
        const timeval little{0, 50000};
        assert(setsockopt(d, SOL_SOCKET, SO_RCVTIMEO, &little, sizeof little) == 0);
        assert(why(recv(d, &b, 1, 0)) == EAGAIN);
        close(s);
        close(d);
    }

    void listening() {
        int l = stream();
        // One that is bound to nothing is at a port of all addresses.
        assert(listen(l, 4) == 0 && listen(l, 8) == 0);
        const uint16_t port = ntohs(nameOf(l).sin_port);
        assert(port != 0);
        assert(connected(l, at(port)) == EOPNOTSUPP);
        assert(bound(l, at(7004)) == EINVAL);
        int listens = 0;
        socklen_t length = sizeof listens;
        assert(getsockopt(l, SOL_SOCKET, SO_ACCEPTCONN, &listens, &length) == 0 && listens != 0);
        pollfd p{l, POLLIN, 0};
        assert(poll(&p, 1, 0) == 0);

        // As many as wait have one each.
        for (int i = 0; i < 3; ++i) {
            const pid_t child = fork();
            assert(child >= 0);
            if (child == 0) {
                _exit(accept(l, nullptr, nullptr) >= 0 ? 0 : 1);
            }
        }
        usleep(50000);
        for (int i = 0; i < 3; ++i) {
            const int s = stream();
            assert(connected(s, at(port)) == 0);
            close(s);
        }
        for (int i = 0; i < 3; ++i) {
            int status;
            assert(wait(&status) > 0 && WIFEXITED(status) && WEXITSTATUS(status) == 0);
        }

        // All there are are taken by one that does not wait, and no more.
        assert(fcntl(l, F_SETFL, fcntl(l, F_GETFL) | O_NONBLOCK) == 0);
        for (int turn = 0; turn < 20; ++turn) {
            int made[4];
            for (int& s : made) {
                s = stream();
                assert(connected(s, at(port)) == 0);
            }
            int taken = 0;
            while (taken < 4) {
                assert(poll(&p, 1, 5000) == 1 && p.revents == POLLIN);
                for (int s; (s = accept(l, nullptr, nullptr)) >= 0; ++taken) {
                    close(s);
                }
                assert(errno == EAGAIN);
            }
            assert(poll(&p, 1, 0) == 0);
            for (const int s : made) {
                close(s);
            }
        }
        close(l);
    }
}

int main() {
    alarm(60);
    up();
    making();
    binding();
    unconnected();
    listening();
    puts("inet socket states: ok");
    return 0;
}
