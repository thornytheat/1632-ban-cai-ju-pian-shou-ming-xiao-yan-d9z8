PROJECT_NAME = "板材锯片寿命校验"
ROLE = "板材锯切线班长"
MODEL_LABEL = "岭回归"
TARGET = "continuous"
UNIT = "µm"
ACTION_LABEL = "提交锯片寿命校验"
RESERVE_LABEL = "线边换型核验槽"
DEFAULT_DAY = 144
DEFAULT_BUDGET = 15
REPORT_LAG = 1
GROUPS = ("硬木拼板", "胶合板", "薄刨花板", "中纤板")
SIGNAL_NAMES = ("loaded_length", "amp_pressure", "edge_delta", "kerf_change")
WATCH_FEATURE = "loaded_length"
METRIC_LABEL = "平均绝对误差"
FIELD_LABELS = {
    "metres": "已走刀 m",
    "current": "负载电流 A",
    "teeth": "锯齿剩余有效 %",
    "hardness": "材料硬度等级",
    "kerf": "实测锯缝 mm",
    "gap": "换型预算 min",
    "frozen": "计划锁定",
}
FIELD_BOUNDS = {
    "metres": (15, 6500),
    "current": (8, 52),
    "teeth": (28, 99),
    "hardness": (1, 8),
    "kerf": (2.1, 5.8),
    "gap": (0, 80),
    "frozen": (0, 1),
}
CRITICAL_FIELDS = frozenset(("frozen", "gap", "metres"))
