"""X21: fused hyperparameter sweep for fig:hyper.

Same protocol as the deployed replay: offline scorer (DBSCAN + 4-dim base)
fused with the frozen PC+RHT causal scores at W_causal = 1.0, one query per
row, component hit@1 / hit@3 on the official candidate list.

Sweeps (each dataset independently, others fixed at the default):
  eps         in {15, 30, 60, 120, 300}   (default 60)
  min_samples in {2, 3, 4, 6}             (default 3)
  num         in {1, 3, 5, 10} minutes    (default: Bank 4, Telecom/Market 5)

Output: results/hyper_fused_sweep.csv
"""
import os, sys, json, argparse
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import openrca_data as od          # noqa: E402
import offline_scorer as osf       # noqa: E402
import verify_smoke as vs          # noqa: E402
import run_route_ab as rab         # noqa: E402

W = {"Bank": (0.3, 0.4, 0.3), "Telecom": (0.025, 0.025, 0.95),
     "Market-1": (0.1, 0.8, 0.1), "Market-2": (0.1, 0.8, 0.1)}
CONC = {"Bank": "BANK_CONC_MINUTES", "Telecom": "TELECOM_CONC_MINUTES",
        "Market-1": "MARKET_CONC_MINUTES", "Market-2": "MARKET_CONC_MINUTES"}
DEFAULT_CONC = {"Bank": 4, "Telecom": 5, "Market-1": 5, "Market-2": 5}


def fuse(dataset, idx, res, inventory):
    rht = vs.load_rht_scores(dataset, idx)
    ents_raw = res["ranked_raw"]
    ents, seen = [], set()
    for raw in ents_raw:
        c = osf.map_to_inventory(raw, inventory)
        if c and c not in seen:
            seen.add(c); ents.append(c)
    if not ents:
        return []
    vals = [float(rht.get(e, 0.0)) for e in ents]
    v_min, v_max = min(vals), max(vals)
    w = W[dataset]
    fused = []
    for e in ents:
        row = res["entity_rows"][[r for r in ents_raw
                                  if osf.map_to_inventory(r, inventory) == e][0]]
        base = w[0]*row["time_score"] + w[1]*row["topology_score"] + w[2]*row["count_score"]
        norm = ((float(rht.get(e, 0.0)) - v_min) / (v_max - v_min)) if v_max > v_min else 0.0
        fused.append((e, (base + vs.W_CAUSAL*norm)/(1+vs.W_CAUSAL)*row.get("component_weight", 1.0)))
    fused.sort(key=lambda x: -x[1])
    return fused


def evaluate(dataset, eps, min_samples, num, limit=None):
    queries, records = od.load_queries(dataset), od.load_records(dataset)
    inventory = od.candidate_inventory(dataset)
    # patch DBSCAN defaults (frozen at import) and the per-dataset window constant
    osf.dbscan_clusters.__defaults__ = (eps, min_samples)
    setattr(osf, CONC[dataset], num)
    h1 = h3 = n = 0
    for idx in range(len(records) if limit is None else min(limit, len(records))):
        ws, we = od.parse_window(queries.iloc[idx]["instruction"])
        anomalies = rab.load_relaxed(dataset, ws, we)
        res = osf.score_anomalies(dataset, anomalies)
        fused = fuse(dataset, idx, res, inventory)
        if not fused:
            continue
        gt = str(records.iloc[idx]["component"])
        n += 1
        h1 += int(fused[0][0] == gt)
        h3 += int(any(e == gt for e, _ in fused[:3]))
    return n, h1, h3


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--datasets", nargs="+", default=["Bank", "Telecom", "Market-1", "Market-2"])
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--out", default=os.path.join(HERE, "results", "hyper_fused_sweep.csv"))
    a = ap.parse_args()

    rows = []
    for ds in a.datasets:
        d = DEFAULT_CONC[ds]
        # eps sweep
        for eps in (15, 30, 60, 120, 300):
            n, h1, h3 = evaluate(ds, eps, 3, d, a.limit)
            rows.append(dict(dataset=ds, param="eps", value=eps, n=n,
                             hit1=round(h1/n, 4), hit3=round(h3/n, 4)))
            print(rows[-1], flush=True)
        # min_samples sweep
        for ms in (2, 3, 4, 6):
            n, h1, h3 = evaluate(ds, 60, ms, d, a.limit)
            rows.append(dict(dataset=ds, param="min_samples", value=ms, n=n,
                             hit1=round(h1/n, 4), hit3=round(h3/n, 4)))
            print(rows[-1], flush=True)
        # window-length sweep
        for num in (1, 3, 5, 10):
            n, h1, h3 = evaluate(ds, 60, 3, num, a.limit)
            rows.append(dict(dataset=ds, param="num_minutes", value=num, n=n,
                             hit1=round(h1/n, 4), hit3=round(h3/n, 4)))
            print(rows[-1], flush=True)

    pd.DataFrame(rows).to_csv(a.out, index=False)
    print("written:", a.out)


if __name__ == "__main__":
    main()
