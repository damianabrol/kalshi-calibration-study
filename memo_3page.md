# Are Kalshi Prices Calibrated? 12,732 Markets, One Apparent NBA Edge, and Why It Didn't Survive

Damian Abrol · Kelley School of Business, Indiana University · October 2026, revised November 2026
{: .byline}

## Summary

**Question.** When a Kalshi contract trades at X¢ a day before close, does it resolve YES about X% of the time, across categories and across price ranges?

**Bottom line.** Yes, closely. Across 12,732 settled markets in 6,485 events, the average price falls inside the 95% interval of the share that resolved YES in 44 of 46 ten-cent price bins; overall gaps range from −3.0 to +0.2 points by category. Both misses are NBA favorites priced 50–69¢, which won 5.6 and 4.5 points less often than priced: the study's one apparent edge. It didn't survive a stress test.

- **NBA favorites at 50–69¢ are within noise.** In the same games, neither bin's de-vigged gap excludes zero, betting against these favorites at the ask isn't distinguishable from break-even after Kalshi's taker fee, and with a Holm or Bonferroni correction every adjusted p-value is 1.00.
- **Sports favorites' overall gaps are mostly the overround.** MLB, NBA and NFL favorites won a little less often than priced (−1.1, −3.0, −2.1 points), but a game's two sides summed to 100.74¢, 101.78¢ and 101.04¢ on average. Divided by that sum, the favorites' prices (56.6¢, 68.2¢, 66.5¢) are all inside their intervals.
- **High-priced NYC temperature contracts' gap is a stale-price effect.** At 80¢ or more they resolved YES 7.9 points less often than priced, but excluding stale or out-of-spread prices flips the 80–89¢ and 90–99¢ bins to +1.8 and +2.0.
- **Longshots ran slightly rich, but not significantly.** Under 20¢, YES came in below the price in CPI, NYC temperature and RCP approval (−2.1, −0.7 and −1.9 points), but every interval contains the price.

![Calibration by category](results/comparison.png){: style="width: 55%; margin: 0 auto;"}
Intervals are Wilson for the three sports and event bootstrap for the rest. BTC's two bins (all 128 markets under 20¢) can't show calibration, so it appears in the tables only.
{: .caption}

## Data

Settled markets from Kalshi's public API (archived and live endpoints) with hourly price history. Each series is the one per category with the most usable history at a 24h horizon, found by screening market metadata (`results/series_screening.md`), plus two more sports. NFL, added later, starts in 2025, so it covers one season (the Super Bowl isn't in this series) and 2026 to date. Crypto is the weak spot: Kalshi's daily Bitcoin series are mostly hourly markets (only 2% open at least 24h before close), so the only usable crypto series are the monthly high and low (93 and 86 settled markets, 10 events each), pooled here.

| Group | Series | Event structure | Analyzed | Markets closing |
|---|---|---|---|---|
| MLB games | KXMLBGAME | two teams, one wins | 2,529 games (favorite side) | Apr 2025 – Oct 2026 |
| NBA games | KXNBAGAME | two teams, one wins | 1,498 games (favorite side) | Apr 2025 – Oct 2026 |
| NFL games | KXNFLGAME | two teams, one wins | 387 games (favorite side) | Sep 2025 – Oct 2026 |
| CPI | KXCPI | "above X" thresholds | 423 markets, 64 events | Jul 2021 – Oct 2026 |
| NYC daily high temp | KXHIGHNY | ~6 ranges, one wins | 6,748 markets, 1,778 events | Aug 2021 – Oct 2026 |
| RCP approval | KXAPRPOTUS | ~9 ranges, one wins | 1,019 markets, 211 events | Oct 2021 – Oct 2026 |
| BTC monthly high/low | KXBTCMAXMON, KXBTCMINMON | "reaches X" thresholds | 128 markets, 18 events | Jan – Oct 2026 |

## Method

**Price.** The last traded price at or before 24 hours before close, from hourly candles. Only candles that end at or before the snapshot are used, so no later trade leaks in. Hours without trades carry the last trade forward; a market with no trade by then is dropped. Final prices are not used because they converge to $0 or $1 at settlement.

**When "close" is.** Each event's markets normally close together at a time that doesn't depend on the outcome. BTC monthly markets close the moment Bitcoin touches their level, which always means YES, so a market's own close time reveals its outcome; their snapshot is anchored to Kalshi's scheduled end for the month, and markets already resolved by then are dropped (23 of 93 and 21 of 86).

**Which markets count, and which intervals.** In two-team sports (MLB, NBA, NFL) the two markets are mirror bets, so each game is counted once, from the favorite's side. Each game is then its own event, and the intervals are **Wilson score intervals**. NFL preseason games (186 markets) are excluded because starters often sit; NBA's October preseason games were not separated out and remain in its sample. In the other four groups (CPI, NYC temperature, RCP approval, BTC) every market is used, and intervals come from an **event bootstrap**: whole events are resampled 2,000 times, because markets within an event are linked (exactly one range wins; thresholds are nested). Each bootstrap interval is floored at a Wilson interval that counts each event once, because the bootstrap understates uncertainty when YES results in a bin are rare.

**Filters and measures.** Binary markets settled YES or NO (tied NFL games settle at 50¢ and are left out), with at least 1,000 contracts of lifetime volume (this keeps 99.7% of MLB games). Prices are grouped in 10¢ bins; each bin compares the average price with the share that resolved YES and its 95% interval. The Brier score is reported next to a reference: always predicting the group's overall YES rate.

## Results

| Group | Avg price | Resolved YES (95% CI) | Gap (pts) | Brier | Reference | Bins with avg price inside CI |
|---|---:|---:|---:|---:|---:|---:|
| MLB games | 57.0¢ | 55.9% (54.0–57.8%) | −1.1 | 0.2441 | 0.2465 | 4 of 4 |
| NBA games | 69.4¢ | 66.4% (63.9–68.7%) | −3.0 | 0.2058 | 0.2233 | 3 of 5 |
| NFL games | 67.2¢ | 65.1% (60.2–69.7%) | −2.1 | 0.2189 | 0.2271 | 5 of 5 |
| CPI | 50.7¢ | 50.1% (38.2–62.0%) | −0.6 | 0.0787 | 0.2500 | 10 of 10 |
| NYC daily high temp | 23.9¢ | 22.7% (20.8–24.7%) | −1.2 | 0.1387 | 0.1756 | 10 of 10 |
| RCP approval | 18.8¢ | 17.7% (13.1–23.4%) | −1.2 | 0.0869 | 0.1454 | 10 of 10 |
| BTC monthly high/low | 1.4¢ | 1.6% (0.0–20.1%) | +0.2 | 0.0146 | 0.0154 | 2 of 2 |

Both bins outside their intervals are NBA (50–59¢, 60–69¢; see the stress test). Brier scores mostly reflect how settled outcomes are a day out (many CPI thresholds are near-certain by then), so they show prices beat the no-information reference everywhere but don't rank categories.

## Robustness: stale and out-of-spread prices

Each series was re-run without markets whose last trade was over 3 hours old at the snapshot or outside the bid-ask.
{: style="margin-bottom: 2pt;"}

- **MLB, NBA and NFL:** results barely move (105, 88 and 2 markets removed; Brier 0.2441 to 0.2439, 0.2058 to 0.2049 and 0.2189 to 0.2180). NBA's 50–59¢ and 60–69¢ gaps (−5.6 and −4.5 in the main sample) are about the same without stale prices, so they get their own stress test.
- **NYC temperature:** 1,950 markets removed; Brier improves from 0.1387 to 0.1335, and the 80–99¢ shortfall disappears. Low-priced bins are unchanged (0–9¢: −0.9 either way).
- **CPI and RCP approval:** too few trades for this check to say much; it removes 370 of 423 CPI and 390 of 1,019 approval markets.

## Longshots and heavy favorites

| Group | Band | Markets | Avg price | Resolved YES | 95% CI | Gap (pts) |
|---|---|---:|---:|---:|---:|---:|
| NBA games | 80¢ and up | 342 | 86.2¢ | 84.2% | 80.0–87.7% | −2.0 |
| NFL games | 80¢ and up | 55 | 84.7¢ | 78.2% | 65.6–87.1% | −6.6 |
| CPI | under 20¢ | 160 | 5.9¢ | 3.8% | 1.1–12.5% | −2.1 |
| CPI | 80¢ and up | 162 | 94.8¢ | 95.1% | 86.3–98.4% | +0.3 |
| NYC daily high temp | under 20¢ | 3,315 | 7.2¢ | 6.5% | 5.4–8.0% | −0.7 |
| NYC daily high temp | 80¢ and up | 93 | 88.5¢ | 80.6% | 71.4–88.4% | −7.9 |
| RCP approval | under 20¢ | 692 | 5.1¢ | 3.2% | 1.4–6.9% | −1.9 |
| RCP approval | 80¢ and up | 41 | 90.5¢ | 90.2% | 75.6–97.7% | −0.3 |
| BTC monthly high/low | under 20¢ | 128 | 1.4¢ | 1.6% | 0.0–20.1% | +0.2 |

Sports show only the favorite side. NFL's 80¢-and-up gap rests on 55 games; its interval contains the price.

## Stress test: NBA favorites at 50–69¢

The two NBA bins were re-tested on the same 815 games (`nba_devig_fee_recheck.py`; full results in `results/nba_overround_fee/2026-11-26/`). **Verdict: the gap doesn't survive** removing the vig, paying fees and correcting for multiple tests.

| Same 815 games (95% CI) | 50–59¢ | 60–69¢ | 50–69¢ pooled |
|---|---:|---:|---:|
| Raw gap, pts | −5.6 | −4.5 | −5.0 |
| De-vigged gap, pts | −4.8 (−9.9 to +0.4) | −3.4 (−8.1 to +1.2) | −4.0 (−7.4 to −0.6) |
| Fade at ask, net of taker fee, $ per $100 | +5.04 (−5.77 to +15.48) | +3.43 (−8.25 to +16.11) | +4.15 (−3.71 to +12.26) |

- **Overround and de-vig.** Both teams' last trades sum to 101.78¢ on average (median 102¢), mostly the bid-ask spread (asks sum to 102.28¢, midpoints to 100.37¢). Dividing by that sum lowers the favorite's price by about 1 point; the power method gives nearly the same gaps (−4.9, −3.7). Re-binned on the de-vigged price, 50–59¢ lands just past zero (−4.8, −9.56 to −0.04), and just inside with the power method (−9.41 to +0.40).
- **Fees, taker vs maker.** The fade buys the cheaper of NO on the favorite or YES on the underdog at the ask, with the taker fee 0.07 × P × (1−P). Before fees it makes +$8.45 per $100 pooled (+$0.26 to +$16.92); the spread and fee take 65% of the raw edge. A maker resting at the bid (fee 0.0175) would make +$12.25 (+$3.81 to +$20.97), but only if every order filled with no adverse selection: an upper bound, on a range chosen after looking.
- **Halves.** By date, the first half shows −0.7 points (−5.7 to +3.9) and the second −7.4 (−12.5 to −2.6). Regular season only: −2.0 (−5.7 to +1.7); the 68 preseason games at 50–69¢ show −16.0.
- **Multiple testing.** The pooled bin was formed after seeing the two. Across the 41 non-NFL bins where the gap was found, the smallest p-value is 0.032 (NBA 50–59¢); Holm and Bonferroni need below 0.00122, so every adjusted p-value is 1.00, and the pooled test's p = 0.020 becomes 0.83. NFL's five bins can only raise these.
- **Fee lookup caveat.** Kalshi's fee schedule PDF returned HTTP 429 (rate limited) on 2026-11-26, so the 0.07 and 0.0175 rates weren't re-read; the API shows NBA games on the standard quadratic fee with maker fees (multiplier 1). At any fee rate from 0.0175 up, no interval excludes zero, so the verdict doesn't hinge on the rate.

## Limitations

- **One horizon** (24h). MLB markets closing in 2025 opened a median of 14h before close, so 4,254 MLB markets (45.5%) had no 24h price; the MLB sample is mostly 2026.
- **Last-trade prices** include the spread and exclude fees, so they aren't exactly the probabilities traders expected; only the NBA stress test prices in the ask and the fee.
- **Choosing the favorite** by the higher of two noisy prices tilts its price up slightly, so favorites can look marginally overpriced.
- **One series per category** (three in sports, two in crypto); results may not hold for other series.
- **NFL is small** (387 games) and excludes preseason, while NBA includes it. **Many bins:** with 46 at 95% confidence, about two misses are expected by chance; there were two.

**What I would test next.** Other horizons (1 hour, 1 week); the bid-ask midpoint instead of the last trade; the full study without NBA preseason games, to match NFL; and more series per category (other cities' temperatures, payrolls, Fed decisions).
