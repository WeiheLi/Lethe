"""Fig. 4 of the paper: the workflow of Vigil-T on Tofino 1 as placed by bf-p4c
(hw/tofino/vigil_t.p4 at 4,096 buckets a row: 11 of 12 ingress stages).

usage: python3 fig_tofino.py OUT.pdf
"""
import sys

import matplotlib
matplotlib.use("pdf")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Arial", "Liberation Sans", "DejaVu Sans"],
                     "font.size": 6.5, "pdf.fonttype": 42, "mathtext.fontset": "dejavusans"})
W, H = 243.0, 98.0
fig = plt.figure(figsize=(W / 72, H / 72))
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(0, H); ax.axis("off")
INK, MUTED, PANEL = "#26323f", "#5b6672", "#f1f4f8"
BLUE, LBLUE, ORANGE, GREEN, LGREEN = "#4a7fb8", "#c9dbef", "#f0a35e", "#4f9a5f", "#cfe8d3"


def box(x, y, w, h, fc, ec=INK, lw=0.6, r=1.6, ls="-", z=2):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=%g" % r, fc=fc, ec=ec, lw=lw,
                                ls=ls, zorder=z))


def arrow(x0, y0, x1, y1, ls="-", rad=0.0, lw=0.7, color=INK):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=5.5, lw=lw, color=color,
                                 ls=ls, connectionstyle="arc3,rad=%g" % rad, zorder=4, shrinkA=0, shrinkB=0))


# sources
box(2, 64, 40, 15, "white"); ax.text(22, 71.5, "Packet\ngenerator", ha="center", va="center", color=INK, linespacing=1.0)
ax.text(22, 60.5, "scan packets", ha="center", va="center", color=MUTED, fontsize=5.8)
box(2, 36, 40, 13, "white"); ax.text(22, 42.5, "In port", ha="center", va="center", color=INK)
ax.text(22, 32.5, "data packets", ha="center", va="center", color=MUTED, fontsize=5.8)

# ingress pipeline
X0, X1, Y0, Y1 = 50, 206, 17, 84
box(X0, Y0, X1 - X0, Y1 - Y0, PANEL, ec="#c3ccd6", lw=0.6, r=3, z=1)
ax.text((X0 + X1) / 2 - 8, Y1 - 6.5, "Ingress pipeline: 11 of 12 stages", ha="center", va="center", color=INK, weight="bold")
PY0, PY1 = 38, 70
box(X0 + 3, PY0, 8, PY1 - PY0, "white"); ax.text(X0 + 7, (PY0 + PY1) / 2, "Parser", rotation=90, ha="center", va="center", fontsize=6)
box(X1 - 11, PY0, 8, PY1 - PY0, "white"); ax.text(X1 - 7, (PY0 + PY1) / 2, "Deparser", rotation=90, ha="center", va="center", fontsize=6)
SX, SW, GAP = X0 + 14, 10.0, 1.0
groups = [((0,), "#dfe4ea", "hash"), ((1, 2), BLUE, "keys"), ((3,), LBLUE, "$\\tau$"), ((4, 5), LBLUE, "$s,\\,s'$"),
          ((6,), ORANGE, "$\\widehat{P}$"), ((7, 8), LGREEN, "$s>g$"), ((9,), LGREEN, "$r$"), ((10,), GREEN, "decide")]
dark = {BLUE, GREEN}
def sx(i):
    return SX + i * (SW + GAP)
for st, fc, lab in groups:
    for i in st:
        box(sx(i), PY0, SW, PY1 - PY0, fc, ec=INK, lw=0.5, r=1.2)
        ax.text(sx(i) + SW / 2, (PY0 + PY1) / 2, str(i), ha="center", va="center", color="white" if fc in dark else INK,
                weight="bold")
    a, b = sx(st[0]), sx(st[-1]) + SW
    ax.plot([a + 0.5, a + 0.5, b - 0.5, b - 0.5], [PY0 - 1.5, PY0 - 3, PY0 - 3, PY0 - 1.5], color=MUTED, lw=0.5)
    ax.text((a + b) / 2 + (4 if lab == "decide" else 0), PY0 - 9, lab, ha="center", va="center", color=INK, fontsize=6.3)
box(sx(11), PY0, SW, PY1 - PY0, "white", ec="#9aa3ad", lw=0.5, r=1.2, ls=(0, (2, 1.2)))
ax.text(sx(11) + SW / 2, (PY0 + PY1) / 2, "11", ha="center", va="center", color="#9aa3ad")

# flows
arrow(42, 71.5, X0 + 3, 60); arrow(42, 42.5, X0 + 3, 48)
for i in range(-1, 11):
    xa = (X0 + 11) if i < 0 else sx(i) + SW
    xb = sx(i + 1) if i < 11 else X1 - 11
# egress and out
box(213, 45, 28, 18, "white"); ax.text(227, 54, "Egress\n$\\to$ out", ha="center", va="center", color=INK, linespacing=1.0)
arrow(X1 - 3, 54, 213, 54)
# control plane
box(176, 87, 65, 10, "white", ec=GREEN, lw=0.8); ax.text(208.5, 92, "Control plane: reports", ha="center", va="center", color=INK)
arrow(sx(10) + SW / 2, PY1, 186, 87, ls=(0, (2, 1.4)), rad=-0.3, color=GREEN)
# resubmission: from the deparser down, back under the stages, up into the parser
RY = 23
ax.plot([X1 - 7, X1 - 7, X0 + 7], [PY0, RY, RY], color=ORANGE, lw=0.8, ls=(0, (3, 1.5)), zorder=5)
arrow(X0 + 7, RY, X0 + 7, PY0, ls=(0, (3, 1.5)), color=ORANGE, lw=0.8)
ax.text((X0 + X1) / 2, 9, "resubmit: a packet that takes a bucket writes it in pass 2",
        ha="center", va="center", color=MUTED, fontsize=6)
fig.savefig(sys.argv[1] if len(sys.argv) > 1 else "fig5.pdf")
