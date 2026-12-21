"""Who is alive in each plan year: one person, or a couple's four states.

Survival curves come from rbd.mortality: element i is the chance the person is
alive at the end of plan year i. Lifetimes are treated as independent.
"""

from __future__ import annotations


def household_states(curves: list[list[float]]) -> list[dict[str, float]]:
    """For each year, the chance of each state.

    One person: alive, dead. A couple: both alive, only the first person
    (only_0), only the second (only_1), none.
    """
    if len(curves) == 1:
        return [{"alive": s, "dead": 1.0 - s} for s in curves[0]]
    if len(curves) != 2:
        raise ValueError("a household is one person or two")
    return [{"both": a * b, "only_0": a * (1 - b), "only_1": (1 - a) * b,
             "none": (1 - a) * (1 - b)} for a, b in zip(*curves)]


def first_death_weights(curves: list[list[float]]) -> list[list[float]]:
    """weights[d][i]: chance that one partner died in year d and the other is alive in year i.

    Zero for i before d. Summed over d up to i, it is the widowed share in year i.
    A household of one has no survivor, so every weight is zero.
    """
    n = len(curves[0])
    weights = [[0.0] * n for _ in range(n)]
    if len(curves) == 1:
        return weights
    for died, survivor in ((curves[0], curves[1]), (curves[1], curves[0])):
        for d in range(n):
            dies_in_d = (1.0 if d == 0 else died[d - 1]) - died[d]
            for i in range(d, n):
                weights[d][i] += dies_in_d * survivor[i]
    return weights
