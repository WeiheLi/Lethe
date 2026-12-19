// Slot-level reference of vigil_core.v: the same hashes, field widths, scan
// schedule and conflict rule. Two modes:
//
//  hwmodel stim KEYS N W ADDR_W L G TS_W P_W CLAMP STIM.txt EXPECTED.txt
//      the first N arrivals of KEYS in W count windows: writes the testbench
//      stimulus (one slot per line: "tick valid id") and the reports the core
//      must emit, in order ("A|B id p td").
//  hwmodel score KEYS W ADDR_W L G TS_W P_W CLAMP EVENTS
//      the whole stream: scores the core's reports against the ground truth
//      (F1), to measure what the hardware schedule costs in accuracy.
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <unordered_map>
#include <vector>
#include "../../src/common.h"
#include "../../src/gt_event.h"

struct Core {
    int AW, L, G, TS, PW; uint32_t CL;
    uint32_t R, tmask, pmax;
    struct B { uint64_t id; uint32_t P, tau; uint8_t r; };
    std::vector<B> m[2];
    uint32_t cw = 0; int64_t cabs = 0;
    bool sweeping = false; uint32_t sptr = 0;
    struct Rep { char port; uint64_t id; uint32_t p, td; int64_t tdabs; };
    std::vector<Rep> reps;
    Core(int aw, int l, int g, int ts, int pw, uint32_t cl) : AW(aw), L(l), G(g), TS(ts), PW(pw), CL(cl) {
        R = 1u << AW; tmask = (uint32_t)((1ull << TS) - 1); pmax = (uint32_t)((1ull << PW) - 1);
        m[0].assign(R, B{0, 0, 0, 0}); m[1].assign(R, B{0, 0, 0, 0});
    }
    uint32_t h(uint64_t id, int row) const {
        const uint32_t fold = (uint32_t)(id >> 32) ^ (uint32_t)id;
        const uint64_t p = (uint64_t)fold * (row ? 0x85EBCA77ull : 0x9E3779B1ull);
        return (uint32_t)((p & 0xFFFFFFFFull) >> (32 - AW));
    }
    // one slot; returns false if a tick comes while the previous sweep is unfinished
    bool slot(bool tick, bool valid, uint64_t id) {
        if (tick) {
            if (sweeping) return false;
            cw = (cw + 1) & tmask; cabs++; sweeping = true; sptr = 0;
        }
        int wrow = -1; uint32_t waddr = 0;
        if (valid) {
            uint32_t a[2] = {h(id, 0), h(id, 1)};
            B b[2] = {m[0][a[0]], m[1][a[1]]};
            uint32_t s[2]; bool dm[2]; uint64_t rk[2], tk[2];
            for (int i = 0; i < 2; i++) {
                s[i] = (cw - b[i].tau) & tmask;
                dm[i] = (uint64_t)s[i] > 2ull * std::min<uint64_t>(b[i].P, (uint64_t)L);
                const bool nz = b[i].P != 0;
                rk[i] = (!nz || (b[i].r && dm[i])) ? 0 : (b[i].P >= (uint32_t)L ? ~0ull : b[i].P);
                tk[i] = nz ? s[i] : (1ull << TS);
            }
            int hit = -1;
            if (b[0].P && b[0].id == id) hit = 0; else if (b[1].P && b[1].id == id) hit = 1;
            if (hit >= 0) {
                B& x = m[hit][a[hit]];
                if (!x.r && x.P >= (uint32_t)L && s[hit] > (uint32_t)G)
                    reps.push_back({'A', x.id, x.P, (x.tau + G) & tmask, cabs - s[hit] + G});
                x.r = 0;
                if (s[hit] != 0) { x.P = (x.P + 1) & pmax; x.tau = cw; }
                wrow = hit; waddr = a[hit];
            } else {
                const int y = (rk[1] < rk[0] || (rk[1] == rk[0] && tk[1] > tk[0])) ? 1 : 0;
                B& v = m[y][a[y]];
                if (rk[y] == 0) { v = B{id, 1, cw, 0}; wrow = y; waddr = a[y]; }
                else if (rk[y] != ~0ull && dm[y]) {
                    if (v.P == 1) v = B{id, 1, cw, 0}; else v.P--;
                    wrow = y; waddr = a[y];
                }
            }
        }
        if (sweeping) {
            const int row = sptr >> AW; const uint32_t ad = sptr & (R - 1);
            if (!(wrow == row && waddr == ad)) {
                B& x = m[row][ad];
                const uint32_t ss = ((cw - 1) - x.tau) & tmask;
                const bool cur = x.tau == cw;      // touched in this window: not silent at cw - 1
                if (x.P && !cur && !x.r && x.P >= (uint32_t)L && ss >= (uint32_t)G) {
                    reps.push_back({'B', x.id, x.P, (x.tau + G) & tmask, cabs - 1});
                    x.r = 1;
                }
                if (CL && x.P && !cur && ss >= CL) x.tau = (cw - 1 - CL) & tmask;
                if (sptr == 2 * R - 1) sweeping = false;
                sptr = (sptr + 1) & (2 * R - 1);
            }
        }
        return true;
    }
};

int main(int argc, char** argv) {
    if (argc < 2) { fprintf(stderr, "usage: see the header\n"); return 1; }
    const std::string mode = argv[1];
    Stream s; s.open(argv[2]);
    int ai = 3; uint64_t N = s.n;
    if (mode == "stim") N = strtoull(argv[ai++], 0, 10);
    s.truncate(N);
    const int W = atoi(argv[ai++]);
    s.count_windows(W);
    const int AW = atoi(argv[ai++]), L = atoi(argv[ai++]), G = atoi(argv[ai++]);
    const int TS = atoi(argv[ai++]), PW = atoi(argv[ai++]); const uint32_t CL = (uint32_t)atoi(argv[ai++]);
    Core core(AW, L, G, TS, PW, CL);
    FILE* stim = mode == "stim" ? fopen(argv[ai], "w") : nullptr;
    auto slot = [&](bool tick, bool valid, uint64_t id) {
        if (stim) fprintf(stim, "%d %d %016llx\n", tick, valid, (unsigned long long)id);
        if (!core.slot(tick, valid, id)) { fprintf(stderr, "sweep does not fit in a window\n"); exit(2); }
    };
    for (int c = 0; c < W; c++) {
        const uint64_t lo = s.bounds[c], hi = s.bounds[c + 1];
        if (c > 0 && lo == hi) slot(true, false, 0);
        for (uint64_t q = lo; q < hi; q++) slot(c > 0 && q == lo, true, s.keys[q]);
    }
    slot(true, false, 0);                                   // close the last window
    for (uint32_t i = 0; i < 2 * core.R + 4; i++) slot(false, false, 0);
    if (stim) {
        fclose(stim);
        FILE* ex = fopen(argv[ai + 1], "w");
        for (auto& r : core.reps) fprintf(ex, "%c %016llx %u %u\n", r.port, (unsigned long long)r.id, r.p, r.td);
        fclose(ex);
        printf("slots written, %zu reports expected\n", core.reps.size());
        return 0;
    }
    // score
    std::vector<GtEvent> ev;
    { FILE* f = fopen(argv[ai], "rb"); GtEvent e; while (fread(&e, sizeof e, 1, f) == 1) ev.push_back(e); fclose(f); }
    std::unordered_map<uint64_t, std::pair<uint32_t, uint32_t>> by;
    for (uint32_t i = 0; i < ev.size();) { uint32_t j = i; while (j < ev.size() && ev[j].key == ev[i].key) j++; by[ev[i].key] = {i, j}; i = j; }
    std::vector<uint8_t> used(ev.size(), 0); uint64_t tp = 0;
    for (auto& r : core.reps) {
        auto it = by.find(r.id); if (it == by.end()) continue;
        for (uint32_t i = it->second.first; i < it->second.second; i++)
            if (!used[i] && ev[i].tlast < r.tdabs && r.tdabs <= ev[i].tlast + G) { used[i] = 1; tp++; break; }
    }
    const double P = core.reps.empty() ? 1 : (double)tp / core.reps.size(), Rc = (double)tp / ev.size();
    printf("buckets=%u reports=%zu events=%zu precision=%.6f recall=%.6f f1=%.6f\n",
           2 * core.R, core.reps.size(), ev.size(), P, Rc, 2 * P * Rc / (P + Rc));
    return 0;
}
