interface StatusDotProps {
  status: "ok" | "degraded" | "down" | "neutral";
  label?: string;
}

const COLOR: Record<StatusDotProps["status"], string> = {
  ok: "var(--good)",
  degraded: "var(--provider-gemini)",
  down: "var(--bad)",
  neutral: "var(--subtle)",
};

export function StatusDot({ status, label }: StatusDotProps) {
  return (
    <span className="status-dot" aria-label={label ?? status}>
      <span
        className="status-dot__dot"
        style={{ background: COLOR[status] }}
      />
      {label && <span className="status-dot__label">{label}</span>}
    </span>
  );
}
