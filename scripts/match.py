"""Usage: match.py ORIGINAL.jsonl LCB_INDEX_DIR OUT_CANDIDATES.json
For each task, count asserts whose argument tokens equal (up to dropped count tokens) the input of an LCB test, per LCB problem."""
import sys, os, json, re, difflib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import parse_asserts, flat, variants

orig = [json.loads(l) for l in open(sys.argv[1])]
idx = json.load(open(os.path.join(sys.argv[2], "lcb_hashes.json")))
meta = {}
for l in open(os.path.join(sys.argv[2], "lcb_meta.jsonl")):
    m = json.loads(l); meta[m["question_id"]] = m
hs = {k: set(v["hashes"]) for k, v in idx.items()}
inv = {}
for k, s in hs.items():
    for x in s:
        inv.setdefault(x, set()).add(k)

def words(s):
    return set(re.findall(r"[a-z]{4,}", s.lower()))

res = {}
for r in orig:
    tid = r["task_id"]
    asserts, st = parse_asserts(r["test"])
    cand = {}
    n_calls = 0
    for a in asserts or []:
        if a["args"] is None:
            continue
        n_calls += 1
        toks = []
        for mode in (True, False):
            toks.append(flat(a["args"], mode) + flat(list(a["kwargs"].values()), mode))
        hit = set()
        for t in toks:
            for v in variants(t):
                g = inv.get(v, set())
                if len(g) <= 4:
                    hit |= g
        hit = {q for q in hit}
        for q in hit:
            cand[q] = cand.get(q, 0) + 1
    # text score
    doc = r["prompt"]
    w = words(doc)
    ranked = sorted(cand.items(), key=lambda kv: -kv[1])[:5]
    out = []
    for q, c in ranked:
        m = meta[q]
        wt = words(m["question_title"] + " " + m["question_content"])
        out.append({"q": q, "title": m["question_title"], "platform": m["platform"], "hits": c,
                    "text_jaccard": round(len(w & wt) / max(1, len(w | wt)), 3)})
    res[tid] = {"entry_point": r["entry_point"], "n_asserts_parsed": len(asserts or []), "n_calls": n_calls, "parse": st, "top": out}
json.dump(res, open(sys.argv[3], "w"), indent=1)
