#!/usr/bin/env python
"""End-to-end test of the revised ClusTopoRCA pipeline (paper §3), one LLM
call per query:

  stage 1-3 (offline, OmniTransfer_new1): anomaly loading -> temporal
      clustering -> four-dimension scoring (causal dimension from a
      selectable score cache) -> component = fused top-1, occurrence time =
      deterministic first-anomaly anchor;
  stage 4 (LLM, rca/api_config.yaml): synthesis prompt of Fig. 4 ->
      reason (vocabulary-constrained) + propagation + confidence.

Scoring: the hybrid protocol of the paper (component exact, time within
60 s, reason exact; score = hits / |needed elements|).

Usage:
  python e2e_pipeline_test.py --dataset Bank --start 0 --end 3 \
      --cache ws|gt [--config rca/api_config.yaml]
"""
import argparse
import json
import os
import re
import sys
import time

import pandas as pd
import yaml
from openai import OpenAI

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import offline_scorer as osf  # noqa: E402
import openrca_data as od  # noqa: E402
import verify_smoke as vs  # noqa: E402
import verify_smoke_plus as vsp  # noqa: E402
import run_route_ab as rab  # noqa: E402

NEED = vs.NEED


def preload_rht_cache(dataset, which):
    """Preload verify_smoke._SCORE_CACHE[dataset] from the chosen cache file:
    'gt' -> results/score_cache/{dataset}.jsonl (old, GT-anchored);
    'ws' -> results/score_cache/{dataset}_ws.jsonl (ws-anchored)."""
    suffix = "" if which == "gt" else f"_{which}"
    path = os.path.join(HERE, "results", "score_cache", f"{dataset}{suffix}.jsonl")
    table = {}
    with open(path) as f:
        for line in f:
            r = json.loads(line)
            if r.get("status") == "ok":
                table[r["idx"]] = r.get("rht_scores") or {}
    vs._SCORE_CACHE[dataset] = table
    return path


def semantic_call(client, model, dataset, entity, reasons, ws, we,
                  anomalies, attrs, earliest_ts):
    start_str = od.datetime.fromtimestamp(ws, od.TZ8).strftime("%Y-%m-%d %H:%M:%S")
    end_str = od.datetime.fromtimestamp(we, od.TZ8).strftime("%Y-%m-%d %H:%M:%S")
    prof = vsp.data_profile(dataset, ws, we, entity) or "    (no KPI series available)"
    ups = vsp.upstream_timing(dataset, ws, we, entity, anomalies)
    top_attrs = sorted(attrs.items(), key=lambda kv: -kv[1])[:4]
    attr_s = ", ".join(f"{a}(x{c})" for a, c in top_attrs) or "none"
    first_str = pd.to_datetime(int(earliest_ts), unit="s", utc=True) \
        .tz_convert("Asia/Shanghai").strftime("%Y-%m-%d %H:%M:%S") if earliest_ts else "unknown"
    vocab = ", ".join(reasons)
    prompt = f"""Dataset fault window: {start_str} to {end_str} (UTC+8).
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
Respond with a JSON object only: {{"reason": "...", "propagation": "...", "confidence": "..."}}"""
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
        # some endpoints reject the thinking switch; retry without it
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
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="Bank")
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--end", type=int, default=None)
    ap.add_argument("--cache", default="pcsd", choices=["gt", "ws", "pcsd"])
    ap.add_argument("--w-causal", type=float, default=None,
                    help="override verify_smoke.W_CAUSAL for the fusion")
    ap.add_argument("--config", default="/root/shared-nvme/work/agent/OpenRCA/rca/api_config.yaml")
    ap.add_argument("--model", default=None, help="override cfg MODEL (e.g. gpt-oss8k)")
    ap.add_argument("--api-base", default=None, help="override cfg API_BASE")
    ap.add_argument("--api-key", default=None, help="override cfg API_KEY")
    ap.add_argument("--tag", default=None)
    ap.add_argument("--detector", default="learned", choices=["learned","rule"])
    args = ap.parse_args()

    with open(args.config) as f:
        cfg = yaml.safe_load(f)
    model = args.model or cfg["MODEL"]
    api_base = args.api_base or cfg["API_BASE"]
    api_key = args.api_key or cfg["API_KEY"]
    if args.w_causal is not None:
        vs.W_CAUSAL = args.w_causal
    print(f"model={model} base={api_base} cache={args.cache} W_causal={vs.W_CAUSAL}", flush=True)

    cache_path = preload_rht_cache(args.dataset, args.cache)
    print("rht cache:", cache_path, flush=True)

    dataset = args.dataset
    queries, records = od.load_queries(dataset), od.load_records(dataset)
    inventory = od.candidate_inventory(dataset)
    reasons = sorted(records["reason"].unique().tolist())
    client = OpenAI(api_key=api_key, base_url=api_base, timeout=180, max_retries=3)

    end = len(records) if args.end is None else min(args.end, len(records))
    c = p = cov = comp_hit = time_hit_n = time_req = reason_hit_n = reason_req = 0
    details = []
    for idx in range(args.start, end):
        ws, we = od.parse_window(queries.iloc[idx]["instruction"])
        if args.detector == "rule":
            import run_detector_swap as rds
            anomalies = rds.simple_detector_records(dataset, ws, we) + rds.cached_trace_log_records(dataset, ws, we)
        else:
            anomalies = rab.load_relaxed(dataset, ws, we)
        fused = rab.fused_rank(dataset, idx, ws, we, inventory, anomalies)
        if not fused:
            continue
        top1 = fused[0][0]
        ent_ts = [a["ts"] for a in anomalies if a["entity"] == top1 or
                  (isinstance(a["entity"], str) and top1 in a["entity"].split("->"))]
        earliest = min(ent_ts) if ent_ts else None
        attrs = {}
        for a in anomalies:
            if a["entity"] == top1 or (isinstance(a["entity"], str) and top1 in a["entity"].split("->")):
                attrs[a["attribute"]] = attrs.get(a["attribute"], 0) + 1
        try:
            ans, raw, prompt = semantic_call(client, model, dataset, top1, reasons,
                                             ws, we, anomalies, attrs, earliest)
        except Exception as e:
            ans, raw, prompt = None, f"ERR {e}", None
        cov += 1
        gt = records.iloc[idx]
        need = NEED[queries.iloc[idx]["task_index"]]
        hits = {"component": int(top1 == gt["component"]),
                "reason": int((ans or {}).get("reason") == gt["reason"]),
                "time": int(earliest is not None and abs(earliest - float(gt["timestamp"])) <= 60)}
        s = sum(hits[el] for el in need) / len(need)
        c += int(s >= 0.999)
        p += int(0 < s < 0.999)
        comp_hit += hits["component"]
        if "time" in need:
            time_req += 1
            time_hit_n += hits["time"]
        if "reason" in need:
            reason_req += 1
            reason_hit_n += hits["reason"]
        details.append({"idx": idx, "task_index": queries.iloc[idx]["task_index"],
                        "gt": {"component": gt["component"], "reason": gt["reason"],
                               "timestamp": int(gt["timestamp"])},
                        "component": top1, "anchored_time": earliest,
                        "llm": ans, "raw_response": (raw or "")[:400],
                        "hits": hits, "score": s})
        print(f"[{idx}] gt={gt['component']:12s} top1={top1:12s} "
              f"reason={str((ans or {}).get('reason'))[:28]:28s} s={s:.2f}", flush=True)

    n = max(end - args.start, 1)
    tag = args.tag or f"{dataset}_{args.cache}_{args.start}_{end}"
    print(f"\n=== e2e {tag} (model={model}, cache={args.cache}) ===")
    print(f"component hit@1 = {comp_hit / n * 100:.2f}")
    print(f"time acc (requiring) = {time_hit_n}/{time_req} = "
          f"{time_hit_n / max(time_req, 1):.3f}")
    print(f"reason acc (requiring) = {reason_hit_n}/{reason_req} = "
          f"{reason_hit_n / max(reason_req, 1):.3f}")
    print(f"top1 C/P/T = {c / n * 100:.2f}/{p / n * 100:.2f}/{(c + p) / n * 100:.2f}")
    out = os.path.join(HERE, "results", f"e2e_{tag}.jsonl")
    with open(out, "w") as f:
        for d in details:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
    print("written:", out)


if __name__ == "__main__":
    main()
