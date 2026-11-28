# 服务接口

`GET /api/plan?capacity=15` 返回默认快照下的完整方案。`POST /api/plan` 支持提交本地记录，`packet` 内仅含 `observations` 和 `outcomes` 列表。

`GET /api/summary` 返回简读版。`GET /api/decisions/<case_id>` 回读对应测量与标准化特征。`GET /api/compare?capacity=15&against=0` 显示两档额度的逐单状态变更。

以下模块证据可通过 `/api/modules/` 下的相同名称访问。

- `cut_batches`
- `blade_signature`
- `kerf_ridge`
- `mill_replay`
- `missing_replay`
- `feedstock_regimes`
- `blade_changeover`

`/api/modules/missing_replay` 返回缺测补估的独立回放证据：每个「分组 × 缺测模式」的配对笔数、补估与分组基线 MAE、采信结论，以及逐笔齐全/遮去配对估值。逐单证据 `row_evidence[].imputation` 给出该单据适用的模式、裁决原因和采用来源；CLI 对应 `inspect imputation`。

`GET /api/decisions.csv` 导出本次候选。`POST /api/releases` 接受规划请求的原参数及 `expected_generation`、`run_id`。重试同一个运行标识返回原版本，试图用过期版本登记其他方案返回 409。
