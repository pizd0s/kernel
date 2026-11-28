//@ host: false
//@ compile-flags: -g -D_GNU_SOURCE
//@ stdout: "file ids: ok\n"

// funiqid, the id of a file's bytes as they are: one for every open of
// the file while its bytes are, another once they change, by a write of
// as many bytes in their place too, and another file's another; of a
// file of the image's, the md5 of its bytes, as md5sum says, of /run's,
// and a memfile's, another each time; ERANGE where the room is short,
// EBADF of no descriptor. And exec by it: a program rewritten in its
// place runs as it is now, though the kernel keeps a program's code by
// its dev and id.

#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <unistd.h>

struct Id {
    unsigned char bytes[64];
    ssize_t length;
};

static Id idOf(int fd) {
    Id id{};
    id.length = funiqid(fd, id.bytes, sizeof id.bytes);
    assert(id.length > 0 && id.length <= 64);
    return id;
}

static bool same(const Id& a, const Id& b) {
    return a.length == b.length && memcmp(a.bytes, b.bytes, size_t(a.length)) == 0;
}

// Puts the bytes of from into to in their place: to keeps its inode.
static void put(const char* to, const char* from) {
    const int input = open(from, O_RDONLY), output = open(to, O_WRONLY | O_CREAT | O_TRUNC, 0755);
    assert(input >= 0 && output >= 0);
    char bytes[4096];
    ssize_t length;
    while ((length = read(input, bytes, sizeof bytes)) > 0) {
        assert(write(output, bytes, size_t(length)) == length);
    }
    assert(length == 0 && close(input) == 0 && close(output) == 0);
}

static int run(const char* path, const char* name, const char* arg) {
    const pid_t child = fork();
    assert(child >= 0);
    if (child == 0) {
        execl(path, name, arg, nullptr);
        _exit(127);
    }
    int status;
    assert(waitpid(child, &status, 0) == child && WIFEXITED(status));
    return WEXITSTATUS(status);
}

int main(int argc, char** argv) {
    if (argc == 2 && strcmp(argv[1], "child") == 0) {
        return 17;
    }
    const int fd = open("/run/ids", O_RDWR | O_CREAT | O_TRUNC, 0644);
    assert(fd >= 0 && write(fd, "one", 3) == 3);
    const Id first = idOf(fd);
    const int again = open("/run/ids", O_RDONLY);
    assert(again >= 0 && same(idOf(fd), first) && same(idOf(again), first));
    assert(pwrite(fd, "two", 3, 0) == 3);
    const Id second = idOf(fd);
    assert(!same(second, first) && same(idOf(again), second));
    unsigned char room[64];
    assert(funiqid(fd, room, size_t(second.length - 1)) == -1 && errno == ERANGE);
    assert(funiqid(-1, room, sizeof room) == -1 && errno == EBADF);
    const int other = open("/run/other", O_RDWR | O_CREAT | O_TRUNC, 0644);
    assert(other >= 0 && write(other, "two", 3) == 3 && !same(idOf(other), second));
    const int image = open("/bin/true", O_RDONLY);
    assert(image >= 0);
    const Id digest = idOf(image);
    assert(digest.length == 16 && same(idOf(image), digest));
    char hex[33], line[128];
    for (int i = 0; i < 16; ++i) {
        snprintf(hex + 2 * i, 3, "%02x", digest.bytes[i]);
    }
    FILE* sum = popen("md5sum /bin/true", "r");
    assert(sum && fgets(line, sizeof line, sum) && pclose(sum) == 0 && strncmp(line, hex, 32) == 0);
    static char memory[16];
    const int mem = memfile(memory, sizeof memory, O_RDWR);
    assert(mem >= 0 && !same(idOf(mem), idOf(mem)));
    put("/run/program", argv[0]);
    assert(run("/run/program", "program", "child") == 17);
    put("/run/program", "/bin/true");
    assert(run("/run/program", "true", nullptr) == 0);
    put("/run/program", argv[0]);
    assert(run("/run/program", "program", "child") == 17);
    puts("file ids: ok");
}
