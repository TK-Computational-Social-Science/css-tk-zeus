from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def study_path():
    return ROOT / "examples" / "phoneless_schools" / "study.yaml"


@pytest.fixture
def population_path():
    return ROOT / "examples" / "population_synthetic_us.csv"


@pytest.fixture
def models_path():
    return str(ROOT / "models.yaml")
