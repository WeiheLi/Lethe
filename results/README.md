# Results of the runs behind the paper

One line per run, `key=value` fields as printed by `bin/run` (prefixed with the
sweep's configuration). `scripts/report.py results` and
`scripts/figures.py results OUTDIR` turn them into the paper's numbers and
figures. Produced on one machine (4 cores of a 2.1 GHz Xeon) on 2026-12-17.

| file | experiment |
|---|---|
| `gt_*_W400.txt`, `silences_*` | Table 1, Observations 1-2, Fig. 2 |
| `acc.txt`, `acc_mawi_years.txt` | Fig. 7, Tables 2 and 4 |
| `google/summary.txt` | Table 3 |
| `ablation*.txt`, `sens_*.txt`, `timewin.txt` | Fig. 8, Sec. 6.4-6.5, Fig. 9(a)-(d) |
| `controlled/summary.txt`, `zipf.txt`, `years.txt`, `ghosts_years_*` | Fig. 9(e)-(i), Sec. 6.6 |
| `internals_*`, `first_*`, `survival_*` | Sec. 4.3, Fig. 5, Sec. 6.4 |
| `vigilt.txt`, `hw_github.txt` | Fig. 10, Sec. 5 and 6.8 |
| `speed.txt`, `exact.txt` | Sec. 6.7, Table 5 |
| `clear.txt`, `filter_sweep.txt`, `aae_common.txt` | checks of Sec. 6.1-6.2 |

`speed.txt` was measured with a build of `src/vigil.h` that computed the rank
in floating point; the current integer version reports exactly the same
results and runs a few percent faster.
The ablation rows of Aging protection come from that build too; the integer
version rounds its rank L^2/P down, which can change the order of ties.

## New baselines, ghost cap, longer streams
- `acc.txt` (also): On-Off+scan (`onoff`), the SLRU/TinyLFU cache (`cache`, sketch share 0.25 or 0.4; the better
  one by F1 per point counts), and Vigil/Vigil-B with the ghost cap (`--cap`), on the eight streams, 3 seeds.
  `NEWBASE=1 python3 scripts/report.py accuracy` adds the two baselines to the comparison.
- `long_caida.txt`: 30 minutes of CAIDA 2015 (1,200 windows of 1.5 s, L=80, g=8), seed 1.
- `google_week/summary.txt`: the first 7 days of the Google trace (2,016 five-minute windows, L=12, g=2), 3 seeds.
- `speed_new.txt`: update speed of Vigil, On-Off+scan and the cache (sketch share 0.25), one session, three runs.
- `controlled/summary.txt`, `zipf.txt`, `years.txt`, `acc_mawi_years.txt`, `sens_L.txt`, `sens_g.txt`, `clear.txt`
  include the two new baselines.
- `cache_count1.txt`: the cache started at a count of 1 (`--cinit 0`), 3 seeds.
- `speed_all.txt`: update speed of all ten schemes in one session (Fig. 11(a)), three runs.
- `speed_all2.txt`: Fig. 11(a), all schemes plus `vigilsimd` (AVX-512VL ranking), one session, three runs.
- `vigilsimd_equivalence.txt`: `vigil` and `vigilsimd` give byte-identical report files at all 72 points
  (8 streams x 9 budgets, seed 1).
