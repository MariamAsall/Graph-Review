def precision_recall_f1(expected, predicted):
    tp = fp = fn = 0
    for e, p in zip(expected, predicted):
        e, p = set(e), set(p)
        tp += len(e & p)   # correctly flagged
        fp += len(p - e)   # flagged but fine (false alarm)
        fn += len(e - p)   # affected but missed
    precision = tp / (tp + fp) if tp + fp else 1.0
    recall = tp / (tp + fn) if tp + fn else 1.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"precision": precision, "recall": recall, "f1": f1}