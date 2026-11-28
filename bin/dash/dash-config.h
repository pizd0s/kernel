/* dash's config.h, what its configure --with-libedit finds of lib/c and
 * lib/edit (bin/dash/make.py): no memfd_create, tee or sigsetmask. */

#define HAVE_ALLOCA_H 1
#define HAVE_BSEARCH 1
#define HAVE_DECL_ISBLANK 1
#define HAVE_FACCESSAT 1
#define HAVE_FNMATCH 1
#define HAVE_F_DUPFD_CLOEXEC 1
#define HAVE_GETPWNAM 1
#define HAVE_GETRLIMIT 1
#define HAVE_INTTYPES_H 1
#define HAVE_ISALPHA 1
#define HAVE_KILLPG 1
#define HAVE_MEMPCPY 1
#define HAVE_MEMRCHR 1
#define HAVE_PATHS_H 1
#define HAVE_STDINT_H 1
#define HAVE_STDIO_H 1
#define HAVE_STDLIB_H 1
#define HAVE_STPCPY 1
#define HAVE_STRCHRNUL 1
#define HAVE_STRINGS_H 1
#define HAVE_STRING_H 1
#define HAVE_STRSIGNAL 1
#define HAVE_STRTOD 1
#define HAVE_STRTOIMAX 1
#define HAVE_STRTOUMAX 1
#define HAVE_ST_MTIM 1
#define HAVE_SYSCONF 1
#define HAVE_SYS_STAT_H 1
#define HAVE_SYS_TYPES_H 1
#define HAVE_SYS_WAIT_H 1
#define HAVE_UNISTD_H 1
#define HAVE_WAIT3 1
#define HAVE_WCHAR_H 1

#define PACKAGE "dash"
#define PACKAGE_BUGREPORT ""
#define PACKAGE_NAME "dash"
#define PACKAGE_STRING "dash 0.5.13.6"
#define PACKAGE_TARNAME "dash"
#define PACKAGE_URL ""
#define PACKAGE_VERSION "0.5.13.6"

/* lib/c's off_t, ino_t and the rest are 64-bit, and it has no *64 calls. */
#define dirent64 dirent
#define fstat64 fstat
#define glob64 glob
#define glob64_t glob_t
#define globfree64 globfree
#define lstat64 lstat
#define open64 open
#define readdir64 readdir
#define stat64 stat

#define SIZEOF_INTMAX_T 8
#define SIZEOF_LONG_LONG_INT 8
#define STDC_HEADERS 1
#define USE_MEMFD_CREATE 1
#define USE_TEE 0

#ifndef _GNU_SOURCE
#define _GNU_SOURCE 1
#endif
