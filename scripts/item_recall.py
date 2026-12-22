"""App. J checks from per-event match flags (results2/matches, scripts/run_matches.sh; seed 1, 50 to 300 KB):
(1) recall counted per item (an item is found if any of its vanishes is), and the F1 score with that
recall; (2) a bootstrap over time segments: each stream's events are cut into ten segments of 40 windows
by t_last, resampled within each stream, and the mean gain of Vigil over the best baseline recomputed.
usage: python3 item_recall.py [RESULTS_DIR]"""
import os, sys, struct, random, statistics as st
from collections import defaultdict
RES = sys.argv[1] if len(sys.argv) > 1 else "../results2"
EV = os.environ.get("EVENTS", "/home/user/exp/events")
D = os.path.join(RES, "matches")
STREAMS = ["webdocs", "github", "caida15", "caida16", "caida18", "caida19", "mawi19", "mawi25", "amazon", "movies", "citibike", "enwiki"]
MS = [51200 * i for i in range(1, 7)]
METH = ["vigil", "vigilb", "pandora", "stable", "hyper", "bloom", "timeout_1", "timeout_2", "filter_1", "filter_2",
        "onoff", "cache_0.25", "cache_0.4"]
BASE = {"pandora": ["pandora"], "stable": ["stable"], "hyper": ["hyper"], "bloom": ["bloom"], "timeout": ["timeout_1", "timeout_2"],
        "filter": ["filter_1", "filter_2"], "onoff": ["onoff"], "cache": ["cache_0.25", "cache_0.4"]}
def f1(p, r):
    return 0 if p + r == 0 else 2 * p * r / (p + r)
res = {}
for s in STREAMS:
    data = open(os.path.join(EV, "%s_W400_L80_g8.events" % s), "rb").read()
    ev = [struct.unpack_from("<Qi", data, i) for i in range(0, len(data), 24)]
    keys = [k for k, _ in ev]; seg = [min(9, t // 40) for _, t in ev]
    items = defaultdict(list)
    for i, k in enumerate(keys):
        items[k].append(i)
    for m in MS:
        for me in METH:
            fn = os.path.join(D, "%s_%d_%s" % (s, m, me))
            if not os.path.exists(fn + ".bin"):
                continue
            mt = open(fn + ".bin", "rb").read()
            kv = dict(x.split("=", 1) for x in open(fn + ".out").read().split() if "=" in x)
            p = float(kv["precision"])
            hit = sum(mt); ir = sum(1 for idx in items.values() if any(mt[i] for i in idx)) / len(items)
            sh = [0] * 10; sn = [0] * 10
            for i, b in enumerate(mt):
                sn[seg[i]] += 1; sh[seg[i]] += b
            res[(s, m, me)] = dict(p=p, f1=float(kv["f1"]), r=hit / len(mt), ir=ir, sh=sh, sn=sn)
def best(s, m, key):
    """best baseline by F1 (variants chosen by F1, as in the paper), returning its record"""
    out = None
    for b, vs in BASE.items():
        v = max((res[(s, m, x)] for x in vs if (s, m, x) in res), key=lambda r: r["f1"], default=None)
        if v and (out is None or key(v) > key(out)):
            out = v
    return out
pts = [(s, m) for s in STREAMS for m in MS if (s, m, "vigil") in res]
g_ev, g_it, ir_v, ir_b, trail = [], [], [], [], []
for s, m in pts:
    v = res[(s, m, "vigil")]
    b1 = best(s, m, lambda r: r["f1"]); bi = best(s, m, lambda r: f1(r["p"], r["ir"]))
    fv, fb = f1(v["p"], v["ir"]), f1(bi["p"], bi["ir"])
    if max(v["f1"], b1["f1"]) >= 0.01:
        g_ev.append(v["f1"] / b1["f1"] - 1)
    if max(fv, fb) >= 0.01:
        g_it.append(fv / fb - 1)
        if fv < fb:
            trail.append((s, m, round(fv, 4), round(fb, 4)))
    ir_v.append(v["ir"]); ir_b.append(bi["ir"])
print("points", len(pts), "mean gain per event %.3f; with per-item recall %.3f (median %.3f, min %.3f); trails at" %
      (st.mean(g_ev), st.mean(g_it), st.median(g_it), min(g_it)), trail)
print("mean per-item recall: Vigil %.3f, best baseline %.3f" % (st.mean(ir_v), st.mean(ir_b)))
random.seed(1); boots = []
for _ in range(2000):
    gs = []
    for s in STREAMS:
        pick = [random.randrange(10) for _ in range(10)]
        for m in MS:
            if (s, m, "vigil") not in res:
                continue
            def fr(r):
                n = sum(r["sn"][j] for j in pick); h = sum(r["sh"][j] for j in pick)
                return f1(r["p"], h / n if n else 0)
            fv = fr(res[(s, m, "vigil")])
            fb = max(fr(r) for b, vs in BASE.items() for r in [max((res[(s, m, x)] for x in vs if (s, m, x) in res), key=lambda r: r["f1"])])
            if max(fv, fb) >= 0.01:
                gs.append(fv / fb - 1)
    boots.append(st.mean(gs))
boots.sort(); print("bootstrap over time segments, 95%% interval of the mean gain: %.3f %.3f" % (boots[50], boots[1949]))
