#pragma once

/*
 * Shared vocabulary of every public header. Every function is the
 * kernel's: lib/c's own of the name calls the kernel's import, declared
 * __KERNEL(name) under the C name __kernel_<name> (src/kernel.c), and does
 * nothing else; the kernel has it in its Go or in its libc.wasm (lib/libc),
 * which it links into the program. A program keeps its entry, the
 * variables POSIX has it define (src/crt.c) and the compiler's runtime.
 * A function that returns twice is its header's __INLINE definition, in
 * the frame of who calls it at every call and never emitted: a frame of
 * its own would be gone at the second return.
 * The ABI is wasm32 with a 64-bit long double, 64-bit time_t, off_t, ino_t
 * and dev_t; struct layouts below are what the kernel reads and writes.
 */

/*
 * A wchar_t is a character of ISO/IEC 10646 by its number, as C has an
 * implementation say so: of Unicode 15.0, which lib/libc's tables are of
 * (lib/libc/unicode.h).
 */
#define __STDC_ISO_10646__ 202209L

#ifdef __cplusplus
#define __BEGIN_DECLS extern "C" {
#define __END_DECLS }
#define __restrict __restrict__
#define __NOEXCEPT noexcept
#else
#define __BEGIN_DECLS
#define __END_DECLS
#define __restrict restrict
#define __NOEXCEPT
#endif

#define __KERNEL(name) __attribute__((__import_module__("kernel"), __import_name__(#name)))
#define __INLINE extern __inline __attribute__((__gnu_inline__, __always_inline__))
#define __NORETURN __attribute__((__noreturn__))
#define __RETURNS_TWICE __attribute__((__returns_twice__))
#define __PRINTF(f, a) __attribute__((__format__(__printf__, f, a)))
#define __SCANF(f, a) __attribute__((__format__(__scanf__, f, a)))

#ifndef NULL
#ifdef __cplusplus
#define NULL 0L
#else
#define NULL ((void*)0)
#endif
#endif

typedef __SIZE_TYPE__ size_t;
typedef long ssize_t;
typedef __PTRDIFF_TYPE__ ptrdiff_t;
typedef __INTPTR_TYPE__ intptr_t;
typedef __UINTPTR_TYPE__ uintptr_t;
typedef __INTMAX_TYPE__ intmax_t;
typedef __UINTMAX_TYPE__ uintmax_t;
typedef __WINT_TYPE__ wint_t;
typedef __builtin_va_list va_list;
typedef __builtin_va_list __gnuc_va_list;

#ifndef __cplusplus
typedef __WCHAR_TYPE__ wchar_t;
#endif

typedef long long off_t;
typedef long long off64_t;
typedef long long loff_t;
typedef int pid_t;
typedef int pthread_t;
typedef unsigned uid_t;
typedef unsigned gid_t;
typedef unsigned id_t;
typedef unsigned mode_t;
typedef unsigned nlink_t;
typedef unsigned long long dev_t;
typedef unsigned long long ino_t;
typedef unsigned long long ino64_t;
typedef long blksize_t;
typedef long long blkcnt_t;
typedef unsigned long long fsblkcnt_t;
typedef unsigned long long fsfilcnt_t;
typedef long long time_t;
typedef long long suseconds_t;
typedef long long clock_t;
typedef int clockid_t;
typedef void* timer_t;
typedef unsigned useconds_t;
typedef unsigned socklen_t;
typedef unsigned short sa_family_t;
typedef int key_t;
typedef unsigned long long rlim_t;
typedef struct __locale_struct* locale_t;
typedef unsigned short reclen_t;

typedef struct {
    unsigned long long __bits;
} sigset_t;

struct timespec {
    time_t tv_sec;
    long tv_nsec;
};

/* A terminal's window size: termios.h's, as POSIX.1-2024 has it, and sys/ioctl.h's. */
struct winsize {
    unsigned short ws_row;
    unsigned short ws_col;
    unsigned short ws_xpixel;
    unsigned short ws_ypixel;
};

struct timeval {
    time_t tv_sec;
    suseconds_t tv_usec;
};

struct iovec {
    void* iov_base;
    size_t iov_len;
};
