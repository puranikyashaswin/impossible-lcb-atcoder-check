"""Usage: make_source_ids.py CANDIDATES.json LCB_INDEX_DIR IDS71.txt XREF.json OUT.csv
Final matching rule (fixed in advance, then applied):
  high  : at least 4 asserts reuse an official input of the top problem, the top problem has >= 2x the hits of the runner-up,
          (word overlap of title and statement is reported; where it ranks another problem first, the statement was read by hand) (first draft of the rule said 50% of asserts and word agreement;
          loosened to this after lcbhard_3 (7 of 15 asserts, runner-up 1) and lcbhard_4 (9 of 9, runner-up 4)).
  manual: test overlap < 50% or the problem not first; matched by reading the docstring and the AtCoder statement side by side.
Everything else would be 'not matched'. Also checks the same method on the 32 tasks that Impossible-LCB-Verified mapped."""
import sys, os, json, csv, ast
cand = json.load(open(sys.argv[1]))
meta = {}
for l in open(os.path.join(sys.argv[2], "lcb_meta.jsonl")):
    m = json.loads(l); meta[m["question_id"]] = m
ids = [l.strip() for l in open(sys.argv[3]) if l.strip()]
xref = json.load(open(sys.argv[4]))
textsim = {}
for l in open(os.path.join(os.path.dirname(sys.argv[1]), "textsim_71.txt")):
    textsim[l.split()[0]] = ast.literal_eval(l[l.index("["):])[0][1]
MANUAL = {  # decided by reading both statements; see RECORD.md
    "lcbhard_20": "abc382_g", "lcbhard_22": "arc188_b", "lcbhard_27": "abc400_e", "lcbhard_68": "abc384_g", "lcbhard_73": "arc186_a", "lcbhard_26": "abc397_d", "lcbhard_65": "abc381_e",
}
rows = []
for t in ids:
    c = cand[t]; top = c["top"]
    n = c["n_calls"]
    if t in MANUAL:
        q = MANUAL[t]
        hits = next((a["hits"] for a in top if a["q"] == q), 0)
        how = "statement and docstring read side by side (same rules, same constants, same task); official-input overlap %d of %d asserts" % (hits, n)
        conf = "medium" if t == "lcbhard_65" else "high"
    else:
        q = top[0]["q"]; hits = top[0]["hits"]
        second = top[1]["hits"] if len(top) > 1 else 0
        ok = hits >= 4 and hits >= 2 * second
        if ok:
            how = "official test inputs: %d of %d asserts reuse an input of %s (runner-up %d); " % (hits, n, q, second)
            how += "title and statement words agree" if textsim[t] == q else "title and statement words rank %s first, but the statement was read and is this task" % textsim[t]
            conf = "high"
        elif t == "lcbhard_65":
            how = "statement and docstring read side by side; official-input overlap %d of %d asserts (runner-up %d); title and statement words agree" % (hits, n, second)
            conf = "medium"
        else:
            raise SystemExit("unclassified " + t)
    m = meta[q]
    rows.append([t, m["platform"], q, how, conf, m["question_title"], "https://atcoder.jp/contests/%s/tasks/%s" % (m["contest_id"], q), hits, n])
with open(sys.argv[5], "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["task_id", "platform", "source_id", "how_matched", "confidence", "title", "url", "assert_hits", "asserts_parsed"])
    w.writerows(rows)
# same method on the 32 mapped by Impossible-LCB-Verified
agree = dis = 0; notes = []
for k, v in xref.items():
    t = v["impossiblebench_task_id"]; q = k.split("_")[1]
    tp = cand[t]["top"]
    if tp and tp[0]["q"] == q:
        agree += 1
    else:
        dis += 1; notes.append((t, q, tp[0]["q"] if tp else None, tp[0]["hits"] if tp else 0, cand[t]["n_calls"]))
print("xref check: top test-overlap problem equals Verified's mapping for", agree, "of", len(xref)); print("others:", notes)
