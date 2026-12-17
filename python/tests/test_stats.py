import math

import numpy as np
import pytest
from scipy import stats as st

from zeus.stats import (bf_conclusion, holm, log_bf_half_normal, paired, robustness_region,
                        room_to_move, welch)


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


# Bayes factors: examples worked in Dienes (2019), "How do I know what my theory predicts?"
# (half-normal H1 with mode 0; observed mean difference, its SE, the H1 scale; BF in the paper).
# Shared with r/tests/testthat/test-zeus.R.
DIENES = [  # name, obs, se, scale, paper's BF
    ("polyamory, room to move", -0.05, 0.11, 0.58, 0.13),
    ("Stroop, room to move", 114, 21, 56, 2.86e5),
    ("time shift, ratio of scales", 0.59, 0.26, 1.25, 4.74),
    ("marital distress, ratio of scales", 0.03, 0.02, 0.17, 0.66),
    ("thought suppression, ratio of means", -5.7, 7.4, 8.5, 0.43),
    ("autism, room to move", 2, 7.8, 5, 0.94),
]


@pytest.mark.parametrize("name,obs,se,scale,paper", DIENES)
def test_bayes_factor_reproduces_dienes_2019(name, obs, se, scale, paper):
    bf = math.exp(log_bf_half_normal(obs, se, scale))
    assert math.isclose(bf, paper, rel_tol=0.05), (name, bf)


def test_bayes_factor_conclusions_and_edge_cases():
    assert bf_conclusion(log_bf_half_normal(114, 21, 56)) == "H1"
    assert bf_conclusion(log_bf_half_normal(-0.05, 0.11, 0.58)) == "H0"
    assert bf_conclusion(log_bf_half_normal(2, 7.8, 5)) == "insensitive"
    assert math.isnan(log_bf_half_normal(1, 0, 1)) and bf_conclusion(float("nan")) == ""
    assert math.isfinite(log_bf_half_normal(50, 0.01, 1))          # no overflow in log space


def test_robustness_region_matches_dienes_2019():
    # paper: RR [0.16, 2.1] for the time-shift slope (max 2.5) and [0, 0.35] for marital distress
    lo, hi = robustness_region(0.59, 0.26, 1.25, 2.5)
    assert 0.15 <= lo <= 0.18 and 2.1 <= hi <= 2.2
    lo, hi = robustness_region(0.03, 0.02, 0.17, 0.33)
    assert lo == 0 and 0.33 <= hi <= 0.36
    assert robustness_region(-0.05, 0.11, 0.58, 1.15)[1] == math.inf


def test_room_to_move():
    assert room_to_move(1.6, +1, 4) == pytest.approx(2.4)   # higher codes = toward the goal
    assert room_to_move(1.6, -1, 4) == pytest.approx(0.6)   # lower codes = toward the goal
