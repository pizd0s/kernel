#ifndef HEADER_CURL_VQUIC_CF_QUIC_H
#define HEADER_CURL_VQUIC_CF_QUIC_H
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
 * SPDX-License-Identifier: curl
 *
 ***************************************************************************/
/*
 * HTTP/3 over the system's QUIC sockets, IPPROTO_QUIC's (bin/curl/cf-quic.c,
 * which bin/curl/make.py puts in lib/vquic beside this).
 */
#include "curl_setup.h"

#if !defined(CURL_DISABLE_HTTP) && defined(USE_QUIC_SOCKETS) && \
  defined(USE_NGHTTP3)

struct Curl_cfilter;
struct Curl_easy;
struct Curl_peer;
struct Curl_sockaddr_ex;
struct connectdata;

void Curl_quic_sockets_ver(char *p, size_t len);

CURLcode Curl_cf_quic_sockets_create(struct Curl_cfilter **pcf,
                                     struct Curl_easy *data,
                                     struct Curl_peer *origin,
                                     struct Curl_peer *peer,
                                     struct connectdata *conn,
                                     struct Curl_sockaddr_ex *addr);

#endif

#endif /* HEADER_CURL_VQUIC_CF_QUIC_H */
