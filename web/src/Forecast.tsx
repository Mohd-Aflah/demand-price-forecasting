/** One product: history, forecast range, order and what really sold. Copyright (c) 2026 Mohammed Aflah. MIT Licence. */
import { useMemo } from 'react';
import { Chart } from './Chart';
import { CostFields, ProductField, type Costs } from './Controls';
import { Head } from './Head';
import { Fact } from './Parts';
import { orders, profit, targetLevel } from './stock';
import type { Product, Products } from './types';
import { count, day, percent, price, sentence } from './words';

interface Props extends Costs {
  data: Products;
  product: Product;
  choose: (code: string) => void;
  /** Position of the week in the data. A product without a forecast for it shows its nearest one. */
  week: number;
  setWeek: (week: number) => void;
}

export function Forecast({ data, product, choose, week, setWeek, ...costs }: Props) {
  const { margin, leftover } = costs;
  const level = targetLevel(margin, leftover);
  const ordered = useMemo(
    () => product.week.map((_, at) => orders(data, product, at, level).model),
    [data, product, level],
  );
  const gaps = product.week.map((each) => Math.abs(each - week));
  const at = gaps.indexOf(Math.min(...gaps));
  const sold = product.units[product.week[at]];
  const [low, middle, high] = [1, 3, 5].map((i) => product.range[at][i]);
  const gap = ordered[at] - sold;

  return (
    <div data-view="forecast" className="stack">
      <Head title="Forecast">
        Next week's demand for one product as a range, and the order that follows from your costs. The sales are real,
        from a British gift wholesaler. Every forecast was made from earlier weeks only.
      </Head>
      <div className="panel controls">
        <ProductField products={data.products} product={product} choose={choose} />
        <CostFields {...costs} />
      </div>
      <section className="panel stack">
        <div>
          <h2>{sentence(product.name)}</h2>
          <p className="quiet">
            Code {product.code}, {product.group.toLowerCase()}, {price(product.price[at])} each
          </p>
        </div>
        <Chart
          data={data}
          product={product}
          ordered={ordered}
          at={at}
          pick={(position) => setWeek(product.week[position])}
        />
      </section>
      <section className="panel stack">
        <h2>Week of {day(data.weeks[product.week[at]])}</h2>
        <dl className="facts">
          <Fact name="Order" value={count(ordered[at])} small="units" />
          <Fact name="Forecast, middle" value={count(middle)} />
          <Fact name="Likely range, 8 in 10 weeks" value={`${count(low)} to ${count(high)}`} />
          <Fact name="Really sold" value={count(sold)} />
          <Fact name={gap < 0 ? 'Missed sales' : 'Left over'} value={count(Math.abs(gap))} />
          <Fact name="Simulated profit" value={price(profit(ordered[at], sold, product.price[at], margin, leftover))} />
        </dl>
        <p>
          With a margin of {percent(margin)} and a leftover cost of {percent(leftover)}, the shop should have enough in{' '}
          {percent(level)} of weeks. The order is read off the forecast range at that point. The margin and leftover
          cost are your guesses, because the data has no costs.
        </p>
      </section>
    </div>
  );
}
