import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts";
import { fmt, date } from "../format";
export default function PerformanceChart({ history }) {
  return (
    <article className="min-w-0">
      <h2>Quarterly performance</h2>
      <p>All available quarters · USD billions</p>
      <div className="flex gap-4 my-5 font-medium">
        <span>● Revenue</span>
        <span className="text-teal-700">● Net income</span>
      </div>
      <ResponsiveContainer width="100%" height={215}>
        <BarChart data={[...history].reverse()}>
          <CartesianGrid vertical={false} stroke="#e3e9ee" />
          <XAxis
            dataKey="period"
            tickFormatter={(d) => date(d).replace(/ \d+,/, "")}
            axisLine={false}
            tickLine={false}
          />
          <YAxis
            width={66}
            axisLine={false}
            tickLine={false}
            tickFormatter={(v) => "$" + v / 1e9 + "B"}
          />
          <Tooltip labelFormatter={date} formatter={(v) => fmt(v, "B")} />
          <Bar
            name="Revenue"
            dataKey="revenue"
            fill="var(--ink)"
            maxBarSize={48}
            radius={4}
          />
          <Bar
            name="Net income"
            dataKey="net_income"
            fill="var(--mid)"
            maxBarSize={48}
            radius={4}
          />
        </BarChart>
      </ResponsiveContainer>
    </article>
  );
}
