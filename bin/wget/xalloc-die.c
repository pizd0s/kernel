/*
 * gnulib's xalloc_die, which xmalloc calls when the memory is gone, in
 * place of gnulib's own (bin/wget/make.py), whose error() lib/c has none
 * of: wget's name and the words on the standard error, and exit_failure's
 * status.
 */
#include <config.h>

#include <stdio.h>
#include <stdlib.h>

#include "exitfail.h"
#include "xalloc.h"

void xalloc_die(void) {
    fputs("wget: memory exhausted\n", stderr);
    exit(exit_failure);
}
