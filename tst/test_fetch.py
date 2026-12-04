#!/usr/bin/env python3
"""curl and wget in the system (bin/curl, bin/wget), over vm's network
(--net), to the host's servers behind its gateway, host.internal: one of
HTTP, one of HTTPS of TLS 1.3 and one of TLS 1.2 alone, theirs the
certificate of tst/fetch for host.internal, of the test's authority,
which the system's are not. Each fetches a text, a megabyte, a text gzip
encoded, a redirect, a page there is none of and a POST's echo, over
HTTPS with the test's authority, the program's and SSL_CERT_FILE's; the
system's authorities (/etc/ssl/certs/ca-certificates.crt, Mozilla's),
another authority and the address for the name, which the certificate
has not, fail, but where the check is off; and the server's key pinned,
and another key, which fails. curl's --http3 to the host's, which has no
HTTP/3, is HTTP/1.1's over TCP.

And HTTP/3, curl's over quic's sockets: tst/h3_server.cpp, which the test
hands the system, serves on the loopback with tst/quic's certificate for
localhost, and curl fetches of it a text, a megabyte, a megabyte POSTed
and echoed, a page there is none of and a stream the server resets, two
on one connection and three at once; authorities not its own fail, and
-k, quic's handshake verifying always, is none of HTTP/3's.

    test_fetch.py <vm> <rootfs> <certificates.tar> <h3_server> <quic certificates.tar>
"""
import base64
import gzip
import hashlib
import http.server
import ssl
import sys
import tarfile
import tempfile
import threading
from pathlib import Path

import system

TEXT = b"hello from the host\n"
BIG = bytes((i * 131 + 7) % 256 for i in range(1 << 20))
COMPRESSED = b"compressed by the host\n" * 64

# The server's key, SHA-256 of its SubjectPublicKeyInfo, as curl and wget
# pin it: openssl x509 -in tst/fetch/server.pem -pubkey -noout | openssl
# pkey -pubin -outform der | openssl dgst -sha256 -binary | base64
PIN = "sha256//StHxtrdAW7/PN2JteOoCtO75qiz2tf1QfqqBymlnQhs="
OTHER_PIN = "sha256//AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="

SCRIPT = """\
for i in $(seq 100); do grep -q '^stack 0 ' /dev/sockmgr/ctl && break; sleep 0.1; done
mkdir /run/fetch && cd /run/fetch
{files}H=http://host.internal:{http}
T=https://host.internal:{https}
A=https://192.168.127.254:{https}
O=https://host.internal:{old}
echo "curl over HTTP: $(curl -sS $H/hello)"
echo "wget over HTTP: $(wget -q -O - $H/hello)"
echo "curl over HTTPS: $(curl -sS --cacert ca.pem $T/hello)"
echo "wget over HTTPS: $(wget -q --ca-certificate=ca.pem -O - $T/hello)"
echo "curl over TLS 1.2: $(curl -sS --cacert ca.pem $O/hello)"
echo "wget over TLS 1.2: $(wget -q --ca-certificate=ca.pem -O - $O/hello)"
wget -q --secure-protocol=TLSv1_3 --ca-certificate=ca.pem -O - $O/hello; echo "wget of TLS 1.3 alone over TLS 1.2: $?"
curl -sS --cacert ca.pem $T/big | sha256sum
wget -q --ca-certificate=ca.pem -O big $T/big && sha256sum < big
curl -sS --compressed --cacert ca.pem $T/gzip | uniq -c
wget -q --compression=gzip --ca-certificate=ca.pem -O - $T/gzip | uniq -c
echo "curl -L: $(curl -sSL $H/redirect)"
echo "wget's redirect: $(wget -q -O - $H/redirect)"
curl -sS -o /dev/null -w 'curl of a page there is none of: %{{http_code}}\\n' $H/missing
wget -q -O - $H/missing; echo "wget of a page there is none of: $?"
echo "curl's POST: $(curl -sS -d 'posted text' $H/echo)"
echo "wget's POST: $(wget -q --post-data='posted text' -O - $H/echo)"
sed -n 2p /etc/ssl/certs/ca-certificates.crt
echo "curl of SSL_CERT_FILE: $(SSL_CERT_FILE=ca.pem curl -sS $T/hello)"
echo "wget of SSL_CERT_FILE: $(SSL_CERT_FILE=ca.pem wget -q -O - $T/hello)"
curl -sS $T/hello > /dev/null 2> err; echo "curl of the system's authorities: $? $(head -1 err)"
wget -nv -O /dev/null $T/hello 2> err; echo "wget of the system's authorities: $? $(head -1 err)"
curl -sS --cacert other.pem $T/hello > /dev/null 2> err; echo "curl of authorities not its own: $? $(head -1 err)"
wget -nv --ca-certificate=other.pem -O /dev/null $T/hello 2> err; echo "wget of authorities not its own: $? $(head -1 err)"
curl -sS --cacert ca.pem $A/hello > /dev/null 2> err; echo "curl of an address the certificate has not: $? $(head -1 err)"
wget -nv --ca-certificate=ca.pem -O /dev/null $A/hello 2> err; echo "wget of an address the certificate has not: $? $(head -1 err)"
echo "curl -k: $(curl -sSk $A/hello)"
echo "wget --no-check-certificate: $(wget -q --no-check-certificate -O - $A/hello)"
echo "curl of the key pinned: $(curl -sS --cacert ca.pem --pinnedpubkey '{pin}' $T/hello)"
echo "wget of the key pinned: $(wget -q --ca-certificate=ca.pem --pinnedpubkey='{pin}' -O - $T/hello)"
curl -sS --cacert ca.pem --pinnedpubkey '{other}' $T/hello > /dev/null 2> err; echo "curl of another key pinned: $? $(head -1 err)"
wget -nv --ca-certificate=ca.pem --pinnedpubkey='{other}' -O /dev/null $T/hello 2> err; echo "wget of another key pinned: $? $(head -1 err)"
curl --http3 -sS --cacert ca.pem -o /dev/null -w 'curl --http3 to a server of none: %{{http_version}}\n' $T/hello
base64 -d > /run/h3 <<'PROGRAM'
{h3}
PROGRAM
chmod +x /run/h3
mkdir /run/h3d
{quic}/run/h3 4433 /run/h3d/server.key /run/h3d/server.pem 8 /run/h3d/ready 2> /run/h3d/err &
for i in $(seq 100); do test -e /run/h3d/ready && break; sleep 0.1; done
Q=https://localhost:4433
C="curl --http3-only -sS --cacert /run/h3d/ca.pem"
echo "curl over HTTP/3: $($C -w ' %{{http_version}}' $Q/hello | xargs)"
$C $Q/big | sha256sum
$C --data-binary @big $Q/echo | sha256sum
$C -o /dev/null -w 'HTTP/3 of a page there is none of: %{{http_code}}\n' $Q/nope
$C $Q/reset > /dev/null 2> err; echo "HTTP/3 of a stream reset: $? $(head -1 err)"
curl --http3-only -sS --cacert /run/h3d/other.pem $Q/hello > /dev/null 2>&1; echo "HTTP/3 of authorities not its own: $?"
curl --http3-only -sSk $Q/hello > /dev/null 2>&1; echo "HTTP/3 of -k: $?"
echo "connections of two transfers: $($C -o /dev/null -o /dev/null -w '%{{num_connects}}\n' $Q/hello $Q/hello | xargs)"
$C -Z -o a -o b -o c $Q/big $Q/big $Q/big && sha256sum a b c
wait; echo "the HTTP/3 server: $?"
cat /run/h3d/err
"""

WANT = """\
curl over HTTP: hello from the host
wget over HTTP: hello from the host
curl over HTTPS: hello from the host
wget over HTTPS: hello from the host
curl over TLS 1.2: hello from the host
wget over TLS 1.2: hello from the host
wget of TLS 1.3 alone over TLS 1.2: 4
{big}  -
{big}  -
     64 compressed by the host
     64 compressed by the host
curl -L: hello from the host
wget's redirect: hello from the host
curl of a page there is none of: 404
wget of a page there is none of: 8
curl's POST: posted text
wget's POST: posted text
## Bundle of CA Root Certificates
curl of SSL_CERT_FILE: hello from the host
wget of SSL_CERT_FILE: hello from the host
curl of the system's authorities: 60 curl: (60) mbedTLS: The certificate is not correctly signed by the trusted CA
wget of the system's authorities: 5 ERROR: The certificate of ‘host.internal’ is not trusted.
curl of authorities not its own: 60 curl: (60) mbedTLS: The certificate is not correctly signed by the trusted CA
wget of authorities not its own: 5 ERROR: The certificate of ‘host.internal’ is not trusted.
curl of an address the certificate has not: 60 curl: (60) mbedTLS: The certificate Common Name (CN) does not match with the expected CN
wget of an address the certificate has not: 5 ERROR: The certificate's owner does not match hostname ‘192.168.127.254’
curl -k: hello from the host
wget --no-check-certificate: hello from the host
curl of the key pinned: hello from the host
wget of the key pinned: hello from the host
curl of another key pinned: 90 curl: (90) SSL public key does not match pinned public key
wget of another key pinned: 5 The public key does not match pinned public key!
curl --http3 to a server of none: 1.1
curl over HTTP/3: hello over HTTP/3 3
{big}  -
{big}  -
HTTP/3 of a page there is none of: 404
HTTP/3 of a stream reset: 95 curl: (95) HTTP/3 stream 0 reset by server (error 0x102 INTERNAL_ERROR)
HTTP/3 of authorities not its own: 60
HTTP/3 of -k: 4
connections of two transfers: 1 0
{big}  a
{big}  b
{big}  c
the HTTP/3 server: 0
"""


class Handler(http.server.BaseHTTPRequestHandler):
    """The pages: /hello's text, /big's megabyte, /gzip's text, gzip's
    of a client that takes it, /redirect to /hello, /echo of a POST's body,
    and none else."""

    protocol_version = "HTTP/1.1"

    def answer(self, status, body, headers=()):
        self.send_response(status)

        for name, value in headers:
            self.send_header(name, value)

        self.send_header("Content-Length", str(len(body)))
        self.end_headers()

        if self.command != "HEAD":
            self.wfile.write(body)

    def do_GET(self):
        if self.path == "/hello":
            self.answer(200, TEXT)
        elif self.path == "/big":
            self.answer(200, BIG)
        elif self.path == "/gzip" and "gzip" in self.headers.get("Accept-Encoding", ""):
            self.answer(200, gzip.compress(COMPRESSED, mtime=0), [("Content-Encoding", "gzip")])
        elif self.path == "/gzip":
            self.answer(200, COMPRESSED)
        elif self.path == "/redirect":
            self.answer(302, b"", [("Location", "/hello")])
        else:
            self.answer(404, b"no such page\n")

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        self.answer(200, body if self.path == "/echo" else b"")

    def log_message(self, format, *args):
        pass


class Server(http.server.ThreadingHTTPServer):
    """The host's server on its loopback, which the system's gateway is to
    it: of TLS when it has a context, its handshake each connection's own
    thread's, where a client that refuses the certificate fails it
    alone."""

    daemon_threads = True

    def __init__(self, context=None):
        super().__init__(("127.0.0.1", 0), Handler)
        self.context = context

    def get_request(self):
        connection, address = super().get_request()

        if self.context:
            connection = self.context.wrap_socket(connection, server_side=True, do_handshake_on_connect=False)

        return connection, address

    def handle_error(self, request, client_address):
        pass


def serve(context=None):
    server = Server(context)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    return server.server_address[1]


def tls(directory, newest):
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(f"{directory}/server.pem", f"{directory}/server.key")

    if not newest:
        context.maximum_version = ssl.TLSVersion.TLSv1_2

    return context


def main():
    vm, rootfs, certificates, h3, quic = sys.argv[1:6]
    files = ""
    quic_files = ""

    with tarfile.open(quic) as archive:
        for entry in sorted(archive.getmembers(), key=lambda e: e.name):
            if entry.isfile() and entry.name in ("ca.pem", "other.pem", "server.pem", "server.key"):
                quic_files += f"cat > /run/h3d/{entry.name} <<'PEM'\n{archive.extractfile(entry).read().decode()}PEM\n"

    with open(h3, "rb") as f:
        program = base64.encodebytes(f.read()).decode().rstrip("\n")

    with tempfile.TemporaryDirectory(prefix="pizdos-fetch-") as directory:
        with tarfile.open(certificates) as archive:
            for entry in sorted(archive.getmembers(), key=lambda e: e.name):
                if entry.isfile():
                    data = archive.extractfile(entry).read()
                    (Path(directory) / entry.name).write_bytes(data)

                    if entry.name.endswith(".pem") and entry.name != "server.pem":
                        files += f"cat > {entry.name} <<'PEM'\n{data.decode()}PEM\n"

        ports = {"http": serve(), "https": serve(tls(directory, True)), "old": serve(tls(directory, False))}

    script = SCRIPT.format(files=files, pin=PIN, other=OTHER_PIN, h3=program, quic=quic_files, **ports)
    r = system.shell(vm, rootfs, script, ("--net",), timeout=600)
    out, err = r.stdout.decode(errors="replace"), r.stderr.decode(errors="replace")
    want = WANT.format(big=hashlib.sha256(BIG).hexdigest())

    if r.returncode != 0 or out != want:
        print(f"FAIL fetch: exit {r.returncode}\n{out}\nwant\n{want}\n{err[-3000:]}")
        sys.exit(1)

    print("ok fetch")


if __name__ == "__main__":
    main()
