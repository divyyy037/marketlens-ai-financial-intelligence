import Term from "./Term";
import NewsSignals from "./NewsSignals";
import React from "react";
import { fmt, date } from "../format";

const fields = [
  ["revenue","Revenue","B"], ["net_income","Net profit","B"],
  ["net_margin_pct","Net margin","%"], ["health_score","Health score"," pts"],
];

export default function Outlook({ data, ticker }) {
  const r = data.outlook?.find(item => item.ticker === ticker);
  if (!r) return <p>No next-quarter estimate available for this company.</p>;
  return <article className="my-5">
    <small><Term>EXPERIMENTAL FORECAST</Term></small>
    <h2>{r.company} · FY {r.target_fy} {r.target_fp}</h2>
    <p>What might happen next quarter? These estimates use reports filed through {date(r.origin)}.</p>
    {r.net_income != null && <p className="my-2">The model expects {r.company} to
      {r.net_income === 0 ? " break even" : (r.net_income < 0 ? " lose " : " earn ") + fmt(Math.abs(r.net_income),"B")}
      {r.revenue != null && " on sales of " + fmt(r.revenue,"B")}. Actual results may differ.</p>}
    <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 my-4">
      {fields.map(([k,label,u]) => <div key={k}>
        <p><Term>{label}</Term></p><strong className="text-xl">{fmt(r[k],u)}</strong>
        <p>Year ago {fmt(r["baseline_"+k],u)}</p>
        {r["low_"+k] != null && <p className="mt-2 text-sm">Range {fmt(r["low_"+k],u)} to {fmt(r["high_"+k],u)}</p>}
      </div>)}
    </div>
    <strong>{r.profitability} · Health {r.direction || "unavailable"}</strong>
    <p>Improving or declining means a projected change of at least five points versus the same quarter last year.</p>
    <NewsSignals row={r} />
    <div className="mt-4 border-l-4 border-amber-500 pl-3">
      <b>The model can miss losses and changes in health.</b>
      {r.low_net_income < 0 && <p>The profit range includes a loss.</p>}
      {r.low_health_score != null && r.low_health_score <= r.baseline_health_score-5 && <p>The health range includes a decline of five or more points.</p>}
    </div>
  </article>;
}
