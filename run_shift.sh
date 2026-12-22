#!/usr/bin/env bash
cd "$(dirname "$0")"
BUDGET=${1:-720}
WORKER=${2:-0}
OUT=${3:-out}
JOBS=${JOBS:-4}
mkdir -p "$OUT" work/archive_seeds
START=$(date +%s)
i=0
while [ $(( $(date +%s) - START )) -lt $BUDGET ]; do
  i=$((i+1))
  rem=$(( BUDGET - ($(date +%s) - START) ))
  [ $rem -lt 1700 ] && break
  shuf -n 4 work/targets.txt > work/sub.txt
  timeout 1650 python3 src/wj_driver.py --strategy anneal_seeded --rounds 20000 --seed $RANDOM --only work/sub.txt --jobs $JOBS --batch 1 --archive work/archive.jsonl --max-seeds 8 --slack 8 --tag hunt >> "$OUT/log.txt" 2>&1
done
echo "shift done loops=$i elapsed=$(( $(date +%s) - START ))s worker=$WORKER" >> "$OUT/log.txt"
