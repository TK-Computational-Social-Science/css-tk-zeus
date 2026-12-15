"""On the machine that serves the idea grader: send held-out ideas to the service and compare its probabilities
with those the trainer wrote for the same ideas and the same checkpoint."""
import os, json, os, sys, time, urllib.request
n = int(sys.argv[1]) if len(sys.argv) > 1 else 8
recs = [json.loads(x) for _, x in zip(range(n), open(os.path.expanduser("~/mid_ideas/data_live/idea_val.jsonl")))]
want = {}
for f in ("~/mid_ideas/runs/v1_fresh/val_p17500.jsonl", "~/mid_ideas/zeus_test/check_val100.jsonl"):
    try:
        want[f] = {str(json.loads(x)["id"]): json.loads(x) for x in open(os.path.expanduser(f))}
    except Exception as e:
        print("cannot read", f, type(e).__name__)
worst = {f: 0.0 for f in want}
t0 = time.time()
for r in recs:
    body = json.dumps({"model": "idea-grader", "messages": [{"role": "user", "content": r["request"]["state"]}]}).encode()
    req = urllib.request.Request("http://127.0.0.1:8077/v1/chat/completions", body, {"Content-Type": "application/json", **({"Authorization": "Bearer " + os.environ["ZEUS_SCORER_KEY"]} if os.environ.get("ZEUS_SCORER_KEY") else {})})
    got = json.loads(json.loads(urllib.request.urlopen(req, timeout=120).read())["choices"][0]["message"]["content"])
    line = f"id {r['id']:>6} service {got['p']}"
    for f, d in want.items():
        w = d.get(str(r["id"]))
        p = (w or {}).get("p") or (w or {}).get("probs")
        if p:
            worst[f] = max(worst[f], max(abs(a - b) for a, b in zip(got["p"], p)))
            line += f" | {os.path.basename(f)[:14]} {p}"
    print(line)
print(f"{len(recs)} ideas in {time.time() - t0:.1f}s; scorer: {got['scorer']}")
for f, v in worst.items():
    print(f"largest difference from {os.path.basename(f)}: {v:.4f}")
