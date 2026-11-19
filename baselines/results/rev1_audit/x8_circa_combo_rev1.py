#!/usr/bin/env python
"""X8 (rev1, M6): CIRCA + same first-anomaly anchor + same LLM typing combo baseline.

Component = CIRCA top-1 (from results/circa_detect_<ds>.jsonl); occurrence
time = deterministic first-anomaly anchor of that component; reason typing =
identical stage-4 LLM prompt as Full (e2e_pipeline_test.semantic_call, model
qwen3-8b-8k, temperature 0).

Rows where CIRCA top-1 == Full component reuse the frozen Full e2e row
(e2e_<ds>_pcsd_qwen3_8b.jsonl) verbatim. Only queries with a different
component trigger a new LLM call (cached incrementally in
results/rev1_audit/x8_llm_cache_<ds>.jsonl for resume).

Output: results/e2e_circa_combo_qwen3_8b.jsonl (all four datasets, with
dataset field), plus x8_circa_combo_summary.csv in results/rev1_audit/.
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))            # rev1_audit/
BASELINES = os.path.abspath(os.path.join(HERE, os.pardir, os.pardir))  # baselines/
sys.path.insert(0, BASELINES)

import openrca_data as od                                   # noqa: E402
import run_route_ab as rab                                  # noqa: E402
import verify_smoke as vs                                   # noqa: E402
from e2e_pipeline_test import semantic_call                 # noqa: E402
from openai import OpenAI                                   # noqa: E402

NEED = vs.NEED
MODEL = "qwen3-8b-8k"
API_BASE = "http://127.0.0.1:11434/v1"
API_KEY = "ollama"
DATASETS = ["Bank", "Telecom", "Market-1", "Market-2"]
FULL = {ds: f"e2e_{ds}_pcsd_qwen3_8b.jsonl" for ds in DATASETS}
OUT = os.path.join(BASELINES, "results", "e2e_circa_combo_qwen3_8b.jsonl")
AUDIT = os.path.join(BASELINES, "results", "rev1_audit")
CACHE = {ds: os.path.join(AUDIT, f"x8_llm_cache_{ds}.jsonl") for ds in DATASETS}


def load_jsonl(path):
    rows = {}
    with open(path) as f:
        for line in f:
            r = json.loads(line)
            rows[r["idx"]] = r
    return rows


def earliest_of(anomalies, top1):
    ts = [a["ts"] for a in anomalies if a["entity"] == top1 or
          (isinstance(a["entity"], str) and top1 in a["entity"].split("->"))]
    return min(ts) if ts else None


def attrs_of(anomalies, top1):
    attrs = {}
    for a in anomalies:
        if a["entity"] == top1 or (isinstance(a["entity"], str) and top1 in a["entity"].split("->")):
            attrs[a["attribute"]] = attrs.get(a["attribute"], 0) + 1
    return attrs


def main():
    os.makedirs(AUDIT, exist_ok=True)
    client = OpenAI(api_key=API_KEY, base_url=API_BASE, timeout=180, max_retries=3)
    all_rows, summary = [], []
    for ds in DATASETS:
        t0 = time.time()
        full = load_jsonl(os.path.join(BASELINES, "results", FULL[ds]))
        circa = {r["idx"]: r for r in
                 (json.loads(l) for l in open(os.path.join(BASELINES, "results", f"circa_detect_{ds}.jsonl")))
                 if r.get("status") == "ok"}
        queries, records = od.load_queries(ds), od.load_records(ds)
        reasons = sorted(records["reason"].unique().tolist())
        cache = {}
        if os.path.exists(CACHE[ds]):
            cache = load_jsonl(CACHE[ds])
        n_reuse = n_call = 0
        ds_rows = {}
        for idx in sorted(full):
            fr = full[idx]
            top1 = circa[idx]["top1"]
            if top1 == fr["component"]:
                row = dict(fr)
                row["dataset"] = ds
                row["method"] = "circa_combo"
                ds_rows[idx] = row
                all_rows.append(row)
                n_reuse += 1
                continue
            if idx in cache:
                row = cache[idx]
            else:
                ws, we = od.parse_window(queries.iloc[idx]["instruction"])
                anomalies = rab.load_relaxed(ds, ws, we)
                earliest = earliest_of(anomalies, top1)
                attrs = attrs_of(anomalies, top1)
                c0 = time.time()
                try:
                    ans, raw, prompt = semantic_call(client, MODEL, ds, top1, reasons,
                                                     ws, we, anomalies, attrs, earliest)
                except Exception as e:
                    ans, raw = None, f"ERR {e}"
                rt = time.time() - c0
                gt = fr["gt"]
                need = NEED[queries.iloc[idx]["task_index"]]
                hits = {"component": int(top1 == gt["component"]),
                        "reason": int((ans or {}).get("reason") == gt["reason"]),
                        "time": int(earliest is not None and abs(earliest - float(gt["timestamp"])) <= 60)}
                s = sum(hits[el] for el in need) / len(need)
                row = {"idx": idx, "task_index": fr["task_index"],
                       "gt": gt, "component": top1, "anchored_time": earliest,
                       "llm": ans, "raw_response": (raw or "")[:400],
                       "hits": hits, "score": s,
                       "dataset": ds, "method": "circa_combo",
                       "full_component": fr["component"], "llm_runtime_s": round(rt, 2)}
                with open(CACHE[ds], "a") as f:
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")
                cache[idx] = row
                print(f"[{ds} {idx}] circa={top1} full={fr['component']} "
                      f"s={s:.2f} rt={rt:.1f}s", flush=True)
            row["dataset"] = ds
            row["method"] = "circa_combo"
            ds_rows[idx] = row
            all_rows.append(row)
            n_call += 1
        # per-dataset metrics vs Full (paired by idx)
        n = len(full)
        comp_hit = sum(ds_rows[i]["hits"]["component"] for i in full)
        full_comp = sum(full[i]["hits"]["component"] for i in full)
        c_full = sum(int(full[i]["score"] >= 0.999) for i in full)
        c_combo = sum(int(ds_rows[i]["score"] >= 0.999) for i in full)
        b = sum(1 for i in full if full[i]["score"] >= 0.999 and ds_rows[i]["score"] < 0.999)
        ccol = sum(1 for i in full if full[i]["score"] < 0.999 and ds_rows[i]["score"] >= 0.999)
        summary.append({"dataset": ds, "n": n, "reuse": n_reuse, "llm_calls": n_call,
                        "circa_comp_hit": comp_hit, "full_comp_hit": full_comp,
                        "circa_C": c_combo, "full_C": c_full,
                        "mcnemar_b": b, "mcnemar_c": ccol,
                        "elapsed_s": round(time.time() - t0, 1)})
        print(f"=== {ds}: n={n} reuse={n_reuse} calls={n_call} "
              f"comp {full_comp}->{comp_hit} C {c_full}->{c_combo} ===", flush=True)
    all_rows.sort(key=lambda r: (DATASETS.index(r["dataset"]), r["idx"]))
    with open(OUT, "w") as f:
        for r in all_rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(os.path.join(AUDIT, "x8_circa_combo_summary.csv"), "w") as f:
        f.write(",".join(summary[0].keys()) + "\n")
        for s in summary:
            f.write(",".join(str(v) for v in s.values()) + "\n")
    print("written:", OUT, flush=True)
    for s in summary:
        print(s, flush=True)


if __name__ == "__main__":
    main()
