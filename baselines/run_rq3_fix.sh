#!/bin/bash
cd /root/shared-nvme/work/agent/OpenRCA/baselines || exit 1
PY=/root/shared-nvme/.conda/envs/RCAEval_py3.12/bin/python
export OLLAMA_CONTEXT_LENGTH=8192
# wait for the in-flight qwen3-14b full/wo_clu run to finish
while pgrep -f "rq3v2.py --dataset Bank --variants full,wo_clu --tag qwen " >/dev/null; do sleep 60; done
echo "=== 14b full/wo_clu finished: $(wc -l < results/rq3v2_Bank_qwen.jsonl) lines $(date '+%F %T')"
echo "=== START 8b full,wo_clu $(date '+%F %T')"
$PY /tmp/rq3v2.py --dataset Bank --variants full,wo_clu --tag qwen8b \
    --model qwen3-8b-8k --api-base http://127.0.0.1:11434/v1 --api-key ollama > logs/rq3_qwen8b_v2.log 2>&1
echo "=== DONE 8b full,wo_clu rc=$? $(date '+%F %T')"
echo "=== START 14b wo_topo $(date '+%F %T')"
$PY /tmp/rq3v2.py --dataset Bank --variants wo_topo --tag topo_qwen \
    --model qwen3-14b-8k --api-base http://127.0.0.1:11434/v1 --api-key ollama > logs/rq3_qwen_wo_topo_v2.log 2>&1
echo "=== DONE 14b wo_topo rc=$? $(date '+%F %T')"
echo "RQ3_FIX_ALL_DONE $(date '+%F %T')"