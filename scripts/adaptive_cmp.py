"""App. H check: the adaptive timeout table (per-item timeout max(g, k x mean gap), k in {8, 16, 32},
best per point) against Vigil and the eight baselines. usage: python3 adaptive_cmp.py [RESULTS_DIR]"""
import os, sys, statistics as st
RES = sys.argv[1] if len(sys.argv) > 1 else "../results2"
sys.argv = ["x", RES]; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import report as R
from collections import defaultdict
def best_adaptive(fname):
    by = defaultdict(list)
    for r in R.load(fname):
        by[(r["stream"], int(r["mem"]), r["variant"])].append(float(r["f1"]))
    out = {}
    for (s, m, v), f in by.items():
        out[(s, m)] = max(out.get((s, m), 0), sum(f) / len(f))
    return out
for main, ad, MS in (("acc_kb50.txt", "acc_kb50_adaptive.txt", [51200 * i for i in range(1, 7)]),
                     ("acc.txt", "acc_adaptive.txt", [524288, 1048576, 2097152, 4194304])):
    if not os.path.exists(os.path.join(RES, ad)):
        continue
    t = R.scheme_table(R.load(main)); a = best_adaptive(ad)
    beats_best, gv, ga, trail = 0, [], [], []
    for s in R.ALL:
        for m in MS:
            if (s, m) not in a:
                continue
            b, who = R.best_baseline(t, s, m); v = t[(s, m, "vigil")]
            beats_best += a[(s, m)] > b
            if max(v, a[(s, m)]) >= 0.01:
                gv.append(v / a[(s, m)] - 1); ga.append(a[(s, m)] / b - 1)
            if a[(s, m)] > v:
                trail.append((s, m, round(v, 4), round(a[(s, m)], 4)))
    print(main, "points", len(gv), "adaptive best baseline at", beats_best, "points; adaptive vs best other baseline mean %.3f;" % st.mean(ga),
          "Vigil over adaptive mean %.3f min %.3f" % (st.mean(gv), min(gv)), "Vigil trails adaptive at", trail)
