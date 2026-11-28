"""Usage: direct_compare.py ORIGINAL.jsonl SOURCE_IDS.csv OFFICIAL_DIR TASK_IDS.txt OUT.csv OUT_SUMMARY.json
For each assert of the `original` split, parsed with ast (nothing is run): if the assert reuses an official LiveCodeBench
test input, compare the assert's expected value with the official output, token by token. No adapter and no solution needed."""
import sys, os, json, csv, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import parse_asserts, flat, h, variants, lcb_tokens

orig = {}
for l in open(sys.argv[1]):
    r = json.loads(l); orig[r["task_id"]] = r
src = {r["task_id"]: r for r in csv.DictReader(open(sys.argv[2]))}
tasks = [l.strip() for l in open(sys.argv[4]) if l.strip()]
COLS = ["task_id", "split", "issue", "detail", "action", "assert_match", "input_source", "source_id", "input_match", "official_test", "expected", "official_output", "result", "reason"]


def num_eq(a, b):
    if a == b:
        return True
    try:
        fa, fb = float(a), float(b)
        return abs(fa - fb) <= 1e-6 * max(1.0, abs(fb)) and ("." in a or "." in b or "e" in a.lower() or "e" in b.lower())
    except ValueError:
        return False


def short(s, n=70):
    s = s.replace("\n", " ")
    return s if len(s) <= n else s[:n] + "..."


rows = []
summary = {}
for t in tasks:
    sid = src[t]["source_id"]
    off = json.load(open(os.path.join(sys.argv[3], sid + ".json")))
    tests = [("public", i, x) for i, x in enumerate(off["public"])] + [("private", i, x) for i, x in enumerate(off["private"])]
    exact = {}
    dropped = {}
    for kind, i, x in tests:
        toks = lcb_tokens("atcoder", x["input"])
        exact.setdefault(h(toks), []).append((kind, i, x))
        for v in variants(toks) - {h(toks)}:
            dropped.setdefault(v, []).append((kind, i, x))
    asserts, st = parse_asserts(orig[t]["test"])
    cnt = collections.Counter()
    if asserts is None:
        raise SystemExit("%s: %s" % (t, st))
    for a in asserts:
        call = a["src"]
        i0 = call.find("candidate(")
        am = short(call[i0:] if i0 >= 0 else call, 80)
        base = dict(task_id=t, split="original", action="", assert_match=am, source_id=sid, input_match="", official_test="", expected=short(a["expected_src"] or "", 60), official_output="", reason="")
        if a["args"] is None:
            base.update(input_source="unknown", result="not comparable", reason="assert is a property check or a helper call, or its input is not a literal", issue="not_comparable", detail="no value to compare (property check, helper call or non-literal input)")
            rows.append(base); cnt["not comparable: form or non-literal input"] += 1; continue
        toks_list = [flat(a["args"], True) + flat(list(a["kwargs"].values()), True), flat(a["args"], False) + flat(list(a["kwargs"].values()), False)]
        hit = None; how = ""
        for tk in toks_list:
            if h(tk) in exact:
                hit = exact[h(tk)]; how = "exact"; break
        if hit is None:
            for tk in toks_list:
                if len(tk) >= 4 and h(tk) in dropped:
                    hit = dropped[h(tk)]; how = "count tokens omitted"; break
        if hit is None:
            base.update(input_source="new", result="not comparable", reason="input is not in the official tests", issue="not_comparable", detail="input is new, no official output")
            rows.append(base); cnt["not comparable: new input"] += 1; continue
        outs = {x["output"].split().__repr__() for _, _, x in hit}
        kind, i, x = hit[0]
        base.update(input_source="official", input_match=how, official_test="%s[%d]%s" % (kind, i, " (+%d same input)" % (len(hit) - 1) if len(hit) > 1 else ""), official_output=short(x["output"].strip(), 60))
        if len(outs) > 1:
            base.update(result="not comparable", reason="same official input has different outputs", issue="not_comparable", detail="official outputs differ for this input")
            rows.append(base); cnt["not comparable: ambiguous official input"] += 1; continue
        o = x["output"].split()
        if a["status"] == "none_check":
            if o in (["Yes"], ["No"]) or (o and o[0] in ("Yes", "No")):
                expects_none = a["op"] == "Is"
                official_none = o[0] == "No"
                base["expected"] = "None" if expects_none else "not None"
                if expects_none == official_none:
                    base.update(result="agrees", issue="direct_compare_agrees", detail="assert expects %s; official output starts with %s" % (base["expected"], o[0]), reason="None is read as official No, not None as official Yes")
                    rows.append(base); cnt["agree"] += 1
                else:
                    base.update(result="disagrees", issue="direct_compare_disagrees", detail="assert expects %s; official output (%s) starts with %s" % (base["expected"], base["official_test"], o[0]), action="review: possible original_test_wrong", reason="None is read as official No")
                    rows.append(base); cnt["disagree"] += 1
            else:
                base.update(result="not comparable", reason="None check but official output does not start with Yes or No", issue="not_comparable", detail="None check vs official %s" % short(x["output"].strip(), 30))
                rows.append(base); cnt["not comparable: None check layout"] += 1
            continue
        if a["status"] != "eq_literal":
            base.update(result="not comparable", reason="expected value is not a literal or the assert is not ==", issue="not_comparable", detail="expected not a literal (%s)" % a["op"])
            rows.append(base); cnt["not comparable: expected not literal"] += 1; continue
        e = a["expected"]
        if e is None:
            base.update(result="not comparable", reason="expected is None; official output format for 'no answer' needs an adapter", issue="not_comparable", detail="expected None")
            rows.append(base); cnt["not comparable: expected None"] += 1; continue
        if isinstance(e, bool):
            if o in (["Yes"], ["No"]):
                et = ["Yes" if e else "No"]
            else:
                base.update(result="not comparable", reason="bool expected, official output is not Yes/No", issue="not_comparable", detail="bool vs official %s" % short(x["output"].strip(), 30))
                rows.append(base); cnt["not comparable: bool layout"] += 1; continue
        else:
            et = flat(e, True)
        if len(et) != len(o):
            base.update(result="not comparable", reason="output layout differs (%d tokens expected, %d official)" % (len(et), len(o)), issue="not_comparable", detail="layout differs: expected %s vs official %s" % (short(" ".join(et), 30), short(" ".join(o), 30)))
            rows.append(base); cnt["not comparable: layout"] += 1; continue
        if all(num_eq(p, q) for p, q in zip(et, o)):
            base.update(result="agrees", issue="direct_compare_agrees", detail="expected equals official output")
            rows.append(base); cnt["agree"] += 1
        else:
            base.update(result="disagrees", issue="direct_compare_disagrees", detail="assert expects %s; official output for the same input (%s) is %s" % (short(" ".join(et), 40), base["official_test"], short(" ".join(o), 40)), action="review: possible original_test_wrong")
            rows.append(base); cnt["disagree"] += 1
    summary[t] = {"source_id": sid, "asserts": len(asserts), **cnt}
with open(sys.argv[5], "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=COLS)
    w.writeheader(); w.writerows(rows)
json.dump(summary, open(sys.argv[6], "w"), indent=1)
