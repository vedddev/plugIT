import type { ReactNode } from "react";

interface HorizontalBarsProps {
  data: { key: string; label: ReactNode; value: number; secondary?: string; color?: string }[];
  valueFormat: (value: number) => string;
}

export function HorizontalBars({ data, valueFormat }: HorizontalBarsProps) {
  const max = Math.max(...data.map((item) => item.value), 1);
  return (
    <ul className="bar-list">
      {data.map((item) => (
        <li key={item.key} className="bar-list__row">
          <div className="bar-list__label" title={item.key}>{item.label}</div>
          <div className="bar-list__value">{valueFormat(item.value)}</div>
          <div className="bar-list__bar">
            <div className="bar-list__bar-fill" style={{ width: `${(item.value / max) * 100}%`, background: item.color }} />
          </div>
          {item.secondary && <div className="bar-list__secondary">{item.secondary}</div>}
        </li>
      ))}
    </ul>
  );
}
