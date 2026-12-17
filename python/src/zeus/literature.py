"""Adapter for the three-stage R literature workflow and its offline fixture."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
from collections import deque
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from .artifacts import TABLES, digest, schema, write_atomic, write_json, write_table, write_text
from .config import PACKAGE_DIR
from .llm import BudgetExceeded
from .progress import log

R_SOURCE = PACKAGE_DIR / "literature_r" / "v1"
R_V2_SOURCE = R_SOURCE.with_name("v2")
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
        rows.append(dict(paper_id=paper_id, doi=item.get("doi"), local_key=item.get("local_key") or local_keys.get(paper_id),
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
    explanations = result.get("explanations")
    if explanations:
        published = {}
        for role, name in explanations["files"].items():
            private = source / name
            if not private.is_file():
                continue
            if private.suffix == ".csv":
                frame = pd.read_csv(private, dtype=str)
                counts = {"studies", "inc", "dec", "nul", "mix"}
                integer_columns = INTEGER_COLUMNS | counts | {f"{prefix}_{column}" for prefix in ("c", "r")
                                                               for column in counts}
                integers = integer_columns & set(frame)
                flags = BOOLEAN_COLUMNS & set(frame)
                for column in integers:
                    frame[column] = pd.to_numeric(frame[column])
                for column in flags:
                    frame[column] = frame[column].map({"TRUE": True, "FALSE": False})
                spec = schema(strings=" ".join(c for c in frame if c not in integers | flags),
                              integers=" ".join(sorted(integers)), booleans=" ".join(sorted(flags)))
                table = pa.Table.from_pandas(frame, schema=spec, preserve_index=False)
                name = private.with_suffix(".parquet").name
                write_atomic(target / name, lambda output: pq.write_table(table, output))
            else:
                write_text(target / name, private.read_text(encoding="utf-8"))
            published[role] = name
        explanations["files"] = published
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
        v2 = self.backend in {"r-v2", "r-v2-mock"}
        if self.backend != "fixture":
            r_source = R_V2_SOURCE if v2 else R_SOURCE
            shutil.copyfile(r_source / "run_workflow.R", workspace / "run_workflow.R")
            shutil.copytree(r_source / "R", workspace / "R", dirs_exist_ok=True)
            if v2:
                shutil.copyfile(R_SOURCE / "R" / "integration.R", workspace / "R" / "integration.R")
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
        explanations = result.get("explanations", {})
        coding_candidates = papers
        if explanations:
            coded = explanations["n_coded"]
            coding_candidates = explanations["n_candidates"]
        partial = (result.get("skipped_snippets") or result.get("openalex_available") is False
                   or (coded is not None and coded < coding_candidates))
        if partial:
            status = "partial"
        else:
            status = "empty" if papers == 0 else "complete"
        record = dict(evidence_id=evidence_id, fingerprint=fingerprint,
                      scope="study" if idea is None else "idea", status=status,
                      papers=papers, coded=coded, directory=str(target.relative_to(self.run.dir)),
                      idea_id=None if idea is None else idea["idea_id"],
                      revision=None if idea is None else idea["revision"])
        if v2:
            record.update(backend="r-v2", tier="fast", openalex_available=result.get("openalex_available"))
            if explanations:
                record.update(explanation_candidates=explanations["n_candidates"],
                              explanation_selected=explanations["n_selected"])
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
        v2 = self.backend in {"r-v2", "r-v2-mock"}
        mock = self.backend in {"r-mock", "r-v2-mock"}
        env = dict(os.environ, ZEUS_LITERATURE_MOCK="1" if mock else "0",
                   ZEUS_LITERATURE_MAX_CODE=str(self.max_code), ZEUS_LLM_LOG=str(self.llm_log),
                   ZEUS_LLM_ANSWER_LOG=str(self.run.dir / "literature_llm_answers.jsonl"),
                   ZEUS_SEARCH_LOG=str(self.search_log), ZEUS_SEARCH_LIMIT=str(self.max_search_requests),
                   ZEUS_LITERATURE_SCOPE=evidence_id)
        env.update(_literature_provider_env(self.run.models.get("providers", {}), env))
        if v2:
            env.update(ZEUS_LITERATURE_V2="1", LLM_MOCK="1" if mock else "0",
                       LLM_PARALLEL="1", LLM_FALLBACKS="0", LIT_OUTPUT="output",
                       LIT_INPUT="inputs/step1_concept.json", OFFLINE="1" if mock else "0",
                       EXPL_LIMIT=str(self.max_code), FAST_BUDGET_MIN="30", REFRESH_SEARCHES="0")
            for key in ("LLM_LINK", "LLM_KEY_FILE", "LLM_MODEL", "LLM_JSON_MODE"):
                env.pop(key, None)
        if self.run.max_calls is not None:
            env["ZEUS_LLM_LIMIT"] = str(before + max(0, self.run.max_calls - self.run.new_calls))
        try:
            process = subprocess.Popen(
                ["Rscript", "--vanilla", str(workspace / "run_workflow.R"), *map(str, steps),
                 *(["--tier", "fast"] if v2 else [])],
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
            if returncode == 75 or any("ZEUS_BUDGET_EXCEEDED" in line for line in tail):
                message = next((line for line in tail if "ZEUS_BUDGET_EXCEEDED" in line),
                               "Literature request budget exhausted")
                raise BudgetExceeded(message)
            raise RuntimeError("R literature workflow failed:\n" + "\n".join(tail))
