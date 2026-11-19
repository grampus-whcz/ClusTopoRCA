#!/usr/bin/env python
"""X13 (rev1, M9) step 2: same-condition time-anchor comparison (Bank).

Fixed component (Full fused top-1) and fixed anomaly evidence; compare four
onset estimators on the queries whose task requires the time element:
  A first   : deterministic first-anomaly anchor of the component (e2e)
  B sli     : first SLI alert minute (robust-z >= 3 on selected SLI)
  C cp      : simple changepoint = argmax robust-z over the component's KPIs
  D llm_sel : constrained LLM choice from candidate timestamps (Qwen3-8B-8K,
              temperature 0, think false) — one call per query, resumable

Candidates for D: the component's anomalous timestamps (evenly subsampled to
<=8) + SLI time + first-anomaly anchor, formatted UTC+8.

Output: results/rev1_audit/x13_anchor_compare.csv (per query),
        results/rev1_audit/x13_anchor_summary.csv (per estimator)
"""
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
BASELINES = os.path.abspath(os.path.join(HERE, os.pardir, os.pardir))
sys.path.insert(0, BASELINES)

import numpy as np                                    # noqa: E402
import openrca_data as od                             # noqa: E402
import run_route_ab as rab                            # noqa: E402
import verify_smoke as vs                             # noqa: E402
from openai import OpenAI                             # noqa: E402
from datetime import datetime                         # noqa: E402

NEED = vs.NEED
MODEL = "qwen3-8b-8k"
API_BASE = "http://127.0.0.1:11434/v1"
API_KEY = "ollama"
DATASET = "Bank"
FMT = "%Y-%m-%d %H:%M:%S"
AUDIT = os.path.join(BASELINES, "results", "rev1_audit")
CACHE = os.path.join(AUDIT, "x13_llm_cache_Bank.jsonl")
OUT_CSV = os.path.join(AUDIT, "x13_anchor_compare.csv")
SUM_CSV = os.path.join(AUDIT, "x13_anchor_summary.csv")


def fmt(ts):
    return datetime.fromtimestamp(int(ts), tz=od.TZ8).strftime(FMT)


def parse_tz(s):
    try:
        return int(datetime.strptime(s.strip(), FMT).replace(tzinfo=od.TZ8).timestamp())
    except Exception:
        return None


def comp_columns(df, col2entity, comp):
    cols = []
    san = od.sanitize_entity(comp)
    for c in df.columns:
        if c == "time":
            continue
        e = col2entity.get(c, "")
        if e == comp or c.startswith(san + "_") or san in c or comp in c:
            cols.append(c)
    return cols


def changepoint(df, cols, ws, we):
    if not cols:
        return None
    baseline = df[df["time"] < ws]
    if len(baseline) < 5:
        baseline = df
    window = df[(df["time"] >= ws) & (df["time"] <= we)]
    if len(window) == 0:
        return None
    med = baseline[cols].median()
    mad = (baseline[cols] - med).abs().median() * 1.4826
    scale = mad.replace(0, np.nan).fillna(baseline[cols].std()).fillna(1.0) + 1e-9
    z = (window[cols] - med).abs() / scale
    zmax = z.max(axis=1)
    return int(window["time"].iloc[int(zmax.values.argmax())])


def llm_select(client, comp, candidates, ws, we):
    cand_lines = "\n".join(f"{i+1}. {fmt(t)}" for i, t in enumerate(candidates))
    prompt = f"""Dataset fault window: {fmt(ws)} to {fmt(we)} (UTC+8).
Root-cause component (fixed by the scorer): {comp}.
Candidate fault-occurrence timestamps (from anomaly detection on {comp} and the SLI alert):
{cand_lines}

Tasks:
1. Choose the single most likely fault occurrence timestamp. It MUST be exactly one of the timestamps listed above.
2. Rate your confidence (high / medium / low).
Respond with a JSON object only: {{"occurrence_time": "YYYY-MM-DD HH:MM:SS", "confidence": "..."}}"""
    kwargs = {"model": MODEL,
              "messages": [{"role": "system", "content": "You are a precise SRE estimating a fault onset time."},
                           {"role": "user", "content": prompt}],
              "temperature": 0.0, "extra_body": {"think": False}}
    try:
        r = client.chat.completions.create(**kwargs)
    except Exception:
        kwargs.pop("extra_body", None)
        r = client.chat.completions.create(**kwargs)
    text = r.choices[0].message.content
    m = re.search(r"\{.*\}", text or "", re.DOTALL)
    ans = None
    if m:
        try:
            ans = json.loads(m.group(0))
        except Exception:
            ans = None
    raw_pick = (ans or {}).get("occurrence_time", "")
    pick = parse_tz(str(raw_pick))
    in_cands = pick in set(candidates) if pick is not None else False
    return pick, in_cands, (ans or {}).get("confidence"), (text or "")[:200]


def main():
    os.makedirs(AUDIT, exist_ok=True)
    e2e = {json.loads(l)["idx"]: json.loads(l)
           for l in open(os.path.join(BASELINES, "results", f"e2e_{DATASET}_pcsd_qwen3_8b.jsonl"))}
    queries = od.load_queries(DATASET)
    cache = {}
    if os.path.exists(CACHE):
        cache = {json.loads(l)["idx"]: json.loads(l) for l in open(CACHE)}
    client = OpenAI(api_key=API_KEY, base_url=API_BASE, timeout=180, max_retries=3)
    frame_cache = {}
    rows = []
    for idx in sorted(e2e):
        r = e2e[idx]
        if "time" not in NEED[r["task_index"]]:
            continue
        ws, we = od.parse_window(queries.iloc[idx]["instruction"])
        gt = int(r["gt"]["timestamp"])
        comp = r["component"]
        anchor_first = r["anchored_time"]
        df, col2entity = od.build_frame(DATASET, ws, we, cache=frame_cache)
        sli = od.select_sli(df, DATASET, ws, we)
        sli_t = od.detect_inject_time(df, sli, ws, we)
        cp = changepoint(df, comp_columns(df, col2entity, comp), ws, we)
        # candidates: component anomaly timestamps + sli + anchor
        anoms = rab.load_relaxed(DATASET, ws, we)
        ts = sorted({a["ts"] for a in anoms
                     if a["entity"] == comp or (isinstance(a["entity"], str) and comp in a["entity"].split("->"))})
        cands = sorted(set(ts + [sli_t] + ([anchor_first] if anchor_first else [])))
        if len(cands) > 8:
            step = (len(cands) - 1) / 7.0
            cands = [cands[int(round(i * step))] for i in range(8)]
        if idx in cache:
            pick, in_cands, conf, raw = cache[idx]["llm_pick"], cache[idx]["llm_in_candidates"], \
                cache[idx].get("llm_confidence"), cache[idx].get("llm_raw", "")
            rt = cache[idx].get("llm_runtime_s")
        else:
            t0 = time.time()
            try:
                pick, in_cands, conf, raw = llm_select(client, comp, cands, ws, we)
            except Exception as e:
                pick, in_cands, conf, raw = None, False, None, f"ERR {e}"
            rt = round(time.time() - t0, 2)
            with open(CACHE, "a") as f:
                f.write(json.dumps({"idx": idx, "llm_pick": pick, "llm_in_candidates": in_cands,
                                    "llm_confidence": conf, "llm_raw": raw, "llm_runtime_s": rt},
                                   ensure_ascii=False) + "\n")
            print(f"[{idx}] comp={comp} gt={fmt(gt)} pick={fmt(pick) if pick else None} "
                  f"valid={in_cands} rt={rt}s", flush=True)
        ests = {"first": anchor_first, "sli": sli_t, "cp": cp, "llm_sel": pick if in_cands else None}
        row = {"idx": idx, "task_index": r["task_index"], "gt": gt, "component": comp,
               "comp_correct": r["hits"]["component"], "n_candidates": len(cands)}
        for k, v in ests.items():
            if v is None:
                row[f"{k}_err"] = ""
                for tol in (30, 60, 120):
                    row[f"{k}_hit{tol}"] = ""
            else:
                row[f"{k}_err"] = abs(int(v) - gt)
                for tol in (30, 60, 120):
                    row[f"{k}_hit{tol}"] = int(abs(int(v) - gt) <= tol)
        row["llm_valid"] = int(in_cands)
        row["llm_runtime_s"] = rt
        rows.append(row)
    # write per-query csv
    import csv as _csv
    with open(OUT_CSV, "w", newline="") as f:
        w = _csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    # summary
    with open(SUM_CSV, "w", newline="") as f:
        w = _csv.writer(f)
        w.writerow(["estimator", "n", "median_abs_err_s", "hit30", "hit60", "hit120",
                    "n_comp_correct", "median_abs_err_comp_correct", "hit60_comp_correct"])
        for k in ("first", "sli", "cp", "llm_sel"):
            errs = [r[f"{k}_err"] for r in rows if r[f"{k}_err"] != ""]
            sub = [r for r in rows if r["comp_correct"] == 1 and r[f"{k}_err"] != ""]
            ser = [r[f"{k}_err"] for r in sub]
            w.writerow([k, len(errs),
                        int(np.median(errs)) if errs else "",
                        sum(r[f"{k}_hit30"] == 1 for r in rows),
                        sum(r[f"{k}_hit60"] == 1 for r in rows),
                        sum(r[f"{k}_hit120"] == 1 for r in rows),
                        len(ser), int(np.median(ser)) if ser else "",
                        sum(r[f"{k}_hit60"] == 1 for r in sub)])
    print("llm valid rate:", np.mean([r["llm_valid"] for r in rows]).__round__(3), flush=True)
    print("written:", OUT_CSV, SUM_CSV, flush=True)


if __name__ == "__main__":
    main()
