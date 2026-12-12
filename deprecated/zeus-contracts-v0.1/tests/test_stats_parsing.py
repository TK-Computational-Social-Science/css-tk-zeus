from __future__ import annotations

import numpy as np
import pytest
from conftest import make_study
from scipy import stats as sps

from zeus.parsing import parse_answer, parse_json_object
from zeus.stats import correlation, p_adjust, paired_ttest, welch_ttest

STUDY = make_study()


def test_welch_matches_scipy():
    rng = np.random.default_rng(0)
    a, b = rng.normal(2, 1, 40), rng.normal(2.5, 1.3, 55)
    res = welch_ttest(a, b)
    ref = sps.ttest_ind(a, b, equal_var=False)
    assert res["t"] == pytest.approx(ref.statistic) and res["p"] == pytest.approx(ref.pvalue)
    ci = ref.confidence_interval()
    assert (res["ci_low"], res["ci_high"]) == pytest.approx((ci.low, ci.high))


def test_paired_matches_scipy():
    rng = np.random.default_rng(1)
    a = rng.normal(2, 1, 30)
    b = a + rng.normal(0.3, 0.5, 30)
    res = paired_ttest(a, b)
    ref = sps.ttest_rel(a, b)
    assert res["t"] == pytest.approx(ref.statistic) and res["p"] == pytest.approx(ref.pvalue)


def test_zero_variance_does_not_produce_nan():
    """LLM respondents often all give the same answer; results must stay JSON-safe."""
    res = welch_ttest([2, 2, 2], [2, 2, 2])
    assert res["diff"] == 0 and res["se"] == 0 and res["p"] is None and res["t"] is None


def test_p_adjust():
    assert p_adjust([0.01, 0.04, 0.03], "holm") == pytest.approx([0.03, 0.06, 0.06])
    assert p_adjust([0.01, None, 0.3], "bonferroni") == [pytest.approx(0.02), None, pytest.approx(0.6)]


def test_correlation_degenerate():
    assert correlation([1, 2], [3, 4])["r"] is None
    assert correlation([1, 2, 3, 4], [2, 4, 6, 9], "spearman")["r"] == pytest.approx(1.0)


@pytest.mark.parametrize("text,code,status", [
    ('{"answer": 2}', 2, "ok"),
    ('```json\n{"answer": "3"}\n```', 3, "ok"),
    ("Sure! {answer: 1,}", 1, "ok"),
    ('<think>1 or 4?</think>{"answer": 4}', 4, "ok"),
    ('{"answer": "Somewhat support keeping phones"}', 3, "ok"),
    ("Answer: 2", 2, "recovered"),
    ("4", 4, "recovered"),
    ("I would say I somewhat support a phone-free school.", 2, "recovered"),
])
def test_parse_answer_valid(text, code, status):
    r = parse_answer(text, STUDY)
    assert (r.status, r.value) == (status, code)


@pytest.mark.parametrize("text,err", [
    ("", "empty"),
    ('{"answer": 7}', "invalid answer"),
    ('{"answer": 2.5}', "invalid answer"),
    ("Strongly support a phone-free school, or somewhat support a phone-free school.", "ambiguous"),
    ("I cannot answer surveys.", "no JSON"),
    ("<think>still thinking", "unterminated"),
])
def test_parse_answer_never_fabricates(text, err):
    r = parse_answer(text, STUDY)
    assert r.status == "failed" and r.value is None and err in r.error


def test_parse_json_with_braces_in_strings():
    obj, method = parse_json_object('Here: {"summary": "uses {curly} braces", "overall": 7}')
    assert obj == {"summary": "uses {curly} braces", "overall": 7} and method == "json"
