// pcap2keys: read a classic libpcap file on stdin, write one little-endian
// uint64 key per IPv4 packet to stdout: key = (src << 32) | dst, where src and
// dst are the IPv4 addresses as host-order uint32 (i.e. ntohl of the header
// fields). Non-IPv4 packets (IPv6, ARP, ...) and truncated packets are skipped.
// Supported link types: 1 (Ethernet, with any number of 802.1Q/802.1ad VLAN
// tags), 12/14/101/228 (raw IP / raw IPv4), 113 (Linux SLL), 0 (BSD loopback).
// A summary line "ipv4 N other M linktype L" is printed to stderr.
// usage: pcap2keys [TSFILE]
// If TSFILE is given, the capture timestamp of every emitted (IPv4) packet is
// also written to TSFILE as a little-endian uint64 in nanoseconds since the
// epoch (one per key, same order); used to build time-window bounds (tbounds).
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <vector>
static inline uint32_t be32(const uint8_t* p) {
    return (uint32_t)p[0] << 24 | (uint32_t)p[1] << 16 | (uint32_t)p[2] << 8 | p[3];
}
static inline uint32_t sw32(uint32_t x) { return __builtin_bswap32(x); }
int main(int argc, char** argv) {
    FILE* tsf = nullptr;
    if (argc > 1 && !(tsf = fopen(argv[1], "wb"))) { perror(argv[1]); return 1; }
    uint8_t gh[24];
    if (fread(gh, 1, 24, stdin) != 24) { fprintf(stderr, "short header\n"); return 1; }
    uint32_t magic; memcpy(&magic, gh, 4);
    bool swap, nsres = (magic == 0xa1b23c4du || magic == 0x4d3cb2a1u);
    if (magic == 0xa1b2c3d4u || magic == 0xa1b23c4du) swap = false;
    else if (magic == 0xd4c3b2a1u || magic == 0x4d3cb2a1u) swap = true;
    else { fprintf(stderr, "bad magic %08x (not classic pcap)\n", magic); return 1; }
    uint32_t lt; memcpy(&lt, gh + 20, 4); if (swap) lt = sw32(lt);
    lt &= 0xffff;  // upper bits may carry FCS info
    if (!(lt == 1 || lt == 12 || lt == 14 || lt == 101 || lt == 228 || lt == 113 || lt == 0)) {
        fprintf(stderr, "unsupported linktype %u\n", lt); return 1;
    }
    std::vector<uint8_t> buf(1 << 18);
    uint8_t rh[16];
    uint64_t n4 = 0, nother = 0;
    std::vector<uint64_t> out, ts; out.reserve(1 << 20); if (tsf) ts.reserve(1 << 20);
    while (fread(rh, 1, 16, stdin) == 16) {
        uint32_t incl; memcpy(&incl, rh + 8, 4); if (swap) incl = sw32(incl);
        if (incl > (1u << 28)) { fprintf(stderr, "corrupt record length %u\n", incl); return 1; }
        if (incl > buf.size()) buf.resize(incl);
        if (fread(buf.data(), 1, incl, stdin) != incl) { fprintf(stderr, "truncated record at end\n"); break; }
        const uint8_t* p = buf.data(); size_t n = incl; bool ip4 = false;
        if (lt == 1) {
            if (n >= 14) {
                size_t off = 12; uint16_t et = (uint16_t)(p[off] << 8 | p[off + 1]); off += 2;
                while ((et == 0x8100 || et == 0x88a8 || et == 0x9100) && n >= off + 4) {
                    et = (uint16_t)(p[off + 2] << 8 | p[off + 3]); off += 4;
                }
                if (et == 0x0800) { p += off; n -= off; ip4 = true; }
            }
        } else if (lt == 113) {
            if (n >= 16 && (uint16_t)(p[14] << 8 | p[15]) == 0x0800) { p += 16; n -= 16; ip4 = true; }
        } else if (lt == 0) {
            if (n >= 4) { uint32_t fam; memcpy(&fam, p, 4); if (fam == 2 || sw32(fam) == 2) { p += 4; n -= 4; ip4 = true; } }
        } else {
            ip4 = true;  // raw IP: decide by version nibble
        }
        if (ip4 && n >= 20 && (p[0] >> 4) == 4) {
            uint64_t key = (uint64_t)be32(p + 12) << 32 | be32(p + 16);
            out.push_back(key); n4++;
            if (tsf) {
                uint32_t sec, frac; memcpy(&sec, rh, 4); memcpy(&frac, rh + 4, 4);
                if (swap) { sec = sw32(sec); frac = sw32(frac); }
                ts.push_back((uint64_t)sec * 1000000000ULL + (nsres ? frac : (uint64_t)frac * 1000ULL));
            }
            if (out.size() >= (1u << 20)) {
                fwrite(out.data(), 8, out.size(), stdout); out.clear();
                if (tsf) { fwrite(ts.data(), 8, ts.size(), tsf); ts.clear(); }
            }
        } else nother++;
    }
    fwrite(out.data(), 8, out.size(), stdout);
    if (tsf) { fwrite(ts.data(), 8, ts.size(), tsf); if (fclose(tsf) != 0) { perror("tsfile"); return 1; } }
    fprintf(stderr, "ipv4 %llu other %llu linktype %u\n", (unsigned long long)n4, (unsigned long long)nother, lt);
    return 0;
}
