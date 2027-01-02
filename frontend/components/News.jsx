import Term from "./Term";
import React, { useEffect, useState } from "react";
import { names } from "../format";

const tones = {all:"All headlines",positive:"Positive",neutral:"Neutral",negative:"Negative"};
const colors = {all:"#64748b",positive:"#0d9488",neutral:"#64748b",negative:"#e75d57"};
const timestamp = value => new Date(value).toLocaleString("en-US", {
  month:"short", day:"numeric", hour:"numeric", minute:"2-digit", timeZoneName:"short",
});

export default function News({get,revision,focus,select}) {
  const [report,setReport] = useState(null);
  const [watch,setWatch]=useState(false);
  const [minimum,setMinimum]=useState(1);
  const [company,choose] = useState(focus || "all");
  const [official,setOfficial] = useState(false);
  const [tone,filter] = useState("all");
  const [limit,show] = useState(15);
  useEffect(()=>{
    const controller = new AbortController();
    setReport(null);
    get("news",controller.signal).then(data=>{
      if(!controller.signal.aborted) setReport(data);
    }).catch(()=>{if(!controller.signal.aborted) setReport(false);});
    return ()=>controller.abort();
  },[get,revision]);
  if(report===null) return <p role="status">Loading financial news…</p>;
  if(!report?.articles) return <p role="alert">News unavailable. Run the daily news refresh and try again.</p>;
  const rows=report.articles.filter(r=>(r.relevance?.score ?? 1)>=minimum).filter(r=>!official || r.source_class==="Official release").filter(r=>company==="all" || (company==="market" ? !r.tickers.length : r.tickers.includes(company)));
  const leads=(report.watchlist || []).filter(r=>company==="all" || (r.tickers.includes(company) && (r.rumour || r.coverage[company]>=2)));
  const visible=rows.filter(r=>tone==="all" || r.sentiment===tone);
  return <>
    <small>DAILY BRIEFING · LAST 7 DAYS AT COLLECTION</small>
    <div className="flex flex-wrap items-center justify-between gap-3">
      <h1>Financial news</h1>
      <select aria-label="News coverage" value={company} onChange={e=>{choose(e.target.value);if(names[e.target.value]) select?.(e.target.value);filter("all");show(15);}}>
        <option value="all">All coverage</option>{!watch && <option value="market">Broader market</option>}
        {Object.entries(names).sort((a,b)=>a[1].localeCompare(b[1])).map(([k,v])=><option key={k} value={k}>{v}</option>)}
      </select>
    </div>
    <p>Collected {timestamp(report.generated)} · Refresh reloads the saved edition.</p>
    {Date.now()-Date.parse(report.generated)>36*3600000 && <p role="alert">This edition is over 36 hours old.</p>}
    <div className="flex flex-wrap gap-2 my-4">
      {["Screened news","Market watchlist"].map((label,i)=><button key={label} aria-pressed={watch===Boolean(i)}
        className={"border rounded-lg px-4 py-2 font-semibold "+(watch===Boolean(i)?"bg-teal-800 text-white":"")}
        onClick={()=>{setWatch(Boolean(i)); if(company==="market") choose("all"); show(15);}}>
        {label}{i===1?" ("+leads.length+")":""}
      </button>)}
    </div>
    {watch ? <article>
      <h2><Term>Market watchlist</Term></h2>
      <p>Unverified stories about companies. We include rumours and topics covered by at least two publishers within seven days. Coverage measures attention, not accuracy or trading impact.</p>
      <p className="mt-2">Excluded from sentiment totals and financial forecasts.</p>
      {!leads.length && <p className="mt-4">No qualifying reports for this selection.</p>}
      {leads.map(r=><div key={r.url} className="py-4 border-b border-slate-400/20">
        <div className="flex flex-wrap gap-2 mb-2 items-center text-sm">
          <span className="rounded px-2 py-1 bg-amber-400/20 font-semibold">{r.rumour?"Unverified rumour":"Unverified coverage"}</span>
          <strong>{r.topic}</strong>
        </div>
        <a className="font-semibold text-lg hover:underline" href={r.url} target="_blank" rel="noopener noreferrer">{r.title} ↗</a>
        <p>{r.publisher} · {timestamp(r.published)}</p>
        <p className="mt-1">{r.tickers.map(t=>names[t]+" · "+r.coverage[t]+" publisher"+(r.coverage[t]===1?"":"s")+" covering this topic").join(" / ")}</p>
      </div>)}
    </article> : <>
    <label className="flex flex-wrap gap-2 items-center my-3">Show stories about
      <select aria-label="Financial relevance" value={minimum} onChange={e=>{setMinimum(Number(e.target.value));filter("all");show(15);}}>
        <option value={1}>Companies and the wider economy</option>
        <option value={2}>Company finances and business changes</option>
        <option value={3}>Company finances only</option>
      </select>
    </label>
    <p>3/3 covers money earned, spent or borrowed. 2/3 covers business changes such as layoffs. 1/3 covers markets and the economy. These numbers describe the topic, not whether a claim is true.</p>
    <label className="flex items-center gap-2 my-3">
      <input type="checkbox" checked={official} onChange={e=>{setOfficial(e.target.checked);filter("all");show(15);}} />
      Official releases only
    </label>
    <p>We check publisher names and article links against an approved list. Individual claims have not been independently fact-checked.</p>
    {!!report.unavailable?.length && <p role="status">Unavailable feeds · {report.unavailable.map(t=>names[t]||t).join(", ")}</p>}
    <div className="tone-strip">
      {Object.entries(tones).map(([key,label])=>{
        const n=key==="all"?rows.length:rows.filter(r=>r.sentiment===key).length;
        return <button key={key} aria-pressed={tone===key} className="text-left rounded-xl p-4 border"
          style={{borderColor:tone===key?colors[key]:"#94a3b855",background:tone===key?colors[key]+"19":""}}
          onClick={()=>{filter(key);show(15);}}>
          {label}<strong className="block text-2xl my-1">{n}</strong>
          <div className="h-1 rounded bg-slate-400/20"><div className="h-1 rounded" style={{background:colors[key],width:(100*n/(rows.length||1))+"%"}} /></div>
        </button>;
      })}
    </div>
    <p>We measure how positive or negative a headline sounds. Only screened business news about one company can affect its separate experimental estimate. Rumours never change the score.</p>
    <article className="news-grid">
      {!visible.length && <p>No headlines match this selection.</p>}
      {visible.slice(0,limit).map((r,i)=><div key={r.url} className="news-item"><small>{String(i+1).padStart(2,"0")} / {i===0?"LEAD STORY":"BRIEF"}</small>
        <div className="flex flex-wrap gap-2 items-center mb-2 text-sm">
          <span className="rounded px-2 py-1 font-semibold" style={{background:colors[r.sentiment]+"24"}}>{tones[r.sentiment]}</span>
          <span className="font-semibold">{r.source_class} · {r.publisher}</span>
          {r.relevance && <span>{r.relevance.reason} · {r.relevance.score}/3</span>}
          {r.tickers.map(t=>names[t]).join(" · ") || "Broader market"}
        </div>
        <a className="font-semibold text-lg hover:underline" href={r.url} target="_blank" rel="noopener noreferrer">{r.title} ↗</a>
        <p className="mt-1">{timestamp(r.published)}</p>
      </div>)}
      {limit<visible.length && <button className="mt-4 underline" onClick={()=>show(limit+15)}>Show more headlines ({visible.length-limit} remaining)</button>}
    </article>
    </>}
  </>;
}
