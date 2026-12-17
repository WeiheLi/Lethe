# Shared helpers for the stream fetch/convert scripts. Source this file.
#   STREAMS_DIR  output directory for NAME.keys / NAME.info  (default /home/user/exp/streams)
#   TMP_DIR      scratch directory for partial outputs       (default $STREAMS_DIR/tmp)
set -euo pipefail
DATA_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
BIN=$DATA_DIR/bin
OUT=${STREAMS_DIR:-/home/user/exp/streams}
TMP=${TMP_DIR:-$OUT/tmp}
mkdir -p "$OUT" "$TMP"

# Compile the C++ converters (g++ -O2) into $BIN if missing or stale.
build() {
    mkdir -p "$BIN"
    local src x
    for src in "$DATA_DIR"/*.cc; do
        x=$BIN/$(basename "$src" .cc)
        if [ ! -x "$x" ] || [ "$src" -nt "$x" ]; then g++ -O2 -o "$x" "$src"; fi
    done
}

# http_status URL -> prints the HTTP status code of a HEAD request
http_status() { curl -s -o /dev/null -I -L --max-time 60 -w '%{http_code}' "$1" || echo 000; }

# fetch_conv URL DEST LOG DECOMP CMD... :
#   curl URL | DECOMP | CMD... > DEST, stderr of CMD -> LOG.
#   DECOMP is "gunzip -c" or "cat". Retries up to 5 times with backoff.
#   Returns 0 on success, 4 if the server says 404, 1 on persistent failure.
fetch_conv() {
    local url=$1 dest=$2 log=$3 dec=$4; shift 4
    local t st
    for t in 1 2 3 4 5; do
        if curl -s --fail -L --retry 3 --retry-delay 5 --max-time 3600 "$url" | $dec | "$@" > "$dest" 2> "$log"; then
            return 0
        fi
        st=$(http_status "$url")
        if [ "$st" = 404 ]; then return 4; fi
        echo "retry $t ($st): $url" >&2
        sleep $((t * t * 5))
    done
    return 1
}

# finish NAME : run keystat on NAME.keys, append NAME.info stats and a STATUS line.
# The caller writes the descriptive part of $OUT/NAME.info first.
finish() {
    local name=$1 st
    st=$("$BIN/keystat" "$OUT/$name.keys")
    {
        echo "stats: $st"
        echo "converted: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
    } >> "$OUT/$name.info"
    echo "$name $st size $(du -h "$OUT/$name.keys" | cut -f1)" >> "$OUT/STATUS.txt"
    echo "$name $st"
}
