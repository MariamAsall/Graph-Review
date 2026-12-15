from graph_review.metrics import precision_recall_f1


def test_perfect_prediction():
    result = precision_recall_f1([["a", "b"]], [["a", "b"]])
    assert result == {"precision": 1.0, "recall": 1.0, "f1": 1.0}


def test_missed_and_false_alarm():
    # expected a, b; predicted a, c -> 1 hit, 1 false alarm, 1 miss
    result = precision_recall_f1([["a", "b"]], [["a", "c"]])
    assert result["precision"] == 0.5
    assert result["recall"] == 0.5
    assert result["f1"] == 0.5


def test_safe_change_with_no_findings_is_perfect():
    result = precision_recall_f1([[]], [[]])
    assert result["precision"] == 1.0
    assert result["recall"] == 1.0


def test_counts_add_up_over_cases():
    result = precision_recall_f1([["a"], ["b", "c"]], [["a"], ["b"]])
    assert result["precision"] == 1.0
    assert round(result["recall"], 2) == 0.67
