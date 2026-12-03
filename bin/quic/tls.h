#pragma once

#include <picotls.h>
#include <stddef.h>
#include <stdint.h>

// The TLS of quic's handshakes: picotls's TLS 1.3 (lib/picotls), its
// cryptography Mbed TLS's (lib/mbedtls), and the certificates Mbed TLS's
// too, parsed and verified by its own parsers: picotls's backend of Mbed
// TLS's verifies none, and parses a key by its own hand. A context is one
// connection's, of the files its program opened and gave with its
// handshake: a client's authorities, a server's key and certificates.

// Starts PSA's cryptography, which the contexts' is: false of none.
bool tlsStart();

// The protocols of a handshake, ALPN's: the program's list, a comma
// between two, as picotls takes them, each a part of text, which keeps
// them.
struct Protocols {
    char text[256];
    ptls_iovec_t list[16];
    size_t count;
};

// The protocols of a list of the program's, size bytes at text, into out,
// as libquic reads one: false of a list that is too long or has too many.
bool protocolsOf(const char* text, size_t size, Protocols& out);

struct Tls;

// A client's context: the server's certificates verified by the
// authorities of a file's bytes, PEM's, and by the name its client hello
// says, when it says one (ptls_set_server_name). Null, and the errno in
// error, of authorities none of which parses, EINVAL, or of no memory.
Tls* clientTls(const unsigned char* authorities, size_t size, int& error);

// A server's context: its key and its certificates, PEM's, the first the
// key's, and the protocols it takes, in the order it prefers them, a
// client's of none taken; none, any. Null, and the errno in error, of a
// key or certificates that do not parse or do not match, EINVAL, or of no
// memory.
Tls* serverTls(const unsigned char* key, size_t keySize, const unsigned char* certificates, size_t certificatesSize,
               const Protocols& protocols, int& error);

ptls_context_t* contextOf(Tls* t);

// Whether the context's handshake failed for the peer's certificate,
// which its verification rejected.
bool rejected(const Tls* t);

void tlsFree(Tls* t);
