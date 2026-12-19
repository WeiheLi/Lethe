"""Fig. 4 of the paper: the workflow of Vigil-T on Tofino 1 (hw/tofino/vigil_t.p4, 11 of 12 ingress stages at
4,096 buckets a row): the ingress steps and the register arrays they access (top), and the switch pipeline with
the resubmission and the report digest (bottom).

usage: python3 fig_tofino.py OUT.pdf
"""
import sys

import matplotlib
matplotlib.use("pdf")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Circle, Rectangle

plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Arial", "Liberation Sans", "DejaVu Sans"],
                     "font.size": 6.0, "pdf.fonttype": 42, "mathtext.fontset": "dejavusans"})
W, H = 243.0, 128.0
fig = plt.figure(figsize=(W / 72, H / 72))
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(0, H); ax.axis("off")
INK, MUTED = "#26323f", "#5f6b77"
# the paper's palette: Vigil orange and dark orange, the baselines' blues, slate, grey
VIG, VIGD, VIGL, VIGBG = "#e8762c", "#b5520c", "#f4b183", "#fdf0e2"
BLU, BLUL, BLUBG = "#1f6fb4", "#9dc3e6", "#eaf2fa"
SLATE, GREYC = "#3d4a5c", "#9aa3ad"
TEAL, TEAL_BG = VIG, VIGBG
BLUE, GREY, ORANGE, PURPLE = BLU, BLUL, VIG, GREYC
PIPE_BG, PIPE_E = BLUBG, BLUL
RED = SLATE


def box(x, y, w, h, fc, ec, lw=0.7, r=2.0, ls="-", z=2):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=%g" % r, fc=fc, ec=ec, lw=lw, ls=ls, zorder=z))


def arrow(x0, y0, x1, y1, color=INK, ls="-", lw=0.7, rad=0.0, z=5, ms=5.5):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=ms, lw=lw, color=color, ls=ls,
                                 connectionstyle="arc3,rad=%g" % rad, zorder=z, shrinkA=0, shrinkB=0))


def num(x, y, n):
    ax.add_patch(Circle((x, y), 3.4, fc=VIG, ec=VIG, lw=0.6, zorder=6))
    ax.text(x, y - 0.15, str(n), ha="center", va="center", fontsize=5.2, weight="bold", color="white", zorder=7)


# ---------------- top: the ingress steps and the registers they access ----------------
box(2, 66, 239, 60, VIGBG, VIGL, lw=0.6, r=3, z=0)
ax.text(8, 120.5, "Ingress steps", ha="left", va="center", weight="bold", fontsize=6.2, color=INK)
steps = ["hash: both buckets", "keys: compare / write", "window $\\tau$; silence $s$, $s'$",
         "count $\\widehat{P}$: $+1$ or $s'>\\min(\\widehat{P},L)$", "$s\\geq g$ (TCAM): overdue, due", "flag $r$; hit, take (resubmit), report"]
for i, t in enumerate(steps):
    y = 113 - i * 8.0
    num(8.5, y, i + 1)
    box(14, y - 3.2, 88, 6.4, "white", VIG, lw=0.8, r=3.2, z=3)
    ax.text(58, y - 0.1, t, ha="center", va="center", color=INK, fontsize=5.3, zorder=4)

# registers: two rows of (key hi, key lo, tau, P, r), drawn as stacked cells
RX0 = 126
ax.text(RX0 - 14, 120.5, "Registers", ha="left", va="center", weight="bold", fontsize=6.2, color=INK)
regs = [("$id$", BLUE, 2), ("$\\tau$", GREY, 1), ("$\\widehat{P}$", ORANGE, 1), ("$r$", PURPLE, 1)]
for row, y0 in ((0, 94), (1, 76)):
    ax.text(RX0 - 4, y0 + 7, "row %d" % row, ha="right", va="center", fontsize=5.4, color=MUTED)
    x = RX0
    for lab, col, w in regs:
        for k in range(3):
            ax.add_patch(Rectangle((x, y0 + k * 4.8), 7 * w, 4.4, fc=col, ec="white", lw=0.5, zorder=3))
        if row == 0:
            ax.text(x + 3.5 * w, y0 + 17.5, lab, ha="center", va="center", fontsize=5.8)
        x += 7 * w + 2.5
    ax.text(x + 1, y0 + 7, "$\\cdots$", ha="left", va="center", fontsize=6, color=MUTED)
ax.add_patch(Rectangle((RX0 - 14, 69), 7, 4.4, fc=VIGL, ec="white", lw=0.5, zorder=3))
ax.text(RX0 - 4, 71.2, "$c$: current window", ha="left", va="center", fontsize=5.0, color=MUTED)
# accesses from the steps to the registers
for i, tgt in ((1, "$id$"), (2, "$\\tau$"), (3, "$\\widehat{P}$"), (5, "$r$")):
    pass


# controller: digests
box(196, 84, 43, 26, SLATE, SLATE, r=2.5, z=3)
ax.text(217.5, 102, "Controller", ha="center", va="center", weight="bold", fontsize=6.0, color="white", zorder=4)
ax.text(217.5, 92.5, "reports\n$(f,\\tau{+}g,\\widehat{P})$", ha="center", va="center", fontsize=5.0, color="#e6ebf0", linespacing=1.0, zorder=4)

# ---------------- bottom: the switch pipeline ----------------
def pipe(x0, w, title, stages):
    box(x0, 8, w, 40, PIPE_BG, PIPE_E, lw=0.7, r=3, z=1)
    box(x0 + 2.5, 12, 7, 32, "white", INK, lw=0.6, r=1.5, z=2)
    ax.text(x0 + 6, 28, "Parser", rotation=90, ha="center", va="center", fontsize=5.2, zorder=3)
    box(x0 + w - 9.5, 12, 7, 32, "white", INK, lw=0.6, r=1.5, z=2)
    ax.text(x0 + w - 6, 28, "Deparser", rotation=90, ha="center", va="center", fontsize=5.2, zorder=3)
    sx = x0 + 12; sw = (w - 24 - (stages - 1) * 1.2) / stages
    for k in range(stages):
        fc = BLU if k < 11 and stages == 12 else ("white" if stages == 12 else GREYC)
        ax.add_patch(Rectangle((sx + k * (sw + 1.2), 16), sw, 24, fc=fc, ec="white" if fc != "white" else "#9aa5b1", lw=0.5, zorder=2,
                               ls="-" if fc != "white" else (0, (1.5, 1))))
    ax.text(x0 + w / 2, 4.5, title, ha="center", va="center", fontsize=5.6, color=INK, weight="bold")
    return sx, sx + stages * (sw + 1.2)

box(2, 29, 31, 15, "white", INK, r=2); ax.text(17.5, 36.5, "Packet\ngenerator", ha="center", va="center", fontsize=5.4, linespacing=0.95)
box(2, 13, 31, 12, "white", INK, r=2); ax.text(17.5, 19, "In port", ha="center", va="center", fontsize=5.4)
ia, ib = pipe(38, 122, "Ingress: 11 of 12 stages used", 12)
ea, eb = pipe(165, 42, "Egress", 3)
box(212, 22, 29, 12, "white", INK, r=2); ax.text(226.5, 28, "Out port", ha="center", va="center", fontsize=5.4)
arrow(33, 36.5, 40.5, 32); arrow(33, 19, 40.5, 24)
arrow(160, 28, 165, 28); arrow(207, 28, 212, 28)
# zoom lines from the ingress to the top panel
ax.plot([38, 2], [48, 66], color=MUTED, lw=0.5, ls=(0, (2, 1.5)), zorder=0)
ax.plot([160, 241], [48, 66], color=MUTED, lw=0.5, ls=(0, (2, 1.5)), zorder=0)
# resubmission: deparser back to parser
ax.annotate("", xy=(44, 12), xytext=(154, 12), zorder=6,
            arrowprops=dict(arrowstyle="-|>", mutation_scale=5.5, lw=0.9, color=VIGD, ls=(0, (3, 1.5)),
                            connectionstyle="arc3,rad=0.35", shrinkA=0, shrinkB=0))
ax.text(99, 20.5, "resubmit", ha="center", va="center", color=VIGD, fontsize=5.6, weight="bold", zorder=7,
        bbox=dict(boxstyle="round,pad=0.15", fc=PIPE_BG, ec="none"))
# digest to the controller
arrow(154, 44, 200, 84, color=RED, ls=(0, (3, 1.5)), lw=0.8, rad=-0.15)
ax.text(181, 63, "digest", ha="center", va="center", color=RED, fontsize=5.6, weight="bold", rotation=0,
        bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none"))
fig.savefig(sys.argv[1] if len(sys.argv) > 1 else "fig5.pdf")
