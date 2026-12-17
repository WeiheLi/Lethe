#!/bin/bash
# MAWI samplepoint-F: one 15-minute trace (14:00-14:15 JST capture file
# YYYYMMDD1400) per year, IPv4 packets only (Ethernet, 802.1Q/802.1ad VLAN
# tags stripped; IPv6 and non-IP skipped), key = (src << 32) | dst with
# host-order uint32 addresses, packet order.
#   usage: mawi.sh [mawi15|mawi17|mawi19|mawi21|mawi23|mawi25 ...]   (default: all)
# The nominal date is April 9 of each year. If that file is absent the nearest
# day with a 1400 trace is used (checked day +-1, +-2, ...) and recorded in the .info.
# 2015 traces are published as YYYYMMDD1400.dump.gz (classic pcap format too).
source "$(dirname "$0")/common.sh"
build
M=https://mawi.wide.ad.jp/mawi/samplepoint-F

find_url() {  # find_url YYYYMMDD -> prints URL of nearest available trace
    local day=$1 off d y ext
    for off in 0 1 -1 2 -2 3 -3 4 -4 5 -5 6 -6 7 -7; do
        d=$(date -u -d "$day $off day" +%Y%m%d); y=${d:0:4}
        for ext in pcap.gz dump.gz; do
            if [ "$(http_status "$M/$y/${d}1400.$ext")" = 200 ]; then echo "$M/$y/${d}1400.$ext"; return 0; fi
        done
    done
    return 1
}

one() {
    local name=$1 yy=${1#mawi} day url rc
    day=20${yy}0409
    url=$(find_url "$day") || { echo "no MAWI trace near $day" >&2; exit 1; }
    {
        echo "stream: $name"
        echo "source: $url"
        echo "nominal date: $day 14:00 (15 minutes); used: $(basename "$url")"
        echo "item: IPv4 packet; key = (src_ip << 32) | dst_ip, addresses as host-order uint32; packet order"
        echo "filtering: non-IPv4 frames (IPv6, ARP, ...) skipped; VLAN tags stripped"
    } > "$OUT/$name.info"
    rc=0; fetch_conv "$url" "$TMP/$name.keys" "$TMP/$name.log" "gunzip -c" "$BIN/pcap2keys" || rc=$?
    [ $rc -eq 0 ] || { echo "FAILED ($rc): $url" | tee -a "$OUT/$name.info" >&2; exit 1; }
    echo "converter: $(cat "$TMP/$name.log")" >> "$OUT/$name.info"
    rm -f "$TMP/$name.log"
    mv "$TMP/$name.keys" "$OUT/$name.keys"
    finish "$name"
}

names=("$@"); [ ${#names[@]} -eq 0 ] && names=(mawi15 mawi17 mawi19 mawi21 mawi23 mawi25)
for n in "${names[@]}"; do one "$n"; done
