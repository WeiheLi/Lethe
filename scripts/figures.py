"""Figures of the paper from the result files (see report.py).

usage: python3 figures.py [RESULTS_DIR] OUTDIR [fig ...]
figs: obs model acc abl robust tofino
"""
import os
import statistics as st
import struct
import sys
from collections import defaultdict

import matplotlib
matplotlib.use("pdf")
import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator, NullLocator

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import report as R

args = [a for a in sys.argv[1:]]
RES = args.pop(0) if args and os.path.isdir(args[0]) and len(args) > 1 and os.path.isdir(args[1]) else R.RES
OUT = args.pop(0) if args else "."
FIGS = args or ["obs", "model", "acc", "abl", "robust", "tofino", "tput"]
os.makedirs(OUT, exist_ok=True)
R.RES = RES

plt.rcParams.update({
    "font.family": "Liberation Sans", "font.size": 7, "axes.labelsize": 7, "axes.titlesize": 7,
    "xtick.labelsize": 6.5, "ytick.labelsize": 6.5, "legend.fontsize": 6.5, "axes.linewidth": 0.6,
    "xtick.major.width": 0.5, "ytick.major.width": 0.5, "xtick.major.size": 2, "ytick.major.size": 2,
    "lines.linewidth": 1.0, "lines.markersize": 3.2, "pdf.fonttype": 42, "axes.grid": True,
    "grid.color": "#dddddd", "grid.linewidth": 0.4, "axes.axisbelow": True,
})
PT = 1 / 72
STY = {
    "vigil":   dict(color="#e8762c", lw=2.0, ls="-", marker="D", ms=3.2, label="Vigil", zorder=5),
    "vigilb":  dict(color="#b5520c", lw=1.8, ls=(0, (4, 1.5)), marker="s", ms=3.0, label="Vigil-B", zorder=6),
    "stable":  dict(color="#2a9d8f", ls="-.", marker="^", mfc="none", label="Stable+scan"),
    "hyper":   dict(color="#d96bc0", ls=(0, (3, 2)), marker="x", label="Hypersistent+scan"),
    "pandora": dict(color="#1f6fb4", ls="-", marker="s", mfc="none", label="Pandora+scan"),
    "bloom":   dict(color="#e0b000", ls=":", marker="D", mfc="none", label="Persistent+Bloom"),
    "timeout": dict(color="#222222", ls=":", marker="x", label="Timeout table"),
    "filter":  dict(color="#6b8e23", ls="-.", marker="o", mfc="none", label="Filter+table"),
    "vigil_d1": dict(color="#9dc3e6", lw=1.6, ls="-", marker="o", ms=3.0, label="Vigil, 1 row", zorder=5),
    "vigil_d4": dict(color="#2e5c8a", lw=1.6, ls="-", marker="o", ms=3.0, label="Vigil, 4 rows", zorder=5),
    "vigilsimd": dict(color="#f4b183", lw=1.6, ls="-", marker="D", ms=3.0, label="Vigil (SIMD)", zorder=5),
    "onoff":   dict(color="#7a7a7a", ls=(0, (1, 1.5)), marker="v", mfc="none", label="On-Off+scan"),
    "cache":   dict(color="#6a3d9a", ls="--", marker="P", label="SLRU/TinyLFU"),
    "vigilt":  dict(color="#4a2000", lw=1.4, ls="-", marker="^", ms=3.4, label="Vigil-T", zorder=7),
}
ORDER = ["vigil", "vigilb", "stable", "hyper", "pandora", "bloom", "timeout", "filter", "onoff", "cache"]
MEMS = R.MEMS
KB = {16384: "16K", 65536: "64K", 262144: "256K", 1048576: "1M", 4194304: "4M"}


def finish(fig, name, pad=1.5, gap=2.5, fit=True):
    """Save a figure after fitting its axes block to the canvas: every label, tick and panel caption ends
    `pad` pt inside the canvas (nothing clipped, no wasted margin), and the axes stop `gap` pt below a
    figure legend. Then check that no two panels' decorations overlap; report problems."""
    from matplotlib.transforms import Bbox
    W, H = fig.get_size_inches() * 72
    import numpy as np
    for a in fig.axes:  # draw a line unclipped when all its points lie inside the axes: no half markers at the edges
        (x0, x1), (y0, y1) = sorted(a.get_xlim()), sorted(a.get_ylim())
        for ln in a.get_lines():
            xs, ys = np.asarray(ln.get_xdata(), float), np.asarray(ln.get_ydata(), float)
            ok = np.isfinite(xs) & np.isfinite(ys)
            if ok.any() and np.all((xs[ok] >= x0) & (xs[ok] <= x1) & (ys[ok] >= y0) & (ys[ok] <= y1)):
                ln.set_clip_on(False)
    for _ in range(4 if fit else 0):
        r = fig._get_renderer()
        axs = [a for a in fig.axes if a.get_visible()]
        tb = Bbox.union([a.get_tightbbox(r) for a in axs])        # display units (pt at dpi 72)
        tb = Bbox.from_extents(*(v * 72 / fig.dpi for v in tb.extents))
        ab = Bbox.union([a.get_position() for a in axs])           # figure fraction
        ab = Bbox.from_extents(ab.x0 * W, ab.y0 * H, ab.x1 * W, ab.y1 * H)
        top = H - pad
        for lg in fig.legends:
            lb = lg.get_window_extent(r); top = min(top, lb.y0 * 72 / fig.dpi - gap)
        dl, dr, db, dt = ab.x0 - tb.x0, tb.x1 - ab.x1, ab.y0 - tb.y0, tb.y1 - ab.y1
        nx0, nx1, ny0, ny1 = pad + dl, W - pad - dr, pad + db, top - dt
        if max(abs(nx0 - ab.x0), abs(nx1 - ab.x1), abs(ny0 - ab.y0), abs(ny1 - ab.y1)) < 0.2:
            break
        for a in axs:
            p_ = a.get_position()
            fx = lambda x: nx0 + (x * W - ab.x0) * (nx1 - nx0) / ab.width
            fy = lambda y: ny0 + (y * H - ab.y0) * (ny1 - ny0) / ab.height
            a.set_position([fx(p_.x0) / W, fy(p_.y0) / H, (fx(p_.x1) - fx(p_.x0)) / W, (fy(p_.y1) - fy(p_.y0)) / H])
    r = fig._get_renderer()
    bbs = [(a, a.get_tightbbox(r)) for a in fig.axes if a.get_visible()]
    bad = []
    for i in range(len(bbs)):
        for j in range(i + 1, len(bbs)):
            if bbs[i][0] in bbs[j][0].get_shared_y_axes().get_siblings(bbs[i][0]) and False:
                continue
            ov = Bbox.intersection(bbs[i][1], bbs[j][1])
            if ov is not None and ov.width > 1 and ov.height > 1:
                bad.append((i, j, round(ov.width * 72 / fig.dpi, 1), round(ov.height * 72 / fig.dpi, 1)))
    if bad:
        print("  overlap in", name, bad)
    fig.savefig(os.path.join(OUT, name))


def linaxis(ax, mems, labels):
    """linear memory axis for evenly spaced budgets"""
    step = mems[1] - mems[0]
    ax.set_xticks(mems); ax.set_xticklabels([labels.get(m, "") for m in mems]); ax.xaxis.set_minor_locator(NullLocator())
    ax.set_xlim(mems[0] - 0.4 * step, mems[-1] + 0.4 * step)


def memaxis(ax, mems=MEMS, labels=KB):
    ax.set_xscale("log", base=2)
    ax.xaxis.set_major_locator(FixedLocator([m for m in mems if m in labels]))
    ax.set_xticklabels([labels[m] for m in mems if m in labels])
    ax.xaxis.set_minor_locator(NullLocator())
    ax.set_xlim(mems[0] / 1.45, mems[-1] * 1.45)



def gain_bars(ax, gains, ms, labels):
    """Grouped bars: mean F1 gain (%) of Vigil and Vigil-B over the best baseline at each budget, values on top."""
    xs = list(range(len(ms)))
    top = 0
    for j, sch in enumerate(("vigil", "vigilb")):
        vals = [st.mean([g for (ss, mm), g in gains[sch].items() if mm == m]) for m in ms]
        pos = [x + (j - 0.5) * 0.4 for x in xs]
        ax.bar(pos, vals, width=0.4, color=STY[sch]["color"], edgecolor="none", zorder=2)
        for x, v in zip(pos, vals):
            ax.text(x, v + 1.5 if v >= 0 else 1.5, "%d" % round(v), ha="center", va="bottom", fontsize=5.6, zorder=3)
        top = max(top, max(vals))
    ax.axhline(0, color="k", lw=0.6, zorder=2)
    ax.set_xticks(xs); ax.set_xticklabels([labels[m] for m in ms]); ax.set_xlim(-0.6, len(ms) - 0.4)
    ax.set_ylim(min(0, -0.05 * top), top * 1.25); ax.grid(axis="x", visible=False)

def chosen_rows(rows):
    """rows of each scheme, with the timeout table and filter+table at their better hold per point."""
    by = defaultdict(list)
    for r in rows:
        by[(r["stream"], int(r["mem"]), r["variant"])].append(r)
    best = {}
    for (s, m, v), rs in by.items():
        sch = v.split(":")[0]
        if ":" in v and sch not in ("timeout", "filter", "cache"):
            continue
        f = sum(float(r["f1"]) for r in rs) / len(rs)
        if (s, m, sch) not in best or f > best[(s, m, sch)][0]:
            best[(s, m, sch)] = (f, rs)
    return {k: v[1] for k, v in best.items()}


# Fig. 5: the baselines that are the best one at five or more points; the
# precision panel adds the two that report falsely but are never best
ACC_MAIN = ["vigil", "vigilb", "stable", "pandora", "cache", "filter", "timeout"]
ACC_PREC = ["vigil", "vigilb", "cache", "filter", "hyper"]


def thin(sch):
    """baselines drawn lighter, so Vigil and Vigil-B stand out"""
    st_ = dict(STY[sch])
    if sch not in ("vigil", "vigilb"):
        st_.update(lw=0.9, ms=2.6, alpha=0.9)
    return st_


def fig_acc():
    """Fig. 5: the main comparison, 50 to 300 KB. Top: F1 on WebDocs, GitHub, Amazon reviews and the mean of the
    CAIDA and MAWI traces; bottom: F1, recall, precision and AAE, mean over all nine streams; legend in the last slot."""
    rows = R.load("acc_kb50.txt")
    MS = [51200, 102400, 153600, 204800, 256000, 307200]
    LB = {m: str(m // 1024) for m in MS}
    ch = chosen_rows(rows)
    fig = plt.figure(figsize=(506 * PT, 200 * PT))
    gs = fig.add_gridspec(2, 12, left=0.05, right=0.99, top=0.86, bottom=0.13, hspace=0.62, wspace=1.6)
    axs = [[fig.add_subplot(gs[0, 2 * i:2 * i + 2]) for i in range(6)], [fig.add_subplot(gs[1, 2 * i:2 * i + 2]) for i in range(6)]]
    LB = {51200: "50", 153600: "150", 256000: "250"}
    def lab(ax, t):
        ax.annotate(t, xy=(0.5, 0), xycoords="axes fraction", xytext=(0, -13), textcoords="offset points", ha="center", va="top")
    def autoy(ax):
        top = max(y for l in ax.get_lines() for y in l.get_ydata()); ax.set_ylim(-0.03 * top, top * 1.12)
    panels = [(["webdocs"], "(a) WebDocs"), (["github"], "(b) GitHub"), (["amazon"], "(c) Amazon"),
              (["citibike"], "(d) Citi Bike"), (["caida15", "caida16", "caida18", "caida19"], "(e) CAIDA, 4 traces"),
              (["mawi19", "mawi25"], "(f) MAWI, 2 traces")]
    for ax, (ss, title) in zip(axs[0], panels):
        for sch in ACC_MAIN:
            xs, ys, es = [], [], []
            for m in MS:
                v = [float(r["f1"]) for s_ in ss for r in ch.get((s_, m, sch), [])]
                if v:
                    xs.append(m); ys.append(st.mean(v)); es.append(st.pstdev(v))
            if len(ss) > 1:
                ax.errorbar(xs, ys, yerr=es, capsize=1.2, elinewidth=0.5, **thin(sch))
            else:
                ax.plot(xs, ys, **thin(sch))
        linaxis(ax, MS, LB); autoy(ax); lab(ax, title)
    axs[0][0].set_ylabel("$F_1$ score")
    def mean_over(met, sch, m):
        if met == "aae":
            v = [st.mean(float(r[met]) for r in ch[(s_, m, sch)] if float(r["tp"]) > 0) for s_ in R.ALL
                 if (s_, m, sch) in ch and any(float(r["tp"]) > 0 for r in ch[(s_, m, sch)])]
        else:
            v = [st.mean(float(r[met]) for r in ch[(s_, m, sch)]) for s_ in R.ALL if (s_, m, sch) in ch]
        return st.mean(v) if v else None
    mets = [("f1", "(g) $F_1$"), ("recall", "(i) Recall"),
            ("recall_repeat", "(j) Recall, repeated"), ("precision", "(k) Precision"), ("aae", "(l) AAE (windows)")]
    # (h): F1 at the larger budgets, 0.5 to 4 MB, mean over the ten streams
    big = chosen_rows(R.load("acc.txt")); MB = [524288, 1048576, 2097152, 4194304]
    axh = axs[1][1]
    for sch in ACC_MAIN:
        ys = [st.mean(st.mean(float(r["f1"]) for r in big[(s_, m, sch)]) for s_ in R.ALL if (s_, m, sch) in big) for m in MB]
        axh.plot(MB, ys, **thin(sch))
    memaxis(axh, MB, {524288: "0.5", 1048576: "1", 2097152: "2", 4194304: "4"})
    lo = min(y for l in axh.get_lines() for y in l.get_ydata()); axh.set_ylim(lo - 0.04, 1.01)
    lab(axh, "(h) $F_1$, 0.5 to 4 MB")
    for ax, (met, title) in zip([axs[1][0]] + axs[1][2:], mets):
        for sch in (ACC_PREC if met == "precision" else ACC_MAIN):
            pts = [(m, mean_over(met, sch, m)) for m in MS]
            pts = [p_ for p_ in pts if p_[1] is not None]
            ax.plot([p_[0] for p_ in pts], [p_[1] for p_ in pts], **thin(sch))
        linaxis(ax, MS, LB); lab(ax, title)
        if met == "precision":
            ax.set_ylim(-0.05, 1.08)
        elif met == "aae":
            top = max(y for l in ax.get_lines() for y in l.get_ydata()); ax.set_ylim(0, top * 1.12)
        else:
            autoy(ax)
    axs[1][0].set_ylabel("$F_1$ score")
    from matplotlib.lines import Line2D
    leg = ["vigil", "vigilb", "stable", "pandora", "cache", "filter", "timeout", "hyper"]
    h = [Line2D([], [], **{k: v for k, v in thin(k2).items() if k not in ("label", "zorder")}) for k2 in leg]
    fig.legend(h, [STY[k2]["label"] for k2 in leg], loc="upper center", ncol=8, frameon=False, bbox_to_anchor=(0.5, 1.01),
               handlelength=2.2, columnspacing=1.0, handletextpad=0.4, fontsize=6.3)
    finish(fig, "fig8.pdf")


def fig_obs():
    fig, axs = plt.subplots(1, 3, figsize=(242 * PT, 102 * PT))
    names = {"webdocs": "WebDocs", "github": "GitHub", "caida15": "CAIDA-15", "caida16": "CAIDA-16",
             "caida18": "CAIDA-18", "caida19": "CAIDA-19", "mawi19": "MAWI-19"}
    cols = {"webdocs": "#e8762c", "github": "#444444", "caida15": "#2a9d8f", "caida16": "#1f6fb4",
            "caida18": "#d96bc0", "caida19": "#e0b000", "mawi19": "#56a8e0"}
    lss = {"webdocs": "-", "github": "-.", "caida15": ":", "caida16": "--", "caida18": (0, (4, 1, 1, 1)),
           "caida19": (0, (1, 1)), "mawi19": "-"}
    for ax, W, title in ((axs[0], 400, "(a) Silence, $W$=400"), (axs[1], 1600, "(b) Silence, $W$=1600")):
        for s in R.BASE:
            p = os.path.join(RES, "silences_%s_W%d.txt" % (s, W))
            if not os.path.exists(p):
                continue
            rows = [list(map(int, l.split())) for l in open(p).readlines()[1:]]
            tot = sum(a + b for _, a, b in rows); acc = 0; xs, ys = [], []
            for l, a, b in rows:
                acc += a + b; xs.append(l); ys.append(acc / tot)
            ax.step(xs, ys, where="post", color=cols[s], ls=lss[s], lw=0.9, label=names[s])
        ax.axvline(8, color="#e0a000", lw=0.7, ls=":"); ax.text(9.5, 0.33, "$g$", color="#c08000", fontsize=7, va="bottom")
        ax.set_xscale("log"); ax.set_xlim(1, 100); ax.set_ylim(0.3, 1.01); ax.set_xlabel(title)
        ax.set_xticks([1, 10, 100]); ax.set_xticklabels(["1", "10", "100"])
    axs[0].set_ylabel("Fraction $\\leq x$")
    EV = os.environ.get("EVENTS", "/home/user/exp/events")
    for s in R.BASE:
        p = os.path.join(EV, "%s_W400_L80_g8.events" % s)
        if not os.path.exists(p):
            continue
        ev = R.read_events(p)
        r = sorted(e[7] / e[2] for e in ev if e[5])
        if r:
            axs[2].plot(r, [(i + 1) / len(r) for i in range(len(r))], color=cols[s], ls=lss[s], lw=0.9)
    for x, t in ((1, "1×"), (2, "2×")):
        axs[2].axvline(x, color="#e0a000", lw=0.7, ls=":"); axs[2].text(x * 1.12, 0.55 if x == 1 else 0.3, t, color="#666666", fontsize=6, va="center")
    axs[2].set_xscale("log"); axs[2].set_xlim(0.01, 6); axs[2].set_ylim(0, 1.01); axs[2].set_xlabel("(c) Return gap / $P_f$")
    h = [plt.Line2D([], [], color=cols[s], ls=lss[s], lw=1.3) for s in R.BASE]
    l = [names[s] for s in R.BASE]
    fig.legend(h, l, loc="upper center", ncol=4, frameon=False, bbox_to_anchor=(0.5, 1.04), handlelength=2.4, columnspacing=0.9)
    fig.tight_layout(pad=0.2, w_pad=0.9, rect=(0, 0, 1, 0.78))
    finish(fig, "fig2.pdf")


def fig_abl():
    acc = R.load("acc.txt"); abl = R.load("ablation.txt"); grace = R.load("ablation_grace.txt")
    ref = acc + abl
    fig = plt.figure(figsize=(242 * PT, 74 * PT))
    ax = fig.add_axes([0.12, 0.40, 0.86, 0.42])
    vars_ = [("vigil:--no-ladder", "No\nLadder"), ("vigil:--aging", "Aging\nprotection"),
             ("best-grace", "Fixed\ngrace"), ("vigil:--decay-scan", "Random\ndecay"),
             ("vigil:--release-now", "Release\nat once"), ("vigil:--no-identity", "Key\ncleared")]
    mems = (65536, 262144, 1048576); cols = ("#f4b183", "#e8762c", "#8a3b00")
    # the best fixed grace at each budget, against Vigil with the same seed (1)
    ref1 = [r for r in ref if r["seed"] == "1"]
    bestG = {m: max((R.change(grace, "vigil:--grace=%d" % G, ref1, m) or -1e9, G) for G in (1, 2, 4, 8, 16, 32, 64)) for m in mems}
    for i, (var, lab) in enumerate(vars_):
        for j, m in enumerate(mems):
            v = bestG[m][0] if var == "best-grace" else R.change(abl, var, ref, m)
            ax.bar(i + (j - 1) * 0.27, v or 0, width=0.27, color=cols[j], edgecolor="none",
                   label=("%s" % {65536: "64 KB", 262144: "256 KB", 1048576: "1 MB"}[m]) if i == 0 else None)
    ax.axvspan(-0.5, 3.5, color="#eaf2fa", zorder=0); ax.axvspan(3.5, 5.5, color="#fdf0e2", zorder=0)
    lo = min(0, *[p.get_height() for p in ax.patches]) * 1.08
    ax.set_ylim(min(lo, -104), 50); ax.set_yticks([-100, -50, 0])
    ax.text(1.5, 26, "Protective Ladder", ha="center", va="center", color="#1f6fb4", fontsize=6.3)
    ax.text(4.5, 26, "Ghost Release", ha="center", va="center", color="#c05a10", fontsize=6.3)
    ax.set_xticks(range(len(vars_))); ax.set_xticklabels([v[1] for v in vars_], fontsize=6)
    ax.set_xlim(-0.5, 5.5); ax.set_ylabel("Change in $F_1$ (%)"); ax.axhline(0, color="k", lw=0.5)
    ax.set_xlabel("Design choice", labelpad=1)
    ax.legend(loc="lower center", ncol=3, frameon=False, bbox_to_anchor=(0.5, 1.03), fontsize=6.5, borderaxespad=0.2)
    # (b), (c), (d)
    sd = R.load("sens_d.txt"); sr = R.load("sens_rho.txt"); speed = R.load("speed_kb50.txt")
    finish(fig, "fig9.pdf")
    fig = plt.figure(figsize=(242 * PT, 64 * PT))
    fig.set_size_inches(242 * PT / 72 if False else fig.get_size_inches()[0], 72 * PT); axb = fig.add_axes([0.12, 0.3, 0.22, 0.5]); axc = fig.add_axes([0.44, 0.3, 0.2, 0.5]); axd = fig.add_axes([0.73, 0.3, 0.255, 0.5])
    ds = (1, 2, 4, 8)
    for j, m in enumerate(mems):
        v = [R.mean_over(acc if d == 2 else sd, "vigil" if d == 2 else "vigil:--d=%d" % d, m) or 0 for d in ds]
        axb.bar([k + (j - 1) * 0.27 for k in range(4)], v, width=0.27, color=cols[j])
    axb.set_xticks(range(4)); axb.set_xticklabels([str(d) for d in ds]); axb.set_ylabel("$F_1$ score"); axb.set_xlabel("(a) $F_1$ score vs. $d$")
    if speed:
        # one bar per d: median of three runs per point, mean over the base streams and 50 to 300 KB
        g = defaultdict(list)
        for r in speed:
            g[(r["variant"], r["stream"], int(r["mem"]))].append(float(r["mops"]))
        v = []
        for d in ds:
            key = "vigil" if d == 2 else "vigil:--d=%d" % d
            xs = [st.median(arr) for (vv, s_, mm), arr in g.items() if vv == key]
            v.append(st.mean(xs) if xs else 0)
        axc.bar(range(4), v, width=0.55, color="#9aa3ad")
        for k, x in enumerate(v):
            if x:
                axc.text(k, x, "%.0f" % x, ha="center", va="bottom", fontsize=5.6)
    axc.set_xticks(range(4)); axc.set_xticklabels([str(d) for d in ds]); axc.set_ylabel("Mops"); axc.set_xlabel("(b) Speed vs. $d$")
    rhos = ("0.5", "1", "1.5", "2", "3", "4", "8")
    for j, m in enumerate(mems):
        v = [R.mean_over(acc if r == "2" else sr, "vigil" if r == "2" else "vigil:--rho=%s" % r, m) or 0 for r in rhos]
        axd.bar([k + (j - 1) * 0.27 for k in range(len(rhos))], v, width=0.27, color=cols[j])
    axd.tick_params(axis="x", labelsize=6)
    axd.set_xticks(range(len(rhos))); axd.set_xticklabels(rhos); axd.set_xlabel("(c) $F_1$ score vs. $\\rho$")
    for a in (axb, axc, axd):
        a.grid(axis="x", visible=False)
        top = max(p.get_height() for p in a.patches) if a.patches else 1
        a.set_ylim(0, top * 1.15)
    from matplotlib.patches import Patch
    fig.legend([Patch(color=c) for c in cols], ["64 KB", "256 KB", "1 MB"], loc="upper center", ncol=3, frameon=False,
               bbox_to_anchor=(0.5, 1.04), fontsize=6.3, handlelength=1.2, columnspacing=1.0)
    fig.savefig(os.path.join(OUT, "fig9s.pdf"))
    print("best fixed grace:", {m: g for m, (v, g) in bestG.items()})


def fig_robust():
    fig = plt.figure(figsize=(506 * PT, 200 * PT))
    gt = fig.add_gridspec(1, 5, left=0.06, right=0.985, top=0.77, bottom=0.585, wspace=0.3)
    gb = fig.add_gridspec(1, 5, left=0.06, right=0.985, top=0.39, bottom=0.16, wspace=0.3)
    axs = [[fig.add_subplot(gt[0, i]) for i in range(5)], [fig.add_subplot(gb[0, i]) for i in range(5)]]
    sl, sg = R.load("sens_L.txt"), R.load("sens_g.txt")
    acc = R.load("acc.txt")
    def series(rows, name, stream, default):
        ch = defaultdict(lambda: defaultdict(list))
        for r in rows + [x for x in acc if x["stream"] == stream and int(x["mem"]) == 262144]:
            if r["stream"] != stream or int(r["mem"]) != 262144:
                continue
            key = int(r[name])
            ch[r["variant"]][key].append(float(r["f1"]))
        out = {}
        for var, d in ch.items():
            sch = var.split(":")[0]
            if ":" in var and sch not in ("timeout", "filter", "cache"):
                continue
            for k, v in d.items():
                f = st.mean(v)
                if (sch, k) not in out or f > out[(sch, k)]:
                    out[(sch, k)] = f
        return out
    panels = [(sl, "L", "webdocs", "(a) Threshold $L$, WebDocs", [40, 60, 80, 100, 120]),
              (sg, "g", "webdocs", "(b) Silence $g$, WebDocs", [4, 6, 8, 12, 16]),
              (sl, "L", "caida19", "(c) Threshold $L$, CAIDA-19", [40, 60, 80, 100, 120]),
              (sg, "g", "caida19", "(d) Silence $g$, CAIDA-19", [4, 6, 8, 12, 16])]
    for ax, (rows, name, s, title, xs) in zip(axs[0][:4], panels):
        d = series(rows, name, s, None)
        for sch in ORDER:
            pts = [(x, d[(sch, x)]) for x in xs if (sch, x) in d]
            if pts:
                ax.plot([p[0] for p in pts], [p[1] for p in pts], **STY[sch])
        ax.set_xticks(xs); ax.set_ylim(0, ax.get_ylim()[1] * 1.12)
        ax.annotate(title, xy=(0.5, 0), xycoords="axes fraction", xytext=(0, -13), textcoords="offset points", ha="center", va="top")
    axs[0][0].set_ylabel("$F_1$ at 256 KB")
    # (e) Vigil-T against Vigil and the strongest baselines, mean over the base streams
    ax = axs[0][4]; vt = R.load("vigilt.txt"); ch = chosen_rows(acc)
    for sch in ("vigil", "vigilt", "stable", "pandora", "cache", "filter"):
        pts = []
        for m in MEMS:
            if sch == "vigilt":
                v = [float(r["f1"]) for r in vt if int(r["mem"]) == m and r["stream"] in R.BASE]
            else:
                v = [float(r["f1"]) for s_ in R.BASE for r in ch.get((s_, m, sch), [])]
            if v:
                pts.append((m, st.mean(v)))
        ax.plot([p[0] for p in pts], [p[1] for p in pts], **STY[sch])
    memaxis(ax, MEMS, {16384: "16K", 262144: "256K", 4194304: "4M"}); ax.set_ylim(-0.07, 1.1); ax.set_yticks([0, 0.5, 1])
    ax.annotate("(e) Vigil-T, $F_1$", xy=(0.5, 0), xycoords="axes fraction", xytext=(0, -13), textcoords="offset points", ha="center", va="top")
    p = os.path.join(RES, "controlled_w", "summary.txt")
    ctl = defaultdict(dict)
    if os.path.exists(p):
        for l in open(p):
            d = dict(kv.split("=", 1) for kv in l.split())
            sch = d["method"].split(":")[0]
            m = int(d["mem"]); rc = float(d["recall"])
            ctl[(d["stream"], sch)][m] = max(rc, ctl[(d["stream"], sch)].get(m, -1))
    titles = [("ctl_e", "(f) Stop together"), ("ctl_f", "(g) Return after 20"), ("ctl_g", "(h) Return after 120"),
              ("ctl_h", "(i) Newcomers"), ("ctl_i", "(j) Churn")]
    cm = [65536, 131072, 262144]
    for ax, (s, title) in zip(axs[1], titles):
        for sch in ORDER:
            d = ctl.get((s, sch), {})
            pts = [(m, d[m]) for m in cm if m in d]
            if pts:
                ax.plot([p[0] for p in pts], [p[1] for p in pts], **STY[sch])
        memaxis(ax, cm, {65536: "64K", 131072: "128K", 262144: "256K"}); ax.set_ylim(-0.07, 1.1); ax.set_yticks([0, 0.5, 1])
        ax.annotate(title, xy=(0.5, 0), xycoords="axes fraction", xytext=(0, -13), textcoords="offset points", ha="center", va="top")
    axs[1][0].set_ylabel("Recall")
    h, l = axs[0][0].get_legend_handles_labels()
    he, le = axs[0][4].get_legend_handles_labels()
    h.insert(2, he[le.index("Vigil-T")]); l.insert(2, "Vigil-T")
    fig.legend(h, l, loc="upper center", ncol=6, frameon=False, bbox_to_anchor=(0.5, 1.01), handlelength=2.2, columnspacing=1.2, handletextpad=0.45)
    fig.savefig(os.path.join(OUT, "fig10.pdf"))


def fig_tput():
    """Throughput (Sec. 7.5): (a) update speed of every scheme, median of three runs, mean over the base
    streams and the six budgets from 50 to 300 KB (one session, speed_kb50.txt); (b), (c) the exact table, scanning or with a timer
    wheel, against Vigil at 1 MB on each base stream (exact.txt): update speed and median window-boundary pass."""
    rows = R.load("speed_kb50.txt") or R.load("speed_all2.txt") or R.load("speed_all.txt")
    g = defaultdict(list)
    alias = {"vigil:--d=1": "vigil_d1", "vigil:--d=4": "vigil_d4", "vigil:--d=8": "vigil_d8", "cache:--csplit=0.25": "cache"}
    for r in rows:
        v = r["variant"]
        g[(alias.get(v, v.split(":")[0] if v.startswith("cache") else v), r["stream"], int(r["mem"]))].append(float(r["mops"]))
    per = defaultdict(list)
    for (sch, s, m), v in g.items():
        if ":" not in sch:
            per[sch].append(st.median(v))
    order = [k for k in ["vigil", "vigilsimd", "vigilb", "pandora", "stable", "hyper", "bloom", "timeout", "filter", "onoff", "cache"] if k in per]
    fig = plt.figure(figsize=(242 * PT, 84 * PT))
    ax = fig.add_axes([0.3, 0.27, 0.66, 0.71])
    ys = list(range(len(order)))[::-1]
    vals = [st.mean(per[k]) for k in order]
    ax.barh(ys, vals, height=0.66, color=[STY[k]["color"] for k in order], edgecolor="none")
    for y, v in zip(ys, vals):
        ax.text(v + 0.6, y, "%.1f" % v, va="center", fontsize=6)
    ax.set_yticks(ys); ax.set_yticklabels([STY[k]["label"] for k in order], fontsize=6.0); ax.set_ylim(-0.6, len(order) - 0.4)
    ax.set_xlim(0, max(vals) * 1.18); ax.grid(axis="y", visible=False)
    ax.set_xlabel("Update speed (Mops)", labelpad=2)
    finish(fig, "fig11.pdf")
    fig = plt.figure(figsize=(242 * PT, 76 * PT))
    ex, last = [], None
    for line in open(os.path.join(RES, "exact.txt")):
        d = dict(kv.split("=", 1) for kv in line.split() if "=" in kv)
        if "stream" in d:
            ex.append(d); last = d
        elif last is not None:
            last.update(d)
    names = [("webdocs", "WebD."), ("github", "GitHub"), ("caida15", "C-15"), ("caida16", "C-16"), ("caida18", "C-18"),
             ("caida19", "C-19"), ("mawi19", "M-19")]
    kinds = [("exact", "Exact (scan)", "#9aa3ad"), ("exactwheel", "Exact (wheel)", "#3d4a5c"), ("vigil", "Vigil", STY["vigil"]["color"])]
    axb = fig.add_axes([0.1, 0.36, 0.38, 0.47]); axc = fig.add_axes([0.6, 0.36, 0.38, 0.47])
    for j, (meth, lab, col) in enumerate(kinds):
        sp, pt = [], []
        for s, _ in names:
            r = [x for x in ex if x.get("stream") == s and x.get("variant", "").split(":")[0] == meth]
            sp.append(float(r[0]["mops"]) if r else 0)
            pt.append(float(r[0].get("pass_median_us", "nan")) / 1000 if r and "pass_median_us" in r[0] else float("nan"))
        xs = [k + (j - 1) * 0.27 for k in range(len(names))]
        axb.bar(xs, sp, width=0.27, color=col, edgecolor="none", label=lab)
        axc.bar(xs, pt, width=0.27, color=col, edgecolor="none")
    for a, lab in ((axb, "(a) Speed at 1 MB (Mops)"), (axc, "(b) Boundary pass (ms)")):
        a.set_xticks(range(len(names))); a.set_xticklabels([n for _, n in names], fontsize=6.3, rotation=35, ha="right", rotation_mode="anchor")
        a.grid(axis="x", visible=False); a.set_xlim(-0.6, len(names) - 0.4)
        a.annotate(lab, xy=(0.5, 0), xycoords="axes fraction", xytext=(0, -21), textcoords="offset points", ha="center", va="top")
    axb.set_ylim(0, max(p.get_height() for p in axb.patches) * 1.15)
    axc.set_yscale("log"); axc.set_ylim(0.005, 400)
    axb.legend(loc="lower center", bbox_to_anchor=(1.13, 1.03), ncol=3, frameon=False, fontsize=6.3, handlelength=1.2, columnspacing=1.0, borderaxespad=0)
    finish(fig, "fig11x.pdf")


def long_data():
    ch = chosen_rows(R.load("long_caida.txt"))
    ca = R.load("long_caida.txt")
    gw = defaultdict(dict)
    for l in open(os.path.join(RES, "google_week", "summary.txt")):
        d = dict(kv.split("=", 1) for kv in l.split())
        m = int(d["mem"]); sch = d["method"]
        key = sch.split(":")[0]
        gw[key][m] = max(float(d["f1"]), gw[key].get(m, -1))
    return ch, ca, gw


def draw_long(ax, which, data, title):
    ch, ca, gw = data
    for sch in ORDER:
        if which == "caida":
            pts = sorted((m, float(rs[0]["f1"])) for (s_, m, k), rs in ch.items() if k == sch)
        else:
            pts = sorted(gw.get(sch, {}).items())
        if pts:
            ax.plot([q[0] for q in pts], [q[1] for q in pts], **STY[sch])
    mems = sorted(set(k[1] for k in ch)) if which == "caida" else sorted(set(m for v in gw.values() for m in v))
    memaxis(ax, mems, {16384: "16K", 65536: "64K", 262144: "256K", 1048576: "1M", 4194304: "4M"})
    ax.set_ylim(-0.07, 1.1)
    ax.annotate(title, xy=(0.5, 0), xycoords="axes fraction", xytext=(0, -13), textcoords="offset points", ha="center", va="top")


def fig_tofino():
    acc = R.load("acc.txt"); vt = R.load("vigilt.txt")
    ch = chosen_rows(acc)
    fig, axs = plt.subplots(1, 3, figsize=(242 * PT, 90 * PT))
    def mean_sch(sch, m):
        if sch == "vigilt":
            v = [float(r["f1"]) for r in vt if int(r["mem"]) == m and r["stream"] in R.BASE]
        else:
            v = [float(r["f1"]) for s in R.BASE for r in ch.get((s, m, sch), [])]
        return st.mean(v) if v else None
    for ax, mems, labels, title in ((axs[0], [16384, 32768, 65536, 131072, 262144], {16384: "16", 65536: "64", 262144: "256"}, "(a) Memory (KB)"),
                                    (axs[1], [524288, 1048576, 2097152, 4194304], {524288: "0.5", 1048576: "1", 2097152: "2", 4194304: "4"}, "(b) Memory (MB)")):
        for sch in ("vigil", "vigilt", "stable", "pandora", "cache", "filter"):
            pts = [(m, mean_sch(sch, m)) for m in mems if mean_sch(sch, m) is not None]
            if pts:
                ax.plot([p[0] for p in pts], [p[1] for p in pts], **STY[sch])
        memaxis(ax, mems, labels); ax.set_xlabel(title)
        lo, hi = ax.get_ylim(); ax.set_ylim(lo, hi + 0.06 * (hi - lo))
    axs[0].set_ylabel("$F_1$ score")
    arr = {"webdocs": 299887139, "github": 51535518, "caida15": 198573703, "caida16": 295518918,
           "caida18": 267394628, "caida19": 371720739, "mawi19": 116581772}
    g = defaultdict(list)
    for r in vt:
        g[int(r["mem"])].append(100 * int(r["extra"]) / arr[r["stream"]])
    ms = sorted(g)
    if ms:
        axs[2].fill_between(ms, [min(g[m]) for m in ms], [max(g[m]) for m in ms], color="#e8a06a", alpha=0.35, lw=0)
        axs[2].plot(ms, [st.mean(g[m]) for m in ms], color=STY["vigilt"]["color"], marker="^", ms=3.0)
        memaxis(axs[2], ms, {16384: "16KB", 262144: "256KB", 4194304: "4MB"}); axs[2].tick_params(axis="x", labelsize=5.6)
    axs[2].set_xlabel("(c) Memory"); axs[2].set_ylabel("Resubmitted (%)", labelpad=1)
    h, l = axs[0].get_legend_handles_labels()
    fig.legend(h, l, loc="upper center", ncol=3, frameon=False, bbox_to_anchor=(0.5, 1.02), handlelength=2.2,
               columnspacing=0.9, labelspacing=0.25, fontsize=6.0)
    fig.tight_layout(pad=0.2, w_pad=1.0, rect=(0, 0, 1, 0.74))
    finish(fig, "fig12.pdf")


def fig_model():
    import glob
    fig, axs = plt.subplots(1, 2, figsize=(242 * PT, 94 * PT))
    mk = {4: "o", 2: "s", 1: "^"}
    cols = {65536: "#1f6fb4", 262144: "#2a9d8f", 1048576: "#d96bc0", 4194304: "#e0a000", 16777216: "#e8762c"}
    labs = {65536: "64 KB", 262144: "256 KB", 1048576: "1 MB", 4194304: "4 MB", 16777216: "16 MB"}
    for f in glob.glob(os.path.join(RES, "internals_*.txt")):
        base = os.path.basename(f)[len("internals_"):-4]
        if base.endswith("_surv"):
            continue
        parts = base.split("_"); m = int(parts[1]); d = int(parts[2][1:]) if len(parts) > 2 else 2
        dd = dict(kv.split("=", 1) for kv in open(f).read().split() if "=" in kv)
        if "model_meas" not in dd:
            continue
        axs[0].plot(float(dd["model_meas"]), float(dd["model_pred"]), marker=mk[d], color=cols[m], ls="none")
        if int(dd.get("model_late_n", 0)) >= 50:
            axs[0].plot(float(dd["model_late_meas"]), float(dd["model_late_pred"]), marker=mk[d], color=cols[m], mfc="none", ls="none")
    axs[0].plot([0, 1], [0, 1], color="#999999", lw=0.6, ls="--")
    axs[0].set_xlim(-0.02, 1.03); axs[0].set_ylim(-0.02, 1.03); axs[0].set_xlabel("(a) Measured miss rate"); axs[0].set_ylabel("Model")
    bins = [(1, 1, "1"), (2, 2, "2"), (3, 5, "3–5"), (6, 20, "6–20"), (21, 63, ">20")]
    import math
    for m in (262144, 1048576, 4194304, 16777216):
        p = os.path.join(RES, "survival_github_L20_%d.txt" % m)
        if not os.path.exists(p):
            continue
        lines = open(p).read().split("\n")
        kappa = float(lines[0].split("kappa=")[1])
        rows = [list(map(int, l.split())) for l in lines[1:] if l.strip()]
        xs, ys, ms_ = [], [], []
        for i, (lo, hi, _) in enumerate(bins):
            n = sum(r[1] for r in rows if lo <= r[0] <= hi); fnd = sum(r[2] for r in rows if lo <= r[0] <= hi)
            if n >= 20:
                xs.append(i); ys.append(fnd / n)
                Ds = [r[0] for r in rows if lo <= r[0] <= hi for _ in range(r[1])]
                ms_.append(st.mean(math.exp(-kappa * (D - 1 + 0.5)) for D in Ds))
        axs[1].plot(xs, ys, marker="o", ls="none", color=cols[m], label=labs[m])
        axs[1].plot(xs, ms_, ls="-", color=cols[m], lw=0.8)
    axs[1].set_xticks(range(len(bins))); axs[1].set_xticklabels([b[2] for b in bins])
    axs[1].set_ylim(-0.05, 1.08); axs[1].set_xlabel("(b) Dormant windows"); axs[1].set_ylabel("Found")
    h, l = [], []
    for m in (65536, 262144, 1048576, 4194304, 16777216):
        h.append(plt.Line2D([], [], color=cols[m], marker="o", ls="-")); l.append(labs[m])
    fig.legend(h, l, loc="upper center", ncol=5, frameon=False, bbox_to_anchor=(0.5, 1.04), columnspacing=0.8)
    fig.tight_layout(pad=0.2, w_pad=0.6, rect=(0, 0, 1, 0.88))
    finish(fig, "fig7.pdf")


def fig_robust_body():
    """Sec. 7.4 (body): F1 at 256 KB against L, g, rho and d; update speed against d; recall on two
    controlled streams. Vigil, Vigil-B and the best of the eight baselines at each point."""
    sl, sg, acc = R.load("sens_L.txt"), R.load("sens_g.txt"), R.load("acc.txt")
    sd, sr, speed = R.load("sens_d.txt"), R.load("sens_rho.txt"), R.load("speed_kb50.txt")
    M = 262144
    def best_by(rows, name, stream):
        out = {}
        for r in rows + [x for x in acc if x["stream"] == stream and int(x["mem"]) == M]:
            if r["stream"] != stream or int(r["mem"]) != M:
                continue
            out.setdefault((r["variant"], int(r[name])), []).append(float(r["f1"]))
        best = {}
        for (var, k), v in out.items():
            sch = var.split(":")[0]
            if ":" in var and sch not in ("timeout", "filter", "cache"):
                continue
            key = (sch if sch in ("vigil", "vigilb") else "best", k)
            best[key] = max(best.get(key, -1), st.mean(v))
        return best
    # controlled streams: whole-stream F1, mean over seeds; the best variant of each baseline, then the best baseline
    runs = defaultdict(list)
    for l in open(os.path.join(RES, "controlled_f1.txt")):
        d = dict(kv.split("=", 1) for kv in l.split() if "=" in kv)
        runs[(d["stream"], int(d["mem"]), d["variant"])].append(float(d["f1"]))
    ctl = defaultdict(dict)
    for (s_, m, var), v in runs.items():
        sch = var.split(":")[0]; sch = sch if sch in ("vigil", "vigilb") else "best"
        ctl[(s_, sch)][m] = max(st.mean(v), ctl[(s_, sch)].get(m, -1))
    tb = R.scheme_table(acc)
    best_base = st.mean(max(tb[(s_, M, b)] for b in R.BASELINES) for s_ in R.BASE)
    BB = dict(color="#555555", lw=1.0, ls="--", marker="o", mfc="none", ms=2.6, label="Best baseline")
    sty = {"vigil": STY["vigil"], "vigilb": STY["vigilb"], "best": BB}
    fig, axs = plt.subplots(3, 3, figsize=(242 * PT, 176 * PT))
    def lab(ax, t):
        ax.annotate(t, xy=(0.5, 0), xycoords="axes fraction", xytext=(0, -12), textcoords="offset points", ha="center", va="top")
    sens = [(axs[0][0], sl, "L", "webdocs", "(a) $L$, WebDocs", [40, 60, 80, 100, 120]),
            (axs[0][1], sl, "L", "caida19", "(b) $L$, CAIDA-19", [40, 60, 80, 100, 120]),
            (axs[1][0], sg, "g", "webdocs", "(d) $g$, WebDocs", [4, 6, 8, 12, 16]),
            (axs[1][1], sg, "g", "caida19", "(e) $g$, CAIDA-19", [4, 6, 8, 12, 16])]
    for ax, rows, name, s_, title, xs in sens:
        b = best_by(rows, name, s_)
        for sch in ("best", "vigilb", "vigil"):
            ax.plot(xs, [b[(sch, x)] for x in xs], **sty[sch])
        ax.set_xticks(xs); ax.tick_params(axis="x", labelsize=5.6)
        ax.set_ylim(0, ax.get_ylim()[1] * 1.08); lab(ax, title)
    # (c) rho and (f) d: Vigil, mean over the base streams at 256 KB; flat line: mean best baseline
    def vig(rows, var):
        return R.mean_over(acc, "vigil", M) if var is None else R.mean_over(rows, var, M)
    rhos = [0.5, 1, 1.5, 2, 3, 4, 8]
    ax = axs[0][2]
    ax.plot(rhos, [vig(sr, None if r == 2 else "vigil:--rho=%g" % r) for r in rhos], **sty["vigil"])
    ax.plot(rhos, [best_base] * len(rhos), **{k: v for k, v in BB.items() if k != "marker"})
    ax.set_xscale("log", base=2); ax.xaxis.set_major_locator(FixedLocator([0.5, 1, 2, 4, 8]))
    ax.set_xticklabels(["0.5", "1", "2", "4", "8"]); ax.xaxis.set_minor_locator(NullLocator())
    ax.tick_params(axis="x", labelsize=5.6); ax.set_ylim(0, 0.6); ax.set_yticks([0, 0.25, 0.5]); lab(ax, "(c) $\\rho$, base streams")
    ds = [1, 2, 4, 8]
    ax = axs[1][2]
    ax.plot(ds, [vig(sd, None if d == 2 else "vigil:--d=%d" % d) for d in ds], **sty["vigil"])
    ax.plot(ds, [best_base] * len(ds), **{k: v for k, v in BB.items() if k != "marker"})
    ax.set_xscale("log", base=2); ax.xaxis.set_major_locator(FixedLocator(ds)); ax.set_xticklabels([str(d) for d in ds])
    ax.xaxis.set_minor_locator(NullLocator()); ax.tick_params(axis="x", labelsize=5.6)
    ax.set_ylim(0, 0.6); ax.set_yticks([0, 0.25, 0.5]); lab(ax, "(f) $d$, base streams")
    g = defaultdict(list)
    for r in speed:
        g[(r["variant"], r["stream"], int(r["mem"]))].append(float(r["mops"]))
    sp = []
    for d in ds:
        key = "vigil" if d == 2 else "vigil:--d=%d" % d
        sp.append(st.mean(st.median(arr) for (vv, _, _), arr in g.items() if vv == key))
    ax = axs[2][0]
    ax.plot(ds, sp, **sty["vigil"])
    ax.set_xscale("log", base=2); ax.xaxis.set_major_locator(FixedLocator(ds)); ax.set_xticklabels([str(d) for d in ds])
    ax.xaxis.set_minor_locator(NullLocator()); ax.tick_params(axis="x", labelsize=5.6)
    ax.set_ylim(0, 90); ax.set_yticks([0, 40, 80]); lab(ax, "(g) Speed vs. $d$")
    cm = [16384, 32768, 65536, 131072, 262144]
    for ax, (s_, title) in zip(axs[2][1:], [("ctl_f", "(h) Return after 20"), ("ctl_g", "(i) Return after 120")]):
        for sch in ("best", "vigilb", "vigil"):
            ax.plot(cm, [ctl[(s_, sch)][m] for m in cm], **sty[sch])
        memaxis(ax, cm, {16384: "16KB", 65536: "64KB", 262144: "256KB"}); ax.tick_params(axis="x", labelsize=5.3)
        ax.set_ylim(0, 1.05); ax.set_yticks([0, 0.5, 1]); lab(ax, title)
    for a in (axs[0][0], axs[0][1], axs[0][2], axs[1][0], axs[1][1], axs[1][2]):
        a.set_ylabel("$F_1$ score", fontsize=6.3, labelpad=1)
    axs[2][1].set_ylabel("$F_1$ score", fontsize=6.3, labelpad=1); axs[2][2].set_ylabel("$F_1$ score", fontsize=6.3, labelpad=1); axs[2][0].set_ylabel("Mops", fontsize=6.3, labelpad=1)
    h, l = axs[0][0].get_legend_handles_labels()
    order = [2, 1, 0]
    fig.legend([h[i] for i in order], [l[i] for i in order], loc="upper center", ncol=3, frameon=False,
               bbox_to_anchor=(0.5, 1.01), handlelength=2.4, columnspacing=1.4)
    fig.subplots_adjust(left=0.125, right=0.985, top=0.915, bottom=0.1, wspace=0.62, hspace=0.8)
    finish(fig, "fig_robust.pdf")


def fig_large():
    """Sec. 7.2: larger budgets, 512 KB to 4 MB, on the CAIDA and MAWI traces (mean over the traces of each)."""
    rows = R.load("acc.txt")
    tb = R.scheme_table(rows)
    MS = [524288, 1048576, 2097152, 4194304]
    LB = {524288: "0.5", 1048576: "1", 2097152: "2", 4194304: "4"}
    fig, axs = plt.subplots(1, 2, figsize=(242 * PT, 88 * PT))
    groups = [(["caida15", "caida16", "caida18", "caida19"], "(a) CAIDA, 4 traces"), (["mawi19", "mawi25"], "(b) MAWI, 2 traces")]
    leg = ["vigil", "vigilb", "stable", "pandora", "cache", "filter"]
    for ax, (ss, title) in zip(axs, groups):
        for sch in leg:
            ys = [st.mean(tb[(s, m, sch)] for s in ss) for m in MS]
            ax.plot(MS, ys, **thin(sch))
        memaxis(ax, MS, LB)
        lo = min(y for l in ax.get_lines() for y in l.get_ydata())
        ax.set_ylim(lo - 0.04, 1.01)
        ax.annotate(title + " (MB)", xy=(0.5, 0), xycoords="axes fraction", xytext=(0, -13), textcoords="offset points", ha="center", va="top")
    axs[0].set_ylabel("$F_1$ score")
    from matplotlib.lines import Line2D
    h = [Line2D([], [], **{k: v for k, v in thin(k2).items() if k not in ("label", "zorder")}) for k2 in leg]
    fig.legend(h, [STY[k2]["label"] for k2 in leg], loc="upper center", ncol=3, frameon=False, bbox_to_anchor=(0.5, 1.02),
               fontsize=6.2, handlelength=2.0, columnspacing=0.9, handletextpad=0.3)
    fig.subplots_adjust(left=0.12, right=0.985, top=0.78, bottom=0.2, wspace=0.28)
    finish(fig, "fig_large.pdf")



# ---------------------------------------------------------------- figures that replace the result tables
NAMES = {"vigil": "Vigil", "vigilb": "Vigil-B", "pandora": "Pandora+scan", "stable": "Stable+scan",
         "hyper": "Hypersistent+scan", "bloom": "Persistent+Bloom", "timeout": "Timeout table",
         "filter": "Filter+table", "onoff": "On-Off+scan", "cache": "SLRU/TinyLFU"}
SCH10 = ["vigil", "vigilb", "pandora", "stable", "hyper", "bloom", "timeout", "filter", "onoff", "cache"]


def legend10(fig, keys, ncol, y=1.0, fs=6.3):
    from matplotlib.lines import Line2D
    h = [Line2D([], [], **{k: v for k, v in thin(k2).items() if k not in ("label", "zorder", "alpha")}) for k2 in keys]
    fig.legend(h, [STY[k2]["label"] for k2 in keys], loc="upper center", ncol=ncol, frameon=False,
               bbox_to_anchor=(0.5, y), fontsize=fs, handlelength=2.2, columnspacing=0.9, handletextpad=0.3)


def dotplot(axs, vals, metrics, budgets, blabels, xlabels):
    """One panel per metric; a row per scheme; a marker per budget (filled: first, hollow: second),
    joined by a thin line. vals[(sch, metric, budget)]."""
    ys = list(range(len(SCH10)))[::-1]
    mk = ["o", "D"]
    for ax, met, xl in zip(axs, metrics, xlabels):
        for y, sch in zip(ys, SCH10):
            c = STY[sch]["color"]
            xs = [vals[(sch, met, b)] for b in budgets]
            ax.plot(xs, [y] * len(xs), color=c, lw=0.8, alpha=0.6, zorder=2)
            for i, (b, x) in enumerate(zip(budgets, xs)):
                ax.plot([x], [y], marker=mk[i], ms=3.4 if sch in ("vigil", "vigilb") else 2.9, color=c,
                        mfc=c if i == 0 else "white", mew=0.9, ls="none", zorder=3)
            if sch in ("vigil", "vigilb"):
                ax.axhspan(y - 0.45, y + 0.45, color="#fbe5d6", zorder=0, lw=0)
        ax.set_yticks(ys); ax.set_ylim(-0.6, len(ys) - 0.4); ax.grid(axis="y", visible=False)
        ax.set_xlim(-0.03, 1.03); ax.set_xticks([0, 0.5, 1]); ax.set_xticklabels(["0", "0.5", "1"])
        ax.set_xlabel(xl, labelpad=1.5)
    axs[0].set_yticklabels([NAMES[k] for k in SCH10], fontsize=6.2)
    for ax in axs[1:]:
        ax.tick_params(axis="y", labelleft=False)
    from matplotlib.lines import Line2D
    h = [Line2D([], [], marker=mk[i], color="#555555", mfc="#555555" if i == 0 else "white", ls="none", ms=3.2)
         for i in range(len(budgets))]
    return h, blabels


def google_vals(path, mems):
    """F1, recall on telemetry gaps and on abnormal ends per scheme from a google.py summary, with the
    timeout table, filter+table and the cache at their best variant by F1."""
    best = {}
    for line in open(path):
        d = dict(kv.split("=", 1) for kv in line.split() if "=" in kv)
        if "method" not in d:
            continue
        v = d["method"]; sch = v.split(":")[0]; m = int(d["mem"])
        if ":" in v and sch not in ("timeout", "filter", "cache"):
            sch = v  # capped variants kept apart
        f = float(d["f1"])
        if (sch, m) not in best or f > best[(sch, m)]["f1"]:
            best[(sch, m)] = dict(f1=f, gap=float(d["gap"]), abnormal=float(d["abnormal"]))
    return best


def google_pr(path, mems):
    """F1, recall and precision per scheme from a google.py summary (timeout table, filter+table and the cache
    at their best variant by F1; Vigil and Vigil-B with the cap kept apart)."""
    best = {}
    for line in open(path):
        d = dict(kv.split("=", 1) for kv in line.split() if "=" in kv)
        v = d["method"]; sch = v.split(":")[0]; m = int(d["mem"])
        if m not in mems:
            continue
        if ":" in v and sch not in ("timeout", "filter", "cache"):
            sch = v
        f = float(d["f1"])
        if (sch, m) not in best or f > best[(sch, m)]["f1"]:
            best[(sch, m)] = dict(f1=f, recall=float(d["recall"]), precision=float(d["precision"]))
    return best


def fig_google():
    """Sec. 7.3: the two-day cluster stream from 256 KB to 2 MB: F1 score and recall (log axes) and precision."""
    MS = [262144, 524288, 1048576, 2097152]
    b = google_pr(os.path.join(RES, "google", "summary.txt"), MS)
    LB = {262144: ".25", 524288: ".5", 1048576: "1", 2097152: "2"}
    KEYS = ["vigil", "vigilb", "stable", "pandora", "timeout", "cache", "onoff"]
    fig, axs = plt.subplots(1, 3, figsize=(242 * PT, 110 * PT))
    from matplotlib.ticker import FixedLocator as FL, NullFormatter
    for ax, (met, lab) in zip(axs, (("f1", "(a) $F_1$ score"), ("recall", "(b) Recall"), ("precision", "(c) Precision"))):
        for sch in KEYS[::-1]:
            ys = [b[(sch, m)][met] for m in MS]
            if met != "precision":
                ys = [y if y >= 0.02 else float("nan") for y in ys]
            ax.plot(MS, ys, **{k: v for k, v in thin(sch).items() if k != "label"})
        memaxis(ax, MS, LB); ax.tick_params(axis="x", labelsize=5.6)
        if met == "precision":
            ax.set_ylim(0.4, 1.04); ax.set_yticks([0.4, 0.6, 0.8, 1.0])
        else:
            ax.set_yscale("log"); ax.set_ylim(0.025, 1.05)
            ax.yaxis.set_major_locator(FL([0.03, 0.1, 0.3, 1])); ax.set_yticklabels(["0.03", "0.1", "0.3", "1"])
            ax.yaxis.set_minor_formatter(NullFormatter())
        ax.annotate(lab, xy=(0.5, 0), xycoords="axes fraction", xytext=(0, -13), textcoords="offset points", ha="center", va="top")
    legend10(fig, KEYS, 4, y=1.01, fs=5.9)
    fig.subplots_adjust(left=0.08, right=0.98, top=0.76, bottom=0.19, wspace=0.42)
    fig.savefig(os.path.join(OUT, "fig_google.pdf"))


def fig_firstrep():
    """App. (was the first/repeated table): recall of first and of repeated vanishes, base streams."""
    rows = R.load("acc.txt")
    vals = {}
    for met in ("recall_first", "recall_repeat"):
        t = R.scheme_table(rows, met)
        for sch in SCH10:
            for m in (262144, 1048576):
                v = [t[(s, m, sch)] for s in R.BASE if (s, m, sch) in t]
                vals[(sch, met, m)] = sum(v) / len(v)
    fig, axs = plt.subplots(1, 2, figsize=(242 * PT, 96 * PT))
    h, l = dotplot(axs, vals, ["recall_first", "recall_repeat"], [262144, 1048576], ["256 KB", "1 MB"],
                   ["(a) Recall, first vanishes", "(b) Recall, repeated vanishes"])
    fig.legend(h, l, loc="upper center", ncol=2, frameon=False, bbox_to_anchor=(0.62, 1.03), handletextpad=0.2)
    fig.subplots_adjust(left=0.27, right=0.97, top=0.87, bottom=0.245, wspace=0.1)
    finish(fig, "fig_firstrep.pdf")


def fig_perstream():
    """App. (was the two per-stream tables): F1 score on each stream from 50 KB to 4 MB, every scheme."""
    t1 = R.scheme_table(R.load("acc_kb50.txt")); t2 = R.scheme_table(R.load("acc.txt"))
    MS = [51200 * i for i in range(1, 7)] + [524288, 1048576, 2097152, 4194304]
    def val(s, m, sch):
        return (t1 if m <= 307200 else t2)[(s, m, sch)]
    titles = {"webdocs": "WebDocs", "github": "GitHub", "caida15": "CAIDA-15", "caida16": "CAIDA-16",
              "caida18": "CAIDA-18", "caida19": "CAIDA-19", "mawi19": "MAWI-19", "mawi25": "MAWI-25"}
    fig, axs = plt.subplots(2, 4, figsize=(506 * PT, 162 * PT))
    LB = {51200: "50K", 307200: "300K", 1048576: "1M", 4194304: "4M"}
    for i, (ax, s) in enumerate(zip(axs.flat, R.ALL)):
        for sch in SCH10[::-1]:
            ax.plot(MS, [val(s, m, sch) for m in MS], **{k: v for k, v in thin(sch).items() if k != "label"})
        memaxis(ax, MS, LB); ax.set_ylim(-0.03, 1.03)
        ax.annotate("(%s) %s" % ("abcdefgh"[i], titles[s]), xy=(0.5, 0), xycoords="axes fraction", xytext=(0, -13),
                    textcoords="offset points", ha="center", va="top")
        if i % 4 == 0:
            ax.set_ylabel("$F_1$ score")
    legend10(fig, SCH10, 5, y=1.0)
    fig.subplots_adjust(left=0.065, right=0.99, top=0.86, bottom=0.14, wspace=0.22, hspace=0.58)
    fig.savefig(os.path.join(OUT, "fig_perstream.pdf"))


def fig_mawiyears():
    """App. (was the MAWI-years table): F1 on four more years of MAWI, Vigil, Vigil-B and the best baseline."""
    t = R.scheme_table(R.load("acc_mawi_years.txt"))
    fig, axs = plt.subplots(1, 4, figsize=(242 * PT, 84 * PT), sharey=True)
    for i, (ax, (s, y)) in enumerate(zip(axs, [("mawi15", 2015), ("mawi17", 2017), ("mawi21", 2021), ("mawi23", 2023)])):
        ax.plot(MEMS, [max(t[(s, m, b)] for b in R.BASELINES) for m in MEMS], color="#555555", lw=1.0, ls="--",
                marker="o", mfc="none", ms=2.4, label="Best baseline")
        ax.plot(MEMS, [t[(s, m, "vigil")] for m in MEMS], **STY["vigil"])
        ax.plot(MEMS, [t[(s, m, "vigilb")] for m in MEMS], **STY["vigilb"])
        memaxis(ax, MEMS, {16384: "16KB", 262144: "256KB", 4194304: "4MB"}); ax.set_ylim(-0.03, 1.03)
        ax.tick_params(axis="x", labelsize=5.6)
        ax.annotate("(%s) %d" % ("abcd"[i], y), xy=(0.5, 0), xycoords="axes fraction", xytext=(0, -12),
                    textcoords="offset points", ha="center", va="top")
    axs[0].set_ylabel("$F_1$ score")
    h, l = axs[0].get_legend_handles_labels()
    fig.legend(h, l, loc="upper center", ncol=3, frameon=False, bbox_to_anchor=(0.55, 1.02), handlelength=2.2)
    fig.subplots_adjust(left=0.12, right=0.985, top=0.83, bottom=0.25, wspace=0.2)
    finish(fig, "fig_mawiyears.pdf")


def fig_googleweek():
    """App. (was the Google-week table): F1 on the week-long cluster stream against memory."""
    MS = [262144, 524288, 1048576, 2097152, 4194304]
    b = google_vals(os.path.join(RES, "google_week", "summary.txt"), MS)
    fig, ax = plt.subplots(1, 1, figsize=(242 * PT, 102 * PT))
    for sch in SCH10[::-1]:
        ax.plot(MS, [b[(sch, m)]["f1"] for m in MS], **{k: v for k, v in thin(sch).items() if k != "label"})
    memaxis(ax, MS, {262144: "256K", 524288: "512K", 1048576: "1M", 2097152: "2M", 4194304: "4M"})
    ax.set_ylim(-0.03, 1.03); ax.set_ylabel("$F_1$ score"); ax.set_xlabel("Memory", labelpad=1)
    from matplotlib.lines import Line2D
    keys = SCH10
    h = [Line2D([], [], **{k: v for k, v in thin(k2).items() if k not in ("label", "zorder", "alpha")}) for k2 in keys]
    l = [STY[k]["label"] for k in keys]
    fig.legend(h, l, loc="upper center", ncol=4, frameon=False, bbox_to_anchor=(0.5, 1.01), fontsize=6.0,
               handlelength=2.2, columnspacing=0.8, handletextpad=0.3)
    fig.subplots_adjust(left=0.12, right=0.98, top=0.7, bottom=0.22)
    fig.savefig(os.path.join(OUT, "fig_googleweek.pdf"))

if __name__ == "__main__":
    fns = {"large": fig_large, "obs": fig_obs, "model": fig_model, "acc": fig_acc, "abl": fig_abl, "robust": fig_robust, "robustbody": fig_robust_body, "tofino": fig_tofino, "tput": fig_tput, "google": fig_google, "firstrep": fig_firstrep,
           "perstream": fig_perstream, "mawiyears": fig_mawiyears, "googleweek": fig_googleweek}
    for f in FIGS:
        try:
            fns[f]()
            print("done", f)
        except Exception as e:  # report and go on: some results may not exist yet
            print("skip", f, type(e).__name__, e)
