# XAUUSD models

Research and backtesting of gold (XAUUSD) trading models. Goal: improve on simply holding gold, proven honestly, then run on demo before any real money.

## Status (2026-12-30)
Update this section when something changes. Track 2 code is in `track2/`: read `track2/README.md` first.

- **Track 1, swing: paused.** 32 ML ideas tested, none beat holding gold. Baseline: always long with a 3.0x ATR(20) trailing stop. About the same return as holding gold (9.2% vs 9.6% a year, 2009-2026) with a smaller worst dip (-37% vs -44%).
- **Track 2, intraday news: closed.** Three rules tested on 2026-12-29, none passed. A1 and C1 are ruled out. B1 loses at the measured spread (about $0.35, it needs $0.21), but its fair label is "not proven". US jobs and CPI surprises move gold at once, and after 08:45 New York they no longer predict its direction. Details: `track2/results/summary.md`. 3 of 12 tries used on 2009-2021, 9 left. 2022 onward is still unseen. Do not run the 16-hour bid/ask download for these rules.
- **Next job: not decided.** The user has a new idea to bring first. The volatility model (HAR) is drafted in `tasks/003-volatility-model.md` and waits for a yes. ML stays parked until HAR beats ATR(20).
- **Open tasks:** `tasks/README.md`. 001 is done: the news result stands, with one harmless clock bug. 002 is done: prices agree with Dukascopy from 2014, but 2009-2013 fail the bar on 1-minute moves.

## Who does what
- Claude leads: picks methods, writes and tests code, checks results, and challenges the plan when there is a better one.
- The user reviews, approves decisions and runs Colab notebooks. Use plain words and short replies, and say what is about to happen before a big step.

## Where work runs
- **Chat (claude.ai project):** decisions, research, papers and planning with the user. A decision arrives here as a short file in `tasks/`: what to build, the pass bar, the number of tries. Only build tasks marked READY.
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
10. Before building a rule, check that its signal still says something about price after the entry time. Fix the entry time first. This check looks at direction, so on its own it counts as a try, and an entry time picked from it must be tested on other data.
11. Measure the costs before they decide the verdict. A verdict that flips on an unmeasured spread is not finished.
12. If several rules rest on one assumption, test that assumption first. Every variant still counts as a try.

## Volatility model
Plan, tries and pass bar: `tasks/003-volatility-model.md`. Draft, needs the user's yes before the first run.

## Data traps already paid for
- Never compare timezone-aware with naive timestamps: it silently matches nothing. Store UTC. Match event times in New York time, because of daylight saving.
- Dukascopy URL months are zero-based (January = 00). XAUUSD prices are divided by 1000. Respect its rate limits.
- When removing duplicates, keep the row that has ticks, not the first row.
- Resample hour by hour, and keep empty minutes visible.
- 5-6 pm New York, weekends and holidays are closed market, not missing data.
- Forward-fill leaks Friday's price into the weekend. `.shift(N)` on trading days is not N calendar days.
- `NaN > x` is False, so mask the last rows of any forward-looking target.
- Purge training rows whose labels reach into the test period.
- HistData gold prices run one hour slow in weeks when Europe and the US disagree on daylight saving, in 2019-2021 (2022-2025 not checked). On some release days the clock is also a few seconds early. `track2/src/data.py` handles both, but it also shifts 16-27 March 2009, which is wrong: see `tasks/001-recheck-news-rules.md`. Harmless for the news rules, fix it before any new use.
- HistData 1-minute moves in 2009-2013 do not match Dukascopy well (correlation 0.72 to 0.95), 5-minute moves do much better. In 2019-2021 the two are identical on every morning checked, so Dukascopy is not a second source there.
- The economic calendar holds later revisions, not first-published numbers, before April 2015. Jobs numbers are fixed with a BLS table, old Core PCE is left out.
- Opening a CSV in Excel and saving it as .xlsx changes the values: percent strings become decimals, month labels become dates. Upload the CSV itself, and keep a sha256 with each data file.
- "London Strategic Edge" is both this project's name and an outside data vendor. The vendor's prices have holes from October 2024.

## Repo conventions
- Python. Shared code in `src/`, tests in `tests/`, notebooks for Colab in `notebooks/`, written results in `results/`. Code for one track lives in its own folder (`track2/`) with the same folders inside.
- Never delete or edit `track2/results/trials.csv`. It counts how often the data has been looked at.
- Test new logic on small made-up data before real data.
- Never commit API keys, passwords, account balances, personal details or Drive file IDs.
