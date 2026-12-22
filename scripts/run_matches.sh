#!/bin/bash
# Per-event match flags (one byte per ground-truth event) for every scheme from 50 to 300 KB, seed 1,
# into $RES/matches/ (default results3), for the per-item recall and the bootstrap over time segments (App. J).
cd "$(dirname "$0")/.."
OUT=${RES:-results3}/matches; mkdir -p $OUT
for s in webdocs github caida15 caida16 caida18 caida19 mawi19 mawi25 amazon movies citibike enwiki; do
 for m in 51200 102400 153600 204800 256000 307200; do
  for meth in vigil vigilb pandora stable hyper bloom timeout:1 timeout:2 filter:1 filter:2 onoff cache:0.25 cache:0.4; do
   name=${meth%%:*}; opt=${meth#*:}; tag=${meth/:/_}
   extra=""
   [ "$name" = timeout -o "$name" = filter ] && extra="--hold $opt"
   [ "$name" = cache ] && extra="--csplit $opt"
   [ -s $OUT/${s}_${m}_${tag}.out ] && continue
   echo "bin/run --stream /home/user/exp/streams/$s.keys --events /home/user/exp/events/${s}_W400_L80_g8.events --method $name $extra --mem $m --seed 1 --matches $OUT/${s}_${m}_${tag}.bin > $OUT/${s}_${m}_${tag}.out"
  done
 done
done | xargs -P 4 -I{} bash -c "{}"
echo MDONE
