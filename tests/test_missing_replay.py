import random
from dataclasses import replace

from sawtrace.cut_batches.service import known_labels, stage
from sawtrace.blade_signature.service import encode, learn_bank
from sawtrace.kerf_ridge.service import fit
from sawtrace.mill_replay.service import backcheck, split
from sawtrace.settings import DEFAULT_DAY, FIELD_BOUNDS, GROUPS
from sawtrace.missing_replay.contracts import JOINT_MASK, MaskedPaired
from sawtrace.missing_replay.evaluation import build_policy, mask_signal
from sawtrace.missing_replay.service import (
    audit,
    joint_missing_support,
    missing_pattern,
    verdict,
)


def _midpoints():
    return {
        key: (0.0 if bounds == (0, 1) else sum(bounds) / 2)
        for key, bounds in FIELD_BOUNDS.items()
    }


def _wear(readings):
    # 与岭回归特征方向一致的合成真值，保证齐全单回放有信号。
    return (
        28
        + readings["metres"] / 120
        + readings["current"] * 0.55
        + (99 - readings["teeth"]) * 0.5
        + readings["hardness"] * 1.8
        + (readings["kerf"] - 2.1) * 6
    )


def synthetic_packet(seed=7, *, joint_precedent_group=None, joint_precedents=8):
    rng = random.Random(seed)
    observations, outcomes = [], []

    def make(case_id, group, day, missing=()):
        readings = _midpoints()
        readings.update(
            metres=rng.uniform(1200, 5200),
            current=rng.uniform(14, 46),
            teeth=rng.uniform(38, 95),
            hardness=rng.uniform(1.5, 7.5),
            kerf=rng.uniform(2.4, 5.4),
            gap=rng.uniform(25, 70),
            frozen=0,
        )
        for field in missing:
            readings[field] = None
        observations.append(
            {
                "case_id": case_id,
                "group": group,
                "day": day,
                "arrived": day,
                "revision": 1,
                "clock": rng.randrange(0, 90),
                "measurements": readings,
            }
        )
        return readings

    seq = 0

    def next_id(prefix):
        nonlocal seq
        seq += 1
        return f"QA-{prefix}-{seq:03d}"

    # 训练折（train_before = 81）：每组合成全齐历史。
    for group in GROUPS:
        for _ in range(46):
            day = rng.randrange(20, 78)
            readings = make(next_id("TR"), group, day)
            outcomes.append(
                {
                    "case_id": observations[-1]["case_id"],
                    "available": day + 4,
                    "value": round(_wear(readings), 4),
                    "occurred": True,
                }
            )
    # 同缺先例只放在指定组的训练冻结数据里。
    if joint_precedent_group is not None:
        for _ in range(joint_precedents):
            day = rng.randrange(20, 78)
            make(next_id("JM"), joint_precedent_group, day, missing=JOINT_MASK)

    # 校准折（81 至 109）：保证主回放门限有足够已确认样本。
    for group in GROUPS:
        for _ in range(12):
            day = rng.randrange(82, 108)
            readings = make(next_id("CA"), group, day)
            outcomes.append(
                {
                    "case_id": observations[-1]["case_id"],
                    "available": day + 3,
                    "value": round(_wear(readings), 4),
                    "occurred": True,
                }
            )
    # 独立回放折（110 至 132）：齐全单，标签在快照日前确认。
    for group in GROUPS:
        for _ in range(12):
            day = rng.randrange(110, 132)
            readings = make(next_id("RP"), group, day)
            outcomes.append(
                {
                    "case_id": observations[-1]["case_id"],
                    "available": day + 4,
                    "value": round(_wear(readings), 4),
                    "occurred": True,
                }
            )
    # 候选段（133 至快照日）：结果尚未确认，不进入任何回放。
    for group in GROUPS:
        for _ in range(6):
            make(next_id("LIVE"), group, rng.randrange(133, DEFAULT_DAY + 1))
    return {"observations": observations, "outcomes": outcomes}


def _audited(packet, as_of=DEFAULT_DAY):
    bounds = split(as_of)
    intake = stage(packet, as_of)
    historical = stage(packet, bounds.train_before - 1)
    bank = learn_bank(historical.observations, bounds.train_before)
    signals = [encode(row, bank) for row in intake.observations]
    history = [encode(row, bank) for row in historical.observations]
    model = fit(history, known_labels(historical, bounds.train_before - 1))
    assessment = backcheck(signals, intake, bounds, model)
    report = audit(signals, intake, bounds, model, bank, assessment.calibration)
    return bank, model, signals, history, bounds, intake, report


def test_masking_reencodes_without_touching_original(learning):
    _, _, bank, signals, _, _ = learning
    full = next(item for item in signals if not item.missing)
    masked = mask_signal(full, bank, JOINT_MASK)
    assert set(masked.missing) >= set(JOINT_MASK)
    assert not full.missing
    # 其余读数保持不变。
    for field in ("metres", "kerf", "hardness"):
        assert masked.record.reported[field] == full.record.reported[field]


def test_joint_pattern_requires_co_missing_precedent_even_when_replay_wins():
    rows = [
        MaskedPaired(f"c{i}", "胶合板", JOINT_MASK, 100, 90, 92, 120, True)
        for i in range(8)
    ]
    policy = build_policy("胶合板", JOINT_MASK, rows, {})
    assert not policy.trusted
    assert policy.reason == "JOINT_MISSING_WITHOUT_PRECEDENT"
    assert policy.chosen_source == "incumbent"
    # 回放本身补估误差（8）优于基线（20），但同缺证据不足仍驳回。
    assert policy.imputation_mae < policy.baseline_mae
    backed = build_policy("胶合板", JOINT_MASK, rows, {"胶合板": 6})
    assert backed.trusted and backed.reason == "IMPUTATION_REPLAY_PASSED"


def test_imputation_above_group_baseline_falls_back_to_baseline():
    rows = [
        MaskedPaired(f"c{i}", "硬木拼板", ("teeth",), 100, 96, 88, 97, True)
        for i in range(6)
    ]
    policy = build_policy("硬木拼板", ("teeth",), rows, {})
    assert not policy.trusted and policy.reason == "IMPUTATION_ABOVE_BASELINE"
    assert policy.chosen_source == "incumbent"
    good = [
        MaskedPaired(f"d{i}", "硬木拼板", ("teeth",), 100, 96, 95, 90, True)
        for i in range(6)
    ]
    assert build_policy("硬木拼板", ("teeth",), good, {}).trusted


def test_thin_replay_and_no_evidence_are_explicit():
    rows = [MaskedPaired("a", "中纤板", ("kerf",), 10, 9, 9.4, 12, True)]
    policy = build_policy("中纤板", ("kerf",), rows, {})
    assert not policy.trusted and policy.reason == "REPLAY_SUPPORT_TOO_SMALL"
    empty = build_policy("中纤板", ("kerf",), [], {})
    assert empty.reason == "NO_REPLAY_EVIDENCE" and not empty.trusted


def test_replay_only_uses_complete_holdout_cases_visible_at_cutoff():
    packet = synthetic_packet()
    bank, model, signals, history, bounds, intake, report = _audited(packet)
    # 同缺先例为零：所有组的同缺策略必须驳回。
    assert report.joint_support == {}
    joint = [p for p in report.policies if p.pattern == JOINT_MASK]
    assert joint and all(not p.trusted for p in joint)
    # 回放母体全部是齐全单，且落在独立验证折内。
    days = {
        item.record.day
        for item in signals
        if bounds.calibrate_before <= item.record.day < bounds.validate_before
    }
    replayed = {row.case_id for row in report.replay_rows}
    complete = {
        item.record.case_id
        for item in signals
        if item.record.case_id in replayed
    }
    assert complete and all(
        item.record.case_id not in replayed or not item.missing for item in signals
    )
    assert min(days) >= report.holdout_days[0]
    # 每个模式配对齐全/遮去两份估值，可独立回放对照。
    first = report.replay_rows[0]
    assert set(first.__dataclass_fields__) >= {
        "full_predicted",
        "masked_predicted",
        "incumbent",
    }


def test_late_correction_is_excluded_from_replay_evidence():
    packet = synthetic_packet()
    bank, model, signals, history, bounds, intake, report = _audited(packet)
    target = next(
        row.case_id
        for row in report.replay_rows
        if row.group == GROUPS[0] and row.pattern == ("kerf",)
    )
    # 快照日后才到的补录结果不可见，不能改变当时回放。
    packet["outcomes"].append(
        {
            "case_id": target,
            "available": DEFAULT_DAY + 5,
            "value": 999.0,
            "occurred": True,
        }
    )
    _, _, _, _, _, _, later = _audited(packet)
    before = {(r.case_id, r.pattern): r.actual for r in report.replay_rows}
    after = {(r.case_id, r.pattern): r.actual for r in later.replay_rows}
    assert before == after


def test_joint_missing_live_case_is_blocked_without_precedent():
    packet = synthetic_packet()
    bank, model, signals, history, bounds, intake, report = _audited(packet)
    live = next(
        item
        for item in signals
        if item.record.group == GROUPS[0]
        and bounds.validate_before <= item.record.day <= DEFAULT_DAY
        and not item.missing
    )
    joint_live = replace(
        live.record,
        reported={**live.record.reported, "current": None, "teeth": None},
    )
    joint_signal = encode(joint_live, bank)
    result = verdict(joint_signal, report)
    assert result is not None and not result.trusted
    assert result.reason == "JOINT_MISSING_WITHOUT_PRECEDENT"
    assert result.chosen_source == "incumbent"


def test_joint_missing_trusted_when_precedent_and_replay_exist():
    packet = synthetic_packet(joint_precedent_group=GROUPS[0])
    bank, model, signals, history, bounds, intake, report = _audited(packet)
    assert joint_missing_support(history).get(GROUPS[0]) == 8
    policy = next(
        p
        for p in report.policies
        if p.group == GROUPS[0] and p.pattern == JOINT_MASK
    )
    assert policy.joint_support == 8 and policy.trusted
    live = next(
        item
        for item in signals
        if item.record.group == GROUPS[0]
        and bounds.validate_before <= item.record.day <= DEFAULT_DAY
        and not item.missing
    )
    joint_live = replace(
        live.record,
        reported={**live.record.reported, "current": None, "teeth": None},
    )
    result = verdict(encode(joint_live, bank), report)
    assert result.trusted and result.chosen_source == "trained"
    assert result.policy is not None and result.policy.joint_support == 8


def test_critical_missingness_skips_imputation_path():
    packet = synthetic_packet()
    bank, model, signals, history, bounds, intake, report = _audited(packet)
    live = next(item for item in signals if not item.missing)
    critical = replace(
        live.record, reported={**live.record.reported, "metres": None}
    )
    assert missing_pattern(encode(critical, bank)) is None
    assert verdict(encode(critical, bank), report) is None


def test_single_missing_patterns_are_evaluated_per_group():
    packet = synthetic_packet()
    *_, report = _audited(packet)
    patterns = {p.pattern for p in report.policies}
    assert ("kerf",) in patterns and ("current",) in patterns
    assert ("teeth",) in patterns and ("hardness",) in patterns
    # 分组基线逐组给出，策略键包含分组。
    groups = {p.group for p in report.policies}
    assert groups == set(GROUPS)


def _live_id(packet, group):
    return next(
        row["case_id"]
        for row in packet["observations"]
        if row["case_id"].startswith("QA-LIVE") and row["group"] == group
    )


def _knock(packet, case_id, fields):
    for row in packet["observations"]:
        if row["case_id"] == case_id:
            for field in fields:
                row["measurements"][field] = None


def test_engine_blocks_joint_missing_without_precedent_in_full_plan():
    from sawtrace.engine import plan

    packet = synthetic_packet()
    case_id = _live_id(packet, GROUPS[0])
    _knock(packet, case_id, JOINT_MASK)
    body = plan(packet).body
    assert body["evaluation_passed"]
    decision = next(row for row in body["decisions"] if row["case_id"] == case_id)
    evidence = body["row_evidence"][case_id]["imputation"]
    assert decision["source"] == "incumbent"
    assert evidence["trusted"] is False
    assert evidence["reason"] == "JOINT_MISSING_WITHOUT_PRECEDENT"
    assert "JOINT_MISSING_WITHOUT_PRECEDENT" in body["row_evidence"][case_id][
        "trust_reasons"
    ]
    # 被驳回的补估单不能占用自动分派额度。
    assert decision["status"] in {"manual", "deferred", "held", "monitor"}


def test_engine_trusts_joint_imputation_when_precedent_exists():
    from sawtrace.engine import plan

    packet = synthetic_packet(joint_precedent_group=GROUPS[0])
    case_id = _live_id(packet, GROUPS[0])
    _knock(packet, case_id, JOINT_MASK)
    body = plan(packet).body
    evidence = body["row_evidence"][case_id]["imputation"]
    assert evidence["trusted"] is True
    assert evidence["chosen_source"] == "trained"
    policy = body["signal_ranges"]["imputation_replay"]["policies"]
    joint = next(
        item
        for item in policy
        if item["group"] == GROUPS[0] and tuple(item["pattern"]) == JOINT_MASK
    )
    assert joint["trusted"] and joint["joint_support"] >= 6


def test_undefined_combined_pattern_has_no_evidence_and_falls_back():
    packet = synthetic_packet()
    bank, model, signals, history, bounds, intake, report = _audited(packet)
    live = next(item for item in signals if not item.missing)
    odd = replace(
        live.record,
        reported={**live.record.reported, "kerf": None, "hardness": None},
    )
    result = verdict(encode(odd, bank), report)
    assert result is not None
    assert not result.trusted and result.reason == "NO_REPLAY_EVIDENCE"
    assert result.chosen_source == "incumbent" and result.policy is None


def test_late_joint_precedents_are_quarantined_not_counted():
    packet = synthetic_packet(joint_precedent_group=GROUPS[0])
    for row in packet["observations"]:
        if row["case_id"].startswith("QA-JM") and row["group"] == GROUPS[0]:
            row["arrived"] = row["day"] + 3  # 超过 REPORT_LAG=1 的入账窗口
    bank, model, signals, history, bounds, intake, report = _audited(packet)
    assert report.joint_support == {}
    policy = next(
        p
        for p in report.policies
        if p.group == GROUPS[0] and p.pattern == JOINT_MASK
    )
    assert not policy.trusted and policy.reason == "JOINT_MISSING_WITHOUT_PRECEDENT"
    assert "AFTER_DECISION" in {item.code for item in intake.rejections}


def test_imputation_evidence_is_replayable_from_immutable_audit():
    from sawtrace.engine import plan

    first = plan(synthetic_packet()).body
    second = plan(synthetic_packet()).body
    audit_first = first["signal_ranges"]["imputation_replay"]
    audit_second = second["signal_ranges"]["imputation_replay"]
    assert audit_first == audit_second
    # 同一笔齐全单的齐全估值与遮去估值都留痕，可独立回放对照。
    row = next(
        item
        for item in audit_first["replay_rows"]
        if tuple(item["pattern"]) == ("kerf",)
    )
    assert {"actual", "full_predicted", "masked_predicted", "incumbent"} <= row.keys()


def test_late_outcome_cannot_change_imputation_policy():
    from sawtrace.engine import plan

    packet = synthetic_packet()
    # 直接对回放折内某笔追加快照日后的补录，重算策略应保持不变。
    base = plan(packet).body
    replay_case = next(
        row["case_id"]
        for row in base["signal_ranges"]["imputation_replay"]["replay_rows"]
        if row["group"] == GROUPS[1]
    )
    packet["outcomes"].append(
        {
            "case_id": replay_case,
            "available": DEFAULT_DAY + 5,
            "value": 999.0,
            "occurred": True,
        }
    )
    later = plan(packet).body
    assert (
        later["signal_ranges"]["imputation_replay"]
        == base["signal_ranges"]["imputation_replay"]
    )
