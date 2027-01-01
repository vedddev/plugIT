/** An R drawn as one cable: in at the bottom, round the rim, and out again in colour. */
export function BrandMark(props: { x?: number; y?: number; size: number; ink?: string; out?: string }) {
  const { x, y, size, ink = "var(--ink)", out = "var(--chart-line)" } = props;
  return (
    <svg className="brand__mark" x={x} y={y} width={size} height={size} viewBox="0 0 32 32" fill="none" strokeWidth="5.5" strokeLinecap="round" aria-hidden="true">
      <path d="M17.5 21.5 25.5 28.5" stroke={out} />
      <path d="M7 28.5V12.5a9 9 0 1 1 9 9" stroke={ink} />
    </svg>
  );
}

export function Brand() {
  return (
    <span className="brand">
      <BrandMark size={34} />
      <span className="brand__name">RIM</span>
    </span>
  );
}
