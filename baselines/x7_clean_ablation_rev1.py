#!/usr/bin/env python
"""X7 (M6): clean component attribution ablations, all offline cache replay.

Fusion variants (all byte-compatible with sweep_w_pcsd.py, W_causal=1.0
unless stated):
  full          paper configuration
  wo_topo       W_topo=0   (topology score dropped; candidates unchanged)
  wo_causal     W_causal=0 (causal score dropped; heuristic block only)
  causal_only   W_time=W_topo=W_count=0 (pure RHT ranking)
  wo_count      W_count=0
  wo_time       W_time=0

Reports hit@1/hit@3/MRR per variant per dataset, plus per-query paired
discordance (b/c) and two-sided binomial (McNemar) p for full vs each variant.

No LLM calls. Output: results/rev1_audit/x7_clean_ablation.csv
"""
import csv
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import openrca_data as od  # noqa: E402

OUTDIR = os.path.join(HERE, "results", "rev1_audit")
os.makedirs(OUTDIR, exist_ok=True)

BASE_W = {"Bank": (0.3, 0.4, 0.3), "Telecom": (0.025, 0.025, 0.95),
          "Market-1": (0.1, 0.8, 0.1), "Market-2": (0.1, 0.8, 0.1)}
W_CAUSAL = 1.0
VARIANTS = ["full", "wo_topo", "wo_causal", "causal_only", "wo_count", "wo_time"]


def telecom_cw(entity):
    import re as _re
    m = _re.match(r"^(os|docker|db)_\d+$", entity)
    return {"db": 1.0, "os": 0.9, "docker": 0.85}.get(m.group(1), 0.5) if m else 0.5


def fuse_rank(dataset, cand_rows, rht_scores, variant):
    if not cand_rows:
        return None
    w_t, w_topo, w_c = BASE_W[dataset]
    w_cc = W_CAUSAL
    if variant == "wo_topo":
        w_topo = 0.0
    elif variant == "wo_causal":
        w_cc = 0.0
    elif variant == "causal_only":
        w_t = w_topo = w_c = 0.0
    elif variant == "wo_count":
        w_c = 0.0
    elif variant == "wo_time":
        w_t = 0.0
    vals = [float(rht_scores.get(e, 0.0)) for e in cand_rows]
    v_min, v_max = min(vals), max(vals)
    fused = []
    for i, (e, row) in enumerate(cand_rows.items()):
        base = (w_t * row["time_score"] + w_topo * row["topology_score"]
                + w_c * row["count_score"])
        norm = ((float(rht_scores.get(e, 0.0)) - v_min) / (v_max - v_min)) \
            if v_max > v_min else 0.0
        cw = telecom_cw(e) if dataset == "Telecom" else row.get("component_weight", 1.0)
        denom = w_t + w_topo + w_c + w_cc
        fused.append((e, (base + w_cc * norm) / denom * cw, i))
    fused.sort(key=lambda x: (-x[1], x[2]))
    return [e for e, _, _ in fused]


def load_cache(name):
    d = {}
    with open(os.path.join(HERE, "results", "score_cache", name)) as f:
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
    rows_out = []
    pairs_rows = []
    for ds in ["Bank", "Telecom", "Market-1", "Market-2"]:
        cand = load_cache(f"{ds}.jsonl")
        rht = load_cache(f"{ds}_pcsd.jsonl")
        records = od.load_records(ds)
        ranks = {v: {} for v in VARIANTS}
        for idx in range(len(records)):
            if idx not in cand or idx not in rht:
                continue
            cr = cand[idx].get("cand_rows") or {}
            rs = rht[idx].get("rht_scores") or {}
            if not cr:
                continue
            for v in VARIANTS:
                ranks[v][idx] = fuse_rank(ds, cr, rs, v)

        gt = {idx: records.iloc[idx]["component"] for idx in range(len(records))}

        def hitk(rank, g, k):
            if not rank or g not in rank:
                return 0
            return int(rank.index(g) + 1 <= k)

        def mrr(rank, g):
            if not rank or g not in rank:
                return 0.0
            return 1.0 / (rank.index(g) + 1)

        print(f"\n=== {ds} ===")
        base_stats = {}
        for v in VARIANTS:
            ids = sorted(ranks[v])
            n = len(ids)
            h1 = sum(hitk(ranks[v][i], gt[i], 1) for i in ids)
            h3 = sum(hitk(ranks[v][i], gt[i], 3) for i in ids)
            m = sum(mrr(ranks[v][i], gt[i]) for i in ids)
            base_stats[v] = (h1, h3, m, n, ids)
            print(f"{v:<12} hit@1={h1 / n:.4f} hit@3={h3 / n:.4f} "
                  f"MRR={m / n:.4f} n={n}")
            rows_out.append({"dataset": ds, "variant": v, "hit1": round(h1 / n, 4),
                             "hit3": round(h3 / n, 4), "mrr": round(m / n, 4),
                             "n": n})

        # paired stats vs full
        fv = "full"
        f_ids = base_stats[fv][4]
        for v in VARIANTS:
            if v == fv:
                continue
            common = [i for i in f_ids if i in ranks[v]]
            b = c = 0
            for i in common:
                f_hit = hitk(ranks[fv][i], gt[i], 1)
                v_hit = hitk(ranks[v][i], gt[i], 1)
                if f_hit and not v_hit:
                    b += 1
                elif v_hit and not f_hit:
                    c += 1
            p = binom_p2(b, c)
            print(f"  full vs {v:<12} b={b:3d} c={c:3d} p={p:.4f}")
            pairs_rows.append({"dataset": ds, "comparison": f"full vs {v}",
                               "b_full_only": b, "c_variant_only": c,
                               "mcnemar_p": round(p, 4)})

    for name, rows, fields in [
        ("x7_clean_ablation.csv", rows_out,
         ["dataset", "variant", "hit1", "hit3", "mrr", "n"]),
        ("x7_paired_stats.csv", pairs_rows,
         ["dataset", "comparison", "b_full_only", "c_variant_only", "mcnemar_p"])]:
        with open(os.path.join(OUTDIR, name), "w", newline="",
                  encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(rows)
        print("written:", name)


if __name__ == "__main__":
    main()
