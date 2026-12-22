import { useState } from "react";
import { fmt, date, names } from "../format";
export default function CompanyTable({ latest, row, select }) {
  const [query, setQuery] = useState("");
  const matches = latest.filter((r) =>
    (r.ticker + " " + (names[r.ticker] ?? ""))
      .toLowerCase()
      .includes(query.trim().toLowerCase()),
  );
  return (
    <article>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2>Company comparison</h2>
        <input
          type="search"
          placeholder="Search company or ticker"
          aria-label="Search companies"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
      </div>
      {!matches.length && <p role="status">No companies match this search.</p>}
      <p>
        Latest available quarter for each ticker · Select a ticker to explore
      </p>
      <div className="overflow-x-auto">
        <table>
          <thead>
            <tr>
              {[
                "Ticker",
                "Quarter end",
                "Revenue",
                "Revenue YoY",
                "ROA",
                "ROE",
                "Current ratio",
                "Free cash flow",
              ].map((h) => (
                <th key={h}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {matches.map((r) => (
              <tr
                key={r.ticker}
                className={
                  r.ticker === row.ticker && r.period === row.period
                    ? "bg-teal-50"
                    : ""
                }
              >
                <td>
                  <button
                    className="font-bold text-teal-800 underline"
                    onClick={() => {
                      select(r.ticker);
                      window.scrollTo(0, 0);
                    }}
                  >
                    {r.ticker}
                  </button>
                </td>
                <td>{date(r.period)}</td>
                <td>{fmt(r.revenue, "B")}</td>
                <td>{fmt(r.revenue_growth_yoy_pct)}</td>
                <td>{fmt(r.roa_pct)}</td>
                <td>{fmt(r.roe_pct)}</td>
                <td>{fmt(r.current_ratio, "×")}</td>
                <td className={r.free_cash_flow < 0 ? "text-red-700" : ""}>
                  {fmt(r.free_cash_flow, "B")}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </article>
  );
}
