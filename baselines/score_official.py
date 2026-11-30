"""Re-score ClusTopoRCA predictions with OpenRCA's official evaluator.

Both sides of Table 3 are then scored by the identical function:
main/evaluate.py + query.csv scoring_points (which may contain one or more
root-cause instances per query).

Usage:
  python score_official.py --run  Bank_pcsd_gpt --dataset Bank
  python score_official.py --all
"""
import argparse, json, os, sys, collections
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
from main.evaluate import evaluate            # noqa: E402
import openrca_data as od                     # noqa: E402

DIFF = {"task_1": "easy", "task_2": "easy", "task_3": "easy",
        "task_4": "mid", "task_5": "mid", "task_6": "mid", "task_7": "hard"}

# (dataset, result file, tag)
RUNS = [
    ("Bank", "e2e_Bank_pcsd_qwen3_8b.jsonl", "qwen3-8b"),
    ("Bank", "e2e_Bank_pcsd_qwen3.jsonl", "qwen3-14b"),
    ("Bank", "e2e_Bank_pcsd_gpt.jsonl", "gpt-oss"),
    ("Bank", "e2e_Bank_pcsd_w10.jsonl", "glm"),
    ("Telecom", "e2e_Telecom_pcsd_qwen3_8b.jsonl", "qwen3-8b"),
    ("Telecom", "e2e_Telecom_pcsd_qwen3.jsonl", "qwen3-14b"),
    ("Telecom", "e2e_Telecom_pcsd_gpt.jsonl", "gpt-oss"),
    ("Telecom", "e2e_Telecom_pcsd_glm53_w10.jsonl", "glm"),
    ("Market-1", "e2e_Market-1_pcsd_qwen3_8b.jsonl", "qwen3-8b"),
    ("Market-1", "e2e_Market-1_pcsd_qwen3.jsonl", "qwen3-14b"),
    ("Market-1", "e2e_Market-1_pcsd_gpt.jsonl", "gpt-oss"),
    ("Market-1", "e2e_Market-1_pcsd_w10.jsonl", "glm"),
    ("Market-2", "e2e_Market-2_pcsd_qwen3_8b.jsonl", "qwen3-8b"),
    ("Market-2", "e2e_Market-2_pcsd_qwen3.jsonl", "qwen3-14b"),
    ("Market-2", "e2e_Market-2_pcsd_gpt.jsonl", "gpt-oss"),
    ("Market-2", "e2e_Market-2_pcsd_w10.jsonl", "glm"),
    ("Bank", "rq3v2_Bank_qwen8b.jsonl", "rq3-full/qwen8b"),
    ("Bank", "rq3v2_Bank_qwen.jsonl", "rq3-full/qwen"),
    ("Bank", "rq3v2_Bank_oss.jsonl", "rq3-full/oss"),
    ("Bank", "rq3v2_Bank_glm53.jsonl", "rq3-full/glm"),
    ("Bank", "rq3v2_Bank_topo_qwen8b.jsonl", "rq3-topo/qwen8b"),
    ("Bank", "rq3v2_Bank_topo_qwen.jsonl", "rq3-topo/qwen"),
    ("Bank", "rq3v2_Bank_topo_oss.jsonl", "rq3-topo/oss"),
    ("Bank", "rq3v2_Bank_topo_glm53.jsonl", "rq3-topo/glm"),
    ("Market-1", "e2e_Market-1_rule_8b.jsonl", "rule/qwen3-8b"),
    ("Market-1", "e2e_Market-1_rule_14b.jsonl", "rule/qwen3-14b"),
    ("Market-1", "e2e_Market-1_rule_20b.jsonl", "rule/gpt-oss"),
    ("Market-1", "e2e_Market-1_rule_glm.jsonl", "rule/glm"),
    ("Market-2", "e2e_Market-2_rule_8b.jsonl", "rule/qwen3-8b"),
    ("Market-2", "e2e_Market-2_rule_14b.jsonl", "rule/qwen3-14b"),
    ("Market-2", "e2e_Market-2_rule_20b.jsonl", "rule/gpt-oss"),
    ("Market-2", "e2e_Market-2_rule_glm.jsonl", "rule/glm"),
]


def fmt_ts(ts):
    return pd.to_datetime(int(ts), unit="s", utc=True) \
        .tz_convert("Asia/Shanghai").strftime("%Y-%m-%d %H:%M:%S")


def score_one(df_q, rows, difficulty=False):
    tot = collections.Counter()
    by = collections.defaultdict(collections.Counter)
    n_by = collections.Counter()
    for r in rows:
        idx = r["idx"]
        sp = str(df_q.iloc[idx]["scoring_points"])
        task = str(df_q.iloc[idx]["task_index"])
        d = DIFF.get(task, "?")
        # NOTE: main/evaluate.py parses the prediction with a positional regex
        # (datetime, component, reason), so the key order must match exactly.
        pred = {}
        if r.get("pred"):                      # rq3 ablation schema
            p = r["pred"]
            if p.get("time"):
                pred["root cause occurrence datetime"] = fmt_ts(p["time"])
            if p.get("component"):
                pred["root cause component"] = p["component"]
            if p.get("reason"):
                pred["root cause reason"] = p["reason"]
        else:                                   # e2e schema
            if r.get("anchored_time"):
                pred["root cause occurrence datetime"] = fmt_ts(r["anchored_time"])
            if r.get("component"):
                pred["root cause component"] = r["component"]
            llm = r.get("llm") or {}
            if llm.get("reason"):
                pred["root cause reason"] = llm["reason"]
        s = evaluate(json.dumps(pred, ensure_ascii=False), sp)[2]
        tot["n"] += 1
        if s >= 0.999:
            tot["c"] += 1
            by[d]["c"] += 1
        elif s > 0:
            tot["p"] += 1
            by[d]["p"] += 1
        by[d]["n"] += 1
        n_by[d] += 1
    return tot, by


def report(name, tot, by):
    n = tot["n"]
    print("%-22s n=%3d  C=%6.2f  P=%6.2f  T=%6.2f" %
          (name, n, tot["c"] / n * 100, tot["p"] / n * 100, (tot["c"] + tot["p"]) / n * 100))
    if by:
        for d in ("easy", "mid", "hard"):
            if by[d]["n"]:
                m = by[d]["n"]
                print("      %-5s n=%3d C=%6.2f P=%6.2f T=%6.2f" %
                      (d, m, by[d]["c"] / m * 100, by[d]["p"] / m * 100,
                       (by[d]["c"] + by[d]["p"]) / m * 100))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default=None)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--difficulty", action="store_true")
    args = ap.parse_args()

    cache = {}
    if args.all:
        for ds, f, tag in RUNS:
            if ds not in cache:
                cache[ds] = od.load_queries(ds)
            rows = [json.loads(l) for l in open(os.path.join(HERE, "results", f))]
            if f.startswith("rq3v2"):
                # keep only the "full" variant rows for the full rows file
                if "topo" not in f:
                    rows = [r for r in rows if r.get("variant") == "full"]
            tot, by = score_one(cache[ds], rows, args.difficulty)
            report("%s/%s" % (ds, tag), tot, by)


if __name__ == "__main__":
    main()
