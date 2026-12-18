# Input streams

Every stream is a flat binary file `NAME.keys`: little-endian `uint64`, one
key per arrival, in stream order. Next to it, `NAME.info` records the exact
source URLs/files, converter output (per-file packet/line counts), filters,
number of arrivals, number of distinct keys and the conversion date.
`STATUS.txt` has one line per stream (arrivals, distinct keys, size).

Downloads are streamed (`curl | gunzip | converter`); no raw file is kept.
Outputs go to `$STREAMS_DIR` (default `/home/user/exp/streams`), partial
files to `$TMP_DIR` (default `$STREAMS_DIR/tmp`).

## Regenerating

```sh
./webdocs.sh
./caida.sh            # caida15 caida16 caida18 caida19 (or name a subset)
./caida.sh caida15_30m   # 30-minute caida15 (+ caida15_30m.tbounds)
./github.sh
./google.sh             # google (48 h)
./google.sh google_week # 7 days
./mawi.sh             # mawi15 mawi17 mawi19 mawi21 mawi23 mawi25 (or a subset)
./github.sh --check 20  # optional: cross-check the JSON scanner on 20 sample hours
```

Each script compiles the C++ converters (`g++ -O2`, into `bin/`) on first
use via `common.sh`, retries failed transfers five times with backoff, and
appends to `STATUS.txt`. Requirements: bash, curl, gunzip, g++, GNU date,
python3 (only for `github.sh --check`). CAIDA files need CAIDA data-access
credentials for `data.caida.org` (pass them to curl, e.g. via `~/.netrc`).
Disk for the outputs: about 30 GB, plus about 8 GB for caida15_30m and
google_week (google_week needs about 8 GB more scratch space in `$TMP_DIR`
while it is being built).

| file | purpose |
|---|---|
| `common.sh` | shared helpers: build, `fetch_conv` (download+convert with retry, 404 detection), `finish` (stats, `.info`, `STATUS.txt`) |
| `pcap2keys.cc` | classic pcap (either byte order, us/ns) on stdin → IPv4 `(src<<32)\|dst` keys (optionally also per-key timestamps); link types 1 (Ethernet, any number of 802.1Q/802.1ad tags), 0, 12, 14, 101, 113, 228 |
| `pairs2keys.cc` | legacy `.pairs` (two LE uint32 holding the raw network-order address bytes) → the same keys as `pcap2keys` |
| `ints2keys.cc` | whitespace-separated decimal integers (FIMI format) → keys in file order |
| `ghactor.cc` | GH Archive JSON lines → `actor.id` keys; `ghactor_ref.py` is the reference implementation with Python's `json` module |
| `gfilter.cc`, `gbuild.cc` | Google trace: filter part files to the time range, then sort, hash, window bounds and event list |
| `tbounds.cc` | per-arrival timestamps → arrival index at the start of each fixed-width time window (`caida19.tbounds`, `caida15_30m.tbounds`) |
| `keystat.cc` | arrivals and exact distinct count of a `.keys` file |

## Resulting streams (built 2026-12-17)

| stream | arrivals | distinct keys | source |
|---|---:|---:|---|
| caida15 | 198,573,703 | 3,055,416 | equinix-chicago 2015-02-19 13:00–13:09 dirA |
| caida16 | 295,518,918 | 4,715,468 | equinix-chicago 2016-02-18 13:00–13:09 dirA |
| caida18 | 267,394,628 | 5,390,182 | equinix-nyc 2018-03-15 13:00–13:09 dirA |
| caida19 | 371,720,739 | 13,015,282 | equinix-nyc 2019-01-17 13:00–13:09 dirA (+ `caida19.tbounds`, 400 windows) |
| caida15_30m | 586,182,092 | 7,415,757 | equinix-chicago 2015-02-19 13:00–13:29 dirA (+ `caida15_30m.tbounds`, 1,200 windows); built 2026-12-18 |
| mawi15 | 130,851,014 | 21,740,696 | samplepoint-F 2015-04-09 14:00 (`.dump.gz`) |
| mawi17 | 75,415,202 | 23,321,798 | samplepoint-F 2017-04-09 14:00 |
| mawi19 | 116,581,772 | 26,750,514 | samplepoint-F 2019-04-09 14:00 |
| mawi21 | 92,559,982 | 7,204,929 | samplepoint-F 2021-04-09 14:00 |
| mawi23 | 50,268,497 | 8,623,654 | samplepoint-F 2023-04-09 14:00 |
| mawi25 | 204,085,890 | 41,846,254 | samplepoint-F 2025-04-09 14:00 |
| webdocs | 299,887,139 | 5,267,656 | FIMI webdocs.dat.gz |
| github | 51,535,518 | 1,863,269 | GH Archive 2015-01-01 .. 2015-04-10, all 2,400 hours present |
| google | 98,126,758 | 2,013,857 | clusterdata-2011-2 task_usage, first 48 h; 6,137,709 event rows |
| google_week | 289,645,487 | 5,450,102 | clusterdata-2011-2 task_usage, first 7 days (2,016 windows); 11,830,038 event rows |

## Streams

### caida15, caida16, caida18, caida19 (`caida.sh`)

CAIDA Anonymized Internet Traces, ten consecutive one-minute files of
direction A starting at 13:00:00 UTC
(`MONITOR.dirA.YYYYMMDD-130000.UTC.anon.pcap.gz` … `-130900`), from
`https://data.caida.org/datasets/passive-YYYY/MONITOR/YYYYMMDD-130000.UTC/`.

| stream | monitor | date |
|---|---|---|
| caida15 | equinix-chicago | 2015-02-19 |
| caida16 | equinix-chicago | 2016-02-18 |
| caida18 | equinix-nyc | 2018-03-15 |
| caida19 | equinix-nyc | 2019-01-17 |

For 2018 and 2019 the only monitor in `passive-2018/` and `passive-2019/`
is `equinix-nyc`; the stream uses the first listed date, which has all ten
13:00–13:09 dirA files. 2019-01-17 is the only 2019 date.

The files are raw IP (pcap link type 101). Item: one IPv4 packet; key =
`(src << 32) | dst`, addresses as host-order `uint32` of the anonymized
addresses (`ntohl` of the header fields). Non-IPv4 packets are skipped
(their count per file is in `.info`). Order: file order, then packet order.

**caida19.tbounds**, **caida15_30m.tbounds**: little-endian `uint64` array giving the
arrival index at which each 1.5-second window begins, followed by the total
arrival count, so its length is the number of windows + 1. Windows are
measured from the pcap timestamp of the first arrival (the first IPv4 packet
of 13:00): window `w = floor((ts - ts0) / 1.5 s)` and `bounds[0] = 0`. A
window with no arrivals repeats the next index. A timestamp earlier than one
already seen counts in the running-maximum window, which keeps the bounds
monotone; `NAME.info` gives the number of such timestamps (0 for both). The
array is built in the same pass as the keys: `pcap2keys TSFILE` writes one
timestamp (ns) per emitted key for each minute file, and the script feeds
these through a FIFO to a single `tbounds` process, which turns them into the
bounds (so the per-arrival timestamps are never stored in full).

caida15 and caida16 were produced from previously converted `.pairs` files
(`PAIRS_DIR=/home/user/exp/data ./caida.sh caida15 caida16`). The output is
byte-identical to converting the pcaps: we re-downloaded caida15 minute 13:00
and caida16 minute 13:09, ran `pcap2keys` on them and compared the bytes.
Without `PAIRS_DIR` the script downloads the pcaps.

### caida15_30m (`caida.sh caida15_30m`)

The 30-minute version of caida15: equinix-chicago 2015-02-19, direction A,
the thirty one-minute files `equinix-chicago.dirA.20150219-130000.UTC.anon.pcap.gz`
… `-132900` (all present), converted from the pcaps with `pcap2keys`
(link type 101), same key and order as the other CAIDA streams.
586,182,092 IPv4 packets (445,620 non-IPv4 skipped), 7,415,757 distinct
keys, 4.7 GB.

* The first ten minutes are exactly caida15: the first 198,573,703 keys
  (= caida15's arrival count) are byte-identical to `caida15.keys` (`cmp -n`),
  and `caida15_30m.tbounds[400]` (the 600 s mark) = 198,573,703.
* `caida15_30m.tbounds`: 1,200 windows of 1.5 s + total (1,201 entries),
  ts0 = 1424350800.000000000 (13:00:00 UTC), no out-of-order timestamps.
  16 windows are empty (30, 255, 341, 342, 532, 533, 659, 745, 790, 857,
  880, 924, 968, 969, 1011, 1137). These are gaps of about 1.5–4 s in the
  capture, inside the minute files, and the windows next to each one are
  partly filled. A typical window holds about 505,000 arrivals.

### mawi15, mawi17, mawi19, mawi21, mawi23, mawi25 (`mawi.sh`)

MAWI Working Group traffic archive, samplepoint-F, the 15-minute trace
`YYYYMMDD1400` (14:00–14:15 local time, JST) of April 9 of each year:
`https://mawi.wide.ad.jp/mawi/samplepoint-F/YYYY/YYYY04091400.pcap.gz`.
All six dates exist. For 2015 the file is published as
`201504091400.dump.gz`, which is also classic pcap. The script tries `.pcap.gz`
first, then `.dump.gz`. If neither exists on the nominal day, it takes the
nearest day (±1, ±2, … up to ±7) and records it in the `.info`.

The capture is Ethernet (link type 1). 802.1Q/802.1ad VLAN tags are stripped.
Only IPv4 is kept; IPv6, ARP and other ethertypes are skipped. Key and order
are as for CAIDA.

### webdocs (`webdocs.sh`)

`https://fimi.uantwerpen.be/data/webdocs.dat.gz` (FIMI repository). Each line
is one document as a list of term ids. Item: one term occurrence. The stream
reads line by line, left to right, and key = term id. No filtering. The file
has 1,692,082 lines, 299,887,139 arrivals and 5,267,656 distinct keys.

### github (`github.sh`)

GH Archive hourly files `https://data.gharchive.org/YYYY-MM-DD-H.json.gz`
(H = 0..23, no leading zero), 100 consecutive days 2015-01-01 through
2015-04-10 inclusive (2,400 hours). Item: one event (one JSON line); key =
`actor.id` (integer). Order: day, hour, then line order within the file.
Hours that return HTTP 404 are listed in `github.info`. Lines that are not
one well-formed JSON object, or that lack an integer `actor.id`, are skipped
and counted in `github.info`.

`ghactor.cc` is a structural JSON scanner. It tracks strings, escapes and
nesting, and takes key `id` inside the top-level `actor` object. To check it,
`github.sh --check N` compares its output on N evenly spaced hours with
`ghactor_ref.py` (Python `json`), byte for byte.

### google (`google.sh`)

Google cluster-usage trace 2011, version 2
(`https://storage.googleapis.com/clusterdata-2011-2/`, schema in
`schema.csv`). Times are microseconds and the trace starts at 600 s.

* `google.keys`: one arrival per **task_usage** row with start time
  (field 1) in `[600e6, 600e6 + 48*3600e6)`, i.e. the first 48 hours. Rows
  are ordered by start time; ties keep file order (stable sort). Key =
  `splitmix64(job_id * 0x9E3779B97F4A7C15 ^ task_index)` (job ID = field 3,
  task index = field 4), with the standard splitmix64:
  `z = x + 0x9E3779B97F4A7C15; z = (z ^ z>>30) * 0xBF58476D1CE4E5B9;
  z = (z ^ z>>27) * 0x94D049BB133111EB; return z ^ z>>31` (all mod 2^64).
  No two distinct (job, task) pairs in this range map to the same key (see
  `google.info`).
* `google.bounds`: `uint64[577]`. `bounds[w]` is the index of the first
  arrival of 5-minute window `w = floor((start - 600e6) / 300e6)`, for
  w = 0..575, and `bounds[576]` = number of arrivals.
* `google.events.csv`: `key,time_us,event_type` for every **task_events**
  row with time in `[600e6, 600e6 + 49*3600e6)` (the 48 h plus one hour, so
  ends near the boundary are included) and event type 2..6 (EVICT, FAIL,
  FINISH, KILL, LOST). Key is the same hash of (job ID = field 3, task
  index = field 4), and rows are ordered by time, then file order. Rows are
  not restricted to keys that appear in `google.keys`.

The part files `part-NNNNN-of-00500.csv.gz` are in time order and do not
overlap. Both tables are read from part 0 onwards, and reading stops at the
first part whose smallest timestamp is past the range. task_usage parts
00000–00035 and task_events parts 00000–00036 are read; per-part row counts
and time ranges are in `google.info`.

### google_week (`google.sh google_week`)

Built 2026-12-18. Identical construction to `google`, but over the first
**7 days**: task_usage start time in `[600e6, 600e6 + 168*3600e6)` us and
task_events time in `[600e6, 600e6 + 169*3600e6)` us.

* `google_week.keys`: 289,645,487 arrivals, 5,450,102 distinct keys
  (= distinct (job, task) pairs, no hash collisions); input already in time
  order.
* `google_week.bounds`: `uint64[2017]` (2,016 five-minute windows + total),
  no empty window.
* `google_week.events.csv`: 11,830,038 rows (EVICT 1,479,014, FAIL
  3,944,328, FINISH 4,167,753, KILL 2,237,869, LOST 1,074).

task_usage parts 00000–00121 and task_events parts 00000–00122 are read
(the last part of each lies past the range and contributes no rows).
The first 48 h reproduce `google` exactly: `google.keys`, `google.bounds`
and `google.events.csv` are byte-for-byte prefixes of `google_week.keys`,
`google_week.bounds` and `google_week.events.csv` (checked with `cmp -n`).

`gbuild` memory-maps the task_usage record file and streams the keys
(stable index sort only if the input is out of order) and counts distinct
pairs/keys with hash sets, so a week fits in memory (the record file is
about 7 GB). On the 48 h range it gives the same output as the earlier
in-memory version.
