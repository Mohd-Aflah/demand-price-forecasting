/** One week's order as cartons on a shelf. Copyright (c) 2026 Mohammed Aflah. MIT Licence. */
import { count, price } from './words';

const MOST_CARTONS = 36;

/** Units in a carton, rounded to a friendly size so the shelf never holds more than it can show. */
export function cartonSize(units: number): number {
  return [1, 2, 5, 10, 20, 50, 100, 200, 500].find((size) => units / size <= MOST_CARTONS) ?? 1000;
}

export function Shelf({
  week,
  ordered,
  sold,
  earned,
}: {
  week: string;
  ordered: number;
  sold: number;
  earned: number;
}) {
  const size = cartonSize(Math.max(ordered, sold));
  const boxes = (units: number) => Math.round(units / size);
  const [stocked, wanted] = [boxes(ordered), boxes(sold)];
  const kinds = Array.from({ length: Math.max(stocked, wanted) }, (_, i) =>
    i >= stocked ? 'short' : i >= wanted ? 'left' : 'gone',
  );
  const gap = ordered - sold;
  const result =
    gap > 0
      ? `${count(gap)} would be left over`
      : gap < 0
        ? `${count(-gap)} more could have been sold`
        : 'nothing left over and nobody turned away';

  return (
    <div className="shelf">
      <p aria-live="polite">
        In the week of {week}, an order of <strong>{count(ordered)}</strong> meets sales of{' '}
        <strong>{count(sold)}</strong>: {result}. Profit {price(earned)}.
      </p>
      <div className="cartons" aria-hidden="true">
        {kinds.map((kind, i) => (
          <i key={i} className={kind} />
        ))}
      </div>
      <ul className="key" aria-hidden="true">
        <li className="k-gone">Sold from the order</li>
        <li className="k-left">Left over</li>
        <li className="k-short">Missed</li>
        <li>{size === 1 ? 'Each box is 1 unit' : `Each box is about ${count(size)} units`}</li>
      </ul>
    </div>
  );
}
