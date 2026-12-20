#!/usr/bin/env python3
"""Single-worker batch runner: randomized restarts of bin/engine, checkpointed."""
import csv, hashlib, json, os, random, subprocess, sys, time
from sim_core import load_blocks, replay

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.join(HERE, "bin", "engine")
DATA = os.path.join(HERE, "data", "blocks.csv")
BASELINES = os.path.join(HERE, "data", "baselines.json")

def main():
    W, BUDGET, CAP = 0, 3000.0, 120.0
    a = sys.argv[1:]
    while a:
        k = a.pop(0)
        if k == "--worker": W = int(a.pop(0))
        elif k == "--budget": BUDGET = float(a.pop(0))
        elif k == "--cap": CAP = float(a.pop(0))
    blocks = load_blocks(DATA)
    base = json.load(open(BASELINES))
    ids = sorted(blocks.keys())
    pid = ids[W % len(ids)]
    p = blocks[pid]
    wdir = os.path.join(HERE, f"worker_{W}")
    os.makedirs(wdir, exist_ok=True)
    hpath = os.path.join(wdir, "history.jsonl")
    bpath = os.path.join(wdir, "best.json")
    ppath = os.path.join(wdir, "best_prog.json")
    sv, tg = p["starting_values"], sorted(p["targets"])
    line = " ".join([pid, str(p["value_limit"]), str(len(sv)), str(len(tg)),
                     *[str(x) for x in sv], *[str(x) for x in tg]]) + "\n"
    rng = random.Random(int(hashlib.sha256(f"{pid}-{W}-{time.time()}".encode()).hexdigest()[:8], 16))
    best = None
    if os.path.exists(bpath):
        try:
            best = json.load(open(bpath))
        except Exception:
            best = None
    print(f"worker {W}: processing {pid} budget={BUDGET}s baseline={base.get(pid)}", flush=True)
    t0 = time.time()
    n = sum(1 for _ in open(hpath)) if os.path.exists(hpath) else 0
    while time.time() - t0 < BUDGET:
        n += 1
        width = rng.choice([10, 16, 16, 24])
        alpha = round(rng.uniform(0.20, 0.30), 3)
        seed = rng.randrange(1, 2**31)
        leafcap = rng.randint(20, 40)
        slack = rng.choice([1, 2, 3])
        params = dict(width=width, alpha=alpha, seed=seed, leafcap=leafcap, slack=slack)
        t1 = time.time()
        length, program, err = None, None, ""
        try:
            r = subprocess.run([BIN, str(width), str(alpha), str(seed), str(leafcap), str(slack)],
                               input=line, capture_output=True, text=True, timeout=CAP)
            out = r.stdout.strip()
            if out and " " in out:
                prog = json.loads(out.split(" ", 1)[1])
                ok, ln, e = replay(p, prog)
                if ok:
                    length, program = ln, prog
                else:
                    err = e
        except subprocess.TimeoutExpired:
            err = "timeout"
        except Exception as e:
            err = str(e)[:100]
        wall = round(time.time() - t1, 1)
        rec = dict(restart=n, params=params, wall=wall, length=length, err=err,
                   ts=time.strftime("%Y-%m-%dT%H:%M:%S"))
        if length is not None and (best is None or length < best["len"]):
            best = dict(id=pid, hid=hashlib.sha256(pid.encode()).hexdigest()[:12],
                        len=length, params=params)
            json.dump(best, open(bpath, "w"), indent=1)
            json.dump(dict(id=pid, length=length, params=params, program=program),
                      open(ppath, "w"))
            print(f"worker {W}: NEW BEST {length} (baseline {base.get(pid)})", flush=True)
        with open(hpath, "a") as f:
            f.write(json.dumps(rec) + "\n")
    print(f"worker {W} done: best={best['len'] if best else None}", flush=True)

if __name__ == "__main__":
    main()
