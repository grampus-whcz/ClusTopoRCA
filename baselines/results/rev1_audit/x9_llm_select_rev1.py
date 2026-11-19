#!/usr/bin/env python
"""X9 (rev1, M6): LLM-selected component with FIXED candidate set (Bank).

Candidate set identical to Full (fused_rank top-K of the offline scorer,
K=5), only the component-selection decision is delegated to the LLM in a
single call per query that also produces the vocabulary-constrained reason
(same stage-4 contract as e2e_pipeline_test.semantic_call). Occurrence time
= deterministic first-anomaly anchor of the LLM-chosen component, exactly
as Full.

Output: results/e2e_llm_select_Bank_qwen3_8b.jsonl
Audit:  results/rev1_audit/x9_llm_select_summary.csv
Resume: results/rev1_audit/x9_llm_cache_Bank.jsonl (incremental, keyed by idx)
"""
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))            # rev1_audit/
BASELINES = os.path.abspath(os.path.join(HERE, os.pardir, os.pardir))  # baselines/
sys.path.insert(0, BASELINES)

import openrca_data as od                                   # noqa: E402
import run_route_ab as rab                                  # noqa: E402
import verify_smoke as vs                                   # noqa: E402
from openai import OpenAI                                   # noqa: E402

NEED = vs.NEED
MODEL = "qwen3-8b-8k"
API_BASE = "http://127.0.0.1:11434/v1"
API_KEY = "ollama"
TOPK = 5
DATASET = "Bank"
FULL_FILE = f"e2e_{DATASET}_pcsd_qwen3_8b.jsonl"
OUT = os.path.join(BASELINES, "results", "e2e_llm_select_Bank_qwen3_8b.jsonl")
AUDIT = os.path.join(BASELINES, "results", "rev1_audit")
CACHE = os.path.join(AUDIT, "x9_llm_cache_Bank.jsonl")


def select_and_type(client, model, candidates, reasons, ws, we, per_ent_attrs):
    start_str = od.datetime.fromtimestamp(ws, od.TZ8).strftime("%Y-%m-%d %H:%M:%S")
    end_str = od.datetime.fromtimestamp(we, od.TZ8).strftime("%Y-%m-%d %H:%M:%S")
    cand_lines = "\n".join(f"{i+1}. {e} (scorer fused score {s:.3f})"
                           for i, (e, s) in enumerate(candidates))
    ev_lines = "\n".join(f"- {e}: anomalous attributes " +
                         ", ".join(f"{a}(x{c})" for a, c in
                                   sorted(per_ent_attrs.get(e, {}).items(), key=lambda kv: -kv[1])[:4])
                         for e, _ in candidates)
    vocab = ", ".join(reasons)
    cand_names = ", ".join(e for e, _ in candidates)
    prompt = f"""Dataset fault window: {start_str} to {end_str} (UTC+8).
Candidate root-cause components proposed by the anomaly scorer (ranked):
{cand_lines}
Evidence from the topological stage (anomalous attributes xN per candidate):
{ev_lines}

Tasks:
1. Pick the single most likely root-cause component. It MUST be exactly one of: {cand_names}.
2. State the fault reason, which MUST be exactly one of: {vocab}.
3. Describe the likely propagation path in one sentence.
4. Rate your confidence (high / medium / low).
Respond with a JSON object only: {{"component": "...", "reason": "...", "propagation": "...", "confidence": "..."}}"""
    kwargs = {"model": model,
              "messages": [{"role": "system", "content": "You are a precise SRE describing a confirmed root cause."},
                           {"role": "user", "content": prompt}],
              "temperature": 0.0,
              "extra_body": {"think": False}}
    try:
        r = client.chat.completions.create(**kwargs)
    except Exception:
        kwargs.pop("extra_body", None)
        r = client.chat.completions.create(**kwargs)
    text = r.choices[0].message.content
    m = re.search(r"\{.*\}", text or "", re.DOTALL)
    if not m:
        return None, text, prompt
    try:
        return json.loads(m.group(0)), text, prompt
    except Exception:
        return None, text, prompt


def main():
    os.makedirs(AUDIT, exist_ok=True)
    client = OpenAI(api_key=API_KEY, base_url=API_BASE, timeout=180, max_retries=3)
    full = {json.loads(l)["idx"]: json.loads(l)
            for l in open(os.path.join(BASELINES, "results", FULL_FILE))}
    cache = {}
    if os.path.exists(CACHE):
        cache = {json.loads(l)["idx"]: json.loads(l) for l in open(CACHE)}
    queries, records = od.load_queries(DATASET), od.load_records(DATASET)
    inventory = od.candidate_inventory(DATASET)
    reasons = sorted(records["reason"].unique().tolist())
    rows = {}
    for idx in sorted(full):
        fr = full[idx]
        if idx in cache:
            rows[idx] = cache[idx]
            continue
        ws, we = od.parse_window(queries.iloc[idx]["instruction"])
        anomalies = rab.load_relaxed(DATASET, ws, we)
        fused = rab.fused_rank(DATASET, idx, ws, we, inventory, anomalies)
        candidates = fused[:TOPK]
        per_ent_attrs = {}
        for e, _ in candidates:
            attrs = {}
            for a in anomalies:
                if a["entity"] == e or (isinstance(a["entity"], str) and e in a["entity"].split("->")):
                    attrs[a["attribute"]] = attrs.get(a["attribute"], 0) + 1
            per_ent_attrs[e] = attrs
        t0 = time.time()
        try:
            ans, raw, prompt = select_and_type(client, MODEL, candidates, reasons,
                                               ws, we, per_ent_attrs)
        except Exception as e:
            ans, raw = None, f"ERR {e}"
        rt = time.time() - t0
        # component: LLM pick, fall back to scorer top-1 if unparseable / not in candidates
        pick = (ans or {}).get("component", "")
        names = [e for e, _ in candidates]
        if pick not in names:
            pick = names[0] if names else None
        ts = [a["ts"] for a in anomalies if pick and (a["entity"] == pick or
             (isinstance(a["entity"], str) and pick in a["entity"].split("->")))]
        earliest = min(ts) if ts else None
        gt = fr["gt"]
        need = NEED[queries.iloc[idx]["task_index"]]
        hits = {"component": int(pick == gt["component"]),
                "reason": int((ans or {}).get("reason") == gt["reason"]),
                "time": int(earliest is not None and abs(earliest - float(gt["timestamp"])) <= 60)}
        s = sum(hits[el] for el in need) / len(need)
        row = {"idx": idx, "task_index": fr["task_index"], "gt": gt,
               "component": pick, "anchored_time": earliest,
               "candidates": names, "llm": ans, "raw_response": (raw or "")[:400],
               "hits": hits, "score": s,
               "dataset": DATASET, "method": "llm_select",
               "full_component": fr["component"], "llm_runtime_s": round(rt, 2)}
        with open(CACHE, "a") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        rows[idx] = row
        print(f"[{idx}] pick={pick} full={fr['component']} s={s:.2f} rt={rt:.1f}s", flush=True)
    n = len(full)
    comp_hit = sum(rows[i]["hits"]["component"] for i in full)
    full_comp = sum(full[i]["hits"]["component"] for i in full)
    c_sel = sum(int(rows[i]["score"] >= 0.999) for i in full)
    c_full = sum(int(full[i]["score"] >= 0.999) for i in full)
    b = sum(1 for i in full if full[i]["score"] >= 0.999 and rows[i]["score"] < 0.999)
    ccol = sum(1 for i in full if full[i]["score"] < 0.999 and rows[i]["score"] >= 0.999)
    out_rows = [rows[i] for i in sorted(full)]
    with open(OUT, "w") as f:
        for r in out_rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(os.path.join(AUDIT, "x9_llm_select_summary.csv"), "w") as f:
        f.write("dataset,n,llm_select_comp_hit,full_comp_hit,llm_select_C,full_C,mcnemar_b,mcnemar_c\n")
        f.write(f"{DATASET},{n},{comp_hit},{full_comp},{c_sel},{c_full},{b},{ccol}\n")
    print(f"=== {DATASET}: n={n} comp {full_comp}->{comp_hit} C {c_full}->{c_sel} "
          f"mcnemar b={b} c={ccol} ===", flush=True)
    print("written:", OUT, flush=True)


if __name__ == "__main__":
    main()
