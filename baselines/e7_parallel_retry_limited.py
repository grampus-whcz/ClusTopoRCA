# -*- coding: utf-8 -*-
"""E7 parallel retry: send the remaining missing Market queries concurrently
(shared Ollama, NUM_PARALLEL=4), so they are queued together instead of one
after another.  Reuses e7_freetext.build_prompt / parse_reason / call."""
import os, sys, json, time
from concurrent.futures import ThreadPoolExecutor, as_completed

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import e7_freetext as E7
import e2e_pipeline_test as e2e
import verify_smoke as vs
import openrca_data as od
import run_route_ab as rab
from openai import OpenAI

OUT = os.path.join(HERE, "results", "rev_major")
OUTFILE = os.path.join(OUT, "E7_freetext.jsonl")
DS = ["Bank", "Telecom", "Market-1", "Market-2"]


def main():
    rows = [json.loads(l) for l in open(OUTFILE)]
    done = {r["key"] for r in rows if r.get("ok") == 1}
    print("existing valid:", len(done), "total rows:", len(rows), flush=True)

    jobs = []
    reasons_by_ds = {}
    for ds in DS:
        e2e.preload_rht_cache(ds, "pcsd")
        vs.W_CAUSAL = 1.0
        q, rec = od.load_queries(ds), od.load_records(ds)
        inv = od.candidate_inventory(ds)
        reasons = sorted(rec["reason"].unique().tolist())
        reasons_by_ds[ds] = reasons
        for idx in range(len(rec)):
            if "reason" not in vs.NEED[str(q.iloc[idx]["task_index"])]:
                continue
            key = f"{ds}|{idx}"
            if key in done:
                continue
            ws, we = od.parse_window(q.iloc[idx]["instruction"])
            anomalies = rab.load_relaxed(ds, ws, we)
            fused = rab.fused_rank(ds, idx, ws, we, inv, anomalies)
            if not fused:
                print("no fused", key); continue
            top1 = fused[0][0]
            ent_ts = [x["ts"] for x in anomalies if x["entity"] == top1 or
                      (isinstance(x["entity"], str) and top1 in x["entity"].split("->"))]
            earliest = min(ent_ts) if ent_ts else None
            attrs = {}
            for x in anomalies:
                if x["entity"] == top1 or (isinstance(x["entity"], str) and top1 in x["entity"].split("->")):
                    attrs[x["attribute"]] = attrs.get(x["attribute"], 0) + 1
            prompt = E7.build_prompt(ds, top1, reasons, ws, we, anomalies, attrs, earliest)
            gt_r = str(rec.iloc[idx]["reason"])
            jobs.append((key, ds, idx, gt_r, prompt))
    print("missing jobs:", len(jobs), [j[0] for j in jobs], flush=True)

    client = OpenAI(api_key="ollama", base_url="http://127.0.0.1:11434/v1", timeout=900, max_retries=1)

    def call_limited(client_, prompt, max_tokens=600):
        kw = {"model": "qwen3:14b",
              "messages": [{"role": "system", "content": "You are a precise SRE describing a confirmed root cause."},
                           {"role": "user", "content": prompt}],
              "temperature": 0.0, "max_tokens": max_tokens,
              "extra_body": {"think": False}}
        try:
            r = client_.chat.completions.create(**kw)
        except Exception:
            kw.pop("extra_body", None)
            r = client_.chat.completions.create(**kw)
        return r.choices[0].message.content

    def run(job):
        key, ds, idx, gt_r, prompt = job
        t0 = time.time()
        try:
            text = call_limited(client, prompt); ok = 1
        except Exception as ex:
            text = f"ERROR: {type(ex).__name__}: {ex}"; ok = 0
        pred = E7.parse_reason(text, reasons_by_ds[ds]) if ok else None
        return dict(key=key, dataset=ds, idx=idx, task=None,
                    gt_reason=gt_r, pred_reason=pred, hit=int(pred == gt_r),
                    parsed=int(pred is not None), ok=int(ok),
                    runtime_s=round(time.time() - t0, 1), response=text)

    with open(OUTFILE, "a") as fout, ThreadPoolExecutor(max_workers=5) as ex:
        futs = {ex.submit(run, j): j for j in jobs}
        for fu in as_completed(futs):
            row = fu.result()
            fout.write(json.dumps(row, ensure_ascii=False) + "\n"); fout.flush()
            print(row["key"], "ok" if row["ok"] else "ERR", "hit" if row["hit"] else "miss",
                  row["pred_reason"], row["runtime_s"], flush=True)

    rows = [json.loads(l) for l in open(OUTFILE)]
    ok = [r for r in rows if r.get("ok") == 1]
    print("after: rows", len(rows), "valid", len(ok), "hit", sum(r["hit"] for r in ok))


if __name__ == "__main__":
    main()
