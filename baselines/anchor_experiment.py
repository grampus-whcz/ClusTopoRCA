#!/usr/bin/env python
"""Anchor experiment for the causal-consistency (RHT) dimension.

For every query, the causal scores are computed with four different anchors
for the normal/fault split of the RHT regression:
  * ws        : query window start (coarsest fair choice)
  * first_an  : the window's first anomaly timestamp (from the old cache rec)
  * sli_det   : SLI-based detected alert time (CIRCA_det protocol; fair)
  * gt        : ground-truth fault timestamp (privileged; upper reference)

Each anchor's scores are fused into the scorer (same fusion as
run_route_ab.fused_rank) and component hit@1/hit@3/MRR are reported per
anchor. Everything offline, no LLM.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, "/root/shared-nvme/work/timeSeries/OmniTransfer_new1")

import offline_scorer as osf  # noqa: E402
import openrca_data as od  # noqa: E402
import run_route_ab as rab  # noqa: E402
import causal_score_helper as csh  # noqa: E402
from verify_smoke import W_CAUSAL  # noqa: E402

ANCHORS = ["ws", "first_an", "sli_det", "gt"]


def causal_scores_with_anchor(kind, dataset, ws, we, inventory, anomalies,
                              frame, col2entity, anchor):
    G = csh.build_global_topology(kind, anomalies)
    ent2cols = {}
    for col, ent in col2entity.items():
        ent2cols.setdefault(ent, []).append(col)
    scores = {}
    for ent in inventory:
        own_cols = ent2cols.get(ent, [])
        if not own_cols:
            continue
        parents = sorted(G.predecessors(ent)) if ent in G else []
        x_cols = [c for p in parents for c in ent2cols.get(p, [])]
        best = 0.0
        for y_col in own_cols:
            if y_col not in frame.columns:
                continue
            s = csh._column_score(frame, y_col, x_cols, anchor)
            if s > best:
                best = s
        scores[ent] = best
    return scores


def fused(dataset, anomalies, inventory, rht):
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
    out = []
    for e in ents:
        row = res["entity_rows"][[r for r in ents_raw
                                  if osf.map_to_inventory(r, inventory) == e][0]]
        base = (w[0] * row["time_score"] + w[1] * row["topology_score"]
                + w[2] * row["count_score"])
        norm = ((float(rht.get(e, 0.0)) - v_min) / (v_max - v_min)) if v_max > v_min else 0.0
        out.append((e, (base + W_CAUSAL * norm) / (1 + W_CAUSAL) * row.get("component_weight", 1.0)))
    out.sort(key=lambda x: -x[1])
    return [e for e, _ in out]


def main():
    dataset = sys.argv[1] if len(sys.argv) > 1 else "Bank"
    kind = od.DATASETS[dataset]["kind"]
    queries, records = od.load_queries(dataset), od.load_records(dataset)
    inventory = od.candidate_inventory(dataset)
    # first-anomaly timestamps from the old cache records
    first_an = {}
    with open(os.path.join(HERE, "results", "score_cache", f"{dataset}.jsonl")) as f:
        for line in f:
            r = json.loads(line)
            if r.get("status") == "ok":
                first_an[r["idx"]] = r.get("first_anomaly_ts")
    frame_cache = {}
    stats = {a: {"h1": 0, "h3": 0, "rr": []} for a in ANCHORS}
    n = len(records)
    for idx in range(n):
        ws, we = od.parse_window(queries.iloc[idx]["instruction"])
        gt_row = records.iloc[idx]
        anomalies = rab.load_relaxed(dataset, ws, we)
        frame, col2entity = od.build_frame(dataset, ws, we, pre_minutes=30,
                                           post_minutes=10, cache=frame_cache)
        sli_col = od.select_sli(frame, dataset, ws, we)
        anchors = {"ws": ws,
                   "first_an": first_an.get(idx) or ws,
                   "sli_det": od.detect_inject_time(frame, sli_col, ws, we),
                   "gt": int(gt_row["timestamp"])}
        for name, a in anchors.items():
            rht = causal_scores_with_anchor(kind, dataset, ws, we, inventory,
                                            anomalies, frame, col2entity, a)
            ranking = fused(dataset, anomalies, inventory, rht)
            gt = gt_row["component"]
            r = ranking.index(gt) + 1 if gt in ranking else None
            stats[name]["h1"] += int(r == 1)
            stats[name]["h3"] += int(r is not None and r <= 3)
            stats[name]["rr"].append(1.0 / r if r else 0.0)
        if (idx + 1) % 20 == 0:
            print(f"[{idx + 1}/{n}]", flush=True)
    print(f"\n=== {dataset} anchor comparison (n={n}) ===")
    for name in ANCHORS:
        s = stats[name]
        print(f"  {name:9s}: hit@1={s['h1'] / n:.4f}  hit@3={s['h3'] / n:.4f}  "
              f"MRR={float(np.mean(s['rr'])):.4f}")


if __name__ == "__main__":
    main()
