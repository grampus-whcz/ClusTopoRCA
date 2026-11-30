"""Single-fault subset comparison under the official evaluator.

On a query whose scoring_points describe exactly one fault instance the official
protocol and a binary element rule coincide, so both methods are directly
comparable. Multi-fault queries are reported separately because the official
evaluator requires as many answers as there are fault instances: a single-answer
submission is scored 0 there by construction.
"""
import os, re, sys, json, glob, collections
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import openrca_data as od                    # noqa: E402
from main.evaluate import evaluate           # noqa: E402

NOTES = {"gpt-4o": "GPT-4o", "qwen3-235b-a22b-instruct-2507": "Qwen3-235B", "glm-4.7": "GLM-4.7"}
ROOT = "/root/shared-nvme/work/agent/RCA-agent/RCA-agent/experiments_original"

OURS = {
    "Bank": ["e2e_Bank_pcsd_qwen3_8b.jsonl", "e2e_Bank_pcsd_qwen3.jsonl",
             "e2e_Bank_pcsd_gpt.jsonl", "e2e_Bank_pcsd_w10.jsonl"],
    "Telecom": ["e2e_Telecom_pcsd_qwen3_8b.jsonl", "e2e_Telecom_pcsd_qwen3.jsonl",
                "e2e_Telecom_pcsd_gpt.jsonl", "e2e_Telecom_pcsd_glm53_w10.jsonl"],
    "Market-1": ["e2e_Market-1_pcsd_qwen3_8b.jsonl", "e2e_Market-1_pcsd_qwen3.jsonl",
                 "e2e_Market-1_pcsd_gpt.jsonl", "e2e_Market-1_pcsd_w10.jsonl"],
    "Market-2": ["e2e_Market-2_pcsd_qwen3_8b.jsonl", "e2e_Market-2_pcsd_qwen3.jsonl",
                 "e2e_Market-2_pcsd_gpt.jsonl", "e2e_Market-2_pcsd_w10.jsonl"],
}


def n_faults(sp):
    """number of fault instances described by the scoring points"""
    k = len(re.findall(r"The (?:\d+-th|only) root cause occurrence time", sp))
    k = max(k, len(re.findall(r"The (?:\d+-th|only) predicted root cause component", sp)))
    return max(k, 1)


def fmt_ts(ts):
    return pd.to_datetime(int(ts), unit="s", utc=True).tz_convert("Asia/Shanghai").strftime("%Y-%m-%d %H:%M:%S")


def score_ours(fname, q):
    rows = [json.loads(l) for l in open(os.path.join(HERE, "results", fname))]
    out = {}
    for r in rows:
        idx = r["idx"]
        pred = {}
        if r.get("anchored_time"):
            pred["root cause occurrence datetime"] = fmt_ts(r["anchored_time"])
        if r.get("component"):
            pred["root cause component"] = r["component"]
        llm = r.get("llm") or {}
        if llm.get("reason"):
            pred["root cause reason"] = llm["reason"]
        out[idx] = evaluate(json.dumps(pred, ensure_ascii=False), str(q.iloc[idx]["scoring_points"]))[2]
    return out


def score_rca(dataset, model, q):
    """official per-query scores from the published run summaries"""
    d = {"Market-1": "Market", "Market-2": "Market"}.get(dataset, dataset)
    fs = sorted(glob.glob(os.path.join(ROOT, d, model, "*_task_summary.csv")))
    if d == "Market":
        cb = "cloudbed-1" if dataset == "Market-1" else "cloudbed-2"
        fs = [f for f in fs if cb in f]
    if not fs:
        return {}
    df = pd.read_csv(fs[0])
    out = {}
    for _, r in df.iterrows():
        m = re.search(r"#(\d+)-0", str(r["task_id"]))
        if not m:
            continue
        out[int(m.group(1))] = float(r["max_score"])
    return out


def agg(scores, workers, sel):
    c = p = n = 0
    for idx in sel:
        if idx in scores:
            n += 1
            s = scores[idx]
            c += int(s >= 0.999)
            p += int(0 < s < 0.999)
    return n, c, p


def main():
    for ds in ["Bank", "Telecom", "Market-1", "Market-2"]:
        q = od.load_queries(ds)
        nf = {i: n_faults(str(q.iloc[i]["scoring_points"])) for i in range(len(q))}
        single = [i for i in range(len(q)) if nf[i] == 1]
        multi = [i for i in range(len(q)) if nf[i] > 1]
        print("=== %s  单故障 %d 条 / 多故障 %d 条" % (ds, len(single), len(multi)))

        heads = ["8B", "14B", "20B", "GLM"]
        for h, f in zip(heads, OURS[ds]):
            sc = score_ours(f, q)
            n, c, p = agg(sc, None, single)
            print("   ours %-4s single n=%3d C=%5.2f P=%5.2f T=%5.2f" % (h, n, c/n*100, p/n*100, (c+p)/n*100))
        for m in ["gpt-4o", "qwen3-235b-a22b-instruct-2507", "glm-4.7"]:
            sc = score_rca(ds, m, q)
            if not sc:
                print("   rca  %-10s (missing)" % m)
                continue
            n, c, p = agg(sc, None, single)
            print("   rca  %-10s single n=%3d C=%5.2f P=%5.2f T=%5.2f" % (NOTES[m], n, c/n*100, p/n*100, (c+p)/n*100))


if __name__ == "__main__":
    main()
