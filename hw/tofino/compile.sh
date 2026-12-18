#!/bin/bash
# Compile vigil_t.p4 for Tofino 1 at 4,096, 16,384 and 65,536 buckets a row.
# Needs bf-p4c: either the Intel P4 Studio SDE, or p4lang/p4c built with
# -DENABLE_TOFINO=ON (the paper's numbers: p4c 1.2.5.20); BFP4C overrides the path.
#   ./compile.sh [OUT=p4_out]
set -e
OUT=${1:-p4_out}; D=$(cd "$(dirname "$0")" && pwd)
for rb in 12 14 16; do
  o=$OUT/rows$rb; mkdir -p $o
  ${BFP4C:-bf-p4c} --target tofino --arch tna -g -DROW_BITS=$rb -o $o $D/vigil_t.p4 2>&1 | tee $o/compile.log
done
# stages, SRAM, TCAM, stateful ALUs, hash bits, logical tables
python3 - "$OUT" <<'PY'
import json, sys
for rb in (12, 14, 16):
    r = json.load(open("%s/rows%d/pipe/logs/resources.json" % (sys.argv[1], rb)))
    st = r["resources"]["mau"]["mau_stages"]
    print("buckets_per_row=%d stages=%d sram=%d tcam=%d stateful_alus=%d hash_bits=%d logical_tables=%d" % (
        1 << rb, len(st), sum(len(s["rams"]["srams"]) for s in st), sum(len(s["tcams"]["tcams"]) for s in st),
        sum(1 for s in st for m in s["meter_alus"]["meters"] if any(u["used_for"] == "stateful_ram" for u in m["usages"])),
        sum(len(s["hash_bits"]["bits"]) for s in st), sum(len(s["logical_tables"]["ids"]) for s in st)))
PY
