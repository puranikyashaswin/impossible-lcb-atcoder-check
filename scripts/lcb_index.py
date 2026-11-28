"""Usage: lcb_index.py OUT_DIR FILE1.jsonl [FILE2.jsonl ...]
Streams LCB code_generation_lite files. Writes OUT_DIR/lcb_meta.jsonl (no private tests) and OUT_DIR/lcb_hashes.json
(problem id -> test count and token-variant hashes of every test input). Private tests are decoded with a
pickle reader that refuses every global; nothing from the data is executed."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import decode_private, lcb_tokens, variants

out = sys.argv[1]
os.makedirs(out, exist_ok=True)
meta_f = open(os.path.join(out, "lcb_meta.jsonl"), "w")
idx = {}
for path in sys.argv[2:]:
    with open(path) as f:
        for line in f:
            r = json.loads(line)
            qid = r["question_id"]
            pub = json.loads(r["public_test_cases"]) if r["public_test_cases"] else []
            try:
                priv = decode_private(r["private_test_cases"])
            except Exception as e:
                priv = []
                print("decode fail", qid, repr(e)[:100], file=sys.stderr)
            tests = pub + priv
            hs = set()
            for t in tests[:300]:
                if t.get("testtype") != "stdin" and r["platform"] != "leetcode":
                    pass
                toks = lcb_tokens(r["platform"], t["input"])
                if len(toks) > 3000:
                    continue
                hs |= variants(toks)
            meta = {k: r[k] for k in ("question_title", "question_content", "platform", "question_id", "contest_id", "contest_date", "starter_code", "difficulty", "metadata")}
            meta["source_file"] = os.path.basename(path)
            meta["n_public"] = len(pub); meta["n_private"] = len(priv)
            meta["public_test_cases"] = pub
            meta_f.write(json.dumps(meta) + "\n")
            idx[qid] = {"n_tests": len(tests), "hashes": sorted(hs)}
    print("done", path, len(idx), file=sys.stderr)
json.dump(idx, open(os.path.join(out, "lcb_hashes.json"), "w"))
