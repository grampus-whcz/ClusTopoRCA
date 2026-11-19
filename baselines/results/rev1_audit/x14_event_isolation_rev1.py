#!/usr/bin/env python
"""X14 (rev1, M10): event-isolation strategy comparison, fixed downstream scorer.

Strategies (all produce a candidate ranking via the SAME offline scorer and
inventory alignment; only the anomaly subset / clustering changes):
  full_window   no isolation: whole window scored as one cluster (wo_clu)
  sli_window    keep anomalies with ts >= SLI first-alert minute (z>=3)
  gap_split     split at consecutive-gap > 60 s, keep the largest segment
  dbscan_span   no clustering, but restrict to the DOMINANT DBSCAN cluster's
                [min_ts, max_ts] span ("window reset only")
  dbscan_noise  DBSCAN structure kept, but noise points retained as an extra
                cluster ("denoising removed, window/merge kept")
  dbscan        current pipeline (dominant-cluster-first merge)

Per query: subset size, coverage (subset/all), gt-component retention, gt rank.
Per dataset: hit@1/3/5, MRR per strategy.

Outputs: results/rev1_audit/x14_event_isolation_{perquery,summary}.csv
"""
import os
import sys
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
BASELINES = os.path.abspath(os.path.join(HERE, os.pardir, os.pardir))
sys.path.insert(0, BASELINES)

import openrca_data as od                    # noqa: E402
import offline_scorer as osf                 # noqa: E402

AUDIT = os.path.join(BASELINES, "results", "rev1_audit")
STRATEGIES = ["full_window", "sli_window", "gap_split",
              "dbscan_span", "dbscan_noise", "dbscan"]
EPS = osf.DBSCAN_EPS_SECONDS
MIN_S = osf.DBSCAN_MIN_SAMPLES


def align(df, inventory):
    ranked, seen = [], set()
    if df is not None and not df.empty:
        for ent in df["entity"]:
            c = osf.map_to_inventory(str(ent), inventory)
            if c and c not in seen:
                seen.add(c)
                ranked.append(c)
    return ranked


def rank_single(dataset, subset, inventory):
    scorer = osf.get_scorer(dataset)
    return align(scorer.score_cluster(list(subset)), inventory)


def rank_dbscan_noise(dataset, anomalies, inventory):
    clusters, noise = osf.dbscan_clusters(anomalies, eps=EPS, min_samples=MIN_S)
    parts = list(clusters) + ([noise] if noise else [])
    scorer = osf.get_scorer(dataset)
    scored = []
    for cl in parts:
        df = scorer.score_cluster(cl)
        if df is not None and not df.empty:
            scored.append((cl, df))
    scored.sort(key=lambda t: len(t[0]), reverse=True)
    ranked, seen = [], set()
    for _, df in scored:
        for ent in df["entity"]:
            c = osf.map_to_inventory(str(ent), inventory)
            if c and c not in seen:
                seen.add(c)
                ranked.append(c)
    return ranked


def gt_present(anomalies, gt, inventory):
    for a in anomalies:
        e = a["entity"]
        parts = e.split("->") if isinstance(e, str) and "->" in e else [e]
        for p in parts:
            if osf.map_to_inventory(p, inventory) == gt or p == gt:
                return 1
    return 0


def eval_ranked(ranked, gt):
    try:
        return ranked.index(gt) + 1
    except ValueError:
        return None


def main():
    os.makedirs(AUDIT, exist_ok=True)
    perquery, summary_rows = [], []
    for ds in ["Bank", "Telecom", "Market-1", "Market-2"]:
        t0 = time.time()
        records = od.load_records(ds)
        queries = od.load_queries(ds)
        inventory = od.candidate_inventory(ds)
        ranks = {s: [] for s in STRATEGIES}
        stats = {s: {"kept": 0, "cov": [], "gt_in": 0} for s in STRATEGIES}
        frame_cache = {}
        for idx in range(len(records)):
            ws, we = od.parse_window(queries.iloc[idx]["instruction"])
            gt = records.iloc[idx]["component"]
            anomalies = osf.LOADERS[ds](ws, we)
            n_all = len(anomalies)
            if not anomalies:
                for s in STRATEGIES:
                    ranks[s].append(None)
                continue
            ts_all = sorted(a["ts"] for a in anomalies)
            # sli alert time
            sli_t = None
            try:
                df, _ = od.build_frame(ds, ws, we, cache=frame_cache)
                sli = od.select_sli(df, ds, ws, we)
                sli_t = od.detect_inject_time(df, sli, ws, we)
            except Exception:
                sli_t = None
            # dominant dbscan cluster span
            clusters, noise = osf.dbscan_clusters(anomalies, eps=EPS, min_samples=MIN_S)
            dom = max(clusters, key=len) if clusters else anomalies
            span = (min(a["ts"] for a in dom), max(a["ts"] for a in dom))
            # gap split largest segment
            segs, cur = [], [ts_all[0]]
            for prev, t in zip(ts_all, ts_all[1:]):
                if t - prev > EPS:
                    segs.append(cur)
                    cur = []
                cur.append(t)
            segs.append(cur)
            big = max(segs, key=len)
            g0, g1 = big[0], big[-1]
            subsets = {
                "full_window": anomalies,
                "sli_window": [a for a in anomalies if sli_t is not None and a["ts"] >= sli_t] or anomalies,
                "gap_split": [a for a in anomalies if g0 <= a["ts"] <= g1],
                "dbscan_span": [a for a in anomalies if span[0] <= a["ts"] <= span[1]],
                "dbscan_noise": None,   # handled separately
                "dbscan": None,         # handled separately
            }
            row = {"dataset": ds, "idx": idx, "n_all": n_all, "n_clusters": len(clusters),
                   "noise_n": len(noise), "span_s": span[1] - span[0], "sli_t": sli_t}
            for s in ("full_window", "sli_window", "gap_split", "dbscan_span"):
                sub = subsets[s]
                ranked = rank_single(ds, sub, inventory)
                ranks[s].append(eval_ranked(ranked, gt))
                stats[s]["kept"] += 1
                stats[s]["cov"].append(len(sub) / n_all)
                g = gt_present(sub, gt, inventory)
                stats[s]["gt_in"] += g
                row[f"{s}_n"] = len(sub)
                row[f"{s}_gt_in"] = g
                row[f"{s}_rank"] = ranks[s][-1]
            ranked = rank_dbscan_noise(ds, anomalies, inventory)
            ranks["dbscan_noise"].append(eval_ranked(ranked, gt))
            sub = clusters[0] if clusters else anomalies  # retained set = non-noise
            stats["dbscan_noise"]["kept"] += 1
            stats["dbscan_noise"]["cov"].append(len(sub) / n_all if n_all else 0)
            stats["dbscan_noise"]["gt_in"] += gt_present(sub, gt, inventory)
            row["dbscan_noise_n"] = len(sub)
            row["dbscan_noise_gt_in"] = gt_present(sub, gt, inventory)
            row["dbscan_noise_rank"] = ranks["dbscan_noise"][-1]
            res = osf.rank_candidates(ds, ws, we, inventory, anomalies=anomalies)
            ranked = res["ranked_entities"]
            ranks["dbscan"].append(eval_ranked(ranked, gt))
            sub = [a for a in anomalies]
            stats["dbscan"]["kept"] += 1
            stats["dbscan"]["cov"].append(1.0)
            stats["dbscan"]["gt_in"] += gt_present(sub, gt, inventory)
            row["dbscan_n"] = n_all
            row["dbscan_gt_in"] = gt_present(sub, gt, inventory)
            row["dbscan_rank"] = ranks["dbscan"][-1]
            perquery.append(row)
            if (idx + 1) % 30 == 0:
                print(f"[{ds}] {idx+1}/{len(records)}", flush=True)
        for s in STRATEGIES:
            rr = ranks[s]
            n = len(rr)
            hits = {k: sum(1 for r in rr if r is not None and r <= k) for k in (1, 3, 5)}
            mrr = float(np.mean([1.0 / r if r else 0.0 for r in rr])) if n else 0.0
            summary_rows.append({
                "dataset": ds, "strategy": s, "n": n,
                "hit@1": round(hits[1] / n, 4), "hit@3": round(hits[3] / n, 4),
                "hit@5": round(hits[5] / n, 4), "MRR": round(mrr, 4),
                "mean_coverage": round(float(np.mean(stats[s]["cov"])), 4) if stats[s]["cov"] else None,
                "gt_retention": round(stats[s]["gt_in"] / max(stats[s]["kept"], 1), 4),
            })
        print(f"=== {ds} done {time.time()-t0:.0f}s", flush=True)
        for s in STRATEGIES:
            r = [x for x in summary_rows if x["dataset"] == ds and x["strategy"] == s][0]
            print(f"  {s:14s} hit@1={r['hit@1']:.3f} cov={r['mean_coverage']} gt_keep={r['gt_retention']}", flush=True)
    pd.DataFrame(perquery).to_csv(os.path.join(AUDIT, "x14_event_isolation_perquery.csv"), index=False)
    pd.DataFrame(summary_rows).to_csv(os.path.join(AUDIT, "x14_event_isolation_summary.csv"), index=False)
    print("written:", AUDIT, flush=True)


if __name__ == "__main__":
    main()
