"""Copy prompts/ and models.yaml into the R and Python packages (run after editing them).

    python tools/sync_prompts.py          # copy
    python tools/sync_prompts.py --check  # exit 1 if a copy differs (used by the tests)
"""
import filecmp
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGETS = [ROOT / "python" / "src" / "zeus", ROOT / "r" / "inst"]


def main() -> int:
    check = "--check" in sys.argv
    files = [(p, Path("prompts") / p.name) for p in sorted((ROOT / "prompts").glob("*.txt"))]
    files.append((ROOT / "models.yaml", Path("models.yaml")))
    bad = []
    for t in TARGETS:
        mine = [(s, r) for s, r in files if not (t.parent.name == "r" and s.name.startswith("literature_"))]
        for src, rel in mine:                    # the literature review is Python only: its prompts are not copied to R
            dst = t / rel
            if check:
                if not dst.exists() or not filecmp.cmp(src, dst, shallow=False):
                    bad.append(str(dst.relative_to(ROOT)))
            else:
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, dst)
        if check and (t / "prompts").exists():
            extra = {p.name for p in (t / "prompts").glob("*.txt")} - {s.name for s, _ in mine}
            bad += [str((t / "prompts" / e).relative_to(ROOT)) for e in extra]
    if bad:
        print("out of sync (run python tools/sync_prompts.py):\n  " + "\n  ".join(bad))
        return 1
    print("prompts and models.yaml in sync" if check else "copied prompts and models.yaml")
    return 0


if __name__ == "__main__":
    sys.exit(main())
