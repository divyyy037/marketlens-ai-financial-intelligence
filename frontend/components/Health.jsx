import Term from "./Term";
import Outlook from "./Outlook";
import EarlyWarning from "./EarlyWarning";
import Intelligence from "./Intelligence";
import SimpleHealth from "./SimpleHealth";
import HealthTrends from "./HealthTrends";
import React, { useEffect, useState } from "react";
import { date, fmt, names } from "../format";

const metrics = [
  ["net_margin_pct", "Net margin", "%"],
  ["operating_cash_margin_pct", "Operating cash margin", "%"],
  ["current_ratio", "Current ratio", "×"],
  ["equity_to_assets_pct", "Equity / assets", "%"],
];
const period = r => "FY " + r.fy + (r.fp === "FY" ? "" : " · " + r.fp);
const points = v => v == null ? "—" : v.toFixed(1);

export default function Health({ revision, get, ticker, select }) {
  const [data, setData] = useState(null);
  const [mode, setMode] = useState("annual");
  const [id, setId] = useState("");
  const [advanced, setAdvanced] = useState(() => localStorage.getItem("healthView") === "advanced");
  useEffect(() => {
    const controller = new AbortController();
    setData(null);
    get("financial-health", controller.signal)
      .then(result => { if (!controller.signal.aborted) setData(result); })
      .catch(() => { if (!controller.signal.aborted) setData(false); });
    return () => controller.abort();
  }, [revision, get]);
  if (data === null) return <p role="status">Loading financial health…</p>;
  if (!data?.[mode]?.length) return <p role="alert">Financial health report unavailable. Run the local refresh and try again.</p>;
  const all = data[mode];
  const companies = data.intelligence?.rows.map(r => r.ticker) || [...new Set(all.map(r => r.ticker))];
  const changeCompany = t => { setId(""); select(t); };
  const picker = <><select aria-label="Company" value={ticker} onChange={e => changeCompany(e.target.value)}>
    {companies.map(t => <option key={t} value={t}>{names[t]}</option>)}
  </select>
    {data.intelligence && <select aria-label="Explanation level" value={advanced ? "advanced" : "beginner"}
      onChange={e => {setAdvanced(e.target.value==="advanced"); setId(""); localStorage.setItem("healthView",e.target.value);}}>
      <option value="beginner">Beginner</option><option value="advanced">Advanced</option>
    </select>}</>;
  const history = all.filter(r => r.ticker === ticker).reverse();
  const row = history.find(r => r.adsh === id) || history[0];
  const expanded = data.intelligence?.rows.find(r => r.ticker === ticker);
  if (!advanced && expanded?.history?.length) return <>
    <div className="flex flex-wrap gap-3 items-center justify-between">
      <h1>{expanded.name}</h1><div className="flex flex-wrap gap-2">{picker}</div>
    </div>
    <SimpleHealth company={expanded} outlook={data.outlook?.find(r=>r.ticker===ticker)}
      warning={data.warnings?.find(r=>r.ticker===ticker)} />
  </>;
  const overview = <>
    {expanded && <Intelligence key={ticker} report={data.intelligence} ticker={ticker} select={changeCompany} />}
    <EarlyWarning rows={data.warnings} ticker={ticker} choose={changeCompany} />
    {data.version >= 3 && <Outlook data={data} ticker={ticker} />}
  </>;
  if (!row) return <>
    <div className="flex flex-wrap items-center justify-between"><h1>{names[ticker]}</h1>{picker}</div>
    {expanded ? <><p>Quarterly reports only. Choose a company above to update this entire page.</p>{overview}</>
      : <p role="alert">{data.coverage_notice || "No financial statements for this company."}</p>}
  </>;
  const previous = history.find(r => r.fy === row.fy - 1 && r.fp === row.fp);
  const change = previous?.health_score != null && row.health_score != null
    ? row.health_score - previous.health_score : null;
  return <>
    <small><Term>FINANCIAL HEALTH</Term></small>
    <div className="flex flex-wrap justify-between items-center gap-3 mb-5">
      <h1>{names[ticker]}</h1>
      <div className="flex flex-wrap gap-2">
        {picker}
        <select aria-label="Statement type" value={mode} onChange={e => { setId(""); setMode(e.target.value); }}>
          <option value="annual">Annual</option><option value="quarterly">Quarterly</option>
        </select>
        <select aria-label="Fiscal period" value={row.adsh} onChange={e => setId(e.target.value)}>
          {history.map(r => <option key={r.adsh} value={r.adsh}>{period(r)}</option>)}
        </select>
      </div>
    </div>
    {data.coverage_notice && <p role="status">{data.coverage_notice}</p>}
    <div className="grid lg:grid-cols-3 gap-4">
      <article className="!bg-[#10263d] !text-white">
        <small className="!text-[#69e6bb]"><Term>HEALTH SCORE</Term></small>
        <div className="my-3"><strong className="text-5xl">{points(row.health_score)}</strong> / 100</div>
        {change != null && <div>{change > 0 ? "+" : ""}{points(change)} points vs {period(previous)}</div>}
        <p className="!text-slate-300 mt-2">{row.components_available} of 4 components available</p>
      </article>
      <article className="lg:col-span-2">
        <h2>{row.profitability} · {period(row)}</h2>
        <p>Period ended {date(row.period)} · Filed {date(row.filed)}</p>
        <div className="grid grid-cols-2 md:grid-cols-3 gap-4 mt-4">
          {[["Revenue",row.revenue],["Net income",row.net_income],["Free cash flow",row.free_cash_flow],
            ["Operating profit",row.operating_income],["Working capital",row.working_capital],
            ["Long-term debt / equity",row.long_term_debt_to_equity,"×"]].map(([name,value,unit]) =>
            <div key={name}><p><Term>{name}</Term></p><strong className="text-lg">{fmt(value, unit || "B")}</strong></div>)}
        </div>
      </article>
    </div>
    <article className="my-4">
      <h2>What drives the score</h2>
      <p>We look at profit, cash from running the business, ability to pay upcoming bills and how much the owners would have left after debts. Each counts for a quarter of the score.</p>
      {metrics.map(([key,label,unit]) => {
        const score = row[key+"_points"];
        return <div key={key} className="grid grid-cols-[1fr_auto] sm:grid-cols-[2fr_1fr_3fr_1fr] gap-3 items-center mt-5">
          <strong><Term>{label}</Term></strong><span>{fmt(row[key],unit)}</span>
          <div className="rounded-full bg-slate-200 h-2 overflow-hidden">
            <div className="bg-teal-600 h-full" style={{width:(score ?? 0)+"%"}} />
          </div>
          <span className="text-right">{points(score)} / 100</span>
        </div>;
      })}
      {row.observations && <div className="mt-5 border-l-4 border-amber-500 pl-3">{row.observations}</div>}
      {row.annual_difference && <p className="mt-3">Quarterly revenue or net income totals differ from the annual disclosure for this year.</p>}
      <details className="mt-5">
        <summary className="cursor-pointer font-semibold">How scoring works</summary>
        <p className="mt-2">MarketLens uses fixed reference values for 0, 50 and 100 points. Scores vary linearly between them and stop at the endpoints. Industries have different operating needs. Even 100 does not imply zero risk.</p>
        {metrics.map(([k,label,u]) => <p key={k}><Term>{label}</Term> · {data.anchors[k].map(n=>n+u).join(" / ")}</p>)}
      </details>
    </article>
    {row === history[0] && overview}
    {data.version >= 2 && <HealthTrends row={row} history={history} events={data.anomalies} choose={setId} />}
    <article className="overflow-x-auto">
      <h2>{mode === "annual" ? "Annual" : "Quarterly"} history</h2>
      <table><thead><tr>{["Period","Revenue","Net income","Net margin","Free cash flow","Score","Flags"].map(s=><th key={s}><Term>{s}</Term></th>)}</tr></thead>
      <tbody>{history.map(r=><tr key={r.adsh} className={r.adsh===row.adsh?"font-bold":""}>
        <td><button className="underline" onClick={()=>setId(r.adsh)}>{period(r)}</button></td>
        <td>{fmt(r.revenue,"B")}</td><td>{fmt(r.net_income,"B")}</td><td>{fmt(r.net_margin_pct)}</td>
        <td>{fmt(r.free_cash_flow,"B")}</td><td>{points(r.health_score)}</td><td>{r.metrics_checked ? r.alert_count : "—"}</td>
      </tr>)}</tbody></table>
    </article>
    <p className="mt-4">SEC statements · Report generated {date(data.generated.slice(0,10))} · A dash means unavailable. The score describes reported results and does not forecast future performance.</p>
  </>;
}
