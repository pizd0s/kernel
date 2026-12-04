// QUIC's sockets in the system, quic's (bin/quic), on the loopback: a
// server, a child, and its client, the parent. The server listens twice,
// with a key of EC's and one of RSA's, and takes six connections in turn,
// each with quic_server_handshake, echoing what comes of each stream on
// it, and what comes of a client's stream one way on a new one of its own,
// until its client closes; what it finds it writes to /run/quic_server.log,
// which the parent prints after it. The client's handshake verifies the
// server's certificate by the authorities of SSL_CERT_FILE: a text sent on
// a stream and its echo, two streams at once, a megabyte of bytes sent and
// read back as they come, a stream one way, a message's control as sendmsg
// and recvmsg have it, with no room for it too; then a name the
// certificate has not, authorities that are not its own, the system's,
// /etc/ssl/certs/ca-certificates.crt of SSL_CERT_FILE unset, which signed
// none of the test's, protocols the server has none of, a server's key of
// RSA's, its handshake not blocking, writable once it is done, then a
// stream the server resets and one it stops, which events of the
// client's say, keys of PSK, and a trust store there is none of; and the
// control of a socket of the stack's and of a pair, which they refuse.
// The server resets a stream of "reset" that comes, 7 its code, and
// stops one of "stop", 9, and echoes the rest.
//
//     quic_sockets <dir of ca.pem, other.pem, server.pem, server.key, rsa.pem, rsa.key>

#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <netinet/in.h>
#include <netinet/quic.h>
#include <poll.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/wait.h>
#include <unistd.h>

namespace {
    const char* dir;

    const char* file(const char* name) {
        static char paths[4][256];
        static int next;
        char* path = paths[next++ % 4];
        snprintf(path, sizeof paths[0], "%s/%s", dir, name);
        return path;
    }

    sockaddr_in loopback(uint16_t port) {
        sockaddr_in a{};
        a.sin_family = AF_INET;
        a.sin_port = htons(port);
        inet_pton(AF_INET, "127.0.0.1", &a.sin_addr);
        return a;
    }

    void check(const char* what, long r) {
        if (r < 0) {
            printf("%s: %s\n", what, strerror(errno));
            exit(1);
        }
    }

    const char* said(int r) {
        return r == 0 ? "ok" : strerror(-r);
    }

    // A call's result and its errno, once it has returned.
    void shown(const char* what, long r) {
        if (r < 0) {
            printf("%s: %ld %s\n", what, r, strerror(errno));
        } else {
            printf("%s: %ld\n", what, r);
        }
    }

    // A listener of the loopback's, its port into port.
    int listener(uint16_t& port) {
        const int s = socket(AF_INET, SOCK_DGRAM, IPPROTO_QUIC);
        check("socket", s);
        sockaddr_in a = loopback(0);
        check("bind", bind(s, reinterpret_cast<sockaddr*>(&a), sizeof a));
        check("setsockopt ALPN", setsockopt(s, SOL_QUIC, QUIC_SOCKOPT_ALPN, "sample", 6));
        check("listen", listen(s, 8));
        socklen_t length = sizeof a;
        check("getsockname", getsockname(s, reinterpret_cast<sockaddr*>(&a), &length));
        port = ntohs(a.sin_port);
        return s;
    }

    // ---- the server --------------------------------------------------------

    void echo(int c, FILE* log, int turn) {
        static char buffer[65536];
        for (;;) {
            int64_t sid = 0;
            uint32_t flags = 0;
            const ssize_t n = quic_recvmsg(c, buffer, sizeof buffer, &sid, &flags);
            if (n < 0) {
                fprintf(log, "server %d: recv: %s\n", turn, strerror(errno));
                return;
            }
            const uint32_t fin = flags & MSG_QUIC_STREAM_FIN;
            // A stream whose client asks it to be reset or stopped.
            const bool reset = n == 5 && memcmp(buffer, "reset", 5) == 0;
            if (reset || (n == 4 && memcmp(buffer, "stop", 4) == 0)) {
                const quic_errinfo info{sid, reset ? 7u : 9u, 0};
                setsockopt(c, SOL_QUIC, reset ? QUIC_SOCKOPT_STREAM_RESET : QUIC_SOCKOPT_STREAM_STOP_SENDING, &info, sizeof info);
                continue;
            }
            ssize_t m;
            if (sid & QUIC_STREAM_TYPE_UNI_MASK) {
                m = quic_sendmsg(c, buffer, size_t(n), -1, MSG_QUIC_STREAM_NEW | MSG_QUIC_STREAM_UNI | fin);
            } else {
                m = quic_sendmsg(c, buffer, size_t(n), sid, fin);
            }
            if (m != n) {
                fprintf(log, "server %d: send on %lld: %zd, %s\n", turn, (long long)sid, m, strerror(errno));
                return;
            }
        }
    }

    void serve(int ec, int rsa) {
        FILE* log = fopen("/run/quic_server.log", "w");
        if (!log) {
            _exit(1);
        }
        const struct {
            int listener;
            const char* key;
            const char* certificate;
        } turns[] = {{ec, "server.key", "server.pem"},
                     {ec, "server.key", "server.pem"},
                     {ec, "server.key", "server.pem"},
                     {ec, "server.key", "server.pem"},
                     {ec, "server.key", "server.pem"},
                     {rsa, "rsa.key", "rsa.pem"}};
        for (int i = 0; i < 6; ++i) {
            sockaddr_in peer{};
            socklen_t length = sizeof peer;
            const int c = accept(turns[i].listener, reinterpret_cast<sockaddr*>(&peer), &length);
            if (c < 0) {
                fprintf(log, "server %d: accept: %s\n", i, strerror(errno));
                continue;
            }
            char address[INET_ADDRSTRLEN];
            inet_ntop(AF_INET, &peer.sin_addr, address, sizeof address);
            const int r = quic_server_handshake(c, file(turns[i].key), file(turns[i].certificate), nullptr);
            char alpn[64] = "";
            socklen_t alpnLength = sizeof alpn - 1;
            if (r == 0) {
                getsockopt(c, SOL_QUIC, QUIC_SOCKOPT_ALPN, alpn, &alpnLength);
                alpn[alpnLength] = 0;
            }
            fprintf(log, "server %d: from %s, handshake %s%s%s\n", i, address, said(r), r == 0 ? ", ALPN " : "", alpn);
            if (r == 0) {
                echo(c, log, i);
            }
            close(c);
        }
        fclose(log);
    }

    // ---- the client --------------------------------------------------------

    int connected(uint16_t port) {
        const int c = socket(AF_INET, SOCK_DGRAM, IPPROTO_QUIC);
        check("socket", c);
        const sockaddr_in a = loopback(port);
        check("connect", connect(c, reinterpret_cast<const sockaddr*>(&a), sizeof a));
        return c;
    }

    // What a receive gave: the stream, the bytes and the end.
    void received(int c) {
        char buffer[256];
        int64_t sid = 0;
        uint32_t flags = 0;
        const ssize_t n = quic_recvmsg(c, buffer, sizeof buffer - 1, &sid, &flags);
        check("quic_recvmsg", n);
        buffer[n] = 0;
        printf("recv on %lld: \"%s\"%s\n", (long long)sid, buffer, (flags & MSG_QUIC_STREAM_FIN) ? " fin" : "");
    }

    // An event: what it says of a stream.
    void evented(int c) {
        unsigned char buffer[64];
        int64_t sid = -1;
        uint32_t flags = 0;
        const ssize_t n = quic_recvmsg(c, buffer, sizeof buffer, &sid, &flags);
        quic_stream_update update{};
        if (n != 1 + ssize_t(sizeof update) || !(flags & MSG_QUIC_NOTIFICATION) || buffer[0] != QUIC_EVENT_STREAM_UPDATE) {
            printf("no event: %zd, flags %#x\n", n, flags);
            return;
        }
        memcpy(&update, buffer + 1, sizeof update);
        printf("event of stream %lld: state %u, error %u\n", (long long)update.id, update.state, update.errcode);
    }

    void sent(int c, const char* text, int64_t sid, uint32_t flags) {
        const ssize_t n = quic_sendmsg(c, text, strlen(text), sid, flags);
        check("quic_sendmsg", n);
    }

    // A megabyte sent on a new stream and read back as it comes, the two
    // at once.
    void megabyte(int c) {
        constexpr size_t total = 1 << 20;
        static unsigned char out[total];
        static unsigned char back[total];
        for (size_t i = 0; i < total; ++i) {
            out[i] = uint8_t(i * 7 + (i >> 11));
        }
        size_t sentBytes = 0;
        size_t got = 0;
        int64_t sid = -1;
        bool fin = false;
        while (!fin) {
            pollfd p{c, short(POLLIN | (sentBytes < total ? POLLOUT : 0)), 0};
            check("poll", poll(&p, 1, 20000));
            if (p.revents == 0) {
                printf("megabyte: poll timed out, %zu sent, %zu back\n", sentBytes, got);
                exit(1);
            }
            if ((p.revents & POLLOUT) && sentBytes < total) {
                const size_t chunk = total - sentBytes < 50000 ? total - sentBytes : 50000;
                const uint32_t flags = MSG_DONTWAIT | (sid == -1 ? MSG_QUIC_STREAM_NEW : 0) | (sentBytes + chunk == total ? MSG_QUIC_STREAM_FIN : 0);
                const ssize_t n = quic_sendmsg(c, out + sentBytes, chunk, sid, flags);
                if (n < 0 && errno != EAGAIN) {
                    check("megabyte send", n);
                }
                if (n > 0) {
                    if (sid == -1) {
                        sid = 12;
                    }
                    sentBytes += size_t(n);
                }
            }
            if (p.revents & POLLIN) {
                int64_t from = 0;
                uint32_t flags = MSG_DONTWAIT;
                const ssize_t n = quic_recvmsg(c, back + got, total - got, &from, &flags);
                if (n < 0 && errno != EAGAIN) {
                    check("megabyte recv", n);
                }
                if (n >= 0) {
                    got += size_t(n);
                    fin = (flags & MSG_QUIC_STREAM_FIN) != 0;
                    if (from != sid) {
                        printf("megabyte: bytes of stream %lld\n", (long long)from);
                    }
                }
            }
        }
        printf("megabyte on %lld: %zu sent, %zu back, %s\n", (long long)sid, sentBytes, got,
               got == total && memcmp(out, back, total) == 0 ? "the same" : "different");
    }

    // A message's control as sendmsg and recvmsg have it: QUIC_STREAM_INFO,
    // and a receive with no room for it.
    void control(int c) {
        char text[] = "raw";
        iovec io{text, 3};
        union {
            cmsghdr header;
            unsigned char space[CMSG_SPACE(sizeof(quic_stream_info))];
        } room{};
        msghdr m{};
        m.msg_iov = &io;
        m.msg_iovlen = 1;
        m.msg_control = &room;
        m.msg_controllen = CMSG_LEN(sizeof(quic_stream_info));
        room.header.cmsg_len = CMSG_LEN(sizeof(quic_stream_info));
        room.header.cmsg_level = SOL_QUIC;
        room.header.cmsg_type = QUIC_STREAM_INFO;
        const quic_stream_info info{16, MSG_QUIC_STREAM_NEW | MSG_QUIC_STREAM_FIN, 0};
        memcpy(CMSG_DATA(&room.header), &info, sizeof info);
        shown("sendmsg", sendmsg(c, &m, 0));
        char buffer[16] = "";
        io = {buffer, sizeof buffer};
        m = {};
        m.msg_iov = &io;
        m.msg_iovlen = 1;
        const ssize_t n = recvmsg(c, &m, 0);
        check("recvmsg", n);
        printf("recvmsg with no room for the control: \"%.*s\", MSG_CTRUNC %d, fin %d\n", int(n), buffer, (m.msg_flags & MSG_CTRUNC) != 0,
               (m.msg_flags & MSG_QUIC_STREAM_FIN) != 0);
        room.header = {};
        room.header.cmsg_type = QUIC_STREAM_INFO;
        room.header.cmsg_level = SOL_QUIC;
        memcpy(CMSG_DATA(&room.header), &info, sizeof info);
        m.msg_control = &room;
        m.msg_controllen = CMSG_LEN(sizeof(quic_stream_info)) + 1;
        m.msg_flags = 0;
        shown("sendmsg of a header that says no size", sendmsg(c, &m, 0));
        room.header.cmsg_len = CMSG_LEN(sizeof(quic_stream_info));
        room.header.cmsg_type = QUIC_HANDSHAKE_INFO;
        m.msg_controllen = CMSG_LEN(sizeof(quic_stream_info));
        shown("sendmsg of QUIC_HANDSHAKE_INFO", sendmsg(c, &m, 0));
    }

    // The control of a socket that takes none: of the stack's UDP and of a
    // pair.
    void refused() {
        const int u = socket(AF_INET, SOCK_DGRAM, 0);
        check("socket of UDP", u);
        sockaddr_in a = loopback(9);
        char text[] = "x";
        iovec io{text, 1};
        union {
            cmsghdr header;
            unsigned char space[CMSG_SPACE(sizeof(int))];
        } room{};
        room.header.cmsg_len = CMSG_LEN(sizeof(int));
        room.header.cmsg_level = IPPROTO_IP;
        room.header.cmsg_type = 1;
        msghdr m{};
        m.msg_name = &a;
        m.msg_namelen = sizeof a;
        m.msg_iov = &io;
        m.msg_iovlen = 1;
        m.msg_control = &room;
        m.msg_controllen = sizeof room;
        shown("UDP's sendmsg with control", sendmsg(u, &m, 0));
        close(u);
        int pair[2];
        check("socketpair", socketpair(AF_UNIX, SOCK_DGRAM, 0, pair));
        m.msg_name = nullptr;
        m.msg_namelen = 0;
        shown("a pair's sendmsg with control", sendmsg(pair[0], &m, 0));
        close(pair[0]);
        close(pair[1]);
    }

    void client(uint16_t ec, uint16_t rsa) {
        // A connection whose handshake is done, and its streams.
        int c = connected(ec);
        int r = quic_client_handshake(c, nullptr, "localhost", "sample");
        char alpn[64] = "";
        socklen_t alpnLength = sizeof alpn - 1;
        getsockopt(c, SOL_QUIC, QUIC_SOCKOPT_ALPN, alpn, &alpnLength);
        alpn[alpnLength] = 0;
        printf("handshake: %s, ALPN %s\n", said(r), alpn);
        if (r != 0) {
            exit(1);
        }
        printf("again: %s\n", said(quic_client_handshake(c, nullptr, "localhost", "sample")));
        sent(c, "hello", -1, MSG_QUIC_STREAM_NEW | MSG_QUIC_STREAM_FIN);
        received(c);
        sent(c, "one", 4, MSG_QUIC_STREAM_NEW);
        sent(c, "two", 8, MSG_QUIC_STREAM_NEW);
        received(c);
        received(c);
        sent(c, "", 4, MSG_QUIC_STREAM_FIN);
        sent(c, "", 8, MSG_QUIC_STREAM_FIN);
        received(c);
        received(c);
        shown("send on a stream ended", quic_sendmsg(c, "late", 4, 4, 0));
        shown("send of nothing", quic_sendmsg(c, "", 0, 8, 0));
        shown("send on a stream not the next", quic_sendmsg(c, "far", 3, 40, MSG_QUIC_STREAM_NEW));
        megabyte(c);
        sent(c, "uni", -1, MSG_QUIC_STREAM_NEW | MSG_QUIC_STREAM_UNI | MSG_QUIC_STREAM_FIN);
        received(c);
        control(c);
        uint32_t flags = MSG_DONTWAIT;
        shown("recv with nothing come", quic_recvmsg(c, alpn, sizeof alpn, nullptr, &flags));
        close(c);

        // Handshakes that fail.
        c = connected(ec);
        printf("a name the certificate has not: %s\n", said(quic_client_handshake(c, nullptr, "otherhost", "sample")));
        close(c);
        c = connected(ec);
        const char* own = getenv("SSL_CERT_FILE");
        char kept[256];
        snprintf(kept, sizeof kept, "%s", own ? own : "");
        setenv("SSL_CERT_FILE", file("other.pem"), 1);
        printf("authorities not its own: %s\n", said(quic_client_handshake(c, nullptr, "localhost", "sample")));
        close(c);
        c = connected(ec);
        unsetenv("SSL_CERT_FILE");
        printf("the system's authorities: %s\n", said(quic_client_handshake(c, nullptr, "localhost", "sample")));
        setenv("SSL_CERT_FILE", kept, 1);
        close(c);
        c = connected(ec);
        printf("protocols the server has none of: %s\n", said(quic_client_handshake(c, nullptr, "localhost", "nope")));
        close(c);

        // A server's key of RSA's, the handshake not blocking.
        c = connected(rsa);
        const int mode = fcntl(c, F_GETFL);
        fcntl(c, F_SETFL, mode | O_NONBLOCK);
        r = quic_client_handshake(c, nullptr, "localhost", "sample");
        printf("RSA's, not blocking: %s\n", said(r));
        pollfd done{c, POLLOUT, 0};
        printf("poll: %d%s\n", poll(&done, 1, 30000), (done.revents & POLLOUT) ? " POLLOUT" : "");
        int error = -1;
        socklen_t errorLength = sizeof error;
        getsockopt(c, SOL_SOCKET, SO_ERROR, &error, &errorLength);
        printf("SO_ERROR: %d\n", error);
        fcntl(c, F_SETFL, mode);
        if (error == 0) {
            sent(c, "rsa", -1, MSG_QUIC_STREAM_NEW | MSG_QUIC_STREAM_FIN);
            received(c);
            // A stream the server resets, and one it stops: their events.
            const quic_event_option on{QUIC_EVENT_STREAM_UPDATE, 1};
            check("QUIC_SOCKOPT_EVENT", setsockopt(c, SOL_QUIC, QUIC_SOCKOPT_EVENT, &on, sizeof on));
            sent(c, "reset", -1, MSG_QUIC_STREAM_NEW);
            evented(c);
            sent(c, "stop", -1, MSG_QUIC_STREAM_NEW);
            evented(c);
            shown("send on a stream its server stopped", quic_sendmsg(c, "late", 4, 8, 0));
        }
        close(c);

        // What is refused before a connection.
        c = socket(AF_INET, SOCK_DGRAM, IPPROTO_QUIC);
        printf("keys of PSK: %s\n", said(quic_client_handshake(c, "keys", "localhost", "sample")));
        printf("a handshake not connected: %s\n", said(quic_client_handshake(c, nullptr, "localhost", "sample")));
        setenv("SSL_CERT_FILE", file("none.pem"), 1);
        printf("no trust store: %s\n", said(quic_client_handshake(c, nullptr, "localhost", "sample")));
        close(c);
        shown("socket of AF_INET6", socket(AF_INET6, SOCK_DGRAM, IPPROTO_QUIC));
        refused();
    }
}

int main(int argc, char** argv) {
    if (argc != 2) {
        fprintf(stderr, "usage: quic_sockets <dir>\n");
        return 2;
    }
    dir = argv[1];
    alarm(120);
    uint16_t ec = 0;
    uint16_t rsa = 0;
    const int a = listener(ec);
    const int b = listener(rsa);
    fflush(stdout);
    const pid_t child = fork();
    check("fork", child);
    if (child == 0) {
        serve(a, b);
        _exit(0);
    }
    close(a);
    close(b);
    client(ec, rsa);
    fflush(stdout);
    int status = 0;
    waitpid(child, &status, 0);
    printf("server: exit %d\n", WIFEXITED(status) ? WEXITSTATUS(status) : -1);
    if (FILE* log = fopen("/run/quic_server.log", "r")) {
        char line[256];
        while (fgets(line, sizeof line, log)) {
            fputs(line, stdout);
        }
        fclose(log);
    }
    return 0;
}
