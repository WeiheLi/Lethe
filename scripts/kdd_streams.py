"""Convert two data-mining streams to the 8-byte key format of bin/run (one little-endian u64 per arrival,
in time order; key 0 is reserved for an empty bucket and never occurs).

  stackoverflow  SNAP sx-stackoverflow (https://snap.stanford.edu/data/sx-stackoverflow.txt.gz):
                 one line "SRC TGT UNIXTS" per interaction (answer to a question, comment on a question or an
                 answer); key = SRC + 1, the acting user. Ordered by timestamp, ties in file order.
  amazon         Amazon Reviews 2023, Books, 0-core rating-only CSV
                 (https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023, benchmark/0core/rating_only/Books.csv):
                 "user_id,parent_asin,rating,timestamp" per rating; key = 64-bit BLAKE2b of user_id (0 mapped to 1),
                 the reviewer. Ordered by timestamp, ties in file order.

usage: python3 kdd_streams.py stackoverflow IN.txt.gz OUT.keys
       python3 kdd_streams.py amazon IN.csv OUT.keys
Writes OUT.keys and OUT.info (source, rules, counts).
"""
import datetime, gzip, hashlib, os, sys
import numpy as np


def main():
    kind, src, out = sys.argv[1], sys.argv[2], sys.argv[3]
    keys, ts, bad = [], [], 0
    if kind == "stackoverflow":
        with gzip.open(src, "rt") as fh:
            for line in fh:
                p = line.split()
                if len(p) != 3:
                    bad += 1; continue
                keys.append(int(p[0]) + 1); ts.append(int(p[2]))
        rule = "key = SRC + 1 (the acting user); order = (timestamp, line)"
        url = "https://snap.stanford.edu/data/sx-stackoverflow.txt.gz"
    elif kind == "amazon":
        with open(src) as fh:
            head = fh.readline().strip()
            assert head == "user_id,parent_asin,rating,timestamp", head
            for line in fh:
                p = line.rstrip("\n").split(",")
                if len(p) != 4 or not p[0]:
                    bad += 1; continue
                k = int.from_bytes(hashlib.blake2b(p[0].encode(), digest_size=8).digest(), "little")
                keys.append(k or 1); ts.append(int(float(p[3])))
        rule = "key = BLAKE2b-64(user_id), 0 -> 1 (the reviewer); order = (timestamp, line)"
        url = "https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023 (benchmark/0core/rating_only/Books.csv)"
    else:
        sys.exit("unknown kind " + kind)
    k = np.array(keys, dtype=np.uint64); t = np.array(ts, dtype=np.int64)
    del keys, ts
    order = np.argsort(t, kind="stable")
    k = k[order]
    assert not (k == 0).any()
    k.astype("<u8").tofile(out)
    t0, t1 = t.min(), t.max()
    unit = 1000 if kind == "amazon" else 1
    fmt = lambda v: datetime.datetime.utcfromtimestamp(v / unit).strftime("%Y-%m-%d")
    with open(os.path.splitext(out)[0] + ".info", "w") as fh:
        fh.write("stream: %s\nsource: %s\nitem: %s\nskipped lines: %d\n" % (os.path.basename(out)[:-5], url, rule, bad))
        fh.write("time span: %s .. %s\nstats: arrivals %d distinct %d bytes %d\nconverted: %sZ\n" % (
            fmt(t0), fmt(t1), len(k), len(np.unique(k)), len(k) * 8, datetime.datetime.utcnow().isoformat(timespec="seconds")))
    print(open(os.path.splitext(out)[0] + ".info").read())


if __name__ == "__main__":
    main()
