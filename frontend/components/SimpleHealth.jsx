import Term from "./Term";
import React from "react";
import { date, fmt } from "../format";

const money = v => v == null ? "Unavailable" : new Intl.NumberFormat("en-US", {
  style:"currency", currency:"USD", notation:"compact", compactDisplay:"long", maximumFractionDigits:2,
}).format(v);
const profit = n => n == null ? "No estimate" : n === 0 ? "Broke even" :
  (n > 0 ? "Profit of " : "Loss of ") + money(Math.abs(n));

export default function SimpleHealth({ company, outlook, warning }) {
  const q = company.history.at(-1);
  const prior = company.history.find(r => r.fy === q.fy-1 && r.fp === q.fp);
  const recent = company.history.slice(-8);
  const scale = Math.max(1,...recent.map(r => Math.abs(r.net_income)));
  const signals = outlook?.signals;
  return <>
    <div className="health-spread"><article className="health-lead">
      <small>REPORTED RESULTS · {date(q.period)}</small>
      <h2>{profit(q.net_income)}</h2>
      <p>{company.name} reported {money(q.revenue)} in sales for the quarter.
        {" "}For every $100 in sales, the business {q.net_margin_pct < 0 ? "lost" : "kept"} ${Math.abs(q.net_margin_pct).toFixed(2)}.</p>
      {prior && <p className="mt-2">Same quarter last year · {profit(prior.net_income)} on sales of {money(prior.revenue)}.</p>}
      <div className="grid md:grid-cols-2 gap-5 mt-5">
        <div><div aria-hidden="true" className="score-ring" style={{"--score":(q.health_score??0)*3.6+"deg"}}/><small><Term>FINANCIAL HEALTH</Term></small>
          <h3 className="text-2xl font-bold">{q.health_score == null ? "Incomplete" : q.health_score + " / 100"}</h3>
          <p>Higher scores mean stronger results across profit, cash, upcoming bills and the value left after debts.</p>
          {q.observations?.includes("continuing operations") && <p>Cash figures cover only parts of the business still operating.</p>}
        </div>
        <div><small><Term>CASH FROM EVERYDAY BUSINESS</Term></small>
          <h3 className="text-2xl font-bold">{money(q.operating_cash_flow)}</h3>
          <p>{q.operating_cash_flow == null ? "No comparable figure was available." : q.operating_cash_flow < 0 ?
            "The business spent more cash running its operations than it brought in." :
            "Profit and cash can differ because customers may pay later."}</p>
        </div>
      </div>
    </article>
    <article className="profit-tape">
      <h2>How has profit changed?</h2>
      <p>Each bar shows one quarter. Longer bars mean larger profits or losses. Read from oldest to newest.</p>
      {recent.map(r => <div className="grid grid-cols-[5rem_1fr_8rem] items-center gap-2 text-sm mt-3" key={r.period}>
        <span>{r.fp} {r.fy}</span>
        <div className="flex items-center h-4"><div className="w-1/2 flex justify-end border-r border-slate-400 h-full">
          {r.net_income < 0 && <div className="bg-orange-600 rounded-l" style={{width:(-100*r.net_income/scale)+"%"}}/>}
        </div><div className="w-1/2 h-full">
          {r.net_income > 0 && <div className="bg-teal-600 rounded-r h-full" style={{width:(100*r.net_income/scale)+"%"}}/>}
        </div></div>
        <span className="text-right">{money(r.net_income)}</span>
      </div>)}
      <p className="text-sm mt-3">Losses extend left. Profits extend right. Company financial years can differ from calendar years.</p>
    </article></div>
    <div className="grid gap-4 md:grid-cols-2 my-4">
      <article>
        <small>WHAT TO WATCH</small>
        <h2>{warning?.flags.length ? "Worth a closer look" : "Financial checks"}</h2>
        {warning?.flags.map(f => <p key={f.label} className="mt-2">{f.reason}</p>)}
        {!warning?.flags.length && <p>{warning ? "Available figures did not trigger a warning." : "Checks unavailable."}</p>}
        {!!warning?.missing.length && <p>Some figures were missing. See Advanced for details.</p>}
        {company.flag != null && <p className="mt-3">{company.flag ? "There is a warning for possible losses in both next quarters." : "No warning for repeated losses. Losses are still possible."}</p>}
      </article>
      <article>
        <small><Term>NEXT QUARTER · ESTIMATE</Term></small>
        <h2>{profit(outlook?.net_income)}</h2>
        {outlook && <p>Estimated sales of {money(outlook.revenue)}. Estimated health score {fmt(outlook.health_score,"")}/100. These estimates can be wrong.</p>}
        {outlook?.low_net_income < 0 && outlook.high_net_income >= 0 && <p>The estimated range includes both a profit and a loss.</p>}
        <p className="mt-3">{!signals?.watch ? "Current news is unavailable." :
          signals.watch.items.length ? "Unverified reports are on the watchlist. They do not change this forecast." :
          "No unverified stories met the watchlist rules."}</p>
        <a className="underline" href="#news">Read financial news</a>
      </article>
    </div>
  </>;
}
