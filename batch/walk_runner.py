#!/usr/bin/env python3
"""Frontier value-set walk fleet runner: value-set LNS v3 + triwalk, vault checkpoints."""
import argparse, csv, hashlib, json, os, random, subprocess, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor

from sim_core import replay

HERE = os.path.dirname(os.path.abspath(__file__))
BIN_WALK = os.path.join(HERE, "bin", "engine_walk")
BIN_TRI = os.path.join(HERE, "bin", "engine_tri")
OPS = {'+': lambda a, b: a + b, '-': lambda a, b: a - b, '*': lambda a, b: a * b,
       '/': lambda a, b: a // b}

lock = threading.Lock()
local_best = {}


def load_data(vault):
    pz = {}
    with open(os.path.join(vault, "seed", "puzzles_full.csv")) as f:
        for r in csv.DictReader(f):
            pz[r["id"]] = {
                "id": r["id"],
                "starting_values": json.loads(r["starting_values"]),
                "targets": json.loads(r["targets"]),
                "value_limit": int(r["value_limit"]),
                "registers": int(r["registers"]),
            }
    seed = {}
    with open(os.path.join(vault, "seed", "seed.csv")) as f:
        for r in csv.DictReader(f):
            seed[r["id"]] = json.loads(r["program"])
    return pz, seed


def prog_values(p, prog):
    regs = list(p["starting_values"]) + [None] * (p["registers"] - len(p["starting_values"]))
    vals = []
    for op, i, j, d in prog:
        a, b = regs[i], regs[j]
        v = OPS[op](a, b)
        vals.append(v)
        regs[d] = v
    return vals


def lns_line(pid, p, prog):
    vals = prog_values(p, prog)
    parts = [pid, len(p["starting_values"]), *p["starting_values"],
             len(p["targets"]), *p["targets"], p["value_limit"], len(vals), *vals]
    return " ".join(map(str, parts))


def tri_block(pid, p, prog):
    s = ["P", pid, len(p["starting_values"]), *p["starting_values"],
         len(p["targets"]), *p["targets"], p["value_limit"], p["registers"], len(prog)]
    body = "".join(f"{op} {x} {y} {d}\n" for op, x, y, d in prog)
    return " ".join(map(str, s)) + "\n" + body


def parse_lns(line, start):
    parts = line.split()
    pid = parts[0]
    n = int(parts[1])
    idx = 2
    steps = []
    pool = list(start)
    for _ in range(n):
        v = int(parts[idx]); op = parts[idx + 1]
        a = pool[int(parts[idx + 2])]; b = pool[int(parts[idx + 3])]
        idx += 4
        steps.append((v, op, a, b))
        pool.append(v)
    return pid, steps


def to_program(start, steps, nreg=48):
    last = {}
    for i, (v, op, a, b) in enumerate(steps):
        last[a] = last[b] = i
    reg = {v: i for i, v in enumerate(start)}
    free = list(range(nreg - 1, len(start) - 1, -1))
    for v in start:
        if v not in last:
            free.append(reg.pop(v))
    program = []
    for i, (v, op, a, b) in enumerate(steps):
        ra, rb = reg[a], reg[b]
        for x in {a, b}:
            if last[x] == i:
                free.append(reg.pop(x))
        if not free:
            return None
        d = free.pop()
        program.append([op, ra, rb, d])
        if last.get(v, -1) > i:
            reg[v] = d
        else:
            free.append(d)
    return program


def record_win(vault, pid, old_len, prog, meta):
    path = os.path.join(vault, "wins", f"{pid}_{len(prog)}_{int(time.time()*1000)}.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    rec = dict(id=pid, length=len(prog), old=old_len, program=prog,
               ts=time.strftime("%Y-%m-%dT%H:%M:%S"), source="public-derived walk engine (attributed)", **meta)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(rec, f)
    os.replace(tmp, path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--worker", type=int, default=0)
    ap.add_argument("--budget", type=float, default=3000)
    ap.add_argument("--slice", type=float, default=60)
    ap.add_argument("--procs", type=int, default=4)
    ap.add_argument("--vault", default="vault")
    ap.add_argument("--out", default="out")
    ap.add_argument("--nworkers", type=int, default=10)
    ap.add_argument("--calib", action="store_true")
    ap.add_argument("--engine", default="mix")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    pz, seed = load_data(args.vault)
    for pid, prog in seed.items():
        local_best[pid] = prog
    ids = sorted(pz.keys())
    if args.calib:
        cf = os.path.join(args.vault, "calib_ids.txt")
        if os.path.exists(cf):
            want = set(x.strip() for x in open(cf) if x.strip())
            ids = [x for x in ids if x in want]
    nslots = args.nworkers * args.procs
    stats = {"attempts": 0, "wins": 0, "valid": 0, "errors": 0, "engine": args.engine}
    stats_lock = threading.Lock()
    t_end = time.time() + args.budget

    def slot_loop(p):
        slot = args.worker * args.procs + p
        mine = [pid for i, pid in enumerate(ids) if i % nslots == slot]
        if not mine:
            return
        eng = args.engine
        if eng == "mix":
            eng = "lns" if (slot % 2 == 0) else "tri"
        rng = random.Random(int(time.time() * 1000) % (2**31) + slot * 7919)
        tmpdir = tempfile.mkdtemp(prefix=f"wk{args.worker}_{p}_")
        while time.time() < t_end:
            rng.shuffle(mine)
            for pid in mine:
                if time.time() >= t_end:
                    break
                pzr = pz[pid]
                with lock:
                    prog = local_best[pid]
                sl = args.slice * rng.uniform(0.7, 1.4)
                seed_rng = rng.randrange(1, 2**31)
                candidate = None
                try:
                    if eng == "lns":
                        inp = lns_line(pid, pzr, prog) + "\n"
                        r = subprocess.run([BIN_WALK, f"{sl:.1f}", str(seed_rng)], input=inp,
                                           capture_output=True, text=True, timeout=sl + 45,
                                           cwd=tmpdir)
                        out = r.stdout.strip().splitlines()
                        if out:
                            _, steps = parse_lns(out[-1], pzr["starting_values"])
                            candidate = to_program(pzr["starting_values"], steps)
                    else:
                        inp = tri_block(pid, pzr, prog)
                        r = subprocess.run([BIN_TRI, "--time", f"{sl:.1f}", "--seed", str(seed_rng),
                                            "--rb", "0.85", "--deep", "0.4", "--pu0", "0.02", "--pu1", "0.0005"],
                                           input=inp, capture_output=True, text=True, timeout=sl + 45,
                                           cwd=tmpdir)
                        lines = r.stdout.strip().splitlines()
                        if lines and lines[0].startswith("R "):
                            hdr = lines[0].split()
                            newn = int(hdr[3])
                            cand = []
                            for ln in lines[1:1 + newn]:
                                op, x, y, d = ln.split()
                                cand.append([op, int(x), int(y), int(d)])
                            if len(cand) == newn:
                                candidate = cand
                    with stats_lock:
                        stats["attempts"] += 1
                    if candidate is not None:
                        ok, ln, err = replay(pzr, candidate)
                        if ok:
                            with stats_lock:
                                stats["valid"] += 1
                            if len(candidate) < len(prog):
                                with lock:
                                    if len(candidate) < len(local_best[pid]):
                                        oldv = len(local_best[pid])
                                        local_best[pid] = candidate
                                        record_win(args.vault, pid, oldv, candidate,
                                                   {"worker": args.worker, "engine": eng,
                                                    "slice": round(sl, 1), "seed": seed_rng})
                                        with stats_lock:
                                            stats["wins"] += 1
                                        print(f"WIN {pid}: {oldv} -> {len(candidate)} ({eng})", flush=True)
                except Exception:
                    with stats_lock:
                        stats["errors"] += 1
            st = dict(worker=args.worker, engine=eng, attempts=stats["attempts"],
                      wins=stats["wins"], valid=stats["valid"], errors=stats["errors"],
                      ts=time.strftime("%Y-%m-%dT%H:%M:%S"))
            with open(os.path.join(args.out, f"worker_{args.worker}.json"), "w") as f:
                json.dump(st, f)

    with ThreadPoolExecutor(max_workers=args.procs) as ex:
        list(ex.map(slot_loop, range(args.procs)))
    print(f"worker {args.worker} done: {stats}", flush=True)


if __name__ == "__main__":
    main()
