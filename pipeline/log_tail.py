"""Show the last model calls from runs.jsonl as a readable table.

Run: python -m pipeline.log_tail [N]        (default 15)
     python -m pipeline.log_tail --run       (only the most recent pipeline run)
"""
import json
import sys

from pipeline.utils import ROOT

sys.stdout.reconfigure(encoding="utf-8")
rows = [json.loads(l) for l in (ROOT / "runs.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
if "--run" in sys.argv:
    last = rows[-1]["run_id"]
    rows = [r for r in rows if r["run_id"] == last]
else:
    n = int(next((a for a in sys.argv[1:] if a.isdigit()), 15))
    rows = rows[-n:]
print(f"{'time (UTC)':10} {'stage':10} {'item':16} {'model':34} {'status':10} {'latency':>8}")
for r in rows:
    lat = "" if r["latency_s"] in (None, 0) else f"{r['latency_s']:.1f}s"
    print(f"{r['ts'][11:19]:10} {r['stage']:10} {str(r['item_id']):16} {r['model'][:34]:34} {r['status']:10} {lat:>8}")
calls = [r for r in rows if r["status"] not in ("cache_hit",) and r["provider"] != "local"]
hits = sum(r["status"] == "cache_hit" for r in rows)
print(f"\nmodel calls: {len(calls)}   cache hits: {hits}")
