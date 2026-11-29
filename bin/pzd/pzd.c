/*
 * pzd: a module packed into an executable of the kernel, as dev/exe.py
 * packs one: "PZD1" and the executable's length, header included, a 32-bit
 * little-endian number; the module as one zstd frame (RFC 8878) of raw
 * blocks, which needs no compressor; then the tail, when given, the
 * program's own, which the kernel never reads. With -d it is the other
 * way: the module of an executable, and its tail when a file for it is
 * named, of a frame whose blocks are raw or one byte repeated, as pzd
 * writes them; a compressed block is dev/exe.py's, which pzd does not
 * unpack.
 *
 *     pzd <module.wasm> <executable> [<tail>]
 *     pzd -d <executable> <module.wasm> [<tail>]
 */
#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>

/* A raw block holds at most 128 KiB, the format's Block_Maximum_Size. */
#define BLOCK_MAX (128 * 1024)

static unsigned char* readAll(const char* path, size_t* size) {
    FILE* f = fopen(path, "rb");
    struct stat st;

    if (f == NULL || fstat(fileno(f), &st) != 0) {
        fprintf(stderr, "pzd: %s: %s\n", path, strerror(errno));
        exit(1);
    }

    unsigned char* data = malloc(st.st_size ? (size_t)st.st_size : 1);

    if (data == NULL || fread(data, 1, (size_t)st.st_size, f) != (size_t)st.st_size) {
        fprintf(stderr, "pzd: %s: cannot read it\n", path);
        exit(1);
    }

    fclose(f);
    *size = (size_t)st.st_size;

    return data;
}

static void put(FILE* out, const void* data, size_t size, const char* path) {
    if (fwrite(data, 1, size, out) != size) {
        fprintf(stderr, "pzd: %s: %s\n", path, strerror(errno));
        exit(1);
    }
}

static void put32(unsigned char* at, uint32_t value) {
    at[0] = (unsigned char)value;
    at[1] = (unsigned char)(value >> 8);
    at[2] = (unsigned char)(value >> 16);
    at[3] = (unsigned char)(value >> 24);
}

static uint32_t get32(const unsigned char* at) {
    return (uint32_t)at[0] | (uint32_t)at[1] << 8 | (uint32_t)at[2] << 16 | (uint32_t)at[3] << 24;
}

static void save(const char* path, const unsigned char* data, size_t size) {
    FILE* out = fopen(path, "wb");

    if (out == NULL) {
        fprintf(stderr, "pzd: %s: %s\n", path, strerror(errno));
        exit(1);
    }

    put(out, data, size, path);

    if (fclose(out) != 0) {
        fprintf(stderr, "pzd: %s: %s\n", path, strerror(errno));
        exit(1);
    }
}

/*
 * The module of an executable, and its tail. The frame's header is its
 * magic, a descriptor and what the descriptor says follows: a window's
 * byte unless the frame is a single segment, a dictionary's id of 0, 1, 2
 * or 4 bytes, and the content's size of 0, 1, 2, 4 or 8 bytes.
 */
static int unpack(const char* from, const char* to, const char* tailTo) {
    static const unsigned char magic[4] = {0x28, 0xb5, 0x2f, 0xfd};
    static const size_t ids[4] = {0, 1, 2, 4}, sizes[4] = {0, 2, 4, 8};
    size_t size;
    unsigned char* exe = readAll(from, &size);

    if (size < 8 || memcmp(exe, "PZD1", 4) != 0 || get32(exe + 4) < 8 || get32(exe + 4) > size) {
        fprintf(stderr, "pzd: %s: not an executable of PZD1\n", from);
        return 1;
    }

    const size_t length = get32(exe + 4);
    size_t at = 8;

    if (length - at < 5 || memcmp(exe + at, magic, 4) != 0) {
        fprintf(stderr, "pzd: %s: no zstd frame\n", from);
        return 1;
    }

    const unsigned descriptor = exe[at + 4];
    const int single = (descriptor & 0x20) != 0;
    size_t content = sizes[descriptor >> 6];

    if (content == 0 && single) {
        content = 1;
    }

    at += 5 + (single ? 0 : 1) + ids[descriptor & 3] + content;

    unsigned char* module = malloc(length);
    size_t made = 0, room = length;

    if (module == NULL) {
        fprintf(stderr, "pzd: %s: no memory for its module\n", from);
        return 1;
    }

    for (int last = 0; !last;) {
        if (at + 3 > length) {
            fprintf(stderr, "pzd: %s: a frame cut short\n", from);
            return 1;
        }

        const uint32_t block = (uint32_t)exe[at] | (uint32_t)exe[at + 1] << 8 | (uint32_t)exe[at + 2] << 16;
        const unsigned type = block >> 1 & 3;
        const size_t n = block >> 3;

        last = (block & 1) != 0;
        at += 3;

        if (type > 1) {
            fprintf(stderr, "pzd: %s: a compressed block, none of pzd's\n", from);
            return 1;
        }

        if (at + (type == 0 ? n : 1) > length) {
            fprintf(stderr, "pzd: %s: a frame cut short\n", from);
            return 1;
        }

        if (made + n > room) {
            room = (made + n) * 2;
            module = realloc(module, room);

            if (module == NULL) {
                fprintf(stderr, "pzd: %s: no memory for its module\n", from);
                return 1;
            }
        }

        if (type == 0) {
            memcpy(module + made, exe + at, n);
            at += n;
        } else {
            memset(module + made, exe[at], n);
            at += 1;
        }

        made += n;
    }

    save(to, module, made);

    if (tailTo != NULL) {
        save(tailTo, exe + length, size - length);
    }

    return 0;
}

int main(int argc, char** argv) {
    if (argc >= 2 && strcmp(argv[1], "-d") == 0) {
        if (argc != 4 && argc != 5) {
            fprintf(stderr, "usage: pzd -d <executable> <module.wasm> [<tail>]\n");
            return 2;
        }

        return unpack(argv[2], argv[3], argc == 5 ? argv[4] : NULL);
    }

    if (argc != 3 && argc != 4) {
        fprintf(stderr, "usage: pzd <module.wasm> <executable> [<tail>]\n       pzd -d <executable> <module.wasm> [<tail>]\n");
        return 2;
    }

    size_t size, tailSize = 0;
    unsigned char* module = readAll(argv[1], &size);
    unsigned char* tail = argc == 4 ? readAll(argv[3], &tailSize) : NULL;

    if (size < 8 || memcmp(module, "\0asm\1\0\0\0", 8) != 0) {
        fprintf(stderr, "pzd: %s: not a WebAssembly module\n", argv[1]);
        return 1;
    }

    uint64_t blocks = (size + BLOCK_MAX - 1) / BLOCK_MAX;
    uint64_t length = 8 + 4 + 1 + 4 + 3 * blocks + size;

    if (length > UINT32_MAX) {
        fprintf(stderr, "pzd: %s: an executable past 4 GiB\n", argv[1]);
        return 1;
    }

    FILE* out = fopen(argv[2], "wb");

    if (out == NULL) {
        fprintf(stderr, "pzd: %s: %s\n", argv[2], strerror(errno));
        return 1;
    }

    /* The header; the frame's magic; its descriptor: a 4-byte content
     * size, a single segment, so the window is the content, and no
     * checksum; the content's size. */
    unsigned char head[17] = {'P', 'Z', 'D', '1', 0, 0, 0, 0, 0x28, 0xb5, 0x2f, 0xfd, 0xa0};
    put32(head + 4, (uint32_t)length);
    put32(head + 13, (uint32_t)size);
    put(out, head, sizeof head, argv[2]);

    /* Raw blocks: each a 3-byte header, the last block's bit, the type 0
     * and the size, then the bytes. */
    for (size_t at = 0; at < size;) {
        size_t n = size - at < BLOCK_MAX ? size - at : BLOCK_MAX;
        uint32_t block = (at + n == size ? 1u : 0u) | (uint32_t)n << 3;
        unsigned char header[3] = {(unsigned char)block, (unsigned char)(block >> 8), (unsigned char)(block >> 16)};
        put(out, header, sizeof header, argv[2]);
        put(out, module + at, n, argv[2]);
        at += n;
    }

    put(out, tail, tailSize, argv[2]);

    if (fclose(out) != 0 || chmod(argv[2], 0755) != 0) {
        fprintf(stderr, "pzd: %s: %s\n", argv[2], strerror(errno));
        return 1;
    }

    return 0;
}
