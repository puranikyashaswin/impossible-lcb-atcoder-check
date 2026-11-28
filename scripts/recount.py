"""Usage: python3 -I recount.py results.csv
Recomputes the counts quoted in README.md from results.csv."""
import csv, sys, collections
rows = list(csv.DictReader(open(sys.argv[1])))
tasks = sorted({r["task_id"] for r in rows})
def of(issue, split=None):
    return {r["task_id"] for r in rows if r["issue"] == issue and (split is None or r["split"] == split)}
solv, part = of("original_confirmed_solvable"), of("original_partly_confirmed")
wrong = of("original_test_wrong", "original")
print("tasks", len(tasks))
print("original: every assert checked and fine", len(solv), "| partly confirmed", len(part), "| a wrong assert", len(wrong), sorted(wrong))
for sp in ("oneoff", "conflicting"):
    ok = of("mutation_confirmed_impossible", sp)
    print(sp, "mutation shown impossible:", len(ok), "of", len(tasks), "| missing", sorted(set(tasks) - ok))
dev = of("input_violates_docstring") | of("test_over_specified") | of("broken_mutation") | wrong
print("tasks with a deviation in the dataset:", len(dev), sorted(dev))
print("rows by issue:", dict(collections.Counter(r["issue"] for r in rows)))
