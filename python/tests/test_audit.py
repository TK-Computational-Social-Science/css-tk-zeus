"""Forensic audit (zeus.audit.forensic): the plan, the runner protocol, findings, spans, the licence ledger.

The toolkit itself is not installed in CI: a stand-in runner speaks the same JSON-lines protocol as
zeus/audit/forensic_batch.py. test_live_toolkit runs the real one where the toolkit is importable.
"""
import importlib.util
import json
import shutil
import sys
import textwrap
from pathlib import Path

import pandas as pd
import pytest

from zeus import trace
from zeus.audit import forensic
from zeus.unified import _settings, run_unified

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"

FAKE_RUNNER = textwrap.dedent('''
    import json, sys
    print(json.dumps({"meta": {"toolkit_version": "9.9.9", "tools": 4}}), flush=True)
    for line in sys.stdin:
        job = json.loads(line)
        tool, args = job["tool"], job["args"]
        if tool == "statcheck":
            bad = "p < .01" in args["text"]
            result = {"success": True, "stats_found": 2 if bad else 0, "errors_found": int(bad),
                      "decision_errors": int(bad),
                      "statistics": [{"raw": "F(2, 57) = 3.10, p < .01", "error": True,
                                      "correct_at_printed_precision": False}] if bad else []}
        elif tool == "grim_check" and args["mean"] == 2.91:
            result = {"severity": "impossible", "explanation": "2.91 is not k/8"}
        elif tool == "check_estimate_ci":
            result = {"error": "refused: no decimals", "severity": "indeterminate"}
        else:
            result = {"severity": "consistent", "explanation": "fine"}
        print(json.dumps({"id": job["id"], "tool": tool, "started": "2026-12-19T10:00:00.000+00:00",
                          "ended": "2026-12-19T10:00:00.010+00:00", "result": result}), flush=True)
''')


@pytest.fixture
def runner(tmp_path):
    path = tmp_path / "fake_runner.py"
    path.write_text(FAKE_RUNNER)
    return f"{sys.executable} {path}"


@pytest.fixture(autouse=True)
def ledger(tmp_path, monkeypatch):
    path = tmp_path / "ledger.json"
    monkeypatch.setenv("ZEUS_FORENSIC_LEDGER", str(path))
    monkeypatch.delenv("ZEUS_FORENSIC_PERMISSION", raising=False)
    monkeypatch.delenv("ZEUS_FORENSIC_CMD", raising=False)
    return path


@pytest.fixture
def run_dir(tmp_path):
    folder = tmp_path / "runs" / "run_zeus"
    shutil.copytree(FIXTURES / "run_zeus", folder)
    return folder


def spans(folder):
    """The spans of a run; `link` records (trace.link: no span_id, no name) are left out."""
    records = [json.loads(line) for line in (folder / trace.SPANS_FILE).read_text().splitlines()]
    return [r for r in records if r.get("kind") != "link"]


def test_plan_covers_texts_arms_and_comparisons():
    checks = forensic.plan(FIXTURES / "zeus_run")          # parquet tables, a manifest, one report
    tools = pd.Series([c["tool"] for c in checks]).value_counts().to_dict()
    assert tools == {"statcheck": 2, "grim_check": 4, "grimmer_check": 4, "recalc_stat_to_p": 3,
                     "check_estimate_ci": 3}
    assert len({c["id"] for c in checks}) == len(checks)
    grim = next(c for c in checks if c["tool"] == "grim_check")
    assert grim["args"]["scale_max"] == 5 and grim["args"]["decimals"] == 2 and grim["unit"] == "results"
    assert grim["args"]["mean"] == round(grim["args"]["mean"], 2)
    report = next(c for c in checks if c["id"].startswith("statcheck:reports/"))
    assert report["unit"].startswith("report:idea-") and "\\" not in report["args"]["text"]


def test_p_below_a_thousandth_is_checked_as_a_bound(tmp_path):
    folder = tmp_path / "r"
    folder.mkdir()
    pd.DataFrame([dict(model="m", arm_id="a", test="Welch t-test", t=5.123, df=40.7, p=0.00002, diff=1.0,
                       ci_low=0.5, ci_high=1.5)]).to_csv(folder / "analysis.csv", index=False)
    (p,) = [c for c in forensic.plan(folder) if c["tool"] == "recalc_stat_to_p"]
    assert p["args"] | {} == dict(statistic=5.12, kind="t", df=40.7, reported_p=0.001, p_relation="<",
                                  decimals_stat=2, decimals_p=3, tails=2)


def test_tex_to_text_keeps_apa_statistics():
    tex = r"Prior work: $F(2,\,57) = 3.10$, \textit{p} $<$ .01; $\chi^{2}(1) = 4.2$ % a comment"
    text = forensic.tex_to_text(tex)
    assert "F(2, 57) = 3.10, p < .01" in text and "χ2(1) = 4.2" in text and "comment" not in text


def test_audit_writes_findings_summary_manifest_spans_and_ledger(run_dir, runner, ledger):
    arms = pd.read_csv(run_dir / "arm_summary.csv")
    arms.loc[0, "mean"] = 2.91                              # not k/8: GRIM must catch it
    arms.to_csv(run_dir / "arm_summary.csv", index=False)
    report = next((run_dir / "reports").glob("*.tex"))
    report.write_text(report.read_text() + "\nEarlier: $F(2, 57) = 3.10$, $p < .01$.\n")
    (run_dir / "manifest.json").write_text(json.dumps({"run_id": "run_zeus", "stages": {}}))

    summary = forensic.audit(run_dir, command=runner)

    assert summary["status"] == "complete" and summary["toolkit_version"] == "9.9.9"
    assert summary["verdicts"]["impossible"] == 1 and summary["verdicts"]["suspicious"] == 1
    assert summary["flagged"] == 2 and [f["verdict"] for f in summary["top"]] == ["impossible", "suspicious"]
    assert "9.9.9" in summary["credit"] and forensic.TOOLKIT_URL in summary["credit"]
    findings = [json.loads(line) for line in (run_dir / forensic.FINDINGS_FILE).read_text().splitlines()]
    assert len(findings) == summary["checks"]
    assert all("text" not in f["args"] for f in findings)  # whole reports are not copied into findings
    refused = [f for f in findings if f["tool"] == "check_estimate_ci"]
    assert refused and all(f["refused"] and f["verdict"] == "indeterminate" for f in refused)
    assert json.loads((run_dir / "manifest.json").read_text())["audit"]["flagged"] == 2

    s = spans(run_dir)
    (step,) = [x for x in s if x["name"] == "forensic-audit"]
    tools = [x for x in s if x["kind"] == "tool"]
    assert len(tools) == summary["checks"] and {x["parent_span_id"] for x in tools} == {step["span_id"]}
    assert len({x["trace_id"] for x in s}) == 1
    grim = next(x for x in tools if x["attributes"]["zeus.audit.verdict"] == "impossible")
    assert grim["reads"][0].startswith("arm:") and grim["produces"][0].startswith("audit:grim:")
    assert any(x["status"] == "error" for x in tools)       # a refusal is an error span, not a verdict

    units = json.loads(ledger.read_text())["units"]
    assert "run_zeus/results" in units and any(k.startswith("run_zeus/report:") for k in units)
    forensic.audit(run_dir, command=runner)                 # the same papers again count once
    assert json.loads(ledger.read_text())["units"].keys() == units.keys()


def test_licence_limit_refuses_without_permission(run_dir, runner, ledger, monkeypatch):
    ledger.write_text(json.dumps({"units": {f"old/{i}": "x" for i in range(forensic.PAPER_LIMIT)}}))
    with pytest.raises(forensic.LicenceLimit, match="500"):
        forensic.audit(run_dir, command=runner)
    assert not (run_dir / forensic.FINDINGS_FILE).exists()
    monkeypatch.setenv("ZEUS_FORENSIC_PERMISSION", "letter of 2027-01-10")
    assert forensic.audit(run_dir, command=runner)["status"] == "complete"


def test_missing_toolkit_is_reported_not_guessed(run_dir):
    with pytest.raises(forensic.ForensicUnavailable):
        forensic.audit(run_dir, command=f"{sys.executable} -c 'import sys; sys.exit(1)'")
    with pytest.raises(forensic.ForensicUnavailable, match="cannot run"):
        forensic.audit(run_dir, command="/nonexistent/forensic")
    assert [x["status"] for x in spans(run_dir) if x["name"] == "forensic-audit"] == ["error", "error"]


def test_runner_reports_a_missing_toolkit(tmp_path):
    if importlib.util.find_spec("forensic_metascience_ai_toolkit"):
        pytest.skip("the toolkit is installed here")
    with pytest.raises(forensic.ForensicUnavailable, match="not importable"):
        forensic.run_checks([{"id": "x", "tool": "grim_check", "args": {}}])


def test_statcheck_verdicts():
    assert forensic.verdict("statcheck", {"success": True, "stats_found": 3, "errors_found": 0}) == ("consistent", False)
    assert forensic.verdict("statcheck", {"success": True, "stats_found": 0}) == ("indeterminate", False)
    assert forensic.verdict("statcheck", {"success": True, "stats_found": 3, "errors_found": 1}) == ("indeterminate", True)
    assert forensic.verdict("statcheck", {"success": True, "errors_found": 1, "decision_errors": 1}) == ("suspicious", True)
    assert forensic.verdict("grim_check", {"severity": "IMPOSSIBLE"}) == ("impossible", True)
    assert forensic.verdict("grim_check", {"severity": "made_up"}) == ("indeterminate", False)


def test_nothing_to_check(tmp_path, runner):
    summary = forensic.audit(tmp_path, command=runner)
    assert summary["status"] == "nothing_to_check" and summary["checks"] == 0


def test_settings_validate_audit_and_leave_the_fingerprint_alone(tmp_path):
    with pytest.raises(ValueError, match="audit must be true or false"):
        _settings({"audit": "yes"}, tmp_path)
    with pytest.raises(ValueError, match="forensic_command"):
        _settings({"forensic_command": " "}, tmp_path)
    assert _settings({"audit": True, "forensic_command": "docker run --rm -i zeus-forensic"}, tmp_path)["audit"]


def test_zeus_run_audits_after_the_last_stage_and_resumes(tmp_path, runner):
    settings = dict(root=tmp_path, run_id="audited", n_ideas=1, iteration_rounds=0, top_k=1, n_per_idea=1,
                    pair_bootstrap=0)
    run = run_unified(**settings)                           # without the audit
    manifest = json.loads(run.path("manifest.json").read_text())
    assert "audit" not in manifest
    run = run_unified(audit=True, forensic_command=runner, **settings)   # same run: fingerprint unchanged
    manifest = json.loads(run.path("manifest.json").read_text())
    assert manifest["audit"]["status"] == "complete" and manifest["audit"]["checks"] >= 1
    assert run.path(forensic.FINDINGS_FILE).is_file()
    (step,) = [x for x in spans(run.dir) if x["name"] == "forensic-audit"]
    invocation = [x for x in spans(run.dir) if x["kind"] == "invocation"][-1]
    assert step["parent_span_id"] == invocation["span_id"]

    broken = run_unified(audit=True, forensic_command="/nonexistent/forensic", **settings)
    audit = json.loads(broken.path("manifest.json").read_text())["audit"]
    assert audit["status"] == "failed" and "cannot run" in audit["error"]


@pytest.mark.skipif(not importlib.util.find_spec("forensic_metascience_ai_toolkit"),
                    reason="the Forensic Metascience AI Toolkit is not installed")
def test_live_toolkit(run_dir):
    arms = pd.read_csv(run_dir / "arm_summary.csv")
    arms.loc[0, "mean"] = 2.91
    arms.to_csv(run_dir / "arm_summary.csv", index=False)
    summary = forensic.audit(run_dir)
    assert summary["status"] == "complete" and summary["verdicts"]["impossible"] >= 1
