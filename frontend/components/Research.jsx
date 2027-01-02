import React, { useEffect, useState } from "react";
import { date } from "../format";
import { Assistant, Comparison, comparison } from "./ResearchTools";

const money = n => new Intl.NumberFormat("en-US", {
  style: "currency", currency: "USD", notation: "compact", maximumFractionDigits: 2
}).format(n);
const missing = "The figures needed to answer this are unavailable.";
const profit = n => n === 0 ? "broke even" : n > 0 ? "earned " + money(n) : "lost " + money(-n);

export function brief(company, forecast) {
  const r = company.history.at(-1);
  const prior = company.history.find(x => x.fy === r.fy - 1 && x.fp === r.fp);
  const sales = prior?.revenue > 0 && r.revenue != null
    ? "Sales " + (r.revenue === prior.revenue ? "were unchanged" :
      (r.revenue > prior.revenue ? "rose " : "fell ") +
      Math.abs(100 * (r.revenue / prior.revenue - 1)).toFixed(1) + "%") +
      " from " + money(prior.revenue) + " in the same fiscal quarter a year earlier."
    : "No comparable sales figure is available for last year.";
  const cash = r.free_cash_flow;
  const score = r.health_score;
  const next = forecast?.adsh && forecast.adsh === r.adsh ? forecast : null;
  return [
    ["Did the company make money?", r.net_income == null ? missing :
      company.name + " " + profit(r.net_income) + " after expenses and taxes this quarter."],
    ["Are sales growing?", r.revenue == null ? missing : "Sales were " + money(r.revenue) + ". " + sales],
    ["Was there cash left after investment?", cash == null ? missing : cash < 0 ?
      "Spending on long-term assets exceeded cash from operations by " + money(-cash) + "." :
      money(cash) + " remained after spending on long-term assets."],
    ["How healthy is the business?", score == null ? missing :
      "MarketLens scored the business " + score.toFixed(1) + " out of 100." +
      (prior?.health_score != null ? " A year earlier it scored " + prior.health_score.toFixed(1) + "." : "") +
      " This combines profit, operating cash, ability to pay short-term bills and how much of the business owners fund."],
    ["What might happen next quarter?", next?.net_income == null || next.revenue == null ?
      "No matching next-quarter estimate is available." :
      "MarketLens estimates sales of " + money(next.revenue) + " and " +
      (next.net_income < 0 ? "a loss of " : "net earnings of ") + money(Math.abs(next.net_income)) +
      ". Actual results may differ."]
  ];
}

export default function Research({get, revision, ticker, select}) {
  const [rows, setRows] = useState(null);
  const [news, setNews] = useState(null);
  const [peer, setPeer] = useState("");
  const [pdfState, setPdfState] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    const {signal} = controller;
    setRows(null);
    setNews(null);
    get("financial-health", signal).then(d => { if (!signal.aborted) setRows(d); })
      .catch(() => { if (!signal.aborted) setRows(false); });
    get("news", signal).then(d => { if (!signal.aborted) setNews(d.articles || false); })
      .catch(() => { if (!signal.aborted) setNews(false); });
    return () => controller.abort();
  }, [get, revision]);
  if (rows === null) return <p role="status">Loading company research…</p>;
  const companies = (rows?.intelligence?.rows || []).filter(c => c.history?.length)
    .sort((a,b) => a.name.localeCompare(b.name));
  if (!companies.length) return <p role="alert">Company statements unavailable. Try refreshing.</p>;
  const c = companies.find(x => x.ticker === ticker) || companies[0];
  const r = c.history.at(-1);
  const group = [c,companies.find(x=>x.ticker===peer && x!==c)].filter(Boolean);
  const table = comparison(group);
  const empty = news === null ? "Loading news…" : !news ? "News unavailable." : "No matching screened headlines in this update.";
  const records = group.map(company=>{
    const latest = company.history.at(-1);
    const answers = brief(company, rows.outlook?.find(x => x.ticker === company.ticker));
    const sources = company.history.filter(x => x === latest || (x.fy === latest.fy - 1 && x.fp === latest.fp)).reverse()
      .map(x => "Quarter ended " + date(x.period) + " · Filed " + date(x.filed) + " · SEC " + x.adsh);
    const articles = (news || []).filter(a => a.tickers?.includes(company.ticker) && !a.rumour &&
    (a.relevance?.score ?? 1) >= 1 && /^https:\/\//i.test(a.url))
    .sort((a,b) => Date.parse(b.published) - Date.parse(a.published)).slice(0,3);
    const headlines = articles.length ? articles.map(a=>({text:a.publisher+" · "+new Date(a.published).toLocaleDateString()+" · "+a.title,url:a.url})) : [{text:empty}];
    return {company,answers,sources,articles,headlines};
  });
  const [{answers,sources,articles}] = records;
  async function download() {
    setPdfState("busy");
    try {
      const {makePdf} = await import("../researchPdf");
      makePdf(records,table).save("MarketLens-"+group.map(x=>x.ticker).join("-")+"-"+r.period+".pdf");
      setPdfState("");
    } catch { setPdfState("error"); }
  }
  const report = records.map(item => ["MarketLens · " + item.company.name, ...item.sources,
    ...item.answers.map(a => a.join("\n")), "Screened headlines",
    ...item.headlines.map(a => [a.text,a.url].filter(Boolean).join("\n"))].join("\n\n")).join("\n\n");
  return <>
    <small>COMPANY RESEARCH · QUARTER ENDED {date(r.period)}</small>
    <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
      <h1>{c.name}</h1>
      <select aria-label="Research company" value={c.ticker} onChange={e => {setPeer("");select(e.target.value);}}>
        {companies.map(x => <option key={x.ticker} value={x.ticker}>{x.name}</option>)}
      </select>
      <select aria-label="Compare with" value={group[1]?.ticker || ""} onChange={e=>setPeer(e.target.value)}>
        <option value="">Compare with…</option>
        {companies.filter(x=>x!==c).map(x=><option key={x.ticker} value={x.ticker}>{x.name}</option>)}
      </select>
      <button className="bg-teal-800 text-white rounded-lg px-4 py-3 font-semibold" disabled={news===null || pdfState==="busy"} onClick={download}>
        {pdfState==="busy"?"Preparing…":"Download PDF"}
      </button>
      {news !== null && <a className="underline font-semibold"
        download={c.ticker+"-"+r.period+".txt"} href={"data:text/plain;charset=utf-8,"+encodeURIComponent(report)}>Download brief</a>}
    </div>
    {pdfState==="error" && <p role="alert">Could not create the PDF. Retry or download the text brief.</p>}
    {group.length===2 && <Comparison group={group} table={table}/>}
    <div className="research-desk"><Assistant key={group.map(x=>x.ticker).join("-")} records={records} companies={companies}/>
    <article>
      <h2>{c.name} · Quarterly results</h2>
      {answers.slice(0,4).map(([q,a]) => <details key={c.ticker+q} open={q===answers[0][0]} className="py-3 border-b border-slate-400/30">
        <summary className="cursor-pointer font-semibold">{q}</summary>
        <p className="mt-2 text-base leading-relaxed">{a}</p>
      </details>)}
      <div className="mt-4"><small>STATEMENT SOURCES</small>
        {sources.map(s => <p key={s} className="mt-1 break-words">{s}</p>)}</div>
    </article>
    </div><div className="research-notes">
      <article><small>ESTIMATE</small><h2>{answers[4][0]}</h2><p className="text-base leading-relaxed">{answers[4][1]}</p></article>
      <article><h2>Screened headlines</h2>
        {articles.length ? articles.map(a => <div key={a.url} className="mt-3">
          <a className="font-semibold hover:underline" target="_blank" rel="noopener noreferrer" href={a.url}>{a.title} ↗</a>
          <p>{a.publisher} · {new Date(a.published).toLocaleDateString()}</p>
        </div>) : <p>{empty}</p>}
      </article>
    </div>
  </>;
}
