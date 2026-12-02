"""Property-based tests (hypothesis) for the Explain contribution maths.

These need no scenarios: they state invariants the maths must satisfy for any input.
"""

import math

from hypothesis import given, settings
from hypothesis import strategies as st

from app.explain.contribution import (
    compute_additive_contributions,
    compute_ratio_rate_mix_split,
)

TOL = 2e-3  # contributions are rounded to 4 dp; allow accumulated rounding

SEGMENTS = ["A", "B", "C", "D", "E", "F", "G"]
money = st.integers(0, 10**7).map(lambda v: v / 100.0)


@st.composite
def additive_case(draw: st.DrawFn, min_segments: int = 2):
    keys = draw(st.lists(st.sampled_from(SEGMENTS), min_size=min_segments, unique=True, max_size=7))
    base = {k: draw(money) for k in keys}
    curr = {k: draw(money) for k in keys}
    return base, curr


def _total_delta(base: dict[str, float], curr: dict[str, float]) -> float:
    return sum(curr.values()) - sum(base.values())


@settings(max_examples=200, deadline=None)
@given(additive_case())
def test_contributions_sum_to_total_change(case):
    base, curr = case
    contribs, _, _ = compute_additive_contributions(base, curr)
    assert math.isclose(
        sum(c.contribution_amount for c in contribs), _total_delta(base, curr), abs_tol=TOL
    )


@settings(max_examples=200, deadline=None)
@given(additive_case())
def test_shares_sum_to_one(case):
    base, curr = case
    total = _total_delta(base, curr)
    if abs(total) < 1.0:
        return  # shares are defined against a non-trivial total change
    contribs, _, _ = compute_additive_contributions(base, curr)
    assert math.isclose(sum(c.share_of_change for c in contribs), 1.0, abs_tol=2e-3)


@settings(max_examples=200, deadline=None)
@given(additive_case(), st.integers(2, 50))
def test_scaling_values_leaves_shares_unchanged(case, factor):
    base, curr = case
    if abs(_total_delta(base, curr)) < 1.0:
        return
    a, _, _ = compute_additive_contributions(base, curr)
    b, _, _ = compute_additive_contributions(
        {k: v * factor for k, v in base.items()}, {k: v * factor for k, v in curr.items()}
    )
    sa = {c.segment_value: c.share_of_change for c in a}
    sb = {c.segment_value: c.share_of_change for c in b}
    assert sa.keys() == sb.keys()
    for k in sa:
        assert math.isclose(sa[k], sb[k], abs_tol=2e-3)


@settings(max_examples=200, deadline=None)
@given(additive_case(), st.randoms(use_true_random=False))
def test_segment_order_does_not_change_ranking(case, rnd):
    base, curr = case
    deltas = [abs(curr[k] - base[k]) for k in base]
    if len({round(d, 4) for d in deltas}) != len(deltas):
        return  # ties have no defined order
    order = list(base)
    rnd.shuffle(order)
    a, _, _ = compute_additive_contributions(base, curr)
    b, _, _ = compute_additive_contributions(
        {k: base[k] for k in order}, {k: curr[k] for k in order}
    )
    assert [c.segment_value for c in a] == [c.segment_value for c in b]


@settings(max_examples=200, deadline=None)
@given(additive_case())
def test_adding_all_zero_segment_changes_nothing(case):
    base, curr = case
    a, off_a, has_a = compute_additive_contributions(base, curr)
    b, off_b, has_b = compute_additive_contributions({**base, "ZERO": 0.0}, {**curr, "ZERO": 0.0})
    assert has_a == has_b
    ra = {c.segment_value: (c.contribution_amount, c.share_of_change) for c in a}
    rb = {
        c.segment_value: (c.contribution_amount, c.share_of_change)
        for c in b
        if c.segment_value != "ZERO"
    }
    assert ra == rb
    zero = next(c for c in b if c.segment_value == "ZERO")
    assert zero.contribution_amount == 0.0


@settings(max_examples=200, deadline=None)
@given(additive_case(), st.integers(1, 99), st.integers(1, 99))
def test_splitting_a_segment_keeps_its_total(case, pct_b, pct_c):
    base, curr = case
    target = next(iter(base))
    b_total, c_total = base[target], curr[target]
    b1 = round(b_total * pct_b / 100.0, 2)
    c1 = round(c_total * pct_c / 100.0, 2)
    split_base = {k: v for k, v in base.items() if k != target} | {"X1": b1, "X2": b_total - b1}
    split_curr = {k: v for k, v in curr.items() if k != target} | {"X1": c1, "X2": c_total - c1}
    whole, _, _ = compute_additive_contributions(base, curr)
    split, _, _ = compute_additive_contributions(split_base, split_curr)
    whole_amt = next(c.contribution_amount for c in whole if c.segment_value == target)
    split_amt = sum(c.contribution_amount for c in split if c.segment_value in ("X1", "X2"))
    assert math.isclose(whole_amt, split_amt, abs_tol=TOL)


@settings(max_examples=200, deadline=None)
@given(additive_case())
def test_swapping_baseline_and_current_flips_signs(case):
    base, curr = case
    a, _, _ = compute_additive_contributions(base, curr)
    b, _, _ = compute_additive_contributions(curr, base)
    ma = {c.segment_value: c.contribution_amount for c in a}
    mb = {c.segment_value: c.contribution_amount for c in b}
    for k in ma:
        assert math.isclose(ma[k], -mb[k], abs_tol=TOL)


# ---- ratio metrics -----------------------------------------------------------

den = st.integers(1, 10**5).map(float)
rate = st.integers(0, 10_000).map(lambda v: v / 10_000.0)


@st.composite
def ratio_case(draw: st.DrawFn):
    keys = draw(st.lists(st.sampled_from(SEGMENTS), min_size=2, unique=True, max_size=6))
    bd = {k: draw(den) for k in keys}
    cd = {k: draw(den) for k in keys}
    bn = {k: bd[k] * draw(rate) for k in keys}
    cn = {k: cd[k] * draw(rate) for k in keys}
    return bn, bd, cn, cd


@settings(max_examples=200, deadline=None)
@given(ratio_case())
def test_ratio_rate_plus_mix_identity_has_zero_residual(case):
    bn, bd, cn, cd = case
    contribs, _, _ = compute_ratio_rate_mix_split(bn, bd, cn, cd)
    r0 = sum(bn.values()) / sum(bd.values())
    r1 = sum(cn.values()) / sum(cd.values())
    total = sum((c.rate_effect or 0.0) + (c.mix_effect or 0.0) for c in contribs)
    assert math.isclose(total, r1 - r0, abs_tol=TOL)


@settings(max_examples=200, deadline=None)
@given(ratio_case())
def test_ratio_swap_flips_every_sign(case):
    bn, bd, cn, cd = case
    a, _, _ = compute_ratio_rate_mix_split(bn, bd, cn, cd)
    b, _, _ = compute_ratio_rate_mix_split(cn, cd, bn, bd)
    ma = {c.segment_value: c for c in a}
    mb = {c.segment_value: c for c in b}
    for k, ca in ma.items():
        cb = mb[k]
        assert math.isclose(ca.rate_effect or 0.0, -(cb.rate_effect or 0.0), abs_tol=TOL)
        assert math.isclose(ca.mix_effect or 0.0, -(cb.mix_effect or 0.0), abs_tol=TOL)
        assert math.isclose(ca.contribution_amount, -cb.contribution_amount, abs_tol=TOL)
