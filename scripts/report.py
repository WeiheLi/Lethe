"""Turn the result files of run_all.sh into the numbers of the paper.

usage: python3 report.py [RESULTS_DIR] [section ...]
sections: streams accuracy table2 table4 ablation sensitivity robustness tofino speed internals all
"""
import os
import statistics as st
import sys
from collections import defaultdict

RES = sys.argv[1] if len(sys.argv) > 1 and os.path.isdir(sys.argv[1]) else "/home/user/exp/results"
SECTIONS = [a for a in sys.argv[1:] if not os.path.isdir(a)] or ["all"]
BASE = ["webdocs", "github", "caida15", "caida16", "caida18", "caida19", "mawi19"]
ALL = BASE + ["mawi25"]
BASELINES = ["pandora", "stable", "hyper", "bloom", "timeout", "filter"]
NAMES = {"vigil": "Vigil", "vigilb": "Vigil-B", "pandora": "Pandora+scan", "stable": "Stable+scan",
         "hyper": "Hypersistent+scan", "bloom": "Persistent+Bloom", "timeout": "Timeout table",
         "filter": "Filter+table"}
MEMS = [16384, 32768, 65536, 131072, 262144, 524288, 1048576, 2097152, 4194304]


def load(name):
    p = os.path.join(RES, name)
    rows = []
    if not os.path.exists(p):
        return rows
    for line in open(p):
        if line.startswith("ERROR"):
            print("!!", line.strip()[:200]); continue
        d = dict(kv.split("=", 1) for kv in line.split() if "=" in kv)
        rows.append(d)
    return rows


def agg(rows, key, metric="f1"):
    """mean over seeds of `metric`, by key(row)."""
    g = defaultdict(list)
    for r in rows:
        g[key(r)].append(float(r[metric]))
    return {k: sum(v) / len(v) for k, v in g.items()}


def scheme_table(rows, metric="f1"):
    """{(stream, mem, scheme): mean metric}; the timeout table and filter+table take, at each
    point, whichever hold (1 or 2 times the count) scores higher in F1."""
    by = defaultdict(list)
    for r in rows:
        by[(r["stream"], int(r["mem"]), r["variant"])].append(r)
    out, f1 = {}, {}
    for (s, m, v), rs in by.items():
        sch = v.split(":")[0]
        mf1 = sum(float(r["f1"]) for r in rs) / len(rs)
        val = sum(float(r[metric]) for r in rs) / len(rs)
        if sch not in f1.get((s, m), {}) or mf1 > f1[(s, m)][sch]:
            f1.setdefault((s, m), {})[sch] = mf1
            out[(s, m, sch)] = val
    return out


def best_baseline(t, s, m):
    vals = [(t[(s, m, b)], b) for b in BASELINES if (s, m, b) in t]
    return max(vals) if vals else (None, None)


def accuracy():
    rows = load("acc.txt")
    t = scheme_table(rows)
    streams = [s for s in ALL if any((s, m, "vigil") in t for m in MEMS)]
    print("streams with results:", streams)
    gains_small, gains_large, lines = [], [], []
    for s in streams:
        for m in MEMS:
            if (s, m, "vigil") not in t:
                continue
            bb, bn = best_baseline(t, s, m)
            allv = [t[(s, m, x)] for x in ["vigil", "vigilb"] + BASELINES if (s, m, x) in t]
            if bb is None or max(allv) < 0.01:
                continue
            g = (t[(s, m, "vigil")] - bb) / bb if bb > 0 else float("inf")
            gb = (t[(s, m, "vigilb")] - bb) / bb if bb > 0 and (s, m, "vigilb") in t else None
            lines.append((s, m, t[(s, m, "vigil")], t.get((s, m, "vigilb")), bb, bn, g, gb))
            (gains_small if m <= 262144 else gains_large).append(g)
    for l in lines:
        print("%-8s %8d vigil %.3f vigilb %.3f best %.3f (%s) gain %+.1f%% gainB %+.1f%%" %
              (l[0], l[1], l[2], l[3] or 0, l[4], l[5], 100 * l[6], 100 * (l[7] or 0)))
    fin = [g for g in gains_small if g != float("inf")]
    if fin:
        print("up to 256KB: mean gain %.1f%%, median %.1f%%, max %.2fx, min %.1f%% over %d points" %
              (100 * st.mean(fin), 100 * st.median(fin), 1 + max(fin), 100 * min(fin), len(fin)))
        abs_small = [l[2] - l[4] for l in lines if l[1] <= 262144]
        print("up to 256KB: median absolute lead %.3f" % st.median(abs_small))
    if gains_large:
        print("512KB-4MB: mean gain %.1f%% over %d points" % (100 * st.mean(gains_large), len(gains_large)))
    losses = [l for l in lines if l[6] < 0]
    print("points where Vigil trails the best baseline:", [(l[0], l[1], l[5], round(100 * l[6], 1)) for l in losses])
    gb = [l[7] for l in lines if l[7] is not None and l[1] <= 262144]
    vb = [(l[3] - l[2]) / l[2] for l in lines if l[3] is not None and l[1] <= 262144 and l[2] > 0]
    if gb:
        print("Vigil-B up to 256KB: %.1f%% above best baseline, %.1f%% above Vigil (mean)" % (100 * st.mean(gb), 100 * st.mean(vb)))
    lossesB = [l for l in lines if l[7] is not None and l[7] < 0]
    print("points where Vigil-B trails:", [(l[0], l[1], l[5], round(100 * l[7], 1)) for l in lossesB])
    # Fig. 7(e)-(h): mean over streams
    for metric in ["recall_steady", "recall_sparse", "precision", "aae"]:
        tm = scheme_table(rows, metric)
        print("mean %s:" % metric)
        for sch in ["vigil", "vigilb"] + BASELINES:
            vals = []
            for m in MEMS:
                v = [tm[(s, m, sch)] for s in streams if (s, m, sch) in tm]
                vals.append("%.3f" % (sum(v) / len(v)) if v else "  -  ")
            print("  %-8s %s" % (sch, " ".join(vals)))
    # precision of baselines with keyless counters up to 256 KB
    tp = scheme_table(rows, "precision")
    for sch in ["hyper", "filter"]:
        v = [tp[(s, m, sch)] for s in streams for m in MEMS if m <= 262144 and (s, m, sch) in tp]
        if v:
            print("max precision up to 256KB %s: %.3f" % (sch, max(v)))
    for sch in ["vigil", "vigilb", "pandora", "stable", "bloom", "timeout"]:
        v = [tp[(s, m, sch)] for s in streams for m in MEMS if (s, m, sch) in tp]
        if v:
            print("min precision %s: %.4f" % (sch, min(v)))
    # fraction of sparse events
    return t


def table2():
    t = scheme_table(load("acc.txt"))
    for m in (65536, 1048576):
        print("== %d KB" % (m // 1024))
        for sch in ["vigil", "vigilb"] + BASELINES:
            print("%-18s" % NAMES[sch] + " ".join("%.3f" % t[(s, m, sch)] if (s, m, sch) in t else "  -  " for s in ALL))


def table4():
    rows = load("acc.txt")
    for metric in ["recall_first", "recall_repeat", "early"]:
        tm = scheme_table(rows, metric)
        print("==", metric)
        for sch in ["vigil", "vigilb"] + BASELINES:
            v = []
            for m in (262144, 1048576):
                x = [tm[(s, m, sch)] for s in BASE if (s, m, sch) in tm]
                v.append("%.3f" % (sum(x) / len(x)) if x else "-")
            print("%-18s %s" % (NAMES[sch], " ".join(v)))


def streams():
    for s in ALL + ["google"]:
        p = os.path.join(RES, "gt_%s_W400.txt" % s)
        if os.path.exists(p):
            print(s, open(p).read().strip())


if __name__ == "__main__":
    fns = {"streams": streams, "accuracy": accuracy, "table2": table2, "table4": table4}
    for sec in (fns if "all" in SECTIONS else SECTIONS):
        print("#####", sec)
        fns[sec]()
