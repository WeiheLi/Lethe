"""Fig. 4 of the paper: the workflow of Vigil-T on Tofino 1 (hw/tofino/vigil_t.p4, 11 of 12 ingress stages at
4,096 buckets a row). Top: the ingress tables, in stage order, the registers they access, the dormancy test, and
the reports the controller receives. Bottom: the switch pipeline and the resubmission.

usage: python3 fig_tofino.py OUT.pdf
"""
import sys

import matplotlib
matplotlib.use("pdf")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle, Polygon

plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Arial", "Liberation Sans", "DejaVu Sans"],
                     "font.size": 6.0, "pdf.fonttype": 42, "mathtext.fontset": "dejavusans"})
W, H = 243.0, 124.0
M = 1.4  # blank border, so the frames are not cut at the canvas edge
fig = plt.figure(figsize=((W + 2 * M) / 72, (H + 2 * M) / 72))
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(-M, W + M); ax.set_ylim(-M, H + M); ax.axis("off")
INK = "#1a1a1a"
PEACH, CORAL = "#fbe5d5", "#e8762c"
GREYP, YELLOWP = "#ececec", "#fbf1c0"
REG_ID, REG_TAU, REG_P, REG_R = "#f6b93b", "#f3a5ae", "#b9dff2", "#d9d9d9"
GREENP, GREENE, STAGE, TRAP = "#e2edf7", "#9dc3e6", "#3f8fd2", "#fbd9bd"
PORTG, PORTP, ORANGE, BLUEA, RED, DARK = "#dddddd", "#f9e1d6", "#d35f2a", "#4a8fd0", "#c0392b", "#5a5a5a"


def box(x, y, w, h, fc, ec="none", lw=0.7, r=2.5, ls="-", z=2):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=%g" % r, fc=fc, ec=ec, lw=lw, ls=ls, zorder=z))


def arrow(x0, y0, x1, y1, color=INK, lw=0.7, ls="-", z=6, ms=5.5):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=ms, lw=lw, color=color, ls=ls,
                                 zorder=z, shrinkA=0, shrinkB=0))


def fat(x0, y, x1, color):
    """a short thick arrow, as at the ports"""
    ax.add_patch(FancyArrowPatch((x0, y), (x1, y), arrowstyle="simple,head_width=4.5,head_length=3.5,tail_width=2.2",
                                 mutation_scale=1, fc=color, ec="none", zorder=4))


# ---------------- Apply Tables ----------------
box(2, 66, 86, 56, PEACH, r=5, z=0)
ax.text(45, 117, "Apply Tables", ha="center", va="center", weight="bold", fontsize=6.6)
tables = [("\u2460", "key_cmp"), ("\u2461", "tau_update"), ("\u2462", "silence_halve"), ("\u2463", "cnt_test"),
          ("\u2464", "t_ovd, t_due"), ("\u2465", "flag, resubmit")]
TY = {}
for i, (n, t) in enumerate(tables):
    y = 109.5 - i * 7.6
    ax.text(9, y, n, ha="center", va="center", fontsize=6.6, family="DejaVu Sans")
    box(15, y - 3.0, 68, 6.0, CORAL, r=1.0, z=3)
    ax.text(49, y - 0.1, t, ha="center", va="center", color="white", weight="bold", style="italic", fontsize=5.6, zorder=4)
    TY[i] = y

# ---------------- Registers (rows of the first two tables' arrows) ----------------
RX, RW_ = 92, 84
box(RX, 94.5, RW_, 29, GREYP, r=5, z=0)
ax.text(RX + RW_ - 4.5, 108.5, "Registers", rotation=270, ha="center", va="center", weight="bold", fontsize=5.6)
cols = [("$id$", REG_ID, 12), ("$\\tau$", REG_TAU, 8), ("$\\widehat{P}$", REG_P, 8), ("$r$", REG_R, 8)]
x = RX + 6
for lab, col, w in cols:
    for k in range(4):
        ax.add_patch(Rectangle((x, 97 + k * 4.6), w, 4.6, fc=col, ec=INK, lw=0.6, zorder=3))
    ax.text(x + w / 2, 118.6, lab, ha="center", va="center", weight="bold", fontsize=6.4)
    x += w + 1.2
REND = x - 1.2
ax.add_patch(Rectangle((REND + 4, 99.5), 12, 12, fc="none", ec=INK, lw=0.6, ls=(0, (2, 1.5)), zorder=2))
ax.add_patch(Rectangle((REND + 6.5, 102), 7, 7, fc=REG_R, ec=INK, lw=0.6, zorder=3))
ax.text(REND + 10, 118.6, "$c$", ha="center", va="center", weight="bold", style="italic", fontsize=6.4)
for i in (0, 1):
    arrow(83, TY[i], RX + 6, TY[i])

# ---------------- the dormancy test (the count table's arrow) ----------------
box(RX, 80, RW_, 13, YELLOWP, r=4, z=0)
ax.text(RX + 5, TY[3], "$s'=\\lfloor (s{+}1)/2\\rfloor\\,>$", ha="left", va="center", fontsize=5.9)
ax.add_patch(Rectangle((RX + 52, TY[3] - 4.2), 29, 8.4, fc="none", ec=INK, lw=0.6, ls=(0, (2, 1.5)), zorder=3))
ax.text(RX + 66.5, TY[3], "$\\min(\\widehat{P},L)$", ha="center", va="center", fontsize=6.2, weight="bold")
arrow(83, TY[3], RX - 0.4, TY[3])

# ---------------- reports at the controller: the flag table's arrow enters the newest row ----------------
TX, TW = 182, 59
rows = [("$f_7$", "389", "81"), ("\u2026", "\u2026", "\u2026"), ("$f_1$", "10", "5"), ("$f_1$", "6", "4")]
RH = 9.0
TOP = TY[5] + RH / 2 + 3 * RH + 10
ax.text(TX + TW / 2, TOP + 4.2, "controller: digests", ha="center", va="center", fontsize=5.4, style="italic")
ax.add_patch(Rectangle((TX, TOP - 10), TW, 10, fc=DARK, ec=DARK, lw=0.6, zorder=2))
cx = (TX + 9.5, TX + 29.5, TX + 49.5)
for xx, t in zip(cx, ("Key", "$\\tau{+}g$", "$\\widehat{P}$")):
    ax.text(xx, TOP - 5, t, ha="center", va="center", color="white", weight="bold", fontsize=6.2, zorder=3)
for i, r in enumerate(rows):
    y = TOP - 10 - RH / 2 - i * RH
    ax.add_patch(Rectangle((TX, y - RH / 2), TW, RH, fc="white", ec=INK, lw=0.5, zorder=2))
    for xx, t in zip(cx, r):
        ax.text(xx, y, t, ha="center", va="center", weight="bold", fontsize=6.0, zorder=3)
for xx in (TX + 19.5, TX + 39.5):
    ax.plot([xx, xx], [TOP - 10 - 4 * RH, TOP], color=INK, lw=0.5, zorder=3)
ax.add_patch(Rectangle((TX + 0.5, TY[5] - RH / 2 + 0.5), TW - 1.0, RH - 1.0, fc="none", ec=RED, lw=0.9, zorder=4))
arrow(83, TY[5], TX - 0.3, TY[5])

# ---------------- the pipeline ----------------
def pipe(x0, title):
    box(x0, 11, 76, 43, GREENP, r=4, z=0)
    for xx, lab in ((x0 + 4, "Parser"), (x0 + 55, "Deparser")):
        box(xx, 20.5, 12, 30, "white", INK, lw=0.7, r=1.8, z=2)
        ax.text(xx + 6, 35.5, lab, rotation=270, ha="center", va="center", weight="bold", fontsize=5.6, zorder=3)
    box(x0 + 22, 20.5, 27, 30, "white", INK, lw=0.7, r=1.0, z=2)
    for k in range(4):
        y = 22.8 + k * 6.7
        ax.add_patch(Rectangle((x0 + 24.5, y), 14, 4.8, fc=STAGE, ec=INK, lw=0.5, zorder=3))
        ax.add_patch(Polygon([(x0 + 40, y), (x0 + 46, y + 0.9), (x0 + 46, y + 3.9), (x0 + 40, y + 4.8)], closed=True,
                             fc=TRAP, ec=INK, lw=0.4, zorder=3))
    arrow(x0 + 16, 35.5, x0 + 22, 35.5, lw=0.6); arrow(x0 + 49, 35.5, x0 + 55, 35.5, lw=0.6)
    ax.text(x0 + 38, 15.7, title, ha="center", va="center", weight="bold", fontsize=6.0)


box(2, 38, 32, 12, PORTG, r=2.5); ax.text(18, 44, "In Port", ha="center", va="center", weight="bold", fontsize=6.0)
box(2, 19, 32, 14, PORTP, r=2.5); ax.text(18, 26, "Pkt. gen.\nport", ha="center", va="center", weight="bold", fontsize=5.6, linespacing=0.95)
fat(35, 44, 45, BLUEA); fat(35, 26, 45, ORANGE)
pipe(46, "Ingress Pipeline")
arrow(122, 35.5, 129, 35.5)
pipe(129, "Egress Pipeline")
box(216, 29.5, 25, 12, PORTG, r=2.5); ax.text(228.5, 35.5, "Out Port", ha="center", va="center", weight="bold", fontsize=5.6)
fat(206, 35.5, 215, ORANGE)
# the ingress, zoomed: a frame around the tables and registers, and a funnel to the ingress pipeline
box(0.6, 63.5, 177.6, 60, "none", "#8c8c8c", lw=0.6, r=6, ls=(0, (2.5, 1.5)), z=0)
ax.plot([6, 50], [63.5, 54], color="#8c8c8c", lw=0.6, ls=(0, (2.5, 1.5)), zorder=0)
ax.plot([172.8, 118], [63.5, 54], color="#8c8c8c", lw=0.6, ls=(0, (2.5, 1.5)), zorder=0)
# resubmission: from the ingress deparser, under the pipeline, back into its parser
ax.plot([111, 111, 56, 56], [20.5, 6, 6, 12], color=ORANGE, lw=0.8, ls=(0, (3, 1.6)), zorder=5)
arrow(56, 12, 56, 20.3, color=ORANGE, lw=0.8)
ax.text(84, 4.6, "Resubmission", ha="center", va="top", color=ORANGE, weight="bold", fontsize=5.8, zorder=6)
fig.savefig(sys.argv[1] if len(sys.argv) > 1 else "fig5.pdf")
