import { expect, test } from 'vitest';
import shared from './stock.cases.json';
import { orders, profit, ruleRange, stockAt, targetLevel, totals, totalWithRange } from './stock';
import type { Product, Products } from './types';

const LEVELS = [0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95];

test('stock and profit match the Python version on every shared case', () => {
  expect(shared.cases.length).toBe(16);
  for (const { margin, leftover, level, stock, profit: earned } of shared.cases) {
    expect(targetLevel(margin, leftover)).toBeCloseTo(level, 12);
    expect(stockAt(shared.range, LEVELS, level)).toBe(stock);
    shared.sold.forEach((sold, i) =>
      expect(profit(stock, sold, shared.price, margin, leftover)).toBeCloseTo(earned[i], 9),
    );
  }
});

test('totals over weeks match the Python version', () => {
  totalWithRange(shared.weekly).forEach((value, i) => expect(value).toBeCloseTo(shared.total[i], 6));
});

test('one week alone has no range, and two weeks give a wide one', () => {
  expect(totalWithRange([5])).toEqual([5, -Infinity, Infinity]);
  // The spread is t for one degree of freedom (12.706), times the standard deviation √2, times √2 for two weeks.
  const [total, low, high] = totalWithRange([1, 3]);
  expect(total).toBe(4);
  expect(low).toBeCloseTo(4 - 25.41241, 4);
  expect(high).toBeCloseTo(4 + 25.41241, 4);
});

test('a margin or leftover cost of zero is refused', () => {
  expect(() => targetLevel(0, 0.2)).toThrow(RangeError);
  expect(() => targetLevel(0.5, 0)).toThrow(RangeError);
});

test('a simple rule uses the range for its size of seller', () => {
  const table = [[1], [2], [3]];
  expect([9.9, 10, 49.9, 50].map((guess) => ruleRange(guess, table)[0])).toEqual(
    [10.9, 22, 101.8, 153].map((n) => expect.closeTo(n, 9)),
  );
});

const flat = Array(3).fill([1, 1, 1, 1, 1, 1, 1]);
const table = { '1': flat, '2': flat };
const data: Products = {
  weeks: ['a', 'b', 'c'],
  levels: LEVELS,
  ratios: { moving_average: table, last_week: table, last_year: table },
  products: [],
};
const product: Product = {
  code: '1',
  name: 'x',
  group: 'g',
  units: [5, 10, 20],
  week: [1, 2],
  price: [2, 2],
  range: [Array(7).fill(10), Array(7).fill(20)],
  points: { moving_average: [4, 9], last_week: [5, 10], last_year: [30, 30] },
};

test('a perfect forecast reaches the best possible profit and its lead is the difference', () => {
  const result = totals(data, [product], 0.5, 0.25);
  expect(result.profit.model).toBe(30);
  expect(result.best).toBe(30);
  expect(orders(data, product, 0, 0.5)).toMatchObject({ model: 10, moving_average: 5, moving_average_as_is: 4 });
  expect(result.profit.last_week_as_is).toBe(15);
  expect(result.lead.last_week_as_is[0]).toBe(15);
  // Ordering 30 sells 10 then 20, and leaves 20 then 10.
  expect(result.profit.last_year_as_is).toBe(30 - 15);
});
