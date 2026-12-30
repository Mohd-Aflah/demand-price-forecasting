/** The order for every product in one week. Copyright (c) 2026 Mohammed Aflah. MIT Licence. */
import { useMemo, useState } from 'react';
import { CostFields, type Costs } from './Controls';
import { Head } from './Head';
import { Fact } from './Parts';
import { planText, planWeek, SORTS } from './week';
import type { Products } from './types';
import { count, day, pounds, price, sentence } from './words';

const PAGE = 25;

interface Props extends Costs {
  data: Products;
  week: number;
  setWeek: (week: number) => void;
  open: (code: string) => void;
}

export function Plan({ data, week, setWeek, open, ...costs }: Props) {
  const { margin, leftover } = costs;
  const [group, setGroup] = useState('');
  const [text, setText] = useState('');
  const [sort, setSort] = useState<keyof typeof SORTS>('order');
  const [shown, setShown] = useState(PAGE);
  const weeks = useMemo(() => [...new Set(data.products.flatMap((p) => p.week))].sort((a, b) => b - a), [data]);
  const groups = useMemo(() => [...new Set(data.products.map((p) => p.group))].sort((a, b) => a.localeCompare(b)), [data]);
  const all = useMemo(() => planWeek(data, week, margin, leftover), [data, week, margin, leftover]);
  const lines = useMemo(() => {
    const wanted = text.trim().toUpperCase();
    return all
      .filter(({ product }) => !group || product.group === group)
      .filter(({ product }) => `${product.code} ${product.name}`.toUpperCase().includes(wanted))
      .sort(SORTS[sort][1]);
  }, [all, group, text, sort]);
  const sum = (value: (line: (typeof lines)[number]) => number) =>
    lines.reduce((total, line) => total + value(line), 0);

  return (
    <div data-view="plan" className="stack">
      <Head title="Order plan">
        The suggested order for every product in one week, next to what really sold. Choose any of the {weeks.length}{' '}
        weeks that were kept aside for testing.
      </Head>
      <div className="panel stack">
        <div className="controls">
          <label>
            Week of
            <select value={week} onChange={(event) => setWeek(Number(event.target.value))}>
              {weeks.map((each) => (
                <option key={each} value={each}>
                  {day(data.weeks[each])}
                </option>
              ))}
            </select>
          </label>
          <CostFields {...costs} />
        </div>
        <div className="controls">
          <label>
            Find a product
            <input type="search" value={text} placeholder="Name or code" onChange={(e) => setText(e.target.value)} />
          </label>
          <label>
            Product group
            <select value={group} onChange={(event) => setGroup(event.target.value)}>
              <option value="">All groups</option>
              {groups.map((each) => (
                <option key={each}>{each}</option>
              ))}
            </select>
          </label>
          <label>
            Sort by
            <select value={sort} onChange={(event) => setSort(event.target.value as keyof typeof SORTS)}>
              {Object.entries(SORTS).map(([id, [name]]) => (
                <option key={id} value={id}>
                  {name}
                </option>
              ))}
            </select>
          </label>
        </div>
      </div>
      <dl className="panel facts">
        <Fact name="Products" value={count(lines.length)} />
        <Fact name="Units to order" value={count(sum((line) => line.order))} />
        <Fact name="Units really sold" value={count(sum((line) => line.sold))} />
        <Fact name="Units left over" value={count(sum((line) => Math.max(line.order - line.sold, 0)))} />
        <Fact name="Units missed" value={count(sum((line) => Math.max(line.sold - line.order, 0)))} />
        <Fact name="Simulated profit" value={pounds(sum((line) => line.profit))} />
      </dl>
      <section className="panel stack">
        <div className="row between">
          <h2>Orders</h2>
          <button
            type="button"
            disabled={!lines.length}
            onClick={() => save(planText(lines, data.weeks[week]), week, data)}
          >
            Download as CSV
          </button>
        </div>
        {lines.length === 0 ? (
          <p>No product fits these choices.</p>
        ) : (
          <div className="scroll">
            <table className="fold orders">
              <thead>
                <tr>
                  <th scope="col">Product</th>
                  <th scope="col" className="num">
                    Price
                  </th>
                  <th scope="col" className="num">
                    Forecast
                  </th>
                  <th scope="col" className="num">
                    Likely range
                  </th>
                  <th scope="col" className="num">
                    Order
                  </th>
                  <th scope="col" className="num">
                    Really sold
                  </th>
                  <th scope="col" className="num">
                    Left over
                  </th>
                  <th scope="col" className="num">
                    Missed
                  </th>
                  <th scope="col" className="num">
                    Profit
                  </th>
                </tr>
              </thead>
              <tbody>
                {lines.slice(0, shown).map((line) => (
                  <tr key={line.product.code}>
                    <th scope="row">
                      <button type="button" className="plain" onClick={() => open(line.product.code)}>
                        {sentence(line.product.name)}
                      </button>
                      <small>
                        {line.product.code}, {line.product.group.toLowerCase()}
                      </small>
                    </th>
                    <td className="num" data-label="Price">
                      {price(line.price)}
                    </td>
                    <td className="num" data-label="Forecast">
                      {count(line.middle)}
                    </td>
                    <td className="num" data-label="Likely range">
                      {count(line.low)} to {count(line.high)}
                    </td>
                    <td className="num" data-label="Order">
                      <strong>{count(line.order)}</strong>
                    </td>
                    <td className="num" data-label="Really sold">
                      {count(line.sold)}
                    </td>
                    <td className="num" data-label="Left over">
                      {count(Math.max(line.order - line.sold, 0))}
                    </td>
                    <td className="num" data-label="Missed">
                      {count(Math.max(line.sold - line.order, 0))}
                    </td>
                    <td className="num" data-label="Profit">
                      {price(line.profit)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {lines.length > shown && (
          <div className="row">
            <button type="button" onClick={() => setShown(shown + PAGE)}>
              Show {Math.min(PAGE, lines.length - shown)} more
            </button>
            <span className="quiet small">
              {shown} of {count(lines.length)} shown
            </span>
          </div>
        )}
        <p className="quiet small">
          The likely range should hold sales in 8 of 10 weeks. Only products that sold in at least 20 of the 26 weeks
          before are forecast. Bulk orders of more than 144 units are left out.
        </p>
      </section>
    </div>
  );
}

function save(text: string, week: number, data: Products) {
  const address = URL.createObjectURL(new Blob([text], { type: 'text/csv' }));
  const link = document.createElement('a');
  link.href = address;
  link.download = `order-plan-${data.weeks[week]}.csv`;
  link.click();
  URL.revokeObjectURL(address);
}
