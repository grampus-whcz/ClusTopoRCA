#!/bin/bash
cd /root/shared-nvme/work/agent/OpenRCA/baselines || exit 1
PY=/root/shared-nvme/.conda/envs/RCAEval_py3.12/bin/python
export OLLAMA_CONTEXT_LENGTH=8192
for m in gpt-oss8k qwen3-14b-8k; do
  case $m in
    gpt-oss8k) t=oss;; *) t=qwen;;
  esac
  out="results/rq3_Bank_${t}.jsonl"
  if [ -f "$out" ] && [ "$(wc -l < "$out")" -ge 405 ]; then echo "SKIP $m"; continue; fi
  echo "=== START $m $(date '+%F %T') ==="
  $PY /tmp/rq3_ablation.py --dataset Bank --tag "$t" --model "$m" \
      --api-base http://127.0.0.1:11434/v1 --api-key ollama > "logs/rq3_${t}.log" 2>&1
  echo "=== DONE $m rc=$? lines=$(wc -l < "$out" 2>/dev/null || echo 0) $(date '+%F %T') ==="
done
echo "RQ3_ALL_DONE $(date '+%F %T')"