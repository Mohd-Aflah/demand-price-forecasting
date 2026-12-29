import { readFileSync } from 'node:fs';
import { expect, test } from 'vitest';
import { totals, WAYS, type Way } from './stock';
import type { Products, Ranged } from './types';

const read = (name: string) => JSON.parse(readFileSync(`../results/${name}.json`, 'utf8'));

test('the page gets the same profit as Python on every saved forecast', () => {
  const data: Products = read('products');
  const saved: {
    margin: number;
    leftover: number;
    best_possible: number;
    profit: Record<Way, number>;
    model_lead: Record<Way, Ranged>;
  }[] = read('backtest').one_week.profit;
  expect(saved.length).toBe(3);
  for (const { margin, leftover, best_possible, profit, model_lead } of saved) {
    const mine = totals(data, data.products, margin, leftover);
    expect(mine.best).toBeCloseTo(best_possible, 2);
    for (const way of WAYS) {
      expect(mine.profit[way]).toBeCloseTo(profit[way], 2);
      if (way !== 'model') mine.lead[way].forEach((v, i) => expect(v).toBeCloseTo(model_lead[way][i], 2));
    }
  }
});
