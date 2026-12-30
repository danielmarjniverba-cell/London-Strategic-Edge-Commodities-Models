# 003 Volatility model
Status: DRAFT. Do not start until the user says yes.

**Question:** can we predict how much gold will move tomorrow better than ATR(20) does? It says nothing about up or down.

**Build:** next-day volatility from 5-minute moves, HistData 2009-2021. Refit on past data only. 2020-2021 stay sealed for one final run. 2022 onward is not touched.

**Three tries, each must beat the one before**
1. HAR (yesterday, last week, last month) against ATR(20) turned into the same unit
2. HAR plus days known in advance (jobs, CPI, Fed)
3. LightGBM on the same inputs

**Pass bar:** lower QLIKE error than the step before in both halves of 2009-2019, and a Diebold-Mariano p-value under 0.05 / 3. If step 1 fails, stop.

**Then the money test:** put the winner in the swing stop in place of ATR(20). It must cut the worst dip without cutting the yearly return. A better forecast alone is not a win. Research on volatility-scaled portfolios suggests this step is the likely fail.
