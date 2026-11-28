//@ compile-flags: -D_GNU_SOURCE
//@ stdout: "option scans: ok\n"

// getopt's scans of a program's arguments: while optind is where getopt
// left it, a scan goes on, in the middle of a word of options too;
// optreset, BSD's and musl's, starts one anew, as dash's fc has it, and
// getopt clears it; and an optind of 0 does, as GNU's has it.

#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

int main() {
    char name[] = "scan", group[] = "-ab", option[] = "-c", value[] = "v", rest[] = "rest";
    char* argv[] = {name, group, option, value, rest, nullptr};
    assert(getopt(5, argv, "abc:") == 'a' && optind == 1);
    assert(getopt(5, argv, "abc:") == 'b' && optind == 2);
    assert(getopt(5, argv, "abc:") == 'c' && strcmp(optarg, "v") == 0 && optind == 4);
    assert(getopt(5, argv, "abc:") == -1 && optind == 4);
    optreset = 1;
    optind = 1;
    assert(getopt(5, argv, "abc:") == 'a' && optreset == 0 && optind == 1);
    optind = 1;
    assert(getopt(5, argv, "abc:") == 'b' && optind == 2);
    optreset = 1;
    optind = 1;
    assert(getopt(5, argv, "abc:") == 'a' && optreset == 0);
    optind = 0;
    assert(getopt(5, argv, "abc:") == 'a' && optind == 1);
    puts("option scans: ok");
}
