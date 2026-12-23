#!/usr/bin/env python3
"""busybox in the system: the image's /bin/busybox, each name of
busybox.links a symbolic link to it in /bin and /usr a link to /, runs
its applets, each case a boot of rootfs from the image of the tests, in
/run with tst/busybox's files, the image's /tests/busybox. The shell's
errors, exit and SIGINT are longjmps, one of them out of a signal handler;
its commands, pipes, substitutions and jobs are forks; xargs, find -exec
and awk's pipes are vforks; a loop without system calls is interrupted for
its signals. The applets of archives, an editor, passwords, mail and
runit's services run, and the network's servers and clients, TCP's and
UDP's, on the loopback. On a host's terminal the shell's jobs are the
system's pseudoterminal's (bin/tools/console.sk): ^Z stops one, a read
out of the foreground stops another, fg continues them and ^C ends them.

    test_busybox.py <vm> <rootfs> <tests.img>
"""
import fcntl
import hashlib
import os
import pty
import select
import shlex
import signal
import struct
import subprocess
import sys
import termios
import time
from concurrent.futures import ThreadPoolExecutor

import system

DATA = "banana\napple\ncherry\napple\n10\n9\n"
# A server's port, up before its client asks it: nc -z's connect. A
# server of SMTP's, sh's under tcpsvd, which writes what it is sent.
UP = "up() { until nc -z 127.0.0.1 $1; do sleep 1; done; }; "
SMTP = ("echo 220 hi; while read l; do echo \"$l\" >> /run/smtp.log; case \"$l\" in DATA*) echo 354 go;; .*) echo 250 ok;; "
        "QUIT*) echo 221 bye; exit;; EHLO*|MAIL*|RCPT*) echo 250 ok;; esac; done")

# argv, standard input, expected standard output, expected exit code
CASES = [
    (["echo", "hello", "world"], "", "hello world\n", 0),
    (["sort"], DATA, "10\n9\napple\napple\nbanana\ncherry\n", 0),
    # lines that are not numbers are all equal as numbers
    (["sort", "-n", "-u"], DATA, "apple\n9\n10\n", 0),
    (["uniq", "-c"], "a\na\nb\n", "      2 a\n      1 b\n", 0),
    (["grep", "-n", "apple"], DATA, "2:apple\n4:apple\n", 0),
    (["grep", "-E", "^(ch|ba)"], DATA, "banana\ncherry\n", 0),
    (["grep", "-c", "kiwi"], DATA, "0\n", 1),
    (["sed", "-e", "s/a\\(p*\\)/[\\1]/g", "-e", "3d"], DATA, "b[]n[]n[]\n[pp]le\n[pp]le\n10\n9\n", 0),
    (["awk", "{n += length($0)} END {printf \"%d %d %.2f\\n\", NR, n, n / NR}"], DATA, "6 25 4.17\n", 0),
    (["tr", "a-z", "A-Z"], "abc\n", "ABC\n", 0),
    (["cut", "-d", "a", "-f", "2"], "xay\n", "y\n", 0),
    (["wc", "-l"], DATA, "6\n", 0),
    (["md5sum"], DATA, hashlib.md5(DATA.encode()).hexdigest() + "  -\n", 0),
    (["sha256sum"], DATA, hashlib.sha256(DATA.encode()).hexdigest() + "  -\n", 0),
    (["seq", "2", "4"], "", "2\n3\n4\n", 0),
    (["expr", "3", "*", "4", "+", "1"], "", "13\n", 0),
    (["printf", "%s-%03d\\n", "a", "7"], "", "a-007\n", 0),
    (["date", "-u", "-d", "@1700000000", "+%F %T %z %j %a"], "", "2023-11-14 22:13:20 +0000 318 Tue\n", 0),
    (["date", "-d", "@0", "+%H"], "", "03\n", 0, {"TZ": "MSK-3"}),
    (["basename", "/a/b/c.txt", ".txt"], "", "c\n", 0),
    (["dirname", "/a/b/c.txt"], "", "/a/b\n", 0),
    (["false"], "", "", 1),
    # exec inside the root: env runs /bin/env, a link to the executable
    (["env", "-i", "A=1", "env"], "", "A=1\n", 0),
    # a #! script runs its interpreter
    (["env", "/run/script.sh", "x"], "", "from /run/script.sh x\n", 0),
    # a symbolic link to / is the root's
    (["ls", "/run/up/bin/busybox"], "", "/run/up/bin/busybox\n", 0),
    (["readlink", "-f", "/run/up/.."], "", "/\n", 0),
    # the shell raises its errors and exit by longjmp
    (["sh", "-c", "echo ${u?unset}; echo no"], "", "", 2),
    (["sh", "-c", "echo $((1 / 0)); echo no"], "", "", 2),
    (["sh", "-c", "cd /missing || echo failed; echo next"], "", "failed\nnext\n", 0),
    (["sh", "-c", "set -e; false; echo no"], "", "", 1),
    (["sh", "-c", "f() { echo in $1; exit 7; }; f a; echo no"], "", "in a\n", 7),
    (["sh", "-c", "for i in 1 2 3; do [ $i = 2 ] && continue; echo $i; done"], "", "1\n3\n", 0),
    (["sh", "-s"], "x=4\necho $((x * x))\nexit 3\n", "16\n", 3),
    (["env", "/run/shell.sh", "a", "b"], "", "2 a b\n", 2),
    # fork: commands, pipes, substitutions, subshells, jobs
    (["sh", "-c", "echo $(echo sub) $(echo $(echo deep))"], "", "sub deep\n", 0),
    (["sh", "-c", "x=$(seq 3 | wc -l); echo x=$x"], "", "x=3\n", 0),
    (["sh", "-c", "echo a b c | tr a-z A-Z | sed s/B/-/"], "", "A - C\n", 0),
    (["sh", "-c", "seq 1 20000 | sort -rn | head -2; seq 1 100 | md5sum"], "",
     "20000\n19999\n" + hashlib.md5("".join(f"{i}\n" for i in range(1, 101)).encode()).hexdigest() + "  -\n", 0),
    (["sh", "-c", "(cd /bin && pwd); pwd"], "", "/bin\n/run\n", 0),
    (["sh", "-c", "f() { echo $1 | sed s/a/b/; }; for i in a aa; do f $i; done | sort"], "", "b\nba\n", 0),
    (["sh", "-c", "sh -c 'exit 4'; echo $?; (exit 3); echo $?"], "", "4\n3\n", 0),
    (["sh", "-c", "cat /run/script.sh > /run/bg.out & wait $!; echo rc=$?; cat /run/bg.out"], "", "rc=0\n#!/bin/echo from\n", 0),
    (["sh", "-c", "sleep 2 & p=$!; kill -STOP $p; kill -TERM $p; kill -CONT $p; wait $p; echo rc=$?"], "", "rc=143\n", 0),
    (["sh", "-c", "trap 'echo chld' CHLD; true & wait; echo done"], "", "chld\ndone\n", 0),
    # a loop without system calls takes its signals: Go interrupts it
    (["sh", "-c", "while :; do :; done & p=$!; sleep 1; kill $p; wait $p; echo rc=$?"], "", "rc=143\n", 0),
    (["sh", "-c", "(trap 'echo usr1; exit 3' USR1; while :; do :; done) & p=$!; sleep 1; kill -USR1 $p; wait $p; echo rc=$?"], "",
     "usr1\nrc=3\n", 0),
    # vfork
    (["xargs", "-n1", "echo", "one"], "a b\n", "one a\none b\n", 0),
    (["xargs", "missing"], "x\n", "", 127),
    (["find", "/run", "-maxdepth", "1", "-name", "shell.sh", "-exec", "echo", "found", "{}", ";"], "", "found /run/shell.sh\n", 0),
    (["awk", "{ print $0 | \"sort -r\" }"], "a\nc\nb\n", "c\nb\na\n", 0),
    (["awk", "BEGIN { while ((\"echo x; echo y\" | getline l) > 0) print \"l=\" l }"], "", "l=x\nl=y\n", 0),
    # archives: ar's, lzop's, compress's .Z, a .deb of ar's of tars
    (["sh", "-c", "echo hi > f; echo there > g; ar rc a.ar f g; ar t a.ar; ar p a.ar g; "
      "seq 1000 > n; lzop n && rm n && lzop -d n.lzo && seq 1000 | cmp - n && echo lzop; "
      "printf '\\037\\235\\220\\150\\322\\050\\000' | uncompress; "
      "echo 2.0 > debian-binary; mkdir c d; printf 'Package: x\\nVersion: 1\\n' > c/control; echo deb > d/f; "
      "tar czf control.tar.gz -C c ./control; tar czf data.tar.gz -C d ./f; "
      "ar rc x.deb debian-binary control.tar.gz data.tar.gz; dpkg-deb -f x.deb; dpkg-deb -x x.deb out; cat out/f"],
     "", "f\ng\nthere\nlzop\nhi\nPackage: x\nVersion: 1\ndeb\n", 0),
    # ed, files, run-parts, diff of a pipe, in TMPDIR
    (["sh", "-c", "printf 'a\\nhello ed\\n.\\nw e.txt\\nq\\n' | ed; cat e.txt; "
      "mknod q p && [ -p q ] && echo fifo; echo s > g; shred -u g; [ -e g ] || echo shredded; "
      "mkdir parts; printf '#!/bin/sh\\necho part $1\\n' > parts/a; chmod +x parts/a; run-parts -a x parts; "
      "echo data | pipe_progress 2> /dev/null; fallocate -l 4096 fa; wc -c < fa; "
      "echo a > f; echo b | diff - f | tail -2; mountpoint -q /run && echo mountpoint"],
     "", "9\nhello ed\nfifo\nshredded\npart x\ndata\n4096\n-b\n+a\nmountpoint\n", 0),
    # a password's hash, Drepper's example of SHA-crypt; su; mail's MIME;
    # services' and terminals' applets
    (["sh", "-c", "cryptpw -m sha512 'Hello world!' saltstring; su -c 'id -u' root; "
      "echo hello > t.txt; makemime -c text/plain t.txt | reformime -X cat; "
      "ipcalc -npb 10.1.2.3 255.255.0.0; hush -c 'x=3; echo $((x * 2))'; "
      "uptime | grep -c 'load average'; arch; chrt -p $$ | sed -n 's/.*policy: //p'; "
      "mkdir crontabs; echo '* * * * * echo cron' > ct; crontab -c /run/crontabs ct && crontab -c /run/crontabs -l; "
      "script -q -t -c 'echo in script' ty 2> tm > /dev/null; tr -d '\\r' < ty; scriptreplay tm ty | tr -d '\\r'"],
     "", "$6$saltstring$svn8UoSVapNtMuq1ukKS4tPQd8iKwSMHWjl/O817G3uBnIFNjnQJuesI68u4OTLiBFdcbYEdFCoEOfaS35inz1\n0\nhello\n"
         "BROADCAST=10.1.255.255\nNETWORK=10.1.0.0\nPREFIX=16\n6\n1\nwasm32\nSCHED_OTHER\n* * * * * echo cron\nin script\nin script\n", 0),
    # runit's: a service supervised, its log; a daemon's pidfile
    (["sh", "-c", "mkdir e; echo 1 > e/A; envdir e sh -c 'echo A=$A'; chpst -e e sh -c 'echo $A'; "
      "softlimit -o 5 sh -c 'ulimit -n'; mkdir lg; echo hello log | svlogd lg; cat lg/current; "
      "mkdir -p svc/x; printf '#!/bin/sh\\nexec sleep 100\\n' > svc/x/run; chmod +x svc/x/run; runsv svc/x & p=$!; "
      "until sv status ./svc/x | grep -q ^run; do sleep 1; done; echo running; sv exit ./svc/x; wait $p; echo runsv $?; "
      "start-stop-daemon -S -b -m -p /run/pid -x /bin/sleep -- 100; start-stop-daemon -K -q -p /run/pid && echo stopped"],
     "", "A=1\n1\n5\nhello log\nrunning\nrunsv 0\nstopped\n", 0),
    # TCP's servers and clients on the loopback: httpd's CGI, ftpd,
    # telnetd, inetd's, the time protocol's (RFC 868), lpd, SMTP's
    (["sh", "-c", UP + "mkdir -p www/cgi-bin; printf '#!/bin/sh\\necho Content-Type: text/plain\\necho\\necho cgi $QUERY_STRING\\n' > www/cgi-bin/t; "
      "chmod +x www/cgi-bin/t; httpd -p 8081 -h /run/www; up 8081; wget -q -O - 'http://127.0.0.1:8081/cgi-bin/t?x=1'; "
      "mkdir ftp; echo ftpdata > ftp/g; (cd ftp && exec tcpsvd 127.0.0.1 2121 ftpd -w -a root) & up 2121; "
      "ftpget -P 2121 127.0.0.1 got g; cat got; echo put > p; ftpput -P 2121 127.0.0.1 p2 p; cat ftp/p2; "
      "telnetd -p 2323 -l /bin/sh; up 2323; (sleep 1; echo 'echo via telnet; exit'; sleep 1) | telnet 127.0.0.1 2323 | tr -d '\\r' | grep '^via'; "
      "echo '8888 stream tcp nowait root /bin/echo echo from inetd' > ic; inetd ic; up 8888; nc 127.0.0.1 8888; "
      "tcpsvd 127.0.0.1 37 printf '\\203\\252\\176\\200' & up 37; rdate -p 127.0.0.1; "
      "mkdir -p spool/lp; tcpsvd 127.0.0.1 5515 lpd /run/spool & up 5515; echo document | lpr -P lp@127.0.0.1:5515; cat spool/lp/dfA*; "
      "tcpsvd 127.0.0.1 2525 sh -c '" + SMTP.replace("'", "'\\''") + "' & up 2525; "
      "printf 'Subject: s\\n\\nbody\\n' | sendmail -S 127.0.0.1:2525 -f a@b.c d@e.f; tr -d '\\r' < smtp.log | grep -v ^EHLO"],
     "", "cgi x=1\nftpdata\nput\nvia telnet\nfrom inetd\nThu Jan  1 00:00:00 1970\ndocument\n"
     "MAIL FROM:<a@b.c>\nRCPT TO:<d@e.f>\nDATA\nSubject: s\nTo: d@e.f\n\nbody\n.\nQUIT\n", 0),
    # UDP's: inetd's tftpd, dnsd, nc's, udpsvd's; a server's receive of no
    # bytes waits for its first datagram, the sender's address its answer
    (["sh", "-c", "mkdir tf; echo tftpdata > tf/g; echo '6970 dgram udp wait root /bin/tftpd tftpd -c' > ic; (cd tf && exec inetd /run/ic); "
      "tftp -g -r g -l tg 127.0.0.1 6970; cat tg; echo put > tp; tftp -p -l tp -r tp2 127.0.0.1 6970; cat tf/tp2; "
      "echo 'x.test 10.1.2.3' > dc; dnsd -c dc -p 5353 & "
      "for i in 1 2 3 4 5; do nslookup -port=5353 x.test 127.0.0.1 > ns 2>&1; grep -q 10.1.2.3 ns && break; sleep 1; done; "
      "grep ^Address: ns | tail -1; "
      "nc -u -l -p 7000 > ug & for i in 1 2 3 4 5; do echo udp | nc -u -w1 127.0.0.1 7000; [ -s ug ] && break; done; cat ug; "
      "udpsvd -E 127.0.0.1 7001 head -c 4 & for i in 1 2 3 4 5; do r=$(echo back | nc -u -w1 127.0.0.1 7001); [ -n \"$r\" ] && break; done; echo $r"],
     "", "tftpdata\nput\nAddress: 10.1.2.3\nudp\nback\n", 0),
]

# An interactive shell gets SIGINT while it reads a line, and while a loop
# of builtins blocks writing to the terminal, which console does not
# empty while vm's standard output is full: there the handler longjmps out
# of the write. Each time it takes the next line after a new prompt, which
# the terminal shows as it is edited; the loop's output and the terminal's
# echo of the line typed while it ran come in no order.
INTERRUPTS = [
    ("", "$ ^C\n\n$ echo after; exit 5\nafter\n"),
    ("while :; do echo 0123456789; done", "\n$ echo after; exit 5\nafter\n"),
]


# Each boot of the system has a /run of its own: the files go there first,
# and up, a link to the root.
SETUP = "cp -a /tests/busybox/. /run && cd /run && ln -s / up"


def boot(vm, rootfs, image, script):
    return [vm, "run", "--disk", f"image={image}", "--", rootfs, "-c", f"{SETUP} && {script}"]


def run(vm, rootfs, image, argv, stdin, env=None):
    """argv in the system, its standard input stdin's lines by a
    here-document, not the terminal's."""
    environment = {"TZ": "UTC", **(env or {})}
    script = shlex.join(["exec", "env", *(f"{k}={v}" for k, v in environment.items()), *argv])
    assert not stdin or stdin.endswith("\n"), stdin

    if stdin:
        script += " <<'INPUT_EOF'\n" + stdin + "INPUT_EOF"

    return system.shell(vm, rootfs, f"{SETUP} && {script}", ("--disk", f"image={image}"), timeout=60)


def until(fd, marker, seconds):
    """What fd gives until it has given marker, or seconds pass: the shell
    reads its input once it is compiled and its first prompt is out."""
    out, end = b"", time.monotonic() + seconds

    while marker not in out and time.monotonic() < end:
        if select.select([fd], [], [], 0.05)[0]:
            chunk = os.read(fd, 4096)

            if not chunk:
                break

            out += chunk

    return out


def interrupt(vm, rootfs, image, first):
    """An interactive shell gets the host's SIGINT of vm, which the
    console's foreground group, console, types on the system's terminal as
    ^C, the shell's: after first, while vm's standard output is a pipe
    nobody reads, then the line that ends it. The terminal's CR before
    each newline is taken off."""
    p = subprocess.Popen(boot(vm, rootfs, image, "exec env PS1='$ ' sh -i"), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE)
    prompt = until(p.stdout.fileno(), b"$ ", 60)

    if first:
        p.stdin.write(first.encode() + b"\n")
        p.stdin.flush()

    time.sleep(0.5)
    p.send_signal(signal.SIGINT)
    time.sleep(0.3)
    p.stdin.write(b"echo after; exit 5\n")
    p.stdin.flush()

    try:
        out, _ = p.communicate(timeout=60)
    except subprocess.TimeoutExpired:
        p.kill()
        out, _ = p.communicate()

    return (prompt + out).decode(errors="replace").replace("\r\n", "\n"), p.returncode


def job_control(vm, rootfs, image):
    """^Z stops a command on the terminal, jobs lists it, fg continues it
    and ^C ends it; a cat in the background stops for SIGTTIN as it reads,
    and fg takes it to the foreground, where it reads, and ^C ends it."""
    pid, fd = pty.fork()

    if pid == 0:
        fcntl.ioctl(0, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 80, 0, 0))
        os.execv(vm, boot(vm, rootfs, image, "exec env PS1='$ ' sh -i"))

    out = until(fd, b"$ ", 120)

    def pump(seconds):
        nonlocal out
        end = time.monotonic() + seconds

        while time.monotonic() < end:
            if select.select([fd], [], [], 0.05)[0]:
                try:
                    out += os.read(fd, 4096)
                except OSError:
                    return

    pump(0.3)

    for keys in [b"cat\r", b"\x1a", b"jobs\r", b"fg\r", b"\x03", b"echo after $?\r", b"cat &\r", b"jobs\r", b"fg\r", b"\x03",
                 b"echo again $?\r", b"exit 6\r"]:
        os.write(fd, keys)
        pump(0.6)

    pump(5)
    _, status = os.waitpid(pid, 0)
    os.close(fd)

    return out.decode(errors="replace").replace("\r", ""), os.waitstatus_to_exitcode(status)


# files: a tree made, archived, compressed and read back, in one boot
FILES = """\
mkdir -p /run/d/e && cp /run/script.sh /run/d/e/copy && ln -s e/copy /run/d/link &&
tar cf /run/d.tar -C /run d && gzip -k /run/d.tar && mv /run/d /run/old && tar xf /run/d.tar -C /run &&
gzip -dc /run/d.tar.gz | cmp - /run/d.tar && readlink /run/d/link && cat /run/d/e/copy && find /run/d -type f"""


def main():
    vm, rootfs, image = sys.argv[1:4]
    failed = []

    # Each case is a system of its own: some of them at once.
    with ThreadPoolExecutor(8) as pool:
        ran = list(pool.map(lambda case: run(vm, rootfs, image, *case[:2], *case[4:]), CASES))

    for (argv, _, want, code, *_), r in zip(CASES, ran):
        got = r.stdout.decode(errors="replace")

        if got != want or r.returncode != code:
            failed.append(f"{argv}: exit {r.returncode}, stdout {got!r}, stderr {r.stderr.decode(errors='replace')!r}; want exit {code}, stdout {want!r}")

    r = system.shell(vm, rootfs, f"{SETUP} && {FILES}", ("--disk", f"image={image}"), timeout=60)

    if (r.returncode, r.stdout) != (0, b"e/copy\n#!/bin/echo from\n/run/d/e/copy\n"):
        failed.append(f"files: exit {r.returncode}, stdout {r.stdout!r}, stderr {r.stderr!r}")

    r = run(vm, rootfs, image, ["cat", "/run/missing"], "")

    if r.returncode != 1 or b"No such file or directory" not in r.stderr:
        failed.append(f"cat of a missing file: exit {r.returncode}, stderr {r.stderr!r}")

    for first, tail in INTERRUPTS:
        out, code = interrupt(vm, rootfs, image, first)

        if not out.endswith(tail) or code != 5:
            failed.append(f"SIGINT to sh -i after {first!r}: exit {code}, stdout ends {out[-60:]!r}; want exit 5, {tail!r}")

    out, code = job_control(vm, rootfs, image)
    stops = out.count("Stopped") - out.count("Stopped (tty input)")

    if stops < 2 or "Stopped (tty input)" not in out or "after 130" not in out or "again 130" not in out or code != 6:
        failed.append(f"job control: exit {code}, terminal {out!r}")

    for f in failed:
        print(f)

    assert not failed, f"{len(failed)} of the busybox cases failed"
    print(f"{len(CASES) + 3 + len(INTERRUPTS)} cases passed")


if __name__ == "__main__":
    main()
