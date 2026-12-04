#!/usr/bin/env python3
"""QUIC's sockets in the system, quic's (bin/quic), on the loopback's
stack, which devfs starts always: tst/quic_sockets.cpp, which the test
hands the system with the certificates of tst/quic, an authority's, a
server's of EC's and one of RSA's for localhost, and an authority's that
signed neither, its server a child and its client the parent, the
client's trust SSL_CERT_FILE's. The handshake of each, a text and its
echo on a stream, two streams at once, a megabyte sent and read back as
it comes, a stream one way, the control of sendmsg and recvmsg, and the
errors of what a socket of QUIC's refuses; the handshakes that fail of a
name, of authorities, the system's among them, of protocols, and of a
trust store there is none of, and their server's side of each; the
handshake of a socket that does not block, EINPROGRESS, done when the
socket is writable, and the events of a stream the server resets and of
one it stops, after which a send to it fails; and the control of a
socket of the stack's and of a pair, which they refuse.

    test_quic.py <vm> <rootfs> <quic_sockets> <certificates.tar>
"""
import base64
import sys
import tarfile

import system

SCRIPT = """\
for i in $(seq 100); do grep -q '^stack lo ' /dev/sockmgr/ctl && break; sleep 0.1; done
ls /dev/quic
mkdir /run/quic
{files}base64 -d > /run/quic_sockets <<'PROGRAM'
{program}
PROGRAM
chmod +x /run/quic_sockets
SSL_CERT_FILE=/run/quic/ca.pem /run/quic_sockets /run/quic
"""

WANT = """\
socket
handshake: ok, ALPN sample
again: Invalid argument
recv on 0: "hello" fin
recv on 4: "one"
recv on 8: "two"
recv on 4: "" fin
recv on 8: "" fin
send on a stream ended: -1 Invalid argument
send of nothing: -1 Message too long
send on a stream not the next: -1 Invalid argument
megabyte on 12: 1048576 sent, 1048576 back, the same
recv on 3: "uni" fin
sendmsg: 3
recvmsg with no room for the control: "raw", MSG_CTRUNC 1, fin 1
sendmsg of a header that says no size: -1 Invalid argument
sendmsg of QUIC_HANDSHAKE_INFO: -1 Invalid argument
recv with nothing come: -1 Resource temporarily unavailable
a name the certificate has not: Key was rejected by service
authorities not its own: Key was rejected by service
the system's authorities: Key was rejected by service
protocols the server has none of: Connection refused
RSA's, not blocking: Operation now in progress
poll: 1 POLLOUT
SO_ERROR: 0
recv on 0: "rsa" fin
event of stream 4: state 10, error 7
event of stream 8: state 4, error 9
send on a stream its server stopped: -1 Invalid argument
keys of PSK: Operation not supported
a handshake not connected: Transport endpoint is not connected
no trust store: No such file or directory
socket of AF_INET6: -1 Address family not supported by protocol
UDP's sendmsg with control: -1 Invalid argument
a pair's sendmsg with control: -1 Invalid argument
server: exit 0
server 0: from 127.0.0.1, handshake ok, ALPN sample
server 0: recv: Transport endpoint is not connected
server 1: from 127.0.0.1, handshake Connection refused
server 2: from 127.0.0.1, handshake Connection refused
server 3: from 127.0.0.1, handshake Connection refused
server 4: from 127.0.0.1, handshake Connection refused
server 5: from 127.0.0.1, handshake ok, ALPN sample
server 5: recv: Transport endpoint is not connected
"""


def main():
    vm, rootfs, program, certificates = sys.argv[1:5]
    files = ""

    with tarfile.open(certificates) as archive:
        for entry in sorted(archive.getmembers(), key=lambda e: e.name):
            if entry.isfile():
                text = archive.extractfile(entry).read().decode()
                files += f"cat > /run/quic/{entry.name} <<'PEM'\n{text}PEM\n"

    with open(program, "rb") as f:
        encoded = base64.encodebytes(f.read()).decode()

    r = system.shell(vm, rootfs, SCRIPT.format(files=files, program=encoded.rstrip("\n")), timeout=300)
    out, err = r.stdout.decode(errors="replace"), r.stderr.decode(errors="replace")

    if r.returncode != 0 or out != WANT:
        print(f"FAIL quic: exit {r.returncode}\n{out}\nwant\n{WANT}\n{err[-3000:]}")
        sys.exit(1)

    print("ok quic")


if __name__ == "__main__":
    main()
