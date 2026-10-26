#!/bin/bash
cd /root/shared-nvme/work/agent/OpenRCA/baselines || exit 1
PY=/root/shared-nvme/.conda/envs/RCAEval_py3.12/bin/python
export OLLAMA_CONTEXT_LENGTH=8192
runone() { tag=$1; var=$2; model=$3; out=$4
  if [ -f "results/$out" ] && [ "$(wc -l < results/$out)" -ge 130 ]; then echo "SKIP $out"; return; fi
  echo "=== START $tag $var $(date '+%F %T')"
  $PY /tmp/rq3v2.py --dataset Bank --variants $var --tag $tag --model $model \
      --api-base http://127.0.0.1:11434/v1 --api-key ollama > "logs/rq3_${tag}_${var//,/}.log" 2>&1
  echo "=== DONE $tag $var rc=$? $(date '+%F %T')"
}
runone qwen8b      full,wo_clu qwen3-8b-8k  rq3v2_Bank_qwen8b.jsonl
runone qwen8b      wo_topo     qwen3-8b-8k  rq3v2_Bank_topo_qwen8b.jsonl
runone qwen       full,wo_clu qwen3-14b-8k rq3v2_Bank_qwen.jsonl
runone qwen       wo_topo     qwen3-14b-8k rq3v2_Bank_topo_qwen.jsonl
echo "RQ3_QWEN_ALL_DONE $(date '+%F %T')"