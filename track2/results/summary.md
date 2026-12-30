# First real run, 2026-12-29: all three rules ruled out

3 of 12 tries used. Rules, costs and the pass line were pushed to this branch before the run (commit `9daca5b`).

## Result
433 US jobs and inflation mornings, 2009-2021, gold, exit at 09:30 New York, $0.60 per ounce assumed cost. R is gold's usual 08:30-09:30 move, about $3.

| | A1 breakout | B1 fade | C1 follow |
|---|---|---|---|
| Trades | 411 | 433 | 137 |
| Average before cost | -0.11 R | +0.08 R | -0.19 R |
| Average after cost | -0.33 R | -0.14 R | -0.41 R |
| 95% range after cost | -0.44 to -0.20 | -0.28 to -0.01 | -0.69 to -0.16 |
| First half / second half, after cost | -0.34 / -0.32 | -0.24 / -0.04 | -0.32 / -0.44 |
| 1 profit after cost | fail | fail | fail |
| 2 both halves | fail | fail | fail |
| 3 not luck | fail | fail | fail |
| 4 beats ordinary days | fail | pass | fail |
| 5 beats holding | fail | pass | fail |
| Highest cost it could pay | none | $0.21 per ounce | none |
| Verdict | RULED OUT | RULED OUT | RULED OUT |

## Why
Gold reacts to the news at once, and then there is nothing left. Link between the surprise and gold's move (rank correlation):

| | Up to 08:45 | 08:45 to 09:30 |
|---|---|---|
| Jobs (139 releases) | -0.56 | -0.01 |
| CPI (140) | -0.26 | -0.08 |
| Core PCE (60) | +0.03 | -0.02 |

Strong data pushes gold down, as expected, so the clock, the prices and the surprises work. The rules fail because the move is over, not because the test is blind.

## How firm is it
- A1 and C1 lose even with zero cost. No better spread data can save them.
- B1 is the closest call. Its verdict depends on the assumed cost: at $0.45 it still loses on average (-0.09 R) but would read NOT PROVEN. It needs a spread under $0.21. Measured later on 25 jobs mornings (`tasks/002-price-cross-check.md`): about $0.35. So B1 still loses on average, but the fair label is NOT PROVEN, not RULED OUT.
- C1 has only 137 trades and would catch a useful edge about 56% of the time. But it did not just miss: it lost before cost.
- Not tested: entries before 08:35, exits after 09:30, auctions, Fed decisions.

## How it was checked
- 72 tests. 60 bugs planted on purpose, all caught.
- A second program, written separately from the text of the rules, gives the same result on all 6,393 real trades.
- Three trades traced by hand from the raw price lines, one from a week where the file's clock is an hour off.
