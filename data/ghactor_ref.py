# Reference (slow) implementation of ghactor using the standard json module,
# used to cross-check ghactor on sample hours:
#   curl -s URL | gunzip -c | python3 -I ghactor_ref.py > ref.keys
import json, struct, sys
out = []; lines = ok = bad = noactor = 0
for line in sys.stdin.buffer:
    if not line.strip():
        continue
    lines += 1
    try:
        o = json.loads(line)
    except Exception:
        bad += 1; continue
    a = o.get("actor") if isinstance(o, dict) else None
    i = a.get("id") if isinstance(a, dict) else None
    if isinstance(i, int) and not isinstance(i, bool) and i >= 0:
        out.append(i); ok += 1
    else:
        noactor += 1
sys.stdout.buffer.write(struct.pack("<%dQ" % len(out), *out))
print("lines %d ok %d badparse %d noactor %d" % (lines, ok, bad, noactor), file=sys.stderr)
