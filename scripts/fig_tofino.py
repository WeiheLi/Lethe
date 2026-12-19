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
W, H, B = 243.0, 92.0, 7.0
fig = plt.figure(figsize=(W / 72, (H - B) / 72))
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(B, H); ax.axis("off")
INK, MUTED, LINE = "#26323f", "#6b7682", "#9aa5b1"
READ, CALC, STATE = "#dbe7f3", "#eceff3", "#fbe0c6"     # look up, compute, update or decide
READ_E, CALC_E, STATE_E = "#4a7fb8", "#8a96a3", "#d9822b"


def box(x, y, w, h, fc, ec, lw=0.7, r=2.0, ls="-", z=2):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=%g" % r, fc=fc, ec=ec, lw=lw,
                                ls=ls, zorder=z))


def arrow(x0, y0, x1, y1, color=INK, ls="-", rad=0.0, lw=0.7):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=5.5, lw=lw, color=color, ls=ls,
                                 connectionstyle="arc3,rad=%g" % rad, zorder=4, shrinkA=0, shrinkB=0))


# pipeline geometry
Y0, Y1 = 30, 66                          # stage blocks
SW, GAP = 11.0, 1.6                      # one stage, the gap between blocks
X = 37                                    # left edge of the parser
blocks = [("Parser", 1, "white", INK, None), ("Hash", 1, READ, READ_E, "0"), ("Keys", 2, READ, READ_E, "1–2"),
          ("Window $\\tau$", 1, READ, READ_E, "3"), ("Silence $s,s'$", 2, CALC, CALC_E, "4–5"),
          ("Count $\\widehat{P}$", 1, STATE, STATE_E, "6"), ("$s>g$", 2, CALC, CALC_E, "7–8"),
          ("Flag $r$", 1, STATE, STATE_E, "9"), ("Decide", 1, STATE, STATE_E, "10"), ("Deparser", 1, "white", INK, None)]
xs = {}
x = X
for name, n, fc, ec, st in blocks:
    w = n * SW + (n - 1) * GAP
    box(x, Y0, w, Y1 - Y0, fc, ec, lw=0.8 if fc != "white" else 0.7)
    ax.text(x + w / 2, (Y0 + Y1) / 2, name, rotation=90, ha="center", va="center", color=INK, fontsize=6.3)
    if st:
        ax.text(x + w / 2, Y1 + 3.5, st, ha="center", va="center", color=MUTED, fontsize=5.6)
    xs[name] = (x, x + w)
    x += w + GAP
for a, b in zip(blocks[:-1], blocks[1:]):
    xa = xs[a[0]][1]; xb = xs[b[0]][0]
    ax.plot([xa, xb], [(Y0 + Y1) / 2] * 2, color=LINE, lw=0.6, zorder=1)
x_end = x - GAP
ax.text((xs["Hash"][0] + xs["Decide"][1]) / 2, Y1 + 10, "ingress: 11 of 12 stages", ha="center", va="center",
        color=MUTED, fontsize=5.8, style="italic")

# inputs
box(1, 63, 31, 16, "white", INK); ax.text(16.5, 71, "Packet\ngenerator", ha="center", va="center", linespacing=0.95, fontsize=6)
box(1, 34, 31, 12, "white", INK); ax.text(16.5, 40, "In port", ha="center", va="center", fontsize=6)
arrow(32, 71, X, 56); arrow(32, 40, X, 42)
ax.text(16.5, 58.5, "scan packets", ha="center", va="center", color=MUTED, fontsize=5.4)
ax.text(16.5, 29.5, "data packets", ha="center", va="center", color=MUTED, fontsize=5.4)

# outputs
box(x_end + 8, 41, W - x_end - 11, 14, "white", INK); ax.text((x_end + 8 + W - 2) / 2, 48, "Egress", ha="center", va="center", fontsize=6)
arrow(x_end, 48, x_end + 8, 48)
cx = (xs["Decide"][0] + xs["Decide"][1]) / 2
box(cx - 40, 80, 64, 10, "white", STATE_E, lw=0.8); ax.text(cx - 8, 85, "control plane: reports", ha="center", va="center", fontsize=6)
arrow(cx, Y1 + 7, cx, 80, color=STATE_E)

# resubmission
RY = 18
dx = (xs["Deparser"][0] + xs["Deparser"][1]) / 2; px = (xs["Parser"][0] + xs["Parser"][1]) / 2
ax.plot([dx, dx, px], [Y0, RY, RY], color=STATE_E, lw=0.8, ls=(0, (3, 1.6)), zorder=3)
arrow(px, RY, px, Y0, color=STATE_E, ls=(0, (3, 1.6)), lw=0.8)
ax.text((px + dx) / 2, RY - 6, "resubmit: a packet that takes a bucket writes it in pass 2", ha="center", va="center",
        color=MUTED, fontsize=5.8)
fig.savefig(sys.argv[1] if len(sys.argv) > 1 else "fig5.pdf")
