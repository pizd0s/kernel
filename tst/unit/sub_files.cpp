//@ host: false
//@ compile-flags: -g -D_GNU_SOURCE
//@ stdout: "sub files: ok\n"

// subfile, the kernel's file of a part of another, as a file system of
// read-only files opens them: its reads, from its position and at an
// offset, and its seeks are of the part's bytes, to their end; fstat says
// the stat it was given, its size the part's, funiqid the id after it,
// fstatfs the statfs; a write is EBADF and a change of mode EROFS; two of
// one dev and ino are one file to flock; it is close on exec and keeps
// the bytes past the close of the file it is of. A stat of no regular
// file, a short answer and no descriptor are refused.

#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/file.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <sys/statfs.h>
#include <unistd.h>

// An FSTAT's and an FSTATFS's answers, lib/protocol's stat and statfs.
struct Stat {
    uint64_t ino;
    uint64_t size;
    uint64_t mtime;
    uint32_t mode;
    uint32_t nlink;
    uint32_t uid;
    uint32_t gid;
    uint64_t atime;
    uint64_t dev;
    uint64_t ctime;
};

struct [[gnu::packed]] Statfs {
    uint64_t blocks;
    uint64_t bfree;
    uint64_t files;
    uint64_t ffree;
    uint64_t dev;
    uint32_t bsize;
    uint32_t namemax;
    uint32_t flags;
};

struct [[gnu::packed]] Said {
    Stat st;
    unsigned char id[16];
};

static char bytes[] = "0123456789abcdef";

static int part(int of, const Said& said, size_t size = sizeof(Said)) {
    const Statfs fs{100, 0, 7, 0, said.st.dev, 4096, 255, 1};
    return subfile(of, 4, 8, &said, size, &fs, sizeof fs);
}

int main() {
    const int mem = memfile(bytes, sizeof bytes - 1, O_RDONLY);
    assert(mem >= 0);
    Said said{{77, 999, 1500000000123456789, S_IFREG | 0644, 1, 0, 0, 1400000000, 4242, 1500000000123456789}, {}};
    for (int i = 0; i < 16; ++i) {
        said.id[i] = (unsigned char)(i * 17);
    }
    const int fd = part(mem, said);
    assert(fd >= 0 && fcntl(fd, F_GETFD) == FD_CLOEXEC && close(mem) == 0);
    char got[32] = {};
    assert(read(fd, got, sizeof got) == 8 && memcmp(got, "456789ab", 8) == 0 && read(fd, got, sizeof got) == 0);
    assert(pread(fd, got, 3, 2) == 3 && memcmp(got, "678", 3) == 0 && pread(fd, got, 3, 8) == 0);
    assert(lseek(fd, 0, SEEK_END) == 8 && lseek(fd, -3, SEEK_CUR) == 5 && read(fd, got, 2) == 2 && memcmp(got, "9a", 2) == 0);
    assert(lseek(fd, -1, SEEK_SET) == -1 && errno == EINVAL);
    struct stat st{};
    assert(fstat(fd, &st) == 0 && st.st_ino == 77 && st.st_dev == 4242 && st.st_size == 8 && st.st_mode == (S_IFREG | 0644));
    assert(st.st_nlink == 1 && st.st_mtim.tv_sec == 1500000000 && st.st_mtim.tv_nsec == 123456789);
    unsigned char id[64];
    assert(funiqid(fd, id, sizeof id) == 16 && memcmp(id, said.id, 16) == 0);
    struct statfs fs{};
    assert(fstatfs(fd, &fs) == 0 && fs.f_blocks == 100 && fs.f_files == 7 && fs.f_namelen == 255);
    assert(write(fd, "x", 1) == -1 && errno == EBADF);
    assert(fchmod(fd, 0600) == -1 && errno == EROFS);
    const int again = part(open("/dev/null", O_RDONLY), said);
    assert(again >= 0 && flock(fd, LOCK_EX) == 0);
    assert(flock(again, LOCK_EX | LOCK_NB) == -1 && errno == EWOULDBLOCK && flock(fd, LOCK_UN) == 0);
    Said dir = said;
    dir.st.mode = S_IFDIR | 0755;
    assert(part(fd, dir) == -1 && errno == EINVAL);
    assert(part(fd, said, sizeof(Stat) - 1) == -1 && errno == EINVAL);
    assert(part(-1, said) == -1 && errno == EBADF);
    puts("sub files: ok");
}
