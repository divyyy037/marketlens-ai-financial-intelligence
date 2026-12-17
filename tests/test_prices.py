import pandas as pd

from marketlens.ingestion.prices import normalize_history, update_ticker


def fake_history(rows):
    idx = pd.DatetimeIndex([r[0] for r in rows], tz="America/New_York", name="Date")
    return pd.DataFrame(
        {"Open": [r[1] for r in rows], "High": [r[1] + 1 for r in rows], "Low": [r[1] - 1 for r in rows],
         "Close": [r[1] for r in rows], "Adj Close": [r[1] for r in rows], "Volume": [100] * len(rows),
         "Dividends": [0.0] * len(rows), "Stock Splits": [0.0] * len(rows)}, index=idx)


def test_normalize_gives_plain_dates_and_snake_case():
    out = normalize_history(fake_history([("2026-01-02", 10.0)]), "AAA")
    assert list(out.columns)[:3] == ["ticker", "date", "open"]
    assert out.loc[0, "date"] == "2026-01-02" and "adj_close" in out.columns


def test_incremental_update_appends_and_overwrites_last_day(tmp_path):
    path = tmp_path / "prices" / "AAA.csv"
    first = lambda t, s, e: fake_history([("2026-01-02", 10.0), ("2026-01-05", 11.0)])
    assert update_ticker(path, "AAA", "2016-01-01", first, bronze_dir=tmp_path) == (0, 2)

    calls = []

    def second(t, start, end):
        calls.append(start)
        return fake_history([("2026-01-05", 11.5), ("2026-01-06", 12.0)])  # day 5 corrected

    assert update_ticker(path, "AAA", "2016-01-01", second, bronze_dir=tmp_path) == (2, 3)
    assert calls == ["2026-01-05"]  # only asked from the last known date
    df = pd.read_csv(path)
    assert list(df["date"]) == ["2026-01-02", "2026-01-05", "2026-01-06"]
    assert df.loc[1, "close"] == 11.5  # newest copy wins


def test_empty_download_does_not_crash(tmp_path):
    path = tmp_path / "prices" / "AAA.csv"
    assert update_ticker(path, "AAA", "2026-01-01", lambda t, s, e: pd.DataFrame(),
                         bronze_dir=tmp_path) == (0, 0)
    assert not path.exists()
