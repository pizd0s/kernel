//@ host: false
//@ compile-flags: -g -D_GNU_SOURCE
//@ stdout: "epoll replies: ok\n"

// epoll_reply_wait, this system's own: it closes a descriptor, where a
// server answered a request, and waits. The wait finds what the close
// did, a signal ends it as epoll_pwait's, and the descriptor is closed
// when the wait fails too.

#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdio.h>
#include <sys/epoll.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <unistd.h>

static volatile sig_atomic_t alarms;

static void alarmed(int) {
    alarms = alarms + 1;
}

static bool closed(int fd) {
    return fcntl(fd, F_GETFD) == -1 && errno == EBADF;
}

int main() {
    const int ep = epoll_create1(EPOLL_CLOEXEC);
    int pair[2];
    assert(ep >= 0 && socketpair(AF_UNIX, SOCK_SEQPACKET, 0, pair) == 0);
    epoll_event event{};
    event.events = EPOLLIN;
    event.data.fd = pair[0];
    assert(epoll_ctl(ep, EPOLL_CTL_ADD, pair[0], &event) == 0);
    assert(epoll_reply_wait(ep, -1, &event, 1, 0, nullptr) == 0);
    assert(epoll_reply_wait(ep, pair[1], &event, 1, -1, nullptr) == 1);
    assert(event.data.fd == pair[0] && (event.events & EPOLLHUP) && closed(pair[1]));
    assert(epoll_ctl(ep, EPOLL_CTL_DEL, pair[0], nullptr) == 0);
    assert(epoll_reply_wait(ep, pair[0], &event, 0, 0, nullptr) == -1 && errno == EINVAL && closed(pair[0]));

    struct sigaction action = {};
    action.sa_handler = alarmed;
    assert(sigaction(SIGALRM, &action, nullptr) == 0);
    sigset_t blocked, none;
    assert(sigemptyset(&none) == 0 && sigemptyset(&blocked) == 0 && sigaddset(&blocked, SIGALRM) == 0);
    assert(sigprocmask(SIG_BLOCK, &blocked, nullptr) == 0);
    const itimerval timer = {{0, 0}, {0, 20000}};
    assert(setitimer(ITIMER_REAL, &timer, nullptr) == 0);
    const int spare = dup(ep);
    assert(epoll_reply_wait(ep, spare, &event, 1, -1, &none) == -1 && errno == EINTR && alarms == 1 && closed(spare));
    assert(close(ep) == 0);
    puts("epoll replies: ok");
    return 0;
}
