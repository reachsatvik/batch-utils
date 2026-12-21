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
  [ $rem -lt 25 ] && break
  case $((i % 6)) in
    0)
      timeout 240 python3 src/tri_driver.py --mode lineage --secs 35 --jobs $JOBS --budget 80 --max-excess 5 --tag lin >> "$OUT/log.txt" 2>&1 ;;
    1)
      shuf -n 8 work/targets.txt > work/sub.txt
      timeout 280 python3 src/wj_driver.py --strategy anneal_seeded --rounds 1200 --only work/sub.txt --jobs $JOBS --batch 2 --seeds-glob "work/archive_seeds/*.csv" --archive work/archive.jsonl --max-seeds 8 --slack 8 --tag lin >> "$OUT/log.txt" 2>&1 ;;
    2)
      shuf -n 12 work/targets.txt > work/sub.txt
      timeout 220 python3 src/rw_driver.py --only work/sub.txt --secs 40 --jobs $JOBS --slack 2 --kick 6 --vslack 6 --max-var 32 --tag lin --banks "work/banks/*.csv" >> "$OUT/log.txt" 2>&1 ;;
    3)
      shuf -n 8 work/targets.txt > work/sub.txt
      timeout 220 python3 src/tri_driver.py --mode best --only work/sub.txt --secs 40 --jobs $JOBS --repeat 1 --variant-prob 0.7 --tag gap >> "$OUT/log.txt" 2>&1 ;;
    4)
      shuf -n 8 work/targets.txt > work/sub.txt
      timeout 280 python3 src/wj_driver.py --strategy incremental_seeded --rounds 1200 --only work/sub.txt --jobs $JOBS --batch 2 --seeds-glob "work/archive_seeds/*.csv" --archive work/archive.jsonl --max-seeds 8 --slack 8 --tag lin >> "$OUT/log.txt" 2>&1 ;;
    5)
      shuf -n 8 work/targets.txt > work/sub.txt
      timeout 220 python3 src/driver.py --rounds 1 --time 35 --jobs $JOBS --bin bin/opt3 --only work/sub.txt --extra "--helpers 1" --tag gap >> "$OUT/log.txt" 2>&1 ;;
  esac
done
echo "shift done loops=$i elapsed=$(( $(date +%s) - START ))s worker=$WORKER" >> "$OUT/log.txt"
