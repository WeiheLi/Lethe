#!/bin/bash
# Checks of the setup (Sec. 6.1) and the remaining robustness statistics.
set -e
cd "$(dirname "$0")"
RES=${RES:-/home/user/exp/results}
J=${JOBS:-4}
BASE=webdocs,github,caida15,caida16,caida18,caida19,mawi19
MEMS=16384,32768,65536,131072,262144,524288,1048576,2097152,4194304
# a reported entry kept under each baseline's own policy (default) against releasing it at once
python3 sweep.py --out "$RES/clear.txt" --streams $BASE --mems $MEMS --seeds 1 --jobs $J \
  --methods pandora:--clear,stable:--clear,hyper:--clear,bloom:--clear,timeout:--clear,filter:--clear,onoff:--clear
# filter+table: the split of memory and the admission threshold
M=""
for sp in 0.2 0.3 0.4 0.5 0.6; do for th in 10 20 30 40 50 60; do M="$M,filter:--split=$sp+--thr=$th"; done; done
python3 sweep.py --out "$RES/filter_sweep.txt" --streams github,caida15,mawi19 --mems 65536,262144,1048576 --seeds 1 --jobs $J --methods ${M#,}
# Vigil-T at the smallest budgets (Fig. 10(a))
python3 sweep.py --out "$RES/vigilt.txt" --streams $BASE --mems 16384,32768 --methods vigilt --jobs $J
# ghosts when items leave for good: the share of the table, per window
f="$RES/internals_years_262144.txt"; [ -f "$f" ] || ../bin/vigil_stats --stream /home/user/exp/streams/caida_years.keys \
  --events /home/user/exp/events/caida_years_W1600_L80_g8.events --W 1600 --mem 262144 --ghosts "$RES/ghosts_years_262144.txt" > "$f"
# Fig. 5(b): survival of ghosts until a late return. At L = 80 a ghost turns dormant only after
# 160 silent windows and almost no item returns that late, so the check uses L = 20 on GitHub.
../bin/gt /home/user/exp/streams/github.keys 400 20 8 /home/user/exp/events/github_W400_L20_g8.events > /dev/null
for m in 262144 1048576 4194304 16777216; do
  f="$RES/survival_github_L20_${m}.txt"; [ -f "$f" ] || ../bin/vigil_stats --stream /home/user/exp/streams/github.keys \
    --events /home/user/exp/events/github_W400_L20_g8.events --L 20 --mem $m --survival "$f" > "$RES/internals_github_L20_${m}_surv.txt"
done
for m in 1048576 4194304; do
  f="$RES/first_caida15_${m}.txt"; [ -s "$f" ] || ../bin/vigil_stats --stream /home/user/exp/streams/caida15.keys \
    --events /home/user/exp/events/caida15_W400_L80_g8.events --mem $m --first > "$f"
done

# Longer streams: 30 minutes of CAIDA 2015 (1,200 windows of 1.5 s) and a week of the Google trace
python3 sweep.py --out "$RES/long_caida.txt" --streams caida15_30m --W 1200 --bounds /home/user/exp/streams/caida15_30m.tbounds --tag time30m \
  --mems 16384,65536,131072,262144,524288,1048576,2097152,4194304 --seeds 1 --jobs $J \
  --methods vigil,vigilb,vigil:--cap,vigilb:--cap,pandora,stable,hyper,bloom,timeout:--hold=1,timeout:--hold=2,filter:--hold=1,filter:--hold=2,onoff,cache:--csplit=0.25,cache:--csplit=0.4
python3 google.py "$RES/google_week" --name google_week --W 2016 --jobs $J --mems 262144,524288,1048576,2097152,4194304 \
  --methods vigil,vigilb,vigil:--cap,vigilb:--cap,pandora,stable,hyper,bloom,timeout:--hold=1,timeout:--hold=2,filter:--hold=1,filter:--hold=2,onoff,cache:--csplit=0.25,cache:--csplit=0.4
# Update speed of the two newer baselines, with Vigil in the same session (Sec. 6.7)
for rep in 1 2 3; do
  python3 sweep.py --out "$RES/speed_new.txt" --tag rep$rep --streams $BASE --mems 16384,65536,262144,1048576,4194304 --seeds 1 --jobs 1 \
    --methods vigil,onoff,cache:--csplit=0.25
done
# The cache started at a count of 1 (the estimate only admits; no false reports), Sec. 6.1
python3 sweep.py --out "$RES/cache_count1.txt" --streams $BASE,mawi25 --mems $MEMS \
  --methods cache:--cinit=0+--csplit=0.25,cache:--cinit=0+--csplit=0.4 --jobs $J
