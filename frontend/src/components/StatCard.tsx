import type { ReactNode } from "react";
import type { LucideIcon } from "lucide-react";

export type Tone = "blue" | "mint" | "peach" | "pink" | "yellow" | "sky";

interface StatCardProps {
  label: string;
  value: ReactNode;
  detail?: ReactNode;
  icon: LucideIcon;
  tone: Tone;
}

export function StatGrid({ children }: { children: ReactNode }) {
  return <section className="stat-grid">{children}</section>;
}

export function StatCard({ label, value, detail, icon: Icon, tone }: StatCardProps) {
  return (
    <div className={`stat-card stat-card--${tone}`}>
      <div className="stat-card__icon"><Icon size={20} /></div>
      <div className="stat-card__label">{label}</div>
      <div className="stat-card__value">{value}</div>
      {detail && <div className="stat-card__detail">{detail}</div>}
    </div>
  );
}
