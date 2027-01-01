import { expect, test } from 'vitest';
import { count, day, leadWords, percent, pounds, price, rivalSentence, sentence, spread, verdictWord } from './words';

test('a lead is only claimed when its whole range is on one side of zero', () => {
  expect(leadWords([500, 20, 980])).toBe('£500 more');
  expect(leadWords([-500, -980, -20])).toBe('£500 less');
  expect(leadWords([500, -20, 1020])).toBe('No clear difference');
  expect(rivalSentence([500, 20, 980])).toBe(
    'The model would have earned £500 more than the best simple rule (likely £20 to £980).',
  );
  expect(rivalSentence([500, -20, 1020])).toMatch(/^No clear difference/);
});

test('money and names are readable', () => {
  expect(pounds(-1234.4)).toBe('−£1,234');
  expect(pounds(-0.2)).toBe('£0');
  expect(spread([1, -5, 7], pounds)).toBe('−£5 to £7');
  expect(sentence('LUNCH BAG RED')).toBe('Lunch bag red');
});

test('a range that only touches zero claims nothing, and a loss is called a loss', () => {
  expect(leadWords([500, 0, 1000])).toBe('No clear difference');
  expect(leadWords([-500, -1000, 0])).toBe('No clear difference');
  expect(rivalSentence([500, 0, 1000])).toMatch(/^No clear difference/);
  expect(rivalSentence([-500, -980, -20])).toBe(
    'The model would have earned £500 less than the best simple rule (likely −£980 to −£20).',
  );
});

test('numbers and dates are written the British way', () => {
  expect(count(29776)).toBe('29,776');
  expect(price(2.5)).toBe('£2.50');
  expect(percent(0.7143)).toBe('71%');
  expect(percent(0.5059, 1)).toBe('50.6%');
  expect(day('2011-06-06')).toBe('6 Jun 2011');
  expect(day('2011-12-25')).toBe('25 Dec 2011');
  expect(verdictWord('no clear difference')).toBe('No clear difference');
});

test('half a pound lost is not written as a pound earned', () => {
  expect(pounds(-0.5)).toBe('−£1');
  expect(pounds(-0.49)).toBe('£0');
  expect(pounds(-1.5)).toBe('−£2');
  expect(pounds(0.5)).toBe('£1');
});
