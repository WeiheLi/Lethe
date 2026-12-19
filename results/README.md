# Results of the runs behind the paper

One line per run, `key=value` fields as printed by `bin/run` (prefixed with the
sweep's configuration). `scripts/report.py results` and
`scripts/figures.py results OUTDIR` turn them into the paper's numbers and
figures. Produced on one machine (4 cores of a 2.1 GHz Xeon) on 2026-12-17.

Numbering follows the KDD version of the paper.

| file | experiment |
|---|---|
| `gt_*_W400.txt`, `silences_*` | Table 4 (App. H), Observations 1-2, Fig. 2 |
| `acc.txt`, `acc_mawi_years.txt` | Fig. 5, Table 1 (Sec. 7.2), Tables 5, 6, 8, 9 (App. J) |
| `google/summary.txt`, `google_week/summary.txt` | Table 2 (Sec. 7.3), Table 10 (App. J) |
| `ablation*.txt`, `sens_*.txt`, `timewin.txt` | Fig. 6 (Sec. 7.4), Fig. 12 and Fig. 10(a)-(d) (App. J) |
| `controlled/summary.txt`, `zipf.txt`, `years.txt`, `ghosts_years_*`, `long_caida.txt` | Fig. 10(f)-(j), App. J |
| `internals_*`, `first_*`, `survival_*` | Sec. 4.3, Fig. 9 (App. D), Sec. 7.4 |
| `vigilt.txt`, `tofino_resources.txt`, `hw_github.txt` | Fig. 8, Table 3 (Sec. 8), App. I |
| `speed_all2.txt`, `speed.txt`, `exact.txt` | Fig. 7 (Sec. 7.5), Fig. 12(b) and Fig. 11 (App. J) |
| `clear.txt`, `filter_sweep.txt`, `cache_count1.txt`, `aae_common.txt` | checks of Sec. 6, Sec. 7.1 and App. H |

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
- `speed_all.txt`: update speed of all ten schemes in one session (Fig. 7(a)), three runs.
- `speed_all2.txt`: Fig. 7, all schemes plus `vigilsimd` (AVX-512VL ranking), one session, three runs.
- `vigilsimd_equivalence.txt`: `vigil` and `vigilsimd` give byte-identical report files at all 72 points
  (8 streams x 9 budgets, seed 1).
