/*
 * wget's TLS over Mbed TLS (lib/mbedtls): ssl.h's four functions, as
 * wget's gnutls.c and openssl.c are of their libraries, which wget has no
 * one of Mbed TLS's beside (bin/wget/make.py adds this to src/).
 *
 * ssl_init makes the one configuration every connection is of: a client's
 * of TLS 1.2 and 1.3, --secure-protocol's versions, the ciphers of
 * --ciphers, Mbed TLS's names of them joined by colons, or of PFS's, the
 * authorities of --ca-certificate and --ca-directory or else the system's,
 * SSL_CERT_FILE's or /etc/ssl/certs/ca-certificates.crt, the revoked of
 * --crl-file, and the client's certificate and key, --certificate's and
 * --private-key's. Its random bytes are a CTR_DRBG's, seeded by the
 * kernel's (lib/mbedtls/random.c).
 *
 * ssl_connect_wget does the handshake on the connected socket, the name of
 * the server its certificate is checked against and its SNI, and puts the
 * connection's reads and writes through TLS (fd_register_transport). The
 * certificate is verified in the handshake, which fails of no failure of
 * it: ssl_check_certificate says what is wrong with it after, as wget's
 * other libraries' do, an ERROR of --check-certificate or a WARNING of
 * --no-check-certificate, and checks --pinnedpubkey's key.
 */

#include "wget.h"

#include <errno.h>
#include <fcntl.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

#include <mbedtls/ctr_drbg.h>
#include <mbedtls/entropy.h>
#include <mbedtls/error.h>
#include <mbedtls/net_sockets.h>
#include <mbedtls/pk.h>
#include <mbedtls/ssl.h>
#include <mbedtls/ssl_ciphersuites.h>
#include <mbedtls/x509_crl.h>
#include <mbedtls/x509_crt.h>
#include <psa/crypto.h>

#include "connect.h"
#include "ssl.h"
#include "utils.h"
#include "xalloc.h"

/* The authorities of the system's, when the program names none. */
#define SYSTEM_AUTHORITIES "/etc/ssl/certs/ca-certificates.crt"

/* A connection's: its TLS, the session a data connection of FTPS's goes
 * on with, the last error of Mbed TLS's, 0 for errno's, and what a peek
 * read before a read takes it. */
struct Connection {
    mbedtls_ssl_context ssl;
    mbedtls_ssl_session session;
    bool hasSession;
    int fd;
    int error;
    char peeked[512];
    int peekedSize;
    char said[160];
};

static bool initialized;
static mbedtls_entropy_context entropy;
static mbedtls_ctr_drbg_context drbg;
static mbedtls_ssl_config config;
static mbedtls_x509_crt authorities;
static mbedtls_x509_crl revoked;
static mbedtls_x509_crt ownCertificate;
static mbedtls_pk_context ownKey;
static int* ciphers;

/* Mbed TLS's error in words, after what failed. */
static void complain(const char* what, int error) {
    char text[160];

    mbedtls_strerror(error, text, sizeof text);
    logprintf(LOG_NOTQUIET, "Mbed TLS: %s: %s\n", what, text);
}

/* --ciphers' names, or PFS's of the list's every one: (EC)DHE's of TLS 1.2
 * and TLS 1.3's, whose every key exchange here is one. The array ends with
 * 0, as Mbed TLS takes it; false of a name it has no cipher of. */
static bool chooseCiphers(void) {
    const int* known = mbedtls_ssl_list_ciphersuites();
    size_t count = 0;

    while (known[count]) {
        ++count;
    }

    ciphers = xcalloc(count + 1, sizeof *ciphers);

    if (!opt.tls_ciphers_string) {
        size_t kept = 0;

        for (size_t i = 0; i < count; ++i) {
            const char* name = mbedtls_ssl_get_ciphersuite_name(known[i]);

            if (strncmp(name, "TLS1-3-", 7) == 0 || strstr(name, "-ECDHE-")) {
                ciphers[kept++] = known[i];
            }
        }

        return true;
    }

    char* names = xstrdup(opt.tls_ciphers_string);
    size_t kept = 0;
    bool knownAll = true;

    for (char* name = strtok(names, ":"); name; name = strtok(NULL, ":")) {
        const int id = mbedtls_ssl_get_ciphersuite_id(name);

        if (id == 0) {
            logprintf(LOG_NOTQUIET, _("Mbed TLS: no cipher %s\n"), quote(name));
            knownAll = false;
        } else if (kept < count) {
            ciphers[kept++] = id;
        }
    }

    xfree(names);

    return knownAll && kept > 0;
}

/* The authorities: the program's, of a file or a directory, else the
 * system's. A file of which some certificates parse and some do not is
 * taken with those that do, as a bundle's of many is. */
static bool loadAuthorities(void) {
    int error;

    if (opt.ca_cert) {
        if ((error = mbedtls_x509_crt_parse_file(&authorities, opt.ca_cert)) < 0) {
            logprintf(LOG_NOTQUIET, _("ERROR: Failed to load CA certificate '%s'\n"), opt.ca_cert);
            complain(opt.ca_cert, error);

            return false;
        }

        logprintf(LOG_VERBOSE, _("Loaded CA certificate '%s'\n"), opt.ca_cert);
    }

    if (opt.ca_directory) {
        if ((error = mbedtls_x509_crt_parse_path(&authorities, opt.ca_directory)) < 0) {
            logprintf(LOG_NOTQUIET, _("ERROR: Failed to open cert directory %s.\n"), quote(opt.ca_directory));
            complain(opt.ca_directory, error);

            return false;
        }
    }

    if (!opt.ca_cert && !opt.ca_directory) {
        const char* bundle = getenv("SSL_CERT_FILE");

        bundle = bundle && *bundle ? bundle : SYSTEM_AUTHORITIES;

        /* With none, no certificate is trusted: the check says so. */
        if ((error = mbedtls_x509_crt_parse_file(&authorities, bundle)) < 0) {
            logprintf(LOG_NOTQUIET, _("WARNING: Failed to load the system's CA certificates '%s'\n"), bundle);
            complain(bundle, error);
        }
    }

    return true;
}

/* The client's certificate and its key, of --certificate and
 * --private-key, either one the file of both when the other is not given;
 * PEM or DER, which Mbed TLS tells by what they are. */
static bool loadOwn(void) {
    const char* certificate = opt.cert_file ? opt.cert_file : opt.private_key;
    const char* key = opt.private_key ? opt.private_key : opt.cert_file;
    int error;

    if (!certificate) {
        return true;
    }

    if ((error = mbedtls_x509_crt_parse_file(&ownCertificate, certificate)) != 0) {
        complain(certificate, error);

        return false;
    }

    if ((error = mbedtls_pk_parse_keyfile(&ownKey, key, NULL, mbedtls_ctr_drbg_random, &drbg)) != 0) {
        complain(key, error);

        return false;
    }

    if ((error = mbedtls_ssl_conf_own_cert(&config, &ownCertificate, &ownKey)) != 0) {
        complain(certificate, error);

        return false;
    }

    return true;
}

bool ssl_init(void) {
    int error;

    if (initialized) {
        return true;
    }

    if (psa_crypto_init() != PSA_SUCCESS) {
        logprintf(LOG_NOTQUIET, _("Mbed TLS: PSA's cryptography did not start\n"));

        return false;
    }

    mbedtls_entropy_init(&entropy);
    mbedtls_ctr_drbg_init(&drbg);
    mbedtls_ssl_config_init(&config);
    mbedtls_x509_crt_init(&authorities);
    mbedtls_x509_crl_init(&revoked);
    mbedtls_x509_crt_init(&ownCertificate);
    mbedtls_pk_init(&ownKey);
    initialized = true;

    if ((error = mbedtls_ctr_drbg_seed(&drbg, mbedtls_entropy_func, &entropy, (const unsigned char*)"wget", 4)) != 0) {
        complain("random bytes", error);
        ssl_cleanup();

        return false;
    }

    if ((error = mbedtls_ssl_config_defaults(&config, MBEDTLS_SSL_IS_CLIENT, MBEDTLS_SSL_TRANSPORT_STREAM, MBEDTLS_SSL_PRESET_DEFAULT)) != 0) {
        complain("configuration", error);
        ssl_cleanup();

        return false;
    }

    mbedtls_ssl_conf_rng(&config, mbedtls_ctr_drbg_random, &drbg);
    /* A certificate that fails fails no handshake: ssl_check_certificate
     * tells of it and decides. */
    mbedtls_ssl_conf_authmode(&config, MBEDTLS_SSL_VERIFY_OPTIONAL);

    /* Mbed TLS has TLS 1.2 and 1.3: a version of wget's is the least it
     * takes, as with GnuTLS, TLS 1.2 for those older; SSL none. */
    switch (opt.secure_protocol) {
        case secure_protocol_sslv2:
        case secure_protocol_sslv3:
            logprintf(LOG_NOTQUIET, _("Mbed TLS: %s is not supported\n"), quote(opt.secure_protocol_name));
            ssl_cleanup();

            return false;
        case secure_protocol_tlsv1_3:
            mbedtls_ssl_conf_min_tls_version(&config, MBEDTLS_SSL_VERSION_TLS1_3);
            break;
        default:
            mbedtls_ssl_conf_min_tls_version(&config, MBEDTLS_SSL_VERSION_TLS1_2);
            break;
    }

    mbedtls_ssl_conf_max_tls_version(&config, MBEDTLS_SSL_VERSION_TLS1_3);

    if (opt.tls_ciphers_string || opt.secure_protocol == secure_protocol_pfs) {
        if (!chooseCiphers()) {
            ssl_cleanup();

            return false;
        }

        mbedtls_ssl_conf_ciphersuites(&config, ciphers);
    }

    if (!loadAuthorities() || !loadOwn()) {
        ssl_cleanup();

        return false;
    }

    if (opt.crl_file) {
        if ((error = mbedtls_x509_crl_parse_file(&revoked, opt.crl_file)) != 0) {
            logprintf(LOG_NOTQUIET, _("ERROR: Failed to load CRL file '%s': (%d)\n"), opt.crl_file, error);
            ssl_cleanup();

            return false;
        }

        logprintf(LOG_VERBOSE, _("Loaded CRL file '%s'\n"), opt.crl_file);
    }

    mbedtls_ssl_conf_ca_chain(&config, &authorities, opt.crl_file ? &revoked : NULL);

    return true;
}

void ssl_cleanup(void) {
    if (!initialized) {
        return;
    }

    mbedtls_pk_free(&ownKey);
    mbedtls_x509_crt_free(&ownCertificate);
    mbedtls_x509_crl_free(&revoked);
    mbedtls_x509_crt_free(&authorities);
    mbedtls_ssl_config_free(&config);
    mbedtls_ctr_drbg_free(&drbg);
    mbedtls_entropy_free(&entropy);
    xfree(ciphers);
    initialized = false;
}

/* The socket's bytes, which TLS's records are, the socket's own mode
 * blocking or not: Mbed TLS's WANT_ of a socket that would block. */
static int sent(void* context, const unsigned char* bytes, size_t size) {
    const int fd = *(const int*)context;
    ssize_t n;

    do {
        n = send(fd, bytes, size, MSG_NOSIGNAL);
    } while (n < 0 && errno == EINTR);

    if (n >= 0) {
        return (int)n;
    }

    if (errno == EAGAIN || errno == EWOULDBLOCK) {
        return MBEDTLS_ERR_SSL_WANT_WRITE;
    }

    return errno == EPIPE || errno == ECONNRESET ? MBEDTLS_ERR_NET_CONN_RESET : MBEDTLS_ERR_NET_SEND_FAILED;
}

static int received(void* context, unsigned char* bytes, size_t size) {
    const int fd = *(const int*)context;
    ssize_t n;

    do {
        n = recv(fd, bytes, size, 0);
    } while (n < 0 && errno == EINTR);

    if (n >= 0) {
        return (int)n;
    }

    if (errno == EAGAIN || errno == EWOULDBLOCK) {
        return MBEDTLS_ERR_SSL_WANT_READ;
    }

    return errno == ECONNRESET ? MBEDTLS_ERR_NET_CONN_RESET : MBEDTLS_ERR_NET_RECV_FAILED;
}

/* Whether a read finds bytes without the socket's: TLS's decrypted, or a
 * record it has whole. */
static bool pending(struct Connection* c) {
    return mbedtls_ssl_get_bytes_avail(&c->ssl) > 0 || mbedtls_ssl_check_pending(&c->ssl);
}

/* A read of at most size bytes: their count, 0 at the end, a close_notify
 * or the socket's, or -1, of Mbed TLS's error, or errno ETIMEDOUT of
 * waiting timeout seconds, -1 for --read-timeout's, for bytes that do not
 * come. */
static int readWaiting(struct Connection* c, char* bytes, int size, double timeout) {
    if (timeout == -1) {
        timeout = opt.read_timeout;
    }

    for (;;) {
        if (timeout && !pending(c)) {
            const int ready = select_fd(c->fd, timeout, WAIT_FOR_READ);

            if (ready <= 0) {
                if (ready == 0) {
                    errno = ETIMEDOUT;
                }

                c->error = 0;

                return -1;
            }
        }

        const int n = mbedtls_ssl_read(&c->ssl, (unsigned char*)bytes, (size_t)size);

        if (n >= 0) {
            return n;
        }

        switch (n) {
            case MBEDTLS_ERR_SSL_PEER_CLOSE_NOTIFY:
            case MBEDTLS_ERR_SSL_CONN_EOF:
                return 0;
            case MBEDTLS_ERR_SSL_WANT_READ:
            case MBEDTLS_ERR_SSL_WANT_WRITE:
            case MBEDTLS_ERR_SSL_RECEIVED_NEW_SESSION_TICKET:
                continue;
            default:
                c->error = n;

                return -1;
        }
    }
}

static int readTls(int fd, char* bytes, int size, void* context, double timeout) {
    struct Connection* c = context;

    (void)fd;

    if (c->peekedSize) {
        const int n = MIN(size, c->peekedSize);

        memcpy(bytes, c->peeked, (size_t)n);
        c->peekedSize -= n;
        memmove(c->peeked, c->peeked + n, (size_t)c->peekedSize);

        return n;
    }

    return readWaiting(c, bytes, size, timeout);
}

static int writeTls(int fd, char* bytes, int size, void* context) {
    struct Connection* c = context;
    int n;

    (void)fd;

    do {
        n = mbedtls_ssl_write(&c->ssl, (const unsigned char*)bytes, (size_t)size);
    } while (n == MBEDTLS_ERR_SSL_WANT_READ || n == MBEDTLS_ERR_SSL_WANT_WRITE);

    if (n < 0) {
        c->error = n;

        return -1;
    }

    return n;
}

static int pollTls(int fd, double timeout, int waitFor, void* context) {
    struct Connection* c = context;

    if ((waitFor & WAIT_FOR_READ) && (c->peekedSize || pending(c))) {
        return 1;
    }

    return select_fd(fd, timeout == -1 ? opt.read_timeout : timeout, waitFor);
}

/* What a read would take, left for it: of the peeked first, then what TLS
 * gives, as much as the peek's room holds. */
static int peekTls(int fd, char* bytes, int size, void* context, double timeout) {
    struct Connection* c = context;

    (void)fd;

    if (c->peekedSize) {
        const int n = MIN(size, c->peekedSize);

        memcpy(bytes, c->peeked, (size_t)n);

        return n;
    }

    const int n = readWaiting(c, bytes, MIN(size, (int)sizeof c->peeked), timeout);

    if (n > 0) {
        memcpy(c->peeked, bytes, (size_t)n);
        c->peekedSize = n;
    }

    return n;
}

static const char* errorTls(int fd, void* context) {
    struct Connection* c = context;

    (void)fd;

    if (c->error == 0) {
        return NULL;
    }

    mbedtls_strerror(c->error, c->said, sizeof c->said);

    return c->said;
}

static void closeTls(int fd, void* context) {
    struct Connection* c = context;

    mbedtls_ssl_close_notify(&c->ssl);
    mbedtls_ssl_session_free(&c->session);
    mbedtls_ssl_free(&c->ssl);
    xfree(c);
    close(fd);
}

static struct transport_implementation transport = {readTls, writeTls, pollTls, peekTls, errorTls, closeTls};

/* The handshake: 0, or Mbed TLS's error, -1 of a wait that timed out or
 * failed. With --read-timeout, the socket does not block meanwhile, and
 * each wait for it is that long at most; with none, it blocks. */
static int handshake(struct Connection* c) {
    int error;

    if (!opt.read_timeout) {
        do {
            error = mbedtls_ssl_handshake(&c->ssl);
        } while (error == MBEDTLS_ERR_SSL_WANT_READ || error == MBEDTLS_ERR_SSL_WANT_WRITE);

        return error;
    }

    const int flags = fcntl(c->fd, F_GETFL);

    if (flags < 0 || fcntl(c->fd, F_SETFL, flags | O_NONBLOCK) < 0) {
        return MBEDTLS_ERR_NET_SEND_FAILED;
    }

    while ((error = mbedtls_ssl_handshake(&c->ssl)) == MBEDTLS_ERR_SSL_WANT_READ || error == MBEDTLS_ERR_SSL_WANT_WRITE) {
        const int ready = select_fd(c->fd, opt.read_timeout, error == MBEDTLS_ERR_SSL_WANT_READ ? WAIT_FOR_READ : WAIT_FOR_WRITE);

        if (ready <= 0) {
            if (ready == 0) {
                errno = ETIMEDOUT;
            }

            error = -1;
            break;
        }
    }

    fcntl(c->fd, F_SETFL, flags);

    return error;
}

/* A name's of SNI and of the certificate: the host's but its dots at the
 * end, which RFC 6066's name has none of. */
static char* serverName(const char* host) {
    char* name = xstrdup(host);
    size_t length = strlen(name);

    while (length && name[length - 1] == '.') {
        name[--length] = 0;
    }

    return name;
}

bool ssl_connect_wget(int fd, const char* hostname, int* continue_session) {
    struct Connection* c = xnew0(struct Connection);
    char* name = serverName(hostname);
    int error;

    c->fd = fd;
    mbedtls_ssl_init(&c->ssl);
    mbedtls_ssl_session_init(&c->session);

    if ((error = mbedtls_ssl_setup(&c->ssl, &config)) != 0 || (error = mbedtls_ssl_set_hostname(&c->ssl, name)) != 0) {
        complain("connection", error);
        goto failed;
    }

    mbedtls_ssl_set_bio(&c->ssl, &c->fd, sent, received, NULL);

    /* A data connection of FTPS's goes on with its control connection's
     * session, which a server may ask for. */
    if (continue_session) {
        struct Connection* control = fd_transport_context(*continue_session);

        if (control && control->hasSession && (error = mbedtls_ssl_set_session(&c->ssl, &control->session)) != 0) {
            complain("the session of the control connection", error);
            goto failed;
        }
    }

    if ((error = handshake(c)) != 0) {
        if (error == -1) {
            logprintf(LOG_NOTQUIET, "Mbed TLS: %s\n", strerror(errno));
        } else {
            complain("handshake", error);
        }

        goto failed;
    }

    c->hasSession = mbedtls_ssl_get_session(&c->ssl, &c->session) == 0;
    xfree(name);
    fd_register_transport(fd, &transport, c);
    DEBUGP(("Handshake successful; connected socket %d to Mbed TLS's %s\n", fd, mbedtls_ssl_get_version(&c->ssl)));

    return true;

failed:
    mbedtls_ssl_session_free(&c->session);
    mbedtls_ssl_free(&c->ssl);
    xfree(c);
    xfree(name);

    return false;
}

/* Whether the certificate's key is --pinnedpubkey's: its
 * SubjectPublicKeyInfo, DER's, which Mbed TLS writes at the end of the
 * room. */
static bool pinned(const mbedtls_x509_crt* certificate) {
    unsigned char room[2048];
    const int size = mbedtls_pk_write_pubkey_der(&certificate->pk, room, sizeof room);

    return size > 0 && wg_pin_peer_pubkey(opt.pinnedpubkey, (const char*)room + sizeof room - size, (size_t)size);
}

bool ssl_check_certificate(int fd, const char* host) {
    struct Connection* c = fd_transport_context(fd);
    const char* severity = opt.check_cert ? _("ERROR") : _("WARNING");
    bool success = true;
    bool pinSuccess = opt.pinnedpubkey == NULL;

    /* The user explicitly said to not check for the certificate. */
    if (opt.check_cert == CHECK_CERT_QUIET && pinSuccess) {
        return true;
    }

    const mbedtls_x509_crt* certificate = mbedtls_ssl_get_peer_cert(&c->ssl);

    if (!certificate) {
        logprintf(LOG_NOTQUIET, _("%s: No certificate presented by %s.\n"), severity, quotearg_style(escape_quoting_style, host));

        return !pinSuccess ? false : opt.check_cert != CHECK_CERT_ON;
    }

    /* Each failure the verification found, in wget's words, and what is
     * none of them as the chain's not trusted, as is a verification none
     * did, -1. */
    const uint32_t verified = mbedtls_ssl_get_verify_result(&c->ssl);
    const uint32_t told = MBEDTLS_X509_BADCERT_EXPIRED | MBEDTLS_X509_BADCERT_FUTURE | MBEDTLS_X509_BADCERT_REVOKED |
                          MBEDTLS_X509_BADCERT_CN_MISMATCH | MBEDTLS_X509_BADCERT_BAD_MD | MBEDTLS_X509_BADCERT_BAD_PK |
                          MBEDTLS_X509_BADCERT_BAD_KEY;
    const uint32_t flags = verified == (uint32_t)-1 ? ~told : verified;

    if (flags & ~told) {
        logprintf(LOG_NOTQUIET, _("%s: The certificate of %s is not trusted.\n"), severity, quote(host));
        success = false;
    }

    if (flags & told & MBEDTLS_X509_BADCERT_EXPIRED) {
        logprintf(LOG_NOTQUIET, _("%s: The certificate of %s has expired.\n"), severity, quote(host));
        success = false;
    }

    if (flags & told & MBEDTLS_X509_BADCERT_FUTURE) {
        logprintf(LOG_NOTQUIET, _("%s: The certificate of %s is not yet activated.\n"), severity, quote(host));
        success = false;
    }

    if (flags & told & MBEDTLS_X509_BADCERT_REVOKED) {
        logprintf(LOG_NOTQUIET, _("%s: The certificate of %s has been revoked.\n"), severity, quote(host));
        success = false;
    }

    if (flags & told & (MBEDTLS_X509_BADCERT_BAD_MD | MBEDTLS_X509_BADCERT_BAD_PK | MBEDTLS_X509_BADCERT_BAD_KEY)) {
        logprintf(LOG_NOTQUIET, _("%s: The certificate of %s was signed using an insecure algorithm.\n"), severity, quote(host));
        success = false;
    }

    if (flags & told & MBEDTLS_X509_BADCERT_CN_MISMATCH) {
        logprintf(LOG_NOTQUIET, _("%s: The certificate's owner does not match hostname %s\n"), severity, quote(host));
        success = false;
    }

    if (opt.pinnedpubkey) {
        pinSuccess = pinned(certificate);

        if (!pinSuccess) {
            logprintf(LOG_ALWAYS, _("The public key does not match pinned public key!\n"));
            success = false;
        }
    }

    /* never return true if pinsuccess fails */
    return !pinSuccess ? false : (opt.check_cert == CHECK_CERT_ON ? success : true);
}
