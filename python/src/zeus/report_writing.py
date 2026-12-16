"""Registered reports: an LLM writes the text fields, a LaTeX template makes the report."""

from __future__ import annotations

import re
import warnings
from pathlib import Path

import bibtexparser
from bibtexparser.middlewares import MonthAbbreviationMiddleware

from jinja2 import StrictUndefined, Template

from .artifacts import write_atomic, write_text
from .config import PACKAGE_DIR
from .llm import chat
from .parsing import extract_json
from .run import Run
from .steps import idea_text

PROMPT_FILE = "prompts/report_writing.txt"
REPORT_TEMPLATE = "templates/report.tex.template"

# Fields the model must return; they are the `data.*` names used in the LaTeX template.
FIELDS = ["research_idea_title", "introduction_text", "theory_text", "methods_text"]

# Stands in for prompt inputs that no step of the pipeline produces yet.
PLACEHOLDER = "[Not yet available]"

CITE_PATTERN = re.compile(r"\\\w*cite\w*\*?(?:\[[^\]]*\])*\{([^}]*)\}")


def _cited_keys(text):
    return {key.strip() for keys in CITE_PATTERN.findall(text) for key in keys.split(",")}


def _query_report_fields(
    run: Run,
    research_idea_id: str,
    model: str,
    prompt: str,
    temperature: float | None = None,
    max_tokens: int | None = None,
    max_retries: int = 2,
    bibliography_keys: tuple[str, ...] | None = None,
) -> tuple[dict[str, str], str]:
    """Ask the model for the text fields of a report, retrying on malformed answers.

    Parameters
    ----------
    run : Run
        The run that logs the model calls.
    research_idea_id : str
        Identifier of the research idea, used in error messages.
    model : str
        Model that writes the text (short name from models.yaml or 'provider:model id').
    prompt : str
        The complete prompt.
    temperature : float, optional
        Sampling temperature. Defaults to the model's setting in models.yaml.
    max_tokens : int, optional
        Maximum answer length. Defaults to the model's setting in models.yaml.
    max_retries : int, default 2
        How many times to ask again when the answer is not a JSON object with the
        required string fields. 0 means a single attempt.

    Returns
    -------
    dict of str to str
        The stripped text for each name in `FIELDS`.

    Raises
    ------
    RuntimeError
        If a model call fails. Failed calls are not retried.
    ValueError
        If the answer is still malformed after the last retry.
    """
    for attempt in range(max_retries + 1):
        # The attempt number is the replicate, so a retry is not served from the cache.
        model_call = chat(
            run,
            model,
            [{"role": "user", "content": prompt}],
            stage="report_writing",
            replicate=attempt,
            temperature=temperature,
            max_tokens=max_tokens,
            hint={"bib_keys": bibliography_keys or ()},
        )

        if model_call["status"] != "ok":
            raise RuntimeError(
                f"report writing failed for '{research_idea_id}': {model_call['error']}"
            )

        answer = extract_json(model_call["output"])
        is_valid = isinstance(answer, dict) and all(
            isinstance(answer.get(field), str) and answer[field].strip() for field in FIELDS
        )
        if is_valid:
            fields = {field: answer[field].strip() for field in FIELDS}
            citations = _cited_keys("\n".join(fields.values()))
            if bibliography_keys is None or citations <= set(bibliography_keys):
                return fields, model_call["call_id"]

    raise ValueError(
        f"the answer for '{research_idea_id}' is not a JSON object with the "
        f"non-empty fields {FIELDS} and valid citations after {max_retries + 1} attempts; "
        f"see calls.jsonl {model_call['call_id']}"
    )


def query_report_fields(run, research_idea_id, model, prompt, temperature=None,
                        max_tokens=None, max_retries=2):
    """Compatibility entry point returning the generated report fields."""
    fields, _ = _query_report_fields(
        run, research_idea_id, model, prompt, temperature, max_tokens, max_retries,
    )
    return fields


def _escape_title(text):
    replacements = {
        "\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "#": r"\#",
        "$": r"\$", "%": r"\%", "&": r"\&", "_": r"\_", "^": r"\textasciicircum{}",
        "~": r"\textasciitilde{}",
    }
    return "".join(replacements.get(char, char) for char in text)


def design_text(run: Run, research_idea_id: str) -> str:
    """Describe the arms in design.csv that belong to an idea, or return the placeholder.

    These are the idea's own treatments plus the arms shared by all ideas (placebo, control).
    """
    design = run.read("design.csv")

    if not len(design) or not (design["idea_id"] == research_idea_id).any():
        return PLACEHOLDER

    arms = design[(design["idea_id"] == research_idea_id) | design["idea_id"].isna()]

    descriptions = []
    for _, arm in arms.iterrows():
        text = arm["text"] if isinstance(arm["text"], str) and arm["text"] else "(no text shown)"
        descriptions.append(f"Arm '{arm['role']}':\n{text}")

    return "\n\n".join(descriptions)


def _read_bibliographies(bib_files):
    """Read sources in order, preserving the first entry for each key."""
    entries = {}
    for bib_file in bib_files:
        # Month abbreviations stay unbraced, so that biber can still read them.
        library = bibtexparser.parse_file(
            bib_file, append_middleware=[MonthAbbreviationMiddleware()]
        )

        if library.failed_blocks:
            warnings.warn(
                f"{len(library.failed_blocks)} block(s) in {bib_file} could not be read"
            )

        for entry in library.entries:
            kept_entry = entries.setdefault(entry.key, entry)

            # Compare the contents only; the position in the file may differ.
            if (kept_entry.entry_type, dict(kept_entry.items())) != (
                entry.entry_type,
                dict(entry.items()),
            ):
                warnings.warn(
                    f"'{entry.key}' in {bib_file} differs from an earlier entry; "
                    "keeping the earlier one"
                )
    return entries


def _write_cited_bibliography(entries, report_tex, bib_path):
    cited_keys = _cited_keys(report_tex)
    missing_keys = cited_keys - entries.keys()
    if missing_keys:
        warnings.warn(f"cited but in no .bib file: {', '.join(sorted(missing_keys))}")
    cited_entries = [entries[key] for key in sorted(cited_keys & entries.keys())]
    library = bibtexparser.Library(cited_entries)
    write_atomic(bib_path, lambda path: bibtexparser.write_file(str(path), library))


def write_bibliography(bib_files: list[str], report_tex: str, bib_path: Path) -> None:
    """Merge bibliography files and write the entries cited by the report."""
    _write_cited_bibliography(_read_bibliographies(bib_files), report_tex, bib_path)


def generate_report(
    run: Run,
    research_idea_id: str,
    model: str,
    temperature: float | None = None,
    max_tokens: int | None = None,
    max_retries: int = 2,
    max_document_length: int = 1500,
    bib_files: list[str] | None = None,
    *,
    concept_literature: str = PLACEHOLDER,
    mechanism_literature: str = PLACEHOLDER,
    output_id: str | None = None,
    provenance: dict | None = None,
) -> str:
    """Generate a registered report from template for a research idea.

    Writes from LaTeX template for a LaTeX file with idea id as filename, plus matching .bib bibliography.

    Parameters
    ----------
    run : Run
        The run (see `zeus.start_run` / `zeus.open_run`) that holds the idea in ideas.csv.
    research_idea_id : str
        Identifier of the research idea to generate a report for.
    model : str
        Model that writes the report (short name from models.yaml or 'provider:model id').
    temperature : float, optional
        Sampling temperature. Defaults to the model's setting in models.yaml.
    max_tokens : int, optional
        Maximum answer length. Defaults to the model's setting in models.yaml.
    max_retries : int, default 2
        How many times to ask the model again when its answer is malformed.
    max_document_length : int, default 1500
        Maximum number of words the model is asked to write. The limit is stated in the
        prompt and not checked afterwards.

    bib_files : list of str, optional
        Bibliography sources. The report bibliography contains its cited entries.

    Returns
    -------
    str
        Path of the written .tex file.

    Raises
    ------
    KeyError
        If the idea is not in ideas.csv.
    RuntimeError
        If the model call fails.
    ValueError
        If the answer is still malformed after `max_retries` retries.
    """
    # Find the idea.
    all_ideas = run.read("ideas.csv")
    matching_ideas = all_ideas[all_ideas["idea_id"] == research_idea_id]

    if matching_ideas.empty:
        raise KeyError(f"idea '{research_idea_id}' not found in ideas.csv")

    idea = matching_ideas.iloc[0]

    # Inputs for the prompt.
    prompt_inputs = {
        "idea_text": idea_text(idea),
        "dependent_variable_lit_review": concept_literature,
        "mechanism_lit_review": mechanism_literature,
        "treatment_text": design_text(run, research_idea_id),
        "N": max_document_length,
    }

    # Build the prompt.
    prompt_template = (PACKAGE_DIR / PROMPT_FILE).read_text(encoding="utf-8")
    prompt = Template(prompt_template, undefined=StrictUndefined).render(**prompt_inputs)

    stem = output_id or research_idea_id
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", stem):
        raise ValueError("report filename must be a simple file stem")
    entries = _read_bibliographies(bib_files) if bib_files is not None else None
    keys = tuple(sorted(entries)) if entries is not None else None
    if keys is not None:
        prompt += "\n\nAllowed bibliography keys: " + (", ".join(keys) or "(none)")
    template_data, call_id = _query_report_fields(
        run, research_idea_id, model, prompt, temperature, max_tokens, max_retries, keys,
    )
    template_data["research_idea_id"] = stem
    template_data["research_idea_title"] = _escape_title(template_data["research_idea_title"])

    # Fill the LaTeX template.
    report_template = (PACKAGE_DIR / REPORT_TEMPLATE).read_text(encoding="utf-8")

    report_tex = Template(report_template, undefined=StrictUndefined).render(data=template_data)

    reports_dir = run.path("reports")
    reports_dir.mkdir(exist_ok=True)
    tex_path = reports_dir / f"{stem}.tex"
    bib_path = reports_dir / f"{stem}.bib"
    _write_report_files(tex_path, bib_path, report_tex, entries)
    if provenance is not None:
        provenance.update(call_id=call_id, tex=f"reports/{tex_path.name}", bib=f"reports/{bib_path.name}")

    return str(tex_path)


def _write_report_files(tex_path, bib_path, tex, entries):
    if entries is not None:
        _write_cited_bibliography(entries, tex, bib_path)
    elif not bib_path.exists():
        write_text(bib_path, "% References for this report\n")
    write_text(tex_path, tex)


def generate_reports(
    run: Run,
    model: str,
    ideas: list[str] | None = None,
    **kwargs: float | int | list[str] | None,
) -> list[str]:
    """Generate registered reports for all ideas. Iteratively calls `generate_report`.

    Parameters
    ----------
    run : Run
        The run that holds the ideas in ideas.csv.
    model : str
        Model that writes the reports (short name from models.yaml or 'provider:model id').
    ideas : list of str, optional
        Identifiers of the ideas to write reports for. Defaults to all ideas in ideas.csv.
    **kwargs
        Passed on to `generate_report` (`temperature`, `max_tokens`, `max_retries`,
        `max_document_length`).

    Returns
    -------
    list of str
        Paths of the written .tex files, in the order of the ideas.
    """
    # TODO: Kick out rejected ideas.

    if ideas is None:
        ideas = list(run.read("ideas.csv")["idea_id"])

    return [generate_report(run, idea_id, model, **kwargs) for idea_id in ideas]
