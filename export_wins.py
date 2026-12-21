#!/usr/bin/env python3
"""Compare work/best.csv with the vault seed; write replay-validated strict wins to vault/wins."""
import csv, json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'src'))
from core import load_puzzles, read_submission, replay
vault = sys.argv[1] if len(sys.argv) > 1 else 'vault'
out = sys.argv[2] if len(sys.argv) > 2 else 'out'
worker = int(sys.argv[3]) if len(sys.argv) > 3 else 0
P = load_puzzles(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'puzzles.csv'))
seed = read_submission(os.path.join(vault, 'seed', 'seed.csv'))
try:
    best = read_submission('work/best.csv')
except Exception:
    sys.exit(0)
n = 0
for k, prog in best.items():
    if k not in seed or k not in P:
        continue
    if len(prog) >= len(seed[k]):
        continue
    try:
        replay(P[k], prog)
    except Exception:
        continue
    wdir = os.path.join(vault, 'wins')
    os.makedirs(wdir, exist_ok=True)
    path = os.path.join(wdir, f"{k}_{len(prog)}_{int(time.time()*1000)}_{worker}.json")
    rec = dict(id=k, length=len(prog), old=len(seed[k]), program=prog,
               ts=time.strftime('%Y-%m-%dT%H:%M:%S'), worker=worker,
               source='public-derived gap portfolio (triwalk/WJ/RW/opt, attributed)')
    tmp = path + '.tmp'
    with open(tmp, 'w') as f:
        json.dump(rec, f)
    os.replace(tmp, path)
    n += 1
print(time.strftime('%H:%M:%S'), 'exported', n, 'wins')
