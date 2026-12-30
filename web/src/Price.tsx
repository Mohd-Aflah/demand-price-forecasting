/** What price changes can and cannot tell us. Copyright (c) 2026 Mohammed Aflah. MIT Licence. */
import { Head } from './Head';
import { RangeBar } from './Parts';
import type { PriceStudy, Steps } from './types';
import { count, percent, spread } from './words';

const signed = (value: number) => `${value < 0 ? '−' : '+'}${percent(Math.abs(value))}`;

export function Price({ study }: { study: PriceStudy }) {
  return (
    <div data-view="price" className="stack">
      <Head title="Price">
        Whether a different price would sell more. The study looks at products whose usual price changed once and then
        held.
      </Head>
      <section className="panel stack">
        <h2>
          {study.can_advise
            ? 'Sales moved in one direction after ordinary price rises, but this is still not proof of cause.'
            : 'This data cannot say, so there is no price advice here.'}
        </h2>
        <p>
          Compare average price with units sold and a 1% higher price goes with{' '}
          {Math.abs(study.naive_slope[0]).toFixed(1)}% fewer sales. That is not the effect of the price. The shop gave
          large orders a lower price, so big weeks look cheap even when the price list never moved.
        </p>
        <p>
          The table uses only products whose usual price changed once and then held. Sales are compared with the rest of
          the shop, so the Christmas rush does not count as a price effect.
        </p>
      </section>
      <section className="panel stack">
        <h2>What happened after a price change</h2>
        <div className="scroll">
          <table className="fold changes">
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
        <p className="quiet small">
          Ordinary means under 20%. Clearance means the price fell by more than half. Sales jumped after clearance cuts,
          but the shop chose when to clear a product and may have promoted it too. This is a pattern, not proof that
          price caused it. Ordinary price cuts were too rare to study. Small print shows 95% ranges from drawing
          products again. The bars for ordinary rises show the same ranges on a scale from −50% to +50%, with a line at
          zero.
        </p>
      </section>
    </div>
  );
}

function Row({ name, weeks, steps }: { name: string; weeks: number; steps: Steps }) {
  return (
    <tr>
      <th scope="row">{name}</th>
      <td data-label="Weeks compared">{weeks} each side</td>
      <td data-label="Products">{count(steps.products)}</td>
      {steps.enough ? (
        <>
          <td data-label="Typical price change">{signed(steps.price_change)}</td>
          <td data-label="Sales afterwards">
            {signed(steps.sales_change[0])} <small>{spread(steps.sales_change, signed)}</small>
            {name === 'Ordinary rise' && <RangeBar value={steps.sales_change} scale={[-0.5, 0.5]} zero />}
          </td>
          <td data-label="Sales trend before">
            {signed(steps.trend_before[0])} <small>{spread(steps.trend_before, signed)}</small>
          </td>
        </>
      ) : (
        <td colSpan={3}>Too few to say</td>
      )}
    </tr>
  );
}
