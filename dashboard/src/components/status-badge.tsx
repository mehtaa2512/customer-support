export function StatusBadge({ status }: { status: string }) {
  const safeStatus = status.toLowerCase().replace(/[^a-z0-9-]/g, "");
  return <span className={`status-badge status-${safeStatus}`}>{status}</span>;
}
