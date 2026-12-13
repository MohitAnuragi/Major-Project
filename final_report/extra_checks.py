"""Supplementary checks made while preparing the final report (after the main campaign).

    python final_report/extra_checks.py              # pass-level tests only (seconds)
    python final_report/extra_checks.py --simulate   # also re-run the two extra sweeps (~7 min, 11 workers)

1. Pass-level tests: the ten seeds of one pass share the same geometry, so the 14 pass means, not the
   140 runs, are treated as independent. Writes data/pass_level_tests.csv.
2. B3 (terrestrial-trained table) in the load x coupling-loss sweep, which the main campaign omitted.
   Writes data/extra_b3_sweep.csv.
3. Exhaustive search over the 60 fixed actions at N = 3000 and 5000 (mean coupling loss 0 dB), i.e. a
   genie tuned for the heavy load instead of the nominal one. Writes data/extra_b5_retuned.csv.
Traffic seeds, passes and stored Q-tables are those of the main campaign, so all pairs match.
"""
import os
import sys

import numpy as np
import pandas as pd
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.join(os.path.dirname(HERE), "nbiot_ntn_qlearning")
DATA = os.path.join(HERE, "data")
sys.path.insert(0, SIM)
KEY = ["n_devices", "coupling_loss_mean_db", "pass_idx", "seed"]


def pass_level():
    from src.stats import holm
    m = pd.read_csv(os.path.join(SIM, "results", "metrics.csv"))
    rows = []
    for col in ("p_s_deadline", "airtime_per_success_ms", "p_drop"):
        g = m.groupby(["pass_idx", "policy"])[col].mean().unstack()
        block = []
        for pol in [c for c in g.columns if c != "Proposed"]:
            d = g["Proposed"] - g[pol]
            h = stats.t.ppf(0.975, len(d) - 1) * d.std(ddof=1) / np.sqrt(len(d))
            block.append({"metric": col, "vs": pol, "n_passes": len(d), "mean_diff": d.mean(), "ci_lo": d.mean() - h,
                          "ci_hi": d.mean() + h, "p_wilcoxon": stats.wilcoxon(d).pvalue})
        for r, a in zip(block, holm([r["p_wilcoxon"] for r in block])):
            rows.append({**r, "p_holm": a})
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(DATA, "pass_level_tests.csv"), index=False)
    print(out.round(4).to_string(index=False))


def simulate():
    from src.config_loader import load_config, resolve_path
    from src.experiment import _passes, _pool_map
    from src.mdp import RACH_MDP
    cfg = load_config()
    path, qdir = resolve_path("config/default.yaml"), resolve_path("results/qtables")
    ids = [int(round(x)) for x in np.linspace(0, len(_passes(cfg, "test")) - 1, int(cfg["sweep_passes"]))]
    nw = max(1, (os.cpu_count() or 2) - 1)

    def tasks(exp, pol, overrides, n, **kw):
        return [{"policy": pol, "pass_idx": pi, "seed": sd, "tag": 2, "experiment": exp, "n_devices": n,
                 "overrides": overrides, **kw} for pi in ids for sd in cfg["sweep_seeds"]]

    t = [x for n in cfg["device_sweep"] for mu in cfg["coupling_loss_sweep_db"]
         for x in tasks("load_x_coupling", "B3_TerrestrialFrozen", {"coupling_loss_mean_db": mu}, n)]
    t += tasks("regime_gnss_free", "B3_TerrestrialFrozen", {"detection_regime": "gnss_free"}, 1000)
    pd.DataFrame([r[0] for r in _pool_map(t, path, qdir, nw, "B3 sweep")]).to_csv(
        os.path.join(DATA, "extra_b3_sweep.csv"), index=False)
    t = [x for n in (3000, 5000) for act in RACH_MDP(cfg).actions
         for x in tasks("b5_retuned", "Fixed_search", {"coupling_loss_mean_db": 0.0}, n, fixed_action=act)]
    pd.DataFrame([r[0] for r in _pool_map(t, path, qdir, nw, "B5 re-tuned")]).to_csv(
        os.path.join(DATA, "extra_b5_retuned.csv"), index=False)


def summarise():
    s = pd.read_csv(os.path.join(SIM, "results", "sensitivity.csv"))
    b3 = pd.read_csv(os.path.join(DATA, "extra_b3_sweep.csv"))
    a = pd.concat([s, b3])
    p = a[a.experiment == "load_x_coupling"].pivot_table(index=KEY, columns="policy", values="p_s_deadline")
    print("\nProposed - B3, pooled over coupling loss [pp]")
    for n, g in p.groupby(level=0):
        d = g["Proposed"] - g["B3_TerrestrialFrozen"]
        print(f"  N={n}: {100 * d.mean():+.2f}  p={stats.wilcoxon(d).pvalue:.1e}")
    r = pd.read_csv(os.path.join(DATA, "extra_b5_retuned.csv"))
    print("Proposed - best fixed action re-tuned at N, mean coupling loss 0 dB [pp]")
    for n, g in r.groupby("n_devices"):
        best = g.groupby("action").p_s_deadline.mean().idxmax()
        q = g[g.action == best].set_index(["pass_idx", "seed"]).p_s_deadline
        d = p.loc[(n, 0.0)]["Proposed"] - q
        print(f"  N={n}: best {best}  {100 * d.mean():+.2f}  p={stats.wilcoxon(d).pvalue:.1e}")


if __name__ == "__main__":
    if "--simulate" in sys.argv:
        simulate()
    pass_level()
    summarise()
