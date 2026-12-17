#!/bin/bash
# webdocs: FIMI webdocs transaction database. Every term occurrence in file
# order (line by line, left to right); key = term id (uint64).
source "$(dirname "$0")/common.sh"
build
URL=https://fimi.uantwerpen.be/data/webdocs.dat.gz
fetch_conv "$URL" "$TMP/webdocs.keys" "$TMP/webdocs.log" "gunzip -c" "$BIN/ints2keys"
mv "$TMP/webdocs.keys" "$OUT/webdocs.keys"
{
    echo "stream: webdocs"
    echo "source: $URL"
    echo "item: every term id occurrence, file order (line by line, left to right); key = term id"
    echo "converter: $(cat "$TMP/webdocs.log")"
    echo "filtering: none"
} > "$OUT/webdocs.info"
rm -f "$TMP/webdocs.log"
finish webdocs
