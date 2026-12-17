// ints2keys: read whitespace-separated non-negative decimal integers from
// stdin (FIMI transaction format: one transaction per line), write each
// integer as a little-endian uint64 to stdout in file order (line by line,
// left to right). Prints "lines L tokens T bad B" to stderr; any byte that is
// not a digit or whitespace is counted in "bad" and treated as a separator.
#include <cstdio>
#include <cstdint>
#include <vector>
int main() {
    static char in[1 << 22]; std::vector<uint64_t> out; out.reserve(1 << 20);
    uint64_t cur = 0; bool have = false; unsigned long long lines = 0, toks = 0, bad = 0, lastnl = 1;
    size_t r;
    while ((r = fread(in, 1, sizeof in, stdin)) > 0) {
        for (size_t i = 0; i < r; i++) {
            char c = in[i];
            if (c >= '0' && c <= '9') { cur = cur * 10 + (c - '0'); have = true; lastnl = 0; continue; }
            if (have) { out.push_back(cur); toks++; cur = 0; have = false;
                if (out.size() >= (1u << 20)) { fwrite(out.data(), 8, out.size(), stdout); out.clear(); } }
            if (c == '\n') { lines++; lastnl = 1; }
            else if (c != ' ' && c != '\t' && c != '\r') { bad++; }
        }
    }
    if (have) { out.push_back(cur); toks++; }
    if (!lastnl) lines++;
    fwrite(out.data(), 8, out.size(), stdout);
    fprintf(stderr, "lines %llu tokens %llu bad %llu\n", lines, toks, bad);
    return 0;
}
