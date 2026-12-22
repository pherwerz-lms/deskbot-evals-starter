"""Decides whether a change may merge."""


def gate(rates, thresholds):
    """Returns (may merge, the checks below their threshold, in the thresholds' order)."""
    below = [name for name, least in thresholds.items() if rates.get(name, 0) < least]
    return not below, below
