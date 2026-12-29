/**
 * The same sums as demand/stock.py, so the page can answer without a server.
 * stock.cases.json holds worked examples made by the Python version. Copyright (c) 2026 Mohammed Aflah. MIT.
 */
import type { Product, Products, Ranged, Rule } from './types';

const BANDS = [10, 50];

/** How often stock should last: the margin as a share of margin plus leftover cost. */
export function targetLevel(margin: number, leftover: number): number {
  if (margin <= 0 || leftover <= 0) throw new RangeError('Margin and leftover cost must both be above zero');
  return margin / (margin + leftover);
}

/** Read a forecast range at a level, joining known points with straight lines, and round to whole units. */
export function stockAt(range: number[], levels: number[], level: number): number {
  const wanted = Math.min(Math.max(level, levels[0]), levels[levels.length - 1]);
  const high = levels.findIndex((l) => l >= wanted);
  const low = Math.max(high - 1, 0);
  const step = high === low ? 0 : (wanted - levels[low]) / (levels[high] - levels[low]);
  return Math.floor(range[low] + (range[high] - range[low]) * step + 0.5);
}

export function profit(stock: number, sold: number, price: number, margin: number, leftover: number): number {
  return price * (margin * Math.min(stock, sold) - leftover * Math.max(stock - sold, 0));
}

/** A simple rule's guess, stretched by how far sales usually ran above or below it. */
export function ruleRange(guess: number, ratios: number[][]): number[] {
  const band = BANDS.filter((edge) => guess >= edge).length;
  return ratios[band].map((ratio) => (guess + 1) * ratio);
}

export type Way = 'model' | Rule | `${Rule}_as_is`;
export const RULES: Rule[] = ['moving_average', 'last_week', 'last_year'];
export const WAYS: Way[] = ['model', ...RULES, ...RULES.map((rule) => `${rule}_as_is` as const)];

/** What each way of ordering would put on the shelf for one product in one held-out week. */
export function orders(data: Products, product: Product, at: number, level: number): Record<Way, number> {
  const week = String(product.week[at]);
  const order = { model: stockAt(product.range[at], data.levels, level) } as Record<Way, number>;
  for (const rule of RULES) {
    const guess = product.points[rule][at];
    order[rule] = stockAt(ruleRange(guess, data.ratios[rule][week]), data.levels, level);
    order[`${rule}_as_is`] = Math.floor(guess + 0.5);
  }
  return order;
}

export interface Totals {
  profit: Record<Way, number>;
  lead: Record<Way, Ranged>;
  best: number;
}

/** Profit from every way of ordering over the products and held-out weeks given, and the model's lead on each. */
export function totals(data: Products, products: Product[], margin: number, leftover: number): Totals {
  const level = targetLevel(margin, leftover);
  const weekly = Object.fromEntries(WAYS.map((way) => [way, new Map<number, number>()]));
  let best = 0;
  for (const product of products) {
    product.week.forEach((week, at) => {
      const sold = product.units[week];
      const price = product.price[at];
      best += price * margin * sold;
      const order = orders(data, product, at, level);
      for (const way of WAYS) {
        const earned = profit(order[way], sold, price, margin, leftover);
        weekly[way].set(week, (weekly[way].get(week) ?? 0) + earned);
      }
    });
  }
  const sums = (way: Way) => [...weekly[way].values()];
  const mine = sums('model');
  return {
    best,
    profit: Object.fromEntries(WAYS.map((way) => [way, add(sums(way))])) as Record<Way, number>,
    lead: Object.fromEntries(
      WAYS.map((way) => [way, totalWithRange(sums(way).map((other, i) => mine[i] - other))]),
    ) as Record<Way, Ranged>,
  };
}

const add = (values: number[]) => values.reduce((sum, value) => sum + value, 0);

/** Student's t for a 95% range, by degrees of freedom from 1 to 30. */
const T95 = [
  12.7062047362, 4.3026527299, 3.1824463053, 2.7764451052, 2.5705818366, 2.4469118511, 2.3646242516, 2.3060041352,
  2.2621571629, 2.228138852, 2.2009851601, 2.1788128297, 2.1603686565, 2.1447866879, 2.1314495456, 2.1199052992,
  2.1098155778, 2.1009220402, 2.0930240544, 2.0859634473, 2.0796138447, 2.0738730679, 2.0686576104, 2.0638985616,
  2.0595385528, 2.0555294386, 2.0518305165, 2.0484071418, 2.0452296421, 2.0422724563,
];

/** The sum over weeks and its 95% range, treating the weeks as a sample. One week alone has no range. */
export function totalWithRange(weekly: number[]): Ranged {
  const n = weekly.length;
  const total = add(weekly);
  if (n < 2) return [total, -Infinity, Infinity];
  const variance = add(weekly.map((value) => (value - total / n) ** 2)) / (n - 1);
  const spread = T95[Math.min(n - 1, T95.length) - 1] * Math.sqrt(variance * n);
  return [total, total - spread, total + spread];
}
