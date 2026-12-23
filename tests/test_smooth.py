"""Smooth's sizing rules on plain numbers. tools/check_smooth.py runs the whole command on real solids."""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import smooth  # noqa: E402


def test_approved_sizes():
    for width, want in ((10, [2, 2.5, 3]), (20, [4, 5, 6])):
        assert [round(smooth.ideal(n, width, math.pi / 2), 6) for n in smooth.LEVELS] == want


def test_size_is_where_stress_and_weight_balance():
    """r minimises weight + stress for any angle: moving away from it either way costs more."""
    for t in (0.6, 1.2, math.pi / 2):
        best = smooth.ideal('Default', 10, t)
        load = min(1, t / (math.pi / 2)) * smooth.SQUARE / smooth.spare(t)
        cost = lambda r: r * r + 4 * load * (0.2 * 10) ** 2.5 / math.sqrt(r)
        assert cost(best) < cost(best * 1.05) and cost(best) < cost(best * 0.95)


def test_refit_for_the_cutter():
    need = 1.6875
    assert smooth.refit(3.0, 6, 2.1, need) == (3.0, True)
    assert smooth.refit(2.0, 6, 1.4, need) == (2.5, True)        # grows to the next half millimetre
    assert smooth.refit(2.0, 2.2, 1.4, need) == (2.0, False)     # no room: a plain arc of the same radius
    assert smooth.refit(1.6, 1.7, 1.1, need) == (need, False)


def test_workable_finds_what_can_be_built():
    calls = []

    def attempt(bad, clash=()):
        def go(some):
            calls.append(1)
            return not set(some) & set(bad) and not set(clash) <= set(some) if clash else not set(some) & set(bad)
        return go
    assert smooth.workable(range(20), attempt([])) == list(range(20)) and len(calls) == 1
    assert smooth.workable(range(20), attempt([7])) == [i for i in range(20) if i != 7]
    good = smooth.workable(range(8), attempt([], (1, 6)))        # fine apart, not together
    assert len(good) == 7 and not {1, 6} <= set(good)
    calls.clear()
    smooth.workable(range(500), attempt(range(500)))
    assert len(calls) <= 30                                      # Fusion is slow: give up in the end


def test_summary():
    todo = [([0], 2.0), ([1], 3.0)]
    assert smooth.summary(todo, {}, 1.24) == '<b>2 corners, 2 to 3 mm</b> · about +1.2 g'
    assert smooth.summary(todo[:1], {smooth.HOLE: 2}, -0.01) == '<b>1 corner, 2 mm</b> · weight stays the same<br>2 left sharp: too close to a hole'
    assert smooth.summary([], {}) == '<b>Nothing to round</b>'
