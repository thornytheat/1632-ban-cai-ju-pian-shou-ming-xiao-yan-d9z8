from sawtrace.kerf_ridge.estimator import train
from sawtrace.kerf_ridge.contracts import LearningRow
from sawtrace.cut_batches.service import known_labels


def test_penalty_is_selected_from_ordered_holdout(learning):
    book, fold, _, _, history, _ = learning
    visible = known_labels(book, fold.train_before - 1)
    rows = [
        LearningRow(s, visible[s.record.case_id])
        for s in history
        if s.record.case_id in visible
    ]
    fitted = train(rows)
    errors = fitted["ordered_replay"]
    assert fitted["penalty"] == float(min(errors, key=errors.get))
    assert len(errors) == 4 and fitted["squared_weight_norm"] > 0
