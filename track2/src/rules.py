"""The three kinds of rule. Each returns profit per ounce in dollars BEFORE the spread cost, NaN = no trade.

Nothing here may read a price later than the moment it acts on. tests/ checks that by scrambling the future.
"""
import hashlib
import json
import numpy as np
from data import PRE, H, L, before_news, last_before, price_at

STOP_SLIP = 0.10                        # dollars per ounce, each time a stop order fills

LIMITS = {"start_min": (5, 45), "exit_min": (10, 60), "stop_R": (0.25, 5), "min_surprise": (0, 5)}         # before 08:35 the real spread is far above our cost
NEEDS = {"breakout": {"start_min", "exit_min", "stop_R", "min_surprise", "families"},
         "fade": {"start_min", "exit_min", "min_surprise", "families"},
         "follow": {"start_min", "exit_min", "min_surprise", "families"}}
NOTES = {"id", "why", "approved"}       # words only, they do not change the test


def check_rule(r):
    assert r["kind"] in NEEDS, f"{r['id']}: unknown kind"
    fields = set(r) - NOTES - {"kind"}
    assert fields == NEEDS[r["kind"]], f"{r['id']}: needs exactly {sorted(NEEDS[r['kind']])}"
    for k, (lo, hi) in LIMITS.items():
        assert k not in r or lo <= r[k] <= hi, f"{r['id']}: {k} must be {lo}-{hi}"
    assert all(type(r[k]) is int for k in ("start_min", "exit_min")), f"{r['id']}: minutes must be whole numbers"
    assert len(set(r["families"])) == len(r["families"]), f"{r['id']}: family listed twice"
    assert r["exit_min"] > r["start_min"], f"{r['id']}: exit must be after start"
    assert r["families"] and set(r["families"]) <= {"NFP", "CPI", "PCE"}, f"{r['id']}: bad families"
    assert r["why"].strip(), f"{r['id']}: write the reason first"


def fingerprint(r, cost):
    """Same settings give the same fingerprint, whatever the id or wording."""
    s = {k: (sorted(v) if isinstance(v, list) else float(v) if not isinstance(v, str) else v)
         for k, v in r.items() if k not in NOTES}
    return hashlib.sha256(json.dumps([s, float(cost)], sort_keys=True).encode()).hexdigest()[:10]


def follow(bars, R, r):
    """At start_min trade WITH the move since just before the news. Exit at exit_min.

    The side is decided on the last price seen before start_min, then filled at the next one.
    """
    side = np.sign(last_before(bars, r["start_min"]) - before_news(bars))
    profit = side * (price_at(bars, r["exit_min"]) - price_at(bars, r["start_min"]))
    return np.where(side == 0, np.nan, profit)


def fade(bars, R, r):
    """The same trade the other way round."""
    return -follow(bars, R, r)


def breakout(bars, R, r):
    end = price_at(bars, r["exit_min"])
    return np.array([one_breakout(bars[i], R[i] * r["stop_R"], end[i], r) for i in range(len(bars))])


def one_breakout(day, stop_size, end, r, slip=STOP_SLIP):
    """One day of the breakout rule, minute by minute, using only what each minute shows.

    Stop orders fill at the first price BEYOND the level, so the entry and the stop-out each pay `slip`.
    """
    first = day[PRE:PRE + r["start_min"]]
    if np.isnan(first[:, H]).all() or not np.isfinite([stop_size, end]).all():
        return np.nan
    top, bottom = np.nanmax(first[:, H]), np.nanmin(first[:, L])
    full_loss = -stop_size - 2 * slip
    side = 0                                            # 1 = long, -1 = short, 0 = still waiting
    for o, h, l, _ in day[PRE + r["start_min"]:PRE + r["exit_min"]]:
        if np.isnan(o):
            continue
        if side == 0:
            if o > top:
                side, enter = 1, o                      # opened above the range: filled there, at the worse price
            elif o < bottom:
                side, enter = -1, o
            elif h > top and l < bottom:
                return full_loss                        # crossed both sides, order unknown: assume the worst
            elif h > top:
                side, enter = 1, top
            elif l < bottom:
                side, enter = -1, bottom
            else:
                continue
            stop = enter - side * stop_size
        elif (o - stop) * side <= 0:
            return (o - enter) * side - 2 * slip        # opened beyond the stop: loses more than planned
        if ((l if side > 0 else h) - stop) * side <= 0:
            return full_loss                            # touched the stop, entry minute included
    return (end - enter) * side - slip if side else np.nan


KINDS = {"follow": follow, "fade": fade, "breakout": breakout}
