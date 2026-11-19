#!/usr/bin/env python
"""X19 (M10): decompose the clustering gain into "noise removal" vs
"analysis-window re-selection".

Motivation (reviewer M10): at eps=60s DBSCAN discards only 0.1%--1.0% of
records as noise, yet localization gains ~7.9 points on Bank. The gain cannot
come from deleting <1% of records; it must come from (a) re-anchoring the
analysis window to the selected event and/or (b) per-event candidate ranking
with cluster-priority merge.

Four variants, everything else identical to the deployed replay (scorer,
inventory, frozen RHT fusion W_causal=1.0, seven-task protocol):

  whole        no clustering: all anomalies scored as one cluster
               (= deployed w/o-clustering baseline)
  drop_noise   DBSCAN, then noise records deleted ONLY; all remaining records
               scored as ONE cluster (single global window, no per-cluster
               separation, no cluster-priority merge)
  win_reselect DBSCAN, then ALL records (incl. noise) restricted to the time
               span the deployed scorer would analyse for the largest cluster
               [anchor = START_IDX-th distinct ts of that cluster,
               anchor + cm minutes]; scored as one cluster
  full         deployed: per-cluster scoring + cluster-priority merge

Effects:  drop_noise - whole          = pure noise removal
          win_reselect - whole        = pure window re-selection
          full - win_reselect         = per-event separation / merge priority
          full - whole                = total (reproduces ~7.9 pt on Bank)

No LLM calls. Outputs (results/rev1_audit/):
  x19_noise_window_decomp.csv      per-variant hit@1 + 7-task C/P/T + McNemar
  x19_wo_llm_{variant}_{ds}.jsonl  per-query records (seven-task replayable)
  x19_diagnostics_{ds}.csv         per-query noise fraction / cluster stats
"""
import json
import os
import sys
import time
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, REPO)
sys.path.insert(0, "/root/shared-nvme/work/timeSeries/OmniTransfer_new1")

import openrca_data as od  # noqa: E402
import offline_scorer as osf  # noqa: E402

from main.evaluate import evaluate  # noqa: E402
from x18_clustering_variants import (  # noqa: E402
    fuse_full, build_prediction, load_cache, binom_p2,
    BASE_W, W_CAUSAL, component_weight_of)

OUTDIR = os.path.join(HERE, "results", "rev1_audit")
os.makedirs(OUTDIR, exist_ok=True)

DATASETS = ["Bank", "Telecom", "Market-1", "Market-2"]
VARIANTS = ["whole", "drop_noise", "win_reselect", "full"]

# scorer window constants (offline_scorer.py): (conc_minutes, start_idx)
WIN = {"Bank": (4, 2), "Telecom": (5, 2), "Market-1": (5, 0), "Market-2": (5, 0)}


# --------------------------------------------------------------------------
# variant transforms: anomalies -> (clusters, noise)
# --------------------------------------------------------------------------
def tf_whole(anomalies, ws, we, ds):
    return ([list(anomalies)], [])


def tf_drop_noise(anomalies, ws, we, ds):
    clusters, noise = osf.dbscan_clusters(
        anomalies, eps=osf.DBSCAN_EPS_SECONDS,
        min_samples=osf.DBSCAN_MIN_SAMPLES)
    kept = [a for cl in clusters for a in cl]
    return ([kept] if kept else [], noise)


def tf_win_reselect(anomalies, ws, we, ds):
    cm, start_idx = WIN[ds]
    clusters, noise = osf.dbscan_clusters(
        anomalies, eps=osf.DBSCAN_EPS_SECONDS,
        min_samples=osf.DBSCAN_MIN_SAMPLES)
    if not clusters:
        return ([], noise)
    cl = max(clusters, key=len)          # the event the deployed pipeline
    all_ts = sorted({a["ts"] for a in cl})   # would select & score first
    if not all_ts:
        return ([], noise)
    t_start = all_ts[start_idx] if start_idx < len(all_ts) else all_ts[-1]
    t_end = t_start + cm * 60
    kept = [a for a in anomalies if t_start <= a["ts"] <= t_end]
    return ([kept] if kept else [], noise)


def tf_full(anomalies, ws, we, ds):
    return osf.dbscan_clusters(
        anomalies, eps=osf.DBSCAN_EPS_SECONDS,
        min_samples=osf.DBSCAN_MIN_SAMPLES)


TRANSFORMS = {"whole": tf_whole, "drop_noise": tf_drop_noise,
              "win_reselect": tf_win_reselect, "full": tf_full}


def mcnemar(recs_a, recs_b):
    """paired exact two-sided binomial on discordant hit@1 (a vs b)."""
    b = c = 0
    for idx in recs_a:
        if recs_a[idx]["status"] != "ok" or recs_b[idx]["status"] != "ok":
            continue
        if recs_a[idx]["hit@1"] == 1 and recs_b[idx]["hit@1"] == 0:
            b += 1
        elif recs_a[idx]["hit@1"] == 0 and recs_b[idx]["hit@1"] == 1:
            c += 1
    return b, c, binom_p2(b, c)


def main():
    fout = {v: open(os.path.join(OUTDIR, f"x19_wo_llm_{v}.jsonl"), "w")
            for v in VARIANTS}
    summary = {}
    for ds in DATASETS:
        records = od.load_records(ds)
        queries = od.load_queries(ds)
        inventory = od.candidate_inventory(ds)
        modal_reason = records["reason"].mode().iloc[0]
        rht_cache = load_cache(f"{ds}_pcsd.jsonl")
        res_by_v = {v: {} for v in VARIANTS}
        diag = []
        t_ds = time.time()
        for idx in range(len(records)):
            qrow, rrow = queries.iloc[idx], records.iloc[idx]
            ws, we = od.parse_window(qrow["instruction"])
            anomalies = osf.LOADERS[ds](ws, we)
            rht_scores = (rht_cache.get(idx) or {}).get("rht_scores") or {}
            gt = rrow["component"]
            sp = qrow["scoring_points"]

            drow = {"idx": idx, "n_anom": len(anomalies)}
            for v in VARIANTS:
                t0 = time.time()
                try:
                    clusters, noise = TRANSFORMS[v](anomalies, ws, we, ds)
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
                    if v == "full":
                        drow.update({
                            "n_noise": len(noise),
                            "noise_frac": round(len(noise) /
                                                max(1, len(anomalies)), 4),
                            "n_clusters": len(clusters),
                            "largest_cluster": max(
                                (len(c) for c in clusters), default=0),
                            "largest_share": round(
                                max((len(c) for c in clusters), default=0) /
                                max(1, len(anomalies)), 4)})
                except Exception as e:
                    rec = {"idx": idx, "dataset": ds, "method": v,
                           "task_index": qrow["task_index"],
                           "gt_component": gt,
                           "gt_time": int(rrow["timestamp"]),
                           "top1": None, "pred_time": None,
                           "pred_reason": None, "hit@1": 0,
                           "status": "error",
                           "error": f"{type(e).__name__}: {e}"}
                res_by_v[v][idx] = rec
                fout[v].write(json.dumps(rec, ensure_ascii=False) + "\n")
                s = 0.0
                if rec["status"] == "ok":
                    try:
                        _, _, s = evaluate(build_prediction(rec), sp)
                    except Exception:
                        s = 0.0
                res_by_v[v][idx]["seven"] = s

            diag.append(drow)
            if idx % 20 == 0:
                print(f"[{ds}] idx={idx} ({time.time()-t_ds:.0f}s)",
                      flush=True)

        import csv
        with open(os.path.join(OUTDIR, f"x19_diagnostics_{ds}.csv"), "w",
                  newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(diag[0].keys()))
            w.writeheader()
            w.writerows(diag)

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
        for v in ("drop_noise", "win_reselect", "full"):
            b, c, p = mcnemar(res_by_v["whole"], res_by_v[v])
            summary[(v, ds)]["mcn_whole_b(whole right)"] = b
            summary[(v, ds)]["mcn_whole_c(var right)"] = c
            summary[(v, ds)]["p_vs_whole"] = round(p, 5)
        b, c, p = mcnemar(res_by_v["win_reselect"], res_by_v["full"])
        summary[("full", ds)]["mcn_win_b(win right)"] = b
        summary[("full", ds)]["mcn_win_c(full right)"] = c
        summary[("full", ds)]["p_vs_win"] = round(p, 5)
        for v in ("whole", "drop_noise", "win_reselect"):
            summary[(v, ds)]["mcn_win_b(win right)"] = ""
            summary[(v, ds)]["mcn_win_c(full right)"] = ""
            summary[(v, ds)]["p_vs_win"] = ""
        print(f"[{ds}] done in {time.time()-t_ds:.0f}s: " +
              ", ".join(f"{v} hit@1={summary[(v,ds)]['hit@1']:.4f}"
                        for v in VARIANTS), flush=True)

    for v in VARIANTS:
        fout[v].close()

    import csv
    cols = ["variant", "dataset", "n", "hit@1", "correct", "partial", "total",
            "mcn_whole_b(whole right)", "mcn_whole_c(var right)", "p_vs_whole",
            "mcn_win_b(win right)", "mcn_win_c(full right)", "p_vs_win"]
    out_csv = os.path.join(OUTDIR, "x19_noise_window_decomp.csv")
    with open(out_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for ds in DATASETS:
            for v in VARIANTS:
                w.writerow(summary[(v, ds)])
    print("wrote", out_csv)


if __name__ == "__main__":
    main()
