"""Ladder-step counts. These are the worked examples, not live prices."""

from ladder import ticks_down, ticks_required


def test_step_counts_match_the_ladder() -> None:
    assert ticks_down(2.20, 2.12) == 4
    assert ticks_down(2.20, 2.04) == 8
    assert ticks_down(1.96, 1.83) == 13
    assert ticks_down(1.80, 1.74) == 6
    assert ticks_down(3.50, 3.30) == 4
    assert ticks_down(3.50, 3.15) == 7
    assert ticks_down(3.20, 2.90) == 9
    assert ticks_down(8.20, 7.60) == 3
    assert ticks_down(8.20, 7.40) == 4
    assert ticks_down(20.0, 19.5) == 1
    assert ticks_down(25.0, 23.0) == 2
    assert ticks_down(2.04, 2.20) == 0


def test_required_steps_follow_the_price_band() -> None:
    assert ticks_required(1.80) == 6
    assert ticks_required(2.00) == 4
    assert ticks_required(2.20) == 4
    assert ticks_required(3.50) == 4
    assert ticks_required(5.0) == 3
    assert ticks_required(8.2) == 3
    assert ticks_required(15.0) == 2
    assert ticks_required(20.0) == 2
    assert ticks_required(34.0) == 2
    assert ticks_required(60.0) == 2
    assert ticks_required(120.0) is None


def test_one_step_on_a_wide_rung_is_not_enough() -> None:
    # From 20.0 the first step down is 0.50, so 19.5 is one step, not two.
    assert ticks_down(20.0, 19.5) == 1
    assert ticks_required(20.0) == 2
    assert ticks_down(25.0, 24.0) == 1
    assert ticks_required(25.0) == 2
