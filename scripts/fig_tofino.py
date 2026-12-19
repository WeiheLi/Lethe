"""Fig. 4 of the paper: the workflow of Vigil-T on Tofino 1 as placed by bf-p4c (hw/tofino/vigil_t.p4,
11 of 12 ingress stages at 4,096 buckets a row). Four example packets cross the pipeline; circled numbers
are the steps of Sec. 5.2.

usage: python3 fig_tofino.py OUT.pdf
"""
import sys

import matplotlib
matplotlib.use("pdf")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Circle

plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Arial", "Liberation Sans", "DejaVu Sans"],
                     "font.size": 6.3, "pdf.fonttype": 42, "mathtext.fontset": "dejavusans"})
W, H = 243.0, 156.0
fig = plt.figure(figsize=(W / 72, H / 72))
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(0, H); ax.axis("off")
INK, MUTED = "#22303c", "#6b7682"
PANEL, PANEL_E = "#f3f5f8", "#c9d1da"
COLS = {"keys": ("#d3ece8", "#2a9d8f"), "win": ("#e3e8ef", "#7d8a99"), "cnt": ("#fbe1cc", "#e8762c"),
        "due": ("#e3e8ef", "#7d8a99"), "flag": ("#e6def2", "#7b5ea7"), "dec": ("#3b4a5a", "#3b4a5a")}
OK, NO, REP, RES = "#2e8b57", "#c0392b", "#2e8b57", "#c0392b"


def box(x, y, w, h, fc, ec, lw=0.7, r=2.0, ls="-", z=2):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=%g" % r, fc=fc, ec=ec, lw=lw, ls=ls, zorder=z))


def arrow(pts, color=INK, ls="-", lw=0.8, z=5):
    for (x0, y0), (x1, y1) in zip(pts[:-2], pts[1:-1]):
        ax.plot([x0, x1], [y0, y1], color=color, lw=lw, ls=ls, zorder=z, solid_capstyle="butt")
    (x0, y0), (x1, y1) = pts[-2], pts[-1]
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=5.5, lw=lw, color=color, ls=ls,
                                 zorder=z, shrinkA=0, shrinkB=0))


def step(x, y, n):
    ax.add_patch(Circle((x, y), 4.0, fc="#ffd166", ec=INK, lw=0.5, zorder=8))
    ax.text(x, y - 0.2, str(n), ha="center", va="center", fontsize=5.6, weight="bold", zorder=9)


def mark(x, y, t, c=INK, bold=False, fs=6.3):
    ax.text(x, y, t, ha="center", va="center", color=c, fontsize=fs, weight="bold" if bold else "normal", zorder=7,
            family="DejaVu Sans" if t in ("\u2713", "\u2717") else None)


# control plane / data plane
ax.plot([0, W], [131, 131], color=MUTED, lw=0.6, ls=(0, (3, 2)))
ax.text(2, 134, "control plane", ha="left", va="bottom", color=MUTED, fontsize=5.8, style="italic")
ax.text(2, 128, "data plane", ha="left", va="top", color=MUTED, fontsize=5.8, style="italic")
box(118, 137, 72, 13, INK, INK, r=2.5, z=3)
ax.text(154, 143.5, "Controller: reports", ha="center", va="center", color="white", weight="bold", fontsize=6.2, zorder=4)

# pipeline panel and stage columns
box(44, 3, 189, 115, PANEL, PANEL_E, lw=0.7, r=4, z=1)
ax.text(146, 8.5, "ingress pipeline: 11 of 12 stages", ha="center", va="center", color=MUTED, fontsize=5.8, style="italic")
cols = [("keys", "Keys", "1\u20132"), ("win", "$\\tau$", "3"), ("win", "$s'$", "4\u20135"), ("cnt", "$\\widehat{P}$", "6"),
        ("due", "$s{>}g$", "7\u20138"), ("flag", "$r$", "9"), ("dec", "Decide", "10")]
CX = {}
x = 63; CW = 17.0; GAP = 5.0
for key, lab, st in cols:
    fc, ec = COLS[key]
    box(x, 15, CW, 82, fc, ec, lw=0.8, r=2.5, z=2)
    ax.text(x + CW / 2, 101, lab, ha="center", va="center", color=INK, fontsize=6.3,
            weight="bold" if key in ("keys", "dec") else "normal")
    ax.text(x + CW / 2, 18.5, st, ha="center", va="center", color="white" if key == "dec" else MUTED, fontsize=5.2)
    CX[lab] = x + CW / 2
    x += CW + GAP
box(50, 15, 8, 82, "#ffffff", "#7d8a99", lw=0.6, r=2, z=2)
ax.text(54, 56, "Hash (stage 0)", rotation=90, ha="center", va="center", color=MUTED, fontsize=5.4, zorder=3)

# packets and their lanes
lanes = [(84, "$f_1$", "#b9d9f0"), (66, "$f_3$", "#b9d9f0"), (48, "$f_4$", "#b9d9f0"), (30, "scan $i$", "#ffe2a8")]
ax.text(20, 101, "Packets", ha="center", va="center", color=INK, weight="bold", fontsize=6.3)
for y, lab, fc in lanes:
    box(4, y - 5, 32, 10, fc, INK, lw=0.6, r=2, z=3)
    ax.text(20, y, lab, ha="center", va="center", fontsize=6.3, zorder=4)
    ax.plot([36, 228], [y, y], color="#9aa5b1", lw=0.6, zorder=1)
ax.text(20, 11, "from the packet\ngenerator", ha="center", va="center", color=MUTED, fontsize=5.0, linespacing=0.95)
ax.annotate("", xy=(20, 24.5), xytext=(20, 16.5), arrowprops=dict(arrowstyle="-|>", mutation_scale=5, lw=0.6, color=MUTED))

dec = CX["Decide"]
T, S, PH, SG, RR = CX["$\\tau$"], CX["$s'$"], CX["$\\widehat{P}$"], CX["$s{>}g$"], CX["$r$"]
mark(CX["Keys"], 84, "\u2713", OK, True); mark(T, 84, "$\\leftarrow c$", fs=5.8)
mark(PH, 84, "+1", bold=True); mark(RR, 84, "$\\leftarrow 0$", fs=5.8); mark(dec, 84, "hit", "white", True)
mark(CX["Keys"], 66, "\u2717", NO, True); mark(S, 66, "6", fs=6); mark(PH, 66, "\u2713", OK, True); mark(dec, 66, "take", "white", True)
mark(CX["Keys"], 48, "\u2717", NO, True); mark(S, 48, "1", fs=6); mark(PH, 48, "\u2717", NO, True); mark(dec, 48, "skip", "white", True)
mark(SG, 30, "\u2713", OK, True); mark(RR, 30, "$\\leftarrow 1$", fs=5.8); mark(dec, 30, "report", "white", True, fs=5.6)

# resubmission of f3 (pass 2 writes the bucket), and the digest of the due report
arrow([(dec + 8.5, 66), (238, 66), (238, 122), (40, 122), (40, 70), (36, 70)], color=RES, ls=(0, (3, 1.5)))
ax.text(142, 123.5, "resubmit: pass 2 writes $(f_3,1,c,0)$", ha="center", va="bottom", color=RES, fontsize=5.8)
arrow([(dec + 8.5, 30), (230, 30), (230, 143.5), (190, 143.5)], color=REP, ls=(0, (3, 1.5)))
ax.text(226.5, 57, "digest", rotation=90, ha="center", va="center", color=REP, fontsize=5.6)

# steps of Sec. 5.2
step(CX["Keys"], 111.5, 1)
step(PH, 111.5, 2)
step(100, 122, 3)
step(SG, 111.5, 4)
fig.savefig(sys.argv[1] if len(sys.argv) > 1 else "fig5.pdf")
