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
ALL = BASE + ["mawi25", "amazon", "movies", "citibike", "enwiki"]
BASELINES = ["pandora", "stable", "hyper", "bloom", "timeout", "filter", "onoff", "cache"]
# OLDBASE=1 leaves out On-Off+scan and the SLRU/TinyLFU cache (the comparison before they were added)
if os.environ.get("OLDBASE") == "1":
    BASELINES = BASELINES[:6]
NAMES = {"vigil": "Vigil", "vigilb": "Vigil-B", "pandora": "Pandora+scan", "stable": "Stable+scan",
         "hyper": "Hypersistent+scan", "bloom": "Persistent+Bloom", "timeout": "Timeout table",
         "filter": "Filter+table", "onoff": "On-Off+scan", "cache": "SLRU/TinyLFU cache"}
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
        if ":" in v and sch not in ("timeout", "filter", "cache"):
            continue                       # variants of Vigil are not Vigil
        mf1 = sum(float(r["f1"]) for r in rs) / len(rs)
        val = sum(float(r[metric]) for r in rs) / len(rs)
        if sch not in f1.get((s, m), {}) or mf1 > f1[(s, m)][sch]:
            f1.setdefault((s, m), {})[sch] = mf1
            out[(s, m, sch)] = val
    return out


def best_baseline(t, s, m):
    vals = [(t[(s, m, b)], b) for b in BASELINES if (s, m, b) in t]
    return max(vals) if vals else (None, None)


def accuracy(fname="acc.txt", mems=None, cut=262144):
    global MEMS
    saved = MEMS
    if mems:
        MEMS = mems
    try:
        return _accuracy(fname, cut)
    finally:
        MEMS = saved


def accuracy_kb50():
    return accuracy("acc_kb50.txt", [51200 * i for i in range(1, 7)], 307200)


def _accuracy(fname, cut):
    rows = load(fname)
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
            (gains_small if m <= cut else gains_large).append(g)
    for l in lines:
        print("%-8s %8d vigil %.3f vigilb %.3f best %.3f (%s) gain %+.1f%% gainB %+.1f%%" %
              (l[0], l[1], l[2], l[3] or 0, l[4], l[5], 100 * l[6], 100 * (l[7] or 0)))
    fin = [g for g in gains_small if g != float("inf")]
    if fin:
        print("up to 256KB: mean gain %.1f%%, median %.1f%%, max %.2fx, min %.1f%% over %d points" %
              (100 * st.mean(fin), 100 * st.median(fin), 1 + max(fin), 100 * min(fin), len(fin)))
        abs_small = [l[2] - l[4] for l in lines if l[1] <= cut]
        print("up to 256KB: median absolute lead %.3f" % st.median(abs_small))
    if gains_large:
        print("512KB-4MB: mean gain %.1f%% over %d points" % (100 * st.mean(gains_large), len(gains_large)))
    losses = [l for l in lines if l[6] < 0]
    print("points where Vigil trails the best baseline:", [(l[0], l[1], l[5], round(100 * l[6], 1)) for l in losses])
    gb = [l[7] for l in lines if l[7] is not None and l[1] <= cut]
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
    for sch in ["hyper", "filter", "onoff", "cache"]:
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




# ---------------------------------------------------------------- more sections
import struct


def read_events(path):
    data = open(path, "rb").read()
    return [struct.unpack_from("<QiiBBBBi", data, i) for i in range(0, len(data), 24)]


def table1():
    for s in ALL:
        p = os.path.join(RES, "gt_%s_W400.txt" % s)
        if os.path.exists(p):
            d = dict(kv.split("=") for kv in open(p).read().split())
            print("%-8s arrivals %.1fM items %.2fM established %s events %s steady %s exact %.0f MB" % (
                s, int(d["arrivals"]) / 1e6, int(d["items"]) / 1e6, d["established"], d["events"], d["steady"],
                float(d["exact_MB"])))


def observations():
    EV = os.environ.get("EVENTS", "/home/user/exp/events")
    for W in (400, 1600):
        for s in BASE:
            p = os.path.join(RES, "silences_%s_W%d.txt" % (s, W))
            if not os.path.exists(p):
                continue
            rows = [list(map(int, l.split())) for l in open(p).readlines()[1:]]
            tot = sum(a + b for _, a, b in rows)
            one = sum(a + b for l, a, b in rows if l == 1)
            le3 = sum(a + b for l, a, b in rows if l <= 3)
            geg = sum(a + b for l, a, b in rows if l >= 8)
            print("W=%d %-8s silences %d: len1 %.1f%% <=3 %.1f%% >=g %.1f%%" % (W, s, tot, 100 * one / tot, 100 * le3 / tot, 100 * geg / tot))
    for s in BASE + ["google"]:
        p = os.path.join(EV, ("%s_W400_L80_g8.events" % s) if s != "google" else "google_W576_L12_g2.events")
        if not os.path.exists(p):
            continue
        ev = read_events(p)
        n = len(ev); ret = [e for e in ev if e[5]]
        rep = sum(1 for e in ev if not e[4])
        withinP = sum(1 for e in ret if e[7] <= e[2]); within2P = sum(1 for e in ret if e[7] <= 2 * e[2])
        sp = sum(1 for e in ev if not e[3])
        print("%-8s events %d: followed by a return %.1f%%, from an item that vanished before %.1f%%, "
              "returns within P %.2f%%, within 2P %.2f%%, sparse %.1f%%" % (
                  s, n, 100 * len(ret) / n, 100 * rep / n, 100 * withinP / max(1, len(ret)), 100 * within2P / max(1, len(ret)), 100 * sp / n))


def mean_over(rows, variant, mem, metric="f1", streams=BASE):
    v = [float(r[metric]) for r in rows if r["variant"] == variant and int(r["mem"]) == mem and r["stream"] in streams]
    return sum(v) / len(v) if v else None


def per_stream(rows, variant, mem, metric="f1"):
    g = defaultdict(list)
    for r in rows:
        if r["variant"] == variant and int(r["mem"]) == mem:
            g[r["stream"]].append(float(r[metric]))
    return {s: sum(v) / len(v) for s, v in g.items()}


def change(rows_var, var, rows_ref, mem, streams=BASE):
    """mean over streams of the relative change of the stream's mean F1."""
    a = per_stream(rows_var, var, mem); b = per_stream(rows_ref, "vigil", mem)
    xs = [(a[s] - b[s]) / b[s] for s in streams if s in a and s in b and b[s] > 0]
    return 100 * sum(xs) / len(xs) if xs else None


def ablation():
    ref = load("acc.txt") + load("ablation.txt")
    rows = load("ablation.txt")
    for var in ["vigil:--no-ladder", "vigil:--aging", "vigil:--decay-scan", "vigil:--release-now",
                "vigil:--no-identity", "vigil:--no-cap", "vigil:--drain-any"]:
        print("%-22s" % var, " ".join("%+.1f%%" % (change(rows, var, ref, m) or 0) for m in (65536, 262144, 1048576)))
    ref1 = [r for r in ref if r["seed"] == "1"]          # the grace and hold sweeps use seed 1
    g = load("ablation_grace.txt")
    for G in (1, 2, 4, 8, 16, 32, 64):
        print("grace %2d" % G, " ".join("%+.1f%%" % (change(g, "vigil:--grace=%d" % G, ref1, m) or 0) for m in (65536, 262144, 1048576)))
    h = load("ablation_hold.txt")
    for H in (16, 32, 64, 128, 256):
        print("hold %3d" % H, " ".join("%+.1f%%" % (change(h, "vigil:--hold=%d" % H, ref1, m) or 0) for m in (65536, 262144, 1048576)))
    # drain-any per stream
    for m in (65536, 262144, 1048576):
        a = per_stream(rows, "vigil:--drain-any", m); b = per_stream(ref, "vigil", m)
        print("drain-any", m, {s: round(100 * (a[s] - b[s]) / b[s], 2) for s in a if s in b and b[s]})
    for m in (65536, 262144, 1048576):
        a = per_stream(rows, "vigil:--no-cap", m); b = per_stream(ref, "vigil", m)
        print("no-cap", m, "max |change| %.2f%%" % max(abs(100 * (a[s] - b[s]) / b[s]) for s in a if s in b and b[s]))
    # first/repeat of release-now
    for m in (262144, 1048576):
        for met in ("recall_first", "recall_repeat"):
            print("release-now", m, met, "%.3f" % (mean_over(rows, "vigil:--release-now", m, met) or 0),
                  "vigil %.3f" % (mean_over(ref, "vigil", m, met) or 0))


def sensitivity():
    ref = load("acc.txt")
    d = load("sens_d.txt")
    for D in (1, 4, 8):
        print("d=%d" % D, " ".join("%+.1f%%" % (change(d, "vigil:--d=%d" % D, ref, m) or 0) for m in (65536, 262144, 1048576)))
    r = load("sens_rho.txt")
    for rho in ("0.5", "1", "1.5", "3", "4", "8"):
        print("rho=%s" % rho, " ".join("%+.1f%%" % (change(r, "vigil:--rho=%s" % rho, ref, m) or 0) for m in (65536, 262144, 1048576)))
    # at 256 KB: on how many streams is rho = 2 the best
    allr = {"2": per_stream(ref, "vigil", 262144)}
    for rho in ("0.5", "1", "1.5", "3", "4", "8"):
        allr[rho] = per_stream(r, "vigil:--rho=%s" % rho, 262144)
    best2 = sum(1 for s in BASE if s in allr["2"] and all(allr["2"][s] >= allr[x].get(s, 0) for x in allr))
    print("rho=2 best at 256KB on %d of %d streams" % (best2, len(BASE)))
    for name, f in (("L", "sens_L.txt"), ("g", "sens_g.txt")):
        rows = load(f)
        t = defaultdict(lambda: defaultdict(list))
        for x in rows:
            t[(x["stream"], x[name])][x["variant"]].append(float(x["f1"]))
        for k, v in sorted(t.items()):
            m = {kk: sum(vv) / len(vv) for kk, vv in v.items()}
            bb = max(max(m.get("timeout:--hold=1", 0), m.get("timeout:--hold=2", 0)),
                     max(m.get("filter:--hold=1", 0), m.get("filter:--hold=2", 0)),
                     max(m.get("cache:--csplit=0.25", 0), m.get("cache:--csplit=0.4", 0)),
                     *[m.get(b, 0) for b in ("pandora", "stable", "hyper", "bloom", "onoff")])
            print("%s=%s %-8s vigil %.3f best baseline %.3f lead %+.0f%%" % (name, k[1], k[0], m.get("vigil", 0), bb, 100 * (m.get("vigil", 0) - bb) / bb if bb else 0))
    tw = per_stream([x for x in load("timewin.txt")], "vigil", 0)
    tw = defaultdict(list)
    for x in load("timewin.txt"):
        tw[int(x["mem"])].append(float(x["f1"]))
    cw = per_stream(ref, "vigil", 0)
    diffs = []
    for m, v in tw.items():
        a = sum(v) / len(v); b = per_stream(ref, "vigil", m).get("caida19")
        if b is not None:
            diffs.append(a - b)
    if diffs:
        print("time windows on caida19: max |F1 change| %.4f" % max(abs(x) for x in diffs))


def robustness():
    p = os.path.join(RES, "controlled_w", "summary.txt")
    if os.path.exists(p):
        print(open(p).read())
    z = load("zipf.txt")
    if z:
        t = scheme_table(z)
        gains, trails, pts = [], [], 0
        for s in ("zipf06", "zipf09", "zipf12", "zipf15"):
            for m in MEMS:
                if (s, m, "vigil") not in t:
                    continue
                allv = [t[(s, m, x)] for x in ["vigil", "vigilb"] + BASELINES if (s, m, x) in t]
                if max(allv) < 0.01:
                    continue
                pts += 1
                bb, bn = best_baseline(t, s, m)
                g = (t[(s, m, "vigil")] - bb) / bb
                gains.append(g)
                if g < 0:
                    trails.append((s, m, bn, round(100 * g, 1)))
        print("zipf: %d points, mean lead %.1f%%, trails at %s" % (pts, 100 * st.mean(gains), trails))
    y = load("years.txt")
    if y:
        t = scheme_table(y)
        for m in (262144, 1048576):
            print("years %d:" % m, {sch: round(t[("caida_years", m, sch)], 3) for sch in ["vigil", "vigilb"] + BASELINES if ("caida_years", m, sch) in t})
            for v in ("vigil:--no-cap", "vigil:--hold=64", "vigil:--hold=128", "vigil:--hold=256"):
                print("   ", v, round(mean_over(y, v, m, streams=["caida_years"]) or 0, 3))
    ym = load("acc_mawi_years.txt")
    if ym:
        t = scheme_table(ym)
        gains = []
        for s in ("mawi15", "mawi17", "mawi21", "mawi23"):
            for m in MEMS:
                if (s, m, "vigil") not in t:
                    continue
                bb, bn = best_baseline(t, s, m)
                allv = [t[(s, m, x)] for x in ["vigil", "vigilb"] + BASELINES if (s, m, x) in t]
                if max(allv) < 0.01:
                    continue
                g = (t[(s, m, "vigil")] - bb) / bb
                if m <= 262144:
                    gains.append(g)
                if g < 0:
                    print("mawi years: vigil trails at", s, m, bn, round(100 * g, 1))
        if gains:
            print("mawi years: mean lead up to 256KB %.1f%%" % (100 * st.mean(gains)))


def tofino():
    vt = load("vigilt.txt"); acc = load("acc.txt")
    t = scheme_table(acc)
    small, large, trail, n = [], [], [], 0
    for s in BASE:
        for m in MEMS:
            v = per_stream(vt, "vigilt", m).get(s)
            if v is None or (s, m, "vigil") not in t:
                continue
            bb, bn = best_baseline(t, s, m)
            if m <= 262144:
                small.append((v - bb) / bb)
            else:
                large.append((v - t[(s, m, "vigil")]) / t[(s, m, "vigil")]); n += 1
                if v < bb:
                    trail.append(100 * (bb - v) / bb)
    if small:
        print("vigilt up to 256KB: %.1f%% above best baseline (mean)" % (100 * st.mean(small)))
        vs = [(t[(s, m, "vigil")] - best_baseline(t, s, m)[0]) / best_baseline(t, s, m)[0] for s in BASE for m in MEMS if m <= 262144 and (s, m, "vigil") in t]
        print("vigil up to 256KB on base streams: %.1f%%" % (100 * st.mean(vs)))
    if large:
        print("vigilt 512KB-4MB: within %.1f%% of vigil on average; trails best baseline at %d of %d points, by at most %.1f%%" %
              (-100 * st.mean(large), len(trail), n, max(trail) if trail else 0))
    # resubmissions
    g = defaultdict(list)
    for r in vt:
        arr = {"webdocs": 299887139, "github": 51535518, "caida15": 198573703, "caida16": 295518918,
               "caida18": 267394628, "caida19": 371720739, "mawi19": 116581772}[r["stream"]]
        g[int(r["mem"])].append((r["stream"], int(r["extra"]) / arr))
    for m in sorted(g):
        v = [x for _, x in g[m]]
        print("resubmitted at %d: mean %.2f%%, max %.2f%% (%s)" % (m, 100 * st.mean(v), 100 * max(v), max(g[m], key=lambda x: x[1])[0]))


def speed():
    rows = load("speed.txt")
    g = defaultdict(list)
    for r in rows:
        g[(r["variant"], r["stream"], int(r["mem"]))].append(float(r["mops"]))
    med = {k: st.median(v) for k, v in g.items()}
    for var in sorted(set(k[0] for k in med)):
        v = [x for k, x in med.items() if k[0] == var]
        print("%-16s %.1f Mops (%d points)" % (var, st.mean(v), len(v)))
    for r in load("exact.txt"):
        print(r["stream"], r["variant"], "mops", r["mops"], "pass_us", r.get("pass_median_us"), "lat_us",
              r.get("report_latency_median_us"), "extra", r.get("extra"))


def internals():
    import glob
    for f in sorted(glob.glob(os.path.join(RES, "internals_*.txt"))):
        d = dict(kv.split("=", 1) for kv in open(f).read().split() if "=" in kv)
        print(os.path.basename(f), " ".join("%s=%s" % (k, d.get(k)) for k in (
            "recall", "miss_climber", "miss_never_bucket", "miss_ghost_lost", "miss_other", "ghost_occupancy",
            "ghost_never_return", "returns_found", "model_pred", "model_meas", "model_late_pred", "model_late_meas", "kappa")))
    for f in sorted(glob.glob(os.path.join(RES, "first_*.txt"))):
        d = dict(kv.split("=", 1) for kv in open(f).read().split() if "=" in kv)
        print(os.path.basename(f), "first admitted", d.get("first_admitted"))
    for f in sorted(glob.glob(os.path.join(RES, "survival_*.txt"))):
        print(os.path.basename(f), open(f).readline().strip())


fns_more = {"table1": table1, "observations": observations, "ablation": ablation, "sensitivity": sensitivity,
            "robustness": robustness, "tofino": tofino, "speed": speed, "internals": internals}
if __name__ == "__main__":
    fns = {"streams": streams, "accuracy": accuracy, "kb50": accuracy_kb50, "table2": table2, "table4": table4}
    fns.update(fns_more)
    for sec in (fns if "all" in SECTIONS else SECTIONS):
        print("#####", sec)
        fns[sec]()


def latex_rows(cols):
    """LaTeX rows of an F1 table; cols is a list of (table, mem) per column group of the eight streams.
    Bold: best scheme in the column; underline: best baseline (on the rounded values)."""
    names = {"vigil": "\\lethe{}", "vigilb": "\\letheb{}", "pandora": "Pandora+scan", "stable": "Stable+scan",
             "hyper": "Hypersistent+scan", "bloom": "Persistent+Bloom", "timeout": "Timeout table",
             "filter": "Filter+table", "onoff": "On-Off+scan", "cache": "SLRU/TinyLFU"}
    val = {}
    for (t, m) in cols:
        for s in ALL:
            for sch in names:
                val[(m, s, sch)] = round(t[(s, m, sch)], 3)
    out = []
    for sch in names:
        parts = []
        for (t, m) in cols:
            cells = []
            for s in ALL:
                v = val[(m, s, sch)]
                txt = ("%.3f" % v).lstrip("0") if v < 1 else "1.00"
                if v == max(val[(m, s, x)] for x in names):
                    txt = "\\mathbf{%s}" % txt
                if sch in BASELINES and v == max(val[(m, s, x)] for x in BASELINES):
                    txt = "\\underline{%s}" % txt
                cells.append("$%s$" % txt)
            parts.append(" & ".join(cells))
        out.append("%-18s & %s\\\\" % (names[sch], "\n                   & ".join(parts)))
        if sch == "vigilb":
            out.append("\\midrule")
    return "\n".join(out)
