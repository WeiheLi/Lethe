"""Fig. 4 of the paper: the workflow of Vigil-T on Tofino 1 as placed by bf-p4c (hw/tofino/vigil_t.p4,
11 of 12 ingress stages at 4,096 buckets a row). Four packets of the running example (Fig. 2) cross the
pipeline, with what each stage computes for them; circled numbers are the steps of Sec. 5.2.

usage: python3 fig_tofino.py OUT.pdf
"""
import sys

import matplotlib
matplotlib.use("pdf")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Circle

plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Arial", "Liberation Sans", "DejaVu Sans"],
                     "font.size": 6.0, "pdf.fonttype": 42, "mathtext.fontset": "dejavusans"})
W, H = 243.0, 132.0
fig = plt.figure(figsize=(W / 72, H / 72))
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(0, H); ax.axis("off")
INK, MUTED = "#22303c", "#6b7682"
PANEL, PANEL_E = "#f3f5f8", "#c9d1da"
COLS = {"keys": ("#d3ece8", "#2a9d8f"), "win": ("#e3e8ef", "#7d8a99"), "cnt": ("#fbe1cc", "#e8762c"),
        "due": ("#e3e8ef", "#7d8a99"), "flag": ("#e6def2", "#7b5ea7"), "dec": ("#3b4a5a", "#3b4a5a")}
OK, NO, RES, REP = "#2e8b57", "#c0392b", "#c0392b", "#2e8b57"


def box(x, y, w, h, fc, ec, lw=0.7, r=2.0, ls="-", z=2):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=%g" % r, fc=fc, ec=ec, lw=lw, ls=ls, zorder=z))


def arrow(pts, color=INK, ls="-", lw=0.8, z=5):
    for (x0, y0), (x1, y1) in zip(pts[:-2], pts[1:-1]):
        ax.plot([x0, x1], [y0, y1], color=color, lw=lw, ls=ls, zorder=z, solid_capstyle="butt")
    (x0, y0), (x1, y1) = pts[-2], pts[-1]
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=5.5, lw=lw, color=color, ls=ls,
                                 zorder=z, shrinkA=0, shrinkB=0))


def step(x, y, n):
    ax.add_patch(Circle((x, y), 3.7, fc="#ffd166", ec=INK, lw=0.5, zorder=8))
    ax.text(x, y - 0.2, str(n), ha="center", va="center", fontsize=5.4, weight="bold", zorder=9)


def cell(x, y, t, c=INK, bold=False, fs=5.6):
    ax.text(x, y, t, ha="center", va="center", color=c, fontsize=fs, weight="bold" if bold else "normal", zorder=7)


# planes and controller
ax.plot([0, W], [116, 116], color=MUTED, lw=0.6, ls=(0, (3, 2)))
ax.text(2, 118, "control plane", ha="left", va="bottom", color=MUTED, fontsize=5.6, style="italic")
ax.text(2, 114, "data plane", ha="left", va="top", color=MUTED, fontsize=5.6, style="italic")
box(120, 119.5, 70, 11.5, INK, INK, r=2.5, z=3)
ax.text(155, 125.2, "Controller: reports", ha="center", va="center", color="white", weight="bold", fontsize=6.0, zorder=4)

# pipeline
PX0, PX1, PY0, PY1 = 38, 229, 3, 103
box(PX0, PY0, PX1 - PX0, PY1 - PY0, PANEL, PANEL_E, lw=0.7, r=4, z=1)
cols = [("keys", "Keys", "1\u20132", 15), ("win", "$\\tau$, $s$, $s'$", "3\u20135", 30), ("cnt", "Count $\\widehat{P}$", "6", 42),
        ("due", "$s\\geq g$", "7\u20138", 24), ("flag", "Flag $r$", "9", 22), ("dec", "Decide", "10", 25)]
CX = {}
x = 51; GAP = 2.8; CY0, CY1 = 13, 84
for key, lab, st, cw in cols:
    fc, ec = COLS[key]
    box(x, CY0, cw, CY1 - CY0, fc, ec, lw=0.8, r=2.5, z=2)
    ax.text(x + cw / 2, CY1 + 5.5, lab, ha="center", va="center", color=INK, fontsize=6.0, weight="bold")
    ax.text(x + cw / 2, CY0 + 3.2, ("stage " if cw >= 20 else "") + st, ha="center", va="center", color="white" if key == "dec" else MUTED, fontsize=4.8)
    CX[key] = x + cw / 2
    x += cw + GAP
box(41.5, CY0, 7, CY1 - CY0, "white", "#7d8a99", lw=0.6, r=2, z=2)
ax.text(45, (CY0 + CY1) / 2, "Hash (stage 0)", rotation=90, ha="center", va="center", color=MUTED, fontsize=5.0, zorder=3)

# four packets of the running example (Fig. 2: L = 4, g = 2)
lanes = [(74, "$f_1$, w. 8", "#b9d9f0"), (57, "$f_3$, w. 19", "#b9d9f0"), (40, "$f_3$, w. 5", "#b9d9f0"), (23, "scan, w. 6", "#ffe2a8")]
ax.text(18, 89.5, "Packets", ha="center", va="center", color=INK, weight="bold", fontsize=6.0)
for y, lab, fc in lanes:
    box(2, y - 5.5, 32, 11, fc, INK, lw=0.6, r=2, z=3)
    ax.text(18, y, lab, ha="center", va="center", fontsize=5.8, zorder=4)
    ax.plot([34, 226], [y, y], color="#b5bec8", lw=0.5, zorder=1)
ax.text(19, 13.5, "from the packet\ngenerator", ha="center", va="center", color=MUTED, fontsize=4.6, linespacing=0.9)
K, T, C, D, F, X = CX["keys"], CX["win"], CX["cnt"], CX["due"], CX["flag"], CX["dec"]
CK, CN = r"$\checkmark$", r"$\times$"
cell(K, 74, CK, OK, True, 7); cell(T, 74, "$s=4$"); cell(C, 74, "$4\\rightarrow5$", bold=True)
cell(D, 74, "$r{=}1$: no", MUTED, fs=5.2); cell(F, 74, "$1\\rightarrow0$"); cell(X, 74, "hit", "white", True)
cell(K, 57, CN + CN, NO, True, 7); cell(T, 57, "$s'=6$"); cell(C, 57, "$6>\\min(5,4)$ " + CK, OK, True, 5.4)
cell(X, 57, "take", "white", True)
cell(K, 40, CN, NO, True, 7); cell(T, 40, "$s'=1$"); cell(C, 40, "$1>\\min(4,4)$ " + CN, NO, True, 5.4)
cell(X, 40, "skip", "white", True)
cell(T, 23, "$s=2$"); cell(C, 23, "$4\\geq L$ " + CK, OK, True, 5.4); cell(D, 23, "$2\\geq g$ " + CK, OK, True, 5.4)
cell(F, 23, "$0\\rightarrow1$"); cell(X, 23, "report", "white", True, 5.4)

# resubmission (pass 2 writes the bucket) and the digest
arrow([(X + 12.5, 57), (234, 57), (234, 109), (36, 109), (36, 61), (34, 61)], color=RES, ls=(0, (3, 1.5)))
ax.text(132, 107.8, "resubmit: pass 2 writes $(f_3,1,19,0)$", ha="center", va="top", color=RES, fontsize=5.6)
arrow([(X + 12.5, 23), (240, 23), (240, 125.2), (190, 125.2)], color=REP, ls=(0, (3, 1.5)))
ax.text(237.2, 40, "digest", rotation=90, ha="center", va="center", color=REP, fontsize=5.2)
step(K, 97.5, 1); step(C, 97.5, 2); step(70, 109, 3); step(D, 97.5, 4)
fig.savefig(sys.argv[1] if len(sys.argv) > 1 else "fig5.pdf")
