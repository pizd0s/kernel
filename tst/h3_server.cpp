// An HTTP/3 server of the system's QUIC sockets, quic's (bin/quic), with
// nghttp3's HTTP over them, for test_fetch's curl: it listens on the
// loopback at the port it is given, with a key and a certificate for
// localhost, ALPN h3, and serves its connections one after another, each
// until its client closes, as many as it is told; then it exits. Once it
// listens, it makes the file it is given, which its test waits for.
//
//     /hello   a text
//     /big     a megabyte, (i * 131 + 7) % 256 the byte at i
//     /echo    a POST's body back
//     /reset   no answer: its stream reset both ways, H3_INTERNAL_ERROR
//     else     404
//
// Its streams of control and of QPACK are 3, QPACK's decoder's 7 and its
// encoder's 11, the order nghttp3 first writes them in, which quic opens
// them in. What it sends quic keeps till the client acknowledges it, so
// nghttp3 is told it is acknowledged once it is sent.
//
//     h3_server <port> <key> <certificate> <connections> <ready>

#include <errno.h>
#include <fcntl.h>
#include <linux/quic.h>
#include <netinet/in.h>
#include <netinet/quic.h>
#include <nghttp3/nghttp3.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/uio.h>
#include <time.h>
#include <unistd.h>

namespace {
    // A request's stream: its path, its method and body, and the answer's
    // body, given once to nghttp3; and whether each way ended.
    struct Request {
        int64_t id;
        char path[256];
        char method[16];
        unsigned char* body;
        size_t size;
        size_t room;
        const unsigned char* answer;
        size_t answerSize;
        bool given;
        bool sentEnd;
        bool receivedEnd;
        bool reset;
        Request* next;
    };

    struct Server {
        int fd;
        nghttp3_conn* conn;
        Request* requests;
    };
} // namespace

static constexpr size_t bigSize = 1 << 20;
static constexpr uint64_t internalError = 0x102;
static constexpr int64_t controlStream = 3;
static constexpr int64_t decoderStream = 7;
static constexpr int64_t encoderStream = 11;

static unsigned char big[bigSize];
static const char hello[] = "hello over HTTP/3\n";
static const char missing[] = "no such page\n";

static nghttp3_tstamp now() {
    timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return nghttp3_tstamp(ts.tv_sec) * NGHTTP3_SECONDS + nghttp3_tstamp(ts.tv_nsec);
}

static Request* requestOf(Server& s, int64_t id) {
    for (Request* q = s.requests; q; q = q->next) {
        if (q->id == id) {
            return q;
        }
    }
    return nullptr;
}

static void forget(Server& s, Request* gone) {
    for (Request** at = &s.requests; *at; at = &(*at)->next) {
        if (*at == gone) {
            *at = gone->next;
            break;
        }
    }
    free(gone->body);
    free(gone);
}

static void option(Server& s, int name, int64_t id, uint64_t code) {
    quic_errinfo info{};
    info.stream_id = id;
    info.errcode = uint32_t(code);
    setsockopt(s.fd, SOL_QUIC, name, &info, sizeof info);
}

// A request's stream closed for nghttp3 once both ways ended.
static void closedIf(Server& s, Request* q) {
    if (q->sentEnd && q->receivedEnd) {
        nghttp3_conn_close_stream(s.conn, q->id, q->reset ? internalError : NGHTTP3_H3_NO_ERROR);
    }
}

static int beginHeaders(nghttp3_conn* conn, int64_t id, void* user, void*) {
    Server& s = *static_cast<Server*>(user);
    auto* q = static_cast<Request*>(calloc(1, sizeof(Request)));
    if (!q) {
        return NGHTTP3_ERR_CALLBACK_FAILURE;
    }
    q->id = id;
    q->next = s.requests;
    s.requests = q;
    nghttp3_conn_set_stream_user_data(conn, id, q);
    return 0;
}

static int header(nghttp3_conn*, int64_t, int32_t token, nghttp3_rcbuf*, nghttp3_rcbuf* value, uint8_t, void*, void* stream) {
    auto* q = static_cast<Request*>(stream);
    const nghttp3_vec v = nghttp3_rcbuf_get_buf(value);
    char* into = token == NGHTTP3_QPACK_TOKEN__PATH ? q->path : token == NGHTTP3_QPACK_TOKEN__METHOD ? q->method : nullptr;
    const size_t room = token == NGHTTP3_QPACK_TOKEN__PATH ? sizeof q->path : sizeof q->method;
    if (into && v.len < room) {
        memcpy(into, v.base, v.len);
        into[v.len] = 0;
    }
    return 0;
}

static int data(nghttp3_conn*, int64_t, const uint8_t* bytes, size_t size, void*, void* stream) {
    auto* q = static_cast<Request*>(stream);
    if (q->size + size > q->room) {
        const size_t room = (q->size + size) * 2;
        auto* grown = static_cast<unsigned char*>(realloc(q->body, room));
        if (!grown) {
            return NGHTTP3_ERR_CALLBACK_FAILURE;
        }
        q->body = grown;
        q->room = room;
    }
    memcpy(q->body + q->size, bytes, size);
    q->size += size;
    return 0;
}

static nghttp3_ssize readAnswer(nghttp3_conn*, int64_t, nghttp3_vec* vec, size_t, uint32_t* flags, void*, void* stream) {
    auto* q = static_cast<Request*>(stream);
    *flags = NGHTTP3_DATA_FLAG_EOF;
    if (q->given || q->answerSize == 0) {
        q->given = true;
        return 0;
    }
    q->given = true;
    vec[0].base = const_cast<uint8_t*>(q->answer);
    vec[0].len = q->answerSize;
    return 1;
}

// The request whole: its answer, or its stream reset.
static int endStream(nghttp3_conn* conn, int64_t id, void* user, void* stream) {
    Server& s = *static_cast<Server*>(user);
    auto* q = static_cast<Request*>(stream);
    if (!q) {
        return 0;
    }
    if (strcmp(q->path, "/reset") == 0) {
        option(s, QUIC_SOCKOPT_STREAM_RESET, id, internalError);
        nghttp3_conn_shutdown_stream_write(conn, id);
        q->reset = true;
        q->sentEnd = true;
        return 0;
    }
    const char* status = "200";
    if (strcmp(q->path, "/hello") == 0) {
        q->answer = reinterpret_cast<const unsigned char*>(hello);
        q->answerSize = sizeof hello - 1;
    } else if (strcmp(q->path, "/big") == 0) {
        q->answer = big;
        q->answerSize = bigSize;
    } else if (strcmp(q->path, "/echo") == 0 && strcmp(q->method, "POST") == 0) {
        q->answer = q->body;
        q->answerSize = q->size;
    } else {
        status = "404";
        q->answer = reinterpret_cast<const unsigned char*>(missing);
        q->answerSize = sizeof missing - 1;
    }
    char length[24];
    snprintf(length, sizeof length, "%zu", q->answerSize);
    const nghttp3_nv headers[] = {
        {reinterpret_cast<const uint8_t*>(":status"), reinterpret_cast<const uint8_t*>(status), 7, 3, NGHTTP3_NV_FLAG_NONE},
        {reinterpret_cast<const uint8_t*>("content-length"), reinterpret_cast<const uint8_t*>(length), 14, strlen(length),
         NGHTTP3_NV_FLAG_NONE},
    };
    nghttp3_data_reader reader{readAnswer};
    return nghttp3_conn_submit_response(conn, id, headers, 2, &reader) == 0 ? 0 : NGHTTP3_ERR_CALLBACK_FAILURE;
}

static int streamClosed(nghttp3_conn*, int64_t, uint64_t, void* user, void* stream) {
    if (stream) {
        forget(*static_cast<Server*>(user), static_cast<Request*>(stream));
    }
    return 0;
}

static int stopSending(nghttp3_conn*, int64_t id, uint64_t code, void* user, void*) {
    option(*static_cast<Server*>(user), QUIC_SOCKOPT_STREAM_STOP_SENDING, id, code);
    return 0;
}

static int resetStream(nghttp3_conn*, int64_t id, uint64_t code, void* user, void*) {
    option(*static_cast<Server*>(user), QUIC_SOCKOPT_STREAM_RESET, id, code);
    return 0;
}

// What nghttp3 has to send, each stream's with its end: false of a
// connection that failed.
static bool flushed(Server& s) {
    for (;;) {
        nghttp3_vec vec[16];
        int64_t id = -1;
        int fin = 0;
        const nghttp3_ssize count = nghttp3_conn_writev_stream(s.conn, &id, &fin, vec, 16);
        if (count < 0) {
            fprintf(stderr, "h3_server: writev_stream: %s\n", nghttp3_strerror(int(count)));
            return false;
        }
        if (id < 0) {
            return true;
        }
        size_t total = 0;
        for (nghttp3_ssize i = 0; i < count; ++i) {
            total += vec[i].len;
        }
        if (total == 0 && !fin) {
            return true;
        }
        union {
            cmsghdr c;
            unsigned char space[CMSG_SPACE(sizeof(quic_stream_info))];
        } control{};
        const quic_stream_info info{id, fin ? uint32_t(MSG_QUIC_STREAM_FIN) : 0u, 0};
        control.c.cmsg_len = CMSG_LEN(sizeof info);
        control.c.cmsg_level = SOL_QUIC;
        control.c.cmsg_type = QUIC_STREAM_INFO;
        memcpy(CMSG_DATA(&control.c), &info, sizeof info);
        msghdr m{};
        m.msg_iov = reinterpret_cast<iovec*>(vec);
        m.msg_iovlen = size_t(count);
        m.msg_control = &control;
        m.msg_controllen = CMSG_LEN(sizeof info);
        const ssize_t n = sendmsg(s.fd, &m, 0);
        if (n < 0) {
            // A stream the client stopped: its sending is done.
            nghttp3_conn_shutdown_stream_write(s.conn, id);
            continue;
        }
        nghttp3_conn_add_write_offset(s.conn, id, size_t(n));
        nghttp3_conn_add_ack_offset(s.conn, id, uint64_t(n));
        if (fin && size_t(n) == total) {
            if (Request* q = requestOf(s, id)) {
                q->sentEnd = true;
                closedIf(s, q);
            }
        }
    }
}

// An event: a request's stream the client reset or stopped.
static void event(Server& s, const unsigned char* bytes, size_t size) {
    quic_stream_update update{};
    if (size < 1 + sizeof update || bytes[0] != QUIC_EVENT_STREAM_UPDATE) {
        return;
    }
    memcpy(&update, bytes + 1, sizeof update);
    Request* q = requestOf(s, update.id);
    if (update.state == QUIC_STREAM_RECV_STATE_RESET_RECVD) {
        nghttp3_conn_shutdown_stream_read(s.conn, update.id);
        if (q) {
            q->receivedEnd = true;
        }
    } else if (update.state == QUIC_STREAM_SEND_STATE_RESET_SENT) {
        nghttp3_conn_shutdown_stream_write(s.conn, update.id);
        if (q) {
            q->sentEnd = true;
        }
    }
    if (q) {
        q->reset = true;
        closedIf(s, q);
    }
}

// A connection's requests till its client closes it.
static void serve(int fd) {
    static unsigned char bytes[65536];
    Server s{fd, nullptr, nullptr};
    quic_event_option on{QUIC_EVENT_STREAM_UPDATE, 1};
    setsockopt(fd, SOL_QUIC, QUIC_SOCKOPT_EVENT, &on, sizeof on);
    nghttp3_callbacks callbacks{};
    callbacks.stream_close = streamClosed;
    callbacks.recv_data = data;
    callbacks.begin_headers = beginHeaders;
    callbacks.recv_header = header;
    callbacks.stop_sending = stopSending;
    callbacks.end_stream = endStream;
    callbacks.reset_stream = resetStream;
    nghttp3_settings settings;
    nghttp3_settings_default(&settings);
    if (nghttp3_conn_server_new(&s.conn, &callbacks, &settings, nullptr, &s) != 0 ||
        nghttp3_conn_bind_control_stream(s.conn, controlStream) != 0 ||
        nghttp3_conn_bind_qpack_streams(s.conn, encoderStream, decoderStream) != 0) {
        fprintf(stderr, "h3_server: nghttp3's connection\n");
        exit(1);
    }
    while (flushed(s)) {
        union {
            cmsghdr c;
            unsigned char space[CMSG_SPACE(sizeof(quic_stream_info))];
        } control{};
        iovec io{bytes, sizeof bytes};
        msghdr m{};
        m.msg_iov = &io;
        m.msg_iovlen = 1;
        m.msg_control = &control;
        m.msg_controllen = sizeof control;
        const ssize_t n = recvmsg(fd, &m, 0);
        if (n < 0) {
            break; // the client closed it
        }
        if (m.msg_flags & MSG_QUIC_NOTIFICATION) {
            event(s, bytes, size_t(n));
            continue;
        }
        quic_stream_info info{-1, 0, 0};
        for (cmsghdr* c = CMSG_FIRSTHDR(&m); c; c = CMSG_NXTHDR(&m, c)) {
            if (c->cmsg_level == SOL_QUIC && c->cmsg_type == QUIC_STREAM_INFO) {
                memcpy(&info, CMSG_DATA(c), sizeof info);
            }
        }
        const bool fin = (info.stream_flags & MSG_QUIC_STREAM_FIN) != 0;
        if (nghttp3_conn_read_stream2(s.conn, info.stream_id, bytes, size_t(n), fin, now()) < 0) {
            fprintf(stderr, "h3_server: read_stream on %lld\n", (long long)info.stream_id);
            break;
        }
        if (fin) {
            if (Request* q = requestOf(s, info.stream_id)) {
                q->receivedEnd = true;
                closedIf(s, q);
            }
        }
    }
    nghttp3_conn_del(s.conn);
    while (s.requests) {
        forget(s, s.requests);
    }
}

int main(int argc, char** argv) {
    if (argc != 6) {
        fprintf(stderr, "usage: h3_server <port> <key> <certificate> <connections> <ready>\n");
        return 2;
    }
    for (size_t i = 0; i < bigSize; ++i) {
        big[i] = (unsigned char)((i * 131 + 7) % 256);
    }
    const int l = socket(AF_INET, SOCK_DGRAM, IPPROTO_QUIC);
    sockaddr_in a{};
    a.sin_family = AF_INET;
    a.sin_port = htons(uint16_t(atoi(argv[1])));
    a.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    if (l < 0 || bind(l, reinterpret_cast<sockaddr*>(&a), sizeof a) != 0 || listen(l, 4) != 0) {
        perror("h3_server: listen");
        return 1;
    }
    close(open(argv[5], O_WRONLY | O_CREAT | O_TRUNC, 0644));
    for (int i = 0, connections = atoi(argv[4]); i < connections; ++i) {
        const int c = accept(l, nullptr, nullptr);
        if (c < 0) {
            perror("h3_server: accept");
            return 1;
        }
        if (quic_server_handshake(c, argv[2], argv[3], "h3") == 0) {
            serve(c);
        }
        close(c);
    }
    close(l);
    return 0;
}
