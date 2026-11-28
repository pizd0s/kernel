#!/usr/bin/env python3
"""Build bash for the system, from its release tarball and its official
patches, on lib/c, its line editor its own readline, on lib/ncurses's
libtinfo.

    make.py <clang> <wasm-ld> <ar> <libc-include> <libc.a> <bash.tar.gz> <native tools> <tinfo include.tar> <libtinfo.a>
            <bash.wasm> <patch>...

The patches, bash53-001 and on, apply in their order, as patch -p0 has
them, and then those of patches/, ours, as patch -p1 has them. What bash's
configure would make is made here: config.h and buildconf.h are ours
(bash-config.h, buildconf.h), pathnames.h and pipesize.h of its values,
the pipe's size the kernel's. The sources its build makes its own
generators make: mkversion.sh, a script of the host's shell, and
mkbuiltins, mksyntax and mksignames, programs the host's C compiler makes
and runs, by native tools, a JSON object of its cc, cppflags and ldflags,
as bash's Makefiles make them when they cross-compile: the names of the
signals the shell takes of lib/c's signal.h as it starts
(support/signames.c). y.tab.c is the release's, as the patches leave
parse.y. clang compiles the shell, its builtins and its libraries, glob,
sh and readline, which has the history and tilde's, for wasm32 against
lib/c's headers and libtinfo's, and wasm-ld links them with libtinfo.a and
libc.a.
"""
import json
import os
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "dev"))

import wasm  # noqa: E402

LINK = ["--stack-first", "--max-memory=4294967296", "--export=__heap_base", "--export=__stack_pointer", "--gc-sections"]

CFLAGS = ["-O2", "-w"]

# configure's of the release: its version and its status, and the place of
# the debugger's start, which pathnames.h names.
VERSION = "5.3"
STATUS = "release"
DEBUGGER = "/usr/local/share/bashdb/bashdb-main.inc"

# What configure has the shell's Makefile define of the system.
DEFINES = ['-DPROGRAM="bash"', '-DCONF_HOSTTYPE="wasm32"', '-DCONF_OSTYPE="none"', '-DCONF_MACHTYPE="wasm32-unknown-none"',
           '-DCONF_VENDOR="unknown"', '-DLOCALEDIR="/usr/local/share/locale"', '-DPACKAGE="bash"', "-DSHELL", "-DHAVE_CONFIG_H"]

# The shell's own sources, of Makefile.in's OBJECTS.
SHELL = ["shell.c", "eval.c", "execute_cmd.c", "y.tab.c", "general.c", "make_cmd.c", "print_cmd.c", "dispose_cmd.c", "variables.c",
         "copy_cmd.c", "error.c", "expr.c", "flags.c", "jobs.c", "subst.c", "hashcmd.c", "hashlib.c", "mailcheck.c", "trap.c", "input.c",
         "unwind_prot.c", "pathexp.c", "sig.c", "test.c", "version.c", "alias.c", "array.c", "arrayfunc.c", "assoc.c", "braces.c",
         "bracecomp.c", "bashhist.c", "bashline.c", "list.c", "stringlib.c", "locale.c", "findcmd.c", "redir.c", "pcomplete.c",
         "pcomplib.c", "syntax.c", "xmalloc.c", "support/signames.c"]

# builtins/Makefile.in's DEFSRC, in its order, the builtins' in the shell:
# each a source mkbuiltins makes, but reserved.def, the help of the
# reserved words.
DEFINITIONS = ["alias", "bind", "break", "builtin", "caller", "cd", "colon", "command", "declare", "echo", "enable", "eval", "getopts",
               "exec", "exit", "fc", "fg_bg", "hash", "help", "history", "jobs", "kill", "let", "read", "return", "set", "setattr",
               "shift", "source", "suspend", "test", "times", "trap", "type", "ulimit", "umask", "wait", "reserved", "pushd", "shopt",
               "printf", "complete", "mapfile"]

# The archives the shell links, in the order of its Makefile's: each its
# directory, its sources and the directories its Makefile includes from,
# of its own. readline's has the history's and tilde's, the libraries
# libhistory.a and libtilde.a would be.
LIBRARIES = {
    "builtins": ("builtins", ["builtins.c", *(f"{name}.c" for name in DEFINITIONS if name != "reserved"), "common.c", "evalstring.c",
                              "evalfile.c", "getopt.c", "bashgetopt.c"], [".", "..", "../include", "../lib"]),
    "glob": ("lib/glob", ["glob.c", "strmatch.c", "smatch.c", "xmbsrtowcs.c", "gmisc.c"], [".", "../..", "../../include", "../../lib"]),
    "sh": ("lib/sh", ["clktck.c", "clock.c", "getenv.c", "oslib.c", "setlinebuf.c", "strnlen.c", "itos.c", "zread.c", "zwrite.c",
                      "shtty.c", "shmatch.c", "eaccess.c", "netconn.c", "netopen.c", "timeval.c", "makepath.c", "pathcanon.c",
                      "pathphys.c", "tmpfile.c", "stringlist.c", "stringvec.c", "spell.c", "shquote.c", "strtrans.c", "snprintf.c",
                      "mailstat.c", "fmtulong.c", "fmtullong.c", "fmtumax.c", "zcatfd.c", "zmapfd.c", "winsize.c", "wcsdup.c",
                      "fpurge.c", "zgetline.c", "mbscmp.c", "mbsncmp.c", "uconvert.c", "ufuncs.c", "casemod.c", "input_avail.c",
                      "mbscasecmp.c", "fnxform.c", "unicode.c", "shmbchar.c", "strvis.c", "strscpy.c", "anonfile.c", "compat.c",
                      "utf8.c", "random.c", "gettimeofday.c", "timers.c", "wcsnwidth.c", "mktime.c", "mbschr.c", "strchrnul.c",
                      "getcwd.c"], [".", "../..", "../../lib", "../../include"]),
    "readline": ("lib/readline", ["readline.c", "vi_mode.c", "funmap.c", "keymaps.c", "parens.c", "search.c", "rltty.c", "complete.c",
                                  "bind.c", "isearch.c", "display.c", "signals.c", "util.c", "kill.c", "undo.c", "macro.c", "input.c",
                                  "callback.c", "terminal.c", "text.c", "nls.c", "misc.c", "history.c", "histexpand.c", "histfile.c",
                                  "histsearch.c", "shell.c", "savestring.c", "mbutil.c", "tilde.c", "colors.c", "parse-colors.c",
                                  "xmalloc.c", "xfree.c", "compat.c"], [".", "../..", "../../lib"]),
}

# A source's flags of its own, as its Makefile's rule has them: tilde.c's
# of readline is the library's, which the others define themselves.
OWN = {"lib/readline/tilde.c": ["-DREADLINE_LIBRARY"]}


def includes(directory, paths):
    return [f"-I{(directory / path).resolve()}" for path in paths]


def main():
    if len(sys.argv) < 11:
        raise SystemExit(__doc__)

    cc, ld, ar, include, libc, tarball, native, tinfo_include, libtinfo, output = sys.argv[1:11]
    patches = sys.argv[11:]
    native = json.loads(native)
    work = Path(os.environ.get("TMPDIR") or "/tmp") / "bash"
    shutil.rmtree(work, ignore_errors=True)
    tree = wasm.unpack(tarball, work / "src")

    for patch in patches:
        subprocess.run(["patch", "-p0", "--batch", "--forward", "-s", "-d", str(tree), "-i", str(Path(patch).resolve())], check=True)

    for change in sorted((HERE / "patches").glob("*.patch")):
        subprocess.run(["patch", "-p1", "--batch", "--forward", "-s", "-d", str(tree), "-i", str(change)], check=True)

    with tarfile.open(tinfo_include) as archive:
        archive.extractall(work / "tinfo", filter="data")

    shutil.copy(HERE / "bash-config.h", tree / "config.h")
    shutil.copy(HERE / "buildconf.h", tree / "buildconf.h")
    pathnames = (tree / "pathnames.h.in").read_text()
    (tree / "pathnames.h").write_text(pathnames.replace("@DEBUGGER_START_FILE@", DEBUGGER))
    (tree / "builtins" / "pipesize.h").write_text("#define PIPESIZE 65536\n")
    subprocess.run(["sh", "./support/mkversion.sh", "-b", "-S", ".", "-s", STATUS, "-d", VERSION, "-o", "version.h"], cwd=tree,
                   check=True)

    def host(cwd, name, sources, *flags):
        subprocess.run([native["cc"], *native["cppflags"], *flags, "-O2", "-w", "-DCROSS_COMPILING", *sources, "-o", name,
                        *native["ldflags"]], cwd=cwd, check=True)

    builtins = tree / "builtins"
    host(tree, "mksignames", ["support/mksignames.c", "support/signames.c"], *DEFINES, "-DBUILDTOOL", "-I.", "-I./include", "-I./lib")
    host(tree, "mksyntax", ["mksyntax.c"], *DEFINES, "-I.", "-I./include", "-I./lib")
    host(builtins, "mkbuiltins", ["mkbuiltins.c"], "-DHAVE_CONFIG_H", "-DSHELL", "-I.", "-I..", "-I../include", "-I../lib")
    subprocess.run(["./mksignames", "signames.h"], cwd=tree, check=True)
    subprocess.run(["./mksyntax", "-o", "syntax.c"], cwd=tree, check=True)
    subprocess.run(["./mkbuiltins", "-externfile", "builtext.h", "-includefile", "builtext.h", "-structfile", "builtins.c",
                    "-noproduction", "-D", ".", *(f"{name}.def" for name in DEFINITIONS)], cwd=builtins, check=True)

    for name in DEFINITIONS:
        if name != "reserved":
            subprocess.run(["./mkbuiltins", "-D", ".", f"{name}.def"], cwd=builtins, check=True)

    system = ["-isystem", str(Path(include).resolve()), "-I", str(work / "tinfo" / "include")]
    shell = [(tree / name, work / "obj" / f"{Path(name).stem}.o", [*CFLAGS, *DEFINES, *includes(tree, [".", "include", "lib"]), *system])
             for name in SHELL]
    libraries = {}

    for name, (directory, sources, paths) in LIBRARIES.items():
        flags = [*CFLAGS, "-DHAVE_CONFIG_H", "-DSHELL", *includes(tree / directory, paths), *system]
        libraries[name] = [(tree / directory / source, work / "obj" / name / f"{Path(source).stem}.o",
                            [*flags, *OWN.get(f"{directory}/{source}", [])]) for source in sources]

    wasm.compile_all(cc, [*shell, *(unit for units in libraries.values() for unit in units)])

    for name, units in libraries.items():
        wasm.archive(ar, work / f"lib{name}.a", [obj for _, obj, _ in units])

    Path(output).parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([ld, *LINK, "-o", output, *(str(obj) for _, obj, _ in shell), *(str(work / f"lib{name}.a") for name in libraries),
                    libtinfo, libc], check=True)
    shutil.rmtree(work)


if __name__ == "__main__":
    main()
