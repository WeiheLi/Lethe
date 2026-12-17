"""Synthetic and derived streams of Sec. 6.6, written as NAME.keys (uint64 LE).

controlled  five streams, W = 400 windows (NAME.bounds): 3,000,000 background
            items, each arrival of which picks one uniformly (60,000 arrivals per
            window: about 8 windows per item, never established at L = 80), and
            cohorts whose items arrive twice in every window they are active:
              ctl_e  cohort A (5,000 items) in windows 0-199, then stops
              ctl_f  cohort A in 0-149 and 170-279: returns after 20 windows, stops again
              ctl_g  cohort A in 0-99 and 220-339: returns after 120 windows, stops again
              ctl_h  resident cohort R (5,000) in 0-399; cohort J (2,500) joins in 150-349
              ctl_i  eight cohorts of 2,500 take turns: cohort k in [40k, 40k + 120)
            The key of item j of cohort k is (k + 1) << 40 | j; background keys are below 2^40.
zipf        zipf06, zipf09, zipf12, zipf15: 100M arrivals drawn i.i.d. from 1M items
            with Zipf skewness 0.6, 0.9, 1.2, 1.5 (finite universe, inverse-CDF sampling).
years       caida_years: the first 100M arrivals of caida15, caida16, caida18, caida19, in a row.

usage: python3 -I gen_streams.py controlled|zipf|years [OUTDIR]
"""
import os
import sys

import numpy as np

OUT = sys.argv[2] if len(sys.argv) > 2 else os.environ.get("STREAMS", "/home/user/exp/streams")
W = 400
BG_ITEMS = 3_000_000
BG_PER_WINDOW = 60_000


def splitmix(x):
    x = x.astype(np.uint64)
    with np.errstate(over="ignore"):
        x = (x + np.uint64(0x9E3779B97F4A7C15))
        x ^= x >> np.uint64(30); x *= np.uint64(0xbf58476d1ce4e5b9)
        x ^= x >> np.uint64(27); x *= np.uint64(0x94d049bb133111eb)
        x ^= x >> np.uint64(31)
    return x


def controlled():
    sched = {
        "ctl_e": [(0, 5000, [(0, 200)])],
        "ctl_f": [(0, 5000, [(0, 150), (170, 280)])],
        "ctl_g": [(0, 5000, [(0, 100), (220, 340)])],
        "ctl_h": [(0, 5000, [(0, 400)]), (1, 2500, [(150, 350)])],
        "ctl_i": [(k, 2500, [(40 * k, 40 * k + 120)]) for k in range(8)],
    }
    for name, cohorts in sched.items():
        rng = np.random.default_rng(12345)
        bounds = [0]
        with open(os.path.join(OUT, name + ".keys"), "wb") as fh:
            for c in range(W):
                parts = [rng.integers(1, BG_ITEMS + 1, BG_PER_WINDOW, dtype=np.uint64)]
                for (k, n, spans) in cohorts:
                    if any(a <= c < b for a, b in spans):
                        ids = (np.uint64(k + 1) << np.uint64(40)) | np.arange(n, dtype=np.uint64)
                        parts.append(np.repeat(ids, 2))
                arr = np.concatenate(parts)
                rng.shuffle(arr)
                fh.write(arr.astype("<u8").tobytes())
                bounds.append(bounds[-1] + len(arr))
        # the generator's windows, so that each cohort starts and stops where scheduled
        np.array(bounds, dtype="<u8").tofile(os.path.join(OUT, name + ".bounds"))
        print(name, "done")


def zipf():
    n_items, n_arr = 1_000_000, 100_000_000
    for a in (0.6, 0.9, 1.2, 1.5):
        rng = np.random.default_rng(int(a * 100))
        w = 1.0 / np.arange(1, n_items + 1, dtype=np.float64) ** a
        cdf = np.cumsum(w); cdf /= cdf[-1]
        keys = splitmix(np.arange(n_items, dtype=np.uint64) + np.uint64(int(a * 1000) << 32))
        name = "zipf%02d" % int(round(a * 10))
        with open(os.path.join(OUT, name + ".keys"), "wb") as fh:
            for _ in range(n_arr // 10_000_000):
                r = np.searchsorted(cdf, rng.random(10_000_000), side="right")
                np.minimum(r, n_items - 1, out=r)
                fh.write(keys[r].astype("<u8").tobytes())
        print(name, "done")


def years():
    n = 100_000_000
    with open(os.path.join(OUT, "caida_years.keys"), "wb") as fh:
        for s in ("caida15", "caida16", "caida18", "caida19"):
            with open(os.path.join(OUT, s + ".keys"), "rb") as src:
                left = n * 8
                while left:
                    b = src.read(min(left, 1 << 26))
                    if not b:
                        raise SystemExit("%s is shorter than %d arrivals" % (s, n))
                    fh.write(b); left -= len(b)
    print("caida_years done")


if __name__ == "__main__":
    {"controlled": controlled, "zipf": zipf, "years": years}[sys.argv[1]]()
