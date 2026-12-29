/** History, forecast range, order and real sales for one product. Copyright (c) 2026 Mohammed Aflah. MIT. */
import { useEffect, useRef, useState, type PointerEvent } from 'react';
import type { Product, Products } from './types';
import { count, day } from './words';

interface Props {
  data: Products;
  product: Product;
  ordered: number[];
  at: number;
  pick: (at: number) => void;
}

const HEIGHT = 300;
const PAD = { top: 14, right: 12, bottom: 26, left: 44 };

/** A round number just above the tallest value, and the steps up to it. */
export function ticks(top: number): number[] {
  const rough = Math.max(top, 4) / 4;
  const power = 10 ** Math.floor(Math.log10(rough));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * power).find((s) => s >= rough && Number.isInteger(s)) ?? 10 * power;
  return Array.from({ length: Math.ceil(top / step) + 1 }, (_, i) => i * step);
}

function useWidth() {
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(900);
  useEffect(() => {
    const watch = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width));
    watch.observe(box.current!);
    return () => watch.disconnect();
  }, []);
  return [box, width] as const;
}

export function Chart({ data, product, ordered, at, pick }: Props) {
  const [box, width] = useWidth();
  const [all, setAll] = useState(false);
  const first = all ? 0 : product.week[0] - 13;
  const last = data.weeks.length - 1;
  const tallest = Math.max(...product.units.slice(first), ...ordered, ...product.range.map((r) => r[5]));
  const steps = ticks(tallest);
  const x = (week: number) => PAD.left + ((week - first) / (last - first)) * (width - PAD.left - PAD.right);
  const y = (units: number) =>
    HEIGHT - PAD.bottom - (units / steps[steps.length - 1]) * (HEIGHT - PAD.top - PAD.bottom);

  const sold = product.units.map((units, week) => ({ units, week })).slice(first);
  const path = (points: { units: number; week: number }[]) =>
    points.map((p, i) => `${i ? 'L' : 'M'}${x(p.week).toFixed(1)} ${y(p.units).toFixed(1)}`).join('');
  const runs = joined(product.week);
  const half = (x(1) - x(0)) / 2;
  const chosen = product.week[at];
  const [low, high, middle] = [1, 5, 3].map((i) => product.range[at][i]);
  const months = data.weeks
    .map((iso, week) => ({ iso, week }))
    .filter(({ iso, week }) => week >= first && Number(iso.slice(8)) <= 7)
    .filter((_, i) => i % Math.ceil((all ? 24 : 9) / (width / 90)) === 0);

  const nearest = (event: PointerEvent<SVGSVGElement>) => {
    const left = event.currentTarget.getBoundingClientRect().left;
    const week = first + ((event.clientX - left - PAD.left) / (width - PAD.left - PAD.right)) * (last - first);
    const gaps = product.week.map((w) => Math.abs(w - week));
    pick(gaps.indexOf(Math.min(...gaps)));
  };

  return (
    <figure className="chart" ref={box}>
      <figcaption>
        <span>Units a week</span>
        <ul className="key">
          <li className="k-sold">Sold</li>
          <li className="k-band">Forecast, 8 in 10 weeks</li>
          <li className="k-mid">Forecast, middle</li>
          <li className="k-order">Order</li>
        </ul>
        <label className="check">
          <input type="checkbox" checked={all} onChange={(event) => setAll(event.target.checked)} />
          Show both years
        </label>
      </figcaption>
      <svg
        width={width}
        height={HEIGHT}
        role="img"
        aria-label={`Weekly sales of ${product.name}, with the forecast range and order. The table below has the numbers.`}
        onPointerMove={nearest}
        onPointerDown={nearest}
      >
        {steps.map((step) => (
          <g key={step}>
            <line className="grid" x1={PAD.left} x2={width - PAD.right} y1={y(step)} y2={y(step)} />
            <text x={PAD.left - 8} y={y(step) + 4} textAnchor="end">
              {count(step)}
            </text>
          </g>
        ))}
        {months.map(({ iso, week }) => (
          <text key={week} x={x(week)} y={HEIGHT - 6} textAnchor="middle">
            {day(iso)
              .replace(/^\d+ /, '')
              .replace(/ 20(\d\d)$/, ' $1')}
          </text>
        ))}
        {runs.map((run) => {
          const top = run.map((i) => ({ week: product.week[i], units: product.range[i][5] }));
          const base = run.map((i) => ({ week: product.week[i], units: product.range[i][1] })).reverse();
          return (
            <g key={run[0]}>
              <path className="band" d={`${path(top)}${path(base).replace('M', 'L')}Z`} />
              <path className="mid" d={path(run.map((i) => ({ week: product.week[i], units: product.range[i][3] })))} />
            </g>
          );
        })}
        {product.week.map((week, i) => (
          <line
            key={week}
            className="order"
            x1={x(week) - half}
            x2={x(week) + half}
            y1={y(ordered[i])}
            y2={y(ordered[i])}
          />
        ))}
        <path className="sold" d={path(sold)} />
        <line className="cross" x1={x(chosen)} x2={x(chosen)} y1={PAD.top} y2={HEIGHT - PAD.bottom} />
        <circle className="dot" cx={x(chosen)} cy={y(product.units[chosen])} r={5} />
      </svg>
      <label className="weeks">
        <span>
          Week of {day(data.weeks[chosen])}. Forecast {count(middle)}, likely {count(low)} to {count(high)}.
        </span>
        <input
          type="range"
          min={0}
          max={product.week.length - 1}
          value={at}
          onChange={(event) => pick(Number(event.target.value))}
          aria-label="Held-out week"
        />
      </label>
      <WeekTable data={data} product={product} ordered={ordered} />
    </figure>
  );
}

/** Positions split where a week was skipped, because the product was not selling regularly then. */
export function joined(weeks: number[]): number[][] {
  const runs: number[][] = [];
  weeks.forEach((week, i) => {
    if (i && weeks[i - 1] === week - 1) runs[runs.length - 1].push(i);
    else runs.push([i]);
  });
  return runs;
}

function WeekTable({ data, product, ordered }: Pick<Props, 'data' | 'product' | 'ordered'>) {
  return (
    <details>
      <summary>Show these weeks as a table</summary>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Week of</th>
              <th>Forecast</th>
              <th>Likely range</th>
              <th>Order</th>
              <th>Sold</th>
            </tr>
          </thead>
          <tbody>
            {product.week.map((week, i) => (
              <tr key={week}>
                <th scope="row">{day(data.weeks[week])}</th>
                <td>{count(product.range[i][3])}</td>
                <td>
                  {count(product.range[i][1])} to {count(product.range[i][5])}
                </td>
                <td>{count(ordered[i])}</td>
                <td>{count(product.units[week])}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}
