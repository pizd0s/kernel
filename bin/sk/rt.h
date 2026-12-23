#pragma once

// What a program of .sk stands on, as C++: the numbers that end it when they
// do not fit, slices, what new makes and a Ref of it, and errors: what a
// program calls extern is here.

#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

// Placement new expressions are lowered directly by Clang; no runtime call uses
// this overload.
void* operator new(size_t, void*) noexcept;

namespace sk {
    using i8 = int8_t;
    using i16 = int16_t;
    using i32 = int32_t;
    using i64 = int64_t;
    using u8 = uint8_t;
    using u16 = uint16_t;
    using u32 = uint32_t;
    using u64 = uint64_t;
    using cstr = const char*;

    // ---- the end of a program

    // Of what the language does not let be: a word of it, and an abort, of
    // which the kernel says where it was.
    [[noreturn, gnu::cold, gnu::noinline]] inline void stop(cstr text) {
        dprintf(STDERR_FILENO, "sk: %s\n", text);
        abort();
    }

    [[noreturn, gnu::cold, gnu::noinline]] inline void overflowed() {
        stop("a number does not fit");
    }

    [[noreturn, gnu::cold, gnu::noinline]] inline void outside(u32 at, u32 count) {
        dprintf(STDERR_FILENO, "sk: %u of %u\n", at, count);
        abort();
    }

    // ---- numbers

    template <typename T>
    constexpr T add(T a, T b) {
        T r{};
        if (__builtin_add_overflow(a, b, &r)) [[unlikely]] {
            overflowed();
        }
        return r;
    }

    template <typename T>
    constexpr T sub(T a, T b) {
        T r{};
        if (__builtin_sub_overflow(a, b, &r)) [[unlikely]] {
            overflowed();
        }
        return r;
    }

    template <typename T>
    constexpr T mul(T a, T b) {
        T r{};
        if (__builtin_mul_overflow(a, b, &r)) [[unlikely]] {
            overflowed();
        }
        return r;
    }

    // The least there is by -1 is one more than the most.
    template <typename T>
    constexpr bool divides(T a, T b) {
        return b != 0 && (T(-1) > T(0) || b != T(-1) || sub(T(0), a) == T(-a));
    }

    template <typename T>
    constexpr T div(T a, T b) {
        if (!divides(a, b)) [[unlikely]] {
            stop("a division by 0");
        }
        return a / b;
    }

    template <typename T>
    constexpr T mod(T a, T b) {
        if (!divides(a, b)) [[unlikely]] {
            stop("a division by 0");
        }
        return a % b;
    }

    template <typename T, typename N>
    constexpr T shl(T a, N by) {
        if (u64(by) >= sizeof(T) * 8) [[unlikely]] {
            stop("a shift by more than there is");
        }
        return T(a << by);
    }

    template <typename T, typename N>
    constexpr T shr(T a, N by) {
        if (u64(by) >= sizeof(T) * 8) [[unlikely]] {
            stop("a shift by more than there is");
        }
        return T(a >> by);
    }

    template <typename T>
    constexpr void addTo(T& to, T by) {
        to = add<T>(to, by);
    }

    template <typename T>
    constexpr void subTo(T& to, T by) {
        to = sub<T>(to, by);
    }

    template <typename T>
    constexpr void mulTo(T& to, T by) {
        to = mul<T>(to, by);
    }

    template <typename T>
    constexpr void divTo(T& to, T by) {
        to = div<T>(to, by);
    }

    template <typename T>
    constexpr void modTo(T& to, T by) {
        to = mod<T>(to, by);
    }

    template <typename T, typename N>
    constexpr void shlTo(T& to, N by) {
        to = shl<T>(to, by);
    }

    template <typename T, typename N>
    constexpr void shrTo(T& to, N by) {
        to = shr<T>(to, by);
    }

    template <typename T>
    constexpr T wrapAdd(T a, T b) {
        T r{};
        (void)__builtin_add_overflow(a, b, &r);
        return r;
    }

    template <typename T>
    constexpr T wrapSub(T a, T b) {
        T r{};
        (void)__builtin_sub_overflow(a, b, &r);
        return r;
    }

    template <typename T>
    constexpr T wrapMul(T a, T b) {
        T r{};
        (void)__builtin_mul_overflow(a, b, &r);
        return r;
    }

    // The number a number is, of another type.
    template <typename T, typename S>
    constexpr T to(S x) {
        T r{};
        if (__builtin_add_overflow(x, S(0), &r)) [[unlikely]] {
            overflowed();
        }
        return r;
    }

    // ---- some bits of a struct of C's: Width of them from From, of the number
    // of a T's size that is At bytes in

    template <u32 Size>
    struct Bits;

    template <>
    struct Bits<1> {
        using T = u8;
    };

    template <>
    struct Bits<2> {
        using T = u16;
    };

    template <>
    struct Bits<4> {
        using T = u32;
    };

    template <>
    struct Bits<8> {
        using T = u64;
    };

    template <typename T, u32 At, u32 From, u32 Width>
    T bits(const void* of) {
        const u64 all = *reinterpret_cast<const typename Bits<sizeof(T)>::T*>(static_cast<const u8*>(of) + At);
        const u64 high = all << (64 - From - Width);
        return T(-1) < T(0) ? T(i64(high) >> (64 - Width)) : T(high >> (64 - Width));
    }

    template <typename T, u32 At, u32 From, u32 Width>
    void setBits(void* of, T x) {
        auto* to = reinterpret_cast<typename Bits<sizeof(T)>::T*>(static_cast<u8*>(of) + At);
        const u64 mask = (~u64(0) >> (64 - Width)) << From;
        *to = (*to & ~mask) | ((u64(x) << From) & mask);
        if (bits<T, At, From, Width>(of) != x) [[unlikely]] {
            overflowed();
        }
    }

    // ---- a value, or the errno there is none for

    struct Ok {};

    struct Fail {
        i32 error;
    };

    template <typename T>
    struct Error {
        i32 failed = 0;
        T ok{};

        Error(T value)
            : ok(value)
        {
        }

        Error(Fail f)
            : failed(f.error)
        {
        }
    };

    template <>
    struct Error<void> {
        i32 failed = 0;

        Error(Ok) {
        }

        Error(Fail f)
            : failed(f.error)
        {
        }
    };

    // ---- a function as a value

    template <typename R, typename... A>
    using Bare = R (*)(A...);

    // One of C's, of these and any other arguments.
    template <typename R, typename... A>
    using Variadic = R (*)(A..., ...);

    // One that may be made in a call: its code, and what that goes through.
    template <typename R, typename... A>
    struct Fn {
        R (*code)(void* with, A...) = nullptr;
        void* with = nullptr;

        constexpr Fn() = default;

        constexpr Fn(decltype(nullptr)) {
        }

        constexpr Fn(R (*c)(void*, A...), void* w)
            : code(c)
            , with(w)
        {
        }

        // Of what is made in a call, and is there as long as that is.
        template <typename F>
        static Fn of(F& f) {
            return {[](void* w, A... a) -> R { return (*static_cast<F*>(w))(a...); }, &f};
        }

        R operator()(A... a) const {
            return code(with, a...);
        }

        explicit constexpr operator bool() const {
            return code != nullptr;
        }

        friend constexpr bool operator==(Fn f, decltype(nullptr)) {
            return !f;
        }
    };

    template <auto F, typename R, typename... A>
    R called(void*, A... a) {
        return F(a...);
    }

    // Of a function of the program's.
    template <auto F, typename R, typename... A>
    constexpr Fn<R, A...> named(R (*)(A...)) {
        return {&called<F, R, A...>, nullptr};
    }

    // ---- what may be there. Of a pointer and of a function it is that, or
    // null; of another it is this.

    template <typename T>
    struct Maybe {
        bool there = false;
        T value{};

        constexpr Maybe() = default;

        constexpr Maybe(decltype(nullptr)) {
        }

        constexpr Maybe(T v)
            : there(true)
            , value(v)
        {
        }

        explicit constexpr operator bool() const {
            return there;
        }

        friend constexpr bool operator==(const Maybe& m, decltype(nullptr)) {
            return !m.there;
        }
    };

    // What a function returns from within a for: there once it is put there.
    template <typename T>
    union Kept {
        T value;
        char none;

        Kept()
            : none(0)
        {
        }

        void put(T what) {
            new (&value) T(what);
        }
    };

    // ---- owners. A struct of a program's has an end_ the compiler writes.

    template <typename T, u32 N>
    struct Array {
        T v[N];
    };

    template <typename T, u32 N>
    void end_(Array<T, N>* a) {
        for (T& item : a->v) {
            end_(&item);
        }
    }

    template <typename T>
    void end_(Maybe<T>* m) {
        if (m->there) {
            end_(&m->value);
        }
    }

    inline void end_(void*) {
    }

    // A value nobody named.
    template <typename T>
    void end(T value) {
        end_(&value);
    }

    // A value given to where another was.
    template <typename T>
    void give(T value, T* to) {
        end_(to);
        *to = value;
    }

    template <typename T>
    struct Ending {
        T& value;

        ~Ending() {
            end_(&value);
        }
    };

    template <typename T>
    Ending(T&) -> Ending<T>;

    template <typename T>
    void swap(T* a, T* b) {
        T was = *a;
        *a = *b;
        *b = was;
    }

    template <typename T>
    T take(T* from) {
        T was = *from;
        *from = T{};
        return was;
    }

    // ---- memory let go of, which is memory again after a drain: when what a
    // program waited for is handled, and no pointer of the handling is left

    struct Later {
        void* what;
        void (*give)(void*);
    };

    inline Later* later;
    inline u32 laterCount, laterRoom;

    inline void* allocated(void* p) {
        if (!p) {
            stop("out of memory");
        }
        return p;
    }

    [[gnu::noinline]] inline void moreLater() {
        laterRoom = laterRoom ? mul<u32>(laterRoom, 2) : 64;
        later = static_cast<Later*>(allocated(realloc(later, mul<u32>(laterRoom, sizeof(Later)))));
    }

    inline void afterwards(void* what, void (*give)(void*)) {
        if (laterCount == laterRoom) {
            moreLater();
        }
        later[laterCount++] = {what, give};
    }

    inline void letGo(u32 memory) {
        if (memory) {
            afterwards(reinterpret_cast<void*>(memory), free);
        }
    }

    inline void drain() {
        for (u32 i = 0; i < laterCount; ++i) {
            later[i].give(later[i].what);
        }
        laterCount = 0;
    }

    // ---- where things are, and how many

    template <typename T>
    struct Slice {
        T* items;
        u32 count;

        operator Slice<const T>() const {
            return {items, count};
        }
    };

    inline u32 within(u32 at, u32 count) {
        if (at >= count) [[unlikely]] {
            outside(at, count);
        }
        return at;
    }

    inline void inside(u32 off, u32 count, u32 of) {
        if (off > of || count > of - off) [[unlikely]] {
            outside(off + count, of);
        }
    }

    template <typename T>
    T& item(Slice<T> s, u32 at) {
        return s.items[within(at, s.count)];
    }

#ifdef SK_GC
    // ---- what new makes with a GC. There is none here yet: nothing it makes is
    // ever let go of, which a program does not see but by how much it takes.

    template <typename T>
    T* kept(u32 count) {
        return static_cast<T*>(allocated(calloc(count, sizeof(T))));
    }

    template <typename T>
    T* new_() {
        return new (kept<T>(1)) T{};
    }

    template <typename T>
    struct Making {
        T* p;

        T* done() {
            return p;
        }
    };

    template <typename T>
    Making(T*) -> Making<T>;

    // Of an Array: so many items one after another.
    template <typename T>
    struct Items {
        T* at;
        u32 count;
    };

    template <typename T>
    void resize(Items<T>* of, u32 count) {
        T* more = count ? kept<T>(count) : nullptr;
        for (u32 i = 0; i < count && i < of->count; ++i) {
            more[i] = of->at[i];
        }
        *of = {more, count};
    }

    template <typename T>
    Slice<const T> all(const Items<T>* of) {
        return {of->at, of->count};
    }

    template <typename T>
    Slice<T> all(Items<T>* of) {
        return {of->at, of->count};
    }

    template <typename T>
    Slice<T> part(Slice<T> s, u32 off, u32 count) {
        inside(off, count, s.count);
        return {s.items + off, count};
    }

    // Any of the items may be of both.
    template <typename T>
    void copy(Slice<T> to, Slice<const T> from) {
        inside(0, from.count, to.count);
        memmove(static_cast<void*>(to.items), from.items, from.count * sizeof(T));
    }

    inline Slice<const u8> bytesOf(cstr text) {
        return {reinterpret_cast<const u8*>(text), strlen(text)};
    }

    // A pointer to what new made, of any type, and which that is.
    struct Any {
        void* p;
        const void* type;
    };

    template <typename T>
    inline char typeOf;

    template <typename T>
    Any any(T* p) {
        return {p, &typeOf<T>};
    }

    template <typename T>
    T* as(Any a) {
        return a.type == &typeOf<T> ? static_cast<T*>(a.p) : nullptr;
    }
#else
    // ---- what new makes, and a ref of it. The place of a T is one of a T for
    // good; its time is odd while there is one in it, and is another for the
    // next.

    template <typename T>
    struct Place {
        u32 time;
        Place* next;
        alignas(T) unsigned char bytes[sizeof(T)];

        static Place* of(const T* p) {
            return reinterpret_cast<Place*>(reinterpret_cast<unsigned char*>(const_cast<T*>(p)) - __builtin_offsetof(Place, bytes));
        }
    };

    template <typename T>
    struct Ref {
        T* p;
        u32 time;
    };

    template <typename T>
    inline Place<T>* places;

    template <typename T>
    [[gnu::noinline]] void morePlaces() {
        constexpr u32 many = 4096 / sizeof(Place<T>) ? 4096 / sizeof(Place<T>) : 1;
        auto* p = static_cast<Place<T>*>(allocated(calloc(many, sizeof(Place<T>))));
        for (u32 i = many; i-- > 0;) {
            p[i].next = places<T>;
            places<T> = p + i;
        }
    }

    template <typename T>
    T* new_() {
        if (!places<T>) {
            morePlaces<T>();
        }
        Place<T>* place = places<T>;
        places<T> = place->next;
        ++place->time;
        return new (place->bytes) T{};
    }

    template <typename T>
    void delete_(T* p) {
        Place<T>* place = Place<T>::of(p);
        if (!(place->time & 1)) {
            stop("deleted twice");
        }
        ++place->time;
        end_(p);
        // A place whose times are out is nobody's.
        if (place->time == 0) {
            return;
        }
        afterwards(place, [](void* what) {
            auto* place = static_cast<Place<T>*>(what);
            place->next = places<T>;
            places<T> = place;
        });
    }

    // What new makes and a construct has not done with: it is no more when that
    // throws.
    template <typename T>
    struct Making {
        T* p;

        T* done() {
            T* was = p;
            p = nullptr;
            return was;
        }

        ~Making() {
            if (p) {
                delete_(p);
            }
        }
    };

    template <typename T>
    Making(T*) -> Making<T>;

    // A ref of what is deleted is of nothing.
    template <typename T>
    Ref<T> ref(T* p) {
        const u32 time = Place<T>::of(p)->time;
        return {p, time & 1 ? time : 0};
    }

    template <typename T>
    T* get(Ref<T> r) {
        return r.p && Place<T>::of(r.p)->time == r.time ? r.p : nullptr;
    }

    template <typename T>
    bool empty(Ref<T> r) {
        return !r.p;
    }
#endif
}
