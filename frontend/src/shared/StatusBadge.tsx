import type { JSX } from "react";

export function StatusBadge({
  status,
}: {
  status?: string | null;
}): JSX.Element {
  const value = status ?? "UNKNOWN";
  return (
    <span className={`status-chip status-${value.toLowerCase()}`} role="status">
      <span aria-hidden="true">●</span> <span>{value}</span>
    </span>
  );
}
