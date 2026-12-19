"""Controlled streams (Sec. 6.6): recall on the scored cohort of each stream.

  ctl_e  cohort 1's stop (t_last = 199)
  ctl_f  cohort 1's second stop, after a return 20 windows later (t_last = 279)
  ctl_g  cohort 1's second stop, after a return 120 windows later (t_last = 339)
  ctl_h  the joining cohort 2's stop (t_last = 349)
  ctl_i  the stops of cohorts 2-7 (the later cohorts; cohort 8 runs to the end)

usage: python3 controlled.py OUTDIR [--mems ...] [--seeds 1,2,3] [--jobs 4]
"""
import argparse
import os
import struct
import subprocess
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.join(HERE, "..", "bin")
STREAMS = os.environ.get("STREAMS", "/home/user/exp/streams")
EVENTS = os.environ.get("EVENTS", "/home/user/exp/events")
METHODS = ["vigil", "vigilb", "pandora", "stable", "lasso", "hyper", "bloom",
           "timeout:--hold=1", "timeout:--hold=2", "filter:--hold=1", "filter:--hold=2",
           "onoff", "cache:--csplit=0.25", "cache:--csplit=0.4"]


def scored(name, key, tlast):
    cohort = key >> 40
    if name == "ctl_e": return cohort == 1 and tlast == 199
    if name == "ctl_f": return cohort == 1 and tlast == 279
    if name == "ctl_g": return cohort == 1 and tlast == 339
    if name == "ctl_h": return cohort == 2 and tlast == 349
    if name == "ctl_i": return 2 <= cohort <= 7
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--mems", default="16384,32768,65536,131072,262144,524288,1048576")
    ap.add_argument("--seeds", default="1,2,3")
    ap.add_argument("--jobs", type=int, default=4)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True); os.makedirs(EVENTS, exist_ok=True)
    jobs, masks = [], {}
    for name in ("ctl_e", "ctl_f", "ctl_g", "ctl_h", "ctl_i"):
        keys = os.path.join(STREAMS, name + ".keys")
        bounds = os.path.join(STREAMS, name + ".bounds")
        ep = os.path.join(EVENTS, name + "_W400_L80_g8_bounds.events")
        if not os.path.exists(ep):
            subprocess.run([os.path.join(BIN, "gt"), keys, "400", "80", "8", ep, "--bounds", bounds], check=True, capture_output=True)
        data = open(ep, "rb").read()
        masks[name] = [scored(name, *struct.unpack_from("<Qi", data, i)) for i in range(0, len(data), 24)]
        for mem in a.mems.split(","):
            for seed in a.seeds.split(","):
                for meth in METHODS:
                    nm, _, opt = meth.partition(":")
                    mp = os.path.join(a.out, "%s_%s_%s_%s.bin" % (name, meth.replace(":", "").replace("-", "").replace("=", ""), mem, seed))
                    cmd = [os.path.join(BIN, "run"), "--stream", keys, "--bounds", bounds, "--events", ep, "--method", nm,
                           "--mem", mem, "--seed", seed, "--matches", mp] + (opt.replace("=", " ").split() if opt else [])
                    jobs.append((name, meth, mem, seed, mp, cmd))

    def go(j):
        if not os.path.exists(j[4]):
            subprocess.run(j[5], check=True, capture_output=True)
        return j

    with ThreadPoolExecutor(a.jobs) as ex:
        list(ex.map(go, jobs))
    res = defaultdict(list)
    for name, meth, mem, seed, mp, cmd in jobs:
        m = open(mp, "rb").read(); mask = masks[name]
        n = sum(mask); hit = sum(1 for x, s in zip(m, mask) if s and x)
        res[(name, mem, meth)].append(hit / max(1, n))
    with open(os.path.join(a.out, "summary.txt"), "w") as fh:
        for (name, mem, meth), v in sorted(res.items(), key=lambda x: (x[0][0], int(x[0][1]), x[0][2])):
            line = "stream=%s mem=%s method=%s recall=%.4f scored=%d" % (name, mem, meth, sum(v) / len(v), sum(masks[name]))
            print(line); fh.write(line + "\n")


if __name__ == "__main__":
    main()
