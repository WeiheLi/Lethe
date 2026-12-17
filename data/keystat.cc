// keystat FILE.keys: print "arrivals N distinct D bytes B" for a little-endian
// uint64 key file (exact distinct count via an open-addressing hash set).
#include <cstdio>
#include <cstdint>
#include <cstdlib>
#include <vector>
static inline uint64_t mix(uint64_t x) {
    x ^= x >> 33; x *= 0xff51afd7ed558ccdULL; x ^= x >> 33; x *= 0xc4ceb9fe1a85ec53ULL; x ^= x >> 33; return x;
}
int main(int argc, char** argv) {
    if (argc != 2) { fprintf(stderr, "usage: keystat FILE\n"); return 2; }
    FILE* f = fopen(argv[1], "rb"); if (!f) { perror(argv[1]); return 1; }
    fseek(f, 0, SEEK_END); long long bytes = ftell(f); fseek(f, 0, SEEK_SET);
    if (bytes % 8) { fprintf(stderr, "size %lld not a multiple of 8\n", bytes); return 1; }
    size_t cap = 1 << 20; std::vector<uint64_t> t(cap, 0); bool zero = false; size_t used = 0;
    std::vector<uint64_t> buf(1 << 20); size_t r; unsigned long long n = 0;
    while ((r = fread(buf.data(), 8, buf.size(), f)) > 0) {
        for (size_t i = 0; i < r; i++) {
            uint64_t k = buf[i]; n++;
            if (k == 0) { zero = true; continue; }
            size_t m = cap - 1, h = mix(k) & m;
            while (t[h] && t[h] != k) h = (h + 1) & m;
            if (!t[h]) {
                t[h] = k; used++;
                if (used * 2 > cap) {
                    std::vector<uint64_t> nt(cap * 2, 0); size_t nm = cap * 2 - 1;
                    for (uint64_t x : t) if (x) { size_t g = mix(x) & nm; while (nt[g]) g = (g + 1) & nm; nt[g] = x; }
                    t.swap(nt); cap *= 2;
                }
            }
        }
    }
    printf("arrivals %llu distinct %llu bytes %lld\n", n, (unsigned long long)(used + zero), bytes);
    return 0;
}
