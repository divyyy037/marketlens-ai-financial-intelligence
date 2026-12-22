export const names = {
  AAPL: "Apple",
  AMZN: "Amazon",
  CAT: "Caterpillar",
  JNJ: "Johnson & Johnson",
  KO: "Coca-Cola",
  MSFT: "Microsoft",
  NVDA: "NVIDIA",
  TSLA: "Tesla",
  WMT: "Walmart",
  XOM: "ExxonMobil",
};
export const fmt = (v, unit = "%") =>
  v == null
    ? "—"
    : unit === "B"
      ? (v < 0 ? "−" : "") + "$" + (Math.abs(v) / 1e9).toFixed(2) + "B"
      : v.toFixed(2) + unit;
export const date = (d) =>
  new Date(d + "T00:00:00").toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
