# 002 Check the prices against a second source
Status: READY, needs a Colab run by the user. Uses 0 tries: it compares prices and spreads and never looks at direction after news.

**Why:** all 2009-2021 prices come from HistData, bid only. The only comparison with Dukascopy so far is January-February 2022. The $0.60 cost is also an assumption for those years.

**Build:** a small Colab notebook that pulls Dukascopy bid and ask for the March and September jobs-report mornings of each year, 2009-2021: 26 mornings, 08:00-10:59 New York, 78 hour-files. The last pull did 326 hours in 104 minutes, so expect about 25 minutes. Keep 1 second between requests and stop if the site answers 429. Do not work around the limit.

**Compare, per year:** 1-minute bid closes against HistData after the clock fix in `track2/src/data.py`, and the spread at 08:29, 08:30, 08:35, 08:45 and 09:30.

**Pass bar, set now:** in every year the best time match is at zero minutes shift, the correlation of 1-minute moves is at least 0.95, and the median price gap is at most $0.50. If a year fails, report it and do not adjust the bar.
