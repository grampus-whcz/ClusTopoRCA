#!/usr/bin/env python
"""X5 (M4): topology-feature degeneracy check + direction/perturbation variants.

Replays the offline scorer per query with modified graphs and re-fuses with
the pcsd causal scores exactly like sweep_w_pcsd.py (W_causal=1.0). No LLM.

Variants:
  orig      paper configuration (IN_DEGREE_FLIP=False)
  flip      in-degree term reversed for ALL datasets
  bidir     every edge duplicated in reverse before feature extraction
            (in-degree == out-degree by construction)
  randdir   each edge's direction randomised (per-query seeded), S seeds
  drop_topo W_topo=0 inside the heuristic block (cache replay, no rescoring)
  perturb   delete/add p% of edges, S seeds per setting

Outputs (results/rev1_audit/):
  topo_degeneracy_{dataset}.csv   per-candidate orig features
  topo_degeneracy_summary.csv     per-dataset degeneracy statistics
  topo_variants.csv               variant x dataset hit@1/hit@3

Usage:
  python x5_topology_rev1.py --dataset Bank [--variants orig,flip,...] [--seeds 10]
"""
import argparse
import csv
import json
import os
import random
import sys

import networkx as nx
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import offline_scorer as osf  # noqa: E402
import openrca_data as od  # noqa: E402

OUTDIR = os.path.join(HERE, "results", "rev1_audit")
os.makedirs(OUTDIR, exist_ok=True)

BASE_W = {"Bank": (0.3, 0.4, 0.3), "Telecom": (0.025, 0.025, 0.95),
          "Market-1": (0.1, 0.8, 0.1), "Market-2": (0.1, 0.8, 0.1)}
W_CAUSAL = 1.0


def telecom_cw(entity):
    import re as _re
    m = _re.match(r"^(os|docker|db)_\d+$", entity)
    return {"db": 1.0, "os": 0.9, "docker": 0.85}.get(m.group(1), 0.5) if m else 0.5


# --------------------------------------------------------------- graph mods -
def mod_bidir(G):
    G2 = G.copy()
    for u, v in list(G.edges):
        if not G2.has_edge(v, u):
            G2.add_edge(v, u)
    return G2


def mod_randdir(G, seed):
    rng = random.Random(seed)
    G2 = nx.DiGraph()
    G2.add_nodes_from(G.nodes)
    for u, v in G.edges:
        if rng.random() < 0.5:
            G2.add_edge(v, u)
        else:
            G2.add_edge(u, v)
    return G2


def mod_perturb(G, seed, frac, mode):
    rng = random.Random(seed)
    G2 = G.copy()
    edges = list(G2.edges)
    k = max(1, int(round(frac * len(edges)))) if edges else 0
    if mode == "del" and edges:
        for e in rng.sample(edges, min(k, len(edges))):
            G2.remove_edge(*e)
    elif mode == "add":
        nodes = list(G2.nodes)
        added, tries = 0, 0
        while added < k and tries < k * 50 and len(nodes) >= 2:
            tries += 1
            u, v = rng.sample(nodes, 2)
            if not G2.has_edge(u, v):
                G2.add_edge(u, v)
                added += 1
    return G2


# ------------------------------------------------------------ scoring drive -
def score_with_variant(dataset, anomalies, variant, seed=None, frac=None,
                       mode=None):
    """Score one query's anomalies with a graph/formula variant.

    Returns (cand_rows, feature_rows) mirroring rank_candidates output plus
    raw in/out/reach features per candidate.
    """
    scorer = osf.get_scorer(dataset)
    has_build = hasattr(scorer, "_build_topology")
    orig_build = scorer._build_topology if has_build else None
    orig_topo = getattr(scorer, "topology", None)

    def transform(G):
        if variant == "bidir":
            return mod_bidir(G)
        if variant == "randdir":
            return mod_randdir(G, seed)
        return mod_perturb(G, seed, frac, mode)

    if variant == "flip":
        osf.IN_DEGREE_FLIP = True
    elif variant in ("bidir", "randdir", "perturb"):
        if has_build:
            def patched(anoms, _ob=orig_build):
                return transform(_ob(anoms))
            scorer._build_topology = patched
        elif orig_topo is not None:
            scorer.topology = transform(orig_topo)
        else:
            raise RuntimeError(f"no topology hook for {type(scorer).__name__}")
    try:
        clusters, _noise = osf.dbscan_clusters(anomalies)
        scored = []
        for cl in clusters:
            df = scorer.score_cluster(cl)
            if df is not None and not df.empty:
                scored.append((cl, df))
        scored.sort(key=lambda t: len(t[0]), reverse=True)
        entity_rows, seen = {}, set()
        for cl, df in scored:
            for _, row in df.iterrows():
                ent = row["entity"]
                if ent in seen:
                    continue
                seen.add(ent)
                entity_rows[ent] = row
    finally:
        if has_build and orig_build is not None:
            scorer._build_topology = orig_build
        if orig_topo is not None:
            scorer.topology = orig_topo
        osf.IN_DEGREE_FLIP = False

    # align to inventory exactly like rank_candidates
    inventory = INV[dataset]
    cand_rows, feat_rows = {}, {}
    for raw, row in entity_rows.items():
        cand = osf.map_to_inventory(raw, inventory)
        if cand is None or cand in cand_rows:
            continue
        cand_rows[cand] = {k: row[k] for k in
                           ("final_score", "time_score", "topology_score",
                            "count_score", "component_weight", "count",
                            "earliest_ts")}
        feat_rows[cand] = {"in_degree": int(row["in_degree"]),
                           "out_degree": int(row["out_degree"]),
                           "reachable": int(row["reachable"])}
    return cand_rows, feat_rows


def fuse(dataset, cand_rows, rht_scores, w_topo_override=None):
    """Byte-compatible replay of sweep_w_pcsd.py fusion."""
    if not cand_rows:
        return None
    w_t, w_topo, w_c = BASE_W[dataset]
    if w_topo_override is not None:
        w_topo = w_topo_override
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


def hit(rank, gt, k):
    if not rank or gt not in rank:
        return 0
    return int(rank.index(gt) + 1 <= k)


# -------------------------------------------------------------------- main -
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--variants", default="orig,flip,bidir,randdir,drop_topo,perturb")
    ap.add_argument("--seeds", type=int, default=10)
    args = ap.parse_args()
    ds = args.dataset
    variants = args.variants.split(",")

    global INV
    INV = {ds: od.candidate_inventory(ds)}
    records = od.load_records(ds)
    queries = od.load_queries(ds)

    # pcsd causal scores
    rht = {}
    with open(os.path.join(HERE, "results", "score_cache", f"{ds}_pcsd.jsonl")) as f:
        for line in f:
            r = json.loads(line)
            if r.get("status") == "ok":
                rht[r["idx"]] = r.get("rht_scores") or {}

    # cached cand_rows for drop_topo replay + sanity check
    cache_cand = {}
    with open(os.path.join(HERE, "results", "score_cache", f"{ds}.jsonl")) as f:
        for line in f:
            r = json.loads(line)
            if r.get("status") == "ok":
                cache_cand[r["idx"]] = r.get("cand_rows") or {}

    results = {}   # variant_key -> [hit1, hit3, n]
    degen_rows = []
    sanity = []

    def bump(key, h1, h3):
        a = results.setdefault(key, [0, 0, 0])
        a[0] += h1
        a[1] += h3
        a[2] += 1

    for idx in range(len(records)):
        if idx not in rht:
            continue
        rrow, qrow = records.iloc[idx], queries.iloc[idx]
        ws, we = od.parse_window(qrow["instruction"])
        gt = rrow["component"]
        try:
            anomalies = osf.LOADERS[ds](ws, we)
        except Exception as e:
            print(f"[{idx}] loader error: {e}", flush=True)
            continue

        need_rescore = [v for v in variants if v != "drop_topo"]
        if need_rescore:
            # ---- orig (also degeneracy features + sanity) ----
            if "orig" in variants:
                cr, feats = score_with_variant(ds, anomalies, "orig")
                rank = fuse(ds, cr, rht[idx])
                bump("orig", hit(rank, gt, 1), hit(rank, gt, 3))
                # sanity vs cache replay
                if idx in cache_cand:
                    rank_c = fuse(ds, cache_cand[idx], rht[idx])
                    sanity.append((rank[:1] == rank_c[:1]) if rank and rank_c else None)
                # degeneracy features
                if feats:
                    ins = [f["in_degree"] for f in feats.values()]
                    outs = [f["out_degree"] for f in feats.values()]
                    reach = [f["reachable"] for f in feats.values()]
                    mx_in, mx_out = max(ins) or 1, max(outs) or 1
                    degen_rows.append({
                        "idx": idx, "n_cand": len(feats),
                        "var_in": float(np.var(ins)), "var_out": float(np.var(outs)),
                        "var_reach": float(np.var(reach)),
                        "frac_in_eq_out": float(np.mean([i == o for i, o in zip(ins, outs)])),
                        "frac_sum_eq_1": float(np.mean([
                            abs((1 - i / mx_in) + o / mx_out - 1.0) < 0.02
                            for i, o in zip(ins, outs)])),
                        "corr_in_out": float(np.corrcoef(ins, outs)[0, 1])
                        if np.var(ins) > 0 and np.var(outs) > 0 else np.nan,
                        "max_reach_share": max(reach) / sum(reach) if sum(reach) else np.nan,
                    })
            if "flip" in variants:
                cr, _ = score_with_variant(ds, anomalies, "flip")
                rank = fuse(ds, cr, rht[idx])
                bump("flip", hit(rank, gt, 1), hit(rank, gt, 3))
            if "bidir" in variants:
                cr, _ = score_with_variant(ds, anomalies, "bidir")
                rank = fuse(ds, cr, rht[idx])
                bump("bidir", hit(rank, gt, 1), hit(rank, gt, 3))
            if "randdir" in variants:
                for s in range(args.seeds):
                    cr, _ = score_with_variant(ds, anomalies, "randdir",
                                               seed=f"randdir|{ds}|{idx}|{s}")
                    rank = fuse(ds, cr, rht[idx])
                    bump("randdir", hit(rank, gt, 1), hit(rank, gt, 3))
            if "perturb" in variants:
                for mode in ("del", "add"):
                    for frac in (0.1, 0.2, 0.3):
                        for s in range(args.seeds):
                            cr, _ = score_with_variant(ds, anomalies, "perturb",
                                                       seed=f"perturb|{ds}|{idx}|{mode}|{frac}|{s}",
                                                       frac=frac, mode=mode)
                            rank = fuse(ds, cr, rht[idx])
                            bump(f"perturb_{mode}{int(frac * 100)}",
                                 hit(rank, gt, 1), hit(rank, gt, 3))
        # ---- drop_topo: cache replay with W_topo=0 ----
        if "drop_topo" in variants and idx in cache_cand:
            rank = fuse(ds, cache_cand[idx], rht[idx], w_topo_override=0.0)
            bump("drop_topo", hit(rank, gt, 1), hit(rank, gt, 3))

        if idx % 20 == 0:
            print(f"[{ds} idx={idx}] ...", flush=True)

    # ---- summary ----
    print(f"\n=== {ds} variant results (hit@1 / hit@3) ===")
    out = []
    for key in sorted(results):
        h1, h3, n = results[key]
        denom = n
        if key in ("randdir",) or key.startswith("perturb_"):
            # multiple seeds per query: report per-seed average
            ns = args.seeds
            nq = n // ns
            print(f"{key:<14} {h1 / n:.4f} / {h3 / n:.4f}  (seeds={ns}, queries={nq})")
            out.append({"dataset": ds, "variant": key,
                        "hit1": round(h1 / n, 4), "hit3": round(h3 / n, 4),
                        "n_query": nq, "seeds": ns})
        else:
            print(f"{key:<14} {h1 / n:.4f} / {h3 / n:.4f}  (n={n})")
            out.append({"dataset": ds, "variant": key,
                        "hit1": round(h1 / n, 4), "hit3": round(h3 / n, 4),
                        "n_query": n, "seeds": 1})

    sane = [x for x in sanity if x is not None]
    if sane:
        print(f"\nsanity: replayed-orig top1 == cache-replay top1 in "
              f"{sum(sane)}/{len(sane)} queries")

    if degen_rows:
        import pandas as pd
        df = pd.DataFrame(degen_rows)
        df.to_csv(os.path.join(OUTDIR, f"topo_degeneracy_{ds}.csv"), index=False)
        summ = {
            "dataset": ds,
            "n_queries": len(df),
            "mean_n_cand": round(df["n_cand"].mean(), 2),
            "mean_var_in": round(df["var_in"].mean(), 3),
            "mean_var_out": round(df["var_out"].mean(), 3),
            "mean_var_reach": round(df["var_reach"].mean(), 3),
            "mean_frac_in_eq_out": round(df["frac_in_eq_out"].mean(), 4),
            "mean_frac_sum_eq_1": round(df["frac_sum_eq_1"].mean(), 4),
            "mean_corr_in_out": round(df["corr_in_out"].mean(), 4),
            "frac_queries_corr_ge_0.99": round((df["corr_in_out"] >= 0.99).mean(), 4),
        }
        print("\n=== degeneracy summary ===")
        for k, v in summ.items():
            print(f"  {k}: {v}")
        sp = os.path.join(OUTDIR, "topo_degeneracy_summary.csv")
        exists = os.path.exists(sp)
        with open(sp, "a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(summ.keys()))
            if not exists:
                w.writeheader()
            w.writerow(summ)

    vp = os.path.join(OUTDIR, "topo_variants.csv")
    exists = os.path.exists(vp)
    with open(vp, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
        if not exists:
            w.writeheader()
        w.writerows(out)
    print("\nappended to", vp)


INV = {}
if __name__ == "__main__":
    main()
