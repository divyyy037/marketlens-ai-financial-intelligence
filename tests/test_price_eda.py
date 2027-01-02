from pathlib import Path
from runpy import run_path

import pandas as pd
import pytest

dashboard_data = run_path(str(Path(__file__).resolve().parents[1] / "scripts/price_eda.py"))[
    "dashboard_data"
]


def test_window_resets_peak_and_excludes_prior_returns():
    df = pd.DataFrame(
        {
            "ticker": ["A"] * 4 + ["B"] * 4,
            "date": ["2024-01-01", "2025-01-01", "2025-01-02", "2025-01-03"] * 2,
            "adj_close": [200, 100, 120, 90, 100, 100, 80, 100],
        }
    )
    for field in ("sma_20", "sma_50", "volatility_20d_annualized_pct", "volume", "avg_volume_20"):
        df[field] = 1
    windows = dashboard_data(df)["windows"]
    assert windows["3M"]["returns"]["A"] == pytest.approx([0, 20, -10])
    assert windows["3M"]["draw"]["A"] == pytest.approx([0, 0, -25])
    assert windows["3M"]["corr"]["A"]["B"] == pytest.approx(-1)
    assert windows["All"]["draw"]["A"][-1] == pytest.approx(-55)
    with pytest.raises(ValueError, match="matching trading dates"):
        dashboard_data(df.iloc[:-1])
