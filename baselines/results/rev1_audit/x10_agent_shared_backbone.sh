#!/bin/bash
# X10 (rev1, M7): RCA-agent on the SHARED backbone Qwen3-14B (local Ollama),
# Bank full query set 0-136, same single-answer protocol as the paper's
# RCA-agent rows. Chunks of 17 queries; each chunk appends incrementally to
# its own eval CSV, so a crash loses at most one query. Re-running this
# driver skips chunks whose CSV already has the expected row count.
set -u
cd /root/shared-nvme/work/agent/OpenRCA || exit 1
PY=/root/shared-nvme/.conda/envs/faiss-env/bin/python
MODEL=qwen3-14b
TAG=x10q14b
CHUNK=17
mkdir -p logs
for s in $(seq 0 $CHUNK 135); do
  e=$((s + CHUNK))
  csv="test/result/Bank/agent-${TAG}-${MODEL}.csv"
  have=0
  [ -f "$csv" ] && have=$(($(wc -l < "$csv") - 1))
  want=$((e - s))
  if [ "$have" -ge "$want" ]; then
    echo "SKIP chunk $s-$e (have $have)"
    continue
  fi
  echo "=== START chunk $s-$e $(date '+%F %T') (have $have/$want)"
  $PY rca/run_agent_standard.py --dataset Bank --start_idx "$s" --end_idx "$e" \
      --tag "$TAG" --controller_max_step 25 --controller_max_turn 5 --timeout 3600 \
      > "logs/x10_agent_${TAG}_${s}_${e}.log" 2>&1
  echo "=== DONE chunk $s-$e rc=$? $(date '+%F %T')"
done
echo "X10_ALL_DONE $(date '+%F %T')"
