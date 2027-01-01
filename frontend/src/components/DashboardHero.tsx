import { formatInteger } from "../services/format";
import { providerColor, providerShares } from "../services/providers";
import type { ProviderMetric } from "../types/api";
import { ProviderName } from "./ProviderName";

const RADIUS = 60;
const AROUND = 2 * Math.PI * RADIUS;
const GAP = 3;

interface DashboardHeroProps {
  total: number;
  today: number;
  days: { label: string; value: number }[];
  metrics: ProviderMetric[];
}

export function DashboardHero({ total, today, days, metrics }: DashboardHeroProps) {
  // More columns than this become too thin to read or hover.
  const recent = days.slice(-14);
  const most = Math.max(1, ...recent.map((day) => day.value));
  const every = Math.ceil(recent.length / 5);
  return (
    <section className="hero">
      <article className="hero__requests">
        <h2>Requests</h2>
        <div className="hero__figure">{formatInteger(total)}</div>
        <div className="hero__today">{formatInteger(today)} today</div>
        <ul className="hero__bars" aria-label={`Requests per day, last ${recent.length} days with traffic`}>
          {recent.map((day, index) => (
            <li className="hero__bar" key={day.label} title={`${day.label}: ${formatInteger(day.value)}`}>
              <div className="hero__track"><i style={{ height: `${(day.value / most) * 100}%` }} /></div>
              <span aria-hidden="true">{(recent.length - 1 - index) % every === 0 ? day.label : "\u00a0"}</span>
              <span className="sr-only">{day.label}: {formatInteger(day.value)}</span>
            </li>
          ))}
        </ul>
      </article>
      <ProviderDonut metrics={metrics} />
    </section>
  );
}

function ProviderDonut({ metrics }: { metrics: ProviderMetric[] }) {
  const shares = providerShares(metrics);
  let start = 0;
  return (
    <article className="card donut">
      <h2>Providers</h2>
      <div className="donut__body">
      <div className="donut__ring" aria-hidden="true">
        <svg viewBox="0 0 148 148">
          <circle cx="74" cy="74" r={RADIUS} stroke="var(--hover)" />
          {shares.map((item) => {
            const length = item.share * AROUND;
            const offset = start;
            start += length;
            return (
              <circle
                key={item.name}
                cx="74"
                cy="74"
                r={RADIUS}
                stroke={providerColor(item.name)}
                strokeDasharray={`${shares.length > 1 ? Math.max(length - GAP, 1) : AROUND} ${AROUND}`}
                strokeDashoffset={-offset}
              />
            );
          })}
        </svg>
        <div className="donut__centre"><strong>{shares.length}</strong>in use</div>
      </div>
      <ul className="donut__list">
        {shares.map((item) => (
          <li key={item.name} className="donut__row">
            <ProviderName name={item.name} />
            <strong title={`${formatInteger(item.requests)} requests`}>{item.share < 0.01 ? "<1" : Math.round(item.share * 100)}%</strong>
          </li>
        ))}
      </ul>
      </div>
    </article>
  );
}
