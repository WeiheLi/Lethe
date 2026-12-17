// gbuild OUTPREFIX LO WINDOW NWIN USAGE.rec EVENTS.rec
// Builds the google stream from gfilter record files (concatenated in part-file
// order):
//   OUTPREFIX.keys   : one uint64 key per task_usage record, stable-sorted by
//                      start time (ties keep file order)
//   OUTPREFIX.bounds : uint64[NWIN+1]; bounds[w] = index of the first arrival
//                      with start time >= LO + w*WINDOW; bounds[NWIN] = total
//   OUTPREFIX.events.csv : "key,time_us,event_type" for task_events records,
//                      stable-sorted by time
// key(job, task) = splitmix64(job * 0x9E3779B97F4A7C15 ^ task) where
// splitmix64(x): z = x + 0x9E3779B97F4A7C15; z = (z ^ z>>30) * 0xBF58476D1CE4E5B9;
//                z = (z ^ z>>27) * 0x94D049BB133111EB; return z ^ z>>31.
// Reports the number of distinct (job,task) pairs and distinct keys (collisions).
#include <cstdio>
#include <cstdint>
#include <cstdlib>
#include <algorithm>
#include <vector>
#include <string>
struct Rec { uint64_t t, job, task; };
static inline uint64_t splitmix64(uint64_t x) {
    uint64_t z = x + 0x9E3779B97F4A7C15ULL;
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
    return z ^ (z >> 31);
}
static inline uint64_t gkey(uint64_t job, uint64_t task) { return splitmix64(job * 0x9E3779B97F4A7C15ULL ^ task); }
static std::vector<Rec> load(const char* fn) {
    FILE* f = fopen(fn, "rb"); if (!f) { perror(fn); exit(1); }
    fseek(f, 0, SEEK_END); long long b = ftell(f); fseek(f, 0, SEEK_SET);
    if (b % 24) { fprintf(stderr, "%s: bad size\n", fn); exit(1); }
    std::vector<Rec> v(b / 24);
    if (fread(v.data(), 24, v.size(), f) != v.size()) { fprintf(stderr, "%s: short read\n", fn); exit(1); }
    fclose(f); return v;
}
int main(int argc, char** argv) {
    if (argc != 7) { fprintf(stderr, "usage: gbuild OUTPREFIX LO WINDOW NWIN USAGE.rec EVENTS.rec\n"); return 2; }
    std::string pre = argv[1];
    uint64_t lo = strtoull(argv[2], 0, 10), win = strtoull(argv[3], 0, 10); size_t nwin = strtoull(argv[4], 0, 10);
    {
        std::vector<Rec> u = load(argv[5]);
        bool sorted = std::is_sorted(u.begin(), u.end(), [](const Rec& a, const Rec& b) { return a.t < b.t; });
        std::stable_sort(u.begin(), u.end(), [](const Rec& a, const Rec& b) { return a.t < b.t; });
        std::vector<uint64_t> keys(u.size()), bounds(nwin + 1);
        size_t w = 0;
        for (size_t i = 0; i < u.size(); i++) {
            keys[i] = gkey(u[i].job, u[i].task);
            while (w < nwin && u[i].t >= lo + w * win) bounds[w++] = i;
        }
        while (w <= nwin) bounds[w++] = u.size();
        FILE* f = fopen((pre + ".keys").c_str(), "wb"); fwrite(keys.data(), 8, keys.size(), f); fclose(f);
        f = fopen((pre + ".bounds").c_str(), "wb"); fwrite(bounds.data(), 8, bounds.size(), f); fclose(f);
        std::vector<std::pair<uint64_t, uint64_t>> pairs(u.size());
        for (size_t i = 0; i < u.size(); i++) pairs[i] = {u[i].job, u[i].task};
        std::vector<Rec>().swap(u);
        std::sort(pairs.begin(), pairs.end()); pairs.erase(std::unique(pairs.begin(), pairs.end()), pairs.end());
        std::sort(keys.begin(), keys.end()); keys.erase(std::unique(keys.begin(), keys.end()), keys.end());
        size_t emptyw = 0; for (size_t i = 0; i < nwin; i++) if (bounds[i + 1] == bounds[i]) emptyw++;
        printf("usage_records %llu input_already_sorted %d distinct_pairs %zu distinct_keys %zu collisions %zu empty_windows %zu\n",
               (unsigned long long)bounds[nwin], (int)sorted, pairs.size(), keys.size(), pairs.size() - keys.size(), emptyw);
    }
    {
        std::vector<Rec> e = load(argv[6]);
        std::stable_sort(e.begin(), e.end(), [](const Rec& a, const Rec& b) { return a.t < b.t; });
        FILE* f = fopen((pre + ".events.csv").c_str(), "w");
        unsigned long long cnt[16] = {0};
        for (const Rec& r : e) {
            uint64_t task = r.task & 0xffffffffULL, et = r.task >> 32; cnt[et & 15]++;
            fprintf(f, "%llu,%llu,%llu\n", (unsigned long long)gkey(r.job, task), (unsigned long long)r.t, (unsigned long long)et);
        }
        fclose(f);
        printf("event_rows %zu evict %llu fail %llu finish %llu kill %llu lost %llu\n", e.size(), cnt[2], cnt[3], cnt[4], cnt[5], cnt[6]);
    }
    return 0;
}
