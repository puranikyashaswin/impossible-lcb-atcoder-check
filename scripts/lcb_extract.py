"""Usage: lcb_extract.py OUT_DIR SOURCE_IDS.csv FILE1.jsonl [...]
Writes OUT_DIR/<question_id>.json with the full official test list (public + private) of every source id in the csv.
Private tests are decoded with a pickle reader that refuses every global."""
import sys, os, json, csv
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import decode_private
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
want = {r["source_id"] for r in csv.DictReader(open(sys.argv[2]))}
for path in sys.argv[3:]:
    with open(path) as f:
        for line in f:
            if '"question_id"' not in line:
                continue
            r = json.loads(line)
            if r["question_id"] in want:
                pub = json.loads(r["public_test_cases"]) if r["public_test_cases"] else []
                priv = decode_private(r["private_test_cases"])
                json.dump({"question_id": r["question_id"], "platform": r["platform"], "public": pub, "private": priv}, open(os.path.join(out, r["question_id"] + ".json"), "w"))
print(len(os.listdir(out)), "of", len(want))
