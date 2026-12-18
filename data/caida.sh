#!/bin/bash
# CAIDA anonymized passive traces: consecutive one-minute dirA pcap files
# starting at 13:00 UTC (ten for caida15..caida19, thirty for caida15_30m),
# IPv4 packets only, key = (src_ip << 32) | dst_ip (host-order uint32 of the
# anonymized addresses), packet order.
#
# usage: caida.sh [caida15|caida16|caida18|caida19|caida15_30m ...]
#        (default: caida15 caida16 caida18 caida19)
#
# Optional shortcut: if PAIRS_DIR is set and $PAIRS_DIR/NAME.pairs exists
# (legacy output of pcap2pairs: two LE uint32 per packet holding the raw
# network-order address bytes), it is converted with pairs2keys instead of
# downloading. This gives byte-identical output (verified for caida15 minute
# 13:00 and caida16 minute 13:09 by re-downloading).
#
# caida19 and caida15_30m additionally get NAME.tbounds: little-endian uint64
# arrival indices at which each 1.5-second window begins, windows measured from
# the first arrival's timestamp (w = floor((ts - ts0) / 1.5 s)), followed by the
# total arrival count (length = number of windows + 1). Built in the same pass
# (pcap2keys writes per-arrival timestamps of each minute file, which are fed
# through a FIFO to one tbounds process, so they never accumulate on disk).
source "$(dirname "$0")/common.sh"
build
CAIDA=https://data.caida.org/datasets

# name -> "dataset monitor YYYYMMDD minutes" (minute files 13:00, 13:01, ...)
declare -A SRC=(
    [caida15]="passive-2015 equinix-chicago 20150219 10"
    [caida16]="passive-2016 equinix-chicago 20160218 10"
    [caida18]="passive-2018 equinix-nyc 20180315 10"   # first equinix-nyc date of 2018 with 13:00-13:09 dirA
    [caida19]="passive-2019 equinix-nyc 20190117 10"   # first equinix-nyc date of 2019 with 13:00-13:09 dirA
    [caida15_30m]="passive-2015 equinix-chicago 20150219 30"  # 13:00-13:29; first 10 minutes = caida15
)
# name -> time-window width in ns for NAME.tbounds (only these streams get one)
declare -A TBW=( [caida19]=1500000000 [caida15_30m]=1500000000 )

one() {
    local name=$1; read -r ds mon day nmin <<< "${SRC[$name]}"
    local base=$CAIDA/$ds/$mon/$day-130000.UTC
    local info=$OUT/$name.info part=$TMP/$name.part log=$TMP/$name.log m f rc tbpid=
    local tbw=${TBW[$name]:-} tsarg=() last
    last=$(printf '13%02d00' $((nmin - 1)))
    : > "$TMP/$name.keys"
    if [ -n "$tbw" ]; then
        tsarg=("$TMP/$name.tspart")
        rm -f "$TMP/$name.tsfifo"; mkfifo "$TMP/$name.tsfifo"
        "$BIN/tbounds" "$TMP/$name.tsfifo" "$tbw" "$TMP/$name.tbounds" > "$TMP/$name.tbstat" &
        tbpid=$!
        exec 3> "$TMP/$name.tsfifo"
    fi
    {
        echo "stream: $name"
        echo "source: $base/"
        echo "files: $mon.dirA.$day-130000.UTC.anon.pcap.gz ... $mon.dirA.$day-$last.UTC.anon.pcap.gz ($nmin one-minute files, direction A)"
        echo "item: IPv4 packet; key = (src_ip << 32) | dst_ip, addresses as host-order uint32; packet order"
        echo "filtering: non-IPv4 packets skipped"
    } > "$info"
    if [ -z "$tbw" ] && [ -n "${PAIRS_DIR:-}" ] && [ -f "$PAIRS_DIR/$name.pairs" ]; then
        "$BIN/pairs2keys" < "$PAIRS_DIR/$name.pairs" > "$TMP/$name.keys" 2> "$log"
        echo "built from: $PAIRS_DIR/$name.pairs (pcap2pairs output of the same 10 files; $(cat "$log"))" >> "$info"
    else
        for ((m = 0; m < nmin; m++)); do
            f=$mon.dirA.$day-13$(printf %02d $m)00.UTC.anon.pcap.gz
            rc=0; fetch_conv "$base/$f" "$part" "$log" "gunzip -c" "$BIN/pcap2keys" "${tsarg[@]}" || rc=$?
            if [ $rc -ne 0 ]; then echo "FAILED ($rc): $f" | tee -a "$info" >&2; exit 1; fi
            cat "$part" >> "$TMP/$name.keys"
            if [ -n "$tbw" ]; then cat "$TMP/$name.tspart" >&3; fi
            echo "  $f: $(cat "$log")" | tee -a "$info"
        done
        rm -f "$part" "$TMP/$name.tspart"
    fi
    if [ -n "$tbw" ]; then
        echo "tbounds: $name.tbounds = uint64 arrival index where each ${tbw}-ns window begins, windows from the first arrival's pcap timestamp (w = floor((ts - ts0) / $tbw ns)), then the total count" >> "$info"
        exec 3>&-
        wait "$tbpid"
        echo "tbounds stats: $(cat "$TMP/$name.tbstat")" >> "$info"
        mv "$TMP/$name.tbounds" "$OUT/$name.tbounds"
        rm -f "$TMP/$name.tsfifo" "$TMP/$name.tbstat"
    fi
    rm -f "$log"
    mv "$TMP/$name.keys" "$OUT/$name.keys"
    finish "$name"
}

names=("$@"); [ ${#names[@]} -eq 0 ] && names=(caida15 caida16 caida18 caida19)
for n in "${names[@]}"; do one "$n"; done
