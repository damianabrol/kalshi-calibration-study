# NBA favorites 50–69¢: overround and fee check

Follow-up to `results/KXNBAGAME_calibration.md`. Script: `nba_overround_fee.py`. Same sample (favorite side of 1,498 games, lifetime volume ≥ 1,000), same T-24h last-trade price, same 10¢ bins, event bootstrap (2,000 resamples, seed 42; one favorite per game, so every game is its own event) with the study's Wilson floor. Original results are untouched.

## Verdict

**Gap does not survive.** De-vigging shrinks it by about a point and leaves it nominally significant only when the two bins are pooled; after the spread and Kalshi's taker fee the fade trade's expected value is not distinguishable from zero, it fails Bonferroni/Holm for the 41 bins tested, and much of it comes from preseason games.

- **Overround is real but small and mostly the spread.** Both teams' last trades sum to 101.78¢ on average (median 102¢); at the midpoint the sum is 100.37¢ (median 100¢). The "vig" in last trades is mostly buyers paying the ask, which a trader also pays.
- **De-vig moves each favorite down ~1 point; neither bin clears zero on its own.** 50–59¢: -5.6 → -4.8 pts (95% CI -9.9 to +0.4). 60–69¢: -4.5 → -3.4 (-7.9 to +1.1). Pooled 50–69¢: -4.0 (-7.4 to -0.6, p = 0.020) — but pooling these two bins was chosen after seeing them.
- **Not tradable after costs.** Fading 50–69¢ favorites at the quoted price with the taker fee: +1.8¢ per contract, +$4.15 per $100 risked (95% CI -$3.52 to +$12.30). The spread (~1.5¢) plus the fee (~1.7¢) take about 65% of the 5.0¢ raw edge.
- **Multiple comparisons kill it.** Smallest p-value among all 41 bins is 0.014 (RCP approval 0-9¢, normal approx. from published event-bootstrap CI); Bonferroni and Holm both need < 0.0012. Adjusted p for the NBA bins (Holm, de-vigged): 50–59¢ 1.00, 60–69¢ 1.00.
- **It is concentrated in preseason games and the later half of the sample.** Preseason only (68 games at 50–69¢): -16.0 pts. Excluding preseason: -2.9 (-6.5 to +0.6). Regular-season halves: first half (before 2026-01-18) -0.9 (-5.9 to +3.9); second half (2026-01-18 on) -5.2 (-10.4 to -0.0). It does not show up in both halves.

## Step 0: what the data is

- Cache: `data/KXNBAGAME_snapshots.csv` (both teams' markets for every game, 3,056 rows), built from `data/KXNBAGAME_markets.csv` + `data/KXNBAGAME_candles.csv`, which `pull_data.py` built from the raw API cache in `data/raw/KXNBAGAME/` (one JSON per market's hourly candles). Nothing was re-downloaded.
- Snapshot price: **last trade** at or before T-24h (close of the latest hourly candle with a trade). Bid and ask: best YES bid/ask at the close of the latest hourly candle at or before T-24h (median 0.6h before the snapshot, max 2.9h).
- Favorite: the side with the higher last-trade price at T-24h (seeded coin flip on exact ties); games where either side has no T-24h price are skipped.
- Both sides: yes — every one of the 1,498 analyzed games has its opponent priced at the same snapshot time, and exactly one side settled YES in each.
- The original NBA intervals are Wilson, not event-bootstrap (`calibration.py` uses Wilson when every event contributes one market). With one favorite per game the event bootstrap is a game bootstrap; this study reports bootstrap CIs on the gap, floored at the Wilson width as the original does.

## Step 1: overround

Overround = the two teams' prices summed, minus $1, in cents.

| From | Mean | p5 | p25 | Median | p75 | p95 | Below 0 |
|---|---:|---:|---:|---:|---:|---:|---:|
| last trades (as in the study) | 1.78 | 0.0 | 1.0 | 2.0 | 2.0 | 4.0 | 4% |
| asks (cost to buy both sides) | 2.28 | 1.0 | 1.0 | 2.0 | 3.0 | 4.0 | 0% |
| midpoints | 0.37 | -1.0 | 0.0 | 0.0 | 1.0 | 2.0 | 20% |

### Calibration by raw-price bin (the original bins, same games)

Proportional de-vig = p_fav / (p_fav + p_dog). Power: p_fav^k with p_fav^k + p_dog^k = 1.

| Bin | Games | Raw price | De-vigged | Power | Won | Raw gap | De-vigged gap (95% CI) | Power gap |
|---|---:|---:|---:|---:|---:|---:|---|---:|
| 50-59¢ | 362 | 55.1¢ | 54.2% | 54.3% | 49.4% | -5.6 | -4.8 (-9.9 to +0.4) | -4.9 |
| 60-69¢ | 453 | 64.5¢ | 63.4% | 63.7% | 60.0% | -4.5 | -3.4 (-7.9 to +1.1) | -3.7 |
| 70-79¢ | 341 | 74.2¢ | 72.8% | 73.4% | 74.8% | +0.6 | +2.0 (-2.9 to +6.7) | +1.4 |
| 80-89¢ | 260 | 84.4¢ | 83.0% | 83.8% | 80.8% | -3.7 | -2.2 (-7.4 to +2.3) | -3.0 |
| 90-99¢ | 82 | 91.8¢ | 90.6% | 91.5% | 95.1% | +3.3 | +4.5 (-2.5 to +8.3) | +3.7 |
| 50-69¢ combined | 815 | 60.3¢ | 59.3% | 59.6% | 55.3% | -5.0 | -4.0 (-7.4 to -0.6) | -4.2 |

### Re-binned on the de-vigged probability

Games move between bins when their de-vigged probability crosses a 10¢ line, so bin counts differ.

| Bin | Games | Raw price | De-vigged | Power | Won | Raw gap | De-vigged gap (95% CI) | Power gap |
|---|---:|---:|---:|---:|---:|---:|---|---:|
| 50-59¢ | 420 | 55.9¢ | 54.8% | 54.9% | 50.0% | -5.9 | -4.8 (-9.6 to -0.0) | -4.9 |
| 60-69¢ | 434 | 65.6¢ | 64.4% | 64.8% | 62.2% | -3.4 | -2.2 (-6.8 to +2.5) | -2.6 |
| 70-79¢ | 347 | 75.4¢ | 74.2% | 74.8% | 74.1% | -1.3 | -0.1 (-5.0 to +4.5) | -0.7 |
| 80-89¢ | 242 | 85.7¢ | 84.5% | 85.3% | 83.5% | -2.3 | -1.1 (-6.3 to +3.5) | -1.8 |
| 90-99¢ | 55 | 92.6¢ | 91.6% | 92.3% | 100.0% | +7.4 | +8.4 (+1.9 to +8.8) | +7.7 |
| 50-69¢ combined | 854 | 60.8¢ | 59.7% | 59.9% | 56.2% | -4.6 | -3.5 (-6.8 to -0.2) | -3.7 |

Power-method bins are in `calibration_devig.csv` (`binned_by = devig_power`); they differ from proportional by at most a few tenths of a point in the 50–69¢ bins.

## Step 2: fade trade after spread and fees

Fee: Kalshi fee schedule (https://kalshi.com/docs/kalshi-fee-schedule.pdf, "Last updated and effective: Feb 5, 2026"): fee = round up(rate × C × P × (1−P)) to the next cent, taker rate 0.07, maker rate 0.0175, no settlement fee. `GET /series/KXNBAGAME` reports `fee_type: quadratic_with_maker_fees`, `fee_multiplier: 1`, and `/series/fee_changes` lists no changes for the series. Your 0.07 × P × (1−P) taker formula is right; rounding is per order, so it is computed for an order of 100 contracts (at 1 contract the round-up makes it a flat 2¢ in this price range).

Trade: profit if the favorite loses. **Taker** = cheaper of NO on the favorite at its NO ask (1 − favorite YES bid) or YES on the underdog at its YES ask — we have real quotes, so no mid + half-spread assumption is needed. **Maker** = resting at the best bid on either route with the maker fee; it assumes every order fills at the bid with no adverse selection, so treat it as an upper bound. **Last trade, no fee** = what the raw calibration gap implicitly assumes. Per $100 risked = equal dollars in every game.

| Bin | Games | Paid (taker) | Fee | Fav lost | EV/contract | Net per $100 (95% CI) | Maker, upper bound | Last trade, no fee |
|---|---:|---:|---:|---:|---:|---|---:|---:|
| 50-59¢ | 362 | 46.3¢ | 1.74¢ | 50.6% | +2.49¢ | +$5.04 (-$5.75 to +$15.07) | +$12.03 | +$12.45 |
| 60-69¢ | 453 | 37.1¢ | 1.63¢ | 40.0% | +1.19¢ | +$3.43 (-$7.83 to +$15.17) | +$12.43 | +$12.38 |
| 70-79¢ | 341 | 27.5¢ | 1.39¢ | 25.2% | -3.72¢ | -$12.16 (-$28.34 to +$4.40) | -$1.20 | -$1.31 |
| 80-89¢ | 260 | 17.2¢ | 0.98¢ | 19.2% | +1.09¢ | +$6.27 (-$19.26 to +$35.67) | +$20.87 | +$20.99 |
| 90-99¢ | 82 | 9.9¢ | 0.59¢ | 4.9% | -5.63¢ | -$59.13 (-$90.60 to -$17.80) | -$51.76 | -$49.86 |
| 50-69¢ combined | 815 | 41.2¢ | 1.68¢ | 44.7% | +1.77¢ | +$4.15 (-$3.52 to +$12.30) | +$12.25 | +$12.41 |

At one contract per order (fee rounded up to 2¢), taker net per $100 for 50–69¢ is +$3.34 (-$4.29 to +$11.41). Routes priced separately (NO on favorite vs YES on underdog) are in `fade_ev.csv`.

Caveat: quotes are top of book from hourly candles; size at the quote is unknown, so this says nothing about capacity beyond small orders.

## Step 3: robustness

De-vigged gap and taker net per $100 for the 50–69¢ bins pooled (per-bin rows in `robustness.csv`).

| Subset | Games | De-vigged gap (95% CI) | p | Taker net per $100 (95% CI) |
|---|---:|---|---:|---|
| all games | 815 | -4.0 (-7.4 to -0.6) | 0.020 | +$4.15 (-$3.52 to +$12.30) |
| season 2024-25 | 46 | -4.9 (-19.3 to +8.8) | 0.489 | +$8.25 (-$26.36 to +$44.22) |
| season 2025-26 | 699 | -2.7 (-6.4 to +0.9) | 0.147 | +$1.12 (-$7.46 to +$9.80) |
| season 2026-27 | 70 | -16.5 (-27.5 to -4.8) | 0.005 | +$31.71 (+$4.18 to +$58.01) |
| first half (closes before 2026-01-21) | 418 | -0.8 (-5.6 to +3.8) | 0.730 | -$3.37 (-$14.32 to +$7.37) |
| second half (closes 2026-01-21 or later) | 397 | -7.3 (-12.2 to -2.3) | 0.003 | +$12.07 (+$0.20 to +$23.45) |
| preseason only | 68 | -16.0 (-27.8 to -4.2) | 0.007 | +$27.04 (+$0.56 to +$53.61) |
| excluding preseason | 747 | -2.9 (-6.5 to +0.6) | 0.104 | +$2.06 (-$6.21 to +$10.74) |
| excluding preseason, first half (before 2026-01-18) | 395 | -0.9 (-5.9 to +3.9) | 0.720 | -$2.33 (-$13.82 to +$9.70) |
| excluding preseason, second half (2026-01-18 on) | 352 | -5.2 (-10.4 to -0.0) | 0.047 | +$6.99 (-$5.40 to +$19.61) |
| last trade inside bid-ask and <= 3h stale (both sides) | 717 | -4.4 (-8.1 to -0.7) | 0.015 | +$5.17 (-$3.60 to +$13.56) |
| mid-based: favorite and de-vig from midpoints (13 games change favorite) | 835 | -3.6 (-7.0 to -0.2) | 0.032 | +$2.83 (-$5.27 to +$11.03) |

Seasons follow the NBA calendar (Aug–Jul). 2024-25 is only the April–June 2025 play-in and playoffs; 2026-27 is almost all preseason. Preseason = October games before the multi-day break that precedes opening night in the schedule (before 2025-10-19, before 2026-10-18, UTC close), 92 games. Kalshi doesn't flag preseason; the README already lists dropping NBA preseason as a pending inconsistency (NFL preseason is excluded). Preseason favorites' quotes are wider (mean spread 6.0¢ vs 1.7¢).

### Multiple comparisons

The published study tests 41 bins (`results/comparison.csv` without NFL). At 95% about 2 would miss by chance, which is what the study found (the two NBA bins). Bonferroni/Holm threshold for the smallest p-value: 0.05 / 41 = 0.00122 (equivalent to a 99.88% interval, ±3.23 SE).

| NBA bin | p (published test, raw price) | Holm | p (de-vigged) | Holm | Bonferroni |
|---|---:|---:|---:|---:|---:|
| 50-59¢ | 0.032 | 1.00 | 0.067 | 1.00 | 1.00 |
| 60-69¢ | 0.045 | 1.00 | 0.137 | 1.00 | 1.00 |
| 70-79¢ | 0.814 | 1.00 | 0.411 | 1.00 | 1.00 |
| 80-89¢ | 0.103 | 1.00 | 0.340 | 1.00 | 1.00 |
| 90-99¢ | 0.275 | 1.00 | 0.159 | 1.00 | 1.00 |

p-values: MLB and NBA from a Poisson-binomial z-test on game-level prices; other series approximated from their published event-bootstrap CI (normal, se = width / 3.92), so their exact ranks are rough. That does not change the result: Holm's first step uses the same 0.00122 threshold as Bonferroni, and no bin in the family gets below it (smallest 0.014). The pooled 50–69¢ test (p = 0.020 de-vigged) was chosen after looking, so it carries at least the same penalty.

## Files

- `overround_distribution.csv`, `overround_by_raw_bin.csv` — Step 1 overround
- `calibration_devig.csv` — every bin, binned by raw price, proportional de-vig and power de-vig
- `fade_ev.csv` — every bin and route (taker, each taker route, maker, last trade), 100- and 1-contract orders
- `robustness.csv` — subsets × focus bins
- `multiple_comparisons.csv` — the 41-bin family with Bonferroni and Holm
- `games.csv` — one row per game (both sides' prices and quotes, de-vigged probabilities, season, preseason flag)
- `nba_overround_fee.png` — de-vigged calibration and fade EV by bin
