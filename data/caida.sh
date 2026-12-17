#!/bin/bash
# CAIDA anonymized passive traces: ten one-minute dirA pcap files starting at
# 13:00 UTC, IPv4 packets only, key = (src_ip << 32) | dst_ip (host-order
# uint32 of the anonymized addresses), packet order.
#
# usage: caida.sh [caida15|caida16|caida18|caida19 ...]   (default: all four)
#
# Optional shortcut: if PAIRS_DIR is set and $PAIRS_DIR/NAME.pairs exists
# (legacy output of pcap2pairs: two LE uint32 per packet holding the raw
# network-order address bytes), it is converted with pairs2keys instead of
# downloading. This gives byte-identical output (verified for caida15 minute
# 13:00 and caida16 minute 13:09 by re-downloading).
source "$(dirname "$0")/common.sh"
build
CAIDA=https://data.caida.org/datasets

# name -> "dataset monitor YYYYMMDD"
declare -A SRC=(
    [caida15]="passive-2015 equinix-chicago 20150219"
    [caida16]="passive-2016 equinix-chicago 20160218"
    [caida18]="passive-2018 equinix-nyc 20180315"   # first equinix-nyc date of 2018 with 13:00-13:09 dirA
    [caida19]="passive-2019 equinix-nyc 20190117"   # first equinix-nyc date of 2019 with 13:00-13:09 dirA
)

one() {
    local name=$1; read -r ds mon day <<< "${SRC[$name]}"
    local base=$CAIDA/$ds/$mon/$day-130000.UTC
    local info=$OUT/$name.info part=$TMP/$name.part log=$TMP/$name.log m f rc
    : > "$TMP/$name.keys"
    {
        echo "stream: $name"
        echo "source: $base/"
        echo "files: $mon.dirA.$day-130000.UTC.anon.pcap.gz ... $mon.dirA.$day-130900.UTC.anon.pcap.gz (10 one-minute files, direction A)"
        echo "item: IPv4 packet; key = (src_ip << 32) | dst_ip, addresses as host-order uint32; packet order"
        echo "filtering: non-IPv4 packets skipped"
    } > "$info"
    if [ -n "${PAIRS_DIR:-}" ] && [ -f "$PAIRS_DIR/$name.pairs" ]; then
        "$BIN/pairs2keys" < "$PAIRS_DIR/$name.pairs" > "$TMP/$name.keys" 2> "$log"
        echo "built from: $PAIRS_DIR/$name.pairs (pcap2pairs output of the same 10 files; $(cat "$log"))" >> "$info"
    else
        for m in 0 1 2 3 4 5 6 7 8 9; do
            f=$mon.dirA.$day-130${m}00.UTC.anon.pcap.gz
            rc=0; fetch_conv "$base/$f" "$part" "$log" "gunzip -c" "$BIN/pcap2keys" || rc=$?
            if [ $rc -ne 0 ]; then echo "FAILED ($rc): $f" | tee -a "$info" >&2; exit 1; fi
            cat "$part" >> "$TMP/$name.keys"
            echo "  $f: $(cat "$log")" | tee -a "$info"
        done
        rm -f "$part"
    fi
    rm -f "$log"
    mv "$TMP/$name.keys" "$OUT/$name.keys"
    finish "$name"
}

names=("$@"); [ ${#names[@]} -eq 0 ] && names=(caida15 caida16 caida18 caida19)
for n in "${names[@]}"; do one "$n"; done
