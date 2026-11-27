# Are Kalshi Prices Calibrated? 12,732 Markets, One Apparent NBA Edge, and Why It Didn't Survive

Damian Abrol · Kelley School of Business, Indiana University · October 2026, revised November 2026
{: .byline}

**Bottom line.** Across 12,732 settled markets in sports, economics, weather, politics and crypto, Kalshi prices 24 hours before close track outcomes closely: in 44 of 46 ten-cent price bins, the average price falls inside the 95% interval of the share that resolved YES. Both misses are NBA favorites at 50–69¢ (5.6 and 4.5 points below their price), and a stress test put that gap within noise once the vig, Kalshi's fees and the number of bins tested are accounted for.

![Calibration by category](results/comparison_strip.png)
Each point is a 10¢ price bin (x = average price, y = share resolved YES) with its 95% interval; gray line = perfect calibration; sports show each game's favorite. BTC (two bins, both under 20¢) isn't plotted.
{: .caption}

| Group | Analyzed | Avg price | Resolved YES (95% CI) | Gap (pts) | Brier (reference) |
|---|---|---:|---:|---:|---:|
| MLB games | favorite side of 2,529 games | 57.0¢ | 55.9% (54.0–57.8%) | −1.1 | 0.2441 (0.2465) |
| NBA games | favorite side of 1,498 games | 69.4¢ | 66.4% (63.9–68.7%) | −3.0 | 0.2058 (0.2233) |
| NFL games | favorite side of 387 games | 67.2¢ | 65.1% (60.2–69.7%) | −2.1 | 0.2189 (0.2271) |
| CPI | 423 markets in 64 events | 50.7¢ | 50.1% (38.2–62.0%) | −0.6 | 0.0787 (0.2500) |
| NYC daily high temp | 6,748 markets in 1,778 events | 23.9¢ | 22.7% (20.8–24.7%) | −1.2 | 0.1387 (0.1756) |
| RCP approval | 1,019 markets in 211 events | 18.8¢ | 17.7% (13.1–23.4%) | −1.2 | 0.0869 (0.1454) |
| BTC monthly high/low | 128 markets in 18 events | 1.4¢ | 1.6% (0.0–20.1%) | +0.2 | 0.0146 (0.0154) |

**Method.** Kalshi public API, eight series, markets settled 2021 to October 2026. Price = last trade at or before 24h before close; markets under 1,000 contracts of lifetime volume excluded. MLB, NBA and NFL count each game once, from the favorite's side (the sides are mirror bets; NFL preseason excluded), with Wilson intervals. CPI, NYC temperature, RCP approval and BTC use every market, with event-bootstrap intervals (2,000 resamples, floored at Wilson), because markets in an event are linked. Reference Brier = always predicting the group's YES rate.

### Findings
1. **Sports favorites' overall gaps are mostly the overround.** MLB, NBA and NFL favorites won slightly less often than priced (−1.1, −3.0, −2.1 points), but a game's two sides summed to 100.74¢, 101.78¢ and 101.04¢ on average; net of that, each favorite price (56.6¢, 68.2¢, 66.5¢) is inside its interval.
2. **The largest gap is a stale-price effect.** NYC temperature contracts at 80¢ or more resolved YES 7.9 points less often than priced; without prices over 3h stale or outside the bid-ask, the 80–89¢ and 90–99¢ bins flip from −7.6 and −8.2 to +1.8 and +2.0.
3. **Longshots ran slightly rich, not significantly.** Under 20¢, CPI (5.9¢ vs 3.8%), NYC temperature (7.2¢ vs 6.5%) and RCP approval (5.1¢ vs 3.2%) resolved YES less often than priced, but every interval contains the price.

### Stress test: NBA favorites at 50–69¢
In the same 815 games, removing the vig leaves 50–59¢ at −4.8 points (95% CI −9.9 to +0.4) and 60–69¢ at −3.4 (−8.1 to +1.2). Fading these favorites at the ask, net of the 0.07 taker fee, returns +$4.15 per $100 risked (−$3.71 to +$12.26); a maker filling every order at the bid would make +$12.25 (+$3.81 to +$20.97), an upper bound on a range picked after looking. The gap isn't in the first half of the sample (−0.7 points vs −7.4 in the second), and with Holm or Bonferroni across 41 bins every adjusted p-value is 1.00. Kalshi's fee PDF returned HTTP 429, so fee rates weren't re-read; at any rate from 0.0175 up, no interval excludes zero.

**Limitations.** One horizon (24h); MLB is mostly the 2026 season, as 2025 markets opened a median of 14h before close. Crypto is thin (128 BTC markets in 18 events). Prices are last trades, which include the spread but not fees; only the NBA stress test prices both in. Brier scores reflect how settled outcomes are a day out, so they don't rank categories. NFL is small (387 games) and excludes preseason; NBA includes it. With 46 bins at 95% confidence, about two misses are expected by chance.
