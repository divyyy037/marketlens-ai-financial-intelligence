"""Build a self-contained, offline Price Gold dashboard from local MySQL."""

from pathlib import Path

import pandas as pd

from marketlens.pipeline.load_financial_gold import connect

ROOT = Path(__file__).resolve().parents[1]


def dashboard_data(df):
    prices = df.pivot(index="date", columns="ticker", values="adj_close").sort_index()
    if len(prices) < 3 or prices.isna().any().any() or (prices <= 0).any().any():
        raise ValueError("Expected positive adjusted prices on matching trading dates")
    if not prices.columns.str.fullmatch(r"[A-Z0-9.-]{1,20}").all():
        raise ValueError("Invalid ticker")
    prices.index = pd.to_datetime(prices.index)
    series = {}
    for symbol, group in df.groupby("ticker"):
        g = group.sort_values("date")
        series[symbol] = {
            key: g[col].tolist()
            for key, col in {
                "price": "adj_close",
                "fast": "sma_20",
                "slow": "sma_50",
                "risk": "volatility_20d_annualized_pct",
                "volume": "volume",
                "average": "avg_volume_20",
            }.items()
        }
    windows = {}
    for label, months in [("3M", 3), ("1Y", 12), ("3Y", 36), ("5Y", 60), ("All", 0)]:
        start = prices.index[-1] - pd.DateOffset(months=months) if months else prices.index[0]
        window = prices.loc[start:]
        change = 100 * (window / window.iloc[0] - 1)
        drawdown = 100 * (window / window.cummax() - 1)
        windows[label] = {
            "start": len(prices) - len(window),
            "returns": change.to_dict("list"),
            "draw": drawdown.to_dict("list"),
            "corr": window.pct_change(fill_method=None).iloc[1:].corr().to_dict(),
        }
    return {
        "dates": prices.index.strftime("%Y-%m-%d").tolist(),
        "series": series,
        "windows": windows,
    }


def main():
    with connect() as db, db.cursor(dictionary=True) as cur:
        cur.execute(
            "SELECT ticker, date, adj_close, sma_20, sma_50, volume, avg_volume_20, "
            "volatility_20d_annualized_pct FROM gold_prices ORDER BY ticker, date"
        )
        df = pd.DataFrame(cur.fetchall())
    data = dashboard_data(df)
    data["names"] = pd.read_json(ROOT / "frontend/companies.json", typ="series").to_dict()
    template = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
    payload = pd.Series(data).to_json(double_precision=12)
    output = ROOT / "data/gold/price_eda.html"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(template.replace("__DATA__", payload), encoding="utf-8")
    print(len(df), "rows,", len(data["series"]), "companies,", output)


if __name__ == "__main__":
    main()
