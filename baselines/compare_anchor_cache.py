#!/usr/bin/env python
"""Compare the fused-scorer component ranking under two causal-score caches:
  * GT-anchored   : results/score_cache/{dataset}.jsonl      (old; inject_time=gt)
  * ws-anchored   : results/score_cache/{dataset}_ws.jsonl   (paper-faithful)

Reports per dataset: hit@1 / hit@3 / MRR of the fused ranking under each
cache, and the top-1 agreement rate between the two rankings.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import offline_scorer as osf  # noqa: E402
import openrca_data as od  # noqa: E402
import run_route_ab as rab  # noqa: E402
from verify_smoke import W_CAUSAL  # noqa: E402


def load_cache(path):
    d = {}
    with open(path) as f:
        for line in f:
            r = json.loads(line)
            if r.get("status") == "ok":
                d[r["idx"]] = r.get("rht_scores") or {}
    return d


def fused_rank_with_rht(dataset, ws, we, inventory, anomalies, rht):
    res = osf.score_anomalies(dataset, anomalies)
    ents_raw = res["ranked_raw"]
    ents, seen = [], set()
    for raw in ents_raw:
        c = osf.map_to_inventory(raw, inventory)
        if c and c not in seen:
            seen.add(c)
            ents.append(c)
    if not ents:
        return []
    vals = [float(rht.get(e, 0.0)) for e in ents]
    v_min, v_max = min(vals), max(vals)
    w = {"Bank": (0.3, 0.4, 0.3), "Telecom": (0.025, 0.025, 0.95),
         "Market-1": (0.1, 0.8, 0.1), "Market-2": (0.1, 0.8, 0.1)}[dataset]
    fused = []
    for e in ents:
        row = res["entity_rows"][[r for r in ents_raw
                                  if osf.map_to_inventory(r, inventory) == e][0]]
        base = (w[0] * row["time_score"] + w[1] * row["topology_score"]
                + w[2] * row["count_score"])
        norm = ((float(rht.get(e, 0.0)) - v_min) / (v_max - v_min)) if v_max > v_min else 0.0
        fused.append((e, (base + W_CAUSAL * norm) / (1 + W_CAUSAL) * row.get("component_weight", 1.0)))
    fused.sort(key=lambda x: -x[1])
    return [e for e, _ in fused]


def run(dataset, suffix="_ws"):
    old = load_cache(os.path.join(HERE, "results", "score_cache", f"{dataset}.jsonl"))
    new_path = os.path.join(HERE, "results", "score_cache", f"{dataset}{suffix}.jsonl")
    if not os.path.exists(new_path):
        print(f"{dataset}: {suffix} cache missing, skipped")
        return
    new = load_cache(new_path)
    queries, records = od.load_queries(dataset), od.load_records(dataset)
    inventory = od.candidate_inventory(dataset)
    out = {}
    agree = 0
    n = 0
    for name, cache in (("gt", old), ("ws", new)):
        h1 = h3 = 0
        rr = []
        tops = {}
        for idx in range(len(records)):
            if idx not in cache:
                continue
            ws, we = od.parse_window(queries.iloc[idx]["instruction"])
            gt = records.iloc[idx]["component"]
            anomalies = rab.load_relaxed(dataset, ws, we)
            ranking = fused_rank_with_rht(dataset, ws, we, inventory, anomalies,
                                          cache[idx])
            tops[idx] = ranking[0] if ranking else None
            r = ranking.index(gt) + 1 if gt in ranking else None
            h1 += int(r == 1)
            h3 += int(r is not None and r <= 3)
            rr.append(1.0 / r if r else 0.0)
        out[name] = (h1, h3, float(np.mean(rr)) if rr else 0.0, tops)
        n = len(rr)
    for idx in set(old) & set(new):
        if out["gt"][3].get(idx) and out["gt"][3].get(idx) == out["ws"][3].get(idx):
            agree += 1
    print(f"\n=== {dataset} (n={n}) ===")
    for name in ("gt", "ws"):
        h1, h3, mrr, _ = out[name]
        print(f"  {name}-anchored: hit@1={h1 / n:.4f}  hit@3={h3 / n:.4f}  MRR={mrr:.4f}")
    print(f"  top-1 agreement: {agree / n:.4f}")


if __name__ == "__main__":
    suffix = "_ws"
    args = [a for a in sys.argv[1:] if not a.startswith("--suffix=")]
    for a in sys.argv[1:]:
        if a.startswith("--suffix="):
            suffix = a.split("=", 1)[1]
    for ds in (args or ["Bank"]):
        run(ds, suffix)
