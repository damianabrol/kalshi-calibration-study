# Verdict: doesn't survive

NBA favorites priced 50–69¢ still won less often than their de-vigged price, but in the same games the gap no longer clears its 95% interval in either bin; pooled it does, but only before correcting for the 41 bins tested, and buying the other side at the ask is not distinguishable from break-even net of Kalshi's taker fee. The gap also isn't in the first half of the sample.

## Key numbers

- **The vig is small.** Both teams' last trades 24h before close sum to 101.78¢ on average (median 102¢, middle 90% 100–104¢). Removing it lowers the favorite's price by about 1 point (50–69¢: 60.3¢ → 59.3%).
- **After removing the vig, neither bin's gap is distinguishable from zero** (same games as the original finding): 50–59¢ −5.6 → −4.8 pts (95% CI −9.9 to +0.4); 60–69¢ −4.5 → −3.4 (−8.1 to +1.2). By the study's own test, both bins' de-vigged prices fall inside the 95% interval of the win rate.
- **Pooled 50–69¢ is the one that holds at 95%:** −4.0 pts (−7.4 to −0.6, p = 0.020), and it holds under the power method and when re-binned. But the two bins were pooled after seeing them, and × 41 tests the p-value is 0.83.
- **Re-binning on the de-vigged probability** (the literal re-run): 50–59¢ is −4.8 (−9.56 to −0.04), just outside zero; re-binned on the power-method probability it is −4.5 (−9.41 to +0.40), just inside. The proportional re-binning also puts 90–99¢ outside its interval, in the other direction (+8.4 pts; 55 of 55 favorites won).
- **Not tradable net of fees.** Fading 50–69¢ favorites (cheaper of NO on the favorite or YES on the underdog, at the ask, taker fee 0.07 × P × (1−P)): +1.77¢ per contract (−1.50 to +5.18), +$4.15 per $100 risked (−$3.71 to +$12.26). Per bin: 50–59¢ +$5.04 (−$5.77 to +$15.48), 60–69¢ +$3.43 (−$8.25 to +$16.11). The spread and fee take 65% of the 4.99¢ per contract that the raw gap implies.
- **Multiple comparisons:** the smallest p-value among the 41 bins is 0.032 (NBA games 50-59¢); Bonferroni and Holm need < 0.00122. Every bin's adjusted p is 1.00, with or without de-vigging NBA.
- **Split by date, the gap is only in the second half.** First half (games before 2026-01-20): −0.7 pts (−5.7 to +3.9); second half: −7.4 (−12.5 to −2.6). Preseason games (68 at 50–69¢) show −16.0; regular season only (no preseason, no playoffs): −2.0 (−5.7 to +1.7).

**How the verdict was decided.** The original claim rests on each of the two bins falling outside its 95% interval, so *survives de-vig* means at least one of those bins, in the same games, still has a de-vigged gap whose 95% CI excludes zero under both de-vig methods (proportional and power). *Survives fees* means the net-of-fees CI for the taker trade (paying the ask) excludes zero in either bin or pooled. Neither holds. If you treat 50–69¢ as one bin chosen in advance, it would read *survives de-vig but not fees*, but it wasn't chosen in advance and it fails the multiple-comparisons correction.

## Step 0: what's in the data

Answers from reading `pull_data.py`, `build_dataset.py`, `calibration.py` and the cached files. Nothing was re-downloaded and nothing is missing.

- **Where the NBA data is cached:** raw API responses in `data/raw/KXNBAGAME/` (`markets_historical.json`, `markets_live.json`, and one `candles/<ticker>.json` per market, 3,056 files). `pull_data.py` flattens them into `data/KXNBAGAME_markets.csv` and `data/KXNBAGAME_candles.csv` (hourly candles: last trade, YES bid and YES ask at the close of each hour, volume). `build_dataset.py` writes `data/KXNBAGAME_snapshots.csv`, one row per market (3,056 rows). This study reads the snapshots and, for quote ages, the candles.
- **24h snapshot price = last trade**, not mid, bid or ask: the closing trade price of the most recent hourly candle that ends at or before T−24h and had a trade (T = the close time of the event's last market). Staleness is recorded. The snapshot file also stores the **best YES bid and ask** from the close of the latest hourly candle at or before T−24h (median 0.58h before the snapshot, max 2.87h), so Step 2 uses real asks.
- **Favorite = the side with the higher last-trade price at T−24h.** Exact ties (9 games) are broken by a coin flip seeded with the event ticker. A game is skipped if either side has no T−24h price.
- **Both teams' markets are in the data for every game:** 1,528 games × 2 markets (3,056 rows). 1,498 games have both sides priced at the same snapshot (30 were dropped because a side wasn't open or hadn't traded by T−24h), and exactly one side settled YES in each. Every favorite passes the 1,000-contract volume floor (smallest 39,976; smallest underdog 37,306).
- **Two things that differ from how the finding is usually described.** (1) The original NBA intervals are Wilson, not event bootstrap (`calibration.py` uses Wilson when each event contributes one market). With one favorite per game the event bootstrap becomes a game bootstrap; here it is used with the study's Wilson floor, so intervals are never narrower than the published ones. (2) "4.6–6.4 points" comes from the stale-quote robustness rows (60–69¢ −4.6, 50–59¢ −6.4); the main-sample gaps are −4.5 and −5.6.
- **The NBA sample includes 92 preseason games**, which the README already lists as an inconsistency (NFL preseason is excluded). Kalshi doesn't flag them; here they are October games dated before opening night (2025-10-21, 2026-10-20), taken from the date in the event ticker. Their quotes are wider (favorite's mean spread 6.0¢ vs 1.7¢).

## Step 1: overround and de-vig

Overround = the two teams' YES prices at the same snapshot, summed, minus $1 (in cents). Full histogram: `overround_histogram.csv`.

| Prices used | Mean | SD | p5 | p25 | Median | p75 | p95 | Below 0 | Exactly 0 | Above 0 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| last trades (as in the study) | 1.78 | 2.63 | 0.0 | 1.0 | 2.0 | 2.0 | 4.0 | 3.9% | 11.1% | 84.9% |
| asks (cost to buy both YES sides) | 2.28 | 3.67 | 1.0 | 1.0 | 2.0 | 3.0 | 4.0 | 0.3% | 3.3% | 96.3% |
| bid/ask midpoints | 0.37 | 1.00 | −1.0 | 0.0 | 0.0 | 1.0 | 2.0 | 14.8% | 37.0% | 48.2% |

Most of the last-trade overround is the bid-ask spread: the asks sum to 102.28¢ and the midpoints to 100.37¢. The tails (max 63¢, min −16¢) are mostly bad last trades: of the 21 games with an overround of 10¢ or more or −3¢ or less, 13 are preseason and 17 have a last trade outside the bid-ask or more than 3h old on at least one side.

De-vig: proportional = p_fav / (p_fav + p_dog). Power (robustness) = p_fav^k, with k chosen so p_fav^k + p_dog^k = 1. Intervals: event bootstrap (2,000 resamples, seed 42), never narrower than Wilson, as in the study. Every bin is shown; the focus bins are bold.

### A. Re-binned on the de-vigged probability (the literal re-run)

Games move to a lower bin when de-vigging takes them across a 10¢ line, so the counts differ from the original.

| Bin | n events | Mean raw price | Mean de-vigged prob | Win rate | Raw gap (pts) | De-vigged gap (pts) | 95% CI, de-vigged gap | Power-method gap (95% CI) |
|---|---:|---:|---:|---:|---:|---:|---|---|
| **50-59¢** | 420 | 55.9¢ | 54.8% | 50.0% | −5.9 | −4.8 | −9.6 to −0.04 | −4.9 (−9.7 to −0.2) |
| **60-69¢** | 434 | 65.6¢ | 64.4% | 62.2% | −3.4 | −2.2 | −6.9 to +2.3 | −2.6 (−7.3 to +1.9) |
| 70-79¢ | 347 | 75.4¢ | 74.2% | 74.1% | −1.3 | −0.1 | −5.0 to +4.2 | −0.7 (−5.6 to +3.7) |
| 80-89¢ | 242 | 85.7¢ | 84.5% | 83.5% | −2.3 | −1.1 | −6.3 to +3.5 | −1.8 (−7.0 to +2.7) |
| 90-99¢ | 55 | 92.6¢ | 91.6% | 100.0% | +7.4 | +8.4 | +1.9 to +8.8 | +7.7 (+1.2 to +8.1) |
| 50-69¢ pooled | 854 | 60.8¢ | 59.7% | 56.2% | −4.6 | −3.5 | −6.8 to −0.2 | −3.7 (−7.1 to −0.4) |

### B. Same games as the original finding (binned by raw price)

This keeps exactly the games behind the published 50–59¢ and 60–69¢ bins and changes only the price they're compared with.

| Bin | n events | Mean raw price | Mean de-vigged prob | Win rate | Raw gap (pts) | De-vigged gap (pts) | 95% CI, de-vigged gap | Power-method gap (95% CI) |
|---|---:|---:|---:|---:|---:|---:|---|---|
| **50-59¢** | 362 | 55.1¢ | 54.2% | 49.4% | −5.6 | −4.8 | −9.9 to +0.4 | −4.9 (−10.0 to +0.3) |
| **60-69¢** | 453 | 64.5¢ | 63.4% | 60.0% | −4.5 | −3.4 | −8.1 to +1.2 | −3.7 (−8.5 to +0.8) |
| 70-79¢ | 341 | 74.2¢ | 72.8% | 74.8% | +0.6 | +2.0 | −2.9 to +6.3 | +1.4 (−3.5 to +5.7) |
| 80-89¢ | 260 | 84.4¢ | 83.0% | 80.8% | −3.7 | −2.2 | −7.4 to +2.6 | −3.0 (−8.2 to +1.8) |
| 90-99¢ | 82 | 91.8¢ | 90.6% | 95.1% | +3.3 | +4.5 | −2.5 to +8.4 | +3.7 (−3.3 to +7.5) |
| 50-69¢ pooled | 815 | 60.3¢ | 59.3% | 55.3% | −5.0 | −4.0 | −7.4 to −0.6 | −4.2 (−7.6 to −0.8) |

Binned on the power-method probability instead: 50–59¢ −4.5 (−9.4 to +0.4), 60–69¢ −3.7 (−8.5 to +0.7). All three binnings are in `calibration_devig.csv`.

## Step 2: fees and tradability

**Fee schedule.**
- Kalshi's fee schedule PDF (https://kalshi.com/docs/kalshi-fee-schedule.pdf, linked from https://help.kalshi.com/trading/fees) returned HTTP 429 (rate limited) on all three attempts on 2026-11-26, so I **did not read the coefficients myself today**. A web search result for that URL is titled "Fee Schedule for July 2026 - 7.7.26 Update", and its summary gives the general taker fee as round up(M × 0.07 × C × P × (1−P)) and the maker fee as the same with 0.0175. That matches the version cited in the 2026-11-10 run ("Last updated and effective: Feb 5, 2026") and your 0.07 × P × (1−P) taker formula. Treat the 0.07 and 0.0175 coefficients as consistent with Kalshi's schedule but not re-read today; the fee-rate table below shows the verdict doesn't depend on them.
- Kalshi's API, read today: `GET https://api.elections.kalshi.com/trade-api/v2/series/KXNBAGAME` returns `fee_type: quadratic_with_maker_fees`, `fee_multiplier: 1` (last updated 2026-11-19), and `GET /series/fee_changes?series_ticker=KXNBAGAME` lists no fee changes. So NBA game markets charge the standard quadratic fee, including maker fees.
- Rounding (https://docs.kalshi.com/getting_started/fee_rounding, read today): it is no longer simply rounded up to the cent. The model fee is rounded up to $0.000001; balances are aligned to $0.0001 for direct members and $0.01 for non-direct (FCM-cleared) members; a per-order accumulator rebates the rounding overpayment across an order's fills. This study uses round-up to the cent per 100-contract order (within 0.01¢ per contract of the unrounded fee) and also reports 1-contract orders rounded up to the cent, the worst case.
- Parameters in `nba_devig_fee_recheck.py`: `TAKER_RATE = 0.07`, `MAKER_RATE = 0.0175`, `FEE_MULTIPLIER = 1`, `ORDER_CONTRACTS = 100`, and a rounding mode.

**Trade.** If favorites are overpriced, the trade is to pay $1 if the favorite loses. **Taker** = the cheaper of NO on the favorite at its NO ask (1 − favorite's YES bid) and YES on the underdog at its YES ask; both quotes are known at the snapshot. **We have real asks**, so no mid + half-spread assumption is needed. Per $100 risked = equal dollars on every game (price + fee per contract); one contract per game is in the CSV.

| Bin | Games | Paid (ask) | Fee | Favorite lost | Net EV per contract (95% CI) | Net per $100 risked (95% CI) | Before fees, at ask | Maker, upper bound | Last trade, no fee |
|---|---:|---:|---:|---:|---|---|---:|---:|---:|
| **50-59¢** | 362 | 46.3¢ | 1.74¢ | 50.6% | +2.49¢ (−2.64 to +7.43) | +$5.04 (−$5.77 to +$15.48) | +$8.99 | +$12.03 | +$12.45 |
| **60-69¢** | 453 | 37.1¢ | 1.63¢ | 40.0% | +1.19¢ (−3.37 to +5.95) | +$3.43 (−$8.25 to +$16.11) | +$8.01 | +$12.43 | +$12.38 |
| 70-79¢ | 341 | 27.5¢ | 1.39¢ | 25.2% | −3.72¢ (−7.94 to +0.85) | −$12.16 (−$26.98 to +$3.98) | −$7.68 | −$1.20 | −$1.31 |
| 80-89¢ | 260 | 17.2¢ | 0.98¢ | 19.2% | +1.09¢ (−3.79 to +5.81) | +$6.27 (−$21.67 to +$32.43) | +$12.48 | +$20.87 | +$20.99 |
| 90-99¢ | 82 | 9.9¢ | 0.59¢ | 4.9% | −5.63¢ (−9.93 to −0.52) | −$59.13 (−$90.98 to −$16.21) | −$56.58 | −$51.76 | −$49.86 |
| **50-69¢ pooled** | 815 | 41.2¢ | 1.68¢ | 44.7% | +1.77¢ (−1.50 to +5.18) | +$4.15 (−$3.71 to +$12.26) | +$8.45 | +$12.25 | +$12.41 |

- **1-contract orders** (fee rounded up to 2¢ in this range): 50–69¢ pooled +$3.34 (−$4.46 to +$11.41); unrounded fee +$4.16.
- **Before any fee, at the ask**, pooled 50–69¢ is +$8.45 (+$0.26 to +$16.92): paying the spread alone pulls the lower bound to about zero, and the per-bin intervals already include zero.
- **Maker, upper bound**: resting at the best bid with the 0.0175 maker fee gives +$12.25 (+$3.81 to +$20.97) pooled. That assumes every resting order fills at the bid, with no adverse selection. It's essentially the raw gap with no spread paid, so it is the same post-hoc pooled bin and carries the same multiple-testing problem (per bin: 50–59¢ +$0.42 to +$23.12, 60–69¢ −$0.37 to +$25.81).
- Routes priced separately (NO on favorite vs YES on underdog) and every rounding mode are in `fade_ev.csv`. Quotes are top of book from hourly candles; size at the quote is unknown, so this only covers small orders.

**Fee-rate sensitivity** (taker, at the ask, 100-contract orders): net per $100 risked (95% CI).

| Fee rate | 50–59¢ | 60–69¢ | 50–69¢ pooled |
|---:|---|---|---|
| 0 | +$8.99 (−$2.23 to +$19.84) | +$8.01 (−$4.17 to +$21.27) | +$8.45 (+$0.26 to +$16.92) |
| 0.0175 (maker rate) | +$7.97 (−$3.15 to +$18.71) | +$6.82 (−$5.23 to +$19.92) | +$7.33 (−$0.78 to +$15.71) |
| 0.035 | +$6.97 (−$4.04 to +$17.61) | +$5.67 (−$6.26 to +$18.63) | +$6.25 (−$1.77 to +$14.53) |
| 0.07 (taker) | +$5.04 (−$5.77 to +$15.48) | +$3.43 (−$8.25 to +$16.11) | +$4.15 (−$3.71 to +$12.26) |
| 0.105 | +$3.18 (−$7.44 to +$13.43) | +$1.30 (−$10.15 to +$13.70) | +$2.13 (−$5.57 to +$10.11) |
| 0.14 | +$1.38 (−$9.06 to +$11.46) | −$0.76 (−$11.99 to +$11.38) | +$0.19 (−$7.37 to +$8.02) |

The point estimate breaks even at a fee rate of 0.144 pooled (0.171 and 0.122 per bin), so it stays positive at the taker rate. But at any rate from 0.0175 up, no interval excludes zero; the pooled one excludes zero only with no fee at all.

## Step 3: robustness

De-vigged gap and taker net-of-fees EV for the 50–69¢ bins pooled, by subset (per-bin rows in `robustness.csv`).

| Subset | Games | Raw gap | De-vigged gap (95% CI) | p | Taker net per $100 (95% CI) |
|---|---:|---:|---|---:|---|
| all games | 815 | −5.0 | −4.0 (−7.4 to −0.6) | 0.020 | +$4.15 (−$3.71 to +$12.26) |
| season 2024-25 | 46 | −5.8 | −4.9 (−19.2 to +10.6) | 0.492 | +$8.25 (−$30.53 to +$43.95) |
| season 2025-26 | 699 | −3.7 | −2.7 (−6.4 to +1.0) | 0.149 | +$1.12 (−$7.77 to +$9.27) |
| season 2026-27 | 70 | −17.4 | −16.5 (−27.7 to −4.8) | 0.005 | +$31.71 (+$4.16 to +$58.13) |
| first half by date (games before 2026-01-20) | 417 | −1.7 | −0.7 (−5.7 to +3.9) | 0.772 | −$3.61 (−$14.54 to +$8.03) |
| second half by date (games 2026-01-20 on) | 398 | −8.4 | −7.4 (−12.5 to −2.6) | 0.003 | +$12.28 (+$0.78 to +$24.55) |
| preseason only | 68 | −17.1 | −16.0 (−28.0 to −4.2) | 0.007 | +$27.04 (+$0.93 to +$54.66) |
| excluding preseason | 747 | −3.9 | −2.9 (−6.5 to +0.6) | 0.106 | +$2.06 (−$6.35 to +$10.76) |
| excluding preseason, first half (before 2026-01-17) | 392 | −2.0 | −0.9 (−6.0 to +3.8) | 0.705 | −$2.18 (−$13.59 to +$9.93) |
| excluding preseason, second half (2026-01-17 on) | 355 | −6.0 | −5.1 (−10.3 to +0.1) | 0.052 | +$6.75 (−$5.49 to +$19.61) |
| regular season only (no preseason, no playoffs) | 701 | −3.0 | −2.0 (−5.7 to +1.7) | 0.276 | −$0.22 (−$9.19 to +$8.69) |
| both sides' last trade inside bid-ask and <= 3h stale | 717 | −5.3 | −4.4 (−8.1 to −0.7) | 0.016 | +$5.17 (−$3.66 to +$13.95) |
| mid-based favorite and de-vig (13 games change favorite) | 835 | −3.8 | −3.6 (−7.0 to −0.3) | 0.033 | +$2.97 (−$4.71 to +$11.16) |

**Does the gap show up in both halves?** No. De-vigged gap by bin:

| Split | 50–59¢ (95% CI) | 60–69¢ (95% CI) | 50–69¢ pooled (95% CI) |
|---|---|---|---|
| first half by date (games before 2026-01-20) | +1.0 (−6.5 to +8.3), n=177 | −2.0 (−8.3 to +4.3), n=240 | −0.7 (−5.7 to +3.9), n=417 |
| second half by date (games 2026-01-20 on) | −10.4 (−17.7 to −3.2), n=185 | −4.9 (−11.9 to +1.5), n=213 | −7.4 (−12.5 to −2.6), n=398 |
| excluding preseason, first half (before 2026-01-17) | +1.4 (−6.4 to +9.0), n=169 | −2.7 (−9.5 to +3.6), n=223 | −0.9 (−6.0 to +3.8), n=392 |
| excluding preseason, second half (2026-01-17 on) | −6.7 (−14.6 to +1.1), n=158 | −3.8 (−10.8 to +2.9), n=197 | −5.1 (−10.3 to +0.1), n=355 |
| season 2024-25 | −8.3 (−35.2 to +20.4), n=13 | −3.6 (−20.7 to +14.3), n=33 | −4.9 (−19.2 to +10.6), n=46 |
| season 2025-26 | −2.3 (−7.8 to +3.5), n=308 | −3.0 (−7.9 to +1.7), n=391 | −2.7 (−6.4 to +1.0), n=699 |
| season 2026-27 | −22.6 (−36.0 to −7.3), n=41 | −7.9 (−25.7 to +10.3), n=29 | −16.5 (−27.7 to −4.8), n=70 |

The point estimate is near zero in the first half (−0.7; −0.9 without preseason) and large in the second (−7.4; −5.1 without preseason, interval −10.34 to +0.05). Seasons are very uneven: 2024-25 is only the April–June 2025 play-in and playoffs, and 2026-27 is almost all preseason.

- Pooled interval stays below zero in: all games; season 2026-27; second half by date (games 2026-01-20 on); preseason only; both sides' last trade inside bid-ask and <= 3h stale; mid-based favorite and de-vig (13 games change favorite).
- Pooled interval includes zero in: season 2024-25; season 2025-26; first half by date (games before 2026-01-20); excluding preseason; excluding preseason, first half (before 2026-01-17); excluding preseason, second half (2026-01-17 on); regular season only (no preseason, no playoffs).
- The taker trade's net-of-fees interval is above zero only in: season 2026-27; second half by date (games 2026-01-20 on); preseason only. These are the slices where the gap is concentrated, identified after looking, and the first half runs the other way (−$3.61 per $100). A trader at the snapshot couldn't have known to stop before mid-January.

### Multiple comparisons

The family is the study's 41 bins (`results/comparison.csv` minus NFL). This script recomputes them from the snapshots and checks they match the published table: 39 of 41 inside. At 95%, about 2 misses are expected by chance; there were 2. Each bin's p-value comes from the test its published interval inverts (Wilson score test for MLB and NBA; for multi-market series, the larger of the event-bootstrap p and the Wilson score p on events, matching the study's floor), so price inside the CI ⇔ p ≥ 0.05.

| NBA bin | p, published test | Bonferroni | Holm | p, de-vigged | Bonferroni | Holm |
|---|---:|---:|---:|---:|---:|---:|
| 50-59¢ | 0.032 | 1.00 | 1.00 | 0.067 | 1.00 | 1.00 |
| 60-69¢ | 0.046 | 1.00 | 1.00 | 0.138 | 1.00 | 1.00 |
| 70-79¢ | 0.814 | 1.00 | 1.00 | 0.412 | 1.00 | 1.00 |
| 80-89¢ | 0.104 | 1.00 | 1.00 | 0.343 | 1.00 | 1.00 |
| 90-99¢ | 0.276 | 1.00 | 1.00 | 0.160 | 1.00 | 1.00 |

Bonferroni and Holm both start at 0.05 / 41 = 0.00122. The smallest p-value in the family is 0.032 (NBA games 50-59¢), so Holm rejects nothing and every adjusted p is 1.00. The pooled 50–69¢ de-vigged test (p = 0.020) was chosen after looking; × 41 it is 0.83.

## Cross-check against the 2026-11-10 run

`nba_overround_fee.py` already ran this analysis on 2026-11-10 (outputs in `results/nba_overround_fee/`, left untouched). This script is an independent re-implementation.

- Same games and bin counts. De-vigged gaps match to 0.0000 pts; CI bounds differ by at most 0.43 pts. Taker point estimates match to $0.0000; their CI bounds differ by at most $3.24 (80-89¢, an interval $54 wide) and by at most $0.94 in the 50–69¢ bins. The differences are because the two scripts assign bootstrap draws to games in a different order.
- Two corrections to that run, neither of which changes the verdict: (1) its multiple-comparisons p-values for multi-market series used a normal approximation from the CI width, which gave p = 0.014 to RCP approval 0–9¢ even though that bin's price is inside its CI; here it is 0.101. (2) Its mid-based robustness row swapped which team is the favorite for 13 games but not their quotes, so the fade EV for those games was scored on the wrong side; corrected here (+$2.97 per $100 vs +$2.83).
- That run cited the fee PDF as "Last updated and effective: Feb 5, 2026" and described rounding as rounding up to the next cent. The schedule has been updated since (July 2026, per search results), and the API docs now describe the finer rounding above.

## Updated NBA line

Verdict: *doesn't survive*, so each line is reframed around Kalshi's NBA markets holding up. Every number is from this run (39 of 41: `multiple_comparisons.csv`; the CI: `fade_ev.csv`; the raw gaps: `calibration_devig.csv`).

1. **LinkedIn About**

   Prices were calibrated in 39 of 41 price bins, and even the two NBA misses (favorites at 50–69¢) were within noise after removing the vig and correcting for 41 tests.

2. **LinkedIn project / resume bullet**

   Found prices calibrated in 39 of 41 price bins; stress-tested the one NBA gap (favorites at 50–69¢) for vig, fees and multiple testing, and it didn't hold up (net of fees, 95% CI −$3.71 to +$12.26 per $100)

3. **LinkedIn post hook**

   Kalshi's NBA favorites looked 4.5–5.6 points overpriced, until I removed the vig, paid the fees and corrected for testing 41 bins.

Wording notes: "within noise after removing the vig and correcting for 41 tests" is true in every binning and for the pooled bin. "After removing the vig" alone would not be true for the pooled 50–69¢ bin, so the line doesn't claim that. Line 1 doesn't say "net of fees" because the maker upper bound is positive; line 2 gives the taker (pay-the-ask) interval explicitly. The hook uses the main-sample raw gaps (4.5 and 5.6), not the stale-filtered 4.6–6.4 from the old line.

## Files

- `SUMMARY.md`: this file
- `nba_devig_calibration.png`: calibration (raw vs de-vigged), gap by bin, fade EV net of the taker fee
- `games.csv`: one row per game (both sides' prices, quotes and quote ages, de-vigged probabilities, season, preseason and playoff flags)
- `overround_distribution.csv`, `overround_histogram.csv`, `overround_by_raw_bin.csv`: Step 1 overround
- `calibration_devig.csv`: every bin, three binnings (`binned_by` = devig_prop, p_fav, devig_power), raw, proportional and power gaps with CIs and p-values
- `fade_ev.csv`: every bin × route (taker, each taker route, before fees, maker upper bound, last trade, de-vigged fair price) × order size and rounding
- `fee_sensitivity.csv`: taker EV at fee rates 0–0.14 plus the break-even rate
- `robustness.csv`: subsets (seasons, halves, preseason, stale-quote filter, mid-based favorite) × focus bins
- `multiple_comparisons.csv`: the 41-bin family with p-values, Bonferroni and Holm

Reproduce: `.venv/bin/python nba_devig_fee_recheck.py` (refuses to write into a non-empty folder).
