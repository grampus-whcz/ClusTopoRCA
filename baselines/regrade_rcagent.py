"""Re-grade RCA-agent's published runs under OUR binary ruler.

The official OpenRCA evaluator counts criteria (which grow with the number of
faults in the window) and awards partial credit for near misses. Our ruler is
stricter and element-based: each required element is a binary hit, and a query
scores the mean of its required elements.

The predictions themselves are not stored, but every RCA-agent run logs, per
query, the criteria that passed. For query idx with ground truth
(component, reason, datetime) from record.csv, an element counts as a hit iff
its ground-truth value appears among the passed criteria.

Output: results/rcagent_binary_regrade.csv
"""
import os, re, sys, glob, collections
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import openrca_data as od            # noqa: E402
import verify_smoke as vs            # noqa: E402

ROOT = "/root/shared-nvme/work/agent/RCA-agent/RCA-agent/experiments_original"
MODELS = ["gpt-4o", "qwen3-235b-a22b-instruct-2507", "glm-4.7"]
PRETTY = {"gpt-4o": "GPT-4o", "qwen3-235b-a22b-instruct-2507": "Qwen3-235B", "glm-4.7": "GLM-4.7"}

BLOCK = re.compile(r"#(\d+)-0:\s*(task_\d+)")
PASSED = re.compile(r"Passed Criteria:\s*(\[.*?\])\s*$", re.M)


def parse_md(path):
    """-> {idx: (task, passed_values)} by scanning blocks sequentially."""
    out = {}
    idx = None
    task = None
    passed = []
    with open(path, errors="ignore") as fh:
        for line in fh:
            m = re.search(r"#(\d+)-0:\s*(task_\d+)", line)
            if m:
                if idx is not None:
                    out[idx] = (task, passed)
                idx, task, passed = int(m.group(1)), m.group(2), []
                continue
            pm = re.search(r"Passed Criteria:\s*(\[.*\])", line)
            if pm and idx is not None:
                passed = re.findall(r"'([^']*)'", pm.group(1))
    if idx is not None:
        out[idx] = (task, passed)
    return out


def md_files(dataset, model):
    base = os.path.join(ROOT, dataset, model)
    fs = sorted(glob.glob(os.path.join(base, "*_extracted_tasks_info.md")))
    if dataset != "Market":
        return fs[:1]
    # Market has one file per cloudbed
    cb1 = [f for f in fs if "cloudbed-1" in f]
    cb2 = [f for f in fs if "cloudbed-2" in f]
    return cb1[:1], cb2[:1]


def grade(dataset, idx2task):
    rec = od.load_records(dataset)
    counts = collections.Counter()
    by = collections.defaultdict(collections.Counter)
    DIFF = {"task_1": "easy", "task_2": "easy", "task_3": "easy",
            "task_4": "mid", "task_5": "mid", "task_6": "mid", "task_7": "hard"}
    for idx, (task, passed) in idx2task.items():
        if idx >= len(rec):
            continue
        gt = rec.iloc[idx]
        need = vs.NEED.get(task, ["component"])
        hits = {
            "component": int(str(gt["component"]) in passed),
            "reason": int(str(gt["reason"]) in passed),
            "time": int(str(gt["datetime"]) in passed),
        }
        s = sum(hits[e] for e in need) / len(need)
        d = DIFF.get(task, "?")
        counts["n"] += 1
        by[d]["n"] += 1
        if s >= 0.999:
            counts["c"] += 1
            by[d]["c"] += 1
        elif s > 0:
            counts["p"] += 1
            by[d]["p"] += 1
    return counts, by


def main():
    rows = []
    for dataset in ["Bank", "Telecom", "Market-1", "Market-2"]:
        ds_dir = {"Market-1": "Market", "Market-2": "Market"}.get(dataset, dataset)
        for model in MODELS:
            sel = md_files(ds_dir, model)
            if isinstance(sel, tuple):
                lst = sel[0] if dataset == "Market-1" else sel[1]
                f = lst[0] if lst else None
            else:
                f = sel[0] if sel else None
            files = f
            if not files:
                print("missing", dataset, model)
                continue
            idx2task = parse_md(files)
            counts, by = grade(dataset, idx2task)
            n = counts["n"]
            print("%-9s %-10s n=%3d  C=%6.2f  P=%6.2f  T=%6.2f   (easy C=%.1f mid C=%.1f hard C=%.1f)"
                  % (dataset, PRETTY[model], n, counts["c"]/n*100, counts["p"]/n*100,
                     (counts["c"]+counts["p"])/n*100,
                     by["easy"]["c"]/max(by["easy"]["n"], 1)*100,
                     by["mid"]["c"]/max(by["mid"]["n"], 1)*100,
                     by["hard"]["c"]/max(by["hard"]["n"], 1)*100))
            rows.append({"dataset": dataset, "model": PRETTY[model], "n": n,
                         "C": round(counts["c"]/n*100, 2), "P": round(counts["p"]/n*100, 2),
                         "T": round((counts["c"]+counts["p"])/n*100, 2),
                         "easy_C": round(by["easy"]["c"]/max(by["easy"]["n"],1)*100, 2),
                         "mid_C": round(by["mid"]["c"]/max(by["mid"]["n"],1)*100, 2),
                         "hard_C": round(by["hard"]["c"]/max(by["hard"]["n"],1)*100, 2)})
    out = os.path.join(HERE, "results", "rcagent_binary_regrade.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print("written:", out)


if __name__ == "__main__":
    main()
