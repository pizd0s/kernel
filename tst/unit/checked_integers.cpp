//@ host: false
//@ stdout: "checked integers: ok\n"

#include <assert.h>
#include <limits.h>
#include <stdckdint.h>
#include <stdio.h>

static volatile int big = INT_MAX, small = INT_MIN, two = 2, three = 3, side = 65536;

// stdckdint.h's: each operation's result wrapped to its target, true when
// that is not the exact one. The host's headers have no stdckdint.h, so
// the case has no native reference.
int main() {
    int r;
    assert(!ckd_add(&r, two, three) && r == 5);
    assert(ckd_add(&r, big, 1) && r == INT_MIN);
    assert(ckd_sub(&r, small, 1) && r == INT_MAX);
    assert(ckd_mul(&r, side, side) && r == 0);
    unsigned u;
    assert(ckd_sub(&u, 0, two) && u == UINT_MAX - 1);
    assert(!ckd_add(&u, big, big) && u == 2u * INT_MAX);
    long long wide;
    assert(!ckd_mul(&wide, big, big) && wide == (long long)INT_MAX * INT_MAX);
    short narrow;
    assert(ckd_add(&narrow, side, 0) && narrow == 0);
    puts("checked integers: ok");
}
