#!/bin/bash
# wait for the GLM quota reset (2026-10-22 20:36:47) then rerun the RQ3 v2 cells
target=$(date -d "2026-10-22 20:37:00" +%s); now=$(date +%s)
while [ $now -lt $target ]; do sleep 60; now=$(date +%s); done
cd /root/shared-nvme/work/agent/OpenRCA/baselines
PY=/root/shared-nvme/.conda/envs/RCAEval_py3.12/bin/python
echo "=== START glm53 (delayed) $(date '+%F %T') ==="
$PY /tmp/rq3v2.py --dataset Bank --variants full,wo_clu --tag glm53 > logs/rq3v2_glm53.log 2>&1
echo "=== DONE glm53 rc=$? $(date '+%F %T') ==="