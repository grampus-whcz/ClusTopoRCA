#!/usr/bin/env python
"""X2: Leave-one-system-out (LOSO) recheck of the W_causal choice.

Audit finding (M2): sweep_w_pcsd.py sweeps W_causal on the FULL query set of
every dataset -- i.e., on the reported test set. This script re-does the
selection honestly: for each held-out system, select W* on the remaining
systems only (macro hit@1; ties -> macro hit@3 -> smaller W), then evaluate
W* on the held-out system. Market-1 and Market-2 share origin, so we also
run a grouped variant where {Market-1, Market-2} form one fold.

Fusion replay is byte-identical to sweep_w_pcsd.py (same caches, same
formula, same tie-break by candidate order). No LLM calls.

Outputs: results/rev1_audit/w_causal_loso.csv + printed summary.
"""
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import openrca_data as od  # noqa: E402

W_GRID = [0.0, 0.1, 0.3, 0.5, 0.7, 1.0, 1.5, 2.0]
BASE_W = {"Bank": (0.3, 0.4, 0.3), "Telecom": (0.025, 0.025, 0.95),
          "Market-1": (0.1, 0.8, 0.1), "Market-2": (0.1, 0.8, 0.1)}
DATASETS = ["Bank", "Telecom", "Market-1", "Market-2"]
OUTDIR = os.path.join(HERE, "results", "rev1_audit")
os.makedirs(OUTDIR, exist_ok=True)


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


def rank_dataset(dataset, W):
    """Return (hit1, hit3, n) for one dataset at weight W (identical replay)."""
    cand, rht = CAND[dataset], RHT[dataset]
    records = RECORDS[dataset]
    w_t, w_topo, w_c = BASE_W[dataset]
    h1 = h3 = n = 0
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
        fused.sort(key=lambda x: (-x[1], x[2]))
        ranking = [e for e, _, _ in fused]
        gt = records.iloc[idx]["component"]
        r = ranking.index(gt) + 1 if gt in ranking else None
        h1 += int(r == 1)
        h3 += int(r is not None and r <= 3)
    return h1, h3, n


def select_w(train_datasets, grid_metrics):
    """Predeclared rule: max macro hit@1 -> max macro hit@3 -> smaller W."""
    best = None
    for W in W_GRID:
        m1 = sum(grid_metrics[d][W][0] / grid_metrics[d][W][2] for d in train_datasets) / len(train_datasets)
        m3 = sum(grid_metrics[d][W][1] / grid_metrics[d][W][2] for d in train_datasets) / len(train_datasets)
        key = (m1, m3, -W)
        if best is None or key > best[0]:
            best = (key, W, m1, m3)
    return best[1], best[2], best[3]


def main():
    global CAND, RHT, RECORDS
    CAND = {d: load_cand(d) for d in DATASETS}
    RHT = {d: load_rht(d) for d in DATASETS}
    RECORDS = {d: od.load_records(d) for d in DATASETS}

    # full grid per dataset
    grid = {d: {} for d in DATASETS}
    for d in DATASETS:
        for W in W_GRID:
            grid[d][W] = rank_dataset(d, W)

    print("=== Per-dataset grid (hit@1 / hit@3, n) ===")
    for d in DATASETS:
        n = grid[d][W_GRID[0]][2]
        print(f"\n{d} (n={n})")
        for W in W_GRID:
            h1, h3, _ = grid[d][W]
            print(f"  W={W:<4} {h1 / n:.4f} / {h3 / n:.4f}")

    out_rows = []

    # --- ungrouped LOSO (4 folds) ---
    print("\n=== LOSO (ungrouped, 4 folds) ===")
    for held in DATASETS:
        train = [d for d in DATASETS if d != held]
        w_star, m1, m3 = select_w(train, grid)
        h1, h3, n = grid[held][w_star]
        h1_ref, h3_ref, _ = grid[held][1.0]
        print(f"held={held:<9} W*={w_star:<4} (train macro {m1:.4f}/{m3:.4f})  "
              f"held-out hit@1={h1 / n:.4f} hit@3={h3 / n:.4f}  "
              f"[W=1.0: {h1_ref / n:.4f}/{h3_ref / n:.4f}]")
        out_rows.append({"scheme": "loso_ungrouped", "held_out": held,
                         "W_star": w_star, "train_macro_hit1": round(m1, 4),
                         "train_macro_hit3": round(m3, 4),
                         "held_hit1": round(h1 / n, 4), "held_hit3": round(h3 / n, 4),
                         "held_hit1_at_W1.0": round(h1_ref / n, 4),
                         "held_hit3_at_W1.0": round(h3_ref / n, 4), "n": n})

    # --- grouped LOSO (3 folds; Market cloudbeds as one correlated group) ---
    print("\n=== LOSO (grouped; Market-1+2 as one group) ===")
    groups = {"Bank": ["Bank"], "Telecom": ["Telecom"],
              "Market": ["Market-1", "Market-2"]}
    for held_name, held_ds in groups.items():
        train = [d for name, ds in groups.items() if name != held_name for d in ds]
        w_star, m1, m3 = select_w(train, grid)
        for d in held_ds:
            h1, h3, n = grid[d][w_star]
            h1_ref, h3_ref, _ = grid[d][1.0]
            print(f"held={d:<9} W*={w_star:<4} (train macro {m1:.4f}/{m3:.4f})  "
                  f"held-out hit@1={h1 / n:.4f} hit@3={h3 / n:.4f}  "
                  f"[W=1.0: {h1_ref / n:.4f}/{h3_ref / n:.4f}]")
            out_rows.append({"scheme": "loso_grouped", "held_out": d,
                             "W_star": w_star, "train_macro_hit1": round(m1, 4),
                             "train_macro_hit3": round(m3, 4),
                             "held_hit1": round(h1 / n, 4), "held_hit3": round(h3 / n, 4),
                             "held_hit1_at_W1.0": round(h1_ref / n, 4),
                             "held_hit3_at_W1.0": round(h3_ref / n, 4), "n": n})

    # --- oracle summary: what does test-set selection look like (for the record)
    print("\n=== For the record: test-set selection (current paper procedure) ===")
    train = DATASETS
    w_star, m1, m3 = select_w(train, grid)
    print(f"W* selected on ALL FOUR test datasets = {w_star} "
          f"(macro {m1:.4f}/{m3:.4f})")

    with open(os.path.join(OUTDIR, "w_causal_loso.csv"), "w", newline="",
              encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()))
        w.writeheader()
        w.writerows(out_rows)
    print("\nwritten:", os.path.join(OUTDIR, "w_causal_loso.csv"))


if __name__ == "__main__":
    main()
