# Tasks for Claude Code

Decisions are made with the user in chat and arrive here as short tasks: what to build, the pass bar, how many tries. Build only tasks marked READY. When one is done, write the result in the task file, change its status, and update `CLAUDE.md`.

| Task | Status | Tries it uses |
|---|---|---|
| [001 Re-check the news-rules test](001-recheck-news-rules.md) | DONE, the result stands | 0 |
| [002 Check the prices against a second source](002-price-cross-check.md) | DONE: 2009-2013 fail on 1-minute moves, 2014-2021 pass | 0 |
| [003 Volatility model](003-volatility-model.md) | DRAFT, waits for the user's yes | its own 3 |

The user may bring a new idea first. It gets its own task file.

## Open loops, not tasks yet
- Swing demo on Exness: is it still running, and is each trade logged (entry, stop, spread, swap, exit, reason)?
- Swing baseline: a one-page daily checklist was planned and never written.
- Swing baseline was only tested on gold futures, never on spot gold.
- Contract size of XAUUSDc on Exness is not confirmed. It decides whether a small account can trade the baseline at all.
- Rule A was first meant to profit from the size of the move in either direction. That needs options, so a breakout was tested instead. The original idea is untested.
