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
        <Icon size={18} aria-hidden="true" />
      </div>
      <strong className={negative ? "text-red-700" : ""}>{value}</strong>
      <p><Term>{detail}</Term></p>
    </article>
  );
}
