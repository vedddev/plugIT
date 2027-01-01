import { RefreshCcw } from "lucide-react";
import { Segmented } from "../components/Segmented";
import type { Period } from "../types/api";

interface TopBarProps {
  title: string;
  description?: string;
  period?: Period;
  onPeriodChange?: (period: Period) => void;
  onRefresh?: () => void;
  loading?: boolean;
}

const periods: { value: Period; label: string }[] = [
  { value: "today", label: "Today" },
  { value: "7d", label: "7 days" },
  { value: "30d", label: "30 days" },
  { value: "all", label: "All time" },
];

export function TopBar({ title, description, period, onPeriodChange, onRefresh, loading }: TopBarProps) {
  return (
    <header className="topbar">
      <div>
        <h1>{title}</h1>
        {description && <p className="topbar__description">{description}</p>}
      </div>
      <div className="topbar__controls">
        {onPeriodChange && period && <Segmented label="Time range" value={period} options={periods} onChange={onPeriodChange} />}
        {onRefresh && (
          <button className="icon-btn icon-btn--filled" type="button" aria-label="Refresh" title="Refresh" onClick={onRefresh} disabled={loading}>
            <RefreshCcw size={17} />
          </button>
        )}
      </div>
    </header>
  );
}
