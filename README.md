# Kalshi Calibration Study

**Question:** When a Kalshi contract trades at X¢, does it resolve YES about X% of the time?
Does that hold across categories (sports, economics, politics, weather, crypto) and across
price ranges (e.g., are longshots overpriced)?

All data comes from Kalshi's public market-data API (no login or API key needed).

## Key results

Across 12,732 settled markets in 6,485 events, the average price 24 hours before close falls
inside the 95% interval of the share that resolved YES in **44 of 46 ten-cent price bins**.
Both misses are NBA favorites priced 50–69¢, which won 5.6 and 4.5 points less often than
priced. That was the study's one apparent edge, and it **didn't survive a stress test** (vig,
fees, multiple testing; [below](#stress-test-nba-favorites-at-5069)).

![Calibration by category](results/comparison.png)

| Group | Analyzed | Avg price | Resolved YES (95% CI) | Gap (pts) | Brier (reference) | Bins with price inside CI |
|---|---|---:|---:|---:|---:|---:|
| MLB games | favorite side of 2,529 games | 57.0¢ | 55.9% (54.0–57.8%) | −1.1 | 0.2441 (0.2465) | 4 of 4 |
| NBA games | favorite side of 1,498 games | 69.4¢ | 66.4% (63.9–68.7%) | −3.0 | 0.2058 (0.2233) | 3 of 5 |
| NFL games | favorite side of 387 games | 67.2¢ | 65.1% (60.2–69.7%) | −2.1 | 0.2189 (0.2271) | 5 of 5 |
| CPI | 423 markets in 64 events | 50.7¢ | 50.1% (38.2–62.0%) | −0.6 | 0.0787 (0.2500) | 10 of 10 |
| NYC daily high temp | 6,748 markets in 1,778 events | 23.9¢ | 22.7% (20.8–24.7%) | −1.2 | 0.1387 (0.1756) | 10 of 10 |
| RCP approval | 1,019 markets in 211 events | 18.8¢ | 17.7% (13.1–23.4%) | −1.2 | 0.0869 (0.1454) | 10 of 10 |
| BTC monthly high/low | 128 markets in 18 events | 1.4¢ | 1.6% (0.0–20.1%) | +0.2 | 0.0146 (0.0154) | 2 of 2 |

BTC isn't plotted: all 128 of its markets are priced under 20¢, so its two bins can't show
calibration. Full tables: [`results/comparison.md`](results/comparison.md).

- **Sports favorites' overall gaps are mostly the overround.** A game's two sides summed to
  100.74¢ (MLB), 101.78¢ (NBA) and 101.04¢ (NFL) on average. Divided by that sum, each
  sport's favorite price (56.6¢, 68.2¢, 66.5¢) is inside its interval.
- **The largest gap is a stale-price effect.** NYC temperature contracts at 80¢ or more
  resolved YES 7.9 points less often than priced; without prices over 3h stale or outside the
  bid-ask, the 80–89¢ and 90–99¢ bins flip from −7.6 and −8.2 to +1.8 and +2.0.
- **Longshots ran slightly rich, but not significantly.** Under 20¢, CPI, NYC temperature and
  RCP approval resolved YES 2.1, 0.7 and 1.9 points less often than priced; every interval
  contains the price.

## Stress test: NBA favorites at 50–69¢

The two missed bins were re-tested on the same 815 games with `nba_devig_fee_recheck.py`
(full write-up: [`results/nba_overround_fee/2026-11-26/SUMMARY.md`](results/nba_overround_fee/2026-11-26/SUMMARY.md)).
**Verdict: the gap doesn't survive** removing the vig, paying fees and correcting for
multiple tests.

| Same 815 games (95% CI) | 50–59¢ | 60–69¢ | 50–69¢ pooled |
|---|---:|---:|---:|
| Raw gap, pts | −5.6 | −4.5 | −5.0 |
| De-vigged gap, pts | −4.8 (−9.9 to +0.4) | −3.4 (−8.1 to +1.2) | −4.0 (−7.4 to −0.6) |
| Fade at the ask, net of taker fee, $ per $100 risked | +5.04 (−5.77 to +15.48) | +3.43 (−8.25 to +16.11) | +4.15 (−3.71 to +12.26) |

- **Overround.** Both teams' last trades 24h before close sum to 101.78¢ on average (median
  102¢); most of that is the bid-ask spread (asks sum to 102.28¢, midpoints to 100.37¢).
- **De-vig.** Proportional (favorite ÷ sum of both sides) lowers the favorite's price by about
  1 point; the power method gives nearly the same gaps (−4.9, −3.7). Neither bin's de-vigged
  gap excludes zero. Re-binned on the de-vigged price, 50–59¢ lands just past zero (−4.8,
  −9.56 to −0.04), and just inside with the power method (−9.41 to +0.40).
- **Fees, taker vs maker.** The fade buys the cheaper of NO on the favorite or YES on the
  underdog at the ask, with the taker fee 0.07 × P × (1−P). Before fees it makes +$8.45 per
  $100 pooled (+$0.26 to +$16.92); the spread and fee take 65% of the raw edge. A maker resting
  at the bid (0.0175 fee) would make +$12.25 (+$3.81 to +$20.97), but only if every order
  filled with no adverse selection: an upper bound, on a range chosen after looking.
- **Halves.** By date, the first half shows −0.7 points (−5.7 to +3.9) and the second −7.4
  (−12.5 to −2.6). Regular season only: −2.0 (−5.7 to +1.7); the 68 preseason games at
  50–69¢ show −16.0.
- **Multiple testing.** The pooled bin was formed after seeing the two bins. Across the 41
  non-NFL bins where the gap was first found, the smallest p-value is 0.032 (NBA 50–59¢);
  Holm and Bonferroni need below 0.00122, so every adjusted p-value is 1.00, and the pooled
  test's p = 0.020 becomes 0.83. Adding NFL's five bins can only raise these.
- **Fee lookup caveat.** Kalshi's fee schedule PDF
  (<https://kalshi.com/docs/kalshi-fee-schedule.pdf>) returned HTTP 429 (rate limited) on
  2026-11-26, so the 0.07 taker and 0.0175 maker rates weren't re-read that day. Kalshi's API
  (`GET /series/KXNBAGAME`) shows `fee_type: quadratic_with_maker_fees`, `fee_multiplier: 1`,
  and the [fee rounding docs](https://docs.kalshi.com/getting_started/fee_rounding) describe
  sub-cent rounding, which the script models. At any fee rate from 0.0175 up, no interval
  excludes zero, so the verdict doesn't depend on the exact rate.

A first pass at this check (`nba_overround_fee.py`, outputs in `results/nba_overround_fee/`,
2026-11-10) reached the same conclusion. The 2026-11-26 re-implementation matches it and
corrects two small errors in it, listed in its SUMMARY; neither changes the verdict.

## Read the memo

- **[1-page memo (PDF)](memo_1page.pdf)**: the bottom line, one chart, the category table and
  the stress test
- **[3-page memo (PDF)](memo_3page.pdf)**: the same findings, plus data selection, full method,
  robustness checks, longshots vs. heavy favorites, the full stress test and limitations

Markdown sources: [`memo_1page.md`](memo_1page.md), [`memo_3page.md`](memo_3page.md). Every number
in them comes from the generated files in [`results/`](results/) (checked by `check_memo.py`).

## Data

Settled markets from Kalshi's public API (archived and live endpoints) with hourly candlesticks
(last trade, best YES bid and ask, volume), pulled through October 2026. One series per category,
chosen by screening market metadata ([`results/series_screening.md`](results/series_screening.md)),
plus two more sports:

| Group | Series | Event structure | Analyzed | Markets closing |
|---|---|---|---|---|
| MLB games | `KXMLBGAME` | two teams, one wins | 2,529 games (favorite side) | Apr 2025 – Oct 2026 |
| NBA games | `KXNBAGAME` | two teams, one wins | 1,498 games (favorite side) | Apr 2025 – Oct 2026 |
| NFL games | `KXNFLGAME` | two teams, one wins | 387 games (favorite side) | Sep 2025 – Oct 2026 |
| CPI | `KXCPI` | "CPI above X" thresholds | 423 markets, 64 events | Jul 2021 – Oct 2026 |
| NYC daily high temp | `KXHIGHNY` | ~6 ranges, one wins | 6,748 markets, 1,778 events | Aug 2021 – Oct 2026 |
| RCP approval | `KXAPRPOTUS` | ~9 ranges, one wins | 1,019 markets, 211 events | Oct 2021 – Oct 2026 |
| BTC monthly high/low | `KXBTCMAXMON`, `KXBTCMINMON` | "BTC reaches / falls to X" | 128 markets, 18 events | Jan – Oct 2026 |

**In this repo:** `data/<series>_snapshots.csv` (one row per market with its T−24h price,
quotes and staleness; 5 MB for all series) and `data/KXNBAGAME_candles.csv` (12 MB; the stress
test reads quote times from it). Those are enough to rebuild every chart and table. **Not in
this repo:** the raw API cache (`data/raw/`, about 750 MB) and the other flattened CSVs
(`<series>_markets.csv`, `<series>_candles.csv`, about 88 MB), which `pull_data.py` and
`build_dataset.py` re-create.

## Method

- **Price:** the last trade at or before 24 hours before close, from hourly candles (no later
  trade can leak in). Markets with no trade by then, or under 1,000 contracts of lifetime
  volume, are dropped. Only binary markets that settled YES or NO.
- **Which markets count:** in two-team sports the two markets are mirror bets, so each game is
  counted once, from the favorite's side (the higher T−24h price). Every other series uses
  every market.
- **Bins and intervals:** 10¢ price bins; each compares the average price with the share that
  resolved YES. **MLB, NBA and NFL use 95% Wilson score intervals** (one market per game, so
  every game is its own event). **CPI, NYC temperature, RCP approval and BTC use an event
  bootstrap** (whole events resampled 2,000 times, because markets within an event are linked),
  floored at a Wilson interval that counts each event once.
- **Brier score** next to a no-information reference (always predicting the group's YES rate).
- **Robustness:** every series re-run without prices over 3h stale or outside the bid-ask.

Every choice and the reason for it: [Methodology details](#methodology-details).

## Limitations

- **One horizon (24h).** MLB markets closing in 2025 opened a median of 14h before close, so
  4,254 MLB markets (45.5%) had no 24h price and the MLB sample is mostly the 2026 season.
- **Last-trade prices** include the bid-ask spread and exclude fees; only the NBA stress test
  prices in the ask and the fee.
- **Choosing the favorite** by the higher of two slightly noisy prices tilts its price up a
  little, which can make favorites look marginally overpriced.
- **One series per category** (three in sports, two in crypto); results may not hold for other
  series. Crypto is thin: Kalshi's BTC markets mostly live about an hour, so only the monthly
  high/low series (128 markets, all under 20¢) qualify.
- **NFL is small** (387 games), and its preseason games are excluded while NBA's are included.
- **Many bins.** With 46 bins at 95% confidence, about two misses are expected by chance; there
  were two.
- **Fee coefficients** were not re-read from Kalshi's PDF on 2026-11-26 (see the stress test);
  quotes are top of book from hourly candles, so size at the quote is unknown.

## How to reproduce

Built with Python 3.11.2. Versions are pinned in [`requirements.txt`](requirements.txt); the PDF
export also needs Google Chrome.

```bash
python3.11 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

**From the committed snapshots (no API calls, under a minute):**

```bash
.venv/bin/python compare.py                  # results/comparison.md, .csv, .png, comparison_strip.png
for s in KXMLBGAME KXNBAGAME KXNFLGAME KXCPI KXHIGHNY KXAPRPOTUS KXBTCMAXMON KXBTCMINMON; do
  .venv/bin/python calibration.py $s         # results/<series>_calibration.md, .csv, .png
done
.venv/bin/python nba_devig_fee_recheck.py --out results/nba_overround_fee/rerun   # stress test
.venv/bin/python check_memo.py               # every number in the memos must appear in results/
.venv/bin/python export_pdf.py               # memo_1page.pdf, memo_3page.pdf (fails if length is off)
```

The stress test refuses to write into a non-empty folder, so give it a new `--out`; with the
fixed seed its output matches `results/nba_overround_fee/2026-11-26/` file for file.

**From scratch (re-download everything):** the first full download makes about 26,000 API
requests at Kalshi's rate limit, roughly two hours; re-runs read from the local cache in
`data/raw/` instead of calling the API.

```bash
.venv/bin/python explore_api.py              # step 1: sample responses into samples/
for s in KXMLBGAME KXNBAGAME KXNFLGAME KXCPI KXHIGHNY KXAPRPOTUS KXBTCMAXMON KXBTCMINMON; do
  .venv/bin/python pull_data.py $s           # download (cached) -> data/raw/, data/<series>_markets.csv, _candles.csv
  .venv/bin/python build_dataset.py $s       # T-24h price per market, favorite side marked -> data/<series>_snapshots.csv
  .venv/bin/python data_quality.py $s        # thin/stale/volume report -> results/
done
.venv/bin/python screen_series.py            # how the series were chosen -> results/series_screening.md
# then the commands above
```

Newly settled markets will change the numbers; delete `data/raw/<series>/` to pick them up.

## Project layout

| File | Purpose |
|---|---|
| `kalshi_api.py` | Tiny API client: `get()` with a polite delay + retries, `paginate()` to follow cursors |
| `explore_api.py` | Step 1: fetches and saves sample market + candlestick responses |
| `samples/` | Raw JSON responses from the API, kept so reviewers can see the data shape |
| `pull_data.py` | Step 2: lists settled markets (both endpoints), downloads hourly candles for both sides of every game |
| `build_dataset.py` | Step 2: computes the T-24h price per market and marks each game's favorite; unusable markets kept with a `drop_reason` |
| `data_quality.py` | Step 2: measures how thin/stale the T-24h prices are and what each volume cutoff removes |
| `calibration.py` | Step 3: 10¢-bin calibration table with Wilson or event-bootstrap CIs, Brier score, robustness check, chart |
| `compare.py` | Step 4: every category side by side: summary table, longshots vs. heavy favorites, overround, small-multiples charts |
| `screen_series.py` | Step 4: screens candidate series on market metadata (how the lineup was chosen) |
| `memo_1page.md`, `memo_3page.md` | Step 5: the memos (Markdown source; PDFs alongside) |
| `check_memo.py` | Step 5: fails if a memo contains a number that isn't in the generated results |
| `export_pdf.py` | Step 5: Markdown → HTML → PDF via headless Chrome; checks each memo's page count |
| `nba_devig_fee_recheck.py` | Stress test of the NBA 50–69¢ gap: overround, de-vig, fees, halves, multiple testing → `results/nba_overround_fee/2026-11-26/` |
| `nba_overround_fee.py` | First pass at the same check (2026-11-10) → `results/nba_overround_fee/`; kept because the re-check compares against it |
| `data/` | `<series>_snapshots.csv` and `KXNBAGAME_candles.csv` committed; other CSVs and `data/raw/` re-created by the pipeline |
| `results/` | Reports and charts |

## Project history

- Step 1: project setup + API exploration (`explore_api.py`, sample responses in `samples/`)
- Step 2: data pull for MLB games (`KXMLBGAME`), plus a data-quality check of how often the
  T−24h price comes from a thin or stale trade (`results/KXMLBGAME_data_quality.md`)
- Step 3: calibration analysis + chart for MLB (`results/KXMLBGAME_calibration.md`, `.csv`, `.png`)
- Step 4: expanded to the other series (`results/comparison.md`, `.csv`, `.png`; per-series
  `results/<series>_calibration.md`)
- Step 5: memos for a Kalshi reader (`memo_1page`, `memo_3page`), every number checked by `check_memo.py`
- Follow-up: NFL games (`KXNFLGAME`) added, with preseason games excluded
- Follow-up (Nov 2026): stress test of the NBA 50–69¢ gap; memos retitled and revised around it,
  BTC dropped from the charts (it stays in every table)

## Methodology details

**Snapshot time.** We don't use the final price, because it converges to $0 or $1 at
settlement. We use the price **24 hours before the event closes**, where "event close" is the
`close_time` of the event's last market. Markets that weren't open yet at that point are dropped.
*Exception, added in step 4: markets that close the moment they resolve.* In the BTC "reaches /
falls to $X this month" series (`KXBTCMAXMON`, `KXBTCMINMON`), a market closes as soon as BTC
touches $X, always as YES; 17 of 89 markets checked closed early, all YES. Their `close_time`
therefore reveals the outcome, and "24h before close" would mean "24h before Bitcoin touched $X."
Even the event's last close can be early: in January 2026 BTC fell through every level, so all 8
markets closed early as YES. For these series the snapshot is anchored to Kalshi's **scheduled
end** for the event (`expected_expiration_time`, set in advance: the month's end), and markets
that had already closed by the snapshot are dropped ("closed before T-24h"); whether a market had
already resolved is known at snapshot time, so this doesn't leak the future. Events still in
progress when the data was pulled (October 2026) are dropped the same way. For every other
series, an event's markets close together at a time that doesn't depend on the outcome; MLB
results did not change.

**Snapshot price = last traded price at or before T-24h.** We take hourly candlesticks and use
the closing trade price of the most recent hour, at or before the snapshot, that had a trade.
Hours with no trades have no price, so the last trade carries forward. If a market hasn't traded
at all by T-24h, it's dropped. We record how stale the price is (hours between that trade and
the snapshot) so we can check whether staleness matters.
*Why:* the question is "when a contract trades at X¢", so a real trade price is the most
direct measure. The bid/ask midpoint was rejected because empty order books (bid 0¢ / ask 99¢)
produce a meaningless 50¢.

**One side per game: the favorite.** Each MLB game has two mirror markets ("Team A wins" /
"Team B wins") whose prices sum to about $1. We analyze **the side priced higher at T-24h**,
using its own traded price. Games where either side has no T-24h price are skipped (we can't
tell which side was favored); exact price ties are broken by a coin flip seeded with the event
ticker.
*Why one side:* both sides settle on the same outcome, so counting both would double-count each
game, make the chart symmetric by construction, and make confidence intervals too narrow.
*Why the favorite, not a random side (changed in step 3):* we first picked a random side. In a
two-team game a random side wins 50% of the time by definition, but our draw's chosen sides won
only 47.4% of 2,532 games (2.6 standard errors below 50%). That shortfall showed up as a
negative gap in every well-populated bin (30–69¢), which looked like across-the-board
"overpricing" but was really noise from the coin flip. The favorite rule uses every game once with no coin flip.
The underdog half of the chart (below 50¢) is the mirror image of the favorite half, so it adds
no information.

**NFL preseason games are excluded (decided when NFL was added).** Starters often sit in the
preseason, so it's a different contest from the regular season. Kalshi doesn't flag preseason
markets (no API field or title says so), but the schedule does: the preseason is played in late
July and August, and the regular season starts in September. `build_dataset.py` marks NFL games
scheduled in July or August (the date is in the event ticker: `KXNFLGAME-25AUG07INDBAL` =
Aug 7, 2025) with the drop reason "preseason" (186 markets).
*Inconsistency to know about:* the NBA sample still includes its early-October preseason games,
because they weren't separated out when NBA was added. Dropping them would change the published
NBA numbers, so it's listed as a next step instead. The NBA stress test reports the 50–69¢ gap
with and without them (92 preseason games in the NBA sample).
*Caveat:* picking the higher of two prices that each carry a little noise (e.g., a slightly stale
last trade) tilts the favorite's price slightly upward, which can make favorites look a bit
overpriced. With tight spreads this effect should be small, but it isn't zero, so a small
negative gap for favorites should be read with that in mind.

**Multi-market events: every market, resample whole events (step 4).** Outside two-team sports,
an event holds several linked markets: NYC temperature and RCP approval are split into ranges where
exactly one wins, and CPI and the BTC monthly series are "above X" / "reaches X" thresholds, so if
one is YES the lower ones are too. We analyze **every market with a T-24h price**, and build
confidence intervals with an **event bootstrap**: draw as many events as the series has, with
replacement, recompute each bin's YES rate, repeat 2,000 times, and keep the middle 95%.
*Why:* picking one market per event would leave CPI with ~64 data points and bring back
coin-flip noise; using every market but treating them as independent would make intervals too
narrow. A check with fake data where each event appears 5 times shows the bootstrap keeps the
honest width while a naive Wilson interval shrinks by more than half.
*Floor:* when YES (or NO) results in a bin are rare, the bootstrap can't produce resamples far
from the observed rate, so its interval is too narrow, and it has zero width if every result is
the same. On real data, CPI's 0–9¢ bin (1 YES in 125 markets) got a bootstrap interval narrower
than even a naive interval that ignores the linking. So each bin's interval is **never narrower
than a Wilson interval that counts each event in the bin once**, at the bin's YES rate.

**Calibration table and confidence intervals.** Prices are put in 10¢ bins by whole cents
(0–9¢, 10–19¢, …). For each bin we compare the average price (implied probability) with the
share that resolved YES, with a **95% Wilson score interval** on that share for two-team sports,
where every analyzed market is its own event, and the event bootstrap above for other series.
*Why Wilson:* the textbook normal interval (p ± 1.96·√(p(1−p)/n)) breaks down for small bins
and rates near 0% or 100%, where it can extend below 0% or have zero width. Clopper–Pearson
guarantees coverage but is wider than needed. Wilson is the standard middle ground and fits in
a few lines of code.

**Brier score** = average of (price − outcome)², where outcome is 1 for YES and 0 for NO; lower
is better. It's reported next to a **reference score**: always predicting the sample's overall
YES rate, base × (1 − base). A Brier score only means something compared with a baseline that
uses no price information.

**Minimum volume: 1,000 contracts.** Markets with less lifetime volume are excluded.
*Why:* with fewer than ~1,000 contracts traded (at most ~$1,000 notional), one or two traders can
set the price, so it isn't really a crowd forecast. For MLB, thresholds of 100, 1,000 and
10,000 all keep 99.7–99.8% of games; at 1,000 the only games removed are seven broken markets
(see Data notes).

**Only binary markets that settled YES or NO** (`market_type == "binary"`, `result` in yes/no).

**Thin or stale prices (measured in step 2 before deciding on a filter).** A market can trade
millions of contracts over its life and still have its T-24h price set by one small trade made
hours earlier, because most trading happens close to game time. A lifetime-volume filter doesn't
catch that, so `data_quality.py` measures, for each game:
- *staleness*: hours between the last trade and the snapshot
- *thinness*: contracts traded in the hour that set the price, and in the 24h before the snapshot
- *quotes*: the bid-ask spread at the snapshot, and whether the trade price sits outside it

*Decision (after step 2):* no thin/stale filter on the main results. For MLB (favorite side),
94.2% of T-24h prices are within 1 hour of the last trade and 97.4% of spreads are ≤ 2¢. As a
robustness check, `calibration.py` re-runs the calibration without (a) games whose last trade
sits outside the bid-ask at the snapshot and (b) games whose last trade is more than 3h stale.
*Result for MLB:* removing those 105 games moves the Brier score from 0.2441 to 0.2439 and each
bin's gap by at most 1.4 points (`results/KXMLBGAME_calibration.md`).
*Limitation (step 4):* the check is only informative for series that trade often. In
slow-trading series most markets haven't traded within 3 hours of the snapshot, so it removes
370 of 423 CPI markets and 390 of 1,019 approval markets.

**Overround (two-team sports, step 4).** Either side of a game can be bought, and at T-24h the
two sides' prices add up to slightly more than $1 on average (MLB 100.74¢, NBA 101.78¢, NFL
101.04¢). Part of
any gap between a favorite's price and its win rate is that extra, not a mispricing of the
outcome. `compare.py` reports the favorite's price divided by the sum of both sides ("net of
overround") next to the raw price. For NBA, the stress test goes further: it de-vigs game by
game (proportional and power methods) and prices the fade at the real ask, net of fees.

**Horizon stays at 24h for every series**, so categories are compared at the same distance from
close. For MLB this means the sample is effectively the 2026 season plus the 2025 postseason
(see Data notes); that goes in the memo's limitations.

**Series compared (step 4)**, chosen by screening market metadata (counts, volume, how long
markets are open) for recurring series in each category:

| Category | Group | Series | Why this one |
|---|---|---|---|
| Sports | MLB games | `KXMLBGAME` | Steps 2–3 |
| Sports | NBA games | `KXNBAGAME` | Liquid (median ~2.6M contracts/market); lopsided favorites, which MLB lacks |
| Sports | NFL games | `KXNFLGAME` | Added after step 5; the most liquid sport screened (median ~5.3M contracts/market) |
| Economics | CPI | `KXCPI` | Flagship economic release; monthly since 2021 |
| Weather | NYC daily high temp | `KXHIGHNY` | Largest sample (~1,900 days since 2021) |
| Politics | RCP approval | `KXAPRPOTUS` | Weekly since 2021; most events of the politics candidates |
| Crypto | BTC monthly high/low | `KXBTCMAXMON` + `KXBTCMINMON` | Only crypto series open 24h+ before close; pooled because each is small |

*Crypto caveat:* almost all Kalshi crypto trading is short-horizon. Hourly BTC/ETH markets live
about an hour, daily 5pm BTC markets open 25 hours before close (median volume 0), and the monthly
high/low series have only ~179 markets in 20 events, so crypto intervals will be wide.

## API notes (learned in step 1)

- Base URL: `https://api.elections.kalshi.com/trade-api/v2`
- `GET /historical/cutoff`: markets settled before `market_settled_ts` are only in
  `GET /historical/markets`; newer ones are in `GET /markets?status=settled`. Both filter by
  `series_ticker` and paginate with `cursor`.
- Candlesticks: live markets use `GET /series/{series}/markets/{ticker}/candlesticks`,
  archived markets use `GET /historical/markets/{ticker}/candlesticks`. Both need `start_ts`,
  `end_ts` (unix seconds), and `period_interval` (1, 60, or 1440 minutes).
- **The two candlestick endpoints name the same fields differently:**

  | Field | Live endpoint | Historical endpoint |
  |---|---|---|
  | Closing trade price | `price.close_dollars` | `price.close` |
  | Contracts traded | `volume_fp` | `volume` |
  | Open interest | `open_interest_fp` | `open_interest` |
  | Hour with no trades | `price: {}` | `price.close: null` (`price.previous` = last trade) |

- A candlestick request returns at most **5,000 candles**; a longer window gets a 400. `pull_data.py`
  splits long windows into 4,999-hour chunks.
- Some timestamps include fractional seconds (`2025-11-01T03:20:17.157302Z`); parse with
  `datetime.fromisoformat` or `pd.to_datetime(..., format="ISO8601")`.
- The historical and live market lists can overlap (138 MLB markets appeared in both), so
  `pull_data.py` de-duplicates by ticker.
- All prices are dollar strings (e.g., `"0.5700"` = 57¢); volumes are contract counts as strings.
- Rate limit is documented as ~20 reads/sec on the basic tier, but unauthenticated candlestick
  requests hit 429s at about 4 requests/sec total (seen when running 3 downloads in parallel).
  A 429 has no Retry-After header, so the client backs off exponentially (1s, 2s, 4s, … up to
  8 retries). Parallel downloads barely help; run series one or two at a time.
- The unfiltered historical feed is mostly multi-leg parlay markets (`KXMVE...` tickers),
  so all pulls are filtered by `series_ticker`.

## Data notes: MLB (`KXMLBGAME`)

- **2025 regular-season markets opened only ~11–14 hours before close** (median), so they have no
  T-24h price; 92–99% of games each month from April to September 2025 are dropped for "not open at T-24h".
  From the 2025 postseason on, markets open ~3 days (~74h) before close. The T-24h sample is
  therefore essentially the 2026 regular season plus the 2025 postseason.
- Seven markets for games on Apr 18, 2025 opened *after* the game was played, closed in March 2026,
  and traded 7–117 contracts. The 1,000-contract minimum removes them.
- Of 4,679 games, 4,675 have exactly one market that settled YES; 4 have both sides settled NO.
- At T-24h, MLB prices sit almost entirely between 30¢ and 70¢, so MLB alone can't test
  how longshots (< 20¢) or heavy favorites (> 80¢) are priced.

## Data notes: NFL (`KXNFLGAME`)

- **Kalshi's NFL game markets start with the 2025 preseason** (Hall of Fame game, Jul 31, 2025).
  No older NFL game series exists; the only legacy (non-`KX`) NFL series is TV ratings
  (`NFLVIEW`). Pulled Oct 27, 2026: 489 games, i.e., the 2025 preseason, all 272 regular-season
  games, the playoffs through the conference championships, the 2026 preseason, and the 2026
  season through Oct 26.
- **The Super Bowl isn't in this series**, so the 2025 season stops at the conference championships.
- **Ties settle as "scalar" at 50¢ for both sides** (7 games: 5 preseason, plus Green Bay at
  Dallas on Sep 28, 2025 and NY Giants vs Washington on Oct 11, 2026). The YES/NO-only rule
  drops them.
- After dropping preseason (186 markets) and 2 games with no trade by T-24h, 387 games are analyzed.
  Markets open about 12 days before close (median ~290–300h), so every game has a T-24h price
  window, and the prices are fresh: 100% within 1 hour of the last trade, 99.7% of spreads ≤ 2¢.
