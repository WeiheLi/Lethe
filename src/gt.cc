// Ground truth: every vanish event (Def. 2.3) of a stream, and the stream's
// statistics (Table 1).
//
// gt STREAM.keys W L g OUT.events [--bounds B] [--limit N] [--stats]
//
// OUT.events is a flat array of GtEvent. An event (f, t_last) has persistence
// P = P_f(t_last); it is steady if f arrived in at least L windows with no gap
// above g up to t_last, first if it is f's first event, and returns if f
// arrives again later in the stream.
#include <algorithm>
#include <cstdio>
#include <cstring>
#include <string>
#include "common.h"
#include "gt_event.h"

struct ItemTable {   // open addressing, keys != 0 (key 0 is remapped)
    std::vector<uint64_t> k;
    std::vector<uint32_t> P, run;
    std::vector<int32_t> last;
    std::vector<uint16_t> nev;
    uint64_t cap = 0, n = 0;
    void init(uint64_t c) {
        cap = c; n = 0;
        k.assign(cap, 0); P.assign(cap, 0); run.assign(cap, 0); last.assign(cap, -1); nev.assign(cap, 0);
    }
    uint64_t slot(uint64_t key) const {
        uint64_t i = mix64(key) & (cap - 1);
        while (k[i] && k[i] != key) i = (i + 1) & (cap - 1);
        return i;
    }
    void grow() {
        ItemTable o; o.init(cap * 2);
        for (uint64_t i = 0; i < cap; i++) if (k[i]) {
            uint64_t j = o.slot(k[i]);
            o.k[j] = k[i]; o.P[j] = P[i]; o.run[j] = run[i]; o.last[j] = last[i]; o.nev[j] = nev[i];
        }
        o.n = n; *this = std::move(o);
    }
};

static inline uint64_t remap0(uint64_t x) { return x ? x : 0xFFFFFFFFFFFFFFFFULL; }

int main(int argc, char** argv) {
    if (argc < 6) {
        fprintf(stderr, "usage: gt STREAM.keys W L g OUT.events [--bounds B] [--limit N]\n");
        return 1;
    }
    Stream s; s.open(argv[1]);
    int W = atoi(argv[2]); const int L = atoi(argv[3]), g = atoi(argv[4]);
    std::string out = argv[5], bounds, silfile;
    uint64_t limit = 0;
    for (int i = 6; i < argc; i++) {
        std::string a = argv[i];
        if (a == "--bounds") bounds = argv[++i];
        else if (a == "--limit") limit = strtoull(argv[++i], 0, 10);
        else if (a == "--silences") silfile = argv[++i];
    }
    s.truncate(limit);
    if (!bounds.empty()) s.time_windows(bounds); else s.count_windows(W);
    W = s.W;

    ItemTable it; it.init(1u << 22);
    std::vector<GtEvent> ev;
    // silences of established items: windows without an arrival between two arrivals
    // (index = length), and those cut off by the end of the stream
    std::vector<uint64_t> sil(W + 1, 0), silcut(W + 1, 0);
    int c = 0; uint64_t next = s.bounds[1];
    for (uint64_t q = 0; q < s.n; q++) {
        while (q == next) { c++; next = s.bounds[c + 1]; }
        const uint64_t key = remap0(s.keys[q]);
        uint64_t i = it.slot(key);
        if (!it.k[i]) {
            it.k[i] = key; it.n++;
            if (it.n * 2 > it.cap) { it.grow(); i = it.slot(key); }
        }
        if (it.last[i] == c) continue;
        if (it.last[i] >= 0 && it.P[i] >= (uint32_t)L && c - it.last[i] > 1) sil[c - it.last[i] - 1]++;
        if (it.last[i] >= 0 && c - it.last[i] > g) {
            if (it.P[i] >= (uint32_t)L) {
                ev.push_back(GtEvent{s.keys[q], it.last[i], (int32_t)it.P[i], (uint8_t)(it.run[i] >= (uint32_t)L),
                                     (uint8_t)(it.nev[i] == 0), 1, 0, c - it.last[i]});
                it.nev[i]++;
            }
            it.run[i] = 0;
        }
        it.run[i]++; it.P[i]++; it.last[i] = c;
    }
    uint64_t established = 0;
    for (uint64_t i = 0; i < it.cap; i++) {
        if (!it.k[i]) continue;
        if (it.P[i] >= (uint32_t)L) {
            established++;
            if (it.last[i] < W - 1) silcut[W - 1 - it.last[i]]++;
            if (it.last[i] <= W - 1 - g)
                ev.push_back(GtEvent{it.k[i] == 0xFFFFFFFFFFFFFFFFULL ? 0 : it.k[i], it.last[i], (int32_t)it.P[i],
                                     (uint8_t)(it.run[i] >= (uint32_t)L), (uint8_t)(it.nev[i] == 0), 0, 0, -1});
        }
    }
    std::sort(ev.begin(), ev.end(), [](const GtEvent& a, const GtEvent& b) {
        return a.key != b.key ? a.key < b.key : a.tlast < b.tlast;
    });
    if (!silfile.empty()) {
        FILE* sf = fopen(silfile.c_str(), "w");
        fprintf(sf, "length completed cut\n");
        for (int l = 1; l <= W; l++) if (sil[l] || silcut[l]) fprintf(sf, "%d %llu %llu\n", l, (unsigned long long)sil[l], (unsigned long long)silcut[l]);
        fclose(sf);
    }
    FILE* f = fopen(out.c_str(), "wb");
    fwrite(ev.data(), sizeof(GtEvent), ev.size(), f); fclose(f);
    uint64_t steady = 0, first = 0, ret = 0;
    for (auto& e : ev) { steady += e.steady; first += e.first; ret += e.returns; }
    printf("arrivals=%llu items=%llu W=%d L=%d g=%d established=%llu events=%zu steady=%llu first=%llu "
           "returns=%llu exact_MB=%.1f\n",
           (unsigned long long)s.n, (unsigned long long)it.n, W, L, g, (unsigned long long)established, ev.size(),
           (unsigned long long)steady, (unsigned long long)first, (unsigned long long)ret,
           it.n * 12.0 / 0.8 / 1e6);
    return 0;
}
