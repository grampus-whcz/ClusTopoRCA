import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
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

DS = ["Bank", "Telecom", "M1", "M2"]
CPU_LOAD = [0.012, 0.018, 0.039, 0.037]
CPU_PROMPT = [1.064, 0.686, 2.993, 2.952]
CPU_CAUSAL = [2.554, 1.967, 3.584, 3.886]

LAT = {
    "Qwen3-8B":     [32.5, 18.8, 16.4, 17.2],
    "Qwen3-14B":    [36.4, 22.1, 28.4, 28.4],
    "GPT-OSS-20B":  [18.3, 11.5, 9.6, 13.2],
}
C8, C14, C20 = "#BBD9E4", "#FEF8DB", "#FFDBE1"
H8, H14, H20 = "///", "...", "xxx"

fig = plt.figure(figsize=(6.6, 5.0))
gs = fig.add_gridspec(2, 2, height_ratios=[1.0, 1.05], hspace=0.55, wspace=0.32)

# ---------------- (a) CPU-side stages ----------------
ax = fig.add_subplot(gs[0, 0])
x = np.arange(len(DS))
w = 0.26
ax.bar(x - w, CPU_LOAD, w, color="#FFFFFF", edgecolor="black", linewidth=0.6, hatch="", label="load, cluster, score")
ax.bar(x, CPU_PROMPT, w, color=C8, edgecolor="black", linewidth=0.6, hatch="///", label="prompt assembly")
ax.bar(x + w, CPU_CAUSAL, w, color="#C0E8C0", edgecolor="black", linewidth=0.6, hatch="xxx", label="causal graph")
ax.set_xticks(x); ax.set_xticklabels(DS)
ax.set_ylabel("CPU time (s)")
ax.set_title("(a) CPU-side stages", loc="left")
ax.set_ylim(0, 7.2)
ax.legend(frameon=False, loc="upper left", handlelength=1.6, borderaxespad=0.1)
ax.spines[["top", "right"]].set_visible(False)

# ---------------- (b) end-to-end latency ----------------
ax = fig.add_subplot(gs[0, 1])
w = 0.26
series = [("GPT-OSS-20B", LAT["GPT-OSS-20B"], C8, H8),
          ("Qwen3-14B", LAT["Qwen3-14B"], C14, H14),
          ("Qwen3-8B", LAT["Qwen3-8B"], C20, H20)]
for i, (name, vals, col, hh) in enumerate(series):
    ax.bar(x + (i - 1) * w, vals, w, color=col, edgecolor="black", linewidth=0.6, hatch=hh, label=name)
ax.set_xticks(x); ax.set_xticklabels(DS)
ax.set_ylabel("latency (s)")
ax.set_title("(b) end-to-end latency", loc="left")
ax.set_ylim(0, 50)
ax.legend(frameon=False, loc="upper right", ncol=1, handlelength=1.6, borderaxespad=0.1)
ax.spines[["top", "right"]].set_visible(False)

# ---------------- (c) token budget ----------------
ax = fig.add_subplot(gs[1, :])
rows = [("RCA-agent", 179e3, 268e3, C8, H8),
        ("FoA", 40e3, 44e3, C14, H14),
        ("mABC", 26e3, 44e3, "#C0E8C0", "xxx"),
        ("ours", 1.1e3, 1.1e3, C20, H20)]
for i, (name, lo, hi, col, hh) in enumerate(rows):
    ax.barh(i, hi, height=0.55, color=col, edgecolor="black", linewidth=0.6, hatch=hh)
    if hi != lo:
        ax.plot([lo, hi], [i, i], color="black", lw=1.0, solid_capstyle="butt")
        ax.text(hi * 1.35, i, f"{lo/1e3:.0f}–{hi/1e3:.0f}K", va="center", fontsize=6.6)
    else:
        ax.text(hi * 1.35, i, "1.1K", va="center", fontsize=6.6)
ax.set_yticks(range(len(rows)))
ax.set_yticklabels([r[0] for r in rows])
ax.set_xscale("log")
ax.set_xlim(5e2, 1e7)
ax.set_xlabel("tokens per query (log scale)")
ax.set_title("(c) token budget", loc="left")
ax.invert_yaxis()
ax.spines[["top", "right"]].set_visible(False)

fig.savefig("/root/shared-nvme/work/agent/OpenRCA/tex/0.stage_cost.pdf",
            bbox_inches="tight", pad_inches=0.02)
print("written")
