import { useEffect, useState } from "react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  ReferenceLine,
  Legend,
} from "recharts";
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
function Statement({ rows }) {
  return (
    <div className="overflow-x-auto">
      <table>
        <thead>
          <tr>
            <th>Metric</th>
            {rows.map((r) => (
              <th key={r.ticker}>{r.ticker}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {fields.map(([label, key, unit]) => (
            <tr key={key}>
              <td>{label}</td>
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
      <Statement rows={[row]} />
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
                {names[r.ticker] ?? r.ticker} ({r.ticker})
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
        <Statement rows={[row, result]} />
      ) : (
        <p role="status">Loading comparison…</p>
      )}
    </article>
  );
}

export function Trends({ history }) {
  const series = [...history].reverse();
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      {[
        ["Revenue growth", "%", [["revenue_growth_yoy_pct", "Year over year"]]],
        ["Free cash flow", "B", [["free_cash_flow", "USD billions"]]],
        [
          "Quarterly returns",
          "%",
          [
            ["roa_pct", "ROA"],
            ["roe_pct", "ROE"],
          ],
        ],
      ].map(([title, unit, keys]) => (
        <article className="min-w-0" key={title}>
          <h2>{title}</h2>
          <p>
            All available quarters · {unit === "B" ? "USD billions" : "Percent"}
          </p>
          <ResponsiveContainer width="100%" height={245}>
            <BarChart data={series} margin={{ top: 22 }}>
              <CartesianGrid vertical={false} stroke="#94a3b844" />
              <XAxis
                dataKey="period"
                tickFormatter={(d) => d.slice(0, 7)}
                fontSize={12}
              />
              <YAxis
                width={68}
                fontSize={12}
                tickFormatter={(v) => (unit === "B" ? v / 1e9 + "B" : v + "%")}
              />
              <Tooltip labelFormatter={date} formatter={(v) => fmt(v, unit)} />
              <ReferenceLine y={0} stroke="#94a3b8" />
              <Legend />
              {keys.map(([key, label], i) => (
                <Bar
                  key={key}
                  dataKey={key}
                  name={label}
                  fill={i ? "#6395ee" : "#129989"}
                  maxBarSize={55}
                  radius={4}
                />
              ))}
            </BarChart>
          </ResponsiveContainer>
          {keys.some(([key]) => series.some((r) => r[key] == null)) && (
            <p>Missing values are omitted from the chart.</p>
          )}
        </article>
      ))}
    </div>
  );
}
