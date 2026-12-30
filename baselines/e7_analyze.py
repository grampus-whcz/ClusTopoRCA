# -*- coding: utf-8 -*-
"""E7 analysis: free-text vs single-JSON reason accuracy, paired by query."""
import os, sys, json, math
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = HERE  # baselines dir expected when run remotely
OUT = os.path.join(BASE, "results", "rev_major")
DS = ["Bank", "Telecom", "Market-1", "Market-2"]


def mcnemar(a, b):
    a = list(map(int, a)); b = list(map(int, b))
    n10 = sum(1 for x, y in zip(a, b) if x == 1 and y == 0)
    n01 = sum(1 for x, y in zip(a, b) if x == 0 and y == 1)
    n = n10 + n01
    if n == 0:
        return 1.0, n10, n01
    # exact two-sided binomial test
    k = min(n10, n01)
    p = sum(math.comb(n, i) for i in range(0, k + 1)) * 2.0 / (2 ** n)
    return min(1.0, p), n10, n01


ev = [json.loads(l) for l in open(os.path.join(OUT, "E7_freetext.jsonl"))]
df = pd.DataFrame(ev)
print("rows:", len(df), "parsed:", df.parsed.mean().round(4), "hit:", df.hit.mean().round(4))
print("valid rows:", int(df.ok.sum()), "of", len(df))
df = df[df.ok == 1].reset_index(drop=True)

rows = []
for ds in DS:
    d = df[df.dataset == ds].copy()
    j = {r["idx"]: r for r in map(json.loads,
         open(os.path.join(BASE, "results", f"e2e_{ds}_pcsd_qwen3.jsonl")))}
    d["json_hit"] = [int(j[i]["hits"].get("reason", 0)) if i in j else None for i in d.idx]
    d["json_reason"] = [j[i].get("llm", {}).get("reason") if (i in j and j[i].get("llm")) else None for i in d.idx]
    d["agree"] = (d.pred_reason == d.json_reason).astype(float)
    p, n10, n01 = mcnemar(d.hit, d.json_hit)
    rows.append(dict(dataset=ds, n=len(d), free_acc=d.hit.mean(), json_acc=d.json_hit.mean(),
                     agreement=d.agree.mean(), free_win=n10, json_win=n01, mcnemar_p=p,
                     parsed=d.parsed.mean()))
    print(ds, rows[-1])
    d[["dataset", "idx", "gt_reason", "pred_reason", "hit", "parsed", "json_reason",
       "json_hit", "agree"]].to_csv(os.path.join(OUT, f"E7_paired_{ds}.csv"), index=False)

allr = pd.DataFrame(rows)
allr.to_csv(os.path.join(OUT, "E7_summary.csv"), index=False)
print(allr.round(4).to_string(index=False))
print("pooled free", df.hit.mean().round(4), "pooled json", df["json_hit"].mean() if "json_hit" in df else "")
# pooled test
dall = pd.concat([pd.read_csv(os.path.join(OUT, f"E7_paired_{ds}.csv")) for ds in DS], ignore_index=True)
p, n10, n01 = mcnemar(dall.hit, dall.json_hit)
print("pooled n", len(dall), "free", round(dall.hit.mean(), 4), "json", round(dall.json_hit.mean(), 4),
      "free_win", n10, "json_win", n01, "p", round(p, 4), "agreement", round(dall.agree.mean(), 4))
