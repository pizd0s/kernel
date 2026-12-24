#!/usr/bin/env python3
"""The stand: native (A) against our AOT (C).

    sh dev/stand/build.sh
    dev/stand.py [--runs N] [--only aot,im,pdf,djvu,svg,magic,py,py/NAME,clang,clang/syntax,clang/opt] [--json FILE]

Compiler workloads measure end-to-end wall and CPU time. Decode workloads
measure work inside each driver, excluding startup, linking, file I/O and
output hashing. Small workloads repeat in the same instance. The compiler's
outputs must be identical; decode must agree on status, dimensions and
page count, and the report counts the files whose pixels match exactly:
native pixels may differ with libm and floating-point arithmetic. CPython's
workloads are the benchmarks of dev/stand/pybench.py, pure Python timed
inside a warmed interpreter session; their digests must be equal. Clang's
workloads run warmed clang++ (-fsyntax-only and -O2 -c) on
dev/stand/clang_bench.cpp against the same libc/libc++ headers and wasm32
target; the -O2 -c object digests are checked for stability across runs.
When perf is available, hardware cycles and instructions are also collected.

The original positional form is accepted for compiler workloads alone:
    stand.py [--runs N] <aot-native> <vm> <input.wasm>...
"""
import argparse
import hashlib
import json
import math
import os
import platform
import re
import resource
import shlex
import shutil
import signal
import statistics
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wasm  # noqa: E402


KINDS = ("im", "pdf", "djvu", "svg", "magic")
CLANG_MODES = ("syntax", "opt")
CORPUS_SHA = "0d6a8975159dd12a0a8d6bee270659791780bef806151790054205326c6d2685"
STAND_DIR = Path(__file__).resolve().parent / "stand"
PYBENCH = STAND_DIR / "pybench.py"
CLANG_BENCH = STAND_DIR / "clang_bench.cpp"
PERF = shutil.which("perf")


def environment():
    return dict(os.environ, GOMAXPROCS="1", MAGICK_THREAD_LIMIT="1", OMP_NUM_THREADS="1")


def parse_perf(text):
    cycles = None
    insns = None

    for line in text.splitlines():
        parts = line.split(",")

        if len(parts) < 3:
            continue

        val, _, event = parts[0].strip(), parts[1], parts[2].strip()

        if not val.isdigit():
            continue

        if event.startswith("cycles"):
            cycles = int(val)
        elif event.startswith("instructions"):
            insns = int(val)

    return cycles, insns


def perf_run(command, *, env=None, input_text=None, work=None):
    if not PERF or work is None:
        r = subprocess.run(command, input=input_text, env=env, capture_output=True, text=True, check=True)
        return r, None, None

    out = work / f"perf-{os.getpid()}-{time.monotonic_ns()}.csv"
    cmd = [PERF, "stat", "-e", "cycles:u,instructions:u", "-x", ",", "-o", str(out), "--", *command]

    try:
        r = subprocess.run(cmd, input=input_text, env=env, capture_output=True, text=True, check=True)
        cycles, insns = parse_perf(out.read_text()) if out.exists() else (None, None)
        return r, cycles, insns
    finally:
        out.unlink(missing_ok=True)


class PerfAttached:
    """Measure hardware cycles/instructions of a running process around one step."""

    def __init__(self, pid, work):
        self.pid = pid
        self.work = work
        self.cycles = None
        self.insns = None
        self._dir = None
        self._proc = None
        self._ctl = None
        self._ack = None
        self._out = None

    def __enter__(self):
        if not PERF:
            return self

        self._dir = Path(tempfile.mkdtemp(prefix="perfctl-", dir=self.work))
        ctl = self._dir / "ctl"
        ack = self._dir / "ack"
        self._out = self._dir / "out.csv"
        os.mkfifo(ctl)
        os.mkfifo(ack)
        self._proc = subprocess.Popen(
            [PERF, "stat", "-e", "cycles:u,instructions:u", "-x", ",", "-o", str(self._out),
             "--delay=-1", f"--control=fifo:{ctl},{ack}", "-p", str(self.pid)],
            stderr=subprocess.DEVNULL,
        )
        self._ctl = open(ctl, "w", buffering=1)
        self._ack = open(ack, "rb", buffering=0)
        self._ctl.write("enable\n")
        self._ack.read(5)
        return self

    def __exit__(self, exc_type, exc, tb):
        if not self._proc:
            return

        try:
            self._ctl.write("disable\n")
            self._ack.read(5)
        except OSError:
            pass

        for f in (self._ctl, self._ack):
            try:
                f.close()
            except OSError:
                pass

        try:
            self._proc.send_signal(signal.SIGINT)
            self._proc.wait(timeout=10)
        except Exception:
            self._proc.kill()
            self._proc.wait()

        if self._out and self._out.exists():
            self.cycles, self.insns = parse_perf(self._out.read_text())

        shutil.rmtree(self._dir, ignore_errors=True)


def fmt_cycles(medians):
    if medians.get("A") and medians.get("C"):
        return f"  cyc A {medians['A'] / 1e6:8.1f}M  C {medians['C'] / 1e6:8.1f}M  C/A {medians['C'] / medians['A']:.3f}"
    return ""


def compile_run(command, wasm_path, out, streams=False):
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    start = time.perf_counter()

    if streams:
        with open(wasm_path, "rb") as inp, open(out, "wb") as output:
            subprocess.run(command, stdin=inp, stdout=output, check=True, env=environment())
    else:
        subprocess.run([*command, "-o", str(out), str(wasm_path)], check=True, env=environment())

    wall = time.perf_counter() - start
    after = resource.getrusage(resource.RUSAGE_CHILDREN)

    return wall, after.ru_utime - before.ru_utime + after.ru_stime - before.ru_stime


def compile_work(native, vm, inputs, runs, work):
    rows = []

    for wasm_path in inputs:
        expected = work / "want.o"
        compile_run([str(native)], wasm_path, expected, streams=True)
        want = expected.read_bytes()
        commands = {"A": ([str(native)], True), "C": ([str(vm)], False)}
        samples = {name: [] for name in commands}

        for run in range(runs):
            order = list(commands)
            order = order[run % 2:] + order[:run % 2]

            for name in order:
                out = work / (name + ".o")
                command, streams = commands[name]
                samples[name].append(compile_run(command, wasm_path, out, streams))

                if out.read_bytes() != want:
                    raise SystemExit(f"{name} compiles {wasm_path} to other bytes than native C++ AOT")

        wall = {name: statistics.median(t[0] for t in values) for name, values in samples.items()}
        cpu = {name: statistics.median(t[1] for t in values) for name, values in samples.items()}
        print(f"aot/{Path(wasm_path).name:16s} A {wall['A']:7.3f}s  C {wall['C']:7.3f}s  C/A {wall['C'] / wall['A']:.3f}  identical", flush=True)
        rows.append({"work": "aot/" + Path(wasm_path).name, "wall": wall, "cpu": cpu, "samples": samples, "identical": True})

    return rows


def unpack_corpus(archive, work):
    with archive.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()

    if digest != CORPUS_SHA:
        raise SystemExit(f"{archive}: sha256 {digest}, expected {CORPUS_SHA}")

    with tarfile.open(archive) as tf:
        tf.extractall(work, filter="data")

    root = work / "decode-corpus-1"

    for row in (root / "SHA256SUMS").read_text().splitlines():
        want, name = row.split("  ", 1)

        with (root / name).open("rb") as f:
            actual = hashlib.file_digest(f, "sha256").hexdigest()

        if actual != want:
            raise SystemExit(f"corpus: bad digest of {name}")

    return root


def decode_run(command, repeat, kind, files, count=None, work=None):
    try:
        r, cycles, insns = perf_run([*command, "--repeat", str(repeat), kind, *map(str, files)],
                                    env=environment(), work=work)
    except subprocess.CalledProcessError as error:
        raise SystemExit(f"{kind}: {command[0]} exited {error.returncode}\n{error.stderr}") from None

    times = re.findall(r"^time ([0-9.]+)$", r.stderr, re.M)

    if len(times) != 1 or len(r.stdout.splitlines()) != (len(files) if count is None else count):
        raise SystemExit(f"bad driver output: {command}\n{r.stdout}\n{r.stderr}")

    return float(times[0]), r.stdout.splitlines(), cycles, insns


def shape(kind, row):
    if kind == "magic" or row.endswith(" fail") or row.endswith(" trap"):
        return row

    return row.rsplit(" ", 1)[0]


def decode_work(build, vm, kinds, runs, minimum, work, objects=None):
    root = unpack_corpus(build / "stand/decode-corpus-1.tgz", work)
    rows = []

    for kind in kinds:
        folder = build / "stand/decode" / kind
        obj = objects / f"{kind}.o" if objects else folder / "module.o"
        files = sorted(p for p in (root.rglob("*") if kind == "magic" else (root / kind).iterdir())
                       if p.is_file() and p.name not in ("MANIFEST", "SHA256SUMS"))
        commands = {"A": [str(folder / "native")], "C": [str(vm), "stand"]}
        # The AOT command has its object after KIND, unlike the native driver.
        native_time, want, _, _ = decode_run(commands["A"], 1, kind, files)
        repeat = 1

        while native_time < minimum and repeat < 10000:
            repeat = min(10000, max(repeat + 1, math.ceil(repeat * minimum / max(native_time, 0.000001) * 1.1)))
            native_time, got, _, _ = decode_run(commands["A"], repeat, kind, files)

            if got != want:
                raise SystemExit(f"{kind}: native results changed during calibration")

        samples = {name: [] for name in commands}
        cyc_samples = {name: [] for name in commands}
        insn_samples = {name: [] for name in commands}
        outputs = {}

        for run in range(runs):
            order = list(commands)
            order = order[run % 2:] + order[:run % 2]

            for name in order:
                inputs = [obj, *files] if name == "C" else files
                elapsed, got, cyc, insn = decode_run(commands[name], repeat, kind, inputs, len(files), work=work)

                if name in outputs and got != outputs[name]:
                    raise SystemExit(f"{kind}: {name}'s results changed between runs")

                outputs[name] = got
                samples[name].append(elapsed / repeat)

                if cyc is not None:
                    cyc_samples[name].append(cyc / repeat)

                if insn is not None:
                    insn_samples[name].append(insn / repeat)

        mismatches = [f"{c} != {a}" for c, a in zip(outputs["C"], want) if shape(kind, c) != shape(kind, a)]

        if mismatches:
            raise SystemExit(f"{kind}: vm does different work than native:\n" + "\n".join(mismatches[:8]))

        exact = sum(c == a for c, a in zip(outputs["C"], want))
        medians = {name: statistics.median(values) for name, values in samples.items()}
        cyc_medians = {name: statistics.median(values) for name, values in cyc_samples.items() if values}
        insn_medians = {name: statistics.median(values) for name, values in insn_samples.items() if values}
        print(f"decode/{kind:12s} A {medians['A']:7.3f}s  C {medians['C']:7.3f}s  C/A {medians['C'] / medians['A']:.3f}"
              f"{fmt_cycles(cyc_medians)}  {len(files)} files x{repeat}, exact {exact}/{len(files)}", flush=True)
        row = {"work": "decode/" + kind, "files": len(files), "repeat": repeat, "seconds": medians,
               "samples": samples, "outputs": outputs, "exact": exact,
               "object_sha256": hashlib.sha256(obj.read_bytes()).hexdigest()}

        if cyc_medians:
            row["cycles"] = cyc_medians
            row["cycle_samples"] = cyc_samples

        if insn_medians:
            row["instructions"] = insn_medians
            row["instruction_samples"] = insn_samples

        rows.append(row)

    return rows


def python_root(root, build):
    """The native CPython of the Python workload: /usr/bin/python3 with the
    same library as ours, its lib/python314.zip, which is python3 itself, a
    zip to zipimport from its end. Ours is the system's /bin/python3, which
    rootfs runs, the benchmark its standard input."""
    (root / "usr/bin").mkdir(parents=True)
    (root / "usr/lib/python3.14/lib-dynload").mkdir(parents=True)
    shutil.copy(build / "stand/python/native", root / "usr/bin/python3")
    (root / "usr/bin/python3").chmod(0o755)
    shutil.copy(build / "bin/python/python3", root / "usr/lib/python314.zip")
    shutil.copy(PYBENCH, root / "pybench.py")

    return root


class PythonSession:
    """Warmed persistent python3 running pybench.py --serve."""

    def __init__(self, command, env, work):
        self.work = work
        self.proc = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, env=env, text=True)
        self._expect_ready()

    def _expect_ready(self):
        while True:
            line = self.proc.stdout.readline()

            if not line:
                _, err = self.proc.communicate(timeout=10)
                raise SystemExit(f"py session ended before READY:\n{err}")

            if line.strip() == "@@READY@@":
                return

    def run(self, bench, repeat):
        with PerfAttached(self.proc.pid, self.work) as pa:
            self.proc.stdin.write(f"{bench} {repeat}\n")
            self.proc.stdin.flush()

            while True:
                line = self.proc.stdout.readline()

                if not line:
                    _, err = self.proc.communicate(timeout=10)
                    raise SystemExit(f"py/{bench}: session ended before DONE:\n{err}")

                parts = line.split()

                if len(parts) == 3 and parts[0] == "@@DONE@@":
                    break

        self._expect_ready()
        return float(parts[1]), parts[2], pa.cycles, pa.insns

    def close(self):
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=10)
        except Exception:
            self.proc.kill()
            self.proc.wait()


def python_work(build, vm, runs, minimum, work, only=None):
    """Every benchmark of the suite: its repeat calibrated on native to the
    minimum time, A and C interleaved inside warmed interpreter sessions."""
    native = python_root(work / "python-A", build)
    rootfs = build / "bin/rootfs/rootfs"
    env = {"PYTHONHASHSEED": "0", **{k: environment()[k] for k in ("GOMAXPROCS", "MAGICK_THREAD_LIMIT", "OMP_NUM_THREADS")}}
    names = subprocess.run([str(native / "usr/bin/python3"), "-S", str(native / "pybench.py"), "--list"],
                           env={"PYTHONHASHSEED": "0"}, capture_output=True, text=True, check=True).stdout.split()
    py_text = PYBENCH.read_text()
    guest_script = (
        "set -e\n"
        "stty -echo 2>/dev/null || true\n"
        "cat > /run/pybench.py <<'PYBENCH_EOF'\n"
        f"{py_text}\n"
        "PYBENCH_EOF\n"
        "exec env PYTHONHASHSEED=0 python3 -S /run/pybench.py --serve\n"
    )
    sessions = {
        "A": PythonSession([str(native / "usr/bin/python3"), "-S", str(native / "pybench.py"), "--serve"], env, work),
        "C": PythonSession([str(vm), "run", "--", str(rootfs), "-c", guest_script], env, work),
    }
    rows = []

    try:
        for bench in names:
            if only and bench not in only:
                continue

            native_time, _, _, _ = sessions["A"].run(bench, 1)
            repeat = max(1, math.ceil(minimum / max(native_time, 0.000001)))
            samples = {name: [] for name in sessions}
            cyc_samples = {name: [] for name in sessions}
            insn_samples = {name: [] for name in sessions}
            outputs = {}

            for run in range(runs):
                order = list(sessions)
                order = order[run % 2:] + order[:run % 2]

                for name in order:
                    elapsed, got, cyc, insn = sessions[name].run(bench, repeat)

                    if outputs.setdefault(name, got) != got:
                        raise SystemExit(f"py/{bench}: {name}'s results changed between runs")

                    samples[name].append(elapsed / repeat)

                    if cyc is not None:
                        cyc_samples[name].append(cyc / repeat)

                    if insn is not None:
                        insn_samples[name].append(insn / repeat)

            if outputs["A"] != outputs["C"]:
                raise SystemExit(f"py/{bench}: vm computes {outputs['C']}, native {outputs['A']}")

            medians = {name: statistics.median(values) for name, values in samples.items()}
            cyc_medians = {name: statistics.median(values) for name, values in cyc_samples.items() if values}
            insn_medians = {name: statistics.median(values) for name, values in insn_samples.items() if values}
            print(f"py/{bench:16s} A {medians['A']:7.4f}s  C {medians['C']:7.4f}s  C/A {medians['C'] / medians['A']:.3f}"
                  f"{fmt_cycles(cyc_medians)}  x{repeat}, digest equal", flush=True)
            row = {"work": "py/" + bench, "repeat": repeat, "seconds": medians, "samples": samples, "digest": outputs["A"]}

            if cyc_medians:
                row["cycles"] = cyc_medians
                row["cycle_samples"] = cyc_samples

            if insn_medians:
                row["instructions"] = insn_medians
                row["instruction_samples"] = insn_samples

            rows.append(row)
    finally:
        for s in sessions.values():
            s.close()

    if rows:
        extra = ""
        if all("cycles" in r for r in rows):
            extra = f"  cyc C/A {geomean(rows, 'cycles'):.3f}"
        print(f"py geomean C/A {geomean(rows):.3f}{extra}", flush=True)

    return rows


def clang_work(build, vm, runs, work, only=None):
    """Warmed clang++ (-fsyntax-only and -O2 -c) on dev/stand/clang_bench.cpp.

    A is native host clang++ targeting wasm32-unknown-unknown with the exact
    same libc/libc++ headers from .build; C is clang++ inside one warmed vm
    session (after compiling /bin/llvm once and running a warmup parse).
    """
    modes = [m for m in CLANG_MODES if not only or m in only]

    if not modes:
        return []

    native_clang = shutil.which("clang++")

    if not native_clang:
        raise SystemExit("clang++ not found in PATH")

    clang_img = build / "tst/clang.img"
    rootfs = build / "bin/rootfs/rootfs"

    if not clang_img.exists():
        raise SystemExit(f"missing {clang_img}; build clang_image first")

    sysroot = work / "clang-sysroot"
    sysroot.mkdir()

    with tarfile.open(build / "lib/c/include.tar") as tf:
        tf.extractall(sysroot, filter="data")

    with tarfile.open(build / "lib/cxx/include.tar") as tf:
        tf.extractall(sysroot, filter="data")

    src_text = CLANG_BENCH.read_text()
    native_src = work / "bench.cpp"
    native_src.write_text(src_text)
    native_obj = work / "native-bench.o"

    common_flags = [*wasm.CFLAGS, "-nostdinc++", "-fno-exceptions", "-std=c++23"]
    native_base = [native_clang, *common_flags,
                   "-isystem", str(sysroot / "include/c++/v1"),
                   "-isystem", str(sysroot / "include"), str(native_src)]

    realm = "/pzd/realm/system"
    guest_base = ["clang++", *common_flags,
                  "-isystem", f"{realm}/include/c++/v1",
                  "-isystem", f"{realm}/include", "/run/bench.cpp"]
    guest_syntax = shlex.join([*guest_base, "-fsyntax-only"])
    guest_opt = shlex.join([*guest_base, "-O2", "-c", "-o", "/run/bench.o"])

    # Warm /bin/llvm compilation and caches once before signaling READY.
    guest_script = (
        "set -e\n"
        "stty -echo 2>/dev/null || true\n"
        "cat > /run/bench.cpp <<'BENCH_EOF'\n"
        f"{src_text}\n"
        "BENCH_EOF\n"
        f"{guest_syntax}\n"
        "while true; do\n"
        "  echo @@READY@@\n"
        "  read cmd || exit 0\n"
        "  case \"$cmd\" in\n"
        f"    syntax) {guest_syntax}; echo @@DONE@@ - ;;\n"
        f"    opt) {guest_opt}; sha=$(sha256sum /run/bench.o | cut -d' ' -f1); echo @@DONE@@ \"$sha\" ;;\n"
        "    quit) exit 0 ;;\n"
        "  esac\n"
        "done\n"
    )
    guest = subprocess.Popen(
        [str(vm), "run", "--disk", f"image={clang_img}", "--", str(rootfs), "-c", guest_script],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        env=environment(), text=True,
    )

    def wait_ready():
        while True:
            line = guest.stdout.readline()

            if not line:
                _, err = guest.communicate(timeout=30)
                raise SystemExit(f"clang guest ended before READY:\n{err[-3000:]}")

            if line.strip() == "@@READY@@":
                return

    rows = []

    try:
        # Warm native clang++ once as well (filesystem/page cache).
        subprocess.run([*native_base, "-fsyntax-only"], env=environment(), check=True, capture_output=True)
        wait_ready()

        for mode in modes:
            native_cmd = [*native_base, "-fsyntax-only"] if mode == "syntax" else [*native_base, "-O2", "-c", "-o", str(native_obj)]
            samples = {"A": [], "C": []}
            cyc_samples = {"A": [], "C": []}
            insn_samples = {"A": [], "C": []}
            outputs = {}

            for run in range(runs):
                order = ["A", "C"]
                order = order[run % 2:] + order[:run % 2]

                for name in order:
                    if name == "A":
                        t0 = time.perf_counter()
                        _, cyc, insn = perf_run(native_cmd, env=environment(), work=work)
                        elapsed = time.perf_counter() - t0
                        digest = "-" if mode == "syntax" else hashlib.sha256(native_obj.read_bytes()).hexdigest()
                    else:
                        with PerfAttached(guest.pid, work) as pa:
                            t0 = time.perf_counter()
                            guest.stdin.write(f"{mode}\n")
                            guest.stdin.flush()

                            while True:
                                line = guest.stdout.readline()

                                if not line:
                                    _, err = guest.communicate(timeout=30)
                                    raise SystemExit(f"clang/{mode}: guest ended before DONE:\n{err[-3000:]}")

                                parts = line.split()

                                if len(parts) == 2 and parts[0] == "@@DONE@@":
                                    break

                            elapsed = time.perf_counter() - t0

                        digest = parts[1]
                        cyc, insn = pa.cycles, pa.insns
                        wait_ready()

                    if outputs.setdefault(name, digest) != digest:
                        raise SystemExit(f"clang/{mode}: {name}'s output changed between runs")

                    samples[name].append(elapsed)

                    if cyc is not None:
                        cyc_samples[name].append(cyc)

                    if insn is not None:
                        insn_samples[name].append(insn)

            medians = {name: statistics.median(values) for name, values in samples.items()}
            cyc_medians = {name: statistics.median(values) for name, values in cyc_samples.items() if values}
            insn_medians = {name: statistics.median(values) for name, values in insn_samples.items() if values}
            match_note = "equal" if outputs["A"] == outputs["C"] else "stable"
            print(f"clang/{mode:13s} A {medians['A']:7.3f}s  C {medians['C']:7.3f}s  C/A {medians['C'] / medians['A']:.3f}"
                  f"{fmt_cycles(cyc_medians)}  {match_note}", flush=True)
            row = {"work": "clang/" + mode, "seconds": medians, "samples": samples, "digests": outputs}

            if cyc_medians:
                row["cycles"] = cyc_medians
                row["cycle_samples"] = cyc_samples

            if insn_medians:
                row["instructions"] = insn_medians
                row["instruction_samples"] = insn_samples

            rows.append(row)
    finally:
        try:
            guest.stdin.write("quit\n")
            guest.stdin.flush()
            guest.stdin.close()
            guest.wait(timeout=30)
        except Exception:
            guest.kill()
            guest.wait()

    return rows


def ratio(row, metric="seconds"):
    if metric == "seconds":
        values = row.get("wall") or row["seconds"]
    else:
        values = row[metric]

    return values["C"] / values["A"]


def geomean(rows, metric="seconds"):
    return math.exp(sum(math.log(ratio(row, metric)) for row in rows) / len(rows))


def corpus_geomean(rows, metric="seconds"):
    """The geometric mean over the workloads, CPython's suite one of them by
    its own geometric mean."""
    usable = [r for r in rows if metric == "seconds" or metric in r]

    if not usable:
        return None

    py = [row for row in usable if row["work"].startswith("py/")]
    ratios = [ratio(row, metric) for row in usable if not row["work"].startswith("py/")]

    if py:
        ratios.append(geomean(py, metric))

    return math.exp(sum(map(math.log, ratios)) / len(ratios))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("paths", nargs="*")
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--build-dir", type=Path, default=Path(".build"))
    parser.add_argument("--vm", type=Path, help="override vm executable")
    parser.add_argument("--objects", type=Path, help="use saved KIND.o files for generated-code comparisons")
    parser.add_argument("--only", default="aot," + ",".join(KINDS) + ",py,clang")
    parser.add_argument("--min-time", type=float, default=0.25, help="minimum native time per decode/py sample")
    parser.add_argument("--json", type=Path, help="write samples and per-file results")
    args = parser.parse_args()
    selected = args.only.split(",")

    if args.runs < 1 or not math.isfinite(args.min_time) or args.min_time <= 0:
        parser.error("runs and min-time must be positive")

    unknown = {s for s in selected if not s.startswith("py/") and not s.startswith("clang/")} - {"aot", "py", "clang", *KINDS}
    unknown |= {s for s in selected if s.startswith("clang/") and s[len("clang/"):] not in CLANG_MODES}

    if unknown:
        parser.error(f"unknown workload in --only: {', '.join(sorted(unknown))}")

    build = args.build_dir.resolve()
    vm = args.vm.resolve() if args.vm else build / "bin/vm/vm"
    rows = []
    perf_note = "; perf cycles:u enabled" if PERF else ""
    print(f"A=native C=vm; GOMAXPROCS=1, MAGICK/OMP threads=1; decode excludes startup, I/O and pixel hashing{perf_note}", flush=True)

    with tempfile.TemporaryDirectory(prefix="stand-") as tmp:
        work = Path(tmp)

        if args.paths:
            if len(args.paths) < 3:
                parser.error("positional form needs aot-native, vm and input.wasm")

            native, compiler, *inputs = (Path(p).absolute() for p in args.paths)
            rows.extend(compile_work(native, compiler, inputs, args.runs, work))
        else:
            if "aot" in selected:
                rows.extend(compile_work(build / "bin/aot/aot", vm,
                                         [build / "bin/busybox/busybox.wasm", build / "bin/aot/aot.wasm"], args.runs, work))

            kinds = [kind for kind in KINDS if kind in selected]

            if kinds:
                rows.extend(decode_work(build, vm, kinds, args.runs, args.min_time, work, args.objects))

            benches = {s[len("py/"):] for s in selected if s.startswith("py/")}

            if "py" in selected or benches:
                rows.extend(python_work(build, vm, args.runs, args.min_time, work, benches if "py" not in selected else None))

            clang_modes = {s[len("clang/"):] for s in selected if s.startswith("clang/")}

            if "clang" in selected or clang_modes:
                rows.extend(clang_work(build, vm, args.runs, work, clang_modes if "clang" not in selected else None))

    if rows:
        gm = corpus_geomean(rows)
        cyc_gm = corpus_geomean(rows, "cycles")
        extra = f"  cyc C/A {cyc_gm:.3f}" if cyc_gm is not None else ""
        print(f"geomean C/A {gm:.3f}{extra}", flush=True)

    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps({"platform": platform.platform(), "runs": args.runs,
                                         "environment": {k: environment()[k] for k in ("GOMAXPROCS", "MAGICK_THREAD_LIMIT", "OMP_NUM_THREADS")},
                                         "corpus_sha256": CORPUS_SHA, "rows": rows}, indent=2) + "\n")


if __name__ == "__main__":
    main()
