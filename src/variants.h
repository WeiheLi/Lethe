// Two variants of Vigil used in Secs. 6.7-6.8.
//
// VigilT  -- the software model of the switch variant (Sec. 5.2): two rows;
//            a table miss takes the first candidate, in row order, that is
//            empty or dormant (s' = floor((s+1)/2) > P, i.e. s > 2P), and
//            installs at once instead of draining; 97-bit buckets (64-bit
//            key, 16-bit count and window, flag). Counts the arrivals that
//            take a bucket, which the switch resubmits. The scan runs a window
//            late on the switch; since taking a bucket does not read the flag,
//            this changes no state, and a report names the same window.
// VigilCL -- Vigil with an item's five candidates in one 64-byte cache line
//            (12-byte buckets, the flag in the count's top bit): one hash
//            picks the line, so the rows are not independent.
#pragma once
#include "common.h"

class VigilTofino {
public:
    struct B { uint64_t id; uint16_t P; uint16_t tau; uint8_t r; };
    int L, g, W;
    uint32_t M, R;
    uint64_t hs[2];
    std::vector<B> t;
    uint64_t taken = 0;
    static constexpr double BYTES = 97.0 / 8.0;
    VigilTofino(uint64_t mem, int L_, int g_, int W_, uint64_t seed) : L(L_), g(g_), W(W_) {
        R = (uint32_t)((double)mem / BYTES / 2); if (R < 1) R = 1;
        M = 2 * R;
        t.assign(M, B{0, 0, 0, 0});
        for (int i = 0; i < 2; i++) hs[i] = hseed(seed, 0x544F4649, i);
    }
    uint32_t buckets() const { return M; }
    double bucket_bytes() const { return BYTES; }
    VG_INLINE void prefetch(uint64_t k) const {
        for (int i = 0; i < 2; i++) __builtin_prefetch(&t[(uint32_t)i * R + hidx(k, hs[i], R)], 1);
    }
    VG_INLINE void arrive(uint64_t k, int c, Sink& out) {
        uint32_t idx[2];
        for (int i = 0; i < 2; i++) {
            idx[i] = (uint32_t)i * R + hidx(k, hs[i], R);
            B& b = t[idx[i]];
            if (b.P && b.id == k) {
                const int s = (uint16_t)((uint16_t)c - b.tau);
                if (!b.r && b.P >= L && s > g) out(b.id, c - s + g, b.P);
                b.r = 0;
                if (s != 0) { if (b.P < 65535) b.P++; b.tau = (uint16_t)c; }
                return;
            }
        }
        for (int i = 0; i < 2; i++) {
            B& b = t[idx[i]];
            const int s = (uint16_t)((uint16_t)c - b.tau);
            if (b.P == 0 || (s + 1) / 2 > std::min<int>(b.P, L)) { b = B{k, 1, (uint16_t)c, 0}; taken++; return; }
        }
    }
    void close(int c, Sink& out) {
        for (auto& b : t) {
            if (!b.P || b.r || b.P < L) continue;
            const int s = (uint16_t)((uint16_t)c - b.tau);
            if (s >= g) { out(b.id, c, b.P); b.r = 1; }
        }
    }
};

class VigilCL {
public:
    struct __attribute__((packed)) B { uint64_t id; uint16_t Pr; uint16_t tau; };   // Pr: count | flag << 15
    struct alignas(64) Line { B b[5]; uint8_t pad[4]; };
    static_assert(sizeof(Line) == 64, "one cache line");
    int L, g, W; double rho;
    uint32_t lines;
    uint64_t hs;
    std::vector<Line> t;
    VigilCL(uint64_t mem, int L_, int g_, int W_, double rho_, uint64_t seed) : L(L_), g(g_), W(W_), rho(rho_) {
        lines = (uint32_t)(mem / 64); if (lines < 1) lines = 1;
        t.assign(lines, Line{});
        hs = hseed(seed, 0x434C494E, 0);
    }
    uint32_t buckets() const { return lines * 5; }
    double bucket_bytes() const { return 64.0 / 5; }
    VG_INLINE void prefetch(uint64_t k) const { __builtin_prefetch(&t[hidx(k, hs, lines)], 1); }
    static VG_INLINE uint32_t P(const B& b) { return b.Pr & 0x7FFF; }
    static VG_INLINE bool rep(const B& b) { return b.Pr >> 15; }
    VG_INLINE void arrive(uint64_t k, int c, Sink& out) {
        Line& ln = t[hidx(k, hs, lines)];
        for (int i = 0; i < 5; i++) {
            B& x = ln.b[i];
            if (P(x) && x.id == k) {
                const int s = (uint16_t)((uint16_t)c - x.tau);
                if (!rep(x) && (int)P(x) >= L && s > g) out(x.id, c - s + g, P(x));
                uint32_t p = P(x);
                if (s != 0) { p++; x.tau = (uint16_t)c; }
                x.Pr = (uint16_t)p;
                return;
            }
        }
        int y = 0; double ry = 0; uint64_t sy = 0;
        for (int i = 0; i < 5; i++) {
            const B& x = ln.b[i];
            const uint32_t s = (uint16_t)((uint16_t)c - x.tau);
            const bool dorm = (double)s > rho * P(x);
            double r;
            if (P(x) == 0 || (rep(x) && dorm)) r = 0;
            else if ((int)P(x) >= L) r = W + 1;
            else r = P(x);
            const uint64_t ss = P(x) ? s : (1ull << 40);
            if (i == 0 || r < ry || (r == ry && ss > sy)) { y = i; ry = r; sy = ss; }
        }
        B& v = ln.b[y];
        const uint32_t s = (uint16_t)((uint16_t)c - v.tau);
        if (ry == 0) { v = B{k, 1, (uint16_t)c}; return; }
        if ((int)P(v) >= L) return;
        if ((double)s > rho * P(v)) {
            const uint32_t p = P(v) - 1;
            if (p == 0) v = B{k, 1, (uint16_t)c}; else v.Pr = (uint16_t)p;
        }
    }
    void close(int c, Sink& out) {
        for (auto& ln : t)
            for (auto& x : ln.b) {
                if (!P(x) || rep(x) || (int)P(x) < L) continue;
                const int s = (uint16_t)((uint16_t)c - x.tau);
                if (s >= g) { out(x.id, c, P(x)); x.Pr |= 0x8000; }
            }
    }
};
