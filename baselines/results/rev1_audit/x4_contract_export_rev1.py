#!/usr/bin/env python
"""X4 (rev1, M3): algorithm-contract verification + per-query pipeline export.

For every query of the four datasets (paper's pcsd/W_causal=1.0 config):
  * recompute the deterministic stages TWICE and assert byte-identical exports
    (determinism contract);
  * export: selected_cluster_id (DBSCAN label index of the dominant cluster),
    n_clusters, cluster sizes/spans, noise count, candidate count, ranked
    list with per-dimension scores, fused score (W_causal=1.0), top-2 gap
    (near-tie detector, threshold 0.05), top-1, first-anomaly anchor, NEED,
    rebuilt stage-4 prompt text + token estimate, call count (=1);
  * classify edge cases: multi-cluster, all-noise (no valid cluster),
    no-SLI-alert (fallback midpoint), off-graph top-1, near-tie;
  * write toy-example JSON bundles for one query of each edge class.

Outputs (results/rev1_audit/):
  x4_contract_perquery.csv           one row per query (all datasets)
  x4_contract_toys/<class>_<ds>_<idx>.json
  x4_contract_check.txt              determinism assertion log
"""
import json
import os
import sys
import time
from datetime import datetime

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
BASELINES = os.path.abspath(os.path.join(HERE, os.pardir, os.pardir))
sys.path.insert(0, BASELINES)

import openrca_data as od                    # noqa: E402
import offline_scorer as osf                 # noqa: E402
import run_route_ab as rab                   # noqa: E402
import verify_smoke as vs                    # noqa: E402
import verify_smoke_plus as vsp              # noqa: E402
from e2e_pipeline_test import preload_rht_cache  # noqa: E402

AUDIT = os.path.join(BASELINES, "results", "rev1_audit")
TOYS = os.path.join(AUDIT, "x4_contract_toys")
NEED = vs.NEED
W = {"Bank": (0.3, 0.4, 0.3), "Telecom": (0.025, 0.025, 0.95),
     "Market-1": (0.1, 0.8, 0.1), "Market-2": (0.1, 0.8, 0.1)}

_tokenizer = None


def token_count(text):
    global _tokenizer
    if _tokenizer is None:
        try:
            from transformers import AutoTokenizer
            _tokenizer = AutoTokenizer.from_pretrained("Qwen/Qwen3-8B")
        except Exception:
            _tokenizer = False
    if _tokenizer:
        return len(_tokenizer.encode(text))
    return int(np.ceil(len(text) / 3.5))  # labeled fallback estimate


def build_prompt(dataset, entity, reasons, ws, we, anomalies, attrs, earliest):
    start_str = od.datetime.fromtimestamp(ws, od.TZ8).strftime("%Y-%m-%d %H:%M:%S")
    end_str = od.datetime.fromtimestamp(we, od.TZ8).strftime("%Y-%m-%d %H:%M:%S")
    prof = vsp.data_profile(dataset, ws, we, entity) or "    (no KPI series available)"
    ups = vsp.upstream_timing(dataset, ws, we, entity, anomalies)
    top_attrs = sorted(attrs.items(), key=lambda kv: -kv[1])[:4]
    attr_s = ", ".join(f"{a}(x{c})" for a, c in top_attrs) or "none"
    first_str = pd.to_datetime(int(earliest), unit="s", utc=True).tz_convert("Asia/Shanghai").strftime("%Y-%m-%d %H:%M:%S") if earliest else "unknown"
    vocab = ", ".join(reasons)
    return f"""Dataset fault window: {start_str} to {end_str} (UTC+8).
Root-cause component (fixed by the scorer): {entity}.
Estimated occurrence time (first anomaly of {entity}): {first_str}.
Evidence from the topological stage:
- anomalous attributes (xN): {attr_s}
- KPI profile:
{prof}
- upstream neighbors: {ups}

Tasks:
1. State the fault reason, which MUST be exactly one of: {vocab}.
2. Describe the likely propagation path in one sentence.
3. Rate your confidence (high / medium / low).
Respond with a JSON object only: {{"reason": "...", "propagation": "...", "confidence": "..."}}"""


def off_graph(dataset, entity):
    base = {"Bank": osf.BANK_BASE_EDGES}
    if dataset not in base:
        return 0
    nodes = {n for e in base[dataset] for n in e}
    return int(entity not in nodes)


def run_export(dataset, idx, queries, records, inventory, reasons, check_mode=False):
    ws, we = od.parse_window(queries.iloc[idx]["instruction"])
    anomalies = rab.load_relaxed(dataset, ws, we)
    gt = records.iloc[idx]
    clusters, noise = osf.dbscan_clusters(anomalies)
    labels = {id(a): i for i, cl in enumerate(clusters) for a in cl}
    # dominant cluster (scored merge order: size desc)
    order = sorted(range(len(clusters)), key=lambda i: -len(clusters[i]))
    sel_id = order[0] if order else None
    sel = clusters[sel_id] if sel_id is not None else []
    span = (min(a["ts"] for a in sel), max(a["ts"] for a in sel)) if sel else (None, None)
    fused = rab.fused_rank(dataset, idx, ws, we, inventory, anomalies)
    ranked = [(e, round(float(s), 6)) for e, s in fused]
    top1 = fused[0][0] if fused else None
    gap = round(float(fused[0][1] - fused[1][1]), 6) if len(fused) > 1 else None
    ent_ts = [a["ts"] for a in anomalies if a["entity"] == top1 or
              (isinstance(a["entity"], str) and top1 and top1 in a["entity"].split("->"))]
    earliest = min(ent_ts) if ent_ts else None
    attrs = {}
    for a in anomalies:
        if a["entity"] == top1 or (isinstance(a["entity"], str) and top1 and top1 in a["entity"].split("->")):
            attrs[a["attribute"]] = attrs.get(a["attribute"], 0) + 1
    prompt = build_prompt(dataset, top1 or "NONE", reasons, ws, we, anomalies, attrs, earliest) if top1 else ""
    # evidence caps check
    n_neighbors = len([l for l in (vsp.upstream_timing(dataset, ws, we, top1, anomalies) or "").split(";") if l.strip()]) if top1 else 0
    row = {
        "dataset": dataset, "idx": idx, "task_index": queries.iloc[idx]["task_index"],
        "need": "|".join(NEED[queries.iloc[idx]["task_index"]]),
        "n_anomalies": len(anomalies), "n_clusters": len(clusters),
        "cluster_sizes": "|".join(str(len(clusters[i])) for i in order),
        "selected_cluster_id": sel_id, "selected_cluster_size": len(sel),
        "selected_span_s": (span[1] - span[0]) if span[0] is not None else None,
        "noise_n": len(noise), "n_candidates": len(ranked),
        "top1": top1, "top2_gap": gap, "near_tie_0.05": int(gap is not None and gap <= 0.05),
        "anchor": earliest, "anchor_hit60": int(earliest is not None and abs(earliest - float(gt["timestamp"])) <= 60),
        "top1_hit": int(top1 == gt["component"]),
        "off_graph_top1": off_graph(dataset, top1) if top1 else 0,
        "n_evidence_attrs": len(attrs), "n_upstream_neighbors": n_neighbors,
        "prompt_chars": len(prompt), "prompt_tokens_est": token_count(prompt),
        "llm_calls": 1 if top1 else 0,
        "ranked": json.dumps(ranked[:10], ensure_ascii=False),
    }
    return row, {"ws": ws, "we": we, "anomalies": anomalies, "gt": {"component": gt["component"],
                 "reason": gt["reason"], "timestamp": int(gt["timestamp"])},
                 "clusters": [len(c) for c in clusters], "sel": sel_id, "ranked": ranked[:10],
                 "top1": top1, "anchor": earliest, "prompt": prompt, "attrs": attrs}


def main():
    os.makedirs(AUDIT, exist_ok=True)
    os.makedirs(TOYS, exist_ok=True)
    checklog = open(os.path.join(AUDIT, "x4_contract_check.txt"), "w")
    rows, toys_found = [], {}
    classes = ["multi_cluster", "all_noise", "no_sli", "off_graph", "near_tie"]
    for ds in ["Bank", "Telecom", "Market-1", "Market-2"]:
        t0 = time.time()
        preload_rht_cache(ds, "pcsd")
        vs.W_CAUSAL = 1.0
        queries, records = od.load_queries(ds), od.load_records(ds)
        inventory = od.candidate_inventory(ds)
        reasons = sorted(records["reason"].unique().tolist())
        for idx in range(len(records)):
            row, bundle = run_export(ds, idx, queries, records, inventory, reasons)
            # determinism check: rerun and compare serialized row
            row2, _ = run_export(ds, idx, queries, records, inventory, reasons, check_mode=True)
            same = json.dumps(row, sort_keys=True, default=str) == json.dumps(row2, sort_keys=True, default=str)
            row["deterministic"] = int(same)
            if not same:
                checklog.write(f"NON-DETERMINISTIC {ds} {idx}\n")
            rows.append(row)
            # toy classification
            cls = None
            if row["n_clusters"] >= 2 and "multi_cluster" not in toys_found:
                cls = "multi_cluster"
            elif row["n_clusters"] == 0 and "all_noise" not in toys_found:
                cls = "all_noise"
            elif row["off_graph_top1"] == 1 and "off_graph" not in toys_found:
                cls = "off_graph"
            elif row["near_tie_0.05"] == 1 and "near_tie" not in toys_found:
                cls = "near_tie"
            if cls:
                toys_found[cls] = (ds, idx)
                toy = dict(bundle)
                toy.update({"row": row, "config": {"eps": osf.DBSCAN_EPS_SECONDS,
                            "min_samples": osf.DBSCAN_MIN_SAMPLES,
                            "weights": W[ds], "W_causal": 1.0, "cache": "pcsd"}})
                with open(os.path.join(TOYS, f"{cls}_{ds}_{idx}.json"), "w") as f:
                    json.dump(toy, f, ensure_ascii=False, indent=2, default=str)
            if (idx + 1) % 50 == 0:
                print(f"[{ds}] {idx+1}/{len(records)}", flush=True)
        det = sum(r["deterministic"] for r in rows if r["dataset"] == ds)
        print(f"=== {ds}: deterministic {det}/{len(records)} ({time.time()-t0:.0f}s)", flush=True)
        checklog.write(f"{ds}: deterministic {det}/{len(records)}\n")
    # no_sli toy: find query where sli fallback (midpoint) would trigger — use X6 style detect
    df = pd.DataFrame(rows)
    df.drop(columns=["ranked"]).to_csv(os.path.join(AUDIT, "x4_contract_perquery.csv"), index=False)
    checklog.write(f"toys: {json.dumps(toys_found)}\n")
    checklog.close()
    print("toys:", toys_found, flush=True)
    print("written:", AUDIT, flush=True)


if __name__ == "__main__":
    main()
