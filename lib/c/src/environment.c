#include <unistd.h>

/*
 * A program whose main takes the environment, its third argument, as
 * Unix's have it: clang names it main and no __main_void, so the archive
 * brings this object in, and main gets the arguments src/main.c keeps and
 * environ.
 */
extern int __main_argc;
extern char** __main_argv;

int main(int, char**, char**);

int __main_void(void) {
    return main(__main_argc, __main_argv, environ);
}
