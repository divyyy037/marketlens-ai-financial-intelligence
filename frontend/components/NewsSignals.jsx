import React from "react";

function Headline({item}) {
  return <li className="mt-2">
    <a href={item.url} className="underline underline-offset-2" target="_blank" rel="noopener noreferrer">{item.title} ↗</a>
    <p>{item.publisher} · {new Date(item.published).toLocaleDateString()}
      {item.rumour && " · Unverified rumour"}
      {item.tone != null && " · Tone " + (item.tone > 0 ? "+" : "") + item.tone.toFixed(2)}
    </p>
  </li>;
}

export default function NewsSignals({row}) {
  const s=row.signals;
  if(!s) return null;
  if(s.status==="unavailable") return <p className="my-4">News is stale or unavailable. Only the financial forecast is shown.</p>;
  const w=s.watch;
  const delta=s.change == null ? "" : (s.change>0?"+":"")+s.change.toFixed(1);
  return <section className="mt-5 border-t border-slate-400/30 pt-4">
    <div className="flex flex-wrap justify-between gap-2">
      <h3 className="font-semibold">News and risk · FY {row.target_fy} {row.target_fp}</h3>
      <p>Updated {new Date(s.as_of).toLocaleString()}{s.status==="partial" && " · Partial coverage"}</p>
    </div>
    <div className="grid lg:grid-cols-2 gap-4 mt-3">
      <div className="rounded-xl bg-teal-500/10 p-4">
        <small>SCREENED NEWS · EXPERIMENTAL</small>
        {s.adjusted != null ? <>
          <div className="my-2 flex items-center gap-3">
            <strong className="text-3xl">{s.adjusted.toFixed(1)}</strong>
            <span>{delta} pts · {s.direction || "Direction unavailable"}</span>
          </div>
          <p>Financial forecast {row.health_score.toFixed(1)} · {s.evidence.length} eligible headline{s.evidence.length===1?"":"s"}</p>
          <ul>{s.evidence.map(item=><Headline key={item.url} item={item}/>)}</ul>
        </> : <p className="mt-2">{row.health_score==null?"No financial score available.":"No eligible business headlines. Financial forecast unchanged."}</p>}
        <details className="mt-3">
          <summary className="cursor-pointer font-semibold">How sentiment changes the score</summary>
          <p>A language model reads the tone of business headlines about one company. Older headlines count half as much every three days. A single story has limited influence. The total change cannot exceed three points.</p>
          <p>We still need future company reports to see if this helps. The historical results below cover financial reports alone.</p>
        </details>
      </div>
      <div className="rounded-xl bg-amber-400/10 p-4">
        <small>WATCHLIST RISK · UNVERIFIED</small>
        <div className="my-2 text-xl font-semibold">{w.attention}</div>
        <p>{w.items.length} reports · {w.rumours} rumour{w.rumours===1?"":"s"}</p>
        {Object.entries(w.topics).map(([name,n])=><div className="mt-1" key={name}>{name} · {n} publisher{n===1?"":"s"}</div>)}
        {w.items.length>0 && <details className="my-3">
          <summary className="cursor-pointer font-semibold">Review reports</summary>
          <ul>{w.items.map(item=><Headline key={item.url} item={item}/>)}</ul>
        </details>}
        <p className="mt-2">A rumour or two publishers on one topic trigger Monitor. Three or more trigger Elevated. This measures attention, not the probability of loss. It never changes the score.</p>
      </div>
    </div>
  </section>;
}
