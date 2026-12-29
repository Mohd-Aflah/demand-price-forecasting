import { expect, test } from 'vitest';
import { joined, ticks } from './Chart';
import { cartonSize } from './Shelf';

test('axis steps are whole round numbers that cover the tallest value', () => {
  expect(ticks(37)).toEqual([0, 10, 20, 30, 40]);
  expect(ticks(1)).toEqual([0, 1]);
  for (const top of [3, 7, 99, 101, 760, 1234]) {
    const steps = ticks(top);
    expect(steps[steps.length - 1]).toBeGreaterThanOrEqual(top);
    expect(steps.every(Number.isInteger)).toBe(true);
    expect(steps.length).toBeLessThanOrEqual(6);
  }
});

test('the forecast line breaks where weeks were skipped', () => {
  expect(joined([5, 6, 9, 10, 11])).toEqual([
    [0, 1],
    [2, 3, 4],
  ]);
  expect(joined([])).toEqual([]);
});

test('a shelf never needs more than 36 cartons', () => {
  expect(cartonSize(36)).toBe(1);
  expect(cartonSize(37)).toBe(2);
  expect(cartonSize(5000) * 36).toBeGreaterThanOrEqual(5000);
});
