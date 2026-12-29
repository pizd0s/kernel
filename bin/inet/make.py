#!/usr/bin/env python3
"""Build inet for the system: FreeBSD's TCP/IP stack as F-Stack runs it in
one thread of a program, compiled through Shiton's C-to-Shiton AST frontend
so the entire stack (malloc(9), UMA via uma_gc.c, mbufs, pcbs, sockets) and
the Shiton service layer run together under pizdos's unified moving/compacting
GC with zero slab-pool fragmentation.

    make.py <clang> <shiton> <libsk.a> <libkernel.a> <libprotocol.a> <f-stack.tar.gz> <inet.wasm>
"""
from concurrent.futures import ProcessPoolExecutor
import json
import multiprocessing
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "dev"))

import wasm  # noqa: E402

VERSION = "2.0"

KERNEL_FLAGS = [
    "-O2", "-fno-strict-aliasing", "-std=gnu99", "-w",
    "-D__FreeBSD__", "-D_KERNEL", "-DHAVE_KERNEL_OPTION_HEADERS",
    "-DFSTACK", "-DSMP", "-DINET", "-DINET6", "-DTCPHPTS",
    "-DRATELIMIT", "-DFF_LOOPBACK_SUPPORT",
]

# F-Stack's Makefile's lists, found as its VPATH finds them.
# Single-vnet (!VIMAGE) and GC-backed UMA (uma_gc.c) replace vnet,
# ff_vimage_glue and uma_core.
SOURCES = """
    ff_compat ff_glue ff_freebsd_init ff_init_main ff_kern_condvar ff_kern_environment ff_kern_intr ff_kern_subr
    ff_kern_synch ff_kern_timeout ff_subr_epoch ff_lock ff_syscall_wrapper ff_subr_prf ff_vfs_ops ff_veth ff_route
    ff_stub_14_extra
    sha1 siphash
    kern_descrip kern_event kern_fail kern_khelp kern_hhook kern_linker kern_mbuf kern_module kern_mtxpool
    kern_ntptime kern_osd kern_sysctl kern_tc kern_uuid link_elf md5c subr_capability subr_counter
    subr_eventhandler subr_kobj subr_lock subr_module subr_param subr_pcpu subr_sbuf subr_taskqueue subr_unit
    subr_smr sys_capability sys_generic sys_socket uipc_accf uipc_mbuf uipc_mbuf2 uipc_domain uipc_sockbuf
    uipc_socket uipc_syscalls
    bcd gsb_crc32 inet_ntoa jenkins_hash strlcpy strnlen arc4random_uniform strtoq
    in_cksum
    bpf bridgestp if if_bridge if_clone if_dead if_ethersubr if_loop if_llatbl if_media if_vlan if_vxlan in_fib
    in_gif ip_reass netisr pfil radix ifq route route_ctl route_rtentry route_tables route_helpers route_ifaddrs
    route_temporal nhop_utils nhop nhop_ctl rtsock slcompress
    if_ether if_gif igmp in in_mcast in_pcb in_proto in_rmx ip_carp ip_divert ip_ecn ip_encap ip_fastfwd ip_icmp
    ip_id ip_input ip_mroute ip_options ip_output raw_ip tcp_hostcache tcp_input tcp_lro tcp_offload tcp_output
    tcp_reass tcp_sack tcp_subr tcp_syncache tcp_timer tcp_timewait tcp_usrreq tcp_ecn udp_usrreq cc cc_newreno
    cc_htcp cc_cubic
    dest6 frag6 icmp6 in6 in6_ifattach in6_mcast in6_pcb in6_proto in6_rmx in6_src ip6_forward ip6_id ip6_input
    ip6_fastfwd ip6_mroute ip6_output mld6 nd6 nd6_nbr nd6_rtr raw_ip6 route6 scope6 send udp6_usrreq in6_cksum
    in6_fib in6_gif
""".split()

VPATH = [
    "lib", "freebsd/kern", "freebsd/crypto", "freebsd/crypto/siphash",
    "freebsd/net", "freebsd/net/route", "freebsd/netinet", "freebsd/netinet/cc",
    "freebsd/netinet6", "freebsd/vm", "freebsd/libkern",
]

SK_SOURCES = ["host.sk", "dhcp.sk", "stack.sk", "sockets.sk", "inet.sk"]

SKIP_KEYS = {
    "range", "includedFrom", "expansionLoc", "spellingLoc", "presumedLoc",
    "tokLen", "col", "offset", "valueCategory", "canOverflow", "isReferenced", "isUsed",
}


def found(tree, name):
    for directory in VPATH:
        path = tree / directory / f"{name}.c"
        if path.exists():
            return path
    raise SystemExit(f"inet: {name}.c is in none of VPATH")


# The predefined macros a kernel's compile keeps, as kern.pre.mk filters
# them: no host's.
FILTERED = re.compile(
    r"__STDC__|__STDC_HOSTED__|__STDC_VERSION__|__APPLE__|__MACH__|__CYGWIN|"
    r"__FreeBSD__|__linux|__gnu__linux__|\blinux\b|_WIN32|_WIN64|__STDC_EMBED"
)


def unpack(tarball, work):
    """The tarball's lib and freebsd, without DPDK and the rest."""
    top = f"f-stack-{VERSION}/"
    with tarfile.open(tarball) as archive:
        members = [m for m in archive.getmembers() if m.name.startswith((top + "lib/", top + "freebsd/"))]
        archive.extractall(work, members=members, filter="data")
    return work / top


def generated(cc, tree, gen):
    """The headers a kernel's build makes: the predefined macros it keeps,
    the kobj interfaces' and the vnode interface's, as F-Stack's Makefile
    runs FreeBSD's awk scripts; the machine's include directories."""
    gen.mkdir(parents=True)
    macros = subprocess.run(
        [cc, "--target=wasm32-unknown-unknown", "-dM", "-E", "-"],
        input="", capture_output=True, text=True, check=True,
    ).stdout
    (gen / "filtered_predefined_macros.h").write_text(
        "".join(line + "\n" for line in macros.splitlines() if not FILTERED.search(line))
    )
    tools = tree / "freebsd/tools"
    for m in ("bus_if", "device_if", "linker_if"):
        subprocess.run(
            ["awk", "-f", str(tools / "makeobjops.awk"), str(tree / "freebsd/kern" / f"{m}.m"), "-h"],
            cwd=gen, check=True,
        )
    subprocess.run(
        ["awk", "-f", str(tools / "makeobjops.awk"), str(tree / "freebsd/kern/linker_if.m"), "-c"],
        cwd=gen, check=True,
    )
    for flag in ("-h", "-p", "-q"):
        subprocess.run(
            ["awk", "-f", str(tools / "vnode_if.awk"), str(tree / "freebsd/kern/vnode_if.src"), flag],
            cwd=gen, check=True,
        )
    arm = gen / "arm/machine"
    shutil.copytree(tree / "freebsd/arm/include", arm)
    ours = gen / "wasm/machine"
    ours.mkdir(parents=True)
    for name in ("endian.h", "in_cksum.h"):
        shutil.copy(tree / "freebsd/arm64/include" / name, ours / name)
    for header in sorted((HERE / "machine").glob("*.h")):
        shutil.copy(header, ours / header.name)


def strip_node(x):
    if isinstance(x, dict):
        return {k: strip_node(v) for k, v in x.items() if k not in SKIP_KEYS}
    if isinstance(x, list):
        return [strip_node(v) for v in x]
    return x


def dump_one(job):
    cc, cflags, ast_dir, idx, src = job
    out_json = ast_dir / f"{idx:03d}_{src.stem}.c.json"
    out_lay = ast_dir / f"{idx:03d}_{src.stem}.c.layout"
    r1 = subprocess.run(
        [cc, *cflags, "-Xclang", "-ast-dump=json", "-fsyntax-only", str(src)],
        capture_output=True,
    )
    if r1.returncode != 0:
        raise RuntimeError(f"clang AST failed on {src}:\n{r1.stderr.decode(errors='replace')}")
    compact = json.dumps(strip_node(json.loads(r1.stdout)), separators=(",", ":")).encode()
    out_json.write_bytes(compact)
    r2 = subprocess.run(
        [cc, *cflags, "-Xclang", "-fdump-record-layouts-complete",
         "-Xclang", "-fdump-record-layouts-simple", "-fsyntax-only", str(src)],
        capture_output=True,
    )
    if r2.returncode != 0:
        raise RuntimeError(f"clang layout failed on {src}:\n{r2.stderr.decode(errors='replace')}")
    out_lay.write_bytes(r2.stdout)
    return out_json


def main():
    if len(sys.argv) != 8:
        raise SystemExit(__doc__)
    cc, shiton, libsk, libkernel, libprotocol, tarball, output = sys.argv[1:8]
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(dir=output.parent, prefix="inet-") as work:
        work = Path(work)
        tree = unpack(tarball, work)
        wasm.patched(tree, HERE / "fstack-wasm32.patch")
        gen = work / "gen"
        generated(cc, tree, gen)

        lib = tree / "lib"
        cflags = [
            "--target=wasm32-unknown-unknown",
            "-Xclang", "-mlong-double-64", "-mbulk-memory",
            *KERNEL_FLAGS,
            "-include", "opt_global.h",
            "-include", str(HERE / "names.h"),
            "-undef", "-imacros", str(gen / "filtered_predefined_macros.h"),
            "-I", str(lib / "include"),
            "-I", str(lib),
            "-I", str(gen / "wasm"),
            "-I", str(gen / "arm"),
            "-I", str(lib / "opt"),
            "-I", str(gen),
            "-I", str(tree / "freebsd"),
            "-I", str(tree / "freebsd/contrib/ck/include"),
        ]
        sources = (
            [found(tree, n) for n in SOURCES]
            + [gen / "linker_if.c", HERE / "uma_gc.c", HERE / "glue.c", HERE / "address.c"]
        )
        ast_dir = work / "ast"
        ast_dir.mkdir(parents=True)
        jobs = [(cc, cflags, ast_dir, i, src) for i, src in enumerate(sources)]
        ctx = multiprocessing.get_context("fork")
        with ProcessPoolExecutor(max_workers=os.cpu_count() or 8, mp_context=ctx) as ex:
            json_files = list(ex.map(dump_one, jobs))

        sk_files = [HERE / name for name in SK_SOURCES]
        subprocess.run(
            [
                shiton, "cc", "--name", "inet", "-o", str(output),
                libkernel, libsk, libprotocol,
                *(str(p) for p in sk_files),
                *(str(p) for p in json_files),
            ],
            check=True,
        )


if __name__ == "__main__":
    main()
