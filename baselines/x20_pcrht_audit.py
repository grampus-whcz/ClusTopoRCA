#!/usr/bin/env python
"""X20 (M5 wrap-up): PC+RHT small-sample failure audit + online-protocol control.

Part A (audit, paper config pre=30, post=10): per dataset, instrument every
RHT regression fit (monkey-patched ANMRegressor.score) and record
  - number of fits, fits without parents (self z-score fallback)
  - rank-deficient design matrices (rank < min(n, p))
  - ill-conditioned fits (cond(X) > 1e10)
  - median condition number / parent count
Part B (online control, pre=30, post=0): the KPI frame covers only data up to
the end of the query window (no post-window telemetry), answering whether the
causal dimension survives without retrospective data.

Reuses X6 machinery (causal_pc_rht / fuse / load_cand). No LLM calls.
Outputs (results/rev1_audit/):
  x20_pcrht_audit.csv            one row per (dataset, post_minutes)
  x20_query_hits_{ds}_post{p}.jsonl   per-query hit records
"""
import argparse
import json
import os
import sys
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import openrca_data as od  # noqa: E402
import offline_scorer as osf  # noqa: E402
import core.circa as circa  # noqa: E402
from x6_pcrht_rev1 import causal_pc_rht, fuse, load_cand  # noqa: E402

OUTDIR = os.path.join(HERE, "results", "rev1_audit")
os.makedirs(OUTDIR, exist_ok=True)

# --------------------------------------------------------------------------
# Part A instrumentation
# --------------------------------------------------------------------------
REG = {"fits": 0, "no_parents": 0, "rank_def": 0, "ill_cond": 0,
       "exceptions": 0, "conds": [], "n_parents": []}


class AuditANM(circa.ANMRegressor):
    def score(self, train_x, test_x, train_y, test_y):
        REG["fits"] += 1
        try:
            X = np.asarray(train_x, dtype=float)
            if X.ndim == 1:
                X = X.reshape(-1, 1)
            p = X.shape[1]
            REG["n_parents"].append(p)
            if p == 0:
                REG["no_parents"] += 1
            else:
                r = np.linalg.matrix_rank(X)
                if r < min(X.shape):
                    REG["rank_def"] += 1
                if X.shape[0] >= 2:
                    c = float(np.linalg.cond(X))
                    REG["conds"].append(c)
                    if not np.isfinite(c) or c > 1e10:
                        REG["ill_cond"] += 1
        except Exception:
            REG["exceptions"] += 1
        return super().score(train_x=train_x, test_x=test_x,
                             train_y=train_y, test_y=test_y)


circa.ANMRegressor = AuditANM


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--post-minutes", type=int, default=10)
    args = ap.parse_args()
    ds, post = args.dataset, args.post_minutes

    records = od.load_records(ds)
    queries = od.load_queries(ds)
    inventory = od.candidate_inventory(ds)
    cand = load_cand(ds)
    frame_cache = {}

    fout = open(os.path.join(OUTDIR, f"x20_query_hits_{ds}_post{post}.jsonl"), "w")
    h1 = h3 = n = n_fb = 0
    pc_rows, pc_cols, pc_edges, pc_undir = [], [], [], []
    t_ds = time.time()
    for idx in range(len(records)):
        if idx not in cand:
            continue
        rrow, qrow = records.iloc[idx], queries.iloc[idx]
        ws, we = od.parse_window(qrow["instruction"])
        gt = rrow["component"]
        try:
            df, col2entity = od.build_frame(ds, ws, we, pre_minutes=30,
                                            post_minutes=post,
                                            cache=frame_cache)
            sli_col = od.select_sli(df, ds, ws, we)
            inject_time = od.detect_inject_time(df, sli_col, ws, we)
            mid = ws + (we - ws) // 2
            fb = int(inject_time == mid)
            df_f = od.prefilter_entities(df, col2entity, ws, we, max_entities=20,
                                         force_cols=[sli_col] if sli_col else [])
            scores, st = causal_pc_rht(ds, df_f, col2entity, inject_time, inventory)
            pc_rows.append(st["n_pc_rows"]); pc_cols.append(st["n_pc_cols"])
            pc_edges.append(st["n_edges"]); pc_undir.append(st["n_undirected"])
            n_fb += fb
            rank = fuse(ds, cand[idx], scores)
            ok1 = int(rank is not None and rank[:1] == [gt])
            ok3 = int(rank is not None and gt in (rank[:3] if rank else []))
            h1 += ok1; h3 += ok3; n += 1
            fout.write(json.dumps({"idx": idx, "hit@1": ok1, "hit@3": ok3,
                                   "anchor_fallback": fb,
                                   "n_pc_rows": st["n_pc_rows"],
                                   "n_pc_cols": st["n_pc_cols"],
                                   "n_edges": st["n_edges"],
                                   "n_undirected": st["n_undirected"]}) + "\n")
        except Exception as e:
            fout.write(json.dumps({"idx": idx, "error": f"{type(e).__name__}: {e}"}) + "\n")
        if idx % 20 == 0:
            print(f"[{ds}/post{post} idx={idx}] h1={h1}/{n} "
                  f"({time.time()-t_ds:.0f}s)", flush=True)
    fout.close()

    def med(x, d=1):
        return round(float(np.median(x)), d) if x else None

    row = {"dataset": ds, "post_minutes": post,
           "hit1": round(h1 / max(n, 1), 4), "hit3": round(h3 / max(n, 1), 4),
           "n": n, "n_anchor_fallback": n_fb,
           "pc_rows_med": med(pc_rows, 0), "pc_cols_med": med(pc_cols),
           "pc_edges_med": med(pc_edges), "undirected_frac": med(
               [u / e if e else np.nan for u, e in zip(pc_undir, pc_edges)], 3),
           "reg_fits": REG["fits"],
           "reg_no_parents_frac": round(REG["no_parents"] / max(REG["fits"], 1), 4),
           "reg_rank_def_frac": round(REG["rank_def"] / max(REG["fits"], 1), 4),
           "reg_ill_cond_frac": round(REG["ill_cond"] / max(REG["fits"], 1), 4),
           "reg_cond_med": med(REG["conds"], 1),
           "reg_parents_med": med(REG["n_parents"], 1),
           "reg_exceptions": REG["exceptions"]}
    print("\n=== SUMMARY ===")
    print(json.dumps(row, ensure_ascii=False, indent=1))
    import csv
    sp = os.path.join(OUTDIR, "x20_pcrht_audit.csv")
    exists = os.path.exists(sp)
    with open(sp, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(row.keys()))
        if not exists:
            w.writeheader()
        w.writerow(row)
    print("appended:", sp)


if __name__ == "__main__":
    main()
