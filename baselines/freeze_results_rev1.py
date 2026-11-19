#!/usr/bin/env python
"""E0 / X1: Freeze per-query results and audit scoring consistency (revision 1).

Reads the paper's result files (e2e pcsd main runs, rq3v2 ablations, Market
detector-routing runs), normalizes them into per-query records, recomputes
C/P/T with the exact rule used by the experiment scripts
(C: score>=0.999; P: 0<score<0.999; score = hits-on-needed / |needed|),
and cross-checks every number in the paper's main tables against the frozen
files. Also audits silent query drops, duplicates, non-integer totals, and
reproduces the RCA-agent rows from experiments_original summaries.

Outputs (results/rev1_audit/):
  manifest.json, predictions.csv, per_query_scores.csv, table_data.csv,
  audit_report.md
"""
import csv
import glob
import json
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS = os.path.join(HERE, "results")
OUTDIR = os.path.join(RESULTS, "rev1_audit")
REPO = "/root/shared-nvme/work/agent/OpenRCA"
RCA_ORIG = "/root/shared-nvme/work/agent/RCA-agent/RCA-agent/experiments_original"

os.makedirs(OUTDIR, exist_ok=True)

NEED = {"task_1": ["time"], "task_2": ["reason"], "task_3": ["component"],
        "task_4": ["time", "reason"], "task_5": ["time", "component"],
        "task_6": ["component", "reason"],
        "task_7": ["time", "component", "reason"]}
DIFF = {"task_1": "easy", "task_2": "easy", "task_3": "easy",
        "task_4": "mid", "task_5": "mid", "task_6": "mid", "task_7": "hard"}
EXPECTED_N = {"Bank": 136, "Telecom": 51, "Market-1": 70, "Market-2": 78}

# ---------------------------------------------------------------- configs ---
MODEL_MAP = {"qwen3_8b": "Qwen3-8B", "qwen3": "Qwen3-14B", "gpt": "GPT-OSS-20B",
             "w10": "GLM-5.3-Flash", "glm53_w10": "GLM-5.3-Flash",
             "8b": "Qwen3-8B", "14b": "Qwen3-14B", "20b": "GPT-OSS-20B",
             "glm": "GLM-5.3-Flash",
             "qwen8b": "Qwen3-8B", "qwen": "Qwen3-14B", "oss": "GPT-OSS-20B",
             "glm53": "GLM-5.3-Flash"}

MAIN_FILES = {
    ("Bank", "Qwen3-8B"): "e2e_Bank_pcsd_qwen3_8b.jsonl",
    ("Bank", "Qwen3-14B"): "e2e_Bank_pcsd_qwen3.jsonl",
    ("Bank", "GPT-OSS-20B"): "e2e_Bank_pcsd_gpt.jsonl",
    ("Bank", "GLM-5.3-Flash"): "e2e_Bank_pcsd_w10.jsonl",
    ("Telecom", "Qwen3-8B"): "e2e_Telecom_pcsd_qwen3_8b.jsonl",
    ("Telecom", "Qwen3-14B"): "e2e_Telecom_pcsd_qwen3.jsonl",
    ("Telecom", "GPT-OSS-20B"): "e2e_Telecom_pcsd_gpt.jsonl",
    ("Telecom", "GLM-5.3-Flash"): "e2e_Telecom_pcsd_glm53_w10.jsonl",
    ("Market-1", "Qwen3-8B"): "e2e_Market-1_pcsd_qwen3_8b.jsonl",
    ("Market-1", "Qwen3-14B"): "e2e_Market-1_pcsd_qwen3.jsonl",
    ("Market-1", "GPT-OSS-20B"): "e2e_Market-1_pcsd_gpt.jsonl",
    ("Market-1", "GLM-5.3-Flash"): "e2e_Market-1_pcsd_w10.jsonl",
    ("Market-2", "Qwen3-8B"): "e2e_Market-2_pcsd_qwen3_8b.jsonl",
    ("Market-2", "Qwen3-14B"): "e2e_Market-2_pcsd_qwen3.jsonl",
    ("Market-2", "GPT-OSS-20B"): "e2e_Market-2_pcsd_gpt.jsonl",
    ("Market-2", "GLM-5.3-Flash"): "e2e_Market-2_pcsd_w10.jsonl",
}
RQ3_FILES = {
    "Qwen3-8B": "rq3v2_Bank_qwen8b.jsonl",
    "Qwen3-14B": "rq3v2_Bank_qwen.jsonl",
    "GPT-OSS-20B": "rq3v2_Bank_oss.jsonl",
    "GLM-5.3-Flash": "rq3v2_Bank_glm53.jsonl",
}
RQ3_TOPO_FILES = {
    "Qwen3-8B": "rq3v2_Bank_topo_qwen8b.jsonl",
    "Qwen3-14B": "rq3v2_Bank_topo_qwen.jsonl",
    "GPT-OSS-20B": "rq3v2_Bank_topo_oss.jsonl",
    "GLM-5.3-Flash": "rq3v2_Bank_topo_glm53.jsonl",
}
RULE_FILES = {
    ("Market-1", "Qwen3-8B"): "e2e_Market-1_rule_8b.jsonl",
    ("Market-1", "Qwen3-14B"): "e2e_Market-1_rule_14b.jsonl",
    ("Market-1", "GPT-OSS-20B"): "e2e_Market-1_rule_20b.jsonl",
    ("Market-1", "GLM-5.3-Flash"): "e2e_Market-1_rule_glm.jsonl",
    ("Market-2", "Qwen3-8B"): "e2e_Market-2_rule_8b.jsonl",
    ("Market-2", "Qwen3-14B"): "e2e_Market-2_rule_14b.jsonl",
    ("Market-2", "GPT-OSS-20B"): "e2e_Market-2_rule_20b.jsonl",
    ("Market-2", "GLM-5.3-Flash"): "e2e_Market-2_rule_glm.jsonl",
}

RCA_MODELS = {"GPT-4o": "gpt-4o",
              "Qwen3-235B": "qwen3-235b-a22b-instruct-2507",
              "GLM-4.7": "glm-4.7"}

# ------------------------------------------------------- paper table values -
PAPER_T3 = {  # (dataset, model) -> (C, P, T); Market rows are cb-1+cb-2 combined
    ("Bank", "Qwen3-8B"): (13.97, 16.18, 30.15),
    ("Bank", "Qwen3-14B"): (14.71, 13.97, 28.68),
    ("Bank", "GPT-OSS-20B"): (12.50, 14.71, 27.21),
    ("Bank", "GLM-5.3-Flash"): (13.24, 14.71, 27.94),
    ("Telecom", "Qwen3-8B"): (21.57, 15.69, 37.25),
    ("Telecom", "Qwen3-14B"): (13.73, 19.61, 33.33),
    ("Telecom", "GPT-OSS-20B"): (11.76, 23.53, 35.29),
    ("Telecom", "GLM-5.3-Flash"): (15.69, 17.65, 33.33),
    ("Market", "Qwen3-8B"): (0.68, 10.81, 11.49),
    ("Market", "Qwen3-14B"): (2.70, 10.14, 12.84),
    ("Market", "GPT-OSS-20B"): (1.35, 9.46, 10.81),
    ("Market", "GLM-5.3-Flash"): (1.35, 9.46, 10.81),
    ("Bank", "RCA-GPT-4o"): (6.62, 11.76, 18.38),
    ("Bank", "RCA-Qwen3-235B"): (8.82, 19.12, 27.94),
    ("Bank", "RCA-GLM-4.7"): (9.56, 16.91, 26.47),
    ("Telecom", "RCA-GPT-4o"): (7.84, 3.92, 11.76),
    ("Telecom", "RCA-Qwen3-235B"): (9.80, 9.80, 19.61),
    ("Telecom", "RCA-GLM-4.7"): (15.69, 17.65, 33.33),
    ("Market", "RCA-GPT-4o"): (4.05, 16.22, 20.27),
    ("Market", "RCA-Qwen3-235B"): (1.35, 14.19, 15.54),
    ("Market", "RCA-GLM-4.7"): (6.76, 22.30, 29.05),
}
PAPER_T5 = {  # (variant, model) -> Total
    ("full", "Qwen3-8B"): 28.89, ("full", "Qwen3-14B"): 29.55,
    ("full", "GPT-OSS-20B"): 28.15, ("full", "GLM-5.3-Flash"): 29.41,
    ("wo_clu", "Qwen3-8B"): 20.74, ("wo_clu", "Qwen3-14B"): 20.77,
    ("wo_clu", "GPT-OSS-20B"): 25.56, ("wo_clu", "GLM-5.3-Flash"): 22.96,
    ("wo_topo", "Qwen3-8B"): 11.76, ("wo_topo", "Qwen3-14B"): 10.29,
    ("wo_topo", "GPT-OSS-20B"): 16.91, ("wo_topo", "GLM-5.3-Flash"): 13.97,
}
PAPER_T5_HIT1 = {"full": 0.272, "wo_clu": 0.193}
PAPER_T12 = {  # (cloudbed, detector, model) -> (C, P, T)
    ("Market-1", "learned", "Qwen3-8B"): (0.00, 11.43, 11.43),
    ("Market-1", "learned", "Qwen3-14B"): (0.00, 12.86, 12.86),
    ("Market-1", "learned", "GPT-OSS-20B"): (0.00, 11.43, 11.43),
    ("Market-1", "learned", "GLM-5.3-Flash"): (0.00, 11.43, 11.43),
    ("Market-2", "learned", "Qwen3-8B"): (1.28, 10.26, 11.54),
    ("Market-2", "learned", "Qwen3-14B"): (5.13, 7.69, 12.82),
    ("Market-2", "learned", "GPT-OSS-20B"): (2.56, 7.69, 10.26),
    ("Market-2", "learned", "GLM-5.3-Flash"): (2.56, 7.69, 10.26),
    ("Market-1", "rule", "Qwen3-8B"): (4.29, 12.86, 17.14),
    ("Market-1", "rule", "Qwen3-14B"): (4.29, 12.86, 17.14),
    ("Market-1", "rule", "GPT-OSS-20B"): (2.86, 12.86, 15.71),
    ("Market-1", "rule", "GLM-5.3-Flash"): (2.86, 11.43, 14.29),
    ("Market-2", "rule", "Qwen3-8B"): (6.41, 11.54, 17.95),
    ("Market-2", "rule", "Qwen3-14B"): (7.69, 10.26, 17.95),
    ("Market-2", "rule", "GPT-OSS-20B"): (7.69, 10.26, 17.95),
    ("Market-2", "rule", "GLM-5.3-Flash"): (6.41, 11.54, 17.95),
}
PAPER_COMP_ALLQUERY = {"Bank": 27.21, "Telecom": 21.57,
                       "Market-1": 2.86, "Market-2": 12.82}
PAPER_T11 = {  # element-restricted accuracies
    "component": {"Bank": 0.296, "Telecom": 0.217, "Market-1": 0.024, "Market-2": 0.133},
    "time": {"Bank": 0.115, "Telecom": 0.097, "Market-1": 0.025, "Market-2": 0.028},
    "reason_llm": {("Bank", "Qwen3-8B"): 0.244, ("Bank", "Qwen3-14B"): 0.244,
                   ("Bank", "GPT-OSS-20B"): 0.205, ("Bank", "GLM-5.3-Flash"): 0.218,
                   ("Telecom", "Qwen3-8B"): 0.485, ("Telecom", "Qwen3-14B"): 0.364,
                   ("Telecom", "GPT-OSS-20B"): 0.424, ("Telecom", "GLM-5.3-Flash"): 0.394,
                   ("Market-1", "Qwen3-8B"): 0.150, ("Market-1", "Qwen3-14B"): 0.175,
                   ("Market-1", "GPT-OSS-20B"): 0.150, ("Market-1", "GLM-5.3-Flash"): 0.150,
                   ("Market-2", "Qwen3-8B"): 0.042, ("Market-2", "Qwen3-14B"): 0.083,
                   ("Market-2", "GPT-OSS-20B"): 0.042, ("Market-2", "GLM-5.3-Flash"): 0.042},
}

# ------------------------------------------------------------------ helpers -
def read_jsonl(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def cpt(score_list, denom):
    """C/P/T percentages with the experiment scripts' rule."""
    n = max(denom, 1)
    c = sum(1 for s in score_list if s >= 0.999)
    p = sum(1 for s in score_list if 0 < s < 0.999)
    return round(c / n * 100, 2), round(p / n * 100, 2), round((c + p) / n * 100, 2)


def norm_e2e(dataset, model, tag, rows, source="e2e", variant="full"):
    """Normalize e2e_pipeline_test.py output rows."""
    out = []
    for r in rows:
        need = NEED.get(r["task_index"], [])
        llm = r.get("llm")
        raw = r.get("raw_response") or ""
        out.append({
            "source": source, "dataset": dataset, "model": model, "variant": variant,
            "config": tag, "idx": r["idx"], "task_index": r["task_index"],
            "difficulty": DIFF.get(r["task_index"], "?"),
            "gt_component": r["gt"]["component"], "gt_reason": r["gt"]["reason"],
            "gt_timestamp": r["gt"]["timestamp"],
            "pred_component": r.get("component"),
            "pred_time": r.get("anchored_time"),
            "pred_reason": (llm or {}).get("reason"),
            "output_valid": int(llm is not None and not str(raw).startswith("ERR")),
            "hit_component": r["hits"]["component"], "hit_time": r["hits"]["time"],
            "hit_reason": r["hits"]["reason"],
            "score": r["score"], "n_needed": len(need),
            "k_correct": sum(r["hits"][el] for el in need),
        })
    return out


def norm_rq3(model, tag, rows, forced_variant=None):
    """Normalize rq3_ablation.py output rows."""
    out = []
    for r in rows:
        task = r.get("task") or r.get("task_index")
        need = NEED.get(task, [])
        pred = r["pred"]
        out.append({
            "source": "rq3v2", "dataset": "Bank", "model": model,
            "variant": forced_variant or r["variant"],
            "config": tag, "idx": r["idx"], "task_index": task,
            "difficulty": r.get("diff") or DIFF.get(task, "?"),
            "gt_component": r["gt"], "gt_reason": None, "gt_timestamp": None,
            "pred_component": pred.get("component"),
            "pred_time": pred.get("time"),
            "pred_reason": pred.get("reason"),
            "output_valid": 1,
            "hit_component": r["hits"]["component"], "hit_time": r["hits"]["time"],
            "hit_reason": r["hits"]["reason"],
            "score": r["score"], "n_needed": len(need),
            "k_correct": sum(r["hits"][el] for el in need),
        })
    return out


def agg_config(rows, denom_full):
    """Aggregate one config's rows into metrics."""
    scores = [r["score"] for r in rows]
    n_rows = len(rows)
    c, p, t = cpt(scores, n_rows)
    cF, pF, tF = cpt(scores, denom_full)  # full-denominator variant
    comp_req = [r for r in rows if "component" in NEED[r["task_index"]]]
    time_req = [r for r in rows if "time" in NEED[r["task_index"]]]
    reason_req = [r for r in rows if "reason" in NEED[r["task_index"]]]
    def rate(rs, key):
        return round(sum(r[key] for r in rs) / max(len(rs), 1), 4)
    idxs = [r["idx"] for r in rows]
    dup = sorted({i for i in idxs if idxs.count(i) > 1})
    missing = sorted(set(range(denom_full)) - set(idxs))
    return {
        "n_rows": n_rows, "n_expected": denom_full,
        "C": c, "P": p, "T": t,
        "C_fulldenom": cF, "P_fulldenom": pF, "T_fulldenom": tF,
        "mean_element_score": round(sum(scores) / max(n_rows, 1) * 100, 2),
        "comp_hit1_allquery": round(sum(r["hit_component"] for r in rows) / max(denom_full, 1) * 100, 2),
        "comp_acc_req": rate(comp_req, "hit_component"),
        "time_acc_req": rate(time_req, "hit_time"),
        "reason_acc_req": rate(reason_req, "hit_reason"),
        "n_comp_req": len(comp_req), "n_time_req": len(time_req),
        "n_reason_req": len(reason_req),
        "n_output_invalid": sum(1 for r in rows if not r["output_valid"]),
        "dup_idx": dup, "missing_idx": missing,
    }


# --------------------------------------------------------------------- load -
all_preds = []
config_rows = defaultdict(list)   # (source, dataset, model, variant, file) -> rows
file_meta = {}

def add(source, dataset, model, variant, fname, normed):
    key = (source, dataset, model, variant, fname)
    config_rows[key].extend(normed)
    all_preds.extend(normed)
    file_meta[fname] = {"rows": len(normed), "key": key}

for (ds, model), fname in MAIN_FILES.items():
    path = os.path.join(RESULTS, fname)
    if not os.path.exists(path):
        print("MISSING FILE:", fname)
        continue
    add("e2e", ds, model, "full", fname, norm_e2e(ds, model, fname, read_jsonl(path)))

for model, fname in RQ3_FILES.items():
    path = os.path.join(RESULTS, fname)
    if not os.path.exists(path):
        print("MISSING FILE:", fname)
        continue
    rows = read_jsonl(path)
    # split by variant inside the file
    by_var = defaultdict(list)
    for r in rows:
        by_var[r["variant"]].append(r)
    for var, vrows in by_var.items():
        add("rq3v2", "Bank", model, var, fname, norm_rq3(model, fname, vrows))

for model, fname in RQ3_TOPO_FILES.items():
    path = os.path.join(RESULTS, fname)
    if not os.path.exists(path):
        print("MISSING FILE:", fname)
        continue
    add("rq3v2", "Bank", model, "wo_topo", fname,
        norm_rq3(model, fname, read_jsonl(path), forced_variant="wo_topo"))

for (ds, model), fname in RULE_FILES.items():
    path = os.path.join(RESULTS, fname)
    if not os.path.exists(path):
        print("MISSING FILE:", fname)
        continue
    add("e2e_rule", ds, model, "rule_detector", fname,
        norm_e2e(ds, model, fname, read_jsonl(path),
                 source="e2e_rule", variant="rule_detector"))

# ------------------------------------------------------------- aggregation -
table_rows = []
for (source, ds, model, variant, fname), rows in sorted(config_rows.items()):
    a = agg_config(rows, EXPECTED_N[ds])
    table_rows.append({"source": source, "dataset": ds, "model": model,
                       "variant": variant, "file": fname, **a})

# --------------------------------------------------------------- audit ------
report = []
def rep(s=""):
    report.append(s)
    print(s)

def close(a, b, tol=0.06):
    return abs(a - b) <= tol

rep("# X1 / E0 结果冻结与算术审计报告")
rep("")
rep("## 1. 文件完整性（静默丢弃 / 重复 / 无效输出）")
rep("")
rep("| 文件 | 行数 | 期望 | 缺失idx | 重复idx | 无效输出 |")
rep("|---|---|---|---|---|---|")
for tr in table_rows:
    miss = len(tr["missing_idx"])
    dup = len(tr["dup_idx"])
    flag = ""
    if miss or dup or tr["n_output_invalid"]:
        flag = " ⚠"
    rep(f"| {tr['file']} [{tr['variant']}] | {tr['n_rows']} | {tr['n_expected']} "
        f"| {miss} | {dup} | {tr['n_output_invalid']} |{flag}")
rep("")

rep("## 2. 表 3 主结果对账（冻结文件复算 vs 论文值）")
rep("")
rep("| 数据集 | 模型 | 复算 C/P/T | 论文 C/P/T | 一致 |")
rep("|---|---|---|---|---|")
for (ds, model), fname in MAIN_FILES.items():
    tr = next(t for t in table_rows if t["file"] == fname and t["variant"] == "full")
    key = (ds if not ds.startswith("Market") else None, model)
    rep(f"| {ds} | {model} | {tr['C']:.2f}/{tr['P']:.2f}/{tr['T']:.2f} | "
        f"见Market合并行 | — |")
# Market combined
rep("")
rep("Market 合并（cb-1+cb-2, n=148）:")
for model in ["Qwen3-8B", "Qwen3-14B", "GPT-OSS-20B", "GLM-5.3-Flash"]:
    rows = [r for k, rs in config_rows.items()
            if k[0] == "e2e" and k[1].startswith("Market") and k[2] == model
            for r in rs]
    c, p, t = cpt([r["score"] for r in rows], 148)
    paper = PAPER_T3[("Market", model)]
    ok = "✓" if (close(c, paper[0]) and close(p, paper[1]) and close(t, paper[2])) else "✗"
    rep(f"- {model}: 复算 {c:.2f}/{p:.2f}/{t:.2f} vs 论文 {paper} {ok}")
rep("")
for ds in ["Bank", "Telecom"]:
    for model in ["Qwen3-8B", "Qwen3-14B", "GPT-OSS-20B", "GLM-5.3-Flash"]:
        tr = next(t for t in table_rows if t["dataset"] == ds and t["model"] == model
                  and t["source"] == "e2e" and t["variant"] == "full")
        paper = PAPER_T3[(ds, model)]
        ok = "✓" if (close(tr["C"], paper[0]) and close(tr["P"], paper[1])
                     and close(tr["T"], paper[2])) else "✗"
        rep(f"- {ds}/{model}: 复算 {tr['C']:.2f}/{tr['P']:.2f}/{tr['T']:.2f} "
            f"vs 论文 {paper} {ok}")
rep("")

rep("## 3. 组件定位与要素精度对账")
rep("")
for ds in ["Bank", "Telecom", "Market-1", "Market-2"]:
    tr = next(t for t in table_rows if t["dataset"] == ds and t["source"] == "e2e"
              and t["model"] == "Qwen3-8B" and t["variant"] == "full")
    paper = PAPER_COMP_ALLQUERY[ds]
    ok = "✓" if close(tr["comp_hit1_allquery"], paper, 0.1) else "✗"
    rep(f"- {ds} 组件命中(全查询分母): 复算 {tr['comp_hit1_allquery']:.2f} vs 论文 {paper} {ok}")
    ok2 = "✓" if close(tr["comp_acc_req"], PAPER_T11["component"][ds], 0.005) else "✗"
    ok3 = "✓" if close(tr["time_acc_req"], PAPER_T11["time"][ds], 0.005) else "✗"
    rep(f"  组件(要素限定 {tr['n_comp_req']}): {tr['comp_acc_req']:.3f} vs "
        f"{PAPER_T11['component'][ds]} {ok2}；时刻(要素限定 {tr['n_time_req']}): "
        f"{tr['time_acc_req']:.3f} vs {PAPER_T11['time'][ds]} {ok3}")
rep("")
rep("原因要素（要素限定分母）:")
for ds in ["Bank", "Telecom", "Market-1", "Market-2"]:
    for model in ["Qwen3-8B", "Qwen3-14B", "GPT-OSS-20B", "GLM-5.3-Flash"]:
        tr = next(t for t in table_rows if t["dataset"] == ds and t["model"] == model
                  and t["source"] == "e2e" and t["variant"] == "full")
        paper = PAPER_T11["reason_llm"][(ds, model)]
        ok = "✓" if close(tr["reason_acc_req"], paper, 0.005) else "✗"
        if ok == "✗":
            rep(f"- ✗ {ds}/{model}: 复算 {tr['reason_acc_req']:.3f} vs 论文 {paper}")
rep("（仅列出不一致项；无输出即全部一致）")
rep("")

rep("## 4. 表 5 消融对账（重点：28.89/29.55 等非整数值的来源）")
rep("")
rep("| 变体 | 模型 | n | C/P/T(整数百) | 全分母T | 均值得分 | 论文T | 诊断 |")
rep("|---|---|---|---|---|---|---|---|")
for variant in ["full", "wo_clu", "wo_topo"]:
    for model in ["Qwen3-8B", "Qwen3-14B", "GPT-OSS-20B", "GLM-5.3-Flash"]:
        cand = [t for t in table_rows if t["source"] == "rq3v2"
                and t["variant"] == variant and t["model"] == model]
        if not cand:
            rep(f"| {variant} | {model} | — | 无数据 | | | {PAPER_T5[(variant, model)]} | ✗ 缺文件 |")
            continue
        tr = cand[0]
        paper = PAPER_T5[(variant, model)]
        diag = []
        if close(tr["T"], paper):
            diag.append("=整数C/P/T")
        if close(tr["T_fulldenom"], paper):
            diag.append("=全分母T")
        if close(tr["mean_element_score"], paper):
            diag.append("=均值得分")
        if not diag:
            diag.append(f"✗ 均不符(差{paper - tr['T']:+.2f})")
        rep(f"| {variant} | {model} | {tr['n_rows']} | "
            f"{tr['C']:.2f}/{tr['P']:.2f}/{tr['T']:.2f} | {tr['T_fulldenom']:.2f} "
            f"| {tr['mean_element_score']:.2f} | {paper} | {';'.join(diag)} |")
rep("")
# hit@1 for full / wo_clu (model-independent claim)
for variant in ["full", "wo_clu"]:
    hits = {}
    for model in ["Qwen3-8B", "Qwen3-14B", "GPT-OSS-20B", "GLM-5.3-Flash"]:
        cand = [t for t in table_rows if t["source"] == "rq3v2"
                and t["variant"] == variant and t["model"] == model]
        if cand:
            hits[model] = round(cand[0]["comp_hit1_allquery"] / 100, 3)
    rep(f"- {variant} 组件 hit@1 逐骨干: {hits} (论文 {PAPER_T5_HIT1[variant]})")
rep("")

rep("## 5. 表 12 检测器路由对账")
rep("")
for (cb, det, model), paper in sorted(PAPER_T12.items()):
    src = "e2e_rule" if det == "rule" else "e2e"
    tr = next((t for t in table_rows if t["dataset"] == cb and t["model"] == model
               and t["source"] == src and
               (t["variant"] == "rule_detector") == (det == "rule")
               and t["source"] != "rq3v2"), None)
    if tr is None:
        rep(f"- {cb}/{det}/{model}: 无数据 vs 论文 {paper} ✗")
        continue
    ok = "✓" if (close(tr["C"], paper[0]) and close(tr["P"], paper[1])
                 and close(tr["T"], paper[2])) else "✗"
    rep(f"- {cb}/{det}/{model}: 复算 {tr['C']:.2f}/{tr['P']:.2f}/{tr['T']:.2f} "
        f"vs 论文 {paper} {ok}")
rep("")

rep("## 6. RCA-agent 行复现（experiments_original）")
rep("")
for ds_dir, ds_name in [("Bank", "Bank"), ("Telecom", "Telecom"), ("Market", "Market")]:
    for label, mdir in RCA_MODELS.items():
        g = sorted(glob.glob(os.path.join(RCA_ORIG, ds_dir, mdir, "*_global_summary.csv")))
        if not g:
            rep(f"- {ds_name}/{label}: 未找到 global_summary ✗")
            continue
        # pool all cloudbed summaries by raw counts
        nc = np_ = nt = nq = 0
        for path in g:
            with open(path, encoding="utf-8") as f:
                row = list(csv.DictReader(f))[0]
            nc += int(row["total_actual_solved_tasks"])
            np_ += int(row["total_partial_actual_solved_tasks"])
            nt += int(row["total_solved_tasks"])
            nq += int(row["total_tasks"])
        ac, pc, tc = (round(nc / nq * 100, 2), round(np_ / nq * 100, 2),
                      round(nt / nq * 100, 2))
        paper = PAPER_T3.get((ds_name, f"RCA-{label}"))
        ok = "✓" if paper and close(ac, paper[0], 0.05) and close(pc, paper[1], 0.05) \
            and close(tc, paper[2], 0.05) else "✗"
        rep(f"- {ds_name}/{label}: global_summary 汇总({nq}条) {ac:.2f}/{pc:.2f}/{tc:.2f} "
            f"vs 论文 {paper} {ok}")
rep("")

rep("## 7. 整数值检验（Total×N/100 是否为整数）")
rep("")
for tr in table_rows:
    if tr["source"] not in ("e2e", "e2e_rule"):
        continue
    n = tr["n_rows"]
    successes = tr["T"] * n / 100
    frac = abs(successes - round(successes))
    if frac > 0.01:
        rep(f"- ⚠ {tr['file']} [{tr['variant']}]: T={tr['T']} × n={n} → "
            f"{successes:.3f} 非整数")
rep("（无输出即主实验/路由全部可由整数成功数产生）")
rep("")

# --------------------------------------------------------------- outputs ----
# predictions.csv
pred_fields = ["source", "dataset", "model", "variant", "config", "idx",
               "task_index", "difficulty", "gt_component", "gt_reason",
               "gt_timestamp", "pred_component", "pred_time", "pred_reason",
               "output_valid", "hit_component", "hit_time", "hit_reason",
               "score", "n_needed", "k_correct"]
with open(os.path.join(OUTDIR, "predictions.csv"), "w", newline="",
          encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=pred_fields)
    w.writeheader()
    for r in all_preds:
        w.writerow(r)

# per_query_scores.csv (adds C/P flags + mean-element contribution)
with open(os.path.join(OUTDIR, "per_query_scores.csv"), "w", newline="",
          encoding="utf-8") as f:
    fields = pred_fields + ["is_correct", "is_partial", "element_score"]
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    for r in all_preds:
        s = r["score"]
        w.writerow({**r, "is_correct": int(s >= 0.999),
                    "is_partial": int(0 < s < 0.999), "element_score": s})

# table_data.csv
td_fields = ["source", "dataset", "model", "variant", "file", "n_rows",
             "n_expected", "C", "P", "T", "C_fulldenom", "P_fulldenom",
             "T_fulldenom", "mean_element_score", "comp_hit1_allquery",
             "comp_acc_req", "time_acc_req", "reason_acc_req",
             "n_comp_req", "n_time_req", "n_reason_req", "n_output_invalid",
             "dup_idx", "missing_idx"]
with open(os.path.join(OUTDIR, "table_data.csv"), "w", newline="",
          encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=td_fields)
    w.writeheader()
    for tr in table_rows:
        w.writerow(tr)

# manifest.json
manifest = {
    "created_by": "freeze_results_rev1.py (X1/E0 audit)",
    "scoring_rule": "score=hits_on_needed/|needed|; C: score>=0.999; "
                    "P: 0<score<0.999; time hit: |pred-gt|<=60s; "
                    "component/reason: exact match",
    "expected_query_counts": EXPECTED_N,
    "files": {k: {"rows": v["rows"]} for k, v in sorted(file_meta.items())},
    "paper_configs": {
        "main": {f"{ds}|{m}": f for (ds, m), f in MAIN_FILES.items()},
        "rq3": RQ3_FILES, "rq3_topo": RQ3_TOPO_FILES,
        "rule": {f"{ds}|{m}": f for (ds, m), f in RULE_FILES.items()}},
    "notes": [
        "e2e_pipeline_test.py / rq3_ablation.py: 'if not ans: continue' — "
        "LLM 调用失败的查询不进入分母（见 table_data.csv n_rows vs n_expected）",
        "RCA-agent 行来源: experiments_original/*_global_summary.csv",
        "top1_vs_top1.py 使用 test/result/ 与 2026-08-11 旧缓存 CSV，"
        "与论文主表口径不同，不作为论文依据",
    ],
}
with open(os.path.join(OUTDIR, "manifest.json"), "w", encoding="utf-8") as f:
    json.dump(manifest, f, ensure_ascii=False, indent=2)

with open(os.path.join(OUTDIR, "audit_report.md"), "w", encoding="utf-8") as f:
    f.write("\n".join(report) + "\n")

print("\nwritten to", OUTDIR)
