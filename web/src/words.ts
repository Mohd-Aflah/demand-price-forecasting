/** Names and number formats. Copyright (c) 2026 Mohammed Aflah. MIT Licence. */
import type { Way } from './stock';
import type { Ranged, Verdict } from './types';

export const WAY_NAMES: Record<Way, string> = {
  model: 'Model forecast',
  moving_average: 'Average of 6 weeks, with a safety margin',
  last_week: 'Last week, with a safety margin',
  last_year: 'Same week last year, with a safety margin',
  moving_average_as_is: 'Average of 6 weeks',
  last_week_as_is: 'Same as last week',
  last_year_as_is: 'Same week last year',
};

const whole = new Intl.NumberFormat('en-GB', { maximumFractionDigits: 0 });
const pence = new Intl.NumberFormat('en-GB', { style: 'currency', currency: 'GBP' });

export const count = (value: number) => whole.format(value);
export const price = (value: number) => pence.format(value);
export const percent = (value: number, digits = 0) => `${(value * 100).toFixed(digits)}%`;

/** Whole pounds with the minus sign in front of the pound sign. */
export function pounds(value: number): string {
  const text = `£${whole.format(Math.abs(value))}`;
  // The sign follows the number as it is written. Half a pound lost is written as 1, and −0.2 as 0.
  return value < 0 && text !== '£0' ? `−${text}` : text;
}

export const day = (iso: string) =>
  new Date(`${iso}T00:00:00Z`).toLocaleDateString('en-GB', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    timeZone: 'UTC',
  });

/** The records are in capitals. This makes them readable without guessing at proper names. */
export const sentence = (name: string) => name.charAt(0) + name.slice(1).toLowerCase();

/** What a lead and its range say, without claiming more than the range allows. */
export function leadWords([middle, low, high]: Ranged): string {
  const size = pounds(Math.abs(middle));
  if (low > 0) return `${size} more`;
  if (high < 0) return `${size} less`;
  return 'No clear difference';
}

/** The same, as a full sentence about the best simple rule. */
export function rivalSentence(lead: Ranged): string {
  const range = `likely ${spread(lead, pounds)}`;
  if (lead[1] <= 0 && lead[2] >= 0) return `No clear difference between the model and the best simple rule (${range}).`;
  return `The model would have earned ${leadWords(lead)} than the best simple rule (${range}).`;
}

const RESULT: Record<Verdict, string> = {
  better: 'Better',
  worse: 'Worse',
  'no clear difference': 'No clear difference',
};
export const verdictWord = (verdict: Verdict) => RESULT[verdict];

export const spread = ([, low, high]: Ranged, format: (value: number) => string) => `${format(low)} to ${format(high)}`;
