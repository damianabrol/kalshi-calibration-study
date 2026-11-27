"""NBA favorites 50–69¢: does the gap survive the overround and Kalshi's fees? (re-check, 2026-11-26)

Independent re-implementation of the follow-up first run on 2026-11-10 (`nba_overround_fee.py`). That
run's outputs in results/nba_overround_fee/*.csv|png|md are left untouched; this script writes only to
its own folder and refuses to write into a non-empty one unless --force is given.

Usage:  .venv/bin/python nba_devig_fee_recheck.py [--out DIR] [--force]
Reads   data/KXNBAGAME_snapshots.csv (both teams' markets per game, from build_dataset.py)
        data/<series>_snapshots.csv for the other study series (multiple-comparisons family only)
        results/comparison.csv (only to check that the 41-bin family is reproduced exactly)
Writes  DIR/ (default results/nba_overround_fee/2026-11-26/)

Same definitions as the study (build_dataset.py, calibration.py):
  * price = last trade at or before T-24h; bid/ask = best YES quotes at the close of the latest hourly
    candle at or before T-24h
  * favorite = the side with the higher last-trade price (seeded coin flip on exact ties)
  * 10¢ bins by whole cents; event bootstrap, 2,000 resamples, seed 42, never narrower than Wilson.
    With one favorite per game every game is its own event.
"""

import argparse
import math
from datetime import date
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from calibration import (AXIS, GRID, INK, INK_SECONDARY, MAX_STALENESS_HOURS, MIN_VOLUME, MUTED,
                         N_BOOTSTRAP, SEED, SURFACE, calibration_table, load_games, style_axes,
                         wilson_interval)
from compare import GROUPS

SERIES = "KXNBAGAME"
DEFAULT_OUT = Path("results/nba_overround_fee/2026-11-26")
FOCUS = (50, 60)                       # the two bins under scrutiny (50-59¢, 60-69¢)
POOLED = "50-69¢ pooled"

# --- Fees (parameters; see SUMMARY.md for sources) ---------------------------------------------
# Kalshi general fee: fee = round_up(M x rate x C x P x (1 - P)), P = price paid, C = contracts.
#   taker rate 0.07, maker rate 0.0175 (maker fees only on series that charge them).
# GET /series/KXNBAGAME (2026-11-26): fee_type "quadratic_with_maker_fees", fee_multiplier 1;
# GET /series/fee_changes?series_ticker=KXNBAGAME: no changes on record.
# Rounding (docs.kalshi.com/getting_started/fee_rounding): model fee rounded up to $0.000001, balances
# aligned to $0.0001 (direct members) or $0.01 (non-direct), with a per-order accumulator that rebates
# rounding overpayment across fills. "cent_per_order" with 100-contract orders is within 0.01¢ per contract
# of that; 1-contract orders rounded up to the cent are the worst case.
FEE_SCHEDULE_URL = "https://kalshi.com/docs/kalshi-fee-schedule.pdf"
FEE_ROUNDING_URL = "https://docs.kalshi.com/getting_started/fee_rounding"
SERIES_API_URL = "https://api.elections.kalshi.com/trade-api/v2/series/KXNBAGAME"
TAKER_RATE = 0.07
MAKER_RATE = 0.0175
FEE_MULTIPLIER = 1.0
ORDER_CONTRACTS = 100
FEE_RATES_SENSITIVITY = (0.0, 0.0175, 0.035, 0.07, 0.105, 0.14)

# NBA opening nights in the data (Kalshi doesn't flag preseason). October games dated before these are
# preseason. 2025: OKC-HOU and LAL-GSW on Oct 21 after a 3-day gap; 2026: Oct 20 after a 3-day gap.
OPENING_NIGHT = {2025: date(2025, 10, 21), 2026: date(2026, 10, 20)}

FAMILY_EXCLUDE = {"NFL games"}         # the published 41-bin family excludes NFL
FAMILY_SIZE = 41
ALPHA = 0.05

MONTHS = {m: i for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP",
                                       "OCT", "NOV", "DEC"], start=1)}
BLUE, ORANGE = "#2a78d6", "#eb6834"   # dataviz reference palette, categorical slots 1 and 2 (light)


# =============================================================================== data

def game_date(event_ticker):
    """KXNBAGAME-25OCT21HOUOKC -> date(2025, 10, 21) (the scheduled game date in the ticker)."""
    code = event_ticker.split("-")[1]
    return date(2000 + int(code[:2]), MONTHS[code[2:5]], int(code[5:7]))


def season_of(d):
    y = d.year if d.month >= 8 else d.year - 1
    return f"{y}-{str(y + 1)[2:]}"


def is_preseason(d):
    opener = OPENING_NIGHT.get(d.year)
    return bool(d.month == 10 and opener is not None and d < opener)


def devig_power(a, b, iters=200):
    """Power de-vig: the k with a^k + b^k = 1 (bisection; the sum falls as k rises), returns a^k.
    Works for overround above or below zero (k > 1 or k < 1)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    lo, hi = np.full_like(a, 1e-4), np.full_like(a, 100.0)
    for _ in range(iters):
        k = (lo + hi) / 2
        above = a**k + b**k > 1
        lo, hi = np.where(above, k, lo), np.where(above, hi, k)
    return a ** ((lo + hi) / 2)


def add_devig(df):
    df["overround"] = df["p_fav"] + df["p_dog"] - 1
    df["devig_prop"] = df["p_fav"] / (df["p_fav"] + df["p_dog"])
    df["devig_power"] = devig_power(df["p_fav"], df["p_dog"])
    return df


def load_pairs():
    """One row per analyzed game: the favorite (exactly as in the study) and its opponent."""
    snaps = pd.read_csv(f"data/{SERIES}_snapshots.csv")
    snaps["drop_reason"] = snaps["drop_reason"].fillna("")
    fav = load_games(SERIES)                                    # analyzed favorites, volume >= MIN_VOLUME
    opp = snaps[snaps["event_ticker"].isin(fav["event_ticker"]) & ~snaps["ticker"].isin(fav["ticker"])]
    assert opp["event_ticker"].is_unique and len(opp) == len(fav), "need exactly one opponent per game"
    g = fav.merge(opp, on="event_ticker", suffixes=("_fav", "_dog"), validate="one_to_one")
    assert (g["drop_reason_dog"] == "").all(), "opponent must be priced at T-24h"
    assert (g["snapshot_time_fav"] == g["snapshot_time_dog"]).all(), "both sides priced at the same time"
    assert (g["resolved_yes_fav"] + g["resolved_yes_dog"] == 1).all(), "exactly one side settles YES"
    assert (g["price_fav"] >= g["price_dog"]).all(), "favorite = higher last trade"

    gd = g["event_ticker"].map(game_date)
    df = pd.DataFrame({
        "event_ticker": g["event_ticker"], "fav_ticker": g["ticker_fav"], "dog_ticker": g["ticker_dog"],
        "game_date": gd, "close_time": g["close_time_fav"], "snapshot_time": g["snapshot_time_fav"],
        "title": g["title_fav"], "won": g["resolved_yes_fav"].astype(int),
        "p_fav": g["price_fav"], "p_dog": g["price_dog"],
        "fav_bid": g["bid_fav"], "fav_ask": g["ask_fav"], "dog_bid": g["bid_dog"], "dog_ask": g["ask_dog"],
        "fav_stale_h": g["staleness_hours_fav"], "dog_stale_h": g["staleness_hours_dog"],
        "fav_volume": g["volume_fav"], "dog_volume": g["volume_dog"],
    })
    df["season"] = df["game_date"].map(season_of)
    df["preseason"] = df["game_date"].map(is_preseason)
    df["playoffs"] = df["title"].str.match(r"^Game \d")
    df["fresh_both"] = ((df["fav_stale_h"] <= MAX_STALENESS_HOURS) & (df["dog_stale_h"] <= MAX_STALENESS_HOURS)
                        & df["p_fav"].between(df["fav_bid"], df["fav_ask"])
                        & df["p_dog"].between(df["dog_bid"], df["dog_ask"]))
    df["overround_ask"] = df["fav_ask"] + df["dog_ask"] - 1        # cost of buying both YES sides, minus $1
    df["overround_mid"] = (df["fav_bid"] + df["fav_ask"] + df["dog_bid"] + df["dog_ask"]) / 2 - 1
    age = quote_age_hours(snaps)
    df["fav_quote_age_h"], df["dog_quote_age_h"] = df["fav_ticker"].map(age), df["dog_ticker"].map(age)
    return add_devig(df).sort_values("event_ticker").reset_index(drop=True)


def quote_age_hours(snaps):
    """Hours between the snapshot and the end of the hourly candle whose closing quotes are used as bid/ask."""
    candles = pd.read_csv(f"data/{SERIES}_candles.csv", usecols=["ticker", "end_period_ts"])
    snap_ts = pd.to_datetime(snaps.set_index("ticker")["snapshot_time"], format="ISO8601").astype("int64") // 10**9
    candles = candles[candles["end_period_ts"] <= candles["ticker"].map(snap_ts)]
    return (snap_ts - candles.groupby("ticker")["end_period_ts"].max()) / 3600


def mid_based(df):
    """Robustness: choose the favorite and de-vig on bid/ask midpoints instead of last trades.
    Every side-specific column is swapped for games whose favorite changes."""
    mid_f = (df["fav_bid"] + df["fav_ask"]) / 2
    mid_d = (df["dog_bid"] + df["dog_ask"]) / 2
    swap = (mid_d > mid_f).to_numpy()
    out = df.copy()
    for a, b in [("fav_bid", "dog_bid"), ("fav_ask", "dog_ask"), ("fav_ticker", "dog_ticker"),
                 ("fav_stale_h", "dog_stale_h"), ("fav_volume", "dog_volume")]:
        out[a], out[b] = np.where(swap, df[b], df[a]), np.where(swap, df[a], df[b])
    out["won"] = np.where(swap, 1 - df["won"], df["won"])
    out["p_fav"] = np.maximum(mid_f, mid_d)
    out["p_dog"] = np.minimum(mid_f, mid_d)
    return add_devig(out), int(swap.sum())


def bin_low(x):
    return (np.round(np.asarray(x, float) * 100).astype(int) // 10 * 10).clip(max=90)


# ========================================================================= statistics

def norm_sf(z):
    return 0.5 * math.erfc(z / math.sqrt(2))


def make_draws(n, seed=SEED):
    """Event bootstrap resample counts, same scheme as calibration.event_bootstrap_intervals."""
    rng = np.random.default_rng(seed)
    return rng.multinomial(n, np.full(n, 1 / n), size=N_BOOTSTRAP)


def boot_mean(draws, values, mask):
    m = np.asarray(mask, float)
    with np.errstate(invalid="ignore", divide="ignore"):
        return (draws @ (np.asarray(values, float) * m)) / (draws @ m)


def pct_ci(dist):
    lo, hi = np.nanpercentile(dist, [2.5, 97.5])
    return float(lo), float(hi)


def boot_p(dist, null=0.0):
    """Two-sided bootstrap p-value: twice the smaller share of resamples on either side of the null."""
    d = dist[~np.isnan(dist)]
    return float(min(1.0, 2 * min((d <= null).mean(), (d >= null).mean())))


def score_p(rate, price, n):
    """The test a Wilson interval inverts: price inside the 95% Wilson CI  <=>  p >= 0.05."""
    if price <= 0 or price >= 1:
        return 1.0 if rate == price else 0.0
    return 2 * norm_sf(abs(rate - price) / math.sqrt(price * (1 - price) / n))


def poisson_binomial_p(won, prob):
    """H0: each game won with its own stated probability (normal approximation)."""
    won, prob = np.asarray(won, float), np.asarray(prob, float)
    z = (won.sum() - prob.sum()) / math.sqrt((prob * (1 - prob)).sum())
    return z, 2 * norm_sf(abs(z))


def holm(p):
    p = np.asarray(p, float)
    order, m = np.argsort(p), len(p)
    adj, running = np.empty(m), 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * p[i]))
        adj[i] = running
    return adj


# ============================================================================= step 1

PRICE_COLS = {"raw": "p_fav", "devig": "devig_prop", "power": "devig_power"}


def groups_for(df, bin_by):
    b = bin_low(df[bin_by])
    groups = [(f"{lo}-{lo + 9}¢", b == lo) for lo in sorted(set(b))]
    groups.append((POOLED, np.isin(b, FOCUS)))
    return groups


def calibration_rows(df, bin_by, draws):
    """Per bin: n, mean raw / de-vigged prices, win rate (study-style CI), gaps with bootstrap CIs."""
    won = df["won"].to_numpy(float)
    rows = []
    for label, mask in groups_for(df, bin_by):
        g = df[mask]
        n, wins = len(g), int(g["won"].sum())
        rate = wins / n
        w_lo, w_hi = wilson_interval(wins, n)
        rate_b = boot_mean(draws, won, mask)
        b_lo, b_hi = pct_ci(rate_b)
        r_lo, r_hi = min(b_lo, w_lo), max(b_hi, w_hi)       # study: never narrower than Wilson
        row = {"binned_by": bin_by, "bin": label, "n_events": n, "wins": wins,
               "mean_raw_price": g["p_fav"].mean(), "mean_devig_prob": g["devig_prop"].mean(),
               "mean_devig_power": g["devig_power"].mean(), "mean_overround": g["overround"].mean(),
               "win_rate": rate, "win_rate_ci_low": r_lo, "win_rate_ci_high": r_hi}
        for name, col in PRICE_COLS.items():
            mean_p = g[col].mean()
            gap_b = (rate_b - boot_mean(draws, df[col], mask)) * 100
            lo, hi = pct_ci(gap_b)
            lo, hi = min(lo, (w_lo - mean_p) * 100), max(hi, (w_hi - mean_p) * 100)
            z, p_pb = poisson_binomial_p(g["won"], g[col])
            row.update({
                f"{name}_gap_pts": (rate - mean_p) * 100, f"{name}_gap_ci_low": lo, f"{name}_gap_ci_high": hi,
                f"{name}_price_inside_win_ci": bool(r_lo <= mean_p <= r_hi),
                f"{name}_p_score": score_p(rate, mean_p, n), f"{name}_p_boot": boot_p(gap_b),
                f"{name}_p_poisson_binomial": p_pb,
            })
        rows.append(row)
    return pd.DataFrame(rows)


def overround_tables(df):
    cols = {"last trades (as in the study)": "overround",
            "asks (cost to buy both YES sides)": "overround_ask",
            "bid/ask midpoints": "overround_mid"}
    q = [0.01, 0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95, 0.99]
    rows = []
    for name, c in cols.items():
        x = df[c] * 100
        r = {"overround_from": name, "n_games": len(x), "mean_cents": x.mean(), "sd_cents": x.std(),
             "min_cents": x.min()}
        r.update({f"p{int(k * 100):02d}_cents": x.quantile(k) for k in q})
        r.update({"max_cents": x.max(), "share_below_0": (x < -1e-9).mean(), "share_0": (x.abs() <= 1e-9).mean(),
                  "share_above_0": (x > 1e-9).mean()})
        rows.append(r)
    dist = pd.DataFrame(rows)
    hist = (df["overround"] * 100).round().astype(int).value_counts().sort_index()
    hist = hist.rename_axis("overround_cents_last_trades").reset_index(name="games")
    hist["share"] = hist["games"] / len(df)
    cents = df.assign(raw_bin=bin_low(df["p_fav"]), fav_spread=df["fav_ask"] - df["fav_bid"])
    by_bin = cents.groupby("raw_bin").agg(
        games=("overround", "size"), mean_overround_cents=("overround", "mean"),
        median_overround_cents=("overround", "median"), mean_ask_overround_cents=("overround_ask", "mean"),
        mean_mid_overround_cents=("overround_mid", "mean"), mean_fav_spread_cents=("fav_spread", "mean"))
    by_bin.loc[:, by_bin.columns != "games"] *= 100
    return dist, hist, by_bin.reset_index()


# ============================================================================= step 2

def fee_per_contract(price, rate, contracts=ORDER_CONTRACTS, rounding="cent_per_order"):
    """Kalshi quadratic fee per contract for an order of `contracts` at `price` ($)."""
    model = FEE_MULTIPLIER * rate * np.asarray(price, float) * (1 - np.asarray(price, float))
    if rounding == "none":
        return model
    if rounding == "cent_per_order":
        return np.ceil(np.round(model * contracts * 100, 9)) / 100 / contracts
    raise ValueError(rounding)


def routes(df):
    """Price paid per contract for a trade that pays $1 if the favorite loses.
    taker: the cheaper of NO on the favorite at its NO ask (= 1 - favorite YES bid) and YES on the
           underdog at its YES ask (both quotes known at T-24h)
    maker: resting at the best bid on the cheaper route (assumes a fill with no adverse selection: upper bound)
    last_trade: 1 - favorite's last trade, no fee (what the raw calibration gap implicitly assumes)
    devig_fair: 1 - de-vigged probability, no fee (what the de-vigged gap implicitly assumes)"""
    return {
        "taker": (np.minimum(1 - df["fav_bid"], df["dog_ask"]), TAKER_RATE),
        "taker_no_on_favorite": (1 - df["fav_bid"], TAKER_RATE),
        "taker_yes_on_underdog": (df["dog_ask"], TAKER_RATE),
        "taker_before_fees": (np.minimum(1 - df["fav_bid"], df["dog_ask"]), 0.0),
        "maker_upper_bound": (np.minimum(1 - df["fav_ask"], df["dog_bid"]), MAKER_RATE),
        "last_trade_no_fee": (1 - df["p_fav"], 0.0),
        "devig_fair_no_fee": (1 - df["devig_prop"], 0.0),
    }


def ev_stats(df, draws, groups, price, rate, contracts, rounding):
    price = np.asarray(price, float)
    payoff = (1 - df["won"]).to_numpy(float)
    fee = fee_per_contract(price, rate, contracts, rounding) if rate else np.zeros_like(price)
    ev = payoff - price - fee                          # $ per contract
    ret = ev / (price + fee)                           # $ per $1 risked, equal dollars per game
    out = []
    for label, mask in groups:
        m = np.asarray(mask)
        if not m.any():
            continue
        ev_b, ret_b = boot_mean(draws, ev, m), boot_mean(draws, ret, m)
        tot_b = (draws @ (ev * m)) / (draws @ ((price + fee) * m))
        e_lo, e_hi = pct_ci(ev_b)
        r_lo, r_hi = pct_ci(ret_b)
        t_lo, t_hi = pct_ci(tot_b)
        out.append({"bin": label, "n_events": int(m.sum()), "mean_price_paid": price[m].mean(),
                    "mean_fee": fee[m].mean(), "fav_loss_rate": payoff[m].mean(),
                    "ev_per_contract_cents": ev[m].mean() * 100, "ev_ci_low_cents": e_lo * 100,
                    "ev_ci_high_cents": e_hi * 100,
                    "net_per_100_risked": ret[m].mean() * 100, "per_100_ci_low": r_lo * 100,
                    "per_100_ci_high": r_hi * 100, "p_boot_per_100": boot_p(ret_b),
                    "net_per_100_one_contract_each": ev[m].sum() / (price[m] + fee[m]).sum() * 100,
                    "one_contract_each_ci_low": t_lo * 100, "one_contract_each_ci_high": t_hi * 100})
    return out


def ev_table(df, draws, bin_by="p_fav"):
    groups = groups_for(df, bin_by)
    rows = []
    for route, (price, rate) in routes(df).items():
        settings = [(ORDER_CONTRACTS, "cent_per_order")]
        if rate and route.startswith(("taker", "maker")):
            settings += [(1, "cent_per_order"), (1, "none")]
        for contracts, rounding in settings:
            for r in ev_stats(df, draws, groups, price, rate, contracts, rounding):
                rows.append({"route": route, "fee_rate": rate, "contracts_per_order": contracts,
                             "rounding": rounding, **r})
    return pd.DataFrame(rows)


def fee_sensitivity(df, draws):
    """Taker route at a range of fee rates, plus the break-even fee rate."""
    price = np.minimum(1 - df["fav_bid"], df["dog_ask"]).to_numpy(float)
    payoff = (1 - df["won"]).to_numpy(float)
    b = bin_low(df["p_fav"])
    groups = [("50-59¢", b == 50), ("60-69¢", b == 60), (POOLED, np.isin(b, FOCUS))]
    rows = []
    for rate in FEE_RATES_SENSITIVITY:
        for r in ev_stats(df, draws, groups, price, rate, ORDER_CONTRACTS, "cent_per_order"):
            rows.append({"fee_rate": rate, **r})
    out = pd.DataFrame(rows)
    be = {}
    for label, mask in groups:
        m = np.asarray(mask)
        be[label] = (payoff[m] - price[m]).mean() / (price[m] * (1 - price[m])).mean()
    out["break_even_fee_rate"] = out["bin"].map(be)
    return out


# ============================================================================= step 3

def subsets(df):
    out = [("all games", df)]
    out += [(f"season {s}", df[df["season"] == s]) for s in sorted(df["season"].unique())]
    med = sorted(df["game_date"])[len(df) // 2]
    out += [(f"first half by date (games before {med})", df[df["game_date"] < med]),
            (f"second half by date (games {med} on)", df[df["game_date"] >= med])]
    reg = df[~df["preseason"]]
    rmed = sorted(reg["game_date"])[len(reg) // 2]
    out += [("preseason only", df[df["preseason"]]),
            ("excluding preseason", reg),
            (f"excluding preseason, first half (before {rmed})", reg[reg["game_date"] < rmed]),
            (f"excluding preseason, second half ({rmed} on)", reg[reg["game_date"] >= rmed]),
            ("regular season only (no preseason, no playoffs)", reg[~reg["playoffs"]]),
            (f"both sides' last trade inside bid-ask and <= {MAX_STALENESS_HOURS}h stale", df[df["fresh_both"]])]
    mid, swapped = mid_based(df)
    out.append((f"mid-based favorite and de-vig ({swapped} games change favorite)", mid))
    return out, med, rmed


def robustness_table(df):
    rows = []
    subs, med, rmed = subsets(df)
    for name, sub in subs:
        sub = sub.reset_index(drop=True)
        draws = make_draws(len(sub))
        cal = calibration_rows(sub, "p_fav", draws).set_index("bin")
        b = bin_low(sub["p_fav"])
        groups = [("50-59¢", b == 50), ("60-69¢", b == 60), (POOLED, np.isin(b, FOCUS))]
        price = np.minimum(1 - sub["fav_bid"], sub["dog_ask"])
        ev = {r["bin"]: r for r in ev_stats(sub, draws, groups, price, TAKER_RATE, ORDER_CONTRACTS, "cent_per_order")}
        for label, _ in groups:
            if label not in cal.index:
                continue
            c, e = cal.loc[label], ev[label]
            rows.append({"subset": name, "bin": label, "n_events": int(c["n_events"]),
                         "mean_raw_price": c["mean_raw_price"], "mean_devig_prob": c["mean_devig_prob"],
                         "win_rate": c["win_rate"], "raw_gap_pts": c["raw_gap_pts"],
                         "devig_gap_pts": c["devig_gap_pts"], "devig_gap_ci_low": c["devig_gap_ci_low"],
                         "devig_gap_ci_high": c["devig_gap_ci_high"], "devig_p_score": c["devig_p_score"],
                         "devig_p_boot": c["devig_p_boot"],
                         "taker_net_per_100": e["net_per_100_risked"], "taker_per_100_ci_low": e["per_100_ci_low"],
                         "taker_per_100_ci_high": e["per_100_ci_high"]})
    return pd.DataFrame(rows), med, rmed


def family_table(nba_cal_raw):
    """The study's 41 bins (comparison groups minus NFL), each with the p-value of the test the published
    interval inverts, then Bonferroni and Holm.
      one market per event (MLB, NBA): Wilson score test (the published interval is Wilson)
      multi-market series: max(event-bootstrap p, Wilson score p on events in the bin) - the published
      interval is the event-bootstrap percentile interval widened to at least that Wilson interval
    The published intervals are reproduced first (same seed and resampling) and checked against
    results/comparison.csv."""
    published = pd.read_csv("results/comparison.csv")
    rows = []
    for name, category, tickers in GROUPS:
        if name in FAMILY_EXCLUDE:
            continue
        games = pd.concat([load_games(t) for t in tickers], ignore_index=True)
        table = calibration_table(games)
        pub = published[published["group"] == name].set_index("bin")
        assert np.allclose(table.set_index("bin")[["avg_price", "yes_rate", "ci_low", "ci_high"]].to_numpy(),
                           pub.loc[table["bin"], ["avg_price", "yes_rate", "ci_low", "ci_high"]].to_numpy()), name
        games = games.assign(bin_low=(games["price"] * 100).round().astype(int) // 10 * 10)
        one_per_event = games["event_ticker"].is_unique
        if not one_per_event:   # reproduce calibration.event_bootstrap_intervals exactly
            pv = games.pivot_table(index="event_ticker", columns="bin_low", values="resolved_yes",
                                   aggfunc=["count", "sum"], fill_value=0)
            n_mat, y_mat = pv["count"].to_numpy(), pv["sum"].to_numpy()
            rng = np.random.default_rng(SEED)
            draws = rng.multinomial(len(n_mat), np.full(len(n_mat), 1 / len(n_mat)), size=N_BOOTSTRAP)
            with np.errstate(invalid="ignore", divide="ignore"):
                rates = (draws @ y_mat) / (draws @ n_mat)
            col = {b: i for i, b in enumerate(pv["count"].columns)}
        for r in table.itertuples():
            g = games[games["bin_low"] == r.bin_low]
            if one_per_event:
                p, how = score_p(r.yes_rate, r.avg_price, r.n), "Wilson score test (games)"
            else:
                p_b = boot_p(rates[:, col[r.bin_low]], null=r.avg_price)
                p_w = score_p(r.yes_rate, r.avg_price, g["event_ticker"].nunique())
                p, how = max(p_b, p_w), "max(event-bootstrap p, Wilson score p on events)"
            rows.append({"group": name, "bin": r.bin, "n": r.n, "events": r.events, "avg_price": r.avg_price,
                         "yes_rate": r.yes_rate, "ci_low": r.ci_low, "ci_high": r.ci_high, "gap_pts": r.gap_pts,
                         "price_in_ci": r.price_in_ci, "p_method": how, "p_published_test": p})
    fam = pd.DataFrame(rows)
    assert len(fam) == FAMILY_SIZE, len(fam)
    dv = nba_cal_raw.set_index("bin")
    fam["p_nba_devigged"] = [dv.loc[b, "devig_p_score"] if g == "NBA games" else p
                             for g, b, p in zip(fam["group"], fam["bin"], fam["p_published_test"])]
    for col in ("p_published_test", "p_nba_devigged"):
        tag = col[2:]
        fam[f"bonferroni_{tag}"] = np.minimum(1.0, fam[col] * FAMILY_SIZE)
        fam[f"holm_{tag}"] = holm(fam[col])
    return fam


# ============================================================================== chart

def plot(cal, ev_taker, n_games, path):
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["font.sans-serif"] = ["Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans"]
    fig = plt.figure(figsize=(6.4, 13.0), facecolor=SURFACE)
    top = fig.add_axes([0.14, 0.535, 0.78, 0.384])      # 0.78 * 6.4 = 0.384 * 13.0: square, 45° is 45°
    mid = fig.add_axes([0.14, 0.285, 0.78, 0.17])
    bot = fig.add_axes([0.14, 0.05, 0.78, 0.17])

    t = cal[cal["bin"] != POOLED]
    style_axes(top)
    top.plot([40, 100], [40, 100], color=MUTED, linewidth=1, zorder=1)
    top.text(68, 69.2, "Perfect calibration", rotation=45, rotation_mode="anchor", color=MUTED,
             fontsize=9, ha="center", va="bottom")
    y = t["win_rate"].to_numpy() * 100
    err = [y - t["win_rate_ci_low"].to_numpy() * 100, t["win_rate_ci_high"].to_numpy() * 100 - y]
    xr, xd = t["mean_raw_price"].to_numpy() * 100, t["mean_devig_prob"].to_numpy() * 100
    for a, b, yy in zip(xr, xd, y):
        top.plot([a, b], [yy, yy], color=AXIS, linewidth=1.5, zorder=2)
    top.errorbar(xd, y, yerr=err, fmt="none", ecolor=BLUE, elinewidth=1.5, zorder=2)
    top.scatter(xr, y, s=64, color=ORANGE, edgecolor=SURFACE, linewidth=2, zorder=4, label="Raw last-trade price")
    top.scatter(xd, y, s=64, color=BLUE, edgecolor=SURFACE, linewidth=2, zorder=4, label="De-vigged (proportional)")
    top.annotate("Raw", (xr[0], y[0]), xytext=(8, 0), textcoords="offset points", color=INK_SECONDARY,
                 fontsize=9, va="center")
    top.annotate("De-vigged", (xd[0], y[0]), xytext=(-8, 0), textcoords="offset points", color=INK_SECONDARY,
                 fontsize=9, va="center", ha="right")
    top.set_xlim(40, 100)
    top.set_ylim(40, 100)
    top.set_xticks(range(40, 101, 10))
    top.set_yticks(range(40, 101, 10))
    top.set_xlabel("Favorite's probability 24h before close (%) · games binned by raw price",
                   color=INK_SECONDARY, fontsize=9.5)
    top.set_ylabel("Favorite won (%)", color=INK_SECONDARY, fontsize=10)
    top.legend(frameon=False, fontsize=9, loc="upper left", labelcolor=INK_SECONDARY)

    labels = cal["bin"].str.replace(" pooled", "\npooled").tolist()
    x = np.arange(len(cal), dtype=float)
    x[-1] += 0.4                                        # set the post-hoc pooled bin apart
    style_axes(mid)
    mid.grid(axis="x", visible=False)
    mid.axhline(0, color=AXIS, linewidth=1, zorder=1)
    for name, color, dx in [("raw", ORANGE, -0.12), ("devig", BLUE, 0.12)]:
        v = cal[f"{name}_gap_pts"].to_numpy()
        lo, hi = cal[f"{name}_gap_ci_low"].to_numpy(), cal[f"{name}_gap_ci_high"].to_numpy()
        mid.errorbar(x + dx, v, yerr=[v - lo, hi - v], fmt="o", color=color, elinewidth=1.5, markersize=7,
                     markeredgecolor=SURFACE, markeredgewidth=1.5, zorder=3,
                     label="Raw price" if name == "raw" else "De-vigged")
    mid.set_xticks(x, labels)
    mid.set_xlim(-0.5, x[-1] + 0.5)
    mid.set_ylabel("Won minus priced (pts)", color=INK_SECONDARY, fontsize=10)
    mid.legend(frameon=False, fontsize=8.5, loc="upper left", labelcolor=INK_SECONDARY, ncol=2)

    e = ev_taker.set_index("bin").loc[cal["bin"]]
    style_axes(bot)
    bot.grid(axis="x", visible=False)
    bot.axhline(0, color=AXIS, linewidth=1, zorder=1)
    v = e["net_per_100_risked"].to_numpy()
    bot.errorbar(x, v, yerr=[v - e["per_100_ci_low"].to_numpy(), e["per_100_ci_high"].to_numpy() - v], fmt="o",
                 color=BLUE, elinewidth=1.5, markersize=7, markeredgecolor=SURFACE, markeredgewidth=1.5, zorder=3)
    bot.set_xticks(x, labels)
    bot.set_xlim(-0.5, x[-1] + 0.5)
    bot.set_ylabel(r"Net \$ per \$100 risked", color=INK_SECONDARY, fontsize=10)
    bot.set_xlabel("Favorite's raw price bin", color=INK_SECONDARY, fontsize=9.5)

    fig.text(0.14, 0.972, "Kalshi NBA favorites: calibration after removing the vig", color=INK,
             fontsize=13, fontweight="semibold")
    fig.text(0.14, 0.955, f"Favorite side of {n_games:,} games, priced 24h before close · bars are 95% "
             f"event-bootstrap intervals", color=INK_SECONDARY, fontsize=8.5)
    fig.text(0.14, 0.472, "Gap by bin, raw vs de-vigged", color=INK, fontsize=11, fontweight="semibold")
    fig.text(0.14, 0.237, f"Fading the favorite: buy the other side at the ask, taker fee {TAKER_RATE} × P × (1−P)",
             color=INK, fontsize=11, fontweight="semibold")
    fig.savefig(path, dpi=200, facecolor=SURFACE)
    plt.close(fig)


# ============================================================================ summary

def num(x, nd=1, sign=True):
    """Signed number with a true minus. A value that would round to zero gets one more decimal, so a
    bound like -0.04 is never shown as 0.0."""
    if x != 0 and abs(x) < 0.5 * 10**-nd:
        nd += 1
    s = f"{abs(x):.{nd}f}"
    if not sign:
        return ("−" if x < 0 else "") + s
    return ("−" if x < 0 else "+") + s


def ci(lo, hi, nd=1):
    return f"{num(lo, nd)} to {num(hi, nd)}"


def usd(x):
    return f"{'−' if x < 0 else '+'}${abs(x):.2f}"


def usd_ci(lo, hi):
    return f"{usd(lo)} to {usd(hi)}"


def excludes_zero(lo, hi):
    return lo > 0 or hi < 0


def calib_md(t):
    rows = ["| Bin | n events | Mean raw price | Mean de-vigged prob | Win rate | Raw gap (pts) | De-vigged gap (pts) "
            "| 95% CI, de-vigged gap | Power-method gap (95% CI) |",
            "|---|---:|---:|---:|---:|---:|---:|---|---|"]
    for x in t.itertuples():
        b = f"**{x.bin}**" if x.bin in ("50-59¢", "60-69¢") else x.bin
        rows.append(f"| {b} | {x.n_events:,} | {x.mean_raw_price * 100:.1f}¢ | {x.mean_devig_prob * 100:.1f}% | "
                    f"{x.win_rate:.1%} | {num(x.raw_gap_pts)} | {num(x.devig_gap_pts)} | "
                    f"{ci(x.devig_gap_ci_low, x.devig_gap_ci_high)} | {num(x.power_gap_pts)} "
                    f"({ci(x.power_gap_ci_low, x.power_gap_ci_high)}) |")
    return rows


def old_run_check(cal_raw, cal_dv, ev):
    """Compare with the 2026-11-10 run's CSVs (read only). Returns markdown lines."""
    old_dir = Path("results/nba_overround_fee")
    try:
        old_cal = pd.read_csv(old_dir / "calibration_devig.csv")
        old_ev = pd.read_csv(old_dir / "fade_ev.csv")
    except FileNotFoundError:
        return ["- The 2026-11-10 outputs were not found, so no comparison was made."]
    old_cal["bin"] = old_cal["bin"].str.replace("combined", "pooled")
    old_ev["bin"] = old_ev["bin"].str.replace("combined", "pooled")
    point, bound = [], []
    for new, by in [(cal_raw, "p_fav"), (cal_dv, "devig_prop")]:
        o = old_cal[old_cal["binned_by"] == by].set_index("bin")
        n = new.set_index("bin")
        assert (o.loc[n.index, "n_events"].to_numpy() == n["n_events"].to_numpy()).all()
        point += list((o.loc[n.index, "devig_gap_pts"] - n["devig_gap_pts"]).abs())
        bound += list((o.loc[n.index, ["devig_gap_ci_low", "devig_gap_ci_high"]].to_numpy()
                       - n[["devig_gap_ci_low", "devig_gap_ci_high"]].to_numpy()).ravel())
    o = old_ev[(old_ev["route"] == "taker") & (old_ev["contracts_per_order"] == ORDER_CONTRACTS)].set_index("bin")
    n = ev[(ev["route"] == "taker") & (ev["contracts_per_order"] == ORDER_CONTRACTS)].set_index("bin")
    ev_point = (o.loc[n.index, "net_per_100_risked"] - n["net_per_100_risked"]).abs().max()
    ev_diff = (o.loc[n.index, ["per_100_ci_low", "per_100_ci_high"]] - n[["per_100_ci_low", "per_100_ci_high"]]).abs().max(axis=1)
    worst = ev_diff.idxmax()
    width = n.loc[worst, "per_100_ci_high"] - n.loc[worst, "per_100_ci_low"]
    focus_diff = ev_diff.loc[["50-59¢", "60-69¢", POOLED]].max()
    return [f"- Same games and bin counts. De-vigged gaps match to {max(point):.4f} pts; CI bounds differ by at most "
            f"{np.abs(bound).max():.2f} pts. Taker point estimates match to ${ev_point:.4f}; their CI bounds differ by at "
            f"most ${ev_diff.max():.2f} ({worst}, an interval ${width:.0f} wide) and by at most ${focus_diff:.2f} in the "
            "50–69¢ bins. The differences are because the two scripts assign bootstrap draws to games in a different order."]


def summary(R):
    df, cal_raw, cal_dv, cal_pw = R["df"], R["cal_raw"], R["cal_dv"], R["cal_pw"]
    ev, sens, rob, fam, od = R["ev"], R["sens"], R["rob"], R["fam"], R["over_dist"].set_index("overround_from")
    craw, cdv, cpw = cal_raw.set_index("bin"), cal_dv.set_index("bin"), cal_pw.set_index("bin")

    def route(name, contracts=ORDER_CONTRACTS, rounding="cent_per_order"):
        e = ev[(ev["route"] == name) & (ev["contracts_per_order"] == contracts) & (ev["rounding"] == rounding)]
        return e.set_index("bin")

    tk, tk1, tk1n = route("taker"), route("taker", 1), route("taker", 1, "none")
    t0, mk, lt, dvf = route("taker_before_fees"), route("maker_upper_bound"), route("last_trade_no_fee"), route("devig_fair_no_fee")
    r = rob.set_index(["subset", "bin"])
    subsets_ = list(rob["subset"].unique())
    first = next(s for s in subsets_ if s.startswith("first half"))
    second = next(s for s in subsets_ if s.startswith("second half"))
    reg_first = next(s for s in subsets_ if s.startswith("excluding preseason, first"))
    reg_second = next(s for s in subsets_ if s.startswith("excluding preseason, second"))
    stale = next(s for s in subsets_ if s.startswith("both sides"))
    midb = next(s for s in subsets_ if s.startswith("mid-based"))
    nba = fam[fam["group"] == "NBA games"].set_index("bin")
    bonf = ALPHA / FAMILY_SIZE
    fmin = fam.loc[fam["p_published_test"].idxmin()]
    P = POOLED
    s_ = sens.set_index(["fee_rate", "bin"])

    # ---- verdict, decided by rules stated in the summary --------------------------------------
    focus = ["50-59¢", "60-69¢"]
    survives_devig = any(excludes_zero(craw.loc[b, "devig_gap_ci_low"], craw.loc[b, "devig_gap_ci_high"])
                         and excludes_zero(craw.loc[b, "power_gap_ci_low"], craw.loc[b, "power_gap_ci_high"])
                         for b in focus)
    survives_fees = any(tk.loc[b, "per_100_ci_low"] > 0 for b in focus + [P])
    if survives_devig and survives_fees:
        verdict = "gap survives de-vig and fees"
    elif survives_devig:
        verdict = "survives de-vig but not fees"
    else:
        verdict = "doesn't survive"
    # The narrative below is written for this result; fail loudly rather than mis-describe new data.
    assert verdict == "doesn't survive", verdict
    assert not survives_fees
    assert excludes_zero(craw.loc[P, "devig_gap_ci_low"], craw.loc[P, "devig_gap_ci_high"])
    assert (fam["holm_published_test"] == 1).all() and (fam["holm_nba_devigged"] == 1).all()
    assert fam["p_published_test"].min() > bonf
    # Claims made in the text below
    assert all(craw.loc[b, "devig_price_inside_win_ci"] for b in focus)
    assert all(excludes_zero(t.loc[P, f"{m}_gap_ci_low"], t.loc[P, f"{m}_gap_ci_high"])
               for t, m in [(craw, "devig"), (craw, "power"), (cdv, "devig"), (cpw, "power")])
    assert cdv.loc["50-59¢", "devig_gap_ci_high"] < 0 < cpw.loc["50-59¢", "power_gap_ci_high"]
    assert cdv.loc["90-99¢", "devig_gap_ci_low"] > 0
    assert all(s_.loc[(0.0, b), "per_100_ci_low"] < 0 for b in focus) and s_.loc[(0.0, P), "per_100_ci_low"] > 0
    assert all(s_.loc[(rate, b), "per_100_ci_low"] < 0 for rate in FEE_RATES_SENSITIVITY if rate >= MAKER_RATE
               for b in focus + [P])

    n = len(df)
    pooled_bonf = min(1.0, craw.loc[P, "devig_p_score"] * FAMILY_SIZE)
    o_last, o_ask, o_mid = (od.loc[k] for k in od.index)
    ties = int((df["p_fav"] == df["p_dog"]).sum())
    pre = df["preseason"]
    spread = (df["fav_ask"] - df["fav_bid"]) * 100

    L = [f"# Verdict: {verdict}", "",
         f"NBA favorites priced 50–69¢ still won less often than their de-vigged price, but in the same games the gap "
         f"no longer clears its 95% interval in either bin; pooled it does, but only before correcting for the "
         f"{FAMILY_SIZE} bins tested, and buying the other side at the ask is not distinguishable from break-even "
         f"net of Kalshi's taker fee. The gap also isn't in the first half of the sample.", "",
         "## Key numbers", "",
         f"- **The vig is small.** Both teams' last trades 24h before close sum to {100 + o_last['mean_cents']:.2f}¢ on "
         f"average (median {100 + o_last['p50_cents']:.0f}¢, middle 90% {100 + o_last['p05_cents']:.0f}–"
         f"{100 + o_last['p95_cents']:.0f}¢). Removing it lowers the favorite's price by about 1 point "
         f"(50–69¢: {craw.loc[P, 'mean_raw_price'] * 100:.1f}¢ → {craw.loc[P, 'mean_devig_prob'] * 100:.1f}%).",
         f"- **After removing the vig, neither bin's gap is distinguishable from zero** (same games as the original "
         f"finding): 50–59¢ {num(craw.loc['50-59¢', 'raw_gap_pts'])} → {num(craw.loc['50-59¢', 'devig_gap_pts'])} pts "
         f"(95% CI {ci(craw.loc['50-59¢', 'devig_gap_ci_low'], craw.loc['50-59¢', 'devig_gap_ci_high'])}); "
         f"60–69¢ {num(craw.loc['60-69¢', 'raw_gap_pts'])} → {num(craw.loc['60-69¢', 'devig_gap_pts'])} "
         f"({ci(craw.loc['60-69¢', 'devig_gap_ci_low'], craw.loc['60-69¢', 'devig_gap_ci_high'])}). By the study's "
         f"own test, both bins' de-vigged prices fall inside the 95% interval of the win rate.",
         f"- **Pooled 50–69¢ is the one that holds at 95%:** {num(craw.loc[P, 'devig_gap_pts'])} pts "
         f"({ci(craw.loc[P, 'devig_gap_ci_low'], craw.loc[P, 'devig_gap_ci_high'])}, p = {craw.loc[P, 'devig_p_score']:.3f}), "
         f"and it holds under the power method and when re-binned. But the two bins were pooled after seeing them, "
         f"and × {FAMILY_SIZE} tests the p-value is {pooled_bonf:.2f}.",
         f"- **Re-binning on the de-vigged probability** (the literal re-run): 50–59¢ is {num(cdv.loc['50-59¢', 'devig_gap_pts'])} "
         f"({ci(cdv.loc['50-59¢', 'devig_gap_ci_low'], cdv.loc['50-59¢', 'devig_gap_ci_high'], 2)}), just outside zero; "
         f"re-binned on the power-method probability it is {num(cpw.loc['50-59¢', 'power_gap_pts'])} "
         f"({ci(cpw.loc['50-59¢', 'power_gap_ci_low'], cpw.loc['50-59¢', 'power_gap_ci_high'], 2)}), just inside. "
         f"The proportional re-binning also puts 90–99¢ outside its interval, in the other direction "
         f"({num(cdv.loc['90-99¢', 'devig_gap_pts'])} pts; {int(cdv.loc['90-99¢', 'wins'])} of "
         f"{int(cdv.loc['90-99¢', 'n_events'])} favorites won).",
         f"- **Not tradable net of fees.** Fading 50–69¢ favorites (cheaper of NO on the favorite or YES on the underdog, at "
         f"the ask, taker fee {TAKER_RATE} × P × (1−P)): {num(tk.loc[P, 'ev_per_contract_cents'], 2)}¢ per contract "
         f"({ci(tk.loc[P, 'ev_ci_low_cents'], tk.loc[P, 'ev_ci_high_cents'], 2)}), {usd(tk.loc[P, 'net_per_100_risked'])} "
         f"per $100 risked ({usd_ci(tk.loc[P, 'per_100_ci_low'], tk.loc[P, 'per_100_ci_high'])}). Per bin: 50–59¢ "
         f"{usd(tk.loc['50-59¢', 'net_per_100_risked'])} ({usd_ci(tk.loc['50-59¢', 'per_100_ci_low'], tk.loc['50-59¢', 'per_100_ci_high'])}), "
         f"60–69¢ {usd(tk.loc['60-69¢', 'net_per_100_risked'])} ({usd_ci(tk.loc['60-69¢', 'per_100_ci_low'], tk.loc['60-69¢', 'per_100_ci_high'])}). "
         f"The spread and fee take {1 - tk.loc[P, 'ev_per_contract_cents'] / lt.loc[P, 'ev_per_contract_cents']:.0%} of "
         f"the {lt.loc[P, 'ev_per_contract_cents']:.2f}¢ per contract that the raw gap implies.",
         f"- **Multiple comparisons:** the smallest p-value among the {FAMILY_SIZE} bins is {fmin['p_published_test']:.3f} "
         f"({fmin['group']} {fmin['bin']}); Bonferroni and Holm need < {bonf:.5f}. Every bin's adjusted p is 1.00, "
         f"with or without de-vigging NBA.",
         f"- **Split by date, the gap is only in the second half.** First half (games before {R['med']}): "
         f"{num(r.loc[(first, P), 'devig_gap_pts'])} pts ({ci(r.loc[(first, P), 'devig_gap_ci_low'], r.loc[(first, P), 'devig_gap_ci_high'])}); "
         f"second half: {num(r.loc[(second, P), 'devig_gap_pts'])} ({ci(r.loc[(second, P), 'devig_gap_ci_low'], r.loc[(second, P), 'devig_gap_ci_high'])}). "
         f"Preseason games ({int(r.loc[('preseason only', P), 'n_events'])} at 50–69¢) show "
         f"{num(r.loc[('preseason only', P), 'devig_gap_pts'])}; regular season only (no preseason, no playoffs): "
         f"{num(r.loc[('regular season only (no preseason, no playoffs)', P), 'devig_gap_pts'])} "
         f"({ci(r.loc[('regular season only (no preseason, no playoffs)', P), 'devig_gap_ci_low'], r.loc[('regular season only (no preseason, no playoffs)', P), 'devig_gap_ci_high'])}).",
         "",
         "**How the verdict was decided.** The original claim rests on each of the two bins falling outside its 95% "
         "interval, so *survives de-vig* means at least one of those bins, in the same games, still has a de-vigged gap "
         "whose 95% CI excludes zero under both de-vig methods (proportional and power). *Survives fees* means the "
         "net-of-fees CI for the taker trade (paying the ask) excludes zero in either bin or pooled. Neither holds. "
         "If you treat 50–69¢ as one bin chosen in advance, it would read *survives de-vig but not fees*, but it wasn't "
         "chosen in advance and it fails the multiple-comparisons correction.", ""]

    # ---- Step 0
    L += ["## Step 0: what's in the data", "",
          "Answers from reading `pull_data.py`, `build_dataset.py`, `calibration.py` and the cached files. "
          "Nothing was re-downloaded and nothing is missing.", "",
          "- **Where the NBA data is cached:** raw API responses in `data/raw/KXNBAGAME/` (`markets_historical.json`, "
          "`markets_live.json`, and one `candles/<ticker>.json` per market, 3,056 files). `pull_data.py` flattens them "
          "into `data/KXNBAGAME_markets.csv` and `data/KXNBAGAME_candles.csv` (hourly candles: last trade, YES bid and "
          "YES ask at the close of each hour, volume). `build_dataset.py` writes `data/KXNBAGAME_snapshots.csv`, one row "
          "per market (3,056 rows). This study reads the snapshots and, for quote ages, the candles.",
          "- **24h snapshot price = last trade**, not mid, bid or ask: the closing trade price of the most recent hourly "
          "candle that ends at or before T−24h and had a trade (T = the close time of the event's last market). "
          f"Staleness is recorded. The snapshot file also stores the **best YES bid and ask** from the close of the "
          f"latest hourly candle at or before T−24h (median {df['fav_quote_age_h'].median():.2f}h before the snapshot, max "
          f"{max(df['fav_quote_age_h'].max(), df['dog_quote_age_h'].max()):.2f}h), so Step 2 uses real asks.",
          f"- **Favorite = the side with the higher last-trade price at T−24h.** Exact ties ({ties} games) are broken by "
          "a coin flip seeded with the event ticker. A game is skipped if either side has no T−24h price.",
          f"- **Both teams' markets are in the data for every game:** {R['n_events_total']:,} games × 2 markets "
          f"({R['n_markets_total']:,} rows). {n:,} games have both sides priced at the same snapshot "
          f"({R['n_events_total'] - n} were dropped because a side wasn't open or hadn't traded by T−24h), and exactly "
          f"one side settled YES in each. Every favorite passes the {MIN_VOLUME:,}-contract volume floor (smallest "
          f"{df['fav_volume'].min():,.0f}; smallest underdog {df['dog_volume'].min():,.0f}).",
          "- **Two things that differ from how the finding is usually described.** (1) The original NBA intervals are "
          "Wilson, not event bootstrap (`calibration.py` uses Wilson when each event contributes one market). With one "
          "favorite per game the event bootstrap becomes a game bootstrap; here it is used with the study's Wilson "
          "floor, so intervals are never narrower than the published ones. (2) \"4.6–6.4 points\" comes from the "
          "stale-quote robustness rows (60–69¢ −4.6, 50–59¢ −6.4); the main-sample gaps are "
          f"{num(craw.loc['60-69¢', 'raw_gap_pts'])} and {num(craw.loc['50-59¢', 'raw_gap_pts'])}.",
          f"- **The NBA sample includes {int(pre.sum())} preseason games**, which the README already lists as an "
          "inconsistency (NFL preseason is excluded). Kalshi doesn't flag them; here they are October games dated "
          "before opening night (2025-10-21, 2026-10-20), taken from the date in the event ticker. Their quotes are "
          f"wider (favorite's mean spread {spread[pre].mean():.1f}¢ vs {spread[~pre].mean():.1f}¢).", ""]

    # ---- Step 1
    L += ["## Step 1: overround and de-vig", "",
          "Overround = the two teams' YES prices at the same snapshot, summed, minus $1 (in cents). "
          "Full histogram: `overround_histogram.csv`.", "",
          "| Prices used | Mean | SD | p5 | p25 | Median | p75 | p95 | Below 0 | Exactly 0 | Above 0 |",
          "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for name, o in od.iterrows():
        c = {k: num(o[k], 1, sign=False) for k in ('p05_cents', 'p25_cents', 'p50_cents', 'p75_cents', 'p95_cents')}
        L.append(f"| {name} | {num(o['mean_cents'], 2, sign=False)} | {o['sd_cents']:.2f} | {c['p05_cents']} | {c['p25_cents']} | "
                 f"{c['p50_cents']} | {c['p75_cents']} | {c['p95_cents']} | {o['share_below_0']:.1%} | "
                 f"{o['share_0']:.1%} | {o['share_above_0']:.1%} |")
    tails = df[(df["overround"] >= 0.10 - 1e-9) | (df["overround"] <= -0.03 + 1e-9)]
    L += ["", f"Most of the last-trade overround is the bid-ask spread: the asks sum to {100 + o_ask['mean_cents']:.2f}¢ "
              f"and the midpoints to {100 + o_mid['mean_cents']:.2f}¢. The tails (max {num(o_last['max_cents'], 0, sign=False)}¢, min "
              f"{num(o_last['min_cents'], 0, sign=False)}¢) are mostly bad last trades: of the {len(tails)} games with an overround of "
              f"10¢ or more or −3¢ or less, {int(tails['preseason'].sum())} are preseason and "
              f"{int((~tails['fresh_both']).sum())} have a last trade outside the bid-ask or more than "
              f"{MAX_STALENESS_HOURS}h old on at least one side.", "",
          "De-vig: proportional = p_fav / (p_fav + p_dog). Power (robustness) = p_fav^k, with k chosen so "
          "p_fav^k + p_dog^k = 1. Intervals: event bootstrap (2,000 resamples, seed 42), never narrower than Wilson, "
          "as in the study. Every bin is shown; the focus bins are bold.", "",
          "### A. Re-binned on the de-vigged probability (the literal re-run)", "",
          "Games move to a lower bin when de-vigging takes them across a 10¢ line, so the counts differ from the original.", ""]
    L += calib_md(cal_dv)
    L += ["", "### B. Same games as the original finding (binned by raw price)", "",
          "This keeps exactly the games behind the published 50–59¢ and 60–69¢ bins and changes only the price they're "
          "compared with.", ""]
    L += calib_md(cal_raw)
    L += ["", "Binned on the power-method probability instead: 50–59¢ "
              f"{num(cpw.loc['50-59¢', 'power_gap_pts'])} ({ci(cpw.loc['50-59¢', 'power_gap_ci_low'], cpw.loc['50-59¢', 'power_gap_ci_high'])}), "
              f"60–69¢ {num(cpw.loc['60-69¢', 'power_gap_pts'])} ({ci(cpw.loc['60-69¢', 'power_gap_ci_low'], cpw.loc['60-69¢', 'power_gap_ci_high'])}). "
              "All three binnings are in `calibration_devig.csv`.", ""]

    # ---- Step 2
    L += ["## Step 2: fees and tradability", "",
          "**Fee schedule.**",
          f"- Kalshi's fee schedule PDF ({FEE_SCHEDULE_URL}, linked from https://help.kalshi.com/trading/fees) returned "
          "HTTP 429 (rate limited) on all three attempts on 2026-11-26, so I **did not read the coefficients myself "
          "today**. A web search result for that URL is titled \"Fee Schedule for July 2026 - 7.7.26 Update\", and its "
          "summary gives the general taker fee as round up(M × 0.07 × C × P × (1−P)) and the maker fee as the same with "
          "0.0175. That matches the version cited in the 2026-11-10 run (\"Last updated and effective: Feb 5, 2026\") and "
          "your 0.07 × P × (1−P) taker formula. Treat the "
          "0.07 and 0.0175 coefficients as consistent with Kalshi's schedule but not re-read today; the fee-rate table "
          "below shows the verdict doesn't depend on them.",
          f"- Kalshi's API, read today: `GET {SERIES_API_URL}` returns `fee_type: quadratic_with_maker_fees`, "
          "`fee_multiplier: 1` (last updated 2026-11-19), and `GET /series/fee_changes?series_ticker=KXNBAGAME` lists no "
          "fee changes. So NBA game markets charge the standard quadratic fee, including maker fees.",
          f"- Rounding ({FEE_ROUNDING_URL}, read today): it is no longer simply rounded up to the cent. The model fee is "
          "rounded up to $0.000001; balances are aligned to $0.0001 for direct members and $0.01 for non-direct "
          "(FCM-cleared) members; a per-order accumulator rebates the rounding overpayment across an order's fills. "
          "This study uses round-up to the cent per 100-contract order (within 0.01¢ per contract of the unrounded fee) "
          "and also reports 1-contract orders rounded up to the cent, the worst case.",
          f"- Parameters in `nba_devig_fee_recheck.py`: `TAKER_RATE = {TAKER_RATE}`, `MAKER_RATE = {MAKER_RATE}`, "
          f"`FEE_MULTIPLIER = {FEE_MULTIPLIER:g}`, `ORDER_CONTRACTS = {ORDER_CONTRACTS}`, and a rounding mode.", "",
          "**Trade.** If favorites are overpriced, the trade is to pay $1 if the favorite loses. **Taker** = the cheaper "
          "of NO on the favorite at its NO ask (1 − favorite's YES bid) and YES on the underdog at its YES ask; both "
          "quotes are known at the snapshot. **We have real asks**, so no mid + half-spread assumption is needed. "
          "Per $100 risked = equal dollars on every game (price + fee per contract); one contract per game is in the CSV.", "",
          "| Bin | Games | Paid (ask) | Fee | Favorite lost | Net EV per contract (95% CI) | Net per $100 risked (95% CI) "
          "| Before fees, at ask | Maker, upper bound | Last trade, no fee |",
          "|---|---:|---:|---:|---:|---|---|---:|---:|---:|"]
    for b, t in tk.iterrows():
        bb = f"**{b}**" if b in focus + [P] else b
        L.append(f"| {bb} | {t['n_events']:,} | {t['mean_price_paid'] * 100:.1f}¢ | {t['mean_fee'] * 100:.2f}¢ | "
                 f"{t['fav_loss_rate']:.1%} | {num(t['ev_per_contract_cents'], 2)}¢ ({ci(t['ev_ci_low_cents'], t['ev_ci_high_cents'], 2)}) | "
                 f"{usd(t['net_per_100_risked'])} ({usd_ci(t['per_100_ci_low'], t['per_100_ci_high'])}) | "
                 f"{usd(t0.loc[b, 'net_per_100_risked'])} | {usd(mk.loc[b, 'net_per_100_risked'])} | "
                 f"{usd(lt.loc[b, 'net_per_100_risked'])} |")
    L += ["", f"- **1-contract orders** (fee rounded up to 2¢ in this range): 50–69¢ pooled {usd(tk1.loc[P, 'net_per_100_risked'])} "
              f"({usd_ci(tk1.loc[P, 'per_100_ci_low'], tk1.loc[P, 'per_100_ci_high'])}); unrounded fee "
              f"{usd(tk1n.loc[P, 'net_per_100_risked'])}.",
          f"- **Before any fee, at the ask**, pooled 50–69¢ is {usd(t0.loc[P, 'net_per_100_risked'])} "
          f"({usd_ci(t0.loc[P, 'per_100_ci_low'], t0.loc[P, 'per_100_ci_high'])}): paying the spread alone pulls the "
          "lower bound to about zero, and the per-bin intervals already include zero.",
          f"- **Maker, upper bound**: resting at the best bid with the {MAKER_RATE} maker fee gives "
          f"{usd(mk.loc[P, 'net_per_100_risked'])} ({usd_ci(mk.loc[P, 'per_100_ci_low'], mk.loc[P, 'per_100_ci_high'])}) "
          "pooled. That assumes every resting order fills at the bid, with no adverse selection. It's essentially the "
          "raw gap with no spread paid, so it is the same post-hoc pooled bin and carries the same multiple-testing "
          f"problem (per bin: 50–59¢ {usd_ci(mk.loc['50-59¢', 'per_100_ci_low'], mk.loc['50-59¢', 'per_100_ci_high'])}, "
          f"60–69¢ {usd_ci(mk.loc['60-69¢', 'per_100_ci_low'], mk.loc['60-69¢', 'per_100_ci_high'])}).",
          "- Routes priced separately (NO on favorite vs YES on underdog) and every rounding mode are in `fade_ev.csv`. "
          "Quotes are top of book from hourly candles; size at the quote is unknown, so this only covers small orders.", "",
          "**Fee-rate sensitivity** (taker, at the ask, 100-contract orders): net per $100 risked (95% CI).", "",
          "| Fee rate | 50–59¢ | 60–69¢ | 50–69¢ pooled |", "|---:|---|---|---|"]
    for rate in FEE_RATES_SENSITIVITY:
        cells = [f"{usd(s_.loc[(rate, b), 'net_per_100_risked'])} ({usd_ci(s_.loc[(rate, b), 'per_100_ci_low'], s_.loc[(rate, b), 'per_100_ci_high'])})"
                 for b in focus + [P]]
        L.append(f"| {rate:g}{' (taker)' if rate == TAKER_RATE else ' (maker rate)' if rate == MAKER_RATE else ''} | " + " | ".join(cells) + " |")
    be = s_.xs(TAKER_RATE, level="fee_rate")["break_even_fee_rate"]
    L += ["", f"The point estimate breaks even at a fee rate of {be[P]:.3f} pooled ({be['50-59¢']:.3f} and {be['60-69¢']:.3f} "
              "per bin), so it stays positive at the taker rate. But at any rate from 0.0175 up, no interval excludes zero; "
              "the pooled one excludes zero only with no fee at all.", ""]

    # ---- Step 3
    L += ["## Step 3: robustness", "",
          "De-vigged gap and taker net-of-fees EV for the 50–69¢ bins pooled, by subset (per-bin rows in `robustness.csv`).", "",
          "| Subset | Games | Raw gap | De-vigged gap (95% CI) | p | Taker net per $100 (95% CI) |",
          "|---|---:|---:|---|---:|---|"]
    for s in subsets_:
        x = r.loc[(s, P)]
        L.append(f"| {s} | {int(x['n_events']):,} | {num(x['raw_gap_pts'])} | {num(x['devig_gap_pts'])} "
                 f"({ci(x['devig_gap_ci_low'], x['devig_gap_ci_high'])}) | {x['devig_p_score']:.3f} | "
                 f"{usd(x['taker_net_per_100'])} ({usd_ci(x['taker_per_100_ci_low'], x['taker_per_100_ci_high'])}) |")
    L += ["", "**Does the gap show up in both halves?** No. De-vigged gap by bin:", "",
          "| Split | 50–59¢ (95% CI) | 60–69¢ (95% CI) | 50–69¢ pooled (95% CI) |", "|---|---|---|---|"]
    for s in [first, second, reg_first, reg_second] + [x for x in subsets_ if x.startswith("season")]:
        cells = []
        for b in focus + [P]:
            if (s, b) in r.index:
                x = r.loc[(s, b)]
                cells.append(f"{num(x['devig_gap_pts'])} ({ci(x['devig_gap_ci_low'], x['devig_gap_ci_high'])}), n={int(x['n_events'])}")
            else:
                cells.append("–")
        L.append(f"| {s} | " + " | ".join(cells) + " |")
    below = [s for s in subsets_ if r.loc[(s, P), "devig_gap_ci_high"] < 0]
    spans = [s for s in subsets_ if s not in below]
    tradable = [s for s in subsets_ if r.loc[(s, P), "taker_per_100_ci_low"] > 0]
    assert "all games" not in tradable
    L += ["", f"The point estimate is near zero in the first half ({num(r.loc[(first, P), 'devig_gap_pts'])}; "
              f"{num(r.loc[(reg_first, P), 'devig_gap_pts'])} without preseason) and large in the second "
              f"({num(r.loc[(second, P), 'devig_gap_pts'])}; {num(r.loc[(reg_second, P), 'devig_gap_pts'])} without "
              f"preseason, interval {ci(r.loc[(reg_second, P), 'devig_gap_ci_low'], r.loc[(reg_second, P), 'devig_gap_ci_high'], 2)}). "
              "Seasons are very uneven: 2024-25 is only the April–June 2025 play-in and playoffs, and 2026-27 is almost "
              "all preseason.", "",
          f"- Pooled interval stays below zero in: {'; '.join(below)}.",
          f"- Pooled interval includes zero in: {'; '.join(spans)}.",
          f"- The taker trade's net-of-fees interval is above zero only in: {'; '.join(tradable)}. These are the "
          "slices where the gap is concentrated, identified after looking, and the first half runs the other way "
          f"({usd(r.loc[(first, P), 'taker_net_per_100'])} per $100). A trader at the snapshot couldn't have known to "
          "stop before mid-January.", "",
          "### Multiple comparisons", "",
          f"The family is the study's {FAMILY_SIZE} bins (`results/comparison.csv` minus NFL). This script recomputes "
          f"them from the snapshots and checks they match the published table: {int(fam['price_in_ci'].sum())} of "
          f"{FAMILY_SIZE} inside. At 95%, about {FAMILY_SIZE * ALPHA:.0f} misses are expected by chance; there were 2. "
          f"Each bin's p-value comes from the test its published interval inverts (Wilson score test for MLB and NBA; "
          f"for multi-market series, the larger of the event-bootstrap p and the Wilson score p on events, matching the "
          f"study's floor), so price inside the CI ⇔ p ≥ 0.05.", "",
          "| NBA bin | p, published test | Bonferroni | Holm | p, de-vigged | Bonferroni | Holm |",
          "|---|---:|---:|---:|---:|---:|---:|"]
    for b, x in nba.iterrows():
        L.append(f"| {b} | {x['p_published_test']:.3f} | {x['bonferroni_published_test']:.2f} | {x['holm_published_test']:.2f} | "
                 f"{x['p_nba_devigged']:.3f} | {x['bonferroni_nba_devigged']:.2f} | {x['holm_nba_devigged']:.2f} |")
    L += ["", f"Bonferroni and Holm both start at {ALPHA} / {FAMILY_SIZE} = {bonf:.5f}. The smallest p-value in the family "
              f"is {fmin['p_published_test']:.3f} ({fmin['group']} {fmin['bin']}), so Holm rejects nothing and every "
              f"adjusted p is 1.00. The pooled 50–69¢ de-vigged test (p = {craw.loc[P, 'devig_p_score']:.3f}) was "
              f"chosen after looking; × {FAMILY_SIZE} it is {pooled_bonf:.2f}.", ""]

    # ---- cross-check
    L += ["## Cross-check against the 2026-11-10 run", "",
          "`nba_overround_fee.py` already ran this analysis on 2026-11-10 (outputs in `results/nba_overround_fee/`, left "
          "untouched). This script is an independent re-implementation.", ""]
    L += old_run_check(cal_raw, cal_dv, ev)
    old = Path("results/nba_overround_fee")
    old_fam = pd.read_csv(old / "multiple_comparisons.csv").set_index(["group", "bin"])
    old_rob = pd.read_csv(old / "robustness.csv")
    old_mid = old_rob[old_rob["subset"].str.startswith("mid-based") & (old_rob["bin"] == "50-69¢ combined")]
    L += ["- Two corrections to that run, neither of which changes the verdict: (1) its multiple-comparisons p-values "
          "for multi-market series used a normal approximation from the CI width, which gave p = "
          f"{old_fam.loc[('RCP approval', '0-9¢'), 'p_published_test']:.3f} to RCP approval 0–9¢ even though that bin's "
          "price is inside its CI; here it is "
          f"{fam.set_index(['group', 'bin']).loc[('RCP approval', '0-9¢'), 'p_published_test']:.3f}. (2) Its mid-based "
          "robustness row swapped which team is the favorite for 13 games but not their quotes, so the fade EV for those "
          f"games was scored on the wrong side; corrected here ({usd(r.loc[(midb, P), 'taker_net_per_100'])} per $100 vs "
          f"{usd(old_mid['taker_net_per_100'].iloc[0])}).",
          "- That run cited the fee PDF as \"Last updated and effective: Feb 5, 2026\" and described rounding as "
          "rounding up to the next cent. The schedule has been updated since (July 2026, per search results), and the "
          "API docs now describe the finer rounding above.", ""]

    # ---- updated lines
    raw_lo, raw_hi = sorted([-craw.loc['50-59¢', 'raw_gap_pts'], -craw.loc['60-69¢', 'raw_gap_pts']])
    line_about = ("Prices were calibrated in 39 of 41 price bins, and even the two NBA misses (favorites at 50–69¢) "
                  "were within noise after removing the vig and correcting for 41 tests.")
    line_resume = ("Found prices calibrated in 39 of 41 price bins; stress-tested the one NBA gap (favorites at 50–69¢) "
                   "for vig, fees and multiple testing, and it didn't hold up (net of fees, 95% CI "
                   f"{usd(tk.loc[P, 'per_100_ci_low'])} to {usd(tk.loc[P, 'per_100_ci_high'])} per $100)")
    line_hook = (f"Kalshi's NBA favorites looked {raw_lo:.1f}–{raw_hi:.1f} points overpriced, until I removed the vig, "
                 "paid the fees and corrected for testing 41 bins.")
    assert int(fam["price_in_ci"].sum()) == 39 and len(fam) == 41
    L += ["## Updated NBA line", "",
          f"Verdict: *{verdict}*, so each line is reframed around Kalshi's NBA markets holding up. Every number is "
          "from this run (39 of 41: `multiple_comparisons.csv`; the CI: `fade_ev.csv`; the raw gaps: "
          "`calibration_devig.csv`).", "",
          "1. **LinkedIn About**", "", f"   {line_about}", "",
          "2. **LinkedIn project / resume bullet**", "", f"   {line_resume}", "",
          "3. **LinkedIn post hook**", "", f"   {line_hook}", "",
          "Wording notes: \"within noise after removing the vig and correcting for 41 tests\" is true in every binning "
          "and for the pooled bin. \"After removing the vig\" alone would not be true for the pooled 50–69¢ bin, so the "
          "line doesn't claim that. Line 1 doesn't say \"net of fees\" because the maker upper bound is positive; line 2 "
          f"gives the taker (pay-the-ask) interval explicitly. The hook uses the main-sample raw gaps "
          f"({raw_lo:.1f} and {raw_hi:.1f}), not the stale-filtered 4.6–6.4 from the old line.", ""]

    L += ["## Files", "",
          "- `SUMMARY.md`: this file",
          "- `nba_devig_calibration.png`: calibration (raw vs de-vigged), gap by bin, fade EV net of the taker fee",
          "- `games.csv`: one row per game (both sides' prices, quotes and quote ages, de-vigged probabilities, season, "
          "preseason and playoff flags)",
          "- `overround_distribution.csv`, `overround_histogram.csv`, `overround_by_raw_bin.csv`: Step 1 overround",
          "- `calibration_devig.csv`: every bin, three binnings (`binned_by` = devig_prop, p_fav, devig_power), raw, "
          "proportional and power gaps with CIs and p-values",
          "- `fade_ev.csv`: every bin × route (taker, each taker route, before fees, maker upper bound, last trade, "
          "de-vigged fair price) × order size and rounding",
          "- `fee_sensitivity.csv`: taker EV at fee rates 0–0.14 plus the break-even rate",
          "- `robustness.csv`: subsets (seasons, halves, preseason, stale-quote filter, mid-based favorite) × focus bins",
          "- `multiple_comparisons.csv`: the 41-bin family with p-values, Bonferroni and Holm", "",
          "Reproduce: `.venv/bin/python nba_devig_fee_recheck.py` (refuses to write into a non-empty folder).", ""]
    return "\n".join(L)


# =============================================================================== main

def compute():
    df = load_pairs()
    draws = make_draws(len(df))
    over_dist, over_hist, over_bin = overround_tables(df)
    cal_raw = calibration_rows(df, "p_fav", draws)          # same games as the published bins
    cal_dv = calibration_rows(df, "devig_prop", draws)      # re-binned on the de-vigged probability
    cal_pw = calibration_rows(df, "devig_power", draws)     # re-binned on the power de-vig
    ev = ev_table(df, draws)
    sens = fee_sensitivity(df, draws)
    rob, med, rmed = robustness_table(df)
    fam = family_table(cal_raw)
    snaps = pd.read_csv(f"data/{SERIES}_snapshots.csv")
    return dict(n_markets_total=len(snaps), n_events_total=snaps["event_ticker"].nunique(), df=df, over_dist=over_dist, over_hist=over_hist, over_bin=over_bin, cal_raw=cal_raw,
                cal_dv=cal_dv, cal_pw=cal_pw, ev=ev, sens=sens, rob=rob, med=med, rmed=rmed, fam=fam)


def write_outputs(R, out):
    out.mkdir(parents=True, exist_ok=True)
    R["df"].to_csv(out / "games.csv", index=False)
    R["over_dist"].to_csv(out / "overround_distribution.csv", index=False, float_format="%.4f")
    R["over_hist"].to_csv(out / "overround_histogram.csv", index=False, float_format="%.4f")
    R["over_bin"].to_csv(out / "overround_by_raw_bin.csv", index=False, float_format="%.4f")
    pd.concat([R["cal_dv"], R["cal_raw"], R["cal_pw"]]).to_csv(out / "calibration_devig.csv", index=False)
    R["ev"].to_csv(out / "fade_ev.csv", index=False)
    R["sens"].to_csv(out / "fee_sensitivity.csv", index=False)
    R["rob"].to_csv(out / "robustness.csv", index=False)
    R["fam"].to_csv(out / "multiple_comparisons.csv", index=False)
    taker = R["ev"][(R["ev"]["route"] == "taker") & (R["ev"]["contracts_per_order"] == ORDER_CONTRACTS)]
    plot(R["cal_raw"], taker, len(R["df"]), out / "nba_devig_calibration.png")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--force", action="store_true", help="allow writing into a non-empty output folder")
    args = ap.parse_args()
    if args.out.exists() and any(args.out.iterdir()) and not args.force:
        raise SystemExit(f"{args.out} is not empty; refusing to overwrite (pass --force for this script's own folder)")
    R = compute()
    write_outputs(R, args.out)
    text = summary(R)
    (args.out / "SUMMARY.md").write_text(text)
    print(text)
    print(f"wrote {args.out}/")
    return R


if __name__ == "__main__":
    main()
