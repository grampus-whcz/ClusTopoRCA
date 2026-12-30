# -*- coding: utf-8 -*-
"""E7 (major revision): same prompt, free-text answer format -- does the JSON
constraint affect reason accuracy?  One fixed backbone (qwen3:14b, already
served by the running Ollama), all four datasets.

The evidence and the prompt text are identical to e2e_pipeline_test.semantic_call
except for the output-format instruction (JSON object -> three plain-text lines).
Only queries whose task requires the reason element are evaluated.
"""
import os, sys, json, re, argparse, time
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import offline_scorer as osf
import openrca_data as od
import verify_smoke as vs
import verify_smoke_plus as vsp
import run_route_ab as rab
import e2e_pipeline_test as e2e
from openai import OpenAI

OUT = os.path.join(HERE, "results", "rev_major")
os.makedirs(OUT, exist_ok=True)


def build_prompt(dataset, entity, reasons, ws, we, anomalies, attrs, earliest_ts):
    start_str = od.datetime.fromtimestamp(ws, od.TZ8).strftime("%Y-%m-%d %H:%M:%S")
    end_str = od.datetime.fromtimestamp(we, od.TZ8).strftime("%Y-%m-%d %H:%M:%S")
    prof = vsp.data_profile(dataset, ws, we, entity) or "    (no KPI series available)"
    ups = vsp.upstream_timing(dataset, ws, we, entity, anomalies)
    top_attrs = sorted(attrs.items(), key=lambda kv: -kv[1])[:4]
    attr_s = ", ".join(f"{a}(x{c})" for a, c in top_attrs) or "none"
    first_str = pd.to_datetime(int(earliest_ts), unit="s", utc=True) \
        .tz_convert("Asia/Shanghai").strftime("%Y-%m-%d %H:%M:%S") if earliest_ts else "unknown"
    vocab = ", ".join(reasons)
    return f"""Dataset fault window: {start_str} to {end_str} (UTC+8).
Root-cause component (fixed by the scorer): {entity}.
Estimated occurrence time (first anomaly of {entity}): {first_str}.
Evidence from the topological stage:
- anomalous attributes (xN): {attr_s}
- KPI profile:
{prof}
- upstream neighbors: {ups}

Tasks:
1. State the fault reason, which MUST be exactly one of: {vocab}.
2. Describe the likely propagation path in one sentence.
3. Rate your confidence (high / medium / low).
Answer in plain text only, with no JSON and no markdown. Use exactly three lines:
Line 1: the fault reason (one of the options above, copied exactly)
Line 2: the propagation path in one sentence
Line 3: the confidence (high, medium or low)"""


def parse_reason(text, vocab):
    if not text:
        return None
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    for l in lines[:2]:
        l = re.sub(r"^[\-\*\u2022\s]+", "", l)
        l = re.sub(r"^\d+[\.\)]\s*", "", l)
        l = re.sub(r"^(fault reason|root cause reason|reason|fault type)\s*[:：]\s*", "", l, flags=re.I)
        l = l.strip().strip('"\'`*').strip(". ")
        for v in vocab:
            if l.lower() == v.lower():
                return v
    tl = text.lower()
    for v in sorted(vocab, key=len, reverse=True):
        if v.lower() in tl:
            return v
    return None


def call(client, model, prompt):
    kwargs = {"model": model,
              "messages": [{"role": "system", "content": "You are a precise SRE describing a confirmed root cause."},
                           {"role": "user", "content": prompt}],
              "temperature": 0.0}
    if str(model).lower().startswith("qwen3") and "11434" in str(getattr(client, "base_url", "")):
        kwargs["extra_body"] = {"think": False}
    if "glm" in str(model).lower():
        kwargs["extra_body"] = {"thinking": {"type": "disabled"}}
    try:
        r = client.chat.completions.create(**kwargs)
    except Exception:
        kwargs.pop("extra_body", None)
        r = client.chat.completions.create(**kwargs)
    return r.choices[0].message.content


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--datasets", nargs="+", default=["Bank", "Telecom", "Market-1", "Market-2"])
    ap.add_argument("--model", default="qwen3:14b")
    ap.add_argument("--api-base", default="http://127.0.0.1:11434/v1")
    ap.add_argument("--api-key", default="ollama")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--out", default="E7_freetext.jsonl")
    a = ap.parse_args()

    client = OpenAI(api_key=a.api_key, base_url=a.api_base, timeout=600, max_retries=2)
    outpath = os.path.join(OUT, a.out)
    done = set()
    if os.path.exists(outpath):
        for l in open(outpath):
            try:
                done.add(json.loads(l)["key"])
            except Exception:
                pass
    fout = open(outpath, "a")
    for ds in a.datasets:
        e2e.preload_rht_cache(ds, "pcsd")
        vs.W_CAUSAL = 1.0
        q, rec = od.load_queries(ds), od.load_records(ds)
        inv = od.candidate_inventory(ds)
        reasons = sorted(rec["reason"].unique().tolist())
        idxs = [i for i in range(len(rec)) if "reason" in vs.NEED[str(q.iloc[i]["task_index"])]]
        if a.limit:
            idxs = idxs[:a.limit]
        for idx in idxs:
            key = f"{ds}|{idx}"
            if key in done:
                continue
            t0 = time.time()
            ws, we = od.parse_window(q.iloc[idx]["instruction"])
            anomalies = rab.load_relaxed(ds, ws, we)
            fused = rab.fused_rank(ds, idx, ws, we, inv, anomalies)
            if not fused:
                continue
            top1 = fused[0][0]
            ent_ts = [x["ts"] for x in anomalies if x["entity"] == top1 or
                      (isinstance(x["entity"], str) and top1 in x["entity"].split("->"))]
            earliest = min(ent_ts) if ent_ts else None
            attrs = {}
            for x in anomalies:
                if x["entity"] == top1 or (isinstance(x["entity"], str) and top1 in x["entity"].split("->")):
                    attrs[x["attribute"]] = attrs.get(x["attribute"], 0) + 1
            prompt = build_prompt(ds, top1, reasons, ws, we, anomalies, attrs, earliest)
            try:
                text = call(client, a.model, prompt)
                ok = True
            except Exception as ex:
                text = f"ERROR: {type(ex).__name__}: {ex}"; ok = False
            pred = parse_reason(text, reasons)
            gt_r = str(rec.iloc[idx]["reason"])
            row = dict(key=key, dataset=ds, idx=idx, task=str(q.iloc[idx]["task_index"]),
                       gt_reason=gt_r, pred_reason=pred, hit=int(pred == gt_r),
                       parsed=int(pred is not None), ok=int(ok),
                       runtime_s=round(time.time() - t0, 1), response=text)
            fout.write(json.dumps(row, ensure_ascii=False) + "\n"); fout.flush()
            print(key, "hit" if pred == gt_r else "miss", pred, "%.1fs" % (time.time() - t0), flush=True)
    fout.close()

    rows = [json.loads(l) for l in open(outpath)]
    d = pd.DataFrame(rows)
    print(d.groupby("dataset").agg(n=("hit", "size"), parsed=("parsed", "mean"),
                                   hit=("hit", "mean")).round(4))
    print("pooled:", len(d), round(d.parsed.mean(), 4), round(d.hit.mean(), 4))


if __name__ == "__main__":
    main()
