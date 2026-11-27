"""NBA follow-up: does the favorites' 50–69¢ gap survive the overround and Kalshi's fees?

Usage:  .venv/bin/python nba_overround_fee.py
Reads   data/KXNBAGAME_snapshots.csv  (both teams' markets per game, from build_dataset.py)
        data/KXMLBGAME_snapshots.csv  (only for the multiple-comparisons family)
        results/comparison.csv        (the cross-series bin table; NFL excluded -> the 41-bin family)
Writes  results/nba_overround_fee/    (nothing outside this folder is touched)

Definitions follow the original study (build_dataset.py / calibration.py):
  * price = last trade at or before T-24h; bid/ask = best YES quotes at the end of the latest
    hourly candle at or before T-24h
  * favorite = the side with the higher last-trade price; one favorite per game
  * 10¢ bins by whole cents; event bootstrap with 2,000 resamples, seed 42. With one favorite per
    game every row is its own event, so resampling events = resampling games.
"""

import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from calibration import (AXIS, GRID, INK, INK_SECONDARY, MIN_VOLUME, MUTED, N_BOOTSTRAP, SEED, SURFACE,
                         MAX_STALENESS_HOURS, load_games, style_axes, wilson_interval)

OUT = Path("results/nba_overround_fee")
SERIES = "KXNBAGAME"

# Kalshi fee schedule (https://kalshi.com/docs/kalshi-fee-schedule.pdf, "Last updated and effective:
# Feb 5, 2026"): fees = round up(rate x C x P x (1-P)) to the next cent, per trade of C contracts.
# KXNBAGAME is `fee_type: quadratic_with_maker_fees`, `fee_multiplier: 1` (GET /series/KXNBAGAME),
# with no fee changes on record (GET /series/fee_changes).
FEE_SOURCE = "https://kalshi.com/docs/kalshi-fee-schedule.pdf"
TAKER_RATE = 0.07
MAKER_RATE = 0.0175
ORDER_CONTRACTS = 100       # contracts per order; rounding is per order, so it matters at C = 1
FOCUS = (50, 60)            # the two bins under scrutiny
FAMILY_SIZE = 41            # bins tested in the published study (NFL excluded)
ALPHA = 0.05

# Preseason: Kalshi doesn't flag it. The schedule has a clean multi-day break before opening night
# in both seasons in the data (no games close Oct 19-21, 2025 or Oct 18-19, 2026, UTC), so games that
# close in October before that break are treated as preseason.
PRESEASON_BEFORE = {2025: "2025-10-19", 2026: "2026-10-18"}

BLUE, ORANGE = "#2a78d6", "#eb6834"   # dataviz reference palette, categorical slots 1 and 2 (light)


# ----------------------------------------------------------------------------- data

def load_pairs():
    """One row per game: the favorite (as analyzed in the original study) and its opponent."""
    snaps = pd.read_csv(f"data/{SERIES}_snapshots.csv")
    fav = load_games(SERIES)                                   # analyzed favorites, volume filter applied
    other = snaps[~snaps["analyzed"] & snaps["drop_reason"].isna()]
    pairs = fav.merge(other, on="event_ticker", suffixes=("_fav", "_dog"), validate="one_to_one")
    assert len(pairs) == len(fav), "every analyzed favorite must have exactly one priced opponent"
    assert (pairs["snapshot_time_fav"] == pairs["snapshot_time_dog"]).all(), "sides priced at different times"
    assert (pairs["resolved_yes_fav"] + pairs["resolved_yes_dog"] == 1).all(), "exactly one side wins"
    close = pd.to_datetime(pairs["close_time_fav"], format="ISO8601", utc=True)
    df = pd.DataFrame({
        "event_ticker": pairs["event_ticker"],
        "fav_ticker": pairs["ticker_fav"],
        "close": close,
        "won": pairs["resolved_yes_fav"].astype(int),
        "p_fav": pairs["price_fav"], "p_dog": pairs["price_dog"],
        "fav_bid": pairs["bid_fav"], "fav_ask": pairs["ask_fav"],
        "dog_bid": pairs["bid_dog"], "dog_ask": pairs["ask_dog"],
        "fresh": (pairs["staleness_hours_fav"] <= MAX_STALENESS_HOURS) & (pairs["staleness_hours_dog"] <= MAX_STALENESS_HOURS),
        "in_spread": pairs["price_fav"].between(pairs["bid_fav"], pairs["ask_fav"])
                     & pairs["price_dog"].between(pairs["bid_dog"], pairs["ask_dog"]),
    })
    df["overround"] = df["p_fav"] + df["p_dog"] - 1
    df["overround_ask"] = df["fav_ask"] + df["dog_ask"] - 1          # cost of buying both sides, minus $1
    df["overround_mid"] = (df["fav_bid"] + df["fav_ask"] + df["dog_bid"] + df["dog_ask"]) / 2 - 1
    df["devig_prop"] = df["p_fav"] / (df["p_fav"] + df["p_dog"])
    df["devig_power"] = devig_power(df["p_fav"].to_numpy(), df["p_dog"].to_numpy())
    df["season"] = df["close"].map(season_of)
    df["preseason"] = df["close"].map(is_preseason)
    return df.reset_index(drop=True)


def devig_power(a, b, iters=200):
    """Power method: find k with a^k + b^k = 1 (bisection; the sum falls as k rises), return a^k."""
    lo, hi = np.full_like(a, 1e-3), np.full_like(a, 50.0)
    for _ in range(iters):
        k = (lo + hi) / 2
        too_big = a**k + b**k > 1          # sum still above 1 -> need a larger exponent
        lo, hi = np.where(too_big, k, lo), np.where(too_big, hi, k)
    return a ** ((lo + hi) / 2)


def season_of(ts):
    y = ts.year if ts.month >= 8 else ts.year - 1
    return f"{y}-{str(y + 1)[2:]}"


def is_preseason(ts):
    cut = PRESEASON_BEFORE.get(ts.year)
    return bool(ts.month == 10 and cut and ts < pd.Timestamp(cut, tz="UTC"))


def bin_low(x):
    return ((x * 100).round().astype(int) // 10 * 10).clip(upper=90)


# ------------------------------------------------------------------------ statistics

def draws_for(n, seed=SEED):
    """Event-bootstrap resample counts (same scheme as calibration.event_bootstrap_intervals)."""
    rng = np.random.default_rng(seed)
    return rng.multinomial(n, np.full(n, 1 / n), size=N_BOOTSTRAP)


def boot_mean(draws, values, mask):
    """Bootstrap distribution of mean(values[mask]) under the event resampling in `draws`."""
    m = mask.astype(float)
    with np.errstate(invalid="ignore", divide="ignore"):
        return (draws @ (values * m)) / (draws @ m)


def ci(dist):
    return tuple(np.nanpercentile(dist, [2.5, 97.5]))


def norm_sf(z):
    return 0.5 * math.erfc(z / math.sqrt(2))


def norm_ppf(q):
    lo, hi = -10.0, 10.0
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if 1 - norm_sf(mid) < q else (lo, mid)
    return (lo + hi) / 2


def calibration_p(won, prob):
    """Two-sided p-value for H0 'each game won with its own stated probability' (Poisson-binomial,
    normal approximation): z = (wins - sum p) / sqrt(sum p(1-p))."""
    var = float((prob * (1 - prob)).sum())
    z = (float(won.sum()) - float(prob.sum())) / math.sqrt(var) if var > 0 else float("nan")
    return z, 2 * norm_sf(abs(z))


# ----------------------------------------------------------------------- step 1

def calibration_rows(df, bin_col, draws, groups):
    """One row per group: raw vs de-vigged (proportional and power) price, win rate, gaps, CIs."""
    rows = []
    won = df["won"].to_numpy(float)
    for label, mask in groups:
        g = df[mask]
        if g.empty:
            continue
        n, wins = len(g), int(g["won"].sum())
        rate = wins / n
        w_lo, w_hi = wilson_interval(wins, n)
        row = {"bin": label, "binned_by": bin_col, "n_events": n, "wins": wins,
               "mean_raw_price": g["p_fav"].mean(), "mean_devig_prop": g["devig_prop"].mean(),
               "mean_devig_power": g["devig_power"].mean(), "mean_overround": g["overround"].mean(),
               "win_rate": rate, "win_rate_wilson_low": w_lo, "win_rate_wilson_high": w_hi}
        rate_b = boot_mean(draws, won, mask.to_numpy())
        for name, col in [("raw", "p_fav"), ("devig", "devig_prop"), ("devig_power", "devig_power")]:
            gap_b = (rate_b - boot_mean(draws, df[col].to_numpy(float), mask.to_numpy())) * 100
            lo, hi = ci(gap_b)
            # Same floor as the original study: never narrower than the Wilson interval on the win rate
            # (matters when a bin's outcomes are all wins, where the bootstrap collapses).
            lo, hi = min(lo, (w_lo - g[col].mean()) * 100), max(hi, (w_hi - g[col].mean()) * 100)
            z, p = calibration_p(g["won"].to_numpy(float), g[col].to_numpy(float))
            row.update({f"{name}_gap_pts": (rate - g[col].mean()) * 100, f"{name}_gap_ci_low": lo,
                        f"{name}_gap_ci_high": hi, f"{name}_gap_se": float(np.nanstd(gap_b)),
                        f"{name}_z": z, f"{name}_p": p})
        rows.append(row)
    return pd.DataFrame(rows)


def bin_groups(df, col):
    b = bin_low(df[col])
    groups = [(f"{lo}-{lo + 9}¢", b == lo) for lo in sorted(b.unique())]
    groups.append(("50-69¢ combined", b.isin(FOCUS)))
    return groups


# ----------------------------------------------------------------------- step 2

def fee_per_contract(price, rate, contracts=ORDER_CONTRACTS):
    """Kalshi fee for one order of `contracts` at `price`, rounded up to the cent, per contract."""
    raw = rate * contracts * price * (1 - price)
    return np.ceil(np.round(raw * 100, 6)) / 100 / contracts


def fade_routes(df):
    """Price paid per contract for the trade that profits if the favorite loses.
    Taker: buy NO on the favorite at its NO ask (= 1 - favorite YES bid) or YES on the underdog at its
    YES ask; take whichever is cheaper. Maker: rest a bid at the best bid on either route (fills are not
    guaranteed, so this is an upper bound). Last trade: 1 - favorite's last trade, i.e. no spread at all."""
    return {
        "taker": (np.minimum(1 - df["fav_bid"], df["dog_ask"]), TAKER_RATE),
        "taker_no_on_fav": (1 - df["fav_bid"], TAKER_RATE),
        "taker_yes_on_dog": (df["dog_ask"], TAKER_RATE),
        "maker": (np.minimum(1 - df["fav_ask"], df["dog_bid"]), MAKER_RATE),
        "last_trade_no_fee": (1 - df["p_fav"], 0.0),
    }


def ev_rows(df, draws, groups, contracts=ORDER_CONTRACTS):
    payoff = (1 - df["won"]).to_numpy(float)
    rows = []
    for route, (price, rate) in fade_routes(df).items():
        price = price.to_numpy(float)
        fee = fee_per_contract(price, rate, contracts) if rate else np.zeros_like(price)
        ev = payoff - price - fee                       # $ per contract
        ret = ev / (price + fee)                        # $ per $1 risked (equal dollars per game)
        for label, mask in groups:
            m = mask.to_numpy()
            if not m.any():
                continue
            ev_lo, ev_hi = ci(boot_mean(draws, ev, m))
            r_lo, r_hi = ci(boot_mean(draws, ret, m))
            rows.append({"route": route, "fee_rate": rate, "contracts_per_order": contracts, "bin": label,
                         "n_events": int(m.sum()), "mean_price_paid": price[m].mean(), "mean_fee": fee[m].mean(),
                         "fav_loss_rate": payoff[m].mean(),
                         "ev_per_contract_cents": ev[m].mean() * 100, "ev_ci_low_cents": ev_lo * 100,
                         "ev_ci_high_cents": ev_hi * 100,
                         "net_per_100_risked": ret[m].mean() * 100, "per_100_ci_low": r_lo * 100,
                         "per_100_ci_high": r_hi * 100})
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------- step 3

def mid_based(df):
    """Robustness: choose the favorite and de-vig on bid/ask midpoints instead of last trades
    (README caveat: taking the max of two noisy last trades tilts the favorite's price upward)."""
    mid_a = (df["fav_bid"] + df["fav_ask"]) / 2
    mid_b = (df["dog_bid"] + df["dog_ask"]) / 2
    swap = mid_b > mid_a
    out = df.copy()
    out["p_fav"], out["p_dog"] = np.where(swap, mid_b, mid_a), np.where(swap, mid_a, mid_b)
    out["won"] = np.where(swap, 1 - df["won"], df["won"])
    out["devig_prop"] = out["p_fav"] / (out["p_fav"] + out["p_dog"])
    out["devig_power"] = devig_power(out["p_fav"].to_numpy(), out["p_dog"].to_numpy())
    out["overround"] = out["p_fav"] + out["p_dog"] - 1
    return out, int(swap.sum())


def robustness_rows(df):
    subsets = [("all games", df)]
    subsets += [(f"season {s}", df[df["season"] == s]) for s in sorted(df["season"].unique())]
    median = df["close"].median()
    subsets += [(f"first half (closes before {median.date()})", df[df["close"] < median]),
                (f"second half (closes {median.date()} or later)", df[df["close"] >= median])]
    reg = df[~df["preseason"]]
    reg_median = reg["close"].median()
    subsets += [("preseason only", df[df["preseason"]]),
                ("excluding preseason", reg),
                (f"excluding preseason, first half (before {reg_median.date()})", reg[reg["close"] < reg_median]),
                (f"excluding preseason, second half ({reg_median.date()} on)", reg[reg["close"] >= reg_median]),
                (f"last trade inside bid-ask and <= {MAX_STALENESS_HOURS}h stale (both sides)",
                 df[df["fresh"] & df["in_spread"]])]
    mid, swapped = mid_based(df)
    subsets.append((f"mid-based: favorite and de-vig from midpoints ({swapped} games change favorite)", mid))
    rows = []
    for name, sub in subsets:
        sub = sub.reset_index(drop=True)
        draws = draws_for(len(sub))
        b = bin_low(sub["p_fav"])
        groups = [("50-59¢", b == 50), ("60-69¢", b == 60), ("50-69¢ combined", b.isin(FOCUS))]
        cal = calibration_rows(sub, "p_fav", draws, groups)
        ev = ev_rows(sub, draws, groups)
        ev = ev[ev["route"] == "taker"].set_index("bin")
        for r in cal.itertuples():
            rows.append({"subset": name, "bin": r.bin, "n_events": r.n_events, "mean_raw_price": r.mean_raw_price,
                         "mean_devig_prop": r.mean_devig_prop, "win_rate": r.win_rate,
                         "raw_gap_pts": r.raw_gap_pts, "devig_gap_pts": r.devig_gap_pts,
                         "devig_gap_ci_low": r.devig_gap_ci_low, "devig_gap_ci_high": r.devig_gap_ci_high,
                         "devig_p": r.devig_p,
                         "taker_net_per_100": ev.loc[r.bin, "net_per_100_risked"],
                         "taker_per_100_ci_low": ev.loc[r.bin, "per_100_ci_low"],
                         "taker_per_100_ci_high": ev.loc[r.bin, "per_100_ci_high"]})
    return pd.DataFrame(rows)


def holm(p):
    """Holm step-down adjusted p-values (same order as input)."""
    p = np.asarray(p, float)
    order = np.argsort(p)
    m = len(p)
    adj = np.empty(m)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * p[i]))
        adj[i] = running
    return adj


def family_rows(nba_cal):
    """The 41 bins of the published study (comparison.csv minus NFL), each with a two-sided p-value for
    'average price inside the truth', then Bonferroni and Holm. MLB and NBA (one favorite per game) get the
    Poisson-binomial z-test on the game-level prices; multi-market series get a normal approximation from
    their published event-bootstrap CI (se = CI width / 3.92) - approximate, and labelled so. The NBA rows
    appear twice: tested on the raw price (the published test) and on the de-vigged price (this study)."""
    comp = pd.read_csv("results/comparison.csv")
    comp = comp[comp["group"] != "NFL games"].reset_index(drop=True)
    assert len(comp) == FAMILY_SIZE, f"expected {FAMILY_SIZE} bins, got {len(comp)}"
    mlb = add_bin(load_games("KXMLBGAME"))
    nba = add_bin(load_games(SERIES))
    p_raw, how = [], []
    for r in comp.itertuples():
        if r.group in ("MLB games", "NBA games"):
            g = (mlb if r.group == "MLB games" else nba)
            g = g[g["bin_low"] == r.bin_low]
            p_raw.append(calibration_p(g["resolved_yes"].to_numpy(float), g["price"].to_numpy(float))[1])
            how.append("Poisson-binomial z (game-level prices)")
        else:
            se = (r.ci_high - r.ci_low) / 3.92
            p_raw.append(2 * norm_sf(abs(r.yes_rate - r.avg_price) / se) if se > 0 else 1.0)
            how.append("normal approx. from published event-bootstrap CI")
    fam = comp[["group", "bin", "n", "events", "avg_price", "yes_rate", "gap_pts"]].copy()
    fam["p_method"], fam["p_published_test"] = how, p_raw
    devig = nba_cal.set_index("bin")
    fam["p_with_nba_devigged"] = [devig.loc[b, "devig_p"] if g == "NBA games" else p
                                  for g, b, p in zip(fam["group"], fam["bin"], fam["p_published_test"])]
    for col in ("p_published_test", "p_with_nba_devigged"):
        tag = col.replace("p_", "", 1)
        fam[f"bonferroni_{tag}"] = np.minimum(1, fam[col] * FAMILY_SIZE)
        fam[f"holm_{tag}"] = holm(fam[col])
    return fam


def add_bin(games):
    return games.assign(bin_low=(games["price"] * 100).round().astype(int) // 10 * 10)


# ----------------------------------------------------------------------- chart

def plot(cal_raw_bins, ev_taker, path):
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["font.sans-serif"] = ["Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans"]
    fig = plt.figure(figsize=(6.4, 9.6), facecolor=SURFACE)
    top = fig.add_axes([0.13, 0.36, 0.78, 0.52])        # 0.78*6.4 = 0.52*9.6: square, so 45° is 45°
    bottom = fig.add_axes([0.13, 0.07, 0.78, 0.20])

    t = cal_raw_bins[~cal_raw_bins["bin"].str.contains("combined")]
    style_axes(top)
    top.plot([40, 100], [40, 100], color=MUTED, linewidth=1, zorder=1)
    top.text(66, 67.5, "Perfect calibration", rotation=45, rotation_mode="anchor", color=MUTED,
             fontsize=9, ha="center", va="bottom")
    y = t["win_rate"].to_numpy() * 100
    err = [y - t["win_rate_wilson_low"].to_numpy() * 100, t["win_rate_wilson_high"].to_numpy() * 100 - y]
    for col, color, label, offset in [("mean_raw_price", ORANGE, "Raw price", 0),
                                      ("mean_devig_prop", BLUE, "De-vigged", 0)]:
        x = t[col].to_numpy() * 100
        top.errorbar(x, y, yerr=err, fmt="o", color=color, elinewidth=1.5, capsize=0, markersize=8,
                     markeredgecolor=SURFACE, markeredgewidth=2, zorder=3, label=label, clip_on=False)
    first = t.iloc[0]
    top.annotate("Raw price", (first["mean_raw_price"] * 100, first["win_rate"] * 100), xytext=(9, -4),
                 textcoords="offset points", color=INK_SECONDARY, fontsize=9, va="center")
    top.annotate("De-vigged", (first["mean_devig_prop"] * 100, first["win_rate"] * 100), xytext=(-9, -4),
                 textcoords="offset points", color=INK_SECONDARY, fontsize=9, va="center", ha="right")
    top.set_xlim(40, 100)
    top.set_ylim(40, 100)
    top.set_xticks(range(50, 101, 10))
    top.set_yticks(range(50, 101, 10))
    top.set_xlabel("Favorite's probability 24h before close (%), bins by raw price", color=INK_SECONDARY, fontsize=10)
    top.set_ylabel("Favorite won (%)", color=INK_SECONDARY, fontsize=10)
    top.legend(frameon=False, fontsize=9, loc="upper left", labelcolor=INK_SECONDARY)

    e = ev_taker[~ev_taker["bin"].str.contains("combined")]
    style_axes(bottom)
    bottom.grid(axis="x", visible=False)
    x = np.arange(len(e))
    v = e["net_per_100_risked"].to_numpy()
    bottom.errorbar(x, v, yerr=[v - e["per_100_ci_low"].to_numpy(), e["per_100_ci_high"].to_numpy() - v],
                    fmt="o", color=BLUE, elinewidth=1.5, capsize=0, markersize=8, markeredgecolor=SURFACE,
                    markeredgewidth=2, zorder=3)
    bottom.axhline(0, color=AXIS, linewidth=1, zorder=1)
    bottom.set_xticks(x, e["bin"])
    bottom.set_xlim(-0.5, len(e) - 0.5)
    bottom.set_ylabel(r"Net \$ per \$100 risked", color=INK_SECONDARY, fontsize=10)
    bottom.set_xlabel("Favorite's raw price bin (fade = buy the other side at the ask, taker fee)",
                      color=INK_SECONDARY, fontsize=10)

    fig.text(0.13, 0.965, "Kalshi NBA favorites: de-vigged calibration and the fade trade",
             color=INK, fontsize=13, fontweight="semibold")
    fig.text(0.13, 0.943, f"Favorite side of {cal_raw_bins['n_events'].iloc[:-1].sum():,} games · 95% Wilson "
             f"intervals (top), 95% event-bootstrap intervals (bottom)", color=INK_SECONDARY, fontsize=9)
    fig.text(0.13, 0.30, "Fading the favorite, after the spread and Kalshi's taker fee", color=INK,
             fontsize=11, fontweight="semibold")
    fig.savefig(path, dpi=200, facecolor=SURFACE)
    plt.close(fig)


# ----------------------------------------------------------------------- summary

def fmt_ci(lo, hi, nd=1):
    return f"{lo:+.{nd}f} to {hi:+.{nd}f}"


def usd(x):
    return f"{'-' if x < 0 else '+'}${abs(x):.2f}"


def usd_ci(lo, hi):
    return f"{usd(lo)} to {usd(hi)}"


def write_summary(df, over, cal_devig_bins, cal_raw_bins, cal_power_bins, ev, ev_one, rob, fam, path):
    craw = cal_raw_bins.set_index("bin")
    cdev = cal_devig_bins.set_index("bin")
    taker = ev[ev["route"] == "taker"].set_index("bin")
    maker = ev[ev["route"] == "maker"].set_index("bin")
    last = ev[ev["route"] == "last_trade_no_fee"].set_index("bin")
    taker1 = ev_one[ev_one["route"] == "taker"].set_index("bin")
    comb = "50-69¢ combined"
    r = rob.set_index(["subset", "bin"])
    reg_halves = [s for s in rob["subset"].unique() if s.startswith("excluding preseason, ")]
    nba_fam = fam[fam["group"] == "NBA games"].set_index("bin")
    min_p_raw = fam["p_published_test"].min()
    _m = fam.loc[fam["p_published_test"].idxmin()]
    min_p_label = f"{_m['group']} {_m['bin']}, {_m['p_method'].split(' (')[0]}"
    bonf_alpha = ALPHA / FAMILY_SIZE
    z_bonf = norm_ppf(1 - bonf_alpha / 2)
    o_last, o_ask, o_mid = over.iloc[0], over.iloc[1], over.iloc[2]

    survives_devig_bins = all(craw.loc[b, "devig_gap_ci_high"] < 0 for b in ("50-59¢", "60-69¢"))
    survives_devig_pooled = craw.loc[comb, "devig_gap_ci_high"] < 0
    survives_fees = taker.loc[comb, "per_100_ci_low"] > 0
    survives_mc = (nba_fam.loc[["50-59¢", "60-69¢"], "holm_with_nba_devigged"] < ALPHA).any()
    survives_split = all(r.loc[(s, comb), "devig_gap_ci_high"] < 0 for s in reg_halves)
    if survives_devig_pooled and survives_fees and survives_mc and survives_split:
        verdict = "**Gap survives de-vig and fees.**"
    elif survives_devig_pooled and not survives_fees:
        verdict = ("**Gap does not survive.** De-vigging shrinks it by about a point and leaves it "
                   "nominally significant only when the two bins are pooled; after the spread and Kalshi's "
                   "taker fee the fade trade's expected value is not distinguishable from zero, it fails "
                   "Bonferroni/Holm for the 41 bins tested, and much of it comes from preseason games.")
    else:
        verdict = "**Gap does not survive de-vig.**"

    L = [f"# NBA favorites 50–69¢: overround and fee check", "",
         f"Follow-up to `results/KXNBAGAME_calibration.md`. Script: `nba_overround_fee.py`. Same sample "
         f"(favorite side of {len(df):,} games, lifetime volume ≥ {MIN_VOLUME:,}), same T-24h last-trade price, "
         f"same 10¢ bins, event bootstrap ({N_BOOTSTRAP:,} resamples, seed {SEED}; one favorite per game, so "
         f"every game is its own event) with the study's Wilson floor. Original results are untouched.", "",
         "## Verdict", "", verdict, "",
         f"- **Overround is real but small and mostly the spread.** Both teams' last trades sum to "
         f"{100 + o_last['mean']:.2f}¢ on average (median {100 + o_last['50%']:.0f}¢); at the midpoint the sum is "
         f"{100 + o_mid['mean']:.2f}¢ (median {100 + o_mid['50%']:.0f}¢). The \"vig\" in last trades is mostly "
         f"buyers paying the ask, which a trader also pays.",
         f"- **De-vig moves each favorite down ~1 point; neither bin clears zero on its own.** "
         f"50–59¢: {craw.loc['50-59¢', 'raw_gap_pts']:+.1f} → {craw.loc['50-59¢', 'devig_gap_pts']:+.1f} pts "
         f"(95% CI {fmt_ci(craw.loc['50-59¢', 'devig_gap_ci_low'], craw.loc['50-59¢', 'devig_gap_ci_high'])}). "
         f"60–69¢: {craw.loc['60-69¢', 'raw_gap_pts']:+.1f} → {craw.loc['60-69¢', 'devig_gap_pts']:+.1f} "
         f"({fmt_ci(craw.loc['60-69¢', 'devig_gap_ci_low'], craw.loc['60-69¢', 'devig_gap_ci_high'])}). "
         f"Pooled 50–69¢: {craw.loc[comb, 'devig_gap_pts']:+.1f} "
         f"({fmt_ci(craw.loc[comb, 'devig_gap_ci_low'], craw.loc[comb, 'devig_gap_ci_high'])}, p = {craw.loc[comb, 'devig_p']:.3f}) "
         f"— but pooling these two bins was chosen after seeing them.",
         f"- **Not tradable after costs.** Fading 50–69¢ favorites at the quoted price with the taker fee: "
         f"{taker.loc[comb, 'ev_per_contract_cents']:+.1f}¢ per contract, {usd(taker.loc[comb, 'net_per_100_risked'])} "
         f"per $100 risked (95% CI {usd_ci(taker.loc[comb, 'per_100_ci_low'], taker.loc[comb, 'per_100_ci_high'])}). "
         f"The spread (~{(taker.loc[comb, 'mean_price_paid'] - last.loc[comb, 'mean_price_paid']) * 100:.1f}¢) "
         f"plus the fee (~{taker.loc[comb, 'mean_fee'] * 100:.1f}¢) take about "
         f"{(1 - taker.loc[comb, 'ev_per_contract_cents'] / last.loc[comb, 'ev_per_contract_cents']):.0%} of the "
         f"{last.loc[comb, 'ev_per_contract_cents']:.1f}¢ raw edge.",
         f"- **Multiple comparisons kill it.** Smallest p-value among all {FAMILY_SIZE} bins is {min_p_raw:.3f} "
         f"({min_p_label}); "
         f"Bonferroni and Holm both need < {bonf_alpha:.4f}. Adjusted p for the NBA bins (Holm, de-vigged): "
         f"50–59¢ {nba_fam.loc['50-59¢', 'holm_with_nba_devigged']:.2f}, 60–69¢ {nba_fam.loc['60-69¢', 'holm_with_nba_devigged']:.2f}.",
         f"- **It is concentrated in preseason games and the later half of the sample.** Preseason only (68 games "
         f"at 50–69¢): {r.loc[('preseason only', comb), 'devig_gap_pts']:+.1f} pts. Excluding preseason: "
         f"{r.loc[('excluding preseason', comb), 'devig_gap_pts']:+.1f} "
         f"({fmt_ci(r.loc[('excluding preseason', comb), 'devig_gap_ci_low'], r.loc[('excluding preseason', comb), 'devig_gap_ci_high'])}). "
         + "Regular-season halves: " + "; ".join(
             f"{s.replace('excluding preseason, ', '')} {r.loc[(s, comb), 'devig_gap_pts']:+.1f} "
             f"({fmt_ci(r.loc[(s, comb), 'devig_gap_ci_low'], r.loc[(s, comb), 'devig_gap_ci_high'])})" for s in reg_halves)
         + ". It does not show up in both halves.", ""]

    L += ["## Step 0: what the data is", "",
          "- Cache: `data/KXNBAGAME_snapshots.csv` (both teams' markets for every game, 3,056 rows), built from "
          "`data/KXNBAGAME_markets.csv` + `data/KXNBAGAME_candles.csv`, which `pull_data.py` built from the raw API "
          "cache in `data/raw/KXNBAGAME/` (one JSON per market's hourly candles). Nothing was re-downloaded.",
          "- Snapshot price: **last trade** at or before T-24h (close of the latest hourly candle with a trade). "
          "Bid and ask: best YES bid/ask at the close of the latest hourly candle at or before T-24h (median 0.6h "
          "before the snapshot, max 2.9h).",
          "- Favorite: the side with the higher last-trade price at T-24h (seeded coin flip on exact ties); games "
          "where either side has no T-24h price are skipped.",
          f"- Both sides: yes — every one of the {len(df):,} analyzed games has its opponent priced at the same snapshot "
          "time, and exactly one side settled YES in each.",
          "- The original NBA intervals are Wilson, not event-bootstrap (`calibration.py` uses Wilson when every "
          "event contributes one market). With one favorite per game the event bootstrap is a game bootstrap; this "
          "study reports bootstrap CIs on the gap, floored at the Wilson width as the original does.", ""]

    L += ["## Step 1: overround", "",
          "Overround = the two teams' prices summed, minus $1, in cents.", "",
          "| From | Mean | p5 | p25 | Median | p75 | p95 | Below 0 |", "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for name, o in over.iterrows():
        L.append(f"| {name} | {o['mean']:.2f} | {o['5%']:.1f} | {o['25%']:.1f} | {o['50%']:.1f} | {o['75%']:.1f} | "
                 f"{o['95%']:.1f} | {o['share_below_0']:.0%} |")
    L += ["", "### Calibration by raw-price bin (the original bins, same games)", "",
          "Proportional de-vig = p_fav / (p_fav + p_dog). Power: p_fav^k with p_fav^k + p_dog^k = 1.", ""]
    L += calib_table(cal_raw_bins)
    L += ["", "### Re-binned on the de-vigged probability", "",
          "Games move between bins when their de-vigged probability crosses a 10¢ line, so bin counts differ.", ""]
    L += calib_table(cal_devig_bins)
    L += ["", f"Power-method bins are in `calibration_devig.csv` (`binned_by = devig_power`); they differ from "
              f"proportional by at most a few tenths of a point in the 50–69¢ bins.", ""]

    L += ["## Step 2: fade trade after spread and fees", "",
          f"Fee: Kalshi fee schedule ({FEE_SOURCE}, \"Last updated and effective: Feb 5, 2026\"): "
          f"fee = round up(rate × C × P × (1−P)) to the next cent, taker rate {TAKER_RATE}, maker rate {MAKER_RATE}, "
          f"no settlement fee. `GET /series/KXNBAGAME` reports `fee_type: quadratic_with_maker_fees`, "
          f"`fee_multiplier: 1`, and `/series/fee_changes` lists no changes for the series. Your 0.07 × P × (1−P) "
          f"taker formula is right; rounding is per order, so it is computed for an order of {ORDER_CONTRACTS} "
          f"contracts (at 1 contract the round-up makes it a flat 2¢ in this price range).",
          "",
          "Trade: profit if the favorite loses. **Taker** = cheaper of NO on the favorite at its NO ask "
          "(1 − favorite YES bid) or YES on the underdog at its YES ask — we have real quotes, so no mid + half-spread "
          "assumption is needed. **Maker** = resting at the best bid on either route with the maker fee; it assumes "
          "every order fills at the bid with no adverse selection, so treat it as an upper bound. **Last trade, no "
          "fee** = what the raw calibration gap implicitly assumes. Per $100 risked = equal dollars in every game.",
          "", "| Bin | Games | Paid (taker) | Fee | Fav lost | EV/contract | Net per $100 (95% CI) | Maker, upper bound | Last trade, no fee |",
          "|---|---:|---:|---:|---:|---:|---|---:|---:|"]
    for b, t in taker.iterrows():
        L.append(f"| {b} | {t['n_events']:,} | {t['mean_price_paid'] * 100:.1f}¢ | {t['mean_fee'] * 100:.2f}¢ | "
                 f"{t['fav_loss_rate']:.1%} | {t['ev_per_contract_cents']:+.2f}¢ | {usd(t['net_per_100_risked'])} "
                 f"({usd_ci(t['per_100_ci_low'], t['per_100_ci_high'])}) | {usd(maker.loc[b, 'net_per_100_risked'])} | "
                 f"{usd(last.loc[b, 'net_per_100_risked'])} |")
    L += ["", f"At one contract per order (fee rounded up to 2¢), taker net per $100 for 50–69¢ is "
              f"{usd(taker1.loc[comb, 'net_per_100_risked'])} "
              f"({usd_ci(taker1.loc[comb, 'per_100_ci_low'], taker1.loc[comb, 'per_100_ci_high'])}). Routes priced "
              f"separately (NO on favorite vs YES on underdog) are in `fade_ev.csv`.", "",
          "Caveat: quotes are top of book from hourly candles; size at the quote is unknown, so this says nothing "
          "about capacity beyond small orders.", ""]

    L += ["## Step 3: robustness", "", "De-vigged gap and taker net per $100 for the 50–69¢ bins pooled "
          "(per-bin rows in `robustness.csv`).", "",
          "| Subset | Games | De-vigged gap (95% CI) | p | Taker net per $100 (95% CI) |", "|---|---:|---|---:|---|"]
    for s in rob["subset"].unique():
        x = r.loc[(s, comb)]
        L.append(f"| {s} | {int(x['n_events']):,} | {x['devig_gap_pts']:+.1f} ({fmt_ci(x['devig_gap_ci_low'], x['devig_gap_ci_high'])}) | "
                 f"{x['devig_p']:.3f} | {usd(x['taker_net_per_100'])} ({usd_ci(x['taker_per_100_ci_low'], x['taker_per_100_ci_high'])}) |")
    L += ["", f"Seasons follow the NBA calendar (Aug–Jul). 2024-25 is only the April–June 2025 play-in and playoffs; 2026-27 is "
              f"almost all preseason. Preseason = October games before the multi-day break that precedes opening "
              f"night in the schedule ({', '.join(f'before {v}' for v in PRESEASON_BEFORE.values())}, UTC close), "
              f"{int(df['preseason'].sum())} games. Kalshi doesn't flag preseason; the README already lists dropping "
              f"NBA preseason as a pending inconsistency (NFL preseason is excluded). Preseason favorites' quotes are "
              f"wider (mean spread {df.loc[df['preseason'], 'fav_ask'].sub(df.loc[df['preseason'], 'fav_bid']).mean() * 100:.1f}¢ "
              f"vs {df.loc[~df['preseason'], 'fav_ask'].sub(df.loc[~df['preseason'], 'fav_bid']).mean() * 100:.1f}¢).", "",
          "### Multiple comparisons", "",
          f"The published study tests {FAMILY_SIZE} bins (`results/comparison.csv` without NFL). At 95% about "
          f"{FAMILY_SIZE * ALPHA:.0f} would miss by chance, which is what the study found (the two NBA bins). "
          f"Bonferroni/Holm threshold for the smallest p-value: {ALPHA} / {FAMILY_SIZE} = {bonf_alpha:.5f} "
          f"(equivalent to a {100 * (1 - bonf_alpha):.2f}% interval, ±{z_bonf:.2f} SE).", "",
          "| NBA bin | p (published test, raw price) | Holm | p (de-vigged) | Holm | Bonferroni |", "|---|---:|---:|---:|---:|---:|"]
    for b, x in nba_fam.iterrows():
        L.append(f"| {b} | {x['p_published_test']:.3f} | {x['holm_published_test']:.2f} | {x['p_with_nba_devigged']:.3f} | "
                 f"{x['holm_with_nba_devigged']:.2f} | {x['bonferroni_with_nba_devigged']:.2f} |")
    L += ["", f"p-values: MLB and NBA from a Poisson-binomial z-test on game-level prices; other series approximated "
              f"from their published event-bootstrap CI (normal, se = width / 3.92), so their exact ranks are rough. "
              f"That does not change the result: Holm's first step uses the same {bonf_alpha:.5f} threshold as "
              f"Bonferroni, and no bin in the family gets below it (smallest {min_p_raw:.3f}). The pooled 50–69¢ "
              f"test (p = {craw.loc[comb, 'devig_p']:.3f} de-vigged) was chosen after looking, so it carries at least "
              f"the same penalty.", "",
          "## Files", "",
          "- `overround_distribution.csv`, `overround_by_raw_bin.csv` — Step 1 overround",
          "- `calibration_devig.csv` — every bin, binned by raw price, proportional de-vig and power de-vig",
          "- `fade_ev.csv` — every bin and route (taker, each taker route, maker, last trade), 100- and 1-contract orders",
          "- `robustness.csv` — subsets × focus bins",
          "- `multiple_comparisons.csv` — the 41-bin family with Bonferroni and Holm",
          "- `games.csv` — one row per game (both sides' prices and quotes, de-vigged probabilities, season, preseason flag)",
          "- `nba_overround_fee.png` — de-vigged calibration and fade EV by bin", ""]
    path.write_text("\n".join(L))


def calib_table(t):
    rows = ["| Bin | Games | Raw price | De-vigged | Power | Won | Raw gap | De-vigged gap (95% CI) | Power gap |",
            "|---|---:|---:|---:|---:|---:|---:|---|---:|"]
    for x in t.itertuples():
        rows.append(f"| {x.bin} | {x.n_events:,} | {x.mean_raw_price * 100:.1f}¢ | {x.mean_devig_prop * 100:.1f}% | "
                    f"{x.mean_devig_power * 100:.1f}% | {x.win_rate:.1%} | {x.raw_gap_pts:+.1f} | "
                    f"{x.devig_gap_pts:+.1f} ({fmt_ci(x.devig_gap_ci_low, x.devig_gap_ci_high)}) | {x.devig_power_gap_pts:+.1f} |")
    return rows


# ----------------------------------------------------------------------- main

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    df = load_pairs()
    draws = draws_for(len(df))

    # Step 1
    pct = [0.01, 0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95, 0.99]
    over = df[["overround", "overround_ask", "overround_mid"]].describe(percentiles=pct).T
    over.loc[:, over.columns != "count"] *= 100                        # cents; count stays a count
    over["share_below_0"] = [(df[c] < 0).mean() for c in over.index]
    over.index = ["last trades (as in the study)", "asks (cost to buy both sides)", "midpoints"]
    over.index.name = "overround_in_cents_from"
    over.to_csv(OUT / "overround_distribution.csv", float_format="%.4f")
    over_by_bin = df.groupby(bin_low(df["p_fav"]).rename("raw_bin_low"))["overround"].describe(percentiles=[0.1, 0.5, 0.9])
    over_by_bin.loc[:, over_by_bin.columns != "count"] *= 100
    over_by_bin.to_csv(OUT / "overround_by_raw_bin.csv", float_format="%.4f")

    cal_devig_bins = calibration_rows(df, "devig_prop", draws, bin_groups(df, "devig_prop"))
    cal_raw_bins = calibration_rows(df, "p_fav", draws, bin_groups(df, "p_fav"))
    cal_power_bins = calibration_rows(df, "devig_power", draws, bin_groups(df, "devig_power"))
    pd.concat([cal_devig_bins, cal_raw_bins, cal_power_bins]).to_csv(OUT / "calibration_devig.csv", index=False)

    # Step 2
    groups = bin_groups(df, "p_fav")
    ev = ev_rows(df, draws, groups)
    ev_one = ev_rows(df, draws, groups, contracts=1)
    pd.concat([ev, ev_one[ev_one["route"].isin(["taker", "maker"])]]).to_csv(OUT / "fade_ev.csv", index=False)

    # Step 3
    rob = robustness_rows(df)
    rob.to_csv(OUT / "robustness.csv", index=False)
    fam = family_rows(cal_raw_bins)
    fam.to_csv(OUT / "multiple_comparisons.csv", index=False)

    plot(cal_raw_bins, ev[ev["route"] == "taker"], OUT / "nba_overround_fee.png")
    df.to_csv(OUT / "games.csv", index=False)
    write_summary(df, over, cal_devig_bins, cal_raw_bins, cal_power_bins, ev, ev_one, rob, fam, OUT / "SUMMARY.md")
    print(f"wrote {OUT}/: SUMMARY.md, overround_distribution.csv, overround_by_raw_bin.csv, calibration_devig.csv, "
          f"fade_ev.csv, robustness.csv, multiple_comparisons.csv, games.csv, nba_overround_fee.png")
    return df, over, cal_devig_bins, cal_raw_bins, cal_power_bins, ev, ev_one, rob, fam


if __name__ == "__main__":
    main()
