import { afterEach, expect, test, vi } from "vitest";
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import App from "./App";
import CompanyTable from "./components/CompanyTable";
import { Compare } from "./components/Analysis";
import { fmt } from "./format";

// jsdom has no layout engine. Only replace the sizing wrapper.
vi.mock("recharts", async (importOriginal) => {
  const charts = await importOriginal();
  const { cloneElement } = await import("react");
  return {
    ...charts,
    ResponsiveContainer: ({ children, height }) =>
      cloneElement(children, { width: 440, height }),
  };
});

const apple = {
  ticker: "AAPL",
  period: "2026-06-30",
  revenue: 1e9,
  fcf_source: "derived",
  roe_pct: null,
};
const amazon = { ...apple, ticker: "AMZN", revenue: 2e9, roe_pct: 10 };
const rows = [apple, amazon];

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  history.replaceState(null, "", "/");
});

function start(page = "details", records = rows) {
  history.replaceState(null, "", "#" + page);
  const routes = {
    "/api/v1/financials": records,
    "/api/v1/rankings": rows,
    "/api/v1/financials/AAPL": [apple],
    "/api/v1/financials/AMZN": [amazon],
  };
  const request = vi.fn(async (path) => ({
    ok: path in routes,
    json: async () => routes[path],
  }));
  vi.stubGlobal("fetch", request);
  render(<App />);
  return request;
}

test("formats missing, negative and zero amounts", () => {
  expect(fmt(null)).toBe("—");
  expect(fmt(-2e9, "B")).toBe("−$2.00B");
  expect(fmt(0)).toBe("0.00%");
});
test("empty database shows a message and skips history", async () => {
  const request = start("companies", []);
  expect(
    await screen.findByText("No financial records available."),
  ).toBeVisible();
  expect(request).toHaveBeenCalledTimes(2);
});
test("network failure offers a working refresh", async () => {
  const user = userEvent.setup();
  const request = start();
  await screen.findByRole("heading", { name: "Apple" });
  request.mockRejectedValueOnce(Error("offline"));
  await user.click(screen.getByRole("button", { name: "Refresh" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Could not load");
  await user.click(screen.getByRole("button", { name: "Refresh" }));
  expect(await screen.findByRole("heading", { name: "Apple" })).toBeVisible();
});
test("switching ticker fetches only history and refresh reloads shared data", async () => {
  const user = userEvent.setup();
  const request = start();
  await user.selectOptions(await screen.findByLabelText("Company"), "AMZN");
  await screen.findByRole("heading", { name: "Amazon" });
  expect(request).toHaveBeenCalledTimes(4);
  expect(request.mock.calls.at(-1)[0]).toBe("/api/v1/financials/AMZN");
  await user.click(screen.getByRole("button", { name: "Refresh" }));
  await screen.findByRole("heading", { name: "Amazon" });
  expect(request).toHaveBeenCalledTimes(7);
});
test("overview loads the chart and selected financials", async () => {
  start("overview");
  expect(
    await screen.findByText("Quarterly performance", {}, { timeout: 4000 }),
  ).toBeVisible();
  expect(screen.getAllByText("$1.00B").length).toBeGreaterThan(0);
});
test("trends render all charts and flag missing returns", async () => {
  start("trends");
  await screen.findByText("Quarterly returns");
  for (const panel of screen.getAllByRole("article")) {
    await waitFor(() => expect(panel.querySelector("svg.recharts-surface")).toBeInTheDocument());
  }
  expect(screen.getAllByRole("article")).toHaveLength(3);
  expect(screen.getAllByText(/Missing values/).length).toBeGreaterThan(0);
});
test("search filters by name and prevents empty CSV exports", async () => {
  const user = userEvent.setup();
  render(<CompanyTable latest={rows} row={apple} />);
  const input = screen.getByRole("searchbox");
  await user.type(input, "apple");
  expect(screen.queryByText("Amazon")).not.toBeInTheDocument();
  await user.type(input, "x");
  expect(screen.getByText("Export CSV")).toBeDisabled();
});
test("sorts by revenue in both directions", async () => {
  const user = userEvent.setup();
  render(<CompanyTable latest={rows} row={apple} />);
  const button = screen.getByRole("button", { name: "Revenue" });
  for (const company of ["Amazon", "Apple"]) {
    await user.click(button);
    expect(
      within(screen.getAllByRole("cell")[0]).getByText(company),
    ).toBeVisible();
  }
});
test("comparison excludes a different reporting date", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => ({
      ok: true,
      json: async () => [{ ...amazon, period: "2026-03-31" }],
    })),
  );
  render(<Compare row={apple} peers={rows} />);
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "Comparison unavailable",
  );
  expect(screen.queryByText("$2.00B")).not.toBeInTheDocument();
});

test("Price page loads independently and switches indicators and ticker", async () => {
  history.replaceState(null, "", "/#prices");
  const user = userEvent.setup();
  const fetcher = vi.fn(async (url) => ({
    ok: true,
    json: async () => ["AAPL", "AMZN"].map(ticker => ({
      ticker, date: "2026-12-16", adj_close: 100, drawdown_pct: -5,
    })),
  }));
  vi.stubGlobal("fetch", fetcher);
  render(<App />);
  expect(await screen.findByText("Market snapshot")).toBeVisible();
  await user.selectOptions(screen.getByLabelText("Price indicator"), "Drawdown");
  expect(screen.getByText("Drawdown · %")).toBeVisible();
  await user.click(screen.getByRole("button", {name:"Amazon"}));
  expect(await screen.findByText("Amazon · Latest 12 months")).toBeVisible();
  expect(fetcher.mock.calls.every(([url]) => url.startsWith("/api/v1/prices"))).toBe(true);
});

test("dashboard links each selected quarterly filing to its own price series", async () => {
  history.replaceState(null, "", "/");
  const user = userEvent.setup();
  const filings = [
    {...apple, adsh:"new", filed:"2026-07-31", forward_20_pct:4},
    {...apple, adsh:"old", period:"2026-03-31", filed:"2026-05-01", forward_20_pct:-3},
    {...amazon, adsh:"other", filed:"2026-08-01"},
  ];
  const fetcher = vi.fn(async path => ({ok:true, json:async()=>path.endsWith("/filings")?filings:[]}));
  vi.stubGlobal("fetch", fetcher);
  render(<App />);
  const picker = await screen.findByLabelText("Quarterly filing", {}, {timeout:4000});
  await user.selectOptions(picker,"old");
  expect(screen.getByText("-3.00%")).toBeVisible();
  expect(fetcher.mock.calls.at(-1)[0]).toBe("/api/v1/filings/AAPL/old/prices");
  await user.selectOptions(screen.getByLabelText("Company"),"AMZN");
  expect(picker.value).toBe("other");
  expect(await screen.findByText("No trading sessions available after this filing.")).toBeVisible();
});

test("health shows annual profit and preserves incomplete quarterly scores", async () => {
  history.replaceState(null, "", "#health");
  const row = { ...apple, adsh: "a", filed: "2026-07-20", fp: "FY", fy: 2026,
    profitability: "Profit", health_score: 75, components_available: 4, metrics_checked:8, alert_count:1, score_trend:"Improving" };
  const data = { version:2, anomalies:[{ticker:row.ticker,fp:"FY",adsh:"a",metric:"Net margin",unit:"%",value:20,median:10,distance:10,threshold:5,history_count:5}],
    annual: [row], quarterly: [{ ...row, fp: "Q2", alert_count:0, health_score: null, components_available: 3 }],
    generated: "2026-08-01", anchors: { net_margin_pct: [-10,0,20], operating_cash_margin_pct: [-10,0,25],
      current_ratio: [0.5,1,2], equity_to_assets_pct: [0,25,60] } };
  vi.stubGlobal("fetch", vi.fn(async () => ({ok:true, json:async () => data})));
  render(<App />);
  expect(await screen.findByText("75.0", {selector:"strong"}, {timeout:4000})).toBeVisible();
  expect(screen.getByText(/20.00% vs 10.00% median/)).toBeVisible();
  await userEvent.selectOptions(screen.getByLabelText("Trend metric"), "revenue");
  await userEvent.selectOptions(screen.getByLabelText("Statement type"), "quarterly");
  expect(screen.queryByText(/20.00% vs 10.00% median/)).not.toBeInTheDocument();
  expect(screen.getByText(/3 of 4 components/)).toBeVisible();
  expect(screen.queryByText("75.0")).not.toBeInTheDocument();
});

test("outlook shows target quarter and missed loss context", async () => {
  const {default: Outlook} = await import("./components/Outlook");
  const data = {outlook:[{company:"Apple",ticker:"AAPL",target_fy:2027,target_fp:"Q1",
    origin:"2026-11-01",profitability:"Profit",direction:"Stable",revenue:12e9}],
    backtest:{detected:{Loss:[3,13]}, revenue:[30,1e9,2e9]}};
  render(<Outlook ticker="AAPL" data={data} />);
  expect(screen.getByText(/Apple.*FY 2027 Q1/)).toBeVisible();
  expect(screen.getByText("$12.00B")).toBeVisible();
});

test("forecast shows sensitivity and distinguishes absent losses from missed ones", async () => {
  const {default: Outlook} = await import("./components/Outlook");
  const data = {outlook:[{company:"Apple",ticker:"AAPL",target_fy:2027,target_fp:"Q1",
    origin:"2026-11-01",profitability:"Profit",direction:"Stable",revenue:12e9,
    low_net_income:-1e9,high_net_income:2e9,driver_revenue:"Revenue growth YoY",effect_revenue:2e9}],
    backtest:{detected:{Loss:[0,0]},comparison:{},start:"2024-01-01"}};
  render(<Outlook ticker="AAPL" data={data} />);
  expect(screen.getByText(/profit range includes a loss/)).toBeVisible();
});

test("news filters by company and tone independently of financial data", async () => {
  history.replaceState(null, "", "#news");
  const generated = new Date().toISOString();
  const articles = ["Apple outlook","Amazon results","Market update"].map((title,i)=>({
    title, source_class:i===2?"Official release":"Approved newsroom", published:generated, publisher:"Source", url:"https://example.com/"+i,
    tickers:[["AAPL"],["AMZN"],[]][i], sentiment:["neutral","negative","positive"][i],
    relevance:{score:[2,3,1][i],reason:"Financial topic"}
  }));
  vi.stubGlobal("fetch",vi.fn(async()=>({ok:true,json:async()=>({articles,generated})})));
  render(<App/>);
  expect(await screen.findByText(/Apple outlook/)).toBeVisible();
  await userEvent.selectOptions(screen.getByLabelText("Financial relevance"),"3");
  expect(screen.queryByText(/Apple outlook/)).toBeNull();
  expect(screen.getByText(/Amazon results/)).toBeVisible();
  expect(screen.queryByText(/Market update/)).toBeNull();
  await userEvent.selectOptions(screen.getByLabelText("Financial relevance"),"1");
  await userEvent.click(screen.getByRole("button",{name:/Negative/}));
  expect(screen.queryByText(/Apple outlook/)).toBeNull();
  expect(screen.getByText(/Amazon results/)).toBeVisible();
  await userEvent.selectOptions(screen.getByLabelText("News coverage"),"market");
  expect(screen.getByText(/Market update/)).toBeVisible();
  await userEvent.selectOptions(screen.getByLabelText("News coverage"),"all");
  await userEvent.click(screen.getByLabelText("Official releases only"));
  expect(screen.getByText(/Official release · Source/)).toBeVisible();
  expect(screen.queryByText(/Apple outlook/)).toBeNull();
  expect(screen.queryByText(/Amazon results/)).toBeNull();
});

test("watchlist separates rumours from screened sentiment", async () => {
  const {default: News} = await import("./components/News");
  const generated=new Date().toISOString();
  const data={generated,articles:[],watchlist:[{title:"Possible deal",url:"https://www.tikr.com/blog/deal",published:generated,publisher:"TIKR",tickers:["AAPL"],coverage:{AAPL:1},topic:"Deals",rumour:true}]};
  render(<News get={async()=>data} revision={1}/>);
  await userEvent.click(await screen.findByRole("button",{name:/Market watchlist/}));
  expect(screen.getByText("Unverified rumour")).toBeVisible();
  expect(screen.getByText(/Possible deal/)).toBeVisible();
  await userEvent.selectOptions(screen.getByLabelText("News coverage"),"MSFT");
  expect(screen.queryByText(/Possible deal/)).toBeNull();
  await userEvent.click(screen.getByRole("button",{name:"Screened news"}));
  expect(screen.getByRole("button",{name:/All headlines/})).toHaveTextContent("0");
});

test("news scenario and unverified attention remain separate", async () => {
  const {default: NewsSignals}=await import("./components/NewsSignals");
  const watch={attention:"Monitor",rumours:1,items:[{title:"Possible deal",url:"https://www.tikr.com/blog/deal",published:"2026-12-15",rumour:true}],topics:{Deals:1}};
  const row={health_score:70,target_fy:2027,target_fp:"Q1",signals:{status:"current",as_of:"2026-12-15",watch,adjusted:null,evidence:[]}};
  const view=render(<NewsSignals row={row}/>);
  expect(screen.getByText(/Financial forecast unchanged/)).toBeVisible();
  expect(screen.getByText("Monitor")).toBeVisible();
  view.rerender(<NewsSignals row={{...row,signals:{...row.signals,adjusted:69.4,change:-0.6,direction:"Stable",evidence:[{title:"Higher costs",published:"2026-12-14",url:"https://www.marketwatch.com/story/cost",tone:-0.8}]}}}/>);
  expect(screen.getByText("69.4")).toBeVisible();
  expect(screen.getByText(/Financial forecast 70.0/)).toBeVisible();
});

import EarlyWarning from "./components/EarlyWarning";

test("early warnings separate news attention and open another company", async () => {
  const choose = vi.fn();
  const row = { ticker: "AAPL", period: "2026-03-31", filed: "2026-05-01", priority: "Clear",
    flags: [], missing: [], forecast: [], attention: "Elevated" };
  render(<EarlyWarning rows={[row, {...row, ticker: "MSFT"}]} ticker="AAPL" choose={choose} />);
  expect(screen.getByText("Watchlist · Elevated")).toBeInTheDocument();
  expect(screen.getByText("No triggers in the available figures.")).toBeInTheDocument();
  await userEvent.click(screen.getByText(/Compare all companies/));
  await userEvent.click(screen.getByRole("button", {name: "Microsoft"}));
  expect(choose).toHaveBeenCalledWith("MSFT");
});

import Intelligence from "./components/Intelligence";

test("explore a flagged company outside the core dashboard", async () => {
  const row = {ticker:"AAPL",name:"Apple",group:"Hardware",period:"2025-09-30",filed:"2025-10-30",
    net_income:100, revenue:200, margin_pct:50, drivers:[], flag:false};
  const report = {generated:row.filed, rows:[row,{...row,ticker:"RIVN",name:"Rivian",flag:true}],
    evaluation:{start:row.filed,model:{},repeat:{}}};
  render(<Intelligence report={report} ticker="AAPL" />);
  await userEvent.click(screen.getByRole("button",{name:"Rivian"}));
  expect(screen.getByLabelText("Explore company")).toHaveValue("RIVN");
  expect(screen.getByText("Review")).toBeInTheDocument();
  expect(screen.getByText(/Too few comparable/)).toBeInTheDocument();
});

test("priority review includes statement history without replacing missing balances", async () => {
  const q = {period:"2026-09-30", filed:"2026-11-04", health_score:72,components_available:4};
  const row = {...q,ticker:"AMD",name:"AMD",group:"Chips",history:[q],drivers:[],priority:true,
    revenue:5000000000,net_income:1200000000,flag:true};
  const report = {generated:q.filed,rows:[row],evaluation:{start:q.filed,model:{},repeat:{}}};
  render(<Intelligence report={report} ticker="AMD" />);
  expect(screen.getByText("Priority review")).toBeInTheDocument();
  expect(screen.getByText("Total assets").closest("div")).toHaveTextContent("—");
  await userEvent.click(screen.getByText(/quarterly statements/));
  expect(screen.getByRole("cell",{name:"72.00"})).toBeInTheDocument();
});

import Health from "./components/Health";

test("expanded companies have one selector and a plain language profit explanation", async () => {
  const q={ticker:"F",name:"Ford",group:"Automotive",period:"2026-03-31",filed:"2026-05-01",
    revenue:1e9,net_income:-1e8,margin_pct:-10,drivers:[],flag:false};
  const get=async()=>({annual:[{ticker:"AAPL"}],intelligence:{rows:[q,{...q,name:"Apple",ticker:"AAPL"}],
    evaluation:{start:q.filed,model:{},repeat:{}},generated:q.filed}});
  const select=vi.fn();
  render(<Health get={get} ticker="F" select={select} />);
  expect(await screen.findByText(/business lost \$10.00/)).toBeVisible();
  expect(screen.queryByLabelText("Explore company")).toBeNull();
  await userEvent.selectOptions(screen.getByLabelText("Company"),"AAPL");
  expect(select).toHaveBeenCalledWith("AAPL");
});

test("beginner view explains the quarter and remembers advanced preference", async () => {
  localStorage.removeItem("healthView");
  const q={ticker:"F",name:"Ford",group:"Automotive",period:"2026-03-31",filed:"2026-05-01",
    fy:2026,fp:"Q1",net_margin_pct:-10,net_income:-1e8,revenue:1e9,health_score:55};
  const row={...q,history:[q],margin_pct:-10,drivers:[],flag:true};
  const get=async()=>({annual:[{ticker:"AAPL"}],intelligence:{rows:[row],
    evaluation:{start:q.filed,model:{},repeat:{}},generated:q.filed}});
  render(<Health get={get} ticker="F" select={vi.fn()} />);
  expect(await screen.findByText(/How has profit changed/)).toBeVisible();
  expect(screen.getByText(/warning for possible losses/)).toBeVisible();
  await userEvent.selectOptions(screen.getByLabelText("Explanation level"),"advanced");
  expect(screen.getByText(/quarterly statements/)).toBeVisible();
  expect(localStorage.getItem("healthView")).toBe("advanced");
  localStorage.removeItem("healthView");
});


import Term from "./components/Term";

test("financial terms explain themselves on hover and keyboard focus", async () => {
  const user=userEvent.setup();
  render(<Term>Net margin</Term>);
  const term=screen.getByText("Net margin");
  await user.hover(term);
  expect(screen.getByRole("tooltip")).toHaveTextContent("Profit kept per $100");
  await user.unhover(term);
  expect(screen.queryByRole("tooltip")).toBeNull();
  await user.tab();
  expect(term).toHaveAccessibleDescription(/Profit kept/);
  await user.keyboard("{Escape}");
  expect(screen.queryByRole("tooltip")).toBeNull();
});
