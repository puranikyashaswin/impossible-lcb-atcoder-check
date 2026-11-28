"""Usage: textsim.py ORIGINAL.jsonl LCB_INDEX_DIR TASK_ID [TASK_ID ...]  -> top-5 LCB problems by word overlap of prompt and statement."""
import sys, os, json, re
orig = {}
for l in open(sys.argv[1]):
    r = json.loads(l); orig[r["task_id"]] = r
meta = [json.loads(l) for l in open(os.path.join(sys.argv[2], "lcb_meta.jsonl"))]
def words(s):
    return set(re.findall(r"[a-z]{4,}|\d{3,}", s.lower()))
mw = [(m, words(m["question_title"] + " " + m["question_content"])) for m in meta]
for t in sys.argv[3:]:
    w = words(orig[t]["prompt"])
    sc = sorted(((len(w & x) / max(1, len(w | x)), m["question_id"], m["question_title"]) for m, x in mw), reverse=True)[:4]
    print(t, orig[t]["entry_point"], [(round(a, 3), b, c[:26]) for a, b, c in sc])
