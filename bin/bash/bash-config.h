/* bash's config.h, what its configure finds of lib/c on wasm32 and of
 * lib/ncurses's libtinfo (bin/bash/make.py), with the answers it cannot
 * find when it cross-compiles as the system has them: wait's status is
 * Linux's, an exit's code 8 bits up (WEXITSTATUS_OFFSET); FIFOs are there
 * and /dev/fd, /proc/self/fd and /dev/stdin are not, so a substitution of
 * a process is a FIFO's; printf has %a; the real-time signals are usable;
 * getcwd allocates of a size of 0. A pipeline's processes wait for its
 * last to start, as configure has it on Linux (PGRP_PIPE): a process joins
 * only a group that is there, and its first could be gone. */

#ifndef _CONFIG_H_
#define _CONFIG_H_

#define JOB_CONTROL 1

#define ALIAS 1

#define PUSHD_AND_POPD 1

#define BRACE_EXPANSION 1

#define READLINE 1

#define BANG_HISTORY 1

#define HISTORY 1

#if defined (BRACE_EXPANSION) && defined (READLINE)
#  define BRACE_COMPLETION
#endif

#define HELP_BUILTIN 1

#define RESTRICTED_SHELL 1

#define PROCESS_SUBSTITUTION 1

#define PROMPT_STRING_DECODE 1

#define SELECT_COMMAND 1

#define COMMAND_TIMING 1

#define ARRAY_VARS 1

#define DPAREN_ARITHMETIC 1

#define EXTENDED_GLOB 1

#define EXTGLOB_DEFAULT 0

#define COND_COMMAND 1

#define COND_REGEXP 1

#define COPROCESS_SUPPORT 1

#define ARITH_FOR_COMMAND 1

#define NETWORK_REDIRECTIONS 1

#define PROGRAMMABLE_COMPLETION 1

#define DEBUGGER 1

#define MEMSCRAMBLE 1

#define CASEMOD_ATTRS 1

#define CASEMOD_EXPANSIONS 1

#define GLOBASCII_DEFAULT 1

#define FUNCTION_IMPORT 1

#define BASH_SOURCE_FULLPATH_DEFAULT 0

#include "config-top.h"

#define restrict __restrict__

#define HAVE_STRINGIZE 1

#define HAVE_LONG_DOUBLE 1

#define HAVE_LONG_LONG_INT 1

#define HAVE_UNSIGNED_LONG_LONG_INT 1

#define SIZEOF_INT 4

#define SIZEOF_LONG 4

#define SIZEOF_CHAR_P 4

#define SIZEOF_SIZE_T 4

#define SIZEOF_DOUBLE 8

#define SIZEOF_INTMAX_T 8

#define SIZEOF_LONG_LONG 8

#define SIZEOF_WCHAR_T 4

#define DEFAULT_MAIL_DIRECTORY "unknown"

#define _GNU_SOURCE 1

#define __EXTENSIONS__ 1

#define _ALL_SOURCE 1

#define _POSIX_PTHREAD_SEMANTICS 1
#define _TANDEM_SOURCE 1

#define HAVE_ALLOCA 1

#define HAVE_ALLOCA_H 1

#define MAJOR_IN_SYSMACROS 1

#define bits16_t short

#define u_bits16_t unsigned short

#define bits32_t int

#define u_bits32_t unsigned int

#define bits64_t double

#define HAVE_MBSTATE_T 1

#define HAVE_QUAD_T 1

#define HAVE_WCHAR_T 1

#define HAVE_WCTYPE_T 1

#define HAVE_WINT_T 1

#define RLIMTYPE rlim_t

#define GETGROUPS_T gid_t

#define HAVE_DECL_SYS_SIGLIST 0

#define HAVE_SYS_ERRLIST 1

#define HAVE_STRUCT_DIRENT_D_INO 1

#define HAVE_STRUCT_DIRENT_D_FILENO 1

#define HAVE_STRUCT_DIRENT_D_TYPE 1

#define FIONREAD_IN_SYS_IOCTL 1

#define GWINSZ_IN_SYS_IOCTL 1

#define STRUCT_WINSIZE_IN_SYS_IOCTL 1

#define TERMIOS_LDISC 1

#define HAVE_STRUCT_STAT_ST_BLOCKS 1

#define HAVE_STRUCT_TM_TM_ZONE 1
#define HAVE_TM_ZONE 1

#define HAVE_TIMEVAL 1

#define HAVE_STRUCT_TIMEZONE 1

#define WEXITSTATUS_OFFSET 8

#define HAVE_STRUCT_TIMESPEC 1
#define TIME_H_DEFINES_STRUCT_TIMESPEC 1

#define HAVE_STRUCT_STAT_ST_ATIM_TV_NSEC 1
#define TYPEOF_STRUCT_STAT_ST_ATIM_IS_STRUCT_TIMESPEC 1

#define HAVE_GETPW_DECLS 1

#define HAVE_DECL_AUDIT_USER_TTY 0

#define HAVE_DECL_BRK 0

#define HAVE_DECL_CONFSTR 1

#define HAVE_DECL_PRINTF 1

#define HAVE_DECL_SBRK 0

#define HAVE_DECL_STRCPY 1

#define HAVE_DECL_STRSIGNAL 1

#define HAVE_DECL_STRTOLD 1

#define HAVE_DECL_STRTOIMAX 1
#define HAVE_DECL_STRTOL 1
#define HAVE_DECL_STRTOLL 1
#define HAVE_DECL_STRTOUL 1
#define HAVE_DECL_STRTOULL 1
#define HAVE_DECL_STRTOUMAX 1

#define HAVE_DECL_CLEARERR_UNLOCKED 1
#define HAVE_DECL_FEOF_UNLOCKED 1
#define HAVE_DECL_FERROR_UNLOCKED 1
#define HAVE_DECL_FFLUSH_UNLOCKED 1
#define HAVE_DECL_FGETS_UNLOCKED 1
#define HAVE_DECL_FPUTC_UNLOCKED 1
#define HAVE_DECL_FPUTS_UNLOCKED 1
#define HAVE_DECL_FREAD_UNLOCKED 1
#define HAVE_DECL_FWRITE_UNLOCKED 1
#define HAVE_DECL_GETC_UNLOCKED 1
#define HAVE_DECL_GETCHAR_UNLOCKED 1
#define HAVE_DECL_PUTC_UNLOCKED 1
#define HAVE_DECL_PUTCHAR_UNLOCKED 1

#define GETPGRP_VOID 1

#define PGRP_PIPE 1

#define CAN_REDEFINE_GETENV 1

#define HAVE_STD_PUTENV 1

#define HAVE_STD_UNSETENV 1

#define HAVE_PRINTF_A_FORMAT 1

#define HAVE_LANGINFO_CODESET 1

#define HAVE_HASH_BANG_EXEC 1

#define ICONV_CONST

#define HAVE_POSIX_SIGNALS 1

#define HAVE_ASPRINTF 1

#define HAVE_BCOPY 1

#define HAVE_BZERO 1

#define HAVE_CLOCK_GETTIME 1

#define HAVE_CONFSTR 1

#define HAVE_DLCLOSE 1

#define HAVE_DLOPEN 1

#define HAVE_DLSYM 1

#define HAVE_DPRINTF 1

#define HAVE_DUP2 1

#define HAVE_EACCESS 1

#define HAVE_FACCESSAT 1

#define HAVE_FCNTL 1

#define HAVE_FNMATCH 1

#define FNMATCH_EQUIV_FALLBACK 0

#define HAVE_FPURGE 1
#define HAVE___FPURGE 1
#define HAVE_DECL_FPURGE 1

#define HAVE_GETADDRINFO 1

#define HAVE_GETCWD 1

#define HAVE_GETENTROPY 1

#define HAVE_GETDTABLESIZE 1

#define HAVE_GETGROUPS 1

#define HAVE_GETHOSTBYNAME 1

#define HAVE_GETHOSTNAME 1

#define HAVE_GETPAGESIZE 1

#define HAVE_GETPEERNAME 1

#define HAVE_GETPWENT 1

#define HAVE_GETPWNAM 1

#define HAVE_GETPWUID 1

#define HAVE_GETRANDOM 1

#define HAVE_GETRLIMIT 1

#define HAVE_GETRUSAGE 1

#define HAVE_GETSERVBYNAME 1

#define HAVE_GETSERVENT 1

#define HAVE_GETTIMEOFDAY 1

#define HAVE_ICONV 1

#define HAVE_IMAXDIV 1

#define HAVE_INET_ATON 1

#define HAVE_ISASCII 1

#define HAVE_ISBLANK 1

#define HAVE_ISGRAPH 1

#define HAVE_ISPRINT 1

#define HAVE_ISSPACE 1

#define HAVE_ISWCTYPE 1

#define HAVE_ISWLOWER 1

#define HAVE_ISWUPPER 1

#define HAVE_ISXDIGIT 1

#define HAVE_KILL 1

#define HAVE_KILLPG 1

#define HAVE_LSTAT 1

#define HAVE_MBRLEN 1

#define HAVE_MBRTOWC 1

#define HAVE_MBSNRTOWCS 1

#define HAVE_MBSRTOWCS 1

#define HAVE_MEMMOVE 1

#define HAVE_MEMSET 1

#define HAVE_MKDTEMP 1

#define HAVE_MKFIFO 1

#define HAVE_MKSTEMP 1

#define HAVE_PATHCONF 1

#define HAVE_PSELECT 1

#define HAVE_PUTENV 1

#define HAVE_RAISE 1

#define HAVE_RANDOM 1

#define HAVE_READLINK 1

#define HAVE_REGCOMP 1

#define HAVE_REGEXEC 1

#define HAVE_RENAME 1

#define HAVE_SELECT 1

#define HAVE_SETENV 1

#define HAVE_SETITIMER 1

#define HAVE_SETLINEBUF 1

#define HAVE_SETLOCALE 1

#define HAVE_DECL_SETREGID 1

#define HAVE_SETRESGID 1

#define HAVE_SETRESUID 1

#define HAVE_SETVBUF 1

#define HAVE_POSIX_SIGSETJMP 1

#define HAVE_SNPRINTF 1

#define HAVE_STATFS 1

#define HAVE_STRCASECMP 1

#define HAVE_STRCASESTR 1

#define HAVE_STRCHR 1

#define HAVE_STRERROR 1

#define HAVE_STRFTIME 1

#define HAVE_STRLCAT 1

#define HAVE_STRNLEN 1

#define HAVE_STRPBRK 1

#define HAVE_STRSTR 1

#define HAVE_STRTOD 1

#define HAVE_STRTOIMAX 1

#define HAVE_STRTOL 1

#define HAVE_STRTOLL 1

#define HAVE_STRTOUL 1

#define HAVE_STRTOULL 1

#define HAVE_STRTOUMAX 1

#define HAVE_STRSIGNAL 1

#define HAVE_SYSCONF 1

#define HAVE_SYSLOG 1

#define HAVE_TCGETATTR 1

#define HAVE_TCGETPGRP 1

#define HAVE_TCGETWINSIZE 1

#define HAVE_TCSETWINSIZE 1

#define HAVE_TIMES 1

#define HAVE_TOWLOWER 1

#define HAVE_TOWUPPER 1

#define HAVE_TTYNAME 1

#define HAVE_TZSET 1

#define HAVE_UNAME 1

#define HAVE_UNSETENV 1

#define HAVE_VASPRINTF 1

#define HAVE_VPRINTF 1

#define HAVE_VSNPRINTF 1

#define HAVE_WAITPID 1

#define HAVE_WAIT3 1

#define HAVE_WCRTOMB 1

#define HAVE_WCSCOLL 1

#define HAVE_WCSDUP 1

#define HAVE_WCSNRTOMBS 1

#define HAVE_WCTYPE 1

#define HAVE_WCSWIDTH 1

#define HAVE_WCWIDTH 1

#define HAVE_ARPA_INET_H 1

#define HAVE_DIRENT_H 1

#define HAVE_DLFCN_H 1

#define HAVE_GRP_H 1

#define HAVE_INTTYPES_H 1

#define HAVE_LANGINFO_H 1

#define HAVE_LIMITS_H 1

#define HAVE_LOCALE_H 1

#define HAVE_NETDB_H 1

#define HAVE_NETINET_IN_H 1

#define HAVE_PWD_H 1

#define HAVE_REGEX_H 1

#define HAVE_STDLIB_H 1

#define HAVE_STRING_H 1

#define HAVE_STRINGS_H 1

#define HAVE_STDBOOL_H 1

#define HAVE_STDDEF_H 1

#define HAVE_STDINT_H 1

#define HAVE_SYSLOG_H 1

#define HAVE_SYS_FILE_H 1

#define HAVE_SYS_IOCTL_H 1

#define HAVE_SYS_MMAN_H 1

#define HAVE_SYS_PARAM_H 1

#define HAVE_SYS_RANDOM_H 1

#define HAVE_SYS_RESOURCE_H 1

#define HAVE_SYS_SELECT_H 1

#define HAVE_SYS_SOCKET_H 1

#define HAVE_SYS_STAT_H 1

#define HAVE_SYS_TIME_H 1

#define HAVE_SYS_TIMES_H 1

#define HAVE_SYS_TYPES_H 1

#define HAVE_SYS_WAIT_H 1

#define HAVE_TERMCAP_H 1

#define HAVE_TERMIOS_H 1

#define HAVE_UNISTD_H 1

#define HAVE_WCHAR_H 1

#define HAVE_WCTYPE_H 1

#define TRANSLATABLE_STRINGS 1

#define FLEXIBLE_ARRAY_MEMBER

#define HAVE_VISIBILITY 1

#define HAVE_BUILTIN_EXPECT 1

#define _GL_ATTRIBUTE_MALLOC
#define _GL_ATTRIBUTE_DEALLOC_FREE
#define _GL_ATTRIBUTE_FALLTHROUGH
#define _GL_ATTRIBUTE_PURE
#define _GL_UNUSED

#define _GL_INLINE_HEADER_BEGIN
#define _GL_INLINE_HEADER_END
#define _GL_EXTERN_INLINE

#define HAVE_ERRNO_H 1

#define HAVE_FCNTL_H 1

#define HAVE_INTTYPES_H_WITH_UINTMAX 1

#define HAVE_MALLOC_H 1

#define HAVE_STDINT_H_WITH_UINTMAX 1

#define HAVE_STDIO_EXT_H 1

#define HAVE_THREADS_H 1

#define HAVE_DECL_FEOF_UNLOCKED 1
#define HAVE_DECL_FGETS_UNLOCKED 1
#define HAVE_DECL__SNPRINTF 0
#define HAVE_DECL__SNWPRINTF 0

#define HAVE_DCGETTEXT 1

#define HAVE_GETUID 1
#define HAVE_GETEUID 1

#define HAVE_GETGID 1
#define HAVE_GETEGID 1

#define HAVE_GETLOCALENAME_L 1
#define HAVE_GOOD_USELOCALE 1
#define HAVE_ICONV 1

#define HAVE_LOCALECONV 1

#define HAVE_MEMPCPY 1

#define HAVE_MUNMAP 1

#define HAVE_NANOSLEEP 1

#define HAVE_NEWLOCALE 1

#define HAVE_NL_LANGINFO 1

#define HAVE_POSIX_PRINTF 1

#define HAVE_PTHREAD_API 1
#define HAVE_PTHREAD_MUTEX_RECURSIVE 1
#define HAVE_PTHREAD_RWLOCK 1

#define HAVE_STPCPY 1

#define HAVE_STRCSPN 1

#define HAVE_STRDUP 1

#define HAVE_TSEARCH 1

#define HAVE_USELOCALE 1
#define HAVE_WORKING_USELOCALE 1

#define HAVE_WCSLEN 1
#define HAVE_WCSNLEN 1

#define HAVE_WPRINTF 1

#define HAVE___FSETLOCKING 1

#include "config-bot.h"

#endif
