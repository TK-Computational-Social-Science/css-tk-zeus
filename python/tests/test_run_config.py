import json
import subprocess
import sys
from shutil import copyfile

import yaml

from .conftest import ROOT


def launch(config, cwd):
    return subprocess.run([sys.executable, str(ROOT / "tools" / "run_zeus.py"), str(config)],
                          cwd=cwd, capture_output=True, text=True, timeout=60)


def test_run_config_launches_pipeline_and_saves_config(tmp_path, population_path, models_path):
    config_dir = tmp_path / "configs"
    config_dir.mkdir()
    copyfile(population_path, config_dir / "population.csv")
    config = config_dir / "trial.yaml"
    settings = yaml.safe_load((ROOT / "configs" / "phoneless_schools.yaml").read_text())
    settings.update(population="population.csv", models=models_path, prompts_dir=str(ROOT / "prompts"),
                    generators=["mock-a"], reviewers=["mock-b"], respondents=["mock-c"],
                    n_personas=36, top_k=2, iterate_attempts=0)
    config.write_text(yaml.safe_dump(settings), encoding="utf-8")

    result = launch(config, tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr
    (run,) = (tmp_path / "runs").iterdir()
    assert (run / "run_config.yaml").read_bytes() == config.read_bytes()
    assert (run / "analysis.csv").is_file()
    assert (run / "plots").is_dir()
    calls = [json.loads(line) for line in (run / "calls.jsonl").read_text().splitlines()]
    assert [call["stage"] for call in calls[:2]] == ["ideas:propose_mechanisms", "ideas:design_experiments"]

    settings["max_calls"] = 1
    config.write_text(yaml.safe_dump(settings), encoding="utf-8")
    result = launch(config, tmp_path)
    assert result.returncode == 1 and "budget left" in result.stderr
    (stopped,) = set((tmp_path / "runs").iterdir()) - {run}
    assert (stopped / "run_config.yaml").read_bytes() == config.read_bytes()
    assert not (stopped / "analysis.csv").exists()


def test_starter_config_requires_a_population_file(tmp_path):
    result = launch(ROOT / "configs" / "phoneless_schools.yaml", tmp_path)
    assert result.returncode == 1
    assert "set population" in result.stderr
    assert not (tmp_path / "runs").exists()
