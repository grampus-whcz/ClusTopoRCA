"""X22: per-query token accounting for fig:token_volume_stats.

The prompt is model-independent (same evidence, same template), so it is built
once per query with a stub client that captures the messages without any API
call; output tokens are counted from the stored raw_response of each run.

Output: results/token_stats.csv (per config) and results/token_stats_per_query.csv
"""
import os, sys, json, math
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import openrca_data as od          # noqa: E402
import run_route_ab as rab         # noqa: E402
import e2e_pipeline_test as e2e    # noqa: E402
import verify_smoke as vs           # noqa: E402

RUNS = {
    "Bank": ["e2e_Bank_pcsd_qwen3_8b.jsonl", "e2e_Bank_pcsd_qwen3.jsonl",
             "e2e_Bank_pcsd_gpt.jsonl", "e2e_Bank_pcsd_w10.jsonl"],
    "Telecom": ["e2e_Telecom_pcsd_qwen3_8b.jsonl", "e2e_Telecom_pcsd_qwen3.jsonl",
                "e2e_Telecom_pcsd_gpt.jsonl", "e2e_Telecom_pcsd_glm53_w10.jsonl"],
    "Market-1": ["e2e_Market-1_pcsd_qwen3_8b.jsonl", "e2e_Market-1_pcsd_qwen3.jsonl",
                 "e2e_Market-1_pcsd_gpt.jsonl", "e2e_Market-1_pcsd_w10.jsonl"],
    "Market-2": ["e2e_Market-2_pcsd_qwen3_8b.jsonl", "e2e_Market-2_pcsd_qwen3.jsonl",
                 "e2e_Market-2_pcsd_gpt.jsonl", "e2e_Market-2_pcsd_w10.jsonl"],
}
NAMES = ["Qwen3-8B", "Qwen3-14B", "GPT-OSS-20B", "GLM-5.3-Flash"]


class _Msg:
    def __init__(self, content):
        self.content = content


class _Choice:
    def __init__(self, content):
        self.message = _Msg(content)


class _Resp:
    def __init__(self, content):
        self.choices = [_Choice(content)]


class Stub:
    """records the prompt and returns a fixed JSON answer (no network)."""
    def __init__(self):
        self.prompt = None
        self.base_url = "stub"
        self.chat = self
        self.completions = self

    def create(self, **kw):
        self.prompt = kw["messages"][1]["content"]
        return _Resp('{"reason": "x", "propagation": "y", "confidence": "low"}')


def ntokens(text):
    if not text:
        return 0
    try:
        import tiktoken
        return len(tiktoken.get_encoding("cl100k_base").encode(text))
    except Exception:
        return int(round(len(text) / 3.6))


def main():
    per_query, rows = [], []
    vs.W_CAUSAL = 1.0                      # paper configuration
    for ds, files in RUNS.items():
        e2e.preload_rht_cache(ds, "pcsd")  # paper configuration: SLI-anchored cache
        queries, records = od.load_queries(ds), od.load_records(ds)
        inventory = od.candidate_inventory(ds)
        reasons = sorted(records["reason"].unique().tolist())
        prompts = {}
        for idx in range(len(records)):
            ws, we = od.parse_window(queries.iloc[idx]["instruction"])
            anomalies = rab.load_relaxed(ds, ws, we)
            fused = rab.fused_rank(ds, idx, ws, we, inventory, anomalies)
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
            stub = Stub()
            e2e.semantic_call(stub, "stub", ds, top1, reasons, ws, we, anomalies, attrs, earliest)
            prompts[idx] = stub.prompt
        for name, f in zip(NAMES, files):
            recs = [json.loads(l) for l in open(os.path.join(HERE, "results", f))]
            toks_in, toks_out = [], []
            for r in recs:
                p = prompts.get(r["idx"])
                if p is None:
                    continue
                tin = ntokens(p)
                tout = ntokens(r.get("raw_response", ""))
                toks_in.append(tin); toks_out.append(tout)
                per_query.append(dict(dataset=ds, model=name, idx=r["idx"],
                                      prompt_tokens=tin, output_tokens=tout))
            if toks_in:
                tot = [a + b for a, b in zip(toks_in, toks_out)]
                rows.append(dict(method="ClusTopoRCA", dataset=ds, model=name, n=len(toks_in),
                                 median_prompt=int(pd.Series(toks_in).median()),
                                 mean_prompt=round(float(pd.Series(toks_in).mean()), 1),
                                 median_output=int(pd.Series(toks_out).median()),
                                 geomean_total=round(math.exp(sum(math.log(max(x, 1)) for x in tot)/len(tot)), 1),
                                 min_total=min(tot), max_total=max(tot)))
                print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv(os.path.join(HERE, "results", "token_stats.csv"), index=False)
    pd.DataFrame(per_query).to_csv(os.path.join(HERE, "results", "token_stats_per_query.csv"), index=False)
    print("written: results/token_stats.csv, results/token_stats_per_query.csv")


if __name__ == "__main__":
    main()
