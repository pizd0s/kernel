// Deterministic C++23 translation unit for dev/stand.py clang++ benchmarks
// (-fsyntax-only and -O2 -c). Exercises standard library templates, variant
// visitation, parsing, graph algorithms, sorting, and formatting.
#include <algorithm>
#include <array>
#include <cstdint>
#include <format>
#include <functional>
#include <iostream>
#include <map>
#include <numeric>
#include <optional>
#include <ranges>
#include <set>
#include <sstream>
#include <string>
#include <string_view>
#include <tuple>
#include <unordered_map>
#include <variant>
#include <vector>

namespace bench {

template <typename T, std::size_t N>
struct Matrix {
    std::array<T, N * N> data{};

    constexpr T& at(std::size_t r, std::size_t c) { return data[r * N + c]; }
    constexpr const T& at(std::size_t r, std::size_t c) const { return data[r * N + c]; }

    static constexpr Matrix identity() {
        Matrix m{};
        for (std::size_t i = 0; i < N; ++i) {
            m.at(i, i) = T(1);
        }
        return m;
    }

    constexpr Matrix operator+(const Matrix& o) const {
        Matrix out{};
        for (std::size_t i = 0; i < N * N; ++i) {
            out.data[i] = data[i] + o.data[i];
        }
        return out;
    }

    constexpr Matrix operator*(const Matrix& o) const {
        Matrix out{};
        for (std::size_t i = 0; i < N; ++i) {
            for (std::size_t k = 0; k < N; ++k) {
                T aik = at(i, k);
                for (std::size_t j = 0; j < N; ++j) {
                    out.at(i, j) += aik * o.at(k, j);
                }
            }
        }
        return out;
    }

    constexpr T trace() const {
        T s{};
        for (std::size_t i = 0; i < N; ++i) {
            s += at(i, i);
        }
        return s;
    }
};

template <typename T, std::size_t N>
Matrix<T, N> mat_pow(Matrix<T, N> base, std::uint64_t exp) {
    auto acc = Matrix<T, N>::identity();
    while (exp > 0) {
        if (exp & 1) {
            acc = acc * base;
        }
        base = base * base;
        exp >>= 1;
    }
    return acc;
}

struct Token {
    enum class Kind { End, Number, Ident, Plus, Minus, Star, Slash, LParen, RParen, Comma };
    Kind kind = Kind::End;
    std::string text;
    std::int64_t value = 0;
};

struct Expr {
    struct Lit { std::int64_t v; };
    struct Var { std::string name; };
    struct Unary { char op; std::size_t arg; };
    struct Binary { char op; std::size_t lhs; std::size_t rhs; };
    struct Call { std::string fn; std::vector<std::size_t> args; };
    std::variant<Lit, Var, Unary, Binary, Call> node;
};

class Parser {
public:
    explicit Parser(std::string_view src) : src_(src) { tokenize(); }

    std::optional<std::size_t> parse() {
        auto r = parse_add();
        if (!r || cur().kind != Token::Kind::End) {
            return std::nullopt;
        }
        return r;
    }

    const std::vector<Expr>& arena() const { return arena_; }

private:
    std::string_view src_;
    std::vector<Token> tokens_;
    std::size_t pos_ = 0;
    std::vector<Expr> arena_;

    void tokenize() {
        std::size_t i = 0;
        while (i < src_.size()) {
            char c = src_[i];
            if (c == ' ' || c == '\t' || c == '\n' || c == '\r') {
                ++i;
                continue;
            }
            if (c >= '0' && c <= '9') {
                std::int64_t v = 0;
                std::size_t start = i;
                while (i < src_.size() && src_[i] >= '0' && src_[i] <= '9') {
                    v = v * 10 + (src_[i++] - '0');
                }
                tokens_.push_back({Token::Kind::Number, std::string(src_.substr(start, i - start)), v});
                continue;
            }
            if ((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || c == '_') {
                std::size_t start = i;
                while (i < src_.size() &&
                       ((src_[i] >= 'a' && src_[i] <= 'z') || (src_[i] >= 'A' && src_[i] <= 'Z') ||
                        (src_[i] >= '0' && src_[i] <= '9') || src_[i] == '_')) {
                    ++i;
                }
                tokens_.push_back({Token::Kind::Ident, std::string(src_.substr(start, i - start)), 0});
                continue;
            }
            Token::Kind k = Token::Kind::End;
            switch (c) {
                case '+': k = Token::Kind::Plus; break;
                case '-': k = Token::Kind::Minus; break;
                case '*': k = Token::Kind::Star; break;
                case '/': k = Token::Kind::Slash; break;
                case '(': k = Token::Kind::LParen; break;
                case ')': k = Token::Kind::RParen; break;
                case ',': k = Token::Kind::Comma; break;
                default: break;
            }
            tokens_.push_back({k, std::string(1, c), 0});
            ++i;
        }
        tokens_.push_back({Token::Kind::End, "", 0});
    }

    const Token& cur() const { return tokens_[pos_]; }
    const Token& take() { return tokens_[pos_++]; }

    template <typename T>
    std::size_t push(T&& v) {
        std::size_t id = arena_.size();
        arena_.push_back(Expr{std::forward<T>(v)});
        return id;
    }

    std::optional<std::size_t> parse_add() {
        auto lhs = parse_mul();
        if (!lhs) return std::nullopt;
        while (cur().kind == Token::Kind::Plus || cur().kind == Token::Kind::Minus) {
            char op = take().text[0];
            auto rhs = parse_mul();
            if (!rhs) return std::nullopt;
            lhs = push(Expr::Binary{op, *lhs, *rhs});
        }
        return lhs;
    }

    std::optional<std::size_t> parse_mul() {
        auto lhs = parse_unary();
        if (!lhs) return std::nullopt;
        while (cur().kind == Token::Kind::Star || cur().kind == Token::Kind::Slash) {
            char op = take().text[0];
            auto rhs = parse_unary();
            if (!rhs) return std::nullopt;
            lhs = push(Expr::Binary{op, *lhs, *rhs});
        }
        return lhs;
    }

    std::optional<std::size_t> parse_unary() {
        if (cur().kind == Token::Kind::Minus || cur().kind == Token::Kind::Plus) {
            char op = take().text[0];
            auto sub = parse_unary();
            if (!sub) return std::nullopt;
            return push(Expr::Unary{op, *sub});
        }
        return parse_primary();
    }

    std::optional<std::size_t> parse_primary() {
        if (cur().kind == Token::Kind::Number) {
            auto v = take().value;
            return push(Expr::Lit{v});
        }
        if (cur().kind == Token::Kind::Ident) {
            auto name = take().text;
            if (cur().kind == Token::Kind::LParen) {
                take();
                std::vector<std::size_t> args;
                if (cur().kind != Token::Kind::RParen) {
                    while (true) {
                        auto a = parse_add();
                        if (!a) return std::nullopt;
                        args.push_back(*a);
                        if (cur().kind != Token::Kind::Comma) break;
                        take();
                    }
                }
                if (cur().kind != Token::Kind::RParen) return std::nullopt;
                take();
                return push(Expr::Call{std::move(name), std::move(args)});
            }
            return push(Expr::Var{std::move(name)});
        }
        if (cur().kind == Token::Kind::LParen) {
            take();
            auto e = parse_add();
            if (!e || cur().kind != Token::Kind::RParen) return std::nullopt;
            take();
            return e;
        }
        return std::nullopt;
    }
};

template <typename... Ts>
struct Overloaded : Ts... {
    using Ts::operator()...;
};

std::int64_t eval_expr(const std::vector<Expr>& arena, std::size_t id,
                       const std::unordered_map<std::string, std::int64_t>& env) {
    return std::visit(Overloaded{
        [](const Expr::Lit& l) -> std::int64_t { return l.v; },
        [&](const Expr::Var& v) -> std::int64_t {
            auto it = env.find(v.name);
            return it == env.end() ? 0 : it->second;
        },
        [&](const Expr::Unary& u) -> std::int64_t {
            auto x = eval_expr(arena, u.arg, env);
            return u.op == '-' ? -x : x;
        },
        [&](const Expr::Binary& b) -> std::int64_t {
            auto l = eval_expr(arena, b.lhs, env);
            auto r = eval_expr(arena, b.rhs, env);
            switch (b.op) {
                case '+': return l + r;
                case '-': return l - r;
                case '*': return l * r;
                case '/': return r ? l / r : 0;
                default: return 0;
            }
        },
        [&](const Expr::Call& c) -> std::int64_t {
            std::int64_t acc = 0;
            for (std::size_t a : c.args) {
                auto v = eval_expr(arena, a, env);
                if (c.fn == "max") {
                    acc = std::max(acc, v);
                } else if (c.fn == "min") {
                    acc = acc == 0 ? v : std::min(acc, v);
                } else {
                    acc += v;
                }
            }
            return acc;
        },
    }, arena[id].node);
}

struct Graph {
    struct Edge { std::size_t to; std::uint32_t weight; };
    std::vector<std::vector<Edge>> adj;

    explicit Graph(std::size_t n) : adj(n) {}
    void add(std::size_t u, std::size_t v, std::uint32_t w) { adj[u].push_back({v, w}); }

    std::vector<std::uint64_t> shortest_paths(std::size_t src) const {
        constexpr std::uint64_t inf = ~std::uint64_t(0) / 4;
        std::vector<std::uint64_t> dist(adj.size(), inf);
        std::set<std::pair<std::uint64_t, std::size_t>> pq;
        dist[src] = 0;
        pq.insert({0, src});
        while (!pq.empty()) {
            auto [d, u] = *pq.begin();
            pq.erase(pq.begin());
            if (d > dist[u]) continue;
            for (const auto& e : adj[u]) {
                std::uint64_t nd = d + e.weight;
                if (nd < dist[e.to]) {
                    pq.erase({dist[e.to], e.to});
                    dist[e.to] = nd;
                    pq.insert({nd, e.to});
                }
            }
        }
        return dist;
    }

    std::vector<std::size_t> scc() const {
        std::size_t n = adj.size();
        std::vector<std::size_t> index(n, 0), low(n, 0), comp(n, 0), stack;
        std::vector<bool> on(n, false);
        std::size_t next_idx = 1, next_comp = 1;
        std::function<void(std::size_t)> dfs = [&](std::size_t v) {
            index[v] = low[v] = next_idx++;
            stack.push_back(v);
            on[v] = true;
            for (const auto& e : adj[v]) {
                if (!index[e.to]) {
                    dfs(e.to);
                    low[v] = std::min(low[v], low[e.to]);
                } else if (on[e.to]) {
                    low[v] = std::min(low[v], index[e.to]);
                }
            }
            if (low[v] == index[v]) {
                while (true) {
                    std::size_t w = stack.back();
                    stack.pop_back();
                    on[w] = false;
                    comp[w] = next_comp;
                    if (w == v) break;
                }
                ++next_comp;
            }
        };
        for (std::size_t i = 0; i < n; ++i) {
            if (!index[i]) dfs(i);
        }
        return comp;
    }
};

template <typename K, typename V>
std::string summarize_map(const std::map<K, V>& m) {
    std::ostringstream os;
    for (const auto& [k, v] : m) {
        os << std::format("{}={} ", k, v);
    }
    return os.str();
}

template <typename T>
std::tuple<T, T, T> stats(std::vector<T> xs) {
    if (xs.empty()) return {T{}, T{}, T{}};
    std::ranges::sort(xs);
    T sum = std::accumulate(xs.begin(), xs.end(), T{});
    return {xs.front(), xs[xs.size() / 2], sum};
}

}  // namespace bench

int run_benchmark(std::uint64_t seed) {
    using namespace bench;
    Matrix<std::int64_t, 4> m4{};
    for (std::size_t i = 0; i < 4; ++i) {
        for (std::size_t j = 0; j < 4; ++j) {
            m4.at(i, j) = static_cast<std::int64_t>((i * 7 + j * 13 + seed) % 19 - 9);
        }
    }
    Matrix<double, 3> m3{};
    for (std::size_t i = 0; i < 3; ++i) {
        for (std::size_t j = 0; j < 3; ++j) {
            m3.at(i, j) = static_cast<double>((i + 1) * (j + 2)) * 0.25;
        }
    }
    auto p4 = mat_pow(m4, 17);
    auto p3 = mat_pow(m3, 11);

    std::unordered_map<std::string, std::int64_t> env{
        {"x", p4.trace()},
        {"y", static_cast<std::int64_t>(p3.trace() * 100.0)},
        {"z", static_cast<std::int64_t>(seed)},
    };
    Parser parser("sum(x * 3 - y / 2, max(z + 11, (x - z) * 5), -min(y, z + 7))");
    auto root = parser.parse();
    std::int64_t val = root ? eval_expr(parser.arena(), *root, env) : -1;

    Graph g(32);
    for (std::size_t i = 0; i < 32; ++i) {
        g.add(i, (i * 5 + 3) % 32, static_cast<std::uint32_t>((i * 7 + seed) % 23 + 1));
        g.add(i, (i * 11 + 1) % 32, static_cast<std::uint32_t>((i * 3 + 5) % 17 + 1));
    }
    auto dist = g.shortest_paths(0);
    auto comp = g.scc();

    std::map<std::string, std::int64_t> report;
    auto [dmin, dmed, dsum] = stats(dist);
    auto [cmin, cmed, csum] = stats(comp);
    report["expr"] = val;
    report["dsum"] = static_cast<std::int64_t>(dsum + dmin + dmed);
    report["csum"] = static_cast<std::int64_t>(csum + cmin + cmed);
    auto text = summarize_map(report);
    std::cout << std::format("bench {} ({})\n", text, text.size());
    return static_cast<int>(text.size() & 0xff);
}
