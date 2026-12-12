import math

import numpy as np
from scipy import stats as st

from zeus.stats import holm, paired, welch


def test_welch_matches_scipy():
    rng = np.random.default_rng(1)
    a, b = rng.integers(1, 5, 80).astype(float), rng.integers(1, 5, 60).astype(float)
    r = welch(a, b)
    ref = st.ttest_ind(a, b, equal_var=False)
    assert math.isclose(r["t"], ref.statistic, rel_tol=1e-10)
    assert math.isclose(r["p"], ref.pvalue, rel_tol=1e-10)
    assert r["ci_low"] < r["diff"] < r["ci_high"]


def test_paired_matches_scipy():
    rng = np.random.default_rng(2)
    a, b = rng.integers(1, 5, 50).astype(float), rng.integers(1, 5, 50).astype(float)
    r = paired(a - b)
    ref = st.ttest_rel(a, b)
    assert math.isclose(r["t"], ref.statistic, rel_tol=1e-10)
    assert math.isclose(r["p"], ref.pvalue, rel_tol=1e-10)


def test_zero_variance_gives_nan_not_error():
    r = welch(np.array([2.0] * 10), np.array([2.0] * 10))
    assert math.isnan(r["p"]) and r["diff"] == 0


def test_holm():
    # values from R: p.adjust(c(0.01, 0.04, 0.03, NA), "holm")
    out = holm([0.01, 0.04, 0.03, float("nan")])
    assert np.allclose(out[:3], [0.03, 0.06, 0.06]) and math.isnan(out[3])
