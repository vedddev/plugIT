/** A y-axis from zero with round steps that fits the largest value. */
export function niceScale(largest: number, wholeNumbers = false): { max: number; ticks: number[] } {
  const target = largest > 0 ? largest : 1;
  const rough = target / 3;
  const power = Math.pow(10, Math.floor(Math.log10(rough)));
  const fraction = rough / power;
  let step = (fraction <= 1 ? 1 : fraction <= 2 ? 2 : fraction <= 5 ? 5 : 10) * power;
  if (wholeNumbers) step = Math.max(1, Math.round(step));
  const count = Math.max(1, Math.ceil(target / step - 1e-9));
  const ticks = Array.from({ length: count + 1 }, (_, index) => Number((index * step).toPrecision(12)));
  return { max: ticks[count], ticks };
}

/** A soft curve through the points that never overshoots them, so it shows no false peaks. */
export function smoothPath(points: { x: number; y: number }[]): string {
  return points.map((point, index) => {
    if (index === 0) return `M${point.x} ${point.y}`;
    const before = points[index - 1];
    const middle = (before.x + point.x) / 2;
    return `C${middle} ${before.y} ${middle} ${point.y} ${point.x} ${point.y}`;
  }).join("");
}
