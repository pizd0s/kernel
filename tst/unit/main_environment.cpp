//@ args: one two
//@ env: MAIN_ENVIRONMENT=third
//@ stdout: "main environment: ok\n"

#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

// main's third argument, the environment, as Unix's have it: environ.
int main(int argc, char** argv, char** envp) {
    assert(argc == 3 && strcmp(argv[1], "one") == 0 && strcmp(argv[2], "two") == 0 && argv[3] == nullptr);
    assert(envp == environ && strcmp(getenv("MAIN_ENVIRONMENT"), "third") == 0);
    bool found = false;
    for (char** entry = envp; *entry; entry++) {
        found = found || strcmp(*entry, "MAIN_ENVIRONMENT=third") == 0;
    }
    assert(found);
    puts("main environment: ok");
}
