import { expect, test } from 'vitest';
import { joined, ticks } from './Chart';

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

test('a step of two and a half is used only where it is a whole number', () => {
  expect(ticks(9)).toEqual([0, 5, 10]);
  expect(ticks(90)).toEqual([0, 25, 50, 75, 100]);
});

test('the forecast line breaks where weeks were skipped', () => {
  expect(joined([5, 6, 9, 10, 11])).toEqual([
    [0, 1],
    [2, 3, 4],
  ]);
  expect(joined([])).toEqual([]);
});
