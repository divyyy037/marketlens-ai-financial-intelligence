import Term from "./Term";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  ReferenceLine,
  Legend,
} from "recharts";
import { fmt, date } from "../format";
export default function Trends({ history }) {
  const series = [...history].reverse();
  return (
    <div className="trend-spread">
      {[
        ["Revenue growth", "%", [["revenue_growth_yoy_pct", "Year over year"]]],
        ["Free cash flow", "B", [["free_cash_flow", "USD billions"]]],
        [
          "Quarterly returns",
          "%",
          [
            ["roa_pct", "ROA"],
            ["roe_pct", "ROE"],
          ],
        ],
      ].map(([title, unit, keys]) => (
        <article className="min-w-0" key={title}>
          <div className="trend-values">{keys.map(([key,label])=><div key={key}><small>{label}</small><strong>{fmt(series.at(-1)?.[key],unit)}</strong></div>)}</div>
          <h2><Term>{title}</Term></h2>
          <p>
            All available quarters · {unit === "B" ? "USD billions" : "Percent"}
          </p>
          <ResponsiveContainer width="100%" height={245}>
            <BarChart data={series} margin={{ top: 22 }}>
              <CartesianGrid vertical={false} stroke="#94a3b844" />
              <XAxis
                dataKey="period"
                tickFormatter={(d) => d.slice(0, 7)}
                fontSize={12}
              />
              <YAxis
                width={68}
                fontSize={12}
                tickFormatter={(v) => (unit === "B" ? v / 1e9 + "B" : v + "%")}
              />
              <Tooltip labelFormatter={date} formatter={(v) => fmt(v, unit)} />
              <ReferenceLine y={0} stroke="#94a3b8" />
              <Legend />
              {keys.map(([key, label], i) => (
                <Bar
                  key={key}
                  dataKey={key}
                  name={label}
                  fill={i ? "var(--mid)" : "var(--ink)"}
                  maxBarSize={55}
                  radius={4}
                />
              ))}
            </BarChart>
          </ResponsiveContainer>
          {keys.some(([key]) => series.some((r) => r[key] == null)) && (
            <p>Missing values are omitted from the chart.</p>
          )}
        </article>
      ))}
    </div>
  );
}
