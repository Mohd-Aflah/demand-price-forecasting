/** Small parts that several views use. Copyright (c) 2026 Mohammed Aflah. MIT Licence. */
import type { ReactNode } from 'react';
import type { Ranged } from './types';

export const Fact = ({ name, value, small }: { name: string; value: ReactNode; small?: string }) => (
  <div>
    <dt>{name}</dt>
    <dd>
      {value} {small && <small>{small}</small>}
    </dd>
  </div>
);

interface RangeProps {
  value: Ranged;
  /** The two ends of the scale. */
  scale: [number, number];
  /** Draws a line at zero, for differences. */
  zero?: boolean;
}

/** A 95% range as a bar with the measured value as a mark. The numbers stand beside it. */
export function RangeBar({ value: [middle, low, high], scale: [from, to], zero }: RangeProps) {
  const place = (value: number) => `${Math.min(Math.max((value - from) / (to - from), 0), 1) * 100}%`;
  return (
    <span className="range" aria-hidden="true">
      {zero && <i className="zero" style={{ left: place(0) }} />}
      <i className="likely" style={{ left: place(low), width: `calc(${place(high)} - ${place(low)})` }} />
      <i className="middle" style={{ left: place(middle) }} />
    </span>
  );
}
