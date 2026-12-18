"""Fig. 6 of the paper: the workflow of Vigil-T on Tofino 1 as placed by bf-p4c
(hw/tofino/vigil_t.p4 at 4,096 buckets a row: 11 of 12 ingress stages).

usage: python3 fig_tofino.py OUT.pdf
"""
import sys

import matplotlib
matplotlib.use("pdf")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle, FancyArrowPatch

plt.rcParams.update({"font.family": "Liberation Sans", "font.size": 5.6, "pdf.fonttype": 42})
W, H = 243.4, 160.0
fig = plt.figure(figsize=(W / 72, H / 72))
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(0, H); ax.axis("off")

# colors by group of tables
C = {"hash": "#d9dde3", "key": "#6fa8dc", "keyl": "#c9dcf0", "tau": "#d6e6f5", "silence": "#e8eaee",
     "count": "#f6b26b", "countl": "#fde3c4", "gap": "#d6ecd9", "flag": "#93c9a0", "out": "#5aa86d", "free": "#ffffff"}
EDGE = "#3d4a5c"


def box(x, y, w, h, fc, ec=EDGE, lw=0.5, r=1.2, ls="-", z=2):
    p = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=%g" % r, fc=fc, ec=ec, lw=lw, ls=ls, zorder=z)
    ax.add_patch(p)
    return p


def arrow(x0, y0, x1, y1, ls="-", rad=0.0, lw=0.6):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=5, lw=lw, color="#222222",
                                 ls=ls, connectionstyle="arc3,rad=%g" % rad, zorder=3))


# ---- pipeline
box(46, 104, 128, 40, "#e4ebf5", ec="none", r=2, z=1)            # ingress
box(181, 104, 40, 40, "#e4ebf5", ec="none", r=2, z=1)            # egress
box(4, 115, 30, 12, "white"); ax.text(19, 121, "In Port", ha="center", va="center", fontsize=6)
box(4, 140, 32, 15, "white"); ax.text(20, 147.5, "Packet\ngenerator", ha="center", va="center", fontsize=5.3, linespacing=1.1)
ax.text(60, 151, "scan packets", ha="left", va="center", fontsize=5.4)
box(49, 110, 6, 28, "white"); ax.text(52, 124, "Parser", rotation=90, ha="center", va="center", fontsize=5)
stage_color = ["hash", "key", "keyl", "tau", "silence", "silence", "count", "gap", "gap", "flag", "out", "free"]
for i in range(12):
    x = 57.5 + i * 8.6
    box(x, 113, 7.2, 22, C[stage_color[i]], r=0.6, lw=0.45)
    if i < 11:
        ax.text(x + 3.6, 124, str(i), ha="center", va="center", fontsize=5.4)
box(161, 110, 6, 28, "white"); ax.text(164, 124, "Deparser", rotation=90, ha="center", va="center", fontsize=5)
ax.text(110, 107.5, "Ingress: 11 of 12 stages", ha="center", va="center", fontsize=6)
box(184, 110, 6, 28, "white"); ax.text(187, 124, "Parser", rotation=90, ha="center", va="center", fontsize=5)
ax.text(201, 124, "no\ntables", ha="center", va="center", fontsize=5.2)
box(212, 110, 6, 28, "white"); ax.text(215, 124, "Deparser", rotation=90, ha="center", va="center", fontsize=5)
ax.text(201, 107, "Egress", ha="center", va="center", fontsize=6)
box(226, 115, 15, 12, "white"); ax.text(233.5, 121, "Out", ha="center", va="center", fontsize=6)
arrow(34, 121, 49, 121); arrow(167, 121, 184, 121); arrow(218, 121, 226, 121)
arrow(36, 147.5, 51, 138.5, rad=-0.3)
box(170, 143, 66, 15, "white", ls=(0, (2, 1)))
ax.text(203, 150.5, "Control plane:\nreceives the reports", ha="center", va="center", fontsize=5.3, linespacing=1.1)
arrow(150.5, 135, 170, 149, ls=(0, (2, 1)), rad=-0.35)
ax.annotate("", xy=(52, 110), xytext=(164, 110), arrowprops=dict(arrowstyle="-|>", lw=0.5, ls=(0, (2, 1)),
            color="#555555", connectionstyle="bar,fraction=-0.06", mutation_scale=5))
ax.text(110, 98.5, "resubmission: install a taken bucket (pass 2)", ha="center", va="center", fontsize=5.4)

# ---- tables
box(3, 2, 237, 92, "#eef1f5", ec="none", r=2, z=1)
ax.text(8, 88, "Ingress tables", fontsize=6.4, weight="bold", va="center")
ax.text(92, 88, "stage", ha="center", va="center", fontsize=5.6)
rows = [("hash key, pick both buckets", "hash", "0"), ("keys: compare, write, or read", "key", "1–2"),
        ("last seen: read the window $\\tau$", "tau", "3"), ("silence $s$, half $h=\\lfloor (s+1)/2\\rfloor$", "silence", "4–5"),
        ("counts: add, test take, or read", "count", "6"), ("$s>g$: range match (TCAM)", "gap", "7–8"),
        ("flags: clear, or mark on report", "flag", "9"), ("forward, resubmit, or report", "out", "10")]
for k, (t, c, st) in enumerate(rows):
    y = 79 - k * 9.6
    box(5, y - 3.3, 6.6, 6.6, "white", lw=0.5, r=0.8); ax.text(8.3, y, str(k + 1), ha="center", va="center", fontsize=5.4)
    box(14, y - 3.6, 70, 7.2, C[c], r=1.0, lw=0.45)
    ax.text(49, y, t, ha="center", va="center", fontsize=4.8)
    ax.text(92, y, st, ha="center", va="center", fontsize=5.4)

# ---- registers and rules
ax.text(106, 88, "Registers (SRAM)", fontsize=6.4, weight="bold", va="center")
for r0, x0 in (("row 1", 108), ("row 2", 172)):
    ax.text(x0 + 6, 70, r0, ha="center", va="center", fontsize=5.6)
    xs = x0 + 14
    for j, (lab, w, num) in enumerate((("key", 14, "2"), ("$\\tau$", 7, "3"), ("$\\widehat{P}$", 7, "5"), ("$r$", 7, "7"))):
        rect = Rectangle((xs, 66), w, 8, fc="#cfe0f3" if j != 1 else "white", ec=EDGE, lw=0.45,
                         hatch="/////" if j == 1 else None, zorder=2)
        ax.add_patch(rect)
        ax.text(xs + w / 2, 70, lab, ha="center", va="center", fontsize=5.4, zorder=3,
                bbox=dict(fc="white", ec="none", pad=0.2) if j == 1 else None)
        box(xs + w / 2 - 3, 77, 6, 6, "white", lw=0.45, r=0.6); ax.text(xs + w / 2, 80, num, ha="center", va="center", fontsize=5)
        xs += w
rules = [("3 4", "silence $s=c-\\tau$; $h>\\widehat{P}$ iff $s>2\\widehat{P}$"),
         ("5", "miss: take iff $\\widehat{P}=0$ or $h>\\widehat{P}$ (in the register)"),
         ("6 7", "report iff $\\widehat{P}\\geq L$, $r=0$, $s>g$ (hit; scan a window late)"),
         ("8", "taken: resubmit, write key, $\\tau$, $\\widehat{P}$, $r$")]
for k, (n, t) in enumerate(rules):
    y = 55 - k * 9.6
    ax.text(110, y, n, ha="center", va="center", fontsize=5.2,
            bbox=dict(boxstyle="round,pad=0.25,rounding_size=0.3", fc="white", ec=EDGE, lw=0.45))
    box(118, y - 3.6, 119, 7.2, "#dff0e2", ec="#5aa86d", r=1.0, lw=0.45)
    ax.text(177.5, y, t, ha="center", va="center", fontsize=4.8)
ax.add_patch(Rectangle((108, 10.5), 5, 4, fc="white", ec=EDGE, lw=0.45, hatch="/////"))
ax.text(115, 12.5, "$\\tau$: window last seen", va="center", fontsize=5.2)
ax.add_patch(Rectangle((168, 10.5), 5, 4, fc="#cfe0f3", ec=EDGE, lw=0.45))
ax.text(175, 12.5, "$\\widehat{P}$: count (0: empty)", va="center", fontsize=5.2)
ax.text(175, 6.5, "$r$: reported; $c$: window", va="center", fontsize=5.2)
fig.savefig(sys.argv[1] if len(sys.argv) > 1 else "fig5.pdf")
