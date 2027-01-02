import Term from "./Term";
import React from "react";
import { date, names } from "../format";

export default function EarlyWarning({ rows, ticker, choose }) {
  const current = rows?.find(r => r.ticker === ticker);
  if (!current) return null;
  const { priority, flags, missing, forecast, attention, news_change, feed } = current;
  const color = p => ({ High: "bg-red-100 text-red-900", Review: "bg-amber-100 text-amber-900",
    Partial: "bg-slate-100 text-slate-700", Clear: "bg-emerald-100 text-emerald-900" })[p];
  return <article className="my-5">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <h2>Early warnings</h2>
      <span className={"rounded-full px-3 py-1 text-sm font-semibold " + color(priority)}>{priority}</span>
    </div>
    <p>Latest quarter ended {date(current.period)} · Filed {date(current.filed)}</p>
    <div className="grid md:grid-cols-2 gap-4 my-4">
      <div>
        <small>REPORTED FINANCES</small>
        {!flags.length && <p>No triggers in the available figures.</p>}
        {flags.map(f => <div className="mt-2 border-l-2 border-amber-400 pl-3" key={f.label}>
          <strong><Term>{f.label}</Term> · {f.value}</strong><p>{f.reason}</p>
        </div>)}
        {missing.length > 0 && <p className="mt-2">Unavailable checks · {missing.join(", ")}</p>}
      </div>
      <div>
        <small>FORWARD RISKS</small>
        {forecast.map(f => <p key={f}>{f}</p>)}
        {!forecast.length && <p>{current.forecast_available ? "No forecast decline or loss flagged." : "Forecast coverage incomplete."}</p>}
        <div className="mt-3"><small>NEWS & RUMOURS</small></div>
        <strong>Watchlist · {attention}</strong>
        {feed === "partial" && <p>Some feeds are missing.</p>}
        {news_change != null && <p>Experimental sentiment effect · {news_change > 0 ? "+" : ""}{news_change} points</p>}
      </div>
    </div>
    <details>
      <summary className="cursor-pointer font-semibold">Compare all companies · {rows.filter(r => r.flags.length).length} with financial warnings</summary>
      <div className="filing-scroll">
        <table className="warning-list"><thead><tr>{["Company","Quarter ended","Financial priority","Triggers","Forecast risks","Watchlist"].map(h => <th key={h}><Term>{h}</Term></th>)}</tr></thead>
        <tbody>{rows.map(r => <tr key={r.ticker}>
          <td><button className="underline" onClick={() => choose(r.ticker)}>{names[r.ticker]}</button></td>
          <td>{date(r.period)}</td><td><span className={"rounded px-2 py-1 " + color(r.priority)}>{r.priority}</span></td>
          <td>{r.flags.map(f => f.label).join(", ") || "—"}</td>
          <td>{r.forecast.length || (r.forecast_available ? "None" : "—")}</td><td>{r.attention}</td>
        </tr>)}</tbody></table>
      </div>
    </details>
    <p className="mt-3 text-sm">High priority means three affected areas, nonpositive equity, or a loss with negative operating cash. Review means other triggers. Partial means missing checks. These screening rules depend on the industry. Forecasts and headlines cannot raise financial priority.</p>
  </article>;
}
