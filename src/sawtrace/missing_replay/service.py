from collections import defaultdict

from ..cut_batches.service import known_labels
from ..settings import CRITICAL_FIELDS
from .contracts import (
    IMPUTABLE_FIELDS,
    JOINT_MASK,
    MASK_PATTERNS,
    ImputationVerdict,
    MissingAudit,
)
from .evaluation import build_policy, replay_pair


def joint_missing_support(history_signals):
    """训练冻结数据里各业务组实际出现过的电流+锯齿同缺先例数。"""
    support = defaultdict(int)
    wanted = set(JOINT_MASK)
    for signal in history_signals:
        if wanted <= set(signal.missing):
            support[signal.record.group] += 1
    return dict(support)


def audit(signals, intake, bounds, model, bank, calibration):
    """独立回放：同一笔齐全单对照齐全估值与遮去读数后的估值。

    只取主回放验证折内、参考日前已确认结果的齐全单据；晚到补录结果按
    `known_labels` 的时点过滤排除，不计入当时已知证据。
    """
    labels = known_labels(intake, bounds.snapshot - 1)
    rows = []
    for item in signals:
        if not (bounds.calibrate_before <= item.record.day < bounds.validate_before):
            continue
        if item.record.arrived > bounds.snapshot - 1 or item.missing:
            # 回放母体必须是齐全单：遮去是分析动作，不能拿真缺测单假装齐全。
            continue
        label = labels.get(item.record.case_id)
        if label is None:
            continue
        for pattern in MASK_PATTERNS:
            rows.append(replay_pair(item, bank, model, calibration, label, pattern))
    joint = joint_missing_support(
        [
            item
            for item in signals
            if item.record.day < bounds.train_before
            and item.record.arrived < bounds.train_before
        ]
    )
    grouped = defaultdict(list)
    for row in rows:
        grouped[(row.group, row.pattern)].append(row)
    policies = tuple(
        build_policy(group, pattern, grouped[(group, pattern)], joint)
        for group in sorted({row.group for row in rows})
        for pattern in MASK_PATTERNS
        if grouped[(group, pattern)]
    )
    return MissingAudit(
        policies,
        tuple(rows),
        joint,
        (bounds.calibrate_before, bounds.validate_before - 1),
        bounds.snapshot - 1,
    )


def _lookup(audit_report, group, pattern):
    for policy in audit_report.policies:
        if policy.group == group and policy.pattern == pattern:
            return policy
    return None


def missing_pattern(signal):
    """单据实际缺测中属于可补估范围的组合；含关键缺测时不做补估。"""
    missing = set(signal.missing)
    if missing & CRITICAL_FIELDS:
        return None
    imputable = tuple(sorted(missing & IMPUTABLE_FIELDS))
    return imputable if imputable else None


def verdict(signal, audit_report):
    """对实时缺测单查同组同模式的回放策略；关键缺测不进入补估路径。"""
    pattern = missing_pattern(signal)
    if pattern is None:
        return None
    policy = _lookup(audit_report, signal.record.group, pattern)
    if policy is None:
        return ImputationVerdict(
            pattern,
            False,
            "NO_REPLAY_EVIDENCE",
            "incumbent",
            None,
        )
    return ImputationVerdict(
        pattern,
        policy.trusted,
        policy.reason,
        policy.chosen_source,
        policy,
    )


def audit_card(audit_report):
    return {
        "holdout_days": list(audit_report.holdout_days),
        "label_cutoff": audit_report.label_cutoff,
        "joint_missing_support": audit_report.joint_support,
        "policies": [
            {
                "group": policy.group,
                "pattern": list(policy.pattern),
                "trusted": policy.trusted,
                "reason": policy.reason,
                "chosen_source": policy.chosen_source,
                "replay_cases": policy.replay_cases,
                "observed_cases": policy.observed_cases,
                "imputation_mae": policy.imputation_mae,
                "baseline_mae": policy.baseline_mae,
                "full_record_mae": policy.full_mae,
                "joint_support": policy.joint_support,
            }
            for policy in audit_report.policies
        ],
        "replay_rows": [
            {
                "case_id": row.case_id,
                "group": row.group,
                "pattern": list(row.pattern),
                "actual": row.actual,
                "full_predicted": row.full_predicted,
                "masked_predicted": row.masked_predicted,
                "incumbent": row.incumbent,
            }
            for row in audit_report.replay_rows
        ],
    }
