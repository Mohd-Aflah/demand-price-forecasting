/** The page. All views share the product, the week and the costs. Copyright (c) 2026 Mohammed Aflah. MIT Licence. */
import { useDeferredValue, useEffect, useMemo, useState } from 'react';
import { Accuracy } from './Accuracy';
import { Forecast } from './Forecast';
import { Head } from './Head';
import { Method } from './Method';
import { Plan } from './Plan';
import { Price } from './Price';
import type { Report } from './types';
import { Value } from './Value';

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
  if (report) return <Views report={report} />;
  return (
    <>
      <Head title="Demand and price forecasting">Weekly forecasts for a wholesaler, turned into orders.</Head>
      <p className={problem ? 'note bad' : undefined} role="status">
        {problem || 'Loading two years of sales'}
      </p>
    </>
  );
}

function Views({ report }: { report: Report }) {
  const { products: data, backtest } = report;
  const [code, setCode] = useState(FIRST_PRODUCT);
  const [margin, setMargin] = useState(0.5);
  const [leftover, setLeftover] = useState(0.2);
  const [week, setWeek] = useState(() => Math.max(...data.products.flatMap((product) => product.week)));
  const slow = { margin: useDeferredValue(margin), leftover: useDeferredValue(leftover) };
  const product = useMemo(() => data.products.find((p) => p.code === code) ?? data.products[0], [data, code]);
  const costs = { margin, setMargin, leftover, setLeftover };

  return (
    <>
      <Forecast data={data} product={product} choose={setCode} week={week} setWeek={setWeek} {...costs} />
      <Plan
        data={data}
        week={week}
        setWeek={setWeek}
        open={(chosen) => {
          setCode(chosen);
          location.hash = 'forecast';
        }}
        {...costs}
      />
      <Price study={backtest.price} />
      <Accuracy report={report} />
      <Value data={data} product={product} costs={costs} margin={slow.margin} leftover={slow.leftover} />
      <Method report={report} />
    </>
  );
}
