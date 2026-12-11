"""Figures for the worm-brain experiment, drawn as dark-field specimen plates. No prices appear in any of them.

    python worm/make_worm_figures.py        # after worm/run_worm.py

Reads docs/worm_results.json and results_worm/worm_run.npz; writes docs/img/worm_*.png and docs/img/worm_brain.gif.
"""
import io
import json
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import to_rgba  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Rectangle  # noqa: E402
from mpl_toolkits.mplot3d.art3d import Poly3DCollection  # noqa: E402
from PIL import Image  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMG = os.path.join(ROOT, "docs", "img")
RES = json.load(open(os.path.join(ROOT, "docs", "worm_results.json")))
RUN = np.load(os.path.join(ROOT, "results_worm", "worm_run.npz"))

VOID, FINE, CHAMBER = "#06070d", "#0f1324", "#1b2242"
GLOW, CYAN, MAGENTA, AMBER = "#c6ff3d", "#4de8ff", "#ff4fd8", "#ffb547"
INK, INK2, INK3 = "#eef2ff", "#9aa6cf", "#5d6893"
LABEL, LABEL_INK = "#e9e4d6", "#1a1a1a"
MONO, POSTER = "DejaVu Sans Mono", "Anton"
DPI = 150
plt.rcParams.update({"font.family": MONO, "text.color": INK, "font.size": 8.5, "text.parse_math": False})


# ------------------------------------------------------------------ plate furniture
def chamber(bg, w, h):
    """A hemocytometer counting grid: fine lines, triple-ruled squares."""
    for x in np.arange(0, w + 0.01, 0.125):
        bg.axvline(x, color=FINE, lw=0.35, zorder=0)
    for y in np.arange(0, h + 0.01, 0.125):
        bg.axhline(y, color=FINE, lw=0.35, zorder=0)
    for x in np.arange(0, w + 0.01, 1.0):
        for d in (-0.03, 0, 0.03):
            bg.axvline(x + d, color=CHAMBER, lw=0.5, zorder=0)
    for y in np.arange(0, h + 0.01, 1.0):
        for d in (-0.03, 0, 0.03):
            bg.axhline(y + d, color=CHAMBER, lw=0.5, zorder=0)


def plate(w, h, no, title, sub, note, specimen="C. ELEGANS"):
    fig = plt.figure(figsize=(w, h), facecolor=VOID)
    bg = fig.add_axes([0, 0, 1, 1], zorder=-10)
    bg.set_xlim(0, w)
    bg.set_ylim(0, h)
    bg.set_axis_off()
    chamber(bg, w, h)
    bg.add_patch(FancyBboxPatch((0.15, 0.15), w - 0.3, h - 0.3, boxstyle="round,pad=0,rounding_size=0.18",
                                fc="none", ec=INK3, lw=1.0))
    bg.text(0.42, h - 0.38, title, fontsize=15, family=POSTER, color=GLOW, va="top")
    bg.text(0.42, h - 0.86, sub, fontsize=7.2, color=INK2, va="top", linespacing=1.5)
    # frosted slide label, bottom right
    lw_, lh = 2.75, 0.78
    x0, y0 = w - 0.3 - lw_, 0.3
    bg.add_patch(Rectangle((x0, y0), lw_, lh, fc=LABEL, ec="none", alpha=0.94))
    bg.add_patch(Rectangle((x0, y0), 0.16, lh, fc=GLOW, ec="none"))
    bg.text(x0 + 0.28, y0 + lh - 0.15, f"SPECIMEN {no:02d}  ·  {specimen}", fontsize=7.2, color=LABEL_INK, va="top",
            weight="bold")
    bg.text(x0 + 0.28, y0 + lh - 0.38, "STAIN: V / MA SPREAD", fontsize=6.6, color=LABEL_INK, va="top")
    bg.text(x0 + 0.28, y0 + lh - 0.58, "Y. LATIF  ·  PRINCETON  ·  2026", fontsize=6.0, color="#555", va="top")
    bg.text(0.42, 0.42, note, fontsize=6.0, color=INK3, va="center")
    return fig, bg


def ax3d(fig, rect, elev=18, azim=-62):
    ax = fig.add_axes(rect, projection="3d", computed_zorder=False)
    ax.set_proj_type("ortho")
    ax.view_init(elev=elev, azim=azim)
    ax.set_facecolor((0, 0, 0, 0))
    for a in (ax.xaxis, ax.yaxis, ax.zaxis):
        a.set_pane_color((1, 1, 1, 0.0))
        a.line.set_color(INK3)
        a.line.set_linewidth(0.7)
        a._axinfo["grid"].update(color=(0.36, 0.41, 0.58, 0.35), linewidth=0.4)
        a._axinfo["tick"].update(inward_factor=0.0, outward_factor=0.3)
    ax.tick_params(colors=INK2, labelsize=6.4, pad=1)
    return ax


def save(fig, name):
    fig.savefig(os.path.join(IMG, name), dpi=DPI, facecolor=VOID)
    plt.close(fig)
    print("wrote docs/img/" + name)


def roles():
    n = len(RUN["positions"])
    c = np.array([GLOW] * n, dtype=object)
    c[RUN["motor"]] = MAGENTA
    c[RUN["sensory"]] = CYAN          # sensory-motor neurons shown as sensory
    return c


# ------------------------------------------------------------------ 1. the brain, live
def brain_frame(fig, ax, k, act, spin):
    P = RUN["positions"]
    # long axis first, in the model's own coordinates (the model worm lies curved); girth exaggerated 2x
    X, Y, Z = P[:, 1], P[:, 0] * 2, P[:, 2]
    ax.cla()
    ax.set_axis_off()
    ax.set_xlim(-330, 430)
    ax.set_ylim(-80, 80)
    ax.set_zlim(-80, 75)
    ax.set_box_aspect((7.6, 1.6, 1.55), zoom=1.25)
    ax.view_init(elev=8 + 16 * np.sin(spin), azim=-90 + 30 * np.sin(spin * 0.5))
    pre, post, w = RUN["pre"], RUN["post"], RUN["w"]
    top = np.argsort(w)[-550:]
    a = act[k]
    for e in top:
        i, j = pre[e], post[e]
        s = (0.015 if abs(X[i] - X[j]) > 150 else 0.06) + 0.3 * min(1.0, (a[i] + a[j]) / 2)
        ax.plot([X[i], X[j]], [Y[i], Y[j]], [Z[i], Z[j]], color=to_rgba(INK2, s), lw=0.35)
    col = roles()
    for glow, size in ((0.10, 90), (0.25, 30), (1.0, 6)):
        ax.scatter(X, Y, Z, s=size * (0.25 + 1.6 * a), c=[to_rgba(c, glow * (0.25 + 0.75 * v)) for c, v in zip(col, a)],
                   depthshade=False, edgecolors="none")


def hero_gif():
    full = RUN["activity"]
    act = np.abs(full - full.mean(0))
    act = act / (np.percentile(act, 98, axis=0) + 1e-9)
    act = np.clip(act, 0, 1)
    dates, sign = RUN["activity_dates"], RUN["position_sign"]
    w, h = 9.0, 3.6
    frames = []
    for k in range(len(act)):
        fig = plt.figure(figsize=(w, h), facecolor=VOID)
        bg = fig.add_axes([0, 0, 1, 1], zorder=-10)
        bg.set_xlim(0, w)
        bg.set_ylim(0, h)
        bg.set_axis_off()
        chamber(bg, w, h)
        ax = fig.add_axes([-0.2, -0.42, 1.4, 1.6], projection="3d", computed_zorder=False)
        ax.set_proj_type("ortho")
        ax.set_facecolor((0, 0, 0, 0))
        brain_frame(fig, ax, k, act, k / len(act) * 2 * np.pi)
        bg.text(0.3, h - 0.3, "BRAIN ZOO · SPECIMEN 01: A WORM TRADES VISA VS MASTERCARD", fontsize=12,
                family=POSTER, color=GLOW, va="top")
        bg.text(0.3, h - 0.68, f"300 real neurons at their real positions  ·  session {k + 1:02d}/{len(act)}  ·  "
                f"{dates[k]}", fontsize=6.8, color=INK2, va="top")
        side = "LONG V / SHORT MA" if sign[k] > 0 else "SHORT V / LONG MA"
        bg.text(w - 0.3, h - 0.3, side, fontsize=10, family=POSTER, color=AMBER, va="top", ha="right")
        for i, (lab, c) in enumerate((("sensory: market goes in", CYAN), ("interneuron", GLOW),
                                      ("motor: trade comes out", MAGENTA))):
            bg.scatter([0.4 + i * 1.9], [0.32], s=22, color=c)
            bg.text(0.52 + i * 1.9, 0.32, lab, fontsize=6.6, color=INK2, va="center")
        bg.text(w - 0.3, 0.32, "head on the left  ·  girth exaggerated 2x", fontsize=6.2, color=INK3, va="center",
                ha="right")
        buf = io.BytesIO()
        fig.savefig(buf, dpi=100, facecolor=VOID)
        plt.close(fig)
        frames.append(Image.open(buf).convert("RGB"))
        if k == 30:
            frames[-1].save(os.path.join(IMG, "worm_brain_still.png"))
    pal = frames[30].quantize(colors=96, method=Image.Quantize.MEDIANCUT)
    q = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in frames]
    q[0].save(os.path.join(IMG, "worm_brain.gif"), save_all=True, append_images=q[1:], duration=110, loop=0,
              optimize=True)
    print("wrote docs/img/worm_brain.gif and worm_brain_still.png")


# ------------------------------------------------------------------ 2. worm vs 1,200 null brains
def vs_nulls():
    groups = [("configuration", "REWIRED", CYAN), ("random", "RANDOM", MAGENTA), ("roles", "ROLES SHUFFLED", AMBER)]
    real = RES["worm"]["ic"]
    nb = RES["no_brain"]["ic"]
    fig, bg = plate(10, 5.0, 2, "THE WORM VS 1,200 FAKE BRAINS",
                    "Out-of-sample information coefficient (correlation of prediction with the next-day V/MA spread "
                    f"move), {RES['first_test_day'][:4]}-{RES['last_test_day'][:4]}, "
                    f"{RES['test_sessions']:,} sessions.\nEach curtain is one family of null brains; the green plane is "
                    f"the real worm. It is beaten by {100 - RES['nulls']['configuration']['real_pctile_ic']:.1f}% of "
                    "degree-matched rewirings.",
                    "Results from worm/run_worm.py (docs/worm_results.json). No prices are shown.")
    ax = ax3d(fig, [0.05, 0.03, 0.62, 0.78], elev=22, azim=-58)
    bins = np.linspace(0.035, 0.075, 33)
    for gi, (g, lab, c) in enumerate(groups):
        v = RUN[f"{g}_ic"]
        hst, _ = np.histogram(v, bins)
        hst = hst / hst.max()
        xs = (bins[:-1] + bins[1:]) / 2
        verts = [(xs[0], gi, 0)] + [(x, gi, z) for x, z in zip(xs, hst)] + [(xs[-1], gi, 0)]
        pc = Poly3DCollection([verts], facecolor=to_rgba(c, 0.22), edgecolor=to_rgba(c, 0.95), linewidths=1.0)
        ax.add_collection3d(pc)
        ax.text(0.0345, gi, 0.08, lab, fontsize=5.6, color=c, ha="right")
    Y, Z = np.meshgrid([-0.4, 2.4], [0, 1.2])
    ax.plot_surface(np.full_like(Y, real), Y, Z, color=GLOW, alpha=0.16, shade=False)
    ax.plot([real] * 5, [-0.4, 2.4, 2.4, -0.4, -0.4], [0, 0, 1.2, 1.2, 0], color=GLOW, lw=1.4)
    ax.text(real, -0.4, 1.3, "REAL WORM", fontsize=7, color=GLOW, ha="center", family=POSTER)
    ax.plot([nb, nb], [-0.4, 2.4], [0, 0], color=INK, lw=1.2, ls=(0, (2, 2)))
    ax.text(nb, -0.4, 0.12, "no brain", fontsize=6, color=INK, ha="center")
    ax.set_xlim(0.035, 0.075)
    ax.set_ylim(-0.6, 2.6)
    ax.set_zlim(0, 1.35)
    ax.set_xticks([0.04, 0.05, 0.06, 0.07], ["0.04", "0.05", "0.06", "0.07"])
    ax.set_yticks([])
    ax.set_zticks([])
    ax.set_box_aspect((2.4, 1.1, 0.75))
    x0, y = 6.85, 3.55
    bg.text(x0, y, "REAL WORM BEATS ... OF EACH FAMILY", fontsize=7.0, color=GLOW)
    rows = [("rewired, same degrees", "configuration", CYAN), ("random wiring", "random", MAGENTA),
            ("real wiring, roles shuffled", "roles", AMBER)]
    bg.text(x0 + 2.05, y - 0.27, "IC", fontsize=6.4, color=INK3)
    bg.text(x0 + 2.55, y - 0.27, "NET SR", fontsize=6.4, color=INK3)
    for k, (lab, g, c) in enumerate(rows):
        yy = y - 0.52 - k * 0.26
        bg.text(x0, yy, lab, fontsize=6.4, color=c)
        bg.text(x0 + 2.05, yy, f"{RES['nulls'][g]['real_pctile_ic']:.1f}%", fontsize=6.6, color=INK)
        bg.text(x0 + 2.55, yy, f"{RES['nulls'][g]['real_pctile_sharpe_net']:.0f}%", fontsize=6.6, color=INK)
    wv = RES["worm"]
    bg.text(x0, 2.12, "THE REAL WORM", fontsize=7.0, color=GLOW)
    for k, (a, b) in enumerate([("IC", f"{wv['ic']:.3f}  (t {wv['ic_t_stat']:.1f})"),
                                ("Sharpe, gross", f"{wv['sharpe_gross']:.2f}"),
                                ("Sharpe, net 2bp/leg", f"{wv['sharpe_net']:.2f}"),
                                ("no-brain net Sharpe", f"{RES['no_brain']['sharpe_net']:.2f}")]):
        bg.text(x0, 1.86 - k * 0.2, a, fontsize=6.4, color=INK2)
        bg.text(x0 + 1.75, 1.86 - k * 0.2, b, fontsize=6.6, color=INK)
    save(fig, "worm_vs_nulls.png")


# ------------------------------------------------------------------ 3. growing up
def growing_up():
    st = RES["stages"]
    fig, bg = plate(10, 4.9, 3, "THE OLDER THE WORM, THE WORSE IT TRADES",
                    "The same experiment on the brain at eight ages (Witvliet et al. 2021), each against 100 "
                    "degree-matched rewirings of itself. Column = 5th-95th\npercentile of the rewired brains' IC; "
                    "green bead = the real brain. A newborn's wiring is ordinary; an adult's is worse than almost "
                    "every rewiring.",
                    "Exploratory: one run, settings fixed in advance, trend noticed after the fact.")
    ax = ax3d(fig, [0.0, 0.04, 0.66, 0.8], elev=20, azim=-64)
    for i, s in enumerate(st):
        lo, md, hi = s["null_ic"]["5"], s["null_ic"]["50"], s["null_ic"]["95"]
        v = [(i + dx, dy, z) for z in (lo, hi) for dy in (0, 0.5) for dx in (0, 0.5)]
        f = [[v[0], v[1], v[3], v[2]], [v[4], v[5], v[7], v[6]], [v[0], v[1], v[5], v[4]],
             [v[2], v[3], v[7], v[6]], [v[0], v[2], v[6], v[4]], [v[1], v[3], v[7], v[5]]]
        pc = Poly3DCollection(f, facecolor=to_rgba(CYAN, 0.10), edgecolor=to_rgba(CYAN, 0.8), linewidths=0.7)
        ax.add_collection3d(pc)
        ax.plot([i, i + 0.5], [0.25, 0.25], [md, md], color=CYAN, lw=1.2)
        r = s["real"]["ic"]
        ax.scatter([i + 0.25], [0.25], [r], s=55, color=GLOW, depthshade=False, zorder=10)
        ax.scatter([i + 0.25], [0.25], [r], s=240, color=to_rgba(GLOW, 0.2), depthshade=False, edgecolors="none")
    ax.set_xticks(np.arange(len(st)) + 0.25, [f"{s['stage']}\n{s['hours']}h" for s in st], fontsize=6)
    ax.set_yticks([])
    ax.set_zlim(0.035, 0.07)
    ax.set_zticks([0.04, 0.05, 0.06, 0.07], ["0.04", "0.05", "0.06", "0.07"])
    ax.set_xlim(-0.3, len(st))
    ax.set_ylim(-0.4, 0.9)
    ax.set_box_aspect((2.6, 0.5, 1.0))
    x0, y = 6.9, 3.55
    bg.text(x0, y, "REAL BRAIN BEATS ... OF ITS REWIRINGS", fontsize=7.0, color=GLOW)
    bg.text(x0 + 1.55, y - 0.25, "IC", fontsize=6.2, color=INK3)
    bg.text(x0 + 2.1, y - 0.25, "NEURONS", fontsize=6.2, color=INK3)
    for k, s in enumerate(st):
        yy = y - 0.48 - k * 0.225
        p = s["real_pctile_ic"]
        bg.text(x0, yy, f"{s['stage']} {s['hours']}h", fontsize=6.4, color=INK2)
        bg.text(x0 + 1.55, yy, f"{p:.0f}%", fontsize=6.6, color=GLOW if p >= 25 else MAGENTA)
        bg.text(x0 + 2.1, yy, f"{s['neurons']}", fontsize=6.4, color=INK2)
    save(fig, "worm_growing_up.png")


# ------------------------------------------------------------------ 4. three species
def species():
    sp = RES["species"]
    label = {"worm": "WORM\n300 neurons", "fly": "FRUIT FLY LARVA\n2,952 neurons", "human": "HUMAN\n414 brain regions"}
    fig, bg = plate(10, 5.0, 4, "WORM VS FLY VS HUMAN: DOES THE WIRING MATTER?",
                    "How each real brain ranks against 200 rewired copies (same connections per node, cyan) and 200 random "
                    "graphs (magenta)\nof itself, by out-of-sample IC. 50% = no better than a fake; 95% = the usual bar "
                    "for evidence. Human = MRI regions, not neurons.",
                    "Same market, inputs, readout model, dates and costs for every brain. Exploratory.",
                    specimen="THREE SPECIES")
    ax = ax3d(fig, [0.03, 0.03, 0.62, 0.8], elev=20, azim=-60)
    for i, s in enumerate(sp):
        for j, (fam, c) in enumerate((("rewired", CYAN), ("random", MAGENTA))):
            h = max(s[fam]["real_pctile_ic"], 0.8)
            x0 = i * 1.7 + j * 0.62
            v = [(x0 + dx, dy, z) for z in (0, h) for dy in (0, 0.5) for dx in (0, 0.5)]
            f = [[v[0], v[1], v[3], v[2]], [v[4], v[5], v[7], v[6]], [v[0], v[1], v[5], v[4]],
                 [v[2], v[3], v[7], v[6]], [v[0], v[2], v[6], v[4]], [v[1], v[3], v[7], v[5]]]
            pc = Poly3DCollection(f, linewidths=0.8)
            pc.set_facecolor([to_rgba(c, a) for a in (0.1, 0.4, 0.25, 0.18, 0.18, 0.3)])
            pc.set_edgecolor(to_rgba(c, 0.95))
            ax.add_collection3d(pc)
            pv = s[fam]["real_pctile_ic"]
            ax.text(x0 + 0.25, 0.25, h + 6, f"{pv:.0f}%" if pv >= 1 else f"{pv:.1f}%", ha="center", fontsize=8,
                    color=c, family=POSTER)
    for z, c, lab in ((50, INK2, "coin flip"), (95, GLOW, "evidence bar")):
        X, Y = np.meshgrid([-0.3, len(sp) * 1.7], [-0.2, 0.7])
        ax.plot_surface(X, Y, np.full_like(X, z, dtype=float), color=c, alpha=0.08, shade=False)
        ax.plot([-0.3, len(sp) * 1.7], [-0.2, -0.2], [z, z], color=c, lw=0.9, ls=(0, (3, 2)))
        ax.text(len(sp) * 1.7 + 0.1, -0.2, z, lab, fontsize=6, color=c)
    ax.set_xticks([i * 1.7 + 0.55 for i in range(len(sp))], [label[s["key"]] for s in sp], fontsize=5.8)
    ax.set_yticks([])
    ax.set_zlim(0, 105)
    ax.set_zticks([0, 25, 50, 75, 100], ["0%", "25%", "50%", "75%", "100%"])
    ax.set_xlim(-0.3, len(sp) * 1.7)
    ax.set_ylim(-0.2, 0.7)
    ax.set_box_aspect((2.4, 0.45, 1.05))
    x0, y = 6.8, 3.6
    bg.text(x0, y, "THE REAL BRAINS", fontsize=6.8, color=GLOW)
    bg.text(x0 + 1.25, y - 0.25, "IC", fontsize=6.0, color=INK3)
    bg.text(x0 + 1.95, y - 0.25, "NET SR", fontsize=6.0, color=INK3)
    for k, s in enumerate(sp):
        yy = y - 0.5 - k * 0.24
        bg.text(x0, yy, s["key"], fontsize=6.6, color=INK)
        bg.text(x0 + 1.25, yy, f"{s['real']['ic']:.3f}", fontsize=6.6, color=INK)
        bg.text(x0 + 1.95, yy, f"{s['real']['sharpe_net']:.2f}", fontsize=6.6, color=INK)
    hr = RES["human_rules"]
    y2 = y - 0.5 - len(sp) * 0.24 - 0.25
    bg.text(x0, y2, "A HUMAN MIND, NO BRAIN MODEL", fontsize=6.8, color=AMBER)
    for k, (nm, key) in enumerate((("bet on reversion", "reversion"), ("bet on trend", "momentum"))):
        yy = y2 - 0.26 - k * 0.22
        bg.text(x0, yy, nm, fontsize=6.3, color=INK2)
        bg.text(x0 + 1.25, yy, f"{hr[key]['ic']:.3f}", fontsize=6.4, color=INK)
        bg.text(x0 + 1.95, yy, f"{hr[key]['sharpe_net']:.2f}", fontsize=6.4, color=INK)
    bg.text(x0, y2 - 0.75, "IC levels are not comparable across species", fontsize=5.8, color=INK3)
    bg.text(x0, y2 - 0.92, "(different sizes); the ranks are.", fontsize=5.8, color=INK3)
    save(fig, "worm_species.png")

if __name__ == "__main__":
    os.makedirs(IMG, exist_ok=True)
    vs_nulls()
    growing_up()
    species()
    hero_gif()
