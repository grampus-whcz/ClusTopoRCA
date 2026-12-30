# verify JSON compliance: 16 main configs (1338/1340?) and 8 rule configs (589/592?)
import json, glob, os, sys

R = "/root/shared-nvme/work/agent/OpenRCA/baselines/results"
MAIN = [
    "e2e_Bank_pcsd_qwen3_8b.jsonl", "e2e_Bank_pcsd_qwen3.jsonl", "e2e_Bank_pcsd_gpt.jsonl", "e2e_Bank_pcsd_w10.jsonl",
    "e2e_Telecom_pcsd_qwen3_8b.jsonl", "e2e_Telecom_pcsd_qwen3.jsonl", "e2e_Telecom_pcsd_gpt.jsonl", "e2e_Telecom_pcsd_glm53_w10.jsonl",
    "e2e_Market-1_pcsd_qwen3_8b.jsonl", "e2e_Market-1_pcsd_qwen3.jsonl", "e2e_Market-1_pcsd_gpt.jsonl", "e2e_Market-1_pcsd_w10.jsonl",
    "e2e_Market-2_pcsd_qwen3_8b.jsonl", "e2e_Market-2_pcsd_qwen3.jsonl", "e2e_Market-2_pcsd_gpt.jsonl", "e2e_Market-2_pcsd_w10.jsonl",
]
RULE = [f"e2e_{ds}_rule_{m}.jsonl" for ds in ["Market-1", "Market-2"] for m in ["8b", "14b", "20b", "glm"]]

VOCAB = {
    "Bank": None, "Telecom": None, "Market-1": None, "Market-2": None,
}
sys.path.insert(0, "/root/shared-nvme/work/agent/OpenRCA/baselines")
import openrca_data as od
for ds in VOCAB:
    rec = od.load_records(ds)
    VOCAB[ds] = set(rec["reason"].dropna().unique())

def extract_raw(row):
    for k in ("raw_response", "llm_raw", "response", "raw"):
        if k in row and isinstance(row[k], str) and row[k].strip():
            return row[k]
    return None

def audit(files):
    tot = ok = 0
    in_vocab = 0
    bad = []
    for f in files:
        p = os.path.join(R, f)
        ds = f.split("_")[1]
        if not os.path.exists(p):
            print("MISSING", f); continue
        for line in open(p, encoding="utf-8"):
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            tot += 1
            raw = extract_raw(row)
            good = False
            if raw:
                s = raw.strip()
                if s.startswith("```"):
                    s = s.strip("`")
                    s = s[s.find("\n") + 1:] if "\n" in s else s
                try:
                    obj = json.loads(s)
                    if all(isinstance(obj.get(k), str) and obj.get(k).strip() for k in ("reason", "propagation", "confidence")):
                        good = True
                        if obj["reason"].strip() in VOCAB[ds]:
                            in_vocab += 1
                except Exception:
                    pass
            if good:
                ok += 1
            else:
                bad.append((f, row.get("idx", row.get("query_idx"))))
    return tot, ok, in_vocab, bad

t1 = audit(MAIN)
print("MAIN: total=%d valid=%d (%.2f%%) in_vocab_of_valid=%d" % (t1[0], t1[1], 100.0 * t1[1] / t1[0], t1[2]))
print("MAIN bad:", t1[3])
t2 = audit(RULE)
print("RULE: total=%d valid=%d (%.2f%%) in_vocab_of_valid=%d" % (t2[0], t2[1], 100.0 * t2[1] / t2[0], t2[2]))
print("RULE bad:", t2[3][:10], "..." if len(t2[3]) > 10 else "")
