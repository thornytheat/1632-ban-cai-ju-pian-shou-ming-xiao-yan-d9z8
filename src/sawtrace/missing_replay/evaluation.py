from dataclasses import replace
from statistics import mean

from ..blade_signature.contracts import Signal
from ..blade_signature.service import encode
from ..kerf_ridge.service import score
from ..mill_replay.evaluation import apply_calibration
from .contracts import (
    BASELINE_TOLERANCE,
    JOINT_MASK,
    JOINT_SUPPORT,
    MIN_REPLAY_CASES,
    ImputationPolicy,
    MaskedPaired,
)


def mask_signal(signal: Signal, bank, pattern: tuple[str, ...]) -> Signal:
    """按缺测模式遮去读数后重新编码；晚到补录在入账裁决前不会出现在这里。"""
    readings = dict(signal.record.reported)
    for field in pattern:
        readings[field] = None
    masked_record = replace(signal.record, reported=readings)
    return encode(masked_record, bank)


def replay_pair(signal, bank, model, calibration, label, pattern):
    masked = mask_signal(signal, bank, pattern)
    full_predicted = apply_calibration(score(model, signal), calibration)
    masked_predicted = apply_calibration(score(model, masked), calibration)
    incumbent = score(model, signal, baseline=True)
    return MaskedPaired(
        signal.record.case_id,
        signal.record.group,
        pattern,
        label.value,
        full_predicted,
        masked_predicted,
        incumbent,
        label.occurred,
    )


def average_error(rows, attr):
    losses = [
        abs(row.actual - getattr(row, attr)) for row in rows if row.occurred
    ]
    return mean(losses) if losses else None


def build_policy(group, pattern, rows, joint_support):
    observed = [row for row in rows if row.occurred]
    count = len(observed)
    imputation_mae = average_error(observed, "masked_predicted")
    baseline_mae = average_error(observed, "incumbent")
    full_mae = average_error(observed, "full_predicted")
    support = joint_support.get(group, 0)
    if pattern == JOINT_MASK and support < JOINT_SUPPORT:
        trusted, reason, source = (
            False,
            "JOINT_MISSING_WITHOUT_PRECEDENT",
            "incumbent",
        )
    elif count == 0:
        trusted, reason, source = False, "NO_REPLAY_EVIDENCE", "incumbent"
    elif count < MIN_REPLAY_CASES:
        trusted, reason, source = False, "REPLAY_SUPPORT_TOO_SMALL", "incumbent"
    elif (
        imputation_mae is not None
        and baseline_mae is not None
        and imputation_mae <= baseline_mae + BASELINE_TOLERANCE
    ):
        trusted, reason, source = True, "IMPUTATION_REPLAY_PASSED", "trained"
    else:
        trusted, reason, source = (
            False,
            "IMPUTATION_ABOVE_BASELINE",
            "incumbent",
        )
    return ImputationPolicy(
        group,
        pattern,
        trusted,
        reason,
        len(rows),
        count,
        imputation_mae,
        baseline_mae,
        full_mae,
        support,
        source,
    )
