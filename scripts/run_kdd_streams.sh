#!/bin/bash
# The runs of the main comparison and its statistics on the two data-mining streams (Stack Overflow, Amazon
# reviews), appended to the result files of run_d3.sh; runs already present are skipped.
cd "$(dirname "$0")"
RES=${RES:-/home/user/lethe/results3}; J=${JOBS:-4}; NEW=${NEW:-amazon}
MEMS=16384,32768,65536,131072,262144,524288,1048576,2097152,4194304
KB=51200,102400,153600,204800,256000,307200
METHODS=vigil,vigilb,pandora,stable,hyper,bloom,timeout:--hold=1,timeout:--hold=2,filter:--hold=1,filter:--hold=2,onoff,cache:--csplit=0.25,cache:--csplit=0.4
echo "== main"; python3 sweep.py --out "$RES/acc_kb50.txt" --streams $NEW --mems $KB --methods $METHODS --jobs $J
echo "== full"; python3 sweep.py --out "$RES/acc.txt" --streams $NEW --mems $MEMS --methods $METHODS --jobs $J
echo "== rows"; M=""; for d in 1 4; do for b in vigil: pandora: stable: bloom: timeout:--hold=1+ timeout:--hold=2+ filter:--hold=1+ filter:--hold=2+ cache:--csplit=0.25+ cache:--csplit=0.4+; do M="$M,${b}--d=$d"; done; done
python3 sweep.py --out "$RES/acc_kb50_rows.txt" --streams $NEW --mems $KB --methods ${M#,} --jobs $J
echo "== adaptive"
python3 sweep.py --out "$RES/acc_kb50_adaptive.txt" --streams $NEW --mems $KB --methods adaptive:--hold=8,adaptive:--hold=16,adaptive:--hold=32 --jobs $J
python3 sweep.py --out "$RES/acc_adaptive.txt" --streams $NEW --mems 524288,1048576,2097152,4194304 --methods adaptive:--hold=8,adaptive:--hold=16,adaptive:--hold=32 --jobs $J
echo "== matches"; RES=$RES bash run_matches.sh
echo "== done"
