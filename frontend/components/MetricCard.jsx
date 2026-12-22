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
        <p>{label}</p>
        <Icon size={18} aria-hidden="true" />
      </div>
      <strong className={negative ? "text-red-700" : ""}>{value}</strong>
      <p>{detail}</p>
    </article>
  );
}
