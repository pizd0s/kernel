// What a header of C's may say, for tst/test_sk.py: bin/shiton/c.py
// makes tst/sk/c/names.json of it.
#pragma once

#include <stddef.h>
#include <time.h>

typedef struct {
    int quot, rem;
} Pair;

typedef union {
    int i;
    float f;
} Both;

typedef struct {
    long state[4];
} Saved[1];

typedef const struct Rule {
    int of;
} Rule;

struct Opaque;

struct Node {
    struct {
        int a;
        union {
            int b;
            char c[4];
        };
    } in;
    union {
        long l;
        short h;
    };
    unsigned x : 3, y : 5;
    unsigned : 0;
    bool z : 1;
    struct Inner {
        struct timespec at;
    } inner;
    struct Node* next;
    const char* const* names;
    int (*call)(struct Node*, ...);
    struct {
        unsigned char r, g;
    } colors[2][3];
    char tail[];
};

enum Bits { BitLow = 1, BitHigh = 1u << 31 };
enum Signed { Below = -1, Zero };
typedef enum { First, Second } Order;

[[noreturn]] void die(int) __asm__("die_now");
void leave(int) __attribute__((__noreturn__));
int save(Saved) __attribute__((__returns_twice__));
void (*handler(int, void (*)(int)))(int);
int many(enum Bits, enum Signed, Order, Pair, const struct Node* restrict, volatile int*, unsigned char (*)[3], __builtin_va_list);
struct Opaque* opened(const char* path, size_t size, ...);
double _Complex turned(double _Complex);
int* place(void);
void* made(void);
int ruled(Rule* rule, Rule by);

static inline int same(int a) {
    return a;
}

extern const char* const words[4];

#define NUMBER 0x10
#define WIDE 0xffffffffffffffffull
#define LETTER 'x'
#define PI 3.14
#define BELOW (-2.5f)
#define WORDS "a\n" "b\x01\"\101"
#define NOTHING ((void*)0)
#define IGNORED ((void (*)(int)) - 2)
#define PLACE (*place())
#define MADE (made())
#define OTHER place
#define TWICE(x) ((x) * 2)
#define EMPTY
#define KEYWORD unsigned long
#define OPEN {
#define HERE __LINE__
#define LATER (time(0) + 1)
#define GONE 1
#undef GONE
