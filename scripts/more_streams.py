"""Two more data-mining streams in the key format of bin/run (little-endian u64 per arrival, time order).

  taxi      NYC TLC yellow taxi trips of 2024 (https://d37ci6vzurychx.cloudfront.net/trip-data/
            yellow_tripdata_2024-MM.parquet, MM = 01..12); one arrival per trip, key = PULocationID * 1000 +
            DOLocationID + 1 (the zone pair); trips with a missing zone or a pickup time outside 2024 are skipped.
            Order = (tpep_pickup_datetime, file order).
  wikitalk  SNAP wiki-talk-temporal (https://snap.stanford.edu/data/wiki-talk-temporal.txt.gz): one line
            "SRC TGT UNIXTS" per message written on a user talk page of English Wikipedia; key = SRC + 1, the
            writer. Order = (timestamp, line).

  dewiki    Wikimedia mediawiki_history, German Wikipedia, 2024
            (https://dumps.wikimedia.org/other/mediawiki_history/2026-11/dewiki/2026-11.dewiki.2024.tsv.bz2):
            one arrival per revision created (event_entity = revision, event_type = create); key = 64-bit BLAKE2b
            of event_user_text (column 9: the user name, or the IP address of an anonymous editor; 0 mapped to 1),
            the editor; revisions with an empty user text are skipped. Order = (event_timestamp, line).

usage: python3 more_streams.py taxi WORKDIR OUT.keys | python3 more_streams.py wikitalk IN.txt.gz OUT.keys
       python3 more_streams.py dewiki IN.tsv.bz2 OUT.keys
       python3 more_streams.py enwiki PARTS_DIR OUT.keys   (PARTS_DIR/2024-MM.txt: "timestamp<TAB>user_text" of each
            created revision of English Wikipedia, cut by enwiki_parts.sh from
            https://dumps.wikimedia.org/other/mediawiki_history/2026-11/enwiki/2026-11.enwiki.2024-MM.tsv.bz2;
            same rules as dewiki)
"""
import datetime, gzip, os, subprocess, sys
import numpy as np


def write(out, k, t, source, rule, skipped, unit=1):
    order = np.argsort(t, kind="stable"); k = k[order]
    assert not (k == 0).any()
    k.astype("<u8").tofile(out)
    fmt = lambda v: datetime.datetime.fromtimestamp(v / unit, datetime.timezone.utc).strftime("%Y-%m-%d")
    with open(os.path.splitext(out)[0] + ".info", "w") as fh:
        fh.write("stream: %s\nsource: %s\nitem: %s\nskipped: %d\ntime span: %s .. %s\n" % (
            os.path.basename(out)[:-5], source, rule, skipped, fmt(t.min()), fmt(t.max())))
        fh.write("stats: arrivals %d distinct %d bytes %d\nconverted: %sZ\n" % (len(k), len(np.unique(k)), len(k) * 8,
                 datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")))
    print(open(os.path.splitext(out)[0] + ".info").read())


kind = sys.argv[1]
if kind == "taxi":
    import pyarrow.parquet as pq
    work, out = sys.argv[2], sys.argv[3]
    os.makedirs(work, exist_ok=True)
    ks, ts, skipped = [], [], 0
    lo = int(datetime.datetime(2024, 1, 1, tzinfo=datetime.timezone.utc).timestamp())
    hi = int(datetime.datetime(2025, 1, 1, tzinfo=datetime.timezone.utc).timestamp())
    for mm in range(1, 13):
        f = os.path.join(work, "yellow_2024-%02d.parquet" % mm)
        subprocess.run(["curl", "-s", "-L", "--retry", "3", "-o", f,
                        "https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2024-%02d.parquet" % mm], check=True)
        tb = pq.read_table(f, columns=["tpep_pickup_datetime", "PULocationID", "DOLocationID"])
        pu = tb.column("PULocationID").to_numpy(zero_copy_only=False)
        do = tb.column("DOLocationID").to_numpy(zero_copy_only=False)
        tt = tb.column("tpep_pickup_datetime").cast("timestamp[s]").cast("int64").to_numpy(zero_copy_only=False)
        ok = (~np.isnan(pu.astype(float))) & (~np.isnan(do.astype(float))) & (tt >= lo) & (tt < hi)
        skipped += int((~ok).sum())
        ks.append((pu[ok].astype(np.uint64) * 1000 + do[ok].astype(np.uint64) + 1)); ts.append(tt[ok])
        os.remove(f)
        print("2024-%02d: %d trips" % (mm, int(ok.sum())), flush=True)
    write(out, np.concatenate(ks), np.concatenate(ts),
          "https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2024-MM.parquet, MM = 01..12",
          "one trip; key = PULocationID * 1000 + DOLocationID + 1 (the zone pair); order = (pickup time, file order)", skipped)
elif kind == "dewiki":
    import bz2, hashlib
    src, out = sys.argv[2], sys.argv[3]
    ks, ts, bad = [], [], 0
    with bz2.open(src, "rt", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            p = line.rstrip("\n").split("\t")
            if len(p) < 9 or p[2] != "revision" or p[3] != "create":
                continue
            if not p[8]:
                bad += 1; continue
            h = int.from_bytes(hashlib.blake2b(p[8].encode(), digest_size=8).digest(), "little") or 1
            ks.append(h)
            ts.append(int(datetime.datetime.strptime(p[4][:19], "%Y-%m-%d %H:%M:%S").replace(tzinfo=datetime.timezone.utc).timestamp()))
    write(out, np.array(ks, dtype=np.uint64), np.array(ts, dtype=np.int64), "https://dumps.wikimedia.org/other/mediawiki_history/2026-11/dewiki/2026-11.dewiki.2024.tsv.bz2",
          "one created revision; key = BLAKE2b-64 of event_user_text (the editor); order = (event_timestamp, line)", bad)
elif kind == "enwiki":
    import hashlib
    parts, out = sys.argv[2], sys.argv[3]
    ks, ts, bad = [], [], 0
    for mm in range(1, 13):
        with open(os.path.join(parts, "2024-%02d.txt" % mm), encoding="utf-8", errors="replace") as fh:
            for line in fh:
                p = line.rstrip("\n").split("\t")
                if len(p) < 2 or not p[1]:
                    bad += 1; continue
                ks.append(int.from_bytes(hashlib.blake2b(p[1].encode(), digest_size=8).digest(), "little") or 1)
                ts.append(int(datetime.datetime.strptime(p[0][:19], "%Y-%m-%d %H:%M:%S").replace(tzinfo=datetime.timezone.utc).timestamp()))
    write(out, np.array(ks, dtype=np.uint64), np.array(ts, dtype=np.int64),
          "https://dumps.wikimedia.org/other/mediawiki_history/2026-11/enwiki/2026-11.enwiki.2024-MM.tsv.bz2, MM = 01..12",
          "one created revision; key = BLAKE2b-64 of event_user_text (the editor); order = (event_timestamp, month, line)", bad)
elif kind == "wikitalk":
    src, out = sys.argv[2], sys.argv[3]
    ks, ts, bad = [], [], 0
    with gzip.open(src, "rt") as fh:
        for line in fh:
            p = line.split()
            if len(p) != 3:
                bad += 1; continue
            ks.append(int(p[0]) + 1); ts.append(int(p[2]))
    write(out, np.array(ks, dtype=np.uint64), np.array(ts, dtype=np.int64),
          "https://snap.stanford.edu/data/wiki-talk-temporal.txt.gz", "key = SRC + 1 (the writer); order = (timestamp, line)", bad)
