import { readFileSync } from 'node:fs';
import { expect, test } from 'vitest';
import { planText, planWeek } from './week';
import type { Products } from './types';

const read = (name: string) => JSON.parse(readFileSync(`../results/${name}.json`, 'utf8'));
const data: Products = read('products');

test('the plans of all weeks add up to the forecasts and the profit measured in Python', () => {
  const { forecasts, profit } = read('backtest').one_week;
  const weeks = [...new Set(data.products.flatMap((product) => product.week))];
  const lines = weeks.flatMap((week) => planWeek(data, week, profit[0].margin, profit[0].leftover));
  expect(lines.length).toBe(forecasts);
  expect(lines.reduce((sum, line) => sum + line.profit, 0)).toBeCloseTo(profit[0].profit.model, 2);
});

test('the file has one line for each product and keeps names with commas and quotes whole', () => {
  const [line] = planWeek(data, data.products[0].week[0], 0.5, 0.2);
  const text = planText([{ ...line, product: { ...line.product, name: 'BOX, 12" WIDE' } }], '2011-06-06');
  expect(text.split('\r\n')).toHaveLength(3);
  expect(text).toContain('"BOX, 12"" WIDE"');
});
