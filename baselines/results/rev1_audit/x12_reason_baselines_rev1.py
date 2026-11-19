#!/usr/bin/env python
"""X12 (rev1, M8/E6): same-evidence classification baselines + confusion matrices.

Question: does the LLM add anything over lightweight classifiers given the
EXACT same structured evidence block (anomalous attributes xN, KPI profile,
upstream neighbors, entity, anchored time)?

Baselines (trained/calibrated on the dev split ONLY):
  1. majority       -- dev majority class
  2. rules          -- auditable naive-Bayes over the top-4 anomalous attributes
                       (P(r|attr) tables dumped for review)
  3. logistic       -- multinomial LR on [entity one-hot | attr multi-hot+counts
                       | KPI z-scores | upstream multi-hot + lead time]
  4. gbdt           -- HistGradientBoosting on the same features

Conditions:
  * pred         -- entity = scorer top-1 (deployment)
  * correct_pred -- subset of pred where top-1 == gt
  * oracle       -- entity = ground-truth component (oracle analysis)

Reference: LLM (Qwen3-8B, frozen e2e run) reason accuracy on the same queries.
Market-2 has no dev split (EXCLUDED empty): stratified 5-fold CV, flagged.
No LLM calls. Outputs: results/reason_baselines.csv,
rev1_audit/x12_confusion_long.csv, x12_perclass_recall.csv, x12_rules_dump.csv
"""
import json
import os
import sys
from collections import Counter

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS = os.path.abspath(os.path.join(HERE, os.pardir))
BASELINES = os.path.abspath(os.path.join(HERE, os.pardir, os.pardir))
sys.path.insert(0, BASELINES)
os.chdir(BASELINES)  # project modules use relative results/ paths

import openrca_data as od          # noqa: E402
import run_route_ab as rab         # noqa: E402
from sklearn.ensemble import HistGradientBoostingClassifier  # noqa: E402
from sklearn.linear_model import LogisticRegression          # noqa: E402
from sklearn.metrics import (balanced_accuracy_score, confusion_matrix,  # noqa: E402
                             f1_score, recall_score)
from sklearn.model_selection import StratifiedKFold          # noqa: E402

RESULTS = os.path.join(BASELINES, "results")
AUDIT = os.path.join(RESULTS, "rev1_audit")
DATASETS = ["Bank", "Telecom", "Market-1", "Market-2"]
EXCLUDED = {   # dev (tune) split, from rev1_audit/tuning_split_check.py
    "Bank": {51, 48, 112, 71, 88, 70, 68, 72, 86, 47, 45, 65, 53, 52, 57, 54,
             62, 60, 133, 0, 1, 2, 107, 8, 3, 13, 16, 9, 12, 6},
    "Market-1": {0, 2, 4, 5, 6, 7, 8, 9, 12, 13, 14, 16, 20, 21, 23, 27, 29,
                 30, 31, 33, 49, 56},
    "Market-2": set(),
    "Telecom": {2, 5, 8, 12, 17},
}

_frame_cache = {}


def numeric_profile(dataset, ws, we, entity):
    """Same computation as verify_smoke_plus.data_profile but returns the
    sorted z-scores (top-3) and the count of KPIs with z>=2."""
    key = (dataset, ws, we)
    if key not in _frame_cache:
        _frame_cache[key] = od.build_frame(dataset, ws, we, pre_minutes=30,
                                           post_minutes=0)
    df, col2entity = _frame_cache[key]
    cols = [c for c in df.columns if c != "time" and col2entity.get(c) == entity]
    if not cols:
        return [], 0
    base = df[df["time"] < ws]
    win = df[(df["time"] >= ws) & (df["time"] <= we)]
    zs = []
    for c in cols:
        b = base[c]
        med = b.median()
        mad = (b - med).abs().median() * 1.4826
        scale = mad if mad > 0 else (b.std() or 1.0)
        scale = max(scale, abs(med) * 0.01 + 1e-9)
        if len(win):
            zmax = float((win[c] - med).abs().max() / scale)
            if zmax >= 2:
                zs.append(zmax)
    zs.sort(reverse=True)
    return zs[:3], len(zs)


def entity_evidence(anomalies, entity, zs, nkpi):
    """Feature dict for one entity: top-4 attrs w/ counts, earliest ts,
    upstream neighbors w/ lead minutes."""
    ent_anoms = [a for a in anomalies
                 if a["entity"] == entity or
                 (isinstance(a["entity"], str) and entity in a["entity"].split("->"))]
    earliest = min((a["ts"] for a in ent_anoms), default=None)
    attrs = Counter()
    for a in ent_anoms:
        attrs[a["attribute"]] += 1
    top4 = sorted(attrs.items(), key=lambda kv: (-kv[1], kv[0]))[:4]
    ups = {}
    for a in anomalies:
        e = a["entity"]
        if isinstance(e, str) and "->" in e:
            s, t = e.split("->")
            if t == entity:
                ups[s] = min(ups.get(s, np.inf), a["ts"])
    lead = None
    if ups and earliest is not None:
        lead = (min(ups.values()) - earliest) / 60.0
    return {"top4": top4, "earliest": earliest, "ups": sorted(ups)[:3],
            "lead": lead, "zs": zs, "nkpi": nkpi}


def build_features(ev, ent_vocab, attr_vocab):
    x = np.zeros(len(ent_vocab) + 2 * len(attr_vocab) + 5)
    for e, i in ent_vocab.items():
        if ev["entity"] == e:
            x[i] = 1.0
    off = len(ent_vocab)
    for a, cnt in ev["top4"]:
        if a in attr_vocab:
            x[off + attr_vocab[a]] = 1.0
            x[off + len(attr_vocab) + attr_vocab[a]] = cnt
    k = off + 2 * len(attr_vocab)
    for j, z in enumerate(ev.get("zs", [])[:3]):
        x[k + j] = z
    x[k + 3] = ev.get("nkpi", 0)
    for u in ev.get("ups", []):
        if u in ent_vocab:
            x[ent_vocab[u]] = 1.0  # shared one-hot space for upstreams
    x[k + 4] = ev.get("lead") if ev.get("lead") is not None else 0.0
    return x


def fit_predict(name, Xtr, ytr, Xte, classes, rules_store=None):
    if name == "majority":
        maj = Counter(ytr).most_common(1)[0][0]
        return np.array([maj] * len(Xte))
    if name == "rules":
        prior = Counter(ytr)
        attr_cnt = {a: Counter() for a in attr_names_ref}
        for xi, yi_ in zip(Xtr, ytr):
            for j, a in enumerate(attr_names_ref):
                if xi[len(ent_names_ref) + j] > 0:
                    attr_cnt[a][yi_] += 1
        rules_store["prior"] = dict(prior)
        rules_store["attr"] = {a: dict(c) for a, c in attr_cnt.items()}
        log_prior = {c: np.log((prior.get(c, 0) + 1) / (len(ytr) + len(classes)))
                     for c in classes}
        preds = []
        for xi in Xte:
            scores = dict(log_prior)
            for j, a in enumerate(attr_names_ref):
                if xi[len(ent_names_ref) + j] > 0:
                    tot = sum(attr_cnt[a].values())
                    for c in classes:
                        scores[c] += np.log((attr_cnt[a].get(c, 0) + 1) / (tot + len(classes)))
            preds.append(max(scores, key=scores.get))
        return np.array(preds)
    if name == "logistic":
        clf = LogisticRegression(max_iter=3000, C=1.0)
        clf.fit(Xtr, ytr)
        return clf.predict(Xte)
    if name == "gbdt":
        clf = HistGradientBoostingClassifier(max_iter=200, random_state=0)
        clf.fit(Xtr, ytr)
        return clf.predict(Xte)
    raise ValueError(name)


MODELS = ["majority", "rules", "logistic", "gbdt"]
agg_rows, conf_rows, recall_rows, rule_rows, pred_rows = [], [], [], [], []

for ds in DATASETS:
    print(f"===== {ds} =====", flush=True)
    queries, records = od.load_queries(ds), od.load_records(ds)
    inventory = od.candidate_inventory(ds)
    reasons = sorted(records["reason"].unique().tolist())
    n = len(records)
    excl = EXCLUDED[ds]

    # frozen LLM reasons for reference
    llm_reason = {}
    fe = os.path.join(RESULTS, f"e2e_{ds}_pcsd_qwen3_8b.jsonl")
    for line in open(fe):
        r = json.loads(line)
        llm_reason[r["idx"]] = (r.get("llm") or {}).get("reason")

    # per-query evidence (both entity conditions), with pickle cache so that
    # statistics-only reruns are cheap
    import pickle
    cache_pkl = os.path.join(AUDIT, f"x12_evidence_cache_{ds}.pkl")
    if os.path.exists(cache_pkl):
        with open(cache_pkl, "rb") as fh:
            ev_cache, top1_map = pickle.load(fh)
        gt_ent = records["component"].tolist()
        y_all = records["reason"].tolist()
        print(f"loaded cached evidence: {len(ev_cache)} pairs", flush=True)
    else:
        ev_cache = {}
        top1_map, gt_ent = {}, records["component"].tolist()
        y_all = records["reason"].tolist()
        for idx in range(n):
            ws, we = od.parse_window(queries.iloc[idx]["instruction"])
            anomalies = rab.load_relaxed(ds, ws, we)
            fused = rab.fused_rank(ds, idx, ws, we, inventory, anomalies)
            if not fused:
                continue
            top1_map[idx] = fused[0][0]
            for entity in {top1_map[idx], gt_ent[idx]}:
                zs, nkpi = numeric_profile(ds, ws, we, entity)
                ev_cache[(idx, entity)] = entity_evidence(anomalies, entity, zs,
                                                          nkpi)
        with open(cache_pkl, "wb") as fh:
            pickle.dump((ev_cache, top1_map), fh)
        print(f"evidence for {len(ev_cache)} (idx,entity) pairs", flush=True)

    # vocabularies from ALL queries (structure only, no label leakage)
    ents = sorted(set(inventory) | set(gt_ent) | set(top1_map.values()))
    attrs = sorted({a for (i, e) in ev_cache for a, _ in ev_cache[(i, e)]["top4"]})
    ent_vocab = {e: i for i, e in enumerate(ents)}
    attr_vocab = {a: i for i, a in enumerate(attrs)}
    ent_names_ref, attr_names_ref = ents, attrs

    def feats_for(idxs, use_gt):
        X = np.zeros((len(idxs), len(ents) + 2 * len(attrs) + 5))
        for row, idx in enumerate(idxs):
            entity = gt_ent[idx] if use_gt else top1_map[idx]
            ev = dict(ev_cache[(idx, entity)])
            ev["entity"] = entity
            X[row] = build_features(ev, ent_vocab, attr_vocab)
        return X

    valid = sorted(top1_map)
    tune = [i for i in valid if i in excl]
    held = [i for i in valid if i not in excl]
    if not tune:  # Market-2: no dev split -> 5-fold CV on all
        skf = list(StratifiedKFold(5, shuffle=True, random_state=0).split(
            np.zeros(len(valid)), [y_all[i] for i in valid]))
        folds = []
        for tr_pos, te_pos in skf:
            folds.append(([valid[i] for i in tr_pos], [valid[i] for i in te_pos]))
    else:
        folds = [(tune, held)]

    for cond, use_gt, subset in [
            ("pred", False, None), ("oracle", True, None),
            ("correct_pred", False, [i for i in held if top1_map[i] == gt_ent[i]])]:
        if subset is not None and not subset:
            continue
        for m in MODELS:
            y_true_all, y_pred_all, cv_used = [], [], False
            llm_hits, llm_n = {}, {}
            for tr_idx, te_idx in folds:
                if subset is not None:
                    te_idx = [i for i in te_idx if i in set(subset)]
                    if not te_idx:
                        continue
                Xtr = feats_for(tr_idx, use_gt)
                ytr = [y_all[i] for i in tr_idx]
                Xte = feats_for(te_idx, use_gt)
                yte = [y_all[i] for i in te_idx]
                store = {}
                pred = fit_predict(m, Xtr, ytr, Xte, reasons, store)
                for idx, t, p in zip(te_idx, yte, pred):
                    pred_rows.append({"dataset": ds, "condition": cond,
                                      "model": m, "idx": idx, "y_true": t,
                                      "y_pred": p})
                y_true_all += yte
                y_pred_all += list(pred)
                cv_used = cv_used or (not tune)
                if m == "rules" and store:
                    for a, cnt in store["attr"].items():
                        tot = sum(cnt.values())
                        if tot >= 2:
                            best = max(cnt, key=cnt.get)
                            rule_rows.append({"dataset": ds, "condition": cond,
                                              "attr": a, "rule_class": best,
                                              "support": tot,
                                              "p_rule_class": round(cnt[best] / tot, 3),
                                              **{f"n_{k}": v for k, v in cnt.items()}})
                # LLM reference: pool raw per-query hits across folds
                for i in te_idx:
                    lr = llm_reason.get(i)
                    if lr is not None:
                        llm_hits[i] = int(lr == y_all[i])
            if not y_true_all:
                continue
            yt, yp = np.array(y_true_all), np.array(y_pred_all)
            agg_rows.append({"dataset": ds, "condition": cond, "model": m,
                             "n_test": len(yt), "cv": cv_used,
                             "accuracy": round((yt == yp).mean(), 4),
                             "macro_f1": round(f1_score(yt, yp, average="macro",
                                                        zero_division=0), 4),
                             "balanced_acc": round(balanced_accuracy_score(yt, yp), 4)})
            cm = confusion_matrix(yt, yp, labels=reasons)
            for i, a in enumerate(reasons):
                for j, p in enumerate(reasons):
                    if cm[i, j]:
                        conf_rows.append({"dataset": ds, "condition": cond,
                                          "model": m, "actual": a, "pred": p,
                                          "n": int(cm[i, j])})
            rec = recall_score(yt, yp, labels=reasons, average=None,
                               zero_division=0)
            for c, v in zip(reasons, rec):
                recall_rows.append({"dataset": ds, "condition": cond, "model": m,
                                    "class": c, "recall": round(v, 3)})
        # LLM reference (frozen Qwen3-8B), pooled across folds, single row
        if llm_hits:
            agg_rows.append({"dataset": ds, "condition": cond,
                             "model": "LLM(Qwen3-8B)", "n_test": len(llm_hits),
                             "cv": False,
                             "accuracy": round(np.mean(list(llm_hits.values())), 4),
                             "macro_f1": None, "balanced_acc": None})
            for i, h in llm_hits.items():
                pred_rows.append({"dataset": ds, "condition": cond,
                                  "model": "LLM(Qwen3-8B)", "idx": i,
                                  "y_true": y_all[i],
                                  "y_pred": "HIT" if h else "MISS"})

pd.DataFrame(agg_rows).to_csv(os.path.join(RESULTS, "reason_baselines.csv"),
                              index=False)
pd.DataFrame(conf_rows).to_csv(os.path.join(AUDIT, "x12_confusion_long.csv"),
                               index=False)
pd.DataFrame(recall_rows).to_csv(os.path.join(AUDIT, "x12_perclass_recall.csv"),
                                 index=False)
pd.DataFrame(rule_rows).to_csv(os.path.join(AUDIT, "x12_rules_dump.csv"),
                               index=False)
pd.DataFrame(pred_rows).to_csv(os.path.join(AUDIT, "x12_predictions.csv"),
                               index=False)
print(pd.DataFrame(agg_rows).to_string(index=False))
print("\nwrote reason_baselines.csv, x12_confusion_long.csv, "
      "x12_perclass_recall.csv, x12_rules_dump.csv, x12_predictions.csv")
