/** The order plan of one week, for every product forecast in it. Copyright (c) 2026 Mohammed Aflah. MIT Licence. */
import { orders, profit, targetLevel } from './stock';
import type { Product, Products } from './types';

export interface Line {
  product: Product;
  price: number;
  low: number;
  middle: number;
  high: number;
  order: number;
  sold: number;
  profit: number;
}

export function planWeek(data: Products, week: number, margin: number, leftover: number): Line[] {
  const level = targetLevel(margin, leftover);
  return data.products.flatMap((product) => {
    const at = product.week.indexOf(week);
    if (at < 0) return [];
    const [order, sold, price] = [orders(data, product, at, level).model, product.units[week], product.price[at]];
    const [low, middle, high] = [1, 3, 5].map((i) => product.range[at][i]);
    return { product, price, low, middle, high, order, sold, profit: profit(order, sold, price, margin, leftover) };
  });
}

export const SORTS = {
  order: ['Largest order', (a: Line, b: Line) => b.order - a.order],
  left: ['Most left over', (a: Line, b: Line) => b.order - b.sold - (a.order - a.sold)],
  missed: ['Most missed sales', (a: Line, b: Line) => b.sold - b.order - (a.sold - a.order)],
  profit: ['Highest profit', (a: Line, b: Line) => b.profit - a.profit],
  code: ['Product code', (a: Line, b: Line) => a.product.code.localeCompare(b.product.code)],
} as const;

const quote = (value: string | number) => `"${String(value).replaceAll('"', '""')}"`;

/** The plan as a file for a spreadsheet. */
export function planText(lines: Line[], week: string): string {
  const head = 'Week of,Code,Product,Group,Price,Forecast low,Forecast middle,Forecast high,Order,Sold,Profit';
  const rows = lines.map(({ product, price, low, middle, high, order, sold, profit }) =>
    [
      week,
      quote(product.code),
      quote(product.name),
      quote(product.group),
      price.toFixed(2),
      ...[low, middle, high].map(Math.round),
      order,
      sold,
      profit.toFixed(2),
    ].join(','),
  );
  return [head, ...rows].join('\r\n') + '\r\n';
}
