import { Navigation, Theme, usePage } from "./components/Navigation";
import { Compare, Details } from "./components/Analysis";
import React, { useEffect, useState, useRef, lazy, Suspense } from "react";

import { ChartNoAxesCombined, RefreshCw, CalendarDays } from "lucide-react";
import "@fontsource-variable/inter";
import "./style.css";
import "./prism.css";
import "./edition.css";
import Prism from "./components/Prism";

import { fmt, date, names } from "./format";
import { Banknote, Wallet, Percent, Landmark } from "lucide-react";
import MetricCard from "./components/MetricCard";
const PerformanceChart = lazy(() => import("./components/PerformanceChart"));
const Trends = lazy(() => import("./components/Trends"));
const Prices = lazy(() => import("./components/Prices"));
const News = lazy(() => import("./components/News"));
const Health = lazy(() => import("./components/Health"));
const Research = lazy(() => import("./components/Research"));
const Integrated = lazy(() => import("./components/Integrated"));
import MarginRanking from "./components/MarginRanking";
import CompanyTable from "./components/CompanyTable";
async function get(path, signal) {
  const res = await fetch("/api/v1/" + path, { signal });
  if (!res.ok) throw Error("API unavailable");
  return res.json();
}

export default function App() {
  const cache = useRef(null);
  const page = usePage();
  const [data, setData] = useState(null);
  const [error, setError] = useState(false);
  const [ticker, choose] = useState("AAPL");
  const [focus, setFocus] = useState("");
  const [period, setPeriod] = useState("");
  const [revision, reload] = useState(0);
  const showPrices = page === "prices";
  const health = ["health", "news", "research"].includes(page);
  const combined = page === "dashboard";
  useEffect(() => {
    if (health || showPrices || combined) return;
    const controller = new AbortController();
    const { signal } = controller;
    async function load() {
      setError(false);
      setData(null);
      if (cache.current?.revision !== revision) {
        const [latest, ranks] = await Promise.all(
          ["financials", "rankings"].map((path) => get(path, signal)),
        );
        if (signal.aborted) return;
        cache.current = { revision, latest, ranks };
      }
      const { latest, ranks } = cache.current;
      if (!latest.length) return setData({ latest });
      const selected = latest.some((r) => r.ticker === ticker)
        ? ticker
        : latest[0].ticker;
      const history = await get(
        "financials/" + encodeURIComponent(selected),
        signal,
      );
      if (signal.aborted) return;
      if (!history.length) throw Error("No history");
      setData({ latest, ranks, history });
    }
    load().catch(() => {
      if (!signal.aborted) setError(true);
    });
    return () => controller.abort();
  }, [ticker, revision, showPrices, combined, health]);
  function select(t) {
    setFocus(t);
    setPeriod("");
    choose(t);
  }
  return (
    <>
      <svg className="contours" aria-hidden="true" viewBox="0 0 1440 900" preserveAspectRatio="none">
        <g>
          {Array.from({length: 48}, (_, i) => (
            <path key={i} d={`M -120 ${190+i*11} C 200 ${-320+i*18}, 370 ${910-i*9}, 720 ${460+i*2} S 1280 ${-100+i*22}, 1560 ${400-i*8}`}/>
          ))}
        </g>
      </svg>
      <header>
        <div className="wrap flex items-center gap-3">
          <a className="brand" href="#dashboard" onClick={()=>window.scrollTo(0,0)}><ChartNoAxesCombined size={29}/>MarketLens</a>
          <div className="mast"><a href="#health">Financial health</a><a href="#companies">Companies</a><a href="#research">Research</a><a href="#news">News</a></div>
          <button
            className="refresh ml-auto flex items-center gap-2"
            onClick={() => reload(revision + 1)}
          >
            <RefreshCw size={16} />
            Refresh
          </button>
          <Theme />
        </div>
      </header>
      {combined && <Prism/>}
      <div className="shell" id="workspace">
        <Navigation page={page} />
        <main key={page} className="min-w-0 py-6" data-view={page}>
          {health ? (
            <Suspense fallback={<p role="status">Loading report...</p>}>
              {page === "research" ? <Research revision={revision} get={get} ticker={focus || ticker} select={setFocus} /> :
                page === "news" ? <News revision={revision} get={get} focus={focus} select={setFocus} /> : <Health revision={revision} get={get} ticker={focus || ticker} select={setFocus} />}
            </Suspense>
          ) : combined ? (
            <Suspense fallback={<p role="status">Loading dashboard…</p>}>
              <Integrated key={revision} get={get} ticker={ticker} select={select} />
            </Suspense>
          ) : showPrices ? (
            <Suspense fallback={<p role="status">Loading prices…</p>}>
              <Prices key={revision} get={get} ticker={ticker} select={select} />
            </Suspense>
          ) : error ? (
            <p role="alert">
              Could not load financials. Check Docker and the API on port 8001,
              then click Refresh.
            </p>
          ) : !data ? (
            <p role="status">Loading financials…</p>
          ) : !data.latest.length ? (
            <p>No financial records available.</p>
          ) : (
            <Dashboard
              page={page}
              {...data}
              period={period}
              setPeriod={setPeriod}
              select={select}
            />
          )}
        </main>
      </div>
    </>
  );
}

function Dashboard({
  page,
  latest,
  ranks,
  history,
  period,
  setPeriod,
  select,
}) {
  const row = history.find((r) => r.period === period) ?? history[0];
  const peers = ranks.filter((r) => r.period === row.period);
  function openCompany(ticker) {
    select(ticker);
    location.hash = "details";
  }
  if (page === "companies")
    return <CompanyTable latest={latest} row={row} select={openCompany} />;
  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-4 mb-6">
        <div>
          <small>
            {page === "overview" ? "COMPANY OVERVIEW" : page.toUpperCase()}
          </small>
          <h1>
            {names[row.ticker] ?? row.ticker}
          </h1>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <select
            aria-label="Company"
            value={row.ticker}
            onChange={(e) => select(e.target.value)}
          >
            {latest.map((r) => (
              <option key={r.ticker} value={r.ticker}>{names[r.ticker] ?? r.ticker}</option>
            ))}
          </select>
          {page !== "trends" && (
            <label className="flex items-center gap-2">
              <CalendarDays size={18} />
              <select
                aria-label="Quarter end"
                value={row.period}
                onChange={(e) => setPeriod(e.target.value)}
              >
                {history.map((r) => (
                  <option key={r.period} value={r.period}>
                    {date(r.period)}
                  </option>
                ))}
              </select>
            </label>
          )}
        </div>
      </div>
      {page === "trends" ? (
        <Suspense fallback={<p role="status">Loading chart…</p>}>
          <Trends history={history} />
        </Suspense>
      ) : page === "compare" ? (
        <Compare row={row} peers={peers} />
      ) : page === "details" ? (
        <Details row={row} />
      ) : (
        <>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <MetricCard
              label="Revenue"
              value={fmt(row.revenue, "B")}
              icon={Banknote}
              detail={fmt(row.revenue_growth_yoy_pct) + " YoY"}
            />
            <MetricCard
              label="Net income"
              value={fmt(row.net_income, "B")}
              icon={Landmark}
              detail={fmt(row.net_income_growth_yoy_pct) + " YoY"}
              negative={row.net_income < 0}
            />
            <MetricCard
              label="Net margin"
              value={fmt(row.net_margin_pct)}
              icon={Percent}
              detail={"ROE " + fmt(row.roe_pct)}
              negative={row.net_margin_pct < 0}
            />
            <MetricCard
              label="Free cash flow"
              value={fmt(row.free_cash_flow, "B")}
              icon={Wallet}
              detail={
                row.fcf_source === "derived"
                  ? "Derived inputs"
                  : row.fcf_source === "missing"
                    ? "Missing inputs"
                    : "Reported inputs"
              }
              negative={row.free_cash_flow < 0}
            />
          </div>
          <div className="overview-spread">
            <Suspense fallback={<p role="status">Loading chart…</p>}>
              <PerformanceChart history={history} />
            </Suspense>
            <MarginRanking peers={peers} row={row} />
          </div>
          <CompanyTable latest={latest} row={row} select={openCompany} />
        </>
      )}
      <p className="mt-4">
        Source · MarketLens Financial Gold · Quarterly returns · A dash
        indicates missing data.
      </p>
    </>
  );
}
