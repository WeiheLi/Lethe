"""App. H check: every baseline with rows (Pandora+scan, Stable+scan, Persistent+Bloom, timeout table,
filter+table, cache) also run with 1 and 4 rows (acc_kb50_rows.txt) and, at each point, given its best
row count; Vigil keeps d=2. usage: python3 rows_tuned.py [RESULTS_DIR]"""
import os, sys, statistics as st
from collections import defaultdict
RES = sys.argv[1] if len(sys.argv) > 1 else "../results2"
sys.argv = ["x", RES]; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import report as R

def table(fname):
    by = defaultdict(list)
    for r in R.load(fname):
        by[(r["stream"], int(r["mem"]), r["variant"])].append(float(r["f1"]))
    return {k: sum(v) / len(v) for k, v in by.items()}

base = table("acc_kb50.txt"); rows = table("acc_kb50_rows.txt")
MS = [51200 * i for i in range(1, 7)]
def sch(v):
    return v.split(":")[0]
def dof(v):
    for o in v.split(":")[1:] if ":" in v else []:
        for p in o.split("+"):
            if p.startswith("--d="):
                return int(p[4:])
    return 2
gains, gains2, best_d, trail = [], [], defaultdict(int), []
for s in R.ALL:
    for m in MS:
        cand = defaultdict(dict)            # scheme -> d -> best F1 over its other settings
        for src in (base, rows):
            for (ss, mm, v), f in src.items():
                if ss != s or mm != m or sch(v) not in R.BASELINES:
                    continue
                d = dof(v)
                cand[sch(v)][d] = max(cand[sch(v)].get(d, 0), f)
        b2 = max(c.get(2, 0) for c in cand.values())
        bt = max(max(c.values()) for c in cand.values())
        who = max(((max(c.values()), k, max(c, key=c.get)) for k, c in cand.items()))
        best_d[(who[1], who[2])] += 1
        vg = base[(s, m, "vigil")]
        if bt >= 0.01 or vg >= 0.01:
            gains.append(vg / bt - 1); gains2.append(vg / b2 - 1)
        if vg < bt:
            trail.append((s, m, round(vg, 4), round(bt, 4), who[1], who[2]))
        for k, c in cand.items():
            pass
print("points", len(gains), "mean gain vs tuned rows %.3f (vs two rows %.3f), min %.3f" % (st.mean(gains), st.mean(gains2), min(gains)))
print("best tuned baseline (scheme, rows): count", dict(best_d))
print("Vigil trails tuned best at", len(trail), trail)
# per scheme: how often does a row count other than 2 help, and by how much on average
for k in ["pandora", "stable", "bloom", "timeout", "filter", "cache"]:
    ch = []
    for s in R.ALL:
        for m in MS:
            c = defaultdict(float)
            for src in (base, rows):
                for (ss, mm, v), f in src.items():
                    if ss == s and mm == m and sch(v) == k:
                        c[dof(v)] = max(c[dof(v)], f)
            if c.get(2, 0) >= 0.01:
                ch.append(max(c.values()) / c[2] - 1)
    print(k, "mean gain of best rows over 2 rows %.3f max %.3f" % (st.mean(ch), max(ch)))

# one row count per baseline, chosen by its mean F1 over all 48 points (no per-point oracle)
allf = defaultdict(lambda: defaultdict(list))
pt = {}
for s in R.ALL:
    for m in MS:
        for src in (base, rows):
            for (ss, mm, v), f in src.items():
                if ss == s and mm == m and sch(v) in R.BASELINES:
                    k = (sch(v), dof(v)); pt[(s, m, k)] = max(pt.get((s, m, k), 0), f)
for (s, m, k), f in pt.items():
    allf[k[0]][k[1]].append(f)
fixed = {b: max(ds, key=lambda d: st.mean(ds[d])) for b, ds in allf.items()}
print("fixed row count per baseline:", fixed)
g3, tr3 = [], []
for s in R.ALL:
    for m in MS:
        bt = max(pt.get((s, m, (b, fixed[b])), 0) for b in fixed)
        vg = base[(s, m, "vigil")]
        if bt >= 0.01 or vg >= 0.01:
            g3.append(vg / bt - 1)
        if vg < bt:
            tr3.append((s, m, round(vg, 4), round(bt, 4)))
print("vs fixed-row baselines: mean gain %.3f min %.3f median %.3f; trails at" % (st.mean(g3), min(g3), st.median(g3)), tr3)

# both tuned per point: Vigil also takes its best of 1, 2 or 4 rows
g4, tr4 = [], []
for s in R.ALL:
    for m in MS:
        bt = max(f for (ss, mm, k), f in pt.items() if ss == s and mm == m)
        vg = max([base[(s, m, "vigil")]] + [rows[(s, m, "vigil:--d=%d" % d)] for d in (1, 4) if (s, m, "vigil:--d=%d" % d) in rows])
        if bt >= 0.01 or vg >= 0.01:
            g4.append(vg / bt - 1)
        if vg < bt:
            tr4.append((s, m, round(vg, 4), round(bt, 4)))
print("both tuned per point: mean gain %.3f median %.3f min %.3f; Vigil trails at" % (st.mean(g4), st.median(g4), min(g4)), tr4)
