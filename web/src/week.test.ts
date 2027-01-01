import { readFileSync } from 'node:fs';
import { expect, test } from 'vitest';
import { planText, planWeek, SORTS } from './week';
import type { Product, Products } from './types';

const read = (name: string) => JSON.parse(readFileSync(`../results/${name}.json`, 'utf8'));
const data: Products = read('products');

test('the plans of all weeks add up to the forecasts and the profit measured in Python', () => {
  const { forecasts, profit } = read('backtest').one_week;
  const weeks = [...new Set(data.products.flatMap((product) => product.week))];
  const lines = weeks.flatMap((week) => planWeek(data, week, profit[0].margin, profit[0].leftover));
  expect(lines.length).toBe(forecasts);
  expect(lines.reduce((sum, line) => sum + line.profit, 0)).toBeCloseTo(profit[0].profit.model, 2);
});

const one = Array(3).fill(Array(7).fill(1));
const made = (code: string, sold: number, middle: number): Product => ({
  code,
  name: `THING ${code}`,
  group: 'Bags',
  units: [0, sold],
  week: [1],
  price: [2],
  range: [[1, 2.4, 3, middle, 45, 49.5, 50]],
  points: { moving_average: [1], last_week: [1], last_year: [1] },
});
const small: Products = {
  weeks: ['2011-06-06', '2011-06-13'],
  levels: [0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95],
  ratios: { moving_average: { '1': one }, last_week: { '1': one }, last_year: { '1': one } },
  products: [made('B', 30, 10), made('A', 4, 8), made('C', 12, 12), made('D', 40, 38)],
};

test('the plan of a week matches sums done by hand', () => {
  // Margin and leftover cost are equal, so the order is the middle of the range.
  const plan = planWeek(small, 1, 0.5, 0.5);
  expect(plan.map((line) => line.product.code)).toEqual(['B', 'A', 'C', 'D']);
  expect(plan[1]).toMatchObject({ price: 2, low: 2.4, middle: 8, high: 49.5, order: 8, sold: 4, profit: 0 });
  expect(plan.map((line) => line.profit)).toEqual([10, 0, 12, 38]);
  expect(planWeek(small, 0, 0.5, 0.5)).toEqual([]);

  const sorted = (by: keyof typeof SORTS) => [...plan].sort(SORTS[by][1]).map((line) => line.product.code);
  expect(sorted('order')).toEqual(['D', 'C', 'B', 'A']);
  expect(sorted('left')).toEqual(['A', 'C', 'D', 'B']);
  expect(sorted('missed')).toEqual(['B', 'D', 'C', 'A']);
  expect(sorted('profit')).toEqual(['D', 'C', 'B', 'A']);
  expect(sorted('code')).toEqual(['A', 'B', 'C', 'D']);

  expect(planText([plan[1]], '2011-06-13').split('\r\n')[1]).toBe(
    '2011-06-13,"A","THING A","Bags",2.00,2,8,50,8,4,0.00',
  );
});

test('the file has one line for each product and keeps names with commas and quotes whole', () => {
  const [line] = planWeek(data, data.products[0].week[0], 0.5, 0.2);
  const text = planText([{ ...line, product: { ...line.product, name: 'BOX, 12" WIDE' } }], '2011-06-06');
  expect(text.split('\r\n')).toHaveLength(3);
  expect(text).toContain('"BOX, 12"" WIDE"');
});
