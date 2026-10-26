#!/usr/bin/env python
"""Rebuild the Bank score cache with the ws-anchored causal dimension.

The existing results/score_cache/Bank.jsonl was built by an earlier script
whose RHT was anchored at the ground-truth fault timestamp (inject_time ==
gt_time), i.e. privileged information. The current
causal_score_helper.compute_causal_scores anchors RHT at the query window
start (ws), matching the paper's description ("normal segment preceding the
fault window"). This driver reuses build_score_cache.cache_one and writes a
separate cache file (the old one is kept untouched for comparison).

Usage: python rebuild_cache_ws.py [--dataset Bank] [--start 0] [--end N]
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, "/root/shared-nvme/work/timeSeries/OmniTransfer_new1")

import openrca_data as od  # noqa: E402
import build_score_cache as bsc  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="Bank")
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--end", type=int, default=None)
    args = ap.parse_args()

    out = os.path.join(bsc.CACHE_DIR, f"{args.dataset}_ws.jsonl")
    records = od.load_records(args.dataset)
    queries = od.load_queries(args.dataset)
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
            rrow, qrow = records.iloc[idx], queries.iloc[idx]
            t0 = time.time()
            try:
                rec = bsc.cache_one(args.dataset, qrow, rrow, cache)
            except Exception as e:
                rec = {"idx": idx, "dataset": args.dataset, "status": "error",
                       "error": f"{type(e).__name__}: {e}"}
            rec["cache_runtime_s"] = round(time.time() - t0, 2)
            fout.write(json.dumps(rec, default=bsc._json_default) + "\n")
            fout.flush()
            print(f"[done] idx={idx} status={rec['status']} "
                  f"rt={rec['cache_runtime_s']}s", flush=True)
    print("written:", out)


if __name__ == "__main__":
    main()
