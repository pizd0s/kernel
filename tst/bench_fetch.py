#!/usr/bin/env python3
"""How fast the system fetches, against the host: the same server and the
same client on one machine, busybox's httpd serving a file of SIZE MiB on
the loopback and wget or curl fetching it to /dev/null; on the host its
busybox and its clients, in the system the system's, httpd started in it.
The best of each client's runs, in seconds and MB/s; a client's first run
in the system compiles it, and the best is of those after. With --perf,
vm runs under perf record, which counts only while the clients' timed runs
do, not the boot, nor a client's first run, which compiles it; the
module's functions are named by vm's jitdump (VM_PERFMAP), and perf's
report is DIR/report.txt. A benchmark, no test: nothing passes or fails.

    bench_fetch.py <vm> <rootfs> [--size MiB] [--runs N] [--client wget|curl]... [--perf DIR]
"""
import argparse
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

CLIENTS = ["wget", "curl"]


def fetch(client, url):
    if client == "wget":
        return ["wget", "-q", "-O", "/dev/null", url]

    return ["curl", "-s", "-o", "/dev/null", url]


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def host(size, runs, clients):
    """The host's busybox httpd and clients: the best seconds of each."""
    best = {}

    with tempfile.TemporaryDirectory(prefix="pizdos-bench-") as root:
        with open(Path(root) / "file", "wb") as f:
            f.truncate(size << 20)

        port = free_port()
        server = subprocess.Popen(["busybox", "httpd", "-f", "-p", f"127.0.0.1:{port}", "-h", root])

        try:
            time.sleep(0.5)

            for client in clients:
                if not shutil.which(client):
                    continue

                for _ in range(runs):
                    start = time.monotonic()
                    subprocess.run(fetch(client, f"http://127.0.0.1:{port}/file"), check=True)
                    took = time.monotonic() - start
                    best[client] = min(best.get(client, took), took)
        finally:
            server.kill()
            server.wait()

    return best


def system(vm, rootfs, size, runs, clients, perf):
    """The system's httpd and clients, by the shell's time: the best
    seconds of each but its first run."""
    lines = ["for i in $(seq 100); do grep -q '^stack lo ' /dev/sockmgr/ctl && break; sleep 0.1; done",
             "mkdir -p /run/www", f"dd if=/dev/zero of=/run/www/file bs=1M count={size} 2>/dev/null",
             "httpd -p 127.0.0.1:8080 -h /run/www", "sleep 0.5"]

    for client in clients:
        line = " ".join(fetch(client, "http://127.0.0.1:8080/file"))
        lines += [f"echo warm {client}", line]

        for _ in range(runs):
            lines += [f"echo case {client}", f"time {line}"]

    lines += ["echo done"]
    args = [vm, "run", "--", rootfs, "-c", "exec < /dev/null 2>&1\n" + "\n".join(lines) + "\n"]
    env = dict(os.environ)
    control = None

    if perf:
        # perf starts counting nothing and is told when to, through its
        # control fifo, by what the system says.
        env["VM_PERFMAP"] = str(perf)
        fifo = perf / "control"
        fifo.unlink(missing_ok=True)
        os.mkfifo(fifo)
        control = os.open(fifo, os.O_RDWR)
        args = ["perf", "record", "-k", "mono", "-F", "999", "-g", "-D", "-1", "--control", f"fifo:{fifo}",
                "-o", str(perf / "perf.data"), "--", *args]

    proc = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    out = []
    best = {}
    case = None
    counting = False

    def count(on):
        nonlocal counting
        if control is not None and on != counting:
            os.write(control, b"enable\n" if on else b"disable\n")
            counting = on

    for raw in proc.stdout:
        line = raw.decode(errors="replace").rstrip("\r\n")
        out.append(line)

        if m := re.match(r"case (\w+)", line):
            case = m.group(1)
            count(True)
        elif re.match(r"(warm \w+|done)$", line):
            count(False)
        elif (m := re.match(r"real\s+(\d+)m\s*([\d.]+)s", line)) and case:
            took = int(m.group(1)) * 60 + float(m.group(2))
            best[case] = min(best.get(case, took), took)

    err = proc.stderr.read().decode(errors="replace")
    proc.wait(timeout=60)

    if control is not None:
        os.close(control)

    if not best:
        sys.exit(f"bench_fetch: the system's runs said nothing of their time:\n" + "\n".join(out)[-3000:] + f"\n{err[-3000:]}")

    return best


def report(perf):
    """perf's report of the system's run, the module's functions named by
    vm's jitdump."""
    data = perf / "perf.data"
    jitted = perf / "perf.jit.data"
    subprocess.run(["perf", "inject", "--jit", "-i", str(data), "-o", str(jitted)], check=True, capture_output=True)
    out = subprocess.run(["perf", "report", "-i", str(jitted), "--stdio", "--no-children", "-g", "none", "--sort", "sym",
                          "--percent-limit", "0"], capture_output=True, text=True).stdout
    (perf / "report.txt").write_text(out)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("vm")
    p.add_argument("rootfs")
    p.add_argument("--size", type=int, default=256, help="MiB")
    p.add_argument("--runs", type=int, default=3)
    p.add_argument("--client", action="append", choices=CLIENTS, help="the clients run, both by default")
    p.add_argument("--perf", type=Path)
    a = p.parse_args()
    clients = a.client or CLIENTS

    if a.perf:
        a.perf.mkdir(parents=True, exist_ok=True)

    if not shutil.which("busybox"):
        sys.exit("bench_fetch: the host has no busybox, whose httpd serves its side")

    on_host = host(a.size, a.runs, clients)
    in_system = system(a.vm, a.rootfs, a.size, a.runs, clients, a.perf)
    mb = (a.size << 20) / 1e6
    print(f"{a.size} MiB from busybox httpd on the loopback, the best of {a.runs}")
    print(f"{'':6} {'host':>16} {'system':>16} {'slower':>8}")

    for client in clients:
        h, s = on_host.get(client), in_system.get(client)
        cell = lambda t: f"{t:6.2f}s {mb / t:6.0f}MB/s" if t else f"{'-':>16}"
        ratio = f"{s / h:7.1f}x" if h and s else ""
        print(f"{client:6} {cell(h):>16} {cell(s):>16} {ratio:>8}")

    if a.perf:
        report(a.perf)
        print(f"perf: {a.perf / 'report.txt'}")


if __name__ == "__main__":
    main()
