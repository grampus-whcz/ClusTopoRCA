# -*- coding: utf-8 -*-
"""Major-revision supplemental experiments E1, E2, E4, E5 and the candidate-pool
part of E3.  All are offline (no LLM call): per query we recompute the DBSCAN
clusters and the per-cluster in-cluster scores exactly as the deployed scorer
does, then vary ONE component at a time.  The causal block is the frozen
pcsd cache (SLI-anchored), lambda_causal = 1.0 -- the paper configuration.

Run from the baselines/ directory:
    python major_supp_experiments.py [--datasets Bank ...]

Outputs (results/rev_major/):
    E1_aggregation.csv
    E2_component_ablation.csv
    E4_transfer.csv
    E5_cluster_purity.csv
    e3_market_base.jsonl
"""
import os, sys, json, re, argparse, collections
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import openrca_data as od          # noqa
import offline_scorer as osf        # noqa
import run_route_ab as rab          # noqa
import e2e_pipeline_test as e2e     # noqa
import verify_smoke as vs           # noqa

OUT = os.path.join(HERE, "results", "rev_major")
os.makedirs(OUT, exist_ok=True)
DS = ["Bank", "Telecom", "Market-1", "Market-2"]
W = {"Bank": (0.3, 0.4, 0.3), "Telecom": (0.025, 0.025, 0.95),
     "Market-1": (0.1, 0.8, 0.1), "Market-2": (0.1, 0.8, 0.1)}

TIME_RE = re.compile(r"within 1 minutes \(i\.e\., <=1min\) of (\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})")


def gt_times(sp):
    return pd.to_datetime(re.findall(TIME_RE, str(sp))).tolist()


def raw_scores(df, w):
    """per-row base (three heuristic terms, column names as in offline_scorer)."""
    return (w[0] * df["time_score"].values + w[1] * df["topology_score"].values
            + w[2] * df["count_score"].values)


def to_inv(rows, inventory):
    """rows: list of (raw, base, cw) in priority order -> (ents, base_map, cw_map)"""
    ents, bm, cm = [], {}, {}
    for raw, base, cw in rows:
        e = osf.map_to_inventory(raw, inventory)
        if not e or e in bm:
            continue
        ents.append(e); bm[e] = float(base); cm[e] = float(cw)
    return ents, bm, cm


def fuse(ents, bm, cm, rht, wc):
    if not ents:
        return []
    vals = [float(rht.get(e, 0.0)) for e in ents]
    vmin, vmax = min(vals), max(vals)
    out = []
    for e in ents:
        r = float(rht.get(e, 0.0))
        norm = (r - vmin) / (vmax - vmin) if vmax > vmin else 0.0
        out.append((e, (bm[e] + wc * norm) / (1.0 + wc) * cm.get(e, 1.0)))
    out.sort(key=lambda x: -x[1])
    return out


def hit(fused, gt):
    if not fused:
        return 0, 0
    return int(fused[0][0] == gt), int(any(e == gt for e, _ in fused[:3]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--datasets", nargs="+", default=DS)
    a = ap.parse_args()

    rowsE1, rowsE2, rowsE4, rowsE5, e3 = [], [], [], [], []
    for ds in a.datasets:
        vs.W_CAUSAL = 1.0
        e2e.preload_rht_cache(ds, "pcsd")
        q, rec = od.load_queries(ds), od.load_records(ds)
        inv = od.candidate_inventory(ds)
        scorer = osf.get_scorer(ds)
        w0 = W[ds]
        print("== dataset", ds, flush=True)

        for idx in range(len(rec)):
            ws, we = od.parse_window(q.iloc[idx]["instruction"])
            anomalies = rab.load_relaxed(ds, ws, we)
            gt = str(rec.iloc[idx]["component"])
            lvl = str(rec.iloc[idx].get("level", ""))
            rht = vs.load_rht_scores(ds, idx)
            clusters, _noise = osf.dbscan_clusters(anomalies, eps=osf.DBSCAN_EPS_SECONDS,
                                                   min_samples=osf.DBSCAN_MIN_SAMPLES)
            dfs = []
            for cl in clusters:
                df = scorer.score_cluster(cl, conc_minutes=None)
                if df is not None and not df.empty:
                    dfs.append((len(cl), int(df["count"].sum()), df))
            if not dfs:
                for nm in ("E1", "E2"):
                    pass
                continue

            # ---- build per-variant (raw, base, cw) lists ----
            # helper: clusters in an order, first-appearance retention
            def first_appearance(order, weight_fn):
                seen, rows_ = set(), []
                for k in order:
                    sz, core, df = dfs[k]
                    bases = weight_fn(df)
                    cws = df["component_weight"].values if "component_weight" in df else np.ones(len(df))
                    for e, b, cw in zip(df["entity"].values, bases, cws):
                        if e not in seen:
                            seen.add(e); rows_.append((e, b, cw))
                return rows_

            order_size = sorted(range(len(dfs)), key=lambda k: -dfs[k][0])
            order_core = sorted(range(len(dfs)), key=lambda k: -dfs[k][1])
            wfull = lambda df: raw_scores(df, w0)
            wc1 = vs.W_CAUSAL

            # ---- E1: aggregation variants (full weights, W=1.0) ----
            variantsE1 = {}
            r = first_appearance(order_size, wfull)
            variantsE1["first"] = r
            # max / size-weighted: per raw entity over clusters
            bmax, cmax, bsum, wsum = {}, {}, {}, {}
            for sz, core, df in dfs:
                b = raw_scores(df, w0)
                for e, bb, cw in zip(df["entity"].values, b, df["component_weight"].values):
                    if e not in bmax or bb > bmax[e]:
                        bmax[e] = bb; cmax[e] = cw
                    bsum[e] = bsum.get(e, 0.0) + sz * bb
                    wsum[e] = wsum.get(e, 0.0) + sz
            variantsE1["max"] = [(e, bmax[e], cmax[e]) for e in sorted(bmax, key=lambda x: -bmax[x])]
            variantsE1["size_weighted"] = [(e, bsum[e] / wsum[e], cmax[e])
                                           for e in sorted(bsum, key=lambda x: -bsum[x] / wsum[x])]
            variantsE1["core_order"] = first_appearance(order_core, wfull)

            # ---- E2: leave-one-dimension-out ----
            wt, wp, wf = w0
            def renorm(wt_, wp_, wf_):
                s = wt_ + wp_ + wf_
                return (wt_ / s, wp_ / s, wf_ / s) if s > 0 else (0.0, 0.0, 0.0)
            d2 = {
                "full": wfull,
                "wo_time": lambda df: raw_scores(df, renorm(0.0, wp, wf)),
                "wo_topo": lambda df: raw_scores(df, renorm(wt, 0.0, wf)),
                "wo_freq": lambda df: raw_scores(df, renorm(wt, wp, 0.0)),
            }
            for nm, fn in d2.items():
                r_ = first_appearance(order_size, fn)
                ents, bm, cm = to_inv(r_, inv)
                f_ = fuse(ents, bm, cm, rht, wc1)
                h1, h3 = hit(f_, gt)
                rowsE2.append(dict(dataset=ds, idx=idx, variant=nm, hit1=h1, hit3=h3))
                if nm == "full":
                    variantsE1["__ents_full"] = (ents, bm, cm)
            # causal off / causal only
            r_ = first_appearance(order_size, wfull)
            ents, bm, cm = to_inv(r_, inv)
            for nm, wcv in (("wo_causal", 0.0), ("causal_only", 1.0)):
                if nm == "causal_only":
                    bm0 = {e: 0.0 for e in bm}
                    f_ = fuse(ents, bm0, cm, rht, 1.0)
                else:
                    f_ = fuse(ents, bm, cm, rht, 0.0)
                h1, h3 = hit(f_, gt)
                rowsE2.append(dict(dataset=ds, idx=idx, variant=nm, hit1=h1, hit3=h3))

            # ---- E1: evaluate with fusion ----
            for nm in ("first", "max", "size_weighted", "core_order"):
                ents, bm, cm = to_inv(variantsE1[nm], inv)
                f_ = fuse(ents, bm, cm, rht, wc1)
                h1, h3 = hit(f_, gt)
                rowsE1.append(dict(dataset=ds, idx=idx, variant=nm, hit1=h1, hit3=h3))

            # ---- E4: transfer of weight vectors (target dataset uses source weights) ----
            for src in DS:
                ws_ = W[src]
                r_ = first_appearance(order_size, lambda df, ws_=ws_: raw_scores(df, ws_))
                ents, bm, cm = to_inv(r_, inv)
                f_ = fuse(ents, bm, cm, rht, wc1)
                h1, h3 = hit(f_, gt)
                rowsE4.append(dict(dataset=ds, source=src, idx=idx, hit1=h1, hit3=h3))

            # ---- E5: cluster purity w.r.t. annotated fault instances ----
            times = gt_times(q.iloc[idx]["scoring_points"])
            if times:
                tt = np.array([t.value for t in times], dtype=float) / 1e9
                mixed, ns = 0, 0
                for cl in clusters:
                    ts_ = np.array([x["ts"] for x in cl], dtype=float)
                    cov = sum(1 for t in tt if (np.abs(ts_ - t) <= 60).any())
                    ns += 1
                    mixed += int(cov >= 2)
                rowsE5.append(dict(dataset=ds, idx=idx, n_clusters=ns, n_mixed=mixed,
                                   n_gt_times=len(times), mixed=int(mixed > 0),
                                   hit1=int(rowsE1[-4]["hit1"]) if False else None))

            # ---- E3 base record (Market only): candidate pool, tier, hit, rank ----
            if ds.startswith("Market"):
                ents, bm, cm = to_inv(variantsE1["first"], inv)
                f_ = fuse(ents, bm, cm, rht, wc1)
                rank = next((i + 1 for i, (e, _) in enumerate(f_) if e == gt), 0)
                e3.append(dict(dataset=ds, idx=idx, gt=gt, level=lvl,
                               hit1=int(bool(f_) and f_[0][0] == gt), hit3=int(rank > 0 and rank <= 3),
                               in_pool=int(gt in ents), pool_size=len(ents), rank=rank))

        print("done", ds, flush=True)

    pd.DataFrame(rowsE1).to_csv(os.path.join(OUT, "E1_aggregation.csv"), index=False)
    pd.DataFrame(rowsE2).to_csv(os.path.join(OUT, "E2_component_ablation.csv"), index=False)
    pd.DataFrame(rowsE4).to_csv(os.path.join(OUT, "E4_transfer.csv"), index=False)
    pd.DataFrame(rowsE5).to_csv(os.path.join(OUT, "E5_cluster_purity.csv"), index=False)
    with open(os.path.join(OUT, "e3_market_base.jsonl"), "w") as f:
        for r in e3:
            f.write(json.dumps(r) + "\n")

    print("SUMMARY E1")
    d = pd.DataFrame(rowsE1)
    print(d.groupby(["dataset", "variant"])[["hit1", "hit3"]].mean().round(4))
    print("SUMMARY E2")
    d = pd.DataFrame(rowsE2)
    print(d.groupby(["dataset", "variant"])[["hit1", "hit3"]].mean().round(4))
    print("SUMMARY E4")
    d = pd.DataFrame(rowsE4)
    print(d.groupby(["dataset", "source"]).hit1.mean().round(4).unstack())
    print("SUMMARY E5")
    d = pd.DataFrame(rowsE5)
    print(d.groupby("dataset")[["n_clusters", "n_mixed", "mixed", "n_gt_times"]].sum())
    print("written to", OUT)


if __name__ == "__main__":
    main()
