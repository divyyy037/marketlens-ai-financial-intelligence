import Term from "./Term";
import React, { useState } from "react";
import {
  CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { fmt } from "../format";

const series = {
  health_score: ["Health score", " pts"],
  revenue: ["Revenue", "B"],
  net_income: ["Net income", "B"],
  net_margin_pct: ["Net margin", "%"],
  operating_margin_pct: ["Operating margin", "%"],
  free_cash_flow: ["Free cash flow", "B"],
  operating_cash_margin_pct: ["Operating cash margin", "%"],
  fcf_margin_pct: ["Free cash flow margin", "%"],
  current_ratio: ["Current ratio", "×"],
  equity_to_assets_pct: ["Equity / assets", "%"],
  revenue_growth_yoy_pct: ["Revenue growth", "%"],
};
const signed = (v, unit) => (v > 0 ? "+" : "") + fmt(v, unit);

export default function HealthTrends({ row, history, events, choose }) {
  const [metric, setMetric] = useState("health_score");
  const [label, unit] = series[metric];
  const years = history.filter(r => r.fp === row.fp && r.fy <= row.fy).reverse();
  const selected = events.filter(e => e.adsh === row.adsh && e.fp === row.fp && e.ticker === row.ticker);
  const checked = row.metrics_checked;
  const chart = years.map(r => ({
    ...r, alert: events.some(e => e.ticker === r.ticker && e.fp === r.fp && e.adsh === r.adsh && e.metric === label)
  }));
  return <>
    <article className="my-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2>Historical trend</h2>
          <p>Read left to right. Each point shows {label.toLowerCase()} for a comparable period. A gap means the figure was unavailable.</p>
          <p>{row.fp === "FY" ? "Full fiscal years" : row.fp + " only, compared across fiscal years"} · Through FY {row.fy}</p>
        </div>
        <select aria-label="Trend metric" value={metric} onChange={e => setMetric(e.target.value)}>
          {Object.entries(series).map(([key, [name]]) => <option key={key} value={key}>{name}</option>)}
        </select>
      </div>
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 my-5">
        {[
          ["Score trend", row.score_trend],
          ["Revenue growth YoY", signed(row.revenue_growth_yoy_pct, "%")],
          ["Net income change YoY", signed(row.net_income_change_yoy,"B")],
          ["Net margin change YoY", signed(row.net_margin_pct_change_yoy, " pp")],
        ].map(([key, value]) => <div key={key}><p><Term>{key}</Term></p><strong className="text-lg">{value}</strong></div>)}
      </div>
      {chart.some(r => r[metric] != null) ?
        <ResponsiveContainer width="100%" height={215}>
          <LineChart data={chart} margin={{right:18, top:10}}>
            <CartesianGrid vertical={false} stroke="#dce5ed" />
            <XAxis dataKey="fy" tickLine={false} axisLine={false} />
            <YAxis width={82} tickLine={false} axisLine={false}
              tickFormatter={v => unit === "B" ? "$" + (v / 1e9).toFixed(1) + "B" : +v.toFixed(2) + unit} />
            <Tooltip formatter={v => fmt(v, unit)} labelFormatter={v => "FY " + v} />
            <Line type="linear" dataKey={metric} stroke="var(--ink)" strokeWidth={3} name={label}
              isAnimationActive={false} dot={({cx,cy,payload}) => cy == null ? null :
                <circle key={payload.fy} cx={cx} cy={cy} r={payload.alert ? 6 : 4}
                  fill={payload.alert ? "var(--mid)" : "var(--ink)"} stroke="white" strokeWidth={1.5} />} />
          </LineChart>
        </ResponsiveContainer> : <p>No comparable values for this metric.</p>}
      <p>Amber dots mark unusual values for screened metrics. A score change of at least 5 points sets the trend to improving or declining.</p>
      <div className="filing-scroll">
        <table><thead><tr><th>Growth</th><th>1 year</th><th>3 yr annualized</th><th>5 yr annualized</th></tr></thead>
          <tbody>{["revenue","net_income"].map(k => <tr key={k}><td>{series[k][0]}</td>
            <td>{signed(row[k+"_growth_yoy_pct"],"%")}</td>
            <td>{signed(row[k+"_cagr_3y_pct"],"%")}</td>
            <td>{signed(row[k+"_cagr_5y_pct"],"%")}</td>
          </tr>)}</tbody>
        </table>
      </div>
    </article>
    <article className="mb-4">
      <h2>Unusual results · {selected.length}</h2>
      <p>{checked} of 8 metrics checked against the same fiscal period in the previous five years.</p>
      {!selected.length && <div className="mt-3">{checked ? "No unusual values among the metrics checked." : "Insufficient comparable history for screening."}</div>}
      {selected.map(e => <div key={e.metric} className="mt-4 border-l-4 border-amber-500 pl-3">
        <strong>{e.metric} · {fmt(e.value,e.unit)} vs {fmt(e.median,e.unit)} median</strong>
        <p>{signed(e.distance,e.unit === "%" ? " pp" : e.unit)} difference · Threshold ±{fmt(e.threshold,e.unit === "%" ? " pp" : e.unit)} · {e.history_count} prior observations</p>
      </div>)}
      <details className="mt-4">
        <summary className="cursor-pointer font-semibold">How unusual values are identified</summary>
        <p className="mt-2">At least four prior observations are required. We compare the distance from the median with 3.5 times the scaled median absolute deviation and a minimum change for each metric. Both thresholds must be met. A flag can reflect improvement, deterioration or reporting changes. It does not establish a cause. pp means percentage points.</p>
      </details>
      <div className="flex flex-wrap gap-2 mt-4">
        {history.filter(r => r.alert_count > 0 && r.filed < row.filed).slice(0,5).map(r =>
          <button key={r.adsh} className="border rounded-lg px-3 py-2" onClick={()=>choose(r.adsh)}>
            FY {r.fy} {r.fp === "FY" ? "" : r.fp} · {r.alert_count} flagged
          </button>)}
      </div>
    </article>
  </>;
}
