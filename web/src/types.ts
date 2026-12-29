/** The shape of report.json. Copyright (c) 2026 Mohammed Aflah. MIT Licence. */

/** A value with its 95% range: middle, low, high. */
export type Ranged = [number, number, number];
export type Rule = 'moving_average' | 'last_week' | 'last_year';
export type Method = 'model' | Rule;
export type Verdict = 'better' | 'worse' | 'no clear difference';

export interface Product {
  code: string;
  name: string;
  group: string;
  /** Units sold in every week of the data. */
  units: number[];
  /** Positions of the held-out weeks in which this product was forecast. The lists below line up with it. */
  week: number[];
  price: number[];
  range: number[][];
  points: Record<Rule, number[]>;
}

export interface Products {
  weeks: string[];
  levels: number[];
  /** For each simple rule and week, how far sales ran above or below it, for small, medium and large sellers. */
  ratios: Record<Rule, Record<string, number[][]>>;
  products: Product[];
}

export interface Score {
  wape: Ranged;
  pinball: Ranged;
  inside_80: Ranged;
  inside_90: Ranged;
  at_or_below: number[];
}

export type Versus = Record<'wape' | 'pinball', { by_week: Ranged; by_product: Ranged; verdict: Verdict }>;

export interface Summary {
  forecasts: number;
  products: number;
  weeks: number;
  zero_weeks: number;
  scores: Record<Method, Score>;
  versus: Record<Rule, Versus>;
  groups: {
    group: string;
    products: number;
    forecasts: number;
    model: Score;
    moving_average: Score;
    versus: Versus;
  }[];
}

export type Steps =
  | { products: number; enough: false }
  | { products: number; enough: true; price_change: number; sales_change: Ranged; trend_before: Ranged };

export interface PriceStudy {
  products: number;
  naive_slope: Ranged;
  by_window: { weeks_each_side: number; ordinary_rises: Steps; ordinary_cuts: Steps; clearance_cuts: Steps }[];
  can_advise: boolean;
}

export interface Report {
  cleaning: {
    rows_read: number;
    rows_kept: number;
    units_kept: number;
    rules: { name: string; why: string; rows: number; units: number }[];
  };
  backtest: { one_week: Summary; four_weeks: Summary; with_bulk: Summary; price: PriceStudy };
  products: Products;
}
