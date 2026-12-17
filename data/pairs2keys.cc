// pairs2keys: convert the legacy ".pairs" format (each record = two uint32 as
// written by memcpy from the IPv4 header on a little-endian machine, i.e. the
// network-order address bytes) into uint64 keys (src << 32) | dst with src,dst
// in host order. Equivalent to running pcap2keys on the original pcap.
#include <cstdio>
#include <cstdint>
#include <vector>
int main() {
    std::vector<uint32_t> in(1 << 21); std::vector<uint64_t> out(1 << 20);
    size_t r; unsigned long long n = 0;
    while ((r = fread(in.data(), 8, 1 << 20, stdin)) > 0) {
        for (size_t i = 0; i < r; i++)
            out[i] = (uint64_t)__builtin_bswap32(in[2 * i]) << 32 | __builtin_bswap32(in[2 * i + 1]);
        fwrite(out.data(), 8, r, stdout); n += r;
    }
    fprintf(stderr, "records %llu\n", n);
    return 0;
}
