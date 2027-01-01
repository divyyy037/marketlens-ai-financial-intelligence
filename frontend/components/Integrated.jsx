import Term from "./Term";
import { useEffect, useState } from "react";
import { Banknote, Wallet, Percent, ChartLine } from "lucide-react";
import { ResponsiveContainer, LineChart, Line, CartesianGrid, ReferenceLine, XAxis, YAxis, Tooltip } from "recharts";
import { names, date, fmt } from "../format";
import MetricCard from "./MetricCard";

function PricePath({ get, filing }) {
  const [points, setPoints] = useState(null);
  const [failed, fail] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    get("filings/" + filing.ticker + "/" + encodeURIComponent(filing.adsh) + "/prices", controller.signal)
      .then(rows => { if (!controller.signal.aborted) setPoints(rows); })
      .catch(() => { if (!controller.signal.aborted) fail(true); });
    return () => controller.abort();
  }, [get, filing]);
  if (failed) return <p role="alert">Price history unavailable. Click Refresh to retry.</p>;
  if (!points) return <p role="status">Loading trading sessions…</p>;
  if (!points.length) return <p>No trading sessions available after this filing.</p>;
  return <>
    <p className="mb-4">From {"$"+fmt(filing.base_price,"")} on {date(filing.base_date)} through {date(points.at(-1).date)}</p>
    <ResponsiveContainer width="100%" height={230}>
      <LineChart data={points} margin={{right:24}}>
        <CartesianGrid vertical={false} strokeDasharray="4 4"/>
        <XAxis dataKey="date" minTickGap={26} tickFormatter={d=>d.slice(5)}/>
        <YAxis tickFormatter={n=>Number(n.toFixed(2))+"%"}/>
        <ReferenceLine y={0} stroke="#94a3b8"/>
        <Tooltip labelFormatter={date} formatter={(v,_,item)=>[fmt(v)+" · $"+fmt(item.payload.adj_close,""),"Return"]}/>
        <Line dataKey="change_pct" stroke="#0d9488" strokeWidth={3} dot={{r:2}} isAnimationActive={false}/>
      </LineChart>
    </ResponsiveContainer>
  </>;
}

export default function Integrated({get, ticker, select}) {
  const [data, setData] = useState(null);
  const [choice, choose] = useState("");
  const [failed, fail] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    Promise.all(["filings","prices"].map(path=>get(path,controller.signal)))
      .then(([rows,prices])=>{if (!controller.signal.aborted) setData({rows,prices});})
      .catch(()=>{if (!controller.signal.aborted) fail(true);});
    return ()=>controller.abort();
  },[get]);
  if (failed) return <p role="alert">Could not load filings and prices. Check the API and click Refresh.</p>;
  if (!data) return <p role="status">Loading dashboard…</p>;
  if (!data.rows.length) return <p>No quarterly filings available.</p>;
  const companies = [...new Set(data.rows.map(r=>r.ticker))].sort((a,b)=>names[a].localeCompare(names[b]));
  const current = companies.includes(ticker) ? ticker : companies[0];
  const filings = data.rows.filter(r=>r.ticker===current);
  const row = filings.find(r=>r.adsh===choice) ?? filings[0];
  const price = data.prices.find(p=>p.ticker===current);
  const latest = companies.map(t=>data.rows.find(r=>r.ticker===t));
  function switchCompany(t) { choose(""); select(t); }
  return <>
    <div className="flex flex-wrap items-center justify-between gap-4 mb-5">
      <div><small>QUARTERLY RESULTS & MARKET PERFORMANCE</small>
        <h1>{names[current]}</h1><p>Quarter ended {date(row.period)} · Filed {date(row.filed)}</p>
      </div>
      <div className="flex flex-wrap gap-2">
        <select aria-label="Company" value={current} onChange={e=>switchCompany(e.target.value)}>
          {companies.map(t=><option key={t} value={t}>{names[t]}</option>)}
        </select>
        <select aria-label="Quarterly filing" value={row.adsh} onChange={e=>choose(e.target.value)}>
          {filings.map(r=><option key={r.adsh} value={r.adsh}>{date(r.period)} · filed {date(r.filed)}</option>)}
        </select>
      </div>
    </div>
    <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
      <MetricCard icon={Banknote} label="Revenue" value={fmt(row.revenue,"B")} detail={fmt(row.revenue_growth_yoy_pct)+" YoY"}/>
      <MetricCard icon={Wallet} label="Net income" value={fmt(row.net_income,"B")} detail={"Free cash flow "+fmt(row.free_cash_flow,"B")}/>
      <MetricCard icon={Percent} label="Net margin" value={fmt(row.net_margin_pct)} detail="Selected quarter"/>
      <MetricCard icon={ChartLine} label="Latest adjusted close" value={price?"$"+fmt(price.adj_close,""):"—"} detail={price?date(price.date):"Unavailable"}/>
    </div>
    <div className="grid lg:grid-cols-3 gap-4 my-4">
      <article className="lg:col-span-2 min-w-0"><h2><Term>Adjusted return after filing</Term></h2>
        <PricePath key={row.adsh} filing={row} get={get}/>
      </article>
      <article><h2>Return by horizon</h2>
        <p>Measured from the first trading close after the filing date.</p>
        {[1,5,20].map(n=>{
          const v=row["forward_"+n+"_pct"];
          return <div key={n} className="flex justify-between items-center border-b border-slate-400/30 py-4">
            <span>{n} {n===1?"session":"sessions"}</span>
            <strong className={v<0?"text-red-700 text-xl":"text-teal-700 text-xl"}>{fmt(v)}</strong>
          </div>;
        })}
        <p className="mt-4">A dash means the figure is unavailable.</p>
      </article>
    </div>
    <article><h2>Latest filing by company</h2>
      <p>Choose a company to see its latest filing. Reporting dates vary.</p>
      <div className="overflow-x-auto"><table>
        <thead><tr>{["Company","Filed","Revenue","YoY growth","Net margin","1 session","5 sessions","20 sessions"].map(h=><th key={h}><Term>{h}</Term></th>)}</tr></thead>
        <tbody>{latest.map(r=><tr key={r.adsh} className={r.adsh===row.adsh?"bg-teal-50":""}>
          <td><button className="font-bold text-teal-800 underline" onClick={()=>{switchCompany(r.ticker);window.scrollTo(0,0);}}>{names[r.ticker]}</button></td>
          <td>{date(r.filed)}</td><td>{fmt(r.revenue,"B")}</td><td>{fmt(r.revenue_growth_yoy_pct)}</td><td>{fmt(r.net_margin_pct)}</td>
          {[1,5,20].map(n=><td key={n}>{fmt(r["forward_"+n+"_pct"])}</td>)}
        </tr>)}</tbody>
      </table></div>
    </article>
  </>;
}
