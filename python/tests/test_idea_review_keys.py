"""Keys for the evidence-based idea review come from the environment, not from config files."""
import pytest

from zeus.idea_scoring.evidence_based.run_idea_review import _resolve_cli_or_config_api_keys


def test_env_reference_reads_the_key_from_the_environment(monkeypatch):
    monkeypatch.setenv("ZEUS_TEST_REVIEW_KEY", "k-from-env")
    assert _resolve_cli_or_config_api_keys(None, "env:ZEUS_TEST_REVIEW_KEY", ["glm-5.3"]) == "k-from-env"
    assert _resolve_cli_or_config_api_keys(["env:ZEUS_TEST_REVIEW_KEY"], None, ["glm-5.3"]) == "k-from-env"
    assert _resolve_cli_or_config_api_keys(["glm-5.3=env:ZEUS_TEST_REVIEW_KEY"], None, ["glm-5.3"]) == {"glm-5.3": "k-from-env"}
    assert _resolve_cli_or_config_api_keys(None, {"glm-5.3": "env:ZEUS_TEST_REVIEW_KEY"}, ["glm-5.3"]) == {"glm-5.3": "k-from-env"}


def test_literal_keys_still_work_and_a_missing_variable_is_an_error(monkeypatch):
    assert _resolve_cli_or_config_api_keys(["literal-key"], None, ["m"]) == "literal-key"
    assert _resolve_cli_or_config_api_keys(None, None, ["m"]) is None
    monkeypatch.delenv("ZEUS_TEST_MISSING_KEY", raising=False)
    with pytest.raises(ValueError, match="ZEUS_TEST_MISSING_KEY is not set"):
        _resolve_cli_or_config_api_keys(None, "env:ZEUS_TEST_MISSING_KEY", ["m"])
