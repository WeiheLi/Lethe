"""Run bin/run over a grid of configurations in parallel; append one line per
run to a results file (key=value fields) and skip configurations already in it.

usage: python3 sweep.py --out RESULTS --streams a,b --mems 16384,... --seeds 1,2,3
                        --methods vigil,pandora,... [--jobs 4] [--tag T]
                        [--extra "--rho 1"] [--W 400 --L 80 --g 8]
Streams are read from $STREAMS (default /home/user/exp/streams) as NAME.keys,
ground truth from $EVENTS (default /home/user/exp/events) as
NAME_W{W}_L{L}_g{g}.events (built with bin/gt when missing). A method may carry
options after a colon, joined by '+', e.g. filter:--split=0.3+--thr=20.
"""
import argparse
import os
import shlex
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.join(HERE, "..", "bin")
STREAMS = os.environ.get("STREAMS", "/home/user/exp/streams")
EVENTS = os.environ.get("EVENTS", "/home/user/exp/events")


def events_for(stream, W, L, g, bounds=None, limit=0):
    os.makedirs(EVENTS, exist_ok=True)
    tag = "%s_W%d_L%d_g%d%s%s" % (stream, W, L, g, ("_n%d" % limit) if limit else "",
                                  ("_" + os.path.basename(bounds).replace(".", "_")) if bounds else "")
    ep = os.path.join(EVENTS, tag + ".events")
    if not os.path.exists(ep):
        cmd = [os.path.join(BIN, "gt"), os.path.join(STREAMS, stream + ".keys"), str(W), str(L), str(g), ep]
        if bounds:
            cmd += ["--bounds", bounds]
        if limit:
            cmd += ["--limit", str(limit)]
        r = subprocess.run(cmd, check=True, capture_output=True, text=True)
        with open(ep + ".stats", "w") as fh:
            fh.write(r.stdout)
    return ep


def parse(line):
    return dict(kv.split("=", 1) for kv in line.split() if "=" in kv)


def done_keys(out):
    s = set()
    if os.path.exists(out):
        with open(out) as fh:
            for line in fh:
                d = parse(line)
                if "cfg" in d:
                    s.add(d["cfg"])
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--streams", required=True)
    ap.add_argument("--mems", required=True)
    ap.add_argument("--seeds", default="1,2,3")
    ap.add_argument("--methods", required=True)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--tag", default="")
    ap.add_argument("--extra", default="")
    ap.add_argument("--W", type=int, default=400)
    ap.add_argument("--L", type=int, default=80)
    ap.add_argument("--g", type=int, default=8)
    ap.add_argument("--bounds", default="")
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    done = done_keys(a.out)
    jobs = []
    for st in a.streams.split(","):
        bounds = a.bounds.replace("{s}", st) if a.bounds else ""
        ep = events_for(st, a.W, a.L, a.g, bounds or None, a.limit)
        for mem in a.mems.split(","):
            for seed in a.seeds.split(","):
                for meth in a.methods.split(","):
                    name, _, opts = meth.partition(":")
                    mopts = [o.replace("=", " ", 1) for o in opts.split("+") if o]
                    cfg = "|".join([a.tag, st, mem, seed, meth, a.extra, str(a.W), str(a.L), str(a.g), str(a.limit)])
                    cfg = cfg.replace(" ", "_")
                    if cfg in done:
                        continue
                    cmd = [os.path.join(BIN, "run"), "--stream", os.path.join(STREAMS, st + ".keys"),
                           "--events", ep, "--method", name, "--mem", mem, "--seed", seed,
                           "--W", str(a.W), "--L", str(a.L), "--g", str(a.g)]
                    if bounds:
                        cmd += ["--bounds", bounds]
                    if a.limit:
                        cmd += ["--limit", str(a.limit)]
                    for o in mopts:
                        cmd += o.split()
                    cmd += shlex.split(a.extra)
                    jobs.append((cfg, st, meth, cmd))

    def go(j):
        cfg, st, meth, cmd = j
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            return "ERROR cfg=%s %s" % (cfg, r.stderr.strip().replace("\n", " "))
        return "cfg=%s tag=%s stream=%s variant=%s %s" % (cfg, a.tag, st, meth.replace(" ", "_"), r.stdout.strip())

    print("%d jobs" % len(jobs), file=sys.stderr)
    with ThreadPoolExecutor(a.jobs) as ex, open(a.out, "a") as fh:
        for line in ex.map(go, jobs):
            fh.write(line + "\n"); fh.flush()


if __name__ == "__main__":
    main()
