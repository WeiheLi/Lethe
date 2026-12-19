#!/bin/bash
# Every experiment of the paper with the unified rule (an entry is dormant once s > rho * min(P, L)) and two rows
# for every row-based scheme (the defaults of bin/run), into $RES, in order of priority; then the timed runs, one job
# at a time. Steps skip runs already done (seed_d3.py copies the unchanged baseline runs of results2).
cd "$(dirname "$0")"
RES=${RES:-/home/user/lethe/results3}; J=${JOBS:-4}; mkdir -p "$RES"
BASE=webdocs,github,caida15,caida16,caida18,caida19,mawi19; ALL=$BASE,mawi25
MEMS=16384,32768,65536,131072,262144,524288,1048576,2097152,4194304
KB=51200,102400,153600,204800,256000,307200
METHODS=vigil,vigilb,pandora,stable,hyper,bloom,timeout:--hold=1,timeout:--hold=2,filter:--hold=1,filter:--hold=2,onoff,cache:--csplit=0.25,cache:--csplit=0.4
step() { echo "== $(date +%H:%M) $*"; }
step main; python3 sweep.py --out "$RES/acc_kb50.txt" --streams $ALL --mems $KB --methods $METHODS --jobs $J
step full; python3 sweep.py --out "$RES/acc.txt" --streams $ALL --mems $MEMS --methods $METHODS --jobs $J
step google; python3 google.py "$RES/google" --jobs $J --mems 262144,524288,1048576,2097152,4194304 --methods $METHODS
step ablation; AB=65536,262144,1048576
python3 sweep.py --out "$RES/ablation.txt" --streams $BASE --mems $AB --jobs $J \
  --methods vigil:--no-ladder,vigil:--aging,vigil:--decay-scan,vigil:--release-now,vigil:--no-identity,vigil:--no-cap,vigil:--drain-any
python3 sweep.py --out "$RES/ablation_grace.txt" --streams $BASE --mems $AB --seeds 1 --jobs $J \
  --methods vigil:--grace=1,vigil:--grace=2,vigil:--grace=4,vigil:--grace=8,vigil:--grace=16,vigil:--grace=32,vigil:--grace=64
python3 sweep.py --out "$RES/ablation_hold.txt" --streams $BASE --mems $AB --seeds 1 --jobs $J \
  --methods vigil:--hold=16,vigil:--hold=32,vigil:--hold=64,vigil:--hold=128,vigil:--hold=256
step sensitivity
python3 sweep.py --out "$RES/sens_d.txt" --streams $BASE --mems $AB --jobs $J --methods vigil:--d=1,vigil:--d=4,vigil:--d=8
python3 sweep.py --out "$RES/sens_rho.txt" --streams $BASE --mems $AB --jobs $J \
  --methods vigil:--rho=0.5,vigil:--rho=1,vigil:--rho=1.5,vigil:--rho=3,vigil:--rho=4,vigil:--rho=8
for L in 40 60 100 120; do python3 sweep.py --out "$RES/sens_L.txt" --streams webdocs,caida19 --mems 262144 --methods $METHODS --L $L --jobs $J; done
for g in 4 6 12 16; do python3 sweep.py --out "$RES/sens_g.txt" --streams webdocs,caida19 --mems 262144 --methods $METHODS --g $g --jobs $J; done
python3 sweep.py --out "$RES/timewin.txt" --streams caida19 --mems $MEMS --methods vigil --bounds /home/user/exp/streams/caida19.tbounds --tag time --jobs $J
step tofino
python3 sweep.py --out "$RES/vigilt.txt" --streams $BASE --mems $MEMS --methods vigilt --jobs $J
for s in ${BASE//,/ }; do echo "stream=$s W=400 L=80 g=8 rowsize=4096 $(../bin/emulate /home/user/exp/streams/$s.keys 0 400 80 8 4096 | tail -1)"; done > "$RES/tofino_emulate_W400.txt"
step rows_adaptive
M=""; for d in 1 4; do for b in vigil: pandora: stable: bloom: timeout:--hold=1+ timeout:--hold=2+ filter:--hold=1+ filter:--hold=2+ cache:--csplit=0.25+ cache:--csplit=0.4+; do M="$M,${b}--d=$d"; done; done
python3 sweep.py --out "$RES/acc_kb50_rows.txt" --streams $ALL --mems $KB --methods ${M#,} --jobs $J
python3 sweep.py --out "$RES/acc_kb50_adaptive.txt" --streams $ALL --mems $KB --methods adaptive:--hold=8,adaptive:--hold=16,adaptive:--hold=32 --jobs $J
python3 sweep.py --out "$RES/acc_adaptive.txt" --streams $ALL --mems 524288,1048576,2097152,4194304 --methods adaptive:--hold=8,adaptive:--hold=16,adaptive:--hold=32 --jobs $J
python3 google.py "$RES/google_release" --jobs $J --mems 1048576 --methods vigil:--release-now
RES=$RES bash run_matches.sh
step mawi_years; python3 sweep.py --out "$RES/acc_mawi_years.txt" --streams mawi15,mawi17,mawi21,mawi23 --mems $MEMS --methods $METHODS --jobs $J
step robustness
python3 controlled.py "$RES/controlled_w" --jobs $J
python3 sweep.py --out "$RES/zipf.txt" --streams zipf06,zipf09,zipf12,zipf15 --mems $MEMS --methods $METHODS --jobs $J
python3 sweep.py --out "$RES/years.txt" --streams caida_years --W 1600 --mems 262144,1048576 --jobs $J \
  --methods $METHODS,vigil:--no-cap,vigil:--hold=64,vigil:--hold=128,vigil:--hold=256
python3 sweep.py --out "$RES/long_caida.txt" --streams caida15_30m --W 1200 --bounds /home/user/exp/streams/caida15_30m.tbounds --tag time30m \
  --mems 16384,65536,131072,262144,524288,1048576,2097152,4194304 --seeds 1 --jobs $J --methods $METHODS
python3 google.py "$RES/google_week" --name google_week --W 2016 --jobs $J --mems 262144,524288,1048576,2097152,4194304 --methods $METHODS
step internals
for s in ${BASE//,/ }; do for m in 65536 262144 1048576; do
  f="$RES/internals_${s}_${m}.txt"; [ -f "$f" ] || ../bin/vigil_stats --stream /home/user/exp/streams/$s.keys \
    --events /home/user/exp/events/${s}_W400_L80_g8.events --mem $m --model "$RES/model_${s}_${m}_d2.txt" > "$f"
done; done
for s in github caida15; do for d in 1 4; do
  f="$RES/internals_${s}_262144_d$d.txt"; [ -f "$f" ] || ../bin/vigil_stats --stream /home/user/exp/streams/$s.keys \
    --events /home/user/exp/events/${s}_W400_L80_g8.events --mem 262144 --d $d --model "$RES/model_${s}_262144_d$d.txt" > "$f"
done; done
f="$RES/internals_years_262144.txt"; [ -f "$f" ] || ../bin/vigil_stats --stream /home/user/exp/streams/caida_years.keys \
  --events /home/user/exp/events/caida_years_W1600_L80_g8.events --W 1600 --mem 262144 --ghosts "$RES/ghosts_years_262144.txt" > "$f"
for m in 262144 1048576 4194304 16777216; do
  f="$RES/survival_github_L20_${m}.txt"; [ -f "$f" ] || ../bin/vigil_stats --stream /home/user/exp/streams/github.keys \
    --events /home/user/exp/events/github_W400_L20_g8.events --L 20 --mem $m --survival "$f" > "$RES/internals_github_L20_${m}_surv.txt"
done
for m in 262144 1048576 4194304; do
  f="$RES/first_caida15_${m}.txt"; [ -s "$f" ] || ../bin/vigil_stats --stream /home/user/exp/streams/caida15.keys \
    --events /home/user/exp/events/caida15_W400_L80_g8.events --mem $m --first > "$f"
done
step checks
python3 sweep.py --out "$RES/clear.txt" --streams $BASE --mems $MEMS --seeds 1 --jobs $J \
  --methods pandora:--clear,stable:--clear,hyper:--clear,bloom:--clear,timeout:--clear,filter:--clear,onoff:--clear
M=""; for sp in 0.2 0.3 0.4 0.5 0.6; do for th in 10 20 30 40 50 60; do M="$M,filter:--split=$sp+--thr=$th"; done; done
python3 sweep.py --out "$RES/filter_sweep.txt" --streams github,caida15,mawi19 --mems 65536,262144,1048576 --seeds 1 --jobs $J --methods ${M#,}
python3 sweep.py --out "$RES/cache_count1.txt" --streams $ALL --mems $MEMS --methods cache:--cinit=0+--csplit=0.25,cache:--cinit=0+--csplit=0.4 --jobs $J
mkdir -p "$RES/aae"
for s in ${BASE//,/ }; do for m in vigil pandora stable hyper; do
  [ -f "$RES/aae/${s}_$m.rep" ] || ../bin/run --stream /home/user/exp/streams/$s.keys --events /home/user/exp/events/${s}_W400_L80_g8.events \
    --method $m --mem 262144 --seed 1 --reports "$RES/aae/${s}_$m.rep" > "$RES/aae/${s}_$m.out"
done; done
python3 aae_common.py "$RES/aae" > "$RES/aae_common.txt"
step speed
for rep in 1 2 3; do
  python3 sweep.py --out "$RES/speed_kb50.txt" --tag rep$rep --streams $BASE --mems $KB --seeds 1 --jobs 1 \
    --methods vigil,vigilb,pandora,stable,hyper,bloom,timeout,filter,onoff,cache:--csplit=0.25,vigil:--d=1,vigil:--d=4,vigil:--d=8
done
python3 sweep.py --out "$RES/exact.txt" --streams $BASE --mems 1048576 --seeds 1 --jobs 1 \
  --methods exact:--passtimes,exactwheel:--passtimes,vigil:--passtimes
step done
