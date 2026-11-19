import argparse, json, os, re, sys
import pandas as pd, yaml
from openai import OpenAI

HERE = "/root/shared-nvme/work/agent/OpenRCA/baselines"
sys.path.insert(0, HERE)
import offline_scorer as osf, openrca_data as od, run_route_ab as rab, verify_smoke as vs
import verify_smoke_plus as vsp

BASE_W = {"Bank": (0.3, 0.4, 0.3), "Telecom": (0.025, 0.025, 0.95),
          "Market-1": (0.1, 0.8, 0.1), "Market-2": (0.1, 0.8, 0.1)}
CM = {"Bank": 4, "Telecom": 5, "Market-1": 5, "Market-2": 5}
W = 1.0
DIFF = {"task_1": "easy", "task_2": "easy", "task_3": "easy",
        "task_4": "mid", "task_5": "mid", "task_6": "mid", "task_7": "hard"}


def load_rht(ds, idx):
    p = "%s/results/score_cache/%s_pcsd.jsonl" % (HERE, ds)
    with open(p) as f:
        for line in f:
            r = json.loads(line)
            if r.get("status") == "ok" and r["idx"] == idx:
                return r.get("rht_scores") or {}
    return {}


def fuse_rows(ds, rows, sc, inv):
    ents, seen, raw_for = [], set(), {}
    for raw in rows["entity"].tolist():
        c = osf.map_to_inventory(raw, inv)
        if not c:
            continue
        if c not in raw_for:
            raw_for[c] = raw
        if c in seen:
            continue
        seen.add(c); ents.append(c)
    if not ents:
        return []
    vals = [float(sc.get(e, 0.0)) for e in ents]; vmin, vmax = min(vals), max(vals)
    w = BASE_W[ds]; out = []
    for e in ents:
        row = rows[rows["entity"] == raw_for[e]].iloc[0]
        base = w[0]*row["time_score"] + w[1]*row["topology_score"] + w[2]*row["count_score"]
        norm = ((float(sc.get(e, 0.0)) - vmin) / (vmax - vmin)) if vmax > vmin else 0.0
        out.append((e, (base + W*norm)/(1+W)*row.get("component_weight", 1.0)))
    out.sort(key=lambda x: -x[1])
    return [e for e, _ in out]


def ent_evidence(an, ent):
    ts, attrs = [], {}
    for a in an:
        e = a["entity"]
        if (e == ent) or (isinstance(e, str) and ent in e.split("->")):
            ts.append(a["ts"]); attrs[a["attribute"]] = attrs.get(a["attribute"], 0) + 1
    return (min(ts) if ts else None), attrs


def fmt_ts(t):
    return pd.to_datetime(int(t), unit="s", utc=True).tz_convert("Asia/Shanghai").strftime("%Y-%m-%d %H:%M:%S") if t else "unknown"


def call_llm(client, model, prompt):
    kw = {"model": model,
          "messages": [{"role": "system", "content": "You are a precise SRE describing a confirmed root cause."},
                       {"role": "user", "content": prompt}], "temperature": 0.0}
    if "glm" in str(model).lower():
        kw["extra_body"] = {"thinking": {"type": "disabled"}}
    try:
        r = client.chat.completions.create(**kw)
    except Exception:
        kw.pop("extra_body", None)
        r = client.chat.completions.create(**kw)
    txt = r.choices[0].message.content
    m = re.search(r"\{.*\}", txt or "", re.DOTALL)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except Exception:
        return None


def prompt_fixed(ws, we, ent, reasons, attrs, first, prof, ups):
    a = ", ".join("%s(x%d)" % (k, v) for k, v in sorted(attrs.items(), key=lambda kv: -kv[1])[:4]) or "none"
    return f"""Dataset fault window: {fmt_ts(ws)} to {fmt_ts(we)} (UTC+8).
Root-cause component (fixed by the scorer): {ent}.
Estimated occurrence time (first anomaly of {ent}): {fmt_ts(first)}.
Evidence from the topological stage:
- anomalous attributes (xN): {a}
- KPI profile:
{prof}
- upstream neighbors: {ups}

Tasks:
1. State the fault reason, which MUST be exactly one of: {", ".join(reasons)}.
2. Describe the likely propagation path in one sentence.
3. Rate your confidence (high / medium / low).
Respond with a JSON object only: {{"reason": "...", "propagation": "...", "confidence": "..."}}"""


def prompt_open(ws, we, reasons, cands):
    lines = []
    for i, (e, cnt, first, attrs) in enumerate(cands, 1):
        a = ", ".join("%s(x%d)" % (k, v) for k, v in sorted(attrs.items(), key=lambda kv: -kv[1])[:3]) or "none"
        lines.append(f"{i}. {e} - {cnt} anomalies, first at {fmt_ts(first)}, attributes: {a}")
    return f"""Dataset fault window: {fmt_ts(ws)} to {fmt_ts(we)} (UTC+8).
Candidate root-cause entities observed in the isolated fault event (no ranking is provided):
{chr(10).join(lines)}

Tasks:
1. Choose the single most likely root-cause component from the list above.
2. State the fault reason, which MUST be exactly one of: {", ".join(reasons)}.
3. Describe the likely propagation path in one sentence.
4. Rate your confidence (high / medium / low).
Respond with a JSON object only: {{"component": "...", "reason": "...", "propagation": "...", "confidence": "..."}}"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="Bank")
    ap.add_argument("--config", default="/root/shared-nvme/work/agent/OpenRCA/rca/api_config.yaml")
    ap.add_argument("--model", default=None)
    ap.add_argument("--api-base", default=None)
    ap.add_argument("--api-key", default=None)
    ap.add_argument("--tag", default="rq3v2")
    ap.add_argument("--variants", default="full,wo_clu,wo_topo")
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--end", type=int, default=None)
    args = ap.parse_args()
    want = [v.strip() for v in args.variants.split(",") if v.strip()]

    cfg = yaml.safe_load(open(args.config))
    model = args.model or cfg["MODEL"]
    base = args.api_base or cfg["API_BASE"]
    key = args.api_key or cfg["API_KEY"]

    ds = args.dataset
    q = od.load_queries(ds); rec = od.load_records(ds); inv = od.candidate_inventory(ds)
    reasons = sorted(rec["reason"].unique().tolist()); scorer = osf.get_scorer(ds); cm = CM[ds]
    client = OpenAI(api_key=key, base_url=base, timeout=180, max_retries=3)
    end = len(rec) if args.end is None else min(args.end, len(rec))

    stats = {v: {"c": 0, "p": 0, "n": 0, "by": {}} for v in want}
    out = open("%s/results/rq3v2_%s_%s.jsonl" % (HERE, ds, args.tag), "w")
    for idx in range(args.start, end):
        ws, we = od.parse_window(q.iloc[idx]["instruction"]); gt = rec.iloc[idx]
        need = vs.NEED[q.iloc[idx]["task_index"]]; diff = DIFF.get(q.iloc[idx]["task_index"], "?")
        an = rab.load_relaxed(ds, ws, we); sc = load_rht(ds, idx)
        r_full = osf.score_anomalies(ds, an, conc_minutes=cm)
        rows_full = pd.DataFrame([{"entity": k, **v} for k, v in r_full["entity_rows"].items()]) if r_full["entity_rows"] else pd.DataFrame()
        rk_full = fuse_rows(ds, rows_full, sc, inv) if not rows_full.empty else []
        rows_clu = scorer.score_cluster(an, conc_minutes=cm)
        rk_clu = fuse_rows(ds, rows_clu, sc, inv) if rows_clu is not None and not rows_clu.empty else []
        clusters, _ = osf.dbscan_clusters(an)
        clusters = sorted(clusters, key=len, reverse=True)
        prim = clusters[0] if clusters else an
        agg = {}
        for a in prim:
            e = a["entity"]
            for x in ([e.split("->")[0], e.split("->")[1]] if isinstance(e, str) and "->" in e else [e]):
                d = agg.setdefault(x, {"cnt": 0, "ts": [], "attrs": {}})
                d["cnt"] += 1; d["ts"].append(a["ts"])
                d["attrs"][a["attribute"]] = d["attrs"].get(a["attribute"], 0) + 1
        cands = sorted([(k, v["cnt"], min(v["ts"]), v["attrs"]) for k, v in agg.items()], key=lambda x: -x[1])[:12]

        for variant in want:
            rk = {"full": rk_full, "wo_clu": rk_clu}.get(variant)
            if variant == "wo_topo":
                if not cands: continue
                ans = call_llm(client, model, prompt_open(ws, we, reasons, cands))
                if not ans: continue
                comp = osf.map_to_inventory(str(ans.get("component", "")), inv) or str(ans.get("component", ""))
                first, _ = ent_evidence(an, comp)
                pred = {"component": comp, "reason": ans.get("reason"), "time": first}
            else:
                if not rk: continue
                comp = rk[0]
                first, attrs = ent_evidence(an, comp)
                prof = vsp.data_profile(ds, ws, we, comp) or "    (no KPI series available)"
                ups = vsp.upstream_timing(ds, ws, we, comp, an)
                ans = call_llm(client, model, prompt_fixed(ws, we, comp, reasons, attrs, first, prof, ups))
                if not ans: continue
                pred = {"component": comp, "reason": ans.get("reason"), "time": first}
            hits = {"component": int(pred["component"] == gt["component"]),
                    "reason": int(pred["reason"] == gt["reason"]),
                    "time": int(pred["time"] is not None and abs(pred["time"] - float(gt["timestamp"])) <= 60)}
            s = sum(hits[el] for el in need) / len(need)
            st = stats[variant]; st["n"] += 1
            c_ = 1 if s >= 0.999 else 0
            st["c"] += c_
            if 0 < s < 0.999: st["p"] += 1
            b = st["by"].setdefault(diff, {"c": 0, "p": 0, "n": 0}); b["n"] += 1; b["c"] += c_
            if 0 < s < 0.999: b["p"] += 1
            out.write(json.dumps({"idx": idx, "task": q.iloc[idx]["task_index"], "diff": diff, "variant": variant,
                                  "gt": gt["component"], "pred": pred, "hits": hits, "score": s}, default=str) + "\n")
            out.flush()
        if idx % 10 == 0:
            print("idx", idx, {k: (v["c"], v["p"], v["n"]) for k, v in stats.items()}, flush=True)

    print("\n=== SUMMARY %s (%s) ===" % (ds, model))
    for v, st in stats.items():
        n = max(st["n"], 1)
        print("%-8s C/P/T = %.2f/%.2f/%.2f  (n=%d)" % (v, st["c"]/n*100, st["p"]/n*100, (st["c"]+st["p"])/n*100, st["n"]))
        for d, b in sorted(st["by"].items()):
            m = max(b["n"], 1)
            print("    %-5s C/P = %.2f/%.2f (n=%d)" % (d, b["c"]/m*100, b["p"]/m*100, b["n"]))
    out.close()


main()
