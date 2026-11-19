#!/usr/bin/env python
"""X17a (rev1, M12): redraw 0.framework.pdf to match the paper's actual contract.

Fixes vs the old figure:
  1. Scoring features: THREE-DIMENSIONAL -> FOUR-DIMENSIONAL
     (time, topology, anomaly frequency, causal consistency).
  2. Fault-occurrence time is deterministically anchored BEFORE the LLM
     (anchor moves out of the LLM panel).
  3. 'Confidence' -> 'Self-Reported Confidence' (not calibrated).
  4. Output report fields drop 'Troubleshooting Steps' (not produced).
English labels (as in the original figure). Writes tex/0.framework.pdf + .png.
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Circle
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.abspath(os.path.join(HERE, os.pardir, os.pardir, os.pardir, "tex"))

C_PRE = "#dceef7"
C_CLU = "#d9ead3"
C_TOPO = "#d6ecea"
C_LLM = "#fde3cf"
EC = "#333333"
RED = "#b03a2e"


def panel(ax, xy, wh, color, num, title):
    x, y = xy
    w, h = wh
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.008",
                                fc=color, ec=EC, lw=1.4, transform=ax.transAxes))
    ax.add_patch(Circle((x + 0.022, y + h - 0.030), 0.016, transform=ax.transAxes,
                        fc="white", ec=EC, lw=1.2))
    ax.text(x + 0.022, y + h - 0.0305, num, transform=ax.transAxes, ha="center",
            va="center", fontsize=11, fontweight="bold")
    ax.text(x + w / 2, y + h - 0.030, title, transform=ax.transAxes, ha="center",
            va="center", fontsize=13, fontweight="bold")


def box(ax, cx, cy, w, h, text, fc="white", fs=8.2, tc=EC, lw=1.1, weight="normal"):
    ax.add_patch(FancyBboxPatch((cx - w / 2, cy - h / 2), w, h,
                                boxstyle="round,pad=0.004", transform=ax.transAxes,
                                fc=fc, ec=tc, lw=lw))
    ax.text(cx, cy, text, transform=ax.transAxes, ha="center", va="center",
            fontsize=fs, color=tc, fontweight=weight, linespacing=1.25)


def arrow(ax, p1, p2, color=EC, lw=2.0, ms=16, rad=0.0, ls="-"):
    ax.add_patch(FancyArrowPatch(p1, p2, transform=ax.transAxes, arrowstyle="-|>",
                                 mutation_scale=ms, color=color, lw=lw,
                                 connectionstyle=f"arc3,rad={rad}", linestyle=ls))


fig = plt.figure(figsize=(13.2, 7.2))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, 1)
ax.set_ylim(0, 1)
ax.axis("off")

PW, PH = 0.465, 0.44
P1 = (0.015, 0.525)
P2 = (0.520, 0.525)
P3 = (0.520, 0.035)
P4 = (0.015, 0.035)

panel(ax, P1, (PW, PH), C_PRE, "1", "DATA PREPROCESSING")
panel(ax, P2, (PW, PH), C_CLU, "2", "TEMPORAL CLUSTERING  (DBSCAN)")
panel(ax, P3, (PW, PH), C_TOPO, "3", "TOPOLOGICAL RCA")
panel(ax, P4, (PW, PH), C_LLM, "4", "LLM-ENHANCED SYNTHESIS")

# ---------------- Panel 1 ----------------
x, y = P1
box(ax, 0.085, y + 0.24, 0.125, 0.14, "Multivariate\ntime-series\nanomaly\ndetection",
    fs=7.6, weight="bold")
for i, t in enumerate(["Metric anomalies", "Log anomalies", "Trace anomalies"]):
    yy = y + 0.315 - i * 0.09
    box(ax, 0.28, yy, 0.17, 0.075, t, fs=8)
    arrow(ax, (0.15, yy), (0.193, yy), lw=1.4, ms=11)
for i, t in enumerate(["Filtering\nlow-frequency noise", "Data parsing\n(JSON / logs / traces)",
                       "Global dedup &\ntime-series sorting"]):
    yy = y + 0.315 - i * 0.09
    box(ax, 0.425, yy, 0.10, 0.075, t, fs=6.6)
    arrow(ax, (0.368, yy), (0.374, yy), lw=1.2, ms=9)
ax.text(0.2475, y + 0.045, "anomaly-attribute time-distribution records",
        transform=ax.transAxes, ha="center", fontsize=8, style="italic", color="#555555")

# ---------------- Panel 2 ----------------
x, y = P2
sx, sy, sw, sh = x + 0.04, y + 0.095, PW - 0.08, 0.225
ax.add_patch(FancyBboxPatch((sx, sy), sw, sh, boxstyle="round,pad=0.004",
                            transform=ax.transAxes, fc="white", ec="#888888", lw=1.0))
rng = np.random.default_rng(7)
clusters = [(rng.normal(0.25, 0.045, 22), rng.normal(0.33, 0.05, 22), "#4c90d9"),
            (rng.normal(0.55, 0.045, 20), rng.normal(0.62, 0.05, 20), "#5aa469"),
            (rng.normal(0.82, 0.035, 12), rng.normal(0.38, 0.04, 12), "#e08a3c")]
noise = (rng.uniform(0.05, 0.95, 14), rng.uniform(0.08, 0.9, 14))
for cx_, cy_, col in clusters:
    ax.scatter(sx + cx_ * sw, sy + cy_ * sh, s=14, c=col, ec="none",
               transform=ax.transAxes, zorder=3)
ax.scatter(sx + noise[0] * sw, sy + noise[1] * sh, s=9, c="#999999", ec="none",
           transform=ax.transAxes, zorder=2)
ax.text(sx + 0.03 * sw, sy + 0.90 * sh, "time threshold (eps)", transform=ax.transAxes,
        fontsize=7.5, color="#555555")
ax.annotate("", (sx + 0.30 * sw, sy + 0.82 * sh), (sx + 0.05 * sw, sy + 0.82 * sh),
            xycoords=ax.transAxes,
            arrowprops=dict(arrowstyle="->", color="#555555", lw=1.2))
for (cx_, _, _), lab in zip(clusters, ["fault event\ngroup A", "fault event\ngroup B",
                                       "fault event\ngroup C"]):
    ax.text(sx + float(np.mean(cx_)) * sw, sy + 1.06 * sh, lab, transform=ax.transAxes,
            ha="center", fontsize=7.2, color="#444444")
ax.text(sx + 0.985 * sw, sy + 0.04 * sh, "Time", transform=ax.transAxes, ha="right",
        fontsize=8, color="#555555")
ax.text(x + PW / 2, y + 0.048, "DBSCAN splits the raw window into anomaly clusters;\n"
        "isolated noise points are retained",
        transform=ax.transAxes, ha="center", fontsize=7.8, style="italic", color="#555555")

# ---------------- Panel 3 ----------------
x, y = P3
gx, gy, gw, gh = x + 0.025, y + 0.195, 0.235, 0.165
nodes = {"F1": (0.06, 0.75), "G1": (0.22, 0.85), "S1": (0.20, 0.55), "F2": (0.40, 0.80),
         "S2": (0.42, 0.50), "DB1": (0.62, 0.72), "S3": (0.60, 0.42), "G2": (0.78, 0.60),
         "DB2": (0.88, 0.35), "S4": (0.80, 0.15), "F3": (0.55, 0.12), "S5": (0.30, 0.18)}
edges = [("F1", "G1"), ("G1", "S1"), ("G1", "F2"), ("S1", "S2"), ("F2", "S2"),
         ("S2", "DB1"), ("S2", "S3"), ("DB1", "G2"), ("S3", "G2"), ("S3", "DB2"),
         ("G2", "DB2"), ("DB2", "S4"), ("S3", "F3"), ("F3", "S5"), ("S5", "S2")]
for a, b in edges:
    xa, ya = nodes[a]
    xb, yb = nodes[b]
    ax.plot([gx + xa * gw, gx + xb * gw], [gy + ya * gh, gy + yb * gh], "-",
            color="#9aa5b1", lw=1.1, transform=ax.transAxes, zorder=1)
path = ["F1", "G1", "S1", "S2", "S3", "DB2"]
for a, b in zip(path, path[1:]):
    xa, ya = nodes[a]
    xb, yb = nodes[b]
    ax.plot([gx + xa * gw, gx + xb * gw], [gy + ya * gh, gy + yb * gh], "--",
            color="#d62728", lw=1.8, transform=ax.transAxes, zorder=2)
for name, (nx, ny) in nodes.items():
    col = "#d62728" if name in path else "#4c6a92"
    ax.add_patch(Circle((gx + nx * gw, gy + ny * gh), 0.0075, transform=ax.transAxes,
                        fc=col, ec="white", lw=0.8, zorder=3))
ax.text(gx + gw / 2, gy + gh + 0.012, "global system topology graph",
        transform=ax.transAxes, fontsize=7.8, ha="center", weight="bold", color="#444444")
ax.text(x + 0.365, y + 0.200, "fault propagation path (evidence)",
        transform=ax.transAxes, fontsize=7.2, ha="center", color="#d62728")
# right-top: anchor + candidate
box(ax, x + 0.365, y + 0.335, 0.155, 0.075, "top-ranked root-cause\ncandidate (scorer)",
    fc="white", fs=7.2, weight="bold")
ax.text(x + 0.365, y + 0.262, "deterministic fault-time anchor\n(no LLM involvement)",
        transform=ax.transAxes, ha="center", fontsize=7.6, style="italic", color=RED)
# four-dimensional features, 2x2
fx1, fx2 = x + 0.065, x + 0.185
fy1, fy2 = y + 0.115, y + 0.045
ax.text(x + 0.125, y + 0.172, "FOUR-DIMENSIONAL\nFEATURES", transform=ax.transAxes,
        ha="center", va="center", fontsize=7.6, fontweight="bold", color="#444444",
        linespacing=1.2)
box(ax, fx1, fy1, 0.105, 0.055, "\u2460 time\nevidence", fs=6.8)
box(ax, fx2, fy1, 0.105, 0.055, "\u2461 topology\nevidence", fs=6.8)
box(ax, fx1, fy2, 0.105, 0.055, "\u2462 anomaly\nfrequency", fs=6.8)
box(ax, fx2, fy2, 0.105, 0.055, "\u2463 causal\nconsistency", fs=6.8)
box(ax, x + 0.360, y + 0.080, 0.125, 0.115, "weighted\nscoring\nmodel", fc="#fff3cd",
    fs=7.6, weight="bold")
for yy in (fy1, fy2):
    arrow(ax, (fx2 + 0.055, yy), (x + 0.360 - 0.064, y + 0.080 + (yy - y - 0.080) * 0.3),
          lw=1.1, ms=9)
box(ax, x + 0.360, y + 0.024, 0.125, 0.042, "suspicion ranking", fs=7.0)
arrow(ax, (x + 0.360, y + 0.080 - 0.060), (x + 0.360, y + 0.024 + 0.024), lw=1.2, ms=10)

# ---------------- Panel 4 ----------------
x, y = P4
box(ax, x + 0.085, y + 0.270, 0.135, 0.175,
    "Structured prompt:\n- top component (scorer)\n- anchored fault time\n- ranked evidence",
    fc="white", fs=7.0)
box(ax, x + 0.270, y + 0.270, 0.115, 0.175, "LARGE LANGUAGE\nMODEL\n(constrained to\nsystem fault\nvocabulary)",
    fc="#ffe599", fs=7.2, weight="bold")
arrow(ax, (x + 0.153, y + 0.270), (x + 0.211, y + 0.270))
outs = [("Fault-type decision\n(closed vocabulary)", y + 0.365),
        ("Explanation /\npropagation narrative", y + 0.270),
        ("Self-reported\nconfidence (not calibrated)", y + 0.165)]
for t, yy in outs:
    box(ax, x + 0.415, yy, 0.12, 0.078, t, fs=6.8)
arrow(ax, (x + 0.328, y + 0.270), (x + 0.354, y + 0.270))
rx, ry, rw, rh = x + 0.030, y + 0.030, 0.21, 0.140
ax.add_patch(FancyBboxPatch((rx, ry), rw, rh, boxstyle="round,pad=0.004",
                            transform=ax.transAxes, fc="white", ec=EC, lw=1.2))
ax.text(rx + 0.012, ry + rh - 0.028, "Root-cause report", transform=ax.transAxes,
        fontsize=7.6, fontweight="bold")
for i, t in enumerate(["Fault Type: <closed vocabulary>", "Root Cause Entity: <top-ranked>",
                       "Confidence: <self-reported>", "Fault Time: <deterministic anchor>"]):
    ax.text(rx + 0.012, ry + rh - 0.058 - i * 0.0235, t, transform=ax.transAxes,
            fontsize=6.5, color="#444444", family="monospace")
arrow(ax, (x + 0.385, y + 0.165 - 0.042), (rx + rw + 0.004, ry + rh * 0.55),
      rad=0.12, lw=1.4)
ax.text(rx + rw + 0.018, ry + 0.052, "fields exactly as produced -\nno free-form troubleshooting steps",
        transform=ax.transAxes, ha="left", fontsize=6.9, style="italic", color=RED)

# ---------------- inter-panel arrows ----------------
arrow(ax, (P1[0] + PW + 0.002, P1[1] + 0.20), (P2[0] - 0.004, P2[1] + 0.20),
      color="#4a7ebb", lw=3.0, ms=22)
arrow(ax, (P2[0] + 0.22, P2[1] - 0.006), (P3[0] + 0.22, P3[1] + PH + 0.006),
      color="#5aa469", lw=3.0, ms=22)
arrow(ax, (P3[0] - 0.004, P3[1] + 0.20), (P4[0] + PW + 0.004, P4[1] + 0.20),
      color="#e69138", lw=3.0, ms=22)

out = os.path.join(TEX, "0.framework")
fig.savefig(out + ".pdf", bbox_inches="tight", dpi=300)
fig.savefig(out + ".png", bbox_inches="tight", dpi=150)
print("written:", out + ".pdf", out + ".png")
