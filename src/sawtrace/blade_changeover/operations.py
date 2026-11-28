from collections import defaultdict
from math import isfinite

REVIEW_NAME = "锯片有效刃与换型余量"
IMPACT_NAME = "走刀载荷代理量"
HEADROOM_NAME = "余留换型分钟"
OVERRIDE_NOTE = "硬料本班核验需要额外换型时间"


def operational_check(readings, estimate):
    """单位走刀载荷在材料变更时变化，登记前保留对应锯缝和预留时间证据。"""
    metres = readings["metres"]
    current = readings["current"]
    teeth = readings["teeth"]
    hardness = readings["hardness"]
    gap = readings["gap"]
    impact = metres * hardness * current / (1000 * max(teeth, 1))
    headroom = gap - (26 + 14 * int(hardness > 5))
    override = bool(hardness > 6 and gap < 37)
    if not isfinite(impact) or not isfinite(headroom):
        raise ValueError("业务复核的观测量超出计算范围")
    return {
        "name": REVIEW_NAME,
        "impact_label": IMPACT_NAME,
        "headroom_label": HEADROOM_NAME,
        "impact": round(impact, 6),
        "headroom": round(headroom, 6),
        "requires_operator": override,
        "reason": OVERRIDE_NOTE if override else "",
    }


def summarize_workload(actions, evidence):
    distribution = defaultdict(
        lambda: {
            "selected_impact": 0.0,
            "selected": 0,
            "tight_window": 0,
            "needs_operator": 0,
        }
    )
    for action in actions:
        branch = distribution[action.cohort]
        current = evidence[action.case_id]["operational_check"]
        if action.status == "allocated":
            branch["selected"] += 1
            branch["selected_impact"] += current["impact"]
            if current["headroom"] < 0:
                branch["tight_window"] += 1
        if current["requires_operator"]:
            branch["needs_operator"] += 1
    return {
        name: {**data, "selected_impact": round(data["selected_impact"], 4)}
        for name, data in sorted(distribution.items())
    }
