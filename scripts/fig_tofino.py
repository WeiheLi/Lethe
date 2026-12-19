"""Fig. 4 of the paper: the workflow of Vigil-T on Tofino 1 (hw/tofino/vigil_t.p4, 11 of 12 ingress stages at
4,096 buckets a row). Top: the switch pipeline, the resubmission and the digest to the controller. Bottom: the
ingress, stage by stage: the table of each group of stages and the registers or computation it holds.

usage: python3 fig_tofino.py OUT.pdf
"""
import sys

import matplotlib
matplotlib.use("pdf")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle

plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Arial", "Liberation Sans", "DejaVu Sans"],
                     "font.size": 6.0, "pdf.fonttype": 42, "mathtext.fontset": "dejavusans"})
W, H = 243.0, 122.0
fig = plt.figure(figsize=(W / 72, H / 72))
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(0, H); ax.axis("off")
# the paper's palette
VIG, VIGB, BLU, BLUL, SLATE, GRY = "#e8762c", "#b5520c", "#1f6fb4", "#9dc3e6", "#3d4a5c", "#9aa3ad"
INK, MUTED = "#22303c", "#5f6b77"
STRIP, STRIP_E, DETAIL, DETAIL_E = "#eaf2fa", "#9dc3e6", "#f7f8fa", "#cfd6de"
C_ID, C_TAU, C_P, C_R = ("#cfe2f3", BLU), ("#e3e7ec", GRY), ("#fbdcc4", VIG), ("#f1dccc", VIGB)


def box(x, y, w, h, fc, ec="none", lw=0.7, r=2.0, ls="-", z=2):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=%g" % r, fc=fc, ec=ec, lw=lw, ls=ls, zorder=z))


def arrow(x0, y0, x1, y1, color=INK, lw=0.7, ls="-", z=6):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=5, lw=lw, color=color, ls=ls,
                                 zorder=z, shrinkA=0, shrinkB=0))


def line(xs, ys, color, ls="-", lw=0.7, z=5):
    ax.plot(xs, ys, color=color, lw=lw, ls=ls, zorder=z, solid_capstyle="butt", dash_capstyle="butt")


def stack(x, y, w, cols, label):
    fc, ec = cols
    for k in range(4):
        ax.add_patch(Rectangle((x, y + k * 3.6), w, 3.6, fc=fc, ec=ec, lw=0.5, zorder=3))
    ax.text(x + w / 2, y - 3.0, label, ha="center", va="center", fontsize=5.2, color=INK)


# ---------------- top: the switch pipeline ----------------
SY0, SY1 = 86, 104
box(2, 96, 28, 10, "white", SLATE, lw=0.6); ax.text(16, 101, "In port", ha="center", va="center", fontsize=5.6)
box(2, 83, 28, 10, "white", SLATE, lw=0.6); ax.text(16, 88, "Pkt. gen.", ha="center", va="center", fontsize=5.6)
IX0, IX1 = 38, 168
box(IX0, SY0 - 3, IX1 - IX0, SY1 - SY0 + 6, STRIP, STRIP_E, lw=0.7, r=3, z=1)
for xx, lab in ((IX0 + 3, "P"), (IX1 - 10, "D")):
    box(xx, SY0, 7, SY1 - SY0, "white", SLATE, lw=0.6, r=1.5)
    ax.text(xx + 3.5, (SY0 + SY1) / 2, {"P": "Parser", "D": "Deparser"}[lab], rotation=90, ha="center", va="center", fontsize=4.6, zorder=3)
S0, SW = IX0 + 13, 7.6
for k in range(12):
    used = k < 11
    ax.add_patch(Rectangle((S0 + k * (SW + 0.9), SY0 + 2), SW, SY1 - SY0 - 4, fc=BLUL if used else "white",
                           ec=BLU if used else GRY, lw=0.5, ls="-" if used else (0, (1.5, 1)), zorder=2))
    ax.text(S0 + k * (SW + 0.9) + SW / 2, (SY0 + SY1) / 2, str(k), ha="center", va="center", fontsize=4.8,
            color=INK if used else GRY, zorder=3)
ax.text((IX0 + IX1) / 2, SY1 + 6.5, "ingress: 11 of 12 stages", ha="center", va="center", fontsize=5.6, weight="bold")
EX0, EX1 = 175, 205
box(EX0, SY0 - 3, EX1 - EX0, SY1 - SY0 + 6, "#eef0f3", "#c3c9d0", lw=0.7, r=3, z=1)
ax.text((EX0 + EX1) / 2, (SY0 + SY1) / 2, "egress", ha="center", va="center", fontsize=5.6)
box(212, 90, 29, 10, "white", SLATE, lw=0.6); ax.text(226.5, 95, "Out port", ha="center", va="center", fontsize=5.6)
arrow(30, 101, IX0, 98); arrow(30, 88, IX0, 91)
arrow(IX1, 95, EX0, 95); arrow(EX1, 95, 212, 95)
# resubmission (over the strip) and digest
line([IX1 - 6.5, IX1 - 6.5, IX0 + 6.5], [SY1 + 3, 116, 116], VIGB, ls=(0, (3, 1.5)), lw=0.8)
arrow(IX0 + 6.5, 116, IX0 + 6.5, SY1 + 3.1, color=VIGB, ls=(0, (3, 1.5)), lw=0.8)
ax.text((IX0 + IX1) / 2, 118.4, "resubmit: the second pass writes the bucket", ha="center", va="center", fontsize=5.2, color=VIGB)
box(186, 109, 55, 11, SLATE, SLATE, r=2.5, z=3)
ax.text(213.5, 114.5, "controller: reports", ha="center", va="center", fontsize=5.6, color="white", weight="bold", zorder=4)
line([IX1 - 3.5, IX1 - 3.5, 180], [SY1 + 3, 112, 112], SLATE, ls=(0, (2, 1.4)), lw=0.7)
arrow(180, 112, 186, 112, color=SLATE, lw=0.7)
ax.text(175, 114.3, "digest", ha="center", va="center", fontsize=5.0, color=SLATE)

# ---------------- bottom: the ingress, stage by stage ----------------
DY0, DY1 = 3, 70
box(2, DY0, 239, DY1 - DY0, DETAIL, DETAIL_E, lw=0.6, r=4, z=0)
# zoom from the strip's used stages to the detail panel
line([S0, 2.5], [SY0 - 3, DY1], GRY, ls=(0, (2.5, 1.5)), lw=0.5, z=0)
line([S0 + 11 * (SW + 0.9) - 0.9, 240.5], [SY0 - 3, DY1], GRY, ls=(0, (2.5, 1.5)), lw=0.5, z=0)
groups = [("0", "hash", 19), ("1\u20132", "key_cmp", 31), ("3", "tau", 22), ("4\u20135", "silence", 34),
          ("6", "cnt_test", 42), ("7\u20138", "ranges", 29), ("9", "flag", 22), ("10", "decide", 24)]
GX = {}
x = 4.5
for st, name, w in groups:
    box(x, DY0 + 2, w, DY1 - DY0 - 4, "white", DETAIL_E, lw=0.5, r=2.5, z=1)
    box(x + 1.5, DY1 - 10.5, w - 3, 6.2, VIG, VIG, r=3.1, z=2)
    ax.text(x + w / 2, DY1 - 7.4, name, ha="center", va="center", color="white", weight="bold", style="italic", fontsize=5.0, zorder=3)
    ax.text(x + w / 2, DY0 + 5.5, "stage " + st if w >= 22 else st, ha="center", va="center", fontsize=4.8, color=MUTED)
    GX[name] = (x, w)
    x += w + 1.2
def gx(name):
    return GX[name][0], GX[name][1]
# hash
x0, w = gx("hash"); ax.text(x0 + w / 2, 38, "$h_1(f)$\n$h_2(f)$", ha="center", va="center", fontsize=5.6, linespacing=1.4)
# keys: id of both rows
x0, w = gx("key_cmp"); stack(x0 + 4, 28, 11, C_ID, "$id_0$"); stack(x0 + w - 15, 28, 11, C_ID, "$id_1$")
ax.text(x0 + w / 2, 50, "$= f$ ?", ha="center", va="center", fontsize=5.6)
# tau
x0, w = gx("tau"); stack(x0 + 3, 28, 7, C_TAU, "$\\tau_0$"); stack(x0 + w - 10, 28, 7, C_TAU, "$\\tau_1$")
ax.text(x0 + w / 2, 50, "read", ha="center", va="center", fontsize=5.4, color=MUTED)
# silence
x0, w = gx("silence"); ax.text(x0 + w / 2, 38, "$s=c-\\tau$\n$s'=\\lfloor(s{+}1)/2\\rfloor$", ha="center", va="center", fontsize=5.1, linespacing=1.6)
# count: the dormancy test
x0, w = gx("cnt_test"); stack(x0 + 7, 37, 7, C_P, "$\\widehat{P}_0$"); stack(x0 + w - 14, 37, 7, C_P, "$\\widehat{P}_1$")
box(x0 + 2.5, 16, w - 5, 11, "#fff4d6", VIG, lw=0.7, r=2, z=3)
ax.text(x0 + w / 2, 21.5, "$s'>\\min(\\widehat{P},L)$", ha="center", va="center", fontsize=5.4, weight="bold", zorder=4)
ax.text(x0 + w / 2, 55.5, "$+1$ on a hit", ha="center", va="center", fontsize=5.0, color=MUTED)
# overdue / due ranges
x0, w = gx("ranges"); ax.text(x0 + w / 2, 38, "TCAM\n$s\\geq g$", ha="center", va="center", fontsize=5.6, linespacing=1.4)
# flag
x0, w = gx("flag"); stack(x0 + 3, 28, 7, C_R, "$r_0$"); stack(x0 + w - 10, 28, 7, C_R, "$r_1$")
ax.text(x0 + w / 2, 50, "clear,\nmark", ha="center", va="center", fontsize=5.0, color=MUTED, linespacing=1.0)
# decide
x0, w = gx("decide"); ax.text(x0 + w / 2, 38, "hit\ntake\nreport", ha="center", va="center", fontsize=5.6, linespacing=1.4)
fig.savefig(sys.argv[1] if len(sys.argv) > 1 else "fig5.pdf")
