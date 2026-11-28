"""Read parquet files (data only) and write jsonl. Usage: parquet_to_jsonl.py IN.parquet OUT.jsonl"""
import sys, json
import pyarrow.parquet as pq
t = pq.read_table(sys.argv[1]).to_pylist()
with open(sys.argv[2], "w") as f:
    for r in t:
        f.write(json.dumps(r) + "\n")
print(len(t))
