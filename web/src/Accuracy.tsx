/** Errors, range checks and results by group. Copyright (c) 2026 Mohammed Aflah. MIT Licence. */
import type { Method, Report, Summary } from './types';
import { count, percent, spread, verdictWord } from './words';

const METHODS: [Method, string][] = [
  ['model', 'Model'],
  ['moving_average', 'Average of 6 weeks'],
  ['last_week', 'Same as last week'],
  ['last_year', 'Same week last year'],
];
const one = (value: number) => percent(value, 1);

export function Accuracy({ report }: { report: Report }) {
  const { one_week: test, four_weeks: later, with_bulk: bulk } = report.backtest;
  return (
    <section>
      <h2>How wrong the forecasts were</h2>
      <div className="bay">
        <p>
          {count(test.forecasts)} forecasts of {count(test.products)} products over {test.weeks} weeks that were kept
          aside until the settings were fixed. Error is the total miss as a share of units sold, so lower is better.
        </p>
        <div className="scroll">
          <table>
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
                    {(['wape', 'pinball', 'inside_80', 'inside_90'] as const).map((measure) => (
                      <td key={measure}>
                        {one(score[measure][0])} <small>{spread(score[measure], one)}</small>
                      </td>
                    ))}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <p className="aside">
          Small print shows 95% ranges, from drawing whole products again 2,000 times. A good 80% range holds the truth
          80% of the time.
        </p>

        <h3>By product group</h3>
        <div className="scroll">
          <table>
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
                  <td>{count(group.products)}</td>
                  <td>{one(group.model.wape[0])}</td>
                  <td>{one(group.moving_average.wape[0])}</td>
                  <td>{verdictWord(group.versus.wape.verdict)}</td>
                  <td>{one(group.model.inside_80[0])}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="aside">
          Better or worse means the 95% range of the difference is on one side of zero, both when drawing weeks and when
          drawing products. The data has no categories, so words in the product name decide the group.
        </p>

        <h3>Does the result hold in harder settings?</h3>
        <div className="scroll">
          <table>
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
      </div>
    </section>
  );
}

function Setting({ name, summary }: { name: string; summary: Summary }) {
  return (
    <tr>
      <th scope="row">{name}</th>
      <td>{count(summary.forecasts)}</td>
      <td>{one(summary.scores.model.wape[0])}</td>
      <td>{one(summary.scores.moving_average.wape[0])}</td>
      <td>{verdictWord(summary.versus.moving_average.wape.verdict)}</td>
    </tr>
  );
}
