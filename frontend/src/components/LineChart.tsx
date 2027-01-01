import { useId, useState, type PointerEvent } from "react";
import { useWidth } from "../hooks/useWidth";
import { niceScale, smoothPath } from "../services/chart";

interface LineChartProps {
  title: string;
  data: { label: string; value: number }[];
  height?: number;
  format: (value: number) => string;
  wholeNumbers?: boolean;
  kind?: "line" | "bars";
}

const PAD = { top: 30, right: 8, bottom: 26, left: 54 };

export function LineChart({ title, data, height = 210, format, wholeNumbers, kind = "line" }: LineChartProps) {
  const fill = useId();
  const { ref, width } = useWidth<HTMLDivElement>();
  const [active, setActive] = useState<number | null>(null);
  const rows = data.filter((item) => Number.isFinite(item.value));

  const { max, ticks } = niceScale(Math.max(0, ...rows.map((item) => item.value)), wholeNumbers);
  const innerWidth = Math.max(width - PAD.left - PAD.right, 1);
  const bottom = height - PAD.bottom;
  const slot = innerWidth / Math.max(rows.length, 1);
  const barWidth = Math.min(slot * 0.62, 30);
  const x = (index: number) => {
    if (kind === "bars" || rows.length === 1) return PAD.left + slot * (index + 0.5);
    return PAD.left + (innerWidth * index) / (rows.length - 1);
  };
  const y = (value: number) => bottom - ((bottom - PAD.top) * value) / max;
  const line = smoothPath(rows.map((item, index) => ({ x: x(index), y: y(item.value) })));
  // Leave room for each date: show every label, or every second, third… one.
  const every = Math.max(1, Math.ceil(rows.length / Math.max(1, Math.floor(innerWidth / 64))));
  const shown = active !== null && active < rows.length ? active : null;

  const pick = (event: PointerEvent<HTMLDivElement>) => {
    const position = event.clientX - event.currentTarget.getBoundingClientRect().left - PAD.left;
    const index = kind === "bars" ? Math.floor(position / slot) : Math.round((position / innerWidth) * (rows.length - 1));
    setActive(Math.min(rows.length - 1, Math.max(0, index)));
  };

  return (
    <div className="line-chart">
      <div className="line-chart__plot" ref={ref} onPointerMove={pick} onPointerDown={pick} onPointerLeave={() => setActive(null)}>
        {!rows.length ? (
          <div className="chart-empty">No data in this period.</div>
        ) : width > 0 && (
          <svg width={width} height={height} aria-hidden="true">
            {ticks.map((tick) => (
              <g key={tick}>
                <line className="line-chart__grid" x1={PAD.left} x2={width - PAD.right} y1={y(tick)} y2={y(tick)} />
                <text className="chart-axis-label" x={PAD.left - 10} y={y(tick) + 4} textAnchor="end">{format(tick)}</text>
              </g>
            ))}
            {kind === "bars" && rows.map((item, index) => (
              <rect
                key={index}
                className={`line-chart__bar${index === (shown ?? rows.length - 1) ? " line-chart__bar--on" : ""}`}
                x={x(index) - barWidth / 2}
                y={y(item.value)}
                width={barWidth}
                height={bottom - y(item.value)}
                rx={Math.min(6, barWidth / 3)}
              />
            ))}
            {kind === "line" && rows.length > 1 && <>
              <linearGradient id={fill} x1="0" y1="0" x2="0" y2="1">
                <stop offset="0" stopColor="var(--chart-line)" stopOpacity="0.28" />
                <stop offset="1" stopColor="var(--chart-line)" stopOpacity="0" />
              </linearGradient>
              <path fill={`url(#${fill})`} d={`${line}L${x(rows.length - 1)} ${bottom}L${x(0)} ${bottom}Z`} />
              <path className="line-chart__line" d={line} />
            </>}
            {kind === "line" && shown !== null && <line className="line-chart__cursor" x1={x(shown)} x2={x(shown)} y1={PAD.top} y2={bottom} />}
            {kind === "line" && <circle
              className="line-chart__dot"
              cx={x(shown ?? rows.length - 1)}
              cy={y(rows[shown ?? rows.length - 1].value)}
              r={7}
            />}
            {rows.map((item, index) => index % every === 0 && (
              <text
                key={`${item.label}-${index}`}
                className="chart-axis-label"
                x={x(index)}
                y={height - 6}
                textAnchor={rows.length === 1 || kind === "bars" ? "middle" : index === 0 ? "start" : index === rows.length - 1 ? "end" : "middle"}
              >
                {item.label}
              </text>
            ))}
          </svg>
        )}
        {shown !== null && (
          <div className="line-chart__tip" style={{ left: Math.min(Math.max(x(shown), 62), width - 62) }}>
            {rows[shown].label}<strong>{format(rows[shown].value)}</strong>
          </div>
        )}
      </div>
      <table className="sr-only">
        <caption>{title}</caption>
        <tbody>{rows.map((item, index) => <tr key={index}><th scope="row">{item.label}</th><td>{format(item.value)}</td></tr>)}</tbody>
      </table>
    </div>
  );
}
