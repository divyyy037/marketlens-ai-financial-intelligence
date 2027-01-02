import Term from "./Term";
export default function MetricCard({
  label,
  value,
  detail,
  icon: Icon,
  negative = false,
}) {
  return (
    <article className="metric">
      <div className="flex items-center justify-between gap-1">
        <p><Term>{label}</Term></p>
        <span className="metric-mark"><Icon size={17} aria-hidden="true" /></span>
      </div>
      <strong className={negative ? "text-red-700" : ""}>{value}</strong>
      <p><Term>{detail}</Term></p>
    </article>
  );
}
