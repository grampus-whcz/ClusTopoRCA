#!/usr/bin/env python
"""X16 (rev1, M11): same-run cost re-measurement + throughput cross-check.

Sources (all existing, no new LLM calls):
  1. results/stage_cost_bench.json  -- per-stage wall times for 30 queries/dataset
       (stages: load, dbscan, score, prompt, causal; plus single-call LLM bench
        gpt-oss8k / qwen3-14b-8k lat+tok, and concurrency qps at conc 1/4/8)
  2. results/e2e_circa_combo_qwen3_8b.jsonl -- llm_runtime_s per request (X8)
  3. results/e2e_llm_select_Bank_qwen3_8b.jsonl -- llm_runtime_s per request (X9)
  4. results/token_usage_sample.json -- per-dataset input/output token samples (n=8)

Outputs:
  results/cost_audit.csv                 (long-format per-request rows)
  results/rev1_audit/x16_cost_aggregate.csv  (mean/median/p95 per group)
"""
import json
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS = os.path.abspath(os.path.join(HERE, os.pardir))
AUDIT = os.path.join(RESULTS, "rev1_audit")
STAGES = ["load", "dbscan", "score", "prompt", "causal"]

rows = []

# ---- 1. stage bench -------------------------------------------------------
bench = json.load(open(os.path.join(RESULTS, "stage_cost_bench.json")))
for ds, recs in bench["stages"].items():
    for i, r in enumerate(recs):
        total = sum(r[s] for s in STAGES)
        row = {"source": "stage_bench", "dataset": ds, "req": i,
               "model": "qwen3-8b(inferred)", "stage_total_s": total}
        for s in STAGES:
            row[f"t_{s}"] = r[s]
        rows.append(row)

stage_df = pd.DataFrame([r for r in rows if r["source"] == "stage_bench"])

# sum-of-medians vs median-of-sums (the mixing error flagged in M11)
med_sum = stage_df.groupby("dataset")[[f"t_{s}" for s in STAGES]].median().sum(axis=1)
sum_of_medians = stage_df.groupby("dataset")[[f"t_{s}" for s in STAGES]].median().sum().sum()
median_of_sums = stage_df["stage_total_s"].median()
print("== sum-of-medians vs median-of-sums (pooled) ==")
print(f"sum_of_medians={sum_of_medians:.2f}s  median_of_sums={median_of_sums:.2f}s  "
      f"diff={abs(sum_of_medians - median_of_sums):.2f}s")
print("per-dataset median of per-query totals:")
print(med_sum.to_string())

# non-LLM vs LLM split
stage_df["t_nonllm"] = stage_df[[f"t_{s}" for s in ["load", "dbscan", "score"]]].sum(axis=1)
stage_df["t_llm"] = stage_df[[f"t_{s}" for s in ["prompt", "causal"]]].sum(axis=1)
print("\n== per-dataset stage summary (s) ==")
agg = stage_df.groupby("dataset")[["t_nonllm", "t_llm", "stage_total_s"]].agg(
    ["mean", "median", lambda x: np.percentile(x, 95)])
agg.columns = ["_".join(c).replace("<lambda_0>", "p95") for c in agg.columns]
print(agg.round(3).to_string())

# implied serial throughput vs bench conc qps
mean_total = stage_df["stage_total_s"].mean()
print(f"\nimplied serial qps from mean stage-total = {1.0/mean_total:.4f}")
for c, v in bench["conc"].items():
    print(f"bench conc={c}: qps={v['qps']:.4f} (per-query wall {1.0/v['qps']:.1f}s)")

# ---- 2/3. e2e llm_runtime_s ----------------------------------------------
for f, src in [("e2e_circa_combo_qwen3_8b.jsonl", "e2e_x8_circa_combo"),
               ("e2e_llm_select_Bank_qwen3_8b.jsonl", "e2e_x9_llm_select")]:
    path = os.path.join(RESULTS, f)
    if not os.path.exists(path):
        continue
    for line in open(path):
        r = json.loads(line)
        if "llm_runtime_s" not in r:
            continue
        rows.append({"source": src, "dataset": r.get("dataset", "?"),
                     "req": r.get("idx"), "model": "qwen3-8b",
                     "llm_runtime_s": r["llm_runtime_s"]})

# ---- 4. single-call LLM bench --------------------------------------------
for m, v in bench["llm"].items():
    for i, (lat, tok) in enumerate(zip(v["lat"], v["tok"])):
        rows.append({"source": "bench_llm_singlecall", "dataset": "-",
                     "req": i, "model": m, "llm_runtime_s": lat, "tokens": tok})

df = pd.DataFrame(rows)
df.to_csv(os.path.join(RESULTS, "cost_audit.csv"), index=False)

# ---- aggregates ------------------------------------------------------------
def agg_llm(g):
    x = g["llm_runtime_s"].dropna()
    return pd.Series({"n": len(x), "mean_s": x.mean(), "median_s": x.median(),
                      "p95_s": np.percentile(x, 95)})

llm_groups = df.dropna(subset=["llm_runtime_s"]).groupby(["source", "dataset", "model"]).apply(agg_llm)
print("\n== llm_runtime aggregates ==")
print(llm_groups.round(2).to_string())

# X8 wall-clock throughput cross-check (elapsed from x8 summary csv)
x8 = pd.read_csv(os.path.join(AUDIT, "x8_circa_combo_summary.csv"))
print("\n== X8 throughput cross-check ==")
for _, r in x8.iterrows():
    if r["llm_calls"] > 0:
        print(f"{r['dataset']}: {int(r['llm_calls'])} calls / {r['elapsed_s']}s "
              f"= {r['llm_calls']/r['elapsed_s']:.4f} calls/s "
              f"({r['elapsed_s']/r['llm_calls']:.1f}s/call incl. overhead)")

# ---- tokens ---------------------------------------------------------------
tok = json.load(open(os.path.join(RESULTS, "token_usage_sample.json")))
print("\n== token_usage_sample (input_mean, output_mean, n) ==")
sums = []
for ds, (im, om, n) in tok.items():
    print(f"{ds}: in={im:.1f} out={om:.1f} total={im+om:.1f} n={n}")
    sums.append(im + om)
print(f"pooled mean total = {np.mean(sums):.0f} tokens  (paper claims ~1.1K)")

# aggregate csv
llm_groups.round(4).to_csv(os.path.join(AUDIT, "x16_cost_aggregate.csv"))
stage_df.groupby("dataset")["stage_total_s"].agg(
    ["count", "mean", "median", lambda x: np.percentile(x, 95)]).round(4).to_csv(
    os.path.join(AUDIT, "x16_stage_total_by_dataset.csv"))
print("\nwrote results/cost_audit.csv, rev1_audit/x16_cost_aggregate.csv, x16_stage_total_by_dataset.csv")
