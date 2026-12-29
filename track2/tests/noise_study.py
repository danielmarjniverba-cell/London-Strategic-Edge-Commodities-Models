"""How often does pure noise fool us, if someone keeps changing the rules? Run by hand: python tests/noise_study.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import numpy as np
import judge
from fake import market

judge.BOOTSTRAPS = 2000
F = ["NFP", "CPI", "PCE"]
base = dict(families=F, exit_min=60, min_surprise=0)
FIRST = [dict(base, kind="breakout", start_min=5, stop_R=1.), dict(base, kind="fade", start_min=15), dict(base, kind="follow", start_min=15, min_surprise=1.)]


def tweak(r, rng):
    r = dict(r)
    k = rng.choice([k for k in ("start_min", "exit_min", "stop_R", "min_surprise") if k in r])
    r[k] = {"start_min": rng.choice([5, 10, 15, 20, 30]), "exit_min": rng.choice([35, 45, 60]),
            "stop_R": rng.choice([.5, .75, 1., 1.5, 2.]), "min_surprise": rng.choice([0, 1.])}[k]
    return r


def hunt(seed, edge=0.):
    """Start with the 3 rules, then 9 times change the best one so far and keep the improvement."""
    rng = np.random.default_rng(seed)
    days, bars = market(seed=seed, follow_edge=edge)
    res = [(judge.judge(days, bars, r, .6, 3), r) for r in FIRST]
    first3 = any(x["SURVIVES"] for x, _ in res)
    loose = any(x["net"] > 0 for x, _ in res)
    for n in range(4, 13):
        best = max(res, key=lambda x: x[0]["net"])[1]
        r = tweak(best, rng)
        res.append((judge.judge(days, bars, r, .6, n), r))
        loose |= res[-1][0].get("net", -1) > 0
    return first3, any(x["SURVIVES"] for x, _ in res), loose


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    for edge in (0., .34):
        h = np.array([hunt(s, edge) for s in range(n)])
        print(f"edge {edge} R: first 3 rules pass {h[:, 0].mean():.1%}, after 12 tries {h[:, 1].mean():.1%}, just 'made money after cost' {h[:, 2].mean():.1%}  (n={n})")
    days, bars = market(20000, 0, seed=99)
    x = judge.trades(days, bars, FIRST[0], "event").gross
    print("Built-in bias of rule A on pure noise, R per trade:", round(x.mean(), 4), "+/-", round(x.std() / len(x) ** .5, 4), "trades", len(x))
