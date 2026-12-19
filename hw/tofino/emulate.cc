// Emulates vigil_t.p4 register action by register action (one pass per data
// packet, a second pass for a resubmitted one, scan packets for window c-1
// interleaved with the arrivals of window c), and checks that it emits the
// same reports as the rule (VigilTofino in src/variants.h) on the same stream,
// with the same bucket indices.
//
// emulate KEYS N W L G ROWSIZE
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <algorithm>
#include "../../src/common.h"
#include "../../src/variants.h"

struct Rep { uint64_t key; int td; int p; bool operator<(const Rep& o) const {
    return key != o.key ? key < o.key : (td != o.td ? td < o.td : p < o.p); }
    bool operator==(const Rep& o) const { return key == o.key && td == o.td && p == o.p; } };

int main(int argc, char** argv) {
    if (argc < 7) { fprintf(stderr, "usage: emulate KEYS N W L G ROWSIZE\n"); return 1; }
    Stream s; s.open(argv[1]); s.truncate(strtoull(argv[2], 0, 10));
    const int W = atoi(argv[3]), L = atoi(argv[4]), G = atoi(argv[5]);
    const uint32_t R = (uint32_t)atoi(argv[6]);
    s.count_windows(W);
    // the rule, with the same rows (memory chosen to give R buckets a row)
    VigilTofino rule((uint64_t)(R * 2 * VigilTofino::BYTES) + 1, L, G, W, 1);
    if (rule.R != R) { fprintf(stderr, "row size mismatch %u %u\n", rule.R, R); return 1; }
    Sink rs; drive(rule, s, rs);

    // registers of the P4 program
    std::vector<uint32_t> khi[2], klo[2]; std::vector<uint16_t> tau[2], cnt[2]; std::vector<uint8_t> flg[2];
    for (int r = 0; r < 2; r++) { khi[r].assign(R, 0); klo[r].assign(R, 0); tau[r].assign(R, 0xFFFF); cnt[r].assign(R, 0); flg[r].assign(R, 0); }
    std::vector<Rep> ps;
    uint64_t resubmitted = 0;
    auto scan_pkt = [&](int row, uint32_t i, uint16_t c) {
        const uint16_t t = tau[row][i]; const uint16_t sl = (uint16_t)(c - t); const uint16_t p = cnt[row][i];
        const bool due = p >= L && sl >= G + 1;
        if (due && flg[row][i] == 0) { flg[row][i] = 1; ps.push_back({((uint64_t)khi[row][i] << 32) | klo[row][i], (uint16_t)(t + G), p}); }
    };
    int c = 0; uint64_t next = s.bounds[1];
    uint32_t scan_pos = 2 * R;          // scan packets of the previous window still to send
    auto send_scans = [&](uint32_t upto) { while (scan_pos < upto) { scan_pkt(scan_pos / R, scan_pos % R, (uint16_t)c); scan_pos++; } };
    for (uint64_t q = 0; q < s.n; q++) {
        while (q == next) {
            send_scans(2 * R);          // finish the previous sweep
            c++; next = s.bounds[c + 1]; scan_pos = 0;
        }
        // interleave: the sweep of window c-1 advances in step with window c's arrivals
        if (c > 0) {
            const uint64_t lo = s.bounds[c], hi = s.bounds[c + 1];
            send_scans((uint32_t)(2.0 * R * (q - lo) / std::max<uint64_t>(1, hi - lo)));
        }
        const uint64_t k = s.keys[q];
        const uint32_t kh = (uint32_t)(k >> 32), kl = (uint32_t)k;
        const uint32_t i0 = hidx(k, rule.hs[0], R), i1 = R + hidx(k, rule.hs[1], R) - R;
        const uint32_t ii[2] = {i0, i1};
        const uint16_t cc = (uint16_t)c;
        // stage 1: keys (a bucket never holds key 0 with P > 0 in these streams)
        bool hit[2];
        for (int r = 0; r < 2; r++) hit[r] = khi[r][ii[r]] == kh && klo[r][ii[r]] == kl && cnt[r][ii[r]] != 0;
        if (hit[0]) hit[1] = false;
        // stage 2: tau
        uint16_t t[2];
        for (int r = 0; r < 2; r++) { t[r] = tau[r][ii[r]]; if (hit[r]) tau[r][ii[r]] = cc; }
        uint16_t sl[2], h[2];
        for (int r = 0; r < 2; r++) { sl[r] = (uint16_t)(cc - t[r]); h[r] = (uint16_t)((sl[r] + 1) >> 1); }
        const uint16_t snz = hit[0] ? sl[0] : sl[1];
        // stage 5: counts
        uint16_t p[2];
        for (int r = 0; r < 2; r++) { p[r] = cnt[r][ii[r]]; if (hit[r] && snz != 0) cnt[r][ii[r]]++; }
        // stage 6: flags
        uint8_t rold = 1;
        if (hit[0]) { rold = flg[0][ii[0]]; flg[0][ii[0]] = 0; }
        else if (hit[1]) { rold = flg[1][ii[1]]; flg[1][ii[1]] = 0; }
        int take = -1;
        for (int r = 0; r < 2; r++) if (hit[r] && rold == 0 && p[r] >= L && sl[r] > G) ps.push_back({k, (uint16_t)(t[r] + G), p[r]});
        if (!hit[0] && !hit[1]) {
            if (h[0] > p[0] || h[0] > L) take = 0; else if (h[1] > p[1] || h[1] > L) take = 1;   // s' > min(P, L); empty: tau = 0xFFFF
        }
        if (take >= 0) {        // second pass
            resubmitted++;
            const uint32_t i = ii[take];
            khi[take][i] = kh; klo[take][i] = kl; tau[take][i] = cc; cnt[take][i] = 1; flg[take][i] = 0;
        }
    }
    // the remaining windows: finish this sweep, then one sweep per window to the end, and the last close
    send_scans(2 * R);
    for (c = c + 1; c <= W; c++) { scan_pos = 0; send_scans(2 * R); }
    std::vector<Rep> rr; for (auto& x : rs.r) rr.push_back({x.key, x.td & 0xFFFF, x.phat});
    std::sort(rr.begin(), rr.end()); std::sort(ps.begin(), ps.end());
    printf("rule_reports=%zu p4_reports=%zu identical=%d resubmitted=%llu rule_taken=%llu\n", rr.size(), ps.size(),
           (int)(rr == ps), (unsigned long long)resubmitted, (unsigned long long)rule.taken);
    return rr == ps ? 0 : 1;
}
