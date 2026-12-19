"""Seed results3 with the baseline runs of results2: the baselines' code did not change with the
unified Vigil rule, and their runs are deterministic, so run_d3.sh skips them and reruns only Vigil,
Vigil-B and Vigil-T. Timed runs (speed_kb50, exact) are not seeded: they are redone in one session.
usage: python3 seed_d3.py SRC DST"""
import os, re, shutil, sys
src, dst = sys.argv[1], sys.argv[2]
os.makedirs(dst, exist_ok=True)
VIG = re.compile(r"variant=(vigil|vigilb|vigilt|vigilcl|vigilsimd|exact|exactwheel)\b")
SKIP = {"speed_kb50.txt", "exact.txt", "vigilt.txt", "speed_all.txt", "speed_all2.txt", "speed.txt"}
for f in sorted(os.listdir(src)):
    p = os.path.join(src, f)
    if os.path.isfile(p) and f.endswith(".txt") and f not in SKIP and not f.startswith(("internals_", "model_", "survival_", "first_", "ghosts_")) and f != "README.md":
        lines = [l for l in open(p) if l.startswith("cfg=") and not VIG.search(l)]
        if lines:
            open(os.path.join(dst, f), "w").writelines(lines); print(f, len(lines))
for d in ("google", "google_week", "controlled_w", "aae", "google_release"):
    sd = os.path.join(src, d)
    if not os.path.isdir(sd):
        continue
    os.makedirs(os.path.join(dst, d), exist_ok=True); n = 0
    for f in os.listdir(sd):
        if re.search(r"(^|_)(m_)?vigil|summary\.txt|labels\.bin", f) or f.startswith(("m_vigil", "vigil")):
            continue
        if "_vigil" in f:
            continue
        shutil.copy2(os.path.join(sd, f), os.path.join(dst, d, f)); n += 1
    print(d, n)
