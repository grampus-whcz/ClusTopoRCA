#!/usr/bin/env python
"""Build per-query causal-score caches with the paper-faithful configuration:
PC-learned causal graph (§3.3) + RHT anchored at the SLI-detected alert time
(detect_inject_time; the CIRCA_det protocol — no ground-truth leakage).

Output: results/score_cache/{dataset}_pcsd.jsonl
  each record: idx, status, rht_scores {entity: score}, sli, inject_time

Usage: python build_cache_pc_slidet.py --dataset Bank [--start 0] [--end N]
"""
import argparse
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import openrca_data as od  # noqa: E402

CACHE_DIR = os.path.join(HERE, "results", "score_cache")


def one(dataset, idx, ws, we, inventory, cache):
    from core.circa import _drop_degenerate, pc_default, rht
    df, col2entity = od.build_frame(dataset, ws, we, pre_minutes=30,
                                    post_minutes=10, cache=cache)
    sli_col = od.select_sli(df, dataset, ws, we)
    inject_time = od.detect_inject_time(df, sli_col, ws, we)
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
    ranks = rht(adj, int(inject_time), frame)
    ent_score = {}
    for col, score in ranks:
        ent = col2entity.get(col)
        if ent is None or ent not in inventory:
            continue
        ent_score[ent] = max(ent_score.get(ent, 0.0), float(score))
    return ent_score, sli_col, inject_time


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--end", type=int, default=None)
    args = ap.parse_args()

    os.makedirs(CACHE_DIR, exist_ok=True)
    out = os.path.join(CACHE_DIR, f"{args.dataset}_pcsd.jsonl")
    records = od.load_records(args.dataset)
    queries = od.load_queries(args.dataset)
    inventory = od.candidate_inventory(args.dataset)
    end = len(records) if args.end is None else min(args.end, len(records))

    done = set()
    if os.path.exists(out):
        with open(out) as f:
            for line in f:
                try:
                    done.add(json.loads(line)["idx"])
                except Exception:
                    pass

    cache = {}
    with open(out, "a") as fout:
        for idx in range(args.start, end):
            if idx in done:
                continue
            ws, we = od.parse_window(queries.iloc[idx]["instruction"])
            t0 = time.time()
            try:
                scores, sli, it = one(args.dataset, idx, ws, we, inventory, cache)
                rec = {"idx": idx, "dataset": args.dataset, "status": "ok",
                       "anchor": "sli_det", "sli": sli, "inject_time": it,
                       "rht_scores": scores}
            except Exception as e:
                rec = {"idx": idx, "dataset": args.dataset, "status": "error",
                       "error": f"{type(e).__name__}: {e}"}
            rec["cache_runtime_s"] = round(time.time() - t0, 2)
            fout.write(json.dumps(rec, default=lambda o: int(o) if isinstance(o, np.integer) else float(o)) + "\n")
            fout.flush()
            print(f"[done] idx={idx} status={rec['status']} rt={rec['cache_runtime_s']}s", flush=True)
    print("written:", out)


if __name__ == "__main__":
    main()
