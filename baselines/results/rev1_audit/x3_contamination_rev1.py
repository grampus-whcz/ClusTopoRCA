#!/usr/bin/env python
"""X3 (rev1, M2/E4): controlled history-contamination of the anomaly detector.

Mechanism under test: "Market 差是因为检测器缺乏干净历史（基线统计被未标注
故障污染），Bank/Telecom 好是因为历史干净"。对 Bank/Telecom 的规则检测器
（逐属性 robust-z>=5，30 分钟窗前基线）做可控污染：以概率 p 把基线分钟
替换为极端离群值（med +/- 8*scale），p ∈ {0, 0.1, 0.3, 0.5}，逐级放大基线
MAD/std 使真实故障异常被掩盖。p=0 即干净历史对照；p 升高模拟"干净历史
可用性下降"。固定下游 scorer（DBSCAN+启发式三维，同 detector_swap 口径）。

Metrics per (dataset, p): 平均异常数、GT 初始召回（GT 组件出现在异常记录）、
GT 最终召回（出现在候选排名）、候选数、hit@1/3/5、MRR、
条件 hit@1（GT 在候选集内）。

Outputs: results/rev1_audit/x3_contamination_{summary,perquery}.csv
"""
import os
import sys
import time
from datetime import datetime

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
BASELINES = os.path.abspath(os.path.join(HERE, os.pardir, os.pardir))
sys.path.insert(0, BASELINES)

import offline_scorer as osf                 # noqa: E402
import openrca_data as od                    # noqa: E402
from run_detector_swap import DAY_CACHE, load_metric_series  # noqa: E402

AUDIT = os.path.join(BASELINES, "results", "rev1_audit")
Z_THRESH = 5.0
LEVELS = [0.0, 0.1, 0.3, 0.5]


def detect(dataset, series, ws, we, p, seed):
    """Robust-z detector on possibly-contaminated baselines."""
    rng = np.random.default_rng(seed)
    records = []
    for (ent, attr, typ), s in series.items():
        base = s[(s.index >= ws - 1800) & (s.index < ws)].copy()
        win = s[(s.index >= ws) & (s.index <= we)]
        if len(base) < 5 or win.empty:
            continue
        med0 = base.median()
        mad0 = (base - med0).abs().median() * 1.4826
        scale0 = mad0 if mad0 > 0 else (base.std() or 0.0)
        if not np.isfinite(scale0) or scale0 <= max(abs(med0) * 1e-4, 1e-9):
            continue
        if p > 0:
            mask = rng.random(len(base)) < p
            if mask.any():
                sign = rng.choice([-1.0, 1.0], size=int(mask.sum()))
                base.iloc[mask] = med0 + sign * 8.0 * scale0
        med = base.median()
        mad = (base - med).abs().median() * 1.4826
        scale = mad if mad > 0 else (base.std() or 0.0)
        if not np.isfinite(scale) or scale <= max(abs(med) * 1e-4, 1e-9):
            continue
        z = (win - med).abs() / scale
        for t in z[z >= Z_THRESH].index:
            records.append({"ts": int(t), "type": typ, "entity": ent,
                            "attribute": attr, "raw": ""})
    return records


def gt_in_records(records, gt, inventory):
    for a in records:
        e = a["entity"]
        parts = e.split("->") if isinstance(e, str) and "->" in e else [e]
        for part in parts:
            if osf.map_to_inventory(part, inventory) == gt or part == gt:
                return 1
    return 0


def main():
    os.makedirs(AUDIT, exist_ok=True)
    perquery, summary = [], []
    for ds in ["Bank", "Telecom"]:
        t0 = time.time()
        records_df = od.load_records(ds)
        queries = od.load_queries(ds)
        inventory = od.candidate_inventory(ds)
        acc = {p: {"ranks": [], "n_anom": [], "cand": [], "init": 0, "final": 0,
                   "cond_hits": 0, "cond_n": 0} for p in LEVELS}
        for idx in range(len(records_df)):
            ws, we = od.parse_window(queries.iloc[idx]["instruction"])
            gt = records_df.iloc[idx]["component"]
            date_str = datetime.fromtimestamp(ws, od.TZ8).strftime("%Y_%m_%d")
            series = load_metric_series(ds, date_str)
            row = {"dataset": ds, "idx": idx}
            for p in LEVELS:
                seed = (hash((ds, idx, int(p * 100))) % (2 ** 32))
                recs = detect(ds, series, ws, we, p, seed)
                res = osf.rank_candidates(ds, ws, we, inventory, anomalies=recs)
                ranked = res["ranked_entities"]
                try:
                    rank = ranked.index(gt) + 1
                except ValueError:
                    rank = None
                a = acc[p]
                a["ranks"].append(rank)
                a["n_anom"].append(len(recs))
                a["cand"].append(len(ranked))
                init = gt_in_records(recs, gt, inventory)
                a["init"] += init
                fin = int(rank is not None)
                a["final"] += fin
                if fin:
                    a["cond_n"] += 1
                    a["cond_hits"] += int(rank == 1)
                row[f"p{p}_n_anom"] = len(recs)
                row[f"p{p}_rank"] = rank
            perquery.append(row)
            if (idx + 1) % 30 == 0:
                print(f"[{ds}] {idx+1}/{len(records_df)}", flush=True)
        n = len(records_df)
        for p in LEVELS:
            a = acc[p]
            hits1 = sum(1 for r in a["ranks"] if r == 1)
            hits3 = sum(1 for r in a["ranks"] if r is not None and r <= 3)
            hits5 = sum(1 for r in a["ranks"] if r is not None and r <= 5)
            mrr = float(np.mean([1.0 / r if r else 0.0 for r in a["ranks"]]))
            summary.append({"dataset": ds, "contamination_p": p, "n": n,
                            "mean_n_anomalies": round(float(np.mean(a["n_anom"])), 1),
                            "gt_initial_recall": round(a["init"] / n, 4),
                            "gt_final_recall": round(a["final"] / n, 4),
                            "mean_candidates": round(float(np.mean(a["cand"])), 1),
                            "hit@1": round(hits1 / n, 4), "hit@3": round(hits3 / n, 4),
                            "hit@5": round(hits5 / n, 4), "MRR": round(mrr, 4),
                            "cond_hit@1": round(a["cond_hits"] / max(a["cond_n"], 1), 4),
                            "cond_n": a["cond_n"]})
            print(f"[{ds}] p={p}: anom={np.mean(a['n_anom']):.0f} "
                  f"init_rec={a['init']/n:.3f} final_rec={a['final']/n:.3f} "
                  f"hit@1={hits1/n:.4f} cond_hit@1={a['cond_hits']/max(a['cond_n'],1):.4f}({a['cond_n']})",
                  flush=True)
        print(f"=== {ds} done {time.time()-t0:.0f}s", flush=True)
    pd.DataFrame(perquery).to_csv(os.path.join(AUDIT, "x3_contamination_perquery.csv"), index=False)
    pd.DataFrame(summary).to_csv(os.path.join(AUDIT, "x3_contamination_summary.csv"), index=False)
    print("written:", AUDIT, flush=True)


if __name__ == "__main__":
    main()
