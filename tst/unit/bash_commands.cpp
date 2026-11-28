//@ host: false
//@ compile-flags: -g -D_GNU_SOURCE
//@ stdout: "bash commands: ok\n"

// The commands of files bash runs in the foreground, which it starts by
// posix_spawn (bin/bash/patches/01-spawn.patch), as a child of fork has
// them: the signals bash ignores for itself at their defaults, SIGQUIT
// among them, and those trap '' ignores, an asynchronous list has ignored
// or the shell had ignored on entry still ignored; the arguments, the
// variables and the redirections, in their order, which the shell makes
// and undoes; 1 of a redirection that fails, as of a pipe's element's
// status. What spawn cannot start goes as fork has it: a script of no #!
// that bash runs with its redirections, 126 of a file that may not run,
// 127 of one that is not there.

#include <assert.h>
#include <fcntl.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>

static const int SIGNALS[] = {SIGINT, SIGQUIT, SIGTERM, SIGTSTP, SIGTTIN, SIGTTOU, SIGPIPE};

// The status of bash -c of the script, %s in it the program's path.
static int bash(const char* format, const char* self) {
    char script[1024];
    snprintf(script, sizeof script, format, self, self, self);
    const pid_t child = fork();
    assert(child >= 0);
    if (child == 0) {
        execl("/bin/bash", "bash", "-c", script, (char*)nullptr);
        _exit(99);
    }
    int status;
    assert(waitpid(child, &status, 0) == child && WIFEXITED(status));
    return WEXITSTATUS(status);
}

static void file(const char* path, const char* text, mode_t mode) {
    const int fd = open(path, O_WRONLY | O_CREAT | O_TRUNC, mode);
    assert(fd >= 0 && write(fd, text, strlen(text)) == ssize_t(strlen(text)) && close(fd) == 0);
    assert(chmod(path, mode) == 0);
}

static bool holds(const char* path, const char* text) {
    char buffer[256];
    const int fd = open(path, O_RDONLY);
    assert(fd >= 0);
    const ssize_t n = read(fd, buffer, sizeof buffer - 1);
    assert(n >= 0 && close(fd) == 0);
    buffer[n] = 0;
    if (strcmp(buffer, text) != 0) {
        fprintf(stderr, "%s: \"%s\", not \"%s\"\n", path, buffer, text);
        return false;
    }
    return true;
}

int main(int argc, char** argv) {
    if (argc == 2 && strcmp(argv[1], "ignored") == 0) {
        int mask = 0;
        for (size_t i = 0; i < sizeof SIGNALS / sizeof *SIGNALS; i++) {
            struct sigaction action{};
            assert(sigaction(SIGNALS[i], nullptr, &action) == 0);
            mask |= action.sa_handler == SIG_IGN ? 1 << i : 0;
        }
        return mask;
    }
    if (argc >= 2 && strcmp(argv[1], "args") == 0) {
        const char* one = getenv("ONE");
        assert(argc == 4 && strcmp(argv[2], "a b") == 0 && strcmp(argv[3], "c") == 0 && one && strcmp(one, "1") == 0);
        puts("out");
        return 5;
    }
    if (argc == 2 && strcmp(argv[1], "both") == 0) {
        fputs("to-out\n", stdout);
        fflush(stdout);
        fputs("to-err\n", stderr);
        return 0;
    }
    const char* self = argv[0];
    const int INT = 1, QUIT = 2, TSTP = 8, PIPE = 64;

    assert(bash("%s ignored; exit $?", self) == 0);
    assert(bash("{ %s ignored; } & wait $!; exit $?", self) == (INT | QUIT));
    assert(bash("trap '' INT; %s ignored; exit $?", self) == INT);
    assert(bash("trap 'echo int' INT; %s ignored; exit $?", self) == 0);
    assert(bash("( trap '' QUIT; %s ignored; exit $? ) & wait $!; exit $?", self) == (INT | QUIT));
    assert(bash("trap 'echo quit' QUIT; %s ignored; exit $?", self) == 0);
    assert(bash("trap '' TSTP; %s ignored; exit $?", self) == TSTP);
    assert(bash("trap '' PIPE; %s ignored; exit $?", self) == PIPE);
    assert(bash("%s ignored | /bin/cat; exit ${PIPESTATUS[0]}", self) == 0);
    signal(SIGINT, SIG_IGN);
    assert(bash("%s ignored; exit $?", self) == INT);
    signal(SIGINT, SIG_DFL);

    assert(bash("ONE=1 %s args 'a b' c > /run/out; echo $? >> /run/out", self) == 0);
    assert(holds("/run/out", "out\n5\n"));
    assert(bash("{ %s both 2>&1 > /run/both; } > /run/first", self) == 0);
    assert(holds("/run/both", "to-out\n") && holds("/run/first", "to-err\n"));
    assert(bash("%s both 2> /run/error > /run/no/such; exit $?", self) == 1);
    assert(bash("%s both 2> /dev/null > /run/no/such; echo $? > /run/status; %s both > /run/after 2> /dev/null", self) == 0);
    assert(holds("/run/status", "1\n") && holds("/run/after", "to-out\n"));
    assert(bash("set -C; : > /run/kept; %s both 2> /dev/null > /run/kept; exit $?", self) == 1);
    assert(bash("set -o pipefail; /bin/false | /bin/true; exit $?", self) == 1);
    assert(bash("/bin/echo abc | /bin/tr b x > /run/piped", self) == 0 && holds("/run/piped", "axc\n"));
    assert(bash("/bin/true x y > /dev/null 2>&1; echo \"$_\" > /run/last; ONE=1 %s args 'a b' c > /dev/null", self) == 5);
    assert(holds("/run/last", "y\n"));

    file("/run/plain-script", "echo from-script \"$1\"\n", 0755);
    assert(bash("/run/plain-script one > /run/script-out; exit $?", self) == 0 && holds("/run/script-out", "from-script one\n"));
    file("/run/not-runnable", "echo never\n", 0644);
    assert(bash("/run/not-runnable 2> /dev/null; exit $?", self) == 126);
    assert(bash("/run/not-there 2> /dev/null; exit $?", self) == 127);
    puts("bash commands: ok");
}
