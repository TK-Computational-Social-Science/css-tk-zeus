#!/usr/bin/env python3
"""Test whether the Semantic Scholar API key in .key works, without printing it.

Semantic Scholar rejects an invalid key with HTTP 403, so a 200 means the key
was accepted. 429 (rate limited) says nothing about validity, so we retry.
"""
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

# The key is the first line that is not empty and not a # comment (see .key.example).
lines = (Path(__file__).resolve().parent / ".key").read_text().splitlines()
key = next((l.strip() for l in lines if l.strip() and not l.strip().startswith("#")), "")
if not key or key.startswith("EXAMPLE-"):
    sys.exit("FAIL: .key is empty or still holds the example key")

# Single-paper lookup: much less throttled than /paper/search.
url = "https://api.semanticscholar.org/graph/v1/paper/DOI:10.48550/arXiv.1706.03762?fields=title"
req = urllib.request.Request(url, headers={"x-api-key": key, "User-Agent": "key-test"})

for attempt in range(5):
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            print(f"OK: key accepted (HTTP {r.status})")
            sys.exit(0)
    except urllib.error.HTTPError as e:
        if e.code == 429:
            wait = 2 ** attempt
            print(f"rate limited, retrying in {wait}s...")
            time.sleep(wait)
            continue
        if e.code == 403:
            sys.exit("FAIL: HTTP 403 - key invalid or revoked")
        sys.exit(f"FAIL: HTTP {e.code} - {e.reason}")
    except Exception as e:
        sys.exit(f"FAIL: {type(e).__name__} (network problem?)")

sys.exit("INCONCLUSIVE: still rate limited after 5 attempts")
