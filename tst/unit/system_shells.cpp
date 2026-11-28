//@ host: false
//@ stdout: "system shells: ok\n"

// dash and bash, the system's shells besides sh (bin/dash, bin/bash): each
// runs a script of POSIX's sh, its output the one it should be, and bash
// one of its own, of its arrays, [[ ]], brace and extended patterns, the
// substitution of a process, a FIFO's, a coprocess and mapfile.

#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <sys/wait.h>
#include <unistd.h>

static const char* const POSIX =
    "f() { echo \"f:$1\"; }; f a\n"
    "x=$(echo sub); echo \"$x\"\n"
    "i=0; while [ $i -lt 3 ]; do i=$((i + 1)); done; echo $i\n"
    "case abc in a*) echo case;; esac\n"
    "set -- one two; echo $# \"$2\"\n"
    "v=abc.def; echo \"${v%.*} ${v#*.}\"\n"
    "printf '%s-%d\\n' p 7\n"
    "read -r line <<EOF\n"
    "here\n"
    "EOF\n"
    "echo \"$line\"\n"
    "(exit 3); echo $?\n"
    "trap 'echo trap' EXIT\n";

static const char* const POSIX_OUTPUT = "f:a\nsub\n3\ncase\n2 two\nabc def\np-7\nhere\n3\ntrap\n";

static const char* const BASH =
    "a=(x y z); echo \"${#a[@]} ${a[2]}\"\n"
    "declare -A m=([k]=v); echo \"${m[k]}\"\n"
    "[[ abc == a?c ]] && echo match\n"
    "echo {1..3}\n"
    "cat <(echo procsub)\n"
    "shopt -s extglob; s=aaab; echo \"${s//+(a)/-}\"\n"
    "echo \"${BASH_VERSINFO[0]}.${BASH_VERSINFO[1]}\"\n"
    "coproc { read -r l; echo \"co:$l\"; }\n"
    "echo hi >&\"${COPROC[1]}\"; read -r r <&\"${COPROC[0]}\"; echo \"$r\"; wait\n"
    "mapfile -t lines < <(printf '1\\n2\\n'); echo \"${#lines[@]}\"\n";

static const char* const BASH_OUTPUT = "3 z\nv\nmatch\n1 2 3\nprocsub\n-b\n5.3\nco:hi\n2\n";

// The standard output of shell -c script, which exits 0.
static void run(const char* shell, const char* script, const char* expected) {
    int out[2];
    assert(pipe(out) == 0);
    const pid_t child = fork();
    assert(child >= 0);
    if (child == 0) {
        dup2(out[1], 1);
        close(out[0]);
        close(out[1]);
        execl(shell, shell, "-c", script, (char*)nullptr);
        _exit(127);
    }
    close(out[1]);
    char buffer[1024];
    size_t size = 0;
    ssize_t n;
    while ((n = read(out[0], buffer + size, sizeof buffer - 1 - size)) > 0) {
        size += size_t(n);
    }
    buffer[size] = 0;
    close(out[0]);
    int status;
    assert(waitpid(child, &status, 0) == child && WIFEXITED(status) && WEXITSTATUS(status) == 0);
    if (strcmp(buffer, expected) != 0) {
        fprintf(stderr, "%s: %s", shell, buffer);
        assert(!"the shell's output");
    }
}

int main() {
    run("/bin/dash", POSIX, POSIX_OUTPUT);
    run("/bin/bash", POSIX, POSIX_OUTPUT);
    run("/bin/bash", BASH, BASH_OUTPUT);
    puts("system shells: ok");
}
