import pandas as pd
import pytest

from marketlens.pipeline.loss_tracking import HOLDOUT, audit_split, measures


def test_unseen_issuers_and_cutoff():
    frame = pd.DataFrame(
        [
            {
                "ticker": t,
                "period": str(day.date()),
                "filed": str((day + pd.Timedelta(days=30)).date()),
                "fp": f"Q{day.quarter}",
                "fy": day.year,
                "revenue": 10,
                "net_income": i % 2 - 0.5,
            }
            for t in HOLDOUT + [f"EX{i}" for i in range(40)]
            for i, day in enumerate(pd.date_range("2021-03-31", periods=18, freq="QE"))
        ]
    )
    fit, test, all_rows = audit_split(frame)
    assert set(test.ticker) == set(HOLDOUT)
    assert set(fit.ticker).isdisjoint(test.ticker)
    assert fit.resolved.max() < "2024-01-01" <= test.filed.min()
    assert all_rows.ticker.nunique() == 52
    with pytest.raises(ValueError):
        audit_split(pd.concat([frame, frame]))


def test_loss_counts():
    counts = measures([0, 1, 1, 1], [1, 0, 1, 1])
    assert counts["caught"] == 2
    assert counts["missed"] == counts["false_alarms"] == 1
    assert counts["f1"] == pytest.approx(2 / 3)
