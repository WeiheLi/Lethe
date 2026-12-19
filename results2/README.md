# Results of the runs behind the paper (two rows)

Every row-based scheme (Vigil, Vigil-B and the baselines) uses d=2 rows.
`scripts/run_d2.sh` produced these files in one pass on one machine (4 cores
of a 2.1 GHz Xeon), 2026-12-18/19; Vigil with eight rows in
`speed_kb50.txt` was timed afterwards in the same session, alone.
`results/` holds the earlier four-row runs and is kept for reference only.

One line per run, `key=value` fields as printed by `bin/run` (prefixed with
the sweep's configuration). `scripts/report.py results2` and
`scripts/figures.py results2 OUTDIR` turn them into the paper's numbers and
figures. `vigilt.txt` is copied from `results/`: Vigil-T has two rows in
both runs.

Numbering follows the KDD version of the paper.

| file | experiment |
|---|---|
| `acc_kb50.txt` | Fig. 5 (Sec. 7.1): 50 to 300 KB |
| `acc.txt`, `acc_mawi_years.txt` | Fig. 6 (Sec. 7.2), Figs. 12 and 15 (App. J), App. K |
| `google/`, `google_release/`, `google_week/` | Fig. 8 (Sec. 7.3), Fig. 18 (App. J) |
| `ablation*.txt`, `sens_*.txt`, `timewin.txt` | Fig. 7 (Sec. 7.4), Fig. 17 (App. J) |
| `controlled_w/`, `zipf.txt`, `years.txt`, `ghosts_years_*`, `long_caida.txt` | Fig. 13 (App. J) |
| `internals_*`, `first_*`, `survival_*`, `model_*` | Sec. 4, Fig. 11 (App. D), Fig. 14 (App. J) |
| `vigilt.txt`, `tofino_emulate_W400.txt` | Fig. 10, Sec. 8, App. I (P4 emulation equals the rule) |
| `speed_kb50.txt`, `exact.txt` | Fig. 9 (Sec. 7.5), Figs. 16 and 17(b) (App. J) |
| `clear.txt`, `filter_sweep.txt`, `cache_count1.txt`, `aae_common.txt` | checks of Sec. 7.1 and App. H |
| `acc_kb50_rows.txt` (`scripts/rows_tuned.py`) | baselines and Vigil with 1 and 4 rows, Sec. 7.1, App. H |
| `acc_kb50_adaptive.txt`, `acc_adaptive.txt` (`scripts/adaptive_cmp.py`) | adaptive timeout table, Sec. 7.1, App. H |
| (`scripts/stats_kb50.py` on `acc_kb50.txt`) | per-seed wins and bootstrap interval, Sec. 7.1 |
| `matches/*.out` (`scripts/run_matches.sh`, `scripts/item_recall.py`; the per-event flags `*.bin` are rebuilt, not kept) | items counted once, bootstrap over time segments, Sec. 7.1, App. J |
