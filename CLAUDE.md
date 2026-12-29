# XAUUSD models

Research and backtesting of gold (XAUUSD) trading models. Goal: improve on simply holding gold, proven honestly, then run on demo before any real money.

## Status (2026-12-29)
Update this section when something changes. Track 2 code is in `track2/`: read `track2/README.md` first.

- **Track 1, swing: paused.** 32 ML ideas tested, none beat holding gold. Baseline: always long with a 3.0x ATR(20) trailing stop. About the same return as holding gold (9.2% vs 9.6% a year, 2009-2026) with a smaller worst dip (-37% vs -44%).
- **Track 2, intraday news: three rules tested on 2026-12-29, all three ruled out.** Gold reacts to US jobs and CPI news at once, and nothing tradeable is left after 08:45. Details: `track2/results/summary.md`. 3 of 12 tries used on 2009-2021. 2022 onward is still unseen. Do not run the 16-hour bid/ask download for these rules.
- **Volatility model (HAR): next in line.** Not started. Confirm the plan below with the user before the first run. ML stays parked until HAR beats ATR(20).

## Who does what
- Claude leads: picks methods, writes and tests code, checks results, and challenges the plan when there is a better one.
- The user reviews, approves decisions and runs Colab notebooks. Use plain words and short replies, and say what is about to happen before a big step.

## Where work runs
- **Here:** building and testing code, and every backtest that fits the data Claude can reach. Default to here.
- **Colab:** only two jobs. Reading Drive files over 10 MB, which the connector refuses or silently truncates, and downloads running for hours. Hand over a notebook and explain what it does, how long it takes and what can go wrong.
- **Google Drive:** price data and large outputs. Never commit data files to this repo.

## Testing rules: fixed, never relax after seeing results
1. Write the mechanics, thresholds, number of tries and pass bar before looking at results.
2. Every trading rule must beat both always-long over the same window and the same rule on ordinary days at the same clock time.
3. Score trading rules in money after costs, never in accuracy. Enter at ask, exit at bid.
4. Count every variant tried and correct for it. Target a t-score near 3.
5. Bootstrap by event or day, not by minute. Releases in the same minute are one event.
6. Fed decisions stay sealed. Run them once, at the end.
7. A more complex model must beat the simpler one first.
8. If a result looks good, look for the bug first. Report a clean "no" as fully as a win.
9. Back market claims with papers or primary sources.
10. Measure whether the signal exists at the entry time BEFORE writing any rule. That measurement spends no try and can end the whole idea in an afternoon.
11. Measure the costs before they decide the verdict. A verdict that flips on an unmeasured spread is not finished.
12. Several variants of one assumption are one test, not several. Spend one try on the shared assumption first.

## Volatility model: the plan
Proposed. Confirm with the user before the first run.
- Target: next-day realized volatility from 5-minute returns. Second target: the 60 minutes after a release.
- Ladder, each step must beat the one before: ATR(20), then HAR on log volatility, then HAR plus calendar flags known in advance, then LightGBM.
- Rolling refit on past data only. Score with QLIKE and squared error, with a Diebold-Mariano test. Keep the last 2 years sealed until the end.
- If HAR does not beat ATR(20), stop. No deep learning.
- Data: HistData 1-minute bars 2009-2025. Verify the file clock against known release times before using it.

## Data traps already paid for
- Never compare timezone-aware with naive timestamps: it silently matches nothing. Store UTC. Match event times in New York time, because of daylight saving.
- Dukascopy URL months are zero-based (January = 00). XAUUSD prices are divided by 1000. Respect its rate limits.
- When removing duplicates, keep the row that has ticks, not the first row.
- Resample hour by hour, and keep empty minutes visible.
- 5-6 pm New York, weekends and holidays are closed market, not missing data.
- Forward-fill leaks Friday's price into the weekend. `.shift(N)` on trading days is not N calendar days.
- `NaN > x` is False, so mask the last rows of any forward-looking target.
- Purge training rows whose labels reach into the test period.
- HistData gold prices run one hour slow in weeks when Europe and the US disagree on daylight saving, in March 2009 and in 2019-2021 (2022-2025 not checked). On some release days the clock is also a few seconds early. `track2/src/data.py` fixes both.
- The economic calendar holds later revisions, not first-published numbers, before April 2015. Jobs numbers are fixed with a BLS table, old Core PCE is left out.
- Uploading a CSV to Drive can convert it to .xlsx and silently reformat it: percent strings become decimals, month labels become dates. Keep a sha256 with each data file and verify after any round trip.
- "London Strategic Edge" is both this project's name and an outside data vendor. The vendor's prices have holes from October 2024.

## Repo conventions
- Python. Shared code in `src/`, tests in `tests/`, notebooks for Colab in `notebooks/`, written results in `results/`. Code for one track lives in its own folder (`track2/`) with the same folders inside.
- Never delete or edit `track2/results/trials.csv`. It counts how often the data has been looked at.
- Test new logic on small made-up data before real data.
- Never commit API keys, passwords, account balances, personal details or Drive file IDs.
