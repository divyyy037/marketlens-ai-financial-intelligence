import Term from "./Term";
import { useEffect, useState } from "react";
import { Activity, Banknote, TrendingUp, TrendingDown } from "lucide-react";
import { ResponsiveContainer, LineChart, CartesianGrid, Line, Tooltip, XAxis, YAxis } from "recharts";
import { date, fmt, names } from "../format";
import MetricCard from "./MetricCard";

const charts = {
  "Adjusted price": [["adj_close", "Close", "var(--ink)"], ["sma_20", "SMA 20", "var(--mid)"], ["sma_50", "SMA 50", "var(--soft)"]],
  "Volatility": [["volatility_20d_annualized_pct", "Annualized volatility", "var(--soft)"]],
  "Drawdown": [["drawdown_pct", "Below historical peak", "var(--ink)"]],
  "Volume": [["volume", "Shares", "var(--ink)"], ["avg_volume_20", "20-session mean", "var(--mid)"]],
};

export default function Prices({ get, ticker, select }) {
  const [sessions, setSessions] = useState(252);
  const [metric, setMetric] = useState("Adjusted price");
  const [data, setData] = useState(null);
  const [error, setError] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    setError(false);
    setData(null);
    Promise.all(["prices", "prices/" + ticker + "?sessions=" + sessions, "prices/" + ticker + "/monthly"]
      .map(path => get(path, signal)))
      .then(([latest, daily, monthly]) => {
        if (!signal.aborted) setData({ latest, daily, monthly });
      })
      .catch(() => { if (!signal.aborted) setError(true); });
    return () => controller.abort();
  }, [ticker, sessions, get]);

  if (error) return <p role="alert">Could not load prices. Check the price views and click Refresh.</p>;
  if (!data) return <p role="status">Loading prices…</p>;
  const { latest, daily, monthly } = data;
  const last = daily.at(-1);
  if (!last) return <p>No price records available.</p>;
  const change = 100 * (last.adj_close / daily[0].adj_close - 1);
  const lines = charts[metric];
  const unit = metric === "Volume" ? "shares" : metric === "Adjusted price" ? "USD" : "%";
  return <>
    <div className="flex flex-wrap items-center justify-between gap-3 mb-5">
      <div><small>PRICE HISTORY · {date(last.date)}</small>
        <h1>{names[ticker] ?? ticker}</h1></div>
      <div className="flex flex-wrap gap-2">
        <select aria-label="Price company" value={ticker} onChange={e => select(e.target.value)}>
          {latest.map(r => <option key={r.ticker} value={r.ticker}>{names[r.ticker] ?? r.ticker}</option>)}
        </select>
        <select aria-label="Trading sessions" value={sessions} onChange={e => setSessions(Number(e.target.value))}>
          {[63,252,756,1260,5000].map(n => <option key={n} value={n}>{n === 5000 ? "Up to 5,000 sessions" : n+" sessions"}</option>)}
        </select>
      </div>
    </div>
    <div className="price-desk"><div className="price-rail">
      <MetricCard label="Adjusted close" value={"$"+fmt(last.adj_close,"")} detail={date(last.date)} icon={Banknote}/>
      <MetricCard label="Period return" value={fmt(change)} negative={change<0} detail={daily.length+" sessions"} icon={TrendingUp}/>
      <MetricCard label="Volatility" value={fmt(last.volatility_20d_annualized_pct)} detail="20 days · annualized" icon={Activity}/>
      <MetricCard label="Current drawdown" value={fmt(last.drawdown_pct)} detail="From historical peak" icon={TrendingDown}/>
    </div>
    <article>
      <div className="flex flex-wrap justify-between items-center gap-3">
        <h2><Term>{metric+" · "+unit}</Term></h2>
        <p>{{"Adjusted price":"The smoother lines show the average price over 20 or 50 trading days.",
          Volatility:"Higher values mean bigger price swings, up or down.",
          Drawdown:"A reading of −10% means the price is 10% below its earlier peak.",
          Volume:"Higher values mean more shares changed hands that day."}[metric]}</p>
        <select aria-label="Price indicator" value={metric} onChange={e => setMetric(e.target.value)}>
          {Object.keys(charts).map(k => <option key={k}>{k}</option>)}
        </select>
      </div>
      <p className="my-3">{date(daily[0].date)} – {date(last.date)}
        {lines.map(([k,label,color]) => <span className="ml-3" key={k}><span style={{color}}>●</span> {label}</span>)}
      </p>
      <ResponsiveContainer width="100%" height={310}>
        <LineChart data={daily} margin={{right:20}}>
          <CartesianGrid vertical={false} strokeDasharray="4 4"/>
          <XAxis dataKey="date" minTickGap={32} tickFormatter={d=>d.slice(2)}/>
          <YAxis domain={["auto","auto"]} tickFormatter={v=>unit==="shares"?fmt(v/1e6,"M"):Number(v.toFixed(2))}/>
          <Tooltip formatter={v=>unit==="shares"?Math.round(v).toLocaleString():fmt(v,unit==="%"?"%":"")}/>
          {lines.map(([key,label,color],i)=><Line strokeDasharray={[undefined,"8 5","2 4"][i]} key={key} dataKey={key} name={label} stroke={color} strokeWidth={2} dot={false} isAnimationActive={false}/>)}
        </LineChart>
      </ResponsiveContainer>
    </article></div>
    <div className="grid xl:grid-cols-2 gap-4 mt-4">
      <article className="overflow-auto"><h2>Market snapshot</h2><p>Choose a company to explore its history.</p>
        <div className="filing-scroll"><table><thead><tr><th>Company</th><th>1 day</th><th>20 days</th><th><Term>Rel. volume</Term></th></tr></thead>
        <tbody>{latest.map(r=><tr key={r.ticker} className={ticker===r.ticker?"bg-teal-50":""}>
          <td><button className="text-teal-700 font-bold underline" onClick={()=>select(r.ticker)}>{names[r.ticker] ?? r.ticker}</button></td>
          <td>{fmt(r.return_1d_pct)}</td><td>{fmt(r.return_20d_pct)}</td><td>{fmt(r.relative_volume,"×")}</td>
        </tr>)}</tbody></table></div>
      </article>
      <article className="overflow-auto"><h2>{names[ticker] ?? ticker} · Latest 12 months</h2><p>Last available session per month. Latest month may be partial.</p>
        <div className="filing-scroll"><table><thead><tr><th>Date</th><th><Term>Adj. USD</Term></th><th><Term>Return</Term></th></tr></thead>
        <tbody>{[...monthly].reverse().map(r=><tr key={r.date}><td>{r.date}</td><td>{fmt(r.adj_close,"")}</td><td>{fmt(r.monthly_return_pct)}</td></tr>)}</tbody></table></div>
      </article>
    </div>
  </>;
}
