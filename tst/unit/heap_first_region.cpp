//@ host: false
//@ compile-flags: -O2 -fno-builtin
//@ stdout: "heap first region: ok\n"

// The heap's first 64 KiB are divided by best fit: a block takes the
// smallest free piece it fits, split from its bottom, and a freed block
// merges with the free pieces next to it, so a program's first blocks lie
// next to each other whatever their sizes. Once a block does not fit, the
// region keeps what it has, its freed blocks no longer used again, and
// the size classes take the rest past it: a class's block is on a page of
// its own class.

#include <assert.h>
#include <malloc.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static const size_t SIZES[] = {16, 32, 48, 96, 160, 320, 512, 640, 1024};
static const int CLASSES = sizeof SIZES / sizeof *SIZES;
// How many pages of 4 KiB the blocks lie on.
static int pages(char* const* blocks) {
    uintptr_t seen[CLASSES];
    int count = 0;
    for (int i = 0; i < CLASSES; ++i) {
        const uintptr_t page = reinterpret_cast<uintptr_t>(blocks[i]) >> 12;
        bool known = false;
        for (int k = 0; k < count; ++k) {
            known = known || seen[k] == page;
        }
        if (!known) {
            seen[count++] = page;
        }
    }
    return count;
}

static void fill(char* const* blocks) {
    for (int i = 0; i < CLASSES; ++i) {
        assert(blocks[i] && malloc_usable_size(blocks[i]) >= SIZES[i]);
        memset(blocks[i], 'a' + i, SIZES[i]);
    }
}

static void check(char* const* blocks) {
    for (int i = 0; i < CLASSES; ++i) {
        for (size_t k = 0; k < SIZES[i]; ++k) {
            assert(blocks[i][k] == 'a' + i);
        }
    }
}

int main() {
    char* first[CLASSES];
    for (int i = 0; i < CLASSES; ++i) {
        first[i] = static_cast<char*>(malloc(SIZES[i]));
    }
    fill(first);
    assert(pages(first) <= 2);

    char* a = static_cast<char*>(malloc(1000));
    char* b = static_cast<char*>(malloc(1000));
    char* c = static_cast<char*>(malloc(1000));
    char* d = static_cast<char*>(malloc(1000));
    assert(a && b && c && d);
    const uintptr_t at = reinterpret_cast<uintptr_t>(b);
    free(b);
    char* again = static_cast<char*>(malloc(1000));
    assert(reinterpret_cast<uintptr_t>(again) == at);
    free(again);
    free(c);
    char* merged = static_cast<char*>(malloc(2000));
    assert(reinterpret_cast<uintptr_t>(merged) == at);
    free(merged);
    free(a);
    free(d);

    // 128 KiB of blocks, more than the region has: one of them does not fit.
    static char* spent[256];
    for (int i = 0; i < 256; ++i) {
        spent[i] = static_cast<char*>(malloc(512));
        assert(spent[i]);
        memset(spent[i], i, 512);
    }

    char* classed[CLASSES];
    for (int i = 0; i < CLASSES; ++i) {
        classed[i] = static_cast<char*>(malloc(SIZES[i]));
    }
    fill(classed);
    assert(pages(classed) == CLASSES);

    const uintptr_t kept = reinterpret_cast<uintptr_t>(spent[0]);
    free(spent[0]);
    spent[0] = nullptr;
    char* later = static_cast<char*>(malloc(512));
    assert(reinterpret_cast<uintptr_t>(later) != kept);
    free(later);

    check(first);
    for (int i = 1; i < 256; ++i) {
        assert(spent[i][0] == char(i) && spent[i][511] == char(i));
        free(spent[i]);
    }
    for (int i = 0; i < CLASSES; ++i) {
        first[i] = static_cast<char*>(realloc(first[i], SIZES[i] * 3));
        assert(first[i] && first[i][0] == 'a' + i && first[i][SIZES[i] - 1] == 'a' + i);
        free(first[i]);
    }
    check(classed);
    for (int i = 0; i < CLASSES; ++i) {
        free(classed[i]);
    }
    puts("heap first region: ok");
}
