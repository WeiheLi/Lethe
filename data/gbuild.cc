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
// The usage file is memory-mapped and streamed (it is normally already in time
// order; otherwise a stable index sort is used), so memory stays well below the
// file size even for multi-day ranges.
#include <cstdio>
#include <cstdint>
#include <cstdlib>
#include <algorithm>
#include <vector>
#include <string>
#include <fcntl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>
struct Rec { uint64_t t, job, task; };
static inline uint64_t splitmix64(uint64_t x) {
    uint64_t z = x + 0x9E3779B97F4A7C15ULL;
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
    return z ^ (z >> 31);
}
static inline uint64_t gkey(uint64_t job, uint64_t task) { return splitmix64(job * 0x9E3779B97F4A7C15ULL ^ task); }
static inline uint64_t mix(uint64_t x) {
    x ^= x >> 33; x *= 0xff51afd7ed558ccdULL; x ^= x >> 33; x *= 0xc4ceb9fe1a85ec53ULL; x ^= x >> 33; return x;
}
// Open-addressing set of (a, b) pairs; (~0, ~0) is the empty marker (never a real pair here).
struct PairSet {
    std::vector<uint64_t> a, b; size_t used = 0;
    PairSet() : a(1 << 20, ~0ULL), b(1 << 20, ~0ULL) {}
    void insert(uint64_t x, uint64_t y) {
        size_t m = a.size() - 1, h = mix(x ^ mix(y)) & m;
        while (!(a[h] == ~0ULL && b[h] == ~0ULL)) { if (a[h] == x && b[h] == y) return; h = (h + 1) & m; }
        a[h] = x; b[h] = y;
        if (++used * 2 > a.size()) grow();
    }
    void grow() {
        std::vector<uint64_t> na(a.size() * 2, ~0ULL), nb(a.size() * 2, ~0ULL); size_t m = na.size() - 1;
        for (size_t i = 0; i < a.size(); i++) if (!(a[i] == ~0ULL && b[i] == ~0ULL)) {
            size_t h = mix(a[i] ^ mix(b[i])) & m; while (!(na[h] == ~0ULL && nb[h] == ~0ULL)) h = (h + 1) & m;
            na[h] = a[i]; nb[h] = b[i];
        }
        a.swap(na); b.swap(nb);
    }
};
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
        int fd = open(argv[5], O_RDONLY); if (fd < 0) { perror(argv[5]); return 1; }
        struct stat st; fstat(fd, &st);
        if (st.st_size % 24) { fprintf(stderr, "%s: bad size\n", argv[5]); return 1; }
        size_t n = st.st_size / 24;
        const Rec* u = nullptr;
        if (n) {
            void* m = mmap(nullptr, st.st_size, PROT_READ, MAP_PRIVATE, fd, 0);
            if (m == MAP_FAILED) { perror("mmap"); return 1; }
            madvise(m, st.st_size, MADV_SEQUENTIAL); u = (const Rec*)m;
        }
        bool sorted = true;
        for (size_t i = 1; i < n && sorted; i++) if (u[i].t < u[i - 1].t) sorted = false;
        std::vector<uint64_t> idx;  // stable order by t, only if the input is not already sorted
        if (!sorted) {
            idx.resize(n); for (size_t i = 0; i < n; i++) idx[i] = i;
            std::stable_sort(idx.begin(), idx.end(), [u](uint64_t a, uint64_t b) { return u[a].t < u[b].t; });
        }
        std::vector<uint64_t> bounds(nwin + 1), obuf; obuf.reserve(1 << 20);
        FILE* f = fopen((pre + ".keys").c_str(), "wb"); if (!f) { perror("keys"); return 1; }
        PairSet pairs, keys;  // keys stored as (key, 0)
        size_t w = 0;
        for (size_t i = 0; i < n; i++) {
            const Rec& r = u[sorted ? i : idx[i]];
            uint64_t k = gkey(r.job, r.task);
            obuf.push_back(k);
            if (obuf.size() == (1u << 20)) { fwrite(obuf.data(), 8, obuf.size(), f); obuf.clear(); }
            pairs.insert(r.job, r.task); keys.insert(k, 0);
            while (w < nwin && r.t >= lo + w * win) bounds[w++] = i;
        }
        while (w <= nwin) bounds[w++] = n;
        fwrite(obuf.data(), 8, obuf.size(), f);
        if (fclose(f) != 0) { perror("keys"); return 1; }
        f = fopen((pre + ".bounds").c_str(), "wb"); fwrite(bounds.data(), 8, bounds.size(), f);
        if (fclose(f) != 0) { perror("bounds"); return 1; }
        if (n) munmap((void*)u, st.st_size);
        close(fd);
        size_t emptyw = 0; for (size_t i = 0; i < nwin; i++) if (bounds[i + 1] == bounds[i]) emptyw++;
        printf("usage_records %llu input_already_sorted %d distinct_pairs %zu distinct_keys %zu collisions %zu empty_windows %zu\n",
               (unsigned long long)bounds[nwin], (int)sorted, pairs.used, keys.used, pairs.used - keys.used, emptyw);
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
        if (fclose(f) != 0) { perror("events"); return 1; }
        printf("event_rows %zu evict %llu fail %llu finish %llu kill %llu lost %llu\n", e.size(), cnt[2], cnt[3], cnt[4], cnt[5], cnt[6]);
    }
    return 0;
}
