import Term from "./Term";
import { fmt, date, names } from "../format";
export default function MarginRanking({ peers, row }) {
  const scale = Math.max(
    1,
    ...peers.map((r) => Math.abs(r.net_margin_pct ?? 0)),
  );
  return (
    <article>
      <h2><Term>Net margin ranking</Term></h2>
      <p>
        {date(row.period)} · {peers.length} companies
      </p>
      {peers.map((r) => (
        <div
          key={r.ticker}
          className="rank"
          aria-current={r.ticker === row.ticker}
        >
          <p>{r.margin_rank ?? "—"}</p>
          <b>{names[r.ticker] ?? r.ticker}</b>
          <div className="bg-slate-100 rounded">
            <div
              className="h-2 rounded"
              style={{
                width: (Math.abs(r.net_margin_pct ?? 0) / scale) * 100 + "%",
                background:
                  r.net_margin_pct < 0
                    ? "var(--ink)"
                    : r.ticker === row.ticker
                      ? "var(--ink)"
                      : "var(--mid)",
              }}
            />
          </div>
          <span className="text-right">{fmt(r.net_margin_pct)}</span>
        </div>
      ))}
    </article>
  );
}
