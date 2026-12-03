#include <bin/quic/tls.h>

#include <errno.h>
#include <mbedtls/ecp.h>
#include <mbedtls/error.h>
#include <mbedtls/md.h>
#include <mbedtls/pk.h>
#include <mbedtls/x509_crt.h>
#include <ngtcp2/ngtcp2_crypto_picotls.h>
#include <picotls/mbedtls.h>
#include <psa/crypto.h>
#include <stddef.h>
#include <stdlib.h>
#include <string.h>
#include <sys/random.h>

struct Tls {
    ptls_context_t context;
    ptls_verify_certificate_t verify; // a client's
    ptls_sign_certificate_t sign;     // a server's
    ptls_on_client_hello_t hello;     // a server's
    mbedtls_x509_crt authorities;     // a client's
    mbedtls_pk_context key;           // a server's
    ptls_iovec_t* certificates;       // a server's, DER's
    size_t certificateCount;
    Protocols protocols; // a server's
    bool rejected;
};

namespace {
    ptls_key_exchange_algorithm_t* exchanges[] = {&ptls_mbedtls_x25519, &ptls_mbedtls_secp256r1, nullptr};

    // ChaCha20 first, a server's choice too: WebAssembly has no AES of
    // the machine's, and Mbed TLS's AES and GHASH look up tables, whose
    // times tell of a key; the keys of QUIC's Initial packets, AES's, are
    // nobody's secret.
    ptls_cipher_suite_t* suites[] = {&ptls_mbedtls_chacha20poly1305sha256, &ptls_mbedtls_aes128gcmsha256, &ptls_mbedtls_aes256gcmsha384,
                                     nullptr};

    // The schemes of a server's signature a client verifies: ECDSA's on
    // the three curves and RSA's PSS, TLS 1.3's but Ed25519's, which Mbed
    // TLS has not.
    const uint16_t verifiable[] = {PTLS_SIGNATURE_ECDSA_SECP256R1_SHA256, PTLS_SIGNATURE_ECDSA_SECP384R1_SHA384,
                                   PTLS_SIGNATURE_ECDSA_SECP521R1_SHA512, PTLS_SIGNATURE_RSA_PSS_RSAE_SHA256,
                                   PTLS_SIGNATURE_RSA_PSS_RSAE_SHA384,    PTLS_SIGNATURE_RSA_PSS_RSAE_SHA512,
                                   UINT16_MAX};

    int randomBytes(void*, unsigned char* out, size_t n) {
        for (size_t got = 0; got < n;) {
            const ssize_t k = getrandom(out + got, n - got, 0);
            if (k < 0) {
                if (errno == EINTR) {
                    continue;
                }
                return MBEDTLS_ERR_ERROR_GENERIC_ERROR;
            }
            got += size_t(k);
        }
        return 0;
    }

    template <typename T>
    Tls* owner(T* member, size_t offset) {
        return reinterpret_cast<Tls*>(reinterpret_cast<char*>(member) - offset);
    }

    // A scheme's hash, and the key it signs with: RSA's, or EC's on the
    // curve, MBEDTLS_ECP_DP_NONE of RSA's. MBEDTLS_MD_NONE of a scheme
    // that is not ours.
    struct Scheme {
        mbedtls_md_type_t md;
        mbedtls_ecp_group_id curve;
        bool rsa;
    };

    Scheme schemeOf(uint16_t algo) {
        switch (algo) {
            case PTLS_SIGNATURE_ECDSA_SECP256R1_SHA256:
                return {MBEDTLS_MD_SHA256, MBEDTLS_ECP_DP_SECP256R1, false};
            case PTLS_SIGNATURE_ECDSA_SECP384R1_SHA384:
                return {MBEDTLS_MD_SHA384, MBEDTLS_ECP_DP_SECP384R1, false};
            case PTLS_SIGNATURE_ECDSA_SECP521R1_SHA512:
                return {MBEDTLS_MD_SHA512, MBEDTLS_ECP_DP_SECP521R1, false};
            case PTLS_SIGNATURE_RSA_PSS_RSAE_SHA256:
                return {MBEDTLS_MD_SHA256, MBEDTLS_ECP_DP_NONE, true};
            case PTLS_SIGNATURE_RSA_PSS_RSAE_SHA384:
                return {MBEDTLS_MD_SHA384, MBEDTLS_ECP_DP_NONE, true};
            case PTLS_SIGNATURE_RSA_PSS_RSAE_SHA512:
                return {MBEDTLS_MD_SHA512, MBEDTLS_ECP_DP_NONE, true};
            default:
                return {MBEDTLS_MD_NONE, MBEDTLS_ECP_DP_NONE, false};
        }
    }

    // Whether a key signs by a scheme: an RSA key by PSS's, an EC key on
    // the scheme's curve by its ECDSA.
    bool signsBy(mbedtls_pk_context& key, const Scheme& s) {
        if (s.md == MBEDTLS_MD_NONE) {
            return false;
        }
        if (s.rsa) {
            return mbedtls_pk_get_type(&key) == MBEDTLS_PK_RSA;
        }
        return mbedtls_pk_can_do(&key, MBEDTLS_PK_ECDSA) && mbedtls_ecp_keypair_get_group_id(mbedtls_pk_ec(key)) == s.curve;
    }

    // A hash of data by md into out: its length, 0 of a failure.
    size_t hashOf(mbedtls_md_type_t md, ptls_iovec_t data, unsigned char* out) {
        const mbedtls_md_info_t* info = mbedtls_md_info_from_type(md);
        if (!info || mbedtls_md(info, data.base, data.len, out) != 0) {
            return 0;
        }
        return mbedtls_md_get_size(info);
    }

    // The server's certificates a client verified, kept for the signature
    // of its handshake, CertificateVerify's, by the first's key.
    struct Peer {
        mbedtls_x509_crt chain;
    };

    int verifySignature(void* data, uint16_t algo, ptls_iovec_t content, ptls_iovec_t signature) {
        auto* peer = static_cast<Peer*>(data);
        int r = PTLS_ALERT_DECRYPT_ERROR;
        // picotls calls with no content to let go of what is kept.
        if (content.base) {
            const Scheme s = schemeOf(algo);
            unsigned char hash[MBEDTLS_MD_MAX_SIZE];
            const size_t length = signsBy(peer->chain.pk, s) ? hashOf(s.md, content, hash) : 0;
            if (length == 0) {
                r = PTLS_ALERT_ILLEGAL_PARAMETER;
            } else if (s.rsa) {
                // TLS 1.3's PSS: MGF1 of the same hash, a salt of its size.
                const mbedtls_pk_rsassa_pss_options options{s.md, int(length)};
                r = mbedtls_pk_verify_ext(MBEDTLS_PK_RSASSA_PSS, &options, &peer->chain.pk, s.md, hash, length, signature.base,
                                          signature.len) == 0
                        ? 0
                        : PTLS_ALERT_DECRYPT_ERROR;
            } else {
                r = mbedtls_pk_verify(&peer->chain.pk, s.md, hash, length, signature.base, signature.len) == 0 ? 0
                                                                                                               : PTLS_ALERT_DECRYPT_ERROR;
            }
        }
        mbedtls_x509_crt_free(&peer->chain);
        free(peer);
        return r;
    }

    // A client's verification of the server's certificates: a chain to
    // one of its authorities, each valid now, the first of the name the
    // client hello said, when it said one.
    int verifyCertificate(ptls_verify_certificate_t* self, ptls_t*, const char* name,
                          int (**verifySign)(void*, uint16_t, ptls_iovec_t, ptls_iovec_t), void** data, ptls_iovec_t* certs, size_t count) {
        Tls* t = owner(self, offsetof(Tls, verify));
        if (count == 0) {
            t->rejected = true;
            return PTLS_ALERT_BAD_CERTIFICATE;
        }
        auto* peer = static_cast<Peer*>(calloc(1, sizeof(Peer)));
        if (!peer) {
            return PTLS_ERROR_NO_MEMORY;
        }
        mbedtls_x509_crt_init(&peer->chain);
        int r = 0;
        for (size_t i = 0; i < count && r == 0; ++i) {
            if (mbedtls_x509_crt_parse_der(&peer->chain, certs[i].base, certs[i].len) != 0) {
                r = PTLS_ALERT_BAD_CERTIFICATE;
            }
        }
        uint32_t flags = 0;
        if (r == 0 && mbedtls_x509_crt_verify(&peer->chain, &t->authorities, nullptr, name, &flags, nullptr, nullptr) != 0) {
            r = (flags & MBEDTLS_X509_BADCERT_EXPIRED) != 0      ? PTLS_ALERT_CERTIFICATE_EXPIRED
                : (flags & MBEDTLS_X509_BADCERT_NOT_TRUSTED) != 0 ? PTLS_ALERT_UNKNOWN_CA
                                                                   : PTLS_ALERT_BAD_CERTIFICATE;
        }
        if (r != 0) {
            t->rejected = true;
            mbedtls_x509_crt_free(&peer->chain);
            free(peer);
            return r;
        }
        *verifySign = verifySignature;
        *data = peer;
        return 0;
    }

    // A server's signature of its handshake: by the first scheme of the
    // client's its key signs by.
    int signCertificate(ptls_sign_certificate_t* self, ptls_t*, ptls_async_job_t**, uint16_t* selected, ptls_buffer_t* output,
                        ptls_iovec_t input, const uint16_t* algorithms, size_t count) {
        Tls* t = owner(self, offsetof(Tls, sign));
        for (size_t i = 0; i < count; ++i) {
            const Scheme s = schemeOf(algorithms[i]);
            if (!signsBy(t->key, s)) {
                continue;
            }
            unsigned char hash[MBEDTLS_MD_MAX_SIZE];
            unsigned char signature[MBEDTLS_PK_SIGNATURE_MAX_SIZE];
            size_t length = hashOf(s.md, input, hash);
            size_t signed_ = 0;
            if (length == 0 ||
                mbedtls_pk_sign_ext(s.rsa ? MBEDTLS_PK_RSASSA_PSS : MBEDTLS_PK_ECDSA, &t->key, s.md, hash, length, signature,
                                    sizeof signature, &signed_, randomBytes, nullptr) != 0) {
                return PTLS_ALERT_INTERNAL_ERROR;
            }
            if (const int r = ptls_buffer_reserve(output, signed_); r != 0) {
                return r;
            }
            memcpy(output->base + output->off, signature, signed_);
            output->off += signed_;
            *selected = algorithms[i];
            return 0;
        }
        return PTLS_ALERT_HANDSHAKE_FAILURE;
    }

    // A server's choice of the protocol: the first of its own the client
    // offers; of none it offers, the handshake's failure; with none of
    // its own, none.
    int helloOf(ptls_on_client_hello_t* self, ptls_t* tls, ptls_on_client_hello_parameters_t* params) {
        Tls* t = owner(self, offsetof(Tls, hello));
        const Protocols& ours = t->protocols;
        if (ours.count == 0) {
            return 0;
        }
        for (size_t i = 0; i < ours.count; ++i) {
            for (size_t j = 0; j < params->negotiated_protocols.count; ++j) {
                const ptls_iovec_t& theirs = params->negotiated_protocols.list[j];
                if (theirs.len == ours.list[i].len && memcmp(theirs.base, ours.list[i].base, theirs.len) == 0) {
                    return ptls_set_negotiated_protocol(tls, reinterpret_cast<const char*>(ours.list[i].base), ours.list[i].len);
                }
            }
        }
        return PTLS_ALERT_NO_APPLICATION_PROTOCOL;
    }

    // A context of the suites and exchanges every handshake has.
    Tls* made() {
        auto* t = static_cast<Tls*>(calloc(1, sizeof(Tls)));
        if (!t) {
            return nullptr;
        }
        t->context.random_bytes = ptls_mbedtls_random_bytes;
        t->context.get_time = &ptls_get_time;
        t->context.key_exchanges = exchanges;
        t->context.cipher_suites = suites;
        t->context.server_cipher_preference = 1;
        mbedtls_x509_crt_init(&t->authorities);
        mbedtls_pk_init(&t->key);
        return t;
    }

    // PEM's text as Mbed TLS parses it: its bytes and a NUL after them,
    // of malloc's.
    unsigned char* pemOf(const unsigned char* bytes, size_t size) {
        auto* text = static_cast<unsigned char*>(malloc(size + 1));
        if (text) {
            memcpy(text, bytes, size);
            text[size] = 0;
        }
        return text;
    }
}

bool tlsStart() {
    return psa_crypto_init() == PSA_SUCCESS;
}

bool protocolsOf(const char* text, size_t size, Protocols& out) {
    out.count = 0;
    if (size >= sizeof out.text) {
        return false;
    }
    memcpy(out.text, text, size);
    out.text[size] = 0;
    // As libquic reads them: the spaces before a name are none of it, and
    // an empty one is none.
    for (size_t at = 0; at < size;) {
        while (at < size && out.text[at] == ' ') {
            ++at;
        }
        size_t end = at;
        while (end < size && out.text[end] != ',') {
            ++end;
        }
        if (end > at) {
            if (out.count == sizeof out.list / sizeof out.list[0]) {
                return false;
            }
            out.list[out.count++] = {reinterpret_cast<uint8_t*>(out.text + at), end - at};
        }
        at = end + 1;
    }
    return true;
}

Tls* clientTls(const unsigned char* authorities, size_t size, int& error) {
    Tls* t = made();
    unsigned char* pem = t ? pemOf(authorities, size) : nullptr;
    if (!pem) {
        tlsFree(t);
        error = ENOMEM;
        return nullptr;
    }
    // Some of a bundle's may be of what Mbed TLS cannot read: those it
    // can are the authorities.
    const int parsed = mbedtls_x509_crt_parse(&t->authorities, pem, size + 1);
    free(pem);
    if (parsed < 0 || t->authorities.raw.len == 0) {
        tlsFree(t);
        error = EINVAL;
        return nullptr;
    }
    t->verify = {verifyCertificate, verifiable};
    t->context.verify_certificate = &t->verify;
    if (ngtcp2_crypto_picotls_configure_client_context(&t->context) != 0) {
        tlsFree(t);
        error = ENOMEM;
        return nullptr;
    }
    return t;
}

Tls* serverTls(const unsigned char* key, size_t keySize, const unsigned char* certificates, size_t certificatesSize,
               const Protocols& protocols, int& error) {
    Tls* t = made();
    unsigned char* keyPem = t ? pemOf(key, keySize) : nullptr;
    unsigned char* certificatesPem = keyPem ? pemOf(certificates, certificatesSize) : nullptr;
    if (!certificatesPem) {
        free(keyPem);
        tlsFree(t);
        error = ENOMEM;
        return nullptr;
    }
    mbedtls_x509_crt chain;
    mbedtls_x509_crt_init(&chain);
    error = 0;
    if (mbedtls_pk_parse_key(&t->key, keyPem, keySize + 1, nullptr, 0, randomBytes, nullptr) != 0 ||
        mbedtls_x509_crt_parse(&chain, certificatesPem, certificatesSize + 1) != 0 ||
        mbedtls_pk_check_pair(&chain.pk, &t->key, randomBytes, nullptr) != 0) {
        error = EINVAL;
    }
    mbedtls_platform_zeroize(keyPem, keySize);
    free(keyPem);
    free(certificatesPem);
    size_t count = 0;
    for (const mbedtls_x509_crt* c = &chain; error == 0 && c && c->raw.len; c = c->next) {
        ++count;
    }
    t->certificates = error == 0 ? static_cast<ptls_iovec_t*>(calloc(count, sizeof(ptls_iovec_t))) : nullptr;
    if (error == 0 && !t->certificates) {
        error = ENOMEM;
    }
    for (const mbedtls_x509_crt* c = &chain; error == 0 && c && c->raw.len; c = c->next) {
        auto* der = static_cast<uint8_t*>(malloc(c->raw.len));
        if (!der) {
            error = ENOMEM;
            break;
        }
        memcpy(der, c->raw.p, c->raw.len);
        t->certificates[t->certificateCount++] = {der, c->raw.len};
    }
    mbedtls_x509_crt_free(&chain);
    if (error != 0) {
        tlsFree(t);
        return nullptr;
    }
    t->protocols = protocols;
    for (size_t i = 0; i < t->protocols.count; ++i) {
        // The list's parts are of its own text, which moved with it.
        t->protocols.list[i].base = reinterpret_cast<uint8_t*>(t->protocols.text) +
                                    (protocols.list[i].base - reinterpret_cast<const uint8_t*>(protocols.text));
    }
    t->context.certificates.list = t->certificates;
    t->context.certificates.count = t->certificateCount;
    t->sign = {signCertificate};
    t->context.sign_certificate = &t->sign;
    t->hello = {helloOf};
    t->context.on_client_hello = &t->hello;
    if (ngtcp2_crypto_picotls_configure_server_context(&t->context) != 0) {
        tlsFree(t);
        error = ENOMEM;
        return nullptr;
    }
    return t;
}

ptls_context_t* contextOf(Tls* t) {
    return &t->context;
}

bool rejected(const Tls* t) {
    return t->rejected;
}

void tlsFree(Tls* t) {
    if (!t) {
        return;
    }
    mbedtls_x509_crt_free(&t->authorities);
    mbedtls_pk_free(&t->key);
    for (size_t i = 0; i < t->certificateCount; ++i) {
        free(t->certificates[i].base);
    }
    free(t->certificates);
    free(t);
}
