#!/bin/bash
cd /root/shared-nvme/work/agent/OpenRCA/baselines || exit 1
PY=/root/shared-nvme/.conda/envs/RCAEval_py3.12/bin/python
export OLLAMA_CONTEXT_LENGTH=8192
# wait until the qwen3-8b block finishes
while pgrep -f run_qwen8b.sh >/dev/null; do sleep 60; done
echo "=== qwen3-8b block finished, starting qwen3-14b (thinking off) $(date '+%F %T')"
mkdir -p results/thinkon_backup
for f in results/e2e_*_pcsd_qwen3.jsonl results/rq3v2_Bank_qwen.jsonl results/rq3v2_Bank_topo_qwen.jsonl; do
  [ -f "$f" ] && mv "$f" "results/thinkon_backup/$(basename $f)" && echo "backed up $(basename $f)"
done
M=qwen3-14b-8k
for ds in Bank Telecom Market-1 Market-2; do
  tag="${ds}_pcsd_qwen3"
  echo "=== START $tag $(date '+%F %T')"
  $PY e2e_pipeline_test.py --dataset $ds --cache pcsd --w-causal 1.0 \
      --model $M --api-base http://127.0.0.1:11434/v1 --api-key ollama \
      --tag "$tag" > "logs/e2e_${tag}.log" 2>&1
  echo "=== DONE $tag rc=$? $(date '+%F %T')"
done
echo "=== START rq3v2 qwen3-14b full/wo_clu $(date '+%F %T')"
$PY /tmp/rq3v2.py --dataset Bank --variants full,wo_clu --tag qwen \
    --model $M --api-base http://127.0.0.1:11434/v1 --api-key ollama > logs/rq3v2_qwen_nothink.log 2>&1
echo "=== DONE rq3v2 full/wo_clu rc=$? $(date '+%F %T')"
$PY /tmp/rq3v2.py --dataset Bank --variants wo_topo --tag topo_qwen \
    --model $M --api-base http://127.0.0.1:11434/v1 --api-key ollama > logs/rq3v2topo_qwen_nothink.log 2>&1
echo "=== DONE rq3v2 wo_topo rc=$? $(date '+%F %T')"
echo "QWEN14B_ALL_DONE $(date '+%F %T')"