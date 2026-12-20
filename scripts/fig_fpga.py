"""Appendix figure: how the FPGA core (hw/fpga/vigil_core.v) is laid out. Each row is a true dual-port block
RAM; the core works in two-cycle slots (read, then decide and write back). Port A serves the arrival of the
slot, port B the window-end scan of the window that has just closed; each side has its own report port.

usage: python3 fig_fpga.py OUT.pdf
"""
import sys

import matplotlib
matplotlib.use("pdf")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle

plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Arial", "Liberation Sans", "DejaVu Sans"],
                     "font.size": 5.8, "pdf.fonttype": 42, "mathtext.fontset": "dejavusans"})
W, H = 243.0, 118.0
fig = plt.figure(figsize=(W / 72, H / 72))
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(0, H); ax.axis("off")
INK = "#1a1a1a"
PEACH, CORAL = "#fbe5d5", "#e8762c"
GREYP, YELLOWP = "#ececec", "#fbf1c0"
REG_ID, REG_TAU, REG_P, REG_R = "#f6b93b", "#f3a5ae", "#b9dff2", "#d9d9d9"
BLUEP, BLUEE, BLUE = "#e2edf7", "#9dc3e6", "#3f8fd2"
RED, DARK = "#c0392b", "#5a5a5a"
PH = r"$\widehat{P}$"


def box(x, y, w, h, fc, ec="none", lw=0.7, r=2.5, ls="-", z=2):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=%g" % r, fc=fc, ec=ec, lw=lw,
                                ls=ls, zorder=z))


def arrow(x0, y0, x1, y1, color=INK, lw=0.7, z=6, ms=5.5, style="-|>"):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle=style, mutation_scale=ms, lw=lw, color=color,
                                 zorder=z, shrinkA=0, shrinkB=0))


def pill(x, y, w, h, text, fc=CORAL, fs=5.3, weight="bold"):
    box(x, y, w, h, fc, r=1.2, z=3)
    ax.text(x + w / 2, y + h / 2 - 0.1, text, ha="center", va="center_baseline", color="white", weight=weight, fontsize=fs,
            zorder=4)


# ---------------- top: window counter and scan index ----------------
box(56, 102, 54, 14, GREYP, r=3, z=0)
ax.text(83, 112, "Window counter $c$", ha="center", va="center", weight="bold")
ax.text(83, 106, r"win_tick: $c\leftarrow c{+}1$", ha="center", va="center", fontsize=5.3)
box(156, 102, 54, 14, GREYP, r=3, z=0)
ax.text(183, 112, "Scan index $i$", ha="center", va="center", weight="bold")
ax.text(183, 106, "sweeps window $c{-}1$", ha="center", va="center", fontsize=5.3)
arrow(110, 109, 156, 109)
ax.text(133, 110.5, "$c$", ha="center", va="bottom", fontsize=5.6)
arrow(83, 102, 83, 96)
arrow(183, 102, 183, 96)

# ---------------- left: key, hashing, report port A ----------------
ax.text(24, 103, "Arrival key $f$", ha="center", va="center")
arrow(24, 99.5, 24, 95)
box(1, 74, 48, 21, GREYP, r=3, z=0)
pill(3, 86, 44, 6.4, r"fold $f_{hi}\oplus f_{lo}$", fs=5.1)
pill(3, 77.5, 44, 6.4, "hash $h_1,h_2$ (DSP)", fs=5.0)
arrow(49, 83.2, 57, 83.2)
# report port A, fed by the "overdue: report" step (pill centre y = 66)
pill(6, 61, 32, 10, "Report A", fc=DARK, fs=5.6)
ax.text(22, 54.5, r"$(f,\tau{+}g,$" + PH + r"$)$", ha="center", va="center", fontsize=5.2)
arrow(57, 66, 38, 66, lw=0.8, ms=6)

# ---------------- arrival logic (port A side) ----------------
box(54, 26, 52, 70, PEACH, r=4, z=0)
ax.text(80, 91, "Arrival (port A)", ha="center", va="center", weight="bold", fontsize=6.0)
steps_a = ["key match, 2 rows", "hit: update entry", "overdue: report", "miss: rank rows"]
for k, t in enumerate(steps_a):
    pill(57, 80 - k * 8.6, 46, 6.4, t)
box(55, 27, 50, 24, YELLOWP, ec=INK, lw=0.5, r=1.5, z=3)
ax.text(80, 46.4, r"dormant: $s>2\min($" + PH + r"$,L)$", ha="center", va="center", fontsize=4.7, zorder=4)
ax.text(80, 40.8, "empty / dormant ghost:", ha="center", va="center", fontsize=4.7, zorder=4)
ax.text(80, 35.9, "install $(f,1,c,0)$", ha="center", va="center", fontsize=4.7, zorder=4)
ax.text(80, 30.6, "dormant climber: " + PH + "$-1$", ha="center", va="center", fontsize=4.7, zorder=4)
arrow(80, 54.2, 80, 51)

# ---------------- the two BRAM rows ----------------
BX, BW = 117, 30
for j, y0 in enumerate((61, 27)):
    box(BX - 3, y0 - 2, BW + 6, 31, BLUEP, ec=BLUEE, lw=0.7, r=3, z=0)
    ax.text(BX + BW / 2, y0 + 24.5, "Row %d BRAM" % (j + 1), ha="center", va="center", weight="bold", fontsize=5.6,
            color="#1f4e79")
    x = BX
    for w, c in zip([10, 6.6, 6.6, 6.8], [REG_ID, REG_TAU, REG_P, REG_R]):
        for k in range(4):
            ax.add_patch(Rectangle((x, y0 + 1 + k * 4.6), w, 4.6, fc=c, ec=INK, lw=0.5, zorder=3))
        x += w
    yy = y0 + 10
    for xa, xb in ((106, BX - 3), (BX + BW + 3, 158)):
        xm = (xa + xb) / 2
        arrow(xm, yy, xa, yy, color=BLUE, lw=1.0, ms=5)
        arrow(xm, yy, xb, yy, color=BLUE, lw=1.0, ms=5)
    ax.text(110, yy + 2.4, "A", ha="center", va="bottom", weight="bold", fontsize=5.6, color=BLUE)
    ax.text(BX + BW + 8, yy + 2.4, "B", ha="center", va="bottom", weight="bold", fontsize=5.6, color=BLUE)
for lab, x in (("$id$", BX + 5), (r"$\tau$", BX + 13.3), (PH, BX + 19.9), ("$r$", BX + 26.6)):
    ax.text(x, 93.5, lab, ha="center", va="center", fontsize=5.8, weight="bold")

# ---------------- scan logic (port B side) ----------------
box(158, 26, 50, 70, PEACH, r=4, z=0)
ax.text(183, 91, "Scan (port B)", ha="center", va="center", weight="bold", fontsize=6.0)
steps_b = ["read bucket $i$", "established, $r{=}0$?", "silent $g$ at $c{-}1$?", "flag, report"]
for k, t in enumerate(steps_b):
    pill(160, 80 - k * 8.6, 46, 6.4, t, fs=4.9)
box(160, 29, 46, 17.5, "white", ec=RED, lw=0.6, ls=(0, (2, 1.2)), r=1.5, z=3)
ax.text(183, 37.8, "port A writes the\nsame bucket: retry\nin the next slot", ha="center", va="center",
        fontsize=5.0, color=RED, linespacing=1.15, zorder=4)
# report port B, fed by the "flag, report" step (pill centre y = 57.4)
pill(212, 52.4, 30, 10, "Report B", fc=DARK, fs=5.6)
arrow(206, 57.4, 212, 57.4, lw=0.8, ms=6)
ax.text(227, 45.8, r"$(f,\tau{+}g,$" + PH + r"$)$", ha="center", va="center", fontsize=5.2)

# ---------------- slot timing ----------------
TY0 = 3
ax.text(3, TY0 + 4, "Timing", ha="left", va="center", weight="bold", fontsize=5.6)
for s_ in range(2):
    x0 = 32 + s_ * 104
    ax.add_patch(Rectangle((x0, TY0), 42, 8, fc=REG_P, ec=INK, lw=0.5, zorder=3))
    ax.text(x0 + 21, TY0 + 4, "cycle 1: read", ha="center", va="center", fontsize=5.1, zorder=4)
    ax.add_patch(Rectangle((x0 + 42, TY0), 62, 8, fc=YELLOWP, ec=INK, lw=0.5, zorder=3))
    ax.text(x0 + 73, TY0 + 4, "cycle 2: decide, write", ha="center", va="center", fontsize=5.1, zorder=4)
    ax.text(x0 + 52, TY0 + 9.5, "slot %s" % ("$k$" if s_ == 0 else "$k{+}1$"), ha="center", va="bottom",
            fontsize=5.3)
ax.text(129, 21.5, "each slot: at most one arrival on port A and one scan step on port B", ha="center",
        va="center", fontsize=5.1, style="italic")

fig.savefig(sys.argv[1] if len(sys.argv) > 1 else "fig_fpga.pdf")
