import Term from "./Term";
import { useState } from "react";
import { fmt, date, names } from "../format";
export default function CompanyTable({ latest, row, select }) {
  const [cards, setCards] = useState(false);
  const [query, setQuery] = useState("");
  const [order, setOrder] = useState({ key: "company", dir: 1 });
  const columns = [
    "company",
    "period",
    "revenue",
    "revenue_growth_yoy_pct",
    "roa_pct",
    "roe_pct",
    "current_ratio",
    "free_cash_flow",
  ];
  function download() {
    const csv = [
      columns.join(","),
      ...matches.map((r) => columns.map((k) => k === "company" ? '"' + r.company.replaceAll('"', '""') + '"' : r[k] ?? "").join(",")),
    ].join("\r\n");
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
    link.download = "marketlens-latest.csv";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  }
  const matches = latest
    .map(r => ({ ...r, company: names[r.ticker] ?? r.ticker }))
    .filter((r) =>
      (r.ticker + " " + (names[r.ticker] ?? ""))
        .toLowerCase()
        .includes(query.trim().toLowerCase()),
    )
    .sort((a, b) => {
      const x = a[order.key],
        y = b[order.key];
      if (x == null || y == null) return Number(x == null) - Number(y == null);
      return order.dir * (typeof x === "string" ? x.localeCompare(y) : x - y);
    });
  return (
    <article className="directory">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2>Company comparison</h2>
        <div className="flex flex-wrap gap-2">
          <button className="layout-switch" aria-pressed={cards} onClick={()=>setCards(!cards)}>{cards?"Table view":"Card view"}</button>
          <input
            type="search"
            placeholder="Search company or ticker"
            aria-label="Search companies"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <button
            className="export"
            disabled={!matches.length}
            onClick={download}
          >
            Export CSV
          </button>
        </div>
      </div>
      {!matches.length && <p role="status">No companies match this search.</p>}
      <p>
        Latest available quarter for each company · Select a company to explore
      </p>
      {cards ? <div className="directory-grid">{matches.map(r=>
        <button key={r.ticker} onClick={()=>select(r.ticker)}>
          <small>{date(r.period)} ↗</small><strong>{r.company}</strong>
          <span>Sales <b>{fmt(r.revenue,"B")}</b></span>
          <span>Growth <b>{fmt(r.revenue_growth_yoy_pct)}</b></span>
          <span>Free cash flow <b>{fmt(r.free_cash_flow,"B")}</b></span>
        </button>)}</div> : <div className="filing-scroll">
        <table>
          <thead>
            <tr><th colSpan={2}>Filing</th><th colSpan={2}>Sales</th><th colSpan={2}>Profitability</th><th colSpan={2}>Cash and liquidity</th></tr>
            <tr>
              {[
                "Company",
                "Quarter end",
                "Revenue",
                "Revenue YoY",
                "ROA",
                "ROE",
                "Current ratio",
                "Free cash flow",
              ].map((h, index) => {
                const key = columns[index];
                const active = order.key === key;
                const direction = order.dir === 1 ? "ascending" : "descending";
                return (
                  <th key={key} aria-sort={active ? direction : "none"}>
                    <button onClick={() => setOrder({key, dir: active ? -order.dir : -1})}>
                      <Term>{h}</Term> <span aria-hidden="true">{active ? (order.dir === 1 ? "↑" : "↓") : "↕"}</span>
                    </button>
                  </th>
                );
              })}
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
                    {r.company}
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
      </div>}
    </article>
  );
}
