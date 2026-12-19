"""Reference implementation of Algorithm 1 and of the ground truth, written
from the paper and independent of src/, for checking bin/run and bin/gt on
small random streams. Uses the same hash functions as src/common.h.

usage: python3 ref_vigil.py N_TESTS
"""
import os
import random
import struct
import subprocess
import sys
import tempfile

MASK = (1 << 64) - 1
HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.environ.get("VGBIN", os.path.join(HERE, "..", "bin"))


def mix64(x):
    x &= MASK
    x ^= x >> 30; x = (x * 0xbf58476d1ce4e5b9) & MASK
    x ^= x >> 27; x = (x * 0x94d049bb133111eb) & MASK
    x ^= x >> 31
    return x


def hseed(seed, salt, i):
    return mix64(((seed * 0x9E3779B97F4A7C15) & MASK) ^ mix64(salt + 0x632BE59BD9B4E019 * (i + 1)))


def hidx(key, s, n):
    return (mix64(key ^ s) * n) >> 64


def bounds(n, W):
    return [n * i // W for i in range(W + 1)]


def windows(keys, W):
    b = bounds(len(keys), W)
    win = []
    c = 0
    for q in range(len(keys)):
        while q == b[c + 1]:
            c += 1
        win.append(c)
    return win


def ground_truth(keys, W, L, g):
    win = windows(keys, W)
    seen = {}
    for k, c in zip(keys, win):
        seen.setdefault(k, [])
        if not seen[k] or seen[k][-1] != c:
            seen[k].append(c)
    ev = []
    for k, ws in seen.items():
        s = set(ws)
        for j, t in enumerate(ws):
            P = j + 1
            if P >= L and t <= W - 1 - g and all(u not in s for u in range(t + 1, t + g + 1)):
                ev.append((k, t, P))
    return sorted(ev)


def vigil(keys, W, L, g, rho, d, mem, seed):
    M = mem // 13
    M = max(M, d)
    M -= M % d
    R = M // d
    hs = [hseed(seed, 0x5649474C, i) for i in range(d)]
    T = [[0, 0, 0, 0] for _ in range(M)]   # id, P, tau, r
    out = []
    win = windows(keys, W)

    def sil(b, c): return c - T[b][2]

    def dorm(b, c): return sil(b, c) > rho * min(T[b][1], L)

    def rank(b, c):
        if T[b][1] == 0 or (T[b][3] == 1 and dorm(b, c)): return 0
        if T[b][1] >= L: return W + 1
        return T[b][1]

    def close(c):
        for b in range(M):
            if T[b][1] >= L and T[b][3] == 0 and sil(b, c) >= g:
                out.append((T[b][0], c, T[b][1])); T[b][3] = 1

    c = 0
    for q, f in enumerate(keys):
        while win[q] > c:
            close(c); c += 1
        B = [i * R + hidx(f, hs[i], R) for i in range(d)]
        hit = [b for b in B if T[b][1] > 0 and T[b][0] == f]
        if hit:
            b = hit[0]
            if T[b][3] == 0 and T[b][1] >= L and sil(b, c) > g:
                out.append((f, T[b][2] + g, T[b][1]))
            T[b][3] = 0
            if T[b][2] != c:
                T[b][1] += 1; T[b][2] = c
            continue
        key = lambda i: (rank(B[i], c), -(sil(B[i], c) if T[B[i]][1] else 1 << 40), i)
        y = B[min(range(d), key=key)]
        if rank(y, c) == 0:
            T[y] = [f, 1, c, 0]
        elif T[y][1] >= L:
            pass
        elif dorm(y, c):
            T[y][1] -= 1
            if T[y][1] == 0:
                T[y] = [f, 1, c, 0]
    while c < W:
        close(c); c += 1
    return out


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    rng = random.Random(7)
    tmp = tempfile.mkdtemp()
    bad = 0; tot_rep = 0; tot_ev = 0
    for t in range(n):
        W = rng.randint(6, 40); L = rng.randint(2, 6); g = rng.randint(1, min(5, W - 2))
        rho = rng.choice([0.5, 1.0, 1.5, 2.0, 3.0]); d = rng.choice([1, 2, 3, 4])
        nb = d * rng.randint(1, 6); mem = nb * 13; seed = rng.randint(1, 1 << 30)
        nitems = rng.randint(1, 3 * nb)
        pr = [rng.random() for _ in range(nitems)]
        keys = []
        per = rng.randint(1, 6)
        for c in range(W):
            arr = []
            for f in range(nitems):
                if rng.random() < pr[f]:
                    arr += [f + 1] * rng.randint(1, 3)
            rng.shuffle(arr)
            arr = (arr + [10 ** 6 + c * 10 + j for j in range(per)])[:max(1, len(arr) + per)]
            keys += arr
        kp = os.path.join(tmp, "s.keys"); ep = os.path.join(tmp, "s.events"); rp = os.path.join(tmp, "s.rep")
        with open(kp, "wb") as fh:
            fh.write(struct.pack("<%dQ" % len(keys), *keys))
        # windows of the C++ code are by count; rebuild the reference stream the same way
        subprocess.run([os.path.join(BIN, "gt"), kp, str(W), str(L), str(g), ep], check=True, capture_output=True)
        evs = []
        with open(ep, "rb") as fh:
            data = fh.read()
        for i in range(0, len(data), 24):
            k, tl, P = struct.unpack_from("<Qii", data, i)
            evs.append((k, tl, P))
        ref_ev = ground_truth(keys, W, L, g)
        if sorted(evs) != ref_ev:
            print("GT MISMATCH", t, sorted(evs)[:5], ref_ev[:5]); bad += 1; continue
        subprocess.run([os.path.join(BIN, "run"), "--stream", kp, "--events", ep, "--method", "vigil",
                        "--mem", str(mem), "--W", str(W), "--L", str(L), "--g", str(g), "--rho", str(rho),
                        "--d", str(d), "--seed", str(seed), "--reports", rp], check=True, capture_output=True)
        with open(rp, "rb") as fh:
            data = fh.read()
        got = [struct.unpack_from("<Qii", data, i) for i in range(0, len(data), 16)]
        ref = vigil(keys, W, L, g, rho, d, mem, seed)
        tot_rep += len(ref); tot_ev += len(ref_ev)
        if [tuple(x) for x in got] != ref:
            print("VIGIL MISMATCH", t, W, L, g, rho, d, mem, got[:4], ref[:4]); bad += 1
    print("tests", n, "mismatches", bad, "reports", tot_rep, "events", tot_ev)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
