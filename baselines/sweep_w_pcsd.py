#!/usr/bin/env python
"""W_causal sweep under the pcsd (fair, SLI-detected anchor) causal scores.

Replays the fusion offline: base scorer rows (cand_rows, anchor-independent)
from the original cache + rht_scores from the pcsd cache, W_causal over a
grid. Reports component hit@1 / hit@3 per W per dataset. No LLM.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import openrca_data as od  # noqa: E402

W_GRID = [0.0, 0.1, 0.3, 0.5, 0.7, 1.0, 1.5, 2.0]
BASE_W = {"Bank": (0.3, 0.4, 0.3), "Telecom": (0.025, 0.025, 0.95),
          "Market-1": (0.1, 0.8, 0.1), "Market-2": (0.1, 0.8, 0.1)}


def telecom_cw(entity):
    import re as _re
    m = _re.match(r"^(os|docker|db)_\d+$", entity)
    return {"db": 1.0, "os": 0.9, "docker": 0.85}.get(m.group(1), 0.5) if m else 0.5


def load_cand(dataset):
    d = {}
    with open(os.path.join(HERE, "results", "score_cache", f"{dataset}.jsonl")) as f:
        for line in f:
            r = json.loads(line)
            if r.get("status") == "ok":
                d[r["idx"]] = r.get("cand_rows") or {}
    return d


def load_rht(dataset):
    d = {}
    with open(os.path.join(HERE, "results", "score_cache", f"{dataset}_pcsd.jsonl")) as f:
        for line in f:
            r = json.loads(line)
            if r.get("status") == "ok":
                d[r["idx"]] = r.get("rht_scores") or {}
    return d


def main():
    for dataset in ["Bank", "Telecom", "Market-1", "Market-2"]:
        cand = load_cand(dataset)
        rht = load_rht(dataset)
        records = od.load_records(dataset)
        w_t, w_topo, w_c = BASE_W[dataset]
        print(f"\n=== {dataset} (n={len(records)}) ===")
        print("W       hit@1   hit@3")
        for W in W_GRID:
            h1 = h3 = 0
            n = 0
            for idx in range(len(records)):
                if idx not in cand or idx not in rht:
                    continue
                rows, scores = cand[idx], rht[idx]
                if not rows:
                    continue
                n += 1
                vals = [float(scores.get(e, 0.0)) for e in rows]
                v_min, v_max = min(vals), max(vals)
                fused = []
                for i, (e, row) in enumerate(rows.items()):
                    base = (w_t * row["time_score"] + w_topo * row["topology_score"]
                            + w_c * row["count_score"])
                    norm = ((float(scores.get(e, 0.0)) - v_min) / (v_max - v_min)) if v_max > v_min else 0.0
                    cw = telecom_cw(e) if dataset == "Telecom" else row.get("component_weight", 1.0)
                    fused.append((e, (base + W * norm) / (w_t + w_topo + w_c + W) * cw, i))
                # NOTE: divide by the sum of all four weights (paper Eq. 4)
                fused.sort(key=lambda x: (-x[1], x[2]))
                ranking = [e for e, _, _ in fused]
                gt = records.iloc[idx]["component"]
                r = ranking.index(gt) + 1 if gt in ranking else None
                h1 += int(r == 1)
                h3 += int(r is not None and r <= 3)
            print(f"{W:<7} {h1 / n:.4f}  {h3 / n:.4f}")


if __name__ == "__main__":
    main()
