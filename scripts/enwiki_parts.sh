#!/bin/bash
# Stream the 12 monthly English Wikipedia edit-history files of 2024 and keep "timestamp<TAB>user_text" of each
# created revision (1-based columns: 3 event_entity = revision, 4 event_type = create, 5 timestamp, 9 user text).
# Four months at a time; a month whose download or decompression fails is retried, never kept partial.
OUT=${1:-/home/user/exp/raw/enwiki}; mkdir -p $OUT
B=https://dumps.wikimedia.org/other/mediawiki_history/2026-11/enwiki
month() {
  for try in 1 2 3; do
    set -o pipefail
    if curl -s -f -L $B/2026-11.enwiki.2024-$1.tsv.bz2 | bzcat | awk -F'\t' '$3=="revision" && $4=="create" {print $5 "\t" $9}' > $OUT/2024-$1.txt.tmp; then
      mv $OUT/2024-$1.txt.tmp $OUT/2024-$1.txt; echo "2024-$1 $(wc -l < $OUT/2024-$1.txt)"; return 0; fi
    echo "2024-$1 failed (try $try)"; sleep 10
  done; return 1
}
for mm in 01 02 03 04 05 06 07 08 09 10 11 12; do
  month $mm &
  [ $(jobs -r | wc -l) -ge 4 ] && wait -n
done; wait
