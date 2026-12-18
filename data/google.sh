#!/bin/bash
# Google cluster-usage trace 2011 (clusterdata-2011-2), first H hours.
#   NAME.keys       one arrival per task_usage record with start time in
#                   [600e6, 600e6 + H*3600e6) us, ordered by (start time, file order);
#                   key = splitmix64(job_id * 0x9E3779B97F4A7C15 ^ task_index)  (see gbuild.cc)
#   NAME.bounds     uint64[H*12 + 1]: arrival index where each 5-minute window begins (+ total)
#   NAME.events.csv key,time_us,event_type for task_events rows with event type 2..6
#                   (EVICT FAIL FINISH KILL LOST) and time in [600e6, 600e6 + (H+1)*3600e6)
# Part files are read in order and reading stops at the first part whose
# smallest timestamp is past the range (parts are ordered by time).
#
# usage: google.sh [google|google_week ...]   (default: google)
#   google       H = 48  (first 2 days)
#   google_week  H = 168 (first 7 days; its first 48 h equal google)
source "$(dirname "$0")/common.sh"
build
G=https://storage.googleapis.com/clusterdata-2011-2
LO=600000000
W=300000000
declare -A HOURS=( [google]=48 [google_week]=168 )

scan() {  # scan NAME TABLE HI MODE -> $TMP/NAME.TABLE.rec, part list appended to info
    local name=$1 tab=$2 hi=$3 mode=$4 i f rc mn
    : > "$TMP/$name.$tab.rec"
    for ((i = 0; i < 500; i++)); do
        f=$tab/part-$(printf %05d $i)-of-00500.csv.gz
        rc=0; fetch_conv "$G/$f" "$TMP/$name.part" "$TMP/$name.log" "gunzip -c" "$BIN/gfilter" "$mode" $LO "$hi" || rc=$?
        [ $rc -eq 0 ] || { echo "FAILED ($rc): $f" | tee -a "$OUT/$name.info" >&2; exit 1; }
        cat "$TMP/$name.part" >> "$TMP/$name.$tab.rec"
        echo "  $f: $(cat "$TMP/$name.log")" | tee -a "$OUT/$name.info"
        mn=$(awk '{print $8}' "$TMP/$name.log")
        if [ "$mn" -ge "$hi" ]; then break; fi
    done
    rm -f "$TMP/$name.part" "$TMP/$name.log"
}

one() {
    local name=$1 h=${HOURS[$1]:?unknown stream $1}
    local hi_u=$((LO + h * 3600000000)) hi_e=$((LO + (h + 1) * 3600000000)) nw=$((h * 12))
    {
        echo "stream: $name"
        echo "source: $G/ (clusterdata-2011-2; schema.csv)"
        echo "window: task_usage start time in [$LO, $hi_u) us ($h h); task_events time in [$LO, $hi_e) us ($((h + 1)) h)"
        echo "item: one task_usage record; key = splitmix64(job_id * 0x9E3779B97F4A7C15 ^ task_index); order = (start time, file order)"
        echo "bounds: $name.bounds = uint64[$((nw + 1))], 5-minute windows w = floor((start - $LO) / $W)"
        echo "events: $name.events.csv = key,time_us,event_type (types 2..6 only), ordered by (time, file order); all task_events rows in the window, not restricted to keys seen in task_usage"
        echo "task_usage parts read (gfilter: rows kept minT maxT):"
    } > "$OUT/$name.info"
    scan "$name" task_usage $hi_u usage
    echo "task_events parts read:" >> "$OUT/$name.info"
    scan "$name" task_events $hi_e events
    "$BIN/gbuild" "$TMP/$name" $LO $W $nw "$TMP/$name.task_usage.rec" "$TMP/$name.task_events.rec" | tee -a "$OUT/$name.info"
    rm -f "$TMP/$name.task_usage.rec" "$TMP/$name.task_events.rec"
    mv "$TMP/$name.keys" "$OUT/$name.keys"; mv "$TMP/$name.bounds" "$OUT/$name.bounds"; mv "$TMP/$name.events.csv" "$OUT/$name.events.csv"
    finish "$name"
}

names=("$@"); [ ${#names[@]} -eq 0 ] && names=(google)
for n in "${names[@]}"; do one "$n"; done
