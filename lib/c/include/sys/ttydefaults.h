#pragma once

/*
 * The settings a terminal of the system starts with, those of Linux's
 * slave, which the pseudoterminals take (bin/tools/pty.cpp), and the
 * characters of its controls by their old names; CTRL(c) is the control
 * character of a letter.
 */

#include <termios.h>
#include <unistd.h>

#define TTYDEF_IFLAG (ICRNL | IXON)
#define TTYDEF_OFLAG (OPOST | ONLCR)
#define TTYDEF_LFLAG (ISIG | ICANON | ECHO | ECHOE | ECHOK | ECHOCTL | ECHOKE | IEXTEN)
#define TTYDEF_CFLAG (CS8 | CREAD)
#define TTYDEF_SPEED B38400

#define CTRL(c) ((c) & 037)

#define CEOF CTRL('d')
#define CEOL _POSIX_VDISABLE
#define CERASE 0177
#define CINTR CTRL('c')
#define CSTATUS _POSIX_VDISABLE
#define CKILL CTRL('u')
#define CMIN 1
#define CQUIT 034
#define CSUSP CTRL('z')
#define CTIME 0
#define CDSUSP CTRL('y')
#define CSTART CTRL('q')
#define CSTOP CTRL('s')
#define CLNEXT CTRL('v')
#define CDISCARD CTRL('o')
#define CWERASE CTRL('w')
#define CREPRINT CTRL('r')
#define CEOT CEOF
#define CBRK CEOL
#define CRPRNT CREPRINT
#define CFLUSH CDISCARD
