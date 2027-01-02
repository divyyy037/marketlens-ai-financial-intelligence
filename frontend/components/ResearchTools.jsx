import React, { useState } from "react";
import { date } from "../format";
import Term from "./Term";

const metrics = [
  ["Sales", "revenue"], ["Net income", "net_income"],
  ["Net margin", "net_margin_pct"], ["Free cash flow", "free_cash_flow"],
  ["Health / 100", "health_score"]
];
const usd = new Intl.NumberFormat("en-US", {style:"currency",currency:"USD",notation:"compact",maximumFractionDigits:2});
export function comparison(companies) {
  return metrics.map(([label,key]) => [label,...companies.map(c => {
    const value = c.history.at(-1)[key];
    if (!Number.isFinite(value)) return "Unavailable";
    if (key === "health_score") return value.toFixed(1);
    if (key === "net_margin_pct") return value.toFixed(2)+"%";
    return usd.format(value);
  })]);
}

export function Comparison({group,table}) {
  const [a,b] = group.map(c => c.history.at(-1));
  const gap = a.net_margin_pct != null && b.net_margin_pct != null ?
    a.net_margin_pct - b.net_margin_pct : null;
  return <article className="ask-panel mb-4">
    <h2>Latest quarter side by side</h2>
    {a.period !== b.period && <p className="mb-3">These quarters ended on different dates. Seasonal differences can affect the comparison.</p>}
    <div className="filing-scroll"><table>
      <thead><tr><th>Measure</th>{group.map(c => <th key={c.ticker}>{c.name}<br/>{date(c.history.at(-1).period)}</th>)}</tr></thead>
      <tbody>{table.map(([label,x,y]) => <tr key={label}><td><Term>{label}</Term></td><td>{x}</td><td>{y}</td></tr>)}</tbody>
    </table></div>
    {gap != null && <p className="mt-3">{Math.abs(gap)<0.01 ? "Both companies had nearly the same profit margin." :
      group[gap>0?0:1].name+" had a higher profit margin by "+Math.abs(gap).toFixed(2)+" percentage points."}</p>}
    <p className="mt-2">{group[1].name} · Filed {date(b.filed)} · SEC {b.adsh}</p>
  </article>;
}

function calculate(q, company) {
  const average = /\b(average|avg|mean)\b/.test(q);
  const monthly = /\b(monthly|month)\b/.test(q) || (average && /\bmonths\b/.test(q) && !/quarterly/.test(q));
  const year = q.match(/\b(?:fy\s*)?(20\d\d)\b/)?.[1];
  const quarter = q.match(/\bq([1-4])\b/)?.[1];
  const span = q.match(/\b(?:last|past|trailing|previous)\s+(\d+)\s+(months?|quarters?|years?)\b/);
  const guide = "Try “average monthly sales”, “total profit in FY 2025” or “average sales over the last 4 quarters”.";
  if (/\b(next|forecast|predict|growth|grew|change|increase|decrease|highest|lowest|median|margin|daily|weekly|yesterday|last month|this month|by month|each month)\b/.test(q)
      || /\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b/.test(q)
      || (!span && /\b\d+\s+(months?|quarters?|years?)\b/.test(q))
      || (!span && !year && !quarter && /\b(years|year|quarters)\b/.test(q) && !/last year|past year/.test(q))
      || (q.match(/20\d\d/g)||[]).length>1 || (span && (year || quarter)))
    return "I can calculate averages from complete fiscal quarters only. "+guide;
  const fields = [
    [/sales|revenue/,"revenue","sales"],
    [/profit|net income|earnings/,"net_income","net profit"],
    [/operating cash/,"operating_cash_flow","operating cash flow"],
    [/free cash|fcf/,"free_cash_flow","free cash flow"]
  ].filter(([pattern])=>pattern.test(q));
  if (!fields.length) return guide;
  const history = company.history;
  const index = r => Number(r.fy)*4 + Number(r.fp.slice(1));
  let count = 1;
  let end = history.at(-1);
  if (span) {
    count = Number(span[1]) * ({month:1/3,quarter:1,year:4})[span[2].replace(/s$/,"")];
  } else if (year || quarter) {
    count = quarter ? 1 : 4;
    end = history.findLast(r=>(!year || Number(r.fy)===Number(year)) && r.fp==="Q"+(quarter || 4));
  } else if (/last quarter|previous quarter/.test(q)) end = history.at(-2);
  else if (/last year|past year|yearly|annual/.test(q)) count = 4;
  else if (/\b(months|years|quarters|since|between|from)\b/.test(q)) return guide;
  if (!Number.isInteger(count) || count<1) return "Only complete quarters are available. Choose a multiple of three months.";
  const rows = end ? history.filter(r=>index(r)<=index(end) && index(r)>index(end)-count) : [];
  if (rows.length!==count || new Set(rows.map(index)).size!==count)
    return company.name+" · Incomplete data for that period.";
  const divisor = monthly ? count*3 : average ? count : 1;
  const label = monthly ? "Average monthly" : average ? "Average quarterly" : "Total";
  const lines = fields.map(([,key,name])=>{
    if (!rows.every(r=>Number.isFinite(r[key]))) return name+" unavailable for this period.";
    const sum = rows.reduce((s,r)=>s+r[key],0);
    return label+" "+name+" · "+usd.format(sum/divisor)+
      (monthly ? " per month\n"+usd.format(sum)+" ÷ "+divisor+" months" : "");
  });
  return [company.name+" · "+count+" fiscal quarter"+(count===1?"":"s")+" ended "+date(end.period),
    ...lines, monthly ? "Calculated from quarterly totals. Individual months may differ." : "",
    "SEC · "+rows.map(r=>r.adsh).join(", ")].filter(Boolean).join("\n");
}

export function answer(question, records, companies) {
  const q = question.trim().toLowerCase().replace(/['’]s\b/g,"").replace(/\b(?:one|1)[ -]month\b/g,"monthly");
  if (/\b(stock|stocks|price|buy|sell|invest|dividends?|debt)\b/.test(q))
    return "I cover the latest quarterly results and the next quarter estimate. Try asking about sales or profit.";
  const named = companies.filter(c => [c.name,c.ticker].some(n =>
    (" "+q.replace(/[?!,]/g," ")+" ").includes(" "+n.toLowerCase()+" ")));
  if (named.some(c => !records.some(x=>x.company.ticker===c.ticker)))
    return "Select that company above to include its figures.";
  const selected = named.length ? records.filter(x=>named.includes(x.company)) : records;
  if (/\b(average|avg|mean|monthly|months?|weekly|daily|annual|yearly|total|(?:fy\s*)?20\d\d|q[1-4]|last|past|previous|trailing|highest|lowest|median)\b/.test(q))
    return selected.map(({company})=>calculate(q,company)).join("\n\n");
  const topics = [
    /profit|loss|losing|lost|earn|net income|make money|made money/,
    /sales|revenue|growth|growing/,
    /cash/,
    /health|score|doing/
  ];
  const indices = /next|forecast|predict|estimate|outlook/.test(q) ? [4] :
    topics.flatMap((pattern,i)=>pattern.test(q)?[i]:[]);
  const margin = /margin/.test(q) && !indices.includes(4);
  if (!indices.length && !margin) return "Try asking about sales, profit, margin, free cash flow, health or next quarter’s estimate.";
  return selected.map(({company,answers}) => {
    const r = company.history.at(-1);
    const lines = indices.map(i=>answers[i][1]);
    if (margin) lines.push(r.net_margin_pct == null ? "Net margin unavailable." :
      "Net margin was "+r.net_margin_pct.toFixed(2)+"%.");
    return [company.name+" · "+date(r.period), ...lines, "Source · SEC "+r.adsh+
      (indices.includes(4)?" · MarketLens estimate based on this filing":"")].join("\n");
  }).join("\n\n");
}

export function Assistant({records,companies}) {
  const [query,setQuery] = useState("");
  const [result,setResult] = useState("");
  const [busy,setBusy] = useState(false);
  const [evidence,setEvidence] = useState(null);
  async function ask(q) {
    if (busy || !q.trim()) return;
    setQuery(q);
    setEvidence(null);
    const direct = answer(q,records,companies);
    const simple = /^(profit|sales|revenue|did sales grow|was it profitable|how healthy is it|next quarter forecast)[?!.]*$/i.test(q.trim());
    const numeric = /\b(average|avg|mean|monthly|(?:1|one|per)[ -]month|total)\b/i.test(q) &&
      !/\b(why|explain|compare|risk|impact|assets|liabilities|debt|versus|vs|forecast|margin)\b/i.test(q) &&
      /SEC ·|Incomplete data|multiple of three/.test(direct);
    if (simple || numeric || direct.startsWith("Select that company")) {
      setResult(direct);
      return;
    }
    setBusy(true);
    setResult("");
    try {
      const response = await fetch("/api/v1/research", {
        method:"POST", headers:{"Content-Type":"application/json"},
        body:JSON.stringify({question:q,tickers:records.map(r=>r.company.ticker)})
      });
      if (!response.ok) throw Error();
      const data = await response.json();
      setEvidence(data);
      setResult(data.answer);
    } catch {
      setResult("The local AI is unavailable. Try a quick question below or ask for average monthly sales.");
    } finally {
      setBusy(false);
    }
  }
  return <article className="mb-4">
    <h2>Ask MarketLens</h2>
    <p>Ask about the selected companies’ finances. For example, “Can they cover short-term bills?” Monthly averages use quarterly totals.</p>
    <form className="flex flex-wrap gap-2 my-3" onSubmit={e=>{e.preventDefault();ask(query);}}>
      <input className="min-w-0 flex-1 border border-slate-400 rounded-lg p-3" aria-label="Financial question"
        placeholder="What do the latest figures tell me about cash flow?" value={query} disabled={busy} maxLength={500} onChange={e=>{setQuery(e.target.value);setResult("");setEvidence(null);}}/>
      <button className="rounded-lg bg-teal-800 text-white px-5 py-2 font-semibold" disabled={busy || !query.trim()}>{busy?"Reading filings…":"Ask"}</button>
    </form>
    <div className="flex flex-wrap gap-2">{["Monthly average sales", "Did sales grow?", "Was it profitable?", "How healthy is it?", "Next quarter forecast?"].map(q=>
      <button key={q} className="rounded-full border border-slate-400/50 px-3 py-2 text-sm hover:bg-teal-500/10" onClick={()=>ask(q)}>{q}</button>)}</div>
    <div aria-live="polite">{result && <div className="mt-4 whitespace-pre-line leading-relaxed rounded-xl bg-slate-50 p-4">{result}</div>}</div>
    {evidence?.records && <details className="mt-3"><summary className="cursor-pointer">{evidence.calculated ? "Check the calculation · amounts in USD" : "Check the sources · AI explanations can be wrong"}</summary>
      {evidence.sources.map((source,i)=><p className="my-2" key={i}>{source}</p>)}
      {evidence.records.map(record=><div key={record.company}><h3 className="font-semibold">{record.company}</h3>
        {record["quarterly results"].map(row=><details key={row.ended}><summary className="cursor-pointer">{row.ended}</summary>
          {Object.entries(row).slice(3).map(([label,value])=><p key={label}>{label.replaceAll("_"," ")} · {value}</p>)}
        </details>)}</div>)}
    </details>}
  </article>;
}
