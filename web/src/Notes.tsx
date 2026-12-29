/** Assumptions and the cleaning ledger. Copyright (c) 2026 Mohammed Aflah. MIT Licence. */
import type { Report } from './types';
import { count, percent } from './words';

export function Notes({ report }: { report: Report }) {
  const { cleaning, backtest } = report;
  const { zero_weeks: zero, forecasts } = backtest.one_week;
  const bulk = cleaning.rules.find((rule) => rule.name === 'Bulk orders')!.units;
  return (
    <section>
      <h2>What to know before trusting this</h2>
      <div className="bay">
        <ul className="plain">
          <li>
            Lost sales cannot be seen. If a product ran out, the records show low sales, not the demand that was turned
            away. In {count(zero)} of {count(forecasts)} forecast weeks ({percent(zero / forecasts)}) a regular seller
            sold nothing, and nobody can tell which of those were empty shelves.
          </li>
          <li>
            Bulk orders are left out. They were {percent(bulk / (bulk + cleaning.units_kept))} of the units, but one
            buyer taking hundreds is better arranged with the supplier than kept on a shelf.
          </li>
          <li>
            Each week stands alone. Leftovers cost the share you set and are not sold the next week. Orders arrive in
            time, in any size, and a missed sale costs only its margin.
          </li>
          <li>The margin and leftover cost are your guesses. The data has selling prices, but no costs.</li>
          <li>One wholesaler, two years, one Christmas to learn from. Another shop needs its own test.</li>
        </ul>
        <h3>Every row removed</h3>
        <p>
          {count(cleaning.rows_read)} rows were read and {count(cleaning.rows_kept)} kept.
        </p>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Rule</th>
                <th>Rows removed</th>
                <th>Units removed</th>
                <th>Why</th>
              </tr>
            </thead>
            <tbody>
              {cleaning.rules.map((rule) => (
                <tr key={rule.name}>
                  <th scope="row">{rule.name}</th>
                  <td>{count(rule.rows)}</td>
                  <td>{count(rule.units)}</td>
                  <td className="why">{rule.why}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  );
}
