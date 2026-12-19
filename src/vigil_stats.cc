// Vigil (plain buckets) with instrumentation, for the internal statistics of
// the paper: ghost occupancy, returns that find their ghost, why events are
// missed, admission at a new item's first arrival, the inputs and output of
// the full-table model (8) for the first vanishes of steady events, and the
// survival of ghosts until a late return (9).
//
// vigil_stats --stream S.keys --events E.events --mem BYTES [--seed 1 --W 400
//   --L 80 --g 8 --d 4 --rho 2 --bounds B] [--first] [--model FILE] [--survival FILE]
#include <algorithm>
#include <cmath>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include "common.h"
#include "gt_event.h"
#include "vigil.h"

struct Stats;
struct Hooks {
    Stats* S = nullptr;
    void hit(uint32_t i, uint64_t key, int c, bool ghost);
    void install(uint32_t i, uint64_t key, const VBucket& old, int c);
    void drain(uint32_t i, const VBucket& b, int c);
    void miss(uint64_t key, int c, const VBucket* b, const uint32_t* s, int d, double ry);
    void report(uint32_t i, const VBucket& b, int c);
};

struct Pending { uint32_t P; int tau; };

struct Stats {
    int L, g, d; double rho; uint32_t M;
    std::unordered_map<uint64_t, uint32_t> loc;           // item -> bucket
    std::unordered_set<uint64_t> ever;                    // items that have held a bucket
    std::unordered_map<uint64_t, Pending> pending;        // reported, not yet back
    std::unordered_set<uint64_t> ghost_taken;             // reported, ghost given away before the return
    bool track_first = false;
    std::unordered_set<uint64_t> seen;
    uint64_t first_n = 0, first_admit = 0;
    uint64_t returns = 0, returns_found = 0;
    // survival of late returns, by windows dormant D
    std::vector<uint64_t> late_n, late_found;
    // per window counters
    uint64_t installs_w = 0, misses_w = 0;
    std::unordered_set<uint64_t> missers_w;
    std::vector<double> o_t, Lam_t, nu_t;
    // model: tracked items (first event steady) -> arrivals per window until their first event
    std::unordered_map<uint64_t, std::vector<std::pair<int, uint32_t>>> alpha;
    std::unordered_map<uint64_t, int> first_tlast;
};

void Hooks::hit(uint32_t, uint64_t key, int c, bool) {
    auto it = S->pending.find(key);
    if (it != S->pending.end()) {
        S->returns++; S->returns_found++;
        const int s = c - it->second.tau;
        const int D = s - (int)std::floor(S->rho * std::min<uint32_t>(it->second.P, (uint32_t)S->L));
        if (D >= 1) { S->late_n[std::min(D, (int)S->late_n.size() - 1)]++; S->late_found[std::min(D, (int)S->late_n.size() - 1)]++; }
        S->pending.erase(it);
    }
}
void Hooks::install(uint32_t i, uint64_t key, const VBucket& old, int) {
    if (old.id || old.P) {
        auto it = S->loc.find(old.id);
        if (it != S->loc.end() && it->second == i) S->loc.erase(it);
        if (old.r) S->ghost_taken.insert(old.id);
    }
    S->loc[key] = i; S->ever.insert(key); S->installs_w++;
}
void Hooks::drain(uint32_t, const VBucket&, int) {}
void Hooks::miss(uint64_t key, int c, const VBucket*, const uint32_t*, int, double ry) {
    S->misses_w++; S->missers_w.insert(key);
    auto it = S->pending.find(key);
    if (it != S->pending.end()) {       // a return that does not find its ghost
        S->returns++;
        const int s = c - it->second.tau;
        const int D = s - (int)std::floor(S->rho * std::min<uint32_t>(it->second.P, (uint32_t)S->L));
        if (D >= 1) S->late_n[std::min(D, (int)S->late_n.size() - 1)]++;
        S->pending.erase(it);
    }
    if (S->track_first && S->seen.insert(key).second) { S->first_n++; S->first_admit += (ry == 0); }
}
void Hooks::report(uint32_t, const VBucket& b, int) {
    S->pending[b.id] = Pending{b.P, (int)b.tau};
    S->ghost_taken.erase(b.id);
}

int main(int argc, char** argv) {
    std::string stream, events, bounds, modelf, survf, ghostf;
    uint64_t mem = 262144, seed = 1;
    int W = 400, L = 80, g = 8, d = 2; double rho = 2.0; bool first = false;
    for (int i = 1; i < argc; i++) {
        std::string k = argv[i];
        if (k == "--stream") stream = argv[++i];
        else if (k == "--events") events = argv[++i];
        else if (k == "--bounds") bounds = argv[++i];
        else if (k == "--model") modelf = argv[++i];
        else if (k == "--survival") survf = argv[++i];
        else if (k == "--ghosts") ghostf = argv[++i];
        else if (k == "--mem") mem = strtoull(argv[++i], 0, 10);
        else if (k == "--seed") seed = strtoull(argv[++i], 0, 10);
        else if (k == "--W") W = atoi(argv[++i]);
        else if (k == "--L") L = atoi(argv[++i]);
        else if (k == "--g") g = atoi(argv[++i]);
        else if (k == "--d") d = atoi(argv[++i]);
        else if (k == "--rho") rho = atof(argv[++i]);
        else if (k == "--first") first = true;
        else { fprintf(stderr, "unknown %s\n", k.c_str()); return 1; }
    }
    Stream s; s.open(stream);
    if (!bounds.empty()) s.time_windows(bounds); else s.count_windows(W);
    W = s.W;
    std::vector<GtEvent> ev;
    { FILE* f = fopen(events.c_str(), "rb"); GtEvent e; while (fread(&e, sizeof e, 1, f) == 1) ev.push_back(e); fclose(f); }

    VigilOpt o; o.d = d; o.rho = rho; o.L = L; o.g = g; o.W = W; o.seed = seed;
    VigilT<PlainStore, Hooks> v(mem, o);
    Stats S; S.L = L; S.g = g; S.d = d; S.rho = rho; S.M = v.M; S.track_first = first;
    S.late_n.assign(64, 0); S.late_found.assign(64, 0);
    v.hk.S = &S;
    // events by window of t_last, and the items tracked for the model
    std::vector<std::vector<uint32_t>> by_tl(W);
    for (uint32_t i = 0; i < ev.size(); i++) {
        by_tl[ev[i].tlast].push_back(i);
        if (ev[i].first && ev[i].steady) { S.alpha[ev[i].key]; S.first_tlast[ev[i].key] = ev[i].tlast; }
    }
    // state of each event's item at the end of its t_last: 0 holds an established unreported entry,
    // 1 holds a climber, 2 holds nothing and never held a bucket, 3 holds nothing, ghost given away,
    // 4 holds nothing otherwise (drained or lost)
    std::vector<uint8_t> state(ev.size(), 0);
    double ghost_frac = 0, ghost_never = 0;
    std::vector<double> ghost_w;
    Sink out;
    std::vector<int> cur_win_alpha;
    auto close = [&](int c) {
        for (uint32_t i : by_tl[c]) {
            const uint64_t f = ev[i].key;
            auto it = S.loc.find(f);
            if (it != S.loc.end()) {
                const VBucket b = v.st.get(it->second);
                state[i] = (b.P >= (uint32_t)L && !b.r) ? 0 : 1;
            } else if (!S.ever.count(f)) state[i] = 2;
            else if (S.ghost_taken.count(f)) state[i] = 3;
            else state[i] = 4;
        }
        // full-table model inputs for window c
        uint64_t free_b = 0;
        for (uint32_t i = 0; i < v.M; i++) {
            const VBucket b = v.st.get(i);
            const uint32_t sl = v.sil(b, c);
            if (b.P == 0 || (b.r && v.dormant(b, sl))) free_b++;
        }
        S.o_t.push_back((double)(S.installs_w + free_b) / v.M);
        S.Lam_t.push_back((double)d * S.misses_w / v.M);
        S.nu_t.push_back((double)S.missers_w.size());
        S.installs_w = 0; S.misses_w = 0; S.missers_w.clear();
        v.close(c, out);
        uint64_t gh = 0, ghn = 0;
        for (uint32_t i = 0; i < v.M; i++) {
            const VBucket b = v.st.get(i);
            if (b.P && b.r) {
                gh++;
                // the ghost's event is (id, tau); does the item ever return?
                auto lo = std::lower_bound(ev.begin(), ev.end(), b.id, [](const GtEvent& e, uint64_t k) { return e.key < k; });
                for (auto e = lo; e != ev.end() && e->key == b.id; ++e)
                    if ((uint32_t)e->tlast == b.tau) { ghn += !e->returns; break; }
            }
        }
        ghost_frac += (double)gh / v.M; ghost_never += (double)ghn / v.M; ghost_w.push_back((double)gh / v.M);
    };
    int c = 0; uint64_t next = s.bounds[1];
    for (uint64_t q = 0; q < s.n; q++) {
        while (q == next) { close(c); c++; next = s.bounds[c + 1]; }
        const uint64_t f = s.keys[q];
        auto a = S.alpha.find(f);
        if (a != S.alpha.end() && c <= S.first_tlast[f]) {
            auto& vv = a->second;
            if (vv.empty() || vv.back().first != c) vv.push_back({c, 1}); else vv.back().second++;
        }
        v.arrive(f, c, out);
    }
    for (; c < W; c++) close(c);

    // matching
    std::vector<uint8_t> used(ev.size(), 0);
    {
        std::unordered_map<uint64_t, std::pair<uint32_t, uint32_t>> by;
        for (uint32_t i = 0; i < ev.size();) { uint32_t j = i; while (j < ev.size() && ev[j].key == ev[i].key) j++; by[ev[i].key] = {i, j}; i = j; }
        for (const Report& r : out.r) {
            auto it = by.find(r.key); if (it == by.end()) continue;
            for (uint32_t i = it->second.first; i < it->second.second; i++)
                if (!used[i] && ev[i].tlast < r.td && r.td <= ev[i].tlast + g) { used[i] = 1; break; }
        }
    }
    uint64_t tp = 0, missed = 0, ms[5] = {0, 0, 0, 0, 0};
    for (size_t i = 0; i < ev.size(); i++) { if (used[i]) tp++; else { missed++; ms[state[i]]++; } }

    // model (9) for the first vanishes of steady events, measured against the run
    double pred0 = 0, pred = 0, meas = 0, pred_late = 0, meas_late = 0; uint64_t nm = 0, nml = 0;
    FILE* mf = modelf.empty() ? nullptr : fopen(modelf.c_str(), "w");
    if (mf) fprintf(mf, "key P first_window predicted missed\n");
    for (size_t i = 0; i < ev.size(); i++) {
        if (!(ev[i].first && ev[i].steady)) continue;
        const auto& vv = S.alpha[ev[i].key];
        const int P = ev[i].P, n = std::min<int>(P - L + 1, (int)vv.size());
        double pm0 = 1;                       // (9): not admitted in the first P-L+1 windows, no drains
        for (int j = 0; j < n; j++) {
            const int t = vv[j].first; const double a = vv[j].second;
            const double eta = 1 - std::pow(1 - S.o_t[t] * a / (a + S.Lam_t[t]), d);
            pm0 *= 1 - eta;
        }
        // with drains (Appendix E): a stored climber whose next gap exceeds rho times
        // its count returns to the unstored state; a miss if unstored or below L at t_last
        std::vector<double> st(P + 2, 0.0); double un = 1;   // st[k]: stored with count k
        for (size_t j = 0; j < vv.size(); j++) {
            const int t = vv[j].first; const double a = vv[j].second;
            if (j > 0) {
                const int gap = t - vv[j - 1].first;
                for (int k = 1; k < L && k <= P; k++) if (st[k] > 0 && gap > rho * k) { un += st[k]; st[k] = 0; }
            }
            std::vector<double> nx(P + 2, 0.0);
            for (int k = 1; k <= P; k++) nx[std::min(k + 1, P + 1)] += st[k];
            const double eta = 1 - std::pow(1 - S.o_t[t] * a / (a + S.Lam_t[t]), d);
            nx[1] += un * eta; un *= 1 - eta;
            st.swap(nx);
        }
        double pm = un; for (int k = 1; k < L && k <= P + 1; k++) pm += st[k];
        pred0 += pm0;
        pred += pm; meas += !used[i]; nm++;
        if (!vv.empty() && vv[0].first > 50) { pred_late += pm; meas_late += !used[i]; nml++; }
        if (mf) fprintf(mf, "%llu %d %d %.6f %d\n", (unsigned long long)ev[i].key, P, vv.empty() ? -1 : vv[0].first, pm, !used[i]);
    }
    if (mf) fclose(mf);
    std::vector<double> nu = S.nu_t; std::sort(nu.begin(), nu.end());
    const double nu_med = nu.empty() ? 0 : nu[nu.size() / 2];
    const double kappa = d * nu_med / v.M;
    if (!ghostf.empty()) { FILE* gf = fopen(ghostf.c_str(), "w"); for (size_t w = 0; w < ghost_w.size(); w++) fprintf(gf, "%zu %.5f\n", w, ghost_w[w]); fclose(gf); }
    if (!survf.empty()) {
        FILE* sf = fopen(survf.c_str(), "w");
        fprintf(sf, "D returns found kappa=%.4f\n", kappa);
        for (size_t D = 1; D < S.late_n.size(); D++) if (S.late_n[D]) fprintf(sf, "%zu %llu %llu\n", D, (unsigned long long)S.late_n[D], (unsigned long long)S.late_found[D]);
        fclose(sf);
    }
    auto R = [](double x, double y) { return y ? x / y : 0.0; };
    printf("mem=%llu seed=%llu buckets=%u events=%zu tp=%llu recall=%.6f missed=%llu "
           "miss_est_unreported=%.4f miss_climber=%.4f miss_never_bucket=%.4f miss_ghost_lost=%.4f miss_other=%.4f "
           "ghost_occupancy=%.4f ghost_never_return=%.4f returns=%llu returns_found=%.5f "
           "first_arrivals=%llu first_admitted=%.5f model_n=%llu model_pred=%.4f model_meas=%.4f "
           "model_pred_nodrain=%.4f model_late_n=%llu model_late_pred=%.4f model_late_meas=%.4f nu_median=%.0f kappa=%.4f\n",
           (unsigned long long)mem, (unsigned long long)seed, v.M, ev.size(), (unsigned long long)tp, R(tp, ev.size()),
           (unsigned long long)missed, R(ms[0], missed), R(ms[1], missed), R(ms[2], missed), R(ms[3], missed), R(ms[4], missed),
           ghost_frac / W, ghost_never / W, (unsigned long long)S.returns, R(S.returns_found, S.returns),
           (unsigned long long)S.first_n, R(S.first_admit, S.first_n), (unsigned long long)nm, R(pred, nm), R(meas, nm), R(pred0, nm),
           (unsigned long long)nml, R(pred_late, nml), R(meas_late, nml), nu_med, kappa);
    return 0;
}
