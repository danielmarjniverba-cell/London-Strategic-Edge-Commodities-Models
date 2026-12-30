"""Task 002: are our HistData gold prices the same as Dukascopy's? Compares prices and spreads, never direction."""
import lzma
import time
import urllib.error
import urllib.request
from pathlib import Path
import numpy as np
import pandas as pd

# Jobs-report mornings, March and September. March 2009 is out: HistData starts on 2009-03-15
MORNINGS = ["2009-09-04", "2010-03-05", "2010-09-03", "2011-03-04", "2011-09-02", "2012-03-09", "2012-09-07",
            "2013-03-08", "2013-09-06", "2014-03-07", "2014-09-05", "2015-03-06", "2015-09-04", "2016-03-04",
            "2016-09-02", "2017-03-10", "2017-09-01", "2018-03-09", "2018-09-07", "2019-03-08", "2019-09-06",
            "2020-03-06", "2020-09-04", "2021-03-05", "2021-09-03"]
CLOCKS = ["08:29", "08:30", "08:35", "08:45", "09:30"]          # minutes where the spread is measured
MIN_CORR, MAX_GAP = .95, .50            # the pass bar from the task file. Never change it after seeing results
MIN_MINUTES = 60                        # fewer shared minutes in a morning than this is not a comparison
TICK = np.dtype([("ms", ">u4"), ("ask", ">u4"), ("bid", ">u4"), ("ask_size", ">f4"), ("bid_size", ">f4")])


class TooFast(Exception):
    """The site asked us to slow down."""


# ---------- HistData ----------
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


def load_histdata(folder, year):
    """Bid closes of one year in New York time, from the small copies on Drive (.csv.gz) or unzipped ones."""
    files = sorted(Path(folder).glob(f"xau_m1_{year}_*.csv*"))
    assert files, f"no HistData file for {year} in {folder}"
    raw = pd.concat(pd.read_csv(f, header=None, names=["d", "t", "o", "h", "l", "c", "v"]) for f in files)
    c = pd.Series(raw.c.to_numpy(), index=fix_clock(pd.to_datetime(raw.d + " " + raw.t, format="%Y.%m.%d %H:%M")))
    return c[~c.index.duplicated()].sort_index()


# ---------- Dukascopy ----------
def hours_utc(day):
    """The three hours 08:00-10:59 New York, in UTC, which is how the files are named."""
    return [pd.Timestamp(f"{day} {h:02}:00", tz="America/New_York").tz_convert("UTC").tz_localize(None) for h in (8, 9, 10)]


def file_name(hour):
    return f"{hour:%Y%m%d_%H}.bi5"


def url(hour):
    return f"https://datafeed.dukascopy.com/datafeed/XAUUSD/{hour.year}/{hour.month - 1:02}/{hour.day:02}/{hour.hour:02}h_ticks.bi5"


def decode(blob, hour):
    """One hour of ticks: ask and bid in dollars, New York time."""
    t = np.frombuffer(lzma.decompress(blob) if blob else b"", TICK)
    ny = hour.tz_localize("UTC").tz_convert("America/New_York").tz_localize(None)
    return pd.DataFrame({"ask": t["ask"] / 1000, "bid": t["bid"] / 1000}, index=ny + pd.to_timedelta(t["ms"].astype("int64"), unit="ms"))


def ask_site(address):
    try:
        with urllib.request.urlopen(urllib.request.Request(address, headers={"User-Agent": "Mozilla/5.0"}), timeout=60) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, b""


def get_hour(hour, folder, fetch=ask_site, sleep=time.sleep):
    """One hour-file, from disk if we have it. One request a second at most, stop at once on 429, give up after 4 tries."""
    path = Path(folder) / file_name(hour)
    if path.exists():
        return path.read_bytes()
    for wait in (1, 10, 20, 40):
        sleep(wait)
        try:
            status, blob = fetch(url(hour))
            if status == 429:
                raise TooFast("Dukascopy asked us to slow down. Wait an hour, then run again: finished files are kept")
            if status == 200:
                decode(blob, hour)                      # a broken file fails here and is not saved
                path.parent.mkdir(parents=True, exist_ok=True)
                part = path.with_suffix(".part")
                part.write_bytes(blob)
                part.replace(path)
                return blob
            problem = f"answer {status}"
        except (OSError, lzma.LZMAError, ValueError) as e:
            problem = repr(e)
    raise RuntimeError(f"{file_name(hour)} failed 4 times, last: {problem}. Run again later: finished files are kept")


# ---------- comparing ----------
def minute_bids(ticks):
    """The last bid of each minute. A minute without ticks stays empty."""
    return ticks.bid.resample("min").last()


def moves(closes):
    """1-minute moves, only between two minutes that really follow each other."""
    return closes.asfreq("min").diff().dropna() if len(closes) else closes


def correlation(pairs, shift):
    """pairs: list of (HistData moves, Dukascopy moves)."""
    both = pd.concat([pd.concat([h, d.shift(shift, freq="min")], axis=1, join="inner") for h, d in pairs])
    return both.iloc[:, 0].corr(both.iloc[:, 1]) if len(both) >= MIN_MINUTES else np.nan


def compare(mornings):
    """mornings: list of (HistData closes, Dukascopy closes). best_shift 60 means HistData runs an hour late."""
    mornings = [(h.dropna(), d.dropna()) for h, d in mornings]
    shared = [len(h.index.intersection(d.index)) for h, d in mornings]
    if min(shared) < MIN_MINUTES:
        return {"minutes": sum(shared), "best_shift": np.nan, "corr": np.nan, "gap": np.nan, "PASS": False}
    pairs = [(moves(h), moves(d)) for h, d in mornings]
    by_shift = pd.Series({k: correlation(pairs, k) for k in range(-90, 91)})
    best, corr = int(by_shift.idxmax()), float(by_shift[0])
    gap = float(pd.concat([(h - d).dropna().abs() for h, d in mornings]).median())
    return {"minutes": sum(shared), "best_shift": best, "corr": corr, "gap": gap,
            "PASS": bool(best == 0 and corr >= MIN_CORR and gap <= MAX_GAP)}


def spreads(ticks, clocks=CLOCKS):
    clock = ticks.index.strftime("%H:%M")
    return {c: (ticks.ask - ticks.bid)[clock == c] for c in clocks}


def run(load_year, folder, fetch=ask_site, mornings=MORNINGS, log=print):
    """Returns two tables by year: the comparison, and the usual spread (middle value inside the minute, average of the mornings)."""
    table, spread = {}, {}
    for year in sorted({int(d[:4]) for d in mornings}):
        hist, pairs, wide = load_year(year), [], []
        for day in [d for d in mornings if d.startswith(str(year))]:
            ticks = pd.concat([decode(get_hour(h, folder, fetch), h) for h in hours_utc(day)])
            assert (ticks.ask >= ticks.bid).all(), f"{day}: ask below bid"
            pairs.append((hist[f"{day} 08:00":f"{day} 10:59"], minute_bids(ticks)))
            wide.append({c: s.median() for c, s in spreads(ticks).items()})
        table[year], spread[year] = compare(pairs), pd.DataFrame(wide).mean()
        log(year, {k: round(v, 3) if isinstance(v, float) else v for k, v in table[year].items()})
    return pd.DataFrame(table).T.astype({"PASS": bool}), pd.DataFrame(spread).T
