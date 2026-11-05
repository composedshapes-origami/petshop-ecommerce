/**
 * Time-series chart (A8, A12). D3 computes scales and paths; React renders the
 * SVG and owns the DOM (D28). No d3.select anywhere.
 */
import { extent, max } from "d3-array";
import { scaleLinear, scaleUtc } from "d3-scale";
import { area, curveMonotoneX, line } from "d3-shape";
import { useState } from "react";

import { useWidth } from "./useSize";

export interface Point {
  date: string; // YYYY-MM-DD (WIB day)
  value: number;
}

const toDate = (d: string) => new Date(`${d}T00:00:00Z`);
const shortRp = (n: number) =>
  n >= 1e9
    ? `Rp ${(n / 1e9).toFixed(1).replace(".", ",")} M`
    : n >= 1e6
      ? `Rp ${(n / 1e6).toFixed(1).replace(".", ",")} jt`
      : n >= 1e3
        ? `Rp ${Math.round(n / 1e3)} rb`
        : `Rp ${n}`;
const dayFmt = new Intl.DateTimeFormat("id-ID", {
  day: "numeric",
  month: "short",
  timeZone: "UTC",
});

export function LineChart({
  points,
  height = 220,
  money = true,
  label,
  format = (n: number) => (money ? shortRp(n) : String(n)),
}: {
  points: Point[];
  height?: number;
  money?: boolean;
  label: string;
  format?: (n: number) => string;
}) {
  const [ref, width] = useWidth<HTMLDivElement>();
  const [hover, setHover] = useState<number | null>(null);
  const m = { top: 12, right: 12, bottom: 24, left: 56 };
  const w = width - m.left - m.right;
  const h = height - m.top - m.bottom;
  const dates = points.map((p) => toDate(p.date));
  const [x0, x1] = extent(dates) as [Date | undefined, Date | undefined];
  const x = scaleUtc()
    .domain([x0 ?? new Date(), x1 ?? new Date()])
    .range([0, w]);
  const y = scaleLinear()
    .domain([
      Math.min(0, ...points.map((p) => p.value)),
      Math.max(1, max(points, (p) => p.value) ?? 1),
    ])
    .nice()
    .range([h, 0]);
  const path =
    line<Point>()
      .x((p) => x(toDate(p.date)))
      .y((p) => y(p.value))
      .curve(curveMonotoneX)(points) ?? "";
  const fill =
    area<Point>()
      .x((p) => x(toDate(p.date)))
      .y0(y(0))
      .y1((p) => y(p.value))
      .curve(curveMonotoneX)(points) ?? "";
  const xTicks = x.ticks(Math.max(2, Math.floor(w / 90)));
  const yTicks = y.ticks(4);
  const hovered = hover === null ? null : points[hover];

  return (
    <div ref={ref} className="relative">
      <svg width={width} height={height} role="img" aria-label={label}>
        <g transform={`translate(${m.left},${m.top})`}>
          {yTicks.map((t) => (
            <g key={t} transform={`translate(0,${y(t)})`}>
              <line x2={w} className="stroke-zinc-200" />
              <text x={-8} dy="0.32em" textAnchor="end" className="fill-zinc-500 text-[10px]">
                {format(t)}
              </text>
            </g>
          ))}
          {xTicks.map((t) => (
            <text
              key={t.toISOString()}
              x={x(t)}
              y={h + 16}
              textAnchor="middle"
              className="fill-zinc-500 text-[10px]"
            >
              {dayFmt.format(t)}
            </text>
          ))}
          <path d={fill} className="fill-sky-100" />
          <path d={path} className="fill-none stroke-sky-600" strokeWidth={2} />
          {points.map((p, i) => (
            <rect
              key={p.date}
              x={x(toDate(p.date)) - w / Math.max(1, points.length) / 2}
              width={Math.max(4, w / Math.max(1, points.length))}
              y={0}
              height={h}
              fill="transparent"
              onMouseEnter={() => setHover(i)}
              onMouseLeave={() => setHover(null)}
            />
          ))}
          {hovered ? (
            <circle
              cx={x(toDate(hovered.date))}
              cy={y(hovered.value)}
              r={4}
              className="fill-sky-600"
            />
          ) : null}
        </g>
      </svg>
      {hovered ? (
        <div className="pointer-events-none absolute top-0 right-0 rounded bg-zinc-900 px-2 py-1 text-xs text-white">
          {dayFmt.format(toDate(hovered.date))}:{" "}
          {money
            ? new Intl.NumberFormat("id-ID", {
                style: "currency",
                currency: "IDR",
                maximumFractionDigits: 0,
              }).format(hovered.value)
            : hovered.value}
        </div>
      ) : null}
    </div>
  );
}
