#!/usr/bin/env python3
"""Build lib/ncurses: ncurses' terminfo library, libtinfo, of its release
tarball, for lib/c.

    make.py <cc> <ar> <tarball> <libc-include> <terminfo package> <native tools> <libtinfo.a> <include.tar>

Of ncurses only libtinfo is built, the terminfo database's reader and the
termcap functions over it, tgetent, tgetstr, tgoto and tputs among them,
which libedit and readline call: narrow characters, no termcap file, and
the database the terminfo package's share/terminfo. What its configure
would make is made here: ncurses_cfg.h is ours, and the values below are
those configure puts in its templates of headers. The rest its build's own
generators make, the scripts of the host's shell and awk with the
arguments ncurses' Makefiles give them, and make_hash and make_keys,
programs the host's C compiler makes and runs, by native tools, a JSON
object of its cc, cppflags and ldflags. include.tar is include/: curses.h,
ncurses.h, term.h, termcap.h, unctrl.h and ncurses_dll.h.
"""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "dev"))

import pkg  # noqa: E402
import wasm  # noqa: E402

# configure's values of the templates of include/.
VALUES = {
    "BROKEN_LINKER": "0", "GENERATED_EXT_FUNCS": "generated", "HAVE_SGTTY_H": "0", "HAVE_STDINT_H": "1",
    "HAVE_STDNORETURN_H": "0", "HAVE_TCGETATTR": "1", "HAVE_TERMIOS_H": "1", "HAVE_TERMIO_H": "0", "HAVE_VSSCANF": "1",
    "NCURSES_CCHARW_MAX": "5", "NCURSES_CH_T": "chtype", "NCURSES_CONST": "const", "NCURSES_EXT_COLORS": "0",
    "NCURSES_EXT_FUNCS": "1", "NCURSES_INLINE": "inline", "NCURSES_INTEROP_FUNCS": "1", "NCURSES_LIBUTF8": "0",
    "NCURSES_MAJOR": "6", "NCURSES_MINOR": "6", "NCURSES_MOUSE_VERSION": "2", "NCURSES_OK_WCHAR_T": "",
    "NCURSES_OPAQUE": "1", "NCURSES_OPAQUE_FORM": "1", "NCURSES_OPAQUE_MENU": "1", "NCURSES_OPAQUE_PANEL": "1",
    "NCURSES_OSPEED": "short", "NCURSES_PATCH": "20251230", "NCURSES_RGB_COLORS": "0", "NCURSES_SBOOL": "char",
    "NCURSES_SIZE_T": "short", "NCURSES_SP_FUNCS": "1", "NCURSES_TPARM_ARG": "intptr_t", "NCURSES_TPARM_VARARGS": "1",
    "NCURSES_USE_DATABASE": "1", "NCURSES_USE_TERMCAP": "0", "NCURSES_WATTR_MACROS": "0", "NCURSES_WCHAR_T": "0",
    "NCURSES_WCWIDTH_GRAPHICS": "1", "NCURSES_WINT_T": "0", "NCURSES_WRAP_PREFIX": "_nc_", "NCURSES_XNAMES": "1",
    "NEED_WCHAR_H": "0", "USE_BUILTIN_BOOL": "0", "USE_CXX_BOOL": "defined(__cplusplus)", "USE_STDBOOL_H": "1",
    "cf_cv_1UL": "1U", "cf_cv_enable_lp64": "1", "cf_cv_enable_reentrant": "0", "cf_cv_enable_sigwinch": "1",
    "cf_cv_type_of_bool": "unsigned char", "cf_cv_typeof_chtype": "uint32_t", "cf_cv_typeof_mmask_t": "uint32_t",
}

TEMPLATES = {"curses.h.in": "curses.head", "termcap.h.in": "termcap.h", "unctrl.h.in": "unctrl.h",
             "ncurses_dll.h.in": "ncurses_dll.h", "MKterm.h.awk.in": "MKterm.h.awk"}

CAPS = ["../include/Caps", "../include/Caps-ncurses"]

# The modules of ncurses/modules' termlib and ext_tinfo, as configure picks
# them for libtinfo, of ncurses/, the generated ones in it.
SOURCES = [
    "tinfo/access.c", "tinfo/add_tries.c", "tinfo/alloc_ttype.c", "codes.c", "comp_captab.c", "tinfo/comp_error.c",
    "tinfo/comp_hash.c", "comp_userdefs.c", "tinfo/db_iterator.c", "tinfo/doalloc.c", "tinfo/entries.c", "fallback.c",
    "tinfo/free_ttype.c", "tinfo/getenv_num.c", "tinfo/home_terminfo.c", "tinfo/init_keytry.c", "tinfo/lib_acs.c",
    "tinfo/lib_baudrate.c", "tinfo/lib_cur_term.c", "tinfo/lib_data.c", "tinfo/lib_has_cap.c", "tinfo/lib_kernel.c",
    "lib_keyname.c", "tinfo/lib_longname.c", "tinfo/lib_napms.c", "tinfo/lib_options.c", "tinfo/lib_raw.c",
    "tinfo/lib_setup.c", "tinfo/lib_termcap.c", "tinfo/lib_termname.c", "tinfo/lib_tgoto.c", "tinfo/lib_ti.c",
    "tinfo/lib_tparm.c", "tinfo/lib_tputs.c", "trace/lib_trace.c", "tinfo/lib_ttyflags.c", "tty/lib_twait.c",
    "tinfo/name_match.c", "names.c", "tinfo/obsolete.c", "tinfo/read_entry.c", "tinfo/read_termcap.c",
    "tinfo/strings.c", "base/tries.c", "tinfo/trim_sgr0.c", "unctrl.c", "trace/visbuf.c", "base/define_key.c",
    "tinfo/hashed_db.c", "base/key_defined.c", "base/keybound.c", "base/keyok.c", "base/version.c",
]


def run(cwd, command, output=None, stdin=None):
    """A generator of ncurses', its standard output output's, if any."""
    env = {**os.environ, "AWK": "awk", "LC_ALL": "C", "USE_SIGWINCH": "1"}
    done = subprocess.run(command, cwd=cwd, env=env, check=True, input=stdin, capture_output=output is not None)

    if output is not None:
        Path(cwd, output).write_bytes(done.stdout)


def main():
    if len(sys.argv) != 9:
        raise SystemExit(__doc__)

    cc, ar, tarball, libc_include, terminfo_package, native, library, include_tar = sys.argv[1:]
    native = json.loads(native)
    terminfo = pkg.root(terminfo_package) + "/share/terminfo"
    work = Path(os.environ.get("TMPDIR") or "/tmp") / "libncurses"
    shutil.rmtree(work, ignore_errors=True)
    tree = wasm.unpack(tarball, work / "src")
    include, ncurses = tree / "include", tree / "ncurses"
    shutil.copy(HERE / "ncurses_cfg.h", include / "ncurses_cfg.h")

    for template, name in TEMPLATES.items():
        text = (include / template).read_text()
        (include / name).write_text(re.sub(r"@(\w+)@", lambda m: VALUES[m[1]], text))

    key_defs = subprocess.run(["sh", "./MKkey_defs.sh", "./Caps", "./Caps-ncurses"], cwd=include, check=True,
                              capture_output=True, env={**os.environ, "AWK": "awk", "LC_ALL": "C"}).stdout
    (include / "curses.h").write_bytes((include / "curses.head").read_bytes() + key_defs + (include / "curses.tail").read_bytes())
    run(include, ["sh", "./MKhashsize.sh", "./Caps", "./Caps-ncurses"], "hashsize.h")
    run(include, ["sh", "./MKncurses_def.sh", "./ncurses_defs"], "ncurses_def.h")
    run(include, ["sh", "./MKparametrized.sh", "./Caps", "./Caps-ncurses"], "parametrized.h")
    run(include, ["awk", "-f", "MKterm.h.awk", "./Caps", "./Caps-ncurses"], "term.h")
    run(include, ["sh", "./edit_cfg.sh", "../include/ncurses_cfg.h", "term.h"])

    def helper(name):
        run(ncurses, [native["cc"], *native["cppflags"], "-DHAVE_CONFIG_H", "-DUSE_BUILD_CC", "-I.", "-I../include", "-O2", "-w",
                      f"tinfo/{name}.c", "-o", name, *native["ldflags"]])

    # In the order of ncurses/Makefile's: comp_captab.c runs make_hash, and
    # make_keys has names.c.
    run(ncurses, ["awk", "-f", "tinfo/MKcodes.awk", "bigstrings=1", *CAPS], "codes.c")
    helper("make_hash")
    run(ncurses, ["sh", "-e", "tinfo/MKcaptab.sh", "awk", "1", "tinfo/MKcaptab.awk", *CAPS], "comp_captab.c")
    run(ncurses, ["sh", "-e", "tinfo/MKuserdefs.sh", "awk", "1", *CAPS], "comp_userdefs.c")
    run(ncurses, ["sh", "-e", "tinfo/MKfallback.sh", terminfo, "../misc/terminfo.src", "", ""], "fallback.c")
    run(ncurses, ["awk", "-f", "tinfo/MKnames.awk", "bigstrings=1", *CAPS], "names.c")
    helper("make_keys")
    keys = subprocess.run(["sh", "tinfo/MKkeys_list.sh", *CAPS], cwd=ncurses, check=True, capture_output=True,
                          env={**os.environ, "AWK": "awk", "USE_SIGWINCH": "1", "LC_ALL": "C"}).stdout
    (ncurses / "keys.list").write_bytes(b"".join(sorted(keys.splitlines(keepends=True))))
    run(ncurses, ["./make_keys", "keys.list"], "init_keytry.h")
    run(ncurses, ["awk", "-f", "base/MKkeyname.awk", "use_sigwinch=1", "bigstrings=1", "keys.list"], "lib_keyname.c")
    run(ncurses, ["awk", "-f", "base/MKunctrl.awk", "bigstrings=1"], "unctrl.c", stdin=b"\n")

    flags = ["-O2", "-w", "-DHAVE_CONFIG_H", "-DBUILDING_NCURSES", "-DNDEBUG", "-DNCURSES_STATIC", "-DUSE_TERMLIB",
             f'-DTERMINFO="{terminfo}"', f'-DTERMINFO_DIRS="{terminfo}"', "-I", str(ncurses), "-I", str(include),
             "-isystem", str(Path(libc_include).resolve())]
    wasm.library(cc, ar, ncurses, SOURCES, flags, library, work)
    wasm.headers(include_tar, work / "out" / "include",
                 [(include / name, name) for name in ("curses.h", "term.h", "termcap.h", "unctrl.h", "ncurses_dll.h")] +
                 [(include / "curses.h", "ncurses.h")])
    shutil.rmtree(work)


if __name__ == "__main__":
    main()
