#!/bin/bash
# github: GH Archive hourly event files for the 100 days 2015-01-01 .. 2015-04-10
# (https://data.gharchive.org/YYYY-MM-DD-H.json.gz, H = 0..23). One arrival per
# event (JSON line); key = actor.id. Order: day, hour, line within file.
# Hours are fetched by 4 parallel workers into per-hour part files and
# concatenated in chronological order. Missing hours (HTTP 404) are recorded.
#   usage: github.sh            (full build)
#          github.sh --check N  (cross-check ghactor vs ghactor_ref.py on N sample hours)
source "$(dirname "$0")/common.sh"
build
GH=https://data.gharchive.org
PARTS=$TMP/github
FIRST=2015-01-01; DAYS=100

hours() {
    local d h
    for ((d = 0; d < DAYS; d++)); do
        local day; day=$(date -u -d "$FIRST + $d day" +%Y-%m-%d)
        for ((h = 0; h < 24; h++)); do echo "$day-$h"; done
    done
}

if [ "${1:-}" = --one ]; then
    hs=$2
    [ -f "$PARTS/$hs.done" ] && exit 0
    rc=0; fetch_conv "$GH/$hs.json.gz" "$PARTS/$hs.keys" "$PARTS/$hs.log" "gunzip -c" "$BIN/ghactor" || rc=$?
    case $rc in
        0) echo ok > "$PARTS/$hs.done" ;;
        4) echo missing > "$PARTS/$hs.done"; : > "$PARTS/$hs.keys"; echo "404" > "$PARTS/$hs.log" ;;
        *) echo "FAILED $hs" >&2; rm -f "$PARTS/$hs.keys"; exit 1 ;;
    esac
    exit 0
fi

if [ "${1:-}" = --check ]; then
    n=${2:-10}; mkdir -p "$TMP/ghcheck"
    for hs in $(hours | awk -v n="$n" 'NR % (int(2400 / n) + 1) == 1'); do
        curl -s --fail --retry 3 "$GH/$hs.json.gz" > "$TMP/ghcheck/x.gz" || { echo "$hs: download failed"; continue; }
        gunzip -c "$TMP/ghcheck/x.gz" | "$BIN/ghactor" > "$TMP/ghcheck/a.keys" 2> "$TMP/ghcheck/a.log"
        gunzip -c "$TMP/ghcheck/x.gz" | python3 -I "$DATA_DIR/ghactor_ref.py" > "$TMP/ghcheck/b.keys" 2> "$TMP/ghcheck/b.log"
        if cmp -s "$TMP/ghcheck/a.keys" "$TMP/ghcheck/b.keys" && cmp -s "$TMP/ghcheck/a.log" "$TMP/ghcheck/b.log"; then
            echo "$hs: identical ($(cat "$TMP/ghcheck/a.log"))"
        else
            echo "$hs: DIFFER  ghactor: $(cat "$TMP/ghcheck/a.log")  ref: $(cat "$TMP/ghcheck/b.log")"
        fi
    done
    rm -rf "$TMP/ghcheck"
    exit 0
fi

mkdir -p "$PARTS"
hours | xargs -P 4 -n 1 "$0" --one
# all hours must be accounted for
for hs in $(hours); do [ -f "$PARTS/$hs.done" ] || { echo "incomplete: $hs" >&2; exit 1; }; done

info=$OUT/github.info
{
    echo "stream: github"
    echo "source: $GH/YYYY-MM-DD-H.json.gz for $FIRST .. $(date -u -d "$FIRST + $((DAYS - 1)) day" +%Y-%m-%d) (100 days x 24 hours)"
    echo "item: one GitHub event (JSON line); key = actor.id; order = (day, hour, line)"
    echo "filtering: lines that fail to parse or have no integer actor.id are skipped (counted below)"
} > "$info"
: > "$TMP/github.keys"
L=0; K=0; B=0; N=0; missing=()
for hs in $(hours); do
    if [ "$(cat "$PARTS/$hs.done")" = missing ]; then missing+=("$hs"); continue; fi
    cat "$PARTS/$hs.keys" >> "$TMP/github.keys"
    read -r _ l _ k _ b _ nn < "$PARTS/$hs.log"
    L=$((L + l)); K=$((K + k)); B=$((B + b)); N=$((N + nn))
done
{
    echo "hours present: $((DAYS * 24 - ${#missing[@]})) of $((DAYS * 24))"
    echo "missing hours (404): ${missing[*]:-none}"
    echo "lines $L ok $K badparse $B noactor $N"
} >> "$info"
mv "$TMP/github.keys" "$OUT/github.keys"
rm -rf "$PARTS"
finish github
