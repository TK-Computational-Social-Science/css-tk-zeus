"""On the machine that serves the paper scorer: send evaluated articles to the service and compare the text logits
it returns with those the evaluation wrote for the same articles and the same checkpoint."""
import json, os, sys, time, urllib.request
n = int(sys.argv[1]) if len(sys.argv) > 1 else 6
port = int(sys.argv[2]) if len(sys.argv) > 2 else 8078
key = os.environ.get("ZEUS_SCORER_KEY", "")
want = {}
for f in ("predictions_0.jsonl", "predictions_1.jsonl"):
    for x in open(os.path.expanduser("~/frank/runs/rfdt_c12_e2b/test_best/" + f)):
        d = json.loads(x); want[d["id"]] = d
recs = []
for x in open(os.path.expanduser("~/frank/data/rfdt_c12_full/test.jsonl")):
    r = json.loads(x)
    if r["id"] in want and want[r["id"]]["tokens"] < 14000:        # moderate length: the card is shared today
        recs.append(r)
    if len(recs) == n:
        break
worst = 0.0
for r in recs:
    body = json.dumps({"model": "paper-scorer", "messages": [{"role": "user", "content": r["request"]["state"]}]}).encode()
    head = {"Content-Type": "application/json", **({"Authorization": "Bearer " + key} if key else {})}
    t0 = time.time()
    resp = json.loads(urllib.request.urlopen(urllib.request.Request(
        f"http://127.0.0.1:{port}/v1/chat/completions", body, head), timeout=300).read())
    got = json.loads(resp["choices"][0]["message"]["content"])
    got["tokens"] = resp["usage"]["prompt_tokens"]
    w = want[r["id"]]
    d = max(abs(a - b) for a, b in zip(got["logit_text"], w["logit_text"]))
    worst = max(worst, d)
    exp = sum(i * p for i, p in enumerate(got["p"]))
    print(f"id {r['id']:>6} tokens {got['tokens']:>6} (eval {w['tokens']}) {time.time() - t0:5.1f}s | largest logit difference {d:.4f} | "
          f"true count {w['c12']:>2} | expected: served, journal unknown {exp:5.2f}; eval with the journal {w['expected_model']:5.2f}", flush=True)
print(f"{len(recs)} articles; largest difference in the text logits: {worst:.4f}; scorer: {got['scorer']}")
