# 001 Re-check the news-rules test
Status: READY. Uses 0 tries.

**Why:** the code was written and reviewed in one chat. The user wants Claude Code to check it fresh.

**Do**
1. Read `track2/README.md` and `track2/results/summary.md`. Put the price files and the calendar in `track2/data/` (Drive folder `histdata_small`, unzip the .gz files to .csv; and `xauusd_calendar_2009_2021.csv`, saved as `calendar_2009_2021.csv`). Use the CSV, not the .xlsx beside it.
2. Run the tests and `python src/run.py check`.
3. Work out the three results again with `judge.judge` (cost 0.60, tries 3) and compare with the saved result file. Do not use `run --real`: it writes to the try log.
4. Read all four files in `src/` line by line and try to prove the result wrong. Look hardest at anything that uses a price or number not known at the time of the trade.

**Pass bar:** all tests pass, code hash `49ba228d5910`, data hash `e494b9fe345f`, and every number equals the saved file.

**Do not** edit `track2/src/`, `rules.json` or `trials.csv`: changed code counts as a new try. Do not try new settings. Write bugs down here, with the effect on the verdict, and stop for the user.
