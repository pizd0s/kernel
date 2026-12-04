/***************************************************************************
 *                                  _   _ ____  _
 *  Project                     ___| | | |  _ \| |
 *                             / __| | | | |_) | |
 *                            | (__| |_| |  _ <| |___
 *                             \___|\___/|_| \_\_____|
 *
 * Copyright (C) Daniel Stenberg, <daniel@haxx.se>, et al.
 *
 * This software is licensed as described in the file COPYING, which
 * you should have received as part of this distribution. The terms
 * are also available at https://curl.se/docs/copyright.html.
 *
 * You may opt to use, copy, modify, merge, publish, distribute and/or sell
 * copies of the Software, and permit persons to whom the Software is
 * furnished to do so, under the terms of the COPYING file.
 *
 * This software is distributed on an "AS IS" basis, WITHOUT WARRANTY OF ANY
 * KIND, either express or implied.
 *
 * SPDX-License-Identifier: curl
 *
 ***************************************************************************/
/*
 * HTTP/3 over the system's QUIC sockets, IPPROTO_QUIC's, quic's
 * (bin/quic), as Linux has them (linux/quic.h): nghttp3's HTTP over the
 * streams of a socket that holds QUIC whole, its handshake too. A filter of
 * curl's ngtcp2 filter's shape (cf-ngtcp2.c), its transport the socket's:
 *
 * - The socket is the UDP filter's below, of IPPROTO_QUIC (TRNSPRT_QUIC's
 *   protocol, bin/curl/make.py), connected and not blocking. Its handshake
 *   is quic_client_handshake's, ALPN h3, the server's name for SNI and the
 *   check; quic verifies the certificate by the authorities of the
 *   connection's CA file, SSL_CERT_FILE's while it reads them, or the
 *   system's. It is EINPROGRESS: the socket is writable once it is done,
 *   SO_ERROR its error. quic always verifies: what turns the check off, a
 *   pinned key, a CA path or blob and a client's certificate are refused,
 *   CURLE_NOT_BUILT_IN, and curl goes on over TCP where it may.
 *
 * - A stream's bytes go out with sendmsg and QUIC_STREAM_INFO, its id and
 *   FIN, and come in with recvmsg, which says the stream of each and its
 *   end; quic keeps what it took until its peer acknowledges it, so
 *   nghttp3 is told its bytes are acknowledged as soon as they are sent.
 *   quic opens a stream of ours by its first send, the next of its kind:
 *   the control stream is 2, QPACK's decoder's 6 and its encoder's 10, the
 *   order nghttp3 writes them in, and a request's the next of 0, 4, 8...
 *
 * - A stream is closed for nghttp3 when its FIN was sent and came, or of
 *   its reset: quic's events (QUIC_SOCKOPT_EVENT) say a stream the server
 *   reset or stopped, and the server's close; nghttp3's resets and stops
 *   are QUIC_SOCKOPT_STREAM_RESET's and _STOP_SENDING's. A connection
 *   closes as its socket does, its application's code H3_NO_ERROR's.
 */
#include "curl_setup.h"

#if !defined(CURL_DISABLE_HTTP) && defined(USE_QUIC_SOCKETS) && \
  defined(USE_NGHTTP3)

#include <nghttp3/nghttp3.h>
#include <netinet/quic.h>
#include <poll.h>

#include "urldata.h"
#include "url.h"
#include "bufq.h"
#include "u32_ptrset.h"
#include "curl_trc.h"
#include "multiif.h"
#include "cfilters.h"
#include "cf-socket.h"
#include "connect.h"
#include "progress.h"
#include "curlx/dynbuf.h"
#include "http1.h"
#include "select.h"
#include "transfer.h"
#include "bufref.h"
#include "vtls/vtls.h"
#include "vtls/vtls_config.h"
#include "vquic/vquic.h"
#include "vquic/vquic_int.h"
#include "vquic/cf-quic.h"

#define H3_STREAM_CHUNK_SIZE   (16 * 1024)
#define H3_STREAM_POOL_SPARES  4
#define H3_STREAM_SEND_CHUNKS  8
#define QS_RECV_SIZE           (64 * 1024)
#define QS_BLOCKED_MAX         64

/* The uni streams of ours, in the order nghttp3 first writes them. */
#define QS_CTRL_STREAM  2
#define QS_QDEC_STREAM  6
#define QS_QENC_STREAM  10

struct h3_stream_ctx {
  int64_t id;                   /* HTTP/3 stream identifier */
  curl_off_t xfer_id;           /* `id` of transfer owning this stream */
  struct bufq sendbuf;          /* h3 request body */
  struct h1_req_parser h1;      /* h1 request parsing */
  uint64_t error3;              /* HTTP/3 stream error code */
  uint64_t close3;              /* the code it closes with, its reset's */
  curl_off_t upload_left;       /* number of request bytes left to upload */
  size_t tx_in_flight_size;     /* sendbuf data given to nghttp3 */
  uint32_t mid;                 /* `mid` of transfer owning this stream */
  int32_t status_code;          /* HTTP status code */
  CURLcode xfer_result;         /* result from xfer_resp_write(_hd) */
  BIT(resp_hds_complete);       /* we have a complete, final response */
  BIT(closed);                  /* TRUE on stream close */
  BIT(reset);                   /* TRUE on stream reset */
  BIT(send_closed);             /* stream is local closed */
  BIT(sent_end);                /* its FIN went, or its sending was reset */
  BIT(recvd_end);               /* its FIN came, or its receiving was reset */
};

struct cf_qs_ctx {
  struct ssl_peer ssl_peer;
  struct cf_call_data call_data;
  nghttp3_conn *h3conn;
  nghttp3_settings h3settings;
  curl_socket_t sock;
  struct curltime started_at;    /* time the handshake started */
  struct curltime handshake_at;  /* time the handshake finished */
  struct bufc_pool stream_bufcp; /* chunk pool for streams */
  struct dynbuf scratch;         /* temp buffer for header construction */
  struct u32_ptrset streams;     /* set of data->mid + h3_stream_ctx */
  int64_t next_bidi;             /* the id of the next request's stream */
  int64_t blocked[QS_BLOCKED_MAX]; /* the streams a send found no room on */
  size_t nblocked;
  unsigned char *recvbuf;
  uint64_t close_code;           /* the server's close's code */
  BIT(initialized);
  BIT(shaking);                  /* the handshake is asked */
  BIT(shutdown_started);
  BIT(closed);                   /* the connection ended */
  BIT(stats_reported);
};

#undef CF_CTX_CALL_DATA
#define CF_CTX_CALL_DATA(cf) ((struct cf_qs_ctx *)(cf)->ctx)->call_data

void Curl_quic_sockets_ver(char *p, size_t len)
{
  const nghttp3_info *ht3 = nghttp3_version(0);
  (void)curl_msnprintf(p, len, "quic nghttp3/%s", ht3->version_str);
}

static nghttp3_tstamp qs_now(void)
{
  struct timespec ts;
  clock_gettime(CLOCK_MONOTONIC, &ts);
  return (nghttp3_tstamp)ts.tv_sec * NGHTTP3_SECONDS +
         (nghttp3_tstamp)ts.tv_nsec;
}

static void h3_stream_ctx_free(struct h3_stream_ctx *stream)
{
  Curl_bufq_free(&stream->sendbuf);
  Curl_h1_req_parse_free(&stream->h1);
  curlx_free(stream);
}

static void h3_stream_set_free(uint32_t id, void *stream)
{
  (void)id;
  DEBUGASSERT(stream);
  h3_stream_ctx_free((struct h3_stream_ctx *)stream);
}

static struct Curl_easy *get_xfer(struct Curl_cfilter *cf,
                                  void *stream_user_data,
                                  struct h3_stream_ctx **pstream)
{
  struct h3_stream_ctx *stream = stream_user_data;

  if(pstream)
    *pstream = stream;
  if(stream && (stream->mid != UINT32_MAX)) {
    struct Curl_easy *data, *call_data = CF_DATA_CURRENT(cf);
    if(!call_data || !call_data->multi)
      return NULL;
    data = Curl_multi_get_easy(call_data->multi, stream->mid);
    if(data && (data->id == stream->xfer_id))
      return data;
  }
  return NULL;
}

struct qs_sfind_ctx {
  int64_t stream_id;
  struct h3_stream_ctx *stream;
};

static bool qs_sfind(uint32_t mid, void *value, void *user_data)
{
  struct qs_sfind_ctx *fctx = user_data;
  struct h3_stream_ctx *stream = value;
  (void)mid;

  if(fctx->stream_id == stream->id) {
    fctx->stream = stream;
    return FALSE;
  }
  return TRUE; /* continue */
}

static struct h3_stream_ctx *qs_get_stream(struct cf_qs_ctx *ctx,
                                           int64_t stream_id)
{
  struct qs_sfind_ctx fctx;
  fctx.stream_id = stream_id;
  fctx.stream = NULL;
  Curl_u32_ptrset_visit(&ctx->streams, qs_sfind, &fctx);
  return fctx.stream;
}

/* An option of the socket's of a stream: its reset or its stop. */
static void qs_stream_option(struct cf_qs_ctx *ctx, int name,
                             int64_t stream_id, uint64_t code)
{
  struct quic_errinfo info;
  memset(&info, 0, sizeof(info));
  info.stream_id = stream_id;
  info.errcode = (uint32_t)code;
  (void)setsockopt(ctx->sock, SOL_QUIC, name, &info, sizeof(info));
}

static void qs_unblock(struct cf_qs_ctx *ctx)
{
  size_t i;
  for(i = 0; i < ctx->nblocked; ++i)
    (void)nghttp3_conn_unblock_stream(ctx->h3conn, ctx->blocked[i]);
  ctx->nblocked = 0;
}

static void qs_block(struct cf_qs_ctx *ctx, int64_t stream_id)
{
  size_t i;
  for(i = 0; i < ctx->nblocked; ++i) {
    if(ctx->blocked[i] == stream_id)
      return;
  }
  if(ctx->nblocked < QS_BLOCKED_MAX) {
    (void)nghttp3_conn_block_stream(ctx->h3conn, stream_id);
    ctx->blocked[ctx->nblocked++] = stream_id;
  }
}

/* A request's stream closed for nghttp3 once both ways ended, by FIN or
 * reset, with the code of its reset or H3_NO_ERROR. */
static void qs_check_closed(struct cf_qs_ctx *ctx,
                            struct h3_stream_ctx *stream)
{
  if(!stream->closed && stream->sent_end && stream->recvd_end &&
     ctx->h3conn) {
    int64_t id = stream->id;
    uint64_t code = stream->close3 ? stream->close3 : NGHTTP3_H3_NO_ERROR;
    (void)nghttp3_conn_close_stream(ctx->h3conn, id, code);
  }
}

static void h3_xfer_write_resp_hd(struct Curl_cfilter *cf,
                                  struct Curl_easy *data,
                                  struct h3_stream_ctx *stream,
                                  const char *buf, size_t buflen, bool eos)
{
  if(!stream->xfer_result) {
    stream->xfer_result = Curl_xfer_write_resp_hd(data, buf, buflen, eos);
    if(stream->xfer_result)
      CURL_TRC_CF(data, cf, "[%" PRId64 "] error %d writing %zu "
                  "bytes of headers", stream->id, (int)stream->xfer_result,
                  buflen);
  }
}

static void h3_xfer_write_resp(struct Curl_cfilter *cf,
                               struct Curl_easy *data,
                               struct h3_stream_ctx *stream,
                               const char *buf, size_t buflen, bool eos)
{
  if(!stream->xfer_result) {
    stream->xfer_result = Curl_xfer_write_resp(data, buf, buflen, eos);
    if(stream->xfer_result) {
      CURL_TRC_CF(data, cf, "[%" PRId64 "] error %d writing %zu bytes of data",
                  stream->id, (int)stream->xfer_result, buflen);
    }
  }
}

static int cb_h3_stream_close(nghttp3_conn *conn, int64_t stream_id,
                              uint64_t app_error_code, void *user_data,
                              void *stream_user_data)
{
  struct Curl_cfilter *cf = user_data;
  struct h3_stream_ctx *stream;
  struct Curl_easy *data = get_xfer(cf, stream_user_data, &stream);
  (void)conn;
  (void)stream_id;

  /* we might be called by nghttp3 after we already cleaned up */
  if(!data || !stream)
    return 0;

  stream->closed = TRUE;
  stream->error3 = app_error_code;
  if(stream->error3 != NGHTTP3_H3_NO_ERROR) {
    stream->reset = TRUE;
    stream->send_closed = TRUE;
    CURL_TRC_CF(data, cf, "[%" PRId64 "] RESET: error %" PRIu64,
                stream->id, stream->error3);
  }
  else {
    CURL_TRC_CF(data, cf, "[%" PRId64 "] CLOSED", stream->id);
  }
  Curl_multi_mark_dirty(data);
  return 0;
}

static int cb_h3_recv_data(nghttp3_conn *conn, int64_t stream3_id,
                           const uint8_t *buf, size_t buflen,
                           void *user_data, void *stream_user_data)
{
  struct Curl_cfilter *cf = user_data;
  struct h3_stream_ctx *stream;
  struct Curl_easy *data = get_xfer(cf, stream_user_data, &stream);
  (void)conn;
  (void)stream3_id;

  if(!stream || !data)
    return NGHTTP3_ERR_CALLBACK_FAILURE;

  h3_xfer_write_resp(cf, data, stream, (const char *)buf, buflen, FALSE);
  CURL_TRC_CF(data, cf, "[%" PRId64 "] DATA len=%zu", stream->id, buflen);
  return 0;
}

/* quic gave the stream's and the connection's credit back as the bytes
 * were read: nothing to do of what nghttp3 consumes later. */
static int cb_h3_deferred_consume(nghttp3_conn *conn, int64_t stream3_id,
                                  size_t consumed, void *user_data,
                                  void *stream_user_data)
{
  (void)conn;
  (void)stream3_id;
  (void)consumed;
  (void)user_data;
  (void)stream_user_data;
  return 0;
}

static int cb_h3_end_headers(nghttp3_conn *conn, int64_t stream_id,
                             int fin, void *user_data, void *stream_user_data)
{
  struct Curl_cfilter *cf = user_data;
  struct h3_stream_ctx *stream;
  struct Curl_easy *data = get_xfer(cf, stream_user_data, &stream);
  (void)conn;
  (void)stream_id;
  (void)fin;

  if(!stream || !data)
    return 0;
  /* add a CRLF only if we have received some headers */
  h3_xfer_write_resp_hd(cf, data, stream, STRCONST("\r\n"),
                        (bool)stream->closed);

  CURL_TRC_CF(data, cf, "[%" PRId64 "] end_headers, status=%d",
              stream_id, stream->status_code);
  if(stream->status_code / 100 != 1) {
    stream->resp_hds_complete = TRUE;
  }
  Curl_multi_mark_dirty(data);
  return 0;
}

static int cb_h3_recv_header(nghttp3_conn *conn, int64_t stream_id,
                             int32_t token, nghttp3_rcbuf *name,
                             nghttp3_rcbuf *value, uint8_t flags,
                             void *user_data, void *stream_user_data)
{
  struct Curl_cfilter *cf = user_data;
  struct cf_qs_ctx *ctx = cf->ctx;
  nghttp3_vec h3name = nghttp3_rcbuf_get_buf(name);
  nghttp3_vec h3val = nghttp3_rcbuf_get_buf(value);
  struct h3_stream_ctx *stream;
  struct Curl_easy *data = get_xfer(cf, stream_user_data, &stream);
  CURLcode result = CURLE_OK;
  (void)conn;
  (void)stream_id;
  (void)flags;

  /* we might have cleaned up this transfer already */
  if(!stream || !data)
    return 0;

  if(token == NGHTTP3_QPACK_TOKEN__STATUS) {
    result = Curl_http_decode_status(&stream->status_code,
                                     (const char *)h3val.base, h3val.len);
    if(result)
      return NGHTTP3_ERR_CALLBACK_FAILURE;
    curlx_dyn_reset(&ctx->scratch);
    result = curlx_dyn_addn(&ctx->scratch, STRCONST("HTTP/3 "));
    if(!result)
      result = curlx_dyn_addn(&ctx->scratch,
                              (const char *)h3val.base, h3val.len);
    if(!result)
      result = curlx_dyn_addn(&ctx->scratch, STRCONST(" \r\n"));
    if(!result)
      h3_xfer_write_resp_hd(cf, data, stream, curlx_dyn_ptr(&ctx->scratch),
                            curlx_dyn_len(&ctx->scratch), FALSE);
    CURL_TRC_CF(data, cf, "[%" PRId64 "] status: %s",
                stream_id, curlx_dyn_ptr(&ctx->scratch));
    if(result)
      return NGHTTP3_ERR_CALLBACK_FAILURE;
  }
  else {
    /* store as an HTTP1-style header */
    CURL_TRC_CF(data, cf, "[%" PRId64 "] header: %.*s: %.*s",
                stream_id, (int)h3name.len, h3name.base,
                (int)h3val.len, h3val.base);
    curlx_dyn_reset(&ctx->scratch);
    result = curlx_dyn_addn(&ctx->scratch,
                            (const char *)h3name.base, h3name.len);
    if(!result)
      result = curlx_dyn_addn(&ctx->scratch, STRCONST(": "));
    if(!result)
      result = curlx_dyn_addn(&ctx->scratch,
                              (const char *)h3val.base, h3val.len);
    if(!result)
      result = curlx_dyn_addn(&ctx->scratch, STRCONST("\r\n"));
    if(!result)
      h3_xfer_write_resp_hd(cf, data, stream, curlx_dyn_ptr(&ctx->scratch),
                            curlx_dyn_len(&ctx->scratch), FALSE);
  }
  return 0;
}

static int cb_h3_stop_sending(nghttp3_conn *conn, int64_t stream_id,
                              uint64_t app_error_code, void *user_data,
                              void *stream_user_data)
{
  struct Curl_cfilter *cf = user_data;
  struct cf_qs_ctx *ctx = cf->ctx;
  (void)conn;
  (void)stream_user_data;

  qs_stream_option(ctx, QUIC_SOCKOPT_STREAM_STOP_SENDING, stream_id,
                   app_error_code);
  return 0;
}

static int cb_h3_reset_stream(nghttp3_conn *conn, int64_t stream_id,
                              uint64_t app_error_code, void *user_data,
                              void *stream_user_data)
{
  struct Curl_cfilter *cf = user_data;
  struct cf_qs_ctx *ctx = cf->ctx;
  struct h3_stream_ctx *stream = stream_user_data;
  (void)conn;

  qs_stream_option(ctx, QUIC_SOCKOPT_STREAM_RESET, stream_id,
                   app_error_code);
  if(stream) {
    stream->sent_end = TRUE;
    qs_check_closed(ctx, stream);
  }
  return 0;
}

static int cb_h3_acked_req_body(nghttp3_conn *conn, int64_t stream_id,
                                uint64_t datalen, void *user_data,
                                void *stream_user_data)
{
  struct h3_stream_ctx *stream = stream_user_data;
  size_t skiplen;
  (void)user_data;

  if(!stream)
    return 0;
  /* quic has the `datalen` bytes of our request body now: they were kept
   * in `sendbuf` for nghttp3 and can be freed. */
  if(datalen >= (uint64_t)stream->tx_in_flight_size)
    skiplen = stream->tx_in_flight_size;
  else
    skiplen = (size_t)datalen;
  Curl_bufq_skip(&stream->sendbuf, skiplen);
  stream->tx_in_flight_size -= skiplen;

  /* Resume upload processing if we have more data to send */
  if(stream->tx_in_flight_size < Curl_bufq_len(&stream->sendbuf)) {
    int rv = nghttp3_conn_resume_stream(conn, stream_id);
    if(rv && rv != NGHTTP3_ERR_STREAM_NOT_FOUND) {
      return NGHTTP3_ERR_CALLBACK_FAILURE;
    }
  }
  return 0;
}

static nghttp3_ssize cb_h3_read_req_body(nghttp3_conn *conn, int64_t stream_id,
                                         nghttp3_vec *vec, size_t veccnt,
                                         uint32_t *pflags, void *user_data,
                                         void *stream_user_data)
{
  struct Curl_cfilter *cf = user_data;
  struct h3_stream_ctx *stream;
  struct Curl_easy *data = get_xfer(cf, stream_user_data, &stream);
  size_t nwritten = 0;
  size_t nvecs = 0;
  (void)conn;
  (void)stream_id;

  if(!stream || !data)
    return NGHTTP3_ERR_CALLBACK_FAILURE;
  /* nghttp3 keeps references to the sendbuf data until it is acknowledged
   * (cb_h3_acked_req_body), which it is once quic took it.
   * `tx_in_flight_size` is the amount of bytes in `sendbuf` given to
   * nghttp3 already. Give it more, if we have. */
  if(stream->tx_in_flight_size < Curl_bufq_len(&stream->sendbuf)) {
    while(nvecs < veccnt &&
          Curl_bufq_peek_at(&stream->sendbuf,
                            stream->tx_in_flight_size,
                            CURL_UNCONST(&vec[nvecs].base),
                            &vec[nvecs].len)) {
      stream->tx_in_flight_size += vec[nvecs].len;
      nwritten += vec[nvecs].len;
      ++nvecs;
    }
  }

  if(nwritten > 0 && stream->upload_left != -1)
    stream->upload_left -= nwritten;

  /* When we stopped sending and everything in `sendbuf` is given out,
   * we are at the end of the request body. */
  if(stream->upload_left == 0) {
    *pflags = NGHTTP3_DATA_FLAG_EOF;
    stream->send_closed = TRUE;
  }
  else if(!nwritten) {
    /* Not EOF, and nothing to give, we signal WOULDBLOCK. */
    CURL_TRC_CF(data, cf, "[%" PRId64 "] read req body -> AGAIN", stream->id);
    return NGHTTP3_ERR_WOULDBLOCK;
  }

  CURL_TRC_CF(data, cf, "[%" PRId64 "] read req body -> "
              "%zu vecs%s with %zu (buffered=%zu, left=%" FMT_OFF_T ")",
              stream->id, nvecs,
              *pflags == NGHTTP3_DATA_FLAG_EOF ? " EOF" : "",
              nwritten, Curl_bufq_len(&stream->sendbuf),
              stream->upload_left);
  return (nghttp3_ssize)nvecs;
}

static const nghttp3_callbacks ngh3_callbacks = {
  .acked_stream_data = cb_h3_acked_req_body,
  .stream_close = cb_h3_stream_close,
  .recv_data = cb_h3_recv_data,
  .deferred_consume = cb_h3_deferred_consume,
  .recv_header = cb_h3_recv_header,
  .end_headers = cb_h3_end_headers,
  .recv_trailer = cb_h3_recv_header,
  .stop_sending = cb_h3_stop_sending,
  .reset_stream = cb_h3_reset_stream,
};

/* A failure of the connection's: its transfers' streams end of it. */
static void qs_conn_failed(struct Curl_cfilter *cf, struct Curl_easy *data,
                           const char *what)
{
  struct cf_qs_ctx *ctx = cf->ctx;
  if(!ctx->closed) {
    ctx->closed = TRUE;
    CURL_TRC_CF(data, cf, "connection ended: %s", what);
  }
}

/* An event of quic's: a stream the server reset or stopped, or its
 * close. A stream of the control's or QPACK's that ends is the
 * connection's end, as HTTP/3 has it. */
static void qs_event(struct Curl_cfilter *cf, struct Curl_easy *data,
                     const unsigned char *buf, size_t len)
{
  struct cf_qs_ctx *ctx = cf->ctx;
  union quic_event ev;

  if(len < 1)
    return;
  memset(&ev, 0, sizeof(ev));
  memcpy(&ev, buf + 1, CURLMIN(len - 1, sizeof(ev)));
  switch(buf[0]) {
  case QUIC_EVENT_STREAM_UPDATE: {
    struct h3_stream_ctx *stream = qs_get_stream(ctx, ev.update.id);
    bool request = !(ev.update.id & QUIC_STREAM_TYPE_UNI_MASK);
    CURL_TRC_CF(data, cf, "[%" PRId64 "] stream update %u, error %u",
                (int64_t)ev.update.id, (unsigned int)ev.update.state,
                (unsigned int)ev.update.errcode);
    if(!request) {
      qs_conn_failed(cf, data, "a critical stream ended");
      break;
    }
    if(ev.update.state == QUIC_STREAM_RECV_STATE_RESET_RECVD) {
      /* The server reset its response: our request goes too. */
      (void)nghttp3_conn_shutdown_stream_read(ctx->h3conn, ev.update.id);
      if(stream) {
        if(!stream->sent_end) {
          qs_stream_option(ctx, QUIC_SOCKOPT_STREAM_RESET, ev.update.id,
                           CURL_H3_ERR_REQUEST_CANCELLED);
          (void)nghttp3_conn_shutdown_stream_write(ctx->h3conn,
                                                   ev.update.id);
        }
        stream->recvd_end = TRUE;
        stream->sent_end = TRUE;
        stream->close3 = ev.update.errcode ? ev.update.errcode :
                         CURL_H3_ERR_REQUEST_CANCELLED;
        qs_check_closed(ctx, stream);
      }
    }
    else if(ev.update.state == QUIC_STREAM_SEND_STATE_RESET_SENT) {
      /* The server stopped our request: quic reset it. */
      (void)nghttp3_conn_shutdown_stream_write(ctx->h3conn, ev.update.id);
      if(stream) {
        stream->sent_end = TRUE;
        if(ev.update.errcode != NGHTTP3_H3_NO_ERROR && !stream->close3)
          stream->close3 = ev.update.errcode;
        qs_check_closed(ctx, stream);
      }
    }
    break;
  }
  case QUIC_EVENT_CONNECTION_CLOSE:
    ctx->close_code = ev.close.errcode;
    CURL_TRC_CF(data, cf, "server closed the connection, error %u",
                (unsigned int)ev.close.errcode);
    qs_conn_failed(cf, data, "the server closed it");
    break;
  default:
    break;
  }
}

/* What came: each message a stream's bytes, given to nghttp3, or an
 * event; until there is none. */
static CURLcode qs_progress_ingress(struct Curl_cfilter *cf,
                                    struct Curl_easy *data)
{
  struct cf_qs_ctx *ctx = cf->ctx;

  while(!ctx->closed) {
    union {
      struct cmsghdr c;
      unsigned char space[CMSG_SPACE(sizeof(struct quic_stream_info))];
    } control;
    struct iovec io;
    struct msghdr msg;
    struct cmsghdr *c;
    struct quic_stream_info info;
    ssize_t n;
    bool fin;

    io.iov_base = ctx->recvbuf;
    io.iov_len = QS_RECV_SIZE;
    memset(&msg, 0, sizeof(msg));
    msg.msg_iov = &io;
    msg.msg_iovlen = 1;
    msg.msg_control = &control;
    msg.msg_controllen = sizeof(control);
    n = recvmsg(ctx->sock, &msg, MSG_DONTWAIT);
    if(n < 0) {
      int error = SOCKERRNO;
      if(SOCK_EAGAIN(error) || error == SOCKEINTR)
        break;
      CURL_TRC_CF(data, cf, "receive failed, errno %d", error);
      qs_conn_failed(cf, data, error == ENOTCONN ? "closed" : "error");
      break;
    }
    if(msg.msg_flags & MSG_QUIC_NOTIFICATION) {
      qs_event(cf, data, ctx->recvbuf, (size_t)n);
      continue;
    }
    info.stream_id = -1;
    info.stream_flags = 0;
    for(c = CMSG_FIRSTHDR(&msg); c; c = CMSG_NXTHDR(&msg, c)) {
      if(c->cmsg_level == SOL_QUIC && c->cmsg_type == QUIC_STREAM_INFO &&
         c->cmsg_len >= CMSG_LEN(sizeof(info)))
        memcpy(&info, CMSG_DATA(c), sizeof(info));
    }
    if(info.stream_id < 0)
      continue;
    fin = (info.stream_flags & MSG_QUIC_STREAM_FIN) != 0;
    /* What was on its way on a request's stream we cancelled, which
     * nghttp3 knows no more, goes. */
    if(!(info.stream_id & QUIC_STREAM_TYPE_UNI_MASK) &&
       !qs_get_stream(ctx, info.stream_id)) {
      CURL_TRC_CF(data, cf, "[%" PRId64 "] dropped %zd bytes of a stream "
                  "gone", (int64_t)info.stream_id, n);
      continue;
    }
    if(ctx->h3conn) {
      nghttp3_ssize nconsumed =
        nghttp3_conn_read_stream2(ctx->h3conn, info.stream_id, ctx->recvbuf,
                                  (size_t)n, fin, qs_now());
      if(nconsumed < 0) {
        failf(data, "nghttp3_conn_read_stream returned error: %s",
              nghttp3_strerror((int)nconsumed));
        ctx->close_code =
          nghttp3_err_infer_quic_app_error_code((int)nconsumed);
        qs_conn_failed(cf, data, "HTTP/3 error");
        return CURLE_RECV_ERROR;
      }
    }
    if(fin) {
      struct h3_stream_ctx *stream = qs_get_stream(ctx, info.stream_id);
      if(stream) {
        stream->recvd_end = TRUE;
        qs_check_closed(ctx, stream);
      }
    }
  }
  return CURLE_OK;
}

/* What nghttp3 has to send, each stream's sent with its FIN, until it has
 * no more or the socket has no room: a stream that found none is blocked
 * till the next time, which tries it again. */
static CURLcode qs_progress_egress(struct Curl_cfilter *cf,
                                   struct Curl_easy *data)
{
  struct cf_qs_ctx *ctx = cf->ctx;

  if(!ctx->h3conn || ctx->closed)
    return CURLE_OK;
  qs_unblock(ctx);

  for(;;) {
    union {
      struct cmsghdr c;
      unsigned char space[CMSG_SPACE(sizeof(struct quic_stream_info))];
    } control;
    nghttp3_vec vec[16];
    struct msghdr msg;
    struct quic_stream_info info;
    int64_t stream_id = -1;
    int fin = 0;
    nghttp3_ssize veccnt;
    size_t total = 0;
    ssize_t n;
    int i, rv;

    veccnt = nghttp3_conn_writev_stream(ctx->h3conn, &stream_id, &fin, vec,
                                        CURL_ARRAYSIZE(vec));
    if(veccnt < 0) {
      failf(data, "nghttp3_conn_writev_stream returned error: %s",
            nghttp3_strerror((int)veccnt));
      ctx->close_code = nghttp3_err_infer_quic_app_error_code((int)veccnt);
      qs_conn_failed(cf, data, "HTTP/3 error");
      return CURLE_SEND_ERROR;
    }
    if(stream_id < 0)
      break;
    for(i = 0; i < veccnt; ++i)
      total += vec[i].len;
    if(!total && !fin)
      break;

    memset(&control, 0, sizeof(control));
    info.stream_id = stream_id;
    info.stream_flags = fin ? MSG_QUIC_STREAM_FIN : 0;
    info.reserved = 0;
    control.c.cmsg_len = CMSG_LEN(sizeof(info));
    control.c.cmsg_level = SOL_QUIC;
    control.c.cmsg_type = QUIC_STREAM_INFO;
    memcpy(CMSG_DATA(&control.c), &info, sizeof(info));
    memset(&msg, 0, sizeof(msg));
    msg.msg_iov = (struct iovec *)vec;
    msg.msg_iovlen = (size_t)veccnt;
    msg.msg_control = &control;
    msg.msg_controllen = CMSG_LEN(sizeof(info));
    n = sendmsg(ctx->sock, &msg, MSG_DONTWAIT);
    if(n < 0) {
      if(SOCK_EAGAIN(SOCKERRNO)) {
        qs_block(ctx, stream_id);
        continue;
      }
      if(SOCKERRNO == EINVAL || SOCKERRNO == EPIPE) {
        /* a stream the server stopped, or reset of ours */
        CURL_TRC_CF(data, cf, "[%" PRId64 "] send refused, errno %d",
                    stream_id, SOCKERRNO);
        (void)nghttp3_conn_shutdown_stream_write(ctx->h3conn, stream_id);
        continue;
      }
      failf(data, "QUIC send failed, errno %d", SOCKERRNO);
      qs_conn_failed(cf, data, "send failed");
      return CURLE_SEND_ERROR;
    }
    rv = nghttp3_conn_add_write_offset(ctx->h3conn, stream_id, (size_t)n);
    if(!rv)
      rv = nghttp3_conn_add_ack_offset(ctx->h3conn, stream_id, (uint64_t)n);
    if(rv) {
      failf(data, "nghttp3_conn_add_write_offset returned error: %s",
            nghttp3_strerror(rv));
      return CURLE_SEND_ERROR;
    }
    if((size_t)n < total) {
      /* quic had room for part: the rest when it has more */
      qs_block(ctx, stream_id);
      continue;
    }
    if(fin) {
      struct h3_stream_ctx *stream = qs_get_stream(ctx, stream_id);
      if(stream) {
        stream->sent_end = TRUE;
        qs_check_closed(ctx, stream);
      }
    }
  }
  return CURLE_OK;
}

static CURLcode h3_stream_setup(struct Curl_cfilter *cf,
                                struct Curl_easy *data,
                                struct h3_stream_ctx **pstream)
{
  struct cf_qs_ctx *ctx = cf->ctx;
  struct h3_stream_ctx *stream = H3_STREAM_CTX(ctx, data);

  *pstream = NULL;
  if(!data)
    return CURLE_FAILED_INIT;

  if(stream) {
    *pstream = stream;
    return CURLE_OK;
  }

  stream = curlx_calloc(1, sizeof(*stream));
  if(!stream)
    return CURLE_OUT_OF_MEMORY;

  stream->id = -1;
  stream->xfer_id = data->id;
  stream->mid = data->mid;
  Curl_bufq_initp(&stream->sendbuf, &ctx->stream_bufcp,
                  H3_STREAM_SEND_CHUNKS, BUFQ_OPT_NONE);
  stream->tx_in_flight_size = 0;
  Curl_h1_req_parse_init(&stream->h1, H1_PARSE_DEFAULT_MAX_LINE_LEN);

  if(Curl_u32_ptrset_set(&ctx->streams, data->mid, stream)) {
    h3_stream_ctx_free(stream);
    return CURLE_OUT_OF_MEMORY;
  }

  *pstream = stream;
  return CURLE_OK;
}

/* A transfer's stream it is done with before its end: cancelled both
 * ways, and nghttp3 forgets it. */
static void h3_stream_close(struct Curl_cfilter *cf,
                            struct Curl_easy *data,
                            struct h3_stream_ctx *stream)
{
  struct cf_qs_ctx *ctx = cf->ctx;
  (void)data;

  if(!stream->closed && stream->id >= 0 && ctx->h3conn) {
    stream->closed = TRUE;
    nghttp3_conn_set_stream_user_data(ctx->h3conn, stream->id, NULL);
    if(!ctx->closed) {
      if(!stream->sent_end)
        qs_stream_option(ctx, QUIC_SOCKOPT_STREAM_RESET, stream->id,
                         CURL_H3_ERR_REQUEST_CANCELLED);
      if(!stream->recvd_end)
        qs_stream_option(ctx, QUIC_SOCKOPT_STREAM_STOP_SENDING, stream->id,
                         CURL_H3_ERR_REQUEST_CANCELLED);
    }
    (void)nghttp3_conn_close_stream(ctx->h3conn, stream->id,
                                    CURL_H3_ERR_REQUEST_CANCELLED);
  }
}

static void h3_stream_done(struct Curl_cfilter *cf, struct Curl_easy *data)
{
  struct cf_qs_ctx *ctx = cf->ctx;
  struct h3_stream_ctx *stream = H3_STREAM_CTX(ctx, data);

  if(stream) {
    CURL_TRC_CF(data, cf, "[%" PRId64 "] easy handle is done", stream->id);
    h3_stream_close(cf, data, stream);
    Curl_u32_ptrset_unset(&ctx->streams, data->mid);
  }
}

static CURLcode recv_closed_stream(struct Curl_cfilter *cf,
                                   struct Curl_easy *data,
                                   struct h3_stream_ctx *stream,
                                   size_t *pnread)
{
  *pnread = 0;
  if(stream->reset) {
    if(stream->error3 == CURL_H3_ERR_REQUEST_REJECTED) {
      infof(data, "HTTP/3 stream %" PRId64 " refused by server, try again "
            "on a new connection", stream->id);
      connclose(cf->conn); /* do not use this anymore */
      data->state.refused_stream = TRUE;
      return CURLE_RECV_ERROR; /* trigger Curl_retry_request() later */
    }
    else if(stream->resp_hds_complete && data->req.no_body) {
      CURL_TRC_CF(data, cf, "[%" PRId64 "] error after response headers, "
                  "but we did not want a body anyway, ignore error 0x%"
                  PRIx64 " %s", stream->id, stream->error3,
                  Curl_vquic_h3_err_str(stream->error3));
      return CURLE_OK;
    }
    failf(data, "HTTP/3 stream %" PRId64 " reset by server (error 0x%" PRIx64
          " %s)", stream->id, stream->error3,
          Curl_vquic_h3_err_str(stream->error3));
    return data->req.bytecount ? CURLE_PARTIAL_FILE : CURLE_HTTP3;
  }
  else if(!stream->resp_hds_complete) {
    failf(data,
          "HTTP/3 stream %" PRId64 " was closed cleanly, but before "
          "getting all response header fields, treated as error",
          stream->id);
    return CURLE_HTTP3;
  }
  return CURLE_OK;
}

/* incoming data frames on the h3 stream */
static CURLcode cf_qs_recv(struct Curl_cfilter *cf, struct Curl_easy *data,
                           char *buf, size_t buflen, size_t *pnread)
{
  struct cf_qs_ctx *ctx = cf->ctx;
  struct h3_stream_ctx *stream = H3_STREAM_CTX(ctx, data);
  struct cf_call_data save;
  CURLcode result = CURLE_OK;
  int i;
  (void)buf;
  (void)buflen;

  CF_DATA_SAVE(save, cf, data);
  *pnread = 0;

  if(!stream || ctx->shutdown_started) {
    result = CURLE_RECV_ERROR;
    goto out;
  }

  /* first check for results/closed already known without touching
   * the connection. Then handle incoming data and check again. */
  for(i = 0; i < 2; ++i) {
    if(stream->xfer_result) {
      CURL_TRC_CF(data, cf, "[%" PRId64 "] xfer write failed", stream->id);
      h3_stream_close(cf, data, stream);
      result = stream->xfer_result;
      goto out;
    }
    else if(stream->closed) {
      result = recv_closed_stream(cf, data, stream, pnread);
      goto out;
    }
    else if(ctx->closed) {
      failf(data, "HTTP/3 connection closed before stream %" PRId64
            " ended (error 0x%" PRIx64 ")", stream->id, ctx->close_code);
      result = data->req.bytecount ? CURLE_PARTIAL_FILE : CURLE_HTTP3;
      goto out;
    }
    if(!i) {
      result = qs_progress_ingress(cf, data);
      if(result)
        goto out;
    }
  }
  result = CURLE_AGAIN;

out:
  result = Curl_1st_fatal(result, qs_progress_egress(cf, data));
  CURL_TRC_CF(data, cf, "[%" PRId64 "] cf_recv(buflen=%zu) -> %d, %zu",
              stream ? stream->id : -1, buflen, (int)result, *pnread);
  CF_DATA_RESTORE(cf, save);
  return result;
}

static CURLcode h3_stream_open(struct Curl_cfilter *cf,
                               struct Curl_easy *data,
                               const uint8_t *buf, size_t len,
                               size_t *pnwritten)
{
  struct cf_qs_ctx *ctx = cf->ctx;
  struct h3_stream_ctx *stream = NULL;
  struct dynhds h2_headers;
  size_t nheader;
  nghttp3_nv *nva = NULL;
  int rc = 0;
  unsigned int i;
  nghttp3_data_reader reader;
  nghttp3_data_reader *preader = NULL;
  CURLcode result;

  *pnwritten = 0;
  Curl_dynhds_init(&h2_headers, 0, DYN_HTTP_REQUEST);

  result = h3_stream_setup(cf, data, &stream);
  if(result)
    goto out;

  result = Curl_h1_req_parse_read(&stream->h1, buf, len, NULL,
    !data->state.http_ignorecustom ?
    CURL_EASY_STR(data, STRING_CUSTOMREQUEST) : NULL,
    0, pnwritten);
  if(result)
    goto out;
  if(!stream->h1.done) {
    /* need more data */
    goto out;
  }
  DEBUGASSERT(stream->h1.req);

  result = Curl_http_req_to_h2(&h2_headers, stream->h1.req, data);
  if(result)
    goto out;

  /* no longer needed */
  Curl_h1_req_parse_free(&stream->h1);

  nheader = Curl_dynhds_count(&h2_headers);
  nva = curlx_malloc(sizeof(nghttp3_nv) * nheader);
  if(!nva) {
    result = CURLE_OUT_OF_MEMORY;
    goto out;
  }

  for(i = 0; i < nheader; ++i) {
    struct dynhds_entry *e = Curl_dynhds_getn(&h2_headers, i);
    nva[i].name = (unsigned char *)e->name;
    nva[i].namelen = e->namelen;
    nva[i].value = (unsigned char *)e->value;
    nva[i].valuelen = e->valuelen;
    nva[i].flags = NGHTTP3_NV_FLAG_NONE;
  }

  /* quic opens it as its first bytes go, the next of ours */
  stream->id = ctx->next_bidi;
  ctx->next_bidi += 4;

  switch(data->state.httpreq) {
  case HTTPREQ_POST:
  case HTTPREQ_POST_FORM:
  case HTTPREQ_POST_MIME:
  case HTTPREQ_PUT:
    /* known request body size or -1 */
    if(data->state.infilesize != -1)
      stream->upload_left = data->state.infilesize;
    else
      /* data sending without specifying the data amount up front */
      stream->upload_left = -1; /* unknown */
    break;
  default:
    /* there is no request body */
    stream->upload_left = 0; /* no request body */
    break;
  }

  stream->send_closed = (stream->upload_left == 0);
  if(!stream->send_closed) {
    reader.read_data = cb_h3_read_req_body;
    preader = &reader;
  }

  rc = nghttp3_conn_submit_request(ctx->h3conn, stream->id,
                                   nva, nheader, preader, stream);
  if(rc) {
    CURL_TRC_CF(data, cf, "h3sid[%" PRId64 "] failed to send -> "
                "%d (%s)", stream->id, rc, nghttp3_strerror(rc));
    h3_stream_close(cf, data, stream);
    result = CURLE_SEND_ERROR;
    goto out;
  }

  if(Curl_trc_is_verbose(data)) {
    infof(data, "[HTTP/3] [%" PRId64 "] OPENED stream for %s",
          stream->id, Curl_bufref_ptr(&data->state.url));
    for(i = 0; i < nheader; ++i) {
      infof(data, "[HTTP/3] [%" PRId64 "] [%.*s: %.*s]", stream->id,
            (int)nva[i].namelen, nva[i].name,
            (int)nva[i].valuelen, nva[i].value);
    }
  }

out:
  curlx_free(nva);
  Curl_dynhds_free(&h2_headers);
  return result;
}

static CURLcode cf_qs_send(struct Curl_cfilter *cf, struct Curl_easy *data,
                           const uint8_t *buf, size_t len, bool eos,
                           size_t *pnwritten)
{
  struct cf_qs_ctx *ctx = cf->ctx;
  struct h3_stream_ctx *stream = H3_STREAM_CTX(ctx, data);
  struct cf_call_data save;
  CURLcode result = CURLE_OK;
  (void)eos;

  CF_DATA_SAVE(save, cf, data);
  *pnwritten = 0;

  result = qs_progress_ingress(cf, data);
  if(result)
    goto out;

  if(!stream || stream->id < 0) {
    if(ctx->shutdown_started || ctx->closed) {
      CURL_TRC_CF(data, cf, "cannot open stream on closed connection");
      result = CURLE_SEND_ERROR;
      goto out;
    }
    result = h3_stream_open(cf, data, buf, len, pnwritten);
    if(result) {
      CURL_TRC_CF(data, cf, "failed to open stream -> %d", (int)result);
      goto out;
    }
    stream = H3_STREAM_CTX(ctx, data);
  }
  else if(stream->xfer_result) {
    CURL_TRC_CF(data, cf, "[%" PRId64 "] xfer write failed", stream->id);
    h3_stream_close(cf, data, stream);
    result = stream->xfer_result;
    goto out;
  }
  else if(stream->closed || stream->sent_end) {
    if(stream->resp_hds_complete) {
      /* The server ended the stream after a final response, not
       * interested in the request body: discard what is sent. */
      CURL_TRC_CF(data, cf, "[%" PRId64 "] discarding data"
                  "on closed stream with response", stream->id);
      *pnwritten = len;
      goto out;
    }
    CURL_TRC_CF(data, cf, "[%" PRId64 "] send_body(len=%zu) "
                "-> stream closed", stream->id, len);
    result = CURLE_HTTP3;
    goto out;
  }
  else if(ctx->shutdown_started || ctx->closed) {
    CURL_TRC_CF(data, cf, "cannot send on closed connection");
    result = CURLE_SEND_ERROR;
    goto out;
  }
  else {
    result = Curl_bufq_write(&stream->sendbuf, buf, len, pnwritten);
    CURL_TRC_CF(data, cf, "[%" PRId64 "] cf_send, add to "
                "sendbuf(len=%zu) -> %d, %zu",
                stream->id, len, (int)result, *pnwritten);
    if(result)
      goto out;
    (void)nghttp3_conn_resume_stream(ctx->h3conn, stream->id);
  }

  result = qs_progress_egress(cf, data);

out:
  CURL_TRC_CF(data, cf, "[%" PRId64 "] cf_send(len=%zu) -> %d, %zu",
              stream ? stream->id : -1, len, (int)result, *pnwritten);
  CF_DATA_RESTORE(cf, save);
  return result;
}

static CURLcode cf_qs_adjust_pollset(struct Curl_cfilter *cf,
                                     struct Curl_easy *data,
                                     struct easy_pollset *ps)
{
  struct cf_qs_ctx *ctx = cf->ctx;
  bool want_recv, want_send;

  if(ctx->sock == CURL_SOCKET_BAD)
    return CURLE_OK;
  if(!cf->connected) {
    /* the handshake's end makes the socket writable, its failure too */
    return ctx->shaking ? Curl_pollset_set(data, ps, ctx->sock, FALSE, TRUE) :
           CURLE_OK;
  }
  Curl_pollset_check(data, ps, ctx->sock, &want_recv, &want_send);
  /* the server's control and QPACK streams, events and the close, always;
   * room for what a stream could not send */
  want_recv = TRUE;
  want_send = want_send || ctx->nblocked > 0;
  return Curl_pollset_set(data, ps, ctx->sock, want_recv, want_send);
}

static CURLcode h3_data_pause(struct Curl_cfilter *cf,
                              struct Curl_easy *data,
                              bool pause)
{
  (void)cf;
  if(!pause)
    Curl_multi_mark_dirty(data);
  return CURLE_OK;
}

static CURLcode cf_qs_cntrl(struct Curl_cfilter *cf,
                            struct Curl_easy *data,
                            int event, int arg1, void *arg2)
{
  struct cf_qs_ctx *ctx = cf->ctx;
  CURLcode result = CURLE_OK;
  struct cf_call_data save;
  (void)arg2;

  CF_DATA_SAVE(save, cf, data);
  switch(event) {
  case CF_CTRL_DATA_SETUP:
    break;
  case CF_CTRL_DATA_PAUSE:
    result = h3_data_pause(cf, data, (arg1 != 0));
    break;
  case CF_CTRL_DATA_DONE:
    h3_stream_done(cf, data);
    break;
  case CF_CTRL_DATA_DONE_SEND: {
    struct h3_stream_ctx *stream = H3_STREAM_CTX(ctx, data);
    if(stream && !stream->send_closed) {
      stream->send_closed = TRUE;
      stream->upload_left = Curl_bufq_len(&stream->sendbuf) -
        stream->tx_in_flight_size;
      (void)nghttp3_conn_resume_stream(ctx->h3conn, stream->id);
    }
    break;
  }
  case CF_CTRL_CONN_INFO_UPDATE:
    if(!cf->sockindex && cf->connected) {
      cf->conn->httpversion_seen = 30;
      Curl_conn_set_multiplex(cf->conn);
    }
    break;
  case CF_CTRL_REPORT_STATS:
    if(cf->connected && !ctx->stats_reported) {
      Curl_pgrsTimeWas(data, TIMER_CONNECT, ctx->handshake_at);
      Curl_pgrsTimeWas(data, TIMER_APPCONNECT, ctx->handshake_at);
      ctx->stats_reported = TRUE;
    }
    break;
  default:
    break;
  }
  CF_DATA_RESTORE(cf, save);
  return result;
}

static void cf_qs_ctx_free(struct cf_qs_ctx *ctx)
{
  if(ctx && ctx->initialized) {
    if(ctx->h3conn) {
      nghttp3_conn_del(ctx->h3conn);
      ctx->h3conn = NULL;
    }
    Curl_bufcp_free(&ctx->stream_bufcp);
    curlx_dyn_free(&ctx->scratch);
    Curl_u32_ptrset_clear(&ctx->streams);
    Curl_ssl_peer_cleanup(&ctx->ssl_peer);
    curlx_safefree(ctx->recvbuf);
  }
  curlx_free(ctx);
}

/* The connection's close, its application's code H3_NO_ERROR's, which
 * quic tells the server as the socket closes. */
static CURLcode cf_qs_shutdown(struct Curl_cfilter *cf,
                               struct Curl_easy *data, bool *done)
{
  struct cf_qs_ctx *ctx = cf->ctx;
  (void)data;

  if(!cf->shutdown && !ctx->shutdown_started &&
     ctx->sock != CURL_SOCKET_BAD) {
    struct quic_connection_close close;
    memset(&close, 0, sizeof(close));
    close.errcode = (uint32_t)NGHTTP3_H3_NO_ERROR;
    (void)setsockopt(ctx->sock, SOL_QUIC, QUIC_SOCKOPT_CONNECTION_CLOSE,
                     &close, sizeof(close));
    ctx->shutdown_started = TRUE;
  }
  *done = TRUE;
  return CURLE_OK;
}

static void cf_qs_destroy(struct Curl_cfilter *cf, struct Curl_easy *data)
{
  struct cf_qs_ctx *ctx = cf->ctx;

  CURL_TRC_CF(data, cf, "destroy");
  if(ctx) {
    bool done;
    (void)cf_qs_shutdown(cf, data, &done);
    cf_qs_ctx_free(ctx);
    cf->ctx = NULL;
  }
}

/* What a failed handshake's errno is of curl's. */
static CURLcode qs_handshake_result(struct Curl_easy *data, int error)
{
  switch(error) {
  case EKEYREJECTED:
    failf(data, "QUIC: the server's certificate was not verified");
    return CURLE_PEER_FAILED_VERIFICATION;
  case ECONNREFUSED:
    failf(data, "QUIC: the server refused the connection or ALPN h3");
    return CURLE_COULDNT_CONNECT;
  case ETIMEDOUT:
    failf(data, "QUIC: the handshake timed out");
    return CURLE_COULDNT_CONNECT;
  case ENOENT:
    failf(data, "QUIC: no CA file to verify the server's certificate with");
    return CURLE_SSL_CACERT_BADFILE;
  default:
    failf(data, "QUIC: the handshake failed, errno %d", error);
    return CURLE_QUIC_CONNECT_ERROR;
  }
}

/* The handshake asked of quic: ALPN h3, the server's name, the CA file of
 * the connection's, SSL_CERT_FILE's while quic reads it. */
static CURLcode qs_handshake_start(struct Curl_cfilter *cf,
                                   struct Curl_easy *data)
{
  struct cf_qs_ctx *ctx = cf->ctx;
  struct ssl_filter_config *sslc = &cf->conn->ssl_config;
  const char *name = ctx->ssl_peer.sni ? ctx->ssl_peer.sni :
                     ctx->ssl_peer.origin->hostname;
  char *kept = NULL;
  bool swapped = FALSE;
  int rc, error;

  if(!sslc->verifypeer || !sslc->verifyhost || sslc->pinned_key ||
     sslc->ca_info_blob || (sslc->CApath && !sslc->CAfile) ||
     sslc->clientcert || sslc->cert_blob) {
    failf(data, "HTTP/3 over QUIC sockets verifies its server always, "
          "with a CA file alone, and no certificate of a client's");
    return CURLE_NOT_BUILT_IN;
  }
  if(sslc->CAfile) {
    const char *own = getenv("SSL_CERT_FILE");
    if(own) {
      kept = curlx_strdup(own);
      if(!kept)
        return CURLE_OUT_OF_MEMORY;
    }
    if(setenv("SSL_CERT_FILE", sslc->CAfile, 1)) {
      curlx_free(kept);
      return CURLE_OUT_OF_MEMORY;
    }
    swapped = TRUE;
  }
  ctx->started_at = *Curl_pgrs_now(data);
  rc = quic_client_handshake(ctx->sock, NULL, name, "h3");
  error = SOCKERRNO;
  if(swapped) {
    if(kept)
      (void)setenv("SSL_CERT_FILE", kept, 1);
    else
      (void)unsetenv("SSL_CERT_FILE");
    curlx_free(kept);
  }
  ctx->shaking = TRUE;
  if(rc && error != EINPROGRESS)
    return qs_handshake_result(data, error);
  CURL_TRC_CF(data, cf, "handshake with %s started", name);
  return CURLE_OK;
}

/* The connection's HTTP/3 once its handshake is done: nghttp3's, its
 * control and QPACK streams bound. */
static CURLcode qs_h3_init(struct Curl_cfilter *cf, struct Curl_easy *data)
{
  struct cf_qs_ctx *ctx = cf->ctx;
  struct quic_event_option event;
  int rc;

  memset(&event, 0, sizeof(event));
  event.on = 1;
  event.type = QUIC_EVENT_STREAM_UPDATE;
  (void)setsockopt(ctx->sock, SOL_QUIC, QUIC_SOCKOPT_EVENT, &event,
                   sizeof(event));
  event.type = QUIC_EVENT_CONNECTION_CLOSE;
  (void)setsockopt(ctx->sock, SOL_QUIC, QUIC_SOCKOPT_EVENT, &event,
                   sizeof(event));

  nghttp3_settings_default(&ctx->h3settings);
  rc = nghttp3_conn_client_new(&ctx->h3conn, &ngh3_callbacks,
                               &ctx->h3settings, Curl_nghttp3_mem(), cf);
  if(rc) {
    failf(data, "error creating nghttp3 connection instance");
    return CURLE_OUT_OF_MEMORY;
  }
  rc = nghttp3_conn_bind_control_stream(ctx->h3conn, QS_CTRL_STREAM);
  if(!rc)
    rc = nghttp3_conn_bind_qpack_streams(ctx->h3conn, QS_QENC_STREAM,
                                         QS_QDEC_STREAM);
  if(rc) {
    failf(data, "error binding HTTP/3 streams: %s", nghttp3_strerror(rc));
    return CURLE_QUIC_CONNECT_ERROR;
  }
  return CURLE_OK;
}

static CURLcode cf_qs_connect(struct Curl_cfilter *cf,
                              struct Curl_easy *data,
                              bool *done)
{
  struct cf_qs_ctx *ctx = cf->ctx;
  CURLcode result = CURLE_OK;
  struct cf_call_data save;
  struct pollfd pfd;
  int error = 0;
  socklen_t elen = sizeof(error);

  if(cf->connected) {
    *done = TRUE;
    return CURLE_OK;
  }

  /* Connect the sub-chain */
  if(cf->next && !cf->next->connected) {
    result = Curl_conn_cf_connect(cf->next, data, done);
    if(result || !*done)
      return result;
  }

  *done = FALSE;
  CF_DATA_SAVE(save, cf, data);

  if(ctx->sock == CURL_SOCKET_BAD)
    ctx->sock = Curl_conn_cf_get_socket(cf->next, data);
  if(ctx->sock == CURL_SOCKET_BAD) {
    result = CURLE_COULDNT_CONNECT;
    goto out;
  }

  if(!ctx->shaking) {
    result = qs_handshake_start(cf, data);
    goto out;
  }

  /* writable when the handshake is done; an error, a hangup when not */
  pfd.fd = ctx->sock;
  pfd.events = POLLOUT;
  pfd.revents = 0;
  if(poll(&pfd, 1, 0) <= 0)
    goto out;
  if(pfd.revents & (POLLERR | POLLHUP)) {
    if(getsockopt(ctx->sock, SOL_SOCKET, SO_ERROR, &error, &elen) || !error)
      error = ECONNRESET;
    result = qs_handshake_result(data, error);
    goto out;
  }
  if(!(pfd.revents & POLLOUT))
    goto out;

  result = qs_h3_init(cf, data);
  if(result)
    goto out;
  ctx->handshake_at = *Curl_pgrs_now(data);
  CURL_TRC_CF(data, cf, "peer verified, h3 negotiated");
  cf->connected = TRUE;
  *done = TRUE;
  result = qs_progress_egress(cf, data);

out:
  if(result || *done)
    CURL_TRC_CF(data, cf, "connect -> %d, done=%d", (int)result, *done);
  CF_DATA_RESTORE(cf, save);
  return result;
}

static bool cf_qs_is_alive(struct Curl_cfilter *cf, struct Curl_easy *data,
                           bool *input_pending)
{
  struct cf_qs_ctx *ctx = cf->ctx;
  bool alive = FALSE;
  struct cf_call_data save;

  CF_DATA_SAVE(save, cf, data);
  *input_pending = FALSE;
  if(!ctx->h3conn || ctx->shutdown_started || ctx->closed)
    goto out;

  if(!cf->next || !cf->next->cft->is_alive(cf->next, data, input_pending))
    goto out;

  alive = TRUE;
  if(*input_pending) {
    CURLcode result;
    /* control frames, events or the close: no response comes on a
     * connection no transfer uses */
    *input_pending = FALSE;
    result = qs_progress_ingress(cf, data);
    CURL_TRC_CF(data, cf, "is_alive, progress ingress -> %d", (int)result);
    alive = !result && !ctx->closed;
  }

out:
  CF_DATA_RESTORE(cf, save);
  return alive;
}

static CURLcode cf_qs_query(struct Curl_cfilter *cf,
                            struct Curl_easy *data,
                            int query, int *pres1, void *pres2)
{
  struct cf_qs_ctx *ctx = cf->ctx;

  switch(query) {
  case CF_QUERY_MAX_CONCURRENT: {
    uint32_t n = Curl_multi_max_concurrent_streams(data->multi);
    *pres1 = (ctx->closed || ctx->shutdown_started) ? 0 :
             (n < INT_MAX) ? (int)n : INT_MAX;
    return CURLE_OK;
  }
  case CF_QUERY_HTTP_VERSION:
    *pres1 = 30;
    return CURLE_OK;
  case CF_QUERY_ALPN_NEGOTIATED: {
    const char **palpn = pres2;
    *palpn = cf->connected ? "h3" : NULL;
    return CURLE_OK;
  }
  default:
    break;
  }
  return cf->next ?
    cf->next->cft->query(cf->next, data, query, pres1, pres2) :
    CURLE_UNKNOWN_OPTION;
}

struct Curl_cftype Curl_cft_http3 = {
  "HTTP/3",
  CF_TYPE_IP_CONNECT | CF_TYPE_SSL | CF_TYPE_MULTIPLEX | CF_TYPE_HTTP,
  0,
  cf_qs_destroy,
  cf_qs_connect,
  cf_qs_shutdown,
  cf_qs_adjust_pollset,
  Curl_cf_def_data_pending,
  cf_qs_send,
  cf_qs_recv,
  cf_qs_cntrl,
  cf_qs_is_alive,
  Curl_cf_def_conn_keep_alive,
  cf_qs_query,
};

CURLcode Curl_cf_quic_sockets_create(struct Curl_cfilter **pcf,
                                     struct Curl_easy *data,
                                     struct Curl_peer *origin,
                                     struct Curl_peer *peer,
                                     struct connectdata *conn,
                                     struct Curl_sockaddr_ex *addr)
{
  struct cf_qs_ctx *ctx = NULL;
  struct Curl_cfilter *cf = NULL;
  CURLcode result;

  ctx = curlx_calloc(1, sizeof(*ctx));
  if(!ctx) {
    result = CURLE_OUT_OF_MEMORY;
    goto out;
  }
  ctx->sock = CURL_SOCKET_BAD;
  ctx->next_bidi = 0;
  Curl_bufcp_init(&ctx->stream_bufcp, H3_STREAM_CHUNK_SIZE,
                  H3_STREAM_POOL_SPARES);
  curlx_dyn_init(&ctx->scratch, CURL_MAX_HTTP_HEADER);
  Curl_u32_ptrset_init(&ctx->streams, h3_stream_set_free);
  ctx->initialized = TRUE;
  ctx->recvbuf = curlx_malloc(QS_RECV_SIZE);
  if(!ctx->recvbuf) {
    result = CURLE_OUT_OF_MEMORY;
    goto out;
  }
  result = Curl_ssl_peer_init(&ctx->ssl_peer, origin, peer, &conn->ssl_config,
                              "quic", TRNSPRT_QUIC);
  if(!result)
    result = Curl_cf_create(&cf, &Curl_cft_http3, ctx);
  if(result)
    goto out;
  cf->conn = conn;

  result = Curl_cf_udp_create(&cf->next, data, origin, peer, TRNSPRT_QUIC,
                              conn, addr, NULL, TRNSPRT_QUIC);
  if(result)
    goto out;
  cf->next->conn = cf->conn;
  cf->next->sockindex = cf->sockindex;

out:
  *pcf = (!result) ? cf : NULL;
  if(result) {
    if(cf)
      Curl_conn_cf_discard_chain(&cf, data);
    else if(ctx)
      cf_qs_ctx_free(ctx);
  }
  return result;
}

#endif /* !CURL_DISABLE_HTTP && USE_QUIC_SOCKETS && USE_NGHTTP3 */
