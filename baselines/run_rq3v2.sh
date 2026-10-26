#!/bin/bash
cd /root/shared-nvme/work/agent/OpenRCA/baselines || exit 1
PY=/root/shared-nvme/.conda/envs/RCAEval_py3.12/bin/python
export OLLAMA_CONTEXT_LENGTH=8192
run() {
  tag=$1; shift
  if [ -f "results/rq3v2_Bank_${tag}.jsonl" ] && [ "$(wc -l < results/rq3v2_Bank_${tag}.jsonl)" -ge 270 ]; then
    echo "SKIP $tag"; return
  fi
  echo "=== START $tag $(date '+%F %T') ==="
  $PY /tmp/rq3v2.py --dataset Bank --variants full,wo_clu --tag "$tag" "$@" > "logs/rq3v2_${tag}.log" 2>&1
  echo "=== DONE $tag rc=$? $(date '+%F %T') ==="
}
run glm53
run oss --model gpt-oss8k --api-base http://127.0.0.1:11434/v1 --api-key ollama
run qwen --model qwen3-14b-8k --api-base http://127.0.0.1:11434/v1 --api-key ollama
echo "RQ3V2_ALL_DONE $(date '+%F %T')"