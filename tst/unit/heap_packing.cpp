//@ host: false
//@ compile-flags: -O2 -fno-builtin
//@ stdout: "heap packing: ok\n"

// A program's first small blocks lie next to each other on pages they
// share, whatever their sizes, and the last block of the page gives its
// bytes back when freed; once 64 KiB of them is handed out they stay
// where they are, freed as any block is, and the size classes take the
// rest: a class's block is on a page of its own class.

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
    char* packed[CLASSES];
    for (int i = 0; i < CLASSES; ++i) {
        packed[i] = static_cast<char*>(malloc(SIZES[i]));
    }
    fill(packed);
    assert(pages(packed) <= 2);

    char* last = static_cast<char*>(malloc(200));
    assert(last);
    const uintptr_t lastAt = reinterpret_cast<uintptr_t>(last);
    free(last);
    char* again = static_cast<char*>(malloc(200));
    assert(reinterpret_cast<uintptr_t>(again) == lastAt);
    free(again);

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

    check(packed);
    for (int i = 0; i < 256; ++i) {
        assert(spent[i][0] == char(i) && spent[i][511] == char(i));
        free(spent[i]);
    }
    for (int i = 0; i < CLASSES; ++i) {
        packed[i] = static_cast<char*>(realloc(packed[i], SIZES[i] * 3));
        assert(packed[i] && packed[i][0] == 'a' + i && packed[i][SIZES[i] - 1] == 'a' + i);
        free(packed[i]);
    }
    check(classed);
    for (int i = 0; i < CLASSES; ++i) {
        free(classed[i]);
    }
    puts("heap packing: ok");
}
