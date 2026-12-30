# 001 Re-check the news-rules test
Status: DONE 2026-12-30, pass bar met. Used 0 tries. One harmless bug found, listed at the end.

**Why:** the code was written and reviewed in one chat. The user wants Claude Code to check it fresh.

**Do**
1. Read `track2/README.md` and `track2/results/summary.md`. Put the price files and the calendar in `track2/data/` (Drive folder `histdata_small`, unzip the .gz files to .csv; and `xauusd_calendar_2009_2021.csv`, saved as `calendar_2009_2021.csv`). Use the CSV, not the .xlsx beside it.
2. Run the tests and `python src/run.py check`.
3. Work out the three results again with `judge.judge` (cost 0.60, tries 3) and compare with the saved result file. Do not use `run --real`: it writes to the try log.
4. Read all four files in `src/` line by line and try to prove the result wrong. Look hardest at anything that uses a price or number not known at the time of the trade.

**Pass bar:** all tests pass, code hash `49ba228d5910`, data hash `e494b9fe345f`, and every number equals the saved file.

**Do not** edit `track2/src/`, `rules.json` or `trials.csv`: changed code counts as a new try. Do not try new settings. Write bugs down here, with the effect on the verdict, and stop for the user.

## Result, 2026-12-30: the "no" stands
**Pass bar met.** 72 tests pass, code hash `49ba228d5910`, data hash `e494b9fe345f`, all 22 rows equal the saved file exactly.

**Tried to prove it wrong**
- Rebuilt the three rules from the README wording, sharing no code. All 981 release-day trades (411 + 433 + 137) are identical.
- A1 assumes the worst when the order inside a minute is unknown. Dropping those 16 trades still leaves it losing: -0.07 R before cost, -0.29 R after.
- B1 is the close call. Its RULED OUT holds on 8 of 8 random seeds (upper bound -0.008 to -0.012 R). It still rests on the assumed $0.60 cost, which task 002 measures.
- No price or number from after the moment of a trade was found in any trading decision.

**Bug: `fix_clock` in `track2/src/data.py` wrongly moves 16-27 March 2009 by an hour.** The file's clock is right there: the daily break sits at 17:00 as in April 2009, and the Fed announcement of 18 March 2009 shows at 14:17. The 2019-2021 shift is right.
- Effect on the verdicts: none. Those days are in the 20-day warm-up. All three rules give the same trades and the same profit without the wrong shift. Only the ordinary-day average moves, by at most 0.0005 R.
- Not fixed, because changed code counts as a new try. One test case expects the wrong shift (2009-03-20). Fix it before this loader is used for anything new, task 003 included.
