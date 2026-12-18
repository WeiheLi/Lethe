#!/bin/bash
# Compile vigil_t.p4 for Tofino 1 at 4,096, 16,384 and 65,536 buckets a row.
# Needs the Intel P4 Studio / open-p4studio SDE ($SDE, $SDE_INSTALL set).
#   ./compile.sh [OUT=p4_out]
set -e
OUT=${1:-p4_out}; D=$(cd "$(dirname "$0")" && pwd)
for rb in 12 14 16; do
  o=$OUT/rows$rb; mkdir -p $o
  bf-p4c --target tofino --arch tna -DROW_BITS=$rb -o $o $D/vigil_t.p4 2>&1 | tee $o/compile.log
  # stages, SRAM, TCAM, stateful ALUs, hash bits, logical tables
  find $o -name "resources.json" -o -name "*.summary" | head
done
