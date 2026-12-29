"""check | list | run <ids> --real"""
import argparse
import csv
import datetime as dt
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import data
import judge
import rules

if not __debug__:
    sys.exit("Do not use python -O: it switches the safety checks off")

HOME = Path(__file__).resolve().parent.parent
LOG = HOME / "results" / "trials.csv"
MAX_TRIES = 12                          # agreed before the first run. Raising it later defeats the point
MIN_COST = 0.60                         # dollars per ounce, agreed before the first run
FIELDS = ["when_utc", "rule_id", "fingerprint", "tries_so_far", "code", "data", "settings"]


def sha(paths):
    h = hashlib.sha256()
    for p in sorted(paths):
        h.update(Path(p).read_bytes())
    return h.hexdigest()[:12]


def read_log(path):
    return list(csv.DictReader(open(path))) if path.exists() else []


def load_rules():
    cfg = json.loads((HOME / "rules.json").read_text())
    ids = [r["id"] for r in cfg["rules"]]
    assert len(ids) == len(set(ids)), "two rules share an id"
    assert cfg["cost_usd"] >= MIN_COST, f"the cost cannot go below the agreed {MIN_COST}"
    for r in cfg["rules"]:
        rules.check_rule(r)
    return cfg


def used(log):
    """One try = one set of settings on one version of the code and data. Changing any of them is a new try."""
    return {(x["fingerprint"], x["code"], x["data"]) for x in log}


def log_tries(chosen, cost, path, code, data_hash):
    """Write the tries down BEFORE any result exists. Returns the number of tries used so far."""
    assert path.exists(), "trials.csv is missing. Get it back from git, never start a new one"
    old = read_log(path)
    seen = used(old)
    done = [int(m[1]) for p in path.parent.glob("result_*.csv") if (m := re.search(r"_try(\d+)_", p.name))]
    assert len(seen) >= max(done, default=0), "trials.csv is older than the results beside it. Get the newest one back"
    ran = {row["rule_id"]: row["fingerprint"] for row in old}
    for r in chosen:
        fp = rules.fingerprint(r, cost)
        assert r["approved"].strip(), f"{r['id']} is not approved yet"
        assert ran.get(r["id"], fp) == fp, f"{r['id']} was changed after it was run. Give the new version a new id"
        seen.add((fp, code, data_hash))
    assert len(seen) <= MAX_TRIES, f"{len(seen)} tries would pass the limit of {MAX_TRIES}. This data is used up"
    with open(path, "a", newline="") as f:
        w = csv.DictWriter(f, FIELDS)
        for r in chosen:
            w.writerow({"when_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "rule_id": r["id"],
                        "fingerprint": rules.fingerprint(r, cost), "tries_so_far": len(seen), "code": code, "data": data_hash,
                        "settings": json.dumps({k: v for k, v in r.items() if k not in rules.NOTES} | {"cost_usd": cost})})
    return len(seen)


def load_all():
    px = data.load_prices(HOME / "data")
    cal = data.load_calendar(HOME / "data" / "calendar_2009_2021.csv")
    nfp = data.load_nfp_first(HOME / "reference" / "nfp_first_estimates.csv")
    return px, *data.build_days(px, cal, nfp)


def audit(px, days, bars):
    """Sizes and counts only. Nothing here may show direction or profit."""
    size = np.log(bars[:, :, data.H] / bars[:, :, data.L]) * 1e4
    ev = days.kind.eq("event").to_numpy()
    print("Days:", days.kind.value_counts().to_dict())
    print("Releases skipped:", days[days.fam.notna() & days.kind.eq("skip")].why_skipped.value_counts().to_dict())
    print("Average minute range, basis points (should jump at 0):",
          {m: round(float(np.nanmean(size[ev, m + data.PRE])), 1) for m in (-5, -2, -1, 0, 1, 5, 15, 30, 59)})
    n = pd.Series(1, index=px.index)
    hours = n.groupby([px.index.normalize(), px.index.hour]).sum().unstack(fill_value=0).reindex(columns=range(24), fill_value=0)
    hours = hours[(hours.index.dayofweek < 4) & ((hours > 0).sum(axis=1) >= 21)]
    pit = hours[[14, 15, 16, 17, 18, 19]]
    broke = pit.idxmin(axis=1)[pit.min(axis=1) <= 10]
    odd = broke[broke != 17]
    runs = odd.index.to_series().diff().le(pd.Timedelta(days=1)).sum()
    print(f"Clock check 1, the daily 17:00 break: right on {(broke == 17).sum()} of {len(broke)} days it can be seen; "
          f"odd days on their own (holidays): {len(odd)}, back to back: {runs}")
    assert runs == 0, "the clock is off for several days in a row"
    jump = {y: float(np.nanmean(size[ev & (days.index.year == y), data.PRE]) / np.nanmean(size[ev & (days.index.year == y), :data.PRE - 1]))
            for y in sorted(set(days.index.year[ev]))}
    print("Clock check 2, how much wilder 08:30 is than 08:25-08:28 on release days:", {y: round(v, 1) for y, v in jump.items()})
    assert min(jump.values()) > 1.5, "in some year the news does not show up at 08:30"
    big = days.loc[ev, ["z_NFP", "z_CPI", "z_PCE"]].abs().max(axis=1) >= 1
    print("Releases with a big surprise:", int(big.sum()), "| before and after 2015-08-28:",
          int(big[:"2015-08-27"].sum()), int(big["2015-08-28":].sum()))
    print("Cost of $0.60 in R, median:", round(float((.6 / days.R[ev]).median()), 3))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["check", "list", "run"])
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--real", action="store_true", help="yes, look at real results")
    a = ap.parse_args()
    cfg, log = load_rules(), read_log(LOG)
    if a.what == "check":
        return audit(*load_all())
    if a.what == "list":
        for r in cfg["rules"]:
            done = rules.fingerprint(r, cfg["cost_usd"]) in {x["fingerprint"] for x in log}
            print(r["id"], r["kind"], "RUN" if done else "not run", "|", r["approved"] or "NOT APPROVED", "|", r["why"])
        return print("tries used:", len(used(log)), "of", MAX_TRIES)
    assert a.real, "add --real to look at real results. It uses up a try"
    chosen = [r for r in cfg["rules"] if r["id"] in a.ids]
    assert a.ids and len(chosen) == len(set(a.ids)), "unknown rule id"
    assert subprocess.run([sys.executable, "-m", "pytest", "-q", str(HOME / "tests")]).returncode == 0, "tests fail, not running"
    px, days, bars = load_all()
    audit(px, days, bars)
    code = sha([*(HOME / "src").glob("*.py")])
    tries = log_tries(chosen, cfg["cost_usd"], LOG, code, sha([*(HOME / "data").glob("*.csv"), *(HOME / "reference").glob("*.csv")]))
    print("\nFirst question, information only (a higher number than expected, against gold's move):")
    print(judge.first_question(days, bars).round(3).to_string())
    res = pd.DataFrame({r["id"]: judge.judge(days, bars, r, cfg["cost_usd"], tries) for r in chosen})
    print(f"\nTries so far: {tries}. Code {code}\n{res.to_string()}")
    res.to_csv(HOME / "results" / f"result_{'_'.join(res)}_try{tries}_{code}.csv")
    print("\nNow save results/ (commit it). Losing trials.csv means losing count of the tries.")


if __name__ == "__main__":
    main()
