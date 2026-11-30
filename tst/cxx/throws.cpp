/*
 * Exceptions over lib/cxx's library of them, one line of deterministic
 * results per case, for test_cxx.py to compare: what is thrown reaches
 * the handler of its type through the functions between, whose objects
 * are destroyed on the way, and no other; it is thrown again, replaced,
 * kept and thrown later; the library's own are caught as any; a
 * constructor that throws leaves nothing made; a function that sets a
 * jump is gone through as any other, and so is one of the C library that
 * calls the program's, qsort and bsearch their comparator; a function
 * that says it throws nothing and does ends the program by its terminate
 * handler.
 * With an argument, uncaught, the program throws what nothing catches.
 */

#include <cstdio>
#include <memory>
#include <string>
#include <vector>
#include <csetjmp>
#include <cstdlib>
#include <cstring>
#include <exception>
#include <stdexcept>
#include <functional>

namespace {
    struct Guard {
        explicit Guard(int id);
        ~Guard();

        int id_;
    };

    struct Error: public std::runtime_error {
        Error(int code, const std::string& what);

        int code_;
    };

    struct Member {
        explicit Member(int id);

        Guard guard_;
    };

    struct Half {
        Half();

        Member first_;
        Member second_;
    };
}

static int alive = 0;
static int destroyed = 0;

inline Guard::Guard(int id)
    : id_(id)
{
    ++alive;
}

inline Guard::~Guard() {
    --alive;
    ++destroyed;
}

inline Error::Error(int code, const std::string& what)
    : std::runtime_error(what)
    , code_(code)
{
}

inline Member::Member(int id)
    : guard_(id)
{
}

// The second member's argument throws: the first is made by then.
inline Half::Half()
    : first_(1)
    , second_((throw std::logic_error("half"), 2))
{
}

// thrower throws an int of a number that 3 divides, an Error of one a
// remainder of 1 is left of, and returns twice any other.
[[gnu::noinline]] static int thrower(int n) {
    Guard guard(n);

    if (n % 3 == 0) {
        throw n;
    }

    if (n % 3 == 1) {
        throw Error(n, "error " + std::to_string(n));
    }

    return n * 2;
}

// through calls thrower below depth functions, each with an object and a
// string of its own.
[[gnu::noinline]] static int through(int n, int depth) {
    Guard guard(100 + depth);
    std::string level = "level " + std::to_string(depth);

    if (depth == 0) {
        return thrower(n);
    }

    return through(n, depth - 1) + int(level.size());
}

static void values() {
    try {
        through(3, 5);
        std::printf("int: no exception\n");
    } catch (int value) {
        std::printf("int %d alive %d destroyed %d\n", value, alive, destroyed);
    }

    try {
        std::printf("none %d alive %d\n", through(5, 2), alive);
    } catch (...) {
        std::printf("none: an exception\n");
    }
}

static void classes() {
    try {
        through(4, 3);
    } catch (const std::exception& e) {
        std::printf("class %s alive %d destroyed %d\n", e.what(), alive, destroyed);
    }

    try {
        through(7, 0);
    } catch (const std::logic_error& e) {
        std::printf("own: a logic error\n");
    } catch (const Error& e) {
        std::printf("own %d %s\n", e.code_, e.what());
    } catch (const std::exception& e) {
        std::printf("own: the base\n");
    }
}

static void again() {
    try {
        try {
            through(6, 1);
        } catch (int value) {
            std::printf("again inner %d\n", value);

            throw;
        }
    } catch (int value) {
        std::printf("again outer %d alive %d\n", value, alive);
    }

    try {
        try {
            through(1, 1);
        } catch (...) {
            throw std::out_of_range("replaced");
        }
    } catch (const std::logic_error& e) {
        std::printf("any %s alive %d\n", e.what(), alive);
    }
}

static void kept() {
    std::exception_ptr saved;

    try {
        through(10, 2);
    } catch (...) {
        saved = std::current_exception();
    }

    try {
        std::rethrow_exception(saved);
    } catch (const Error& e) {
        std::printf("kept %d %s\n", e.code_, e.what());
    }

    try {
        try {
            throw std::runtime_error("inner");
        } catch (...) {
            std::throw_with_nested(std::logic_error("outer"));
        }
    } catch (const std::exception& e) {
        try {
            std::rethrow_if_nested(e);
        } catch (const std::exception& nested) {
            std::printf("nested %s in %s\n", nested.what(), e.what());
        }
    }
}

static void library() {
    try {
        std::vector<int> v{1, 2, 3};

        std::printf("at %d\n", v.at(7));
    } catch (const std::out_of_range& e) {
        std::printf("library out_of_range\n");
    }

    try {
        std::printf("stoi %d\n", std::stoi("zzz"));
    } catch (const std::invalid_argument& e) {
        std::printf("library invalid_argument\n");
    }

    try {
        std::unique_ptr<char[]> p(new char[size_t(-16)]);

        std::printf("bad_alloc: none %p\n", static_cast<void*>(p.get()));
    } catch (const std::bad_alloc& e) {
        std::printf("library bad_alloc\n");
    }
}

static void calls() {
    int before = destroyed;

    try {
        Half half;
    } catch (const std::logic_error& e) {
        std::printf("constructor %s destroyed %d alive %d\n", e.what(), destroyed - before, alive);
    }

    std::function<int(int)> f = [](int n) {
        return through(n, 1);
    };

    try {
        f(9);
    } catch (int value) {
        std::printf("function %d alive %d\n", value, alive);
    }

    // a loop that catches and goes on
    int sum = 0;

    for (int i = 0; i < 9; ++i) {
        try {
            sum += through(i, 1);
        } catch (int value) {
            sum += 1000;
        } catch (const Error& e) {
            sum += 100000 * e.code_;
        }
    }

    std::printf("loop %d alive %d uncaught %d\n", sum, alive, std::uncaught_exceptions());
}

static jmp_buf jump;

// jumps sets a jump no one takes: what its frame keeps of its caller's
// registers lies after the jump's word, and an exception that goes
// through gives it back all the same.
[[gnu::noinline]] static int jumps(int n, int a, int b, int c) {
    Guard guard(200);

    if (setjmp(jump) != 0) {
        return -1;
    }

    return through(n, 1) + a * b + c;
}

static void jumped() {
    int a = alive + 3;
    int b = destroyed;
    int c = 11;

    try {
        std::printf("jump: returned %d\n", jumps(6, a, b, c));
    } catch (int value) {
        std::printf("jump %d %d %d alive %d\n", value, a + c, destroyed - b, alive);
    }
}

// compare orders two numbers, and throws at 13.
static int compare(const void* a, const void* b) {
    Guard guard(300);
    int x = *static_cast<const int*>(a);
    int y = *static_cast<const int*>(b);

    if (x == 13 || y == 13) {
        throw Error(13, "compared " + std::to_string(x + y - 13));
    }

    return (x > y) - (x < y);
}

// The C library's functions that call the program's: what the program's
// throws leaves them, and reaches the handler around their call.
static void callbacks() {
    int numbers[] = {13, 5};
    int sorted[] = {1, 2, 4, 5, 8, 21};
    int plain[] = {3, 1, 2};
    int key = 13;

    try {
        Guard guard(301);

        std::qsort(numbers, 2, sizeof numbers[0], compare);
        std::printf("qsort: no exception\n");
    } catch (const Error& e) {
        std::printf("qsort %s alive %d\n", e.what(), alive);
    }

    try {
        Guard guard(302);

        std::printf("bsearch: found %p\n", std::bsearch(&key, sorted, 6, sizeof sorted[0], compare));
    } catch (const Error& e) {
        std::printf("bsearch %d alive %d\n", e.code_, alive);
    }

    std::qsort(plain, 3, sizeof plain[0], compare);
    key = 8;
    std::printf("sorted %d %d %d found %d\n", plain[0], plain[1], plain[2],
                *static_cast<int*>(std::bsearch(&key, sorted, 6, sizeof sorted[0], compare)));
}

static void lie() noexcept {
    throw 1;
}

int main(int argc, char** argv) {
    if (argc > 1 && std::strcmp(argv[1], "uncaught") == 0) {
        std::printf("uncaught\n");
        std::fflush(stdout);
        through(4, 2);
        std::printf("uncaught: returned\n");

        return 0;
    }

    values();
    classes();
    again();
    kept();
    library();
    calls();
    jumped();
    callbacks();
    std::set_terminate([] {
        std::printf("terminate alive %d\n", alive);
        std::fflush(stdout);
        std::abort();
    });
    lie();
    std::printf("terminate: returned\n");

    return 0;
}
