from dataclasses import dataclass

# 允许回放取证的缺测组合：非关键单项缺测，以及电流与锯齿同缺。
SINGLE_MASKS = (("kerf",), ("hardness",), ("current",), ("teeth",))
JOINT_MASK = ("current", "teeth")
MASK_PATTERNS = SINGLE_MASKS + (JOINT_MASK,)
IMPUTABLE_FIELDS = frozenset(field for pattern in MASK_PATTERNS for field in pattern)

# 同缺模式在训练冻结数据中至少要有的同缺先例数。
JOINT_SUPPORT = 6
# 每个「分组 × 缺测模式」在独立回放折里至少要有的配对笔数。
MIN_REPLAY_CASES = 5
# 补估 MAE 相对分组基线 MAE 的允许上浮（µm），仅吸收同值浮点噪声。
BASELINE_TOLERANCE = 0.05


@dataclass(frozen=True)
class MaskedPaired:
    case_id: str
    group: str
    pattern: tuple[str, ...]
    actual: float
    full_predicted: float
    masked_predicted: float
    incumbent: float
    occurred: bool


@dataclass(frozen=True)
class ImputationPolicy:
    group: str
    pattern: tuple[str, ...]
    trusted: bool
    reason: str
    replay_cases: int
    observed_cases: int
    imputation_mae: float | None
    baseline_mae: float | None
    full_mae: float | None
    joint_support: int
    chosen_source: str


@dataclass(frozen=True)
class MissingAudit:
    policies: tuple[ImputationPolicy, ...]
    replay_rows: tuple[MaskedPaired, ...]
    joint_support: dict[str, int]
    holdout_days: tuple[int, int]
    label_cutoff: int


@dataclass(frozen=True)
class ImputationVerdict:
    pattern: tuple[str, ...]
    trusted: bool
    reason: str
    chosen_source: str
    policy: ImputationPolicy | None
