// The six baselines of Sec. 6.1, on 64-bit keys, each with a window-end scan
// that reports every established entry silent for g windows. A reported entry
// keeps its key and count (flag rep) and stays under the scheme's own
// replacement policy; a later arrival of its item clears the flag.
//
//   PandoraScan      Pandora (PACMMOD'25): 4 rows, install with prob.
//                    1/(count*max(1,50-cold)+1), 14-byte buckets
//   StableScan       Stable-Sketch (WWW'24): 4 rows, decay with prob.
//                    1/(count*stable+1), 14-byte buckets
//   HyperScan        Hypersistent: two filter layers and a keyed hot store,
//                    12-byte keyed entries
//   PersistentBloom  Pandora on half the memory, g+1 rolling Bloom filters on
//                    the other half test absence
//   TimeoutTable     Vigil's buckets and rows, no item evicts another
//   FilterTable      keyless persistence counters admit an item into a
//                    timeout-style table whose climbers never time out
#pragma once
#include <algorithm>
#include <cmath>
#include "common.h"

// ---------------------------------------------------------------- Pandora
class PandoraScan {
public:
    static constexpr int ROWS = 4, DEFAULT_VALUE = 50;
    static constexpr double BYTES = 14;   // key 8, count 2, cold 2, window/flags 2
    struct B { uint64_t id; uint16_t count, cold; uint16_t tau; uint8_t status, rep; };
    int L, g;
    uint32_t width, M;
    uint64_t hs[ROWS];
    std::vector<B> t;
    Rng rng;
    bool clear = false;         // release a reported entry at once (a check of the default)
    PandoraScan(uint64_t mem, int L_, int g_, uint64_t seed, double share = 1.0)
        : L(L_), g(g_), rng(seed ^ 0x50414E44) {
        width = (uint32_t)((double)mem * share / (BYTES * ROWS)); if (width < 1) width = 1;
        M = width * ROWS;
        t.assign(M, B{0, 0, 0, 0, 0, 0});
        for (int i = 0; i < ROWS; i++) hs[i] = hseed(seed, 0x50414E44, i);
    }
    uint32_t buckets() const { return M; }
    double bucket_bytes() const { return BYTES; }
    VG_INLINE void prefetch(uint64_t k) const {
        for (int i = 0; i < ROWS; i++) __builtin_prefetch(&t[(uint32_t)i * width + hidx(k, hs[i], width)], 1);
    }
    VG_INLINE void install(B& b, uint64_t k, int c) { b = B{k, 1, 0, (uint16_t)c, 1, 0}; }
    VG_INLINE void arrive(uint64_t k, int c, Sink&) {
        uint32_t idx[ROWS];
        for (int i = 0; i < ROWS; i++) {
            idx[i] = (uint32_t)i * width + hidx(k, hs[i], width);
            B& b = t[idx[i]];
            if (b.count && b.id == k) {
                b.rep = 0;
                if (!b.status) { if (b.count < 65535) b.count++; b.status = 1; }
                b.tau = (uint16_t)c; return;
            }
        }
        int loc = -1; uint32_t mn = 0xFFFFFFFFu;
        for (int i = 0; i < ROWS; i++) {
            B& b = t[idx[i]];
            if (b.count == 0) { install(b, k, c); return; }
            if (b.count < mn) { mn = b.count; loc = (int)idx[i]; }
        }
        B& b = t[loc];
        if (b.status) return;
        const int v = std::max(1, DEFAULT_VALUE - (int)b.cold);
        if (rng.one_in((uint64_t)b.count * (uint64_t)v)) install(b, k, c);
    }
    // Inactivity(): cold rises in a window without the item and falls in one
    // with it; then the report scan; then the per-window status reset.
    void close(int c, Sink& out) {
        for (auto& b : t) {
            if (!b.count) { b.status = 0; continue; }
            if (b.status == 0) { if (b.cold < 65535) b.cold++; } else if (b.cold) b.cold--;
            const int s = (uint16_t)((uint16_t)c - b.tau);
            if (b.count >= L && !b.rep && s >= g) { out(b.id, c, b.count); b.rep = 1; if (clear) b = B{0, 0, 0, 0, 0, 0}; }
            b.status = 0;
        }
    }
};

// ---------------------------------------------------------------- Stable-Sketch
class StableScan {
public:
    static constexpr int ROWS = 4;
    static constexpr double BYTES = 14;   // key 8, count 2, stable 2, window/flags 2
    struct B { uint64_t id; uint16_t count, stable; uint16_t tau; uint8_t status, rep; };
    int L, g;
    uint32_t width, M;
    uint64_t hs[ROWS];
    std::vector<B> t;
    Rng rng;
    bool clear = false;
    StableScan(uint64_t mem, int L_, int g_, uint64_t seed) : L(L_), g(g_), rng(seed ^ 0x53544142) {
        width = (uint32_t)((double)mem / (BYTES * ROWS)); if (width < 1) width = 1;
        M = width * ROWS;
        t.assign(M, B{0, 0, 0, 0, 0, 0});
        for (int i = 0; i < ROWS; i++) hs[i] = hseed(seed, 0x53544142, i);
    }
    uint32_t buckets() const { return M; }
    double bucket_bytes() const { return BYTES; }
    VG_INLINE void prefetch(uint64_t k) const {
        for (int i = 0; i < ROWS; i++) __builtin_prefetch(&t[(uint32_t)i * width + hidx(k, hs[i], width)], 1);
    }
    VG_INLINE void arrive(uint64_t k, int c, Sink&) {
        uint32_t idx[ROWS];
        for (int i = 0; i < ROWS; i++) {
            idx[i] = (uint32_t)i * width + hidx(k, hs[i], width);
            B& b = t[idx[i]];
            if (b.count && b.id == k) {
                b.rep = 0;
                if (!b.status) {
                    if (b.count < 65535) b.count++;
                    if (b.stable < 65535) b.stable++;
                    b.status = 1;
                }
                b.tau = (uint16_t)c; return;
            }
        }
        int loc = -1; uint32_t mn = 0xFFFFFFFFu;
        for (int i = 0; i < ROWS; i++) {
            B& b = t[idx[i]];
            if (b.count == 0) {
                b.id = k; b.count = 1; if (b.stable < 65535) b.stable++;
                b.status = 1; b.tau = (uint16_t)c; b.rep = 0; return;
            }
            if (b.count < mn) { mn = b.count; loc = (int)idx[i]; }
        }
        B& b = t[loc];
        if (b.status) return;
        if (rng.one_in((uint64_t)b.count * (uint64_t)b.stable)) {   // decay with prob 1/(count*stable+1)
            if (--b.count == 0) {
                b.id = k; b.count = 1; if (b.stable) b.stable--;
                b.tau = (uint16_t)c; b.rep = 0;
            }
            b.status = 1;
        }
    }
    void close(int c, Sink& out) {
        for (auto& b : t) {
            if (b.count) {
                const int s = (uint16_t)((uint16_t)c - b.tau);
                if (b.count >= L && !b.rep && s >= g) { out(b.id, c, b.count); b.rep = 1; if (clear) b = B{0, 0, 0, 0, 0, 0}; }
            }
            b.status = 0;
        }
    }
};

// ---------------------------------------------------------------- Hypersistent
// Two layers of keyless counters (with per-window bits) absorb an item until
// its count passes a layer's threshold; then a keyed hot store of 2 x len3
// buckets of SLOT entries counts it, replacing the smallest entry with prob.
// 1/(min+1). A 1 KB cache deduplicates arrivals inside a window. The reported
// persistence is the hot count plus both thresholds.
class HyperScan {
public:
    static constexpr int SLOT = 3, D1 = 2, D2 = 2, L2_THRES = 25, L1_GAP = 45;
    static constexpr double BYTES = 12, FILTER_RATIO = 0.6, L1_RATIO = 0.85;
    static constexpr int CACHE_BYTES = 1024, CACHE_WAYS = 16;
    struct E { uint64_t id; uint16_t count; uint16_t tau; uint8_t seen, rep; };
    int L, g;
    int l1t, l2t, base;
    uint32_t len1, len2, len3, csets;
    uint64_t h1[D1], h2[D2], h3, hc;
    std::vector<uint8_t> c1, b1, c2, b2;
    std::vector<uint64_t> cache;
    std::vector<E> hot;
    int cur = 0;
    bool clear = false;
    HyperScan(uint64_t mem, int L_, int g_, uint64_t seed) : L(L_), g(g_) {
        l1t = std::max(1, std::min(255, L - L1_GAP)); l2t = L2_THRES; base = l1t + l2t;
        const double filt = (double)mem * FILTER_RATIO;
        double rem = std::max(1024.0, filt - CACHE_BYTES);
        const double per = 1.0 + 1.0 / 8.0;      // a byte counter and a bit
        len1 = std::max<uint32_t>(1, (uint32_t)(rem * L1_RATIO / D1 / per));
        len2 = std::max<uint32_t>(1, (uint32_t)(rem * (1 - L1_RATIO) / D2 / per));
        len3 = std::max<uint32_t>(2, (uint32_t)((double)mem * (1 - FILTER_RATIO) / 2.0 / (BYTES * SLOT)));
        for (int i = 0; i < D1; i++) h1[i] = hseed(seed, 0x48595031, i);
        for (int i = 0; i < D2; i++) h2[i] = hseed(seed, 0x48595032, i);
        h3 = hseed(seed, 0x48595033, 0); hc = hseed(seed, 0x48595034, 0);
        c1.assign((size_t)len1 * D1, 0); b1.assign((size_t)len1 * D1, 0);
        c2.assign((size_t)len2 * D2, 0); b2.assign((size_t)len2 * D2, 0);
        hot.assign((size_t)len3 * 2 * SLOT, E{0, 0, 0, 0, 0});
        csets = std::max<uint32_t>(1, CACHE_BYTES / 8 / CACHE_WAYS);
        cache.assign((size_t)csets * CACHE_WAYS, 0);
    }
    uint32_t buckets() const { return len3 * 2 * SLOT; }
    double bucket_bytes() const { return BYTES; }
    VG_INLINE void prefetch(uint64_t) const {}
    VG_INLINE void arrive(uint64_t k, int c, Sink&) {
        cur = c;
        const uint64_t kk = k ? k : 0x8000000000000000ULL;   // 0 marks a free cache way
        const uint32_t s = hidx(kk, hc, csets) * CACHE_WAYS;
        for (int i = 0; i < CACHE_WAYS; i++) {
            uint64_t& e = cache[s + i];
            if (e == 0) { e = kk; return; }
            if (e == kk) return;
        }
        insert(k);
    }
    bool layer(std::vector<uint8_t>& cnt, std::vector<uint8_t>& bit, uint32_t len, int rows,
               const uint64_t* hs, uint64_t k, int thr) {
        uint32_t pos[4]; int mn = 1 << 30; bool unset = false;
        for (int i = 0; i < rows; i++) {
            pos[i] = (uint32_t)i * len + hidx(k, hs[i], len);
            mn = std::min<int>(mn, cnt[pos[i]]);
            if (!bit[pos[i]]) unset = true;
        }
        if (!unset) return true;                  // already counted this window
        if (mn >= thr) { for (int i = 0; i < rows; i++) bit[pos[i]] = 1; return false; }
        for (int i = 0; i < rows; i++)
            if (cnt[pos[i]] == mn && !bit[pos[i]]) { bit[pos[i]] = 1; if (cnt[pos[i]] < 255) cnt[pos[i]]++; }
        return true;
    }
    void insert(uint64_t k) {
        if (layer(c1, b1, len1, D1, h1, k, l1t)) return;
        if (layer(c2, b2, len2, D2, h2, k, l2t)) return;
        const uint64_t hh = mix64(k ^ h3) % ((uint64_t)len3 * (len3 - 1));
        const uint32_t i0 = (uint32_t)(hh % len3), i1 = (uint32_t)(hh / len3);
        int mn = 1 << 30; long mi = -1;
        for (int tt = 0; tt < 2; tt++) {
            const uint32_t b = ((uint32_t)tt * len3 + (tt ? i1 : i0)) * SLOT;
            for (int i = 0; i < SLOT; i++) {
                E& e = hot[b + i];
                if (e.count && e.id == k) {
                    if (!e.seen) { e.seen = 1; if (e.count < 65535) e.count++; }
                    e.tau = (uint16_t)cur; e.rep = 0; return;
                }
                if (e.count < mn) { mn = e.count; mi = (long)(b + i); }
            }
        }
        if (hh % (uint64_t)(mn + 1) == 0) {       // replace with prob. 1/(min+1)
            E& e = hot[mi];
            e.id = k; e.rep = 0; e.tau = (uint16_t)cur;
            if (!e.seen) { e.seen = 1; if (e.count < 65535) e.count++; }
        }
    }
    void close(int c, Sink& out) {
        cur = c;
        for (auto& e : cache) if (e) { insert(e == 0x8000000000000000ULL ? 0 : e); e = 0; }
        for (auto& e : hot) {
            if (e.count) {
                const int s = (uint16_t)((uint16_t)c - e.tau);
                const int ph = base + e.count;
                if (ph >= L && !e.rep && s >= g) { out(e.id, c, ph); e.rep = 1; if (clear) e = E{0, 0, 0, 0, 0}; }
            }
            e.seen = 0;
        }
        std::fill(b1.begin(), b1.end(), 0); std::fill(b2.begin(), b2.end(), 0);
    }
};

// ---------------------------------------------------------------- Persistent+Bloom
class PersistentBloom {
public:
    PandoraScan pan;
    int g, ring;
    uint32_t mbits;
    uint64_t bh[3];
    std::vector<std::vector<uint64_t>> bf;
    int cur = -1;
    PersistentBloom(uint64_t mem, int L, int g_, uint64_t seed)
        : pan(mem, L, g_, seed, 0.5), g(g_), ring(g_ + 1) {
        const uint64_t bfb = mem - mem / 2;
        mbits = std::max<uint32_t>(64, (uint32_t)(bfb / ring * 8));
        bf.assign(ring, std::vector<uint64_t>((mbits + 63) / 64, 0));
        for (int k = 0; k < 3; k++) bh[k] = hseed(seed, 0x424C4F4F, k);
    }
    uint32_t buckets() const { return pan.M; }
    double bucket_bytes() const { return PandoraScan::BYTES; }
    VG_INLINE void prefetch(uint64_t k) const { pan.prefetch(k); }
    VG_INLINE void arrive(uint64_t k, int c, Sink& out) {
        if (c != cur) { auto& f = bf[c % ring]; std::fill(f.begin(), f.end(), 0); cur = c; }
        pan.arrive(k, c, out);
        auto& f = bf[c % ring];
        for (int i = 0; i < 3; i++) { const uint32_t x = hidx(k, bh[i], mbits); f[x >> 6] |= 1ull << (x & 63); }
    }
    bool seen(int w, uint64_t k) const {
        const auto& f = bf[w % ring];
        for (int i = 0; i < 3; i++) { const uint32_t x = hidx(k, bh[i], mbits); if (!((f[x >> 6] >> (x & 63)) & 1)) return false; }
        return true;
    }
    void close(int c, Sink& out) {
        if (c != cur) { auto& f = bf[c % ring]; std::fill(f.begin(), f.end(), 0); cur = c; }
        for (auto& b : pan.t) {
            if (!b.count) { b.status = 0; continue; }
            if (b.status == 0) { if (b.cold < 65535) b.cold++; } else if (b.cold) b.cold--;
            const int s = (uint16_t)((uint16_t)c - b.tau);
            if (b.count >= pan.L && !b.rep && s == g) {   // only at exactly g: a later report could not match
                bool alive = false;
                for (int w = std::max(0, c - g + 1); w <= c && !alive; w++) alive = seen(w, b.id);
                if (!alive) { out(b.id, c, b.count); b.rep = 1; if (pan.clear) b = PandoraScan::B{0, 0, 0, 0, 0, 0}; }
            }
            b.status = 0;
        }
    }
};

// ---------------------------------------------------------------- timeout table
// Vigil's 13-byte buckets and d rows. A table miss takes an empty candidate,
// else nothing. At each close an entry below L silent for g windows leaves; an
// established one is reported, then held until its silence exceeds `hold`
// times its count.
class TimeoutTable {
public:
    struct __attribute__((packed)) B { uint64_t id; uint16_t P; uint16_t tau; uint8_t r; };
    int d, L, g; double hold;
    bool climbers_expire = true;
    uint32_t M, R;
    uint64_t hs[16];
    std::vector<B> t;
    TimeoutTable(uint64_t mem, int d_, int L_, int g_, double hold_, uint64_t seed, double share = 1.0)
        : d(d_), L(L_), g(g_), hold(hold_) {
        M = (uint32_t)((double)mem * share / 13); if (M < (uint32_t)d) M = d;
        M -= M % d; R = M / d;
        t.assign(M, B{0, 0, 0, 0});
        for (int i = 0; i < d; i++) hs[i] = hseed(seed, 0x54494D45, i);
    }
    uint32_t buckets() const { return M; }
    double bucket_bytes() const { return 13; }
    VG_INLINE void prefetch(uint64_t k) const {
        for (int i = 0; i < d; i++) __builtin_prefetch(&t[(uint32_t)i * R + hidx(k, hs[i], R)], 1);
    }
    // returns the bucket holding k, or an empty candidate (P == 0), or nullptr
    VG_INLINE B* find(uint64_t k, B*& empty) {
        empty = nullptr;
        for (int i = 0; i < d; i++) {
            B& b = t[(uint32_t)i * R + hidx(k, hs[i], R)];
            if (b.P && b.id == k) return &b;
            if (!b.P && !empty) empty = &b;
        }
        return nullptr;
    }
    VG_INLINE void hit(B& b, int c) {
        b.r = 0;
        if (b.tau != (uint16_t)c) { b.P++; b.tau = (uint16_t)c; }
    }
    VG_INLINE void arrive(uint64_t k, int c, Sink&) {
        B* e; B* x = find(k, e);
        if (x) { hit(*x, c); return; }
        if (e) *e = B{k, 1, (uint16_t)c, 0};
    }
    void close(int c, Sink& out) {
        for (auto& b : t) {
            if (!b.P) continue;
            const int s = (uint16_t)((uint16_t)c - b.tau);
            if (b.P < L) { if (climbers_expire && s >= g) b = B{0, 0, 0, 0}; continue; }
            if (!b.r) { if (s >= g) { out(b.id, c, b.P); b.r = 1; if (hold <= 0) b = B{0, 0, 0, 0}; } continue; }
            if ((double)s > hold * b.P) b = B{0, 0, 0, 0};
        }
    }
};

// ---------------------------------------------------------------- filter + table
// A share `split` of the memory holds `rows` rows of keyless persistence
// counters (8-bit count, raised by conservative update, and a per-window bit); an item missing from the table
// is admitted, with its estimate as count, once the estimate reaches `thr`.
// The table is the timeout table except that its climbers never time out.
class FilterTable {
public:
    TimeoutTable tab;
    int rows, thr;
    bool cu = true;
    uint32_t len;
    uint64_t hs[4];
    std::vector<uint8_t> cnt;
    std::vector<uint64_t> bit;
    FilterTable(uint64_t mem, int d, int L, int g, double hold, uint64_t seed,
                double split = 0.4, int thr_ = -1, int rows_ = 2)
        : tab(mem, d, L, g, hold, seed, 1.0 - split), rows(rows_), thr(thr_ > 0 ? thr_ : L / 2) {
        tab.climbers_expire = false;
        len = std::max<uint32_t>(1, (uint32_t)((double)mem * split / rows / (1.0 + 1.0 / 8)));
        cnt.assign((size_t)len * rows, 0);
        bit.assign(((size_t)len * rows + 63) / 64, 0);
        for (int i = 0; i < rows; i++) hs[i] = hseed(seed, 0x46494C54, i);
    }
    uint32_t buckets() const { return tab.M; }
    double bucket_bytes() const { return 13; }
    VG_INLINE void prefetch(uint64_t k) const { tab.prefetch(k); }
    VG_INLINE void arrive(uint64_t k, int c, Sink&) {
        TimeoutTable::B* e; TimeoutTable::B* x = tab.find(k, e);
        if (x) { tab.hit(*x, c); return; }
        // conservative update, once per window: raise only the smallest counters
        size_t pos[4]; int mn = 1 << 30; bool unset = false;
        for (int i = 0; i < rows; i++) {
            pos[i] = (size_t)i * len + hidx(k, hs[i], len);
            mn = std::min<int>(mn, cnt[pos[i]]);
            if (!((bit[pos[i] >> 6] >> (pos[i] & 63)) & 1)) unset = true;
        }
        int est = mn;
        if (unset && cu) {
            for (int i = 0; i < rows; i++) {
                const size_t p = pos[i];
                if (cnt[p] == mn && !((bit[p >> 6] >> (p & 63)) & 1)) { bit[p >> 6] |= 1ull << (p & 63); if (cnt[p] < 255) cnt[p]++; }
            }
            est = 1 << 30; for (int i = 0; i < rows; i++) est = std::min<int>(est, cnt[pos[i]]);
        } else if (unset) {
            est = 1 << 30;
            for (int i = 0; i < rows; i++) {
                const size_t p = pos[i];
                if (!((bit[p >> 6] >> (p & 63)) & 1)) { bit[p >> 6] |= 1ull << (p & 63); if (cnt[p] < 255) cnt[p]++; }
                est = std::min<int>(est, cnt[p]);
            }
        }
        if (est >= thr && e) *e = TimeoutTable::B{k, (uint16_t)std::min(est, 65535), (uint16_t)c, 0};
    }
    void close(int c, Sink& out) {
        tab.close(c, out);
        std::fill(bit.begin(), bit.end(), 0);
    }
};

// ---------------------------------------------------------------- exact table
// Linear probing over 12-byte entries (key, count, last window) at a load of
// 0.8. `wheel`: a timer wheel of g+1 slots; an established entry is put, at its
// first arrival in window c, on the slot of c+g, and a close visits that slot
// alone. Otherwise every close scans every entry.
class ExactTable {
public:
    struct __attribute__((packed)) E { uint64_t id; uint16_t P; uint16_t tau; };
    static_assert(sizeof(E) == 12, "12-byte entry");
    int L, g; bool wheel;
    uint64_t cap;
    std::vector<E> t;
    std::vector<uint8_t> used;
    std::vector<std::vector<uint32_t>> slots;
    uint64_t hs;
    ExactTable(uint64_t distinct, int L_, int g_, bool wheel_, uint64_t seed)
        : L(L_), g(g_), wheel(wheel_) {
        cap = (uint64_t)std::ceil((double)distinct / 0.8) + 1;
        t.assign(cap, E{0, 0, 0}); used.assign(cap, 0);
        if (wheel) slots.assign(g + 1, {});
        hs = hseed(seed, 0x45584143, 0);
    }
    uint64_t bytes() const { return cap * sizeof(E); }
    uint64_t wheel_bytes() const {
        uint64_t s = 0; for (auto& v : slots) s += v.capacity() * 4; return s;
    }
    uint32_t buckets() const { return (uint32_t)cap; }
    double bucket_bytes() const { return 12; }
    VG_INLINE void prefetch(uint64_t k) const {
        __builtin_prefetch(&t[(uint64_t)(((unsigned __int128)mix64(k ^ hs) * cap) >> 64)], 1);
    }
    VG_INLINE void arrive(uint64_t k, int c, Sink&) {
        uint64_t i = (uint64_t)(((unsigned __int128)mix64(k ^ hs) * cap) >> 64);
        while (used[i] && t[i].id != k) { if (++i == cap) i = 0; }
        E& e = t[i];
        if (!used[i]) { used[i] = 1; e = E{k, 1, (uint16_t)c}; }
        else if (e.tau != (uint16_t)c) { if (e.P < 65535) e.P++; e.tau = (uint16_t)c; }
        else return;
        if (wheel && e.P >= L) slots[(c + g) % (g + 1)].push_back((uint32_t)i);
    }
    void close(int c, Sink& out) {
        if (wheel) {
            auto& v = slots[c % (g + 1)];
            for (uint32_t i : v) {
                const E& e = t[i];
                if (e.tau == (uint16_t)(c - g)) out(e.id, c, e.P);
            }
            v.clear();
            return;
        }
        for (uint64_t i = 0; i < cap; i++) {
            if (!used[i]) continue;
            const E& e = t[i];
            if (e.P >= L && (uint16_t)((uint16_t)c - e.tau) == (uint16_t)g) out(e.id, c, e.P);
        }
    }
};

// ---------------------------------------------------------------- On-Off sketch (VLDB'20) + scan
// The persistent-item core of On-Off: buckets of SLOTS keyed slots with a
// count and an on/off bit; a bucket counter absorbs items that find no slot,
// and a new item takes a slot whose count equals it. A slot also keeps the
// window of its item's last arrival and a reported flag; the scan reports an
// established slot silent for g windows and keeps it (flag set).
class OnOffScan {
public:
    static constexpr int SLOTS = 8;
    // per slot: key 8, count 2, window 2, on and reported bits; per bucket: counter 2 and its bit
    static constexpr double BYTES_PER_BUCKET = SLOTS * 12 + 2 + (2.0 * SLOTS + 1) / 8;
    int L, g;
    bool clear = false;
    uint32_t len;
    uint64_t h;
    std::vector<uint64_t> item;
    std::vector<uint16_t> cnt, lw, sk;
    std::vector<uint8_t> on, rep, son;
    OnOffScan(uint64_t mem, int L_, int g_, uint64_t seed) : L(L_), g(g_) {
        len = std::max<uint32_t>(1, (uint32_t)((double)mem / BYTES_PER_BUCKET));
        item.assign((size_t)len * SLOTS, 0); cnt.assign((size_t)len * SLOTS, 0); lw.assign((size_t)len * SLOTS, 0);
        on.assign((size_t)len * SLOTS, 0); rep.assign((size_t)len * SLOTS, 0);
        sk.assign(len, 0); son.assign(len, 0);
        h = hseed(seed, 0x4F4E4F46, 0);
    }
    uint32_t buckets() const { return len * SLOTS; }
    double bucket_bytes() const { return BYTES_PER_BUCKET / SLOTS; }
    VG_INLINE void prefetch(uint64_t k) const { __builtin_prefetch(&item[(size_t)hidx(k, h, len) * SLOTS], 1); }
    VG_INLINE void arrive(uint64_t k, int c, Sink&) {
        const uint32_t pos = hidx(k, h, len);
        const size_t b = (size_t)pos * SLOTS;
        for (int i = 0; i < SLOTS; i++)
            if (item[b + i] == k) {
                if (!on[b + i]) { on[b + i] = 1; if (cnt[b + i] < 65535) cnt[b + i]++; }
                rep[b + i] = 0;
                lw[b + i] = (uint16_t)c; rep[b + i] = 0; return;
            }
        if (son[pos]) return;                                  // the bucket counter already counted this window
        for (int i = 0; i < SLOTS; i++)
            if (cnt[b + i] == sk[pos]) {                       // take a slot no larger than the bucket counter
                item[b + i] = k; cnt[b + i]++; on[b + i] = 1; lw[b + i] = (uint16_t)c; rep[b + i] = 0;
                return;
            }
        sk[pos]++; son[pos] = 1;
    }
    void close(int c, Sink& out) {
        for (size_t i = 0; i < item.size(); i++) {
            if (cnt[i] && item[i] && cnt[i] >= L && !rep[i] && (uint16_t)((uint16_t)c - lw[i]) >= g) {
                out(item[i], c, cnt[i]);
                if (clear) { item[i] = 0; cnt[i] = sk[i / SLOTS]; }   // the slot becomes replaceable
                else rep[i] = 1;                                      // kept, flagged until it returns
            }
            on[i] = 0;
        }
        std::fill(son.begin(), son.end(), 0);
    }
};

// ---------------------------------------------------------------- cache policy: SLRU + TinyLFU admission
// Vigil's 13-byte buckets and d rows. Established entries (count >= L) form
// SLRU's protected segment; once reported, an entry is a ghost kept for a
// fixed `hold` windows and then freed. The other entries form the probation
// segment, whose victim is its least recently seen entry. A newcomer takes a
// free bucket, or is admitted TinyLFU-style when its persistence estimate
// (keyless counters, raised at most once per window, on a share `split` of the
// memory, halved every `age` windows) exceeds the victim's. Admitted items
// count exactly from the estimate.
class CacheTinyLFU {
public:
    TimeoutTable tab;
    int L, g, hold, age, rows = 2;
    double init = 1.0;                // admitted count = 1 + init * (estimate - 1)
    uint32_t len;
    uint64_t hs[4];
    std::vector<uint8_t> fc;
    std::vector<uint64_t> bit;
    CacheTinyLFU(uint64_t mem, int d, int L_, int g_, int hold_, uint64_t seed, double split, int age_)
        : tab(mem, d, L_, g_, 0, seed, 1.0 - split), L(L_), g(g_), hold(hold_), age(age_) {
        len = std::max<uint32_t>(1, (uint32_t)((double)mem * split / rows / (1.0 + 1.0 / 8)));
        fc.assign((size_t)len * rows, 0); bit.assign(((size_t)len * rows + 63) / 64, 0);
        for (int i = 0; i < rows; i++) hs[i] = hseed(seed, 0x544C4655, i);
    }
    uint32_t buckets() const { return tab.M; }
    VG_INLINE void prefetch(uint64_t k) const { tab.prefetch(k); }
    VG_INLINE int peek(uint64_t k) const {
        int mn = 1 << 30;
        for (int i = 0; i < rows; i++) mn = std::min<int>(mn, fc[(size_t)i * len + hidx(k, hs[i], len)]);
        return mn;
    }
    VG_INLINE int raise(uint64_t k) {             // raised once per window, conservative update
        size_t pos[4]; int mn = 1 << 30; bool unset = false;
        for (int i = 0; i < rows; i++) {
            pos[i] = (size_t)i * len + hidx(k, hs[i], len);
            mn = std::min<int>(mn, fc[pos[i]]);
            if (!((bit[pos[i] >> 6] >> (pos[i] & 63)) & 1)) unset = true;
        }
        if (unset) {
            for (int i = 0; i < rows; i++) {
                const size_t p = pos[i];
                bit[p >> 6] |= 1ull << (p & 63);
                if (fc[p] == mn && fc[p] < 255) fc[p]++;
            }
            mn += 1;
        }
        return mn;
    }
    VG_INLINE void arrive(uint64_t k, int c, Sink&) {
        TimeoutTable::B* cand[16]; int n = 0;
        for (int i = 0; i < tab.d; i++) {
            TimeoutTable::B& b = tab.t[(uint32_t)i * tab.R + hidx(k, tab.hs[i], tab.R)];
            if (b.P && b.id == k) { tab.hit(b, c); return; }
            cand[n++] = &b;
        }
        const int est = raise(k);
        TimeoutTable::B* v = nullptr; int vs = -1;
        for (int i = 0; i < n; i++) {
            TimeoutTable::B& b = *cand[i];
            if (!b.P) { v = &b; vs = 1 << 30; break; }
            if (b.P >= L) continue;                                 // protected or ghost
            const int s = (uint16_t)((uint16_t)c - b.tau);
            if (s > vs) { v = &b; vs = s; }                         // least recently seen
        }
        if (!v) return;
        if (v->P && est <= std::max<int>(v->P, peek(v->id))) return;
        const int p0 = 1 + (int)(init * (est - 1));
        *v = TimeoutTable::B{k, (uint16_t)std::min(p0, L - 1), (uint16_t)c, 0};
    }
    void close(int c, Sink& out) {
        for (auto& b : tab.t) {
            if (!b.P || b.P < L) continue;
            const int s = (uint16_t)((uint16_t)c - b.tau);
            if (!b.r) { if (s >= g) { out(b.id, c, b.P); b.r = 1; } }
            else if (s > hold + g) b = TimeoutTable::B{0, 0, 0, 0};
        }
        std::fill(bit.begin(), bit.end(), 0);
        if (age > 0 && (c + 1) % age == 0) for (auto& x : fc) x >>= 1;
    }
};

// ---------------------------------------------------------------- Lasso-LL (KDD'26) + scan
// The long-lived variant of Lasso as published: 2 rows of (key, persistence P,
// last window W) and a reported flag (13 bytes, as Vigil). A hit raises P at
// most once per window. A miss fills an empty candidate at once; otherwise it
// takes the candidate with the least P and leaves it alone if it was seen in
// the current window or if P >= alpha * currentWindow (alpha = L / W, windows
// counted from 1); else, if its absence gap exceeds P, it lowers P by one and
// takes the bucket once P reaches zero.
class LassoScan {
public:
    static constexpr int ROWS = 2;
    static constexpr double BYTES = 13;   // key 8, P 2, W 2, flag 1
    struct B { uint64_t id; uint16_t p; uint16_t tau; uint8_t rep; };
    int L, g, W;
    uint32_t width, M;
    uint64_t hs[ROWS];
    std::vector<B> t;
    bool clear = false;
    LassoScan(uint64_t mem, int L_, int g_, int W_, uint64_t seed) : L(L_), g(g_), W(W_) {
        width = (uint32_t)((double)mem / (BYTES * ROWS)); if (width < 1) width = 1;
        M = width * ROWS;
        t.assign(M, B{0, 0, 0, 0});
        for (int i = 0; i < ROWS; i++) hs[i] = hseed(seed, 0x4C41534F, i);
    }
    uint32_t buckets() const { return M; }
    double bucket_bytes() const { return BYTES; }
    VG_INLINE void prefetch(uint64_t k) const {
        for (int i = 0; i < ROWS; i++) __builtin_prefetch(&t[(uint32_t)i * width + hidx(k, hs[i], width)], 1);
    }
    VG_INLINE void arrive(uint64_t k, int c, Sink&) {
        uint32_t idx[ROWS];
        // hits are checked in every row before an empty bucket is filled, so an
        // item is never stored twice (as in our other baselines)
        for (int i = 0; i < ROWS; i++) {
            idx[i] = (uint32_t)i * width + hidx(k, hs[i], width);
            B& b = t[idx[i]];
            if (b.p && b.id == k) {                                         // Case 2: hit
                b.rep = 0;
                if (b.tau != (uint16_t)c) { if (b.p < 65535) b.p++; b.tau = (uint16_t)c; }
                return;
            }
        }
        for (int i = 0; i < ROWS; i++) {
            B& b = t[idx[i]];
            if (b.p == 0) { b = B{k, 1, (uint16_t)c, 0}; return; }          // Case 1: empty
        }
        int loc = 0; uint32_t mn = 0xFFFFFFFFu;
        for (int i = 0; i < ROWS; i++) { const B& b = t[idx[i]]; if (b.p < mn) { mn = b.p; loc = (int)idx[i]; } }
        B& b = t[loc];
        if (b.tau == (uint16_t)c) return;                                   // updated in this window
        const long cur = (long)c + 1;
        if ((long)b.p * W >= (long)L * cur) return;                         // P >= alpha * currentWindow
        const int gap = (uint16_t)((uint16_t)c - b.tau);
        if (gap > b.p) {
            if (--b.p == 0) b = B{k, 1, (uint16_t)c, 0};
        }
    }
    void close(int c, Sink& out) {
        for (auto& b : t) {
            if (!b.p) continue;
            const int s = (uint16_t)((uint16_t)c - b.tau);
            if (b.p >= L && !b.rep && s >= g) { out(b.id, c, b.p); b.rep = 1; if (clear) b = B{0, 0, 0, 0}; }
        }
    }
};
