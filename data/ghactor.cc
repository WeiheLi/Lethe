// ghactor: read GH Archive JSON lines (one event per line) on stdin and write
// actor.id of each event as a little-endian uint64 to stdout, in line order.
// The scanner tracks JSON structure (strings with escapes, object/array
// nesting) and takes the integer value of key "id" inside the top-level
// object's "actor" object. Lines that are not exactly one well-formed
// top-level object (unterminated string, unbalanced brackets, trailing data)
// are counted as "badparse"; well-formed lines without an integer actor.id
// (missing actor, null/non-integer id) are counted as "noactor". Empty lines
// are ignored. Stats go to stderr: "lines L ok K badparse P noactor N".
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <cstdlib>
#include <vector>
#include <string>

static int parse_line(const char* s, size_t n, uint64_t* id) {
    // returns 0 ok, 1 badparse, 2 noactor, 3 empty
    size_t i = 0;
    while (i < n && (s[i] == ' ' || s[i] == '\t' || s[i] == '\r')) i++;
    if (i == n) return 3;
    if (s[i] != '{') return 1;
    int depth = 0; bool in_actor = false, have = false, actor_seen = false;
    const char* last_str = nullptr; size_t last_len = 0;
    const char* key1 = nullptr; size_t key1_len = 0;  // current key at depth 1
    int closed_at = -1;
    for (; i < n; i++) {
        char c = s[i];
        if (closed_at >= 0) { if (c != ' ' && c != '\t' && c != '\r') return 1; continue; }
        if (c == '"') {
            size_t j = i + 1;
            while (j < n && s[j] != '"') { if (s[j] == '\\') j++; j++; }
            if (j >= n) return 1;
            last_str = s + i + 1; last_len = j - i - 1; i = j; continue;
        }
        if (c == ':') {
            if (depth == 1) { key1 = last_str; key1_len = last_len; }
            else if (depth == 2 && in_actor && !have && last_len == 2 && memcmp(last_str, "id", 2) == 0) {
                size_t j = i + 1; while (j < n && (s[j] == ' ' || s[j] == '\t')) j++;
                if (j < n && s[j] >= '0' && s[j] <= '9') {
                    uint64_t v = 0; size_t k = j;
                    while (k < n && s[k] >= '0' && s[k] <= '9') { v = v * 10 + (s[k] - '0'); k++; }
                    if (k < n && (s[k] == ',' || s[k] == '}' || s[k] == ' ')) { *id = v; have = true; }
                }
            }
            continue;
        }
        if (c == '{' || c == '[') {
            if (depth == 1 && c == '{' && key1 && key1_len == 5 && memcmp(key1, "actor", 5) == 0 && !actor_seen) { in_actor = true; actor_seen = true; }
            depth++; continue;
        }
        if (c == '}' || c == ']') {
            depth--;
            if (depth < 0) return 1;
            if (depth == 1) in_actor = false;
            if (depth == 0) closed_at = (int)i;
            continue;
        }
    }
    if (closed_at < 0) return 1;
    return have ? 0 : 2;
}

int main() {
    std::vector<uint64_t> out; out.reserve(1 << 16);
    std::string line; char* buf = nullptr; size_t cap = 0; ssize_t r;
    unsigned long long lines = 0, ok = 0, bad = 0, noactor = 0;
    while ((r = getline(&buf, &cap, stdin)) >= 0) {
        size_t n = (size_t)r; if (n && buf[n - 1] == '\n') n--;
        uint64_t id; int rc = parse_line(buf, n, &id);
        if (rc == 3) continue;
        lines++;
        if (rc == 0) { ok++; out.push_back(id); if (out.size() >= (1u << 16)) { fwrite(out.data(), 8, out.size(), stdout); out.clear(); } }
        else if (rc == 1) bad++; else noactor++;
    }
    fwrite(out.data(), 8, out.size(), stdout);
    fprintf(stderr, "lines %llu ok %llu badparse %llu noactor %llu\n", lines, ok, bad, noactor);
    free(buf);
    return 0;
}
