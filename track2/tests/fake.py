"""Made-up markets for testing. No real price is used in any test."""
import numpy as np
import pandas as pd
from data import PRE, POST

N = PRE + POST + 1


def flat_day(opens):
    """One day from 66 opens: each minute runs straight from its open to the next open."""
    o = np.array(opens, float)
    c = np.r_[o[1:], o[-1]]
    return np.stack([o, np.maximum(o, c), np.minimum(o, c), c], axis=1)


def market(n_event=432, n_ordinary=1800, seed=0, follow_edge=0.0, steps=20):
    """Random walk with a news burst. follow_edge adds drift (in R) after minute 15, along the first move."""
    rng = np.random.default_rng(seed)
    n = n_event + n_ordinary
    vol = np.full((n, N), .35)
    vol[:n_event, PRE:PRE + 1] = 1.6
    vol[:n_event, PRE + 1:PRE + 16] = .6
    tick = rng.normal(size=(n, N, steps)) * (vol / steps ** .5)[:, :, None]
    lead = np.sign(tick[:, PRE:PRE + 15].sum(axis=(1, 2)))
    R = np.full(n, 3.0)
    tick[:n_event, PRE + 15:PRE + POST] += (follow_edge * R * lead / (45 * steps))[:n_event, None, None]
    path = 1300 + tick.reshape(n, -1).cumsum(axis=1).reshape(n, N, steps)
    prev = np.concatenate([np.full((n, 1), 1300.), path[:, :-1, -1]], axis=1)
    bars = np.stack([prev, np.maximum(path.max(axis=2), prev), np.minimum(path.min(axis=2), prev), path[:, :, -1]], axis=2)
    dates = np.r_[pd.date_range("2009-06-01", "2021-12-01", periods=n_event), pd.date_range("2009-06-02", "2021-12-02", periods=n_ordinary)]
    z = np.where(rng.random(n) < 137 / 433, 2.0, 0.5)
    days = pd.DataFrame({"fam": np.where(np.arange(n) < n_event, "CPI", None), "z_CPI": z, "z_NFP": np.nan, "z_PCE": np.nan, "R": R,
                         "kind": np.where(np.arange(n) < n_event, "event", "ordinary")}, index=pd.DatetimeIndex(dates))
    return days, bars
