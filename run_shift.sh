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
  N=$(( JOBS * 2 ))
  shuf -n $N work/targets.txt > work/sub.txt
  rem=$(( BUDGET - ($(date +%s) - START) ))
  [ $rem -lt 20 ] && break
  case $((i % 6)) in
    0)
      timeout $((rem<60?rem+15:95)) python3 src/tri_driver.py --mode best --only work/sub.txt --secs 40 --jobs $JOBS --repeat 1 --variant-prob 0.7 --tag sh >> "$OUT/log.txt" 2>&1 ;;
    1)
      timeout $((rem<80?rem+15:115)) python3 src/wj_driver.py --strategy anneal_seeded --rounds 900 --only work/sub.txt --jobs $JOBS --batch 2 --seeds-glob "work/archive_seeds/*.csv" --archive work/archive.jsonl --max-seeds 8 --tag sh >> "$OUT/log.txt" 2>&1 ;;
    2)
      timeout $((rem<70?rem+15:105)) python3 src/rw_driver.py --only work/sub.txt --secs 40 --jobs $JOBS --slack 2 --kick 6 --tag sh --banks "work/banks/*.csv" >> "$OUT/log.txt" 2>&1 ;;
    3)
      timeout $((rem<60?rem+15:95)) python3 src/tri_driver.py --mode best --only work/sub.txt --secs 40 --jobs $JOBS --repeat 1 --variant-prob 0.8 --tag sh >> "$OUT/log.txt" 2>&1 ;;
    4)
      timeout $((rem<80?rem+15:115)) python3 src/wj_driver.py --strategy anneal --rounds 900 --only work/sub.txt --jobs $JOBS --batch 2 --archive work/archive.jsonl --tag sh >> "$OUT/log.txt" 2>&1 ;;
    5)
      timeout $((rem<60?rem+15:95)) python3 src/driver.py --rounds 1 --time 35 --jobs $JOBS --bin bin/opt3 --only work/sub.txt --extra "--helpers 1" --tag sh >> "$OUT/log.txt" 2>&1 ;;
  esac
  python3 export_wins.py vault "$OUT" "$WORKER" >> "$OUT/export.log" 2>&1 || true
  python3 - "$OUT" "$WORKER" "$i" <<'PY'
import json,sys,time,os
out,worker,loops=sys.argv[1],int(sys.argv[2]),int(sys.argv[3])
best={}
try:
    import csv
    for r in csv.DictReader(open('work/best.csv')):
        best[r['id']]=len(json.loads(r['program']))
    json.dump({'worker':worker,'loops':loops,'total':sum(best.values()),'ts':time.strftime('%Y-%m-%dT%H:%M:%S')},open(os.path.join(out,f'worker_{worker}.json'),'w'))
except Exception: pass
PY
done
echo "shift done loops=$i elapsed=$(( $(date +%s) - START ))s worker=$WORKER" >> "$OUT/log.txt"
python3 export_wins.py vault "$OUT" "$WORKER" >> "$OUT/export.log" 2>&1 || true
