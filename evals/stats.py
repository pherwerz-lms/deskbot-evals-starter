"""Ranges for pass rates, by resampling the cases (the bootstrap of module 8)."""

import random


def middle_95(values):
    """The lowest and highest of the middle 95% of a list of numbers."""
    values = sorted(values)
    count = len(values)
    return values[int(count * 0.025)], values[int(count * 0.975) - 1]


def interval(results, rounds=2000, seed=1):
    """The range of the pass rate for a list of True and False."""
    rng = random.Random(seed)
    size = len(results)
    return middle_95([sum(rng.choices(results, k=size)) / size for _ in range(rounds)])


def compare(old, new, rounds=2000, seed=1):
    """Two dictionaries from case id to True or False, over the same cases."""
    ids = sorted(old)
    steps = [new[case] - old[case] for case in ids]
    rng = random.Random(seed)
    size = len(steps)
    low, high = middle_95([sum(rng.choices(steps, k=size)) / size for _ in range(rounds)])
    return {
        "fixed": [case for case in ids if new[case] and not old[case]],
        "broken": [case for case in ids if old[case] and not new[case]],
        "difference": sum(steps) / size,
        "low": low,
        "high": high,
    }
