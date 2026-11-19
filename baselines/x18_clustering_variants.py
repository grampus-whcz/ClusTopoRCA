#!/usr/bin/env python
"""X18: clustering-strategy ablation (reviewer request, rev1).

Compares the full pipeline's DBSCAN temporal clustering against alternative
event-isolation strategies, everything else identical (downstream scorer,
candidate inventory, RHT fusion W_causal=1.0, seven-task protocol):

  full   DBSCAN(eps=60s, min_samples=3) on anomaly timestamps (paper config)
  fixed  single fixed trailing window: anomalies of the last 5 min of the
         query window (no adaptive isolation at all)
  equal  equal-width segmentation: the 30-min query window split into 6
         5-min segments, each non-empty segment treated as one event
  topo   topology-aware clustering: temporal DBSCAN(eps=120s) first, then
         each cluster split by weakly-connected components of the anomalous
         entities in the scorer's global topology graph

The causal dimension is replayed from the frozen per-query cache
(results/score_cache/{ds}_pcsd.jsonl, identical to X7) -- it is computed
over the whole window and is independent of the clustering variant.

No LLM calls. Outputs (results/rev1_audit/):
  x18_clustering_variants.csv      per-variant hit@1 + 7-task C/P/T + McNemar vs full
  x18_wo_llm_{variant}_{ds}.jsonl  per-query records (seven-task replayable)
"""
import json
import math
import os
import sys
import time
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, REPO)
sys.path.insert(0, "/root/shared-nvme/work/timeSeries/OmniTransfer_new1")

import networkx as nx  # noqa: E402

import openrca_data as od  # noqa: E402
import offline_scorer as osf  # noqa: E402

from main.evaluate import evaluate  # noqa: E402

OUTDIR = os.path.join(HERE, "results", "rev1_audit")
os.makedirs(OUTDIR, exist_ok=True)

DATASETS = ["Bank", "Telecom", "Market-1", "Market-2"]
VARIANTS = ["full", "fixed", "equal", "topo"]

SEG_SECONDS = 300      # equal-width segment length (5 min)
FIXED_SECONDS = 300    # fixed trailing window length (5 min)
TOPO_EPS = 120         # relaxed temporal radius for the topo-aware variant

BASE_W = {"Bank": (0.3, 0.4, 0.3), "Telecom": (0.025, 0.025, 0.95),
          "Market-1": (0.1, 0.8, 0.1), "Market-2": (0.1, 0.8, 0.1)}
W_CAUSAL = 1.0


# --------------------------------------------------------------------------
# clustering variants (drop-in replacements for osf.dbscan_clusters)
# --------------------------------------------------------------------------
def cluster_full(anomalies, eps=None, min_samples=None):
    return osf.dbscan_clusters(
        anomalies, eps=osf.DBSCAN_EPS_SECONDS,
        min_samples=osf.DBSCAN_MIN_SAMPLES)


def make_fixed(ws, we):
    def fn(anomalies, eps=None, min_samples=None):
        cut = we - FIXED_SECONDS
        cl = [a for a in anomalies if a["ts"] >= cut]
        return ([cl] if cl else [], [])
    return fn


def make_equal(ws, we):
    def fn(anomalies, eps=None, min_samples=None):
        clusters, t = [], ws
        while t < we:
            seg = [a for a in anomalies if t <= a["ts"] < t + SEG_SECONDS]
            if seg:
                clusters.append(seg)
            t += SEG_SECONDS
        return clusters, []
    return fn


def make_topo(dataset):
    def fn(anomalies, eps=None, min_samples=None):
        clusters, _ = osf.dbscan_clusters(
            anomalies, eps=TOPO_EPS, min_samples=osf.DBSCAN_MIN_SAMPLES)
        scorer = osf.get_scorer(dataset)
        G = getattr(scorer, "topology", None)
        if G is None:
            G = scorer._build_topology(anomalies)
        out = []
        for cl in clusters:
            ents = {a["entity"] for a in cl}
            sub = G.subgraph([e for e in ents if e in G])
            comp_map = {}
            for i, comp in enumerate(nx.weakly_connected_components(sub)):
                for e in comp:
                    comp_map[e] = i
            groups = defaultdict(list)
            for a in cl:
                e = a["entity"]
                groups[comp_map.get(e, ("iso", e))].append(a)
            out.extend(groups.values())
        return out, []
    return fn


# --------------------------------------------------------------------------
# fusion (identical to run_offline_variants.fuse_scores, w_rht = 1.0)
# --------------------------------------------------------------------------
def _telecom_cw(entity):
    import re as _re
    m = _re.match(r"^(os|docker|db)_\d+$", entity)
    return osf.TELECOM_COMPONENT_WEIGHTS.get(m.group(1), 0.5) if m else 0.5


def component_weight_of(dataset, entity):
    if dataset == "Telecom":
        return _telecom_cw(entity)
    return 1.0


def fuse_full(dataset, cand_rows, rht_scores, inventory):
    w_t, w_topo, w_c = BASE_W[dataset]
    w_rht = W_CAUSAL
    entities = (set(cand_rows) | set(rht_scores)) & set(inventory)
    if not entities:
        return []
    vals = [rht_scores.get(e, 0.0) for e in entities]
    v_min, v_max = min(vals), max(vals)
    if v_max > v_min:
        rht_norm = {e: (rht_scores.get(e, 0.0) - v_min) / (v_max - v_min)
                    for e in entities}
    else:
        rht_norm = {e: (1.0 if v_max > 0 else 0.0) for e in entities}
    denom = w_t + w_topo + w_c + w_rht
    scored = []
    for e in entities:
        row = cand_rows.get(e)
        t = row["time_score"] if row else 0.0
        topo = row["topology_score"] if row else 0.0
        cnt = row["count_score"] if row else 0.0
        cw = component_weight_of(dataset, e)
        fused = (w_t * t + w_topo * topo + w_c * cnt
                 + w_rht * rht_norm[e]) / denom * cw
        scorer_rank = list(cand_rows).index(e) if e in cand_rows \
            else len(cand_rows)
        scored.append((e, fused, scorer_rank))
    scored.sort(key=lambda x: (-x[1], x[2], x[0]))
    return [e for e, _, _ in scored]


# --------------------------------------------------------------------------
# seven-task replay (identical to score_wo_llm_seven_tasks.py)
# --------------------------------------------------------------------------
def build_prediction(rec):
    import pandas as pd
    time_str = ""
    if rec.get("pred_time"):
        time_str = pd.to_datetime(int(rec["pred_time"]), unit="s", utc=True) \
            .tz_convert("Asia/Shanghai").strftime("%Y-%m-%d %H:%M:%S")
    fields = {}
    if time_str:
        fields["root cause occurrence datetime"] = time_str
    if rec.get("top1"):
        fields["root cause component"] = rec["top1"]
    if rec.get("pred_reason"):
        fields["root cause reason"] = rec["pred_reason"]
    return json.dumps(fields, ensure_ascii=False)


def load_cache(name):
    d = {}
    path = os.path.join(HERE, "results", "score_cache", name)
    with open(path) as f:
        for line in f:
            r = json.loads(line)
            if r.get("status") == "ok":
                d[r["idx"]] = r
    return d


def binom_p2(b, c):
    if b + c == 0:
        return 1.0
    from math import comb
    n = b + c
    p = 0.0
    for k in range(0, min(b, c) + 1):
        p += comb(n, k)
    return min(1.0, p / 2 ** n)


def main():
    writers = {}
    fout = {}
    for v in VARIANTS:
        path = os.path.join(OUTDIR, f"x18_wo_llm_{v}.jsonl")
        fout[v] = open(path, "w")

    summary = {}   # (variant, dataset) -> dict
    per_query = {} # (variant, dataset) -> {idx: (correct01, partial01)}

    for ds in DATASETS:
        records = od.load_records(ds)
        queries = od.load_queries(ds)
        inventory = od.candidate_inventory(ds)
        modal_reason = records["reason"].mode().iloc[0]
        rht_cache = load_cache(f"{ds}_pcsd.jsonl")

        cluster_fns = {
            "full": lambda anoms, ws, we: cluster_full(anoms),
            "fixed": lambda anoms, ws, we: make_fixed(ws, we)(anoms),
            "equal": lambda anoms, ws, we: make_equal(ws, we)(anoms),
            "topo": lambda anoms, ws, we: make_topo(ds)(anoms),
        }

        res_by_v = {v: {} for v in VARIANTS}
        t_ds = time.time()
        for idx in range(len(records)):
            qrow = queries.iloc[idx]
            rrow = records.iloc[idx]
            ws, we = od.parse_window(qrow["instruction"])
            anomalies = osf.LOADERS[ds](ws, we)
            rht_scores = (rht_cache.get(idx) or {}).get("rht_scores") or {}
            gt = rrow["component"]
            sp = qrow["scoring_points"]

            for v in VARIANTS:
                t0 = time.time()
                try:
                    clusters, _ = cluster_fns[v](anomalies, ws, we)
                    scorer = osf.get_scorer(ds)
                    scored = []
                    for cl in clusters:
                        df = scorer.score_cluster(cl)
                        if df is not None and not df.empty:
                            scored.append((cl, df))
                    scored.sort(key=lambda t: len(t[0]), reverse=True)
                    cand_rows, cand_attrs = {}, {}
                    for cl, df in scored:
                        for _, row in df.iterrows():
                            ent = row["entity"]
                            if ent in cand_rows:
                                continue
                            cand_rows[ent] = {
                                k: row[k] for k in
                                ("final_score", "time_score", "topology_score",
                                 "count_score", "component_weight", "count",
                                 "earliest_ts")}
                            cand_attrs[ent] = row["attrs"]
                    # inventory-level candidate rows
                    inv_rows, inv_attrs = {}, {}
                    for ent in list(cand_rows):
                        cand = osf.map_to_inventory(ent, inventory)
                        if cand is not None and cand not in inv_rows:
                            inv_rows[cand] = cand_rows[ent]
                            inv_attrs[cand] = cand_attrs[ent]
                    ranked = fuse_full(ds, inv_rows, rht_scores, inventory)
                    top1 = ranked[0] if ranked else None
                    pred_time = min((a["ts"] for a in scored[0][0]),
                                    default=None) if scored else None
                    pred_reason = osf.predict_reason(
                        ds, inv_attrs.get(top1, {}), top1, modal_reason) \
                        if top1 else None
                    rec = {"idx": idx, "dataset": ds, "method": v,
                           "task_index": qrow["task_index"],
                           "gt_component": gt, "gt_time": int(rrow["timestamp"]),
                           "clusters": [len(c) for c, _ in scored],
                           "top1": top1, "pred_time": pred_time,
                           "pred_reason": pred_reason,
                           "hit@1": int(top1 == gt),
                           "runtime_s": round(time.time() - t0, 2),
                           "status": "ok"}
                except Exception as e:
                    rec = {"idx": idx, "dataset": ds, "method": v,
                           "task_index": qrow["task_index"],
                           "gt_component": gt,
                           "gt_time": int(rrow["timestamp"]),
                           "top1": None, "pred_time": None,
                           "pred_reason": None, "hit@1": 0,
                           "status": "error", "error": f"{type(e).__name__}: {e}"}
                res_by_v[v][idx] = rec
                fout[v].write(json.dumps(rec, ensure_ascii=False) + "\n")

                # seven-task score
                s = 0.0
                if rec["status"] == "ok":
                    try:
                        _, _, s = evaluate(build_prediction(rec), sp)
                    except Exception:
                        s = 0.0
                res_by_v[v][idx]["seven"] = s

            if idx % 20 == 0:
                print(f"[{ds}] idx={idx} ({time.time()-t_ds:.0f}s)",
                      flush=True)

        # aggregate
        for v in VARIANTS:
            recs = [r for r in res_by_v[v].values() if r["status"] == "ok"]
            n = len(recs)
            hit1 = sum(r["hit@1"] for r in recs) / n
            correct = sum(1 for r in recs if r["seven"] == 1.0) / n
            partial = sum(1 for r in recs if 0 < r["seven"] < 1.0) / n
            summary[(v, ds)] = {"variant": v, "dataset": ds, "n": n,
                                "hit@1": round(hit1, 4),
                                "correct": round(correct, 4),
                                "partial": round(partial, 4),
                                "total": round(correct + partial, 4)}

        # McNemar vs full
        for v in ("fixed", "equal", "topo"):
            b = c = 0
            for idx in res_by_v["full"]:
                f = res_by_v["full"][idx]
                o = res_by_v[v][idx]
                if f["status"] != "ok" or o["status"] != "ok":
                    continue
                if f["hit@1"] == 1 and o["hit@1"] == 0:
                    b += 1
                elif f["hit@1"] == 0 and o["hit@1"] == 1:
                    c += 1
            summary[(v, ds)]["mcnemar_b(full right)"] = b
            summary[(v, ds)]["mcnemar_c(var right)"] = c
            summary[(v, ds)]["binom_p2"] = round(binom_p2(b, c), 5)
            summary[("full", ds)]["mcnemar_b(full right)"] = ""
            summary[("full", ds)]["mcnemar_c(var right)"] = ""
            summary[("full", ds)]["binom_p2"] = ""

        print(f"[{ds}] done in {time.time()-t_ds:.0f}s: " +
              ", ".join(f"{v} hit@1={summary[(v,ds)]['hit@1']:.4f}"
                        for v in VARIANTS), flush=True)

    for v in VARIANTS:
        fout[v].close()

    import csv
    cols = ["variant", "dataset", "n", "hit@1", "correct", "partial",
            "total", "mcnemar_b(full right)", "mcnemar_c(var right)", "binom_p2"]
    out_csv = os.path.join(OUTDIR, "x18_clustering_variants.csv")
    with open(out_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for ds in DATASETS:
            for v in VARIANTS:
                w.writerow(summary[(v, ds)])
    print("wrote", out_csv)


if __name__ == "__main__":
    main()
