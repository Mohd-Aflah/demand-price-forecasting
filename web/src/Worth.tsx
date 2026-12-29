/** What each way of ordering would have earned. Copyright (c) 2026 Mohammed Aflah. MIT Licence. */
import { useMemo, useState } from 'react';
import { totals, WAYS } from './stock';
import type { Product, Products } from './types';
import { count, leadWords, pounds, rivalSentence, sentence, spread, WAY_NAMES } from './words';

const ALL = 'All products';
const ONE = 'one';

interface Props {
  data: Products;
  product: Product;
  margin: number;
  leftover: number;
}

export function Worth({ data, product, margin, leftover }: Props) {
  const [scope, setScope] = useState(ALL);
  const groups = useMemo(
    () => [...new Set(data.products.map((p) => p.group))].sort((a, b) => a.localeCompare(b)),
    [data],
  );
  const chosen = useMemo(() => {
    if (scope === ONE) return [product];
    return scope === ALL ? data.products : data.products.filter((p) => p.group === scope);
  }, [data, product, scope]);
  const result = useMemo(() => totals(data, chosen, margin, leftover), [data, chosen, margin, leftover]);
  const ways = [...WAYS].sort((a, b) => result.profit[b] - result.profit[a]);
  const rival = ways.find((way) => way !== 'model')!;
  const top = Math.max(...WAYS.map((way) => result.profit[way]), 1);

  return (
    <section>
      <h2>What a better forecast is worth</h2>
      <div className="bay">
        <p>
          Simulated profit over the 26 held-out weeks, 6 June to 4 December 2011, at the margin and leftover cost set
          above. Knowing every sale in advance would have earned {pounds(result.best)}.
        </p>
        <label className="scope">
          Count
          <select value={scope} onChange={(event) => setScope(event.target.value)}>
            <option>{ALL}</option>
            <option value={ONE}>Only {sentence(product.name)}</option>
            {groups.map((group) => (
              <option key={group}>{group}</option>
            ))}
          </select>
        </label>
        <p className="finding">{rivalSentence(result.lead[rival])}</p>
        <div className="scroll">
          <table className="worth">
            <thead>
              <tr>
                <th>Way of ordering</th>
                <th>Profit</th>
                <th>Model earns</th>
                <th>Likely range of the difference</th>
              </tr>
            </thead>
            <tbody>
              {ways.map((way) => (
                <tr key={way} className={way === 'model' ? 'ours' : undefined}>
                  <th scope="row">{WAY_NAMES[way]}</th>
                  <td>
                    <span className="bar" style={{ width: `${Math.max(result.profit[way] / top, 0) * 100}%` }} />
                    {pounds(result.profit[way])}
                  </td>
                  <td>{way === 'model' ? '' : leadWords(result.lead[way])}</td>
                  <td className="range">{way === 'model' ? '' : spread(result.lead[way], pounds)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="aside">
          {count(chosen.length)} {chosen.length === 1 ? 'product' : 'products'}. A safety margin orders above or below
          the simple guess, by how far sales ran from it over the last 26 weeks. The range is a 95% range from the
          weekly differences and treats them as independent. If good and bad weeks come in runs, the true range is
          wider.
        </p>
      </div>
    </section>
  );
}
