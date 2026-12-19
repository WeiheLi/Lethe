"""The cluster stream with recorded causes (Sec. 6.3).

1. Labels every vanish event of the Google trace (W = 576 five-minute
   windows, L = 12, g = 2) by the first terminal event of its task between the
   start of its last active window and the end of its g silent windows:
   finish (normal end), kill (cancellation), evict/fail/lost (abnormal end);
   with none, a telemetry gap if the task sends usage records again later,
   else a disappearance.
2. Runs every scheme at the given budgets and seeds and prints, per scheme and
   budget, the F1 score and the recall of each cause.

usage: python3 google.py OUTDIR [--mems 1048576,4194304] [--seeds 1,2,3] [--jobs 3]
       [--name google_week --W 2016]   (the week-long stream, 2,016 windows)
"""
import argparse
import os
import struct
import subprocess
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.join(HERE, "..", "bin")
STREAMS = os.environ.get("STREAMS", "/home/user/exp/streams")
EVENTS = os.environ.get("EVENTS", "/home/user/exp/events")
NAME, W, L, G = "google", 576, 12, 2
T0, WIN = 600_000_000, 300_000_000
CAUSES = ["gap", "finish", "kill", "abnormal", "gone"]
METHODS = ["vigil", "vigilb", "pandora", "stable", "lasso", "hyper", "bloom",
           "timeout:--hold=1", "timeout:--hold=2", "filter:--hold=1", "filter:--hold=2",
           "vigil:--cap", "vigilb:--cap", "onoff", "cache:--csplit=0.25", "cache:--csplit=0.4"]


def read_events(path):
    ev = []
    with open(path, "rb") as fh:
        data = fh.read()
    for i in range(0, len(data), 24):
        k, tl, P, steady, first, ret, _, gap = struct.unpack_from("<QiiBBBBi", data, i)
        ev.append((k, tl, P, steady, first, ret, gap))
    return ev


def labels(ev):
    keys = set(e[0] for e in ev)
    term = defaultdict(list)
    with open(os.path.join(STREAMS, NAME + ".events.csv")) as fh:
        for line in fh:
            k, t, typ = line.split(",")
            k = int(k)
            if k in keys:
                term[k].append((int(t), int(typ)))
    lab = []
    for (k, tl, P, steady, first, ret, gap) in ev:
        lo, hi = T0 + tl * WIN, T0 + (tl + G + 1) * WIN
        hits = sorted(x for x in term.get(k, []) if lo <= x[0] < hi)
        if hits:
            typ = hits[0][1]
            lab.append({4: 1, 5: 2}.get(typ, 3))
        else:
            lab.append(0 if ret else 4)
    return lab


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--mems", default="1048576,4194304")
    ap.add_argument("--seeds", default="1,2,3")
    ap.add_argument("--jobs", type=int, default=3)
    ap.add_argument("--name", default="google")
    ap.add_argument("--W", type=int, default=576)
    ap.add_argument("--methods", default=",".join(METHODS))
    a = ap.parse_args()
    global NAME, W
    NAME, W = a.name, a.W
    os.makedirs(a.out, exist_ok=True)
    os.makedirs(EVENTS, exist_ok=True)
    keys = os.path.join(STREAMS, NAME + ".keys")
    bounds = os.path.join(STREAMS, NAME + ".bounds")
    ep = os.path.join(EVENTS, "%s_W%d_L%d_g%d.events" % (NAME, W, L, G))
    if not os.path.exists(ep):
        r = subprocess.run([os.path.join(BIN, "gt"), keys, str(W), str(L), str(G), ep, "--bounds", bounds],
                           check=True, capture_output=True, text=True)
        open(ep + ".stats", "w").write(r.stdout)
    ev = read_events(ep)
    lab = labels(ev)
    n = len(ev)
    cnt = [lab.count(i) for i in range(5)]
    print("events %d: " % n + ", ".join("%s %.1f%%" % (CAUSES[i], 100.0 * cnt[i] / n) for i in range(5)))
    rep = [sum(1 for e, l in zip(ev, lab) if l == i and not e[4]) for i in range(5)]
    print("share of each cause from a task that vanished before: " +
          ", ".join("%s %.1f%%" % (CAUSES[i], 100.0 * rep[i] / max(1, cnt[i])) for i in range(5)))
    with open(os.path.join(a.out, "labels.bin"), "wb") as fh:
        fh.write(bytes(lab))

    jobs = []
    for mem in a.mems.split(","):
        for seed in a.seeds.split(","):
            for meth in a.methods.split(","):
                name, _, opt = meth.partition(":")
                mp = os.path.join(a.out, "m_%s_%s_%s.bin" % (meth.replace(":", "").replace("-", "").replace("=", ""), mem, seed))
                cmd = [os.path.join(BIN, "run"), "--stream", keys, "--bounds", bounds, "--events", ep,
                       "--method", name, "--mem", mem, "--seed", seed, "--L", str(L), "--g", str(G),
                       "--matches", mp] + (opt.replace("=", " ").split() if opt else [])
                jobs.append((meth, mem, seed, mp, cmd))

    def go(j):
        meth, mem, seed, mp, cmd = j
        if not os.path.exists(mp + ".out"):
            r = subprocess.run(cmd, capture_output=True, text=True, check=True)
            open(mp + ".out", "w").write(r.stdout)
        return j

    with ThreadPoolExecutor(a.jobs) as ex:
        list(ex.map(go, jobs))

    res = defaultdict(lambda: defaultdict(list))
    for meth, mem, seed, mp, cmd in jobs:
        d = dict(kv.split("=", 1) for kv in open(mp + ".out").read().split() if "=" in kv)
        m = open(mp, "rb").read()
        row = {"f1": float(d["f1"]), "precision": float(d["precision"]), "recall": float(d["recall"])}
        for i in range(5):
            row[CAUSES[i]] = sum(1 for x, l in zip(m, lab) if l == i and x) / max(1, cnt[i])
        for k, v in row.items():
            res[(meth, mem)][k].append(v)
    with open(os.path.join(a.out, "summary.txt"), "w") as fh:
        for (meth, mem), r in sorted(res.items(), key=lambda x: (int(x[0][1]), x[0][0])):
            line = "mem=%s method=%s " % (mem, meth) + " ".join(
                "%s=%.4f" % (k, sum(v) / len(v)) for k, v in r.items())
            print(line); fh.write(line + "\n")


if __name__ == "__main__":
    main()
