"""AAE on the events that Vigil, Pandora+scan, Stable+scan and Hypersistent+scan
all find (Sec. 7.1): base streams, 256 KB, seed 1. Reads the report files of
`run --reports` (key u64, td i32, phat i32) and the ground truth.
usage: python3 aae_common.py DIR   (DIR holds STREAM_METHOD.rep)"""
import os, struct, sys
from collections import defaultdict
D = sys.argv[1]
EV = os.environ.get("EVENTS", "/home/user/exp/events")
G = 8
tot = defaultdict(float); n = 0
for s in ["webdocs", "github", "caida15", "caida16", "caida18", "caida19", "mawi19"]:
    data = open(os.path.join(EV, "%s_W400_L80_g8.events" % s), "rb").read()
    ev = [struct.unpack_from("<Qii", data, i) for i in range(0, len(data), 24)]
    by = defaultdict(list)
    for i, (k, tl, P) in enumerate(ev):
        by[k].append(i)
    est = {}
    for m in ("vigil", "pandora", "stable", "hyper"):
        rep = open(os.path.join(D, "%s_%s.rep" % (s, m)), "rb").read()
        used = {}
        for j in range(0, len(rep), 16):
            k, td, ph = struct.unpack_from("<Qii", rep, j)
            for i in by.get(k, []):
                if i not in used and ev[i][1] < td <= ev[i][1] + G:
                    used[i] = ph; break
        est[m] = used
    common = set(est["vigil"]) & set(est["pandora"]) & set(est["stable"]) & set(est["hyper"])
    for i in common:
        for m in est:
            tot[m] += abs(est[m][i] - ev[i][2])
    n += len(common)
print("common events %d: " % n + ", ".join("%s %.1f" % (m, tot[m] / n) for m in ("vigil", "pandora", "stable", "hyper")))
