import { expect, test } from 'vitest';
import { leadWords, pounds, rivalSentence, sentence, spread } from './words';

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

test('half a pound lost is not written as a pound earned', () => {
  expect(pounds(-0.5)).toBe('−£1');
  expect(pounds(-0.49)).toBe('£0');
  expect(pounds(-1.5)).toBe('−£2');
  expect(pounds(0.5)).toBe('£1');
});
