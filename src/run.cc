// One method, one configuration, one pass over a stream; scores its reports
// against the ground truth and prints one line of key=value fields.
//
// run --stream S.keys --events E.events --method M --mem BYTES [options]
//   --W 400 --L 80 --g 8 --seed 1 --d 4 --rho 2 --bounds B --limit N
//   --hold H (timeout table / filter+table: hold factor; Vigil: fixed hold)
//   --split 0.4 --thr 40 (filter+table)  --hold 32 --csplit 0.1 --age 0 (cache)  --distinct N (exact)
//   Vigil variants: --no-ladder --aging --grace G --decay-scan --release-now
//                   --no-identity --no-cap --drain-any
//   --matches FILE  write one byte per ground-truth event: 1 if matched
//   --reports FILE  write the reports (key, td, phat)
// methods: vigil vigilb vigilt vigilcl pandora stable hyper bloom timeout filter onoff cache exact exactwheel
#include <algorithm>
#include <chrono>
#include <string>
#include <unordered_map>
#include "baselines.h"
#include "common.h"
#include "gt_event.h"
#include "vigil.h"
#include "vigil_simd.h"
#include "variants.h"

struct Args {
    std::string stream, events, method = "vigil", bounds, matches, reports;
    uint64_t mem = 262144, seed = 1, limit = 0, distinct = 0;
    int W = 400, L = 80, g = 8, d = 2, thr = -1, frows = 2;
    double rho = 2.0, hold = 0, split = 0.4, csplit = 0.1, cinit = 1.0; int age = 0;
    bool passtimes = false, clear = false;
    VigilOpt vo;
};

static Args parse(int argc, char** argv) {
    Args a;
    for (int i = 1; i < argc; i++) {
        std::string k = argv[i];
        auto nx = [&]() -> const char* { if (i + 1 >= argc) { fprintf(stderr, "missing value for %s\n", k.c_str()); exit(1); } return argv[++i]; };
        if (k == "--stream") a.stream = nx();
        else if (k == "--events") a.events = nx();
        else if (k == "--method") a.method = nx();
        else if (k == "--bounds") a.bounds = nx();
        else if (k == "--matches") a.matches = nx();
        else if (k == "--reports") a.reports = nx();
        else if (k == "--mem") a.mem = strtoull(nx(), 0, 10);
        else if (k == "--seed") a.seed = strtoull(nx(), 0, 10);
        else if (k == "--limit") a.limit = strtoull(nx(), 0, 10);
        else if (k == "--distinct") a.distinct = strtoull(nx(), 0, 10);
        else if (k == "--W") a.W = atoi(nx());
        else if (k == "--L") a.L = atoi(nx());
        else if (k == "--g") a.g = atoi(nx());
        else if (k == "--d") a.d = atoi(nx());
        else if (k == "--thr") a.thr = atoi(nx());
        else if (k == "--frows") a.frows = atoi(nx());
        else if (k == "--rho") a.rho = atof(nx());
        else if (k == "--hold") a.hold = atof(nx());
        else if (k == "--split") a.split = atof(nx());
        else if (k == "--csplit") a.csplit = atof(nx());
        else if (k == "--age") a.age = atoi(nx());
        else if (k == "--cinit") a.cinit = atof(nx());
        else if (k == "--passtimes") a.passtimes = true;
        else if (k == "--clear") a.clear = true;
        else if (k == "--no-ladder") a.vo.no_ladder = true;
        else if (k == "--aging") a.vo.aging = true;
        else if (k == "--grace") a.vo.grace = atoi(nx());
        else if (k == "--decay-scan") a.vo.decay_scan = true;
        else if (k == "--release-now") a.vo.release_now = true;
        else if (k == "--no-identity") a.vo.no_identity = true;
        else if (k == "--cap") a.vo.cap = true;
        else if (k == "--no-cap") a.vo.cap = false;
        else if (k == "--drain-any") a.vo.drain_any = true;
        else { fprintf(stderr, "unknown option %s\n", k.c_str()); exit(1); }
    }
    if (a.stream.empty() || a.events.empty()) { fprintf(stderr, "need --stream and --events\n"); exit(1); }
    return a;
}

static std::vector<double>* g_pass = nullptr;
template <class M>
static double timed(M& m, const Stream& s, Sink& out) {
    auto t0 = std::chrono::steady_clock::now();
    drive(m, s, out, g_pass);
    auto t1 = std::chrono::steady_clock::now();
    return std::chrono::duration<double>(t1 - t0).count();
}

static uint64_t count_distinct(const Stream& s) {
    std::vector<uint64_t> k(s.keys, s.keys + s.n);
    std::sort(k.begin(), k.end());
    return (uint64_t)(std::unique(k.begin(), k.end()) - k.begin());
}

int main(int argc, char** argv) {
    Args a = parse(argc, argv);
    Stream s; s.open(a.stream); s.truncate(a.limit);
    if (!a.bounds.empty()) s.time_windows(a.bounds); else s.count_windows(a.W);
    a.W = s.W;

    std::vector<GtEvent> ev;
    {
        FILE* f = fopen(a.events.c_str(), "rb");
        if (!f) { fprintf(stderr, "cannot open %s\n", a.events.c_str()); return 1; }
        GtEvent e; while (fread(&e, sizeof e, 1, f) == 1) ev.push_back(e);
        fclose(f);
    }

    VigilOpt vo = a.vo; vo.d = a.d; vo.rho = a.rho; vo.L = a.L; vo.g = a.g; vo.W = a.W; vo.seed = a.seed;
    if (a.method == "vigil" || a.method == "vigilb") vo.hold = (int)a.hold;
    Sink out; out.r.reserve(1 << 16);
    std::vector<double> pass;
    if (a.passtimes) { g_pass = &pass; out.timing = true; }
    double secs = 0, bb = 0; uint64_t buckets = 0, extra = 0;
    const std::string& m = a.method;
    if (m == "vigil") { Vigil x(a.mem, vo); secs = timed(x, s, out); buckets = x.buckets(); bb = x.bucket_bytes(); extra = x.installs; }
    else if (m == "vigilsimd") { VigilSIMD x(a.mem, vo); auto t0 = std::chrono::steady_clock::now(); drive_simd(x, s, out, g_pass);
                                 secs = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count(); buckets = x.buckets(); bb = 13; extra = x.installs; }
    else if (m == "vigilb") { VigilB x(a.mem, vo); secs = timed(x, s, out); buckets = x.buckets(); bb = x.bucket_bytes(); extra = x.installs; }
    else if (m == "vigilt") { VigilTofino x(a.mem, a.L, a.g, a.W, a.seed); secs = timed(x, s, out); buckets = x.buckets(); bb = x.bucket_bytes(); extra = x.taken; }
    else if (m == "vigilcl") { VigilCL x(a.mem, a.L, a.g, a.W, a.rho, a.seed); secs = timed(x, s, out); buckets = x.buckets(); bb = x.bucket_bytes(); }
    else if (m == "onoff") { OnOffScan x(a.mem, a.L, a.g, a.seed); x.clear = a.clear; secs = timed(x, s, out); buckets = x.buckets(); bb = x.bucket_bytes(); }
    else if (m == "cache") { CacheTinyLFU x(a.mem, a.d, a.L, a.g, a.hold > 0 ? (int)a.hold : 32, a.seed, a.csplit, a.age); x.init = a.cinit; secs = timed(x, s, out); buckets = x.buckets(); bb = 13; }
    else if (m == "pandora") { PandoraScan x(a.mem, a.L, a.g, a.seed, 1.0, a.d); x.clear = a.clear; secs = timed(x, s, out); buckets = x.buckets(); bb = x.bucket_bytes(); }
    else if (m == "stable") { StableScan x(a.mem, a.L, a.g, a.seed, a.d); x.clear = a.clear; secs = timed(x, s, out); buckets = x.buckets(); bb = x.bucket_bytes(); }
    else if (m == "hyper") { HyperScan x(a.mem, a.L, a.g, a.seed); x.clear = a.clear; secs = timed(x, s, out); buckets = x.buckets(); bb = x.bucket_bytes(); }
    else if (m == "bloom") { PersistentBloom x(a.mem, a.L, a.g, a.seed, a.d); x.pan.clear = a.clear; secs = timed(x, s, out); buckets = x.buckets(); bb = x.bucket_bytes(); }
    else if (m == "timeout") { TimeoutTable x(a.mem, a.d, a.L, a.g, a.clear ? 0.0 : (a.hold > 0 ? a.hold : 2.0), a.seed); secs = timed(x, s, out); buckets = x.buckets(); bb = 13; }
    else if (m == "adaptive") { AdaptiveTimeout x(a.mem, a.d, a.L, a.g, a.hold > 0 ? a.hold : 4.0, a.seed); secs = timed(x, s, out); buckets = x.buckets(); bb = x.bucket_bytes(); }
    else if (m == "filter") { FilterTable x(a.mem, a.d, a.L, a.g, a.clear ? 0.0 : (a.hold > 0 ? a.hold : 2.0), a.seed, a.split, a.thr, a.frows); secs = timed(x, s, out); buckets = x.buckets(); bb = 13; }
    else if (m == "exact" || m == "exactwheel") {
        const uint64_t dist = a.distinct ? a.distinct : count_distinct(s);
        ExactTable x(dist, a.L, a.g, m == "exactwheel", a.seed);
        secs = timed(x, s, out); buckets = x.buckets(); bb = 12; extra = x.bytes() + x.wheel_bytes();
    } else { fprintf(stderr, "unknown method %s\n", m.c_str()); return 1; }

    // ---- matching (Def. 2.4): report (f, td) matches event (f, tl) if tl < td <= tl + g, one to one
    std::unordered_map<uint64_t, std::pair<uint32_t, uint32_t>> by;   // key -> [begin, end) in ev (sorted by key, tlast)
    by.reserve(ev.size() * 2);
    for (uint32_t i = 0; i < ev.size();) {
        uint32_t j = i; while (j < ev.size() && ev[j].key == ev[i].key) j++;
        by[ev[i].key] = {i, j}; i = j;
    }
    std::vector<uint8_t> used(ev.size(), 0);
    uint64_t tp = 0, early = 0; double aae = 0;
    for (const Report& r : out.r) {
        auto it = by.find(r.key); if (it == by.end()) continue;
        for (uint32_t i = it->second.first; i < it->second.second; i++) {
            const GtEvent& e = ev[i];
            if (!used[i] && e.tlast < r.td && r.td <= e.tlast + a.g) {
                used[i] = 1; tp++; early += r.td < e.tlast + a.g; aae += std::abs((double)r.phat - e.P); break;
            }
        }
    }
    uint64_t n_st = 0, m_st = 0, n_first = 0, m_first = 0;
    for (size_t i = 0; i < ev.size(); i++) {
        n_st += ev[i].steady; m_st += ev[i].steady && used[i];
        n_first += ev[i].first; m_first += ev[i].first && used[i];
    }
    const double P = out.r.empty() ? 1.0 : (double)tp / out.r.size();
    const double R = ev.empty() ? 0.0 : (double)tp / ev.size();
    const double F = (P + R) > 0 ? 2 * P * R / (P + R) : 0.0;
    auto ratio = [](uint64_t x, uint64_t y) { return y ? (double)x / y : 0.0; };
    printf("method=%s mem=%llu seed=%llu W=%d L=%d g=%d d=%d rho=%g reports=%zu events=%zu tp=%llu "
           "precision=%.6f recall=%.6f f1=%.6f aae=%.4f recall_steady=%.6f recall_sparse=%.6f "
           "recall_first=%.6f recall_repeat=%.6f early=%.6f buckets=%llu bucket_bytes=%g mops=%.3f secs=%.3f extra=%llu\n",
           m.c_str(), (unsigned long long)a.mem, (unsigned long long)a.seed, a.W, a.L, a.g, a.d, a.rho,
           out.r.size(), ev.size(), (unsigned long long)tp, P, R, F, tp ? aae / tp : 0.0,
           ratio(m_st, n_st), ratio(tp - m_st, ev.size() - n_st), ratio(m_first, n_first),
           ratio(tp - m_first, ev.size() - n_first), ratio(early, tp), (unsigned long long)buckets, bb,
           s.n / secs / 1e6, secs, (unsigned long long)extra);
    if (a.passtimes) {
        auto med = [](std::vector<double> v) { if (v.empty()) return 0.0; std::sort(v.begin(), v.end()); return v[v.size() / 2]; };
        printf("pass_median_us=%.2f report_latency_median_us=%.2f\n", med(pass), med(out.lat));
    }
    if (!a.matches.empty()) { FILE* f = fopen(a.matches.c_str(), "wb"); fwrite(used.data(), 1, used.size(), f); fclose(f); }
    if (!a.reports.empty()) { FILE* f = fopen(a.reports.c_str(), "wb"); fwrite(out.r.data(), sizeof(Report), out.r.size(), f); fclose(f); }
    return 0;
}
