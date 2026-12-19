// Vigil (Algorithm 1 of the paper) and Vigil-B (the same rule on bit-packed
// buckets), with the ablation variants of Sec. 7.4 behind options.
#pragma once
#include <cmath>
#include "common.h"

struct VigilOpt {
    int d = 2;
    double rho = 2.0;
    int L = 80, g = 8, W = 400;
    // --- ablation and robustness variants (all off by default) ---
    bool no_ladder = false;     // an established, unreported entry silent for s >= 1 windows ranks as a climber
                                // of count L and is replaced with probability 1/(L+1), as in existing sketches
    bool aging = false;         // an established, unreported entry ranks as L^2/P and is replaced with
                                // probability 1/(1 + L^2/P): its protection weakens as it ages
    int  grace = 0;             // >0: a climber is dormant when s > grace (fixed grace G)
    bool decay_scan = false;    // the scan also drains a climber silent for g windows with probability min(1, (g+1)/(2P))
    bool release_now = false;   // a ghost is free at once (rank 0), keeping its key until taken
    bool no_identity = false;   // a report empties the bucket
    int  hold = 0;              // >0: a ghost is held for a fixed `hold` windows (dormant when s > hold)
    bool cap = true;            // the rule: dormant once s > rho * min(P, L); --no-cap drops the min (ablation)
    bool drain_any = false;     // a table miss prefers dormant climbers over non-dormant ones
    uint64_t seed = 1;
};

struct VBucket { uint64_t id; uint32_t P; uint32_t tau; uint8_t r; };

// 13-byte buckets: 64-bit key, 16-bit count and window, 8-bit flag.
struct PlainStore {
    struct __attribute__((packed)) B { uint64_t id; uint16_t P; uint16_t tau; uint8_t r; };
    static_assert(sizeof(B) == 13, "13-byte bucket");
    std::vector<B> t;
    uint32_t tmask = 0xFFFF;
    static int bytes_for(const VigilOpt&) { return 13; }
    void init(uint32_t M, const VigilOpt&) { t.assign(M, B{0, 0, 0, 0}); }
    VG_INLINE VBucket get(uint32_t i) const { const B& b = t[i]; return VBucket{b.id, b.P, b.tau, b.r}; }
    VG_INLINE void put(uint32_t i, const VBucket& v) { t[i] = B{v.id, (uint16_t)v.P, (uint16_t)v.tau, v.r}; }
    VG_INLINE const void* addr(uint32_t i) const { return &t[i]; }
    static constexpr bool packed = false;
};

// Vigil-B: the key in full, the count in lP = ceil(log2(W+1)) bits, the window
// modulo 2^lT with lT = lP + ceil(log2 rho) (rho >= 1), and the flag; the
// bucket takes ceil((64 + lP + lT + 1) / 8) bytes.
struct PackedStore {
    std::vector<uint8_t> m;
    int lP = 9, lT = 10, stride = 11;
    uint32_t tmask = 0;
    static int lp_of(const VigilOpt& o) { int l = 0; while ((1ull << l) < (uint64_t)o.W + 1) l++; return l; }
    static int lt_of(const VigilOpt& o) {
        int e = 0; while ((double)(1ull << e) < o.rho) e++;
        return lp_of(o) + e;
    }
    static int bytes_for(const VigilOpt& o) { return (64 + lp_of(o) + lt_of(o) + 1 + 7) / 8; }
    void init(uint32_t M, const VigilOpt& o) {
        lP = lp_of(o); lT = lt_of(o); stride = bytes_for(o);
        tmask = (uint32_t)((1ull << lT) - 1);
        m.assign((size_t)M * stride + 16, 0);
    }
    VG_INLINE VBucket get(uint32_t i) const {
        const uint8_t* p = m.data() + (size_t)i * stride;
        uint64_t id, hi; memcpy(&id, p, 8); memcpy(&hi, p + 8, 8);
        VBucket b;
        b.id = id;
        b.P = (uint32_t)(hi & ((1ull << lP) - 1));
        b.tau = (uint32_t)((hi >> lP) & tmask);
        b.r = (uint8_t)((hi >> (lP + lT)) & 1);
        return b;
    }
    VG_INLINE void put(uint32_t i, const VBucket& b) {
        uint8_t* p = m.data() + (size_t)i * stride;
        memcpy(p, &b.id, 8);
        const int tail = lP + lT + 1;
        const uint64_t tm = (1ull << tail) - 1;
        uint64_t hi; memcpy(&hi, p + 8, 8);
        hi = (hi & ~tm) | ((uint64_t)b.P & ((1ull << lP) - 1)) | (((uint64_t)b.tau & tmask) << lP)
             | ((uint64_t)(b.r & 1) << (lP + lT));
        memcpy(p + 8, &hi, 8);
    }
    VG_INLINE const void* addr(uint32_t i) const { return m.data() + (size_t)i * stride; }
    static constexpr bool packed = true;
};

// Hooks for instrumentation (vigil_stats); the default does nothing.
struct NoHooks {
    VG_INLINE void hit(uint32_t, uint64_t, int, bool /*was ghost*/) {}
    VG_INLINE void install(uint32_t, uint64_t /*new*/, const VBucket& /*old*/, int) {}
    VG_INLINE void drain(uint32_t, const VBucket&, int) {}
    VG_INLINE void miss(uint64_t, int, const VBucket*, const uint32_t* /*silences*/, int /*d*/, double /*rank of y*/) {}
    VG_INLINE void report(uint32_t, const VBucket&, int) {}
};

template <class Store, class Hooks = NoHooks>
class VigilT {
public:
    Hooks hk;
    VigilOpt o;
    Store st;
    uint32_t M = 0, R = 0;
    uint64_t hs[16];
    Rng rng;
    int Sclamp = 0;               // Vigil-B: the scan keeps silences at most Sclamp (+1 by the next close)
    uint64_t installs = 0, drains = 0, skips = 0;

    uint64_t rnum = 2, rden = 1;  // rho as a fraction, so that the dormancy test is integer
    VigilT(uint64_t mem_bytes, const VigilOpt& opt) : o(opt), rng(opt.seed ^ 0xABCDEF) {
        rden = 1000; rnum = (uint64_t)llround(o.rho * 1000.0);
        while (rden > 1 && rnum % 10 == 0 && rden % 10 == 0) { rnum /= 10; rden /= 10; }
        const int bb = Store::bytes_for(o);
        M = (uint32_t)(mem_bytes / bb);
        if (M < (uint32_t)o.d) M = o.d;
        M -= M % o.d; R = M / o.d;
        st.init(M, o);
        for (int i = 0; i < o.d; i++) hs[i] = hseed(o.seed, 0x5649474C, i);
        if (Store::packed) Sclamp = (int)st.tmask - 1;   // 2^lT - 2
    }
    uint32_t buckets() const { return M; }
    double bucket_bytes() const { return Store::bytes_for(o); }

    VG_INLINE void prefetch(uint64_t key) const {
        for (int i = 0; i < o.d; i++) __builtin_prefetch(st.addr((uint32_t)i * R + hidx(key, hs[i], R)), 1);
    }

    VG_INLINE uint32_t sil(const VBucket& b, int c) const { return ((uint32_t)c - b.tau) & st.tmask; }

    // patience of an entry: rho * count, or the variants
    VG_INLINE bool dormant(const VBucket& b, uint32_t s) const {
        if (b.r) {
            if (o.hold > 0) return s > (uint32_t)o.hold;
            const uint64_t P = o.cap ? std::min<uint32_t>(b.P, o.L) : b.P;
            return (uint64_t)s * rden > rnum * P;
        }
        if (b.P < (uint32_t)o.L && o.grace > 0) return s > (uint32_t)o.grace;
        return (uint64_t)s * rden > rnum * (uint64_t)b.P;
    }
    // Rank of a candidate on a table miss (lowest taken first).
    // 0: empty or a free ghost; P: a climber; W+1: protected.
    VG_INLINE uint32_t rank(const VBucket& b, uint32_t s) const {
        if (b.P == 0) return 0;
        if (b.r) {
            if (o.release_now) return 0;
            return dormant(b, s) ? 0 : (uint32_t)o.W + 1;
        }
        if (b.P >= (uint32_t)o.L) {
            if (o.no_ladder && s >= 1) return (uint32_t)o.L;
            if (o.aging) return std::max<uint32_t>(1, (uint32_t)o.L * o.L / b.P);
            return (uint32_t)o.W + 1;
        }
        if (o.drain_any && !dormant(b, s)) return (uint32_t)o.L + b.P;
        return b.P;
    }
    VG_INLINE bool drainable(const VBucket& b, uint32_t s) const {
        if (b.r) return false;   // a ghost is taken (rank 0) or kept, never drained
        if (b.P >= (uint32_t)o.L) return false;
        return dormant(b, s);
    }

    VG_INLINE void install(uint32_t i, uint64_t key, int c, const VBucket& old) {
        hk.install(i, key, old, c);
        st.put(i, VBucket{key, 1, (uint32_t)c & st.tmask, 0}); installs++;
    }

    VG_INLINE void arrive(uint64_t key, int c, Sink& out) {
        uint32_t idx[16]; VBucket b[16];
        for (int i = 0; i < o.d; i++) {
            idx[i] = (uint32_t)i * R + hidx(key, hs[i], R);
            b[i] = st.get(idx[i]);
            if (b[i].P && b[i].id == key) {                 // hit
                VBucket& x = b[i];
                const uint32_t s = sil(x, c);
                if (!x.r && x.P >= (uint32_t)o.L && s > (uint32_t)o.g)
                    out(x.id, c - (int)s + o.g, (int)x.P);   // 1a (never under a scan at every close)
                hk.hit(idx[i], key, c, x.r);
                x.r = 0;                                     // 1b
                if (s != 0) { x.P++; x.tau = (uint32_t)c & st.tmask; }   // 1c
                st.put(idx[i], x);
                return;
            }
        }
        // table miss: the candidate of least rank, ties to the longer silence (empty: longest)
        // one key per candidate: rank in the high half, the complement of the silence in the low
        int y = 0; uint64_t ky = ~0ull; uint32_t sl[16];
        for (int i = 0; i < o.d; i++) {
            const uint32_t s = sil(b[i], c); sl[i] = s;
            const uint64_t k = ((uint64_t)rank(b[i], s) << 32) | (b[i].P ? (uint64_t)(0xFFFFFFFFu - s) : 0);
            if (k < ky) { y = i; ky = k; }
        }
        const uint32_t ry = (uint32_t)(ky >> 32);
        hk.miss(key, c, b, sl, o.d, ry);
        VBucket& v = b[y];
        const uint32_t s = sil(v, c);
        if (ry == 0) { install(idx[y], key, c, v); return; }              // 2
        if (v.P >= (uint32_t)o.L && !v.r && ((o.no_ladder && s >= 1) || o.aging)) {   // ablation variants
            const double R = o.no_ladder ? (double)o.L : (double)o.L * o.L / (double)v.P;
            if (rng.unit() < 1.0 / (1.0 + R)) install(idx[y], key, c, v); else skips++;
            return;
        }
        if (drainable(v, s)) {                                            // 3b (3a: never for a protected entry)
            drains++; hk.drain(idx[y], v, c);
            if (--v.P == 0) install(idx[y], key, c, v); else st.put(idx[y], v);
            return;
        }
        skips++;
    }

    void close(int c, Sink& out) {
        for (uint32_t i = 0; i < M; i++) {
            VBucket b = st.get(i);
            if (!b.P) continue;
            uint32_t s = sil(b, c);
            bool w = false;
            if (!b.r && b.P >= (uint32_t)o.L && s >= (uint32_t)o.g) {
                out(b.id, c, (int)b.P); hk.report(i, b, c);
                if (o.no_identity) { b = VBucket{0, 0, 0, 0}; st.put(i, b); continue; }
                b.r = 1; w = true;
            } else if (o.decay_scan && !b.r && b.P < (uint32_t)o.L && s >= (uint32_t)o.g &&
                       rng.unit() * 2.0 * b.P < (double)(o.g + 1)) {
                if (--b.P == 0) b = VBucket{0, 0, 0, 0};
                w = true;
            }
            if (Store::packed && b.P && (int)s >= Sclamp) { b.tau = ((uint32_t)c - (uint32_t)Sclamp) & st.tmask; w = true; }
            if (w) st.put(i, b);
        }
    }
};

using Vigil = VigilT<PlainStore>;
using VigilB = VigilT<PackedStore>;
