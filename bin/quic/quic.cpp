// quic: QUIC's sockets of the system, IPPROTO_QUIC's as Linux has them
// (linux/quic.h), the protocol whole, its handshake too: a program has no
// TLS of its own, and the keys of its connections are quic's. Over the
// network's UDP, sockmgr's and the cards' stacks' (bin/inet), as any
// program's: quic holds no stack and no card. ngtcp2 is QUIC's
// (lib/ngtcp2), picotls the handshake's, Mbed TLS the cryptography's and
// the certificates' (tls.h).
//
// Its file, which it registers at /dev/init/ctl:
//
//     quic/socket   an open is a socket of QUIC's (socket(2) opens it)
//
// A socket is a client's or a server's. A client connects to its server,
// a UDP socket of its own connected there, and its handshake comes when
// the program asks it, quic_client_handshake: the server's name, the
// protocols, ALPN's, and the authorities of a file the program opened,
// which the server's certificates are verified by. A server binds and
// listens, a UDP socket bound there; a datagram of no connection that is
// a client's Initial is a connection, which accept gives, and its
// handshake comes when the program asks it, quic_server_handshake: the
// key and the certificates of files the program opened, and the
// protocols, or those QUIC_SOCKOPT_ALPN set. A listener's connections
// share its UDP socket, a datagram theirs by its connection's id, and
// outlive it. quic reads no file but those the programs give it.
//
// A stream's bytes are sent and received with QUIC_STREAM_INFO, a
// message's control (protocol.h's SEND and RECV): its id, and of a send
// MSG_QUIC_STREAM_NEW, _FIN, _UNI and _DONTWAIT, of a receive _FIN. A
// send of no stream's id goes to the stream last opened, or opens the
// next; a receive gives the bytes of one stream in the order they came,
// as Linux's. A handshake of a socket that does not block is
// EINPROGRESS, as a connect's: the socket is writable once it is done,
// and SO_ERROR says how it failed. QUIC_SOCKOPT_STREAM_RESET and
// _STOP_SENDING end a stream's one way, and of the events
// QUIC_SOCKOPT_EVENT asks for a receive gives, MSG_QUIC_NOTIFICATION's,
// a stream's its peer reset or stopped (QUIC_EVENT_STREAM_UPDATE) and
// the peer's close (QUIC_EVENT_CONNECTION_CLOSE); the others never come.
// Closing a socket closes its connection. Datagrams, tickets, early data,
// keys of PSK and migration are none of quic's: their calls and options
// are refused.
//
//     quic [-r fd]

#include <bin/quic/tls.h>
#include <lib/protocol/calls.h>
#include <lib/protocol/service.h>

#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <linux/quic.h>
#include <netinet/in.h>
#include <ngtcp2/ngtcp2.h>
#include <ngtcp2/ngtcp2_crypto.h>
#include <ngtcp2/ngtcp2_crypto_picotls.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/epoll.h>
#include <sys/random.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/uio.h>
#include <time.h>
#include <unistd.h>

namespace {
    // A connection's bytes its program sent that its peer has not
    // acknowledged, at most: a send waits for the rest.
    constexpr size_t sendRoom = size_t(1) << 20;
    // What a peer may send before the program reads, of a stream and of
    // the connection, and its streams at once.
    constexpr uint64_t streamWindow = 256 * 1024;
    constexpr uint64_t connectionWindow = 1024 * 1024;
    constexpr uint64_t streamsMax = 100;
    // The datagrams kept of a connection before its handshake: its
    // client's Initial packets again.
    constexpr size_t earlyMax = 8;
    // A file of a handshake's, at most.
    constexpr size_t fileMax = size_t(4) << 20;
    // The length of the connection ids of ours.
    constexpr size_t cidLength = 16;
    // How long a handshake and an idle connection last.
    constexpr ngtcp2_duration handshakeTimeout = 10 * NGTCP2_SECONDS;
    constexpr ngtcp2_duration idleTimeout = 30 * NGTCP2_SECONDS;
    // TLS's alert of no protocol both take, a refusal.
    constexpr uint8_t noProtocol = 120;

    constexpr uint32_t streamFlags =
        MSG_QUIC_STREAM_NEW | MSG_QUIC_STREAM_FIN | MSG_QUIC_STREAM_UNI | MSG_QUIC_STREAM_DONTWAIT | MSG_QUIC_STREAM_SNDBLOCK;
    // A send's flags it takes, Linux's QUIC_MSG_FLAGS but its datagrams':
    // MSG_BATCH and MSG_MORE besides, which it does nothing of.
    constexpr uint32_t sendFlags = streamFlags | 0x40000 | 0x8000 | MSG_DONTWAIT | MSG_NOSIGNAL | MSG_WAITALL;

    // What an endpoint of the loop is of: each such object begins with it.
    enum class Kind : uint8_t {
        Device,
        Socket,
        Udp,
        Waiting,
    };

    enum class State : uint8_t {
        Fresh,       // as socket(2) made it, bound or not
        Connected,   // a client's, its handshake to come
        Listening,   // a server's
        Accepted,    // a listener's connection, its handshake to come
        Handshaking, // its handshake asked
        Established, // its handshake done
        Closed,      // its connection ended: why, in error
    };

    struct Socket;

    // A connection id of a server's, and its connection.
    struct Route {
        Route* next;
        ngtcp2_cid cid;
        Socket* to;
    };

    // A UDP socket of ours: a client's, connected to its server, all of
    // whose datagrams are its socket's; or a listener's, shared with its
    // connections, a datagram theirs by its connection's id, and the
    // listener's, a new connection, of none.
    struct Udp {
        Kind kind;
        int fd;
        Endpoint* end;
        sockaddr_in local;
        Socket* owner;    // a client's
        Socket* listener; // a server's, until it closes
        int users;        // the sockets that send by it
        Route* routes;
    };

    // Bytes of a stream's: received, in the order they came, the stream's
    // and whether they are its last; or sent, until their peer
    // acknowledges them.
    struct Piece {
        Piece* next;
        int64_t stream;
        size_t size;
        size_t at; // read so far
        bool fin;
        bool event; // an event's, its type's byte and what it says
        unsigned char data[];
    };

    // A stream's sending: the bytes its program sent not yet acknowledged,
    // from base on; how far ngtcp2 took them; their end, and whether the
    // end is the stream's.
    struct Stream {
        Stream* next;
        int64_t id;
        Piece* head;
        Piece* tail;
        uint64_t base;
        uint64_t written;
        uint64_t end;
        bool fin;
        bool finWritten;
        uint64_t blocked; // the flush that found it blocked
    };

    struct Datagram {
        Datagram* next;
        size_t size;
        unsigned char data[];
    };

    enum Call {
        Handshake,
        Read,
        Write,
        Accept,
        Calls,
    };

    // A call of a socket's: where it is answered, kept when it waits, and
    // what it asked.
    struct Waiting {
        Kind kind;
        Endpoint* at; // kept
        int fd;
        Socket* of;
        Call call;
        uint32_t op;    // opRecv or opRead, opSend or opWrite
        uint32_t flags; // a RECV's, a SEND's, an ACCEPT's
        uint32_t room;  // a RECV's control's
        int memfd;
        size_t n;
        size_t done; // what a send took so far
        int64_t stream;
        uint32_t streamFlags;
    };

    struct Socket {
        Kind kind;
        Socket* next;
        Endpoint* end; // its open file's, none before accept and after its close
        State state;
        bool made;
        bool server; // a listener's connection
        int type;
        sockaddr_in local;
        sockaddr_in peer;
        bool bound;
        bool connected;
        Protocols protocols;
        char alpn[256];
        uint64_t closeCode; // what its close says, QUIC_SOCKOPT_CONNECTION_CLOSE's
        uint64_t peerCode;  // what its peer's said
        // A listener's: its connections not yet accepted, oldest first.
        int backlog;
        Socket* queue;
        Socket* queued; // the next of a connection's listener's queue
        size_t queueCount;
        // A connection's.
        Udp* udp;
        ngtcp2_conn* conn;
        ngtcp2_crypto_conn_ref ref;
        ngtcp2_crypto_picotls_ctx cptls;
        ptls_raw_extension_t extensions[2];
        Tls* tls;
        ngtcp2_cid odcid; // a server's: its client's first destination,
        ngtcp2_cid scid;  // its client's own,
        uint32_t version; // and its version
        Datagram* early;
        size_t earlyCount;
        Stream* streams;
        Piece* received;
        Piece* receivedTail;
        size_t unacked;
        int64_t active;   // the stream last opened, -1 of none
        int64_t nextBidi; // the ids of the streams of ours to open next
        int64_t nextUni;
        Waiting* waits[Calls];
        int error;
        bool refused;    // its client's protocols, none of which its server chose
        uint32_t events; // of QUIC_SOCKOPT_EVENT, each type's bit
        uint32_t told;
    };

    struct DeviceTag {
        Kind kind;
    };

    int epoll = -1;
    DeviceTag deviceTag{Kind::Device};
    Socket* sockets;
    uint8_t resetSecret[32];
    uint64_t flushes;
    unsigned char packet[65536];

    template <typename T>
    T* allocated(size_t size = sizeof(T)) {
        auto* p = static_cast<T*>(calloc(1, size));
        if (!p) {
            fatal("quic: out of memory");
        }
        return p;
    }

    ngtcp2_tstamp now() {
        timespec ts;
        clock_gettime(CLOCK_MONOTONIC, &ts);
        return uint64_t(ts.tv_sec) * NGTCP2_SECONDS + uint64_t(ts.tv_nsec);
    }

    void randomBytes(void* out, size_t n) {
        for (size_t got = 0; got < n;) {
            const ssize_t k = getrandom(static_cast<unsigned char*>(out) + got, n - got, 0);
            if (k < 0) {
                if (errno == EINTR) {
                    continue;
                }
                fatal("quic: getrandom: errno %d", errno);
            }
            got += size_t(k);
        }
    }

    template <typename T>
    bool take(const unsigned char*& at, const unsigned char* end, T& out) {
        if (size_t(end - at) < sizeof out) {
            return false;
        }
        memcpy(&out, at, sizeof out);
        at += sizeof out;
        return true;
    }

    // An address of a call's: its length, then it, an AF_INET's.
    bool addressOf(const unsigned char*& at, const unsigned char* end, sockaddr_in& out, int& error) {
        uint32_t n;
        if (!take(at, end, n) || size_t(end - at) < n) {
            error = EINVAL;
            return false;
        }
        sa_family_t family = 0;
        if (n >= sizeof family) {
            memcpy(&family, at, sizeof family);
        }
        if (family != AF_INET || n < sizeof out) {
            error = n >= sizeof family && family != AF_INET ? EAFNOSUPPORT : EINVAL;
            return false;
        }
        memcpy(&out, at, sizeof out);
        at += n;
        return true;
    }

    // ---- UDP ---------------------------------------------------------------

    // A UDP socket, of a client's connected to peer, from local when it
    // is bound, or of a listener's bound to local: null, and the errno.
    Udp* udpOpened(const sockaddr_in* local, const sockaddr_in* peer, int& error) {
        const int fd = socket(AF_INET, SOCK_DGRAM | SOCK_NONBLOCK | SOCK_CLOEXEC, 0);
        if (fd < 0) {
            error = errno;
            return nullptr;
        }
        if ((local && bind(fd, reinterpret_cast<const sockaddr*>(local), sizeof *local) != 0) ||
            (peer && connect(fd, reinterpret_cast<const sockaddr*>(peer), sizeof *peer) != 0)) {
            error = errno;
            close(fd);
            return nullptr;
        }
        Udp* u = allocated<Udp>();
        u->kind = Kind::Udp;
        u->fd = fd;
        u->users = 1;
        socklen_t length = sizeof u->local;
        getsockname(fd, reinterpret_cast<sockaddr*>(&u->local), &length);
        // A connection's datagrams come in a burst: room for them.
        const int room = 1 << 20;
        setsockopt(fd, SOL_SOCKET, SO_RCVBUF, &room, sizeof room);
        u->end = watch(epoll, {fd, false, false, false, u, false, false, true});
        return u;
    }

    void routeAdd(Udp& u, const ngtcp2_cid& cid, Socket* to) {
        Route* r = allocated<Route>();
        r->cid = cid;
        r->to = to;
        r->next = u.routes;
        u.routes = r;
    }

    // Forgets the route of cid to a socket, or all of its, of none.
    void routeRemove(Udp& u, const ngtcp2_cid* cid, const Socket* to) {
        for (Route** at = &u.routes; *at;) {
            Route* r = *at;
            if (r->to == to && (!cid || ngtcp2_cid_eq(&r->cid, cid))) {
                *at = r->next;
                free(r);
            } else {
                at = &r->next;
            }
        }
    }

    Socket* routed(const Udp& u, const uint8_t* cid, size_t length) {
        for (const Route* r = u.routes; r; r = r->next) {
            if (r->cid.datalen == length && memcmp(r->cid.data, cid, length) == 0) {
                return r->to;
            }
        }
        return nullptr;
    }

    void udpRelease(Udp* u) {
        if (u && --u->users == 0) {
            unwatch(epoll, u->end);
            while (Route* r = u->routes) {
                u->routes = r->next;
                free(r);
            }
            free(u);
        }
    }

    // ---- calls that wait ---------------------------------------------------

    // A call of a socket's as it comes, answered where its request is.
    Waiting callOf(Socket& s, Call call, const Request& r) {
        Waiting w{};
        w.kind = Kind::Waiting;
        w.fd = r.reply();
        w.of = &s;
        w.call = call;
        w.op = r.h.op;
        w.memfd = r.h.op == opSend || r.h.op == opRecv || r.h.op == opRead || r.h.op == opWrite ? r.memfd() : -1;
        w.n = r.h.arg;
        w.stream = -1;
        return w;
    }

    // Keeps a call that waits: where it is answered becomes the loop's,
    // and its memfd stays open.
    void kept(Socket& s, const Waiting& w, Request& r) {
        Waiting* k = allocated<Waiting>();
        *k = w;
        if (k->memfd >= 0) {
            r.fds[0] = -1;
        }
        k->at = keep(epoll, r, k);
        k->fd = k->at->fd;
        s.waits[w.call] = k;
    }

    void release(Waiting* w) {
        if (!w) {
            return;
        }
        w->of->waits[w->call] = nullptr;
        if (w->memfd >= 0) {
            close(w->memfd);
        }
        if (w->at) {
            unkeep(epoll, w->at);
        }
        free(w);
    }

    void answered(Waiting* w, int error, const void* data = nullptr, size_t size = 0) {
        if (error) {
            fail(w->fd, error);
        } else {
            answer(w->fd, opOk, 0, data, size);
        }
        release(w);
    }

    // ---- streams -----------------------------------------------------------

    // A stream a send may go to, one of ours opened or a peer's of both
    // ways, made at its end of the list, which is the order a flush
    // writes them in.
    Stream* streamOf(Socket& s, int64_t id, bool make) {
        Stream** at = &s.streams;
        for (; *at; at = &(*at)->next) {
            if ((*at)->id == id) {
                return *at;
            }
        }
        if (!make) {
            return nullptr;
        }
        Stream* st = allocated<Stream>();
        st->id = id;
        *at = st;
        return st;
    }

    void streamFree(Socket& s, Stream* st) {
        for (Stream** at = &s.streams; *at; at = &(*at)->next) {
            if (*at == st) {
                *at = st->next;
                break;
            }
        }
        while (Piece* p = st->head) {
            st->head = p->next;
            s.unacked -= p->size;
            free(p);
        }
        free(st);
    }

    // A stream's bytes acknowledged up to offset: its pieces wholly below
    // it go.
    void acknowledged(Socket& s, Stream& st, uint64_t offset) {
        while (st.head && st.base + st.head->size <= offset) {
            Piece* p = st.head;
            st.head = p->next;
            if (!st.head) {
                st.tail = nullptr;
            }
            st.base += p->size;
            s.unacked -= p->size;
            free(p);
        }
    }

    // A stream's bytes ngtcp2 has not taken, as vectors into out of max:
    // their count.
    size_t unwritten(const Stream& st, ngtcp2_vec* out, size_t max) {
        size_t count = 0;
        uint64_t at = st.base;
        for (const Piece* p = st.head; p && count < max; p = p->next) {
            const uint64_t end = at + p->size;
            if (end > st.written) {
                const size_t skip = st.written > at ? size_t(st.written - at) : 0;
                out[count++] = {const_cast<uint8_t*>(p->data) + skip, p->size - skip};
            }
            at = end;
        }
        return count;
    }

    bool sending(const Stream& st) {
        return st.written < st.end || (st.fin && !st.finWritten);
    }

    // ---- the connection ----------------------------------------------------

    void flush(Socket& s);
    void ended(Socket& s, int liberr);

    Socket& socketOf(void* userData) {
        return *static_cast<Socket*>(userData);
    }

    ngtcp2_conn* connOf(ngtcp2_crypto_conn_ref* ref) {
        return static_cast<Socket*>(ref->user_data)->conn;
    }

    void randomCallback(uint8_t* out, size_t n, const ngtcp2_rand_ctx*) {
        randomBytes(out, n);
    }

    // A connection id of ours, a server's routed to its connection.
    int newConnectionId(ngtcp2_conn*, ngtcp2_cid* cid, ngtcp2_stateless_reset_token* token, size_t length, void* userData) {
        Socket& s = socketOf(userData);
        cid->datalen = length;
        randomBytes(cid->data, length);
        if (ngtcp2_crypto_generate_stateless_reset_token(token->data, resetSecret, sizeof resetSecret, cid) != 0) {
            return NGTCP2_ERR_CALLBACK_FAILURE;
        }
        if (s.server) {
            routeAdd(*s.udp, *cid, &s);
        }
        return 0;
    }

    int connectionIdRemoved(ngtcp2_conn*, const ngtcp2_cid* cid, void* userData) {
        Socket& s = socketOf(userData);
        if (s.server) {
            routeRemove(*s.udp, cid, &s);
        }
        return 0;
    }

    // What a receive is to give after what came before it.
    void queued(Socket& s, Piece* p) {
        if (s.receivedTail) {
            s.receivedTail->next = p;
        } else {
            s.received = p;
        }
        s.receivedTail = p;
    }

    // An event of a type the program asked for, received among the
    // streams' bytes in the order it came: its type's byte, then what it
    // says, which a receive gives whole, MSG_QUIC_NOTIFICATION's.
    void notify(Socket& s, uint8_t type, const void* what, size_t size) {
        if (!(s.events & (1u << type))) {
            return;
        }
        Piece* p = allocated<Piece>(sizeof(Piece) + 1 + size);
        p->stream = -1;
        p->event = true;
        p->size = 1 + size;
        p->data[0] = type;
        memcpy(p->data + 1, what, size);
        queued(s, p);
    }

    int streamData(ngtcp2_conn*, uint32_t flags, int64_t id, uint64_t, const uint8_t* data, size_t size, void* userData, void*) {
        Socket& s = socketOf(userData);
        Piece* p = allocated<Piece>(sizeof(Piece) + size);
        p->stream = id;
        p->size = size;
        p->fin = (flags & NGTCP2_STREAM_DATA_FLAG_FIN) != 0;
        memcpy(p->data, data, size);
        queued(s, p);
        return 0;
    }

    // A stream its peer reset: no more comes of it, and an event says so.
    int streamReset(ngtcp2_conn*, int64_t id, uint64_t finalSize, uint64_t code, void* userData, void*) {
        quic_stream_update update{};
        update.id = id;
        update.state = QUIC_STREAM_RECV_STATE_RESET_RECVD;
        update.errcode = uint32_t(code);
        update.finalsz = finalSize;
        notify(socketOf(userData), QUIC_EVENT_STREAM_UPDATE, &update, sizeof update);
        return 0;
    }

    // A stream its peer stopped: ngtcp2 resets it, what it had to send
    // goes, as a send to it after does, and an event says so.
    int streamStopped(ngtcp2_conn*, int64_t id, uint64_t code, void* userData, void*) {
        Socket& s = socketOf(userData);
        if (Stream* st = streamOf(s, id, false)) {
            streamFree(s, st);
        }
        quic_stream_update update{};
        update.id = id;
        update.state = QUIC_STREAM_SEND_STATE_RESET_SENT;
        update.errcode = uint32_t(code);
        notify(s, QUIC_EVENT_STREAM_UPDATE, &update, sizeof update);
        return 0;
    }

    int streamAcknowledged(ngtcp2_conn*, int64_t id, uint64_t offset, uint64_t size, void* userData, void*) {
        Socket& s = socketOf(userData);
        if (Stream* st = streamOf(s, id, false)) {
            acknowledged(s, *st, offset + size);
        }
        return 0;
    }

    // A stream of the peer's opened: one of both ways the program may send
    // on.
    int streamOpened(ngtcp2_conn*, int64_t id, void* userData) {
        if ((id & QUIC_STREAM_TYPE_UNI_MASK) == 0) {
            streamOf(socketOf(userData), id, true);
        }
        return 0;
    }

    int streamClosed(ngtcp2_conn*, uint32_t, int64_t id, uint64_t, void* userData, void*) {
        Socket& s = socketOf(userData);
        if (Stream* st = streamOf(s, id, false)) {
            streamFree(s, st);
        }
        return 0;
    }

    int handshakeDone(ngtcp2_conn*, void* userData) {
        Socket& s = socketOf(userData);
        const char* chosen = ptls_get_negotiated_protocol(s.cptls.ptls);
        // A client of protocols whose server chose none: QUIC's handshake
        // fails of it (RFC 9001's 8.1).
        if (!chosen && !s.server && s.protocols.count > 0) {
            s.refused = true;
            return NGTCP2_ERR_CALLBACK_FAILURE;
        }
        snprintf(s.alpn, sizeof s.alpn, "%s", chosen ? chosen : "");
        s.state = State::Established;
        if (Waiting* w = s.waits[Handshake]) {
            answered(w, 0, s.alpn, strlen(s.alpn));
        }
        return 0;
    }

    const ngtcp2_callbacks* callbacksOf(bool server) {
        static ngtcp2_callbacks kinds[2];
        ngtcp2_callbacks& c = kinds[server];
        if (!c.recv_crypto_data) {
            if (server) {
                c.recv_client_initial = ngtcp2_crypto_recv_client_initial_cb;
            } else {
                c.client_initial = ngtcp2_crypto_client_initial_cb;
                c.recv_retry = ngtcp2_crypto_recv_retry_cb;
            }
            c.recv_crypto_data = ngtcp2_crypto_recv_crypto_data_cb;
            c.handshake_completed = handshakeDone;
            c.encrypt = ngtcp2_crypto_encrypt_cb;
            c.decrypt = ngtcp2_crypto_decrypt_cb;
            c.hp_mask = ngtcp2_crypto_hp_mask_cb;
            c.recv_stream_data = streamData;
            c.acked_stream_data_offset = streamAcknowledged;
            c.stream_open = streamOpened;
            c.stream_close = streamClosed;
            c.stream_reset = streamReset;
            c.recv_stop_sending = streamStopped;
            c.rand = randomCallback;
            c.remove_connection_id = connectionIdRemoved;
            c.update_key = ngtcp2_crypto_update_key_cb;
            c.delete_crypto_aead_ctx = ngtcp2_crypto_delete_crypto_aead_ctx_cb;
            c.delete_crypto_cipher_ctx = ngtcp2_crypto_delete_crypto_cipher_ctx_cb;
            c.version_negotiation = ngtcp2_crypto_version_negotiation_cb;
            c.get_new_connection_id2 = newConnectionId;
            c.get_path_challenge_data2 = ngtcp2_crypto_get_path_challenge_data2_cb;
        }
        return &c;
    }

    void settingsOf(ngtcp2_settings& settings, ngtcp2_transport_params& params) {
        ngtcp2_settings_default(&settings);
        settings.initial_ts = now();
        settings.handshake_timeout = handshakeTimeout;
        ngtcp2_transport_params_default(&params);
        params.initial_max_streams_bidi = streamsMax;
        params.initial_max_streams_uni = streamsMax;
        params.initial_max_stream_data_bidi_local = streamWindow;
        params.initial_max_stream_data_bidi_remote = streamWindow;
        params.initial_max_stream_data_uni = streamWindow;
        params.initial_max_data = connectionWindow;
        params.max_idle_timeout = idleTimeout;
    }

    ngtcp2_path pathOf(Socket& s, sockaddr_in& remote) {
        return {{reinterpret_cast<sockaddr*>(&s.udp->local), sizeof s.udp->local},
                {reinterpret_cast<sockaddr*>(&remote), sizeof remote},
                nullptr};
    }

    // A connection's TLS, picotls's, of the socket's context: false of no
    // memory.
    bool sessionOf(Socket& s, const char* name) {
        ngtcp2_crypto_picotls_ctx_init(&s.cptls);
        s.cptls.ptls = s.server ? ptls_server_new(contextOf(s.tls)) : ptls_client_new(contextOf(s.tls));
        if (!s.cptls.ptls) {
            return false;
        }
        s.ref = {connOf, &s};
        *ptls_get_data_ptr(s.cptls.ptls) = &s.ref;
        s.extensions[0].type = s.extensions[1].type = UINT16_MAX;
        s.cptls.handshake_properties.additional_extensions = s.extensions;
        const int r = s.server ? ngtcp2_crypto_picotls_configure_server_session(&s.cptls)
                               : ngtcp2_crypto_picotls_configure_client_session(&s.cptls, s.conn);
        if (r != 0) {
            return false;
        }
        if (!s.server) {
            s.cptls.handshake_properties.client.negotiated_protocols.list = s.protocols.list;
            s.cptls.handshake_properties.client.negotiated_protocols.count = s.protocols.count;
            if (*name && ptls_set_server_name(s.cptls.ptls, name, strlen(name)) != 0) {
                return false;
            }
        }
        ngtcp2_conn_set_tls_native_handle(s.conn, &s.cptls);
        return true;
    }

    // Lets go of a connection's state: what it received stays for its
    // program to read.
    void connectionFree(Socket& s) {
        if (s.cptls.ptls) {
            ngtcp2_crypto_picotls_deconfigure_session(&s.cptls);
            ptls_free(s.cptls.ptls);
            s.cptls.ptls = nullptr;
        }
        if (s.conn) {
            ngtcp2_conn_del(s.conn);
            s.conn = nullptr;
        }
        tlsFree(s.tls);
        s.tls = nullptr;
        while (s.streams) {
            streamFree(s, s.streams);
        }
        while (Datagram* d = s.early) {
            s.early = d->next;
            free(d);
        }
        s.earlyCount = 0;
        if (s.server && s.udp) {
            routeRemove(*s.udp, nullptr, &s);
        }
    }

    void sent(Socket& s, const ngtcp2_path& path, const unsigned char* data, size_t size) {
        // A datagram that finds no room goes nowhere, as one lost on the
        // way: QUIC sends it again.
        if (s.server) {
            sendto(s.udp->fd, data, size, MSG_DONTWAIT, path.remote.addr, path.remote.addrlen);
        } else {
            send(s.udp->fd, data, size, MSG_DONTWAIT);
        }
    }

    // Tells a connection's peer it closes, why ccerr says, unless it is
    // closing already.
    void closeWith(Socket& s, const ngtcp2_ccerr& ccerr) {
        if (!s.conn || ngtcp2_conn_in_closing_period2(s.conn) || ngtcp2_conn_in_draining_period2(s.conn)) {
            return;
        }
        ngtcp2_path_storage ps;
        ngtcp2_path_storage_zero(&ps);
        ngtcp2_pkt_info pi;
        const ngtcp2_ssize n = ngtcp2_conn_write_connection_close(s.conn, &ps.path, &pi, packet, sizeof packet, &ccerr, now());
        if (n > 0) {
            sent(s, ps.path, packet, size_t(n));
        }
    }

    // Ends a connection that closes, its program's call, its error the
    // errno its calls are answered: the peer told, by code, an
    // application's.
    void closed(Socket& s, int error) {
        if (s.conn && s.state != State::Closed) {
            ngtcp2_ccerr ccerr;
            ngtcp2_ccerr_default(&ccerr);
            ngtcp2_ccerr_set_application_error(&ccerr, s.closeCode, nullptr, 0);
            closeWith(s, ccerr);
        }
        s.state = State::Closed;
        s.error = error;
        if (Waiting* w = s.waits[Handshake]) {
            answered(w, error ? error : ECONNRESET);
        }
        connectionFree(s);
    }

    // A connection that ended of ngtcp2's error: its peer told, where it
    // is to be, and its calls answered. A peer's close of an established
    // connection is no error: what came stays to read, and then ENOTCONN.
    void ended(Socket& s, int liberr) {
        if (s.state == State::Closed) {
            return;
        }
        const bool shaking = s.state != State::Established;
        int error = EPROTO;
        if (liberr == NGTCP2_ERR_DRAINING) {
            const ngtcp2_ccerr* theirs = ngtcp2_conn_get_ccerr2(s.conn);
            s.peerCode = theirs->error_code;
            error = shaking ? ECONNREFUSED : 0;
            quic_connection_close close{};
            close.errcode = uint32_t(theirs->error_code);
            close.frame = uint32_t(theirs->frame_type);
            if (theirs->reasonlen > 0) {
                memcpy(close.phrase, theirs->reason, theirs->reasonlen < sizeof close.phrase - 1 ? theirs->reasonlen : sizeof close.phrase - 1);
            }
            notify(s, QUIC_EVENT_CONNECTION_CLOSE, &close, sizeof close);
        } else if (liberr == NGTCP2_ERR_IDLE_CLOSE || liberr == NGTCP2_ERR_HANDSHAKE_TIMEOUT) {
            error = ETIMEDOUT;
        } else if (liberr == NGTCP2_ERR_DROP_CONN) {
            error = ECONNRESET;
        } else {
            ngtcp2_ccerr ccerr;
            ngtcp2_ccerr_default(&ccerr);
            const uint8_t alert = ngtcp2_conn_get_tls_alert2(s.conn);
            if (liberr == NGTCP2_ERR_CRYPTO) {
                ngtcp2_ccerr_set_tls_alert(&ccerr, alert, nullptr, 0);
            } else {
                ngtcp2_ccerr_set_liberr(&ccerr, liberr, nullptr, 0);
            }
            closeWith(s, ccerr);
            error = s.tls && rejected(s.tls)                                       ? EKEYREJECTED
                    : s.refused || (liberr == NGTCP2_ERR_CRYPTO && alert == noProtocol) ? ECONNREFUSED
                                                                                        : EPROTO;
        }
        s.state = State::Closed;
        s.error = error;
        if (Waiting* w = s.waits[Handshake]) {
            answered(w, error ? error : ECONNRESET);
        }
        connectionFree(s);
    }

    // The stream to flush next: one with bytes or an end to send, not
    // found blocked by this flush, after the one before, or the first.
    Stream* nextSending(Socket& s, const Stream* after) {
        Stream* first = nullptr;
        bool past = after == nullptr;
        for (Stream* st = s.streams; st; st = st->next) {
            if (st == after) {
                past = true;
                continue;
            }
            if (!sending(*st) || st->blocked == flushes) {
                continue;
            }
            if (past) {
                return st;
            }
            if (!first) {
                first = st;
            }
        }
        return first;
    }

    bool listed(const Socket& s, const Stream* st) {
        for (const Stream* o = s.streams; o; o = o->next) {
            if (o == st) {
                return true;
            }
        }
        return false;
    }

    void advanced(Stream* st, ngtcp2_ssize taken, bool fin) {
        if (!st || taken < 0) {
            return;
        }
        st->written += uint64_t(taken);
        if (fin && st->written == st->end) {
            st->finWritten = true;
        }
    }

    // Writes what a connection has to send: its streams' bytes and its
    // frames of control, in as many packets as ngtcp2 makes now.
    void flush(Socket& s) {
        if (!s.conn || s.state == State::Closed) {
            return;
        }
        ++flushes;
        ngtcp2_path_storage ps;
        ngtcp2_path_storage_zero(&ps);
        ngtcp2_pkt_info pi;
        const ngtcp2_tstamp ts = now();
        const size_t room = ngtcp2_conn_get_path_max_tx_udp_payload_size2(s.conn);
        Stream* st = nullptr;
        for (;;) {
            st = s.state == State::Established ? nextSending(s, st) : nullptr;
            ngtcp2_vec vectors[16];
            const size_t count = st ? unwritten(*st, vectors, 16) : 0;
            uint64_t length = 0;
            for (size_t i = 0; i < count; ++i) {
                length += vectors[i].len;
            }
            const bool fin = st && st->fin && st->written + length == st->end;
            const uint32_t flags = NGTCP2_WRITE_STREAM_FLAG_MORE | (fin ? NGTCP2_WRITE_STREAM_FLAG_FIN : 0);
            ngtcp2_ssize taken = -1;
            const ngtcp2_ssize n =
                ngtcp2_conn_writev_stream(s.conn, &ps.path, &pi, packet, room, &taken, flags, st ? st->id : -1, vectors, count, ts);
            // A stream that closed as ngtcp2 wrote is gone.
            if (st && !listed(s, st)) {
                st = nullptr;
            }
            if (n < 0) {
                if (n == NGTCP2_ERR_WRITE_MORE) {
                    advanced(st, taken, fin);
                    continue;
                }
                if (st && n == NGTCP2_ERR_STREAM_DATA_BLOCKED) {
                    st->blocked = flushes;
                    continue;
                }
                // A stream its peer stopped, or one gone: what it had to
                // send goes, and a send to it finds none.
                if (st && (n == NGTCP2_ERR_STREAM_SHUT_WR || n == NGTCP2_ERR_STREAM_NOT_FOUND)) {
                    streamFree(s, st);
                    st = nullptr;
                    continue;
                }
                return ended(s, int(n));
            }
            advanced(st, taken, fin);
            if (n == 0) {
                break;
            }
            sent(s, ps.path, packet, size_t(n));
        }
        ngtcp2_conn_update_pkt_tx_time(s.conn, ts);
    }

    // A datagram of a connection's.
    void input(Socket& s, const unsigned char* data, size_t size, sockaddr_in& from) {
        if (!s.conn) {
            // A listener's connection keeps them for its handshake.
            if (s.state == State::Accepted && s.earlyCount < earlyMax) {
                Datagram* d = allocated<Datagram>(sizeof(Datagram) + size);
                d->size = size;
                memcpy(d->data, data, size);
                Datagram** at = &s.early;
                while (*at) {
                    at = &(*at)->next;
                }
                *at = d;
                ++s.earlyCount;
            }
            return;
        }
        if (s.state == State::Closed) {
            return;
        }
        const ngtcp2_path path = pathOf(s, from);
        const ngtcp2_pkt_info pi{};
        const int r = ngtcp2_conn_read_pkt(s.conn, &path, &pi, data, size, now());
        if (r != 0) {
            return ended(s, r);
        }
        flush(s);
    }

    // A new connection of a listener's, of a client's Initial: kept until
    // accepted, with its datagram, unless the queue is full.
    void arrived(Socket& l, const ngtcp2_pkt_hd& hd, const unsigned char* data, size_t size, sockaddr_in& from) {
        if (l.queueCount >= size_t(l.backlog)) {
            return;
        }
        Socket* c = allocated<Socket>();
        c->kind = Kind::Socket;
        c->made = true;
        c->server = true;
        c->type = l.type;
        c->state = State::Accepted;
        c->local = l.local;
        c->peer = from;
        c->bound = c->connected = true;
        protocolsOf(l.protocols.text, strlen(l.protocols.text), c->protocols);
        c->active = -1;
        c->udp = l.udp;
        ++c->udp->users;
        c->odcid = hd.dcid;
        c->scid = hd.scid;
        c->version = hd.version;
        routeAdd(*c->udp, hd.dcid, c);
        c->next = sockets;
        sockets = c;
        Socket** at = &l.queue;
        while (*at) {
            at = &(*at)->queued;
        }
        *at = c;
        ++l.queueCount;
        input(*c, data, size, from);
    }

    void datagram(Udp& u, const unsigned char* data, size_t size, sockaddr_in& from) {
        if (u.owner) {
            return input(*u.owner, data, size, from);
        }
        ngtcp2_version_cid vc;
        if (ngtcp2_pkt_decode_version_cid(&vc, data, size, cidLength) != 0) {
            return;
        }
        if (Socket* s = routed(u, vc.dcid, vc.dcidlen)) {
            return input(*s, data, size, from);
        }
        ngtcp2_pkt_hd hd;
        if (u.listener && ngtcp2_accept(&hd, data, size) == 0) {
            arrived(*u.listener, hd, data, size, from);
        }
    }

    void udpReady(Endpoint& e) {
        Udp& u = *static_cast<Udp*>(e.of);
        for (int i = 0; i < 64; ++i) {
            sockaddr_in from{};
            socklen_t length = sizeof from;
            const ssize_t n = recvfrom(u.fd, packet, sizeof packet, MSG_DONTWAIT, reinterpret_cast<sockaddr*>(&from), &length);
            if (n < 0) {
                break;
            }
            // A client's are its server's, whatever the stack says of a
            // connected socket's.
            if (u.owner) {
                from = u.owner->peer;
            }
            datagram(u, packet, size_t(n), from);
        }
    }

    // ---- the handshake -----------------------------------------------------

    // A file of a handshake's, the program's: its bytes, of malloc's, into
    // out: their count, or -1 and the errno.
    ssize_t fileOf(int fd, unsigned char*& out, int& error) {
        struct stat st;
        if (fstat(fd, &st) != 0 || !S_ISREG(st.st_mode)) {
            error = EINVAL;
            return -1;
        }
        if (size_t(st.st_size) > fileMax) {
            error = EFBIG;
            return -1;
        }
        out = static_cast<unsigned char*>(malloc(size_t(st.st_size) + 1));
        if (!out) {
            error = ENOMEM;
            return -1;
        }
        size_t got = 0;
        while (got < size_t(st.st_size)) {
            const ssize_t n = pread(fd, out + got, size_t(st.st_size) - got, off_t(got));
            if (n <= 0) {
                break;
            }
            got += size_t(n);
        }
        return ssize_t(got);
    }

    // A client's handshake: its connection, its client hello sent.
    int clientShakes(Socket& s, int authorities, const char* name) {
        if (s.state != State::Connected) {
            return s.state == State::Fresh ? ENOTCONN : s.state == State::Handshaking ? EALREADY : EINVAL;
        }
        unsigned char* bytes = nullptr;
        int error = 0;
        const ssize_t size = fileOf(authorities, bytes, error);
        if (size < 0) {
            return error;
        }
        s.tls = clientTls(bytes, size_t(size), error);
        free(bytes);
        if (!s.tls) {
            return error;
        }
        ngtcp2_cid dcid;
        ngtcp2_cid scid;
        dcid.datalen = NGTCP2_MAX_CIDLEN;
        randomBytes(dcid.data, dcid.datalen);
        scid.datalen = cidLength;
        randomBytes(scid.data, scid.datalen);
        ngtcp2_settings settings;
        ngtcp2_transport_params params;
        settingsOf(settings, params);
        const ngtcp2_path path = pathOf(s, s.peer);
        s.nextBidi = 0;
        s.nextUni = QUIC_STREAM_TYPE_UNI_MASK;
        if (ngtcp2_conn_client_new(&s.conn, &dcid, &scid, &path, NGTCP2_PROTO_VER_V1, callbacksOf(false), &settings, &params, nullptr,
                                   &s) != 0 ||
            !sessionOf(s, name)) {
            connectionFree(s);
            return ENOMEM;
        }
        s.state = State::Handshaking;
        flush(s);
        return 0;
    }

    // A server's handshake: its connection, and the datagrams its client
    // sent so far.
    int serverShakes(Socket& s, int key, int certificates) {
        if (s.state != State::Accepted) {
            return EINVAL;
        }
        unsigned char* keyBytes = nullptr;
        unsigned char* certificateBytes = nullptr;
        int error = 0;
        const ssize_t keySize = fileOf(key, keyBytes, error);
        const ssize_t certificatesSize = keySize < 0 ? -1 : fileOf(certificates, certificateBytes, error);
        if (certificatesSize >= 0) {
            s.tls = serverTls(keyBytes, size_t(keySize), certificateBytes, size_t(certificatesSize), s.protocols, error);
        }
        if (keySize > 0) {
            explicit_bzero(keyBytes, size_t(keySize));
        }
        free(keyBytes);
        free(certificateBytes);
        if (!s.tls) {
            return error;
        }
        ngtcp2_cid scid;
        scid.datalen = cidLength;
        randomBytes(scid.data, scid.datalen);
        ngtcp2_settings settings;
        ngtcp2_transport_params params;
        settingsOf(settings, params);
        params.original_dcid = s.odcid;
        params.original_dcid_present = 1;
        if (ngtcp2_crypto_generate_stateless_reset_token(params.stateless_reset_token, resetSecret, sizeof resetSecret, &scid) == 0) {
            params.stateless_reset_token_present = 1;
        }
        const ngtcp2_path path = pathOf(s, s.peer);
        s.nextBidi = QUIC_STREAM_TYPE_SERVER_MASK;
        s.nextUni = QUIC_STREAM_TYPE_SERVER_MASK | QUIC_STREAM_TYPE_UNI_MASK;
        if (ngtcp2_conn_server_new(&s.conn, &s.scid, &scid, &path, s.version, callbacksOf(true), &settings, &params, nullptr, &s) != 0 ||
            !sessionOf(s, "")) {
            connectionFree(s);
            return ENOMEM;
        }
        routeAdd(*s.udp, scid, &s);
        s.state = State::Handshaking;
        Datagram* early = s.early;
        s.early = nullptr;
        s.earlyCount = 0;
        while (Datagram* d = early) {
            early = d->next;
            if (s.state != State::Closed) {
                sockaddr_in from = s.peer;
                input(s, d->data, d->size, from);
            }
            free(d);
        }
        flush(s);
        return 0;
    }

    // A handshake's call: answered when the handshake is done, or at once,
    // EINPROGRESS, of a socket that does not block, which is writable once
    // it is done, SO_ERROR its error.
    void handshakeCall(Socket& s, Request& r, bool nonblock) {
        uint32_t length;
        const unsigned char* at = r.body + 8;
        const unsigned char* stop = r.body + r.size;
        const size_t files = r.count - 1;
        if (!take(at, stop, length) || size_t(stop - at) < length || s.waits[Handshake]) {
            return fail(r.reply(), EINVAL);
        }
        // The handshake's protocols, or else the socket's.
        if (length > 0 && !protocolsOf(reinterpret_cast<const char*>(at), length, s.protocols)) {
            return fail(r.reply(), EINVAL);
        }
        at += length;
        char name[256];
        const size_t nameLength = size_t(stop - at);
        if (nameLength >= sizeof name || memchr(at, 0, nameLength)) {
            return fail(r.reply(), EINVAL);
        }
        memcpy(name, at, nameLength);
        name[nameLength] = 0;
        uint32_t server = 0;
        r.at(4, server);
        int error;
        if (server) {
            error = files == 2 && s.server ? serverShakes(s, r.fds[0], r.fds[1]) : EINVAL;
        } else {
            error = files == 1 && !s.server ? clientShakes(s, r.fds[0], name) : EINVAL;
        }
        if (error) {
            return fail(r.reply(), error);
        }
        if (s.state == State::Established) {
            return answer(r.reply(), opOk, 0, s.alpn, strlen(s.alpn));
        }
        if (s.state == State::Closed) {
            return fail(r.reply(), s.error ? s.error : ECONNRESET);
        }
        if (nonblock) {
            return fail(r.reply(), EINPROGRESS);
        }
        kept(s, callOf(s, Handshake, r), r);
    }

    // ---- sending and receiving ---------------------------------------------

    // The stream a send goes to, as Linux's quic_sock_send_stream finds it:
    // its id, or -1 and the errno in error, EAGAIN of the next of a kind
    // the peer lets open none of yet. An id of none is the stream last
    // opened, or of MSG_QUIC_STREAM_NEW the next; an id is a stream of
    // ours open, or the next of its kind, or a peer's both ways.
    int64_t sendStream(Socket& s, int64_t id, uint32_t flags, int& error) {
        if (id == -1 && s.active != -1 && !(flags & MSG_QUIC_STREAM_NEW) && streamOf(s, s.active, false)) {
            id = s.active;
        }
        if (id != -1) {
            if (Stream* st = streamOf(s, id, false)) {
                if (st->fin || ((flags & MSG_QUIC_STREAM_NEW) && st->end > 0)) {
                    error = EINVAL;
                    return -1;
                }
                return id;
            }
            const bool ours = ((id & QUIC_STREAM_TYPE_SERVER_MASK) != 0) == s.server;
            if (!ours || id != ((id & QUIC_STREAM_TYPE_UNI_MASK) ? s.nextUni : s.nextBidi)) {
                error = EINVAL;
                return -1;
            }
        }
        const bool uni = id == -1 ? (flags & MSG_QUIC_STREAM_UNI) != 0 : (id & QUIC_STREAM_TYPE_UNI_MASK) != 0;
        if ((uni ? ngtcp2_conn_get_streams_uni_left2(s.conn) : ngtcp2_conn_get_streams_bidi_left2(s.conn)) == 0) {
            error = EAGAIN;
            return -1;
        }
        int64_t opened;
        if ((uni ? ngtcp2_conn_open_uni_stream(s.conn, &opened, nullptr) : ngtcp2_conn_open_bidi_stream(s.conn, &opened, nullptr)) != 0) {
            error = EINVAL;
            return -1;
        }
        (uni ? s.nextUni : s.nextBidi) = opened + 4;
        streamOf(s, opened, true);
        s.active = opened;
        return opened;
    }

    // Takes what a send has of its bytes into its stream, as much as the
    // connection's room lets: whether it took them all, its count in done.
    bool sendInto(Socket& s, Waiting& w, int& error) {
        Stream* st = streamOf(s, w.stream, false);
        if (!st || st->fin) {
            error = EPIPE;
            return true;
        }
        while (w.done < w.n) {
            const size_t room = s.unacked < sendRoom ? sendRoom - s.unacked : 0;
            const size_t k = w.n - w.done < room ? w.n - w.done : room;
            if (k == 0) {
                return false;
            }
            Piece* p = allocated<Piece>(sizeof(Piece) + k);
            p->size = k;
            if (pread(w.memfd, p->data, k, off_t(w.done)) != ssize_t(k)) {
                free(p);
                error = EFAULT;
                return true;
            }
            if (st->tail) {
                st->tail->next = p;
            } else {
                st->head = p;
            }
            st->tail = p;
            st->end += k;
            s.unacked += k;
            w.done += k;
        }
        if (w.streamFlags & MSG_QUIC_STREAM_FIN) {
            st->fin = true;
        }
        return true;
    }

    // A send's answer, or whether it waits.
    bool sendRun(Socket& s, Waiting& w, bool nonblock) {
        if (s.state == State::Closed) {
            if (w.done > 0) {
                const uint32_t count = uint32_t(w.done);
                answer(w.fd, opOk, 0, &count, sizeof count);
            } else {
                fail(w.fd, EPIPE);
            }
            return true;
        }
        int error = 0;
        if (w.stream == -1 || !streamOf(s, w.stream, false)) {
            const int64_t id = sendStream(s, w.stream, w.streamFlags, error);
            if (id == -1) {
                if (error == EAGAIN && !nonblock) {
                    return false;
                }
                fail(w.fd, error);
                return true;
            }
            w.stream = id;
        }
        const bool all = sendInto(s, w, error);
        flush(s);
        if (!all && !nonblock && s.state != State::Closed) {
            return false;
        }
        if (error && w.done == 0) {
            fail(w.fd, error);
        } else if (w.done == 0 && w.n > 0) {
            fail(w.fd, s.state == State::Closed ? EPIPE : EAGAIN);
        } else {
            const uint32_t count = uint32_t(w.done);
            answer(w.fd, opOk, 0, &count, sizeof count);
        }
        return true;
    }

    void sendCall(Socket& s, Request& r, Endpoint& e) {
        uint32_t flags = 0;
        int64_t stream = -1;
        uint32_t streamFlagsGiven = 0;
        bool info = false;
        if (r.h.op == opSend) {
            const unsigned char* at = r.body;
            const unsigned char* stop = r.body + r.size;
            uint32_t length;
            if (!take(at, stop, flags) || !take(at, stop, length) || size_t(stop - at) < length) {
                return fail(r.reply(), EINVAL);
            }
            at += length; // a connected socket's: where it goes is its peer
            // The control: SOL_QUIC's QUIC_STREAM_INFO; another of SOL_QUIC's
            // is none of quic's, and the rest none of QUIC's.
            while (size_t(stop - at) >= sizeof(cmsghdr)) {
                cmsghdr c;
                memcpy(&c, at, sizeof c);
                if (c.cmsg_len < sizeof c || c.cmsg_len > size_t(stop - at)) {
                    return fail(r.reply(), EINVAL);
                }
                if (c.cmsg_level == SOL_QUIC) {
                    if (c.cmsg_type != QUIC_STREAM_INFO) {
                        return fail(r.reply(), EINVAL);
                    }
                    quic_stream_info si{};
                    const size_t size = c.cmsg_len - CMSG_LEN(0);
                    memcpy(&si, at + CMSG_LEN(0), size < sizeof si ? size : sizeof si);
                    if (si.stream_flags & ~streamFlags) {
                        return fail(r.reply(), EINVAL);
                    }
                    stream = si.stream_id;
                    streamFlagsGiven = si.stream_flags;
                    info = true;
                }
                const size_t step = CMSG_ALIGN(c.cmsg_len);
                at += step < size_t(stop - at) ? step : size_t(stop - at);
            }
            if (flags & ~sendFlags) {
                return fail(r.reply(), EINVAL);
            }
        }
        if (!info) {
            streamFlagsGiven |= flags & streamFlags;
        }
        if (flags & MSG_DONTWAIT) {
            streamFlagsGiven |= MSG_QUIC_STREAM_DONTWAIT;
        }
        if (r.h.arg == 0 && !(streamFlagsGiven & MSG_QUIC_STREAM_FIN)) {
            return fail(r.reply(), EMSGSIZE);
        }
        if (s.state == State::Closed || s.state == State::Listening) {
            return fail(r.reply(), EPIPE);
        }
        if (s.state != State::Established) {
            return fail(r.reply(), ENOTCONN);
        }
        if (s.waits[Write]) {
            return fail(r.reply(), EBUSY);
        }
        Waiting w = callOf(s, Write, r);
        w.flags = flags;
        w.stream = stream;
        w.streamFlags = streamFlagsGiven;
        if (!sendRun(s, w, e.nonblock || (streamFlagsGiven & MSG_QUIC_STREAM_DONTWAIT))) {
            kept(s, w, r);
        }
    }

    // A receive's answer, or whether it waits: the bytes of the stream that
    // has the first, those that came of it in a row, and its id in
    // QUIC_STREAM_INFO, when the control has room for it.
    bool receiveRun(Socket& s, Waiting& w, bool nonblock) {
        if (!s.received) {
            if (s.state == State::Closed || s.state == State::Listening) {
                const int e = s.error ? s.error : ENOTCONN;
                s.error = 0;
                fail(w.fd, e);
                return true;
            }
            if (nonblock || (w.flags & MSG_DONTWAIT)) {
                fail(w.fd, EAGAIN);
                return true;
            }
            return false;
        }
        const bool peek = (w.flags & MSG_PEEK) != 0;
        if (s.received->event) {
            // An event, given whole, cut to the memory's size as a
            // datagram is, of no stream's control.
            Piece* p = s.received;
            const size_t k = p->size < w.n ? p->size : w.n;
            if (k > 0 && pwrite(w.memfd, p->data, k, 0) != ssize_t(k)) {
                fail(w.fd, EFAULT);
                return true;
            }
            const uint32_t head[3] = {uint32_t(k), uint32_t(MSG_QUIC_NOTIFICATION) | (k < p->size ? uint32_t(MSG_TRUNC) : 0u), 0};
            if (!peek) {
                s.received = p->next;
                if (!s.received) {
                    s.receivedTail = nullptr;
                }
                free(p);
            }
            answer(w.fd, opOk, 0, head, w.op == opRecv ? sizeof head : 4);
            return true;
        }
        const int64_t id = s.received->stream;
        size_t copied = 0;
        bool fin = false;
        uint64_t consumed = 0;
        for (Piece* p = s.received; p && p->stream == id;) {
            const size_t left = p->size - p->at;
            const size_t k = left < w.n - copied ? left : w.n - copied;
            if (k > 0 && pwrite(w.memfd, p->data + p->at, k, off_t(copied)) != ssize_t(k)) {
                fail(w.fd, EFAULT);
                return true;
            }
            copied += k;
            if (k < left) {
                // The memory is full: the rest is the next receive's.
                if (!peek) {
                    p->at += k;
                    consumed += k;
                }
                break;
            }
            fin = p->fin;
            Piece* next = p->next;
            if (!peek) {
                consumed += k;
                s.received = next;
                if (!s.received) {
                    s.receivedTail = nullptr;
                }
                free(p);
            }
            if (fin || copied == w.n) {
                break;
            }
            p = next;
        }
        if (consumed > 0 && s.conn && s.state != State::Closed) {
            ngtcp2_conn_extend_max_stream_offset(s.conn, id, consumed);
            ngtcp2_conn_extend_max_offset(s.conn, consumed);
            flush(s);
        }
        const quic_stream_info si{id, fin ? uint32_t(MSG_QUIC_STREAM_FIN) : 0u, 0};
        unsigned char said[12 + CMSG_LEN(sizeof si)];
        uint32_t head[3] = {uint32_t(copied), 0, 0};
        size_t size = 12;
        if (w.room >= CMSG_LEN(sizeof si)) {
            cmsghdr c{};
            c.cmsg_len = CMSG_LEN(sizeof si);
            c.cmsg_level = SOL_QUIC;
            c.cmsg_type = QUIC_STREAM_INFO;
            memcpy(said + 12, &c, sizeof c);
            memcpy(said + 12 + CMSG_LEN(0), &si, sizeof si);
            size += CMSG_LEN(sizeof si);
        } else {
            // No room for it: what it says of the stream the message's
            // flags say, as Linux's.
            head[1] = MSG_CTRUNC | si.stream_flags;
        }
        memcpy(said, head, sizeof head);
        answer(w.fd, opOk, 0, said, w.op == opRecv ? size : 4);
        return true;
    }

    void receiveCall(Socket& s, Request& r, Endpoint& e) {
        uint32_t flags = 0;
        uint32_t room = 0;
        if (r.h.op == opRecv && !r.at(0, flags)) {
            return fail(r.reply(), EINVAL);
        }
        if (r.h.op == opRecv) {
            r.at(4, room);
        }
        if (s.waits[Read]) {
            return fail(r.reply(), EBUSY);
        }
        Waiting w = callOf(s, Read, r);
        w.flags = flags;
        w.room = room;
        if (!receiveRun(s, w, e.nonblock)) {
            kept(s, w, r);
        }
    }

    // ---- accepting ---------------------------------------------------------

    // Answers an ACCEPT at fd with the oldest connection of a listener's, its
    // open file the first end of a new pair, the other the answer's:
    // whether there was one.
    bool accepted(Socket& l, int fd, uint32_t flags) {
        Socket* c = l.queue;
        if (!c) {
            return false;
        }
        int pair[2];
        if (socketpair(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC, 0, pair) != 0) {
            fail(fd, errno);
            return true;
        }
        l.queue = c->queued;
        c->queued = nullptr;
        --l.queueCount;
        c->end = watch(epoll, {pair[0], false, true, true, c});
        c->end->nonblock = (flags & SOCK_NONBLOCK) != 0;
        c->told = POLLOUT;
        const Header h{opOk, 1, 0, 0, 0, 0}; // one open file, what
        const Opened what{openedFile, O_RDWR, 0, 0, POLLOUT};
        const iovec parts[] = {{const_cast<Header*>(&h), sizeof h}, {const_cast<Opened*>(&what), sizeof what}, {&c->peer, sizeof c->peer}};
        sendPacket(fd, parts, 3, &pair[1], 1);
        close(pair[1]);
        return true;
    }

    // ---- the calls of a socket ---------------------------------------------

    // What came of a stream and is not read, gone: its pieces, whose
    // credit goes back to the connection's.
    void unread(Socket& s, int64_t id) {
        uint64_t dropped = 0;
        Piece* last = nullptr;
        for (Piece** at = &s.received; *at;) {
            Piece* p = *at;
            if (p->event || p->stream != id) {
                last = p;
                at = &p->next;
                continue;
            }
            dropped += p->size - p->at;
            *at = p->next;
            free(p);
        }
        s.receivedTail = last;
        if (dropped > 0) {
            ngtcp2_conn_extend_max_offset(s.conn, dropped);
        }
    }

    void optionGet(Socket& s, Request& r) {
        uint32_t level, name;
        if (!r.at(0, level) || !r.at(4, name)) {
            return fail(r.reply(), EINVAL);
        }
        if (level == SOL_SOCKET) {
            int value;
            switch (name) {
                case SO_TYPE:
                    value = s.type;
                    break;
                case SO_ERROR:
                    value = s.error;
                    s.error = 0;
                    break;
                case SO_ACCEPTCONN:
                    value = s.state == State::Listening;
                    break;
                default:
                    return fail(r.reply(), ENOPROTOOPT);
            }
            return answer(r.reply(), opOk, 0, &value, sizeof value);
        }
        if (level != SOL_QUIC) {
            return fail(r.reply(), ENOPROTOOPT);
        }
        switch (name) {
            case QUIC_SOCKOPT_ALPN: {
                // The protocol chosen, once there is one; the list before.
                const bool chosen = s.state == State::Established || s.alpn[0];
                const char* text = chosen ? s.alpn : s.protocols.text;
                return answer(r.reply(), opOk, 0, text, strlen(text));
            }
            case QUIC_SOCKOPT_CONNECTION_CLOSE: {
                quic_connection_close c{};
                c.errcode = uint32_t(s.state == State::Closed ? s.peerCode : s.closeCode);
                return answer(r.reply(), opOk, 0, &c, sizeof c);
            }
            default:
                return fail(r.reply(), ENOPROTOOPT);
        }
    }

    void optionSet(Socket& s, Request& r) {
        uint32_t level, name;
        if (!r.at(0, level) || !r.at(4, name)) {
            return fail(r.reply(), EINVAL);
        }
        const unsigned char* value = r.body + 8;
        const size_t length = r.size - 8;
        if (level == SOL_SOCKET) {
            switch (name) {
                // The UDP socket's, which is quic's: nothing to do.
                case SO_REUSEADDR:
                case SO_REUSEPORT:
                case SO_RCVBUF:
                case SO_SNDBUF:
                case SO_KEEPALIVE:
                    return answer(r.reply(), opOk, 0);
                default:
                    return fail(r.reply(), ENOPROTOOPT);
            }
        }
        if (level != SOL_QUIC) {
            return fail(r.reply(), ENOPROTOOPT);
        }
        switch (name) {
            case QUIC_SOCKOPT_ALPN: {
                if (s.state != State::Fresh && s.state != State::Connected && s.state != State::Accepted) {
                    return fail(r.reply(), EINVAL);
                }
                // A NUL ends it, as a C string's.
                const void* nul = memchr(value, 0, length);
                const size_t n = nul ? size_t(static_cast<const unsigned char*>(nul) - value) : length;
                Protocols p;
                if (!protocolsOf(reinterpret_cast<const char*>(value), n, p)) {
                    return fail(r.reply(), EINVAL);
                }
                protocolsOf(p.text, strlen(p.text), s.protocols);
                return answer(r.reply(), opOk, 0);
            }
            case QUIC_SOCKOPT_CONNECTION_CLOSE: {
                quic_connection_close c{};
                if (length < sizeof c.errcode) {
                    return fail(r.reply(), EINVAL);
                }
                memcpy(&c, value, length < sizeof c ? length : sizeof c);
                s.closeCode = c.errcode;
                return answer(r.reply(), opOk, 0);
            }
            case QUIC_SOCKOPT_EVENT: {
                // Any type may be asked for; only those quic has come.
                quic_event_option o{};
                if (length < sizeof o) {
                    return fail(r.reply(), EINVAL);
                }
                memcpy(&o, value, sizeof o);
                if (o.type == QUIC_EVENT_NONE || o.type >= QUIC_EVENT_MAX) {
                    return fail(r.reply(), EINVAL);
                }
                s.events = o.on ? s.events | (1u << o.type) : s.events & ~(1u << o.type);
                return answer(r.reply(), opOk, 0);
            }
            case QUIC_SOCKOPT_STREAM_RESET:
            case QUIC_SOCKOPT_STREAM_STOP_SENDING: {
                // A stream's sending ended, what it had to send gone, or its
                // receiving, what came of it and is not read gone.
                quic_errinfo info{};
                if (length < sizeof info.stream_id + sizeof info.errcode) {
                    return fail(r.reply(), EINVAL);
                }
                memcpy(&info, value, length < sizeof info ? length : sizeof info);
                if (!s.conn || s.state != State::Established) {
                    return fail(r.reply(), ENOTCONN);
                }
                const bool reset = name == QUIC_SOCKOPT_STREAM_RESET;
                const int rv = reset ? ngtcp2_conn_shutdown_stream_write(s.conn, 0, info.stream_id, info.errcode)
                                     : ngtcp2_conn_shutdown_stream_read(s.conn, 0, info.stream_id, info.errcode);
                if (rv != 0) {
                    return fail(r.reply(), EINVAL);
                }
                if (reset) {
                    if (Stream* st = streamOf(s, info.stream_id, false)) {
                        streamFree(s, st);
                    }
                } else {
                    unread(s, info.stream_id);
                }
                flush(s);
                return answer(r.reply(), opOk, 0);
            }
            default:
                return fail(r.reply(), ENOPROTOOPT);
        }
    }

    void socketCall(Socket& s, Request& r, Endpoint& e) {
        if (r.h.op == opCtl && !asSocketCall(r)) {
            uint32_t call, kind, domain, protocol;
            if (!r.at(0, call)) {
                return fail(r.reply(), ENOTTY);
            }
            if (call == ctlHandshake) {
                return s.made ? handshakeCall(s, r, e.nonblock) : fail(r.reply(), EINVAL);
            }
            if (call != ctlSocket) {
                return fail(r.reply(), ENOTTY);
            }
            if (s.made || !r.at(4, kind) || !r.at(8, domain) || !r.at(12, protocol)) {
                return fail(r.reply(), EINVAL);
            }
            const int type = int(kind & 0xf);
            if (domain != AF_INET) {
                return fail(r.reply(), EAFNOSUPPORT);
            }
            if ((type != SOCK_STREAM && type != SOCK_DGRAM) || protocol != IPPROTO_QUIC) {
                return fail(r.reply(), EPROTONOSUPPORT);
            }
            s.made = true;
            s.type = type;
            return answer(r.reply(), opOk, 0);
        }
        if (!s.made) {
            return fail(r.reply(), EINVAL);
        }
        const unsigned char* at = r.body;
        const unsigned char* stop = r.body + r.size;
        int error = 0;
        switch (r.h.op) {
            case ctlBind:
                if (s.bound || s.state != State::Fresh) {
                    return fail(r.reply(), EINVAL);
                }
                if (!addressOf(at, stop, s.local, error)) {
                    return fail(r.reply(), error);
                }
                s.bound = true;
                return answer(r.reply(), opOk, 0);
            case ctlConnect: {
                if (s.state != State::Fresh) {
                    return fail(r.reply(), s.state == State::Listening ? EINVAL : EISCONN);
                }
                sockaddr_in peer;
                if (!addressOf(at, stop, peer, error)) {
                    return fail(r.reply(), error);
                }
                Udp* u = udpOpened(s.bound ? &s.local : nullptr, &peer, error);
                if (!u) {
                    return fail(r.reply(), error);
                }
                u->owner = &s;
                s.udp = u;
                s.peer = peer;
                s.local = u->local;
                s.connected = true;
                s.state = State::Connected;
                return answer(r.reply(), opOk, 0);
            }
            case ctlListen:
                if (s.state == State::Listening) {
                    s.backlog = int(r.h.arg) > 0 ? int(r.h.arg) : 1;
                    return answer(r.reply(), opOk, 0);
                }
                if (s.state != State::Fresh) {
                    return fail(r.reply(), EINVAL);
                }
                if (!s.bound) {
                    s.local.sin_family = AF_INET;
                }
                if (Udp* u = udpOpened(&s.local, nullptr, error)) {
                    u->listener = &s;
                    s.udp = u;
                    s.local = u->local;
                    s.bound = true;
                    s.backlog = int(r.h.arg) > 0 ? int(r.h.arg) : 1;
                    s.state = State::Listening;
                    return answer(r.reply(), opOk, 0);
                }
                return fail(r.reply(), error);
            case ctlAccept:
                if (s.state != State::Listening) {
                    return fail(r.reply(), EINVAL);
                }
                if (accepted(s, r.reply(), r.h.arg)) {
                    return;
                }
                if (e.nonblock) {
                    return fail(r.reply(), EAGAIN);
                }
                if (s.waits[Accept]) {
                    return fail(r.reply(), EBUSY);
                }
                {
                    Waiting w = callOf(s, Accept, r);
                    w.flags = r.h.arg;
                    kept(s, w, r);
                }
                return;
            case ctlSockname:
                if (r.h.arg) {
                    return s.connected ? answer(r.reply(), opOk, 0, &s.peer, sizeof s.peer) : fail(r.reply(), ENOTCONN);
                }
                if (!s.bound && !s.connected) {
                    sockaddr_in none{};
                    none.sin_family = AF_INET;
                    return answer(r.reply(), opOk, 0, &none, sizeof none);
                }
                return answer(r.reply(), opOk, 0, &s.local, sizeof s.local);
            case ctlGetsockopt:
                return optionGet(s, r);
            case ctlSetsockopt:
                return optionSet(s, r);
            case ctlShutdown:
                // Linux's closes the connection, as a close does.
                if (s.conn && s.state != State::Closed) {
                    closed(s, 0);
                }
                return answer(r.reply(), opOk, 0);
            case opSend:
            case opWrite:
            case opRecv:
            case opRead: {
                Io io;
                if ((r.h.op == opWrite || r.h.op == opRead) && (!r.io(io) || (io.flags & ioAt) != 0)) {
                    return fail(r.reply(), r.io(io) ? ESPIPE : EINVAL);
                }
                if (r.memfd() < 0) {
                    return fail(r.reply(), EINVAL);
                }
                if (r.h.op == opSend || r.h.op == opWrite) {
                    return sendCall(s, r, e);
                }
                return receiveCall(s, r, e);
            }
            case opFstat: {
                Stat st{};
                st.mode = S_IFSOCK | 0777;
                st.nlink = 1;
                return answer(r.reply(), opOk, 0, &st, sizeof st);
            }
            default:
                return fail(r.reply(), unserved(r.h.op));
        }
    }

    // ---- the loop ----------------------------------------------------------

    uint32_t readiness(const Socket& s) {
        if (s.state == State::Listening) {
            return s.queue ? POLLIN : 0;
        }
        uint32_t events = s.received ? POLLIN : 0;
        if (s.state == State::Closed) {
            return events | POLLIN | POLLOUT | POLLHUP | (s.error ? POLLERR : 0);
        }
        // Writable once its handshake is done, which a poll of a handshake
        // that does not block waits for.
        if (s.state == State::Established && s.unacked < sendRoom) {
            events |= POLLOUT;
        }
        return events;
    }

    void socketFree(Socket* s) {
        for (int c = 0; c < Calls; ++c) {
            release(s->waits[c]);
        }
        if (s->state == State::Listening) {
            // Its connections not accepted go with it; those accepted keep
            // its UDP socket.
            while (Socket* c = s->queue) {
                s->queue = c->queued;
                socketFree(c);
            }
            s->udp->listener = nullptr;
        }
        closed(*s, 0);
        while (Piece* p = s->received) {
            s->received = p->next;
            free(p);
        }
        udpRelease(s->udp);
        for (Socket** at = &sockets; *at; at = &(*at)->next) {
            if (*at == s) {
                *at = s->next;
                break;
            }
        }
        free(s);
    }

    void handle(Endpoint& e, Request& r) {
        switch (*static_cast<Kind*>(e.of)) {
            case Kind::Device: {
                Socket* s = allocated<Socket>();
                s->kind = Kind::Socket;
                s->active = -1;
                s->told = POLLOUT;
                s->end = answerOpen(epoll, r, {openedFile, 0, 0, 0, POLLOUT}, s);
                if (!s->end) {
                    free(s);
                    return;
                }
                s->next = sockets;
                sockets = s;
                return;
            }
            case Kind::Waiting:
                if (r.h.op == opCancel) {
                    // A send that took some is answered so, as Linux's.
                    auto* w = static_cast<Waiting*>(e.of);
                    if (w->call == Write && w->done > 0) {
                        const uint32_t count = uint32_t(w->done);
                        return answered(w, 0, &count, sizeof count);
                    }
                    answered(w, EINTR);
                }
                return;
            case Kind::Socket:
                return socketCall(*static_cast<Socket*>(e.of), r, e);
            case Kind::Udp:
                return;
        }
    }

    void gone(Endpoint& e) {
        switch (*static_cast<Kind*>(e.of)) {
            case Kind::Device:
                return stopServing();
            case Kind::Waiting: {
                // Who asked went: serve closes the endpoint itself.
                auto* w = static_cast<Waiting*>(e.of);
                w->at = nullptr;
                return release(w);
            }
            case Kind::Socket: {
                auto* s = static_cast<Socket*>(e.of);
                s->end = nullptr; // serve closes it
                return socketFree(s);
            }
            case Kind::Udp:
                return;
        }
    }

    // Before each wait of the loop: the timers due run, what waits goes on
    // as it can, and the sockets tell their readiness. The wait is until
    // the next timer at most.
    int expire() {
        const ngtcp2_tstamp t = now();
        ngtcp2_tstamp next = UINT64_MAX;
        for (Socket* s = sockets; s; s = s->next) {
            if (s->conn && s->state != State::Closed && ngtcp2_conn_get_expiry2(s->conn) <= t) {
                const int r = ngtcp2_conn_handle_expiry(s->conn, t);
                if (r != 0) {
                    ended(*s, r);
                } else {
                    flush(*s);
                }
            }
            if (Waiting* w = s->waits[Accept]; w && accepted(*s, w->fd, w->flags)) {
                release(w);
            }
            if (Waiting* w = s->waits[Read]; w && receiveRun(*s, *w, false)) {
                release(w);
            }
            if (Waiting* w = s->waits[Write]; w && sendRun(*s, *w, false)) {
                release(w);
            }
            if (s->conn && s->state != State::Closed) {
                const ngtcp2_tstamp due = ngtcp2_conn_get_expiry2(s->conn);
                next = due < next ? due : next;
            }
            if (s->end) {
                const uint32_t events = readiness(*s);
                if (events != s->told) {
                    s->told = events;
                    tell(s->end->fd, events);
                }
            }
        }
        if (next == UINT64_MAX) {
            return -1;
        }
        const uint64_t left = next > t ? (next - t + NGTCP2_MILLISECONDS - 1) / NGTCP2_MILLISECONDS : 0;
        return left < INT_MAX ? int(left) : INT_MAX;
    }
}

int main(int argc, char** argv) {
    int first;
    const int ready = readyDescriptor(argc, argv, first);
    if (first != argc) {
        dprintf(STDERR_FILENO, "usage: quic [-r fd]\n");
        return 2;
    }
    if (!tlsStart()) {
        fatal("quic: psa_crypto_init failed");
    }
    randomBytes(resetSecret, sizeof resetSecret);
    epoll = epoll_create1(EPOLL_CLOEXEC);
    if (epoll < 0) {
        fatal("quic: epoll_create1: errno %d", errno);
    }
    const Device device = enroll("quic", "quic/socket", S_IFCHR | 0666);
    watch(epoll, {device.end, true, false, false, &deviceTag});
    if (ready >= 0) {
        close(ready);
    }
    serve(epoll, handle, gone, nullptr, expire, udpReady);
    return 0;
}
