#pragma once

#include <__base.h>
#include <linux/quic.h>
#include <stdint.h>
#include <sys/socket.h>
#include <sys/types.h>

/*
 * libquic's functions of QUIC's sockets (linux/quic.h), lib/c's (lib/libc's
 * sockets.c): the handshake of a socket, which quic does (bin/quic), each a
 * call that waits for its end; and a stream's message sent or received with
 * its id and its flags in QUIC_STREAM_INFO. A handshake is 0, or the
 * negative errno, which errno is too.
 *
 * quic_client_handshake is of a socket connected to its server: hostname is
 * the name its certificate must have, and the name the client hello says,
 * none of a null; the certificate is verified by the authorities of the
 * file SSL_CERT_FILE names, or of /etc/ssl/certs/ca-certificates.crt, which
 * the program opens itself. quic_server_handshake is of a socket accept
 * gave: pkey_file and cert_file are the server's key and its certificates,
 * in PEM, which the program opens itself too. alpns is a list of the
 * application protocols, a comma between two, null for none. libquic's
 * keys of PSK, a pkey_file of a client's or a server's with no cert_file,
 * are EOPNOTSUPP, as are its functions of GnuTLS's sessions, which are not
 * here.
 */

__BEGIN_DECLS

int quic_client_handshake(int sockfd, const char* pkey_file, const char* hostname, const char* alpns);
int quic_server_handshake(int sockfd, const char* pkey_file, const char* cert_file, const char* alpns);

ssize_t quic_sendmsg(int sockfd, const void* msg, size_t len, int64_t sid, uint32_t flags);
ssize_t quic_recvmsg(int sockfd, void* msg, size_t len, int64_t* sid, uint32_t* flags);

__END_DECLS
