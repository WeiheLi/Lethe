"""Citi Bike 2024 trips as a key stream for bin/run (one little-endian u64 per arrival, in start-time order).

Source: https://s3.amazonaws.com/tripdata/2024MM-citibike-tripdata.zip (MM = 01..12); each zip holds one or more
CSV files with the columns ride_id, rideable_type, started_at, ended_at, start_station_name, start_station_id,
end_station_name, end_station_id, ...  One arrival per trip; key = 64-bit BLAKE2b of "start_station_id|end_station_id"
(0 mapped to 1), the route. Trips with an empty start or end station id are skipped (counted). Order = (started_at,
file order). Months are downloaded one at a time and deleted after reading.

usage: python3 citibike_stream.py WORKDIR OUT.keys
"""
import csv, datetime, hashlib, io, os, subprocess, sys, zipfile
import numpy as np

work, out = sys.argv[1], sys.argv[2]
os.makedirs(work, exist_ok=True)
keys, ts = [], []
total = skipped = 0
files = []
for mm in range(1, 13):
    url = "https://s3.amazonaws.com/tripdata/2024%02d-citibike-tripdata.zip" % mm
    zp = os.path.join(work, "2024%02d.zip" % mm)
    subprocess.run(["curl", "-s", "-L", "--retry", "3", "-o", zp, url], check=True)
    with zipfile.ZipFile(zp) as z:
        names = [n for n in z.namelist() if n.lower().endswith(".csv") and "__MACOSX" not in n]
        for n in sorted(names):
            files.append(n)
            with z.open(n) as fh:
                r = csv.DictReader(io.TextIOWrapper(fh, encoding="utf-8", newline=""))
                for row in r:
                    total += 1
                    a, b = (row.get("start_station_id") or "").strip(), (row.get("end_station_id") or "").strip()
                    if not a or not b:
                        skipped += 1; continue
                    k = int.from_bytes(hashlib.blake2b((a + "|" + b).encode(), digest_size=8).digest(), "little")
                    keys.append(k or 1)
                    t = row["started_at"].strip()
                    ts.append(int(datetime.datetime.fromisoformat(t[:19]).timestamp()))
    os.remove(zp)
    print("2024-%02d done: trips so far %d, skipped %d" % (mm, total, skipped), flush=True)
k = np.array(keys, dtype=np.uint64); t = np.array(ts, dtype=np.int64)
del keys, ts
order = np.argsort(t, kind="stable"); k = k[order]
assert not (k == 0).any()
k.astype("<u8").tofile(out)
info = os.path.splitext(out)[0] + ".info"
with open(info, "w") as fh:
    fh.write("stream: citibike\nsource: https://s3.amazonaws.com/tripdata/2024MM-citibike-tripdata.zip, MM = 01..12\n")
    fh.write("item: one trip; key = BLAKE2b-64(start_station_id|end_station_id), 0 -> 1 (the route); order = (started_at, file order)\n")
    fh.write("csv files read: %d\ntrips %d skipped (empty station id) %d\n" % (len(files), total, skipped))
    fh.write("stats: arrivals %d distinct %d bytes %d\nconverted: %sZ\n" % (len(k), len(np.unique(k)), len(k) * 8,
             datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")))
print(open(info).read())
