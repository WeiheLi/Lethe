"""Controlled streams, whole-stream F1 (Fig. 8(h), (i) and App. J): runs every scheme on the five controlled
streams and keeps each run's statistics line (precision, recall, F1 over all vanish events of the stream).

usage: python3 controlled_f1.py OUT.txt [--jobs 8]
"""
import argparse, os, subprocess
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.join(HERE, "..", "bin")
STREAMS = os.environ.get("STREAMS", "/home/user/exp/streams")
EVENTS = os.environ.get("EVENTS", "/home/user/exp/events")
from controlled import METHODS
ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--jobs", type=int, default=8)
ap.add_argument("--mems", default="16384,32768,65536,131072,262144,524288,1048576"); ap.add_argument("--seeds", default="1,2,3")
a = ap.parse_args()
done = set()
if os.path.exists(a.out):
    for l in open(a.out):
        d = dict(kv.split("=", 1) for kv in l.split() if "=" in kv); done.add((d["stream"], d["variant"], d["mem"], d["seed"]))
jobs = []
for name in ("ctl_e", "ctl_f", "ctl_g", "ctl_h", "ctl_i"):
    for mem in a.mems.split(","):
        for seed in a.seeds.split(","):
            for meth in METHODS:
                if (name, meth, mem, seed) in done:
                    continue
                nm, _, opt = meth.partition(":")
                cmd = [os.path.join(BIN, "run"), "--stream", os.path.join(STREAMS, name + ".keys"), "--bounds",
                       os.path.join(STREAMS, name + ".bounds"), "--events", os.path.join(EVENTS, name + "_W400_L80_g8_bounds.events"),
                       "--method", nm, "--mem", mem, "--seed", seed] + (opt.replace("=", " ").split() if opt else [])
                jobs.append((name, meth, mem, seed, cmd))
def go(j):
    r = subprocess.run(j[4], check=True, capture_output=True, text=True)
    line = [l for l in r.stdout.splitlines() if l.startswith("method=")][-1]
    return "stream=%s variant=%s %s" % (j[0], j[1], line)
with ThreadPoolExecutor(a.jobs) as ex, open(a.out, "a") as fh:
    for line in ex.map(go, jobs):
        fh.write(line + "\n"); fh.flush()
print("done", len(jobs))
