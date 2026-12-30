# What a better weekly forecast is worth: demand ranges, orders and profit for 1,622 products

Mohammed Aflah, 2026. Technical report, not peer reviewed.

## Abstract

A shop that orders every week needs a range of likely sales and not one number, and it needs to know what a better range is worth. This report compares gradient boosted trees that forecast seven quantiles with three simple rules, on two years of sales of a British online gift wholesaler. Settings were chosen on 18 weeks. The test covers 29,776 one-week-ahead forecasts of 1,622 products over 26 later weeks. The weighted absolute error of the model was 50.6% of units sold, against 52.9% for a 6-week average, the best simple rule. The difference of 2.4 points is clear but small. Each range was turned into an order by the newsvendor rule. In a simulation with a 50% margin and a leftover cost of 20% of the price, the model earned £23,340 more than the 6-week average with a safety margin (95% range £7,328 to £39,352), or 2.4%. About half of the gain over the plain average came from the safety margin and not from the model. The price data were too weak to support any price advice. The methods are standard. The contribution is a fair comparison with uncertainty at every step.

## Introduction

Studies of demand forecasting often stop at an error measure. A shop owner asks something else: how much should I order, and how much more would I earn with the better forecast?

This project answers three questions on public data:

1. Does a learned model beat simple rules one week and four weeks ahead?
2. What is the difference worth in simulated profit, once the simple rules also get a safety margin?
3. Can the same records tell the shop how sales react to price?

The model, the loss and the ordering rule are textbook material. What is different here is the care in the comparison. The simple rules get ranges learned from their own misses. Every forecast sees only the past, and a test proves it by replacing the future with nonsense. Differences carry ranges, and an answer of "cannot tell" is allowed and used.

## Related work

Quantile regression fits a chosen point of a distribution with an asymmetric loss [1]. Gradient boosting builds a predictor from many small trees [2]. The implementation used here comes from scikit-learn [3]. The averaged quantile loss is a proper way to score a range, since the honest forecast gets the best expected score [4].

The M5 competitions compared many methods on retail sales, one for single guesses [5] and one for ranges [6], and boosted trees were among the leading methods. Fildes, Ma and Kolassa review the wider practice of retail forecasting [7]. The use of a scaled error for many series is discussed by Hyndman and Koehler [8]. Ban and Rudin connect data on features directly to the newsvendor order [9]. This project keeps the two steps apart: first the range, then the order.

The dataset was published by Chen [10] and first described in a study of customer groups [11].

## Data

| Item | Value |
|---|---|
| Source | Online Retail II, UCI Machine Learning Repository |
| Licence | CC BY 4.0 |
| Period | December 2009 to December 2011 |
| Rows read | 1,067,371 |
| Rows kept | 975,438 |
| Units kept | 8,237,357 |

The file is downloaded and refused unless its SHA-256 hash matches.

**Cleaning.** Seven rules remove rows, and each reports what it took:

| Rule | Rows | Units |
|---|---|---|
| Days that both yearly sheets contain | 22,523 | 166,648 |
| Not a product, such as postage | 5,992 | 10,635 |
| Stock corrections | 5,938 | -320,580 |
| Part weeks at both ends | 31,931 | 303,971 |
| Cancellation lines | 17,531 | -383,426 |
| Sales cancelled in the same week | 2,204 | 172,347 |
| Bulk orders over 144 units | 5,814 | 2,421,540 |

A cancellation reduces a sale only when it comes in the same week from the same customer. A later return was unknown on the day of the forecast, so it is ignored. Bulk orders are 23% of all units. They are left out of the main test, and a second test keeps them.

**Split by time.**

| Weeks | Use |
|---|---|
| 31 January to 5 June 2011 (18 weeks) | Choosing settings |
| 6 June to 4 December 2011 (26 weeks) | Test |

A product is forecast in a week only if it sold in at least 20 of the 26 weeks before, judged at that time. In 2,579 of the 29,776 test cases the true sales were zero. Some of these may be empty shelves, which the data cannot show.

## Method

**Target.** Let s be the mean of the last 8 weeks plus one unit. The model predicts sales divided by s. Each training row has weight s, so the loss counts units.

**Inputs.** Sales of the last 1, 2, 3 and 4 weeks and means over 4, 13 and 26 weeks, all divided by s; s itself; the spread of the last 13 weeks; the share of active weeks; the same week last year and its neighbours; the seasonal change of the whole shop last year; weeks to Christmas; week of the year; age of the product; price and price against its usual level; and whether the name points to Christmas.

**Model.** One boosted tree model for each level q in 5, 10, 25, 50, 75, 90 and 95 percent. The loss for truth y and forecast f is

```
L_q(y, f) = max( q * (y - f), (q - 1) * (y - f) )
```

The seven predictions are cut at zero and sorted, so a higher level never falls below a lower one. The models are trained again every 4 weeks on all earlier weeks.

**Simple rules.** The mean of the last 6 weeks, the last week, and the same week last year. The length of 6 weeks was itself chosen on the tuning weeks. Each rule also gets a range. For the last 26 forecasts of the rule, the ratio truth / (guess + 1) is collected in three size bands (under 10, 10 to 50, and over 50 units), and its quantiles are applied to the new guess.

**Order.** For a margin m and a leftover cost c per unit, the newsvendor rule orders up to the level

```
q* = m / (m + c)
```

The order is read from the forecast range at q*, with straight lines between the seven levels, and rounded to whole units.

**Simulated profit.** For order o, true sales y and price p:

```
profit = p * ( m * min(o, y) - c * max(o - y, 0) )
```

## Experiments

**Measures.**

- WAPE: the sum of absolute errors divided by the sum of units sold. The middle level is the guess of the model. The simple rules are scored with their plain guess.
- Pinball: the loss above, averaged over the seven levels, as a share of units sold.
- Coverage: how often the truth lies between the 10% and the 90% level.

**Uncertainty.** Whole products are drawn again 2,000 times for the 95% ranges. The word "better" is used only if the range of the difference stays below zero both when products are drawn and when weeks are drawn. The range of a profit difference uses the 26 weekly differences and Student's t.

**Settings.** Six settings were compared on the tuning weeks. Their pinball losses lie between 17.43% and 17.62%, so the choice hardly matters. The setting with 100 trees, 15 leaves, at least 100 rows in a leaf and a learning rate of 0.05 was used.

**Price study.** For products whose usual price stepped once and then held, sales before and after the step are compared with the rest of the shop, with 8, 12 and 16 weeks on each side.

## Results

**One week ahead, 26 test weeks**

| Forecast | WAPE | Pinball | Truth inside the 80% range |
|---|---|---|---|
| Model | 50.6% (49.2 to 51.9) | 15.1% (14.6 to 15.5) | 79.7% (79.2 to 80.1) |
| 6-week average | 52.9% (51.3 to 54.5) | 15.9% (15.5 to 16.3) | 84.7% (84.1 to 85.2) |
| Last week | 63.6% (61.6 to 65.7) | 18.8% (18.3 to 19.3) | 85.3% (84.8 to 85.9) |
| Same week last year | 81.0% (77.7 to 84.2) | 21.6% (21.0 to 22.2) | 85.7% (84.9 to 86.5) |

The model is 2.4 points of WAPE better than the 6-week average (1.2 to 3.6 when weeks are drawn).

![Error against three simple rules, as the site shows it](pictures/accuracy.png)

**Other settings of the test**

| Test | Model WAPE | 6-week average WAPE |
|---|---|---|
| Four weeks ahead, 29,021 forecasts | 54.4% | 57.5% |
| One week ahead with bulk orders, 29,879 forecasts | 57.3% | 63.8% |

The model was better in both, on both measures.

**Product groups.** WAPE was better in five of seven groups. For bags (40.3% against 40.4%) and Christmas products (37.8% against 37.7%) there was no clear difference in WAPE, though the pinball loss was better there too.

**Simulated profit over 26 weeks**

| Margin, leftover cost | Order level | Model | Average with safety margin | Plain average | Model over average with safety margin |
|---|---|---|---|---|---|
| 50%, 20% | 71% | £981,785 | £958,445 | £936,386 | £23,340 (£7,328 to £39,352) |
| 30%, 30% | 50% | £449,141 | £422,110 | £390,476 | £27,031 (£13,481 to £40,581) |
| 60%, 10% | 86% | £1,422,841 | £1,394,437 | £1,256,940 | £28,404 (£15,613 to £41,196) |

In the first case, knowing every sale in advance would have earned £1,582,963.

**Price.** Average price and units move together strongly: a 1% higher price goes with 1.8% fewer units (1.8 to 1.9). This is misleading, because large orders get a lower price. In the careful comparison, ordinary price rises of about 9% were followed by a sales change of +4% (-16% to +26%) for 48 products with 12 weeks on each side. With 8 and 16 weeks the ranges also include zero.

## Discussion

The learned model wins, but not by much. Its error is still about 96% of the error of the plain average (50.6 against 52.9). Weekly sales of a single gift product are mostly noise at this scale, and no input in the data explains it.

The profit table shows why the baseline matters. Against the plain 6-week average the model earns £45,398 more in the first case. A reader could take that as the value of machine learning. But £22,059 of it comes from ordering with a safety margin at all, which needs only a table of past misses. With a high margin and cheap leftovers (the third case) the effect is stronger still: £137,497 of £165,901.

The ranges of the model are well placed: 79.7% inside an 80% range. The simple rules have ranges that are too wide. The lowest levels are too high for every method, because many weeks have no sales at all: sales were at or below the 5% level in 10% of cases.

The price study is a negative result. It was kept because the naive slope, taken alone, looks like a firm answer.

## Limits

- Lost sales are invisible, so true demand may be higher than recorded sales.
- The margin and the leftover cost are guesses, because the data has no costs. Leftovers are not carried into the next week, and every order arrives in time.
- One wholesaler and two years, with one earlier Christmas to learn from.
- The product groups are guessed from words in the names. Seven groups were compared without a correction for several comparisons.
- The profit ranges treat the 26 weeks as independent.
- No deep network and no classical time series model such as exponential smoothing was tested.
- The definition of a clean price step was settled while looking at the same data.

## Ethics and safe use

The records are public, and customers appear as numbers only. The project uses those numbers to match cancellations and to find the usual price, and publishes nothing about single customers.

An order proposal should be checked by someone who knows the shop. The profits are simulated and are no promise. Nothing here is advice to change a price.

## Reproducing this work

With Python 3.12 or newer:

```
pip install -e .
demand prepare
demand tune
demand backtest
demand train
```

The download is 46 MB. The measurement took about 15 minutes on a GitHub computer. The workflow `.github/workflows/measure.yml` repeats everything with pinned package files (`requirements.txt`, checked by hash) and stores the numbers used here in `results/backtest.json`, `results/tuning.json` and `results/cleaning.json`. `results/products.json` holds every forecast. The random seeds are fixed. The trained model itself is not in the repository; `demand train` makes it.

## References

1. R. Koenker, G. Bassett. Regression Quantiles. Econometrica 46(1), 33-50, 1978. https://doi.org/10.2307/1913643
2. J. H. Friedman. Greedy function approximation: A gradient boosting machine. The Annals of Statistics 29(5), 1189-1232, 2001. https://doi.org/10.1214/aos/1013203451
3. F. Pedregosa et al. Scikit-learn: Machine Learning in Python. Journal of Machine Learning Research, 2011. https://arxiv.org/abs/1201.0490
4. T. Gneiting, A. E. Raftery. Strictly Proper Scoring Rules, Prediction, and Estimation. Journal of the American Statistical Association 102(477), 359-378, 2007. https://doi.org/10.1198/016214506000001437
5. S. Makridakis, E. Spiliotis, V. Assimakopoulos. M5 accuracy competition: Results, findings, and conclusions. International Journal of Forecasting 38(4), 1346-1364, 2022. https://doi.org/10.1016/j.ijforecast.2021.11.013
6. S. Makridakis, E. Spiliotis, V. Assimakopoulos, Z. Chen, A. Gaba, I. Tsetlin, R. L. Winkler. The M5 uncertainty competition: Results, findings and conclusions. International Journal of Forecasting 38(4), 1365-1385, 2022. https://doi.org/10.1016/j.ijforecast.2021.10.009
7. R. Fildes, S. Ma, S. Kolassa. Retail forecasting: Research and practice. International Journal of Forecasting 38(4), 1283-1318, 2022. https://doi.org/10.1016/j.ijforecast.2019.06.004
8. R. J. Hyndman, A. B. Koehler. Another look at measures of forecast accuracy. International Journal of Forecasting 22(4), 679-688, 2006. https://doi.org/10.1016/j.ijforecast.2006.03.001
9. G.-Y. Ban, C. Rudin. The Big Data Newsvendor: Practical Insights from Machine Learning. Operations Research 67(1), 90-108, 2019. https://doi.org/10.1287/opre.2018.1757
10. D. Chen. Online Retail II. UCI Machine Learning Repository, 2012. https://doi.org/10.24432/C5CG6D
11. D. Chen, S. L. Sain, K. Guo. Data mining for the online retail industry: A case study of RFM model-based customer segmentation using data mining. Journal of Database Marketing & Customer Strategy Management 19(3), 197-208, 2012. https://doi.org/10.1057/dbm.2012.17
