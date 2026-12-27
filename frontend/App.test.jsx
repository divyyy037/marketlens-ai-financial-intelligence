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
      within(screen.getAllByRole("row")[1]).getByText(company),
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
