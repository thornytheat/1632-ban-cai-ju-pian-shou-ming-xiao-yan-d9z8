# 板材锯片寿命校验

板材锯切线班长使用此工程。结合电流、走刀与锯片切削历史预测刃口磨损，避开锁定订单和不具备更换窗口的生产段。

## 启动

从项目目录运行 `docker compose up --build -d`。服务端口为 `18832`。
打开 `http://127.0.0.1:18832/` 查看板材锯片寿命校验工作台。

```sh
curl -s http://127.0.0.1:18832/healthz
curl -s http://127.0.0.1:18832/api/summary
docker compose exec -T app python -m sawtrace.cli plan --summary
docker compose exec -T app python -m sawtrace.cli inspect replay
docker compose exec -T app pytest -q
```

从 `/api/plan` 读取逐单方案及 `run_id`。试算适用于替换数据或调整资源额度。
用 `POST /api/releases` 登记时一并传当次 `run_id`、快照日、额度和当前登记版本，首次填 `expected_generation=0`。
`GET /api/releases` 返回登记历史，`GET /api/releases/1` 可回读同一版完整证据。登记数据库默认放在 Compose 卷内。

缺测单（电流、锯齿、硬度、锯缝缺测）不直接转人工：独立回放用同一笔磨损实测对照齐全读数与遮去读数的估值，按「分组 × 缺测模式」给出补估采信门限；补估误差劣于分组基线即回退基线，电流与锯齿同缺且无同缺先例一律人工。证据见 `/api/modules/missing_replay` 与逐单 `row_evidence.imputation`，CLI 用 `inspect imputation`。

[业务和字段](docs/SPEC.md) · [模块与回归用例](docs/DEPTH.md) · [接口操作](docs/API.md) · [判定和复核规则](docs/OPERATIONS.md)

数据由行业情景构造，用于回放。停服务运行 `docker compose down`。
