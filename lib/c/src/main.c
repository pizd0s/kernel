/*
 * A program whose main is not main(int, char**), which clang names
 * __main_argc_argv and the crt calls: the archive brings this object in
 * only when the program has not defined that. Its main takes no
 * arguments, which clang names __main_void too, or it takes the
 * environment as well, Unix's third argument, which clang leaves main:
 * src/environment.c's __main_void calls that with the arguments kept here.
 */
int __main_void(void);

int __main_argc;
char** __main_argv;

int __main_argc_argv(int argc, char** argv) {
    __main_argc = argc;
    __main_argv = argv;

    return __main_void();
}
