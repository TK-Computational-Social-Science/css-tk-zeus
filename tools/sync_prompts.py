"""Copy prompts/, models.yaml and the topic study files into the R and Python packages (run after editing them).

    python tools/sync_prompts.py          # copy
    python tools/sync_prompts.py --check  # exit 1 if a copy differs (used by the tests)
"""
import filecmp
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGETS = [ROOT / "python" / "src" / "zeus", ROOT / "r" / "inst"]
# The topics a run can start from by name; the same list as TOPICS in python/src/zeus/config.py
# and r/R/config.R. examples/<topic>/ is copied to studies/<topic>/ in each package.
TOPICS = ["phoneless_schools", "affective_polarization", "prejudice_immigrants"]


def main() -> int:
    check = "--check" in sys.argv
    files = [(p, Path("prompts") / p.name) for p in sorted((ROOT / "prompts").glob("*.txt"))]
    files.append((ROOT / "models.yaml", Path("models.yaml")))
    for topic in TOPICS:
        for name in ["study.yaml", "literature_review.md"]:
            src = ROOT / "examples" / topic / name
            if src.exists():
                files.append((src, Path("studies") / topic / name))
    bundled_review = (ROOT / "literature_review_affective_polarization.md",
                      Path("studies/affective_polarization/literature_review_dependent_variable.md"))
    bad = []
    for t in TARGETS:
        target_files = [*files, bundled_review] if t == TARGETS[0] else files
        for src, rel in target_files:
            dst = t / rel
            if check:
                if not dst.exists() or not filecmp.cmp(src, dst, shallow=False):
                    bad.append(str(dst.relative_to(ROOT)))
            else:
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, dst)
        if check and (t / "prompts").exists():
            extra = {p.name for p in (t / "prompts").glob("*.txt")} - {s.name for s, _ in files}
            bad += [str((t / "prompts" / e).relative_to(ROOT)) for e in extra]
    if bad:
        print("out of sync (run python tools/sync_prompts.py):\n  " + "\n  ".join(bad))
        return 1
    print("prompts and models.yaml in sync" if check else "copied prompts and models.yaml")
    return 0


if __name__ == "__main__":
    sys.exit(main())
