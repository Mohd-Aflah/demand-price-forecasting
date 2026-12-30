/** Errors, range checks and results by group. Copyright (c) 2026 Mohammed Aflah. MIT Licence. */
import { Head } from './Head';
import { Fact, RangeBar } from './Parts';
import type { Method, Ranged, Report, Summary } from './types';
import { count, percent, spread, verdictWord } from './words';

const METHODS: [Method, string][] = [
  ['model', 'Model'],
  ['moving_average', 'Average of 6 weeks'],
  ['last_week', 'Same as last week'],
  ['last_year', 'Same week last year'],
];
const MEASURES = {
  wape: 'Error (WAPE)',
  pinball: 'Range error (pinball)',
  inside_80: '80% range held the truth',
  inside_90: '90% range held the truth',
};
const one = (value: number) => percent(value, 1);

/** Never claims more than the measured verdicts. */
function headline(test: Summary): string {
  const { wape, pinball } = test.versus.moving_average;
  const wins = [wape, pinball].filter((measure) => measure.verdict === 'better').length;
  return `The model ${['did not beat', 'beat, on one of two measures,', 'beat'][wins]} the best simple rule.`;
}

/** The size of the gain, with its range, so that a small one is not taken for a large one. */
function differenceSentence([middle, low, high]: Ranged): string {
  const points = (value: number) => (Math.abs(value) * 100).toFixed(1);
  if (high >= 0) return 'The difference in error could be zero.';
  return `The gain is small: its error is ${points(middle)} points lower than the 6-week average (likely ${points(high)} to ${points(low)}).`;
}

export function Accuracy({ report }: { report: Report }) {
  const { one_week: test, four_weeks: later, with_bulk: bulk } = report.backtest;
  return (
    <div data-view="accuracy" className="stack">
      <Head title="Accuracy">
        {count(test.forecasts)} forecasts of {count(test.products)} products over {test.weeks} weeks that were kept
        aside until the settings were fixed. Error is the total miss as a share of units sold, so lower is better.
      </Head>
      <dl className="panel facts">
        <Fact name="Error of the model" value={one(test.scores.model.wape[0])} small="of units sold" />
        <Fact name="Error of a 6-week average" value={one(test.scores.moving_average.wape[0])} small="of units sold" />
        <Fact name="80% range held the truth" value={one(test.scores.model.inside_80[0])} small="of forecasts" />
        <Fact name="90% range held the truth" value={one(test.scores.model.inside_90[0])} small="of forecasts" />
      </dl>
      <section className="panel stack">
        <h2>{headline(test)}</h2>
        <p>
          {differenceSentence(test.versus.moving_average.wape.by_week)} Misses still add up to about half of the units
          sold, so weekly demand for a single product stays hard to forecast.
        </p>
        <div className="scroll">
          <table className="fold scores">
            <thead>
              <tr>
                <th>Forecast</th>
                <th>Error (WAPE)</th>
                <th>Range error (pinball)</th>
                <th>80% range held the truth</th>
                <th>90% range held the truth</th>
              </tr>
            </thead>
            <tbody>
              {METHODS.map(([method, name]) => {
                const score = test.scores[method];
                return (
                  <tr key={method} className={method === 'model' ? 'ours' : undefined}>
                    <th scope="row">{name}</th>
                    {(Object.keys(MEASURES) as (keyof typeof MEASURES)[]).map((measure) => (
                      <td key={measure} data-label={MEASURES[measure]}>
                        {one(score[measure][0])} <small>{spread(score[measure], one)}</small>
                        {measure === 'wape' && <RangeBar value={score.wape} scale={[0, 1]} />}
                      </td>
                    ))}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <p className="quiet small">
          Small print shows 95% ranges, from drawing whole products again 2,000 times. A good 80% range holds the truth
          80% of the time. The bars show the error on a scale from 0 to 100%.
        </p>
      </section>
      <section className="panel stack">
        <h2>Are the ranges honest?</h2>
        <p>
          Sales should be at or below each level as often as the level says. Weeks with no sales push the low levels up.
        </p>
        <div className="scroll">
          <table className="levels">
            <thead>
              <tr>
                <th>Level</th>
                {report.products.levels.map((level) => (
                  <th key={level} className="num">
                    {percent(level)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              <tr>
                <th scope="row">Measured</th>
                {test.scores.model.at_or_below.map((share, i) => (
                  <td key={i} className="num">
                    {percent(share)}
                  </td>
                ))}
              </tr>
            </tbody>
          </table>
        </div>
      </section>
      <section className="panel stack">
        <h2>By product group</h2>
        <div className="scroll">
          <table className="fold">
            <thead>
              <tr>
                <th>Group</th>
                <th>Products</th>
                <th>Model error</th>
                <th>6-week average error</th>
                <th>Model is</th>
                <th>80% range held the truth</th>
              </tr>
            </thead>
            <tbody>
              {test.groups.map((group) => (
                <tr key={group.group}>
                  <th scope="row">{group.group}</th>
                  <td data-label="Products">{count(group.products)}</td>
                  <td data-label="Model error">{one(group.model.wape[0])}</td>
                  <td data-label="6-week average error">{one(group.moving_average.wape[0])}</td>
                  <td data-label="Model is">{verdictWord(group.versus.wape.verdict)}</td>
                  <td data-label="80% range held the truth">{one(group.model.inside_80[0])}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="quiet small">
          Better or worse means the 95% range of the difference is on one side of zero, both when drawing weeks and when
          drawing products. The data has no categories, so words in the product name decide the group.
        </p>
      </section>
      <section className="panel stack">
        <h2>Does the result hold in harder settings?</h2>
        <div className="scroll">
          <table className="fold">
            <thead>
              <tr>
                <th>Setting</th>
                <th>Forecasts</th>
                <th>Model error</th>
                <th>6-week average error</th>
                <th>Model is</th>
              </tr>
            </thead>
            <tbody>
              <Setting name="One week ahead" summary={test} />
              <Setting name="Four weeks ahead" summary={later} />
              <Setting name="One week ahead, with bulk orders kept" summary={bulk} />
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}

function Setting({ name, summary }: { name: string; summary: Summary }) {
  return (
    <tr>
      <th scope="row">{name}</th>
      <td data-label="Forecasts">{count(summary.forecasts)}</td>
      <td data-label="Model error">{one(summary.scores.model.wape[0])}</td>
      <td data-label="6-week average error">{one(summary.scores.moving_average.wape[0])}</td>
      <td data-label="Model is">{verdictWord(summary.versus.moving_average.wape.verdict)}</td>
    </tr>
  );
}
