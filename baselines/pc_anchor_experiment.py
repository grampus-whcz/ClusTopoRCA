#!/usr/bin/env python
"""PC-based RHT anchor experiment (paper §3.3-faithful causal dimension).

For every query: build the KPI frame once, learn the PC causal graph once
(independent of the anchor), then run CIRCA's rht with four inject_time
choices: ws / first_an / sli_det / gt. Fuse into the scorer and report
component hit@1 / hit@3 / MRR per anchor. Everything offline, no LLM.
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

ANCHORS = ["ws", "first_an", "sli_det", "gt"]


def pc_rht_scores(dataset, ws, we, inventory, cache, anchor):
    from core.circa import _drop_degenerate, pc_default, rht
    df, col2entity = od.build_frame(dataset, ws, we, pre_minutes=30,
                                    post_minutes=10, cache=cache)
    sli_col = od.select_sli(df, dataset, ws, we)
    df_f = od.prefilter_entities(df, col2entity, ws, we, max_entities=20,
                                 force_cols=[sli_col] if sli_col else [])
    time_col = df_f["time"]
    pc_input = df_f.drop(columns=["time"])
    pc_input = _drop_degenerate(pc_input)
    pc_input = pc_input.dropna(axis=0)
    np.random.seed(0)
    adj = pc_default(pc_input)
    frame = pc_input.copy()
    frame["time"] = time_col
    ranks = rht(adj, int(anchor), frame)
    ent_score = {}
    for col, score in ranks:
        ent = col2entity.get(col)
        if ent is None or ent not in inventory:
            continue
        ent_score[ent] = max(ent_score.get(ent, 0.0), float(score))
    return ent_score


def fused(dataset, anomalies, inventory, rht_scores):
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
    vals = [float(rht_scores.get(e, 0.0)) for e in ents]
    v_min, v_max = min(vals), max(vals)
    w = {"Bank": (0.3, 0.4, 0.3), "Telecom": (0.025, 0.025, 0.95),
         "Market-1": (0.1, 0.8, 0.1), "Market-2": (0.1, 0.8, 0.1)}[dataset]
    out = []
    for e in ents:
        row = res["entity_rows"][[r for r in ents_raw
                                  if osf.map_to_inventory(r, inventory) == e][0]]
        base = (w[0] * row["time_score"] + w[1] * row["topology_score"]
                + w[2] * row["count_score"])
        norm = ((float(rht_scores.get(e, 0.0)) - v_min) / (v_max - v_min)) if v_max > v_min else 0.0
        out.append((e, (base + W_CAUSAL * norm) / (1 + W_CAUSAL) * row.get("component_weight", 1.0)))
    out.sort(key=lambda x: -x[1])
    return [e for e, _ in out]


def main():
    dataset = sys.argv[1] if len(sys.argv) > 1 else "Bank"
    queries, records = od.load_queries(dataset), od.load_records(dataset)
    inventory = od.candidate_inventory(dataset)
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
        # anchors: sli_det needs the frame; compute frames once via the rht func
        df_tmp, _ = od.build_frame(dataset, ws, we, pre_minutes=30,
                                   post_minutes=10, cache=frame_cache)
        sli_tmp = od.select_sli(df_tmp, dataset, ws, we)
        anchors = {"ws": ws,
                   "first_an": first_an.get(idx) or ws,
                   "sli_det": od.detect_inject_time(df_tmp, sli_tmp, ws, we),
                   "gt": int(gt_row["timestamp"])}
        for name, a in anchors.items():
            try:
                rht_scores = pc_rht_scores(dataset, ws, we, inventory,
                                           frame_cache, a)
            except Exception as e:
                print(f"[{idx}] {name} rht error: {e}", flush=True)
                rht_scores = {}
            ranking = fused(dataset, anomalies, inventory, rht_scores)
            gt = gt_row["component"]
            r = ranking.index(gt) + 1 if gt in ranking else None
            stats[name]["h1"] += int(r == 1)
            stats[name]["h3"] += int(r is not None and r <= 3)
            stats[name]["rr"].append(1.0 / r if r else 0.0)
        if (idx + 1) % 10 == 0:
            print(f"[{idx + 1}/{n}]", flush=True)
    print(f"\n=== {dataset} PC-RHT anchor comparison (n={n}) ===")
    for name in ANCHORS:
        s = stats[name]
        print(f"  {name:9s}: hit@1={s['h1'] / n:.4f}  hit@3={s['h3'] / n:.4f}  "
              f"MRR={float(np.mean(s['rr'])):.4f}")


if __name__ == "__main__":
    main()
