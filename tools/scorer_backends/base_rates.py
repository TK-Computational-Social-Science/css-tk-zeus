"""The share of each 12-month citation count (0 ... 30 or more) among the paper scorer's training papers: the prior
the served scorer uses for a paper whose journal is unknown. Reads only the training file. Writes
paper_base_rates.json next to this script."""
import json, os
D = os.path.expanduser("~/frank/data/rfdt_c12_full")
ex = {l.split("\t")[0].strip() for l in open(os.path.join(D, "exclude_ids.tsv")) if l.strip()}
counts, n = None, 0
with open(os.path.join(D, "train.jsonl"), encoding="utf-8") as f:
    for line in f:
        r = json.loads(line)
        if counts is None:
            counts = [0.5] * len(r["request"]["questions"]["citations"]["criteria"])      # half a paper each: no zero share
        if r["id"] in ex:
            continue
        counts[min(int(r["meta"]["c12"]), len(counts) - 1)] += 1
        n += 1
share = [c / sum(counts) for c in counts]
out = {"n": n, "source": "train.jsonl of rfdt_c12_full without exclude_ids.tsv", "share": share}
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "paper_base_rates.json"), "w"))
print(n, "papers; shares of 0, 1, 2, 3 citations:", [round(x, 3) for x in share[:4]], "| 30 or more:", round(share[-1], 4),
      "| mean count:", round(sum(i * s for i, s in enumerate(share)), 2))
