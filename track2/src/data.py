"""Load prices and calendar. Everything leaves this file in New York time.

Prices: HistData 1-minute gold, bid only. A stamp is the START of its minute.
"""
import glob
import numpy as np
import pandas as pd

LAST_DAY = pd.Timestamp("2021-12-31")   # 2022 onward is the sealed exam
PRE, POST = 5, 60                       # minutes kept before and after 08:30
O, H, L, C = 0, 1, 2, 3                 # columns of the bars array

FAMILIES = {  # first indicator with a usable surprise is the one used
    "NFP": ["Nonfarm Payrolls"],
    "CPI": ["Consumer Price Index ex Food & Energy (MoM)", "Consumer Price Index ex Food & Energy (YoY)",
            "Consumer Price Index (MoM)", "Consumer Price Index (YoY)"],
    "PCE": ["Core Personal Consumption Expenditures - Price Index (MoM)",
            "Core Personal Consumption Expenditures - Price Index (YoY)"],
}
MIN_HISTORY = 12                        # past releases needed before a surprise can be scaled
CAP = 3                                 # an old surprise counts for at most 3 times the usual size

# Before this date the calendar's "actual" is a LATER REVISION, not the number traders saw.
# Shown with BLS's own table: 71 of 75 jobs reports to March 2015 hold the 2nd or 3rd estimate.
FIRST_PRINTS_FROM = pd.Timestamp("2015-04-01")


# ---------- prices ----------
def fix_clock(stamps):
    """Some of the file is 1 hour slow when Europe and the US disagree on daylight saving.

    Seen in March 2009 and in all of 2019-2021 (gold's daily 17:00 break shows at 16:00).
    2010-2018 and autumn 2009 are correct. Found with the daily break, checked in audit().
    """
    s = pd.DatetimeIndex(stamps)
    days = pd.DatetimeIndex(s.normalize().unique())
    noon = days + pd.Timedelta(hours=12)
    us = [bool(t.dst()) for t in noon.tz_localize("America/New_York")]
    eu = [bool(t.dst()) for t in noon.tz_localize("Europe/London")]
    slow_era = (days >= "2019-01-01") | (days < "2009-04-01")
    shift = pd.Series((np.array(us) != np.array(eu)) & slow_era, index=days)
    return s + pd.to_timedelta(shift.reindex(s.normalize()).to_numpy().astype(int), unit="h")


def load_prices(folder):
    files = sorted(glob.glob(f"{folder}/xau_m1_*.csv"))
    assert files, f"no price files in {folder}"
    raw = pd.concat(pd.read_csv(f, header=None, names=["d", "t", "o", "h", "l", "c", "v"]) for f in files)
    stamp = pd.to_datetime(raw.d + " " + raw.t, format="%Y.%m.%d %H:%M")
    assert stamp.max() < LAST_DAY + pd.Timedelta(days=1), "2022+ prices are sealed for the exam"
    px = raw[["o", "h", "l", "c"]].set_index(fix_clock(stamp))
    # the only repeats are one evening hour on three October Sundays, with identical prices
    twice = px[px.index.duplicated(keep=False)]
    assert (twice.groupby(level=0).nunique() <= 1).all().all(), "same minute, different prices"
    return px[~px.index.duplicated()].sort_index()


def cut_windows(px, days):
    """Array [day, minute, OHLC] for minutes -5..60 around 08:30 of each day. Missing minutes are NaN."""
    mins = pd.to_timedelta(np.arange(-PRE, POST + 1), unit="min")
    want = pd.DatetimeIndex(np.add.outer(days.values, mins.values).ravel())
    return px.reindex(want).to_numpy(float).reshape(len(days), PRE + POST + 1, 4)


# ---------- calendar ----------
def to_number(text):
    s = str(text).replace("$", "").replace("+", "").replace("%", "").replace(",", "").strip()
    if s in ("–", "nan", ""):
        return np.nan
    scale = {"K": 1e3, "M": 1e6, "B": 1e9}.get(s[-1])
    return float(s[:-1]) * scale if scale else float(s)


def load_nfp_first(path):
    """BLS first estimates, from https://www.bls.gov/web/empsit/cesnaicsrev.htm"""
    t = pd.read_csv(path)
    assert t.month.is_unique
    return t.set_index("month").first_estimate_thousands


def load_calendar(path):
    cal = pd.read_csv(path, parse_dates=["t"])
    assert cal.t.max() < LAST_DAY + pd.Timedelta(days=1), "2022+ calendar is sealed for the exam"
    cal["ny"] = cal.t.dt.tz_localize("UTC").dt.tz_convert("America/New_York").dt.tz_localize(None)
    return cal


def first_published(q, fam, nfp_first):
    """The number known at 08:30. Missing when we cannot be sure, so it can never trigger a trade."""
    actual = q.actual.map(to_number).astype(float)
    old = q.ny < FIRST_PRINTS_FROM
    if fam == "NFP":        # BLS publishes every first estimate. Jobs numbers are always for the month before
        return (q.ny.dt.to_period("M") - 1).astype(str).map(nfp_first).astype(float) * 1e3
    if fam == "PCE":        # revised every month, no first-print source loaded yet
        return actual.mask(old)
    # CPI: yearly rates are never revised. Monthly rates change once a year, in February, which can only touch December
    return actual.mask(old & q.ind.str.contains("(MoM)", regex=False) & (q.month.dt.month == 12))


def normal_surprise(surprises):
    """The usual size of a surprise at each release: the standard deviation of EARLIER surprises only.

    Each earlier one is capped at 3 times the usual size of its own day. Without the cap, the four
    pandemic jobs reports of 2020 would make every later miss look normal, even one of 712,000 jobs.
    """
    past, usual = [], []
    for s in surprises:
        size = np.std(past, ddof=1) if len(past) >= MIN_HISTORY else np.nan
        usual.append(size)
        if np.isfinite(s):
            past.append(np.clip(s, -CAP * size, CAP * size) if size > 0 else s)
    return pd.Series(usual, index=surprises.index)


def build_events(cal, nfp_first):
    """One row per 08:30 release time: families, and each family's surprise measured in usual surprises (z)."""
    at830 = cal[cal.ny.dt.strftime("%H:%M") == "08:30"]
    parts, found = [], {}
    for fam, names in FAMILIES.items():
        q = at830[at830.ind.isin(names)].copy()
        q["month"] = pd.to_datetime(q.period, format="%b %Y", errors="coerce")
        q = q.sort_values(["ind", "ny", "month"]).drop_duplicates(["ind", "ny"], keep="last")  # newest month
        q["surprise"] = first_published(q, fam, nfp_first) - q.cons.map(to_number).astype(float)
        usual = q.groupby("ind").surprise.transform(normal_surprise)
        q["z"] = q.surprise / usual.where(usual > 0)
        q["order"] = q.ind.map(names.index)
        q = q.sort_values(["ny", "order"])
        parts.append(q.groupby("ny").z.first().rename(f"z_{fam}"))   # first non-missing, in FAMILIES order
        found[fam] = set(q.ny)
    e = pd.concat(parts, axis=1).sort_index().astype(float)
    e.insert(0, "fam", ["+".join(f for f in sorted(found) if t in found[f]) for t in e.index])
    return e


def busy_days(cal, first, last, only_high):
    """Days with a listed release between two New York clock times, both included."""
    clock = cal.ny.dt.strftime("%H:%M")
    q = cal[clock.between(first, last) & (cal.impact.eq("HIGH") if only_high else True)]
    return pd.DatetimeIndex(q.ny.dt.normalize().unique())


# ---------- one table for everything ----------
def build_days(px, cal, nfp_first):
    """Every weekday at 08:30, marked 'event', 'ordinary' or 'skip'. Returns (days table, bars array)."""
    days = pd.bdate_range("2009-03-16", LAST_DAY) + pd.Timedelta(hours=8, minutes=30)
    bars = cut_windows(px, days)
    d = build_events(cal, nfp_first).reindex(days)

    d["before"] = before_news(bars)
    d["filled"] = np.isfinite(bars[:, :, C]).mean(axis=1)
    move = (price_at(bars, POST) - d.before).abs()
    # R = average size of the 08:30-09:30 move over the 20 previous weekdays that have data
    d["R"] = move.dropna().rolling(20).mean().shift(1).reindex(days)

    date = days.normalize()
    usable = (d.filled >= 0.95) & d.R.gt(0) & d.before.notna() & np.isfinite(price_at(bars, POST))
    crowded = date.isin(busy_days(cal, "08:31", "09:29", only_high=True))       # at 09:30 we are already out
    quiet = ~date.isin(busy_days(cal, "08:00", "09:29", only_high=False)) & (days.dayofweek != 3)  # Thu = jobless claims
    d["kind"] = np.where(d.fam.notna() & usable & ~crowded, "event",
                         np.where(d.fam.isna() & usable & quiet, "ordinary", "skip"))
    d["why_skipped"] = np.where(d.fam.isna() | d.kind.eq("event"), "",
                                np.where(crowded, "other big news", np.where(d.filled < .95, "price gap", "no R yet")))
    return d, bars


def last_before(bars, minute):
    """Last price seen BEFORE a minute starts: all you can know when you decide. Looks back 2 minutes at most."""
    i = minute + PRE
    return np.where(np.isnan(bars[:, i - 1, C]), bars[:, i - 2, C], bars[:, i - 1, C])


def before_news(bars):
    """A price that is surely from before the news: the last one before 08:29.

    Not the 08:30 open, which can already hold the jump. And not the 08:29 close either: on 34 of 432
    release days the file's clock ran some seconds early and the jump starts inside the 08:29 minute.
    """
    return last_before(bars, -1)


def price_at(bars, minute):
    """Price you can trade at a minute: its first tick, else the last price seen before it."""
    first_tick = bars[:, minute + PRE, O]
    return np.where(np.isnan(first_tick), last_before(bars, minute), first_tick)
