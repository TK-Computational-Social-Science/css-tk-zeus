"""Write the module fixtures in fixtures/ with the mock models (step 1.10 of docs/integration/08_ROADMAP.md).

One fixture per module that can run offline: a small run folder made by the real code with mock
models (no network, no key). contracts/fixtures.yaml says which contract is checked on which
fixture; python/tests/test_contracts.py and the CI job `contracts` check them, and the CI job
`mock-e2e` makes fresh ones and checks those too.

    python tools/make_fixtures.py                 # rewrite fixtures/ (commit the result)
    python tools/make_fixtures.py --out /tmp/fx   # somewhere else (CI: fresh fixtures)

The mock answers depend only on the prompt, so a rerun on unchanged code gives the same tables (time
stamps, durations and the run folder's absolute path aside).
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STUDY = ROOT / "examples" / "affective_polarization" / "study.yaml"
POPULATION = ROOT / "examples" / "population_synthetic_us.csv"
LITERATURE = ROOT / "literature_review_affective_polarization.md"
MODELS = ROOT / "models.yaml"


def run_zeus_fixture(out: Path) -> None:
    """The CSV pipeline (run_zeus) from the study to the analysis, with the idea grader, the registered
    reports and a citation prediction for a stand-in paper."""
    import zeus
    from zeus.citation_predictor import predict_run_citations
    from zeus.steps import run_literature_review_dependent_variable
    run = zeus.start_run(STUDY, root=out, run_id="run_zeus", models=str(MODELS), literature=LITERATURE)
    zeus.run_zeus(STUDY, POPULATION, ["mock-a", "mock-b"], ["mock-b", "mock-c"], ["mock-c"], run_dir=run.dir,
                  n_ideas=2, review_replicates=2, iterate_attempts=1, top_k=1, n_per_idea=2, n_personas=8,
                  models=str(MODELS), idea_grader="mock")
    run = zeus.open_run(run.dir, str(MODELS))
    run_literature_review_dependent_variable(run)
    accepted = run.read("design.csv")["idea_id"].dropna().unique().tolist()
    zeus.generate_reports(run, model="mock-a", ideas=accepted)
    run.path("report.md").write_text(
        "# A stand-in paper (fixture)\n\nMock text for the citation predictor's contract check; no findings.\n"
        + "We report a survey experiment on affective polarization. " * 40 + "\n", encoding="utf-8")
    predict_run_citations(run, model="mock")


def zeus_run_fixture(out: Path) -> None:
    """The unified runner (zeus-run) in mock mode from the study to the analysis."""
    from zeus.unified import run_unified
    run_unified(root=out, run_id="zeus_run", n_ideas=1, iteration_rounds=0, top_k=1, n_per_idea=2,
                pair_bootstrap=0, max_calls=400, population=str(POPULATION), n_personas=8, room_pilot=4,
                env_file=str(out / "no.env"))


def memory_map_fixture(out: Path) -> None:
    """The literature review from a map (no model: the evidence digest), on the 34-row map excerpt."""
    from zeus.map_review import literature_review
    folder = out / "memory_map"
    shutil.copytree(ROOT / "examples" / "literature_review" / "map_excerpt",
                    folder / "memory_maps" / "map_excerpt", dirs_exist_ok=True)
    literature_review(study=str(STUDY), memory_map=folder / "memory_maps", out_dir=folder)


def pairwise_bt_fixture(out: Path) -> None:
    """Yujin's Bradley-Terry check with simulated judges (no model)."""
    folder = out / "pairwise_bt"
    work = out / "pairwise_bt_work"
    ideas = Path("tests") / "idea_test_set" / "affective_polarization" / "ideas.md"
    subprocess.run([sys.executable, "-m", "zeus.idea_scoring.pairwise.bt_ideas_md", str(ROOT), "--sim",
                    "--ideas", str(ROOT / ideas),
                    "--out", str(work)], check=True, cwd=ROOT, stdout=subprocess.DEVNULL)
    sim = Path(f"{work}_sim")                    # --sim writes <out>_sim/: the key, and one folder per judge set
    (results,) = sim.glob("judges_*")
    (folder / ideas).parent.mkdir(parents=True)
    shutil.copyfile(ROOT / ideas, folder / ideas)       # the input, at the path the contract names
    shutil.move(str(sim / "items_with_answer_key.csv"), folder / "items_with_answer_key.csv")
    shutil.move(str(results), folder / "results")
    shutil.rmtree(sim)
    shutil.rmtree(work, ignore_errors=True)


def _relative_paths(folder: Path, out: Path) -> None:
    """No machine's absolute paths in a fixture: <repo> and <fixtures> stand for them."""
    for path in folder.rglob("*"):
        if path.is_file() and path.suffix in {".json", ".yaml", ".md", ".jsonl", ".csv", ".tex"}:
            text = path.read_text(encoding="utf-8")
            new = text.replace(str(out), "<fixtures>").replace(str(ROOT), "<repo>")
            if new != text:
                path.write_text(new, encoding="utf-8")


FIXTURES = {"run_zeus": run_zeus_fixture, "zeus_run": zeus_run_fixture,
            "memory_map": memory_map_fixture, "pairwise_bt": pairwise_bt_fixture}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*", help=f"some of {', '.join(FIXTURES)} (default: all)")
    ap.add_argument("--out", type=Path, default=ROOT / "fixtures")
    a = ap.parse_args(argv)
    unknown = set(a.names) - set(FIXTURES)
    if unknown:
        ap.error(f"unknown fixture {', '.join(sorted(unknown))}")
    a.out.mkdir(parents=True, exist_ok=True)
    for name in a.names or FIXTURES:
        target = a.out / name
        if target.exists():
            shutil.rmtree(target)
        FIXTURES[name](a.out.resolve())
        _relative_paths(target, a.out.resolve())
        print(f"fixture: {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
