
import numpy as np
import pandas as pd
import pytest

from marketlens.pipeline.benchmark import cutoff, datasets, folds, metrics


def test_quarter_training_excludes_late_outcomes():
    frame = pd.DataFrame(
        {
            "event": [0, 1, 0, 1],
            "known": ["2023-12-31", "2023-12-01", "2024-01-01", "2024-02-10"],
            "filed": ["2023-05-01", "2023-06-01", "2023-08-01", "2024-01-14"],
        }
    )
    train, query = next(folds(frame, frame.tail(1)))
    assert train.index.tolist() == [0, 1]
    assert query.index.tolist() == [3]


def test_decline_and_loss_targets():
    periods = pd.period_range("2021Q1", periods=7, freq="Q")
    d = pd.DataFrame(
        {
            "ticker": "A",
            "period": [str(p.end_time.date()) for p in periods],
            "filed": [str((p.end_time + pd.Timedelta(days=20)).date()) for p in periods],
            "fy": periods.year,
            "fp": ["Q" + str(p.quarter) for p in periods],
            "net_income": [1] * 5 + [-1, -2],
            "health_score": [60, 80, 60, 60, 40, 75, 60],
            "revenue": 10,
        }
    )
    result = datasets(d)
    assert result["loss"][0].iloc[0].event
    assert result["decline"][0].iloc[0].event
    assert result["decline"][0].iloc[0].known == d.filed.iloc[5]
    assert result["loss"][0].iloc[0].known == d.filed.iloc[6]
    assert pd.isna(result["decline"][0].iloc[-1].event)


def test_confusion_and_threshold():
    y = np.array([1, 0, 0, 1])
    p = np.array([0.8, 0.6, 0.2, 0.4])
    score, cut = cutoff(y, p)
    assert score == pytest.approx(0.8) and cut == 0.4
    result = metrics(y, p, p >= 0.5)
    assert all(result[k] == 1 for k in ("tp", "fp", "fn", "tn"))
