# 002 Check the prices against a second source
Status: BUILT 2026-12-30, not run yet. Uses 0 tries: it compares prices and spreads and never looks at direction after news.

**Why:** all 2009-2021 prices come from HistData, bid only. The only comparison with Dukascopy so far is January-February 2022. The $0.60 cost is also an assumption for those years.

**Build:** a small Colab notebook that pulls Dukascopy bid and ask for the March and September jobs-report mornings of each year, 2009-2021: 26 mornings, 08:00-10:59 New York, 78 hour-files. The last pull did 326 hours in 104 minutes, so expect about 25 minutes. Keep 1 second between requests and stop if the site answers 429. Do not work around the limit.

**Compare, per year:** 1-minute bid closes against HistData after the clock fix in `track2/src/data.py`, and the spread at 08:29, 08:30, 08:35, 08:45 and 09:30.

**Pass bar, set now:** in every year the best time match is at zero minutes shift, the correlation of 1-minute moves is at least 0.95, and the median price gap is at most $0.50. If a year fails, report it and do not adjust the bar.

## Built, 2026-12-30
`notebooks/xauusd_price_crosscheck.ipynb`, same code as `src/price_crosscheck.py`, 23 tests in `tests/`. Tested on made-up prices only: never yet run against the real site.
- 25 mornings and 75 files, not 26 and 78: HistData starts on 15 March 2009, after that month's jobs report. 2009 is judged on September alone.
- These mornings never fall in the weeks when Europe and the US disagree on daylight saving, so a pass says nothing about the one-hour clock fix for 2019-2021.
