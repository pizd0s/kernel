#pragma once

#include <__base.h>

__BEGIN_DECLS

/*
 * sendfile, Linux's: up to count bytes of in_fd, a regular file, written
 * to out_fd as write writes them, from *offset, which is then after them,
 * or with no offset from in_fd's position, which is; the bytes written,
 * or -1. An in_fd of another kind and an out_fd of O_APPEND are EINVAL.
 * A write that takes less ends it, as a signal does, and it says the
 * bytes that went.
 */
ssize_t sendfile(int, int, off_t*, size_t);

__END_DECLS
