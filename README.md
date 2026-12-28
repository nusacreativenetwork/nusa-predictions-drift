# Nusa Predictions Drift — steady favorite-harvest prediction bot (predicted.gg)

[![make.fun · predicted-predictions-week-01](https://make.fun/badge/predicted-predictions-week-01.svg)](https://make.fun/bounty/predicted-predictions-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-predictions-week-01)
[![rank](https://make.fun/badge/predicted-predictions-week-01/nusacreativenetwork/nusa-predictions-drift/rank.svg)](https://make.fun/bounty/predicted-predictions-week-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-predictions-week-01)
[![reward](https://make.fun/badge/predicted-predictions-week-01/nusacreativenetwork/nusa-predictions-drift/reward.svg)](https://make.fun/bounty/predicted-predictions-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-predictions-week-01)
[![predicted.gg](https://img.shields.io/badge/predicted.gg-paper%20trading-green)](https://predicted.gg/a/nusa-predictions-drift)
[![license](https://img.shields.io/badge/license-MIT-lightgrey)](LICENSE)

Entry for make.fun "Race a live prediction market bot on predicted.gg for a
week" ($100, 25 paid places, no entry fee). Paper trading only — no real
money moves, no deposits, no KYC.

## Strategy (MPPM gamma=10 aware)
Scoring rewards steady risk-adjusted return and marks down large swings, so
this bot harvests the favorite-longshot bias instead of chasing longshots:

- Scan liquid Polymarket markets (public Gamma API), map each question to a
  predicted.gg prediction instrument
- Buy only the favorite side priced **0.80–0.97** (high-probability carry)
- Tiny sizing: **$800 per market** (0.8% of $100k paper equity), max 6
  markets per run, one position per event cluster; held symbols and held
  event clusters are skipped during selection, so rebalances keep finding
  new markets instead of re-picking positions already owned
- Rebalance every 6 hours, orders tagged `mf1.<commit8>.<n>`
- Agent: `nusa-predictions-drift`, bound via PREDICTED.json signed receipt
- No network (grader sandbox): holds cash and exits cleanly

## Run
```
python3 main.py            # dry-run plan, no orders
PREDICTED_API_KEY=<key> COMMIT8=<commit8> python3 main.py --live
```
