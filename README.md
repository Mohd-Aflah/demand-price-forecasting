# Demand and Price Forecasting

How much should a shop order for next week? This forecasts weekly demand for each product as a range, turns the range into an order, and measures what a better forecast is worth on two years of real sales.

![One product: the forecast range, the order and what really sold](docs/pictures/forecast.png)

**Live:** https://forecast.aflah.xyz/ · **Documentation:** https://forecast.aflah.xyz/documentation/ · **Paper:** [docs/PAPER.md](docs/PAPER.md)

| The order for every product in a week | Error against three simple rules | Profit of each way of ordering, dark theme | Documentation in the site |
|---|---|---|---|
| ![The order for every product in a week](docs/pictures/order-plan.png) | ![Error against three simple rules](docs/pictures/accuracy.png) | ![Profit of each way of ordering, dark theme](docs/pictures/value-dark.png) | ![Documentation in the site](docs/pictures/documentation.png) |

## Features

- Forecasts next week's sales for each product as a range, not one number
- Turns the range into an order, from your margin and the cost of leftovers
- Lists the order for every product in a chosen week, next to what really sold, with a CSV download
- Shows what each way of ordering would have earned on weeks the model never saw
- Compares the model with simple rules that also get a safety margin
- Tests that changing future sales never changes an earlier forecast
- Says plainly when the data cannot support an answer, as with prices

## Run it

The [live demo](https://forecast.aflah.xyz/) shows the saved results.

To run it yourself, you need Python 3.12 or newer. The first command downloads 46 MB:

```bash
pip install -e .
demand prepare    # download, check and clean the data
demand train      # train on every week and save the model
demand serve      # forecasts at http://127.0.0.1:8000/docs
```

To repeat the measurements, which took about 15 minutes on a GitHub computer:

```bash
demand tune
demand backtest
```

To open the page, you also need Node.js 22 or newer:

```bash
demand export web/public/report.json
cd web && npm install && npm run dev
```

## Results

29,776 one-week-ahead forecasts of 1,622 products over 26 held-out weeks, 6 June to 4 December 2011. Settings were chosen on 18 earlier weeks. Brackets hold 95% ranges, from drawing whole products again 2,000 times.

| Forecast | Error (WAPE) | Range error (pinball, share of units) | 80% range held the truth |
|---|---|---|---|
| **Model** | 50.6% (49.2% to 51.9%) | 15.1% (14.6% to 15.5%) | 79.7% (79.2% to 80.1%) |
| Average of 6 weeks | 52.9% (51.3% to 54.5%) | 15.9% (15.5% to 16.3%) | 84.7% (84.1% to 85.2%) |
| Same as last week | 63.6% (61.6% to 65.7%) | 18.8% (18.3% to 19.3%) | 85.3% (84.8% to 85.9%) |
| Same week last year | 81.0% (77.7% to 84.2%) | 21.6% (21.0% to 22.2%) | 85.7% (84.9% to 86.5%) |

**The model beat the best simple rule, but by a small amount.** Its error was 2.4 points lower than the 6-week average (1.2 to 3.6, drawing weeks). Misses still add up to about half of the units sold, so weekly demand for a single product stays hard to forecast.

What that is worth, with a 50% margin and a leftover cost of 20% of the price:

| Way of ordering | Simulated profit, 26 weeks | Model earns more by |
|---|---|---|
| Model forecast | £981,785 |  |
| Average of 6 weeks, with a safety margin | £958,445 | £23,340 (£7,328 to £39,352) |
| Average of 6 weeks | £936,386 | £45,398 (£15,809 to £74,988) |
| Last week, with a safety margin | £851,916 | £129,869 (£107,685 to £152,053) |
| Same as last week | £841,716 | £140,068 (£106,957 to £173,179) |
| Same week last year | £716,641 | £265,144 (£226,362 to £303,926) |
| Same week last year, with a safety margin | £695,656 | £286,129 (£246,897 to £325,360) |

Knowing every sale in advance would have earned £1,582,963. Part of the gain comes from ordering with a safety margin at all, not from the model: against the 6-week average with a safety margin, the model earns 2.4% more.

| Product group | Products | Forecasts | Model error | 6-week average error | Model is | 80% range held the truth |
|---|---|---|---|---|---|---|
| Bags | 97 | 2,063 | 40.3% (37.5% to 43.6%) | 40.4% | no clear difference | 81.0% |
| Cards, paper and craft | 198 | 4,090 | 52.6% (49.6% to 55.9%) | 54.7% | better | 79.4% |
| Christmas | 54 | 260 | 37.8% (33.1% to 44.8%) | 37.7% | no clear difference | 77.3% |
| Everything else | 442 | 8,113 | 55.5% (52.8% to 58.7%) | 59.0% | better | 80.1% |
| Home decoration | 382 | 6,873 | 52.6% (49.2% to 56.4%) | 55.5% | better | 79.3% |
| Kitchen and table | 387 | 7,232 | 51.1% (48.9% to 53.5%) | 53.9% | better | 79.5% |
| Lights and candles | 62 | 1,145 | 55.1% (49.9% to 60.3%) | 57.6% | better | 78.5% |

| Setting | Forecasts | Model error | 6-week average error | On WAPE | On pinball |
|---|---|---|---|---|---|
| One week ahead | 29,776 | 50.6% | 52.9% | better | better |
| Four weeks ahead | 29,021 | 54.4% | 57.5% | better | better |
| One week ahead, bulk orders kept | 29,879 | 57.3% | 63.8% | better | better |

**No price advice.** After ordinary price rises of about 9%, sales did not clearly go up or down (48 products, 12 weeks each side: +4% (-16% to +26%)). The details are in the documentation.

## Test it

```bash
pip install -e .[dev]
pytest
cd web && npm install && npm test
```

The page repeats the stock sums in TypeScript. A test checks that both versions give the same profit on all saved forecasts.

## How it works

![Architecture of Demand and Price Forecasting](docs/architecture.svg)

1. The sales records are downloaded, checked against a known hash and cleaned. Every rule reports what it removed.
2. For each held-out week, the model and three simple rules forecast every regular product from earlier weeks only.
3. The newsvendor rule turns each range into an order: the higher the margin and the cheaper the leftovers, the more to stock.
4. Orders are compared with what really sold, and the profit difference is reported with its uncertainty.

## Limits

- Lost sales are not visible. If a product ran out, the data shows low sales, not the demand that was turned away
- Bulk orders of more than 144 units are left out of the main results. They were 23% of all units
- Profit is simulated. The margin and leftover cost are your guesses, and leftovers are not carried into the next week
- One wholesaler, two years, and only one earlier Christmas to learn from. Another shop needs its own test
- For bags and Christmas products the gain depends on the measure. The single forecast (WAPE) is not clearly better than the 6-week average, but the whole range of forecasts (pinball loss) is
- The price study shows patterns, not causes, and is too weak for price advice
- Product groups are guessed from words in the names
- The service has not been tested under load and has no login

## Documentation

| Page | What it answers |
|---|---|
| [Overview](https://forecast.aflah.xyz/documentation/overview/) | What is forecast, how a forecast becomes an order and how both are tested. |
| [Run it](https://forecast.aflah.xyz/documentation/run/) | Prepare the data, train the model and ask the service for a forecast. |
| [Data and cleaning](https://forecast.aflah.xyz/documentation/data/) | Where the sales records come from and every row that was removed. |
| [Model](https://forecast.aflah.xyz/documentation/model/) | The model, its settings, and how the test keeps the future out of the past. |
| [Orders and price](https://forecast.aflah.xyz/documentation/orders/) | How a range becomes an order, and why there is no price advice. |
| [Results](https://forecast.aflah.xyz/documentation/results/) | The measured error, profit and results by product group. |
| [Code and tests](https://forecast.aflah.xyz/documentation/code/) | Where everything is and how to test it. |
| [Limits and licence](https://forecast.aflah.xyz/documentation/limits/) | What the results do not show, whose work is used and under which licence. |
| [Research paper](https://forecast.aflah.xyz/documentation/paper/) | Question, method, data, results, failures and references. |

The pages are built from this file and [docs/DOCUMENTATION.md](docs/DOCUMENTATION.md) by `node site/build.mjs`, and the tests fail when they are out of date.

## Credits

- Typeface [Public Sans](https://github.com/uswds/public-sans), SIL Open Font Licence, and icons from [Phosphor](https://phosphoricons.com), MIT
- [Online Retail II](https://doi.org/10.24432/C5CG6D) by Daqing Chen, UCI Machine Learning Repository, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changed as described in the documentation
- [scikit-learn](https://scikit-learn.org), [pandas](https://pandas.pydata.org), [FastAPI](https://fastapi.tiangolo.com) and [React](https://react.dev)

## Support

Questions or bugs: [support@aflah.xyz](mailto:support@aflah.xyz)

## Licence and copyright

Copyright © 2026 Mohammed Aflah ([aflah.xyz](https://aflah.xyz)). Released under the [MIT Licence](LICENSE). Third-party parts keep their own licences.
