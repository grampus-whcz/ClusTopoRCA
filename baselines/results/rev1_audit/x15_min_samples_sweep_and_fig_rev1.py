#!/usr/bin/env python
"""X15 (rev1, M10/M12): min_samples sweep + hyperparameter figure regeneration.

Part A: min_samples sweep {2,3,5,8} at eps=60 (default num) -> results/min_samples_sweep.csv
Part B: tex/make_hyperparameter.py regenerates 0.hyperparameter.pdf strictly
        from results/{eps_sweep,min_samples_sweep,num_sweep}.csv (3 panels,
        hit@1 per dataset, default parameter marked).
Part C: verification table (max |delta hit@1| per panel/dataset + approximate
        changed-query counts) -> results/rev1_audit/x15_figure_verification.csv
"""
import os
import sys
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
BASELINES = os.path.abspath(os.path.join(HERE, os.pardir, os.pardir))
sys.path.insert(0, BASELINES)

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import offline_scorer as osf     # noqa: E402
import openrca_data as od        # noqa: E402

RESULTS = os.path.join(BASELINES, "results")
AUDIT = os.path.join(RESULTS, "rev1_audit")
TEX = os.path.abspath(os.path.join(BASELINES, os.pardir, "tex"))
MS_GRID = [2, 3, 5, 8]
DEFAULT_MS = osf.DBSCAN_MIN_SAMPLES
FIG = os.path.join(TEX, "0.hyperparameter.pdf")


def sweep_min_samples():
    rows = []
    for ds in ["Bank", "Telecom", "Market-1", "Market-2"]:
        records = od.load_records(ds)
        queries = od.load_queries(ds)
        inventory = od.candidate_inventory(ds)
        ranks = {m: [] for m in MS_GRID}
        for idx in range(len(records)):
            ws, we = od.parse_window(queries.iloc[idx]["instruction"])
            gt = records.iloc[idx]["component"]
            anomalies = osf.LOADERS[ds](ws, we)
            for m in MS_GRID:
                res = osf.rank_candidates(ds, ws, we, inventory,
                                          anomalies=anomalies, min_samples=m)
                try:
                    ranks[m].append(res["ranked_entities"].index(gt) + 1)
                except ValueError:
                    ranks[m].append(None)
        n = len(records)
        for m in MS_GRID:
            rr = ranks[m]
            hits1 = sum(1 for r in rr if r == 1)
            hits3 = sum(1 for r in rr if r is not None and r <= 3)
            hits5 = sum(1 for r in rr if r is not None and r <= 5)
            mrr = float(np.mean([1.0 / r if r else 0.0 for r in rr]))
            rows.append({"dataset": ds, "min_samples": m, "n": n,
                         "hit@1": round(hits1 / n, 4), "hit@3": round(hits3 / n, 4),
                         "hit@5": round(hits5 / n, 4), "MRR": round(mrr, 4)})
        print(f"[{ds}] min_samples sweep done", flush=True)
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(RESULTS, "min_samples_sweep.csv"), index=False)
    return df


def make_figure():
    eps = pd.read_csv(os.path.join(RESULTS, "eps_sweep.csv"))
    ms = pd.read_csv(os.path.join(RESULTS, "min_samples_sweep.csv"))
    num = pd.read_csv(os.path.join(RESULTS, "num_sweep.csv"))
    panels = [(r"$\epsilon (seconds)$", eps, "eps", 60),
              (r"$\mathtt{min\_samples}$", ms, "min_samples", 3),
              (r"$\mathtt{window\_num}$ (minutes)", num, "num", None)]
    datasets = ["Bank", "Telecom", "Market-1", "Market-2"]
    markers = {"Bank": "o", "Telecom": "s", "Market-1": "^", "Market-2": "D"}
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.8), sharey=True)
    for ax, (title, df, xcol, default) in zip(axes, panels):
        for ds in datasets:
            g = df[df["dataset"] == ds].sort_values(xcol)
            ax.plot(g[xcol], g["hit@1"], marker=markers[ds], label=ds)
        if default is not None:
            ax.axvline(default, color="gray", ls="--", lw=1)
        ax.set_xlabel(title)
        ax.grid(alpha=0.3)
    axes[0].set_ylabel("component hit@1")
    axes[0].legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG)
    fig.savefig(FIG.replace(".pdf", ".png"), dpi=200)
    print("figure written:", FIG, flush=True)


def verify():
    out = []
    for fname, xcol, default in [("eps_sweep.csv", "eps", 60),
                                 ("min_samples_sweep.csv", "min_samples", 3),
                                 ("num_sweep.csv", "num", None)]:
        df = pd.read_csv(os.path.join(RESULTS, fname))
        for ds, g in df.groupby("dataset"):
            base = g[g[xcol] == default]["hit@1"]
            base = float(base.iloc[0]) if len(base) else float(g.sort_values(xcol)["hit@1"].iloc[0])
            deltas = (g["hit@1"] - base).abs()
            out.append({"panel": xcol, "dataset": ds, "n": int(g["n"].iloc[0]),
                        "default": default, "hit@1_default": round(base, 4),
                        "max_abs_delta": round(float(deltas.max()), 4),
                        "max_delta_points": int(round(float(deltas.max()) * g["n"].iloc[0])),
                        "range": f"{g['hit@1'].min():.4f}-{g['hit@1'].max():.4f}"})
    vdf = pd.DataFrame(out)
    vdf.to_csv(os.path.join(AUDIT, "x15_figure_verification.csv"), index=False)
    print(vdf.to_string(index=False), flush=True)


if __name__ == "__main__":
    t0 = time.time()
    sweep_min_samples()
    make_figure()
    verify()
    print(f"done {time.time()-t0:.0f}s", flush=True)
