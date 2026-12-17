// tbounds TSFILE WIDTH_NS OUT: TSFILE holds one little-endian uint64
// timestamp (ns) per arrival, in arrival order (from pcap2keys TSFILE).
// Writes OUT = uint64 array: bounds[w] = index of the first arrival in time
// window w = floor((ts - ts0) / WIDTH_NS), ts0 = timestamp of the first
// arrival, for w = 0 .. W-1 (W = last window index + 1), followed by the total
// arrival count (length W + 1). A timestamp smaller than an earlier one is
// assigned the running-maximum window (so bounds are monotone); the number of
// such out-of-order timestamps is reported. Stats go to stdout.
#include <cstdio>
#include <cstdint>
#include <cstdlib>
#include <vector>
int main(int argc, char** argv) {
    if (argc != 4) { fprintf(stderr, "usage: tbounds TSFILE WIDTH_NS OUT\n"); return 2; }
    FILE* f = fopen(argv[1], "rb"); if (!f) { perror(argv[1]); return 1; }
    uint64_t width = strtoull(argv[2], 0, 10);
    std::vector<uint64_t> buf(1 << 20), bounds; size_t r;
    uint64_t n = 0, ts0 = 0, tsmax = 0, ooo = 0, curw = 0;
    while ((r = fread(buf.data(), 8, buf.size(), f)) > 0) {
        for (size_t i = 0; i < r; i++, n++) {
            uint64_t t = buf[i];
            if (n == 0) { ts0 = tsmax = t; bounds.push_back(0); continue; }
            if (t < tsmax) { ooo++; t = tsmax; } else tsmax = t;
            uint64_t w = (t - ts0) / width;
            while (curw < w) { bounds.push_back(n); curw++; }
        }
    }
    fclose(f);
    bounds.push_back(n);
    FILE* o = fopen(argv[3], "wb"); fwrite(bounds.data(), 8, bounds.size(), o);
    if (fclose(o) != 0) { perror(argv[3]); return 1; }
    printf("arrivals %llu windows %zu width_ns %llu ts0_ns %llu last_ns %llu out_of_order %llu\n",
           (unsigned long long)n, bounds.size() - 1, (unsigned long long)width, (unsigned long long)ts0,
           (unsigned long long)tsmax, (unsigned long long)ooo);
    return 0;
}
