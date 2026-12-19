"""Adapter for the literature workflow and its offline fixture.

Backends: `fixture` (synthetic evidence, no R), `provided` (a finished review file, no searches),
`python` / `python-mock`, which run the Python port of Levente's seven-step workflow (zeus.litreview)
in this process, and `r` / `r-mock`, which run Levente's workflow with Rscript. The workflow keeps its own history on
`levente/lit-review-v2` (decision D5); Zeus pins one commit of it in tools/literature_workflow.json
(step 1.8 of docs/integration/08_ROADMAP.md). `python tools/fetch_literature_workflow.py` restores that
commit into modules/literature_workflow/, which is used unless ZEUS_LITERATURE_WORKFLOW names another
checkout (for example Levente's own, with its keys).

Two interfaces of the workflow are spoken:
- v2 (the pinned one): run_workflow.R takes `--tier fast|middle|slow`, keys are files in its folder
  (.key for Semantic Scholar, .env with link= and key= for the language model, .openalex_key,
  .core_key, llm_endpoints.json), LLM_MOCK=1 gives mock model answers, and LLM_LINK, LLM_KEY_FILE,
  LLM_MODEL choose an endpoint for one run. It keeps no log of its model calls, so they do not count
  towards max_calls.
- v1 (Ricsi's fork of the first workflow): the ZEUS_LITERATURE_* and ZEUS_LLM_* variables, with a
  log and a budget of model calls.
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
REPO_ROOT = Path(__file__).resolve().parents[3]          # in a clone: the repository; installed: unused
PINNED_DIR = REPO_ROOT / "modules" / "literature_workflow"
PIN_MANIFEST = REPO_ROOT / "tools" / "literature_workflow.json"
TIERS = ("fast", "middle", "slow")
# Files of the workflow's own folder that hold keys or endpoints (v2). They are copied into the
# work folder for the run and deleted from it afterwards; they never reach the evidence.
SECRET_FILES = (".key", ".env", ".anthropic_key", ".core_key", ".openalex_key", "llm_endpoints.json")
# Keys from Zeus's .env, written to the v2 key file of the same service when the workflow has none.
KEY_FROM_ENV = {".key": "S2_API_KEY", ".openalex_key": "OPENALEX_API_KEY", ".core_key": "CORE_API_KEY"}
LLM_KEY_FILE = ".zeus_llm_key"


def workflow_dir() -> Path:
    """The checkout of Levente's R literature workflow: ZEUS_LITERATURE_WORKFLOW, else the pinned
    commit restored by tools/fetch_literature_workflow.py."""
    value = os.environ.get(WORKFLOW_ENV, "").strip()
    path = Path(value).expanduser() if value else PINNED_DIR
    if not (path / "run_workflow.R").is_file():
        raise ValueError(f"the r and r-mock literature backends need Levente's literature workflow: run "
                         f"python tools/fetch_literature_workflow.py (the pinned commit), or set {WORKFLOW_ENV} "
                         "to a checkout with run_workflow.R; or use literature_backend: fixture or provided")
    return path.resolve()


def workflow_files() -> dict[str, Path]:
    """The workflow's R files by relative name (they go into the run's fingerprint)."""
    root = workflow_dir()
    return {str(p.relative_to(root)): p for p in sorted([root / "run_workflow.R", *root.glob("R/*.R")])}


def workflow_interface(root: Path) -> str:
    """"v2" for Levente's workflow v2 (run_workflow.R takes --tier), else "v1"."""
    return "v2" if "--tier" in (root / "run_workflow.R").read_text(encoding="utf-8") else "v1"


def workflow_revision(root: Path) -> str | None:
    """The commit of the workflow that runs: the pin for the restored folder, else the checkout's HEAD."""
    if root == PINNED_DIR.resolve() and PIN_MANIFEST.is_file():
        return json.loads(PIN_MANIFEST.read_text(encoding="utf-8"))["source"]["commit"]
    r = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


STAGES = {1: "step1_concept", 2: "step2_predictor", 3: "step3_link"}
# The Python port (zeus.litreview) writes the seven-step folders; Zeus publishes them under STAGES. Zeus's
# stage 1 is workflow steps 1-3, stage 2 steps 4-6, stage 3 step 7.
PYTHON_BACKENDS = ("python", "python-mock")
PY_STAGES = {1: "outcome", 2: "predictor", 3: "link"}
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
            if field == "studies" and "key" in papers:
                local_keys = papers.set_index("paperId")["key"].to_dict()

    bib_by_key, rows = {}, []
    if (source / "citation_sources.json").exists():          # v1: BibTeX per paper id
        citations = json.loads((source / "citation_sources.json").read_text())
    else:                                                    # v2: key_papers.bib only (see _bib_citations)
        citations = _bib_citations(source / "key_papers.bib")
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
    _keep_workflow_files(source, target)
    return result


def _bib_citations(path):
    """Citation sources from a BibTeX file without paper ids (workflow v2, whose reports cite papers in
    prose). Each entry is one source; its own key stands in for the paper id (`bib:<key>`)."""
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    starts = [m.start() for m in re.finditer(r"(?m)^\s*@\w+\s*\{", text)]
    out = []
    for begin, end in zip(starts, starts[1:] + [len(text)]):
        entry = text[begin:end].strip()
        match = BIB_ENTRY.search(entry)
        if match:
            doi = re.search(r"(?i)\bdoi\s*=\s*[{\"]([^}\"]+)", entry)
            out.append(dict(paper_id="bib:" + match.group(2), bibtex=entry, doi=doi.group(1) if doi else None))
    return out


# What the workflow writes besides the files published above (v2: codings, codebook, explanation
# tables, saved searches, logs). They are kept with the evidence in workflow_files/, so that step 3 can
# be run again from step 1's folder and a reader can check the codings. Run folders hold no CSV (typed
# Parquet only): a CSV is kept as <name>.csv.parquet with every column as text, and turned back into a
# CSV when it is restored. Downloaded full texts are not kept.
KEPT = "workflow_files"
SKIP_SUFFIXES = (".pdf", ".part")


def _keep_workflow_files(source, target):
    for path in sorted(source.rglob("*")):
        rel = path.relative_to(source)
        if (not path.is_file() or rel.parts[0] == "fulltext" or path.suffix in SKIP_SUFFIXES
                or path.name in SECRET_FILES):
            continue
        dest = target / KEPT / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        if path.suffix == ".csv":
            frame = pd.read_csv(path, dtype=str, keep_default_na=False)
            frame.to_parquet(dest.with_name(dest.name + ".parquet"), index=False)
        else:
            shutil.copyfile(path, dest)


def _restore_workflow_files(kept, target):
    for path in sorted(kept.rglob("*")):
        if not path.is_file():
            continue
        dest = target / path.relative_to(kept)
        dest.parent.mkdir(parents=True, exist_ok=True)
        if path.name.endswith(".csv.parquet"):
            pd.read_parquet(path).to_csv(dest.with_name(path.name.removesuffix(".parquet")), index=False)
        else:
            shutil.copyfile(path, dest)


def _restore_concept(evidence, target):
    directory = evidence.directory / STAGES[1]
    if (directory / KEPT / "result.json").exists():          # the workflow's own files were kept
        _restore_workflow_files(directory / KEPT, target)
        return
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
                 source=None, source_url=None, source_revision=None, tier="fast", memory_map=None):
        if tier not in TIERS:
            raise ValueError(f"literature_tier must be one of {', '.join(TIERS)}")
        self.run = run
        self.tier = tier
        self.backend = backend
        self.max_search_requests = max_search_requests
        self.max_code = max_code
        self.fingerprint = fingerprint
        self.source = Path(source) if source else None
        self.source_url = source_url
        self.source_revision = source_revision
        self.memory_map = Path(memory_map) if memory_map else None     # python backends: the MemoryWiki to update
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
        revision = None
        if self.backend not in ("fixture", *PYTHON_BACKENDS):
            revision = workflow_revision(workflow_dir())
            for name, path in workflow_files().items():
                (workspace / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, workspace / name)
        python = self.backend in PYTHON_BACKENDS
        folders = PY_STAGES if python else STAGES
        if idea is None:
            write_json(inputs / ("outcome.json" if python else "step1_concept.json"), concept_input(self.run.study))
        else:
            _restore_concept(concept, workspace / "output" / folders[1])
            write_json(inputs / ("mechanism.json" if python else "step2_mechanism.json"), {"mechanism": idea["mechanism"]})
        if self.backend == "fixture":
            _recorded_fixture(workspace, steps, self.run.study, idea, self.max_code)
        else:
            remaining = [step for step in steps
                         if not (workspace / "output" / folders[step] / "result.json").exists()]
            if remaining and python:
                self._run_python(workspace, remaining, idea)
            elif remaining:
                self._run_r(workspace, remaining, evidence_id)

        for step in steps:
            log(f"[literature] Publishing {scope}: {STAGES[step]}")
            result = _publish_step(workspace / "output" / folders[step], target / STAGES[step], step)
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
        if python:
            from .litreview import SOURCE_COMMIT, VERSION
            record.update(workflow_revision=f"zeus.litreview {VERSION} (port of {SOURCE_COMMIT})", tier=self.tier)
            memory = workspace / "output" / folders[steps[-1]] / "memory" / "result.json"
            if memory.exists():
                record["memory"] = json.loads(memory.read_text(encoding="utf-8"))["stages"]
        elif self.backend != "fixture":
            record.update(workflow_revision=revision, tier=self.tier)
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

    def _run_python(self, workspace, steps, idea):
        """The Python port of the workflow, in this process: Zeus stage 1 = steps 1-3, stage 2 = steps 4-6, stage 3 = step 7.
        Every model call is logged to literature_llm_requests.jsonl and counted. With memory_map set, the MemoryWiki
        review (HyDE, supporting/opposing queries, expansion, wiki) follows on the same subject (zeus.litreview.memory)."""
        from . import trace
        from .litreview import workflow as lr
        wanted = {1: ["1", "2", "3"], 2: ["4", "5", "6"], 3: ["7"]}
        flow_steps = [x for st in steps for x in wanted[st]]
        out = workspace / "output"
        saved = {k: os.environ.get(k) for k in ("LLM_MOCK", "LIT_OUTPUT")}
        before = _line_count(self.llm_log)
        try:
            os.environ["LLM_MOCK"] = "1" if self.backend == "python-mock" else os.environ.get("LLM_MOCK", "0")
            if self.run.max_calls is not None:
                log("[literature] the python workflow logs its model calls (literature_llm_requests.jsonl) but has no budget: "
                    "they count towards max_calls only after the run")
            with trace.tool(self.run, "literature_workflow", backend=self.backend, steps=",".join(flow_steps), tier=self.tier,
                            reads=["study"] if idea is None else [f"idea:{idea['idea_id']}"]):
                code = lr.main([*flow_steps, "--tier", self.tier, "--work", str(workspace), "--output", str(out),
                                "--calls", str(self.llm_log)])
            if code:
                status = json.loads((out / "run_status.json").read_text()) if (out / "run_status.json").exists() else {}
                errors = [s_["error"] for s_ in (status.get("steps") or {}).values() if s_.get("error")]
                raise RuntimeError("python literature workflow failed: " + "; ".join(errors[-1:]))
            if self.memory_map is not None:
                with trace.tool(self.run, "memory_wiki", backend=self.backend, map=str(self.memory_map)):
                    self._memory(out, idea)
        finally:
            self.run.new_calls += _line_count(self.llm_log) - before
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

    def _memory(self, out, idea):
        """HyDE -> initial set -> supporting/opposing -> expand -> MemoryWiki, on the concept (with steps 1-3's codings) or on
        the idea's mechanism (with steps 4-7's), written into the last folder of the stage so it is published with it."""
        from .litreview import memory
        r1 = json.loads((out / "outcome" / "result.json").read_text(encoding="utf-8"))
        inputs = r1.get("inputs") or concept_input(self.run.study)
        if idea is None:
            d = out / "outcome"
            subject = f"{inputs['concept']}: {inputs['definition']}"
            keywords = r1.get("names_all") or [inputs["concept"]]
            seeds = pd.read_csv(d / r1["files"]["papers"], dtype=str).head(30)
            coded_f = d / ((r1.get("explanations") or {}).get("files") or {}).get("coded", "explanations_coded.json")
            mem_dir = d / "memory"
        else:
            r2 = json.loads((out / "predictor" / "result.json").read_text(encoding="utf-8"))
            g = r2.get("generated") or {}
            subject = f"{g.get('predictor', '')} and {inputs['concept']}: {idea['mechanism']}"
            keywords = [*(g.get("predictor_terms") or [])[:4], inputs["concept"]]
            studies = out / "link" / "coded_studies.csv"
            seeds = pd.read_csv(studies, dtype=str) if studies.exists() else None
            coded_f = out / "predictor" / ((r2.get("effects") or {}).get("files") or {}).get("coded", "effects_coded.json")
            mem_dir = out / "link" / "memory"
        coded = json.loads(coded_f.read_text(encoding="utf-8")).get("coded", {}) if coded_f.exists() else {}
        if seeds is not None:
            for c in ("year", "citations"):
                if c in seeds:
                    seeds[c] = pd.to_numeric(seeds[c], errors="coerce")
        memory.lit_review(subject, keywords, mem_dir, inputs, map_dir=self.memory_map, tier=self.tier, seeds=seeds, coded=coded)

    def _run_r(self, workspace, steps, evidence_id):
        if workflow_interface(workflow_dir()) == "v2":
            return self._run_r_v2(workspace, steps)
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

    def _run_r_v2(self, workspace, steps):
        """Levente's workflow v2: keys as files in the work folder, --tier, LLM_MOCK for r-mock."""
        root = workflow_dir()
        env = dict(os.environ, LLM_MOCK="1" if self.backend == "r-mock" else "0")
        written = []
        try:
            for name in SECRET_FILES:                        # the workflow's own keys, if it has them
                if (root / name).is_file():
                    shutil.copyfile(root / name, workspace / name)
                    written.append(workspace / name)
            for name, variable in KEY_FROM_ENV.items():      # else the keys of Zeus's .env
                if not (workspace / name).exists() and os.environ.get(variable, "").strip():
                    _write_secret(workspace / name, os.environ[variable].strip())
                    written.append(workspace / name)
            link = os.environ.get("ZEUS_LITERATURE_BASE_URL", "").strip().rstrip("/").removesuffix("/chat/completions")
            key = os.environ.get("ZEUS_LITERATURE_API_KEY", "").strip()
            if link and key:                                 # an endpoint for this run (Bearer authentication)
                _write_secret(workspace / LLM_KEY_FILE, key)
                written.append(workspace / LLM_KEY_FILE)
                env.update(LLM_LINK=link, LLM_KEY_FILE=LLM_KEY_FILE)
                if os.environ.get("ZEUS_LITERATURE_MODEL", "").strip():
                    env["LLM_MODEL"] = os.environ["ZEUS_LITERATURE_MODEL"].strip()
            if self.run.max_calls is not None:
                log("[literature] workflow v2 keeps no log of its model calls: they do not count towards max_calls")
            returncode, tail = _stream(["Rscript", str(workspace / "run_workflow.R"), *map(str, steps),
                                        "--tier", self.tier], workspace, env)
        finally:
            for path in written:
                path.unlink(missing_ok=True)
        if returncode:
            raise RuntimeError("R literature workflow failed:\n" + "\n".join(tail))


def _write_secret(path, value):
    path.touch(mode=0o600, exist_ok=True)
    path.write_text(value + "\n", encoding="utf-8")


def _stream(command, cwd, env):
    """Run a command, showing its output line by line; the return code and the last 15 lines."""
    process = subprocess.Popen(command, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               text=True, bufsize=1)
    tail = deque(maxlen=15)
    assert process.stdout is not None
    with process.stdout:
        for line in process.stdout:
            tail.append(line.rstrip())
            log(f"[literature R] {line.rstrip()}")
    return process.wait(), list(tail)
