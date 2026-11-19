#!/usr/bin/env python
"""X16/M11: regenerate 0.stage_cost.pdf strictly from measured data.

Panel (a): CPU-side stage medians per dataset (stage_cost_bench.json, n=30/ds).
Panel (b): per-query total latency per dataset -- mean with median/p95 whiskers,
           plus same-condition single-call LLM benchmarks (n=6 each).
Panel (c): token budget; 'ours' bar from token_usage_sample.json (per-dataset
           886-1310, pooled mean 1058). Baseline token ranges are literature
           values (NOT same-condition) and are labeled as such in the caption.
Old hardcoded figure backed up to 0.stage_cost.pdf.bak_20261118.
"""
import json
import os
import shutil

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman", "DejaVu Serif"],
    "font.size": 8,
    "axes.labelsize": 8,
    "axes.titlesize": 8.5,
    "xtick.labelsize": 7.5,
    "ytick.labelsize": 7.5,
    "legend.fontsize": 6.8,
    "axes.linewidth": 0.7,
    "hatch.linewidth": 0.6,
    "pdf.fonttype": 42,
})

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS = os.path.abspath(os.path.join(HERE, os.pardir))
TEX = os.path.abspath(os.path.join(RESULTS, os.pardir, os.pardir, "tex"))
OUT = os.path.join(TEX, "0.stage_cost.pdf")

bench = json.load(open(os.path.join(RESULTS, "stage_cost_bench.json")))
tok = json.load(open(os.path.join(RESULTS, "token_usage_sample.json")))

DS = ["Bank", "Telecom", "Market-1", "Market-2"]
SHORT = ["Bank", "Telecom", "M1", "M2"]

cpu_load, cpu_prompt, cpu_causal = [], [], []
tot_mean, tot_med, tot_p95 = [], [], []
for ds in DS:
    recs = bench["stages"][ds]
    load = np.array([r["load"] + r["dbscan"] + r["score"] for r in recs])
    prompt = np.array([r["prompt"] for r in recs])
    causal = np.array([r["causal"] for r in recs])
    total = load + prompt + causal
    cpu_load.append(np.median(load))
    cpu_prompt.append(np.median(prompt))
    cpu_causal.append(np.median(causal))
    tot_mean.append(total.mean())
    tot_med.append(np.median(total))
    tot_p95.append(np.percentile(total, 95))

lat8 = bench["llm"]["gpt-oss8k"]["lat"]
lat14 = bench["llm"]["qwen3-14b-8k"]["lat"]

fig = plt.figure(figsize=(6.6, 5.0))
gs = fig.add_gridspec(2, 2, height_ratios=[1.0, 1.05], hspace=0.55, wspace=0.32)

# ---------------- (a) CPU-side stages ----------------
ax = fig.add_subplot(gs[0, 0])
x = np.arange(len(DS))
w = 0.26
ax.bar(x - w, cpu_load, w, color="#FFFFFF", edgecolor="black", linewidth=0.6,
       label="load, cluster, score")
ax.bar(x, cpu_prompt, w, color="#BBD9E4", edgecolor="black", linewidth=0.6,
       hatch="///", label="prompt assembly")
ax.bar(x + w, cpu_causal, w, color="#C0E8C0", edgecolor="black", linewidth=0.6,
       hatch="xxx", label="causal stage (LLM)")
ax.set_xticks(x)
ax.set_xticklabels(SHORT)
ax.set_ylabel("CPU time (s), median")
ax.set_title("(a) CPU-side stages", loc="left")
ax.set_ylim(0, 7.2)
ax.legend(frameon=False, loc="upper left", handlelength=1.6, borderaxespad=0.1)
ax.spines[["top", "right"]].set_visible(False)

# ---------------- (b) per-query latency ----------------
ax = fig.add_subplot(gs[0, 1])
bars = ax.bar(x, tot_mean, 0.45, color="#FEF8DB", edgecolor="black", linewidth=0.6,
              hatch="...", label="per-query total (mean)")
ax.errorbar(x, tot_med,
            yerr=[np.zeros(len(DS)), np.array(tot_p95) - np.array(tot_med)],
            fmt="none", ecolor="black", elinewidth=1.0, capsize=3,
            label="median to p95 whisker")
ax.axhline(np.mean(lat14), color="#888888", ls="--", lw=1.0)
ax.text(3.45, np.mean(lat14) + 0.6, f"Qwen3-14B single call\n{np.mean(lat14):.1f}s (n=6)",
        fontsize=6.4, ha="right", color="#555555")
ax.axhline(np.mean(lat8), color="#aaaaaa", ls=":", lw=1.0)
ax.text(3.45, np.mean(lat8) + 0.6, f"GPT-OSS-8B single call {np.mean(lat8):.1f}s (n=6)",
        fontsize=6.4, ha="right", color="#777777")
ax.set_xticks(x)
ax.set_xticklabels(SHORT)
ax.set_ylabel("latency (s)")
ax.set_title("(b) per-query latency (n=30/dataset)", loc="left")
ax.set_ylim(0, 34)
ax.legend(frameon=False, loc="center left", handlelength=1.6, borderaxespad=0.1)
ax.spines[["top", "right"]].set_visible(False)
ax.text(0.99, -0.30, "conc=1 throughput 0.182 query/s (independent run)",
        transform=ax.transAxes, ha="right", fontsize=6.2, color="#777777")

# ---------------- (c) token budget ----------------
ax = fig.add_subplot(gs[1, :])
rows = [("RCA-agent*", 179e3, 268e3, "#BBD9E4", "///"),
        ("FoA*", 40e3, 44e3, "#FEF8DB", "..."),
        ("mABC*", 26e3, 44e3, "#C0E8C0", "xxx"),
        ("ours (per dataset)", 886, 1310, "#FFDBE1", "xxx")]
for i, (name, lo, hi, col, hh) in enumerate(rows):
    ax.barh(i, hi, height=0.55, color=col, edgecolor="black", linewidth=0.6, hatch=hh)
    ax.plot([lo, hi], [i, i], color="black", lw=1.0, solid_capstyle="butt")
    lab = f"{lo/1e3:.1f}-{hi/1e3:.1f}K" if hi < 1e4 else f"{lo/1e3:.0f}-{hi/1e3:.0f}K"
    ax.text(hi * 1.35, i, lab, va="center", fontsize=6.6)
sums = {ds: v[0] + v[1] for ds, v in tok.items()}
print("per-dataset total tokens:", {k: round(v) for k, v in sums.items()},
      "pooled mean:", round(np.mean(list(sums.values()))))
ax.set_yticks(range(len(rows)))
ax.set_yticklabels([r[0] for r in rows])
ax.set_xscale("log")
ax.set_xlim(5e2, 1e7)
ax.set_xlabel("tokens per query (log scale)")
ax.set_title("(c) token budget", loc="left")
ax.invert_yaxis()
ax.spines[["top", "right"]].set_visible(False)
ax.text(0.99, -0.42, "* literature values, not same-condition measurements",
        transform=ax.transAxes, ha="right", fontsize=6.2, color="#777777")

bak = OUT + ".bak_20261118"
if not os.path.exists(bak):
    shutil.copy2(OUT, bak)
fig.savefig(OUT, bbox_inches="tight", pad_inches=0.02)
fig.savefig(OUT.replace(".pdf", ".png"), bbox_inches="tight", pad_inches=0.02, dpi=150)
print("written", OUT)
