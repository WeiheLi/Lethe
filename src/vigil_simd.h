// Vigil with a vectorized table miss (AVX-512VL): the same rule and the same
// reports as Vigil (vigil.h) at its default options and d = 4, on the same
// 13-byte buckets. The four candidates are compared and ranked in one pass of
// 256-bit vector instructions instead of a loop with branches, and the bucket
// indices computed for the prefetch are kept in a small ring so that an
// arrival does not hash its key twice. The window-end scan is the scalar one.
#pragma once
#include <immintrin.h>
#include "vigil.h"
#define VG_SIMD __attribute__((target("avx2,avx512f,avx512vl,avx512dq"), always_inline)) inline

class VigilSIMD {
public:
    static constexpr int D = 4;
    using B = PlainStore::B;
    VigilOpt o;
    std::vector<B> t;
    uint32_t M = 0, R = 0;
    uint64_t hs[D];
    uint64_t rnum = 2, rden = 1;
    uint64_t installs = 0, drains = 0, skips = 0;
    // indices computed by prefetch(), consumed in order by arrive()
    static constexpr int RING = 16;
    uint64_t rk[RING]; uint32_t ri[RING][D]; unsigned rh = 0, rt = 0;

    VigilSIMD(uint64_t mem_bytes, const VigilOpt& opt) : o(opt) {
        if (o.d != D || o.no_ladder || o.aging || o.grace || o.decay_scan || o.release_now || o.no_identity ||
            o.hold || o.cap || o.drain_any) {   // the SIMD path implements the uncapped rule only (--no-cap)
            fprintf(stderr, "vigilsimd: only d=4 and the default rule\n"); exit(1);
        }
        rden = 1000; rnum = (uint64_t)llround(o.rho * 1000.0);
        while (rden > 1 && rnum % 10 == 0 && rden % 10 == 0) { rnum /= 10; rden /= 10; }
        M = (uint32_t)(mem_bytes / 13); if (M < (uint32_t)D) M = D;
        M -= M % D; R = M / D;
        t.assign((size_t)M + 1, B{0, 0, 0, 0});      // one spare bucket: 8-byte loads stay inside
        for (int i = 0; i < D; i++) hs[i] = hseed(o.seed, 0x5649474C, i);   // the same hashes as Vigil
    }
    uint32_t buckets() const { return M; }
    double bucket_bytes() const { return 13; }

    VG_INLINE void indices(uint64_t key, uint32_t* idx) const {
        for (int i = 0; i < D; i++) idx[i] = (uint32_t)i * R + hidx(key, hs[i], R);
    }
    VG_INLINE void prefetch(uint64_t key) {
        uint32_t* idx = ri[rh % RING]; rk[rh % RING] = key; rh++;
        indices(key, idx);
        for (int i = 0; i < D; i++) __builtin_prefetch(&t[idx[i]], 1);
    }

    VG_SIMD void arrive(uint64_t key, int c, Sink& out) {
        uint32_t own[D]; const uint32_t* idx;
        if (rt != rh && rk[rt % RING] == key) { idx = ri[rt % RING]; rt++; }
        else { indices(key, own); idx = own; }
        const uint8_t* base = (const uint8_t*)t.data();
        // 64-bit loads straight into vector lanes (no store and reload): the key, then P (16), tau (16),
        // r (8) and 3 bytes beyond
        uint64_t k0, k1, k2, k3, m0, m1, m2, m3;
        const uint8_t* p0 = base + (size_t)idx[0] * 13; const uint8_t* p1 = base + (size_t)idx[1] * 13;
        const uint8_t* p2 = base + (size_t)idx[2] * 13; const uint8_t* p3 = base + (size_t)idx[3] * 13;
        memcpy(&k0, p0, 8); memcpy(&k1, p1, 8); memcpy(&k2, p2, 8); memcpy(&k3, p3, 8);
        memcpy(&m0, p0 + 8, 8); memcpy(&m1, p1 + 8, 8); memcpy(&m2, p2 + 8, 8); memcpy(&m3, p3 + 8, 8);
        const __m256i K = _mm256_set_epi64x((long long)k3, (long long)k2, (long long)k1, (long long)k0);
        const __m256i Mt = _mm256_set_epi64x((long long)m3, (long long)m2, (long long)m1, (long long)m0);
        const __m256i m16 = _mm256_set1_epi64x(0xFFFF);
        const __m256i P = _mm256_and_si256(Mt, m16);
        const __m256i tau = _mm256_and_si256(_mm256_srli_epi64(Mt, 16), m16);
        const __m256i r = _mm256_and_si256(_mm256_srli_epi64(Mt, 32), _mm256_set1_epi64x(0xFF));
        const __mmask8 used = _mm256_cmpneq_epu64_mask(P, _mm256_setzero_si256());
        const __mmask8 hit = _mm256_mask_cmpeq_epu64_mask(used, K, _mm256_set1_epi64x((long long)key));
        if (hit) {                                                       // 1a-1c, scalar
            const int i = __builtin_ctz(hit);
            B& x = t[idx[i]];
            const uint32_t s = ((uint32_t)c - x.tau) & 0xFFFF;
            if (!x.r && x.P >= (uint32_t)o.L && s > (uint32_t)o.g) out(x.id, c - (int)s + o.g, (int)x.P);
            x.r = 0;
            if (s != 0) { x.P++; x.tau = (uint16_t)c; }
            return;
        }
        // table miss: key = rank << 32 | (used ? 0xFFFFFFFF - s : 0); least key wins, first lane on ties
        const __m256i s = _mm256_and_si256(_mm256_sub_epi64(_mm256_set1_epi64x(c), tau), m16);
        const __mmask8 dorm = _mm256_cmpgt_epu64_mask(_mm256_mul_epu32(s, _mm256_set1_epi64x((long long)rden)),
                                                      _mm256_mul_epu32(P, _mm256_set1_epi64x((long long)rnum)));
        const __mmask8 rep = _mm256_cmpneq_epu64_mask(r, _mm256_setzero_si256());
        const __mmask8 est = _mm256_cmpge_epu64_mask(P, _mm256_set1_epi64x(o.L));
        const __mmask8 zero = (__mmask8)(~used | (rep & dorm));             // empty, or a dormant ghost
        const __mmask8 prot = (__mmask8)((rep & ~dorm) | (est & ~rep)) & ~zero;
        __m256i rank = _mm256_mask_mov_epi64(P, prot, _mm256_set1_epi64x(o.W + 1));
        rank = _mm256_mask_mov_epi64(rank, zero, _mm256_setzero_si256());
        const __m256i low = _mm256_maskz_sub_epi64(used, _mm256_set1_epi64x(0xFFFFFFFFll), s);
        const __m256i kv = _mm256_or_si256(_mm256_slli_epi64(rank, 32), low);
        __m256i mn = _mm256_min_epu64(kv, _mm256_permutex_epi64(kv, 0x4E));
        mn = _mm256_min_epu64(mn, _mm256_permutex_epi64(mn, 0xB1));
        const int y = __builtin_ctz(_mm256_cmpeq_epu64_mask(kv, mn));
        const uint32_t ry = (uint32_t)(_mm256_extract_epi64(mn, 0) >> 32);
        B& v = t[idx[y]];
        if (ry == 0) { v = B{key, 1, (uint16_t)c, 0}; installs++; return; }   // 2
        if (!v.r && v.P < (uint32_t)o.L && ((dorm >> y) & 1)) {             // 3b
            drains++;
            if (--v.P == 0) { v = B{key, 1, (uint16_t)c, 0}; installs++; }
            return;
        }
        skips++;                                                             // 3a
    }

    void close(int c, Sink& out) {
        for (uint32_t i = 0; i < M; i++) {
            B& b = t[i];
            if (!b.P || b.r || b.P < (uint32_t)o.L) continue;
            const uint32_t s = ((uint32_t)c - b.tau) & 0xFFFF;
            if (s >= (uint32_t)o.g) { out(b.id, c, (int)b.P); b.r = 1; }
        }
    }
};

// The update loop of drive() (common.h) compiled for the same target, so that arrive() inlines into it.
__attribute__((target("avx2,avx512f,avx512vl,avx512dq")))
static void drive_simd(VigilSIMD& m, const Stream& s, Sink& out, std::vector<double>* pass = nullptr, int ahead = 8) {
    const uint64_t* k = s.keys;
    int c = 0;
    uint64_t next = s.bounds[1];
    const uint64_t n = s.n;
    for (uint64_t q = 0; q < n; q++) {
        while (q == next) { close_timed(m, c, out, pass); c++; next = s.bounds[c + 1]; }
        if (q + ahead < n) m.prefetch(k[q + ahead]);
        m.arrive(k[q], c, out);
    }
    for (; c < s.W; c++) close_timed(m, c, out, pass);
}
