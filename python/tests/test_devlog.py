"""The alpha dev log (tools/devlog): branches, components, entries and the pages, on a throwaway repository.

The model is replaced by a stand-in; nothing here needs a key or the network."""
import json
import runpy
import subprocess
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from .conftest import ROOT

DEVLOG = runpy.run_path(str(ROOT / "tools" / "devlog" / "devlog.py"), run_name="devlog")


def sh(cwd, *args, env=None):
    return subprocess.run(args, cwd=cwd, check=True, capture_output=True, text=True, env=env).stdout


def commit(repo, path, text, msg, author="Ada Lovelace"):
    f = repo / path
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text, encoding="utf-8")
    sh(repo, "git", "add", path)
    sh(repo, "git", "-c", f"user.name={author}", "-c", "user.email=ada@example.org", "commit", "-q", "-m", msg)


@pytest.fixture
def clone(tmp_path, monkeypatch):
    """origin with main, balint-integration and two feature branches; a clone that fetched them all."""
    gitconfig = tmp_path / "gitconfig"          # no git identity on the CI machines; nothing of the user's
    gitconfig.write_text("[user]\n\tname = Ada Lovelace\n\temail = ada@example.org\n", encoding="utf-8")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(gitconfig))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    origin, work = tmp_path / "origin.git", tmp_path / "work"
    sh(tmp_path, "git", "init", "-q", "--bare", str(origin))
    sh(tmp_path, "git", "init", "-q", "-b", "main", str(work))
    commit(work, "README.md", "zeus\n", "Start")
    sh(work, "git", "branch", "balint-integration")
    sh(work, "git", "switch", "-q", "-c", "gena/scorer")
    commit(work, "python/src/zeus/idea_grader.py", "def grade(): ...\n", "Try a new idea grader", "Gena")
    sh(work, "git", "switch", "-q", "-c", "levente/lit")
    commit(work, "tools/literature_workflow.json", "{}\n", "Pin the workflow", "Levente")
    sh(work, "git", "switch", "-q", "balint-integration")
    sh(work, "git", "merge", "-q", "--no-ff", "-m", "Merge gena/scorer (step 1.7)", "gena/scorer")
    commit(work, "platform/src/zeus_lab/api.py", "app = None\n", "Zeus Lab API, read side")
    sh(work, "git", "remote", "add", "origin", str(origin))
    sh(work, "git", "push", "-q", "origin", "--all")
    sh(work, "git", "fetch", "-q", "origin")
    return work


def args(clone, out, *extra):
    return DEVLOG["parse_args"](["--repo", str(clone), "--out", str(out), "--since", "30d", *extra])


def test_components_follow_the_first_matching_part():
    comps = DEVLOG["load_components"]()
    ids = [c["id"] for c in comps]
    assert len(ids) == len(set(ids))
    f = DEVLOG["components_of"]
    assert f(["python/src/zeus/idea_grader.py"], comps) == ["scorers"]
    assert f(["platform/src/zeus_lab/api.py", "docs/ARCHITECTURE.md"], comps) == ["platform", "docs"]
    assert f(["tools/devlog/devlog.py"], comps) == ["ci-tooling"]
    assert f(["somewhere/else.bin"], comps) == []


def test_home_branch_prefers_the_branch_the_work_was_done_on():
    hb = DEVLOG["home_branch"]
    assert hb(["balint-integration", "gena/scorer"]) == "gena/scorer"
    assert hb(["balint-integration", "gena/scorer", "main"]) == "main"
    assert hb(["balint-integration", "main"]) == "main"
    assert hb(["balint-integration"]) == "balint-integration"
    assert hb(["main"]) == "main"
    assert DEVLOG["_rename_target"]("python/{old => new}/x.py") == "python/new/x.py"
    assert DEVLOG["_rename_target"]("a.py => b.py") == "b.py"


def test_without_a_model_every_commit_gets_one_entry_and_a_second_run_adds_nothing(clone, tmp_path, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    out = tmp_path / "log"
    assert DEVLOG["run"](args(clone, out)) == 0
    entries = [json.loads(x) for x in (out / "entries.jsonl").read_text(encoding="utf-8").splitlines()]
    by_subject = {e["subject"]: e for e in entries}
    assert set(by_subject) == {"Start", "Try a new idea grader", "Pin the workflow",
                               "Merge gena/scorer (step 1.7)", "Zeus Lab API, read side"}
    grader = by_subject["Try a new idea grader"]
    assert grader["branch"] == "gena/scorer" and "balint-integration" in grader["branches"]
    assert grader["maturity"] == "integrated" and grader["components"] == ["scorers"] and grader["model"] is None
    assert grader["affects_results"] and grader["research_note"] == "" and grader["author"] == "Gena"
    assert not by_subject["Zeus Lab API, read side"]["affects_results"]
    merge = by_subject["Merge gena/scorer (step 1.7)"]
    assert merge["merge"] and merge["kind"] == "merge" and merge["components"] == ["scorers"]
    lit = by_subject["Pin the workflow"]
    assert lit["branch"] == "levente/lit" and lit["maturity"] == "in_progress"
    readme = (out / "README.md").read_text(encoding="utf-8")
    assert "## Módszertani változások" in readme and "[eredményt érinthet]" in readme
    assert "Vezetői kivonat" in readme and "#### levente/lit" in readme and "Literature review" in readme
    assert "Zeus Lab API, read side" in (out / "LOG.md").read_text(encoding="utf-8")

    commit(clone, "docs/ARCHITECTURE.md", "x\n", "Docs: <b>diagram</b>")
    sh(clone, "git", "push", "-q", "origin", "balint-integration")
    sh(clone, "git", "fetch", "-q", "origin")
    DEVLOG["run"](args(clone, out))
    DEVLOG["run"](args(clone, out))
    lines = (out / "entries.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 6
    assert "&lt;b&gt;" in (out / "LOG.md").read_text(encoding="utf-8")      # commit text is not raw HTML


def test_max_commits_leaves_the_rest_for_the_next_run(clone, tmp_path, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    out = tmp_path / "log"
    DEVLOG["run"](args(clone, out, "--max-commits", "2"))
    assert len((out / "entries.jsonl").read_text().splitlines()) == 2
    DEVLOG["run"](args(clone, out, "--max-commits", "2"))
    DEVLOG["run"](args(clone, out, "--max-commits", "2"))
    shas = [json.loads(x)["sha"] for x in (out / "entries.jsonl").read_text().splitlines()]
    assert len(shas) == 5 == len(set(shas))


class FakeMessages:
    """Stands in for client.beta.messages: a note per commit, a digest, and a refusal on request."""

    def __init__(self, refuse=()):
        self.calls, self.refuse = [], refuse

    def parse(self, **kw):
        self.calls.append(kw)
        user = kw["messages"][0]["content"]
        if any(r in user for r in self.refuse):
            return SimpleNamespace(stop_reason="refusal", parsed_output=None, model=kw["model"])
        note = kw["output_format"](dev_bullets=["Adds grade()", " "], lead_line="Gena tries a new grader.",
                                   kind="experiment", maturity="experiment", components=["scorers", "nonsense"],
                                   research_note=" Grades ideas by a trained model instead of a panel. ",
                                   affects_results=True)
        return SimpleNamespace(stop_reason="end_turn", parsed_output=note, model=kw["model"])

    def create(self, **kw):
        self.calls.append(kw)
        return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text="### Összkép\nOK")])


def test_with_a_model(clone, tmp_path, monkeypatch):
    pytest.importorskip("pydantic")             # comes with the anthropic SDK; CI's python-tests has neither
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    msgs = FakeMessages(refuse=("Pin the workflow",))
    client = SimpleNamespace(beta=SimpleNamespace(messages=msgs))
    out = tmp_path / "log"
    DEVLOG["run"](args(clone, out), client=client, now=datetime.now(timezone.utc))
    entries = {e["subject"]: e for e in map(json.loads, (out / "entries.jsonl").read_text().splitlines())}
    g = entries["Try a new idea grader"]
    assert g["model"] == "claude-opus-5-5" and g["dev_bullets"] == ["Adds grade()"]
    assert g["components"] == ["scorers"]                                     # unknown ids are dropped
    assert g["research_note"] == "Grades ideas by a trained model instead of a panel." and g["affects_results"]
    assert entries["Pin the workflow"]["model"] is None                       # declined: from the message
    note_calls = [c for c in msgs.calls if "output_format" in c]
    assert len(note_calls) == 5
    first = next(c for c in note_calls if "Try a new idea grader" in c["messages"][0]["content"])
    assert first["fallbacks"] == "default" and first["output_config"] == {"effort": "low"}
    assert "def grade()" in first["messages"][0]["content"]                    # the diff is in the prompt
    assert "Hungarian" in first["system"]
    readme = (out / "README.md").read_text(encoding="utf-8")
    assert "### Összkép\nOK" in readme and "instead of a panel" in readme
    assert "_Módszertan:_ **[eredményt érinthet]** Grades ideas" in (out / "LOG.md").read_text(encoding="utf-8")
    digest_call = next(c for c in msgs.calls if "output_format" not in c)
    assert "Módszertan és kutatás" in digest_call["messages"][0]["content"]

    msgs.calls.clear()
    DEVLOG["run"](args(clone, out, "--model", "claude-haiku-5-5"), client=client)
    assert msgs.calls == []                     # nothing new: no note, and the digest is kept
