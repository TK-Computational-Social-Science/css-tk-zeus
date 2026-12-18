"""Fetch the data files of the idea-scoring modules that git does not keep.

The `ideas_review` branch kept its data in git: the novelty index, the canonical v2.1 reports,
the older 56-paper reference, the method draft and the call logs of the idea test set. Here only
the code is in git (step 1.3 of docs/integration/08_ROADMAP.md). This script puts the data back
where the code expects it, byte for byte: every file is checked against its SHA-256 in
tools/idea_scoring_data.json, and a file that does not match is not written.

Where the files come from, in this order:
  1. this repository's own git objects, if they hold the commit (after `git fetch origin ideas_review`);
  2. the same commit on GitHub (raw.githubusercontent.com);
  3. --base-url: a data store that serves the same paths (the checksums decide).
Files that are already in place with the right checksum are left alone.

    python tools/fetch_idea_scoring_data.py                  # everything (about 20 MB)
    python tools/fetch_idea_scoring_data.py reports          # one or more groups
    python tools/fetch_idea_scoring_data.py --check          # what is missing or different

Groups: index (16 MB), reports (1.4 MB), legacy, draft, test-set-calls. The tests that read the
reports skip when they are missing.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "tools" / "idea_scoring_data.json"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def from_git(commit: str, path: str) -> bytes | None:
    try:
        r = subprocess.run(["git", "-C", str(ROOT), "cat-file", "blob", f"{commit}:{path}"],
                           capture_output=True)
    except FileNotFoundError:          # no git (a container image): download instead
        return None
    return r.stdout if r.returncode == 0 else None


def from_url(url: str) -> bytes | None:
    try:
        with urllib.request.urlopen(url, timeout=60) as r:
            return r.read()
    except OSError as e:
        print(f"  could not download {url}: {e}", file=sys.stderr)
        return None


def main(argv: list[str] | None = None, manifest: Path = MANIFEST, description: str | None = __doc__) -> int:
    """Fetch the files of a manifest (by default the idea-scoring data; tools/fetch_memory_map_data.py
    and tools/fetch_literature_workflow.py pass their own). A manifest's optional "target" is the folder
    the files go to (default: the repository root)."""
    m = json.loads(manifest.read_text(encoding="utf-8"))
    groups = sorted({f["group"] for f in m["files"]})
    ap = argparse.ArgumentParser(description=description, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("groups", nargs="*", help=f"some of {', '.join(groups)} (default: all)")
    ap.add_argument("--check", action="store_true", help="only report, write nothing")
    ap.add_argument("--base-url", help="a data store with the same paths, instead of GitHub")
    a = ap.parse_args(argv)
    if set(a.groups) - set(groups):
        ap.error(f"unknown group {', '.join(sorted(set(a.groups) - set(groups)))}; choose from {', '.join(groups)}")
    src, want = m["source"], set(a.groups or groups)
    target = ROOT / m.get("target", "")              # where the files go; their paths are the source's
    base = (a.base_url or f"https://raw.githubusercontent.com/{src['repository']}/{src['commit']}").rstrip("/")
    bad = 0
    for f in (f for f in m["files"] if f["group"] in want):
        dest = target / f["path"]
        if dest.exists() and sha256(dest.read_bytes()) == f["sha256"]:
            continue
        state = "different" if dest.exists() else "missing"
        if a.check:
            print(f"{state}: {f['path']}")
            bad += 1
            continue
        data = None if a.base_url else from_git(src["commit"], f["path"])
        if data is None:
            data = from_url(f"{base}/{f['path']}")
        if data is None or len(data) != f["bytes"] or sha256(data) != f["sha256"]:
            print(f"FAILED ({'not found' if data is None else 'wrong checksum'}): {f['path']}", file=sys.stderr)
            bad += 1
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_name(dest.name + ".part")
        tmp.write_bytes(data)
        os.replace(tmp, dest)
        print(f"fetched: {f['path']} ({f['bytes']:,} bytes)")
    n = sum(f["group"] in want for f in m["files"])
    print(f"{n - bad} of {n} files in place ({', '.join(sorted(want))}), commit {src['commit'][:7]}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
