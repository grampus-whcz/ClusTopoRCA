#!/usr/bin/env python
"""X11 (rev1, M7): offline statistics upgrade -- exact McNemar + Holm + non-inferiority.

No new LLM calls. Sources:
  - x7_paired_stats.csv          (clean-ablation discordant counts, X7)
  - x8_circa_combo_summary.csv   (CIRCA combo discordant counts, X8)
  - x9_llm_select_summary.csv    (LLM-selected discordant counts, X9)
  - e2e_circa_combo_qwen3_8b.jsonl / e2e_llm_select_Bank_qwen3_8b.jsonl
                                 (per-query records; b/c recomputed and
                                  cross-checked against the summaries)

Methods:
  * Exact two-sided McNemar: p = min(1, 2*BinomCDF(min(b,c); b+c, 1/2)).
  * Holm-Bonferroni correction within each family (per dataset).
  * Paired difference CI (conditional exact): d = (c-b)/N;
    with n_D=b+c, theta=c/n_D, Clopper-Pearson CI on theta transformed as
    d = n_D/N*(2*theta-1).
  * Non-inferiority at margin delta=0.05 (hit@1 points): variant non-inferior
    to Full iff lower bound of the paired CI > -delta.
Outputs: rev1_audit/x11_exact_stats.csv (+ printed report).
"""
import json
import os

import numpy as np
import pandas as pd
from scipy.stats import binom, beta

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS = os.path.abspath(os.path.join(HERE, os.pardir))
AUDIT = HERE

N_DS = {"Bank": 136, "Telecom": 51, "Market-1": 70, "Market-2": 78}
DELTA = 0.05


def exact_mcnemar(b, c):
    n = b + c
    if n == 0:
        return 1.0
    return min(1.0, 2 * binom.cdf(min(b, c), n, 0.5))


def paired_ci(b, c, N, alpha=0.05):
    """Exact conditional CI for d = (c-b)/N (paired proportion difference)."""
    nD = b + c
    if nD == 0:
        return 0.0, 0.0, 0.0
    theta = c / nD
    lo = beta.ppf(alpha / 2, c, nD - c + 1) if c > 0 else 0.0
    hi = beta.ppf(1 - alpha / 2, c + 1, nD - c) if c < nD else 1.0
    scale = nD / N
    d = (c - b) / N
    return d, scale * (2 * lo - 1), scale * (2 * hi - 1)


def holm(pvals):
    m = len(pvals)
    order = np.argsort(pvals)
    adj = np.empty(m)
    running = 0.0
    for rank, idx in enumerate(order):
        val = (m - rank) * pvals[idx]
        running = max(running, min(val, 1.0))
        adj[idx] = running
    return adj


rows = []

# ---------- X7 clean ablation ----------
x7 = pd.read_csv(os.path.join(AUDIT, "x7_paired_stats.csv"))
for ds, g in x7.groupby("dataset"):
    ps, keys = [], []
    for _, r in g.iterrows():
        b, c = int(r["b_full_only"]), int(r["c_variant_only"])
        N = N_DS[ds]
        d, lo, hi = paired_ci(b, c, N)
        rows.append({"family": "X7_ablation", "dataset": ds,
                     "comparison": r["comparison"], "N": N, "b_full_only": b,
                     "c_variant_only": c, "d_hat": round(d, 4),
                     "ci_lo": round(lo, 4), "ci_hi": round(hi, 4),
                     "p_exact": exact_mcnemar(b, c)})
        ps.append(rows[-1]["p_exact"]); keys.append(len(rows) - 1)
    for k, a in zip(keys, holm(ps)):
        rows[k]["p_holm"] = round(a, 5)

# ---------- X8 CIRCA combo ----------
# Component-metric discordance: full's correctness from the FROZEN e2e files
# keyed by (dataset, task_index, idx); variant's correctness from the combo
# file's own prediction vs gt.
frozen = {}
for ds in N_DS:
    f = os.path.join(RESULTS, f"e2e_{ds}_pcsd_qwen3_8b.jsonl")
    if not os.path.exists(f):
        f = os.path.join(RESULTS, f"e2e_{ds}_pcsd_qwen8b.jsonl")
    for line in open(f):
        r = json.loads(line)
        frozen[(ds, r["task_index"], r["idx"])] = int(r["hits"]["component"])

recomp, recomp_c = {}, {}
missed = 0
for line in open(os.path.join(RESULTS, "e2e_circa_combo_qwen3_8b.jsonl")):
    r = json.loads(line)
    ds = r["dataset"]
    key = (ds, r["task_index"], r["idx"])
    if key not in frozen:
        missed += 1
        continue
    gt = r["gt"]["component"].strip().lower()
    full_hit = frozen[key]
    var_hit = int(str(r["component"]).strip().lower() == gt)
    c_hit = int(r["hits"]["component"] and r["hits"]["reason"])
    full_c = None  # joint C of frozen not needed for discordance b/c here
    recomp.setdefault(ds, [0, 0, 0, 0])
    if full_hit and not var_hit:
        recomp[ds][0] += 1
    elif var_hit and not full_hit:
        recomp[ds][1] += 1
    recomp[ds][2] += full_hit
    recomp[ds][3] += var_hit

x8 = pd.read_csv(os.path.join(AUDIT, "x8_circa_combo_summary.csv"))
ps, keys = [], []
for _, r in x8.iterrows():
    ds, N = r["dataset"], int(r["n"])
    b, c = int(recomp[ds][0]), int(recomp[ds][1])
    marg = f"full_hit={recomp[ds][2]}(exp {r['full_comp_hit']}), circa_hit={recomp[ds][3]}(exp {r['circa_comp_hit']})"
    ok = (recomp[ds][2] == r["full_comp_hit"]) and (recomp[ds][3] == r["circa_comp_hit"])
    d, lo, hi = paired_ci(b, c, N)
    rows.append({"family": "X8_circa_combo (component)", "dataset": ds,
                 "comparison": "full vs circa_combo", "N": N,
                 "b_full_only": b, "c_variant_only": c, "d_hat": round(d, 4),
                 "ci_lo": round(lo, 4), "ci_hi": round(hi, 4),
                 "p_exact": exact_mcnemar(b, c),
                 "jsonl_recheck": f"{marg},marginals_match={ok}"})
    ps.append(rows[-1]["p_exact"]); keys.append(len(rows) - 1)
    # joint C metric exactly as reported by the X8 pipeline
    bC, cC = int(r["mcnemar_b"]), int(r["mcnemar_c"])
    d2, lo2, hi2 = paired_ci(bC, cC, N)
    pC = exact_mcnemar(bC, cC)
    rows.append({"family": "X8_circa_combo (joint C)", "dataset": ds,
                 "comparison": "full vs circa_combo", "N": N,
                 "b_full_only": bC, "c_variant_only": cC, "d_hat": round(d2, 4),
                 "ci_lo": round(lo2, 4), "ci_hi": round(hi2, 4),
                 "p_exact": pC, "p_holm": round(pC, 5)})
for k, a in zip(keys, holm([rows[k]["p_exact"] for k in keys])):
    rows[k]["p_holm"] = round(a, 5)

# ---------- X9 LLM-selected ----------
# Component metric from per-query records (full_component present in all);
# joint C metric exactly as reported by the X9 pipeline.
b9 = c9 = f9 = v9 = 0
for line in open(os.path.join(RESULTS, "e2e_llm_select_Bank_qwen3_8b.jsonl")):
    r = json.loads(line)
    gt = r["gt"]["component"].strip().lower()
    fc = (r.get("full_component") or "").strip().lower()
    if not fc:
        continue
    full_hit = int(fc == gt)
    var_hit = int(str(r["component"]).strip().lower() == gt)
    f9 += full_hit
    v9 += var_hit
    if full_hit and not var_hit:
        b9 += 1
    elif var_hit and not full_hit:
        c9 += 1
x9 = pd.read_csv(os.path.join(AUDIT, "x9_llm_select_summary.csv")).iloc[0]
N = int(x9["n"])
d, lo, hi = paired_ci(b9, c9, N)
ok = (f9 == x9["full_comp_hit"]) and (v9 == x9["llm_select_comp_hit"])
rows.append({"family": "X9_llm_select (component)", "dataset": "Bank",
             "comparison": "full vs llm_select", "N": N, "b_full_only": b9,
             "c_variant_only": c9, "d_hat": round(d, 4), "ci_lo": round(lo, 4),
             "ci_hi": round(hi, 4), "p_exact": exact_mcnemar(b9, c9),
             "p_holm": round(exact_mcnemar(b9, c9), 5),
             "jsonl_recheck": f"full_hit={f9}(exp {x9['full_comp_hit']}), select_hit={v9}(exp {x9['llm_select_comp_hit']}),marginals_match={ok}"})
bC, cC = int(x9["mcnemar_b"]), int(x9["mcnemar_c"])
d2, lo2, hi2 = paired_ci(bC, cC, N)
rows.append({"family": "X9_llm_select (joint C)", "dataset": "Bank",
             "comparison": "full vs llm_select", "N": N,
             "b_full_only": bC, "c_variant_only": cC, "d_hat": round(d2, 4),
             "ci_lo": round(lo2, 4), "ci_hi": round(hi2, 4),
             "p_exact": exact_mcnemar(bC, cC), "p_holm": round(exact_mcnemar(bC, cC), 5)})

df = pd.DataFrame(rows)
df["NI_delta_0.05"] = df.apply(
    lambda r: "non-inferior" if (r["ci_lo"] > -DELTA) else
              ("INFERIOR" if r["ci_hi"] < -DELTA else "inconclusive"), axis=1)
df["sig_exact"] = df["p_exact"] < 0.05
df.to_csv(os.path.join(AUDIT, "x11_exact_stats.csv"), index=False)

pd.set_option("display.width", 200)
print(df[["family", "dataset", "comparison", "N", "b_full_only", "c_variant_only",
          "d_hat", "ci_lo", "ci_hi", "p_exact", "p_holm", "NI_delta_0.05"]].to_string(index=False))
print("\nrechecks:")
if "jsonl_recheck" in df.columns:
    print(df[["family", "dataset", "jsonl_recheck"]].dropna().to_string(index=False))
print("frozen-key misses in combo file:", missed)
