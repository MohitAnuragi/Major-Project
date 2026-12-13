"""Draw the three result charts of the final presentation from the stored result files."""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.join(os.path.dirname(HERE), "nbiot_ntn_qlearning")
sys.path.insert(0, SIM)
from src.plots import plt  # noqa: E402
from src.stats import ci95  # noqa: E402

RES, OUT = os.path.join(SIM, "results"), os.path.join(HERE, "slides")
NAVY, GREY, INK = "#1f3864", "#a9a8a2", "#222222"
plt.rcParams.update({"font.family": "Times New Roman", "mathtext.fontset": "stix", "font.size": 22,
                     "axes.labelsize": 22, "xtick.labelsize": 20, "ytick.labelsize": 22, "legend.fontsize": 20,
                     "axes.spines.top": False, "axes.spines.right": False, "savefig.dpi": 200, "lines.linewidth": 3})
NAMES = {"B1_FixedTerrestrial": "B1 Fixed terrestrial", "B2_StaticNTN": "B2 Static NTN-aware",
         "Proposed": "Proposed", "B3_TerrestrialFrozen": "B3 Terrestrial-trained Q",
         "B4_Heuristic": "B4 Heuristic", "B5_BestFixed": "B5 Best fixed"}
m = pd.read_csv(os.path.join(RES, "metrics.csv"))


def nominal():
    fig, ax = plt.subplots(1, 2, figsize=(17.4, 5.2), sharey=True)
    for i, p in enumerate(NAMES):
        for a, col, k, f in ((ax[0], "p_s_deadline", 100, "{:.1f}"), (ax[1], "airtime_per_success_ms", 1e-3, "{:.2f}")):
            mu, h = ci95(m.loc[m.policy == p, col] * k)
            a.barh(i, mu, 0.64, color=NAVY if p == "Proposed" else GREY)
            a.errorbar(mu, i, xerr=h, color=INK, capsize=5, lw=1.6)
            a.text(mu + h + (1.2 if k == 100 else 0.06), i, f.format(mu), va="center",
                   weight="bold" if p == "Proposed" else "normal")
    ax[0].set_yticks(range(6), NAMES.values())
    ax[0].set(xlabel="Meters served within 10 s [%]", xlim=(0, 92))
    ax[1].set(xlabel="Preamble airtime per served meter [s]", xlim=(0, 4.3))
    for a in ax:
        a.grid(False)
        a.tick_params(axis="y", length=0)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "nominal.png"))


def tradeoff():
    b = pd.read_csv(os.path.join(RES, "b5_search.csv"))
    g = b.groupby("action")[["airtime_per_success_ms", "p_s_deadline"]].mean()
    fig, ax = plt.subplots(figsize=(11.2, 7.6))
    ax.scatter(g.airtime_per_success_ms / 1e3, g.p_s_deadline * 100, s=70, color="#c9c8c2", label="60 fixed settings")
    q = m[m.seed.isin(b.seed.unique())].groupby("policy")[["airtime_per_success_ms", "p_s_deadline"]].mean()
    for p, o in {"Proposed": (-30, 20), "B2_StaticNTN": (12, -26), "B3_TerrestrialFrozen": (-40, 12),
                 "B4_Heuristic": (-42, 8), "B5_BestFixed": (8, 12)}.items():
        x, y = q.airtime_per_success_ms[p] / 1e3, q.p_s_deadline[p] * 100
        me = p == "Proposed"
        ax.scatter(x, y, s=260 if me else 150, color=NAVY if me else "#d9772b", marker="o" if me else "D",
                   edgecolor="white", zorder=4)
        ax.annotate("Proposed" if me else p[:2], (x, y), textcoords="offset points", xytext=o,
                    weight="bold", color=INK)
    ax.set(xlabel="Preamble airtime per served meter [s]", ylabel="Served within 10 s [%]", ylim=(10, 86))
    ax.grid(alpha=0.3)
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 0.98), frameon=False)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "tradeoff.png"))


def load():
    s = pd.concat([pd.read_csv(os.path.join(RES, "sensitivity.csv")),
                   pd.read_csv(os.path.join(HERE, "data", "extra_b3_sweep.csv"))])
    s = s[s.experiment == "load_x_coupling"]
    g = s.groupby(["policy", "n_devices"]).p_s_deadline.mean().unstack() * 100
    fig, ax = plt.subplots(figsize=(11.2, 7.6))
    for p, c, mk, ls in (("B5_BestFixed", "#2e7d32", "s", "-"), ("B4_Heuristic", "#b0567f", "^", "--"),
                         ("B3_TerrestrialFrozen", "#d9772b", "D", "-."), ("B2_StaticNTN", "#777777", "v", ":"),
                         ("Proposed", NAVY, "o", "-")):
        ax.plot(range(4), g.loc[p], color=c, marker=mk, ls=ls, ms=11, lw=5 if p == "Proposed" else 2.6, label=NAMES[p])
    ax.set_xticks(range(4), ["200", "1000\n(nominal)", "3000", "5000"])
    ax.set(xlabel="Meters per satellite pass", ylabel="Served within 10 s [%]", ylim=(0, 70))
    ax.grid(alpha=0.3)
    ax.legend(loc="upper right")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "load.png"))


if __name__ == "__main__":
    nominal()
    tradeoff()
    load()
