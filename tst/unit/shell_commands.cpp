//@ host: false
//@ compile-flags: -g -D_GNU_SOURCE
//@ stdout: "shell commands: ok\n"

// The commands of files sh runs in the foreground, which it starts by
// posix_spawn (bin/busybox/patches/06-ash-spawn.patch): the program gets
// its arguments, the command's variables and the shell's redirections,
// SIGQUIT at its default though the shell ignores it for itself, and
// ignored where trap '' ignores it, and its status is the command's; a
// name is found in PATH. What spawn cannot start goes as fork has it: a
// script of no #! that sh runs, 127 of a file that is not there, 126 of
// one that may not be run.

#include <assert.h>
#include <fcntl.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <unistd.h>

static int sh(const char* format, const char* self = "") {
    char script[512];
    snprintf(script, sizeof script, format, self, self);
    const int status = system(script);
    assert(status != -1 && WIFEXITED(status));
    return WEXITSTATUS(status);
}

static bool ignored(int sig) {
    struct sigaction action{};
    assert(sigaction(sig, nullptr, &action) == 0);
    return action.sa_handler == SIG_IGN;
}

int main(int argc, char** argv) {
    if (argc == 2 && strcmp(argv[1], "quit") == 0) {
        return ignored(SIGQUIT) ? 2 : 3;
    }
    if (argc >= 2 && strcmp(argv[1], "args") == 0) {
        const char* one = getenv("ONE");
        assert(argc == 4 && strcmp(argv[2], "a b") == 0 && strcmp(argv[3], "c") == 0 && one && strcmp(one, "1") == 0);
        puts("out");
        return 5;
    }
    const char* self = argv[0];
    assert(sh("%s quit; exit $?", self) == 3);
    assert(sh("trap '' QUIT; %s quit; exit $?", self) == 2);
    assert(sh("ONE=1 %s args 'a b' c > /run/out; echo $? >> /run/out", self) == 0);
    char got[16] = {};
    const int out = open("/run/out", O_RDONLY);
    assert(out >= 0 && read(out, got, sizeof got - 1) == 6 && strcmp(got, "out\n5\n") == 0 && close(out) == 0);
    assert(sh("mkdir -p /run/bin && cp %s /run/bin/probe && PATH=/run/bin:/bin probe quit; exit $?", self) == 3);
    assert(sh("printf 'exit 7\\n' > /run/plain && chmod +x /run/plain && /run/plain; exit $?") == 7);
    assert(sh("/run/missing 2> /dev/null; exit $?") == 127);
    assert(sh("printf x > /run/denied && chmod -x /run/denied && /run/denied 2> /dev/null; exit $?") == 126);
    puts("shell commands: ok");
}
