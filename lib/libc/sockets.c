/*
 * The sockets of the C library, but what an end of a pair does, the
 * kernel's (lib/protocol). socket is a ctlSocket, of the root for
 * AF_UNIX, rootfs's, of an open of sockmgr's /dev/sockmgr/socket for the
 * network's families, and of quic's /dev/quic/socket for IPPROTO_QUIC's
 * (bin/quic), whose handshake is a ctlHandshake of the socket's. bind,
 * connect, listen, accept, the names, the options and shutdown are CTLs
 * of the socket (calls.h): its server answers them, the kernel those of
 * an end of a pair, and what is no socket serves none, ENOTSOCK. An
 * address of AF_UNIX is a path of the VFS's, which rootfs walks: the
 * root and the working directory go with it, and a send to one is a CTL
 * too, ctlSendto, the kernel's send of a socket that serves none. A
 * socket's bytes are the kernel's two calls, a read and a write with
 * flags, an address, rights and the rest of a message's control
 * (__kernel_sockrecv, __kernel_socksend): the messages' headers are made
 * of them here, the rights SCM_RIGHTS's, and the other control goes to
 * the socket's server and comes from it as it is, which a server that
 * knows none of it refuses. recvmmsg's timeout is looked at between its
 * messages.
 */
#include "sized.h"
#include "kernel.h"

#include "../protocol/calls.h"

#include <errno.h>
#include <fcntl.h>
#include <netinet/quic.h>
#include <poll.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/uio.h>
#include <sys/un.h>
#include <time.h>
#include <unistd.h>

// The most rights a message brings, and a send to a path: a ctl's
// descriptors but the two of the path.
enum { rightsMax = 253, pathRightsMax = 29 };

// A socket's call (calls.h): its number, its arg, then the parts, with
// the nfds descriptors; the answer's bytes into out of *room, *room
// then their count, and its descriptor into got, each but for null;
// flags are ctl's. 0, or -1 and errno, ENOTTY of what serves no such
// call.
static int call(int fd, uint32_t what, uint32_t arg, const struct iovec* parts, int count, const int* fds, size_t nfds, void* out, size_t* room, int* got, int flags) {
    unsigned char small[8 + 280];
    size_t size = 8;

    for (int i = 0; i < count; i++) {
        size += parts[i].iov_len;
    }

    unsigned char* in = size <= sizeof small ? small : malloc(size);

    if (!in) {
        return -1;
    }

    memcpy(in, &what, 4);
    memcpy(in + 4, &arg, 4);

    for (size_t i = 0, at = 8; i < (size_t)count; i++) {
        memcpy(in + at, parts[i].iov_base, parts[i].iov_len);
        at += parts[i].iov_len;
    }

    struct ctl c = {in, size, fds, nfds, out, room ? *room : 0, got, got != NULL};
    int r = ctl(fd, &c, flags);

    if (in != small) {
        int saved = errno;

        free(in);
        errno = saved;
    }

    if (r != 0) {
        return -1;
    }

    if (room) {
        *room = c.room;
    }

    if (got && c.ngot != 1) {
        errno = EIO;

        return -1;
    }

    return 0;
}

// What a call of a socket's said, of what is no socket: ENOTSOCK.
static int ofSocket(int r) {
    if (r != 0 && errno == ENOTTY) {
        errno = ENOTSOCK;
    }

    return r;
}

// A call that takes an address: len u32 and the address, then the n
// bytes at data. The root and the working directory are the first
// descriptors of an AF_UNIX's, a path's, and the rights follow them.
static int addressCall(int fd, uint32_t what, uint32_t arg, const struct sockaddr* a, socklen_t alen, const void* data, size_t n, const int* rights, size_t nrights, uint32_t* out) {
    int fds[2 + pathRightsMax] = {AT_FDROOT, AT_FDCWD};
    int named = a && alen >= sizeof(sa_family_t) && a->sa_family == AF_UNIX;
    uint32_t length = alen;
    struct iovec parts[3] = {{&length, 4}, {(void*)a, alen}, {(void*)data, n}};
    size_t room = sizeof *out;

    if (!a || alen > sizeof(struct sockaddr_storage) || nrights > pathRightsMax) {
        errno = EINVAL;

        return -1;
    }

    memcpy(fds + 2, rights, nrights * sizeof(int));

    return call(fd, what, arg, parts, 3, named ? fds : fds + 2, (named ? 2 : 0) + nrights, out, out ? &room : NULL, NULL, 0);
}

// An address a call answered, size bytes of it, to who asked: as much
// as *alen holds, *alen then its size.
static void putAddress(const void* from, size_t size, struct sockaddr* a, socklen_t* alen) {
    if (a && alen) {
        memcpy(a, from, *alen < size ? *alen : size);
        *alen = (socklen_t)size;
    }
}

static void closeKeeping(int fd) {
    int saved = errno;

    close(fd);
    errno = saved;
}

int __kernel_socket(int domain, int type, int protocol) {
    const uint32_t in[4] = {ctlSocket, (uint32_t)type & ~(uint32_t)SOCK_CLOEXEC, (uint32_t)domain, (uint32_t)protocol};
    int flags = (type & SOCK_CLOEXEC ? O_CLOEXEC : 0) | (type & SOCK_NONBLOCK ? O_NONBLOCK : 0);
    int got = -1;
    struct ctl c = {in, sizeof in, NULL, 0, NULL, 0, &got, 1};

    if (domain == AF_UNIX) {
        if (ctl(AT_FDROOT, &c, flags) != 0) {
            if (errno == ENOTTY) {
                errno = EAFNOSUPPORT;
            }

            return -1;
        }

        if (c.ngot != 1) {
            errno = EIO;

            return -1;
        }

        return got;
    }

    if (domain != AF_INET && domain != AF_INET6) {
        errno = EAFNOSUPPORT;

        return -1;
    }

    int quic = protocol == IPPROTO_QUIC;
    int f = open(quic ? "/dev/quic/socket" : "/dev/sockmgr/socket", O_RDWR | flags);

    if (f < 0) {
        if (errno == ENOENT) {
            errno = quic ? EPROTONOSUPPORT : EAFNOSUPPORT;
        }

        return -1;
    }

    c.got = NULL;
    c.ngot = 0;

    if (ctl(f, &c, 0) != 0) {
        closeKeeping(f);

        return -1;
    }

    return f;
}

int __kernel_bind(int fd, const struct sockaddr* a, socklen_t n) {
    return ofSocket(addressCall(fd, ctlBind, 0777 & ~getumask(), a, n, NULL, 0, NULL, 0, NULL));
}

int __kernel_connect(int fd, const struct sockaddr* a, socklen_t n) {
    return ofSocket(addressCall(fd, ctlConnect, 0, a, n, NULL, 0, NULL, 0, NULL));
}

int __kernel_listen(int fd, int backlog) {
    return ofSocket(call(fd, ctlListen, (uint32_t)backlog, NULL, 0, NULL, 0, NULL, NULL, NULL, 0));
}

int __kernel_accept4(int fd, struct sockaddr* a, socklen_t* alen, int flags) {
    unsigned char peer[sizeof(struct sockaddr_storage)];
    size_t room = sizeof peer;
    int got = -1;

    if (flags & ~(SOCK_NONBLOCK | SOCK_CLOEXEC)) {
        errno = EINVAL;

        return -1;
    }

    int how = CTL_RESTART | (flags & SOCK_CLOEXEC ? O_CLOEXEC : 0) | (flags & SOCK_NONBLOCK ? O_NONBLOCK : 0);

    if (ofSocket(call(fd, ctlAccept, (uint32_t)flags, NULL, 0, NULL, 0, peer, &room, &got, how)) != 0) {
        return -1;
    }

    putAddress(peer, room < sizeof peer ? room : sizeof peer, a, alen);

    return got;
}

int __kernel_accept(int fd, struct sockaddr* a, socklen_t* alen) {
    return __kernel_accept4(fd, a, alen, 0);
}

static int nameOf(int fd, uint32_t peer, struct sockaddr* a, socklen_t* alen) {
    unsigned char name[sizeof(struct sockaddr_storage)];
    size_t room = sizeof name;

    if (ofSocket(call(fd, ctlSockname, peer, NULL, 0, NULL, 0, name, &room, NULL, 0)) != 0) {
        return -1;
    }

    putAddress(name, room < sizeof name ? room : sizeof name, a, alen);

    return 0;
}

int __kernel_getsockname(int fd, struct sockaddr* a, socklen_t* alen) {
    return nameOf(fd, 0, a, alen);
}

int __kernel_getpeername(int fd, struct sockaddr* a, socklen_t* alen) {
    return nameOf(fd, 1, a, alen);
}

int __kernel_getsockopt(int fd, int level, int name, void* value, socklen_t* length) {
    const uint32_t which[2] = {(uint32_t)level, (uint32_t)name};
    const struct iovec part = {(void*)which, sizeof which};
    unsigned char out[256];
    size_t room = sizeof out;

    if (ofSocket(call(fd, ctlGetsockopt, 0, &part, 1, NULL, 0, out, &room, NULL, 0)) != 0) {
        return -1;
    }

    room = room < sizeof out ? room : sizeof out;
    *length = *length < room ? *length : (socklen_t)room;
    memcpy(value, out, *length);

    return 0;
}

int __kernel_setsockopt(int fd, int level, int name, const void* value, socklen_t length) {
    const uint32_t which[2] = {(uint32_t)level, (uint32_t)name};
    const struct iovec parts[2] = {{(void*)which, sizeof which}, {(void*)value, length}};

    return ofSocket(call(fd, ctlSetsockopt, 0, parts, 2, NULL, 0, NULL, NULL, NULL, 0));
}

int __kernel_shutdown(int fd, int how) {
    return ofSocket(call(fd, ctlShutdown, (uint32_t)how, NULL, 0, NULL, 0, NULL, NULL, NULL, 0));
}

// A stream has no mark, as nothing is sent out of band; what is no
// socket is ENOTTY, as POSIX has it of this one.
int __kernel_sockatmark(int fd) {
    int type = 0;
    socklen_t length = sizeof type;

    if (__kernel_getsockopt(fd, SOL_SOCKET, SO_TYPE, &type, &length) != 0) {
        if (errno == ENOTSOCK) {
            errno = ENOTTY;
        }

        return -1;
    }

    if (type != SOCK_STREAM) {
        errno = EOPNOTSUPP;

        return -1;
    }

    return 0;
}

// A message's control: its rights, SCM_RIGHTS's, into rights of
// rightsMax, their count the answer, and its other headers as they are
// into *other, a buffer of malloc's of *size bytes, null of none; -1 and
// errno, EINVAL of a header that says no size of its own or of more
// rights.
static int controlOf(const struct msghdr* m, int* rights, unsigned char** other, size_t* size) {
    const unsigned char* control = m->msg_control;
    size_t n = control ? m->msg_controllen : 0;
    size_t count = 0;

    *other = NULL;
    *size = 0;

    for (size_t off = 0; off + sizeof(struct cmsghdr) <= n;) {
        struct cmsghdr c;

        memcpy(&c, control + off, sizeof c);

        if (c.cmsg_len < sizeof c || off + c.cmsg_len > n) {
            free(*other);
            errno = EINVAL;

            return -1;
        }

        if (c.cmsg_level == SOL_SOCKET && c.cmsg_type == SCM_RIGHTS) {
            size_t k = (c.cmsg_len - sizeof c) / sizeof(int);

            if (count + k > rightsMax) {
                free(*other);
                errno = EINVAL;

                return -1;
            }

            memcpy(rights + count, control + off + sizeof c, k * sizeof(int));
            count += k;
        } else {
            if (!*other && !(*other = calloc(1, CMSG_ALIGN(n)))) {
                return -1;
            }

            memcpy(*other + *size, control + off, c.cmsg_len);
            *size += CMSG_ALIGN(c.cmsg_len);
        }

        off += CMSG_ALIGN(c.cmsg_len);
    }

    return (int)count;
}

// A message to an AF_UNIX address, a ctlSendto of the socket's, its
// bytes in one piece: the count sent, -1 and errno, ENOTTY of a socket
// that serves none.
static ssize_t sendTo(int fd, const struct msghdr* m, int flags) {
    int rights[rightsMax];
    unsigned char* other;
    size_t size;
    int nrights = controlOf(m, rights, &other, &size);
    size_t n = 0;
    uint32_t count = 0;

    if (nrights < 0) {
        return -1;
    }

    // A message of AF_UNIX's carries rights and nothing else of control.
    if (other) {
        free(other);
        errno = EINVAL;

        return -1;
    }

    for (size_t i = 0; i < (size_t)m->msg_iovlen; i++) {
        n += m->msg_iov[i].iov_len;
    }

    unsigned char* data = malloc(n ? n : 1);

    if (!data) {
        return -1;
    }

    for (size_t i = 0, at = 0; i < (size_t)m->msg_iovlen; i++) {
        memcpy(data + at, m->msg_iov[i].iov_base, m->msg_iov[i].iov_len);
        at += m->msg_iov[i].iov_len;
    }

    int r = addressCall(fd, ctlSendto, (uint32_t)flags, m->msg_name, m->msg_namelen, data, n, rights, (size_t)nrights, &count);
    int saved = errno;

    free(data);
    errno = saved;

    return r == 0 ? (ssize_t)count : -1;
}

static ssize_t sendOf(int fd, const struct msghdr* m, int flags) {
    const struct sockaddr* to = m->msg_name;
    int rights[rightsMax];

    if (to && m->msg_namelen >= sizeof(sa_family_t) && to->sa_family == AF_UNIX) {
        ssize_t r = sendTo(fd, m, flags);

        if (r >= 0 || errno != ENOTTY) {
            return r;
        }
    }

    unsigned char* other;
    size_t size;
    int nrights = controlOf(m, rights, &other, &size);

    if (nrights < 0) {
        return -1;
    }

    const struct __kernel_sockio x = {m->msg_name, m->msg_name ? m->msg_namelen : 0, rights, (unsigned)nrights, 0, other, (unsigned)size};
    ssize_t r = __kernel_socksend(fd, m->msg_iov, (unsigned)m->msg_iovlen, flags, &x);

    if (other) {
        int saved = errno;

        free(other);
        errno = saved;
    }

    return r;
}

ssize_t __kernel_send(int fd, const void* buf, size_t n, int flags) {
    const struct iovec io = {(void*)buf, n};

    return __kernel_socksend(fd, &io, 1, flags, NULL);
}

ssize_t __kernel_sendmsg(int fd, const struct msghdr* m, size_t size, size_t iovSize, int flags) {
    sized("sendmsg", size, sizeof(struct msghdr));
    sized("sendmsg", iovSize, sizeof(struct iovec));

    return sendOf(fd, m, flags);
}

ssize_t __kernel_sendto(int fd, const void* buf, size_t n, int flags, const struct sockaddr* a, socklen_t alen) {
    struct iovec io = {(void*)buf, n};
    struct msghdr m = {(void*)a, a ? alen : 0, &io, 1, NULL, 0, 0};

    return sendOf(fd, &m, flags);
}

int __kernel_sendmmsg(int fd, struct mmsghdr* v, size_t size, size_t iovSize, unsigned n, int flags) {
    sized("sendmmsg", size, sizeof(struct mmsghdr));
    sized("sendmmsg", iovSize, sizeof(struct iovec));

    if (fcntl(fd, F_GETFD) < 0) {
        return -1;
    }

    n = n < UIO_MAXIOV ? n : UIO_MAXIOV;

    for (unsigned i = 0; i < n; i++) {
        ssize_t r = sendOf(fd, &v[i].msg_hdr, flags);

        if (r < 0) {
            return i == 0 ? -1 : (int)i;
        }

        v[i].msg_len = (unsigned)r;
    }

    return (int)n;
}

ssize_t __kernel_recv(int fd, void* buf, size_t n, int flags) {
    const struct iovec io = {buf, n};

    return __kernel_sockrecv(fd, &io, 1, flags, NULL);
}

ssize_t __kernel_recvfrom(int fd, void* buf, size_t n, int flags, struct sockaddr* a, socklen_t* alen) {
    const struct iovec io = {buf, n};
    struct __kernel_sockio x = {a, a && alen ? *alen : 0, NULL, 0, 0};
    ssize_t r = __kernel_sockrecv(fd, &io, 1, flags, &x);

    if (r >= 0 && a && alen) {
        *alen = x.alen;
    }

    return r;
}

// The headers of the control a server sent, n bytes at control, that fit
// room whole: their size.
static size_t wholeHeaders(const unsigned char* control, size_t n, size_t room) {
    size_t off = 0;

    while (off + sizeof(struct cmsghdr) <= n) {
        struct cmsghdr c;

        memcpy(&c, control + off, sizeof c);

        if (c.cmsg_len < sizeof c || off + c.cmsg_len > n || off + c.cmsg_len > room) {
            break;
        }

        off += CMSG_ALIGN(c.cmsg_len) < room - off ? CMSG_ALIGN(c.cmsg_len) : room - off;
    }

    return off;
}

// A message received: its sender into the header's name, its control
// into the header's, the rights that came first, one SCM_RIGHTS of as
// many as it has room for, then the server's control after them, the
// headers there is room for, and what the receive says into its flags,
// MSG_CTRUNC of what had no room. The server's control comes to the
// control's start, and moves after the rights, which come seldom with
// it.
static ssize_t recvOf(int fd, struct msghdr* m, int flags) {
    int rights[rightsMax];
    size_t space = m->msg_control ? m->msg_controllen : 0;
    size_t room = space >= CMSG_LEN(0) ? (space - CMSG_LEN(0)) / sizeof(int) : 0;
    struct __kernel_sockio x = {m->msg_name, m->msg_name ? m->msg_namelen : 0, rights, (unsigned)(room < rightsMax ? room : rightsMax), 0,
                                m->msg_control, (unsigned)space};
    ssize_t r = __kernel_sockrecv(fd, m->msg_iov, (unsigned)m->msg_iovlen, flags, &x);

    if (r < 0) {
        return -1;
    }

    if (m->msg_name) {
        m->msg_namelen = x.alen;
    }

    size_t length = x.controllen;

    if (x.nfds > 0) {
        unsigned char* control = m->msg_control;
        size_t head = CMSG_SPACE(x.nfds * sizeof(int));
        size_t kept = head < space ? wholeHeaders(control, length, space - head) : 0;
        struct cmsghdr c = {.cmsg_len = CMSG_LEN(x.nfds * sizeof(int)), .cmsg_level = SOL_SOCKET, .cmsg_type = SCM_RIGHTS};

        if (kept < length) {
            x.flags |= MSG_CTRUNC;
        }

        if (kept > 0) {
            memmove(control + head, control, kept);
        }

        memcpy(control, &c, sizeof c);
        memcpy(CMSG_DATA((struct cmsghdr*)control), rights, x.nfds * sizeof(int));
        length = kept > 0 ? head + kept : (head < space ? head : space);
    }

    m->msg_controllen = length;
    m->msg_flags = (int)x.flags | (flags & MSG_CMSG_CLOEXEC);

    return r;
}

ssize_t __kernel_recvmsg(int fd, struct msghdr* m, size_t size, size_t iovSize, int flags) {
    sized("recvmsg", size, sizeof(struct msghdr));
    sized("recvmsg", iovSize, sizeof(struct iovec));

    return recvOf(fd, m, flags);
}

// A message of recvmmsg's with a time to be there by: the socket is
// waited for until then, and the message taken without waiting. 1 with
// its count in got, 0 when the time came, -1 and errno.
static int recvBy(int fd, struct msghdr* m, int flags, const struct timespec* end, ssize_t* got) {
    for (;;) {
        struct timespec now;
        struct pollfd ready = {fd, POLLIN, 0};

        clock_gettime(CLOCK_MONOTONIC, &now);

        long long left = (end->tv_sec - now.tv_sec) * 1000LL + (end->tv_nsec - now.tv_nsec + 999999) / 1000000;
        int r = poll(&ready, 1, left > 0 ? (left < 0x40000000 ? (int)left : 0x40000000) : 0);

        if (r <= 0) {
            return r;
        }

        *got = recvOf(fd, m, flags | MSG_DONTWAIT);

        if (*got >= 0 || errno != EAGAIN) {
            return *got >= 0 ? 1 : -1;
        }
    }
}

int __kernel_recvmmsg(int fd, struct mmsghdr* v, size_t size, size_t iovSize, unsigned n, int flags, struct timespec* timeout, size_t timeoutSize) {
    struct timespec end = {0, 0};

    sized("recvmmsg", size, sizeof(struct mmsghdr));
    sized("recvmmsg", iovSize, sizeof(struct iovec));

    if (fcntl(fd, F_GETFD) < 0) {
        return -1;
    }

    if (timeout) {
        sized("recvmmsg", timeoutSize, sizeof(struct timespec));

        if (timeout->tv_sec < 0 || timeout->tv_nsec < 0 || timeout->tv_nsec >= 1000000000) {
            errno = EINVAL;

            return -1;
        }

        clock_gettime(CLOCK_MONOTONIC, &end);
        end.tv_sec += timeout->tv_sec + (end.tv_nsec + timeout->tv_nsec) / 1000000000;
        end.tv_nsec = (end.tv_nsec + timeout->tv_nsec) % 1000000000;
    }

    n = n < UIO_MAXIOV ? n : UIO_MAXIOV;

    for (unsigned i = 0; i < n; i++) {
        int mode = (flags & ~MSG_WAITFORONE) | (i > 0 && (flags & MSG_WAITFORONE) ? MSG_DONTWAIT : 0);
        ssize_t got = 0;
        int came = 1;

        if (timeout && !(mode & MSG_DONTWAIT)) {
            came = recvBy(fd, &v[i].msg_hdr, mode, &end, &got);
        } else {
            got = recvOf(fd, &v[i].msg_hdr, mode);
            came = got < 0 ? -1 : 1;
        }

        if (came == 0) {
            return (int)i;
        }

        if (came < 0) {
            return i == 0 ? -1 : (int)i;
        }

        v[i].msg_len = (unsigned)got;
    }

    return (int)n;
}

// QUIC's (netinet/quic.h). A handshake is a ctlHandshake of the socket's,
// which quic answers once the handshake is done: its arg 1 of a server's,
// its body the protocols' length u32, the protocols, then a client's
// server's name; its descriptors the files the program opened, a client's
// authorities, a server's key and certificates. 0, or the negative errno,
// errno too.
static int handshake(int fd, uint32_t server, const char* alpns, const char* name, const int* files, size_t nfiles) {
    uint32_t length = alpns ? (uint32_t)strlen(alpns) : 0;
    struct iovec parts[3] = {{&length, 4}, {(void*)alpns, length}, {(void*)name, name ? strlen(name) : 0}};

    return ofSocket(call(fd, ctlHandshake, server, parts, 3, files, nfiles, NULL, NULL, NULL, 0)) == 0 ? 0 : -errno;
}

// A file of the program's for quic, which it reads: its descriptor, or the
// negative errno.
static int opened(const char* path) {
    int f = open(path, O_RDONLY | O_CLOEXEC);

    return f < 0 ? -errno : f;
}

static int failing(int e) {
    errno = e;

    return -e;
}

int __kernel_quic_client_handshake(int fd, const char* pkey_file, const char* hostname, const char* alpns) {
    if (pkey_file) {
        return failing(EOPNOTSUPP);
    }

    const char* bundle = getenv("SSL_CERT_FILE");
    int ca = opened(bundle && *bundle ? bundle : "/etc/ssl/certs/ca-certificates.crt");

    if (ca < 0) {
        return failing(-ca);
    }

    int r = handshake(fd, 0, alpns, hostname, &ca, 1);

    closeKeeping(ca);

    return r;
}

int __kernel_quic_server_handshake(int fd, const char* pkey_file, const char* cert_file, const char* alpns) {
    if (!pkey_file || !cert_file) {
        return failing(pkey_file ? EOPNOTSUPP : EINVAL);
    }

    int files[2] = {opened(pkey_file), opened(cert_file)};
    int e = files[0] < 0 ? -files[0] : files[1] < 0 ? -files[1] : 0;
    int r = e ? failing(e) : handshake(fd, 1, alpns, NULL, files, 2);

    for (int i = 0; i < 2; i++) {
        if (files[i] >= 0) {
            closeKeeping(files[i]);
        }
    }

    return r;
}

// The flags of a stream's, which QUIC_STREAM_INFO brings, and not the
// message's.
#define STREAM_FLAGS (MSG_QUIC_STREAM_NEW | MSG_QUIC_STREAM_FIN | MSG_QUIC_STREAM_UNI | MSG_QUIC_STREAM_DONTWAIT | MSG_QUIC_STREAM_SNDBLOCK)

ssize_t __kernel_quic_sendmsg(int fd, const void* msg, size_t len, int64_t sid, uint32_t flags) {
    union {
        struct cmsghdr c;
        unsigned char space[CMSG_SPACE(sizeof(struct quic_stream_info))];
    } control;
    struct quic_stream_info info = {sid, flags & STREAM_FLAGS, 0};
    struct iovec io = {(void*)msg, len};
    struct msghdr m = {.msg_iov = &io, .msg_iovlen = 1, .msg_control = &control, .msg_controllen = CMSG_LEN(sizeof info)};

    memset(&control, 0, sizeof control);
    control.c.cmsg_len = CMSG_LEN(sizeof info);
    control.c.cmsg_level = SOL_QUIC;
    control.c.cmsg_type = QUIC_STREAM_INFO;
    memcpy(CMSG_DATA(&control.c), &info, sizeof info);

    return sendOf(fd, &m, (int)(flags & ~STREAM_FLAGS));
}

ssize_t __kernel_quic_recvmsg(int fd, void* msg, size_t len, int64_t* sid, uint32_t* flags) {
    union {
        struct cmsghdr c;
        unsigned char space[CMSG_SPACE(sizeof(struct quic_stream_info))];
    } control;
    struct iovec io = {msg, len};
    struct msghdr m = {.msg_iov = &io, .msg_iovlen = 1, .msg_control = &control, .msg_controllen = sizeof control};
    ssize_t r = recvOf(fd, &m, flags ? (int)*flags : 0);

    if (r < 0) {
        return r;
    }

    if (flags) {
        *flags = (uint32_t)m.msg_flags;
    }

    struct cmsghdr* c = CMSG_FIRSTHDR(&m);

    if (c && c->cmsg_level == SOL_QUIC && c->cmsg_type == QUIC_STREAM_INFO && c->cmsg_len >= CMSG_LEN(sizeof(struct quic_stream_info))) {
        struct quic_stream_info info;

        memcpy(&info, CMSG_DATA(c), sizeof info);

        if (sid) {
            *sid = info.stream_id;
        }

        if (flags) {
            *flags |= info.stream_flags;
        }
    }

    return r;
}
