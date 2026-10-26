#!/bin/bash
cd /root/shared-nvme/work/agent/OpenRCA/baselines || exit 1
rm -f results/e2e_Bank_pcsd_qwen3_8b.jsonl results/e2e_probe_nothink.jsonl
PY=/root/shared-nvme/.conda/envs/RCAEval_py3.12/bin/python
export OLLAMA_CONTEXT_LENGTH=8192
M=qwen3-8b-8k
for ds in Bank Telecom Market-1 Market-2; do
  tag="${ds}_pcsd_qwen3_8b"
  if [ -f "results/e2e_${tag}.jsonl" ] && [ "$(wc -l < results/e2e_${tag}.jsonl)" -ge 1 ]; then echo "SKIP $tag"; continue; fi
  echo "=== START $tag $(date '+%F %T')"
  $PY e2e_pipeline_test.py --dataset $ds --cache pcsd --w-causal 1.0 \
      --model $M --api-base http://127.0.0.1:11434/v1 --api-key ollama \
      --tag "$tag" > "logs/e2e_${tag}.log" 2>&1
  echo "=== DONE $tag rc=$? $(date '+%F %T')"
done
echo "=== START rq3v2 qwen3-8b full/wo_clu $(date '+%F %T')"
$PY /tmp/rq3v2.py --dataset Bank --variants full,wo_clu --tag qwen8b \
    --model $M --api-base http://127.0.0.1:11434/v1 --api-key ollama > logs/rq3v2_qwen8b.log 2>&1
echo "=== DONE rq3v2 full/wo_clu rc=$? $(date '+%F %T')"
$PY /tmp/rq3v2.py --dataset Bank --variants wo_topo --tag topo_qwen8b \
    --model $M --api-base http://127.0.0.1:11434/v1 --api-key ollama > logs/rq3v2topo_qwen8b.log 2>&1
echo "=== DONE rq3v2 wo_topo rc=$? $(date '+%F %T')"
echo "QWEN8B_ALL_DONE $(date '+%F %T')"