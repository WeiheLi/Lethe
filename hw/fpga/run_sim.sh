#!/bin/bash
# RTL check: the core against its slot-level model (hwmodel.cc) on the first N
# arrivals of a stream, at the field widths of Vigil and of Vigil-B.
#   run_sim.sh STREAM.keys [N=3000000] [W=400] [ADDR_W=11]
set -e
K=$1; N=${2:-3000000}; W=${3:-400}; A=${4:-11}
D=$(dirname "$0"); T=$(mktemp -d)
g++ -O2 -std=c++17 -o $T/hwmodel $D/hwmodel.cc
for cfg in "16 16 0" "10 9 1021"; do
  set -- $cfg
  $T/hwmodel stim "$K" $N $W $A 80 8 $1 $2 $3 $T/stim.txt $T/exp.txt
  iverilog -g2012 -o $T/sim -P vigil_tb.ADDR_W=$A -P vigil_tb.L=80 -P vigil_tb.G=8 \
    -P vigil_tb.TS_W=$1 -P vigil_tb.P_W=$2 -P vigil_tb.CLAMP=$3 $D/vigil_tb.v $D/vigil_core.v
  vvp -n $T/sim +stim=$T/stim.txt +out=$T/got.txt > /dev/null
  if cmp -s $T/exp.txt $T/got.txt; then echo "TS_W=$1 P_W=$2: $(wc -l < $T/exp.txt) reports, identical"; else echo "TS_W=$1 P_W=$2: MISMATCH"; exit 1; fi
done
rm -rf $T
