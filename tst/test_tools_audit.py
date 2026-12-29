#!/usr/bin/env python3
"""Audit regressions for pizdos services & tools (Bugs #38, #40, #41, #42, #43)
testing a specific compiled multicall `tools` binary inside the real pizdos VM:
- Bug #38: tmpfs 0-byte OP_WRITE at high offset must not extend file or trap
- Bug #40: pty leaving ICANON must clear VLNEXT literal state
- Bug #41a/b: gencat 10+ digit numbers fail cleanly & preserve non-EINVAL errno
- Bug #41c: blk corrupted GPT table.entries must not overflow-trap
- Bug #42: parseFd/ready invalid or >= 2^31 must not return 0 (stdin) or trap
- Bug #43: devfs failed OP_REGISTER must not leave orphaned empty dirs

    test_tools_audit.py <vm> <rootfs> <tools_exe>
"""
import base64
from pathlib import Path
import sys

import system

SCRIPT = r"""\
cp /dev/blk/tools/data /run/tools
chmod +x /run/tools
for name in tmpfs pty gencat blk devfs; do
    ln -sf /run/tools /run/$name
done

python3 - <<'PY'
import errno, fcntl, os, select, signal, socket, struct, subprocess, termios, time

failed = []

def run_check(label, fn):
    try:
        fn()
        print(f"PASS {label}", flush=True)
    except Exception as e:
        print(f"FAIL {label}: {e}", flush=True)
        failed.append(f"{label}: {e}")

# Wire protocol helpers (lib/protocol/sk/wire.sk):
# Header = 6 * u32 (op, arg, uid, gid, pgrp, sid)
FS_LOOKUP   = 32
FS_CREATE   = 37
FS_OPEN     = 36
FS_ROOT     = 50
FS_NOTICE   = 51
OP_WRITE    = 65
OP_FSTAT    = 67
OP_REGISTER = 97
OP_OK       = 128
OP_ERR      = 129

def send_req(sock, op, arg=0, body=b"", fds=()):
    hdr = struct.pack("<6I", op, arg, 0, 0, 0, 0)
    anc = [(socket.SOL_SOCKET, socket.SCM_RIGHTS, struct.pack(f"<{len(fds)}i", *fds))] if fds else []
    sock.sendmsg([hdr + body], anc)

def recv_rep(sock, skip_notice=False):
    while True:
        data, anc, _, _ = sock.recvmsg(4096, socket.CMSG_SPACE(16))
        assert len(data) >= 24, f"short reply ({len(data)} bytes) — daemon died!"
        op, arg = struct.unpack_from("<2I", data, 0)
        fds = []
        for level, ctype, cdata in anc:
            if level == socket.SOL_SOCKET and ctype == socket.SCM_RIGHTS:
                n = len(cdata) // 4
                fds.extend(struct.unpack(f"<{n}i", cdata[:n * 4]))
        if skip_notice and op == FS_NOTICE:
            for fd in fds:
                os.close(fd)
            continue
        return op, arg, data[24:], fds

def call_write(fsock, count, off, mem_fd):
    # On open-file endpoints (e.answers == false), the last fd in SCM_RIGHTS is
    # the reply channel (call.to) and fd[0] is the memory fd (call.memory()).
    r1, r2 = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    try:
        send_req(fsock, OP_WRITE, count, struct.pack("<QI", off, 4), fds=[mem_fd, r2.fileno()])
        r2.close()
        return recv_rep(r1)
    finally:
        r1.close()

# ---- Bug #38: tmpfs 0-byte OP_WRITE at high offset & > 2^32, plus INT64_MAX write ----
def check_tmpfs():
    s1, s2 = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    os.set_inheritable(s2.fileno(), True)
    proc = subprocess.Popen(["/run/tmpfs", str(s2.fileno())], pass_fds=(s2.fileno(),))
    s2.close()
    try:
        send_req(s1, FS_ROOT)
        op, _, body, _ = recv_rep(s1)
        assert op == OP_OK, f"FS_ROOT failed: {op}"
        root_ino = struct.unpack_from("<Q", body, 0)[0]

        send_req(s1, FS_CREATE, os.O_RDWR, struct.pack("<QI", root_ino, 0o644) + b"z")
        op, _, _, fds = recv_rep(s1)
        assert op == OP_OK and len(fds) == 1, f"FS_CREATE failed: op={op} fds={fds}"
        fsock = socket.fromfd(fds[0], socket.AF_UNIX, socket.SOCK_SEQPACKET)
        os.close(fds[0])
        mem_fd = os.open("/run/zero_mem", os.O_RDWR | os.O_CREAT | os.O_TRUNC, 0o644)
        try:
            # 0-byte pwrite at offset 10_000_000 (flags=4 -> io.there=true)
            op, arg, _, _ = call_write(fsock, 0, 10_000_000, mem_fd)
            assert op == OP_OK and arg == 0, f"0-byte pwrite at 10MB failed: op={op} arg={arg}"

            send_req(fsock, OP_FSTAT)
            op, _, st, _ = recv_rep(fsock)
            assert op == OP_OK
            size = struct.unpack_from("<Q", st, 8)[0]
            assert size == 0, f"0-byte pwrite extended file to {size}"

            # 0-byte pwrite at offset 1 << 40 (must NOT trap on usize(off)!)
            op, arg, _, _ = call_write(fsock, 0, 1 << 40, mem_fd)
            assert op == OP_OK and arg == 0, f"0-byte pwrite at 1<<40 failed: op={op} arg={arg}"

            # 1-byte pwrite at INT64_MAX must fail with EFBIG (not overflow to/pos)
            op, arg, _, _ = call_write(fsock, 1, (1 << 63) - 1, mem_fd)
            assert op == OP_ERR and arg == errno.EFBIG, f"pwrite at INT64_MAX: op={op} arg={arg}"
        finally:
            os.close(mem_fd)
            fsock.close()
    finally:
        s1.close()
        proc.terminate()
        proc.wait(timeout=3)

run_check("Bug38_tmpfs", check_tmpfs)

# ---- Bug #43: devfs failed OP_REGISTER leaves no orphaned dirs ----
# Run before check_pty while /dev/* already exist so spawned system services exit fast.
def check_devfs_orphan():
    s1, s2 = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    os.set_inheritable(s2.fileno(), True)
    proc = subprocess.Popen(
        ["/run/devfs", str(s2.fileno())],
        pass_fds=(s2.fileno(),),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    s2.close()
    try:
        send_req(s1, FS_ROOT)
        op, _, body, _ = recv_rep(s1, skip_notice=True)
        assert op == OP_OK
        root_ino = struct.unpack_from("<Q", body, 0)[0]

        send_req(s1, FS_LOOKUP, 0, struct.pack("<Q", root_ino) + b"init")
        op, _, body, _ = recv_rep(s1, skip_notice=True)
        assert op == OP_OK
        init_ino = struct.unpack_from("<Q", body, 0)[0]

        send_req(s1, FS_LOOKUP, 0, struct.pack("<Q", init_ino) + b"ctl")
        op, _, body, _ = recv_rep(s1, skip_notice=True)
        assert op == OP_OK
        ctl_ino = struct.unpack_from("<Q", body, 0)[0]

        send_req(s1, FS_OPEN, os.O_RDWR, struct.pack("<Q", ctl_ino))
        op, _, _, fds = recv_rep(s1, skip_notice=True)
        assert op == OP_OK and len(fds) == 1
        ctl = socket.fromfd(fds[0], socket.AF_UNIX, socket.SOCK_SEQPACKET)
        os.close(fds[0])
        try:
            d1, d2 = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
            send_req(ctl, OP_REGISTER, 0o020644, b"base/leaf\0", fds=[d2.fileno()])
            d2.close()
            op, _, _, _ = recv_rep(ctl)
            assert op == OP_OK, f"initial register failed: {op}"

            d3, d4 = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
            try:
                send_req(ctl, OP_REGISTER, 0o020644, b"base/leaf\0", fds=[d4.fileno()])
                op, arg, _, _ = recv_rep(ctl)
                assert op == OP_ERR and arg == errno.EEXIST, f"expected EEXIST, got op={op} arg={arg}"

                send_req(ctl, OP_REGISTER, 0o020644, b"base/leaf/child\0", fds=[d4.fileno()])
                op, arg, _, _ = recv_rep(ctl)
                assert op == OP_ERR and arg == errno.ENOTDIR, f"expected ENOTDIR, got op={op} arg={arg}"

                send_req(ctl, OP_REGISTER, 0o020644, b"orphan_a/orphan_b/\0", fds=[d4.fileno()])
                op, arg, _, _ = recv_rep(ctl)
                assert op == OP_ERR and arg == errno.EINVAL, f"expected EINVAL, got op={op} arg={arg}"

                send_req(s1, FS_LOOKUP, 0, struct.pack("<Q", root_ino) + b"orphan_a")
                op2, arg2, _, _ = recv_rep(s1, skip_notice=True)
                assert op2 == OP_ERR and arg2 == errno.ENOENT, (
                    f"orphaned dir 'orphan_a' left behind (op={op2}, arg={arg2})!"
                )
            finally:
                d3.close()
                d4.close()
                d1.close()
        finally:
            ctl.close()
    finally:
        s1.close()
        proc.terminate()
        proc.wait(timeout=3)

run_check("Bug43_devfs_orphan", check_devfs_orphan)

# ---- Bug #40: pty leaving ICANON must clear t.literal ----
def check_pty():
    # Mount an isolated /run/devfs on /run/jail/dev and test /run/pty inside
    # chroot("/run/jail") so we never disturb the boot /bin/pty backing console.
    os.makedirs("/run/jail/dev", exist_ok=True)
    os.makedirs("/run/jail/run", exist_ok=True)
    open("/run/jail/run/pty", "wb").write(open("/run/tools", "rb").read())
    os.chmod("/run/jail/run/pty", 0o755)
    sock_path = "/run/pty_devfs.sock"
    if os.path.exists(sock_path):
        os.unlink(sock_path)
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    srv.bind(sock_path)
    srv.listen(1)
    acc_pid = os.fork()
    if acc_pid == 0:
        conn, _ = srv.accept()
        srv.close()
        os.set_inheritable(conn.fileno(), True)
        devnull = os.open("/dev/null", os.O_RDWR)
        os.dup2(devnull, 1)
        os.dup2(devnull, 2)
        os.close(devnull)
        os.execv("/run/devfs", ["/run/devfs", str(conn.fileno())])
    srv.close()
    try:
        mnt = subprocess.run(["mount", "/run/jail/dev", sock_path], capture_output=True)
        assert mnt.returncode == 0, f"mount isolated devfs failed: {mnt.stderr!r}"
        err_r, err_w = os.pipe()
        pid = os.fork()
        if pid == 0:
            os.close(err_r)
            try:
                os.chroot("/run/jail")
                os.chdir("/")
                r_fd, w_fd = os.pipe()
                os.set_inheritable(w_fd, True)
                proc = subprocess.Popen(["/run/pty", "-r", str(w_fd)], pass_fds=(w_fd,))
                os.close(w_fd)
                os.read(r_fd, 1)
                os.close(r_fd)
                try:
                    m = os.open("/dev/ptmx", os.O_RDWR | os.O_NOCTTY)
                    fcntl.ioctl(m, 0x40045431, struct.pack("i", 0))
                    ptn = struct.unpack("I", fcntl.ioctl(m, 0x80045430, b"\0\0\0\0"))[0]
                    s = os.open(f"/dev/pts/{ptn}", os.O_RDWR | os.O_NOCTTY)
                    try:
                        attrs = termios.tcgetattr(s)
                        attrs[3] |= termios.ICANON | termios.IEXTEN
                        termios.tcsetattr(s, termios.TCSANOW, attrs)
                        os.write(m, b"\x16")  # ^V (VLNEXT)
                        time.sleep(0.05)
                        attrs = termios.tcgetattr(s)
                        attrs[3] &= ~termios.ICANON
                        attrs[6][termios.VMIN] = 1
                        attrs[6][termios.VTIME] = 0
                        termios.tcsetattr(s, termios.TCSANOW, attrs)
                        os.write(m, b"Z")
                        r, _, _ = select.select([s], [], [], 1.0)
                        assert r == [s], "first byte after ^V + leaving ICANON was swallowed!"
                        got = os.read(s, 1)
                        assert got == b"Z", f"expected b'Z', got {got!r}"
                    finally:
                        os.close(s)
                        os.close(m)
                finally:
                    proc.terminate()
                    proc.wait(timeout=3)
                os.close(err_w)
                os._exit(0)
            except Exception as e:
                os.write(err_w, str(e).encode())
                os.close(err_w)
                os._exit(1)
        os.close(err_w)
        msg = os.read(err_r, 4096).decode(errors="replace")
        os.close(err_r)
        _, status = os.waitpid(pid, 0)
        assert status == 0, msg or f"pty child exited with status {status}"
    finally:
        subprocess.run(["umount", "/run/jail/dev"], capture_output=True)
        os.kill(acc_pid, signal.SIGTERM)
        os.waitpid(acc_pid, 0)

run_check("Bug40_pty", check_pty)

# ---- Bug #41a/b: gencat overflow & non-EINVAL error ----
def check_gencat():
    open("/run/huge.msg", "w").write("$set 99999999999\n1 hello\n")
    p1 = subprocess.run(["/run/gencat", "/run/huge.cat", "/run/huge.msg"], capture_output=True)
    assert p1.returncode == 1, f"overflow rc={p1.returncode} stderr={p1.stderr!r}"

    os.makedirs("/run/catdir", exist_ok=True)
    open("/run/ok.msg", "w").write("$set 1\n1 hello\n")
    p2 = subprocess.run(["/run/gencat", "/run/catdir", "/run/ok.msg"], capture_output=True)
    assert p2.returncode == 1 and b"not a message catalog" not in p2.stderr, (
        f"EISDIR misreported: rc={p2.returncode} stderr={p2.stderr!r}"
    )

run_check("Bug41ab_gencat", check_gencat)

# ---- Bug #41c: blk corrupted GPT table.entries overflow ----
def check_blk_gpt():
    img_path = "/run/badgpt.img"
    buf = bytearray(4096)
    # GPT header at sector 1 (offset 512):
    # magic(8), rev(4), size(4), crc(4), rsv(4), cur(8), bak(8), first(8), last(8), guid(16),
    # entries(8) @ +72, count(4) @ +80, entrySize(4) @ +84
    buf[512:520] = b"EFI PART"
    struct.pack_into("<QII", buf, 512 + 72, 0xFFFF_FFFF_FFFF_FFFF, 4, 128)
    open(img_path, "wb").write(buf)
    img_fd = os.open(img_path, os.O_RDONLY)
    r_fd, w_fd = os.pipe()
    os.set_inheritable(img_fd, True)
    os.set_inheritable(w_fd, True)
    proc = subprocess.Popen(["/run/blk", "-r", str(w_fd), "badgpt", str(img_fd)], pass_fds=(w_fd, img_fd), stderr=subprocess.PIPE)
    os.close(w_fd)
    os.close(img_fd)
    try:
        os.read(r_fd, 1)
        os.close(r_fd)
        time.sleep(0.05)
        rc = proc.poll()
        assert rc is None, f"blk crashed on corrupt GPT (rc={rc} stderr={proc.stderr.read()!r})"
        assert os.path.exists("/dev/blk/badgpt/data"), "blk did not register /dev/blk/badgpt/data"
    finally:
        proc.terminate()
        proc.wait(timeout=3)

run_check("Bug41c_blk_gpt", check_blk_gpt)

# ---- Bug #42: parseFd & ready invalid / >= 2^31 ----
def check_parse_fd():
    # Pipe open on stdin so if tmpfs wrongly uses fd 0 (stdin), it hangs instead of failing!
    r_in, w_in = os.pipe()
    try:
        for bad in ("notanumber", "3000000000"):
            try:
                p = subprocess.run(["/run/tmpfs", bad], stdin=r_in, capture_output=True, timeout=1.5)
            except subprocess.TimeoutExpired:
                raise AssertionError(f"tmpfs {bad!r} hung on stdin (parseFd returned 0!)")
            assert p.returncode != 0 and b"number does not fit" not in p.stderr, (
                f"tmpfs {bad!r} bad exit rc={p.returncode} stderr={p.stderr!r}"
            )
    finally:
        os.close(r_in)
        os.close(w_in)

run_check("Bug42_parsefd", check_parse_fd)

if failed:
    raise SystemExit("FAILURES:\n" + "\n".join(failed))
print("ALL_TOOLS_AUDIT_OK")
PY
"""


def main():
    vm, rootfs, tools_exe = sys.argv[1:4]
    env = {"VM_MEMORY_TAIL": "strict", "VM_TAIL_PROFILE": ""}
    res = system.shell(vm, rootfs, SCRIPT, flags=("--disk", f"tools={tools_exe}"), env=env, timeout=90)
    text = res.stdout.decode(errors="replace")
    if res.returncode != 0 or "ALL_TOOLS_AUDIT_OK" not in text:
        raise SystemExit(
            f"test_tools_audit failed (status={res.returncode}):\n"
            f"stdout:\n{text}\nstderr:\n{res.stderr.decode(errors='replace')}"
        )
    print("tools audit: tmpfs, pty, gencat, blk, parseFd, devfs OK")


if __name__ == "__main__":
    main()
