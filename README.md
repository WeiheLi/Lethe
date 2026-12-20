# Vigil: detecting vanished items in data streams

This repository holds the code of the paper: Vigil and its bit-packed variant
Vigil-B, the eight baselines it is compared with, an exact table, the ground
truth and scoring, every experiment of the evaluation, a P4 program of the
switch variant Vigil-T, and a Verilog core of Vigil for an FPGA.

An item is *established* once it has appeared in `L` windows of a stream, and
*vanishes* when it then stays silent for `g` windows. Vigil reports each
vanish it catches exactly `g` windows after the item's last arrival, never
reports falsely, and uses a fixed-size table of keyed buckets.

## Layout

```
src/common.h        hashing, the stream (mmap'ed keys, window bounds), the driver loop
src/vigil.h         Vigil (Algorithm 1) and Vigil-B, with the ablation variants
src/vigil_simd.h    Vigil with AVX-512VL ranking (same reports)
src/variants.h      the software model of Vigil-T, and Vigil with five candidates in a cache line
src/baselines.h     Pandora, Stable-Sketch and Hypersistent with a window-end scan,
                    Persistent+Bloom, the timeout table, filter+table, On-Off+scan,
                    the SLRU/TinyLFU cache, the exact table
src/gt.cc           ground truth: every vanish event, stream statistics, silences
src/run.cc          one scheme, one configuration, one pass; matching and metrics
src/vigil_stats.cc  Vigil with instrumentation (ghosts, misses, the model of Sec. 4.3)
tests/ref_vigil.py  an independent reference of Algorithm 1 and of the ground truth
data/               fetch and convert every stream (see data/README.md)
scripts/            sweeps, every experiment (run_all.sh, run_extra.sh), report.py, figures.py
hw/fpga/            vigil_core.v, its testbench, a slot-level model, synthesis script
hw/tofino/          vigil_t.p4 and a register-level emulator of it
```

## Build and test

```
make                         # bin/run, bin/gt, bin/vigil_stats (g++, C++17)
python3 tests/ref_vigil.py 300
```

The test runs Algorithm 1 and the ground truth, written independently in
Python with the same hash functions, on 300 small random streams and checks
that `bin/run` and `bin/gt` produce exactly the same reports and events.

## Running one scheme

A stream is a file of little-endian 64-bit keys, one per arrival
(`data/*.sh` build them). Windows are of equal arrival count unless a bounds
file gives time windows.

```
bin/gt STREAM.keys 400 80 8 STREAM.events
bin/run --stream STREAM.keys --events STREAM.events --method vigil --mem 262144
```

`--method` is one of `vigil vigilsimd vigilb vigilt vigilcl pandora stable
hyper bloom timeout filter onoff cache exact exactwheel`. The output is one line of `key=value`
fields: precision, recall, `f1`, AAE, recall on steady and sparse events and
on first and repeated vanishes, buckets, update speed. Options: `--W --L --g
--d --rho --seed --bounds`, `--hold` (timeout table, filter+table), the Vigil
variants `--no-ladder --aging --grace G --decay-scan --release-now
--no-identity --hold H --cap --drain-any`, `--clear` (release a baseline's
reported entry at once), `--passtimes`, `--matches FILE`, `--reports FILE`.

## Reproducing the paper

```
cd data && ./webdocs.sh && ./caida.sh && ./github.sh && ./google.sh && ./mawi.sh
cd ../scripts && bash run_d3.sh                 # every run of the paper, into results3/
python3 report.py ../results3                   # the numbers of the paper
python3 figures.py ../results3 OUTDIR           # its figures
```

Every row-based scheme uses two rows (`--d 2`, the default of `bin/run`).
`run_all.sh` and `run_extra.sh` are the earlier four-row runs in `results/`.

`results3/README.md` lists every result file with the section or figure it
feeds. All accuracy runs together take about a day on four cores; the
throughput runs should be made alone on a quiet machine.

## Hardware

`hw/fpga/run_sim.sh STREAM.keys` simulates the core with Icarus Verilog on the
first three million arrivals and checks that it emits the same reports, in
the same order, as its slot-level model `hwmodel.cc`, at the field widths of
Vigil and of Vigil-B; `hwmodel score` runs that model on a whole stream.
`synth.tcl` (or `run_vivado.sh` for all sizes) places and routes the core with
Vivado. `hw/tofino/vigil_t.p4` targets Tofino 1; `hw/tofino/compile.sh` compiles
it at the paper's three sizes and prints its resources (results/tofino_resources.txt).
bf-p4c is open source: build p4lang/p4c with `-DENABLE_TOFINO=ON` (the paper used
p4c 1.2.5.20). `emulate.cc` replays the program's register actions on a stream
and checks them against the rule in `src/variants.h`. `scripts/fig_tofino.py`
draws the Tofino workflow figure from the compiler's placement, and
`scripts/fig_fpga.py` the FPGA core's layout (appendix).
