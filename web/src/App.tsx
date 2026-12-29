/** The page. Copyright (c) 2026 Mohammed Aflah. MIT Licence. */
import { useDeferredValue, useEffect, useMemo, useState } from 'react';
import { Accuracy } from './Accuracy';
import { Chart } from './Chart';
import { Controls } from './Controls';
import { Notes } from './Notes';
import { Prices } from './Prices';
import { Shelf } from './Shelf';
import { orders, profit, targetLevel } from './stock';
import type { Report } from './types';
import { count, day, percent, price, sentence } from './words';
import { Worth } from './Worth';

const FIRST_PRODUCT = '22423';

async function getReport(): Promise<Report> {
  const response = await fetch('./report.json');
  if (!response.ok) throw new Error('The results could not be loaded. Run "demand export web/public/report.json".');
  return response.json();
}

export function App() {
  const [report, setReport] = useState<Report>();
  const [problem, setProblem] = useState('');
  useEffect(() => {
    getReport().then(setReport, (error: Error) => setProblem(error.message));
  }, []);
  if (problem) return <p className="notice">{problem}</p>;
  if (!report) return <p className="notice">Loading two years of sales</p>;
  return <Rack report={report} />;
}

/** Never claims more than the measured verdicts. */
function headline({ backtest }: Report): string {
  const { scores, versus } = backtest.one_week;
  const { wape, pinball } = versus.moving_average;
  const wins = [wape, pinball].filter((measure) => measure.verdict === 'better').length;
  const result = ['did not beat', 'beat, on one of two measures,', 'beat'][wins];
  const [mine, simple] = [scores.model, scores.moving_average].map((score) => percent(score.wape[0], 1));
  return `The model ${result} a simple six-week average: its misses add up to ${mine} of units sold, against ${simple}.`;
}

function Rack({ report }: { report: Report }) {
  const { products: data, backtest } = report;
  const [code, setCode] = useState(FIRST_PRODUCT);
  const [margin, setMargin] = useState(0.5);
  const [leftover, setLeftover] = useState(0.2);
  const [picked, setPicked] = useState(Infinity);
  const slow = { margin: useDeferredValue(margin), leftover: useDeferredValue(leftover) };

  const product = useMemo(() => data.products.find((p) => p.code === code) ?? data.products[0], [data, code]);
  const level = targetLevel(margin, leftover);
  const ordered = useMemo(
    () => product.week.map((_, at) => orders(data, product, at, level).model),
    [data, product, level],
  );
  const at = Math.min(picked, product.week.length - 1);
  const week = product.week[at];
  const sold = product.units[week];
  const { one_week: test } = backtest;

  return (
    <>
      <header>
        <h1>How much should the shop order?</h1>
        <p>
          Two years of real sales from a British gift wholesaler. Each week, a model forecast the next week for{' '}
          {count(test.products)} products using only earlier sales. Choose a product and your costs to see the order it
          suggests and what really sold. {headline(report)}
        </p>
      </header>
      <main>
        <section>
          <h2>Next week&rsquo;s order</h2>
          <div className="bay">
            <Controls
              products={data.products}
              product={product}
              choose={setCode}
              margin={margin}
              setMargin={setMargin}
              leftover={leftover}
              setLeftover={setLeftover}
            />
            <div className="ticket">
              <div>
                <strong>{sentence(product.name)}</strong>
                <span>
                  Code {product.code}, {product.group.toLowerCase()}
                </span>
              </div>
              <b>{price(product.price[at])}</b>
            </div>
            <Chart data={data} product={product} ordered={ordered} at={at} pick={setPicked} />
            <Shelf
              week={day(data.weeks[week])}
              ordered={ordered[at]}
              sold={sold}
              earned={profit(ordered[at], sold, product.price[at], margin, leftover)}
            />
            <p className="rule">
              With a margin of {percent(margin)} and a leftover cost of {percent(leftover)}, the shop should have enough
              in {percent(level)} of weeks. The order is read off the forecast range at that point.
            </p>
          </div>
        </section>
        <Worth data={data} product={product} margin={slow.margin} leftover={slow.leftover} />
        <Accuracy report={report} />
        <Prices study={backtest.price} />
        <Notes report={report} />
      </main>
      <footer>
        © 2026 Mohammed Aflah. Questions: <a href="mailto:support@aflah.xyz">support@aflah.xyz</a>.{' '}
        <a href="https://github.com/Mohd-Aflah/demand-price-forecasting">Code on GitHub</a>. Sales data:{' '}
        <a href="https://doi.org/10.24432/C5CG6D">Online Retail II</a> by Daqing Chen, CC BY 4.0, changed as described
        above.
      </footer>
    </>
  );
}
