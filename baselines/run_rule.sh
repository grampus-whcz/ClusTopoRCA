#!/bin/bash
cd /root/shared-nvme/work/agent/OpenRCA/baselines || exit 1
PY=/root/shared-nvme/.conda/envs/RCAEval_py3.12/bin/python
export OLLAMA_CONTEXT_LENGTH=8192
run() { tag=$1; ds=$2; shift 2
  if [ -f "results/e2e_${tag}.jsonl" ] && [ "$(wc -l < results/e2e_${tag}.jsonl)" -ge 60 ]; then echo "SKIP $tag"; return; fi
  echo "=== START $tag $(date '+%F %T')"
  $PY e2e_routing.py --dataset $ds --detector rule --cache pcsd --w-causal 1.0 --tag "$tag" "$@" > "logs/e2e_${tag}.log" 2>&1
  echo "=== DONE $tag rc=$? $(date '+%F %T')"
}
for ds in Market-1 Market-2; do
  run "${ds}_rule_8b"   $ds --model qwen3-8b-8k  --api-base http://127.0.0.1:11434/v1 --api-key ollama
  run "${ds}_rule_20b"  $ds --model gpt-oss8k    --api-base http://127.0.0.1:11434/v1 --api-key ollama
  run "${ds}_rule_14b"  $ds --model qwen3-14b-8k --api-base http://127.0.0.1:11434/v1 --api-key ollama
done
run "Market-1_rule_glm" Market-1
run "Market-2_rule_glm" Market-2
echo "RULE_ALL_DONE $(date '+%F %T')"