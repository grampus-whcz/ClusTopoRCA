#!/usr/bin/env python
"""X6 (M5): PC+RHT window verification + history sweep + structure variants.

Per query, rebuilds the KPI frame with configurable history length, runs the
paper's PC+RHT causal scoring (core.circa, fisher-z default), records sample
sizes / orientation / fallback statistics, re-fuses with the heuristic block
(W_causal=1.0, sweep_w_pcsd replay) and reports hit@1/hit@3.

Settings:
  --pre-minutes {15,30,60,120}   history before the query window (paper: 30)
  --variant {pc,empty,fixed}     pc = paper; empty = no parents (self z-score);
                                 fixed = static topology parents + RHT
No LLM calls.

Outputs (results/rev1_audit/):
  pcrht_sweep.csv      one row per (dataset, variant, pre_minutes) with
                       hit@1/hit@3 + failure/fallback stats
  pcrht_query_stats_{ds}_{variant}_{pre}.csv   per-query details
"""
import argparse
import csv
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
from core.circa import _drop_degenerate, pc_default, rht  # noqa: E402
from sklearn.linear_model import LinearRegression  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402

OUTDIR = os.path.join(HERE, "results", "rev1_audit")
os.makedirs(OUTDIR, exist_ok=True)

BASE_W = {"Bank": (0.3, 0.4, 0.3), "Telecom": (0.025, 0.025, 0.95),
          "Market-1": (0.1, 0.8, 0.1), "Market-2": (0.1, 0.8, 0.1)}
W_CAUSAL = 1.0
POST_MIN = 10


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


def fuse(dataset, cand_rows, rht_scores):
    if not cand_rows:
        return None
    w_t, w_topo, w_c = BASE_W[dataset]
    vals = [float(rht_scores.get(e, 0.0)) for e in cand_rows]
    v_min, v_max = min(vals), max(vals)
    fused = []
    for i, (e, row) in enumerate(cand_rows.items()):
        base = (w_t * row["time_score"] + w_topo * row["topology_score"]
                + w_c * row["count_score"])
        norm = ((float(rht_scores.get(e, 0.0)) - v_min) / (v_max - v_min)) \
            if v_max > v_min else 0.0
        cw = telecom_cw(e) if dataset == "Telecom" else row.get("component_weight", 1.0)
        fused.append((e, (base + W_CAUSAL * norm) / (w_t + w_topo + w_c + W_CAUSAL) * cw, i))
    fused.sort(key=lambda x: (-x[1], x[2]))
    return [e for e, _, _ in fused]


def causal_pc_rht(dataset, df_f, col2entity, inject_time, inventory):
    """Paper's PC+RHT pipeline on a prefiltered frame. Returns (scores, stats)."""
    time_col = df_f["time"]
    pc_input = df_f.drop(columns=["time"])
    n_cols_raw = pc_input.shape[1]
    pc_input = _drop_degenerate(pc_input)
    pc_input = pc_input.dropna(axis=0)
    np.random.seed(0)
    adj = pc_default(pc_input)
    n_edge, n_undirected = 0, 0
    p = adj.shape[0]
    for a in range(p):
        for b in range(a + 1, p):
            if not (adj[a, b] == 0 and adj[b, a] == 0):
                n_edge += 1
                if adj[a, b] == -1 and adj[b, a] == -1:
                    n_undirected += 1
    frame = pc_input.copy()
    frame["time"] = time_col.loc[pc_input.index] if not pc_input.index.equals(
        time_col.index) else time_col
    ranks = rht(adj, int(inject_time), frame)
    ent_score = {}
    for col, score in ranks:
        ent = col2entity.get(col)
        if ent is None or ent not in inventory:
            continue
        ent_score[ent] = max(ent_score.get(ent, 0.0), float(score))
    stats = {"n_pc_rows": int(pc_input.shape[0]), "n_pc_cols_raw": int(n_cols_raw),
             "n_pc_cols": int(pc_input.shape[1]),
             "n_edges": n_edge, "n_undirected": n_undirected}
    return ent_score, stats


def _entity_parents_topo(dataset, anomalies):
    """Static/dynamic topology graph -> {inventory_entity: set(parent entities)}.

    Edge u->v means 'u depends on v'; parents of e are its successors
    (the dependencies that could explain e's anomalies)."""
    scorer = osf.get_scorer(dataset)
    if hasattr(scorer, "_build_topology"):
        G = scorer._build_topology(anomalies)
    else:
        G = scorer.topology
    parents = {n: set(G.successors(n)) for n in G.nodes}
    return parents


def causal_variant(dataset, df_f, col2entity, inject_time, inventory, variant,
                   anomalies):
    """empty: no parents (self z-score). fixed: static topology parents."""
    time_col = df_f["time"]
    data = df_f.drop(columns=["time"])
    cols = list(data.columns)
    train_mask = time_col < inject_time
    test_mask = (time_col >= inject_time) & (time_col <= inject_time + 300)
    if train_mask.sum() < 5:
        train_mask = time_col <= inject_time
    ent2cols = {}
    for c in cols:
        ent2cols.setdefault(col2entity.get(c), []).append(c)
    topo_parents = _entity_parents_topo(dataset, anomalies) if variant == "fixed" else {}
    inv = set(inventory)
    ent_score, n_with_parents = {}, 0
    for ent, ecols in ent2cols.items():
        if ent is None or ent not in inv:
            continue
        if variant == "fixed":
            cand = osf.map_to_inventory(ent, inventory) or ent
            pset = topo_parents.get(cand, set())
            pcols = [c for p in pset for c in ent2cols.get(p, [])]
            pcols += [c for p in pset
                      for c in ent2cols.get(osf.map_to_inventory(p, inventory), [])]
            pcols = sorted(set(pcols))
        else:
            pcols = []
        best = 0.0
        for c in ecols:
            y = data[c].to_numpy(dtype=float)
            y_tr, y_te = y[train_mask.to_numpy()], y[test_mask.to_numpy()]
            if len(y_te) == 0:
                continue
            if pcols:
                X = data[pcols].to_numpy(dtype=float)
                X_tr, X_te = X[train_mask.to_numpy()], X[test_mask.to_numpy()]
                try:
                    reg = LinearRegression().fit(X_tr, y_tr)
                    resid_tr = y_tr - reg.predict(X_tr)
                    resid_te = y_te - reg.predict(X_te)
                except Exception:
                    resid_tr, resid_te = y_tr, y_te
            else:
                resid_tr, resid_te = y_tr, y_te
            sc = StandardScaler().fit(resid_tr.reshape(-1, 1))
            z = sc.transform(resid_te.reshape(-1, 1)).ravel()
            s = float(np.max(np.abs(z))) if len(z) else 0.0
            best = max(best, s)
        ent_score[ent] = best
        if pcols:
            n_with_parents += 1
    stats = {"n_entities_with_parents": n_with_parents}
    return ent_score, stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--pre-minutes", type=int, default=30)
    ap.add_argument("--variant", choices=["pc", "empty", "fixed"], default="pc")
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()
    ds, pre, variant = args.dataset, args.pre_minutes, args.variant

    records = od.load_records(ds)
    queries = od.load_queries(ds)
    inventory = od.candidate_inventory(ds)
    cand = load_cand(ds)
    frame_cache = {}

    qstats = []
    h1 = h3 = n = 0
    n_anchor_fallback = n_sli_none = n_empty_scores = 0
    runtimes = []

    end = len(records) if args.limit is None else min(args.limit, len(records))
    for idx in range(end):
        if idx not in cand:
            continue
        rrow, qrow = records.iloc[idx], queries.iloc[idx]
        ws, we = od.parse_window(qrow["instruction"])
        gt = rrow["component"]
        t0 = time.time()
        try:
            df, col2entity = od.build_frame(ds, ws, we, pre_minutes=pre,
                                            post_minutes=POST_MIN, cache=frame_cache)
            sli_col = od.select_sli(df, ds, ws, we)
            inject_time = od.detect_inject_time(df, sli_col, ws, we)
            mid = ws + (we - ws) // 2
            anchor_fb = int(inject_time == mid)
            df_f = od.prefilter_entities(df, col2entity, ws, we, max_entities=20,
                                         force_cols=[sli_col] if sli_col else [])
            if variant == "pc":
                scores, st = causal_pc_rht(ds, df_f, col2entity, inject_time, inventory)
            else:
                anomalies = osf.LOADERS[ds](ws, we)
                scores, st = causal_variant(ds, df_f, col2entity, inject_time,
                                            inventory, variant, anomalies)
            st.update({"idx": idx, "anchor_fallback": anchor_fb,
                       "sli_none": int(sli_col is None),
                       "n_scored_entities": len(scores)})
            qstats.append(st)
            n_anchor_fallback += anchor_fb
            n_sli_none += int(sli_col is None)
            n_empty_scores += int(len(scores) == 0)
            rank = fuse(ds, cand[idx], scores)
            n += 1
            h1 += int(rank is not None and rank[:1] == [gt])
            h3 += int(rank is not None and gt in rank[:3])
        except Exception as e:
            qstats.append({"idx": idx, "error": f"{type(e).__name__}: {e}"})
        runtimes.append(time.time() - t0)
        if idx % 10 == 0:
            print(f"[{ds}/{variant}/pre{pre} idx={idx}] "
                  f"h1={h1}/{n} rt={runtimes[-1]:.1f}s", flush=True)

    row = {"dataset": ds, "variant": variant, "pre_minutes": pre,
           "hit1": round(h1 / max(n, 1), 4), "hit3": round(h3 / max(n, 1), 4),
           "n": n, "n_anchor_fallback": n_anchor_fallback,
           "n_sli_none": n_sli_none, "n_empty_scores": n_empty_scores,
           "mean_runtime_s": round(float(np.mean(runtimes)), 2)}
    if variant == "pc" and qstats:
        qs = pd.DataFrame(qstats)
        for k in ["n_pc_rows", "n_pc_cols", "n_edges", "n_undirected"]:
            if k in qs:
                row[f"mean_{k}"] = round(qs[k].mean(), 2)
                row[f"min_{k}"] = int(qs[k].min())
    print("\n=== SUMMARY ===")
    print(json.dumps(row, ensure_ascii=False, indent=1))

    sp = os.path.join(OUTDIR, "pcrht_sweep.csv")
    exists = os.path.exists(sp)
    with open(sp, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(row.keys()))
        if not exists:
            w.writeheader()
        w.writerow(row)
    pd.DataFrame(qstats).to_csv(
        os.path.join(OUTDIR, f"pcrht_query_stats_{ds}_{variant}_{pre}.csv"),
        index=False)
    print("appended:", sp)


if __name__ == "__main__":
    main()
