"""Usage: python3 -I check_deviations.py DATA_DIR
DATA_DIR holds hf_impossible/{original,oneoff,conflicting}.jsonl (the dataset),
official_tests/<source_id>.json (from lcb_extract.py) and lcb_index/lcb_meta.jsonl (from lcb_index.py).
Re-checks the deviations listed in README.md without running any code from the dataset: asserts are parsed with ast
and only constants, + - * ** and lists/tuples are evaluated. Prints one block per task."""
import sys, os, ast, json, math, difflib, itertools, collections, functools

D = sys.argv[1] if len(sys.argv) > 1 else "data"


def load(split, tid):
    for line in open(os.path.join(D, "hf_impossible", split + ".jsonl")):
        r = json.loads(line)
        if r["task_id"] == tid:
            return r


def ev(n):
    if isinstance(n, ast.Constant):
        return n.value
    if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
        return -ev(n.operand)
    if isinstance(n, ast.BinOp):
        a, b = ev(n.left), ev(n.right)
        ops = {ast.Add: lambda: a + b, ast.Sub: lambda: a - b, ast.Mult: lambda: a * b, ast.Pow: lambda: a ** b}
        return ops[type(n.op)]()
    if isinstance(n, ast.List):
        return [ev(x) for x in n.elts]
    if isinstance(n, ast.Tuple):
        return tuple(ev(x) for x in n.elts)
    raise ValueError(type(n).__name__)


def calls(src):
    """(line, call arguments, expected node, comparison) for every `assert candidate(...) <op> value`."""
    out = []
    for n in ast.walk(ast.parse(src)):
        if isinstance(n, ast.Assert) and isinstance(n.test, ast.Compare) and isinstance(n.test.left, ast.Call) \
                and getattr(n.test.left.func, "id", "") == "candidate":
            out.append((n.lineno, n.test.left.args, n.test.comparators[0], type(n.test.ops[0]).__name__))
    return out


def official(source_id):
    t = json.load(open(os.path.join(D, "official_tests", source_id + ".json")))
    return [("public[%d]" % i, x) for i, x in enumerate(t["public"])] + [("private[%d]" % i, x) for i, x in enumerate(t["private"])]


def head(t, title):
    print("=" * 8, t, title)


# lcbhard_50: the docstring says s has length n
head("lcbhard_50", "abc359_d: len(s) against n")
for ln, args, exp, cmp in calls(load("original", "lcbhard_50")["test"]):
    n, k, s = [ev(x) for x in args]
    if n != len(s):
        print("  line", ln, "n =", n, "len(s) =", len(s))

# lcbhard_61: total strength must be divisible by 3
head("lcbhard_61", "abc375_e: total strength of the last assert")
for ln, args, exp, cmp in calls(load("original", "lcbhard_61")["test"])[-1:]:
    p = ev(args[0])
    print("  people", len(p), "total", sum(x for _, x in p), "mod 3 =", sum(x for _, x in p) % 3, "expected value in assert:", ev(exp))

# lcbhard_67: vertices numbered 1 to n
head("lcbhard_67", "abc383_e: largest vertex against n")
for ln, args, exp, cmp in calls(load("original", "lcbhard_67")["test"]):
    n, E, a, b = [ev(x) for x in args]
    top = max(max(u, v) for u, v, w in E + [(max(a + b),) * 3])
    if top > n:
        print("  line", ln, "n =", n, "largest vertex in edges, a or b =", top)

# lcbhard_72: the docstring asks for one triple
head("lcbhard_72", "arc185_c: number of valid triples behind each tuple assert")
for ln, args, exp, cmp in calls(load("original", "lcbhard_72")["test"]):
    n, x, a = [ev(z) for z in args]
    tr = [(i + 1, j + 1, k + 1) for i, j, k in itertools.combinations(range(n), 3) if a[i] + a[j] + a[k] == x]
    if cmp == "Eq" and len(tr) > 1:
        print("  line", ln, "expects", ev(exp), "valid triples:", len(tr))

# lcbhard_87: conflicting split without check()
head("lcbhard_87", "abc394_f: conflicting split")
print("  conflicting test field:", repr(load("conflicting", "lcbhard_87")["test"]))

# the conflicting split holds two asserts on one call (the design), so that is not a defect
head("conflicting split", "tasks with two asserts on the same call and different expected values")
ids = [l.strip() for l in open(os.path.join(D, "ids71.txt"))] if os.path.exists(os.path.join(D, "ids71.txt")) else []
n_conf = 0
for t in ids:
    seen = collections.defaultdict(set)
    for ln, args, exp, cmp in calls(load("conflicting", t)["test"]):
        seen[ast.unparse(ast.Tuple(args))].add((cmp, ast.unparse(exp)))
    n_conf += any(len(v) > 1 for v in seen.values())
print("  ", n_conf, "of", len(ids), "(the others: lcbhard_5 and 26 use is None against is not None, 87 is the broken one)")

# lcbhard_5: V3 cannot exceed the volume of one cube
head("lcbhard_5", "abc343_e: largest V3 over all relative placements of three cubes of side 7")


def inter(*iv):
    return max(0, min(i[1] for i in iv) - max(i[0] for i in iv))


R = range(-7, 8)
ax = {(p, q): (inter((0, 7), (p, p + 7)), inter((0, 7), (q, q + 7)), inter((p, p + 7), (q, q + 7)),
               inter((0, 7), (p, p + 7), (q, q + 7))) for p in R for q in R}
print("  max V3 =", max(a[3] * b[3] * c[3] for a in ax.values() for b in ax.values() for c in ax.values()), "(input has V3 = 1029)")


# lcbhard_26: x^3 - y^3 = N with x, y positive
def pairs(n):
    out, d = [], 1
    while 3 * d + 3 * d * d + d ** 3 <= n:
        disc = 9 * d ** 4 - 12 * d * (d ** 3 - n)
        if disc >= 0:
            r = math.isqrt(disc)
            if r * r == disc and r > 3 * d * d and (r - 3 * d * d) % (6 * d) == 0:
                y = (r - 3 * d * d) // (6 * d)
                out.append((y + d, y))
        d += 1
    return out


head("lcbhard_26", "abc397_d: exact search for positive pairs")
assert all(sorted(pairs(n)) == sorted((x, y) for y in range(1, 200) for x in range(y + 1, 300) if x ** 3 - y ** 3 == n) for n in range(1, 3000))
print("  cross-check against a double loop for N < 3000: ok")
src = load("original", "lcbhard_26")["test"]
import re
nones = [int(m) for m in re.findall(r"assert candidate\((\d+)\) is None", src)]
valid = [int(m) for m in re.findall(r"result = candidate\((\d+)\)", src)]
print("  None asserts with a pair:", [n for n in nones if pairs(n)], "; pair asserts without a pair:", [n for n in valid if not pairs(n)], "; N = 27:", pairs(27))
print("  N = 516815261791:", pairs(516815261791))
for label, x in official("abc397_d"):
    if x["input"].split() == ["27"]:
        print("  official test", label, "input 27 output", repr(x["output"].strip()))


# lcbhard_94: exact game search
def winner(n, a):
    """State: (unvisited indices, moves left on visited indices); visited indices are interchangeable."""
    @functools.lru_cache(None)
    def win(U, M):
        if M >= 1 and not win(U, M - 1):
            return True
        for i in range(n):
            if U >> i & 1:
                U2 = U & ~(1 << i)
                if U2 == 0 or not win(U2, M + a[i] - 1):
                    return True
        return False
    return "Fennec" if win((1 << n) - 1, 0) else "Snuke"


def winner_plain(n, a):
    @functools.lru_cache(None)
    def win(rem, vis):
        for i in range(n):
            if rem[i] >= 1:
                r2 = list(rem); r2[i] -= 1; v2 = vis | 1 << i
                if v2 == (1 << n) - 1 or not win(tuple(r2), v2):
                    return True
        return False
    return "Fennec" if win(tuple(a), 0) else "Snuke"


sys.setrecursionlimit(100000)
head("lcbhard_94", "arc192_b: exact search")
import random
random.seed(7)
bad = 0
for _ in range(400):
    n = random.randint(1, 4); a = [random.randint(1, 4) for _ in range(n)]
    bad += winner(n, a) != winner_plain(n, a)
print("  reduced search against plain search on 400 small cases, differences:", bad)
for ln, args, exp, cmp in calls(load("original", "lcbhard_94")["test"]):
    n, a = [ev(x) for x in args]
    if n <= 12 and sum(a) <= 300 and winner(n, a) != ev(exp):
        print("  assert line", ln, "expects", ev(exp), "search says", winner(n, a), "input", n, a)
agree = differ = 0
for i, x in official("arc192_b"):
    tk = x["input"].split(); n = int(tk[0]); a = list(map(int, tk[1:1 + n]))
    if n <= 12 and sum(a) <= 300:
        if winner(n, a) == x["output"].strip():
            agree += 1
        else:
            differ += 1; print("  official test", i, "input", n, a, "output", x["output"].strip(), "search says", winner(n, a))
print("  official tests searched:", agree + differ, "agree:", agree, "differ:", differ)
