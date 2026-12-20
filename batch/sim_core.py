import csv, json

OPS = {"+", "-", "*", "/"}

def load_blocks(path):
    out = {}
    with open(path) as f:
        for row in csv.DictReader(f):
            out[row["id"]] = {
                "id": row["id"],
                "starting_values": json.loads(row["starting_values"]),
                "targets": json.loads(row["targets"]),
                "value_limit": int(row["value_limit"]),
                "registers": int(row["registers"]),
            }
    return out

def replay(p, program):
    if len(program) > 4096:
        return False, None, "too many instructions"
    n = p["registers"]
    regs = [None] * n
    for i, v in enumerate(p["starting_values"]):
        regs[i] = int(v)
    tset = set(p["targets"])
    covered = set(t for t in p["targets"] if t in regs)
    limit = p["value_limit"]
    for k, ins in enumerate(program):
        try:
            op, i, j, d = ins[0], ins[1], ins[2], ins[3]
        except Exception:
            return False, None, f"malformed instr {k}"
        if op not in OPS:
            return False, None, f"bad op {op!r}"
        if not (0 <= i < n and 0 <= j < n and 0 <= d < n):
            return False, None, "register out of range"
        if regs[i] is None or regs[j] is None:
            return False, None, "undefined source"
        a, b = regs[i], regs[j]
        if op == "+":
            v = a + b
        elif op == "-":
            if a <= b:
                return False, None, "negative result"
            v = a - b
        elif op == "*":
            v = a * b
        else:
            if b == 0 or a % b != 0:
                return False, None, "inexact division"
            v = a // b
        if v <= 0 or v > limit:
            return False, None, "value_limit"
        regs[d] = v
        if v in tset:
            covered.add(v)
    if len(covered) != len(tset):
        return False, None, f"covered {len(covered)}/{len(tset)}"
    return True, len(program), ""
