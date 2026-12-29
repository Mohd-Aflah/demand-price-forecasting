/** What price changes can and cannot tell us. Copyright (c) 2026 Mohammed Aflah. MIT Licence. */
import type { PriceStudy, Steps } from './types';
import { count, percent, spread } from './words';

const signed = (value: number) => `${value < 0 ? '−' : '+'}${percent(Math.abs(value))}`;

export function Prices({ study }: { study: PriceStudy }) {
  return (
    <section>
      <h2>Would a different price sell more?</h2>
      <div className="bay">
        <p className="finding">
          {study.can_advise
            ? 'Sales moved in one direction after ordinary price rises, but this is still not proof of cause.'
            : 'This data cannot say, so there is no price advice here.'}
        </p>
        <p>
          Compare average price with units sold and a 1% higher price goes with{' '}
          {Math.abs(study.naive_slope[0]).toFixed(1)}% fewer sales. That number is a trap. The shop gave large orders a
          lower price, so big weeks look cheap even when the price list never moved.
        </p>
        <p>
          The table uses only products whose usual price changed once and then held. Sales are compared with the rest of
          the shop, so the Christmas rush does not count as a price effect.
        </p>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Price change</th>
                <th>Weeks compared</th>
                <th>Products</th>
                <th>Typical price change</th>
                <th>Sales afterwards</th>
                <th>Sales trend before</th>
              </tr>
            </thead>
            <tbody>
              {study.by_window.map((w) => (
                <Row
                  key={`r${w.weeks_each_side}`}
                  name="Ordinary rise"
                  weeks={w.weeks_each_side}
                  steps={w.ordinary_rises}
                />
              ))}
              {study.by_window.map((w) => (
                <Row
                  key={`c${w.weeks_each_side}`}
                  name="Clearance cut"
                  weeks={w.weeks_each_side}
                  steps={w.clearance_cuts}
                />
              ))}
            </tbody>
          </table>
        </div>
        <p className="aside">
          Ordinary means under 20%. Clearance means the price fell by more than half. Sales jumped after clearance cuts,
          but the shop chose when to clear a product and may have promoted it too. This is a pattern, not proof that
          price caused it. Ordinary price cuts were too rare to study. Small print shows 95% ranges from drawing
          products again.
        </p>
      </div>
    </section>
  );
}

function Row({ name, weeks, steps }: { name: string; weeks: number; steps: Steps }) {
  return (
    <tr>
      <th scope="row">{name}</th>
      <td>{weeks} each side</td>
      <td>{count(steps.products)}</td>
      {steps.enough ? (
        <>
          <td>{signed(steps.price_change)}</td>
          <td>
            {signed(steps.sales_change[0])} <small>{spread(steps.sales_change, signed)}</small>
          </td>
          <td>
            {signed(steps.trend_before[0])} <small>{spread(steps.trend_before, signed)}</small>
          </td>
        </>
      ) : (
        <td colSpan={3}>Too few to say</td>
      )}
    </tr>
  );
}
