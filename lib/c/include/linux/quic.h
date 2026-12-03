#pragma once

#include <__base.h>
#include <stdint.h>

/*
 * QUIC's sockets, as Linux has them (its uapi linux/quic.h, of the API of
 * draft-lxin-quic-socket-apis): socket(AF_INET or AF_INET6, SOCK_DGRAM
 * or SOCK_STREAM, IPPROTO_QUIC) is a socket of quic's (bin/quic), its
 * options SOL_QUIC's, a stream's bytes sent and received with
 * QUIC_STREAM_INFO in the message's control. quic does the handshake
 * itself, so QUIC_HANDSHAKE_INFO and QUIC_SOCKOPT_CRYPTO_SECRET come to
 * no socket here; the rest it serves or refuses as its own says.
 */

#define IPPROTO_QUIC 261
#define SOL_QUIC 288

/* The control of a message's, SOL_QUIC's cmsg_type. */
enum quic_cmsg_type {
    QUIC_STREAM_INFO,
    QUIC_HANDSHAKE_INFO,
};

/* A stream's id's low bits: who opened it and whether it is one way. */
#define QUIC_STREAM_TYPE_SERVER_MASK 0x01
#define QUIC_STREAM_TYPE_UNI_MASK 0x02
#define QUIC_STREAM_TYPE_MASK 0x03

/* A stream's flags, Linux's MSG_ flags it takes the bits of, and those a
 * message's flags say. */
enum quic_msg_flags {
    MSG_QUIC_STREAM_NEW = 0x400,       /* MSG_SYN */
    MSG_QUIC_STREAM_FIN = 0x200,       /* MSG_FIN */
    MSG_QUIC_STREAM_UNI = 0x800,       /* MSG_CONFIRM */
    MSG_QUIC_STREAM_DONTWAIT = 0x80,   /* MSG_EOR */
    MSG_QUIC_STREAM_SNDBLOCK = 0x2000, /* MSG_ERRQUEUE */
    MSG_QUIC_DATAGRAM = 0x1000,        /* MSG_RST */
    MSG_QUIC_NOTIFICATION = 0x8000,    /* MSG_MORE */
};

enum quic_crypto_level {
    QUIC_CRYPTO_APP,
    QUIC_CRYPTO_INITIAL,
    QUIC_CRYPTO_HANDSHAKE,
    QUIC_CRYPTO_EARLY,
    QUIC_CRYPTO_MAX,
};

struct quic_handshake_info {
    uint8_t crypto_level;
};

struct quic_stream_info {
    int64_t stream_id;
    uint32_t stream_flags;
    uint32_t reserved;
};

/* The options, SOL_QUIC's. */
#define QUIC_SOCKOPT_EVENT 0
#define QUIC_SOCKOPT_STREAM_OPEN 1
#define QUIC_SOCKOPT_STREAM_RESET 2
#define QUIC_SOCKOPT_STREAM_STOP_SENDING 3
#define QUIC_SOCKOPT_CONNECTION_ID 4
#define QUIC_SOCKOPT_CONNECTION_CLOSE 5
#define QUIC_SOCKOPT_CONNECTION_MIGRATION 6
#define QUIC_SOCKOPT_KEY_UPDATE 7
#define QUIC_SOCKOPT_TRANSPORT_PARAM 8
#define QUIC_SOCKOPT_CONFIG 9
#define QUIC_SOCKOPT_TOKEN 10
#define QUIC_SOCKOPT_ALPN 11
#define QUIC_SOCKOPT_SESSION_TICKET 12
#define QUIC_SOCKOPT_CRYPTO_SECRET 13
#define QUIC_SOCKOPT_TRANSPORT_PARAM_EXT 14

#define QUIC_VERSION_V1 0x1
#define QUIC_VERSION_V2 0x6b3343cf

struct quic_transport_param {
    uint8_t remote;
    uint8_t disable_active_migration;
    uint8_t grease_quic_bit;
    uint8_t stateless_reset;
    uint8_t disable_1rtt_encryption;
    uint8_t disable_compatible_version;
    uint8_t active_connection_id_limit;
    uint8_t ack_delay_exponent;
    uint16_t max_datagram_frame_size;
    uint16_t max_udp_payload_size;
    uint32_t max_idle_timeout;
    uint32_t max_ack_delay;
    uint16_t max_streams_bidi;
    uint16_t max_streams_uni;
    uint64_t max_data;
    uint64_t max_stream_data_bidi_local;
    uint64_t max_stream_data_bidi_remote;
    uint64_t max_stream_data_uni;
};

struct quic_config {
    uint32_t version;
    uint32_t plpmtud_probe_interval;
    uint32_t initial_smoothed_rtt;
    uint32_t payload_cipher_type;
    uint8_t congestion_control_algo;
    uint8_t validate_peer_address;
    uint8_t stream_data_nodelay;
    uint8_t receive_session_ticket;
    uint8_t certificate_request;
    uint8_t reserved[3];
    uint32_t keepalive_probe_interval;
};

#define QUIC_CRYPTO_SECRET_BUFFER_SIZE 48

struct quic_crypto_secret {
    uint8_t send;
    uint8_t level;
    uint16_t reserved;
    uint32_t type;
    uint8_t secret[QUIC_CRYPTO_SECRET_BUFFER_SIZE];
};

enum quic_cong_algo {
    QUIC_CONG_ALG_RENO,
    QUIC_CONG_ALG_CUBIC,
    QUIC_CONG_ALG_MAX,
};

struct quic_errinfo {
    int64_t stream_id;
    uint32_t errcode;
    uint32_t reserved;
};

struct quic_connection_id_info {
    uint8_t dest;
    uint8_t reserved[3];
    uint32_t active;
    uint32_t prior_to;
};

struct quic_event_option {
    uint8_t type;
    uint8_t on;
};

enum quic_event_type {
    QUIC_EVENT_NONE,
    QUIC_EVENT_STREAM_UPDATE,
    QUIC_EVENT_STREAM_MAX_DATA,
    QUIC_EVENT_STREAM_MAX_STREAM,
    QUIC_EVENT_CONNECTION_ID,
    QUIC_EVENT_CONNECTION_CLOSE,
    QUIC_EVENT_CONNECTION_MIGRATION,
    QUIC_EVENT_KEY_UPDATE,
    QUIC_EVENT_NEW_TOKEN,
    QUIC_EVENT_NEW_SESSION_TICKET,
    QUIC_EVENT_MAX,
};

enum {
    QUIC_STREAM_SEND_STATE_READY,
    QUIC_STREAM_SEND_STATE_SEND,
    QUIC_STREAM_SEND_STATE_SENT,
    QUIC_STREAM_SEND_STATE_RECVD,
    QUIC_STREAM_SEND_STATE_RESET_SENT,
    QUIC_STREAM_SEND_STATE_RESET_RECVD,

    QUIC_STREAM_RECV_STATE_RECV,
    QUIC_STREAM_RECV_STATE_SIZE_KNOWN,
    QUIC_STREAM_RECV_STATE_RECVD,
    QUIC_STREAM_RECV_STATE_READ,
    QUIC_STREAM_RECV_STATE_RESET_RECVD,
    QUIC_STREAM_RECV_STATE_RESET_READ,
};

struct quic_stream_update {
    int64_t id;
    uint8_t state;
    uint8_t reserved[3];
    uint32_t errcode;
    uint64_t finalsz;
};

struct quic_stream_max_data {
    int64_t id;
    uint64_t max_data;
};

#define QUIC_CLOSE_PHRASE_BUFFER_SIZE 64

struct quic_connection_close {
    uint32_t errcode;
    uint32_t frame;
    uint8_t phrase[QUIC_CLOSE_PHRASE_BUFFER_SIZE];
};

union quic_event {
    struct quic_stream_update update;
    struct quic_stream_max_data max_data;
    struct quic_connection_close close;
    struct quic_connection_id_info info;
    uint64_t max_stream;
    uint8_t local_migration;
    uint8_t key_update_phase;
};

enum {
    QUIC_TRANSPORT_ERROR_NONE = 0x00,
    QUIC_TRANSPORT_ERROR_INTERNAL = 0x01,
    QUIC_TRANSPORT_ERROR_CONNECTION_REFUSED = 0x02,
    QUIC_TRANSPORT_ERROR_FLOW_CONTROL = 0x03,
    QUIC_TRANSPORT_ERROR_STREAM_LIMIT = 0x04,
    QUIC_TRANSPORT_ERROR_STREAM_STATE = 0x05,
    QUIC_TRANSPORT_ERROR_FINAL_SIZE = 0x06,
    QUIC_TRANSPORT_ERROR_FRAME_ENCODING = 0x07,
    QUIC_TRANSPORT_ERROR_TRANSPORT_PARAM = 0x08,
    QUIC_TRANSPORT_ERROR_CONNECTION_ID_LIMIT = 0x09,
    QUIC_TRANSPORT_ERROR_PROTOCOL_VIOLATION = 0x0a,
    QUIC_TRANSPORT_ERROR_INVALID_TOKEN = 0x0b,
    QUIC_TRANSPORT_ERROR_APPLICATION = 0x0c,
    QUIC_TRANSPORT_ERROR_CRYPTO_BUF_EXCEEDED = 0x0d,
    QUIC_TRANSPORT_ERROR_KEY_UPDATE = 0x0e,
    QUIC_TRANSPORT_ERROR_AEAD_LIMIT_REACHED = 0x0f,
    QUIC_TRANSPORT_ERROR_NO_VIABLE_PATH = 0x10,
    QUIC_TRANSPORT_ERROR_VERSION_NEGOTIATION = 0x11,
    QUIC_TRANSPORT_ERROR_CRYPTO = 0x0100,
};
