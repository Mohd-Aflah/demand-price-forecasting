# Demand and Price Forecasting: documentation

## Files

| File | Purpose |
|---|---|
| `demand/data.py` | Downloads the data, checks its hash, cleans it and counts what each rule removed |
| `demand/panel.py` | The weekly grid, which products are forecast, and the model's inputs |
| `demand/baselines.py` | The three simple rules and their ranges |
| `demand/model.py` | The scikit-learn model, saving and loading |
| `demand/backtest.py` | Replays the past week by week and scores it |
| `demand/scores.py` | Pinball loss, range checks and the bootstrap |
| `demand/stock.py` | The newsvendor rule and profit. `web/src/stock.ts` is the page's copy |
| `demand/price.py` | The price study |
| `demand/api.py`, `demand/cli.py` | The web service and the command line |
| `web/` | The React page |
| `site/` | Menu, address and chapters of the web page, and `build.mjs`, which writes the documentation pages |
| `docs/PAPER.md` | The research paper: question, method, data, results, limits and references |
| `results/` | Measured results, written by the Measure workflow |

## Data and cleaning

[Online Retail II](https://doi.org/10.24432/C5CG6D) holds every invoice line of a British online gift wholesaler from December 2009 to December 2011. The licence is CC BY 4.0. The file is downloaded, not stored here, and refused unless its SHA-256 is `572e36277c2390fbfde10664750731e0a86f55e33470d91919085f0408e67bfb`.

1,067,371 rows were read and 975,438 kept.

| Rule | Rows removed | Units removed | Why |
|---|---|---|---|
| Repeated days | 22,523 | 166,648 | The two yearly sheets both contain 1 to 9 December 2010 |
| Not a product | 5,992 | 10,635 | Postage, bank charges, gift vouchers, samples, tests and manual entries |
| Stock corrections | 5,938 | -320,580 | No price or a negative quantity without a cancellation number: damage, losses, giveaways |
| Part weeks | 31,931 | 303,971 | The first week lacks its Monday and the last stops on a Friday |
| Cancellation lines | 17,531 | -383,426 | Read separately. They reduce a sale only when made in the same week |
| Sales cancelled the same week | 2,204 | 172,347 | Same customer, product and week. Fully cancelled lines go, others shrink |
| Bulk orders | 5,814 | 2,421,540 | One order for more than 144 units of a product. Treated as a separate trade deal |

- **Returns.** A cancellation reduces a sale only when the same customer cancels in the same week. A later return is ignored, because nobody knew about it on the day of the forecast. Using it would let the future change the past.
- **Bulk orders** were 23% of the units. The limit of 144, a gross, was set before any forecast was scored. The results above also show the scores with bulk orders kept.
- **Empty shelves** cannot be seen. Regular sellers sold nothing in 2,579 of 29,776 forecast weeks. Some of those may be stock-outs, so true demand may be higher than the records.
- A product is forecast only when it sold in at least 20 of the last 26 weeks, judged at the time of each forecast.
- Product names are the most common description over the whole file. They set the group and one model input, whether the item is for Christmas.

## The model

Seven gradient boosted tree models, one for each of the levels 5%, 10%, 25%, 50%, 75%, 90% and 95%. They predict sales relative to the product's last 8 weeks, from recent sales, the same weeks last year, the shop's seasonal change last year, the weeks left to Christmas, price and age. The model is trained again every 4 weeks.

Settings were picked by the lowest pinball loss on 18 weeks, 31 January to 5 June 2011:

| Trees | Leaves | Smallest leaf | Pinball | WAPE |
|---|---|---|---|---|
| 200 | 15 | 100 | 17.51% (16.93% to 18.15%) | 57.8% |
| 100 | 15 | 100 | 17.44% (16.85% to 18.08%) | 57.7% |
| 400 | 15 | 100 | 17.62% (17.04% to 18.26%) | 58.1% |
| 300 | 7 | 100 | 17.48% (16.91% to 18.13%) | 57.6% |
| 200 | 31 | 100 | 17.59% (17.00% to 18.24%) | 58.1% |
| 200 | 15 | 400 | 17.48% (16.89% to 18.13%) | 57.9% |

The choices are nearly equal, so the settings hardly matter. The 6-week average was picked the same way, from these errors on the same weeks: 4 weeks 64.5%, 6 weeks 62.8%, 8 weeks 63.4%, 13 weeks 69.0%, 26 weeks 81.0%.

On the held-out weeks, sales were at or below each level this often. Perfect ranges would match the first row, except that weeks with no sales push the low levels up:

| Level | 5% | 10% | 25% | 50% | 75% | 90% | 95% |
|---|---|---|---|---|---|---|---|
| Measured | 10% | 14% | 26% | 50% | 73% | 89% | 94% |

## No looking ahead

Each forecast receives a cut-off copy of the data that ends with the last finished week. A test replaces every later week with nonsense and checks that no earlier forecast changes by a single digit, for the simple rules and for the trained model. Another test gives the replay a rule that peeks and checks that it is caught.

## Simple rules get a fair chance

Each simple rule is tested as it is and with a safety margin. The margin comes from how far sales ran above or below that rule in the last 26 forecasts, separately for products selling under 10, 10 to 50, and over 50 a week. Without this, the model would look better than it is.

"Better" is used only when the 95% range of the difference is below zero both when drawing weeks and when drawing products.

## From forecast to order

The newsvendor rule: order enough to last in *margin / (margin + leftover cost)* of weeks, and read that point off the forecast range. Profit is the margin on units sold less the leftover cost of units not sold.

| Margin | Leftover cost | Enough in | Model profit | More than 6-week average with safety margin | More than plain 6-week average |
|---|---|---|---|---|---|
| 50% | 20% | 71% | £981,785 | £23,340 (£7,328 to £39,352) | £45,398 (£15,809 to £74,988) |
| 30% | 30% | 50% | £449,141 | £27,031 (£13,481 to £40,581) | £58,665 (£24,493 to £92,838) |
| 60% | 10% | 86% | £1,422,841 | £28,404 (£15,613 to £41,196) | £165,901 (£101,607 to £230,194) |

Ranges come from the 26 weekly differences and treat weeks as independent.

Assumptions: every week stands alone and leftovers are not sold later, orders arrive in time and in any size, a missed sale costs only its margin, and recorded sales are the true demand. The margin and leftover cost are guesses, because the data has no costs.

## Price

Average price and units sold move together strongly: a 1% higher price goes with 1.8% fewer units (1.8 to 1.9, 1,648 products). That cannot be read as a price effect. Large orders got a lower price, so weeks with large orders look cheap even when the price list did not change.

The careful version keeps only products whose usual price for account customers stepped once and then held. Sales are compared with the rest of the shop.

| Change | Weeks | Products | Price | Sales afterwards | Sales trend before |
|---|---|---|---|---|---|
| Ordinary rise, under 20% | 8 each side | 54 | +9% | -9% (-26% to +10%) | +40% (+20% to +71%) |
| Ordinary rise, under 20% | 12 each side | 48 | +9% | +4% (-16% to +26%) | +12% (-2% to +29%) |
| Ordinary rise, under 20% | 16 each side | 39 | +8% | +14% (-9% to +41%) | +7% (-19% to +54%) |
| Ordinary cut, under 20% | 8 each side | 6 | too few | | |
| Ordinary cut, under 20% | 12 each side | 0 | too few | | |
| Ordinary cut, under 20% | 16 each side | 0 | too few | | |
| Clearance cut, over half | 8 each side | 135 | -68% | +695% (+591% to +819%) | +21% (+1% to +44%) |
| Clearance cut, over half | 12 each side | 75 | -67% | +525% (+424% to +652%) | +54% (+19% to +101%) |
| Clearance cut, over half | 16 each side | 55 | -67% | +485% (+391% to +606%) | +34% (+3% to +75%) |

For ordinary rises, every range includes zero, so no advice is given. Clearance cuts came with far higher sales, but the shop chose what to clear and when, and may have promoted it too. This is correlation, not proof of cause. What counts as a clean step was also settled while looking at this same data, so the table describes this shop and does not test a theory.

## Service

```bash
demand prepare && demand train && demand serve
curl http://127.0.0.1:8000/api/forecast -H 'Content-Type: application/json' -d '{"code": "22423", "margin": 0.5, "leftover": 0.2}'
```

`/docs` lists the fields. The answer gives the range, the order, the model version and the data hash. `model/model.json` records the version, settings, data hash and the hash of the model file. The file is refused if its hash or the scikit-learn version differs. The service listens on your own computer only and has no login.

## Results on GitHub

The Measure workflow repeats everything above from the download onwards when the code changes, then saves the files in `results/`. The page is built from those files.

## Support

support@aflah.xyz

Copyright © 2026 Mohammed Aflah
