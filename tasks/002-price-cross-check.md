# 002 Check the prices against a second source
Status: DONE 2026-12-30. 2009-2013 FAIL the bar, 2014-2021 pass. Uses 0 tries: it compares prices and spreads and never looks at direction after news.

**Why:** all 2009-2021 prices come from HistData, bid only. The only comparison with Dukascopy so far is January-February 2022. The $0.60 cost is also an assumption for those years.

**Build:** a small Colab notebook that pulls Dukascopy bid and ask for the March and September jobs-report mornings of each year, 2009-2021: 26 mornings, 08:00-10:59 New York, 78 hour-files. The last pull did 326 hours in 104 minutes, so expect about 25 minutes. Keep 1 second between requests and stop if the site answers 429. Do not work around the limit.

**Compare, per year:** 1-minute bid closes against HistData after the clock fix in `track2/src/data.py`, and the spread at 08:29, 08:30, 08:35, 08:45 and 09:30.

**Pass bar, set now:** in every year the best time match is at zero minutes shift, the correlation of 1-minute moves is at least 0.95, and the median price gap is at most $0.50. If a year fails, report it and do not adjust the bar.

## Built, 2026-12-30
`notebooks/xauusd_price_crosscheck.ipynb`, same code as `src/price_crosscheck.py`, 23 tests in `tests/`. Tested on made-up prices first, then run here on the real files, so the notebook is only a backup.
- 25 mornings and 75 files, not 26 and 78: HistData starts on 15 March 2009, after that month's jobs report. 2009 is judged on September alone.
- These mornings never fall in the weeks when Europe and the US disagree on daylight saving, so a pass says nothing about the one-hour clock fix for 2019-2021.

## Result, 2026-12-30
All 75 files downloaded, one at a time. The bar was not changed.

| Year | Best shift, min | Correlation | Median gap, $ | Result |
|---|---|---|---|---|
| 2009 | 0 | 0.838 | 0.28 | FAIL |
| 2010 | 0 | 0.715 | 0.25 | FAIL |
| 2011 | 0 | 0.867 | 0.04 | FAIL |
| 2012 | 0 | 0.903 | 0.09 | FAIL |
| 2013 | 0 | 0.946 | 0.11 | FAIL |
| 2014-2018 | 0 | 0.986 to 0.997 | 0.03 to 0.09 | pass |
| 2019-2021 | 0 | 1.000 | 0.00 | pass, but not independent |

- **The failures are in the 1-minute moves.** The clock and the price level pass in every year. Looked at after the fact: on 5-minute moves the correlation is 0.946 to 0.999 on every failed morning. In 2011-2013 much of the gap comes from one or two minutes around 08:30. In 2009-2010 the two sources differ all morning.
- **One big disagreement:** on 2013-09-06 HistData falls to $1359.25 in the 08:29 minute and Dukascopy stays above $1368. Which one is right is not known. The news rules do not use the 08:29 price as their "before" price.
- **2019-2021 is the same data.** All six mornings match to the cent, so HistData very likely comes from Dukascopy there. The pass does not confirm those prices.
- **For the news rules:** 08:29 to 08:44 the two sources point the same way on 24 of 25 mornings (the other is a $0.18 move). From 08:44 to 09:29 their moves differ by at most $0.34, except $1.08 on 2010-03-05. The rules themselves were not rerun on Dukascopy prices.

### Measured spread, dollars per ounce, 25 jobs mornings
| | 08:29 | 08:30 | 08:35 | 08:45 | 09:30 |
|---|---|---|---|---|---|
| Average | 0.47 | 0.59 | 0.39 | 0.36 | 0.34 |
| Lowest morning | 0.32 | 0.29 | 0.22 | 0.17 | 0.22 |
| Highest morning | 0.72 | 1.42 | 0.89 | 0.92 | 0.56 |

- For a trade from 08:45 to 09:30 the spread is about $0.35, so the assumed $0.60 was too strict by about $0.25. This leaves out commission and slippage, a retail broker can be wider, and CPI and Core PCE mornings were not measured.
- **B1 (fade)** breaks even at $0.21, so it still loses on average. But its label RULED OUT needed the $0.60: at the measured cost it reads NOT PROVEN. It still fails the pass bar.
- A1 and C1 lose before any cost, so nothing changes for them.

### For task 003
HAR uses 5-minute moves, which agree much better than 1-minute moves. 2009-2010 are the weakest years, so report them separately.
