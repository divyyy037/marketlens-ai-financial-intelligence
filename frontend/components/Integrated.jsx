import Term from "./Term";
import { useEffect, useState } from "react";
import { Banknote, Wallet, Percent, ChartLine } from "lucide-react";
import { ResponsiveContainer, LineChart, Line, CartesianGrid, ReferenceLine, XAxis, YAxis, Tooltip } from "recharts";
import { names, date, fmt } from "../format";
import MetricCard from "./MetricCard";
import { Quarterly } from "./Prism";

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
  if (!points) return <p role="status">Loading trading sessionsâ€¦</p>;
  if (!points.length) return <p>No trading sessions available after this filing.</p>;
  return <>
    <p className="mb-4">From {"$"+fmt(filing.base_price,"")} on {date(filing.base_date)} through {date(points.at(-1).date)}</p>
    <ResponsiveContainer width="100%" height={230}>
      <LineChart data={points} margin={{right:24}}>
        <CartesianGrid vertical={false} strokeDasharray="4 4"/>
        <XAxis dataKey="date" minTickGap={26} tickFormatter={d=>d.slice(5)}/>
        <YAxis tickFormatter={n=>Number(n.toFixed(2))+"%"}/>
        <ReferenceLine y={0} stroke="#94a3b8"/>
        <Tooltip labelFormatter={date} formatter={(v,_,item)=>[fmt(v)+" Â· $"+fmt(item.payload.adj_close,""),"Return"]}/>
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
  if (!data) return <p role="status">Loading dashboardâ€¦</p>;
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
      <div className="edition"><small>THE QUARTERLY &nbsp; / &nbsp; COMPANY REPORT</small>
        <h1>{names[current]}</h1><p>Quarter ended {date(row.period)} Â· Filed {date(row.filed)}</p>
      </div>
      <div className="flex flex-wrap gap-2">
        <select aria-label="Company" value={current} onChange={e=>switchCompany(e.target.value)}>
          {companies.map(t=><option key={t} value={t}>{names[t]}</option>)}
        </select>
        <select aria-label="Quarterly filing" value={row.adsh} onChange={e=>choose(e.target.value)}>
          {filings.map(r=><option key={r.adsh} value={r.adsh}>{date(r.period)} Â· filed {date(r.filed)}</option>)}
        </select>
      </div>
    </div>
    <Quarterly row={row} key={row.adsh}/>
    <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
      <MetricCard icon={Banknote} label="Revenue" value={fmt(row.revenue,"B")} detail={fmt(row.revenue_growth_yoy_pct)+" YoY"}/>
      <MetricCard icon={Wallet} label="Net income" value={fmt(row.net_income,"B")} detail={"Free cash flow "+fmt(row.free_cash_flow,"B")}/>
      <MetricCard icon={Percent} label="Net margin" value={fmt(row.net_margin_pct)} detail="Selected quarter"/>
      <MetricCard icon={ChartLine} label="Latest adjusted close" value={price?"$"+fmt(price.adj_close,""):"â€”"} detail={price?date(price.date):"Unavailable"}/>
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
    <FilingTable latest={latest} selected={row.adsh} onSelect={switchCompany}/>
  </>;
}

const columns = [
  ["ticker","Company"], ["filed","Filed"], ["revenue","Revenue"],
  ["revenue_growth_yoy_pct","YoY growth"], ["net_margin_pct","Net margin"],
  ["forward_1_pct","1 session"], ["forward_5_pct","5 sessions"], ["forward_20_pct","20 sessions"]
];

function FilingTable({latest, selected, onSelect}) {
  const [sort, setSort] = useState("ticker");
  const [query, setQuery] = useState("");
  const company = r => names[r.ticker] || r.ticker;
  const rows = latest.filter(r => (company(r)+" "+r.ticker).toLowerCase().includes(query.trim().toLowerCase()))
    .sort((a,b) => {
      if(sort==="ticker") return company(a).localeCompare(company(b));
      if(a[sort]==null || b[sort]==null) return Number(a[sort]==null)-Number(b[sort]==null);
      return sort==="filed" ? String(b.filed).localeCompare(String(a.filed)) : b[sort]-a[sort];
    });
  const peak = Math.max(1,...latest.map(r=>Number(r.revenue)||0));
  return <article className="filings">
    <div className="filing-tools">
      <div><h2>Latest filing by company</h2>
        <p>Choose a company to see its latest filing. Reporting dates vary.</p></div>
      <input type="search" aria-label="Search filings by company" placeholder="Search companies" value={query} onChange={e=>setQuery(e.target.value)}/>
      <select aria-label="Sort filings" value={sort} onChange={e=>setSort(e.target.value)}>
        {columns.map(([key,label])=><option key={key} value={key}>{label} {key==="ticker"?"A–Z":key==="filed"?"· newest":"↓"}</option>)}
      </select>
    </div>
    <div className="filing-scroll"><table aria-label="Latest filing by company">
      <thead>
        <tr><th colSpan={2}>Company filings</th><th colSpan={3}>Quarterly results</th><th colSpan={3}>Share price change after filing</th></tr>
        <tr>{columns.map(([key,label])=><th key={key} scope="col" aria-sort={sort===key?(key==="ticker"?"ascending":"descending"):undefined}><Term>{label}</Term></th>)}</tr>
      </thead>
      <tbody>{rows.map(r=><tr key={r.adsh} className={r.adsh===selected?"current-filing":""}>
        <td><button aria-current={r.adsh===selected || undefined} onClick={()=>{onSelect(r.ticker);window.scrollTo(0,0);}}>{company(r)} <span aria-hidden="true">↗</span></button></td>
        <td>{date(r.filed)}</td>
        <td><strong>{fmt(r.revenue,"B")}</strong>{r.revenue!=null && <div className="sales-track"><div style={{width:Math.max(0,r.revenue/peak*100)+"%"}}/></div>}</td>
        {columns.slice(3).map(([key])=><td key={key}>{key!=="net_margin_pct" && r[key]>0?"+":""}{fmt(r[key])}</td>)}
      </tr>)}</tbody>
    </table></div>
    {!rows.length && <p role="status">No matching companies. Try another name or ticker.</p>}
    <p className="filing-note">Bars compare quarterly sales with the highest sales in this list. A dash means data is unavailable.</p>
  </article>;
}
