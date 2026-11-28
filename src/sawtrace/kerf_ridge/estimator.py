from math import fsum, sqrt
from statistics import mean

from .linear_math import dot, penalized_fit


def _edge_profile(signal):
    work, amperage, teeth, cut = signal.normalized
    return (
        1.0,
        work,
        amperage,
        teeth,
        cut,
        work * max(0, amperage) * 0.32,
        teeth * cut * 0.28,
    )


def _fit(rows, penalty):
    entries = [_edge_profile(row.signal) for row in rows]
    labels = [row.y for row in rows]
    weights = [1 / (1 + max(0, len(row.signal.missing) - 1) * 0.6) for row in rows]
    return penalized_fit(entries, labels, weights, penalty)


def train(rows):
    boundary = rows[max(1, int(0.72 * len(rows)))].signal.record.day
    earliest = [row for row in rows if row.signal.record.day < boundary]
    tail = [row for row in rows if row.signal.record.day >= boundary]
    penalty_errors = {}
    if len(earliest) >= 12 and tail:
        for penalty in (1.4, 5.5, 18.0, 39.0):
            beta = _fit(earliest, penalty)
            penalty_errors[penalty] = mean(
                (row.y - dot(_edge_profile(row.signal), beta)) ** 2 for row in tail
            )
    chosen = min(penalty_errors, key=penalty_errors.get) if penalty_errors else 5.5
    coefficients = _fit(rows, chosen)
    return {
        "wear_fit": coefficients,
        "penalty": chosen,
        "ordered_replay": {str(p): sqrt(m) for p, m in penalty_errors.items()},
        "squared_weight_norm": fsum(b * b for b in coefficients[1:]),
    }


def infer(state, signal):
    return dot(_edge_profile(signal), state["wear_fit"])


def explain(state):
    return state
