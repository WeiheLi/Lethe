#!/bin/bash
# Every experiment of the paper, in order. Results go to $RES (one line per
# run, key=value fields); scripts/report.py turns them into the numbers,
# tables and figures of the paper. Streams are built with data/*.sh and
# scripts/gen_streams.py. Each step skips runs already in its results file.
set -e
cd "$(dirname "$0")"
RES=${RES:-/home/user/exp/results}
J=${JOBS:-4}
mkdir -p "$RES"
BASE=webdocs,github,caida15,caida16,caida18,caida19,mawi19        # the seven base streams
ALL=$BASE,mawi25
MEMS=16384,32768,65536,131072,262144,524288,1048576,2097152,4194304
METHODS=vigil,vigilb,pandora,stable,lasso,hyper,bloom,timeout:--hold=1,timeout:--hold=2,filter:--hold=1,filter:--hold=2,onoff,cache:--csplit=0.25,cache:--csplit=0.4

step() { echo "== $*" >&2; }

# Table 1 and Observations 1-2 (Sec. 2.2): stream statistics and silences
step stats
for s in ${ALL//,/ }; do
  [ -f "$RES/silences_${s}_W400.txt" ] || ../bin/gt /home/user/exp/streams/$s.keys 400 80 8 /home/user/exp/events/${s}_W400_L80_g8.events --silences "$RES/silences_${s}_W400.txt" > "$RES/gt_${s}_W400.txt"
  [ -f "$RES/silences_${s}_W1600.txt" ] || ../bin/gt /home/user/exp/streams/$s.keys 1600 320 8 /home/user/exp/events/${s}_W1600_L320_g8.events --silences "$RES/silences_${s}_W1600.txt" > "$RES/gt_${s}_W1600.txt"
done

# Fig. 7, Tables 2 and 4: accuracy on the real-world streams
step accuracy
python3 sweep.py --out "$RES/acc.txt" --streams $ALL --mems $MEMS --methods $METHODS,vigil:--cap,vigilb:--cap --jobs $J
# four more years of the MAWI link
python3 sweep.py --out "$RES/acc_mawi_years.txt" --streams mawi15,mawi17,mawi21,mawi23 --mems $MEMS --methods $METHODS --jobs $J

# Table 3: the cluster stream with recorded causes
step google
python3 google.py "$RES/google" --jobs $J

# Fig. 8(a): ablation of the two techniques (base streams, 64 KB, 256 KB, 1 MB)
step ablation
AB=65536,262144,1048576
python3 sweep.py --out "$RES/ablation.txt" --streams $BASE --mems $AB --jobs $J \
  --methods vigil:--no-ladder,vigil:--aging,vigil:--decay-scan,vigil:--release-now,vigil:--no-identity,vigil:--cap,vigil:--drain-any
python3 sweep.py --out "$RES/ablation_grace.txt" --streams $BASE --mems $AB --seeds 1 --jobs $J \
  --methods vigil:--grace=1,vigil:--grace=2,vigil:--grace=4,vigil:--grace=8,vigil:--grace=16,vigil:--grace=32,vigil:--grace=64
python3 sweep.py --out "$RES/ablation_hold.txt" --streams $BASE --mems $AB --seeds 1 --jobs $J \
  --methods vigil:--hold=16,vigil:--hold=32,vigil:--hold=64,vigil:--hold=128,vigil:--hold=256

# Fig. 8(b), (d): rows d and the constant rho
step sensitivity
python3 sweep.py --out "$RES/sens_d.txt" --streams $BASE --mems $AB --jobs $J --methods vigil:--d=1,vigil:--d=2,vigil:--d=8
python3 sweep.py --out "$RES/sens_rho.txt" --streams $BASE --mems $AB --jobs $J \
  --methods vigil:--rho=0.5,vigil:--rho=1,vigil:--rho=1.5,vigil:--rho=3,vigil:--rho=4,vigil:--rho=8

# Fig. 9(a)-(d): the threshold L and the silence g, every scheme, 256 KB
for L in 40 60 100 120; do
  python3 sweep.py --out "$RES/sens_L.txt" --streams webdocs,caida19 --mems 262144 --methods $METHODS --L $L --jobs $J
done
for g in 4 6 12 16; do
  python3 sweep.py --out "$RES/sens_g.txt" --streams webdocs,caida19 --mems 262144 --methods $METHODS --g $g --jobs $J
done
# time windows of 1.5 s on CAIDA-19
python3 sweep.py --out "$RES/timewin.txt" --streams caida19 --mems $MEMS --methods vigil --bounds /home/user/exp/streams/caida19.tbounds --tag time --jobs $J

# Fig. 9(e)-(i): controlled streams; Zipf streams; items that leave for good
step robustness
S=${STREAMS:-/home/user/exp/streams}
[ -f $S/ctl_e.bounds ] || python3 -I gen_streams.py controlled
[ -f $S/zipf06.keys ] || python3 -I gen_streams.py zipf
[ -f $S/caida_years.keys ] || python3 -I gen_streams.py years
python3 controlled.py "$RES/controlled_w" --jobs $J
python3 sweep.py --out "$RES/zipf.txt" --streams zipf06,zipf09,zipf12,zipf15 --mems $MEMS --methods $METHODS --jobs $J
python3 sweep.py --out "$RES/years.txt" --streams caida_years --W 1600 --mems 262144,1048576 --jobs $J \
  --methods $METHODS,vigil:--cap,vigil:--hold=64,vigil:--hold=128,vigil:--hold=256

# Vigil's internal statistics (Secs. 4.3, 6.4, 6.6) and the model of Fig. 5
step internals
for s in ${BASE//,/ }; do for m in 65536 262144 1048576; do
  f="$RES/internals_${s}_${m}.txt"; [ -f "$f" ] || ../bin/vigil_stats --stream /home/user/exp/streams/$s.keys \
    --events /home/user/exp/events/${s}_W400_L80_g8.events --mem $m --model "$RES/model_${s}_${m}_d4.txt" > "$f"
done; done
for s in github caida15; do for d in 1 2; do
  f="$RES/internals_${s}_262144_d$d.txt"; [ -f "$f" ] || ../bin/vigil_stats --stream /home/user/exp/streams/$s.keys \
    --events /home/user/exp/events/${s}_W400_L80_g8.events --mem 262144 --d $d --model "$RES/model_${s}_262144_d$d.txt" > "$f"
done; done
for m in 262144 1048576 4194304; do
  f="$RES/first_caida15_${m}.txt"; [ -f "$f" ] || ../bin/vigil_stats --stream /home/user/exp/streams/caida15.keys \
    --events /home/user/exp/events/caida15_W400_L80_g8.events --mem $m --first > "$f"
done

# AAE on the events that Vigil and three sketches all find (Sec. 6.2), 256 KB, seed 1
mkdir -p "$RES/aae"
for s in ${BASE//,/ }; do for m in vigil pandora stable hyper; do
  [ -f "$RES/aae/${s}_$m.rep" ] || ../bin/run --stream /home/user/exp/streams/$s.keys --events /home/user/exp/events/${s}_W400_L80_g8.events \
    --method $m --mem 262144 --seed 1 --reports "$RES/aae/${s}_$m.rep" > "$RES/aae/${s}_$m.out"
done; done
python3 aae_common.py "$RES/aae" > "$RES/aae_common.txt"

# Hardware checks (Secs. 5 and 6.8): the FPGA schedule on GitHub, and the P4 emulation
g++ -O2 -std=c++17 -o ../bin/hwmodel ../hw/fpga/hwmodel.cc
g++ -O2 -std=c++17 -o ../bin/emulate ../hw/tofino/emulate.cc
../bin/hwmodel score /home/user/exp/streams/github.keys 400 13 80 8 16 16 0 /home/user/exp/events/github_W400_L80_g8.events
for s in caida15 github; do ../bin/emulate /home/user/exp/streams/$s.keys 3000000 64 20 4 4096; ../bin/emulate /home/user/exp/streams/$s.keys 3000000 128 40 8 4096; done

# Fig. 10: the switch variant's accuracy and resubmissions
step tofino
python3 sweep.py --out "$RES/vigilt.txt" --streams $BASE --mems 65536,131072,262144,524288,1048576,2097152,4194304 --methods vigilt --jobs $J

# Throughput (Sec. 6.7): run alone on a quiet machine, one job at a time
step throughput
TM=16384,65536,262144,1048576,4194304
for rep in 1 2 3; do
  python3 sweep.py --out "$RES/speed.txt" --tag rep$rep --streams $BASE --mems $TM --seeds 1 --jobs 1 \
    --methods vigil,vigilb,vigilcl,pandora,stable,hyper,bloom,timeout,filter,vigil:--d=1,vigil:--d=2,vigil:--d=8
done
# Fig. 11(a): every scheme, and Vigil with vectorized ranking, in one session
for rep in 1 2 3; do
  python3 sweep.py --out "$RES/speed_all2.txt" --tag rep$rep --streams $BASE --mems $TM --seeds 1 --jobs 1 \
    --methods vigil,vigilsimd,vigilb,pandora,stable,lasso,hyper,bloom,timeout,filter,onoff,cache:--csplit=0.25
done
python3 sweep.py --out "$RES/exact.txt" --streams $BASE --mems 1048576 --seeds 1 --jobs 1 \
  --methods exact:--passtimes,exactwheel:--passtimes,vigil:--passtimes
