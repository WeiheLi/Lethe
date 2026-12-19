"""Fig. 4 of the paper: the workflow of Vigil-T on Tofino 1 (hw/tofino/vigil_t.p4, 11 of 12 ingress stages at
4,096 buckets a row): the ingress steps and the register arrays they access (top), and the switch pipeline with
the resubmission and the report digest (bottom). Colors are those of the paper's plots.

usage: python3 fig_tofino.py OUT.pdf
"""
import sys

import matplotlib
matplotlib.use("pdf")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Circle, Rectangle

plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Arial", "Liberation Sans", "DejaVu Sans"],
                     "font.size": 6.0, "pdf.fonttype": 42, "mathtext.fontset": "dejavusans"})
W, H = 243.0, 126.0
fig = plt.figure(figsize=(W / 72, H / 72))
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(0, H); ax.axis("off")
# the paper's plot colors: Vigil, Vigil-B, Pandora+scan, the light blue of Vigil with one row, grey, slate
VIG, VIGB, BLU, BLUL, GRY, SLATE = "#e8762c", "#b5520c", "#1f6fb4", "#9dc3e6", "#9aa3ad", "#3d4a5c"
INK, MUTED, FRAME, PANEL = "#26323f", "#5f6b77", "#cfd6de", "#f7f8fa"
TINT = {VIG: "#fde7d6", VIGB: "#f6dccb", BLU: "#dce9f6", GRY: "#eceef1"}


def box(x, y, w, h, fc, ec, lw=0.7, r=2.0, ls="-", z=2):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=%g" % r, fc=fc, ec=ec, lw=lw, ls=ls, zorder=z))


def path(pts, color, ls="-", lw=0.7, z=5, head=True):
    for (x0, y0), (x1, y1) in zip(pts[:-2] if head else pts[:-1], pts[1:-1] if head else pts[1:]):
        ax.plot([x0, x1], [y0, y1], color=color, lw=lw, ls=ls, zorder=z, solid_capstyle="butt", dash_capstyle="butt")
    if head:
        (x0, y0), (x1, y1) = pts[-2], pts[-1]
        ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=5, lw=lw, color=color, ls=ls,
                                     zorder=z, shrinkA=0, shrinkB=0))


# ---------------- top: ingress steps and registers ----------------
box(2, 64, 239, 60, PANEL, FRAME, lw=0.6, r=3, z=0)
ax.text(7, 118.5, "Ingress steps", ha="left", va="center", weight="bold", fontsize=6.2, color=INK)
steps = ["hash the key to both buckets", "keys: compare, write", "window $\\tau$; silence $s$, $s'$",
         "count $\\widehat{P}$: $+1$, or $s'>\\min(\\widehat{P},L)$", "$s\\geq g$ (TCAM): overdue, due",
         "flag $r$; hit, take, or report"]
for i, t in enumerate(steps):
    y = 111 - i * 8.0
    ax.add_patch(Circle((8.5, y), 3.1, fc=VIG, ec=VIG, lw=0.5, zorder=6))
    ax.text(8.5, y - 0.15, str(i + 1), ha="center", va="center", fontsize=5.0, weight="bold", color="white", zorder=7)
    box(14, y - 3.1, 88, 6.2, "white", VIG, lw=0.6, r=3.1, z=3)
    ax.text(18, y - 0.1, t, ha="left", va="center", color=INK, fontsize=5.3, zorder=4)

RX0 = 128
ax.text(RX0 - 14, 118.5, "Registers", ha="left", va="center", weight="bold", fontsize=6.2, color=INK)
regs = [("$id$", BLU, 2), ("$\\tau$", GRY, 1), ("$\\widehat{P}$", VIG, 1), ("$r$", VIGB, 1)]
for row, y0 in ((0, 93), (1, 75)):
    ax.text(RX0 - 3, y0 + 7, "row %d" % row, ha="right", va="center", fontsize=5.4, color=MUTED)
    x = RX0
    for lab, col, w in regs:
        for k in range(3):
            ax.add_patch(Rectangle((x, y0 + k * 4.8), 7 * w, 4.4, fc=TINT[col], ec=col, lw=0.5, zorder=3))
        if row == 0:
            ax.text(x + 3.5 * w, y0 + 17.5, lab, ha="center", va="center", fontsize=5.8, color=INK)
        x += 7 * w + 2.5
    ax.text(x + 1, y0 + 7, "$\\cdots$", ha="left", va="center", fontsize=6, color=MUTED)
ax.add_patch(Rectangle((RX0 - 14, 67.5), 7, 4.4, fc=TINT[GRY], ec=GRY, lw=0.5, zorder=3))
ax.text(RX0 - 4, 69.7, "$c$: current window", ha="left", va="center", fontsize=5.0, color=MUTED)

box(200, 84, 39, 24, "white", SLATE, lw=0.7, r=2.5, z=3)
ax.text(219.5, 101, "Controller", ha="center", va="center", weight="bold", fontsize=6.0, color=INK)
ax.text(219.5, 91.5, "reports\n$(f,\\tau{+}g,\\widehat{P})$", ha="center", va="center", fontsize=5.0, color=MUTED, linespacing=1.0)

# ---------------- bottom: the switch pipeline ----------------
PY0, PY1 = 14, 50
def pipe(x0, w, title, stages, used):
    box(x0, PY0, w, PY1 - PY0, PANEL, FRAME, lw=0.6, r=3, z=1)
    for xx, lab in ((x0 + 2.5, "Parser"), (x0 + w - 9.5, "Deparser")):
        box(xx, PY0 + 3, 7, PY1 - PY0 - 6, "white", SLATE, lw=0.6, r=1.5, z=2)
        ax.text(xx + 3.5, (PY0 + PY1) / 2, lab, rotation=90, ha="center", va="center", fontsize=5.2, zorder=3)
    sx = x0 + 12; sw = (w - 24 - (stages - 1) * 1.4) / stages
    for k in range(stages):
        on = k < used
        ax.add_patch(Rectangle((sx + k * (sw + 1.4), PY0 + 7), sw, PY1 - PY0 - 14, fc=TINT[BLU] if on else "white",
                               ec=BLU if on else GRY, lw=0.5, ls="-" if on else (0, (1.5, 1)), zorder=2))
    ax.text(x0 + w / 2, PY1 + 3.8, title, ha="center", va="center", fontsize=5.6, color=INK, weight="bold")

box(2, 34, 30, 14, "white", SLATE, lw=0.6, r=2); ax.text(17, 41, "Packet\ngenerator", ha="center", va="center", fontsize=5.4, linespacing=0.95)
box(2, 17, 30, 12, "white", SLATE, lw=0.6, r=2); ax.text(17, 23, "In port", ha="center", va="center", fontsize=5.4)
pipe(38, 124, "Ingress: 11 of 12 stages", 12, 11)
pipe(168, 40, "Egress", 3, 0)
box(213, 26, 28, 12, "white", SLATE, lw=0.6, r=2); ax.text(227, 32, "Out port", ha="center", va="center", fontsize=5.4)
path([(32, 41), (40.5, 36)], INK); path([(32, 23), (40.5, 28)], INK)
path([(162, 32), (168, 32)], INK); path([(208, 32), (213, 32)], INK)
# zoom lines from the ingress to the top panel
ax.plot([38, 2], [PY1 + 7, 64], color=GRY, lw=0.5, ls=(0, (2, 1.5)), zorder=0)
ax.plot([162, 241], [PY1 + 7, 64], color=GRY, lw=0.5, ls=(0, (2, 1.5)), zorder=0)
# resubmission: down from the deparser, back under the stages, up into the parser
dx, px = 162 - 6, 38 + 6
path([(dx, PY0 + 3), (dx, 7), (px, 7), (px, PY0 + 3)], VIGB, lw=0.7)
ax.text((dx + px) / 2, 4.2, "resubmit: pass 2 writes the bucket", ha="center", va="center", fontsize=5.2, color=VIGB)
# digest to the controller
path([(dx, PY1 - 3), (dx, 59), (219.5, 59), (219.5, 84)], SLATE, ls=(0, (2.5, 1.5)), lw=0.7)
ax.text(222, 71, "digest", ha="left", va="center", fontsize=5.2, color=SLATE)
fig.savefig(sys.argv[1] if len(sys.argv) > 1 else "fig5.pdf")
