// gfilter MODE LO HI: read one Google clusterdata-2011-2 CSV part file on
// stdin and write the rows whose time t satisfies LO <= t < HI as binary
// records (little-endian uint64 x3) to stdout, in file order:
//   MODE=usage  (task_usage):  t = start time (field 1); record = (t, job ID, task index)
//   MODE=events (task_events): t = time (field 1), only event types 2..6;
//                              record = (t, job ID, task index | event_type << 32)
// stderr: "rows R kept K minT a maxT b" where minT/maxT range over rows with
// 0 < t < 2^63-1 (task_events uses 0 / 2^63-1 for before/after the trace).
#include <cstdio>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <vector>
static bool field_u64(const char*& p, uint64_t& v) {  // parse integer field, advance past ','
    v = 0; bool any = false;
    while (*p >= '0' && *p <= '9') { v = v * 10 + (*p - '0'); p++; any = true; }
    if (*p == ',') p++; else if (*p && *p != '\n' && *p != '\r') return false;
    return any;
}
static void skip(const char*& p) { while (*p && *p != ',' && *p != '\n') p++; if (*p == ',') p++; }
int main(int argc, char** argv) {
    if (argc != 4) { fprintf(stderr, "usage: gfilter usage|events LO HI\n"); return 2; }
    bool ev = strcmp(argv[1], "events") == 0;
    if (!ev && strcmp(argv[1], "usage") != 0) { fprintf(stderr, "bad mode\n"); return 2; }
    uint64_t lo = strtoull(argv[2], 0, 10), hi = strtoull(argv[3], 0, 10);
    char* line = nullptr; size_t cap = 0; ssize_t r;
    unsigned long long rows = 0, kept = 0, bad = 0;
    uint64_t mn = UINT64_MAX, mx = 0;
    const uint64_t TEND = 9223372036854775807ULL;
    std::vector<uint64_t> out; out.reserve(3 << 16);
    while ((r = getline(&line, &cap, stdin)) >= 0) {
        rows++;
        const char* p = line; uint64_t t, job, task, et = 0, dummy;
        if (!field_u64(p, t)) { bad++; continue; }
        if (ev) {
            skip(p);                                   // missing info
            if (!field_u64(p, job) || !field_u64(p, task)) { bad++; continue; }
            skip(p);                                   // machine ID (may be empty)
            if (!field_u64(p, et)) { bad++; continue; }
        } else {
            if (!field_u64(p, dummy)) { bad++; continue; }  // end time
            if (!field_u64(p, job) || !field_u64(p, task)) { bad++; continue; }
        }
        if (t > 0 && t < TEND) { if (t < mn) mn = t; if (t > mx) mx = t; }
        if (t < lo || t >= hi) continue;
        if (ev && (et < 2 || et > 6)) continue;
        out.push_back(t); out.push_back(job); out.push_back(task | et << 32); kept++;
        if (out.size() >= (3u << 16)) { fwrite(out.data(), 8, out.size(), stdout); out.clear(); }
    }
    fwrite(out.data(), 8, out.size(), stdout);
    fprintf(stderr, "rows %llu kept %llu bad %llu minT %llu maxT %llu\n", rows, kept, bad,
            (unsigned long long)(mn == UINT64_MAX ? 0 : mn), (unsigned long long)mx);
    free(line);
    return 0;
}
