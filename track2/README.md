# Track 2 screen: do simple rules make money after US news? (gold, 2009-2021)

Question: when US jobs (NFP) or inflation numbers (CPI, Core PCE) come out at 08:30 New York, can a simple rule trade gold in the hour after and make money?

**Answer, 2026-12-29: no. All three rules below are ruled out.** Gold moves on the news at once and nothing is left after 08:45. Numbers: `results/summary.md`. 3 of 12 tries used.

    python src/run.py check                  # data audit, safe: shows no profit or direction
    python -m pytest -q tests                # tests on made-up prices, safe
    python src/run.py list                   # rules, and how many tries are used
    python src/run.py run A1 B1 C1 --real    # the real test, logged in results/trials.csv

## The three rules, written before any result was seen (2026-12-29)
| Rule | What it does | Days |
|---|---|---|
| A1 breakout | From 08:35, buy a break above the 08:30-08:35 high, or sell a break below the low. Stop at 1 R. Out at 09:30 | All releases |
| B1 fade | At 08:45, trade against the first move. Out at 09:30 | All releases |
| C1 follow | At 08:45, trade with the first move. Out at 09:30 | Only big surprises |

- **R** is the average size of gold's move into 09:30 over the 20 weekdays before.
- **First move:** from the last price before 08:29 to the last price before 08:45.
- **Big surprise:** at least 1 usual surprise away from the forecast. The usual size comes from earlier releases only, and only first-published numbers are used.
- **Costs:** $0.60 per ounce per trade. Stop orders also pay $0.10 slippage each. If the order of events inside one minute is unknown, A1 takes a full loss.

## The five checks. All must hold
1. Makes money after costs.
2. Makes money after costs in both halves (split at 2015-08-28).
3. Not luck: a bootstrap lower bound above zero before cost, at 5% divided by the number of tries.
4. Beats the same rule on ordinary days.
5. Beats simply holding gold over the same minutes.

| Verdict | Meaning |
|---|---|
| STRONG PASS | All five hold, and profit after cost is not luck either |
| WEAK PASS | All five hold, but it is not proven to beat the cost |
| NOT PROVEN | Failed, but a small profit is still possible |
| RULED OUT | Failed, and loses money after cost even with good luck |
| NOT JUDGED | Too few trades |

## What happens in a run
1. The tests run. If one fails, nothing else happens.
2. The try is written to `results/trials.csv`.
3. First question: does a surprise move gold at all, straight away and later? Information only.
4. Each rule trades every release day and every ordinary day, then faces the five checks.

| File | Job |
|---|---|
| `src/data.py` | Loads prices and calendar, fixes the clock, picks the days |
| `src/rules.py` | The three trades |
| `src/judge.py` | The first question, the five checks and the verdict |
| `src/run.py` | Runs it all and counts the tries |

Price files and the calendar are not in this repo. They go in `data/`. The one small table in `reference/` is public BLS data that the code and tests need.

## Changing a rule
Add a NEW entry to `rules.json` (A2, B2 ...). Never edit one that has been run. Write `why` before running. `approved` must say who approved it and when, or the run is refused.

## What stops overfitting
1. Every try is logged before its result is shown. Changed settings, code or data all count as a new try.
2. The pass bar rises with each try.
3. 12 tries in total, then this data is used up.
4. A pass here is only a ticket to the exam: 2022-2026 with real bid/ask, one locked rule set, one run. This code refuses 2022+ data.

## Known limits
- Prices are bid only, so the spread is an assumption.
- C1 has only 137 trades and would catch a useful edge only a little over half the time. In the first run it did not just miss: it lost before cost.
- Medium news such as housing starts is not in the calendar, so a few "ordinary" days are not fully quiet.
