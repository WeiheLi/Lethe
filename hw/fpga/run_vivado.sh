#!/bin/bash
# Place and route vigil_core at the paper's five sizes, for Vigil and Vigil-B,
# four runs each (placement/route directives differ); prints the median clock.
#   ./run_vivado.sh [PERIOD_NS=5] [OUT=vivado_out]
set -e
P=${1:-5}; OUT=${2:-vivado_out}; D=$(cd "$(dirname "$0")" && pwd)
RUNS=("Default Default" "Explore Default" "WLDrivenBlockPlacement Default" "Default ExtraNetDelay_high")
for v in "vigil 16 16 0" "vigilb 10 9 1021"; do
  set -- $v; name=$1; ts=$2; pw=$3; cl=$4
  for aw in 9 10 11 12 13; do
    for i in 0 1 2 3; do
      set -- ${RUNS[$i]}
      o=$OUT/${name}_a${aw}_r$i
      [ -f $o/result.txt ] || vivado -mode batch -nojournal -nolog -source $D/synth.tcl \
          -tclargs $aw $P $o $ts $pw $cl $1 $2 > /dev/null
    done
    echo "$name buckets=$((2 << aw)) fmax_mhz(median of 4)=$(grep -h -o 'fmax_mhz [0-9.]*' $OUT/${name}_a${aw}_r*/result.txt | awk '{print $2}' | sort -n | awk '{a[NR]=$1} END{print (a[2]+a[3])/2}')"
    grep -E "CLB LUTs|CLB Registers|Block RAM Tile|DSPs" $OUT/${name}_a${aw}_r0/util.rpt | head -4
  done
done
