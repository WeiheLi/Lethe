// Shared pieces: hashing, a seeded RNG, the stream (mmap'ed 64-bit keys and
// window bounds), and the report sink.
#pragma once
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>
#include <fcntl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>
#include <time.h>

#define VG_INLINE inline __attribute__((always_inline))

// splitmix64 finalizer: a strong 64-bit mixer.
static VG_INLINE uint64_t mix64(uint64_t x) {
    x ^= x >> 30; x *= 0xbf58476d1ce4e5b9ULL;
    x ^= x >> 27; x *= 0x94d049bb133111ebULL;
    x ^= x >> 31; return x;
}

// Seed of hash function i of a structure, from the run's seed and a salt that
// differs between structures.
static inline uint64_t hseed(uint64_t seed, uint64_t salt, int i) {
    return mix64(seed * 0x9E3779B97F4A7C15ULL ^ mix64(salt + 0x632BE59BD9B4E019ULL * (uint64_t)(i + 1)));
}

// Index in [0, n) of key under the hash with seed s (Lemire's multiply-shift
// reduction of a 64-bit mix).
static VG_INLINE uint32_t hidx(uint64_t key, uint64_t s, uint32_t n) {
    return (uint32_t)(((unsigned __int128)mix64(key ^ s) * n) >> 64);
}

struct Rng {
    uint64_t s;
    explicit Rng(uint64_t seed = 1) : s(mix64(seed + 0x1234567ULL) | 1) {}
    VG_INLINE uint64_t next() { s ^= s << 13; s ^= s >> 7; s ^= s << 17; return s; }
    VG_INLINE double unit() { return (double)(next() >> 11) * (1.0 / 9007199254740992.0); }
    // true with probability 1/(m+1)
    VG_INLINE bool one_in(uint64_t m) { return next() % (m + 1) == 0; }
};

struct Report { uint64_t key; int32_t td; int32_t phat; };

static inline double now_us() {
    struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec * 1e6 + t.tv_nsec * 1e-3;
}

struct Sink {
    std::vector<Report> r;
    bool timing = false;          // record, for each report of a window-end pass, the time since the pass began
    double pass_start = 0;
    std::vector<double> lat;
    VG_INLINE void operator()(uint64_t key, int td, int phat) {
        r.push_back(Report{key, td, phat});
        if (__builtin_expect(timing, 0)) lat.push_back(now_us() - pass_start);
    }
};

// A stream: keys in arrival order, and W+1 window bounds (arrival index at
// which each window starts, then the total). Windows of equal arrival count
// unless a bounds file is given (time windows, which may be empty).
struct Stream {
    const uint64_t* keys = nullptr;
    uint64_t n = 0;
    std::vector<uint64_t> bounds;
    int W = 0;
    size_t maplen = 0;

    void open(const std::string& path) {
        int fd = ::open(path.c_str(), O_RDONLY);
        if (fd < 0) { fprintf(stderr, "cannot open %s\n", path.c_str()); exit(1); }
        struct stat st; fstat(fd, &st);
        maplen = (size_t)st.st_size; n = maplen / 8;
        void* p = mmap(nullptr, maplen, PROT_READ, MAP_PRIVATE | MAP_POPULATE, fd, 0);
        if (p == MAP_FAILED) { perror("mmap"); exit(1); }
        keys = (const uint64_t*)p; ::close(fd);
    }
    void count_windows(int w) {
        W = w; bounds.resize(W + 1);
        for (int i = 0; i <= W; i++) bounds[i] = (uint64_t)((unsigned __int128)n * i / W);
    }
    void time_windows(const std::string& path) {
        FILE* f = fopen(path.c_str(), "rb");
        if (!f) { fprintf(stderr, "cannot open %s\n", path.c_str()); exit(1); }
        uint64_t x; bounds.clear();
        while (fread(&x, 8, 1, f) == 1) bounds.push_back(x);
        fclose(f);
        W = (int)bounds.size() - 1;
        if (W < 1 || bounds.back() != n) { fprintf(stderr, "bad bounds %s\n", path.c_str()); exit(1); }
    }
    // Restrict to the first `limit` arrivals (count windows are recomputed by the caller).
    void truncate(uint64_t limit) { if (limit && limit < n) n = limit; }
};

// Drive a method over a stream: arrivals in order, the close of every window
// (including empty ones) after its last arrival. A method provides
//   void prefetch(uint64_t key)            (may be empty)
//   void arrive(uint64_t key, int c, Sink&)
//   void close(int c, Sink&)
template <class M>
VG_INLINE void close_timed(M& m, int c, Sink& out, std::vector<double>* pass) {
    if (!pass) { m.close(c, out); return; }
    const double t0 = now_us(); out.pass_start = t0;
    m.close(c, out);
    pass->push_back(now_us() - t0);
}

template <class M>
void drive(M& m, const Stream& s, Sink& out, std::vector<double>* pass = nullptr, int ahead = 8) {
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
