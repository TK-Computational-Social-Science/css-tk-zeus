"""Adapter for the three-stage R literature workflow and its offline fixture.

Backends: `fixture` (synthetic evidence, no R), `provided` (a finished review file, no searches),
and `r` / `r-mock`, which run Levente's workflow with Rscript. The workflow is not vendored here
(docs/integration/08_ROADMAP.md, step 1.8 pins it): set ZEUS_LITERATURE_WORKFLOW to a checkout
that has run_workflow.R and R/.
"""
from __future__ import annotations

import json
import hashlib
import os
import re
import shutil
import subprocess
from collections import deque
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq

from .artifacts import TABLES, digest, schema, write_json, write_table, write_text
from .llm import BudgetExceeded
from .progress import log

WORKFLOW_ENV = "ZEUS_LITERATURE_WORKFLOW"


def workflow_dir() -> Path:
    """The checkout of Levente's R literature workflow named by ZEUS_LITERATURE_WORKFLOW."""
    value = os.environ.get(WORKFLOW_ENV, "").strip()
    path = Path(value).expanduser() if value else None
    if path is None or not (path / "run_workflow.R").is_file():
        raise ValueError(f"the r and r-mock literature backends need {WORKFLOW_ENV}: a checkout of "
                         "Levente's literature workflow with run_workflow.R (see docs/integration, "
                         "step 1.8); or use literature_backend: fixture or provided")
    return path.resolve()


def workflow_files() -> dict[str, Path]:
    """The workflow's R files by relative name (they go into the run's fingerprint)."""
    root = workflow_dir()
    return {str(p.relative_to(root)): p for p in sorted([root / "run_workflow.R", *root.glob("R/*.R")])}
STAGES = {1: "step1_concept", 2: "step2_predictor", 3: "step3_link"}
BIB_ENTRY = re.compile(r"(@\w+\s*\{\s*)([^,\s]+)(\s*,)")
NUMBER_COLUMNS = {"sim_definition", "sim_item", "sim_predictor", "sim_mechanism", "relevance_score", "prescore"}
INTEGER_COLUMNS = {"year", "citations", "n_markers", "n_sources", "cited_by_n_core", "match_score"}
BOOLEAN_COLUMNS = {"causal", "measurement", "review", "names_concept", "null_result", "m_outcome",
                   "m_adjacent", "m_predictor", "m_opposite", "m_mechanism", "m_design"}


@dataclass(frozen=True)
class Evidence:
    directory: Path
    record: dict

    def summary(self, step):
        return (self.directory / STAGES[step] / "report.md").read_text(encoding="utf-8")

    def bibliography_path(self, step):
        return str(self.directory / STAGES[step] / "key_papers.bib")


def concept_input(study):
    return {
        "concept": study["dv_name"], "definition": study["concept_definition"],
        "desired_direction": study["goal"],
        "survey_item": {
            "question": study["survey_question"],
            "response_options": [{"label": label, "score": i}
                                 for i, label in enumerate(study["response_options"], 1)],
        },
    }


def _line_count(path):
    if not path.exists():
        return 0
    with path.open(encoding="utf-8") as handle:
        return sum(1 for _ in handle)


def _literature_provider_env(providers, env):
    endpoint = env.get("ZEUS_LITERATURE_BASE_URL", "").rstrip("/").removesuffix("/chat/completions")
    if not endpoint:
        return {}
    for provider in providers.values():
        base = provider.get("base_url") or env.get(provider.get("base_url_env", ""), "")
        if base.rstrip("/") == endpoint:
            return {
                "ZEUS_LITERATURE_AUTH_HEADER": provider.get("auth_header", "Authorization"),
                "ZEUS_LITERATURE_AUTH_PREFIX": provider.get("auth_prefix", "Bearer "),
                "ZEUS_LITERATURE_PROVIDER_HEADERS": json.dumps(provider.get("headers") or {}),
            }
    return {}


def _paper_table(path, target):
    # CSVs are private to the upstream R runner. Preserve IDs and empty strings
    # until assigning field types rather than relying on CSV inference.
    if path.exists():
        frame = pd.read_csv(path, dtype=str, keep_default_na=False, na_values=["NA", ""])
    else:
        raise FileNotFoundError(path)
    if "paperId" not in frame:
        raise ValueError(f"{path.name}: missing paperId")
    integer = INTEGER_COLUMNS & set(frame)
    number = NUMBER_COLUMNS & set(frame)
    if "relevance" in frame and path.name == "all_papers.csv":
        number.add("relevance")
    boolean = BOOLEAN_COLUMNS & set(frame)
    for col in integer | number:
        frame[col] = pd.to_numeric(frame[col])
    for col in boolean:
        frame[col] = frame[col].map({"TRUE": True, "FALSE": False, "True": True, "False": False})
    spec = schema(strings=" ".join(c for c in frame if c not in integer | number | boolean),
                  integers=" ".join(sorted(integer)), numbers=" ".join(sorted(number)),
                  booleans=" ".join(sorted(boolean)), required="paperId")
    write_table(target, frame, spec, ("paperId",))
    return frame


def _publish_step(source, target, step):
    target.mkdir(parents=True, exist_ok=True)
    result = json.loads((source / "result.json").read_text())
    # Keep the source result usable by the R runner and the public result directed at Parquet.
    local_keys = {}
    for field in ("papers", "studies", "candidates"):
        if field in result["files"]:
            csv_path = Path(result["files"][field])
            parquet = csv_path.with_suffix(".parquet")
            papers = _paper_table(source / csv_path, target / parquet)
            result["files"][field] = parquet.name
            if field == "studies":
                local_keys = papers.set_index("paperId")["key"].to_dict()

    bib_by_key, rows = {}, []
    citations = json.loads((source / "citation_sources.json").read_text())
    for item in citations:
        paper_id, bibtex = item["paper_id"], item.get("bibtex") or ""
        match = BIB_ENTRY.search(bibtex)
        key = "zeus_" + digest(["semantic_scholar", paper_id])[:20] if match else None
        if key:
            bib_by_key[key] = bibtex[:match.start(2)] + key + bibtex[match.end(2):]
        rows.append(dict(paper_id=paper_id, doi=item.get("doi"), local_key=local_keys.get(paper_id),
                         bib_key=key, status="resolved" if key else "missing"))
    spec, keys = TABLES["citations"]
    write_table(target / "citations.parquet", pd.DataFrame(rows), spec, keys)
    replacements = {f"[paperId:{row['paper_id']}]": f"[{row['bib_key']}]" if row["bib_key"]
                    else "[bibliography unavailable]" for row in rows}
    replacements.update({f"[{row['local_key']}]": f"[{row['bib_key']}]" if row["bib_key"]
                         else "[bibliography unavailable]" for row in rows if row["local_key"]})
    report = (source / "report.md").read_text(encoding="utf-8")
    if replacements:
        rx = re.compile("|".join(map(re.escape, replacements)))
        report = rx.sub(lambda m: replacements[m.group()], report)
    write_text(target / "report.md", report)
    write_text(target / "key_papers.bib", "\n\n".join(bib_by_key.values()) + "\n")
    write_json(target / "bibliography.json", bib_by_key)
    write_json(target / "result.json", result)
    for name in ("generated.json", "coded_papers.json", "synthesis.json", "search_meta.json"):
        if (source / name).exists():
            write_text(target / name, (source / name).read_text(encoding="utf-8"))
    return result


def _restore_concept(evidence, target):
    directory = evidence.directory / STAGES[1]
    result = json.loads((directory / "result.json").read_text())
    parquet = directory / result["files"]["papers"]
    result["files"]["papers"] = parquet.with_suffix(".csv").name
    target.mkdir(parents=True, exist_ok=True)
    pq.read_table(parquet).to_pandas().to_csv(target / result["files"]["papers"], index=False)
    write_json(target / "result.json", result)


def _recorded_fixture(workspace, steps, study, idea, max_code):
    """Emit the R result shape using known synthetic evidence, with no external calls."""
    for step in steps:
        target = workspace / "output" / STAGES[step]
        target.mkdir(parents=True, exist_ok=True)
        paper_id = f"{step:040d}"
        subject = study["dv_name"] if step == 1 else idea["mechanism"]
        paper = pd.DataFrame([{"paperId": paper_id, "title": f"Mock evidence for {subject}",
                               "year": 2024, "citations": 1, "doi": None}])
        if step == 3:
            paper.to_csv(target / "candidates.csv", index=False)
            paper.assign(key="S1", relevance="direct").to_csv(target / "coded_studies.csv", index=False)
            result = dict(n_candidates=1, n_coded=min(1, max_code), n_relevant=1,
                          files={"candidates": "candidates.csv", "studies": "coded_studies.csv"})
        else:
            paper.to_csv(target / "all_papers.csv", index=False)
            result = dict(n_papers=1, files={"papers": "all_papers.csv"})
        if step == 1:
            result.update(inputs=concept_input(study), names_all=[study["dv_name"]])
        write_json(target / "result.json", result)
        write_text(target / "report.md", f"# Mock {STAGES[step]}\n\nFixture for {subject}. [paperId:{paper_id}]\n")
        write_json(target / "citation_sources.json", [
            dict(paper_id=paper_id, bibtex=f"@article{{fixture{step}, title={{Mock evidence {step}}}, year={{2024}}}}")
        ])


class Literature:
    def __init__(self, run, *, backend, max_search_requests, max_code, fingerprint,
                 source=None, source_url=None, source_revision=None):
        self.run = run
        self.backend = backend
        self.max_search_requests = max_search_requests
        self.max_code = max_code
        self.fingerprint = fingerprint
        self.source = Path(source) if source else None
        self.source_url = source_url
        self.source_revision = source_revision
        self.llm_log = run.dir / "literature_llm_requests.jsonl"
        self.search_log = run.dir / "literature_search_requests.jsonl"

    def review(self, *, concept=None, idea=None):
        steps = (1,) if idea is None else (2, 3)
        scope = "concept" if idea is None else f"idea {idea['idea_id']}"
        log(f"[literature] Starting {scope} (steps {', '.join(map(str, steps))})")
        basis = [self.fingerprint, self.backend, self.run.study, self.max_code]
        if idea is not None:
            basis.extend([concept.record["fingerprint"], idea])
        fingerprint = digest(basis)
        evidence_id = ("concept-" if idea is None else "idea-") + fingerprint[:20]
        target = self.run.dir / "evidence" / evidence_id
        marker = target / "manifest.json"
        if marker.exists():
            log(f"[literature] Reusing {target}")
            return Evidence(target, json.loads(marker.read_text()))

        if self.backend == "provided":
            return self._provided(target, fingerprint, evidence_id, idea)

        workspace = self.run.dir / ".literature-work" / evidence_id
        inputs = workspace / "inputs"
        inputs.mkdir(parents=True, exist_ok=True)
        if self.backend != "fixture":
            for name, path in workflow_files().items():
                (workspace / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, workspace / name)
        if idea is None:
            write_json(inputs / "step1_concept.json", concept_input(self.run.study))
        else:
            _restore_concept(concept, workspace / "output" / STAGES[1])
            write_json(inputs / "step2_mechanism.json", {"mechanism": idea["mechanism"]})
        if self.backend == "fixture":
            _recorded_fixture(workspace, steps, self.run.study, idea, self.max_code)
        else:
            remaining = [step for step in steps
                         if not (workspace / "output" / STAGES[step] / "result.json").exists()]
            if remaining:
                self._run_r(workspace, remaining, evidence_id)

        for step in steps:
            log(f"[literature] Publishing {scope}: {STAGES[step]}")
            result = _publish_step(workspace / "output" / STAGES[step], target / STAGES[step], step)
            for path in sorted((target / STAGES[step]).rglob('*')):
                if path.is_file():
                    log(f"[file] {path}")
        papers = result.get("n_candidates", result.get("n_papers"))
        coded = result.get("n_coded")
        if result.get("skipped_snippets") or (coded is not None and coded < papers):
            status = "partial"
        else:
            status = "empty" if papers == 0 else "complete"
        record = dict(evidence_id=evidence_id, fingerprint=fingerprint,
                      scope="study" if idea is None else "idea", status=status,
                      papers=papers, coded=coded, directory=str(target.relative_to(self.run.dir)),
                      idea_id=None if idea is None else idea["idea_id"],
                      revision=None if idea is None else idea["revision"])
        write_json(marker, record)
        log(f"[file] {marker}")
        log(f"[literature] Finished {scope}: {status}")
        shutil.rmtree(workspace)
        return Evidence(target, record)

    def _provided(self, target, fingerprint, evidence_id, idea):
        """Publish shared background without implying idea-specific searches occurred."""
        source_text = self.source.read_text(encoding="utf-8")
        if not source_text.strip():
            raise ValueError("provided literature source is empty")
        source_hash = hashlib.sha256(source_text.encode("utf-8")).hexdigest()
        disclaimer = ("Provided shared background; no idea-specific search or verification was performed. "
                      "The source may be an unchecked draft. Treat its claims and references as unverified.\n\n")
        steps = (1,) if idea is None else (2, 3)
        for step in steps:
            folder = target / STAGES[step]
            folder.mkdir(parents=True, exist_ok=True)
            bib = ""
            if step == 1:
                body, separator, refs = source_text.partition("\n## References\n")
                references = [part.strip().replace("\n", " ") for part in refs.split("\n\n") if part.strip()]
                mapping = []
                for index, reference in enumerate(references, 1):
                    key = f"provided_{index:03d}"
                    mapping.append(f"- [{key}] {reference}")
                    escaped = re.sub(r"([\\{}%&#_$])", r"\\\1", reference)
                    bib += f"@misc{{{key},\n  note = {{{escaped}}}\n}}\n\n"
                summary = disclaimer + body + ("\n\n## Unverified source references and citation keys\n\n"
                                                + "\n".join(mapping) if separator else "")
                write_text(folder / "source.md", source_text)
            else:
                summary = disclaimer + ("No predictor-specific literature was supplied.\n" if step == 2
                                        else "No predictor–outcome link literature was supplied.\n")
            write_text(folder / "report.md", summary)
            write_text(folder / "key_papers.bib", bib)
            for path in sorted(folder.iterdir()):
                log(f"[file] {path}")
        record = dict(evidence_id=evidence_id, fingerprint=fingerprint,
                      scope="study" if idea is None else "idea", status="partial", papers=0, coded=None,
                      directory=str(target.relative_to(self.run.dir)),
                      idea_id=None if idea is None else idea["idea_id"],
                      revision=None if idea is None else idea["revision"],
                      source_type="provided_shared_background", source_sha256=source_hash,
                      source_url=self.source_url, source_revision=self.source_revision,
                      coverage_note="No searches or idea-specific evidence; paper count records retrieved papers only.")
        write_json(target / "manifest.json", record)
        log(f"[file] {target / 'manifest.json'}")
        log("[literature] Provided shared background; no literature API calls")
        return Evidence(target, record)

    def _run_r(self, workspace, steps, evidence_id):
        before = _line_count(self.llm_log)
        env = dict(os.environ, ZEUS_LITERATURE_MOCK="1" if self.backend == "r-mock" else "0",
                   ZEUS_LITERATURE_MAX_CODE=str(self.max_code), ZEUS_LLM_LOG=str(self.llm_log),
                   ZEUS_LLM_ANSWER_LOG=str(self.run.dir / "literature_llm_answers.jsonl"),
                   ZEUS_SEARCH_LOG=str(self.search_log), ZEUS_SEARCH_LIMIT=str(self.max_search_requests),
                   ZEUS_LITERATURE_SCOPE=evidence_id)
        env.update(_literature_provider_env(self.run.models.get("providers", {}), env))
        if self.run.max_calls is not None:
            env["ZEUS_LLM_LIMIT"] = str(before + max(0, self.run.max_calls - self.run.new_calls))
        try:
            process = subprocess.Popen(
                ["Rscript", str(workspace / "run_workflow.R"), *map(str, steps)],
                cwd=workspace, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, bufsize=1,
            )
            tail = deque(maxlen=15)
            assert process.stdout is not None
            with process.stdout:
                for line in process.stdout:
                    tail.append(line.rstrip())
                    log(f"[literature R] {line.rstrip()}")
            returncode = process.wait()
        finally:
            self.run.new_calls += _line_count(self.llm_log) - before
        if returncode:
            if any("ZEUS_BUDGET_EXCEEDED" in line for line in tail):
                message = next(line for line in tail if "ZEUS_BUDGET_EXCEEDED" in line)
                raise BudgetExceeded(message)
            raise RuntimeError("R literature workflow failed:\n" + "\n".join(tail))
