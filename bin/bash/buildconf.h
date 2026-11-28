/* bash's buildconf.h, configure's of buildconf.h.in for the programs its build runs on the host (bin/bash/make.py). */
#if !defined (BUILDCONF_H_)
#define BUILDCONF_H_
/* assume C90/POSIX-1992 compilation environment if cross-compiling */
/* pacify glibc */
#ifndef _POSIX_C_SOURCE
#  define _POSIX_C_SOURCE 2
#  define _XOPEN_SOURCE 500
#endif
#define HAVE_LOCALE_H 1
#define HAVE_UNISTD_H 1
#define HAVE_STRING_H 1
#define HAVE_STDLIB_H 1
#define HAVE_RENAME 1
/* defining this implies a C23 environment */
/* #undef HAVE_C_BOOL */
/* Don't assume this; it's from C99; let syntax.h define a replacement */
/* #undef HAVE_ISBLANK */
#define PROCESS_SUBSTITUTION 1
#define EXTENDED_GLOB 1
#endif /* BUILDCONF_H */
