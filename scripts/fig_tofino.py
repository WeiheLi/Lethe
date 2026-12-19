"""Fig. 4 of the paper: the workflow of Vigil-T on Tofino 1 as placed by bf-p4c
(hw/tofino/vigil_t.p4 at 4,096 buckets a row: 11 of 12 ingress stages).

usage: python3 fig_tofino.py OUT.pdf
"""
import sys

import matplotlib
matplotlib.use("pdf")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

plt.rcParams.update({"font.family": "Liberation Sans", "font.size": 6.6, "pdf.fonttype": 42})
W, H = 243.4, 134.0
fig = plt.figure(figsize=(W / 72, H / 72))
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(0, H); ax.axis("off")

C = {"hash": "#d9dde3", "key": "#6fa8dc", "tau": "#c9dcf0", "silence": "#e8eaee",
     "count": "#f6b26b", "gap": "#d6ecd9", "flag": "#93c9a0", "out": "#5aa86d", "free": "#ffffff"}
EDGE = "#3d4a5c"


def box(x, y, w, h, fc, ec=EDGE, lw=0.5, r=1.2, ls="-", z=2):
    p = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=%g" % r, fc=fc, ec=ec, lw=lw, ls=ls, zorder=z)
    ax.add_patch(p)
    return p


def arrow(x0, y0, x1, y1, ls="-", rad=0.0, lw=0.6):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=5, lw=lw, color="#222222",
                                 ls=ls, connectionstyle="arc3,rad=%g" % rad, zorder=3))


# ---- pipeline (top)
box(44, 80, 142, 40, "#e4ebf5", ec="none", r=2, z=1)                       # ingress
ax.text(115, 124.5, "Ingress: 11 of 12 stages", ha="center", va="center", fontsize=6.8)
box(3, 112, 36, 18, "white"); ax.text(21, 121, "Packet\ngenerator", ha="center", va="center", fontsize=6.3, linespacing=1.05)
box(3, 88, 30, 13, "white"); ax.text(18, 94.5, "In port", ha="center", va="center")
box(46, 85, 8, 30, "white"); ax.text(50, 100, "Parser", rotation=90, ha="center", va="center", fontsize=6.2)
stage_color = ["hash", "key", "key", "tau", "silence", "silence", "count", "gap", "gap", "flag", "out", "free"]
for i in range(12):
    x = 57 + i * 9.8
    box(x, 88, 8.4, 24, C[stage_color[i]], r=0.6, lw=0.45)
    if i < 11:
        ax.text(x + 4.2, 100, str(i), ha="center", va="center", fontsize=6.4)
box(176, 85, 8, 30, "white"); ax.text(180, 100, "Deparser", rotation=90, ha="center", va="center", fontsize=6.2)
box(191, 85, 22, 30, "#e4ebf5", ec="none", r=2, z=1)
ax.text(202, 100, "Egress\n(no\ntables)", ha="center", va="center", fontsize=6.2, linespacing=1.05)
box(219, 94, 21, 12, "white"); ax.text(229.5, 100, "Out", ha="center", va="center")
arrow(33, 94.5, 46, 94.5); arrow(184, 100, 191, 100); arrow(213, 100, 219, 100)
arrow(39, 121, 47, 113, rad=-0.25)
box(192, 118, 48, 14, "white", ls=(0, (2, 1)))
ax.text(216, 125, "Control plane:\nreceives reports", ha="center", va="center", fontsize=6.2, linespacing=1.05)
arrow(160, 112, 192, 124, ls=(0, (2, 1)), rad=-0.3)
ax.annotate("", xy=(50, 85), xytext=(180, 85), arrowprops=dict(arrowstyle="-|>", lw=0.5, ls=(0, (2, 1)),
            color="#555555", connectionstyle="bar,fraction=-0.05", mutation_scale=5))
ax.text(20, 106.5, "scan packets", ha="center", va="center", fontsize=6.2)
ax.text(115, 72.5, "resubmission: a packet that takes a bucket writes it in pass 2", ha="center", va="center", fontsize=6.3)

# ---- what each stage does (bottom)
box(3, 2, 237, 66, "#eef1f5", ec="none", r=2, z=1)
ax.text(8, 62, "Ingress stages", fontsize=6.9, weight="bold", va="center")
rows = [("0", "hash", "hash the key, pick both buckets"),
        ("1–2", "key", "keys: compare, write, or read"),
        ("3", "tau", "last seen: read window $\\tau$"),
        ("4–5", "silence", "silence $s$ and $h=\\lfloor (s{+}1)/2\\rfloor$"),
        ("6", "count", "count $\\widehat{P}$: add, test, read"),
        ("7–8", "gap", "$s>g$: range match (TCAM)"),
        ("9", "flag", "flag $r$: clear, or mark"),
        ("10", "out", "forward, resubmit, or report")]
for k, (st, c, t) in enumerate(rows):
    col, rr = divmod(k, 4)
    x0 = 6 + col * 118
    y = 51 - rr * 13
    box(x0, y - 4.6, 14, 9.2, C[c], r=1.0, lw=0.45)
    ax.text(x0 + 7, y, st, ha="center", va="center", fontsize=6.4)
    ax.text(x0 + 17, y, t, ha="left", va="center", fontsize=6.4)
fig.savefig(sys.argv[1] if len(sys.argv) > 1 else "fig5.pdf")
