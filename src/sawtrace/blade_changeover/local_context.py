from statistics import median


def _specific_load(row):
    piece = row.record.reported
    if None in (piece["current"], piece["metres"], piece["hardness"], piece["teeth"]):
        return None
    return (
        piece["current"] * piece["hardness"] * piece["metres"] / max(1, piece["teeth"])
    )


def context(current, neighbors, old, score):
    panel = current.record.reported
    hardness = panel["hardness"]
    adjacent = [
        row
        for row in old
        if hardness is not None
        and row.record.reported["hardness"] is not None
        and abs(row.record.reported["hardness"] - hardness) < 0.95
    ]
    alternative = [v for row in adjacent if (v := _specific_load(row)) is not None]
    median_load = median(alternative) if alternative else None
    now = _specific_load(current)
    hot = (panel["current"] or 0) >= 38 and (panel["teeth"] or 100) < 55
    sharp_end = (
        score >= 60 and now is not None and median_load and now > median_load * 1.55
    )
    return {
        "decision": "高负荷磨损超出线边标定域" if hot and sharp_end else "",
        "support": len(alternative),
        "material_conditioned_load": now,
        "prior_cutting_load": median_load,
        "high_amp_low_edge": hot,
        "measured_kerf": panel["kerf"],
        "queued_neighbor_orders": len(neighbors),
    }
