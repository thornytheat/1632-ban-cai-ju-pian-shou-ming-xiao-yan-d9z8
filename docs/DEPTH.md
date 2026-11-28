# 模块与边界验证

所属领域 AI/ML，子方向 传统ML。

## 功能模块

| 序号 | 模块 | 职责 | 实现 | 测试 |
| --- | --- | --- | --- | --- |
| M1 | cut_batches | 单据接入与时点裁决 | `src/sawtrace/cut_batches/service.py` | `tests/test_cut_batches.py` |
| M2 | blade_signature | 业务特征与时点档案 | `src/sawtrace/blade_signature/service.py` | `tests/test_blade_signature.py` |
| M3 | kerf_ridge | 训练、估计与基线 | `src/sawtrace/kerf_ridge/service.py` | `tests/test_kerf_ridge.py` |
| M4 | mill_replay | 时间回放与核验 | `src/sawtrace/mill_replay/service.py` | `tests/test_mill_replay.py` |
| M5 | feedstock_regimes | 群组偏移与可信分派 | `src/sawtrace/feedstock_regimes/service.py` | `tests/test_feedstock_regimes.py` |
| M6 | blade_changeover | 业务锁与资源分派 | `src/sawtrace/blade_changeover/service.py` | `tests/test_blade_changeover.py` |
| M7 | shopfloor_certificate | 逐单证据与资源守恒 | `src/sawtrace/shopfloor_certificate/service.py` | `tests/test_shopfloor_certificate.py` |
| M8 | blade_history | 版本登记与追溯 | `src/sawtrace/blade_history/service.py` | `tests/test_blade_history.py` |
| M9 | missing_replay | 缺测补估的独立回放与采信门限 | `src/sawtrace/missing_replay/service.py` | `tests/test_missing_replay.py` |

## 易错边界

| 用例 | 业务后果 | 处理位置 | 验证位置 |
| --- | --- | --- | --- |
| TRAP-14 | 同版本异值隔离，较旧修订不能复活 | `src/sawtrace/cut_batches/service.py` | `tests/test_cut_batches.py::test_conflicting_revision_is_quarantined` |
| TRAP-19 | 业务锁优先，未获准的单据不消耗资源 | `src/sawtrace/blade_changeover/service.py` | `tests/test_blade_changeover.py::test_prohibited_entries_never_spend` |
| TRAP-26 | 使用过期版本登记被拒，保留前次结果 | `src/sawtrace/blade_history/service.py` | `tests/test_blade_history.py::test_stale_generation_keeps_prior` |
| TRAP-32 | 零方差业务特征仍有有界尺度 | `src/sawtrace/blade_signature/service.py` | `tests/test_blade_signature.py::test_zero_variance_uses_unit_scale` |
| TRAP-42 | 训练冻结后到达的单据或回执不会回填 | `src/sawtrace/blade_signature/service.py` | `tests/test_blade_signature.py::test_future_and_late_measurements_do_not_fit` |
| TRAP-43 | 训练与独立回放的单据按时段隔离 | `src/sawtrace/mill_replay/service.py` | `tests/test_mill_replay.py::test_holdout_separates_ordered_periods` |
| TRAP-44 | 稀疏或常量参考出现越界值时拦住自动分派 | `src/sawtrace/feedstock_regimes/service.py` | `tests/test_feedstock_regimes.py::test_constant_distribution_detects_outside` |
| TRAP-53 | 同批重排仍得到相同证据和决策 | `src/sawtrace/shopfloor_certificate/service.py` | `tests/test_shopfloor_certificate.py::test_report_is_permutation_invariant` |
| TRAP-54 | 单笔推理与合并调用的结果一致 | `src/sawtrace/kerf_ridge/service.py` | `tests/test_kerf_ridge.py::test_score_is_batch_invariant` |
| TRAP-61 | 电流锯齿同缺但无同缺先例，单项回放过关也不采信 | `src/sawtrace/missing_replay/evaluation.py` | `tests/test_missing_replay.py::test_joint_pattern_requires_co_missing_precedent_even_when_replay_wins` |
| TRAP-62 | 补估误差劣于分组基线时回退基线并转人工 | `src/sawtrace/missing_replay/evaluation.py` | `tests/test_missing_replay.py::test_imputation_above_group_baseline_falls_back_to_baseline` |
| TRAP-63 | 晚到补录结果不能改变当时的缺测回放策略 | `src/sawtrace/missing_replay/service.py` | `tests/test_missing_replay.py::test_late_outcome_cannot_change_imputation_policy` |
