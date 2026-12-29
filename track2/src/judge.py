"""The first question, then the pass line: five checks, all must hold. Everything is in R (see data.build_days)."""
import numpy as np
import pandas as pd
from data import FAMILIES, before_news, last_before, price_at
from rules import KINDS

SPLIT = pd.Timestamp("2015-08-28")      # fixed before any result was seen
BOOTSTRAPS = 20000
TOO_FEW = 30                            # fewer trades than this is not a test


def trades(days, bars, r, kind):
    """Profit per trade for one rule on 'event' or 'ordinary' days."""
    pick = days.kind.eq(kind)
    if kind == "event":
        pick &= days.fam.fillna("").str.split("+").map(lambda f: bool(set(f) & set(r["families"])))
        if r["min_surprise"] > 0:
            z = days[[f"z_{f}" for f in r["families"]]].abs().max(axis=1)   # only the families this rule trades
            pick &= z >= r["min_surprise"]                 # a missing surprise is never a trade
    d, b = days[pick], bars[pick.to_numpy()]
    R = d.R.to_numpy()
    t = pd.DataFrame({"gross": KINDS[r["kind"]](b, R, r) / R,
                      "hold": (price_at(b, r["exit_min"]) - price_at(b, r["start_min"])) / R,
                      "R": R}, index=d.index)
    return t.dropna(subset=["gross"])


def first_question(days, bars, seed=1):
    """Asked before any rule: does a higher-than-expected number move gold? Information only, never a pass.

    at_once = just before the news to 08:45. This is the health check: strong jobs data should push gold DOWN straight away.
              If NFP does not show that, distrust the clock, the prices or the surprises.
    later   = 08:45 to 09:30. This is the question: is anything left after the first 15 minutes?
              It only sees big effects, so a blank answer here never kills a rule.
    Rank correlation, so the giant 2020 surprises cannot decide it. p comes from shuffling the surprises.
    """
    rng, out = np.random.default_rng(seed), {}
    news = days.kind.eq("event").to_numpy()
    d, b = days[news], bars[news]
    z = d[[f"z_{f}" for f in FAMILIES]]
    now = (last_before(b, 15) - before_news(b)) / d.R
    later = (price_at(b, 60) - price_at(b, 15)) / d.R
    biggest = z.where(z.abs().eq(z.abs().max(axis=1), axis=0)).bfill(axis=1).iloc[:, 0]   # two families at once
    for name, s in [("ALL", biggest)] + [(f, z[f"z_{f}"]) for f in FAMILIES]:
        row = {}
        for label, move in (("at_once", now), ("later", later)):
            t = pd.DataFrame({"z": s, "move": move}).dropna().rank()
            row["n"] = len(t)
            if len(t) < TOO_FEW:
                continue
            a, m = ((t[c] - t[c].mean()).to_numpy() for c in t)
            size = (a @ a * (m @ m)) ** .5
            shuffled = np.array([rng.permutation(a) @ m for _ in range(4000)])
            row |= {label: a @ m / size, f"{label}_p": (1 + (abs(shuffled) >= abs(a @ m)).sum()) / 4001}
        out[name] = row
    return pd.DataFrame(out).T


def bound(x, share, seed):
    """The average profit we would still expect if luck was among the worst `share` of 20,000 redraws of the events.

    This is the bootstrap-t: it also redraws the spread of results, so a few rare big losses
    hiding among many small wins cannot make a rule look safer than it is.
    """
    rng, off = np.random.default_rng(seed), []
    for _ in range(BOOTSTRAPS // 1000):
        redraw = rng.choice(x, (1000, len(x)))
        off.append((redraw.mean(axis=1) - x.mean()) / redraw.std(axis=1, ddof=1))
    return float(x.mean() - np.quantile(np.concatenate(off), 1 - share) * x.std(ddof=1))


def level(tries):
    """5% shared by every try so far. Never looser than for the first three, even if they are run one by one."""
    return .05 / max(tries, 3)


def judge(days, bars, r, cost_usd, tries, seed=1):
    ev, od = trades(days, bars, r, "event"), trades(days, bars, r, "ordinary")
    out = {"trades": len(ev), "ordinary_trades": len(od)}
    late = ev.index >= SPLIT
    if min((~late).sum(), late.sum(), len(od)) < TOO_FEW:
        return {**out, "SURVIVES": False, "verdict": "NOT JUDGED"}      # too few trades to say anything
    net = ev.gross - cost_usd / ev.R
    out |= {"gross": ev.gross.mean(), "net": net.mean(), "net_first_half": net[~late].mean(), "net_second_half": net[late].mean(),
            "t_gross": ev.gross.mean() / ev.gross.std() * len(ev) ** .5,
            "lower_bound": bound(ev.gross.to_numpy(), level(tries), seed),
            "ordinary_gross": od.gross.mean(), "just_hold": ev.hold.mean()}
    checks = {"1_profit_after_cost": out["net"] > 0,
              "2_both_halves": out["net_first_half"] > 0 and out["net_second_half"] > 0,
              "3_not_luck": out["lower_bound"] > 0,
              "4_beats_ordinary_days": out["gross"] > out["ordinary_gross"],
              "5_beats_holding": out["gross"] > out["just_hold"]}
    survives = all(checks.values())
    out |= {k: bool(v) for k, v in checks.items()} | {"SURVIVES": bool(survives)}

    # Below: information only. It says HOW a rule passed or failed, never whether.
    cost_beaten = bound(net.to_numpy(), level(tries), seed) > 0         # the luck check again, now after cost
    out |= {"net_low": bound(net.to_numpy(), .025, seed), "net_high": bound(net.to_numpy(), .975, seed),
            "break_even_cost_usd": ev.gross.mean() / (1 / ev.R).mean(), "win_share": (net > 0).mean(), "swing": ev.gross.std()}
    if survives:
        out["verdict"] = "STRONG PASS" if cost_beaten else "WEAK PASS"  # weak: real effect, cost not surely beaten
    else:
        out["verdict"] = "RULED OUT" if out["net_high"] < 0 else "NOT PROVEN"   # ruled out: loses even with good luck
    return out
