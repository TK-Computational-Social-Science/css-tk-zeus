"""The store every test gets."""
from __future__ import annotations

import os

import pytest

from zeus_lab import schema as s
from zeus_lab import store


@pytest.fixture
def engine(tmp_path):
    """A fresh store: SQLite in a temporary folder, or the Postgres database named in ZEUS_LAB_TEST_DB
    (CI job platform), emptied first."""
    url = os.environ.get("ZEUS_LAB_TEST_DB")
    if not url:
        return store.connect(f"sqlite:///{tmp_path / 'lab.db'}")
    engine = store.connect(url, create=False)
    s.metadata.drop_all(engine)
    s.metadata.create_all(engine)
    return engine
