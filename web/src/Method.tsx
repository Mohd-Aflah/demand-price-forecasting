/** Assumptions and the cleaning ledger. Copyright (c) 2026 Mohammed Aflah. MIT Licence. */
import { Head } from './Head';
import type { Report } from './types';
import { count, percent } from './words';

export function Method({ report }: { report: Report }) {
  const { cleaning, backtest } = report;
  const { zero_weeks: zero, forecasts } = backtest.one_week;
  const bulk = cleaning.rules.find((rule) => rule.name === 'Bulk orders')!.units;
  return (
    <div data-view="method" className="stack">
      <Head title="Method">
        How a forecast becomes an order, what is assumed, and every row that was removed from the data.
      </Head>
      <section className="panel stack">
        <h2>From sales records to an order</h2>
        <ol>
          <li>The sales records are downloaded, checked against a known hash and cleaned.</li>
          <li>
            For each held-out week, the model and three simple rules forecast every regular product from earlier weeks
            only.
          </li>
          <li>
            Each range becomes an order: the higher the margin and the cheaper the leftovers, the more to stock. This is
            known as the newsvendor rule.
          </li>
          <li>
            Orders are compared with what really sold, and the difference in profit is given with its likely range.
          </li>
        </ol>
        <p>
          <a href="./documentation/model/">The model and its tests</a>
        </p>
      </section>
      <section className="panel stack">
        <h2>What to know before using the numbers</h2>
        <ul>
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
        <p>
          Sales data: <a href="https://doi.org/10.24432/C5CG6D">Online Retail II</a> by Daqing Chen, CC BY 4.0, changed
          as described below.
        </p>
      </section>
      <section className="panel stack">
        <h2>Every row removed</h2>
        <p>
          {count(cleaning.rows_read)} rows were read and {count(cleaning.rows_kept)} kept.
        </p>
        <div className="scroll">
          <table className="fold ledger">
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
                  <td data-label="Rows removed">{count(rule.rows)}</td>
                  <td data-label="Units removed">{count(rule.units)}</td>
                  <td data-label="Why">{rule.why}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
