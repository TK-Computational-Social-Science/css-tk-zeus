"""Forensic audit of a finished run with the Forensic Metascience AI Toolkit (deterministic checks only).

The first leg of the audit layer: no model is called. The toolkit's validated statistical checks are
pointed at what a run printed or would print, and every check becomes a finding and a `tool` span in the
run's trace.

What is checked
    * Texts Zeus wrote: reports/*.tex (the registered reports), report.md and literature_review*.md.
      statcheck finds every APA-style test (t(28) = 2.20, p = .036) and recomputes its p. In a
      registered report these are statistics quoted from the literature, so a mismatch usually means the
      writing model misquoted or invented a number.
    * arm_summary: per arm, GRIM (is the mean reachable for n whole-number answers?) and GRIMMER (is the
      SD?), at 2 printed decimals, on the study's 1..k answer scale. Answer codes are integers by
      construction, so a failure here is a pipeline bug (a parse or merge error), not a reporting slip.
    * analysis: per comparison, the p recomputed from t and df (recalc_stat_to_p) and the difference
      against its own confidence interval (check_estimate_ci), as they would be printed (t and the CI at
      2 decimals, p at 3, p < .001 as a bound).

How it runs
    The toolkit is not a dependency of Zeus (PolyForm Noncommercial, heavy pins). It lives in its own
    environment or container and runs zeus/audit/forensic_batch.py, one process per audit:

        ZEUS_FORENSIC_CMD="docker run --rm -i zeus-forensic"  python -m zeus.audit runs/<run>

    Without ZEUS_FORENSIC_CMD the runner is started with this Python, which then needs the toolkit
    importable.

Outputs (in the run folder)
    audit/forensic.jsonl         one finding per check: target, entity, tool, arguments, verdict, result
    audit/forensic_summary.json  counts per verdict, flagged findings, toolkit version, the credit line
    spans.jsonl                  a `forensic-audit` step span with one `tool` span per check
    manifest.json "audit"        the summary, for Zeus Lab's run page

Verdicts are the toolkit's epistemic scale: impossible > highly_suspicious > suspicious > indeterminate
> consistent. statcheck has no severity of its own here: a decision error (a p on the wrong side of .05)
is `suspicious`, other mismatches are `indeterminate` and flagged, no statistics found is `indeterminate`.

Licence: every audited text and the run's numeric results count as one "paper" each against the
toolkit's 500-paper limit, in a ledger (ZEUS_FORENSIC_LEDGER, default ~/.zeus/forensic_ledger.json).
Above 500 the audit refuses unless ZEUS_FORENSIC_PERMISSION names the licensor's written permission.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

import pandas as pd
import yaml

from .. import trace
from ..artifacts import write_json, write_text

AUDIT_DIR = "audit"
FINDINGS_FILE = f"{AUDIT_DIR}/forensic.jsonl"
SUMMARY_FILE = f"{AUDIT_DIR}/forensic_summary.json"
RUNNER = Path(__file__).with_name("forensic_batch.py")
VERDICTS = ("impossible", "highly_suspicious", "suspicious", "indeterminate", "consistent")
FLAGGED = {"impossible", "highly_suspicious", "suspicious"}
PAPER_LIMIT = 500
WARN_AT = 400
TOOLKIT_URL = "https://github.com/The-Metascience-Observatory/forensic-metascience-ai-toolkit"
TOP_FINDINGS = 20


class ForensicUnavailable(RuntimeError):
    """The toolkit could not be started (not installed, container missing) or gave no usable answer."""


class LicenceLimit(RuntimeError):
    """The audit would take the toolkit past its 500-paper limit without written permission."""


def credit(version: str | None) -> str:
    return (f"The Metascience Observatory (2026). Forensic Metascience AI Toolkit (version {version or 'unknown'}) "
            f"[Computer software]. {TOOLKIT_URL}")


# ---------------------------------------------------------------- planning


def _table(folder: Path, name: str) -> pd.DataFrame:
    """A run table from <name>.parquet (zeus-run) or <name>.csv (older runners); empty if neither."""
    for path in (folder / f"{name}.parquet", folder / f"{name}.csv"):
        if path.is_file() and path.stat().st_size:
            return pd.read_parquet(path) if path.suffix == ".parquet" else pd.read_csv(path)
    return pd.DataFrame()


def _scale(folder: Path) -> int | None:
    path = folder / "study.yaml"
    if not path.is_file():
        return None
    study = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    options = study.get("response_options")
    return len(options) if isinstance(options, list) and len(options) >= 2 else None


_TEX_COMMAND_WITH_ARG = re.compile(r"\\[A-Za-z]+\*?\{([^{}]*)\}")
_TEX_SYMBOLS = {r"\chi": "χ", r"\leq": "<=", r"\geq": ">=", r"\le": "<=", r"\ge": ">=", r"\textless": "<",
                r"\textgreater": ">", r"\eta": "η", r"\,": " ", r"\;": " ", r"\ ": " ", "~": " ", r"\%": "%"}


def tex_to_text(tex: str) -> str:
    """Plain text from a LaTeX report, keeping what statcheck reads: 'F(2, 57) = 3.10, p = .01'."""
    text = re.sub(r"(?<!\\)%.*", "", tex)                      # comments
    text = text.replace(r"\(", "").replace(r"\)", "").replace("$", "")
    for symbol, plain in sorted(_TEX_SYMBOLS.items(), key=lambda kv: -len(kv[0])):
        text = text.replace(symbol, plain)
    text = re.sub(r"\^\{?2\}?", "2", text)                     # chi^2 / chi^{2}
    for _ in range(4):                                         # \textit{p}, \emph{\textit{t}}, ...
        text = _TEX_COMMAND_WITH_ARG.sub(r"\1", text)
    text = re.sub(r"\\[A-Za-z]+\*?", " ", text).replace("{", "").replace("}", "")
    return re.sub(r"[ \t]+", " ", text)


def _texts(folder: Path) -> list[tuple[str, str, Path]]:
    """(unit, entity, path) of every text Zeus wrote that may quote statistics."""
    found = []
    for path in sorted((folder / "reports").glob("*.tex")):
        found.append((f"report:{path.stem}", f"report:{path.stem}", path))
    for name in ("report.md", *sorted(p.name for p in folder.glob("literature_review*.md"))):
        path = folder / name
        if path.is_file():
            found.append((f"text:{name}", f"text:{name}", path))
    return found


def _finite(*values) -> bool:
    try:
        return all(v is not None and math.isfinite(float(v)) for v in values)
    except (TypeError, ValueError):
        return False


def plan(folder: str | Path) -> list[dict]:
    """The checks for a run folder, without running them. Each: id, tool, args, unit, entity, label."""
    folder = Path(folder)
    checks: list[dict] = []

    for unit, entity, path in _texts(folder):
        raw = path.read_text(encoding="utf-8", errors="replace")
        text = tex_to_text(raw) if path.suffix == ".tex" else raw
        checks.append(dict(id=f"statcheck:{path.relative_to(folder).as_posix()}", tool="statcheck",
                           args={"text": text}, unit=unit, entity=entity,
                           label=f"APA statistics in {path.relative_to(folder).as_posix()}"))

    k = _scale(folder)
    arms = _table(folder, "arm_summary")
    if k and len(arms):
        for row in arms.itertuples(index=False):
            n = int(row.n) if _finite(row.n) else 0
            if n < 2 or not _finite(row.mean, row.sd):
                continue
            where = f"{row.model}/{row.arm_id}"
            common = dict(n=n, scale_min=1, scale_max=k, data_type="likert",
                          discreteness_source="logically_necessary")
            checks.append(dict(id=f"grim:{where}", tool="grim_check", unit="results", entity=f"arm:{where}",
                               label=f"mean of arm {where}",
                               args=dict(common, mean=round(float(row.mean), 2), decimals=2, bound_source="stated")))
            checks.append(dict(id=f"grimmer:{where}", tool="grimmer_check", unit="results", entity=f"arm:{where}",
                               label=f"SD of arm {where}",
                               args=dict(common, mean=round(float(row.mean), 2), sd=round(float(row.sd), 2),
                                         decimals=2, decimals_sd=2)))

    analysis = _table(folder, "analysis")
    for row in analysis.itertuples(index=False):
        where = f"{row.model}/{row.arm_id}"
        if _finite(row.t, row.df, row.p):
            p = float(row.p)
            bound = p < 0.001
            checks.append(dict(id=f"p:{where}", tool="recalc_stat_to_p", unit="results",
                               entity=f"comparison:{where}", label=f"p of {row.test} {where} vs control",
                               args=dict(statistic=round(float(row.t), 2), kind="t", df=round(float(row.df), 2),
                                         reported_p=0.001 if bound else round(p, 3),
                                         p_relation="<" if bound else "=", decimals_stat=2, decimals_p=3,
                                         tails=2)))
        if _finite(row.diff, row.ci_low, row.ci_high):
            checks.append(dict(id=f"ci:{where}", tool="check_estimate_ci", unit="results",
                               entity=f"comparison:{where}", label=f"difference and 95% CI {where}",
                               args=dict(estimate=round(float(row.diff), 2), ci_low=round(float(row.ci_low), 2),
                                         ci_high=round(float(row.ci_high), 2), confidence_level=0.95,
                                         decimals=2)))
    return checks


# ---------------------------------------------------------------- running


def _command(command: str | list[str] | None) -> list[str]:
    command = command or os.environ.get("ZEUS_FORENSIC_CMD")
    if not command:
        return [sys.executable, str(RUNNER)]
    return shlex.split(command) if isinstance(command, str) else list(command)


def run_checks(checks: list[dict], command=None, timeout: float = 900) -> tuple[dict, dict[str, dict]]:
    """Send the checks to one runner process. Returns (meta, answers by check id)."""
    argv = _command(command)
    payload = "".join(json.dumps({"id": c["id"], "tool": c["tool"], "args": c["args"]}) + "\n" for c in checks)
    try:
        done = subprocess.run(argv, input=payload, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ForensicUnavailable(f"cannot run {argv[0]}: {exc}") from exc
    meta, answers = {}, {}
    for line in done.stdout.splitlines():
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if "meta" in record:
            meta = record["meta"]
        elif record.get("id") is not None:
            answers[record["id"]] = record
    if meta.get("error") or not meta:
        tail = (done.stderr or "").strip().splitlines()[-3:]
        raise ForensicUnavailable(meta.get("error") or f"runner exited {done.returncode} without an answer: "
                                  + " | ".join(tail))
    return meta, answers


def verdict(tool: str, result: dict) -> tuple[str, bool]:
    """(verdict, flagged) of one tool result."""
    if not isinstance(result, dict):
        return "indeterminate", False
    if tool == "statcheck":
        if result.get("error") or not result.get("success", True):
            return "indeterminate", False
        if result.get("decision_errors"):
            return "suspicious", True
        if result.get("errors_found"):
            return "indeterminate", True
        return ("consistent" if result.get("stats_found") else "indeterminate"), False
    severity = str(result.get("severity") or "indeterminate").lower()
    severity = severity if severity in VERDICTS else "indeterminate"
    return severity, severity in FLAGGED


def _explain(result: dict) -> str:
    if not isinstance(result, dict):
        return ""
    if result.get("statistics") is not None:          # statcheck: name the mismatching statistics
        bad = [s.get("raw") for s in result["statistics"] if s.get("error") and not s.get("correct_at_printed_precision")]
        found = f"{result.get('stats_found', 0)} statistics, {result.get('errors_found', 0)} inconsistent, " \
                f"{result.get('decision_errors', 0)} decision errors"
        return found + (": " + "; ".join(map(str, bad[:5])) if bad else "")
    text = str(result.get("explanation") or result.get("error") or result.get("methodology") or "")
    return text[:400]


# ---------------------------------------------------------------- licence ledger


def _ledger_path() -> Path:
    return Path(os.environ.get("ZEUS_FORENSIC_LEDGER") or Path.home() / ".zeus" / "forensic_ledger.json")


def _ledger() -> dict:
    path = _ledger_path()
    if path.is_file():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            pass
    return {"units": {}}


def check_licence(run_id: str, units: set[str]) -> list[str]:
    """New ledger keys this audit adds; raises LicenceLimit above 500 papers without permission."""
    seen = _ledger().get("units", {})
    new = sorted(f"{run_id}/{u}" for u in units if f"{run_id}/{u}" not in seen)
    total = len(seen) + len(new)
    if total > PAPER_LIMIT and not os.environ.get("ZEUS_FORENSIC_PERMISSION"):
        raise LicenceLimit(
            f"this audit would bring the toolkit to {total} papers; its licence allows {PAPER_LIMIT} without "
            "written permission from the Metascience Observatory. Set ZEUS_FORENSIC_PERMISSION once it is "
            f"granted (ledger: {_ledger_path()}).")
    if total > WARN_AT:
        print(f"[audit] forensic toolkit licence: {total} of {PAPER_LIMIT} papers used", file=sys.stderr)
    return new


def _record_licence(new: list[str]) -> None:
    if not new:
        return
    ledger = _ledger()
    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    ledger.setdefault("units", {}).update({key: now for key in new})
    path = _ledger_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    write_json(path, ledger)


# ---------------------------------------------------------------- audit


def _when(value) -> dt.datetime | None:
    try:
        return dt.datetime.fromisoformat(str(value))
    except ValueError:
        return None


def _run_id(folder: Path) -> str:
    manifest = folder / "manifest.json"
    if manifest.is_file():
        try:
            return json.loads(manifest.read_text(encoding="utf-8")).get("run_id") or folder.name
        except ValueError:
            pass
    return folder.name


def audit(folder: str | Path, command=None, timeout: float = 900, update_manifest: bool = True,
          tracer: "trace.Tracer | None" = None) -> dict:
    """Run every planned check on a run folder; write findings, spans and the summary. Returns the summary.

    `tracer`: the run's own tracer when called inside a run (zeus-run), so the audit hangs under its
    invocation span; by default a tracer on the folder's spans.jsonl (same trace id)."""
    folder = Path(folder).resolve()
    checks = plan(folder)
    run_id = _run_id(folder)
    generated = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    summary = dict(tool="Forensic Metascience AI Toolkit", generated_at=generated, checks=len(checks),
                   findings_file=FINDINGS_FILE, verdicts={v: 0 for v in VERDICTS}, flagged=0, top=[])
    if not checks:
        summary.update(status="nothing_to_check", toolkit_version=None, credit=credit(None))
        _write(folder, [], summary, update_manifest)
        return summary
    new_units = check_licence(run_id, {c["unit"] for c in checks})

    if tracer is None and trace.enabled():
        tracer = trace.Tracer(folder)
    step = tracer.start("forensic-audit", "step", attributes={"zeus.audit.tool": "forensic-metascience-ai-toolkit",
                                                               "zeus.audit.checks": len(checks)}) if tracer else None
    try:
        meta, answers = run_checks(checks, command, timeout)
    except ForensicUnavailable as exc:
        if step:
            step.end("error", str(exc))
        raise
    findings = []
    for check in checks:
        answer = answers.get(check["id"]) or {"result": {"error": "no answer from the runner",
                                                         "severity": "indeterminate"}}
        result = answer.get("result") or {}
        v, flagged = verdict(check["tool"], result)
        args = {k: v_ for k, v_ in check["args"].items() if k != "text"}
        finding = dict(id=check["id"], tool=check["tool"], entity=check["entity"], label=check["label"],
                       verdict=v, flagged=flagged, explanation=_explain(result), args=args,
                       refused=bool(isinstance(result, dict) and result.get("error")), result=result)
        findings.append(finding)
        summary["verdicts"][v] += 1
        summary["flagged"] += flagged
        if tracer:
            span = tracer.start(f"forensic.{check['tool']}", "tool", parent=step, reads=[check["entity"]],
                                start=_when(answer.get("started")),
                                attributes={"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": check["tool"],
                                            "zeus.audit.check": check["id"], "zeus.audit.verdict": v,
                                            "zeus.audit.flagged": flagged})
            span.produces(f"audit:{check['id']}")
            span.end("error" if finding["refused"] else "ok", finding["explanation"] if finding["refused"] else None,
                     end=_when(answer.get("ended")))
    order = {v: i for i, v in enumerate(VERDICTS)}
    shown = sorted((f for f in findings if f["flagged"]), key=lambda f: order[f["verdict"]])[:TOP_FINDINGS]
    summary.update(status="complete", toolkit_version=meta.get("toolkit_version"),
                   credit=credit(meta.get("toolkit_version")),
                   top=[{k: f[k] for k in ("id", "label", "verdict", "explanation")} for f in shown])
    if step:
        step.set(**{"zeus.audit.flagged": summary["flagged"], "zeus.audit.toolkit_version": summary["toolkit_version"]})
        step.end()
    _write(folder, findings, summary, update_manifest)
    _record_licence(new_units)
    return summary


def _write(folder: Path, findings: list[dict], summary: dict, update_manifest: bool) -> None:
    write_text(folder / FINDINGS_FILE,
               "".join(json.dumps(f, ensure_ascii=False, default=str) + "\n" for f in findings))
    write_json(folder / SUMMARY_FILE, summary)
    manifest_path = folder / "manifest.json"
    if update_manifest and manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["audit"] = summary
        write_json(manifest_path, manifest)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m zeus.audit",
                                     description="Forensic audit of a run folder (deterministic checks, no model).")
    parser.add_argument("folder", help="the run folder")
    parser.add_argument("--command", help="how to start the toolkit runner (default: $ZEUS_FORENSIC_CMD, "
                                          "else this Python with zeus/audit/forensic_batch.py)")
    parser.add_argument("--plan", action="store_true", help="list the checks and stop; nothing is run or counted")
    parser.add_argument("--timeout", type=float, default=900, help="seconds for the whole batch (default 900)")
    args = parser.parse_args(argv)
    if args.plan:
        for c in plan(args.folder):
            print(f"{c['tool']:<20} {c['label']}")
        return 0
    try:
        summary = audit(args.folder, command=args.command, timeout=args.timeout)
    except (ForensicUnavailable, LicenceLimit) as exc:
        print(f"[audit] {exc}", file=sys.stderr)
        return 2
    counts = ", ".join(f"{v} {k}" for k, v in summary["verdicts"].items() if v)
    print(f"[audit] {summary['checks']} checks: {counts or 'none'}; {summary['flagged']} flagged -> {FINDINGS_FILE}")
    for f in summary["top"]:
        print(f"  {f['verdict'].upper():<18} {f['label']}: {f['explanation'][:160]}")
    print(f"[audit] credit in any public output: {summary['credit']}")
    return 0
