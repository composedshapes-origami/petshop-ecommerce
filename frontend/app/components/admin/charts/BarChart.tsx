/** Horizontal bar chart for best sellers (A9). D3 scales, React SVG (D28). */
import { max } from "d3-array";
import { scaleBand, scaleLinear } from "d3-scale";

import { useWidth } from "./useSize";

export interface Bar {
  label: string;
  value: number;
}

export function BarChart({
  bars,
  label,
  format = String,
}: {
  bars: Bar[];
  label: string;
  format?: (n: number) => string;
}) {
  const [ref, width] = useWidth<HTMLDivElement>();
  const row = 26;
  const m = { top: 4, right: 72, bottom: 4, left: Math.min(200, Math.floor(width * 0.4)) };
  const height = m.top + m.bottom + row * Math.max(1, bars.length);
  const w = width - m.left - m.right;
  const x = scaleLinear()
    .domain([0, max(bars, (b) => b.value) ?? 1])
    .range([0, w]);
  const y = scaleBand()
    .domain(bars.map((_, i) => String(i)))
    .range([0, row * bars.length])
    .padding(0.25);
  return (
    <div ref={ref}>
      <svg width={width} height={height} role="img" aria-label={label}>
        <g transform={`translate(${m.left},${m.top})`}>
          {bars.map((b, i) => (
            <g key={i} transform={`translate(0,${y(String(i)) ?? 0})`}>
              <text
                x={-8}
                y={y.bandwidth() / 2}
                dy="0.32em"
                textAnchor="end"
                className="fill-zinc-700 text-[11px]"
              >
                {b.label.length > 28 ? `${b.label.slice(0, 27)}…` : b.label}
              </text>
              <rect
                width={Math.max(1, x(b.value))}
                height={y.bandwidth()}
                rx={3}
                className="fill-sky-600"
              />
              <text
                x={x(b.value) + 6}
                y={y.bandwidth() / 2}
                dy="0.32em"
                className="fill-zinc-600 text-[11px] tabular-nums"
              >
                {format(b.value)}
              </text>
            </g>
          ))}
        </g>
      </svg>
    </div>
  );
}
