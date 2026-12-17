"""Pin another commit of Levente's literature workflow: rewrite tools/literature_workflow.json.

    git fetch origin levente/lit-review-v2
    python tools/pin_literature_workflow.py origin/levente/lit-review-v2    # or a commit id

Lists every file of the commit with its size and SHA-256, in four groups (code, inputs, docs, tests),
leaving out the example runs (a large password-protected zip). Then run
`python tools/fetch_literature_workflow.py` and the tests, and commit the manifest: a new pin is a
change of Zeus's code (the workflow's files go into the fingerprint of every zeus-run run).
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "tools" / "literature_workflow.json"
LEFT_OUT = ("examples/example_runs",)


def group(path: str) -> str | None:
    if path.startswith(LEFT_OUT):
        return None
    if path in ("run_workflow.R", "check_setup.R") or path.startswith("R/"):
        return "code"
    if path.startswith("inputs/"):
        return "inputs"
    if path.startswith("tests/") or path == "test_key.py":
        return "tests"
    return "docs"


def git(*args) -> bytes:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, check=True).stdout


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    commit = git("rev-parse", "--verify", argv[0] + "^{commit}").decode().strip()
    m = json.loads(MANIFEST.read_text(encoding="utf-8"))
    files = []
    for path in git("ls-tree", "-r", "--name-only", commit).decode().split("\n"):
        if path and group(path):
            data = git("cat-file", "blob", f"{commit}:{path}")
            files.append({"path": path, "group": group(path), "bytes": len(data),
                          "sha256": hashlib.sha256(data).hexdigest()})
    m["source"]["commit"], m["files"] = commit, files
    MANIFEST.write_text(json.dumps(m, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"pinned {commit[:7]}: {len(files)} files -> {MANIFEST.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
