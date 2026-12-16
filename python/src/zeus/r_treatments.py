"""Use the R treatment functions with the unified runner's model client and artifacts."""

import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

from .artifacts import write_json
from .config import LITERATURE_FILE, PACKAGE_DIR
from .llm import chat_many


R_DIR = PACKAGE_DIR.parents[2] / "r"
R_FILES = ("unified_treatments.R", "R/config.R", "R/parsing.R", "R/run.R", "R/steps.R")


def run_r_treatments(run, config, selected):
    with TemporaryDirectory(prefix="zeus-treatments-") as directory:
        work = Path(directory)
        run.read("ideas").to_csv(work / "ideas.csv", index=False)
        write_json(work / "input.json", {
            "study": run.study,
            "prompts_dir": str(run.prompts_dir or PACKAGE_DIR / "prompts"),
            "literature_review": run.path(LITERATURE_FILE).read_text(encoding="utf-8"),
            "model": config["generators"][0],
            "reviewers": config["reviewers"],
            "replicates": config["review_replicates"],
            "ideas": selected,
            "n_per_idea": config["n_per_idea"],
            "placebo": config["placebo"],
        })
        command = ["Rscript", "--vanilla", str(R_DIR / R_FILES[0]), str(R_DIR), directory]
        with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              text=True, encoding="utf-8") as process:
            try:
                for line in process.stdout:
                    request = json.loads(line)
                    records = chat_many(run, request["jobs"], raise_if_all_failed=request["raise_if_all_failed"])
                    reply = [{key: row.get(key) for key in ("call_id", "status", "output", "json_valid")}
                             for row in records]
                    process.stdin.write(json.dumps(reply, ensure_ascii=False) + "\n")
                    process.stdin.flush()
            except BaseException:
                process.kill()
                raise
            if process.wait():
                raise RuntimeError("R treatment stage failed")

        # R keeps its CSVs private. Publish the compatible tables with their existing schemas.
        for source, target in (
            ("treatments", "treatments"),
            ("treatment_ethics_reviews", "treatment_reviews"),
            ("treatment_reviews", "treatment_pairwise_judgments"),
            ("treatment_ranking", "treatment_ranking"),
            ("design", "design"),
        ):
            path = work / f"{source}.csv"
            if not path.is_file():
                continue
            frame = pd.read_csv(path, keep_default_na=False, na_values=[""],
                                dtype={"call_id": str, "text": str})
            if "text" in frame:
                frame["text"] = frame["text"].fillna("")
            run.write(target, frame)
