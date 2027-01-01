import Term from "./Term";
import React, { useState } from "react";
import { date, fmt } from "../format";

export default function Intelligence({ report, ticker, select }) {
  const [choice, setChoice] = useState("");
  const { rows } = report;
  const r = rows.find(x => x.ticker === choice) || rows.find(x => x.ticker === ticker) || rows[0];
  if (!r) return null;
  const alerts = rows.filter(x => x.flag || x.priority);
  const latest = r.history?.at(-1);
  const gap = r.median == null ? null : r.margin_pct - r.median;
  const status = r.priority ? "Priority review" : r.flag == null ? "Unavailable" : r.flag ? "Review" : "No broad warning";
  return <article className="my-5">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div><small>LATEST QUARTER · {rows.length} COMPANIES</small>
        <h2>Did {r.name} make money?</h2></div>
      {!select && <select aria-label="Explore company" value={r.ticker} onChange={event => setChoice(event.target.value)}>
        {rows.map(x => <option key={x.ticker} value={x.ticker}>{x.name}</option>)}
      </select>}
    </div>
    <p className="mt-2">{r.name} · Quarter ended {date(r.period)} · Filed {date(r.filed)}</p>
    <p className="my-3">{r.name} took in {fmt(r.revenue,"B")} in sales
      {r.growth_pct != null && (r.growth_pct === 0 ? ", unchanged from a year ago" :
        ", " + fmt(Math.abs(r.growth_pct)) + (r.growth_pct > 0 ? " more" : " less") + " than the same quarter last year")}.
      {" "}After expenses and taxes, it {r.net_income === 0 ? "broke even" :
        (r.net_income < 0 ? "lost " : "earned ") + fmt(Math.abs(r.net_income),"B")}.</p>
    {latest && <>
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 my-4">
        {[["Health / 100",fmt(latest.health_score,"")],["Peer median / 100",fmt(r.peer_score,"")],
          ["Current ratio",fmt(latest.current_ratio,"×")],["Debt / equity (long-term)",fmt(latest.long_term_debt_to_equity,"×")],
          ["Total assets",fmt(latest.total_assets,"B")],["Equity",fmt(latest.equity,"B")],
          ["Operating cash",fmt(latest.operating_cash_flow,"B")],["Free cash flow",fmt(latest.free_cash_flow,"B")]]
          .map(([label,value]) => <div key={label} className="rounded-xl bg-slate-50 p-3">
            <small><Term>{label}</Term></small><div className="text-xl font-bold">{value}</div></div>)}
      </div>
      <p>{latest.components_available}/4 score inputs · A dash means unavailable.</p>
      {latest.observations && <p className="my-2">{latest.observations}</p>}
      <details className="my-3"><summary className="cursor-pointer font-semibold">{r.name} · {r.history.length} quarterly statements</summary>
        <div className="overflow-auto max-h-80"><table><thead><tr>
          {["Period","Revenue","Net income","Operating cash","Free cash","Margin","Cash margin","Liquidity","Equity / assets","Score"].map(h=><th key={h}><Term>{h}</Term></th>)}
        </tr></thead><tbody>{[...r.history].reverse().map(q=><tr key={q.period}>
          <td>{q.period}</td>{["revenue","net_income","operating_cash_flow","free_cash_flow"].map(k=><td key={k}>{fmt(q[k],"B")}{k==="operating_cash_flow" && q[k]!=null && q.observations?.includes("continuing operations") && " (ongoing business only)"}</td>)}
          <td>{fmt(q.net_margin_pct)}</td><td>{fmt(q.operating_cash_margin_pct)}</td><td>{fmt(q.current_ratio,"×")}</td>
          <td>{fmt(q.equity_to_assets_pct)}</td><td>{fmt(q.health_score,"")}</td>
        </tr>)}</tbody></table></div>
      </details>
    </>}
    <div className="grid md:grid-cols-2 gap-4">
      <div className="rounded-xl bg-slate-50 p-4">
        <small>{r.group.toUpperCase()} · <Term>NET MARGIN</Term></small>
        <div className="text-2xl font-bold my-2">{fmt(r.margin_pct)}</div>
        {r.margin_pct != null && <p>For every $100 in sales, the business {r.margin_pct < 0 ? "lost" : "kept"} ${Math.abs(r.margin_pct).toFixed(2)}.</p>}
        {gap == null ? <p>Too few comparable companies for a median.</p> : <>
          <p>{fmt(Math.abs(gap),"")} percentage points {gap < 0 ? "below" : "above"} the {fmt(r.median)} peer median.</p>
          <p className="mt-2 text-sm">{r.peers.join(" · ")}</p></>}
      </div>
      <div className={r.flag || r.priority ? "rounded-xl bg-amber-50 p-4" : "rounded-xl bg-slate-50 p-4"}>
        <small>NET LOSS IN BOTH NEXT QUARTERS</small>
        <div className="text-2xl font-bold my-2">{status}</div>
        <p>{r.priority ? "The stricter check flagged possible losses." : r.flag ? "The broader check flagged possible losses." : "A loss is still possible even without a warning."}</p>
        {r.drivers.map(d => <p key={d.name}>{d.name} · {d.effect > 0 ? "raises" : d.effect < 0 ? "lowers" : "neutral for"} model risk</p>)}
      </div>
    </div>
    <p className="my-3">Flagged for review ({alerts.length}) · Priority screen ({alerts.filter(x=>x.priority).length})</p>
    <div className="flex flex-wrap gap-2">{alerts.map(x =>
      <button className="underline" key={x.ticker} onClick={() => (select || setChoice)(x.ticker)}>{x.name}{x.priority && " · Priority"}</button>)}</div>
    <p>These warnings can be wrong. Compare the figures with the latest company report.</p>
  </article>;
}
