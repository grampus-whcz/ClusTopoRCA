# -*- coding: utf-8 -*-
"""Retry the last two E7 queries through the NATIVE Ollama /api/chat endpoint
with think=false, because the OpenAI-compatible endpoint ignored think=false
and the model spent thousands of tokens on hidden reasoning."""
import os, sys, json, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE); sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import e7_freetext as E7
import e2e_pipeline_test as e2e
import verify_smoke as vs
import openrca_data as od
import run_route_ab as rab

OUT = os.path.join(HERE, "results", "rev_major")
OUTFILE = os.path.join(OUT, "E7_freetext.jsonl")
DS = ["Bank", "Telecom", "Market-1", "Market-2"]


def native_call(prompt, num_predict=600):
    payload = {"model": "qwen3:14b",
               "messages": [{"role": "system", "content": "You are a precise SRE describing a confirmed root cause."},
                            {"role": "user", "content": prompt}],
               "stream": False, "think": False,
               "options": {"temperature": 0.0, "num_predict": num_predict}}
    req = urllib.request.Request("http://127.0.0.1:11434/api/chat",
                                 data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        out = json.loads(r.read())
    return out.get("message", {}).get("content", "")


def main():
    rows = [json.loads(l) for l in open(OUTFILE)]
    good = [r for r in rows if r.get("parsed") == 1 and r.get("ok") == 1]
    if len(good) != len(rows):
        print("dropping invalid rows:", [r["key"] for r in rows if r not in good])
        with open(OUTFILE, "w") as f:
            for r in good:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    done = {r["key"] for r in good}
    print("valid existing:", len(done))

    jobs = []; reasons_by_ds = {}
    for ds in DS:
        e2e.preload_rht_cache(ds, "pcsd"); vs.W_CAUSAL = 1.0
        q, rec = od.load_queries(ds), od.load_records(ds)
        inv = od.candidate_inventory(ds)
        reasons = sorted(rec["reason"].unique().tolist()); reasons_by_ds[ds] = reasons
        for idx in range(len(rec)):
            if "reason" not in vs.NEED[str(q.iloc[idx]["task_index"])]:
                continue
            key = f"{ds}|{idx}"
            if key in done:
                continue
            ws, we = od.parse_window(q.iloc[idx]["instruction"])
            anomalies = rab.load_relaxed(ds, ws, we)
            fused = rab.fused_rank(ds, idx, ws, we, inv, anomalies)
            top1 = fused[0][0]
            ent_ts = [x["ts"] for x in anomalies if x["entity"] == top1 or
                      (isinstance(x["entity"], str) and top1 in x["entity"].split("->"))]
            earliest = min(ent_ts) if ent_ts else None
            attrs = {}
            for x in anomalies:
                if x["entity"] == top1 or (isinstance(x["entity"], str) and top1 in x["entity"].split("->")):
                    attrs[x["attribute"]] = attrs.get(x["attribute"], 0) + 1
            prompt = E7.build_prompt(ds, top1, reasons, ws, we, anomalies, attrs, earliest)
            jobs.append((key, ds, idx, str(rec.iloc[idx]["reason"]), prompt))
    print("missing:", [j[0] for j in jobs], flush=True)

    def run(job):
        key, ds, idx, gt_r, prompt = job
        t0 = time.time()
        try:
            text = native_call(prompt); ok = 1
        except Exception as ex:
            text = f"ERROR: {type(ex).__name__}: {ex}"; ok = 0
        pred = E7.parse_reason(text, reasons_by_ds[ds]) if ok else None
        return dict(key=key, dataset=ds, idx=idx, task=None, gt_reason=gt_r,
                    pred_reason=pred, hit=int(pred == gt_r), parsed=int(pred is not None),
                    ok=int(ok), runtime_s=round(time.time() - t0, 1), response=text)

    with open(OUTFILE, "a") as fout:
        with ThreadPoolExecutor(max_workers=2) as ex:
            for row in ex.map(run, jobs):
                fout.write(json.dumps(row, ensure_ascii=False) + "\n"); fout.flush()
                print(row["key"], "ok" if row["ok"] else "ERR", "hit" if row["hit"] else "miss",
                      row["pred_reason"], row["runtime_s"], "len", len(row["response"]), flush=True)

    rows = [json.loads(l) for l in open(OUTFILE)]
    ok = [r for r in rows if r.get("ok") == 1]
    print("after: rows", len(rows), "valid", len(ok), "parsed", sum(r.get("parsed", 0) for r in rows),
          "hit", sum(r.get("hit", 0) for r in ok))


if __name__ == "__main__":
    main()
