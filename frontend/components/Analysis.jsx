import Term from "./Term";
import { useEffect, useState } from "react";

import { date, fmt, names } from "../format";

const fields = [
  ["Revenue", "revenue", "B"],
  ["Revenue growth YoY", "revenue_growth_yoy_pct"],
  ["Net income", "net_income", "B"],
  ["Net income growth YoY", "net_income_growth_yoy_pct"],
  ["Net margin", "net_margin_pct"],
  ["Operating margin", "operating_margin_pct"],
  ["Gross margin", "gross_margin_pct"],
  ["Return on assets", "roa_pct"],
  ["Return on equity", "roe_pct"],
  ["Current ratio", "current_ratio", "×"],
  ["Operating cash flow", "operating_cash_flow", "B"],
  ["Capital expenditure", "capex", "B"],
  ["Free cash flow", "free_cash_flow", "B"],
];
function Statement({ rows, measures = fields }) {
  return (
    <div className="filing-scroll">
      <table>
        <thead>
          <tr>
            <th>Metric</th>
            {rows.map((r) => (
              <th key={r.ticker}>{names[r.ticker] ?? r.ticker}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {measures.map(([label, key, unit]) => (
            <tr key={key}>
              <td><Term>{label}</Term></td>
              {rows.map((r) => (
                <td key={r.ticker}>{fmt(r[key], unit)}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Details({ row }) {
  return (
    <article>
      <h2>Quarterly financials · {date(row.period)}</h2>
      <p>
        Filed {date(row.filed)} · {row.adsh} · Cash flow inputs{" "}
        {row.fcf_source.replaceAll("_", " ")}
      </p>
      <div className="statement-grid">{[
        ["01 / Earnings",0,4],["02 / Margins",4,7],["03 / Returns and liquidity",7,10],["04 / Cash movements",10,13]
      ].map(([title,start,end])=><section key={title}><h3>{title}</h3>
        <Statement rows={[row]} measures={fields.slice(start,end)} /></section>)}</div>
    </article>
  );
}

export function Compare({ row, peers }) {
  const options = peers.filter((r) => r.ticker !== row.ticker);
  const [choice, choose] = useState("");
  const ticker =
    options.find((r) => r.ticker === choice)?.ticker ?? options[0]?.ticker;
  const [result, setResult] = useState(null);
  useEffect(() => {
    if (!ticker) return;
    const controller = new AbortController();
    setResult(null);
    fetch("/api/v1/financials/" + encodeURIComponent(ticker), {
      signal: controller.signal,
    })
      .then((res) => {
        if (!res.ok) throw Error();
        return res.json();
      })
      .then((rows) =>
        setResult(rows.find((r) => r.period === row.period) ?? false),
      )
      .catch(() => {
        if (!controller.signal.aborted) setResult(false);
      });
    return () => controller.abort();
  }, [ticker, row.period]);
  return (
    <article>
      <div className="flex flex-wrap justify-between gap-3 items-center">
        <div>
          <h2>Compare companies</h2>
          <p>Same quarter end · {date(row.period)}</p>
        </div>
        {ticker && (
          <select
            aria-label="Comparison company"
            value={ticker}
            onChange={(e) => choose(e.target.value)}
          >
            {options.map((r) => (
              <option value={r.ticker} key={r.ticker}>
                {names[r.ticker] ?? r.ticker}
              </option>
            ))}
          </select>
        )}
      </div>
      {!ticker ? (
        <p>No other companies reported for this date.</p>
      ) : result === false ? (
        <p role="alert">
          Comparison unavailable. Try another company or refresh.
        </p>
      ) : result?.ticker === ticker && result.period === row.period ? (
        <>
        <div className="duel">{[row,result].map(item=><section key={item.ticker}>
          <small>{names[item.ticker]} / NET MARGIN</small>
          <strong>{fmt(item.net_margin_pct)}</strong>
          <p>Revenue {fmt(item.revenue,"B")} · Profit {fmt(item.net_income,"B")}</p>
        </section>)}</div>
        <Statement rows={[row, result]} />
        </>
      ) : (
        <p role="status">Loading comparison…</p>
      )}
    </article>
  );
}
