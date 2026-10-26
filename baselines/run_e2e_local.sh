#!/bin/bash
cd /root/shared-nvme/work/agent/OpenRCA/baselines || exit 1
PY=/root/shared-nvme/.conda/envs/RCAEval_py3.12/bin/python
export OLLAMA_CONTEXT_LENGTH=8192
for m in gpt-oss8k qwen3-14b-8k; do
  short=$(echo "$m" | cut -d- -f1)
  for ds in Bank Telecom Market-1 Market-2; do
    case $ds in
      Bank) n=136;; Telecom) n=51;; Market-1) n=70;; Market-2) n=78;;
    esac
    out="results/e2e_${ds}_pcsd_${short}.jsonl"
    if [ -f "$out" ] && [ "$(wc -l < "$out")" -ge "$n" ]; then
      echo "SKIP $m $ds (done: $(wc -l < "$out")/$n)"; continue
    fi
    echo "=== START $m $ds $(date '+%F %T') ==="
    $PY e2e_pipeline_test.py --dataset "$ds" --cache pcsd --w-causal 1.0 \
      --model "$m" --api-base http://127.0.0.1:11434/v1 --api-key ollama \
      --tag "${ds}_pcsd_${short}" > "logs/e2e_${ds}_pcsd_${short}.log" 2>&1
    rc=$?
    echo "=== DONE $m $ds rc=$rc lines=$(wc -l < "$out" 2>/dev/null || echo 0) $(date '+%F %T') ==="
  done
done
echo "ALL_DONE $(date '+%F %T')"