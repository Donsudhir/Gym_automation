/**
 * Stat Card — reusable card for dashboard metrics.
 */
export default function StatCard({
  label,
  value,
  icon,
  trend,
  color = "var(--primary)",
}: {
  label: string;
  value: string | number;
  icon: string;
  trend?: string;
  color?: string;
}) {
  return (
    <div className="bg-[var(--card)] border border-[var(--border)] rounded-xl p-5">
      <div className="flex items-center justify-between mb-3">
        <span className="text-2xl">{icon}</span>
        {trend && (
          <span className="text-xs px-2 py-0.5 rounded-full bg-[var(--success)]/10 text-[var(--success)]">
            {trend}
          </span>
        )}
      </div>
      <p className="text-2xl font-bold" style={{ color }}>
        {value}
      </p>
      <p className="text-sm text-[var(--text-muted)] mt-1">{label}</p>
    </div>
  );
}
