#!/bin/bash
# google: Google cluster-usage trace 2011 (clusterdata-2011-2), first 48 hours.
#   google.keys       one arrival per task_usage record with start time in
#                     [600e6, 600e6 + 48*3600e6) us, ordered by (start time, file order);
#                     key = splitmix64(job_id * 0x9E3779B97F4A7C15 ^ task_index)  (see gbuild.cc)
#   google.bounds     uint64[577]: arrival index where each 5-minute window begins (+ total)
#   google.events.csv key,time_us,event_type for task_events rows with event type 2..6
#                     (EVICT FAIL FINISH KILL LOST) and time in [600e6, 600e6 + 49*3600e6)
# Part files are read in order and reading stops at the first part whose
# smallest timestamp is past the range (parts are ordered by time).
source "$(dirname "$0")/common.sh"
build
G=https://storage.googleapis.com/clusterdata-2011-2
LO=600000000
HI_U=$((LO + 48 * 3600000000))
HI_E=$((LO + 49 * 3600000000))
W=300000000; NW=576

scan() {  # scan TABLE HI -> $TMP/google.TABLE.rec, part list appended to info
    local tab=$1 hi=$2 mode=$3 i f rc mn
    : > "$TMP/google.$tab.rec"
    for ((i = 0; i < 500; i++)); do
        f=$tab/part-$(printf %05d $i)-of-00500.csv.gz
        rc=0; fetch_conv "$G/$f" "$TMP/google.part" "$TMP/google.log" "gunzip -c" "$BIN/gfilter" "$mode" $LO "$hi" || rc=$?
        [ $rc -eq 0 ] || { echo "FAILED ($rc): $f" >&2; exit 1; }
        cat "$TMP/google.part" >> "$TMP/google.$tab.rec"
        echo "  $f: $(cat "$TMP/google.log")" | tee -a "$OUT/google.info"
        mn=$(awk '{print $8}' "$TMP/google.log")
        if [ "$mn" -ge "$hi" ]; then break; fi
    done
    rm -f "$TMP/google.part" "$TMP/google.log"
}

{
    echo "stream: google"
    echo "source: $G/ (clusterdata-2011-2; schema.csv)"
    echo "window: task_usage start time in [$LO, $HI_U) us (48 h); task_events time in [$LO, $HI_E) us (49 h)"
    echo "item: one task_usage record; key = splitmix64(job_id * 0x9E3779B97F4A7C15 ^ task_index); order = (start time, file order)"
    echo "bounds: google.bounds = uint64[$((NW + 1))], 5-minute windows w = floor((start - $LO) / $W)"
    echo "events: google.events.csv = key,time_us,event_type (types 2..6 only), ordered by (time, file order); all task_events rows in the window, not restricted to keys seen in task_usage"
    echo "task_usage parts read (gfilter: rows kept minT maxT):"
} > "$OUT/google.info"
scan task_usage $HI_U usage
echo "task_events parts read:" >> "$OUT/google.info"
scan task_events $HI_E events
"$BIN/gbuild" "$TMP/google" $LO $W $NW "$TMP/google.task_usage.rec" "$TMP/google.task_events.rec" | tee -a "$OUT/google.info"
mv "$TMP/google.keys" "$OUT/google.keys"; mv "$TMP/google.bounds" "$OUT/google.bounds"; mv "$TMP/google.events.csv" "$OUT/google.events.csv"
rm -f "$TMP/google.task_usage.rec" "$TMP/google.task_events.rec"
finish google
