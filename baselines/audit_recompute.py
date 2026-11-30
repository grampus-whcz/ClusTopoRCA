"""Audit script: recompute the paper's tables from the stored per-query results.

Binary element rule (the paper's ruler):
  h_component = exact match, h_time = |dt| <= 60 s, h_reason = exact match
  s(q) = mean over the required elements; C: s=1, P: 0<s<1, T=C+P.
"""
import os, json, collections, itertools, sys

H = "/root/shared-nvme/work/agent/OpenRCA/baselines"
sys.path.insert(0, H)
sys.path.insert(0, "/root/shared-nvme/work/agent/OpenRCA")
import openrca_data as od            # noqa: E402
import verify_smoke as vs            # noqa: E402

DIFF = {"task_1": "easy", "task_2": "easy", "task_3": "easy",
        "task_4": "mid", "task_5": "mid", "task_6": "mid", "task_7": "hard"}

E2E = {
    "Bank": {"8B": "e2e_Bank_pcsd_qwen3_8b.jsonl", "14B": "e2e_Bank_pcsd_qwen3.jsonl",
             "20B": "e2e_Bank_pcsd_gpt.jsonl", "GLM": "e2e_Bank_pcsd_w10.jsonl"},
    "Telecom": {"8B": "e2e_Telecom_pcsd_qwen3_8b.jsonl", "14B": "e2e_Telecom_pcsd_qwen3.jsonl",
                "20B": "e2e_Telecom_pcsd_gpt.jsonl", "GLM": "e2e_Telecom_pcsd_glm53_w10.jsonl"},
    "Market-1": {"8B": "e2e_Market-1_pcsd_qwen3_8b.jsonl", "14B": "e2e_Market-1_pcsd_qwen3.jsonl",
                 "20B": "e2e_Market-1_pcsd_gpt.jsonl", "GLM": "e2e_Market-1_pcsd_w10.jsonl"},
    "Market-2": {"8B": "e2e_Market-2_pcsd_qwen3_8b.jsonl", "14B": "e2e_Market-2_pcsd_qwen3.jsonl",
                 "20B": "e2e_Market-2_pcsd_gpt.jsonl", "GLM": "e2e_Market-2_pcsd_w10.jsonl"},
}

def load(ds, f):
    return [json.loads(l) for l in open(os.path.join(H, "results", f))]

def score(rows, diff=False):
    tot = collections.Counter(); by = collections.defaultdict(collections.Counter)
    for r in rows:
        need = vs.NEED[r["task_index"]]
        h = r["hits"]
        s = sum(h[e] for e in need) / len(need)
        d = DIFF[r["task_index"]]
        tot["n"] += 1; by[d]["n"] += 1
        if s >= 0.999:
            tot["c"] += 1; by[d]["c"] += 1
        elif s > 0:
            tot["p"] += 1; by[d]["p"] += 1
    return tot, by

def pct(t):
    n = t["n"]
    return (round(t["c"]/n*100, 2), round(t["p"]/n*100, 2), round((t["c"]+t["p"])/n*100, 2))

print("== Table 4 (main, C/P/T) ==")
for ds, m in E2E.items():
    for k, f in m.items():
        rows = load(ds, f)
        tot, _ = score(rows)
        print(f"  {ds:9s} {k:4s} {pct(tot)}")

print("== Table 5 (difficulty, Bank) ==")
for k, f in E2E["Bank"].items():
    rows = load("Bank", f); _, by = score(rows, True)
    out = []
    for d in ("easy", "mid", "hard"):
        t = by[d]
        out.append(f"{d} {round(t['c']/t['n']*100,2)}/{round(t['p']/t['n']*100,2)}")
    print(f"  {k:4s} " + " | ".join(out))

print("== Table 6 (element accuracies) ==")
for ds, m in E2E.items():
    rows = load(ds, m["8B"])
    n = len(rows)
    comp = sum(r["hits"]["component"] for r in rows) / n
    tim = sum(r["hits"]["time"] for r in rows) / n
    print(f"  {ds:9s} comp={comp:.3f} time={tim:.3f}")
    for k, f in m.items():
        rows2 = load(ds, f)
        req = [r for r in rows2 if "reason" in vs.NEED[r["task_index"]]]
        acc = sum(r["hits"]["reason"] for r in req) / max(len(req), 1)
        print(f"      reason {k:4s} {acc:.3f} (n={len(req)})")

print("== Routing (fig:routing) ==")
for ds in ("Market-1", "Market-2"):
    for k, f in [("learned 8B", E2E[ds]["8B"]), ("rule 8B", f"e2e_{ds}_rule_8b.jsonl")]:
        rows = load(ds, f); tot, _ = score(rows)
        print(f"  {ds:9s} {k:11s} {pct(tot)}")

print("== Ablation (fig:ablation) ==")
for tag in ("qwen8b", "qwen", "oss", "glm53"):
    f = f"rq3v2_Bank_{tag}.jsonl"
    rows = load("Bank", f)
    for var in ("full", "wo_clu"):
        sel = [r for r in rows if r["variant"] == var]
        tot, _ = score(sel)
        print(f"  {tag:7s} {var:7s} n={tot['n']} {pct(tot)}")
    ft = f"rq3v2_Bank_topo_{tag}.jsonl"
    rows2 = load("Bank", ft)
    tot, _ = score(rows2)
    print(f"  {tag:7s} wo_topo n={tot['n']} {pct(tot)}")
