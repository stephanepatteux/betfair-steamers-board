"""Betfair price ladder, used to count a shorten in steps rather than percent.

The step size changes with the odds. Counting steps is the comparison.
A percent of the odds is not: one step at 20.0 is already 5%.
"""

from __future__ import annotations

# Upper bound of each band, and the step used while the price is inside it.
# At a boundary, a downward step uses the smaller band. 2.00 goes to 1.99,
# not to 1.98. The ladder stops at 100 here because that is the last band
# the steamer rule was set for.
_BANDS: tuple[tuple[float, float], ...] = (
    (2.0, 0.01),
    (3.0, 0.02),
    (4.0, 0.05),
    (6.0, 0.1),
    (10.0, 0.2),
    (20.0, 0.5),
    (30.0, 1.0),
    (50.0, 2.0),
    (100.0, 5.0),
)

# Steps required before a shorten counts, keyed by the price 10 minutes ago.
# The count falls as the step gets bigger.
_REQUIRED: tuple[tuple[float, int], ...] = (
    (2.0, 6),
    (3.0, 4),
    (4.0, 4),
    (6.0, 3),
    (10.0, 3),
    (20.0, 2),
    (30.0, 2),
    (50.0, 2),
    (100.0, 2),
)


def step_down(price: float) -> float | None:
    """Size of the next step below `price`, or None outside the ladder."""
    if price <= 1.01 or price > 100:
        return None
    for upper, step in _BANDS:
        if price <= upper:
            return step
    return None


def ticks_required(price: float) -> int | None:
    """How many downward steps a shorten from `price` must cover."""
    if price <= 1.01 or price > 100:
        return None
    for upper, required in _REQUIRED:
        if price < upper or (upper == 100 and price <= 100):
            return required
    return None


def ticks_down(old: float, new: float) -> int | None:
    """Whole downward steps from `old` to `new`.

    None when the prices are off the ladder or `new` is not a whole number
    of steps below `old`. A drift, or an unchanged price, is 0.
    """
    if old <= 1.01 or old > 100 or new <= 1.0:
        return None
    old = round(float(old), 2)
    new = round(float(new), 2)
    if new > old:
        return 0
    if new == old:
        return 0
    steps = 0
    price = old
    while price - new > 1e-9:
        step = step_down(price)
        if step is None:
            return None
        nxt = round(price - step, 2)
        if nxt >= price or nxt + 1e-9 < new:
            return None
        price = nxt
        steps += 1
        if steps > 1000:
            return None
    return steps
