"""Draw the report and slide figures from the stored result files.

    python final_report/make_figures.py

Figures that already exist in nbiot_ntn_qlearning/figs (geometry, elevation, delay CDF, failure
breakdown, convergence, sensitivity) are copied unchanged; the others are drawn here. No simulation
is run, except one traffic draw and the closed-form link-budget and detection curves.
"""
import os
import shutil
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.join(os.path.dirname(HERE), "nbiot_ntn_qlearning")
sys.path.insert(0, SIM)
from src.channel import detection_probability, outdoor_snr_db  # noqa: E402
from src.config_loader import load_config  # noqa: E402
from src.plots import INK, STYLE, plt  # noqa: E402
from src.stats import LABELS, ci95  # noqa: E402

RES, OUT = os.path.join(SIM, "results"), os.path.join(HERE, "figs")
plt.rcParams.update({"font.size": 9, "axes.labelsize": 9, "legend.fontsize": 8, "xtick.labelsize": 8,
                     "ytick.labelsize": 8, "lines.linewidth": 1.5, "lines.markersize": 5,
                     "axes.spines.top": False, "axes.spines.right": False})
W = 5.4
PSD = "Served within 10 s, $P_s^{\\leq D}$ [%]"
cfg = load_config()


def save(fig, name):
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(OUT, f"{name}.{ext}"))
    plt.close(fig)
    print("saved", name)


def link_and_detection():
    fig, ax = plt.subplots(1, 2, figsize=(W + 0.6, 2.4))
    el = np.linspace(10, 90, 161)
    re_km = 6371.0
    for h, c, ls in ((600.0, INK, "--"), (577.0, STYLE["Proposed"][0], "-")):
        e = np.radians(el)
        d = np.sqrt((re_km + h) ** 2 - (re_km * np.cos(e)) ** 2) - re_km * np.sin(e)
        ax[0].plot(el, outdoor_snr_db(d, el, h, cfg), color=c, ls=ls, label=f"{h:.0f} km orbit")
    ax[0].plot([30, 90], [-3.14, 4.93], "o", mfc="white", mec=INK, label="published values (600 km)")
    ax[0].set(xlabel="Elevation [deg]", ylabel="Outdoor uplink SNR [dB]", xlim=(8, 93), ylim=(-11, 9.5))
    ax[0].legend(loc="upper left", fontsize=7)
    snr = np.linspace(-20, 12, 400)
    for n, ls, c in ((8, "-", "#9ec1ee"), (32, "-", "#2a78d6"), (128, "-", "#123f78")):
        ax[1].plot(snr, detection_probability(snr, n, cfg), color=c, ls=ls, label=f"{n} repetitions")
    ax[1].plot(snr, detection_probability(snr, 32, cfg, "gnss_free"), color="#2a78d6", ls="--",
               label="32 rep., GNSS-free")
    ax[1].set(xlabel="Preamble SNR [dB]", ylabel="Detection probability $P_d$", ylim=(0, 1.42),
              yticks=[0, .2, .4, .6, .8, 1])
    ax[1].legend(loc="upper left", fontsize=7, ncol=2, columnspacing=0.8, handlelength=1.6)
    for a, t in zip(ax, "ab"):
        a.text(-0.16, 1.03, f"({t})", transform=a.transAxes)
    fig.tight_layout()
    save(fig, "link_detection")


def traffic():
    rng = np.random.default_rng(1)
    dur, n = 430.0, 1000
    reg = rng.uniform(0, dur, 700)
    burst = 206 + 10 * rng.beta(3, 4, 300)
    bins = np.arange(0, dur + 5, 5)
    a, _ = np.histogram(reg, bins)
    b, _ = np.histogram(burst, bins)
    fig, ax = plt.subplots(figsize=(W, 1.9))
    ax.bar(bins[:-1], a, 4.4, align="edge", color="#9b9a94", label="periodic reports (70 %)")
    ax.bar(bins[:-1], b, 4.4, bottom=a, align="edge", color="#e34948", label="alarm burst (30 %)")
    ax.set(xlabel="Time within the pass [s]", ylabel="New requests per 5 s", xlim=(0, dur))
    ax.grid(axis="x", visible=False)
    ax.legend(loc="upper left")
    save(fig, "traffic")


SHORT = {"Proposed": "Proposed (warm start)", "Proposed_Cold": "Proposed (cold start)",
         "Abl_LumpedReward": "Ablation: lumped reward", "Abl_NoCause": "Ablation: no cause info",
         "B1_FixedTerrestrial": "B1: fixed terrestrial", "B2_StaticNTN": "B2: static NTN-aware",
         "B3_TerrestrialFrozen": "B3: terrestrial-trained Q", "B4_Heuristic": "B4: heuristic",
         "B5_BestFixed": "B5: best fixed (genie)"}


def main_results():
    m = pd.read_csv(os.path.join(RES, "metrics.csv"))
    order = ["Proposed_Cold", "B1_FixedTerrestrial", "Abl_LumpedReward", "Abl_NoCause", "B2_StaticNTN",
             "Proposed", "B3_TerrestrialFrozen", "B4_Heuristic", "B5_BestFixed"]
    fig, ax = plt.subplots(1, 2, figsize=(W + 0.8, 2.7), sharey=True)
    for i, p in enumerate(order):
        for a, col, k in ((ax[0], "p_s_deadline", 100), (ax[1], "airtime_per_success_ms", 1e-3)):
            mu, h = ci95(m.loc[m.policy == p, col] * k)
            c = STYLE["Proposed"][0] if p == "Proposed" else "#8d8c86"
            a.barh(i, mu, 0.62, color=c)
            a.errorbar(mu, i, xerr=h, color=INK, capsize=2, lw=0.9)
            a.text(mu + h + (1.2 if k == 100 else 0.06), i, f"{mu:.1f}" if k == 100 else f"{mu:.2f}",
                   va="center", fontsize=7.5)
    ax[0].set_yticks(range(len(order)), [SHORT[p] for p in order])
    ax[0].set(xlabel=PSD, xlim=(0, 90))
    ax[1].set(xlabel="Preamble airtime per served meter [s]", xlim=(0, 4.3))
    for a in ax:
        a.grid(axis="y", visible=False)
    fig.tight_layout()
    save(fig, "main_results")


def pareto():
    b = pd.read_csv(os.path.join(RES, "b5_search.csv"))
    g = b.groupby("action")[["airtime_per_success_ms", "p_s_deadline"]].mean()
    x, y = g.airtime_per_success_ms / 1e3, g.p_s_deadline * 100
    fig, ax = plt.subplots(figsize=(W, 2.9))
    ax.scatter(x, y, s=14, color="#b9b8b2", label="60 fixed configurations", zorder=2)
    fx, fy, best = [], [], -1
    for i in np.argsort(x.values):
        if y.iloc[i] > best:
            best = y.iloc[i]
            fx.append(x.iloc[i])
            fy.append(best)
    ax.step(fx + [x.max()], fy + [best], where="post", color=INK, lw=0.9, ls="--",
            label="Pareto frontier of the fixed configurations")
    m = pd.read_csv(os.path.join(RES, "metrics.csv"))
    m = m[m.seed.isin(b.seed.unique())].groupby("policy")[["airtime_per_success_ms", "p_s_deadline"]].mean()
    off = {"Proposed": (5, 7), "B2_StaticNTN": (5, -11), "B3_TerrestrialFrozen": (-16, 7),
           "B4_Heuristic": (-18, 2), "B5_BestFixed": (4, 5)}
    for p, o in off.items():
        c, mk, _ = STYLE[p]
        px, py = m.airtime_per_success_ms[p] / 1e3, m.p_s_deadline[p] * 100
        ax.scatter(px, py, s=46, color=c, marker=mk, edgecolor="white", lw=0.6, zorder=4)
        ax.annotate("Proposed" if p == "Proposed" else p[:2], (px, py), textcoords="offset points",
                    xytext=o, fontsize=8, ha="left")
    ax.set(xlabel="Preamble airtime per served meter [s]", ylabel=PSD, ylim=(10, 84))
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2)
    save(fig, "pareto")


def pretraining():
    h = pd.read_csv(os.path.join(RES, "pretrain_history.csv"))
    h = h[h.variant == "Proposed"].reset_index(drop=True)
    fig, ax = plt.subplots(2, 1, figsize=(W, 2.9), sharex=True, height_ratios=[2, 1])
    x = h["pass"] + 1
    ax[0].scatter(x, h.p_s_deadline * 100, s=9, color="#b9b8b2", label="single pre-training pass")
    ax[0].plot(x, h.p_s_deadline.rolling(20).mean() * 100, color=STYLE["Proposed"][0],
               label="20-pass moving average")
    ax[0].set_ylabel("$P_s^{\\leq D}$ [%]")
    ax[0].set_ylim(0, 118)
    ax[0].legend(loc="upper left", ncol=2)
    ax[1].plot(x, h.eps, color=INK)
    ax[1].set(xlabel="Pre-training pass", ylabel="Exploration $\\varepsilon$", ylim=(0, 1.05))
    fig.align_ylabels()
    fig.tight_layout()
    save(fig, "pretraining")


def per_pass():
    m = pd.read_csv(os.path.join(RES, "metrics.csv"))
    g = m.groupby(["policy", "pass_idx", "peak_elev_deg"]).p_s_deadline.mean().reset_index()
    fig, ax = plt.subplots(figsize=(W, 2.5))
    for p in ("B5_BestFixed", "B4_Heuristic", "Proposed", "B2_StaticNTN"):
        s = g[g.policy == p].sort_values("peak_elev_deg")
        c, mk, ls = STYLE[p]
        ax.plot(range(1, 15), s.p_s_deadline * 100, color=c, marker=mk, ls=ls, label=SHORT[p])
    ax.set_xticks(range(1, 15), [f"{e:.0f}°" for e in s.peak_elev_deg])
    ax.set(xlabel="Test pass, ordered by peak elevation", ylabel=PSD, ylim=(40, 105))
    ax.legend(loc="upper left", ncol=2)
    save(fig, "per_pass")


def load():
    s = pd.concat([pd.read_csv(os.path.join(RES, "sensitivity.csv")),
                   pd.read_csv(os.path.join(HERE, "data", "extra_b3_sweep.csv"))])
    s = s[s.experiment == "load_x_coupling"]
    g = s.groupby(["policy", "n_devices"]).p_s_deadline.mean().unstack() * 100
    fig, ax = plt.subplots(figsize=(W, 2.7))
    for p in ("Proposed", "B2_StaticNTN", "B3_TerrestrialFrozen", "B4_Heuristic", "B5_BestFixed"):
        c, mk, ls = STYLE[p]
        ax.plot(range(4), g.loc[p], color=c, marker=mk, ls=ls, label=SHORT[p], zorder=3 if p == "Proposed" else 2,
                lw=2.2 if p == "Proposed" else 1.4)
    ax.set_xticks(range(4), ["200", "1000\n(nominal)", "3000", "5000"])
    ax.set(xlabel="Meters per pass $N$", ylabel=PSD, ylim=(0, 70))
    ax.legend(loc="upper right")
    save(fig, "load")
    print(g.round(1))


if __name__ == "__main__":
    for f in (link_and_detection, traffic, main_results, pareto, pretraining, per_pass, load):
        f()
    for n in ("fig1_geometry", "fig2_success_vs_elevation", "fig3_delay_cdf", "fig4_failure_breakdown",
              "fig5_convergence", "fig6_sensitivity"):
        for ext in ("pdf", "png"):
            shutil.copy(os.path.join(SIM, "figs", f"{n}.{ext}"), OUT)
